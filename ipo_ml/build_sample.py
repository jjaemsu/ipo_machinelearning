"""IPO 유니버스·DART 추출·첫날 수익률을 합쳐 결측을 제거한 모형용 표본을 만든다.

실행: python -m ipo_ml.build_sample
입력: data/interim/ipo_universe.csv, dart_filings.csv, first_day_returns.csv
산출물: data/interim/ipo_sample.csv(표본), data/interim/ipo_sample_dropped.csv(제외 종목과 사유)
"""

from __future__ import annotations

import csv
import math

from ipo_ml.cache import PROJECT_ROOT


INTERIM = PROJECT_ROOT / "data/interim"


def _read(name: str) -> dict[str, dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        return {row["stock_code"]: row for row in csv.DictReader(file)}


def _number(text: str) -> float:
    try:
        return float(text)
    except (TypeError, ValueError):
        return math.nan


def drop_reasons(dart: dict[str, str] | None, prices: dict[str, str] | None) -> list[str]:
    reasons = []
    if dart is None:
        reasons.append("DART 수집 없음")
    else:
        if math.isnan(_number(dart["demand_total_shares"])):
            reasons.append("수요예측 없음")
        if int(dart["financial_records"] or 0) == 0:
            reasons.append("요약재무 없음")
    if prices is None or math.isnan(_number(prices["first_day_return"])):
        reasons.append("첫날 수익률 없음")
    return reasons


def main() -> None:
    universe = _read("ipo_universe.csv")
    dart = _read("dart_filings.csv")
    prices = _read("first_day_returns.csv")

    sample, dropped = [], []
    for code, row in universe.items():
        filing, price = dart.get(code), prices.get(code)
        reasons = drop_reasons(filing, price)
        if reasons:
            dropped.append({"stock_code": code, "name": row["name"], "listing_date": row["listing_date"],
                            "reasons": "; ".join(reasons)})
            continue
        sample.append({
            "stock_code": code,
            "corp_code": filing["corp_code"],
            "name": row["name"],
            "market": row["market"],
            "listing_date": row["listing_date"],
            "industry": row["industry"],
            "underwriter": row["underwriter"],
            "offer_price": row["offer_price"],
            "offer_amount_thousand_won": row["offer_amount_thousand_won"],
            "listed_shares": row["listed_shares"],
            "prospectus_rcept_no": filing["prospectus_rcept_no"],
            "result_rcept_no": filing["result_rcept_no"],
            "demand_total_count": filing["demand_total_count"],
            "demand_total_shares": filing["demand_total_shares"],
            "demand_total_ratio": filing["demand_total_ratio"],
            "post_2023_price_limit": price["post_2023_price_limit"],
            "first_day_return": price["first_day_return"],
        })

    for name, rows in (("ipo_sample.csv", sample), ("ipo_sample_dropped.csv", dropped)):
        with (INTERIM / name).open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(f"유니버스 {len(universe)}건 -> 표본 {len(sample)}건, 제외 {len(dropped)}건")
    for row in dropped:
        print(f"  {row['name']} {row['listing_date']}: {row['reasons']}")


if __name__ == "__main__":
    main()
