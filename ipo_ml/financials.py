"""투자설명서 요약재무(dart_summary_financials.csv)를 표준화하고 IPO당 1행의 재무 변수를 만든다.

모든 값은 상장 전 마지막 투자설명서의 요약재무정보에서 온다(상장 후 정보 없음). 열 선택 규칙:
- 기준: 연결·별도 중 연간 손익이 있고 최신 재무상태표 시점이 더 최근인 기준(같으면 연간 손익이 더 최근인 기준,
  그것도 같으면 연결).
  한 IPO 안에서는 한 기준만 쓴다.
- 분할 신설 등으로 한 회계연도가 두 기간(예: 1~11월 + 12월)으로 나뉘면 이어지는 두 기간의 합(12개월)을
  그 연도의 연간 손익으로 본다(fy_combined=1).
- 시점 값(자산·부채·자본 등 재무상태표 항목): 투자설명서의 가장 최근 시점(반기말·분기말 포함). 접두어 bs_
- 기간 값(매출·영업이익·순이익 등 손익 항목): 마지막 연간(12개월) 회계연도 t-1. 접두어 fy_
  반기·분기 실적은 기간 길이가 회사마다 달라(3·6·9개월) 회사 간 비교가 안 되므로 쓰지 않는다.
- 성장률: 연간끼리(t-1 / t-2). ROA는 같은 연도끼리(t-1 순이익 / t-1 연말 자산).
- 같은 기준·기간·항목이 여러 표에 있으면 요약재무 구간에서 먼저 나온 본 표(table_index 최소)를 쓴다.
  뒤 표는 K-GAAP 비교표, 회계기준 전환 조정표, 피합병법인 표 등이다.
- 재무 항등식 검증 플래그(validation_flags.csv)가 붙은 기간의 재무상태표 값은 원문 오타이므로 결측으로 둔다.
- 원문에 단위가 없는 종목은 자산총계 / 공모금액 비율이 다른 종목 분포 안에 드는 단위가 하나뿐일 때만
  그 단위를 쓰고 unit_inferred=1로 표시한다. 하나로 정해지지 않으면 결측이다.
- 원문 단위로 자산총계 / 공모금액이 불가능한 범위(0.01배 미만, 1,000배 초과)이면 정상 분포에 드는 단위가 하나일 때
  그 단위로 고친다(unit_inferred=1).
- 결산월이 아닌 달의 '기말' 표기(범위 '~' 없음)는 중간기로 바꾸고, 결산 다음 날의 기초 잔액은 버린다.
- 부호는 원문 숫자를 따른다. 항목명의 '손실'로 부호를 바꾸지 않는다(원문 항목명이 값과 안 맞는 경우가 있다).

실행: python -m ipo_ml.financials  (dart_filings·build_sample 이후)
산출물(data/interim/):
  financials_standardized.csv  표준 항목·회계연도·기간 구분이 붙은 긴 형식
  ipo_financial_features.csv   IPO당 1행 재무 변수
"""

from __future__ import annotations

import csv
import math
import re
import statistics
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, replace

from ipo_ml.cache import PROJECT_ROOT
from ipo_ml.dart_documents import parse_number


INTERIM = PROJECT_ROOT / "data/interim"

