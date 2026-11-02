"""IPO 유니버스의 종목별 DART 공시를 찾아 최종 투자설명서·증권발행실적보고서 원문을 받고 파싱한다.

실행: python -m ipo_ml.dart_filings [최대건수]
입력: data/interim/ipo_universe.csv (python -m ipo_ml.kind_listings로 생성)
산출물(data/interim/):
  dart_filings.csv            종목별 선택 공시와 추출 결과 요약(issue에 문제 기록)
  dart_demand_forecast.csv    수요예측 참여내역(투자자 그룹별)
  dart_summary_financials.csv 요약재무정보(원 단위)
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path

from ipo_ml.cache import PROJECT_ROOT, CachedHttpClient
from ipo_ml.dart_api import dart_request
from ipo_ml.dart_documents import extract_demand_forecast, extract_summary_financials, read_document_zip


INTERIM = PROJECT_ROOT / "data/interim"
# 증권신고서는 보통 상장 1~3개월 전에 제출되고, 실적보고서는 상장 전후 며칠 안에 제출된다
LOOKBACK_DAYS = 365
LOOKAHEAD_DAYS = 60
_PROSPECTUS = re.compile(r"^(\[기재정정\])?투자설명서$")
_RESULT_REPORT = re.compile(r"^(\[기재정정\])?증권발행실적보고서$")


@dataclass
class FilingResult:
    stock_code: str
    name: str
    listing_date: str
    corp_code: str = ""
    prospectus_rcept_no: str = ""
    prospectus_nm: str = ""
    result_rcept_no: str = ""
    demand_groups: int = 0
    demand_total_count: float = math.nan
    demand_total_shares: float = math.nan
    demand_total_ratio: float = math.nan
    financial_records: int = 0
    issues: list[str] = field(default_factory=list)


def load_corp_codes(client: CachedHttpClient) -> dict[str, str]:
    """종목코드 -> corp_code. 상장폐지 기업도 corpCode.xml에 종목코드가 남아 있다."""
    response = dart_request(client, "corpCode.xml", {})
    if not response.ok or response.body is None:
        raise RuntimeError(f"corpCode.xml 요청 실패: {response.status} {response.error}")
    with zipfile.ZipFile(io.BytesIO(response.body)) as archive:
        root = ET.fromstring(archive.read(archive.namelist()[0]))
    codes = {}
    for item in root.iter("list"):
        stock_code = (item.findtext("stock_code") or "").strip()
        if stock_code:
            codes[stock_code] = (item.findtext("corp_code") or "").strip()
    return codes


def list_filings(client: CachedHttpClient, corp_code: str, begin: date, end: date) -> list[dict[str, str]]:
    """기간 안의 발행공시(pblntf_ty=C) 목록. 조회 결과가 없으면(013) 빈 목록이다."""
    filings: list[dict[str, str]] = []
    page = 1
    while True:
        response = dart_request(client, "list.json", {
            "corp_code": corp_code,
            "bgn_de": begin.strftime("%Y%m%d"),
            "end_de": end.strftime("%Y%m%d"),
            "pblntf_ty": "C",
            "page_no": str(page),
            "page_count": "100",
        })
        if response.error == "DART013":
            return filings
        if not response.ok or response.body is None:
            raise RuntimeError(f"list.json 실패 {corp_code}: {response.status} {response.error}")
        payload = json.loads(response.body)
        filings.extend(payload.get("list", []))
        if page >= int(payload.get("total_page", 1)):
            return filings
        page += 1


def select_filings(
    filings: list[dict[str, str]], listing_date: date
) -> tuple[dict[str, str] | None, dict[str, str] | None]:
    """상장일 이전의 마지막 투자설명서와, 그 이후 마지막 증권발행실적보고서를 고른다."""
    listing = listing_date.strftime("%Y%m%d")
    prospectuses = [
        filing for filing in filings
        if _PROSPECTUS.match(filing["report_nm"].strip()) and filing["rcept_dt"] <= listing
    ]
    prospectus = max(prospectuses, key=lambda filing: filing["rcept_no"], default=None)
    after = prospectus["rcept_no"] if prospectus else ""
    reports = [
        filing for filing in filings
        if _RESULT_REPORT.match(filing["report_nm"].strip()) and filing["rcept_no"] > after
    ]
    report = max(reports, key=lambda filing: filing["rcept_no"], default=None)
    return prospectus, report


def fetch_document(client: CachedHttpClient, rcept_no: str) -> str:
    response = dart_request(client, "document.xml", {"rcept_no": rcept_no})
    if not response.ok or response.body is None:
        raise RuntimeError(f"document.xml 실패 {rcept_no}: {response.status} {response.error}")
    return read_document_zip(response.body)


def collect_one(
    client: CachedHttpClient,
    corp_codes: dict[str, str],
    row: dict[str, str],
    demand_rows: list[dict[str, object]],
    financial_rows: list[dict[str, object]],
) -> FilingResult:
    result = FilingResult(row["stock_code"], row["name"], row["listing_date"])
    result.corp_code = corp_codes.get(row["stock_code"], "")
    if not result.corp_code:
        result.issues.append("corp_code 없음")
        return result

    listing_date = date.fromisoformat(row["listing_date"])
    filings = list_filings(
        client,
        result.corp_code,
        listing_date - timedelta(days=LOOKBACK_DAYS),
        listing_date + timedelta(days=LOOKAHEAD_DAYS),
    )
    prospectus, report = select_filings(filings, listing_date)
    if report is not None:
        result.result_rcept_no = report["rcept_no"]
        try:
            fetch_document(client, report["rcept_no"])
        except RuntimeError as exc:
            result.issues.append(str(exc))
    else:
        result.issues.append("실적보고서 없음")
    if prospectus is None:
        result.issues.append("투자설명서 없음")
        return result

    # 최종 투자설명서 원문이 DART에 없으면(014) 직전 투자설명서로 대체한다
    document = None
    remaining = list(filings)
    while prospectus is not None:
        result.prospectus_rcept_no = prospectus["rcept_no"]
        result.prospectus_nm = prospectus["report_nm"].strip()
        try:
            document = fetch_document(client, result.prospectus_rcept_no)
            break
        except RuntimeError as exc:
            result.issues.append(str(exc))
            remaining = [filing for filing in remaining if filing["rcept_no"] != prospectus["rcept_no"]]
            prospectus, _ = select_filings(remaining, listing_date)
    if document is None:
        return result

    keys = {"stock_code": result.stock_code, "rcept_no": result.prospectus_rcept_no}
    try:
        groups = extract_demand_forecast(document)
    except Exception as exc:  # 양식 차이로 인한 파서 오류도 종목별로 기록하고 계속 진행한다
        groups = []
        result.issues.append(f"수요예측 파서 오류: {type(exc).__name__}: {exc}")
    result.demand_groups = len(groups)
    total = next((group for group in groups if group.name == "합계"), None)
    members = [group for group in groups if group.name != "합계"]
    if total is not None:
        result.demand_total_count, result.demand_total_shares, result.demand_total_ratio = (
            total.count, total.shares, total.ratio
        )
        # 합계 셀이 원문 오타('1,306,067,33')로 값 없음이면 그룹 합산으로 채운다(그룹 합 = 합계가 594/601건에서 일치)
        if members and math.isnan(total.shares) and not any(math.isnan(group.shares) for group in members):
            result.demand_total_shares = sum(group.shares for group in members)
            result.issues.append("수요예측 합계 수량 값 없음(그룹 합산)")
        if members and math.isnan(total.count) and not any(math.isnan(group.count) for group in members):
            result.demand_total_count = sum(group.count for group in members)
            result.issues.append("수요예측 합계 건수 값 없음(그룹 합산)")
    elif groups:
        # 합계 행 없이 국내·해외 등 그룹만 있는 표: 건수·수량은 합산, 경쟁률은 그룹 값이 모두 같을 때만 사용
        ratios = {group.ratio for group in groups if not math.isnan(group.ratio)}
        result.demand_total_count = sum(group.count for group in groups)
        result.demand_total_shares = sum(group.shares for group in groups)
        result.demand_total_ratio = ratios.pop() if len(ratios) == 1 else math.nan
        result.issues.append("수요예측 합계 행 없음(그룹 합산)")
    else:
        result.issues.append("수요예측 추출 없음")
    demand_rows.extend({**keys, **asdict(group)} for group in groups)

    try:
        records = extract_summary_financials(document)
    except Exception as exc:
        records = []
        result.issues.append(f"재무 파서 오류: {type(exc).__name__}: {exc}")
    result.financial_records = len(records)
    if not records:
        result.issues.append("요약재무 추출 없음")
    financial_rows.extend({**keys, **asdict(record)} for record in records)
    return result


def _write(path: Path, rows: list[dict[str, object]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str]) -> None:
    limit = int(argv[0]) if argv else None
    with (INTERIM / "ipo_universe.csv").open(encoding="utf-8-sig") as file:
        universe = list(csv.DictReader(file))[:limit]

    client = CachedHttpClient()
    corp_codes = load_corp_codes(client)
    results: list[FilingResult] = []
    demand_rows: list[dict[str, object]] = []
    financial_rows: list[dict[str, object]] = []
    for index, row in enumerate(universe, start=1):
        result = collect_one(client, corp_codes, row, demand_rows, financial_rows)
        results.append(result)
        if result.issues:
            print(f"[{index}/{len(universe)}] {result.name} {result.listing_date}: {'; '.join(result.issues)}", flush=True)
        elif index % 50 == 0:
            print(f"[{index}/{len(universe)}] 진행 중", flush=True)

    summary = [{**asdict(result), "issues": "; ".join(result.issues)} for result in results]
    _write(INTERIM / "dart_filings.csv", summary, list(summary[0]))
    _write(INTERIM / "dart_demand_forecast.csv", demand_rows,
           ["stock_code", "rcept_no", "name", "count", "shares", "ratio"])
    _write(INTERIM / "dart_summary_financials.csv", financial_rows,
           ["stock_code", "rcept_no", "table_index", "basis", "item", "period", "value", "raw", "unit"])
    ok = sum(not result.issues for result in results)
    print(f"완료: {len(results)}건 중 문제 없음 {ok}건, 문제 있음 {len(results) - ok}건")


if __name__ == "__main__":
    main(sys.argv[1:])
