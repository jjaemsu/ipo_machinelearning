import io
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from ipo_ml.cache import CachedHttpClient


class StubResponse:
    def __init__(self, status: int, body: bytes) -> None:
        self.status = status
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self) -> bytes:
        return self.body


class CachedHttpClientTests(unittest.TestCase):
    def setUp(self) -> None:
        CachedHttpClient._last_request_started = None
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.client = CachedHttpClient(
            cache_root=root / "raw",
            log_path=root / "logs" / "requests.jsonl",
            min_interval_seconds=1.0,
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_cached_response_prevents_another_request_and_redacts_query(self) -> None:
        url = "https://user:password@example.test/list?api_key=private-value"
        with patch("ipo_ml.cache.urlopen", return_value=StubResponse(200, b"sample")) as opener:
            first = self.client.request(url, source="kind")
            second = self.client.request(url, source="kind")

        self.assertTrue(first.ok)
        self.assertFalse(first.cache_hit)
        self.assertTrue(second.cache_hit)
        self.assertEqual(second.body, b"sample")
        opener.assert_called_once()

        log_text = self.client.log_path.read_text(encoding="utf-8")
        self.assertNotIn("private-value", log_text)
        self.assertNotIn("user:password", log_text)
        self.assertIn('"endpoint": "https://example.test/list"', log_text)
        cache_files = list((self.client.cache_root / "kind").glob("*.body"))
        self.assertEqual(len(cache_files), 1)

    def test_missing_cached_body_is_corrupt_and_not_refetched(self) -> None:
        url = "https://example.test/list"
        with patch("ipo_ml.cache.urlopen", return_value=StubResponse(200, b"sample")) as opener:
            self.client.request(url, source="kind")
            body_path = next((self.client.cache_root / "kind").glob("*.body"))
            body_path.unlink()
            cached = self.client.request(url, source="kind")

        self.assertTrue(cached.cache_hit)
        self.assertEqual(cached.error, "CacheCorrupt")
        self.assertFalse(cached.ok)
        opener.assert_called_once()

    def test_http_failure_is_cached_and_logged(self) -> None:
        failure = HTTPError(
            "https://example.test/missing",
            404,
            "Not Found",
            None,
            io.BytesIO(b"not found"),
        )
        with patch("ipo_ml.cache.urlopen", side_effect=failure) as opener:
            first = self.client.request("https://example.test/missing", source="kind")
            second = self.client.request("https://example.test/missing", source="kind")

        self.assertEqual(first.status, 404)
        self.assertEqual(first.body, b"not found")
        self.assertFalse(first.ok)
        self.assertTrue(second.cache_hit)
        opener.assert_called_once()

    def test_form_data_is_url_encoded_for_post_requests(self) -> None:
        with patch("ipo_ml.cache.urlopen", return_value=StubResponse(200, b"ok")) as opener:
            self.client.request(
                "https://example.test/search",
                source="kind",
                method="POST",
                data={"keyword": "two words", "year": "2025"},
            )

        request = opener.call_args.args[0]
        self.assertEqual(request.data, b"keyword=two+words&year=2025")

    def test_network_requests_are_spaced_by_minimum_interval(self) -> None:
        clock = [0.0]
        delays = []

        def monotonic() -> float:
            return clock[0]

        def sleep(seconds: float) -> None:
            delays.append(seconds)
            clock[0] += seconds

        with (
            patch("ipo_ml.cache.time.monotonic", side_effect=monotonic),
            patch("ipo_ml.cache.time.sleep", side_effect=sleep),
            patch("ipo_ml.cache.urlopen", side_effect=[
                StubResponse(200, b"one"),
                StubResponse(200, b"two"),
            ]),
        ):
            self.client.request("https://example.test/one", source="kind")
            self.client.request("https://example.test/two", source="kind")

        self.assertEqual(delays, [1.0])

    def test_concurrent_requests_for_same_url_share_one_download(self) -> None:
        request_started = threading.Event()
        release_request = threading.Event()
        calls = []

        def fake_urlopen(request, timeout):
            calls.append(request.full_url)
            request_started.set()
            release_request.wait(timeout=2)
            return StubResponse(200, b"shared")

        with patch("ipo_ml.cache.urlopen", side_effect=fake_urlopen):
            with ThreadPoolExecutor(max_workers=2) as executor:
                first = executor.submit(
                    self.client.request,
                    "https://example.test/shared",
                    source="kind",
                )
                self.assertTrue(request_started.wait(timeout=2))
                second = executor.submit(
                    self.client.request,
                    "https://example.test/shared",
                    source="kind",
                )
                release_request.set()
                responses = [first.result(timeout=2), second.result(timeout=2)]

        self.assertEqual(len(calls), 1)
        self.assertEqual(sum(response.cache_hit for response in responses), 1)


if __name__ == "__main__":
    unittest.main()