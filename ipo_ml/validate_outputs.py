"""수집·추출 결과를 숫자 관계로 검증한다. 문제는 data/interim/validation_flags.csv에 종목별로 남긴다.

실행: python -m ipo_ml.validate_outputs  (build_sample 이후)

검사 항목
- 재무 항등식: 같은 공시·기준·기간에서 자산총계 = 부채총계 + 자본총계 (단위 반올림 허용)
- 수요예측: 참여수량 / 경쟁률 = 기관 배정 물량이 공모주식수의 30~100% 범위인지
- 첫날 수익률: 가격제한폭 범위(2023-06-26 이전 -37%~+160%, 이후 -40%~+300%), KIND·DART 공모가 일치
- 시점·키: 투자설명서 접수일 <= 상장일(미래 정보 차단), 종목코드 중복 없음
"""

from __future__ import annotations

import csv
import math
from collections import defaultdict

from ipo_ml.cache import PROJECT_ROOT


INTERIM = PROJECT_ROOT / "data/interim"
_UNIT_SCALE = {"원": 1, "천원": 1_000, "백만원": 1_000_000, "억원": 100_000_000}
# 공모주식수 대비 기관 배정 비율의 허용 범위. 기관 배정은 보통 공모주식의 50~75%다.
# 경쟁률을 공모주식 전체 기준으로 계산한 공시는 100%가 되고 반올림으로 조금 넘을 수 있다
INSTITUTION_SHARE_RANGE = (0.3, 1.05)
RETURN_BOUNDS = {"0": (-0.37, 1.60), "1": (-0.40, 3.00)}
_EPSILON = 1e-9


