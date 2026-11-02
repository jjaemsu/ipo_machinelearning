import unittest
from dataclasses import replace
from pathlib import Path

from ipo_ml.kind_listings import parse_listing_page


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data/raw/sample/kind_list_2025-12_sub.html"


class KindListingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.listings, self.total = parse_listing_page(SAMPLE.read_text(encoding="utf-8"))
        self.first = self.listings[0]

    def test_all_rows_on_page_are_parsed(self) -> None:
        self.assertEqual((len(self.listings), self.total), (23, 23))

    def test_row_fields_and_market_icon(self) -> None:
        self.assertEqual(
            (self.first.name, self.first.market, self.first.listing_date, self.first.stock_code),
            ("아크릴", "KOSDAQ", "2025-12-16", "0007C0"),
        )
        self.assertEqual(self.first.offer_price, 19_500)
        self.assertEqual(self.first.offer_amount_thousand_won, 42_120_000)
        self.assertEqual(self.first.kind_bzprocsno, "20250114000444")
        self.assertEqual(self.first.exclude_reason, "")

    def test_index_icon_after_name_does_not_override_market(self) -> None:
        aimed = next(listing for listing in self.listings if listing.name == "에임드바이오")
        self.assertEqual(aimed.market, "KOSDAQ")

    def test_missing_required_column_is_an_error(self) -> None:
        html = SAMPLE.read_text(encoding="utf-8").replace(",공모금액 (천원),최초상장주식수 (주)'", "'")
        with self.assertRaisesRegex(ValueError, "필요한 컬럼"):
            parse_listing_page(html)

    def test_depositary_receipt_is_excluded(self) -> None:
        receipts = [listing for listing in self.listings if listing.security_type == "주식예탁증권"]
        self.assertTrue(receipts)
        self.assertTrue(all(listing.exclude_reason == "증권구분:주식예탁증권" for listing in receipts))

    def test_exclusion_rules(self) -> None:
        cases = {
            "증권구분:외국주권": replace(self.first, security_type="외국주권", nationality="홍콩"),
            "국적:미국": replace(self.first, nationality="미국"),
            "증권구분:부동산투자회사": replace(self.first, security_type="부동산투자회사"),
            "시장:KONEX": replace(self.first, market="KONEX"),
            "상장유형:이전상장": replace(self.first, listing_type="이전상장"),
            "SPAC": replace(self.first, name="엔에이치스펙5호", industry="금융 지원 서비스업"),
            "공모없음": replace(self.first, name="BS금융지주", offer_price=0),
            "부동산": replace(self.first, name="자이에스앤디", industry="부동산 임대 및 공급업"),
        }
        for reason, listing in cases.items():
            self.assertEqual(listing.exclude_reason, reason, listing.name)
        self.assertEqual(replace(self.first, name="골든브릿지이안5호", industry="금융 지원 서비스업").exclude_reason, "SPAC")
        self.assertEqual(replace(self.first, name="제이엘케이인스펙션").exclude_reason, "")
        self.assertEqual(replace(self.first, name="한국자산신탁", industry="기타 금융업").exclude_reason, "부동산")


if __name__ == "__main__":
    unittest.main()
