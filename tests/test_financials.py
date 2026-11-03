import math
import unittest

from ipo_ml.financials import (
    StandardRecord,
    build_features,
    correct_units,
    filing_anchor_offset,
    freshness,
    ki_year_offsets,
    parse_period,
    reclassify_off_cycle_annuals,
    standard_item,
)


def record(item, value, basis="consolidated", kind="annual", year=2023, end_month=12, table=0, months=None):
    return StandardRecord(
        stock_code="336680", rcept_no="20241022000215", table_index=table, basis=basis, item=item,
        source_item=item, period="", period_kind=kind, fiscal_year=year, end_month=end_month,
        months=months or (12 if kind == "annual" else end_month), audited=1 if kind == "annual" else None,
        value=value, raw="", unit="원", unit_inferred=0, year_inferred=0,
    )


def asset_row(code, raw, unit):
    return {"stock_code": code, "item": "자산총계", "raw": raw, "unit": unit, "value": ""}


class UnitCorrectionTests(unittest.TestCase):
    def setUp(self) -> None:
        # 정상 종목 30개: 자산이 공모금액의 약 0.2~20배(실제 표본의 1~99% 범위)
        self.rows = [asset_row(f"N{i:02d}", f"{round(10 * 100 ** (i / 29)):,}", "억원") for i in range(30)]
        self.offers = {f"N{i:02d}": 50e8 for i in range(30)}

    def test_impossible_declared_unit_is_corrected_when_one_unit_fits(self) -> None:
        rows = self.rows + [
            asset_row("KODM", "24,052,530", "원"),  # 원 표기인데 천원 값: 자산 240억, 공모 47억
            asset_row("NANO", "40,320,582,119", "백만원"),  # 백만원으로 읽혔는데 원 값: 자산 403억, 공모 266억
        ]
        offers = {**self.offers, "KODM": 47e8, "NANO": 266.5e8}
        self.assertEqual(correct_units(rows, offers), {("KODM", "원"): "천원", ("NANO", "백만원"): "원"})

    def test_plausible_unit_is_kept(self) -> None:
        # 자산이 공모금액의 0.09배(공모 규모가 큰 소형사)는 고치지 않는다
        rows = self.rows + [asset_row("SMAL", "3,354", "백만원")]
        self.assertEqual(correct_units(rows, {**self.offers, "SMAL": 383e8}), {})


class OffCycleAnnualTests(unittest.TestCase):
    def test_half_year_labelled_period_end_becomes_interim_and_opening_balance_is_dropped(self) -> None:
        records = [
            record("revenue", 2.73e9, year=2023, months=12),
            record("revenue", 2.22e9, year=2024, end_month=6),  # '2024년 06월 30일 제9(당)기말'
            record("total_assets", 5e9, year=2013, end_month=1),  # '2013.01.01(제5기말)' 기초 잔액
        ]
        records[1] = records[1].__class__(**{**records[1].__dict__, "period": "2024년 06월 30일제9(당)기말"})
        records[2] = records[2].__class__(**{**records[2].__dict__, "period": "2013.01.01(제5기말)"})
        fixed = reclassify_off_cycle_annuals(records)
        self.assertEqual(len(fixed), 2)
        self.assertEqual((fixed[1].period_kind, fixed[1].months), ("interim", 6))

    def test_explicit_twelve_month_range_is_kept(self) -> None:
        # 결산월을 3월에서 12월로 바꾼 회사의 '제22기(2012.4.1~2013.3.31)'
        records = [record("revenue", 1.0, year=2013), record("revenue", 2.0, year=2014),
                   record("revenue", 3.0, year=2013, end_month=3)]
        records[2] = records[2].__class__(**{**records[2].__dict__, "period": "제22기(2012.4.1~2013.3.31)"})
        self.assertEqual(reclassify_off_cycle_annuals(records)[2].period_kind, "annual")


