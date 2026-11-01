from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class CachedResponse:
    body: bytes | None
    status: int | None
    cache_hit: bool
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.status is not None and 200 <= self.status < 300 and self.error is None


class CachedHttpClient:
    _request_lock = threading.Lock()
    _last_request_started: float | None = None

    def __init__(
        self,
        cache_root: Path | None = None,
        log_path: Path | None = None,
        min_interval_seconds: float = 1.0,
        timeout_seconds: float = 30.0,
    ) -> None:
        if min_interval_seconds < 0:
            raise ValueError("min_interval_seconds must be non-negative")
        self.cache_root = Path(cache_root) if cache_root is not None else PROJECT_ROOT / "data/raw"
        self.log_path = Path(log_path) if log_path is not None else PROJECT_ROOT / "data/logs/http_requests.jsonl"
        self.min_interval_seconds = min_interval_seconds
        self.timeout_seconds = timeout_seconds

    def request(
        self,
        url: str,
        *,
        source: str,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        data: bytes | str | Mapping[str, str] | None = None,
    ) -> CachedResponse:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", source):
            raise ValueError("source must contain only letters, digits, underscores, or hyphens")
        parts = urlsplit(url)
        if parts.scheme not in {"http", "https"} or not parts.netloc:
            raise ValueError("url must be an absolute HTTP or HTTPS URL")

        method = method.upper()
        if isinstance(data, str):
            request_data = data.encode("utf-8")
        elif isinstance(data, Mapping):
            request_data = urlencode(data).encode("ascii")
        else:
            request_data = data
        request_headers = dict(headers or {})
        request_key = json.dumps(
            {
                "method": method,
                "url": url,
                "data": hashlib.sha256(request_data or b"").hexdigest(),
                "headers": sorted(request_headers.items()),
            },
            sort_keys=True,
        ).encode("utf-8")
        cache_key = hashlib.sha256(request_key).hexdigest()
        source_dir = self.cache_root / source
        body_path = source_dir / f"{cache_key}.body"
        metadata_path = source_dir / f"{cache_key}.json"
        host = parts.hostname or ""
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        if parts.port is not None:
            host = f"{host}:{parts.port}"
        endpoint = urlunsplit((parts.scheme, host, parts.path, "", ""))

        if metadata_path.exists():
            return self._load_cached(metadata_path, body_path, source, endpoint)

        source_dir.mkdir(parents=True, exist_ok=True)
        request = Request(url, data=request_data, headers=request_headers, method=method)

        with self._request_lock:
            if metadata_path.exists():
                return self._load_cached(metadata_path, body_path, source, endpoint)

            now = time.monotonic()
            if self._last_request_started is not None:
                delay = self.min_interval_seconds - (now - self._last_request_started)
                if delay > 0:
                    time.sleep(delay)
            CachedHttpClient._last_request_started = time.monotonic()
            status: int | None = None
            response_body: bytes | None = None
            error: str | None = None
            try:
                with urlopen(request, timeout=self.timeout_seconds) as result:
                    status = result.status
                    response_body = result.read()
            except HTTPError as exc:
                status = exc.code
                response_body = exc.read()
                error = "HTTPError"
            except (URLError, TimeoutError, OSError) as exc:
                error = type(exc).__name__

            if response_body is not None:
                self._write_bytes(body_path, response_body)
            metadata = {
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "status": status,
                "error": error,
                "has_body": response_body is not None,
            }
            self._write_json(metadata_path, metadata)
            response = CachedResponse(response_body, status, False, error)

        self._write_log(source, endpoint, response)
        return response

    def _load_cached(
        self,
        metadata_path: Path,
        body_path: Path,
        source: str,
        endpoint: str,
    ) -> CachedResponse:
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            if metadata.get("has_body") and not body_path.exists():
                raise OSError("Cached response body is missing")
            cached_body = body_path.read_bytes() if metadata.get("has_body") else None
            response = CachedResponse(
                body=cached_body,
                status=metadata.get("status"),
                cache_hit=True,
                error=metadata.get("error"),
            )
        except (OSError, json.JSONDecodeError):
            response = CachedResponse(None, None, True, "CacheCorrupt")
        self._write_log(source, endpoint, response)
        return response

    @staticmethod
    def _write_bytes(path: Path, content: bytes) -> None:
        temporary_path = path.with_suffix(path.suffix + ".tmp")
        temporary_path.write_bytes(content)
        temporary_path.replace(path)

    @staticmethod
    def _write_json(path: Path, content: dict[str, object]) -> None:
        temporary_path = path.with_suffix(path.suffix + ".tmp")
        temporary_path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
        temporary_path.replace(path)

    def _write_log(self, source: str, endpoint: str, response: CachedResponse) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": source,
            "endpoint": endpoint,
            "status": response.status,
            "cache_hit": response.cache_hit,
            "ok": response.ok,
            "error": response.error,
        }
        with self.log_path.open("a", encoding="utf-8") as log_file:
            log_file.write(json.dumps(record, ensure_ascii=False) + "\n")