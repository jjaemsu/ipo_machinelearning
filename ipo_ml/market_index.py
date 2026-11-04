"""KOSPI·KOSDAQ 지수의 상장 전 12개월 보유수익률(원논문 S&P500·Nasdaq 12개월 수익률의 한국판)을 만든다.

  kospi_return_12m  = KOSPI(상장일 전 거래일 종가) / KOSPI(그 12개월 전 거래일 종가) - 1
  kosdaq_return_12m = 같은 방식, KOSDAQ 종합지수

- 끝 시점은 상장일 '전' 거래일 종가다(상장일 당일 정보 차단). 시작 시점은 끝 날짜에서 달력 12개월을 뺀 날의
  종가이고, 휴장이면 그 직전 거래일 종가를 쓴다.
- 지수는 FinanceDataReader(KS11, KQ11)로 받아 data/raw/index/{코드}.csv에 저장하고, 파일이 있으면 다시 받지 않는다
  (pykrx 1.2.9는 KRX 로그인이 필요해 쓰지 않는다). yfinance(^KS11, ^KQ11)와 대조해 2008-12~2025-12 일별 종가가
  KOSDAQ은 전부 일치, KOSPI는 최대 0.58% 차이(1% 초과 0일)였다.

실행: python -m ipo_ml.market_index  (build_sample 이후. 지수 다운로드에 FinanceDataReader 필요)
산출물: data/raw/index/KS11.csv, KQ11.csv(원자료), data/interim/market_returns.csv
"""

from __future__ import annotations

import bisect
import csv
from datetime import date

from ipo_ml.cache import PROJECT_ROOT


INTERIM = PROJECT_ROOT / "data/interim"
INDEX_DIR = PROJECT_ROOT / "data/raw/index"
INDEXES = {"kospi": "KS11", "kosdaq": "KQ11"}
DOWNLOAD_START = "2008-12-01"
DOWNLOAD_END = "2025-12-31"


def download(code: str) -> None:
    """지수 일별 종가를 받아 저장한다. 이미 있으면 받지 않는다."""
    path = INDEX_DIR / f"{code}.csv"
    if path.exists():
        return
    import FinanceDataReader as fdr  # 다운로드할 때만 필요

    frame = fdr.DataReader(code, DOWNLOAD_START, DOWNLOAD_END)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["date", "close"])
        for day, close in frame["Close"].items():
            writer.writerow([day.date().isoformat(), float(close)])


def load(code: str) -> list[tuple[date, float]]:
    with (INDEX_DIR / f"{code}.csv").open(encoding="utf-8") as file:
        return sorted((date.fromisoformat(row["date"]), float(row["close"])) for row in csv.DictReader(file))


def _minus_months(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    month += 1
    for candidate in range(day.day, 0, -1):  # 2월 29일 등은 그 달 말일로
        try:
            return date(year, month, candidate)
        except ValueError:
            continue
    raise ValueError(day)


def trailing_return(series: list[tuple[date, float]], listing: date, months: int = 12) -> tuple[float | None, date | None, date | None]:
    """(수익률, 시작 거래일, 끝 거래일). 자료가 모자라면 (None, None, None)."""
    days = [day for day, _ in series]
    end_index = bisect.bisect_left(days, listing) - 1  # 상장일 '전' 거래일
    if end_index < 0:
        return None, None, None
    end_day, end_close = series[end_index]
    start_index = bisect.bisect_right(days, _minus_months(end_day, months)) - 1  # 그날 또는 직전 거래일
    if start_index < 0:
        return None, None, None
    start_day, start_close = series[start_index]
    return end_close / start_close - 1, start_day, end_day


def _read(name: str) -> list[dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def main() -> None:
    for code in INDEXES.values():
        download(code)
    series = {name: load(code) for name, code in INDEXES.items()}
    rows = []
    for row in _read("ipo_sample.csv"):
        listing = date.fromisoformat(row["listing_date"])
        result: dict[str, object] = {"stock_code": row["stock_code"], "name": row["name"], "listing_date": row["listing_date"]}
        for name, data in series.items():
            value, start, end = trailing_return(data, listing)
            result[f"{name}_return_12m"] = "" if value is None else value
            if name == "kospi":
                result["index_start"], result["index_end"] = start or "", end or ""
        rows.append(result)
    with (INTERIM / "market_returns.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for name in INDEXES:
        values = sorted(float(row[f"{name}_return_12m"]) for row in rows if row[f"{name}_return_12m"] != "")
        print(f"{name}: {len(values)}건, 최소 {values[0]:.3f}, 중앙값 {values[len(values) // 2]:.3f}, 최대 {values[-1]:.3f}")


if __name__ == "__main__":
    main()