# 표준 항목: (코드, 원문 항목명 정규식). 항목명은 dart_documents에서 공백·번호를 지운 형태이고,
# 여기서 괄호 부분을 한 번 더 지운 뒤 맞춘다: '당(분)기순이익'·'당기(분기)순이익' -> '당기순이익',
# '영업이익(손실)' -> '영업이익', '이익잉여금(결손금)' -> '이익잉여금', '매출액(영업수익)' -> '매출액'.
# 지배기업 귀속 순이익('지배회사지분순이익')과 계속사업이익은 총 순이익이 아니므로 매핑하지 않는다.
ITEM_PATTERNS: tuple[tuple[str, str], ...] = (
    ("total_assets", r"자산(총계|합계|총액)"),
    ("total_liabilities", r"부채(총계|합계|총액)"),
    ("total_equity", r"자본(총계|합계|총액)"),
    ("current_assets", r"유동자산(합계)?"),
    ("noncurrent_assets", r"비유동자산(합계)?"),
    ("current_liabilities", r"유동부채(합계)?"),
    ("noncurrent_liabilities", r"비유동부채(합계)?"),
    ("capital_stock", r"자본금"),
    ("retained_earnings", r"(연결)?(이익잉여금|결손금|미처리결손금)"),
    ("revenue", r"(매출액|매출|영업수익|수익)"),
    ("operating_income", r"영업(이익|손실|손익)"),
    ("pretax_income", r"법인세(비용)?차감전(계속영업|계속사업)?(순)?(이익|손실|손익)"),
    ("net_income", r"(연결)?(총)?(당|분|반)?기?순(이익|손실|손익)"),
)
_ITEM_REGEX = tuple((code, re.compile(f"^{pattern}$")) for code, pattern in ITEM_PATTERNS)
_ITEM_PARENTHESES = re.compile(r"\([^)]*\)|［|］|\[|\]")
STOCK_ITEMS = ("total_assets", "total_liabilities", "total_equity", "current_assets", "noncurrent_assets",
               "current_liabilities", "noncurrent_liabilities", "capital_stock", "retained_earnings")
FLOW_ITEMS = ("revenue", "operating_income", "pretax_income", "net_income")

_YEAR = re.compile(r"(?<!\d)(19[89]\d|20[0-3]\d)(?!\d)")
_KI = re.compile(r"제\s*(\d{1,3})\s*(?:\([^)]*\)\s*)?(?:기|반\s*기|분\s*기)")
_MONTH = re.compile(r"(?<!\d)(\d{1,2})\s*월")
_DOTTED_DATE = re.compile(r"(?<!\d)(19[89]\d|20[0-3]\d)\s*[.\-/]\s*(\d{1,2})(?:\s*[.\-/]\s*\d{1,2})?")
_RANGE = re.compile(r"[~∼～]|부터")
# 중간기간 표기: '1분기', '1/4분기', '1사분기', '1Q', 'Q1', '반기' -> 누적 개월 수(12월 결산 기준)
_QUARTER = re.compile(r"([1-4])\s*(?:/\s*4\s*)?사?\s*분\s*기|(?<![A-Za-z\d])([1-4])\s*Q(?![A-Za-z])|(?<![A-Za-z])Q\s*([1-4])(?!\d)")
_HALF = re.compile(r"반\s*기")
_UNNUMBERED_QUARTER = re.compile(r"분\s*기")
_UNAUDITED = re.compile(r"감사\s*(를\s*)?받지|미감사|감사\s*전")
UNIT_SCALES = {"원": 1, "천원": 1_000, "백만원": 1_000_000, "억원": 100_000_000}


@dataclass(frozen=True)
class Period:
    kind: str  # "annual", "interim", "other"(기초·설립일·조정 열 등, 쓰지 않음)
    fiscal_year: int | None
    end_month: int | None
    months: int | None  # 기간 값의 누적 개월 수 (연간 12)
    audited: int | None  # 1 감사, 0 '감사받지 아니한' 표시, 중간기간은 None


def standard_item(source_item: str) -> str | None:
    key = _ITEM_PARENTHESES.sub("", source_item)
    for code, regex in _ITEM_REGEX:
        if regex.match(key):
            return code
    return None


def ki_year_offsets(periods: list[str]) -> int | None:
    """같은 문서의 '2023년 (제20기)' 같은 열에서 연도 - 기수를 구한다. 기수만 있는 열의 연도를 정할 때 쓴다."""
    offsets = Counter()
    for text in periods:
        years, ki = _YEAR.findall(text), _KI.search(text)
        if len(set(years)) == 1 and ki:
            offsets[int(years[0]) - int(ki.group(1))] += 1
    return offsets.most_common(1)[0][0] if offsets else None


