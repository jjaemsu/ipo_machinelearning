"""모형용 파일을 종목코드로 합쳐 IPO당 1행 데이터셋을 만든다. 열 정의는 docs/methodology.md 10절.

실행: python -m ipo_ml.build_dataset  (basic_features 이후)
입력: data/interim/ipo_sample.csv, price_band.csv, lockup.csv, ipo_basic_features.csv, ipo_financial_features.csv,
      subscription.csv, tradable.csv, price_demand.csv, vc.csv, market_returns.csv,
      market_heat.csv, firm_age.csv
산출물: data/interim/ipo_dataset.csv
"""

from __future__ import annotations

import csv
import math

from ipo_ml.cache import PROJECT_ROOT


INTERIM = PROJECT_ROOT / "data/interim"
_MISSING = {"nan", "none", "inf", "-inf"}

# (원천 파일, 가져올 열). 순서대로 데이터셋 열이 된다
SOURCES: list[tuple[str, list[str]]] = [
    ("ipo_sample.csv", [
        "stock_code", "name", "market", "listing_date", "industry", "underwriter",
        "first_day_return", "post_2023_price_limit",
        "offer_price", "offer_amount_thousand_won", "listed_shares",
        "demand_total_count", "demand_total_shares", "demand_total_ratio",
    ]),
    ("price_band.csv", ["band_low", "band_high", "band_revised", "price_revision"]),
    ("ipo_basic_features.csv", [
        "band_position", "free_float", "waiting_days", "ipo_mkt_90d", "ipo_mkt_90d_count", "high_tech",
        "roa_volatility", "oi_volatility", "volatility_years",
    ]),
    ("lockup.csv", ["lockup_disclosed", "lockup_ratio", "lockup_3m_plus_ratio"]),
    ("subscription.csv", ["institution_allocation", "retail_subscription_ratio"]),
    ("tradable.csv", ["tradable_ratio"]),
    ("price_demand.csv", ["high_price_demand"]),
    ("vc.csv", ["vc_backed"]),
    ("market_returns.csv", ["kospi_return_12m", "kosdaq_return_12m"]),
    ("market_heat.csv", ["market_heat", "ipo_count_90d"]),
    ("firm_age.csv", ["firm_age"]),
    ("ipo_financial_features.csv", [
        "fin_basis", "fy_year", "fy_combined", "bs_age_months", "stale_financials", "unit_inferred", "year_inferred",
        "log_bs_total_assets", "revenue_growth", "roa", "operating_margin", "debt_to_equity", "current_ratio",
        "loss_firm", "negative_equity",
    ]),
]


# 원문 표기를 못 읽어 오래된 시점 값이 들어간 종목(stale_financials=1)은 재무 변수를 결측으로 둔다.
# 틀린 값보다 결측이 안전하다. 행은 남기고 나머지 변수는 쓴다(docs/methodology.md 11.1)
STALE_FINANCIAL_COLUMNS = [
    "fy_year", "log_bs_total_assets", "revenue_growth", "roa", "operating_margin", "debt_to_equity",
    "current_ratio", "loss_firm", "negative_equity", "roa_volatility", "oi_volatility", "volatility_years",
]


# 한국표준산업분류 대분류 K 금융 및 보험업(64~66)에 해당하는 KIND 업종명. 재무제표 구조가 달라 금융업 더미로 구분한다
# (상품 중개업은 도매업 46, 회사 본부 및 경영 컨설팅 서비스업은 71이라 해당하지 않는다)
FINANCIAL_INDUSTRIES = {
    "은행 및 저축기관",  # 641
    "신탁업 및 집합투자업",  # 642
    "기타 금융업",  # 649
    "보험업",  # 651
    "금융 지원 서비스업",  # 661
    "보험 및 연금관련 서비스업",  # 662
}


def _read(name: str) -> dict[str, dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    by_code = {row["stock_code"]: row for row in rows}
    if len(by_code) != len(rows):
        raise ValueError(f"{name}: 종목코드가 중복됩니다")
    return by_code


def _log1p(text: str) -> object:
    try:
        value = float(text)
    except (TypeError, ValueError):
        return ""
    return math.log1p(value) if value >= 0 else ""


def _log(text: str) -> object:
    try:
        value = float(text)
    except (TypeError, ValueError):
        return ""
    return math.log(value) if value > 0 else ""


def build() -> list[dict[str, object]]:
    sources = [(_read(name), columns) for name, columns in SOURCES]
    sample = sources[0][0]
    rows = []
    for code in sample:
        row: dict[str, object] = {}
        for data, columns in sources:
            if code not in data:
                raise ValueError(f"{code}가 일부 파일에 없습니다")
            for column in columns:
                # 원천 파일마다 결측이 빈칸 또는 'nan'이라 빈칸으로 통일한다
                value = data[code][column]
                row.setdefault(column, "" if value.strip().lower() in _MISSING else value)
        if row["stale_financials"] == "1":
            row.update(dict.fromkeys(STALE_FINANCIAL_COLUMNS, ""))
        # 파생 열(docs/methodology.md 5.3, 5.8)
        row["kosdaq"] = int(row["market"] == "KOSDAQ")
        row["financial"] = int(str(row["industry"]).strip() in FINANCIAL_INDUSTRIES)
        row["log_offer_amount"] = _log(str(float(row["offer_amount_thousand_won"]) * 1000))
        row["log_demand_ratio"] = _log1p(str(row["demand_total_ratio"]))
        row["log_retail_subscription_ratio"] = _log1p(str(row["retail_subscription_ratio"]))
        rows.append(row)
    return rows


def main() -> None:
    rows = build()
    with (INTERIM / "ipo_dataset.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"ipo_dataset.csv: {len(rows)}행 {len(rows[0])}열")
    for column in rows[0]:
        missing = sum(1 for row in rows if row[column] in ("", None))
        if missing:
            print(f"  결측 {column}: {missing}건")


if __name__ == "__main__":
    main()
