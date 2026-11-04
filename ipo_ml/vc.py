"""최종 투자설명서의 주주·보호예수 표에서 VC 투자 여부(VC 더미)를 만든다.

  vc_backed = 1  주주·보호예수(유통제한) 표에 벤처금융·벤처캐피탈·창업투자회사·신기술사업금융업자 보유 주식이 있으면
  vc_backed = 0  없으면

판정: 표의 행 이름 칸(앞 3칸)에 '벤처금융', '벤처캐피탈', '벤처투자', '창업투자', '신기술사업금융'이 있고, 같은 행에
1,000주 이상인 숫자가 있으며, 그 표의 헤더에 주식수·지분율·보호예수·의무보유·유통 중 하나가 있을 때.
표에 없으면 본문에서 같은 단어 뒤 60자 안(같은 문장)에 1,000주 이상의 'N주'가 있을 때
(초기 문서는 '벤처금융이 보유한 주식 200,000주'처럼 본문에만 적은 경우가 있다).
한계: '벤처금융 및 전문투자자'처럼 사모펀드 등 전문투자자가 함께 묶인 표기가 있어 순수 VC보다 넓게 잡힐 수 있다.
근거 행은 evidence 열에 남긴다.

실행: python -m ipo_ml.vc  (build_sample 이후, 원문은 dart_filings가 받아 둔 캐시를 쓴다)
산출물: data/interim/vc.csv
"""

from __future__ import annotations

import csv
import re

from ipo_ml.cache import PROJECT_ROOT, CachedHttpClient
from ipo_ml.dart_documents import parse_blocks, parse_number
from ipo_ml.dart_filings import fetch_document


INTERIM = PROJECT_ROOT / "data/interim"
_VC = re.compile(
    r"벤\s*처\s*(금\s*융|캐\s*피\s*탈|투\s*자)|창\s*업\s*투\s*자|신\s*기\s*술\s*사\s*업\s*금\s*융"
)
_HOLDING_TABLE = re.compile(r"주\s*식\s*수|지\s*분\s*율|보\s*호\s*예\s*수|의\s*무\s*보\s*유|유\s*통|소\s*유\s*주\s*식")
MIN_SHARES = 1000


def vc_evidence(document: str) -> str | None:
    """VC 보유 주식이 있는 첫 행(근거). 없으면 None."""
    for block in parse_blocks(document):
        if block.kind != "table" or block.table is None or len(block.table.rows) < 2:
            continue
        header = " ".join(" ".join(row) for row in block.table.rows[:3])
        if not _HOLDING_TABLE.search(header):
            continue
        for row in block.table.rows:
            head = " ".join(dict.fromkeys(row[:3]))
            if _VC.search(head) and any(parse_number(cell) >= MIN_SHARES for cell in row[1:]):
                return " | ".join(row)[:300]
    return None


_TEXT_VC = re.compile(
    r"(?:벤\s*처\s*(?:금\s*융|캐\s*피\s*탈)|창\s*업\s*투\s*자|신\s*기\s*술\s*사\s*업\s*금\s*융)[^.]{0,60}?(\d{1,3}(?:,\d{3})+)\s*주"
)


def vc_text_evidence(document: str) -> str | None:
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", document)).replace("&cr;", " ")
    for match in _TEXT_VC.finditer(text):
        if parse_number(match.group(1)) >= MIN_SHARES:
            return match.group(0)[:300]
    return None


def _read(name: str) -> list[dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def main() -> None:
    sample = _read("ipo_sample.csv")
    client = CachedHttpClient()
    rows = []
    for row in sample:
        document = fetch_document(client, row["prospectus_rcept_no"])
        evidence = vc_evidence(document) or vc_text_evidence(document)
        rows.append({
            "stock_code": row["stock_code"], "name": row["name"], "listing_date": row["listing_date"],
            "vc_backed": int(evidence is not None), "evidence": evidence or "",
        })
    with (INTERIM / "vc.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    by_market: dict[str, list[int]] = {}
    markets = {row["stock_code"]: row["market"] for row in sample}
    for row in rows:
        counts = by_market.setdefault(markets[row["stock_code"]], [0, 0])
        counts[0] += 1
        counts[1] += row["vc_backed"]
    print(f"표본 {len(rows)}건 중 VC 보유 {sum(row['vc_backed'] for row in rows)}건")
    print("  시장별(VC/전체):", {market: f"{vc}/{total}" for market, (total, vc) in by_market.items()})


if __name__ == "__main__":
    main()
