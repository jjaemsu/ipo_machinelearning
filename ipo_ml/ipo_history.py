"""1999~2025년 신규상장 이력을 만들고 IPO 시장 과열도(Market Heat Degree)를 계산한다.

이력(ipo_history.csv): KIND 신규상장기업현황 중 2010년 이후 유니버스와 같은 기준(exclude_reason 없음: 주권·신규상장·
대한민국·SPAC·부동산·펀드형·공모없음 제외)의 상장일과, 있으면 첫날 수익률(2010년 이후는 first_day_returns.csv,
2009년 10~12월은 KIND 공모가 대비 주가로 같은 방식 계산). KIND 신규상장 자료는 1999년 말부터 있다.

시장 과열도(docs/methodology.md 4.12):
  heat = N(상장일 직전 90일) / 그 이전 90일 구간들의 평균 건수
  - 구간은 상장일에서 거슬러 [d-90(q+1), d-90q), q = 1..40 (10년). 상장일 당일 상장은 넣지 않는다.
  - 원논문은 당해 분기 건수 / 과거 40개 분기 평균이지만, 당해 분기에는 해당 종목보다 뒤에 상장한 종목이 들어가
    미래 정보가 되므로 직전 90일로 바꿨다.
  - 이력 자료가 2000-01-01부터 온전하므로 그 이후로 완전히 들어오는 구간만 평균에 쓰고, 36개(9년) 이상일 때만 계산한다.

실행: python -m ipo_ml.ipo_history  (kind_prices·build_sample 이후, basic_features 이전)
산출물: data/interim/ipo_history.csv, data/interim/market_heat.csv
"""

from __future__ import annotations

import csv
from datetime import date, timedelta

from ipo_ml.cache import PROJECT_ROOT, CachedHttpClient
from ipo_ml.kind_listings import collect
from ipo_ml.kind_prices import fetch_prices, first_day_return


INTERIM = PROJECT_ROOT / "data/interim"
HISTORY_START_YEAR = 1999
HEAT_HISTORY_START = date(2000, 1, 1)
# 첫날 수익률이 있는 시작일(2009년 10월부터 KIND 주가를 추가로 받는다)
RETURN_HISTORY_START = date(2009, 10, 1)
WINDOW_DAYS = 90
WINDOWS = 40
MIN_WINDOWS = 36


def market_heat(listing: date, listing_dates: list[date]) -> tuple[float | None, int, int]:
    """(과열도, 직전 90일 건수, 평균에 쓴 구간 수). 구간이 모자라면 과열도는 None."""
    def count(start: date, end: date) -> int:
        return sum(1 for day in listing_dates if start <= day < end)

    current = count(listing - timedelta(days=WINDOW_DAYS), listing)
    past = []
    for q in range(1, WINDOWS + 1):
        start = listing - timedelta(days=WINDOW_DAYS * (q + 1))
        if start < HEAT_HISTORY_START:
            break
        past.append(count(start, listing - timedelta(days=WINDOW_DAYS * q)))
    if len(past) < MIN_WINDOWS or sum(past) == 0:
        return None, current, len(past)
    return current / (sum(past) / len(past)), current, len(past)


def _read(name: str) -> list[dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def build_history(client: CachedHttpClient) -> list[dict[str, object]]:
    listings = [listing for listing in collect(HISTORY_START_YEAR, 2025, client) if not listing.exclude_reason]
    returns = {(row["stock_code"], row["listing_date"]): row["first_day_return"] for row in _read("first_day_returns.csv")}
    extra = {
        (price.isurcd, price.listing_date): first_day_return(price)
        for price in fetch_prices(client, RETURN_HISTORY_START.isoformat(), "2009-12-31")
    }
    rows = []
    for listing in sorted(listings, key=lambda item: (item.listing_date, item.isurcd)):
        value = returns.get((listing.stock_code, listing.listing_date), "")
        if listing.listing_date < "2010-01-01":
            found = extra.get((listing.isurcd, listing.listing_date))
            value = "" if found is None else found
        rows.append({"stock_code": listing.stock_code, "name": listing.name, "market": listing.market,
                     "listing_date": listing.listing_date, "first_day_return": value})
    return rows


def main() -> None:
    client = CachedHttpClient()
    history = build_history(client)
    with (INTERIM / "ipo_history.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(history[0]))
        writer.writeheader()
        writer.writerows(history)
    dates = [date.fromisoformat(str(row["listing_date"])) for row in history]
    rows = []
    for row in _read("ipo_sample.csv"):
        heat, current, windows = market_heat(date.fromisoformat(row["listing_date"]), dates)
        rows.append({"stock_code": row["stock_code"], "name": row["name"], "listing_date": row["listing_date"],
                     "ipo_count_90d": current, "heat_windows": windows, "market_heat": "" if heat is None else heat})
    with (INTERIM / "market_heat.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    by_year: dict[str, int] = {}
    for row in history:
        by_year[str(row["listing_date"])[:4]] = by_year.get(str(row["listing_date"])[:4], 0) + 1
    late_2009 = [row for row in history if RETURN_HISTORY_START.isoformat() <= str(row["listing_date"]) < "2010-01-01"]
    print("이력 연도별 건수:", by_year)
    print(f"2009년 10~12월 상장 {len(late_2009)}건 중 첫날 수익률 {sum(row['first_day_return'] != '' for row in late_2009)}건")
    values = sorted(float(row["market_heat"]) for row in rows if row["market_heat"] != "")
    print(f"과열도: {len(values)}건, 최소 {values[0]:.2f}, 중앙값 {values[len(values) // 2]:.2f}, 최대 {values[-1]:.2f}")


if __name__ == "__main__":
    main()