def filing_anchor_offset(periods: list[str], filing_date: str) -> int | None:
    """연도 없이 '제14기 3분기', '제13기'만 있는 문서: 가장 큰 기수의 기말이 투자설명서 제출일 직전이라고 보고
    연도 - 기수를 정한다(12월 결산 가정). 예) 제출 2010-01, 최신 열 '제14기 3분기'(9월) -> 제14기 = 2009년."""
    latest: tuple[int, int] | None = None
    for text in periods:
        ki = _KI.search(text)
        if not ki:
            continue
        period = parse_period(text, ki_offset=0)
        if period.kind == "other" or period.end_month is None:
            continue
        candidate = (int(ki.group(1)), period.end_month)
        latest = max(latest, candidate) if latest else candidate
    if latest is None or len(filing_date) < 6:
        return None
    filing_year, filing_month = int(filing_date[:4]), int(filing_date[4:6])
    ki_number, end_month = latest
    year = filing_year if end_month < filing_month else filing_year - 1
    return year - ki_number


def parse_period(text: str, ki_offset: int | None = None) -> Period:
    variant = re.search(r"\[([^\]]+)\]\s*$", text)
    if re.search(r"기\s*초|설립일|전환일", text) or (variant and re.search(r"조정|3개월|K-?GAAP", variant.group(1))):
        return Period("other", None, None, None, None)
    body = text[:variant.start()] if variant else text

    years = [int(year) for year in _YEAR.findall(body)]
    ki = _KI.search(body)
    fiscal_year = years[-1] if years else (int(ki.group(1)) + ki_offset if ki and ki_offset is not None else None)

    months_found = [int(month) for month in _MONTH.findall(body)]
    months_found += [int(month) for _, month in _DOTTED_DATE.findall(body)]
    months_found = [month for month in months_found if 1 <= month <= 12]
    end_month = months_found[-1] if months_found else None

    quarter = _QUARTER.search(body)
    if quarter:
        quarter_months = 3 * int(next(group for group in quarter.groups() if group))
    elif _HALF.search(body):
        quarter_months = 6
    elif _UNNUMBERED_QUARTER.search(body):
        quarter_months = end_month or -1  # '분기'만 있고 몇 분기인지 모르면 -1(사용 안 함)
    else:
        quarter_months = None
    range_months = None
    if _RANGE.search(body) and len(months_found) >= 2:
        start, end = months_found[0], months_found[-1]
        start_year, end_year = (years[0], years[-1]) if len(years) >= 2 else (0, 0)
        range_months = (end_year - start_year) * 12 + end - start + 1

    if quarter_months is not None:
        if quarter_months == -1:
            return Period("other", fiscal_year, None, None, None)
        kind, months = ("annual", 12) if quarter_months == 12 else ("interim", quarter_months)
        end_month = end_month or months
    elif range_months is not None:
        kind, months = ("annual", 12) if range_months == 12 else ("interim", range_months)
    elif re.search(r"기\s*말", body) or end_month in (None, 12):
        kind, months = "annual", 12
    else:
        # 'YYYY년 6월 말'처럼 연말이 아닌 시점(12월 결산 기준 반기말 등)
        kind, months = "interim", end_month
    if fiscal_year is None:
        return Period("other", None, end_month, months, None)
    if kind == "annual" and end_month is None:
        end_month = 12
    audited = (0 if _UNAUDITED.search(text) else 1) if kind == "annual" else None
    return Period(kind, fiscal_year, end_month, months, audited)


@dataclass
class StandardRecord:
    stock_code: str
    rcept_no: str
    table_index: int
    basis: str
    item: str
    source_item: str
    period: str
    period_kind: str
    fiscal_year: int | None
    end_month: int | None
    months: int | None
    audited: int | None
    value: float
    raw: str
    unit: str
    unit_inferred: int
    year_inferred: int  # 연도 없이 기수만 있어 제출일로 연도를 정한 경우 1


