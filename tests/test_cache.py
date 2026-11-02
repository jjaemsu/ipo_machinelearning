import io
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from ipo_ml.cache import CachedHttpClient
from ipo_ml.dart_api import dart_body_error, dart_request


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

    def test_missing_cached_body_is_refetched(self) -> None:
        url = "https://example.test/list"
        with patch("ipo_ml.cache.urlopen", side_effect=[
            StubResponse(200, b"sample"),
            StubResponse(200, b"again"),
        ]) as opener:
            self.client.request(url, source="kind")
            body_path = next((self.client.cache_root / "kind").glob("*.body"))
            body_path.unlink()
            refetched = self.client.request(url, source="kind")

        self.assertFalse(refetched.cache_hit)
        self.assertEqual(refetched.body, b"again")
        self.assertEqual(opener.call_count, 2)

    def test_network_errors_and_transient_statuses_are_not_cached(self) -> None:
        throttled = HTTPError("https://example.test/busy", 429, "Too Many", None, io.BytesIO(b""))
        unavailable = HTTPError("https://example.test/busy", 503, "Unavailable", None, io.BytesIO(b""))
        with patch("ipo_ml.cache.urlopen", side_effect=[
            URLError("timed out"),
            throttled,
            unavailable,
            StubResponse(200, b"ok"),
        ]) as opener:
            results = [self.client.request("https://example.test/busy", source="kind") for _ in range(4)]

        self.assertEqual([result.cache_hit for result in results], [False] * 4)
        self.assertEqual([result.status for result in results], [None, 429, 503, 200])
        self.assertEqual(opener.call_count, 4)
        self.assertTrue(self.client.request("https://example.test/busy", source="kind").cache_hit)

    def test_transient_failure_cached_by_old_version_is_refetched(self) -> None:
        url = "https://example.test/old"
        with patch("ipo_ml.cache.urlopen", return_value=StubResponse(200, b"ok")):
            self.client.request(url, source="kind")
        metadata_path = next((self.client.cache_root / "kind").glob("*.json"))
        metadata_path.write_text(json.dumps({"status": None, "error": "URLError", "has_body": False}))

        with patch("ipo_ml.cache.urlopen", return_value=StubResponse(200, b"fresh")) as opener:
            result = self.client.request(url, source="kind")

        self.assertEqual(result.body, b"fresh")
        opener.assert_called_once()

    def test_refresh_ignores_existing_cache(self) -> None:
        url = "https://example.test/list"
        with patch("ipo_ml.cache.urlopen", side_effect=[
            StubResponse(200, b"old"),
            StubResponse(200, b"new"),
        ]):
            self.client.request(url, source="kind")
            refreshed = self.client.request(url, source="kind", refresh=True)

        self.assertFalse(refreshed.cache_hit)
        self.assertEqual(self.client.request(url, source="kind").body, b"new")

    def test_secret_query_is_excluded_from_cache_key_and_metadata(self) -> None:
        with patch("ipo_ml.cache.urlopen", return_value=StubResponse(200, b"ok")) as opener:
            self.client.request("https://example.test/api?crtfc_key=first-key&corp=1", source="dart")
            second = self.client.request("https://example.test/api?crtfc_key=second-key&corp=1", source="dart")

        self.assertTrue(second.cache_hit)
        opener.assert_called_once()
        metadata_path = next((self.client.cache_root / "dart").glob("*.json"))
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        self.assertEqual(metadata["url"], "https://example.test/api?corp=1")
        self.assertEqual(metadata["method"], "GET")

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


class DartApiTests(unittest.TestCase):
    def setUp(self) -> None:
        CachedHttpClient._last_request_started = None
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.client = CachedHttpClient(
            cache_root=root / "raw",
            log_path=root / "logs" / "requests.jsonl",
            min_interval_seconds=0,
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_body_status_classification(self) -> None:
        self.assertIsNone(dart_body_error(b"PKzip"))
        self.assertIsNone(dart_body_error('{"status":"000","list":[]}'.encode()))
        missing_file = '<?xml version="1.0"?><result><status>014</status><message>파일이 존재하지 않습니다</message></result>'
        self.assertEqual(dart_body_error(missing_file.encode("utf-8")).code, "DART014")
        self.assertTrue(dart_body_error(missing_file.encode("utf-8")).cacheable)
        self.assertFalse(dart_body_error(b'{"status":"020","message":"limit"}').cacheable)

    def test_missing_file_is_cached_but_rate_limit_is_retried(self) -> None:
        missing = StubResponse(200, b"<result><status>014</status></result>")
        limited = StubResponse(200, b'{"status":"020","message":"limit"}')
        with patch("ipo_ml.cache.urlopen", side_effect=[missing, limited, limited]) as opener:
            first = dart_request(self.client, "document.xml", {"rcept_no": "1"}, api_key="k")
            again = dart_request(self.client, "document.xml", {"rcept_no": "1"}, api_key="k")
            dart_request(self.client, "list.json", {"corp_code": "2"}, api_key="k")
            dart_request(self.client, "list.json", {"corp_code": "2"}, api_key="k")

        self.assertEqual((first.status, first.error, first.ok), (200, "DART014", False))
        self.assertTrue(again.cache_hit)
        self.assertEqual(again.error, "DART014")
        self.assertEqual(opener.call_count, 3)


if __name__ == "__main__":
    unittest.main()