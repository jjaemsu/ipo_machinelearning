"""이미 수집한 자료만으로 계산하는 설명변수(docs/methodology.md 4~5절)를 만든다.

  free_float           공모주식수 / 최초 상장주식수, 공모주식수 = 공모금액 / 공모가
  waiting_days         상장일 - 최초 원본 증권신고서 접수일(price_band의 original_filing_rcept_no)
  band_position        (공모가 - 최초 밴드 하단) / (상단 - 하단)
  ipo_mkt_90d          상장일 직전 90일(상장일 제외) 신규상장 종목의 평균 첫날 수익률
  ipo_mkt_90d_count    그 종목 수
  high_tech            Loughran and Ritter (2004) 기술업종 SIC에 대응하는 KIND 업종이면 1
  roa_volatility       연간 ROA(당기순이익 / 같은 연도 말 자산총계)의 표본표준편차
  oi_volatility        연간 영업이익 / 같은 연도 말 자산총계의 표본표준편차(현금흐름 변동성 대체)
  volatility_years     변동성 계산에 쓴 연도 수(2 미만이면 변동성 결측)

실행: python -m ipo_ml.basic_features  (financials, price_band 이후)
입력: data/interim/ipo_universe.csv, first_day_returns.csv, ipo_sample.csv, price_band.csv,
      financials_standardized.csv, ipo_financial_features.csv
산출물: data/interim/ipo_basic_features.csv
"""

from __future__ import annotations

import csv
import math
import statistics
from collections import defaultdict
from datetime import date, timedelta

from ipo_ml.cache import PROJECT_ROOT


INTERIM = PROJECT_ROOT / "data/interim"
# 자료 시작일. 직전 90일 창이 이보다 앞으로 나가면 창이 불완전하므로 ipo_mkt_90d는 결측이다
DATA_START = date(2010, 1, 1)
MARKET_WINDOW_DAYS = 90

# Loughran and Ritter (2004) 기술업종 SIC와 KIND 업종명(한국표준산업분류)의 대응
HIGH_TECH_INDUSTRIES = {
    "컴퓨터 및 주변장치 제조업",  # 3571, 3572, 3575, 3577, 3578 computer hardware
    "통신 및 방송 장비 제조업",  # 3661, 3663, 3669 communications equipment
    "반도체 제조업",  # 3674 semiconductors (3671~3679 electronics)
    "전자부품 제조업",  # 3672, 3675, 3677, 3678, 3679 electronic components
    "측정, 시험, 항해, 제어 및 기타 정밀기기 제조업; 광학기기 제외",  # 3812, 3823, 3825, 3826, 3829
    "사진장비 및 광학기기 제조업",  # 3827 optical instruments
    "의료용 기기 제조업",  # 3841, 3845 medical instruments
    "전기 통신업",  # 4812, 4813, 4899 telecommunications
    "소프트웨어 개발 및 공급업",  # 7372 prepackaged software
    "컴퓨터 프로그래밍, 시스템 통합 및 관리업",  # 7371, 7373, 7378, 7379
    "자료처리, 호스팅, 포털 및 기타 인터넷 정보매개 서비스업",  # 7374 data processing
    "기타 정보 서비스업",  # 7375 information retrieval services
}