def _rows(name: str) -> list[dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def _float(text: str | None) -> float:
    try:
        return float(text) if text not in (None, "") else math.nan
    except ValueError:
        return math.nan


def balance_sheet_flags(financials: list[dict[str, str]], sample_codes: set[str]) -> list[dict[str, str]]:
    totals: dict[tuple[str, str, str], dict[str, tuple[float, str]]] = defaultdict(dict)
    for row in financials:
        if row["stock_code"] in sample_codes and row["item"] in {"자산총계", "부채총계", "자본총계"}:
            totals[(row["stock_code"], row["basis"], row["period"])][row["item"]] = (_float(row["value"]), row["unit"])
    flags = []
    for (code, basis, period), items in totals.items():
        if len(items) < 3 or any(math.isnan(value) for value, _ in items.values()):
            continue
        CHECKED["재무 항등식"] += 1
        assets, unit = items["자산총계"]
        gap = assets - items["부채총계"][0] - items["자본총계"][0]
        tolerance = max(abs(assets) * 0.005, 3 * _UNIT_SCALE.get(unit, 1))
        if abs(gap) > tolerance:
            flags.append({"stock_code": code, "check": "재무 항등식",
                          "detail": f"{basis} {period}: 자산-부채-자본 = {gap:,.0f}원 (자산 {assets:,.0f})"})
    return flags


CHECKED: dict[str, int] = defaultdict(int)  # 검사별 실제 검사 건수(입력 값이 없어 건너뛴 건 제외)


def demand_flags(sample: list[dict[str, str]]) -> list[dict[str, str]]:
    flags = []
    low, high = INSTITUTION_SHARE_RANGE
    for row in sample:
        count, shares, ratio = (_float(row[key]) for key in ("demand_total_count", "demand_total_shares", "demand_total_ratio"))
        offered = _float(row["offer_amount_thousand_won"]) * 1000 / _float(row["offer_price"])
        if not count > 0 or not shares > 0:
            flags.append({"stock_code": row["stock_code"], "check": "수요예측 값",
                          "detail": f"건수 {count}, 수량 {shares}"})
            continue
        CHECKED["수요예측 값"] += 1
        if math.isnan(ratio) or ratio <= 0 or not offered > 0:
            continue
        CHECKED["수요예측 정합성"] += 1
        institution_share = shares / ratio / offered
        if not low <= institution_share <= high:
            flags.append({"stock_code": row["stock_code"], "check": "수요예측 정합성",
                          "detail": f"수량/경쟁률 = 공모주식의 {institution_share:.0%} (수량 {shares:,.0f}, 경쟁률 {ratio}, 공모주식 {offered:,.0f})"})
    return flags


def demand_sum_flags(groups: list[dict[str, str]], sample_codes: set[str]) -> list[dict[str, str]]:
    """수요예측 합계 행 수량 = 투자자 그룹 수량의 합인지(합계 셀 오타·그룹 누락 확인)."""
    totals: dict[str, float] = {}
    sums: dict[str, float] = defaultdict(float)
    for row in groups:
        if row["stock_code"] not in sample_codes:
            continue
        if row["name"] == "합계":
            totals[row["stock_code"]] = _float(row["shares"])
        else:
            sums[row["stock_code"]] += _float(row["shares"])
    flags = []
    for code, total in totals.items():
        if code not in sums or math.isnan(total) or math.isnan(sums[code]):
            continue
        CHECKED["수요예측 합계"] += 1
        if abs(sums[code] - total) > max(1.0, total * 0.001):
            flags.append({"stock_code": code, "check": "수요예측 합계",
                          "detail": f"합계 행 {total:,.0f}주, 그룹 합 {sums[code]:,.0f}주"})
    return flags


def return_flags(sample: list[dict[str, str]], prices: dict[str, dict[str, str]]) -> list[dict[str, str]]:
    flags = []
    for row in sample:
        value = _float(row["first_day_return"])
        CHECKED["수익률 범위"] += 1
        CHECKED["공모가 불일치"] += 1
        low, high = RETURN_BOUNDS[row["post_2023_price_limit"]]
        if not low - _EPSILON <= value <= high + _EPSILON:
            flags.append({"stock_code": row["stock_code"], "check": "수익률 범위", "detail": f"{value:.4f}"})
        kind_offer = _float(prices[row["stock_code"]]["kind_offer_price"])
        if kind_offer != _float(row["offer_price"]):
            flags.append({"stock_code": row["stock_code"], "check": "공모가 불일치",
                          "detail": f"KIND 목록 {row['offer_price']}, KIND 주가 {kind_offer}"})
    return flags


def timing_flags(sample: list[dict[str, str]]) -> list[dict[str, str]]:
    flags = []
    seen: set[str] = set()
    for row in sample:
        code = row["stock_code"]
        CHECKED["종목코드 중복"] += 1
        CHECKED["투자설명서 시점"] += 1
        if code in seen:
            flags.append({"stock_code": code, "check": "종목코드 중복", "detail": ""})
        seen.add(code)
        filed = row["prospectus_rcept_no"][:8]
        listed = row["listing_date"].replace("-", "")
        if not filed or filed > listed:
            flags.append({"stock_code": code, "check": "투자설명서 시점",
                          "detail": f"접수 {filed}, 상장 {listed}"})
    return flags


def main() -> None:
    sample = _rows("ipo_sample.csv")
    sample_codes = {row["stock_code"] for row in sample}
    prices = {row["stock_code"]: row for row in _rows("first_day_returns.csv")}
    flags = (
        timing_flags(sample)
        + return_flags(sample, prices)
        + demand_flags(sample)
        + demand_sum_flags(_rows("dart_demand_forecast.csv"), sample_codes)
        + balance_sheet_flags(_rows("dart_summary_financials.csv"), sample_codes)
    )
    names = {row["stock_code"]: (row["name"], row["listing_date"]) for row in sample}
    for flag in flags:
        flag["name"], flag["listing_date"] = names[flag["stock_code"]]
    with (INTERIM / "validation_flags.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["stock_code", "name", "listing_date", "check", "detail"])
        writer.writeheader()
        writer.writerows(flags)

    counts: dict[str, int] = defaultdict(int)
    for flag in flags:
        counts[flag["check"]] += 1
    print(f"표본 {len(sample)}건, 검증 플래그 {len(flags)}건 (종목 {len({flag['stock_code'] for flag in flags})}개)")
    for check in ("종목코드 중복", "투자설명서 시점", "수익률 범위", "공모가 불일치", "수요예측 값", "수요예측 정합성", "수요예측 합계", "재무 항등식"):
        print(f"  {check}: {counts.get(check, 0)}건 / 검사 {CHECKED.get(check, 0)}건")


if __name__ == "__main__":
    main()
