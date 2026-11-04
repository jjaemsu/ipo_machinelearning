import math
import unittest

from ipo_ml.price_demand import classify, high_price_demand
from ipo_ml.vc import vc_evidence, vc_text_evidence


def table(*rows: list[str]) -> str:
    return "<TABLE>" + "".join(
        "<TR>" + "".join(f"<TD>{cell}</TD>" for cell in row) + "</TR>" for row in rows
    ) + "</TABLE>"


class ClassifyTests(unittest.TestCase):
    def test_price_buckets(self) -> None:
        self.assertEqual(classify("67,000원 이상", 67_000), "high")
        self.assertEqual(classify("61,000원 이상 67,000원 미만", 67_000), "low")
        self.assertEqual(classify("61,000원 미만", 67_000), "low")
        self.assertEqual(classify("가격미제시", 67_000), "unpriced")
        self.assertEqual(classify("10,300원 이상 ~ 11,000원 미만", 10_300), "high")
        # 밴드 상단(14,000)이 구간 안에 걸치면 나눌 수 없다
        self.assertEqual(classify("12,000원 이상 ~ 15,000원 미만", 14_000), "straddle")

    def test_band_relative_buckets(self) -> None:
        for label in ("밴드상단초과", "밴드상단 초과", "밴드상단", "밴드 상위75% 초과~100% 이하", "밴드 상위 75% 초과 ~ 100% 미만"):
            self.assertEqual(classify(label, 10_000), "high", label)
        for label in ("밴드 상위50% 초과~75% 이하", "밴드 중간값", "밴드하단미만", "밴드 하위 75% 미만~100% 이상"):
            self.assertEqual(classify(label, 10_000), "low", label)


class HighPriceDemandTests(unittest.TestCase):
    def test_price_table(self) -> None:
        # 실리콘웍스 2010: 67,000원 이상 19,138,000 + 가격미제시 18,698,000 / 39,252,000
        document = "<P>② 수요예측 신청가격 분포</P>" + table(
            ["가격", "건수", "건수비중", "참여수량", "비중"],
            ["61,000원 미만", "3", "1.75%", "95,000", "0.24%"],
            ["61,000원 이상 67,000원 미만", "17", "9.94%", "1,321,000", "3.37%"],
            ["67,000원 이상", "71", "41.52%", "19,138,000", "48.76%"],
            ["가격미제시", "80", "46.78%", "18,698,000", "47.64%"],
            ["합계", "171", "100.00%", "39,252,000", "100.00%"],
        )
        value, check = high_price_demand(document, 67_000, 39_252_000)
        self.assertEqual(check, "ok")
        self.assertAlmostEqual(value, (19_138_000 + 18_698_000) / 39_252_000)

    def test_bucket_sum_must_match_total(self) -> None:
        document = "<P>② 수요예측 신청가격 분포</P>" + table(
            ["구분", "신청수량(주)"], ["10,000원 이상", "500"], ["10,000원 미만", "400"], ["합계", "1,000"],
        )
        value, check = high_price_demand(document, 10_000, 1_000)
        self.assertTrue(math.isnan(value))
        self.assertEqual(check, "sum_mismatch")


class VcTests(unittest.TestCase):
    def test_vc_row_in_holding_table(self) -> None:
        document = table(
            ["구분", "주주명", "주식수", "지분율"],
            ["최대주주", "홍길동", "2,000,000", "40.00%"],
            ["벤처금융", "에이티넘뉴패러다임투자조합", "635,000", "11.69%"],
        )
        self.assertIn("벤처금융", vc_evidence(document))

    def test_no_vc_or_vc_word_outside_holding_table(self) -> None:
        holdings = table(["구분", "주주명", "주식수", "지분율"], ["최대주주", "홍길동", "2,000,000", "40.00%"])
        # 자금 사용 목적 표 등 주식 보유와 무관한 표의 '벤처투자' 언급은 세지 않는다
        other = table(["항목", "금액(원)"], ["벤처투자 출자", "1,500,000,000"])
        self.assertIsNone(vc_evidence(holdings + other))

    def test_vc_in_text_only(self) -> None:
        self.assertIsNotNone(vc_text_evidence("<P>벤처금융이 보유하고 있는 주식 200,000주는 상장 후 1개월간 매도가 제한됩니다.</P>"))
        # 수량이 없는 제도 설명 문장은 세지 않는다
        self.assertIsNone(vc_text_evidence("<P>벤처금융 또는 전문투자자가 투자한 주식은 상장 후 1개월간 매도가 제한됩니다.</P>"))


if __name__ == "__main__":
    unittest.main()