def _read(name: str) -> list[dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def identity_flag_keys(flags: list[dict[str, str]]) -> set[tuple[str, str, str]]:
    """validation_flags의 재무 항등식 플래그 -> (종목코드, 기준, 원문 기간)."""
    keys = set()
    for flag in flags:
        if flag["check"] == "재무 항등식":
            basis, _, rest = flag["detail"].partition(" ")
            keys.add((flag["stock_code"], basis, rest.rsplit(": 자산-부채-자본", 1)[0]))
    return keys


def infer_units(rows: list[dict[str, str]], offer_amounts: dict[str, float]) -> dict[str, str]:
    """단위가 없는 종목: 자산총계 / 공모금액 비율이 단위를 아는 종목 분포(1~99%) 안에 드는 단위가 하나일 때만 정한다."""
    ratios = []
    missing: dict[str, float] = {}
    for row in rows:
        if standard_item(row["item"]) != "total_assets" or not offer_amounts.get(row["stock_code"]):
            continue
        offer = offer_amounts[row["stock_code"]]
        if row["unit"]:
            value = float(row["value"]) if row["value"] not in ("", "nan") else math.nan
            if value > 0:
                ratios.append(math.log10(value / offer))
        elif row["stock_code"] not in missing:
            raw = parse_number(row["raw"])
            if raw > 0:
                missing[row["stock_code"]] = raw
    print(f"  단위 추정: 단위 없는 종목 {len(missing)}개, 기준 분포 {len(ratios)}개")
    if len(ratios) < 20:
        return {}
    ratios.sort()
    low, high = ratios[len(ratios) // 100], ratios[-(len(ratios) // 100) - 1]
    inferred = {}
    for code, raw in missing.items():
        fits = [unit for unit, scale in UNIT_SCALES.items() if low <= math.log10(raw * scale / offer_amounts[code]) <= high]
        if len(fits) == 1:
            inferred[code] = fits[0]
    return inferred


# 원문 단위로 계산한 자산총계 / 공모금액이 이 범위 밖이면 단위 오표기로 본다(정상 표본의 0.1~99.9%는 약 0.08~95배)
IMPOSSIBLE_ASSET_OFFER_RATIO = (0.01, 1000.0)


def correct_units(rows: list[dict[str, str]], offer_amounts: dict[str, float]) -> dict[tuple[str, str], str]:
    """원문 단위가 틀린 표: {(종목코드, 원문 단위): 고친 단위}.

    원문 단위로 자산총계 / 공모금액이 불가능한 범위이고, 다른 단위 중 정상 분포(1~99%) 안에 드는 단위가
    하나뿐일 때만 고친다(코디엠 '원' 표기인데 천원 값, 나노팀 '백만원'으로 읽혔는데 원 값).
    """
    ratios, declared = [], {}
    for row in rows:
        if standard_item(row["item"]) != "total_assets" or not offer_amounts.get(row["stock_code"]) or not row["unit"]:
            continue
        raw = parse_number(row["raw"])
        if not raw > 0:
            continue
        ratio = raw * UNIT_SCALES[row["unit"]] / offer_amounts[row["stock_code"]]
        # 정상 분포는 가능한 범위의 값으로만 만든다(오표기 값이 분포의 끝을 넓히지 않도록)
        if IMPOSSIBLE_ASSET_OFFER_RATIO[0] <= ratio <= IMPOSSIBLE_ASSET_OFFER_RATIO[1]:
            ratios.append(math.log10(ratio))
        declared.setdefault((row["stock_code"], row["unit"]), (raw, ratio))
    if len(ratios) < 20:
        return {}
    ratios.sort()
    low, high = ratios[len(ratios) // 100], ratios[-(len(ratios) // 100) - 1]
    corrections = {}
    for (code, unit), (raw, ratio) in declared.items():
        if IMPOSSIBLE_ASSET_OFFER_RATIO[0] <= ratio <= IMPOSSIBLE_ASSET_OFFER_RATIO[1]:
            continue
        fits = [other for other, scale in UNIT_SCALES.items()
                if other != unit and low <= math.log10(raw * scale / offer_amounts[code]) <= high]
        if len(fits) == 1:
            corrections[(code, unit)] = fits[0]
    return corrections


def reclassify_off_cycle_annuals(records: list[StandardRecord]) -> list[StandardRecord]:
    """결산월과 다른 달에 끝나는 '연간' 기간(기간 범위 '~' 표기 없음)을 바로잡는다.

    '2024년 06월 30일 제9(당)기말'처럼 반기말에 '기말'이 붙어 연간으로 읽힌 열은 중간기(결산월부터 센 개월 수)로,
    '2013.01.01(제5기말)'처럼 결산 다음 날의 기초 잔액은 버린다. 결산월은 그 종목 연간 기간의 최빈 종료월이다.
    결산월을 바꾼 회사의 '2012.4.1~2013.3.31' 같은 범위 표기 연간은 그대로 둔다.
    """
    year_end: dict[str, int] = {}
    by_stock: dict[str, Counter] = defaultdict(Counter)
    for record in records:
        if record.period_kind == "annual" and record.end_month is not None:
            by_stock[record.stock_code][record.end_month] += 1
    for code, counts in by_stock.items():
        year_end[code] = counts.most_common(1)[0][0]
    fixed = []
    for record in records:
        end = year_end.get(record.stock_code)
        if (record.period_kind != "annual" or end is None or record.end_month in (None, end)
                or re.search(r"[~∼～]", record.period)):
            fixed.append(record)
            continue
        months = (record.end_month - end) % 12
        if months == 1 and re.search(r"\.\s*0?1\s*\.\s*0?1\b|1월\s*1일", record.period):
            continue  # 기초 잔액
        fixed.append(replace(record, period_kind="interim", months=months, audited=None))
    return fixed


def standardize(
    rows: list[dict[str, str]],
    flagged: set[tuple[str, str, str]],
    inferred_units: dict[str, str],
    unit_corrections: dict[tuple[str, str], str] | None = None,
) -> list[StandardRecord]:
    unit_corrections = unit_corrections or {}
    periods_by_stock: dict[str, list[str]] = defaultdict(list)
    filing_dates: dict[str, str] = {}
    for row in rows:
        periods_by_stock[row["stock_code"]].append(row["period"])
        filing_dates[row["stock_code"]] = row["rcept_no"][:8]
    offsets, year_inferred = {}, set()
    for code, periods in periods_by_stock.items():
        offsets[code] = ki_year_offsets(periods)
        if offsets[code] is None:
            offsets[code] = filing_anchor_offset(periods, filing_dates[code])
            if offsets[code] is not None:
                year_inferred.add(code)

    records = []
    future_periods: Counter = Counter()
    for row in rows:
        item = standard_item(row["item"])
        if item is None:
            continue
        code = row["stock_code"]
        period = parse_period(row["period"], offsets[code])
        if period.kind == "other":
            continue
        # 투자설명서 제출일보다 뒤에 끝나는 기간은 있을 수 없으므로 파싱 오류로 보고 버린다
        filed = filing_dates[code]
        if period.end_month and (period.fiscal_year, period.end_month) > (int(filed[:4]), int(filed[4:6])):
            future_periods[code] += 1
            continue
        inferred_year = int(code in year_inferred and not _YEAR.search(row["period"]))
        unit, unit_inferred = row["unit"], 0
        value = float(row["value"]) if row["value"] not in ("", "nan") else math.nan
        if not unit and code in inferred_units:
            unit, unit_inferred = inferred_units[code], 1
            value = parse_number(row["raw"]) * UNIT_SCALES[unit]
        elif (code, unit) in unit_corrections:
            unit, unit_inferred = unit_corrections[(code, unit)], 1
            value = parse_number(row["raw"]) * UNIT_SCALES[unit]
        if item in STOCK_ITEMS and (code, row["basis"], row["period"]) in flagged:
            value = math.nan  # 원문 숫자 오타(자산 != 부채 + 자본)
        records.append(StandardRecord(
            stock_code=code, rcept_no=row["rcept_no"], table_index=int(row["table_index"]),
            basis=row["basis"], item=item, source_item=row["item"], period=row["period"],
            period_kind=period.kind, fiscal_year=period.fiscal_year, end_month=period.end_month,
            months=period.months, audited=period.audited, value=value, raw=row["raw"], unit=unit,
            unit_inferred=unit_inferred, year_inferred=inferred_year,
        ))
    if future_periods:
        print(f"  제출일 이후로 파싱된 기간을 버림: {sum(future_periods.values())}건 ({len(future_periods)}종목)")
    records = reclassify_off_cycle_annuals(records)
    # 같은 기준·기간·항목은 먼저 나온 본 표 하나만 남긴다
    records.sort(key=lambda record: (record.stock_code, record.table_index))
    seen, unique = set(), []
    for record in records:
        key = (record.stock_code, record.basis, record.item, record.period_kind,
               record.fiscal_year, record.end_month, record.months)
        if key not in seen:
            seen.add(key)
            unique.append(record)
    return unique


def _ratio(numerator: float, denominator: float, positive_denominator: bool = True) -> float:
    if math.isnan(numerator) or math.isnan(denominator) or denominator == 0:
        return math.nan
    if positive_denominator and denominator < 0:
        return math.nan
    return numerator / denominator


def _start_month(record: StandardRecord) -> int | None:
    if record.end_month is None or record.months is None:
        return None
    return record.end_month - record.months + 1


def annual_flows(records: list[StandardRecord]) -> tuple[dict[tuple[str, int], float], set[int]]:
    """한 기준의 연간 손익 {(항목, 회계연도): 값}과 기간을 합산해 만든 연도.

    연간(12개월) 값이 없는 연도에서, 같은 연도 안에 끊김 없이 이어지고 합이 12개월인 두 기간이 있으면 더한다.
    분할 신설법인의 '설립 전 1~11월 + 제1기 12월'(LG에너지솔루션 2020) 같은 경우다.
    """
    flows: dict[tuple[str, int], float] = {}
    for record in records:
        if record.period_kind == "annual" and record.item in FLOW_ITEMS and record.fiscal_year is not None:
            flows.setdefault((record.item, record.fiscal_year), record.value)
    combined: set[int] = set()
    interim = [record for record in records
               if record.period_kind == "interim" and record.item in FLOW_ITEMS and _start_month(record) is not None]
    for first in interim:
        if (first.item, first.fiscal_year) in flows or _start_month(first) != 1:
            continue
        for second in interim:
            if (second.item == first.item and second.fiscal_year == first.fiscal_year
                    and _start_month(second) == first.end_month + 1 and first.months + second.months == 12):
                flows[(first.item, first.fiscal_year)] = first.value + second.value
                combined.add(first.fiscal_year)
                break
    return flows, combined


def _latest_balance_point(records: list[StandardRecord]) -> tuple[int, int] | None:
    points = [(record.fiscal_year, record.end_month) for record in records
              if record.item == "total_assets" and record.fiscal_year is not None and record.end_month is not None]
    return max(points) if points else None


def choose_basis(records: list[StandardRecord]) -> str:
    """연간 손익이 있는 기준 중 최신 재무상태표 시점이 더 최근인 기준. 같으면 연간 손익 연도가 더 최근인 기준,
    그것도 같으면 연결. (최신 재무상태표만 있고 연간 손익이 없는 기준을 고르면 손익 변수가 모두 빠지므로 제외)

    연결 표는 예전 연도만 있고 별도 표가 상장 직전 분기까지 있는 경우(종속회사를 처분해 연결 대상이
    없어진 회사 등) 연결을 고르면 상장보다 1~2년 오래된 값이 되므로, 최신 정보를 우선한다.
    """
    def key(basis: str) -> tuple:
        chosen = [record for record in records if record.basis == basis]
        flows, _ = annual_flows(chosen)
        return (bool(flows), _latest_balance_point(chosen) or (0, 0), max((year for _, year in flows), default=0),
                basis == "consolidated")
    return max(("consolidated", "separate"), key=key)


# 재무 시점 점검: 투자설명서에는 보통 제출 3~5개월 전 분기·반기말 재무상태표가 실린다
STALE_BALANCE_MONTHS = 7


def freshness(rcept_no: str, bs_point: tuple[int, int] | None, fy: int | None) -> tuple[object, int]:
    """(제출월 - 최신 재무상태표 월, 오래된 재무 플래그).

    플래그 1: 재무상태표가 제출 7개월보다 오래됐거나, 연간 손익 연도가 제출 시점의 마지막 결산연도
    (제출월이 4월 이후면 제출연도-1, 1~3월이면 감사 전이라 제출연도-2)보다 이전. 원문 표기를 못 읽어
    최신 열이 빠진 경우를 잡는다(한계: 12월 결산이 아닌 회사는 기대 연도가 다를 수 있다).
    """
    if len(rcept_no) < 8:
        return "", 0
    year, month = int(rcept_no[:4]), int(rcept_no[4:6])
    age = year * 12 + month - (bs_point[0] * 12 + bs_point[1]) if bs_point else ""
    expected = year - 1 - (month < 4)
    stale = (age != "" and age > STALE_BALANCE_MONTHS) or (fy is not None and fy < expected)
    return age, int(stale)


def build_features(records: list[StandardRecord]) -> list[dict[str, object]]:
    by_stock: dict[str, list[StandardRecord]] = defaultdict(list)
    for record in records:
        if not math.isnan(record.value):
            by_stock[record.stock_code].append(record)

    features = []
    for code, stock_records in by_stock.items():
        basis = choose_basis(stock_records)
        chosen = [record for record in stock_records if record.basis == basis]

        annual = [record for record in chosen if record.period_kind == "annual"]
        flows, combined_years = annual_flows(chosen)
        fy = max((year for _, year in flows), default=None)

        def annual_value(item: str, year: int | None) -> float:
            if item in FLOW_ITEMS:
                return flows.get((item, year), math.nan)
            match = [record for record in annual if record.item == item and record.fiscal_year == year]
            return match[0].value if match else math.nan

        bs_points = sorted(
            {(record.fiscal_year, record.end_month) for record in chosen
             if record.item == "total_assets" and record.end_month is not None},
            reverse=True,
        )
        bs_year, bs_month = bs_points[0] if bs_points else (None, None)

        def bs_value(item: str) -> float:
            match = [record for record in chosen if record.item == item
                     and (record.fiscal_year, record.end_month) == (bs_year, bs_month)]
            return match[0].value if match else math.nan

        fy_audited = next((record.audited for record in annual if record.fiscal_year == fy and record.item in FLOW_ITEMS), None)
        revenue, revenue_prev = annual_value("revenue", fy), annual_value("revenue", fy - 1 if fy else None)
        net_income, operating_income = annual_value("net_income", fy), annual_value("operating_income", fy)
        fy_assets = annual_value("total_assets", fy)
        assets, liabilities, equity = bs_value("total_assets"), bs_value("total_liabilities"), bs_value("total_equity")

        features.append({
            "stock_code": code,
            "fin_basis": basis,
            "bs_period_end": f"{bs_year}-{bs_month:02d}" if bs_year else "",
            "fy_year": fy or "",
            "fy_audited": "" if fy_audited is None else fy_audited,
            "fy_combined": int(fy in combined_years),
            **dict(zip(("bs_age_months", "stale_financials"),
                       freshness(chosen[0].rcept_no, (bs_year, bs_month) if bs_year else None, fy))),
            "unit_inferred": int(any(record.unit_inferred for record in chosen)),
            "year_inferred": int(any(record.year_inferred for record in chosen)),
            "bs_total_assets": assets,
            "bs_total_liabilities": liabilities,
            "bs_total_equity": equity,
            "bs_current_assets": bs_value("current_assets"),
            "bs_current_liabilities": bs_value("current_liabilities"),
            "bs_capital_stock": bs_value("capital_stock"),
            "bs_retained_earnings": bs_value("retained_earnings"),
            "fy_revenue": revenue,
            "fy_operating_income": operating_income,
            "fy_pretax_income": annual_value("pretax_income", fy),
            "fy_net_income": net_income,
            "fy_prev_revenue": revenue_prev,
            "log_bs_total_assets": math.log(assets) if assets > 0 else math.nan,
            "revenue_growth": _ratio(revenue, revenue_prev) - 1 if revenue_prev > 0 else math.nan,
            "debt_to_equity": _ratio(liabilities, equity),
            "current_ratio": _ratio(bs_value("current_assets"), bs_value("current_liabilities")),
            "roa": _ratio(net_income, fy_assets),
            "operating_margin": _ratio(operating_income, revenue),
            "loss_firm": "" if math.isnan(net_income) else int(net_income < 0),
            "negative_equity": "" if math.isnan(equity) else int(equity < 0),
        })
    return features


def _write(name: str, rows: list[dict[str, object]]) -> None:
    with (INTERIM / name).open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    sample = {row["stock_code"]: row for row in _read("ipo_sample.csv")}
    rows = [row for row in _read("dart_summary_financials.csv") if row["stock_code"] in sample]
    offer_amounts = {
        code: float(row["offer_amount_thousand_won"]) * 1000
        for code, row in sample.items() if row["offer_amount_thousand_won"]
    }
    flagged = identity_flag_keys(_read("validation_flags.csv"))
    inferred = infer_units(rows, offer_amounts)
    corrections = correct_units(rows, offer_amounts)
    print(f"  단위 교정: {len(corrections)}개 표 {corrections}")
    records = standardize(rows, flagged, inferred, corrections)
    features = build_features(records)
    features_by_code = {row["stock_code"]: row for row in features}
    ordered = [features_by_code.get(code, {"stock_code": code}) for code in sample]
    columns = list(features[0])
    ordered = [{column: row.get(column, "") for column in columns} for row in ordered]

    _write("financials_standardized.csv", [asdict(record) for record in records])
    _write("ipo_financial_features.csv", ordered)

    # 리포트
    unmapped = Counter(row["item"] for row in rows if standard_item(row["item"]) is None)
    print(f"표본 {len(sample)}건, 재무 변수 산출 {len(features)}건, 단위 추정 {len(inferred)}종목")
    print("  기준:", dict(Counter(row["fin_basis"] for row in features)))
    for column in ("bs_total_assets", "bs_total_equity", "fy_revenue", "fy_operating_income", "fy_net_income",
                   "revenue_growth", "roa", "debt_to_equity"):
        filled = sum(1 for row in ordered if isinstance(row[column], float) and not math.isnan(row[column]))
        print(f"  {column}: {filled}/{len(sample)}")
    lag = Counter()
    for row in ordered:
        if row.get("fy_year") and sample[row["stock_code"]]["listing_date"]:
            lag[int(sample[row["stock_code"]]["listing_date"][:4]) - int(row["fy_year"])] += 1
    print("  상장연도 - fy_year 분포:", dict(sorted(lag.items())))
    positive_loss = sum(1 for record in records if record.value > 0 and "손실" in record.source_item
                        and "이익" not in record.source_item and "손익" not in record.source_item)
    print(f"  항목명이 '손실'만인데 값이 양수인 레코드: {positive_loss} (부호는 원문 숫자를 따름)")
    print("  표준 항목에 매핑되지 않은 원문 항목 상위:", unmapped.most_common(15))
    values = [row["roa"] for row in ordered if isinstance(row["roa"], float) and not math.isnan(row["roa"])]
    if values:
        print(f"  ROA 중앙값 {statistics.median(values):.3f}")


if __name__ == "__main__":
    main()
