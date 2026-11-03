"""희망공모가 밴드와 공모가 수정률(price revision)을 만든다.

정의(원논문 Colak, Fu, Hasan 2025의 Price Revision, Hanley 1993):
  price_revision = (확정공모가 - 최초 희망공모가 밴드 중간값) / 최초 밴드 중간값
'최초' 밴드는 수요예측 전 원래 밴드다. 수요예측 중 밴드가 정정되면 최종 투자설명서에는 정정된 밴드가 적히므로,
최종 투자설명서 이전에 낸 정정 전 원본 '증권신고서(지분증권)'('[첨부추가]' 포함) 중 가장 마지막 것에서 뽑는다.
(1년 안에 상장을 철회했다가 다시 낸 회사가 있어 가장 처음 낸 신고서가 아니라 마지막 원본을 쓴다.)
최초 신고서 원문이 없으면 최종 투자설명서의 밴드를 쓰고 band_source에 기록한다.

실행: python -m ipo_ml.price_band  (build_sample 이후, 첫 실행은 신고서 원문 약 940건을 받는다)
산출물: data/interim/price_band.csv
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from datetime import date, timedelta

from ipo_ml.cache import PROJECT_ROOT, CachedHttpClient
from ipo_ml.dart_documents import parse_blocks, parse_number
from ipo_ml.dart_filings import LOOKAHEAD_DAYS, LOOKBACK_DAYS, fetch_document, list_filings


INTERIM = PROJECT_ROOT / "data/interim"
# 원본 신고서에 첨부서류를 추가하면 DART 목록에서 원본 이름이 '[첨부추가]증권신고서(지분증권)'로 남는다(본문 전체 포함)
_ORIGINAL_FILING = re.compile(r"^(\[첨부추가\])?증권신고서\(지분증권\)$")
# '희망공모가액', '공모희망가액', '희망 공모가액 밴드', '공모희망가격' 등
_BAND_KEYWORD = re.compile(r"희\s*망\s*공\s*모\s*가|공\s*모\s*희\s*망\s*가|희\s*망\s*가\s*격|공\s*모\s*가\s*밴\s*드")
_PRICE_RANGE = re.compile(r"(\d[\d,]{2,})\s*원?\s*[~∼～]\s*(\d[\d,]{2,})\s*원")
# 키워드 뒤 이 글자 수 안에 나오는 가격 범위만 밴드로 본다
_WINDOW = 80


def extract_offer_band(document: str) -> tuple[float, float, int] | None:
    """문서의 '희망공모가 A원 ~ B원' 표기 중 가장 많이 나온 (A, B)와 그 횟수. 없으면 None."""
    pairs: Counter = Counter()
    for block in parse_blocks(document):
        text = block.text if block.kind != "table" else " ".join(
            " ".join(dict.fromkeys(row)) for row in block.table.rows
        )
        for keyword in _BAND_KEYWORD.finditer(text):
            match = _PRICE_RANGE.search(text, keyword.end(), keyword.end() + _WINDOW)
            if not match:
                continue
            low, high = parse_number(match.group(1)), parse_number(match.group(2))
            # 가격으로 볼 수 없는 범위(할인율·PER 등)를 거른다
            if low >= 100 and low < high <= low * 3:
                pairs[(low, high)] += 1
    if not pairs:
        return None
    (low, high), count = pairs.most_common(1)[0]
    return low, high, count


def price_revision(offer_price: float, band_low: float, band_high: float) -> float:
    middle = (band_low + band_high) / 2
    return (offer_price - middle) / middle


def _read(name: str) -> list[dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def collect_one(client: CachedHttpClient, row: dict[str, str]) -> dict[str, object]:
    result: dict[str, object] = {
        "stock_code": row["stock_code"], "name": row["name"], "listing_date": row["listing_date"],
        "offer_price": row["offer_price"], "original_filing_rcept_no": "", "band_source": "",
        "band_low": "", "band_high": "", "band_mentions": "",
        "final_band_low": "", "final_band_high": "", "band_revised": "", "price_revision": "", "issue": "",
    }
    issues = []
    listing = date.fromisoformat(row["listing_date"])
    filings = list_filings(client, row["corp_code"], listing - timedelta(days=LOOKBACK_DAYS),
                           listing + timedelta(days=LOOKAHEAD_DAYS))
    originals = [
        filing for filing in filings
        if _ORIGINAL_FILING.match(filing["report_nm"].strip()) and filing["rcept_no"] < row["prospectus_rcept_no"]
    ]
    original_band = None
    if originals:
        original = max(originals, key=lambda filing: filing["rcept_no"])
        result["original_filing_rcept_no"] = original["rcept_no"]
        try:
            original_band = extract_offer_band(fetch_document(client, original["rcept_no"]))
            if original_band is None:
                issues.append("최초 신고서에서 밴드 못 찾음")
        except RuntimeError as exc:
            issues.append(f"최초 신고서 원문 없음: {exc}")
    else:
        issues.append("최초 증권신고서 없음")

    final_band = extract_offer_band(fetch_document(client, row["prospectus_rcept_no"]))
    if final_band:
        result["final_band_low"], result["final_band_high"] = final_band[0], final_band[1]

    band = original_band or final_band
    if band is None:
        issues.append("밴드 없음")
    else:
        result["band_source"] = "original_filing" if original_band else "final_prospectus"
        result["band_low"], result["band_high"], result["band_mentions"] = band
        if original_band and final_band:
            result["band_revised"] = int(original_band[:2] != final_band[:2])
        offer = float(row["offer_price"])
        result["price_revision"] = price_revision(offer, band[0], band[1])
    result["issue"] = "; ".join(issues)
    return result


def main() -> None:
    sample = _read("ipo_sample.csv")
    client = CachedHttpClient()
    rows = []
    for index, row in enumerate(sample, start=1):
        rows.append(collect_one(client, row))
        if index % 50 == 0:
            print(f"[{index}/{len(sample)}] 진행 중", flush=True)
    with (INTERIM / "price_band.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    found = [row for row in rows if row["price_revision"] != ""]
    print(f"표본 {len(rows)}건 중 공모가 수정률 산출 {len(found)}건")
    print("  밴드 출처:", dict(Counter(row["band_source"] for row in found)))
    print("  밴드 정정(최초 != 최종):", sum(1 for row in found if row["band_revised"] == 1))
    print("  이슈:", Counter(issue for row in rows for issue in str(row["issue"]).split("; ") if issue).most_common(8))


if __name__ == "__main__":
    main()
