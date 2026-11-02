"""KIND 신규상장기업현황 목록을 연도별로 수집해 IPO 유니버스를 만든다.

실행: python -m ipo_ml.kind_listings [시작연도] [종료연도]
산출물: data/interim/kind_listings.csv(전체, 제외 사유 포함), data/interim/ipo_universe.csv(표본)
"""

from __future__ import annotations

import csv
import re
import sys
from dataclasses import asdict, dataclass, fields
from html.parser import HTMLParser
from pathlib import Path

from ipo_ml.cache import PROJECT_ROOT, CachedHttpClient


KIND_LIST_URL = "https://kind.krx.co.kr/listinvstg/listingcompany.do"
PAGE_SIZE = 100
_HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Referer": "https://kind.krx.co.kr/listinvstg/listingcompany.do?method=searchListingTypeMain",
}
# 상장유형 01 신규상장·02 이전상장·03 재상장, 증권구분 전체. 시장은 전체로 받고 수집 후 거른다.
# choicTypeArrStr는 추가로 표시할 열이다: 02 공모가, 03 공모금액, 05 최초상장주식수 (한 번에 3개까지 표시됨).
_FORM = {
    "method": "searchListingTypeSub",
    "forward": "listingtype_sub",
    "currentPageSize": str(PAGE_SIZE),
    "marketType": "",
    "listTypeArrStr": "01|02|03|",
    "choicTypeArrStr": "02|03|05|",
    "secuGrpArrStr": "0|ST|FS|MF|SC|RT|IF|DR|",
}
_MARKETS = {"유가증권": "KOSPI", "코스닥": "KOSDAQ", "코넥스": "KONEX"}
_COLUMNS = {
    "회사명": "name",
    "상장일": "listing_date",
    "상장유형": "listing_type",
    "증권구분": "security_type",
    "업종": "industry",
    "국적": "nationality",
    "상장주선인/지정자문인": "underwriter",
    "공모가(원)": "offer_price",
    "공모금액(천원)": "offer_amount_thousand_won",
    "최초상장주식수(주)": "listed_shares",
}
_NUMERIC = {"offer_price", "offer_amount_thousand_won", "listed_shares"}
# 응답에 반드시 있어야 하는 열. 요청 옵션이 바뀌어 열이 빠지면 빈 값으로 조용히 넘어가지 않고 오류를 낸다.
_REQUIRED_COLUMNS = {"name", "listing_date", "listing_type", "security_type", "nationality", *_NUMERIC}
_SPAC_NAME = re.compile(r"스팩|기업인수목적|SPAC", re.IGNORECASE)
# 이름에 스팩이 없는 SPAC(엔에이치스펙5호, 골든브릿지이안5호, 케이프이에스제4호): 금융 업종 + "N호"로 끝남
_SERIAL_NAME = re.compile(r"\d+호$")
# 부동산 개발·임대·신탁 기업(에스케이디앤디, 자이에스앤디, 한국자산신탁 등): 리츠와 같이 표본에서 뺀다
_REAL_ESTATE = re.compile(r"부동산")
_REAL_ESTATE_NAME = re.compile(r"리츠|REIT|자산신탁|부동산신탁", re.IGNORECASE)
# 리츠·선박투자회사·인프라펀드·투자회사·DR·외국주권은 제외한다
_SAMPLE_SECURITIES = frozenset({"주권"})
_TOTAL = re.compile(r"전체\s*<em>([\d,]+)</em>\s*건")
_TITLES = re.compile(r"fn_InitTitle\('([^']*)'")


@dataclass(frozen=True)
class KindListing:
    name: str
    market: str
    listing_date: str
    listing_type: str
    security_type: str
    industry: str
    nationality: str
    underwriter: str
    offer_price: int | None
    offer_amount_thousand_won: int | None
    listed_shares: int | None
    isurcd: str
    kind_bzprocsno: str

    @property
    def stock_code(self) -> str:
        return f"{self.isurcd}0"

    @property
    def is_spac(self) -> bool:
        return bool(_SPAC_NAME.search(self.name)) or (
            "금융" in self.industry and bool(_SERIAL_NAME.search(self.name))
        )

    @property
    def exclude_reason(self) -> str:
        """표본에서 제외하는 사유. 빈 문자열이면 표본에 포함한다."""
        if self.market not in {"KOSPI", "KOSDAQ"}:
            return f"시장:{self.market}"
        if self.listing_type != "신규상장":
            return f"상장유형:{self.listing_type}"
        if self.security_type not in _SAMPLE_SECURITIES:
            return f"증권구분:{self.security_type}"
        if self.nationality != "대한민국":
            return f"국적:{self.nationality}"
        if self.is_spac:
            return "SPAC"
        if _REAL_ESTATE.search(self.industry) or _REAL_ESTATE_NAME.search(self.name):
            return "부동산"
        # 지주회사 전환·주식이전 상장 등 공모 없이 신규상장으로 분류된 경우
        if not self.offer_price:
            return "공모없음"
        return ""


