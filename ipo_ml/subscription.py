"""증권발행실적보고서의 청약 및 배정현황으로 일반청약 경쟁률과 기관 배정 비율을 만든다.

  retail_subscription_ratio  일반청약자 청약수량 / 일반청약자 최초 배정수량
  institution_allocation     기관투자자 최초 배정수량 / 공모주식수(최초 배정 합계)
                             (최종 배정은 일반청약 미달분이 기관에 재배정되어 달라지므로 최초 배정을 쓴다)

실적보고서 양식
- 분리형(2017년 무렵~): '기관투자자'와 '일반투자자' 행이 따로 있다. 그대로 계산한다.
- 합산형(2010~2018년): '일반청약(자)·일반공모' 한 행에 기관과 개인이 합쳐져 있다. 기관은 수요예측으로 배정받은
  수량만큼만 청약하므로, 개인 청약수량 = 합산 청약수량 - 기관 배정수량이다. 기관·개인 배정수량은 최종 투자설명서의
  배정 표(행: 일반청약자·기관투자자)에서, 두 행의 합이 실적보고서 합산 행의 최초 배정수량과 같은 표를 골라 쓴다.
  예: 신송홀딩스(2013) (391,305,014 - 2,129,194) / 709,732 = 548.34 (38커뮤니케이션 청약경쟁률 548.34:1과 일치)

원문 숫자 검증: 청약금액 / (청약수량 x 공모가)는 증거금률 범위여야 한다. 금액을 원·천원·백만원으로 적은 보고서가
있고 증거금률도 공모마다 달라(개인 30~100%, 기관 100%), 단위 차이를 허용해 0.1~1.1 안에 드는지만 본다.
어느 단위로도 맞지 않으면 청약수량(또는 금액) 오타로 보고 결측(amount_mismatch).
예: 에코마케팅(2016) 청약수량 '9,334,350,460', 이지스(2025) 청약수량이 배정수량과 같게 적힘.

실행: python -m ipo_ml.subscription  (build_sample 이후, 원문은 dart_filings가 받아 둔 캐시를 쓴다)
산출물: data/interim/subscription.csv
"""

from __future__ import annotations

import csv
import math
import re
from collections import Counter
from dataclasses import dataclass

from ipo_ml.cache import PROJECT_ROOT, CachedHttpClient
from ipo_ml.dart_documents import Block, Table, parse_blocks, parse_number
from ipo_ml.dart_filings import fetch_document


INTERIM = PROJECT_ROOT / "data/interim"
_ALLOCATION_HEADING = re.compile(r"청\s*약\s*및\s*배\s*정\s*현\s*황")
_SHARES = re.compile(r"\d{1,3}(?:,\d{3})+|\d+")
# 청약금액 / (청약수량 x 공모가): 증거금률 범위 + 여유. 금액 단위(원·천원·백만원) 차이를 허용한다
DEPOSIT_RATE_RANGE = (0.1, 1.1)
_AMOUNT_SCALES = (1, 1_000, 1_000_000)


def _group(label: str) -> str | None:
    """행 이름 -> institution / retail / esop / total. 인수회사·상장주선인 등 나머지는 None."""
    text = re.sub(r"\s|\*.*|\(.*?\)|주\d\)", "", label)
    if "기관" in text:
        return "institution"
    if "우리사주" in text or "사주조합" in text:
        return "esop"
    if text in {"계", "합계", "총계"}:
        return "total"
    if text.startswith("일반"):
        return "retail"
    return None


def _shares(cell: str) -> float:
    """'709,732주 (20.0%)', '449,739 주', '-' -> 주식수. '-'는 0."""
    text = cell.strip()
    if text in {"-", "－", ""}:
        return 0.0 if text else math.nan
    match = _SHARES.search(text)
    return parse_number(match.group(0)) if match else math.nan


@dataclass
class AllocationRow:
    initial: float
    subscribed: float
    allocated: float
    subscribed_amount: float = math.nan


def _columns(table: Table) -> tuple[int, int, int, int] | None:
    """(최초 배정 수량, 청약 수량, 최종 배정 수량, 청약 금액) 열 위치. 헤더 2행: 그룹명 / 수량·금액 등.
    청약 금액 열이 없으면 -1."""
    if len(table.rows) < 3:
        return None
    groups, names = table.rows[0], table.rows[1]
    found = {}
    for column, (group, name) in enumerate(zip(groups, names)):
        group, name = re.sub(r"\s", "", group), re.sub(r"\s", "", name)
        if name == "금액" and "청약" in group and "최초" not in group:
            found.setdefault("amount", column)
        if name != "수량":
            continue
        if "최초" in group:
            found.setdefault("initial", column)
        elif "청약" in group:
            found.setdefault("subscribed", column)
        elif "배정" in group:
            found.setdefault("allocated", column)
    if not {"initial", "subscribed", "allocated"} <= found.keys():
        return None
    return found["initial"], found["subscribed"], found["allocated"], found.get("amount", -1)


