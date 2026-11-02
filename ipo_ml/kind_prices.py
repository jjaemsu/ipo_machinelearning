"""KIND '공모가 대비 주가정보'에서 상장일 시가·종가와 이후 주가를 받아 첫날 수익률(목표변수)을 만든다.

pykrx는 1.2.9부터 KRX 로그인이 필요해 쓰지 않는다. KIND 화면의 주가는 수정주가이고, 같은 비율로
조정한 수정공모가를 함께 준다. 첫날 수익률(상장일 종가 / 공모가 - 1)은
- 조정이 없는 종목(수정공모가 = 공모가): 원 단위 가격으로 직접 계산
- 액면분할 등으로 조정된 종목: 수정가격이 원 단위로 반올림돼 오차가 생기므로 KIND 등락률(소수 1자리)을 사용

실행: python -m ipo_ml.kind_prices [시작연도] [종료연도]
산출물: data/interim/kind_prices.csv(KIND 전체), data/interim/first_day_returns.csv(IPO 유니버스와 결합)
"""

from __future__ import annotations

import csv
import re
import sys
from dataclasses import asdict, dataclass, fields
from html.parser import HTMLParser

from ipo_ml.cache import PROJECT_ROOT, CachedHttpClient
from ipo_ml.price_limits import POST_CHANGE_REGIME, listing_day_price_limit_regime


KIND_PRICE_URL = "https://kind.krx.co.kr/listinvstg/pubprcCmpStkprcByIssue.do"
_HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Referer": "https://kind.krx.co.kr/listinvstg/pubprcCmpStkprcByIssue.do?method=pubprcCmpStkprcByIssueMain",
}
_FORM = {
    "method": "pubprcCmpStkprcByIssueSub",
    "forward": "pubprcCmpStkprcByIssue_sub",
    "currentPageSize": "100",
    "orderMode": "",
    "orderStat": "",
    "marketType": "",
    "searchCodeType": "",
    "searchCorpName": "",
    "repMajAgntComp": "",
}
_TOTAL = re.compile(r"전체\s*<em>([\d,]+)</em>\s*건")
# 회사명·주관사·상장일 뒤에 오는 숫자 열 순서 (화면 열 순서와 같다)
_NUMBER_COLUMNS = (
    "offer_price", "adj_offer_price",
    "open", "open_return_pct", "close", "close_return_pct",
    "price_1m", "return_1m_pct", "price_3m", "return_3m_pct",
    "price_6m", "return_6m_pct", "price_1y", "return_1y_pct",
    "price_recent", "return_recent_pct",
)
INTERIM = PROJECT_ROOT / "data/interim"


@dataclass(frozen=True)
class KindPrice:
    isurcd: str
    name: str
    underwriter: str
    listing_date: str
    offer_price: float | None
    adj_offer_price: float | None
    open: float | None
    open_return_pct: float | None
    close: float | None
    close_return_pct: float | None
    price_1m: float | None
    return_1m_pct: float | None
    price_3m: float | None
    return_3m_pct: float | None
    price_6m: float | None
    return_6m_pct: float | None
    price_1y: float | None
    return_1y_pct: float | None
    price_recent: float | None
    return_recent_pct: float | None


class _PriceParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[tuple[str, list[str]]] = []
        self._isurcd: str | None = None
        self._cells: list[str] = []
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._isurcd, self._cells = None, []
        elif tag == "td":
            match = re.search(r"fnDetailView\('([^']+)'", dict(attrs).get("onclick") or "")
            if match and not self._cells:
                self._isurcd = match.group(1)
            self._cell = []

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "td" and self._cell is not None:
            self._cells.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._isurcd is not None:
            self.rows.append((self._isurcd, self._cells))
            self._isurcd = None


def _to_float(text: str) -> float | None:
    value = text.replace(",", "").strip()
    return float(value) if re.fullmatch(r"-?\d+(\.\d+)?", value) else None