class ParsePeriodTests(unittest.TestCase):
    def test_period_strings(self) -> None:
        cases = {
            "2009년 (제8기)": ("annual", 2009, 12, 12),
            "제20기2023년 1월 1일~2023년 12월 31일": ("annual", 2023, 12, 12),
            "제21기2024년 6월 말": ("interim", 2024, 6, 6),
            "2010년 1/4분기 (제13기)": ("interim", 2010, 3, 3),
            "2010연도 (제11기 1사분기)": ("interim", 2010, 3, 3),
            "2011년 1Q (제25기)": ("interim", 2011, 3, 3),
            "제33기 2009년 3분기말": ("interim", 2009, 9, 9),
            "2016.1.1 ∼ 2016.4.30": ("interim", 2016, 4, 4),
            "2024.12.31 제13기말": ("annual", 2024, 12, 12),
            "FY2015 (제12기)": ("annual", 2015, 12, 12),
            "2022년 7월 1일~2023년 6월 30일": ("annual", 2023, 6, 12),
        }
        for text, (kind, year, end_month, months) in cases.items():
            period = parse_period(text)
            self.assertEqual((period.kind, period.fiscal_year, period.end_month, period.months),
                             (kind, year, end_month, months), text)

    def test_unused_columns(self) -> None:
        for text in ("2018년 기초 [K-GAAP]", "제 11기 3분기 [3개월]", "2019년 분기(제4기 분기)", "설립일"):
            self.assertEqual(parse_period(text, 1998).kind, "other", text)

    def test_unaudited_annual(self) -> None:
        self.assertEqual(parse_period("제19기2022년 12월 말(감사받지 아니한 재무제표)").audited, 0)

    def test_year_from_ki_number(self) -> None:
        offset = ki_year_offsets(["2024년 반기(제26기 반기)", "2023년(제 25기)"])
        self.assertEqual(offset, 1998)
        self.assertEqual(parse_period("제 26(당) 반기말", offset).fiscal_year, 2024)

    def test_year_from_filing_date_when_document_has_no_year(self) -> None:
        # 제출 2010-01, 최신 열 제14기 3분기(9월) -> 제14기 = 2009년
        self.assertEqual(filing_anchor_offset(["제14기 3분기", "제13기", "제12기"], "20100113"), 2009 - 14)


class StandardItemTests(unittest.TestCase):
    def test_item_names(self) -> None:
        cases = {
            "자산총계": "total_assets", "부채총계": "total_liabilities", "자본총계": "total_equity",
            "매출액": "revenue", "영업수익": "revenue", "매출액(영업수익)": "revenue",
            "영업이익(영업손실)": "operating_income", "영업손실": "operating_income",
            "당(분)기순이익": "net_income", "당기(분기)순이익": "net_income", "연결총당기순이익": "net_income",
            "당기순이익(당기순손실)": "net_income", "법인세차감전순이익": "pretax_income",
            "이익잉여금(결손금)": "retained_earnings",
        }
        for name, code in cases.items():
            self.assertEqual(standard_item(name), code, name)
        for name in ("매출총이익", "매출원가", "기본주당순이익", "지배회사지분순이익", "부채와자본총계", "총포괄이익"):
            self.assertIsNone(standard_item(name), name)