def extract_allocation(document: str) -> dict[str, AllocationRow] | None:
    """실적보고서 청약 및 배정현황 표 -> {그룹: 행}. 같은 그룹 행이 여럿이면 더한다."""
    blocks = parse_blocks(document)
    for index, block in enumerate(blocks):
        if block.kind == "table" or not _ALLOCATION_HEADING.search(block.text):
            continue
        for following in blocks[index + 1:index + 5]:
            if following.kind != "table" or following.table is None:
                continue
            columns = _columns(following.table)
            if columns is None:
                continue
            rows: dict[str, AllocationRow] = {}
            for row in following.table.rows[2:]:
                group = _group(row[0]) if row else None
                if group is None:
                    continue
                values = [parse_number(row[c]) if 0 <= c < len(row) and row[c].strip() not in {"-", "－"}
                          else (0.0 if c >= 0 else math.nan) for c in columns]
                if group in rows:
                    previous = rows[group]
                    values = [a + b for a, b in zip((previous.initial, previous.subscribed, previous.allocated,
                                                     previous.subscribed_amount), values)]
                rows[group] = AllocationRow(*values)
            return rows
        return None
    return None


def prospectus_split(document: str, combined_initial: float) -> tuple[float, float] | None:
    """최종 투자설명서 배정 표에서 (개인, 기관) 배정수량. 두 행의 합이 combined_initial과 같은 표만 쓴다."""
    for block in parse_blocks(document):
        if block.kind != "table" or block.table is None:
            continue
        retail = institution = math.nan
        for row in block.table.rows:
            if len(row) < 2:
                continue
            group = _group(row[0])
            if group == "retail" and math.isnan(retail):
                retail = _shares(row[1])
            elif group == "institution" and math.isnan(institution):
                institution = _shares(row[1])
        if retail > 0 and institution > 0 and abs(retail + institution - combined_initial) <= 1:
            return retail, institution
    return None


def subscription_measures(
    rows: dict[str, AllocationRow], split: tuple[float, float] | None, offer_price: float = math.nan,
) -> tuple[float, float, str]:
    """(일반청약 경쟁률, 기관 배정 비율, 방식)."""
    total = rows.get("total")
    retail = rows.get("retail")
    if total is None or retail is None or not total.initial > 0:
        return math.nan, math.nan, "table_incomplete"
    # 청약수량 오타 검사(금액 열과 공모가가 있을 때)
    deposit_rate = retail.subscribed_amount / (retail.subscribed * offer_price) if retail.subscribed > 0 else math.nan
    if not math.isnan(deposit_rate) and not any(
        DEPOSIT_RATE_RANGE[0] <= deposit_rate * scale <= DEPOSIT_RATE_RANGE[1] for scale in _AMOUNT_SCALES
    ):
        return math.nan, math.nan, "amount_mismatch"
    institution = rows.get("institution")
    if institution is not None and institution.initial > 0:
        if not retail.initial > 0:
            return math.nan, math.nan, "table_incomplete"
        return retail.subscribed / retail.initial, institution.initial / total.initial, "separate"
    if split is None:
        return math.nan, math.nan, "combined_no_split"
    retail_initial, institution_initial = split
    retail_subscribed = retail.subscribed - institution_initial
    if retail_subscribed <= 0:
        return math.nan, math.nan, "combined_negative"
    return retail_subscribed / retail_initial, institution_initial / total.initial, "combined"


def _read(name: str) -> list[dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def collect_one(client: CachedHttpClient, row: dict[str, str]) -> dict[str, object]:
    result: dict[str, object] = {
        "stock_code": row["stock_code"], "name": row["name"], "listing_date": row["listing_date"],
        "result_rcept_no": row["result_rcept_no"], "method": "",
        "retail_subscription_ratio": "", "institution_allocation": "",
    }
    if not row["result_rcept_no"]:
        result["method"] = "no_report"
        return result
    try:
        rows = extract_allocation(fetch_document(client, row["result_rcept_no"]))
    except RuntimeError:
        rows = None
    if not rows:
        result["method"] = "no_table"
        return result
    split = None
    retail = rows.get("retail")
    if "institution" not in rows and retail is not None:
        split = prospectus_split(fetch_document(client, row["prospectus_rcept_no"]), retail.initial)
    ratio, share, result["method"] = subscription_measures(rows, split, float(row["offer_price"]))
    if not math.isnan(ratio):
        result["retail_subscription_ratio"], result["institution_allocation"] = ratio, share
    return result


def main() -> None:
    sample = _read("ipo_sample.csv")
    client = CachedHttpClient()
    rows = [collect_one(client, row) for row in sample]
    with (INTERIM / "subscription.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    done = [row for row in rows if row["retail_subscription_ratio"] != ""]
    print(f"표본 {len(rows)}건 중 산출 {len(done)}건")
    print("  방식:", dict(Counter(row["method"] for row in rows)))
    by_year: dict[str, list[int]] = {}
    for row in rows:
        counts = by_year.setdefault(str(row["listing_date"])[:4], [0, 0])
        counts[0] += 1
        counts[1] += row["retail_subscription_ratio"] != ""
    print("  연도별(산출/전체):", {year: f"{d}/{t}" for year, (t, d) in sorted(by_year.items())})


if __name__ == "__main__":
    main()
