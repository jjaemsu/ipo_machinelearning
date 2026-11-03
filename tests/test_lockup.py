import math
import unittest

from ipo_ml.lockup import extract_lockup, resolve


def table(*rows: list[str]) -> str:
    return "<TABLE>" + "".join(
        "<TR>" + "".join(f"<TD>{cell}</TD>" for cell in row) + "</TR>" for row in rows
    ) + "</TABLE>"


def lockup_of(document: str, demand_total: float) -> tuple[float, float, str]:
    return resolve(extract_lockup(document, demand_total), demand_total)


class LockupTests(unittest.TestCase):
    def test_single_column_table_with_reported_ratio(self) -> None:
        # 2014~2020 양식: 확약 행과 신청수량 열 하나, 미확약 행 없음. 비율 행은 [건수 비율, 수량 비율]
        document = "<P>(다) 의무보유확약 신청내역</P>" + table(
            ["구분", "참여건수(건)", "신청수량(주)"],
            ["6개월 확약", "8", "8,759,000"],
            ["3개월 확약", "64", "74,599,000"],
            ["1개월 확약", "44", "47,797,000"],
            ["2주일 확약", "-", "-"],
            ["합계", "116", "131,155,000"],
            ["총 수량 대비 비율(%)", "14.3%", "13.9%"],
        )
        self.assertEqual(lockup_of(document, 943_560_000), (131_155_000, 83_358_000, "reported_match"))

    def test_typo_cell_uses_total_row_matching_reported_ratio(self) -> None:
        # 아모센스 2021: '15일' 셀 오타(217,530,000), 합계 5,835,000 = 원문 비율 2.57%
        document = "<P>(다) 의무보유 확약 신청내역</P>" + table(
            ["구 분", "신청수량(주)"], ["15일", "217,530,000"], ["1개월", "3,890,000"], ["3개월", "-"],
            ["총합계", "5,835,000"], ["총 신청수량 대비 비율(%)", "2.57%"],
        )
        committed, long, check = lockup_of(document, 227_255_000)
        self.assertEqual((committed, check), (5_835_000, "reported_match_total_row"))
        self.assertTrue(math.isnan(long))

    def test_split_wide_table_uses_demand_total_column(self) -> None:
        # 2025 양식: 열이 많아 표가 둘로 나뉘고, 마지막 표의 마지막 수량 열이 전체 합계
        document = "<P>(다) 의무보유 확약기간별 수요예측 참여 내역</P>" + table(["(단위: 건, 주, %)"]) + table(
            ["구분", "운용사", "운용사", "운용사"],
            ["구분", "건수", "수량", "신청가격"],
            ["6 개월 확약", "14", "46,880,000", "3,986"],
            ["15 일 확약", "1", "4,725,000", "3,600"],
            ["미확약", "18", "75,892,000", "3,644"],
            ["합계", "33", "127,497,000", "3,641"],
        ) + table(
            ["6 개월 확약", "-", "-", "29", "70,633,000"],
            ["15 일 확약", "2", "9,225,000", "39", "122,526,000"],
            ["미확약", "128", "501,495,000", "1,999", "4,584,954,000"],
            ["합계", "130", "510,720,000", "2,067", "4,778,113,000"],
        ) + "<P>(라) 주당 확정 공모가액의 결정 상기와 같은 수요예측 결과 및 시장상황 등을 고려하여 결정하였습니다.</P>"
        self.assertEqual(lockup_of(document, 4_778_113_000), (193_159_000, 70_633_000, "table_total_match"))

    def test_wide_table_with_missing_total_cells(self) -> None:
        # 필에너지 2023: 합계 열의 일부 확약 셀이 '-'로 비어 있어 합계 - 미확약을 쓴다
        document = "<P>(다) 의무보유 확약 기관수 및 신청수량</P>" + table(
            ["구분", "운용사", "운용사", "합계", "합계"],
            ["구분", "건수", "수량", "건수", "수량"],
            ["6개월 확약", "49", "90,000", "49", "90,000"],
            ["3개월 확약", "122", "228,000", "122", "-"],
            ["미확약", "108", "682,000", "108", "682,000"],
            ["합 계", "279", "1,000,000", "279", "1,000,000"],
        )
        committed, long, check = lockup_of(document, 1_000_000)
        self.assertEqual((committed, check), (318_000, "row_sum_mismatch_total_minus_uncommitted"))
        self.assertTrue(math.isnan(long))

    def test_count_only_and_allotment_tables_are_missing(self) -> None:
        counts = "<P>③ 의무보유확약 신청내역</P>" + table(
            ["구분", "신청기관(개)", "비고"], ["3개월 확약", "50", "-"], ["합계", "50", "-"],
            ["총 신청수량 대비 비율", "33.54%", "-"],
        )
        mislabeled = "<P>(다) 의무보유 확약 신청내역</P>" + table(
            ["구 분", "신청수량(주)"], ["1개월", "3"], ["3개월", "24"], ["총합계", "27"],
        )
        allotment = "<P>③ 의무보유 확약 기관수 및 배정수량</P>" + table(
            ["구분", "기관수(개)", "배정수량(주)"], ["15일 확약", "2", "150,500"], ["합계", "2", "150,500"],
        )
        for document, rule in ((counts, "count_only"), (mislabeled, "count_only"), (allotment, "allotment")):
            committed, _, check = lockup_of(document, 500_000_000)
            self.assertTrue(math.isnan(committed), rule)
            self.assertEqual(check, rule)

    def test_reported_ratio_far_from_every_candidate_is_missing(self) -> None:
        document = "<P>(다) 의무보유 확약 기관수</P>" + table(
            ["구분", "신청수량(주)"], ["3개월 확약", "274,434,000"], ["1개월 확약", "341,895,000"],
            ["합계", "1,706,086,852"], ["총 신청수량 대비 비율(%)", "27.2%"],
        )
        committed, _, check = lockup_of(document, 2_511_679_852)
        self.assertTrue(math.isnan(committed))
        self.assertEqual(check, "reported_mismatch")

    def test_no_commitment_with_dash_total(self) -> None:
        # 에이치엔티 2016: 확약·합계가 모두 '-'이고 미확약 행이 비율 행 뒤에 온다 -> 확약률 0
        document = "<P>③ 의무보유 확약 기관수 및 신청수량</P>" + table(
            ["구분", "기관수(개)", "신청수량(주)"], ["15일 확약", "-", "-"], ["1개월 확약", "-", "-"],
            ["합계", "-", "-"], ["총 건수 대비율", "-", "-"], ["미확약", "370", "124,863,000"],
        )
        self.assertEqual(lockup_of(document, 124_863_000), (0, 0, "table_total_match"))

    def test_small_ratio_needs_relative_closeness(self) -> None:
        # 계산 0.02%와 원문 0.36%는 2%p 안이지만 같은 값으로 보지 않는다
        document = "<P>(다) 의무보유확약 신청내역</P>" + table(
            ["구분", "신청수량(주)"], ["1개월 확약", "10,000"], ["합계", "10,000"], ["총 신청수량 대비 비율", "0.36%"],
        )
        committed, _, check = lockup_of(document, 46_116_000)
        self.assertTrue(math.isnan(committed))
        self.assertEqual(check, "reported_mismatch")

    def test_procedure_text_only(self) -> None:
        # 2010~2013 투자설명서: 확약 절차 설명만 있고 결과 표가 없다
        document = "<P>금번 수요예측에 참여하는 기관투자자는 15일 또는 1개월의 의무보유기간을 확약할 수 있습니다.</P>" + table(
            ["주1)", "의무보유 확약기간, 공모 참여실적 등을 종합적으로 고려하여 배정"],
        )
        self.assertIsNone(extract_lockup(document, demand_total=1_000_000))


if __name__ == "__main__":
    unittest.main()