class BuildFeaturesTests(unittest.TestCase):
    def test_latest_balance_sheet_and_last_annual_flows(self) -> None:
        records = [
            # 최신 시점(2024년 6월 말) 재무상태표
            record("total_assets", 390e9, kind="interim", year=2024, end_month=6),
            record("total_liabilities", 290e9, kind="interim", year=2024, end_month=6),
            record("total_equity", 100e9, kind="interim", year=2024, end_month=6),
            # 연간
            record("total_assets", 375.8e9), record("total_liabilities", 281.3e9), record("total_equity", 94.5e9),
            record("revenue", 513.9e9), record("operating_income", 29.7e9), record("net_income", 22.65e9),
            record("revenue", 482.5e9, year=2022),
            # 반기 손익은 쓰지 않는다
            record("revenue", 255.6e9, kind="interim", year=2024, end_month=6),
            # 별도 재무는 연결이 있으면 쓰지 않는다
            record("total_assets", 185e9, basis="separate"),
        ]
        [row] = build_features(records)

        self.assertEqual((row["fin_basis"], row["bs_period_end"], row["fy_year"]), ("consolidated", "2024-06", 2023))
        self.assertEqual(row["bs_total_assets"], 390e9)
        self.assertEqual(row["fy_revenue"], 513.9e9)
        self.assertAlmostEqual(row["revenue_growth"], 513.9 / 482.5 - 1)
        self.assertAlmostEqual(row["debt_to_equity"], 2.9)
        # ROA는 같은 연도끼리: 2023 순이익 / 2023년 말 자산
        self.assertAlmostEqual(row["roa"], 22.65 / 375.8)
        self.assertEqual(row["loss_firm"], 0)

    def test_fresher_separate_statements_win_over_stale_consolidated(self) -> None:
        # 오로스테크놀로지 2021: 연결은 2018년만, 별도는 2020년 9월 말까지
        [row] = build_features([
            record("total_assets", 50e9, year=2018), record("revenue", 30e9, year=2018), record("net_income", 1e9, year=2018),
            record("total_assets", 80e9, basis="separate", kind="interim", year=2020, end_month=9),
            record("total_assets", 70e9, basis="separate", year=2019),
            record("revenue", 40e9, basis="separate", year=2019), record("net_income", 7e9, basis="separate", year=2019),
            record("revenue", 30e9, basis="separate", year=2018),
        ])
        self.assertEqual((row["fin_basis"], row["bs_period_end"], row["fy_year"]), ("separate", "2020-09", 2019))
        self.assertAlmostEqual(row["roa"], 0.1)
        self.assertAlmostEqual(row["revenue_growth"], 40 / 30 - 1)

    def test_same_balance_point_prefers_newer_annual_flows_then_consolidated(self) -> None:
        # 이엠넷 2011: 두 기준 모두 2011년 6월 말까지 있지만 연결 손익은 2008년, 별도 손익은 2010년까지
        stale = [
            record("total_assets", 10e9, kind="interim", year=2011, end_month=6),
            record("revenue", 5e9, year=2008),
            record("total_assets", 9e9, basis="separate", kind="interim", year=2011, end_month=6),
            record("revenue", 6e9, basis="separate", year=2010),
        ]
        [row] = build_features(stale)
        self.assertEqual((row["fin_basis"], row["fy_year"]), ("separate", 2010))
        # 시점과 손익 연도가 모두 같으면 연결
        same = [record("total_assets", 10e9), record("revenue", 5e9),
                record("total_assets", 9e9, basis="separate"), record("revenue", 4e9, basis="separate")]
        [row] = build_features(same)
        self.assertEqual(row["fin_basis"], "consolidated")

    def test_basis_without_annual_flows_is_not_chosen(self) -> None:
        # 별도 표에 최신 재무상태표만 있고 손익이 없으면 손익이 있는 연결을 쓴다
        [row] = build_features([
            record("total_assets", 10e9), record("revenue", 5e9),
            record("total_assets", 9e9, basis="separate", kind="interim", year=2024, end_month=6),
        ])
        self.assertEqual((row["fin_basis"], row["fy_year"]), ("consolidated", 2023))

    def test_split_fiscal_year_is_combined(self) -> None:
        # LG에너지솔루션: 2020년 = 설립 전 1~11월 + 제1기 12월. 1~9월(9개월) 비교 열은 합치지 않는다
        [row] = build_features([
            record("total_assets", 19.94e12, year=2020),
            record("total_assets", 23.61e12, kind="interim", year=2021, end_month=9),
            record("revenue", 11.109e12, kind="interim", year=2020, end_month=11, months=11),
            record("revenue", 1.461e12, kind="interim", year=2020, end_month=12, months=1),
            record("revenue", 8.212e12, kind="interim", year=2020, end_month=9, months=9),
            record("net_income", 0.0024e12, kind="interim", year=2020, end_month=11, months=11),
            record("net_income", -0.4518e12, kind="interim", year=2020, end_month=12, months=1),
            record("revenue", 8.396e12, year=2019), record("net_income", -0.4279e12, year=2019),
        ])
        self.assertEqual((row["fy_year"], row["fy_combined"]), (2020, 1))
        self.assertAlmostEqual(row["fy_revenue"], 12.570e12)
        self.assertAlmostEqual(row["roa"], -0.4494e12 / 19.94e12)
        self.assertAlmostEqual(row["revenue_growth"], 12.570 / 8.396 - 1)

    def test_non_contiguous_periods_are_not_combined(self) -> None:
        # 1~9월 + 12월은 이어지지 않으므로 2020년 연간이 아니다 -> 마지막 연간은 2019년
        [row] = build_features([
            record("total_assets", 10e9, year=2019),
            record("revenue", 9e9, kind="interim", year=2020, end_month=9, months=9),
            record("revenue", 1e9, kind="interim", year=2020, end_month=12, months=1),
            record("revenue", 8e9, year=2019),
        ])
        self.assertEqual((row["fy_year"], row["fy_combined"]), (2019, 0))

    def test_freshness_flags(self) -> None:
        # 제출 2024-10: 2024년 6월 말 재무상태표(4개월), 2023년 연간 손익 -> 정상
        self.assertEqual(freshness("20241022000215", (2024, 6), 2023), (4, 0))
        # 제출 2010-07인데 재무상태표가 2008년 말(19개월) -> 오래됨
        self.assertEqual(freshness("20100720000001", (2008, 12), 2008), (19, 1))
        # 제출 2022-01: 감사 전이므로 기대 연도는 2020. 2019년 손익이면 오래됨
        self.assertEqual(freshness("20220114000408", (2021, 9), 2019), (4, 1))
        self.assertEqual(freshness("20220114000408", (2021, 9), 2020), (4, 0))

    def test_negative_equity_has_no_debt_ratio(self) -> None:
        [row] = build_features([
            record("total_assets", 10e9), record("total_liabilities", 12e9), record("total_equity", -2e9),
            record("revenue", 5e9), record("net_income", -3e9),
        ])
        self.assertTrue(math.isnan(row["debt_to_equity"]))
        self.assertEqual((row["negative_equity"], row["loss_firm"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
