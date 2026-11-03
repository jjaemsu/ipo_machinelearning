"""최종 투자설명서의 의무보유 확약 신청내역에서 확약률을 만든다.

정의(신청 기준, 38커뮤니케이션 '의무보유확약' 비율과 같은 기준):
  lockup_ratio = 의무보유를 확약한 수요예측 신청수량 / 수요예측 총 신청수량
분모는 수요예측 참여내역 합계 수량(dart_filings의 demand_total_shares)이다.
확약 표는 2014년 무렵부터 공시되고, 그 이전 투자설명서에는 확약 절차 설명만 있어 결측이다(lockup_disclosed = 0).

표 양식
- 2014~2021: '의무보유확약 신청내역'·'의무보유 확약 기관수' 표. 행이 '15일 확약'·'1개월'·'2주일' 등 확약기간이고
  신청수량 열이 하나다(미확약 행이 없는 경우가 많다).
- 2021~: '의무보유 확약기간별 수요예측 참여 내역' 표. 투자자 그룹별 건수·수량 열과 미확약·합계 행이 있고,
  열이 많으면 표가 둘로 나뉜다(마지막 표의 마지막 수량 열이 전체 합계).
수량 열은 합계 행 값이 수요예측 총수량과 같은 열을 우선 쓰고, 없으면 헤더에 '수량'이 있는 마지막 열을 쓴다.

확약 수량 후보와 선택(원문 셀 오타·누락 대응)
- 후보: 확약기간 행의 합, 확약 '합계' 행(미확약 행이 없을 때), '합계 - 미확약'(미확약 행이 있을 때)
- 원문의 '총 신청수량 대비 비율' 행에서 수량 열 위치의 비율을 읽어, 그 비율과 맞는 후보를 쓴다.
  원문 비율은 공시마다 분모(가격 미제시 포함 여부 등)가 조금씩 달라 2%p와 원문 비율의 25% 중 작은 값까지 차이를 허용하고 계산값을 쓴다.
  어느 후보도 2%p 안에 들지 않으면 결측(reported_mismatch)이다.
- 원문 비율이 없으면 확약기간 행의 합을 쓰고, 미확약·합계 행으로 맞는지 확인한다.
- 신청수량이 아니라 기관 수만 있는 표, 배정수량 표, 확약기간 행이 중복된 표는 결측이다.

실행: python -m ipo_ml.lockup  (build_sample 이후, 원문은 dart_filings가 받아 둔 캐시를 쓴다)
산출물: data/interim/lockup.csv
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
# '(다) 의무보유확약 신청내역', '③ 의무보유 확약 기관수', '(다) 의무보유 확약기간별 수요예측 참여 내역'
_HEADING = re.compile(r"의\s*무\s*보\s*유\s*확\s*약[^.]{0,30}?(신\s*청|기\s*관|참\s*여|내\s*역)")
# '15일 확약', '6 개월 확약', '6개월확약', '2주일 확약', '30일', '3개월' (공백은 지우고 비교)
_COMMITTED = re.compile(r"^(\d+)(일|주일|주|개월)(이상)?(확약)?$")
_TOTALS = {"합계", "총합계", "계", "총계"}
_RATIO_ROW = re.compile(r"비\s*율|대비|%")
_PERCENT = re.compile(r"^(\d+(?:\.\d+)?)\s*%?$")
_MONTHS = {"일": 1 / 30, "주일": 7 / 30, "주": 7 / 30, "개월": 1}
# 계산값과 원문 비율의 허용 차이(%p): 반올림 일치 / 공시별 분모 차이까지 허용
_EXACT_TOLERANCE = 0.1
_REPORTED_TOLERANCE = 2.0
_REPORTED_RELATIVE = 0.25
# 합계-미확약과 확약기간 행 합의 상대 차이 허용(원문 셀 한두 개 오타)
_ROW_SUM_TOLERANCE = 0.01


@dataclass
class LockupTable:
    column_rule: str = ""  # demand_total / header / unknown / count_only / allotment / duplicate_rows
    row_sum: float = math.nan  # 확약기간 행의 합
    long_sum: float = math.nan  # 3개월 이상 확약 행의 합
    uncommitted: float = math.nan  # 미확약 행
    has_uncommitted_row: bool = False
    total: float = math.nan  # 합계 행
    reported_pct: float = math.nan  # 원문 비율(수량 열 위치)
    reported_pcts: tuple[float, ...] = ()  # 비율 행의 모든 값(수량 열 위치에 값이 없을 때 참고)


def _label(row: list[str]) -> str:
    return re.sub(r"\s", "", row[0]) if row else ""


def _quantity(cell: str) -> float:
    """확약 표의 '-'는 0주다. 빈칸과 숫자로 읽을 수 없는 셀은 NaN."""
    if cell.strip() in {"-", "－", "—"}:
        return 0.0
    return parse_number(cell) if cell.strip() else math.nan


def _percent(cell: str) -> float:
    match = _PERCENT.match(cell.strip())
    return float(match.group(1)) if match else math.nan


def _lockup_tables(blocks: list[Block], index: int) -> list[Table]:
    """제목 뒤에 이어지는 표들(단위 표·각주 표 포함). 본문 문단이 나오면 끝난다."""
    tables = []
    for block in blocks[index + 1:]:
        if block.kind == "table" and block.table is not None:
            tables.append(block.table)
        elif block.kind == "title" or len(block.text) > 40 or tables:
            break
    return [table for table in tables if any(_COMMITTED.match(_label(row)) for row in table.rows)]


def _headers(table: Table) -> list[str]:
    first_data = next(i for i, row in enumerate(table.rows) if _COMMITTED.match(_label(row)))
    width = max(len(row) for row in table.rows)
    return [" ".join(row[column] for row in table.rows[:first_data] if column < len(row)) for column in range(width)]


def _shares_column(tables: list[Table], demand_total: float) -> tuple[Table, int, str]:
    for table in reversed(tables):
        total = next((row for row in table.rows if _label(row) in _TOTALS), None)
        if total is None or not demand_total > 0:
            continue
        for column in range(len(total) - 1, 0, -1):
            if abs(_quantity(total[column]) - demand_total) <= max(1.0, demand_total * 0.001):
                return table, column, "demand_total"
    table = tables[0]
    headers = _headers(table)
    columns = [column for column, header in enumerate(headers) if column > 0 and re.search(r"수\s*[량랑]", header)]
    if columns:
        rule = "allotment" if re.search(r"배\s*정", headers[columns[-1]]) else "header"
        return table, columns[-1], rule
    return table, -1, "count_only" if any(re.search(r"기\s*관|건\s*수", header) for header in headers) else "unknown"


def extract_lockup(document: str, demand_total: float) -> LockupTable | None:
    """확약 표의 수량들. 확약 표가 없으면 None."""
    blocks = parse_blocks(document)
    for index, block in enumerate(blocks):
        if block.kind == "table" or len(block.text) > 400 or not _HEADING.search(block.text):
            continue
        tables = _lockup_tables(blocks, index)
        if not tables:
            continue
        result = LockupTable()
        table, column, result.column_rule = _shares_column(tables, demand_total)
        result.reported_pcts = tuple(
            value for t in tables for row in t.rows if row and _RATIO_ROW.search(row[0])
            for value in map(_percent, row[1:]) if not math.isnan(value)
        )
        if column < 0:
            return result
        labels = [_label(row) for row in table.rows if _COMMITTED.match(_label(row))]
        if len(labels) != len(set(labels)):
            result.column_rule = "duplicate_rows"
            return result
        cell = lambda row: _quantity(row[column]) if column < len(row) else math.nan  # noqa: E731
        row_sum = long_sum = 0.0
        for row in table.rows:
            label = _label(row)
            match = _COMMITTED.match(label)
            if match:
                # 확약기간 행의 빈칸은 해당 확약 없음('-')과 같다
                value = 0.0 if column < len(row) and not row[column].strip() else cell(row)
                row_sum += value
                if int(match.group(1)) * _MONTHS[match.group(2)] >= 3 - 1e-9:
                    long_sum += value
            elif label == "미확약":
                result.has_uncommitted_row = True
                result.uncommitted = cell(row)
            elif label in _TOTALS and math.isnan(result.total):
                result.total = cell(row)
            elif _RATIO_ROW.search(row[0] if row else "") and column < len(row):
                result.reported_pct = _percent(row[column])
        result.row_sum, result.long_sum = row_sum, long_sum
        # 원문 값이 건수인 표(헤더는 '신청수량'인데 값이 '3', '24'): 수요예측 총수량에 비해 지나치게 작다
        if 0 < row_sum < 1000 and demand_total > 1e6:
            result.column_rule = "count_only"
        return result
    return None


def resolve(lockup: LockupTable, demand_total: float) -> tuple[float, float, str]:
    """(확약 수량, 3개월 이상 확약 수량, 검증 결과). 값을 정할 수 없으면 수량이 NaN."""
    if lockup.column_rule not in {"demand_total", "header"}:
        return math.nan, math.nan, lockup.column_rule
    candidates = [("row_sum", lockup.row_sum, lockup.long_sum)]
    if lockup.has_uncommitted_row:
        # 합계 셀이 '-'(0)이거나 미확약보다 작으면 합계 - 미확약은 쓸 수 없다
        if lockup.total > 0 and lockup.uncommitted <= lockup.total:
            candidates.append(("total_minus_uncommitted", lockup.total - lockup.uncommitted, math.nan))
    elif not math.isnan(lockup.total):
        candidates.append(("total_row", lockup.total, math.nan))
    candidates = [(name, value, long) for name, value, long in candidates if not math.isnan(value)]
    if not candidates:
        return math.nan, math.nan, "value_missing"

    reported = lockup.reported_pct
    if math.isnan(reported) and lockup.reported_pcts:
        reported = math.nan if len(set(lockup.reported_pcts)) > 1 else lockup.reported_pcts[0]
    if not math.isnan(reported):
        pct = lambda value: value / demand_total * 100  # noqa: E731
        # 원문 비율이 미확약 비율(예: '100%')인 표
        if not math.isnan(lockup.uncommitted) and abs(pct(lockup.uncommitted) - reported) <= _EXACT_TOLERANCE:
            return lockup.row_sum, lockup.long_sum, "reported_match"
        # 분모 차이 허용은 2%p와 원문 비율의 25% 중 작은 값(작은 비율에서 0.02%와 0.36%를 같다고 보지 않는다)
        close = min(_REPORTED_TOLERANCE, reported * _REPORTED_RELATIVE)
        for tolerance, check in ((_EXACT_TOLERANCE, "reported_match"), (close, "reported_close")):
            for name, value, long in candidates:
                if abs(pct(value) - reported) <= max(tolerance, _EXACT_TOLERANCE):
                    return value, long, check if name == "row_sum" else f"{check}_{name}"
        return math.nan, math.nan, "reported_mismatch"

    row_sum = lockup.row_sum
    if math.isnan(row_sum):
        return math.nan, math.nan, "value_missing"
    # 확약 + 미확약 = 수요예측 총수량이면 합계 행 없이도 맞다(미확약 행이 합계 뒤에 오는 표 등)
    if not math.isnan(lockup.uncommitted) and abs(row_sum + lockup.uncommitted - demand_total) <= max(1.0, demand_total * 0.0001):
        return row_sum, lockup.long_sum, "table_total_match"
    if len(candidates) > 1:
        other = candidates[1][1]
        if abs(row_sum - other) <= max(1.0, demand_total * 0.0001):
            return row_sum, lockup.long_sum, "table_total_match"
        if candidates[1][0] == "total_minus_uncommitted" and abs(row_sum - other) <= other * _ROW_SUM_TOLERANCE:
            return other, lockup.long_sum, "table_total_close"
        if candidates[1][0] == "total_minus_uncommitted":
            # 넓은 표에서 확약기간 행의 합계 셀이 비어 있는 경우: 합계-미확약을 쓰고 기간별 값은 믿지 않는다
            return other, math.nan, "row_sum_mismatch_total_minus_uncommitted"
        return math.nan, math.nan, "table_total_mismatch"
    return row_sum, lockup.long_sum, "unverified"


def _read(name: str) -> list[dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def collect_one(client: CachedHttpClient, row: dict[str, str]) -> dict[str, object]:
    demand_total = float(row["demand_total_shares"])
    result: dict[str, object] = {
        "stock_code": row["stock_code"], "name": row["name"], "listing_date": row["listing_date"],
        "prospectus_rcept_no": row["prospectus_rcept_no"], "demand_total_shares": demand_total,
        "lockup_disclosed": 0, "committed_shares": "", "long_committed_shares": "", "lockup_ratio": "",
        "lockup_3m_plus_ratio": "", "reported_pct": "", "column_rule": "", "lockup_check": "",
    }
    lockup = extract_lockup(fetch_document(client, row["prospectus_rcept_no"]), demand_total)
    if lockup is None:
        return result
    result["lockup_disclosed"] = 1
    result["column_rule"] = lockup.column_rule
    result["reported_pct"] = "" if math.isnan(lockup.reported_pct) else lockup.reported_pct
    committed, long, result["lockup_check"] = resolve(lockup, demand_total)
    if not math.isnan(committed):
        result["committed_shares"], result["lockup_ratio"] = committed, committed / demand_total
    if not math.isnan(long):
        result["long_committed_shares"], result["lockup_3m_plus_ratio"] = long, long / demand_total
    return result


def main() -> None:
    sample = _read("ipo_sample.csv")
    client = CachedHttpClient()
    rows = [collect_one(client, row) for row in sample]
    with (INTERIM / "lockup.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    by_year: dict[str, list[int]] = {}
    for row in rows:
        counts = by_year.setdefault(str(row["listing_date"])[:4], [0, 0, 0])
        counts[0] += 1
        counts[1] += int(row["lockup_disclosed"])
        counts[2] += row["lockup_ratio"] != ""
    print(f"표본 {len(rows)}건 중 확약 표 {sum(int(row['lockup_disclosed']) for row in rows)}건, "
          f"확약률 산출 {sum(row['lockup_ratio'] != '' for row in rows)}건")
    print("  연도별(산출/표 있음/전체):", {year: "/".join(map(str, (done, shown, total)))
                                    for year, (total, shown, done) in sorted(by_year.items())})
    print("  검증:", dict(Counter(row["lockup_check"] for row in rows if row["lockup_disclosed"])))


if __name__ == "__main__":
    main()
