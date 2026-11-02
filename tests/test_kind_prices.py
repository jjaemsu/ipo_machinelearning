import unittest
from dataclasses import replace
from pathlib import Path

from ipo_ml.kind_prices import first_day_return, parse_price_page


ROOT = Path(__file__).resolve().parents[1]
# KIND 공모가 대비 주가정보, 상장일 2024-11-01~2024-11-05 조회 응답
SAMPLE = ROOT / "data/raw/sample/kind_pubprcCmpStkprc_2024-11-01_05.html"


class KindPriceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.prices, self.total = parse_price_page(SAMPLE.read_text(encoding="utf-8"))
        self.toprun = next(price for price in self.prices if price.name == "탑런토탈솔루션")

    def test_all_rows_are_parsed(self) -> None:
        self.assertEqual((len(self.prices), self.total), (3, 3))

    def test_row_fields(self) -> None:
        self.assertEqual((self.toprun.isurcd, self.toprun.listing_date), ("33668", "2024-11-01"))
        self.assertEqual((self.toprun.offer_price, self.toprun.adj_offer_price), (18_000, 9_000))
        self.assertEqual((self.toprun.open, self.toprun.close, self.toprun.close_return_pct), (7_560, 6_870, -23.7))

    def test_adjusted_listing_uses_kind_return(self) -> None:
        self.assertAlmostEqual(first_day_return(self.toprun), -0.237)

    def test_unadjusted_listing_uses_prices(self) -> None:
        hem = next(price for price in self.prices if price.name == "에이치이엠파마")
        self.assertAlmostEqual(first_day_return(hem), 16_400 / 23_000 - 1)

    def test_missing_adjusted_offer_is_missing(self) -> None:
        self.assertIsNone(first_day_return(replace(self.toprun, adj_offer_price=0.0)))


if __name__ == "__main__":
    unittest.main()