def _read(name: str) -> list[dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def _float(text: str | None) -> float:
    try:
        return float(text) if text not in (None, "") else math.nan
    except ValueError:
        return math.nan


def _blank(value: float) -> object:
    return "" if math.isnan(value) else value


def free_float(offer_amount_thousand_won: float, offer_price: float, listed_shares: float) -> float:
    if not (offer_price > 0 and listed_shares > 0):
        return math.nan
    return offer_amount_thousand_won * 1000 / offer_price / listed_shares


def band_position(offer_price: float, band_low: float, band_high: float) -> float:
    if not band_high > band_low:
        return math.nan
    return (offer_price - band_low) / (band_high - band_low)


def waiting_days(listing_date: date, filing_rcept_no: str) -> float:
    if len(filing_rcept_no) < 8:
        return math.nan
    filed = date(int(filing_rcept_no[:4]), int(filing_rcept_no[4:6]), int(filing_rcept_no[6:8]))
    return float((listing_date - filed).days)


def prior_market_return(listing_date: date, history: list[tuple[date, float]]) -> tuple[float, int]:
    """상장일 직전 90일(d-90 <= 상장일 < d) 신규상장의 평균 첫날 수익률과 종목 수."""
    start = listing_date - timedelta(days=MARKET_WINDOW_DAYS)
    if start < DATA_START:
        return math.nan, 0
    returns = [value for listed, value in history if start <= listed < listing_date]
    return (statistics.fmean(returns), len(returns)) if returns else (math.nan, 0)


def annual_volatilities(records: list[dict[str, str]], basis: str, last_year: int) -> tuple[float, float, int]:
    """연간 ROA·영업이익/자산의 표본표준편차와 쓴 연도 수. 회계연도 last_year(t-1)까지의 연간 값만 쓴다."""
    by_year: dict[int, dict[str, float]] = defaultdict(dict)
    for record in records:
        if record["basis"] != basis or record["period_kind"] != "annual":
            continue
        year = int(record["fiscal_year"])
        value = _float(record["value"])
        if year <= last_year and not math.isnan(value):
            by_year[year].setdefault(record["item"], value)
    roas, margins = [], []
    for items in by_year.values():
        assets = items.get("total_assets", math.nan)
        if not assets > 0:
            continue
        if "net_income" in items:
            roas.append(items["net_income"] / assets)
        if "operating_income" in items:
            margins.append(items["operating_income"] / assets)
    roa_vol = statistics.stdev(roas) if len(roas) >= 2 else math.nan
    oi_vol = statistics.stdev(margins) if len(margins) >= 2 else math.nan
    return roa_vol, oi_vol, len(roas)


def main() -> None:
    sample = _read("ipo_sample.csv")
    bands = {row["stock_code"]: row for row in _read("price_band.csv")}
    features = {row["stock_code"]: row for row in _read("ipo_financial_features.csv")}
    universe = {row["stock_code"] for row in _read("ipo_universe.csv")}
    history = sorted(
        (date.fromisoformat(row["listing_date"]), _float(row["first_day_return"]))
        for row in _read("first_day_returns.csv")
        if row["stock_code"] in universe and not math.isnan(_float(row["first_day_return"]))
    )
    financials: dict[str, list[dict[str, str]]] = defaultdict(list)
    for record in _read("financials_standardized.csv"):
        financials[record["stock_code"]].append(record)

    rows = []
    for row in sample:
        code = row["stock_code"]
        listing = date.fromisoformat(row["listing_date"])
        offer = _float(row["offer_price"])
        band = bands[code]
        market_return, market_count = prior_market_return(listing, history)
        feature = features.get(code, {})
        fy_year = _float(feature.get("fy_year"))
        if feature.get("fin_basis") and not math.isnan(fy_year):
            roa_vol, oi_vol, years = annual_volatilities(financials[code], feature["fin_basis"], int(fy_year))
        else:
            roa_vol, oi_vol, years = math.nan, math.nan, 0
        rows.append({
            "stock_code": code, "name": row["name"], "listing_date": row["listing_date"],
            "free_float": _blank(free_float(_float(row["offer_amount_thousand_won"]), offer, _float(row["listed_shares"]))),
            "waiting_days": _blank(waiting_days(listing, band["original_filing_rcept_no"])),
            "band_position": _blank(band_position(offer, _float(band["band_low"]), _float(band["band_high"]))),
            "ipo_mkt_90d": _blank(market_return), "ipo_mkt_90d_count": market_count,
            "high_tech": int(row["industry"].strip() in HIGH_TECH_INDUSTRIES),
            "roa_volatility": _blank(roa_vol), "oi_volatility": _blank(oi_vol), "volatility_years": years,
        })
    with (INTERIM / "ipo_basic_features.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print(f"표본 {len(rows)}건")
    for column in ("free_float", "waiting_days", "band_position", "ipo_mkt_90d", "roa_volatility", "oi_volatility"):
        values = [row[column] for row in rows if row[column] != ""]
        print(f"  {column}: 값 {len(values)}건, 최소 {min(values):.4g}, 중앙값 {statistics.median(values):.4g}, 최대 {max(values):.4g}")
    print(f"  high_tech: {sum(row['high_tech'] for row in rows)}건")


if __name__ == "__main__":
    main()