def parse_price_page(html: str) -> tuple[list[KindPrice], int]:
    total = _TOTAL.search(html)
    if total is None:
        raise ValueError("KIND 공모가 대비 주가 목록 형식이 아닙니다 (전체 건수 없음)")
    parser = _PriceParser()
    parser.feed(html)
    prices = []
    for isurcd, cells in parser.rows:
        if len(cells) != 3 + len(_NUMBER_COLUMNS):
            raise ValueError(f"{isurcd}: 셀 {len(cells)}개")
        numbers = {key: _to_float(cell) for key, cell in zip(_NUMBER_COLUMNS, cells[3:])}
        prices.append(KindPrice(isurcd=isurcd, name=cells[0], underwriter=cells[1], listing_date=cells[2], **numbers))
    return prices, int(total.group(1).replace(",", ""))


def fetch_prices(client: CachedHttpClient, from_date: str, to_date: str) -> list[KindPrice]:
    """기간(최대 3년) 안의 모든 페이지를 받는다. 받은 건수가 전체 건수와 다르면 오류를 낸다."""
    prices: list[KindPrice] = []
    page = 1
    while True:
        response = client.request(
            KIND_PRICE_URL,
            source="kind",
            method="POST",
            data={**_FORM, "pageIndex": str(page), "fromDate": from_date, "toDate": to_date},
            headers=_HEADERS,
        )
        if not response.ok or response.body is None:
            raise RuntimeError(f"KIND 주가 요청 실패 {from_date}~{to_date} p{page}: {response.status} {response.error}")
        rows, total = parse_price_page(response.body.decode("utf-8"))
        prices.extend(rows)
        if len(prices) >= total or not rows:
            break
        page += 1
    if len(prices) != total:
        raise RuntimeError(f"KIND 주가 {from_date}~{to_date}: {len(prices)}건 수집, 전체 {total}건")
    return prices


def first_day_return(price: KindPrice) -> float | None:
    """상장일 종가 / 공모가 - 1 (모듈 설명 참고)."""
    if not price.close or not price.adj_offer_price:
        return None
    if price.adj_offer_price == price.offer_price:
        return price.close / price.offer_price - 1
    if price.close_return_pct is None:
        return None
    return price.close_return_pct / 100


def _write(path, rows: list[dict[str, object]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str]) -> None:
    start_year, end_year = (int(argv[0]), int(argv[1])) if len(argv) == 2 else (2010, 2025)
    client = CachedHttpClient()
    prices: list[KindPrice] = []
    for year in range(start_year, end_year + 1):
        rows = fetch_prices(client, f"{year}-01-01", f"{year}-12-31")
        print(f"{year}: {len(rows)}건")
        prices.extend(rows)
    columns = [field.name for field in fields(KindPrice)]
    _write(INTERIM / "kind_prices.csv", [asdict(price) for price in prices], columns)

    by_key = {(price.isurcd, price.listing_date): price for price in prices}
    with (INTERIM / "ipo_universe.csv").open(encoding="utf-8-sig") as file:
        universe = list(csv.DictReader(file))
    joined = []
    for row in universe:
        price = by_key.get((row["isurcd"], row["listing_date"]))
        target = first_day_return(price) if price else None
        if price is None:
            issue = "KIND 주가 없음"
        elif target is None:
            # 싸이닉솔루션·큐리오시스(2025): KIND 수정공모가가 0으로 게시돼 조정 비율을 알 수 없다
            issue = "KIND 수정공모가 또는 종가 없음"
        else:
            issue = ""
        joined.append({
            "stock_code": row["stock_code"],
            "name": row["name"],
            "listing_date": row["listing_date"],
            "offer_price": row["offer_price"],
            "kind_offer_price": price.offer_price if price else None,
            "adj_offer_price": price.adj_offer_price if price else None,
            "open": price.open if price else None,
            "close": price.close if price else None,
            "first_day_return": target,
            "kind_close_return_pct": price.close_return_pct if price else None,
            "price_adjusted": int(price.adj_offer_price != price.offer_price) if target is not None else None,
            "post_2023_price_limit": int(listing_day_price_limit_regime(row["listing_date"]) == POST_CHANGE_REGIME),
            "issue": issue,
        })
    _write(INTERIM / "first_day_returns.csv", joined, list(joined[0]))
    matched = sum(not row["issue"] for row in joined)
    print(f"유니버스 {len(joined)}건 중 첫날 수익률 산출 {matched}건")


if __name__ == "__main__":
    main(sys.argv[1:])
