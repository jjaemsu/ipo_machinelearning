from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen


PROJECT_ROOT = Path(__file__).resolve().parents[1]

# 캐시 키·메타데이터·로그에서 제외할 쿼리 파라미터(소문자 비교)
SECRET_QUERY_KEYS = frozenset({"crtfc_key", "api_key", "apikey", "servicekey"})
# 다시 요청하면 결과가 달라질 수 있는 HTTP 상태: 캐시하지 않는다
TRANSIENT_STATUSES = frozenset({408, 425, 429})


def is_transient_status(status: int | None) -> bool:
    return status is None or status in TRANSIENT_STATUSES or status >= 500


@dataclass(frozen=True)
class BodyError:
    """HTTP 200 응답 본문에 담긴 오류. cacheable이면 다시 요청해도 같은 결과다."""

    code: str
    cacheable: bool


BodyCheck = Callable[[bytes], "BodyError | None"]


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
        check_body: BodyCheck | None = None,
        refresh: bool = False,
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
        host = parts.hostname or ""
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        if parts.port is not None:
            host = f"{host}:{parts.port}"
        endpoint = urlunsplit((parts.scheme, host, parts.path, "", ""))
        public_query = [
            (name, value)
            for name, value in parse_qsl(parts.query, keep_blank_values=True)
            if name.lower() not in SECRET_QUERY_KEYS
        ]
        public_url = f"{endpoint}?{urlencode(public_query)}" if public_query else endpoint
        request_key = json.dumps(
            {
                "method": method,
                "url": public_url,
                "data": hashlib.sha256(request_data or b"").hexdigest(),
                "headers": sorted(request_headers.items()),
            },
            sort_keys=True,
        ).encode("utf-8")
        cache_key = hashlib.sha256(request_key).hexdigest()
        source_dir = self.cache_root / source
        body_path = source_dir / f"{cache_key}.body"
        metadata_path = source_dir / f"{cache_key}.json"

        if not refresh and (cached := self._load_cached(metadata_path, body_path, source, endpoint)):
            return cached

        request = Request(url, data=request_data, headers=request_headers, method=method)

        with self._request_lock:
            if not refresh and (cached := self._load_cached(metadata_path, body_path, source, endpoint)):
                return cached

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

            if error is None and response_body is not None and check_body is not None:
                body_error = check_body(response_body)
                if body_error is not None:
                    error = body_error.code
                    stored = body_error.cacheable
                else:
                    stored = True
            else:
                stored = not is_transient_status(status)

            if stored:
                source_dir.mkdir(parents=True, exist_ok=True)
                if response_body is not None:
                    self._write_bytes(body_path, response_body)
                metadata = {
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                    "method": method,
                    "url": public_url,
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
    ) -> CachedResponse | None:
        """재사용할 수 있는 캐시면 응답을, 없거나 깨졌거나 일시적 실패면 None을 반환한다."""
        if not metadata_path.exists():
            return None
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            cached_body = body_path.read_bytes() if metadata.get("has_body") else None
        except (OSError, json.JSONDecodeError):
            return None
        status = metadata.get("status")
        # 이전 버전이 저장한 네트워크 오류·5xx·429 캐시는 다시 요청한다
        if is_transient_status(status):
            return None
        response = CachedResponse(
            body=cached_body,
            status=status,
            cache_hit=True,
            error=metadata.get("error"),
        )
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