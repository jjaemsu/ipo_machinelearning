import unittest
from pathlib import Path

from ipo_ml.dart_documents import read_document_zip
from ipo_ml.price_band import extract_offer_band, price_revision


ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data/raw/sample"


class PriceBandTests(unittest.TestCase):
    def test_most_frequent_band_in_table_and_text(self) -> None:
        document = (
            "<TABLE><TR><TD>공모희망가액</TD><TD>32,500원 ~ 34,500원</TD></TR></TABLE>"
            "<P>공모 희망가액 범위를 32,500원~34,500원으로 제시하였으며</P>"
            # 할인율·PER 범위는 가격이 아니다
            "<P>희망공모가액을 산출함에 있어 42.9% ~ 33.3%의 할인율을 적용</P>"
        )
        self.assertEqual(extract_offer_band(document), (32_500, 34_500, 2))

    def test_no_band(self) -> None:
        self.assertIsNone(extract_offer_band("<P>확정공모가액 12,000원</P>"))

    def test_final_prospectus_samples(self) -> None:
        # 2011 하이마트(공모가 51,000원, 밴드 하회), 2024 탑런토탈솔루션(공모가 18,000원, 밴드 상회)
        expected = {"20110617000288": (59_000, 67_700), "20241022000215": (12_000, 14_000)}
        for rcept_no, (low, high) in expected.items():
            band = extract_offer_band(read_document_zip((SAMPLES / f"dart_document_{rcept_no}.zip").read_bytes()))
            self.assertEqual(band[:2], (low, high), rcept_no)

    def test_price_revision(self) -> None:
        self.assertAlmostEqual(price_revision(7_800, 6_500, 7_500), 7_800 / 7_000 - 1)
        self.assertAlmostEqual(price_revision(10_000, 13_000, 14_600), 10_000 / 13_800 - 1)


if __name__ == "__main__":
    unittest.main()
