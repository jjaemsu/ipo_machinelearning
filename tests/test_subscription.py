import math
import unittest

from ipo_ml.subscription import extract_allocation, prospectus_split, subscription_measures


def table(*rows: list[str]) -> str:
    return "<TABLE>" + "".join(
        "<TR>" + "".join(f"<TD>{cell}</TD>" for cell in row) + "</TR>" for row in rows
    ) + "</TABLE>"


HEADER = [
    ["구 분", "최초 배정", "최초 배정", "청약 현황", "청약 현황", "청약 현황", "청약 현황",
     "최종 배정 현황", "최종 배정 현황", "최종 배정 현황", "최종 배정 현황"],
    ["구 분", "수량", "비율", "건수", "수량", "금액", "비율", "건수", "수량", "금액", "비율"],
]


def report(*rows: list[str]) -> str:
    return "<P>3. 청약 및 배정현황</P>" + table(["", "(단위 : 원, 주, %)"]) + table(*HEADER, *rows)


class SubscriptionTests(unittest.TestCase):
    def test_separate_format(self) -> None:
        # 탑런토탈솔루션 2024: 일반 625,000주에 615,246,290주 청약 -> 984.39 : 1 (38커뮤니케이션과 일치)
        document = report(
            ["우리사주조합", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-"],
            ["기관투자자", "1,875,000", "75.0", "2,335", "1,875,000", "33,750,000,000", "0.3",
             "2,335", "1,875,000", "33,750,000,000", "75.0"],
            ["일반투자자", "625,000", "25.0", "100,000", "615,246,290", "5,537,216,610,000", "99.7",
             "100,000", "625,000", "11,250,000,000", "25.0"],
            ["계", "2,500,000", "100", "102,335", "617,121,290", "5,570,966,610,000", "100",
             "102,335", "2,500,000", "45,000,000,000", "100"],
        )
        rows = extract_allocation(document)
        ratio, share, method = subscription_measures(rows, None, 18_000)
        self.assertEqual(method, "separate")
        self.assertAlmostEqual(ratio, 984.394064)
        self.assertAlmostEqual(share, 0.75)

    def test_combined_format_uses_prospectus_split(self) -> None:
        # 신송홀딩스 2013: 일반청약자 행에 기관+개인 합산. 투자설명서 배정 표(개인 709,732 + 기관 2,129,194)
        document = report(
            ["우리사주조합", "709,732", "20.0", "1", "709,732", "4,613,258,000", "0.36",
             "1", "709,732", "4,613,258,000", "20.0"],
            ["일반청약자", "2,838,926", "80.0", "14,685", "391,305,014", "1,264,821,415,000", "99.64",
             "14,648", "2,838,926", "18,453,019,000", "80.0"],
            ["계", "3,548,658", "100.0", "14,686", "392,014,746", "1,269,434,673,000", "100.00",
             "14,649", "3,548,658", "23,066,277,000", "100.0"],
        )
        prospectus = table(  # 최초 계획 표(합계가 다름)는 건너뛰고 합계가 같은 표를 쓴다
            ["모집대상", "배정주식수(비율)"], ["일반청약자(주2)", "482,158주 (20.0%)"],
            ["기관투자자(주3)", "1,446,472주 (60.0%)"],
        ) + table(
            ["공모대상", "주수(%)"], ["일반청약자", "709,732주 (20.0%)"], ["기관투자자", "2,129,194주 (60.0%)"],
        )
        rows = extract_allocation(document)
        split = prospectus_split(prospectus, rows["retail"].initial)
        self.assertEqual(split, (709_732, 2_129_194))
        ratio, share, method = subscription_measures(rows, split, 6_500)
        self.assertEqual(method, "combined")
        self.assertAlmostEqual(ratio, 548.34, places=2)
        self.assertAlmostEqual(share, 2_129_194 / 3_548_658)

    def test_subscribed_shares_inconsistent_with_amount(self) -> None:
        # 에코마케팅 2016: 청약수량 '9,334,350,460'은 청약금액 4.26조원과 어떤 단위로도 맞지 않는다
        document = report(
            ["일반청약", "1,100,000", "100", "26,107", "9,334,350,460", "4,255,590,221,900", "100",
             "25,986", "1,100,000", "38,500,000,000", "100"],
            ["계", "1,100,000", "100", "26,107", "9,334,350,460", "4,255,590,221,900", "100",
             "25,986", "1,100,000", "38,500,000,000", "100"],
        )
        ratio, _, method = subscription_measures(extract_allocation(document), (220_000, 880_000), 35_000)
        self.assertTrue(math.isnan(ratio))
        self.assertEqual(method, "amount_mismatch")

    def test_amount_in_thousand_won_is_accepted(self) -> None:
        # 다나와 2011: 금액을 천원 단위로 적은 보고서(청약금액/(수량x공모가) = 0.001)
        document = report(
            ["일반청약자", "1,294,782", "90.0", "21,943", "194,378,962", "2,721,305,468", "99.9",
             "18,429", "1,306,902", "18,296,628", "90.8"],
            ["계", "1,294,782", "100.0", "21,943", "194,378,962", "2,721,305,468", "100.0",
             "18,429", "1,306,902", "18,296,628", "100.0"],
        )
        _, _, method = subscription_measures(extract_allocation(document), (287_729, 1_007_053), 14_000)
        self.assertEqual(method, "combined")

    def test_combined_without_matching_prospectus_table(self) -> None:
        document = report(
            ["일반공모", "800,000", "100", "10", "8,000,000", "40,000,000,000", "100", "10", "800,000", "4,000,000,000", "100"],
            ["계", "800,000", "100", "10", "8,000,000", "40,000,000,000", "100", "10", "800,000", "4,000,000,000", "100"],
        )
        rows = extract_allocation(document)
        self.assertIsNone(prospectus_split(table(["일반청약자", "100주"], ["기관투자자", "200주"]), 800_000))
        self.assertEqual(subscription_measures(rows, None, 5_000)[2], "combined_no_split")


if __name__ == "__main__":
    unittest.main()