class _ListParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[tuple[str, str, str, list[str]]] = []
        self._row: tuple[str, str, list[str]] | None = None
        self._market = ""
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "tr":
            match = re.search(r"fnDetailView\('([^']+)','([^']*)'\)", attributes.get("onclick") or "")
            self._row = (match.group(1), match.group(2), []) if match else None
            self._market = ""
        elif self._row is not None and tag == "td":
            self._cell = []
        elif self._row is not None and tag == "img" and not self._market and not self._row[2]:
            self._market = attributes.get("alt") or ""

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "td" and self._row is not None and self._cell is not None:
            self._row[2].append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            isurcd, bzprocsno, cells = self._row
            self.rows.append((isurcd, bzprocsno, self._market, cells))
            self._row = None


def _to_int(text: str) -> int | None:
    digits = text.replace(",", "").strip()
    return int(digits) if re.fullmatch(r"\d+", digits) else None


def parse_listing_page(html: str) -> tuple[list[KindListing], int]:
    """목록 페이지 한 장을 파싱해 (행, 조회 전체 건수)를 반환한다."""
    total_match = _TOTAL.search(html)
    titles_match = _TITLES.search(html)
    if total_match is None or titles_match is None:
        raise ValueError("KIND 목록 형식이 아닙니다 (전체 건수 또는 컬럼 제목 없음)")
    titles = [re.sub(r"<br\s*/?>|\s", "", title) for title in titles_match.group(1).split(",")]
    unknown = [title for title in titles if title not in _COLUMNS]
    if unknown:
        raise ValueError(f"알 수 없는 KIND 컬럼: {unknown}")
    absent = _REQUIRED_COLUMNS - {_COLUMNS[title] for title in titles}
    if absent:
        raise ValueError(f"KIND 응답에 필요한 컬럼이 없습니다: {sorted(absent)}")

    parser = _ListParser()
    parser.feed(html)
    listings = []
    for isurcd, bzprocsno, market, cells in parser.rows:
        if len(cells) != len(titles):
            raise ValueError(f"{isurcd}: 셀 {len(cells)}개, 컬럼 {len(titles)}개")
        values = {_COLUMNS[title]: cell for title, cell in zip(titles, cells)}
        for key in _NUMERIC:
            values[key] = _to_int(values.get(key, ""))
        listings.append(KindListing(
            name=values["name"],
            market=_MARKETS.get(market, market),
            listing_date=values["listing_date"],
            listing_type=values["listing_type"],
            security_type=values["security_type"],
            industry=values.get("industry", ""),
            nationality=values.get("nationality", ""),
            underwriter=values.get("underwriter", ""),
            offer_price=values.get("offer_price"),
            offer_amount_thousand_won=values.get("offer_amount_thousand_won"),
            listed_shares=values.get("listed_shares"),
            isurcd=isurcd,
            kind_bzprocsno=bzprocsno,
        ))
    return listings, int(total_match.group(1).replace(",", ""))


def fetch_listings(client: CachedHttpClient, from_date: str, to_date: str) -> list[KindListing]:
    """기간(YYYY-MM-DD) 안의 모든 페이지를 받는다. 받은 건수가 전체 건수와 다르면 오류를 낸다."""
    listings: list[KindListing] = []
    page = 1
    while True:
        response = client.request(
            KIND_LIST_URL,
            source="kind",
            method="POST",
            data={**_FORM, "pageIndex": str(page), "fromDate": from_date, "toDate": to_date},
            headers=_HEADERS,
        )
        if not response.ok or response.body is None:
            raise RuntimeError(f"KIND 목록 요청 실패 {from_date}~{to_date} p{page}: {response.status} {response.error}")
        rows, total = parse_listing_page(response.body.decode("utf-8"))
        listings.extend(rows)
        if len(listings) >= total or not rows:
            break
        page += 1
    if len(listings) != total:
        raise RuntimeError(f"KIND {from_date}~{to_date}: {len(listings)}건 수집, 전체 {total}건")
    return listings


def collect(start_year: int, end_year: int, client: CachedHttpClient | None = None) -> list[KindListing]:
    client = client or CachedHttpClient()
    listings: list[KindListing] = []
    for year in range(start_year, end_year + 1):
        rows = fetch_listings(client, f"{year}-01-01", f"{year}-12-31")
        print(f"{year}: {len(rows)}건")
        listings.extend(rows)
    return listings


def write_csv(path: Path, listings: list[KindListing]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = ["stock_code", *(field.name for field in fields(KindListing)), "exclude_reason"]
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        for listing in sorted(listings, key=lambda row: (row.listing_date, row.isurcd)):
            writer.writerow({
                "stock_code": listing.stock_code,
                **asdict(listing),
                "exclude_reason": listing.exclude_reason,
            })


def main(argv: list[str]) -> None:
    start_year, end_year = (int(argv[0]), int(argv[1])) if len(argv) == 2 else (2010, 2025)
    listings = collect(start_year, end_year)
    interim = PROJECT_ROOT / "data/interim"
    write_csv(interim / "kind_listings.csv", listings)
    universe = [listing for listing in listings if not listing.exclude_reason]
    write_csv(interim / "ipo_universe.csv", universe)

    reasons: dict[str, int] = {}
    for listing in listings:
        reasons[listing.exclude_reason or "표본"] = reasons.get(listing.exclude_reason or "표본", 0) + 1
    for reason, count in sorted(reasons.items(), key=lambda item: -item[1]):
        print(f"  {reason}: {count}")


if __name__ == "__main__":
    main(sys.argv[1:])
