import unittest
from pathlib import Path

from ipo_ml.html_tables import decode_html, extract_labeled_pairs


ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data/raw/sample"


class HtmlTableTests(unittest.TestCase):
    def test_decodes_declared_euc_kr_as_cp949(self) -> None:
        content = (SAMPLES / "38_detail_no1382.html").read_bytes()

        document = decode_html(content)

        self.assertIn("에이비엘바이오", document)

    def test_extracts_labeled_values_from_38_detail_sample(self) -> None:
        document = decode_html((SAMPLES / "38_detail_no1382.html").read_bytes())
        pairs = extract_labeled_pairs(document)

        self.assertIn(("희망공모가액", "13,000 ~ 17,000 원"), pairs)
        self.assertIn(("확정공모가", "15,000 원"), pairs)
        self.assertIn(("청약경쟁률", "0.78:1"), pairs)
        self.assertIn(("상장일", "2018.12.19"), pairs)

    def test_extracts_labeled_values_from_kind_detail_sample(self) -> None:
        document = decode_html((SAMPLES / "kind_searchListComPubofrDetail_00688.html").read_bytes())
        pairs = extract_labeled_pairs(document)

        self.assertIn(("상장일", "2013-11-21"), pairs)
        self.assertTrue(any(label == "공모가격" and "6,500" in value for label, value in pairs))


if __name__ == "__main__":
    unittest.main()