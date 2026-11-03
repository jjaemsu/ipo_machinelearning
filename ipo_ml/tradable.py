"""최종 투자설명서에서 상장일 유통가능 물량 비율을 뽑는다.

  tradable_ratio = 상장 직후 유통가능 주식수 / 상장주식수

투자설명서는 투자위험요소에 '상장 예정주식수 N주 중 약 P%에 해당하는 M주는 상장 직후 유통가능물량'과 같은 문장이나
'공모 후 유통가능 주식수' 표(유통가능물량 소계)를 싣는다. 표기가 문서마다 달라 두 가지를 모두 보되, 숫자를 잘못 집지
않도록 다음을 지킨다.
- 문장: 숫자가 '유통가능'과 문법적으로 바로 이어진 표현만 쓴다('P%에 해당하는 M주는 상장 직후 유통가능',
  '유통가능 물량은 M주(공모 후 P%)', 'M주(P%)는 유통가능'). 같은 문장의 다른 숫자(최대주주 보유분 등)는 집지 않는다.
  M / KIND 최초 상장주식수가 P%와 1%p 안에서 맞는 경우만 받는다.
- 표: 행 이름 칸이 '유통가능(물량)'과 '소계·합계'로만 된 행(하위 범주 소계 제외)에서, 주식수 / 상장주식수가 같은 행의
  지분율(%)과 1%p 안에서 맞으면 받는다.
- 비율이 5~95% 밖이면 버린다. 어느 쪽도 없으면 결측.
한계: 유통가능 물량에 기관 확약분·우리사주를 어떻게 넣는지는 발행사마다 조금씩 다르다(공시 문구 그대로 사용).

실행: python -m ipo_ml.tradable  (build_sample 이후, 원문은 dart_filings가 받아 둔 캐시를 쓴다)
산출물: data/interim/tradable.csv
"""

from __future__ import annotations

import csv
import math
import re
from collections import Counter

from ipo_ml.cache import PROJECT_ROOT, CachedHttpClient
from ipo_ml.dart_documents import parse_blocks, parse_number
from ipo_ml.dart_filings import fetch_document


INTERIM = PROJECT_ROOT / "data/interim"
_TRADABLE = re.compile(r"유\s*통\s*가\s*능")
_SHARES = r"(?P<s>\d{1,3}(?:,\d{3})+)\s*주"
_PCT = r"(?P<p>\d{1,2}(?:\.\d+)?)\s*%"
_AFTER_LISTING = r"(?:상장\s*(?:직후|일|후|시)[^.%]{0,15}?)?"
# 숫자가 '유통가능'과 문법적으로 바로 이어진 표현만 쓴다(표가 본문으로 펼쳐진 부분의 다른 숫자를 집지 않도록)
_PHRASES = [
    # '약 45.51%에 해당하는 1,995,553주는 상장 직후 유통가능물량'
    re.compile(_PCT + r"\s*에?\s*해당\s*하는\s*" + _SHARES + r"\s*(?:은|는|이|가)?\s*" + _AFTER_LISTING + r"유\s*통\s*가\s*능"),
    # '유통가능 물량은 11,539,502주(공모 후 65.94%)', '유통가능주식수는 ... 3,603,650주로 ... 62.56%'
    re.compile(r"유\s*통\s*가\s*능\s*(?:물\s*량|주\s*식\s*수?)\s*(?:은|는|이|가)?\s*(?:총\s*)?" + _SHARES
               + r"\s*[(（]?\s*(?:공모\s*후\s*(?:기준\s*)?|상장\s*예정\s*주식\s*수?\s*(?:대비|의)\s*)?" + _PCT),
    # '2,370,839주(46.8%)는 상장 직후 유통가능'
    re.compile(_SHARES + r"\s*[(（]\s*(?:공모\s*후\s*(?:기준\s*)?)?" + _PCT + r"\s*[)）]\s*(?:은|는|이|가)\s*" + _AFTER_LISTING + r"유\s*통\s*가\s*능"),
]
_SUBTOTAL = re.compile(r"소\s*계|합\s*계|총\s*계|^\s*계\s*$")
_EXCLUDED = re.compile(r"불\s*가\s*능|제\s*한")
TOLERANCE_PP = 1.0
VALID_RANGE = (5.0, 95.0)


def _consistent(shares: float, pct: float, listed: float) -> bool:
    return shares > 0 and abs(shares / listed * 100 - pct) <= TOLERANCE_PP and VALID_RANGE[0] <= pct <= VALID_RANGE[1]


def from_text(text: str, listed: float) -> tuple[float, str] | None:
    """'유통가능'과 바로 이어진 (주식수, 비율) 표현에서 비율(%)과 원문 구절."""
    for pattern in _PHRASES:
        for match in pattern.finditer(text):
            shares, pct = parse_number(match.group("s")), float(match.group("p"))
            if _consistent(shares, pct, listed):
                return pct, match.group(0)
    return None


def from_tables(document: str, listed: float) -> tuple[float, str] | None:
    """'유통가능 … 소계' 행에서 주식수/상장주식수가 같은 행의 지분율과 맞으면 그 비율(%)."""
    for block in parse_blocks(document):
        if block.kind != "table" or block.table is None:
            continue
        for row in block.table.rows:
            head = " ".join(dict.fromkeys(row[:3]))
            if not _TRADABLE.search(head) or _EXCLUDED.search(head):
                continue
            if not any(_SUBTOTAL.search(cell) for cell in row[:4]):
                continue
            # 행 이름 칸은 '유통가능(물량)'과 '소계·합계'만이어야 한다('유통가능 > 벤처금융 > 소계' 같은 하위 범주 제외)
            labels = [cell for cell in row[:4] if cell.strip() and math.isnan(parse_number(cell.replace("%", "")))
                      and cell.strip() not in {"-", "－"}]
            if not all(_TRADABLE.search(cell) or _SUBTOTAL.search(cell) for cell in labels):
                continue
            percents = [parse_number(cell.replace("%", "")) for cell in row[1:]]
            percents = [value for value in percents if 0 < value <= 100]
            for cell in row[1:]:
                shares = parse_number(cell)
                if shares > 1000:
                    pct = shares / listed * 100
                    if any(abs(pct - value) <= TOLERANCE_PP for value in percents) and VALID_RANGE[0] <= pct <= VALID_RANGE[1]:
                        return pct, " | ".join(row)
    return None


def _plain_text(document: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", document)).replace("&cr;", " ")


def _read(name: str) -> list[dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def collect_one(client: CachedHttpClient, row: dict[str, str]) -> dict[str, object]:
    listed = float(row["listed_shares"])
    document = fetch_document(client, row["prospectus_rcept_no"])
    found, source = from_text(_plain_text(document), listed), "text"
    if found is None:
        found, source = from_tables(document, listed), "table"
    return {
        "stock_code": row["stock_code"], "name": row["name"], "listing_date": row["listing_date"],
        "tradable_ratio": "" if found is None else found[0] / 100, "source": "" if found is None else source,
        "evidence": "" if found is None else found[1][:300],
    }


def main() -> None:
    sample = _read("ipo_sample.csv")
    client = CachedHttpClient()
    rows = [collect_one(client, row) for row in sample]
    with (INTERIM / "tradable.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"표본 {len(rows)}건 중 산출 {sum(row['tradable_ratio'] != '' for row in rows)}건")
    print("  출처:", dict(Counter(row["source"] for row in rows)))


if __name__ == "__main__":
    main()
