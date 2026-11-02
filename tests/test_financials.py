import math
import unittest

from ipo_ml.financials import (
    StandardRecord,
    build_features,
    filing_anchor_offset,
    ki_year_offsets,
    parse_period,
    standard_item,
)


def record(item, value, basis="consolidated", kind="annual", year=2023, end_month=12, table=0, months=None):
    return StandardRecord(
        stock_code="336680", rcept_no="20241022000215", table_index=table, basis=basis, item=item,
        source_item=item, period="", period_kind=kind, fiscal_year=year, end_month=end_month,
        months=months or (12 if kind == "annual" else end_month), audited=1 if kind == "annual" else None,
        value=value, raw="", unit="원", unit_inferred=0, year_inferred=0,
    )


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

    def test_negative_equity_has_no_debt_ratio(self) -> None:
        [row] = build_features([
            record("total_assets", 10e9), record("total_liabilities", 12e9), record("total_equity", -2e9),
            record("revenue", 5e9), record("net_income", -3e9),
        ])
        self.assertTrue(math.isnan(row["debt_to_equity"]))
        self.assertEqual((row["negative_equity"], row["loss_firm"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
