"""최종 투자설명서의 수요예측 신청가격 분포에서 밴드 상단 이상 신청 비율을 만든다.

  high_price_demand = (밴드 상단 이상 가격 신청수량 + 가격 미제시 신청수량) / 신청수량 합계

가격 미제시는 확정 공모가로 참여한 것으로 간주된다는 공시 문구에 따라 분자에 넣는다. 밴드는 최종 투자설명서의
밴드(수요예측 당시 밴드, price_band의 final_band_high)이고 없으면 최초 밴드를 쓴다.

표 양식
- 가격 구간(2010~2017년 무렵): '67,000원 이상', '61,000원 이상 67,000원 미만', '61,000원 미만', '가격미제시'.
  구간 하한이 밴드 상단 이상이면 분자에 넣는다. 밴드 상단이 구간 안에 걸쳐 나눌 수 없으면 결측(straddle).
- 밴드 기준 구간(2018년 무렵~): '밴드상단초과', '밴드상단', '밴드 상위 75% 초과~100% 이하', …, '밴드하단미만'.
  '상단초과'·'밴드상단'·'상위 75% 초과~100%'를 분자에 넣는다. 2018~2024년 양식은 밴드 상단 가격 신청이
  '상위 75% 초과~100% 이하' 구간에 섞여 있어(2025년 양식은 '밴드상단'을 따로 보여 주며 이 구간의 대부분을 차지)
  이 구간 전체를 상단 신청으로 보는 근사다.
수량 열은 합계 행이 수요예측 총수량과 같은 열을 우선 쓰고, 없으면 헤더에 '수량'이 있는 마지막 열을 쓴다.
검증: 구간 수량의 합 = 합계 행(0.5% 이내). 맞지 않으면 결측(sum_mismatch).

실행: python -m ipo_ml.price_demand  (price_band 이후, 원문은 dart_filings가 받아 둔 캐시를 쓴다)
산출물: data/interim/price_demand.csv
"""

from __future__ import annotations

import csv
import math
import re
from collections import Counter

from ipo_ml.cache import PROJECT_ROOT, CachedHttpClient
from ipo_ml.dart_documents import Block, Table, parse_blocks, parse_number
from ipo_ml.dart_filings import fetch_document


INTERIM = PROJECT_ROOT / "data/interim"
_HEADING = re.compile(r"(신\s*청|참\s*여)\s*가\s*격\s*(별|분\s*포)|가\s*격\s*분\s*포|가\s*격\s*별\s*(수요|참여|신청)")
_TOTALS = {"합계", "계", "총계", "총합계"}
_PRICE = re.compile(r"(\d{1,3}(?:,\d{3})+|\d{3,})\s*원")
SUM_TOLERANCE = 0.005


def _label(row: list[str]) -> str:
    return re.sub(r"\s", "", row[0]) if row else ""


def classify(label: str, band_high: float) -> str:
    """구간 이름 -> high(분자) / low / unpriced / total / straddle / unknown."""
    text = re.sub(r"\s", "", label)
    if text in _TOTALS:
        return "total"
    if "미제시" in text:
        return "unpriced"
    if "밴드" in text or "상단" in text or "하단" in text or "중간" in text:
        if "상단초과" in text or text in {"밴드상단", "상단"} or re.search(r"상위75%?초과", text):
            return "high"
        return "low"
    prices = [parse_number(value) for value in _PRICE.findall(label)]
    if not prices:
        return "unknown"
    if len(prices) == 1:
        price = prices[0]
        if re.search(r"미만", text):
            return "low" if price <= band_high else "straddle"
        if re.search(r"이상|초과", text):
            return "high" if price >= band_high else "straddle"
        return "high" if price >= band_high else "low"  # 단일 가격
    low, high = min(prices), max(prices)
    if low >= band_high:
        return "high"
    if high <= band_high:
        return "low"
    return "straddle"


def _shares_column(table: Table, demand_total: float) -> int | None:
    total = next((row for row in table.rows if _label(row) in _TOTALS), None)
    if total is not None and demand_total > 0:
        for column in range(len(total) - 1, 0, -1):
            if abs(parse_number(total[column]) - demand_total) <= max(1.0, demand_total * 0.001):
                return column
    first_data = next((i for i, row in enumerate(table.rows) if i > 0 and any(
        parse_number(cell) > 0 for cell in row[1:])), 1)
    width = max(len(row) for row in table.rows)
    headers = [" ".join(row[c] for row in table.rows[:first_data] if c < len(row)) for c in range(width)]
    columns = [c for c, header in enumerate(headers) if c > 0 and re.search(r"수\s*량", header) and "비" not in header]
    return columns[-1] if columns else None


def _quantity(row: list[str], column: int) -> float:
    if column >= len(row):
        return math.nan
    cell = row[column].strip()
    return 0.0 if cell in {"-", "－", ""} else parse_number(cell)


def _distribution_table(blocks: list[Block]) -> Table | None:
    for index, block in enumerate(blocks):
        if block.kind == "table" or len(block.text) > 300 or not _HEADING.search(block.text):
            continue
        for following in blocks[index + 1:index + 4]:
            if following.kind == "table" and following.table is not None and len(following.table.rows) > 2:
                return following.table
    return None


def high_price_demand(document: str, band_high: float, demand_total: float) -> tuple[float, str]:
    """(밴드 상단 이상 + 미제시 비율, 결과). 값을 못 정하면 NaN과 사유."""
    table = _distribution_table(parse_blocks(document))
    if table is None:
        return math.nan, "no_table"
    column = _shares_column(table, demand_total)
    if column is None:
        return math.nan, "no_column"
    numerator = buckets = 0.0
    total = math.nan
    for row in table.rows:
        if not row or not row[0].strip():
            continue
        kind = classify(row[0], band_high)
        if kind == "unknown":
            continue  # 헤더 행
        value = _quantity(row, column)
        if kind == "total":
            total = value if math.isnan(total) else total
            continue
        if kind == "straddle":
            return math.nan, "straddle"
        if math.isnan(value):
            return math.nan, "value_missing"
        buckets += value
        if kind in {"high", "unpriced"}:
            numerator += value
    if not total > 0:
        total = buckets
        check = "no_total_row"
    elif abs(buckets - total) > total * SUM_TOLERANCE:
        return math.nan, "sum_mismatch"
    else:
        check = "ok"
    return (numerator / total if total > 0 else math.nan), check


def _read(name: str) -> list[dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def main() -> None:
    sample = _read("ipo_sample.csv")
    bands = {row["stock_code"]: row for row in _read("price_band.csv")}
    client = CachedHttpClient()
    rows = []
    for row in sample:
        band = bands[row["stock_code"]]
        band_high = float(band["final_band_high"] or band["band_high"])
        value, check = high_price_demand(
            fetch_document(client, row["prospectus_rcept_no"]), band_high, float(row["demand_total_shares"]))
        rows.append({
            "stock_code": row["stock_code"], "name": row["name"], "listing_date": row["listing_date"],
            "band_high": band_high, "high_price_demand": "" if math.isnan(value) else value, "check": check,
        })
    with (INTERIM / "price_demand.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"표본 {len(rows)}건 중 산출 {sum(row['high_price_demand'] != '' for row in rows)}건")
    print("  결과:", dict(Counter(row["check"] for row in rows)))


if __name__ == "__main__":
    main()
