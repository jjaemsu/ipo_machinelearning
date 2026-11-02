from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from urllib.parse import urlencode

from ipo_ml.cache import PROJECT_ROOT, BodyError, CachedHttpClient, CachedResponse


DART_API_ROOT = "https://opendart.fss.or.kr/api/"

# 013 조회된 데이터 없음, 014 파일 없음: 다시 요청해도 결과가 같으므로 캐시한다.
# 그 밖의 코드(010·011·012 키·IP 오류, 020 요청 한도 초과, 800 점검, 900 기타 등)는 캐시하지 않는다.
CACHEABLE_STATUSES = frozenset({"013", "014"})
_XML_STATUS = re.compile(rb"<status>\s*(\d+)\s*</status>")


def dart_body_error(body: bytes) -> BodyError | None:
    """HTTP 200으로 돌아온 OpenDART 오류 응답을 판별한다. zip 원문과 status 000은 정상이다."""
    if body.startswith(b"PK"):
        return None
    if body.lstrip().startswith(b"{"):
        try:
            status = json.loads(body).get("status")
        except (ValueError, AttributeError):
            return BodyError("DARTUnparsable", False)
    else:
        match = _XML_STATUS.search(body[:4096])
        status = match.group(1).decode("ascii") if match else None
    if status is None or status == "000":
        return None
    return BodyError(f"DART{status}", status in CACHEABLE_STATUSES)


def dart_api_key() -> str:
    """환경변수 DART_API_KEY, 없으면 프로젝트 루트 .env에서 읽는다."""
    key = os.environ.get("DART_API_KEY", "").strip()
    env_path = PROJECT_ROOT / ".env"
    if not key and env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "DART_API_KEY":
                key = value.strip().strip("'\"")
    if not key:
        raise RuntimeError("DART_API_KEY is not set (see README 로컬 환경 준비)")
    return key


def dart_request(
    client: CachedHttpClient,
    path: str,
    params: Mapping[str, str],
    *,
    api_key: str | None = None,
    refresh: bool = False,
) -> CachedResponse:
    """OpenDART API를 캐시 클라이언트로 요청한다. 인증키는 캐시 키·메타데이터에 남지 않는다."""
    query = urlencode({"crtfc_key": api_key or dart_api_key(), **params})
    return client.request(
        f"{DART_API_ROOT}{path}?{query}",
        source="dart",
        check_body=dart_body_error,
        refresh=refresh,
    )
