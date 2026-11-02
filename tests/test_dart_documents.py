import math
import unittest
from pathlib import Path

from ipo_ml.dart_documents import (
    decode_dart_xml,
    extract_demand_forecast,
    extract_summary_financials,
    parse_blocks,
    parse_number,
    read_document_zip,
)


ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data/raw/sample"

# 최종 [기재정정]투자설명서 원문 (OpenDART document.xml 응답 그대로)
KCS_2010 = "20100402001284"
HIMART_2011 = "20110617000288"
SINGSONG_2013 = "20131108000120"
ABL_2018 = "20181210000345"
TOPRUN_2024 = "20241022000215"


def load(rcept_no: str) -> str:
    return read_document_zip((SAMPLES / f"dart_document_{rcept_no}.zip").read_bytes())


def total(groups):
    return next(group for group in groups if group.name == "합계")


def value(records, basis, item, period_prefix):
    matches = [
        record.value for record in records
        if record.basis == basis and record.item == item and record.period.startswith(period_prefix)
    ]
    assert len(matches) == 1, matches
    return matches[0]


class DecodeTests(unittest.TestCase):
    def test_falls_back_to_cp949_when_declared_utf8_is_wrong(self) -> None:
        self.assertIn("신송홀딩스", load(SINGSONG_2013))
        self.assertEqual(decode_dart_xml("에이비엘".encode("cp949")), "에이비엘")

    def test_correction_section_is_removed(self) -> None:
        titles = [block.text for block in parse_blocks(load(ABL_2018)) if block.kind == "title"]

        self.assertFalse(any("정 정 신 고" in title for title in titles))
        self.assertIn("1. 요약재무정보", titles)

    def test_rowspan_and_colspan_are_expanded(self) -> None:
        document = (
            "<TABLE><TR><TD ROWSPAN='2'>구분</TD><TD COLSPAN='2'>국내</TD></TR>"
            "<TR><TD>공모</TD><TD>사모</TD></TR>"
            "<TR><TD>건수</TD><TD>1</TD><TD>2</TD></TR></TABLE>"
        )
        table = parse_blocks(document)[0].table

        self.assertEqual(table.rows, [["구분", "국내", "국내"], ["구분", "공모", "사모"], ["건수", "1", "2"]])

    def test_parse_number_handles_filing_notation(self) -> None:
        self.assertEqual(parse_number("(198,753)"), -198753)
        self.assertEqual(parse_number("총 139건"), 139)
        self.assertEqual(parse_number("346.45 : 1"), 346.45)
        self.assertEqual(parse_number("6,791,600주"), 6791600)
        self.assertTrue(math.isnan(parse_number("-")))
        self.assertTrue(math.isnan(parse_number("K-IFRS")))
        self.assertEqual(parse_number("188개"), 188)
        self.assertEqual(parse_number("506 (주1)"), 506)
        self.assertEqual(parse_number("(1,234) 주2)"), -1234)
        self.assertEqual(parse_number("△4,307"), -4307)
        self.assertEqual(parse_number("▲245원"), -245)
        self.assertTrue(math.isnan(parse_number("△")))
        self.assertEqual(parse_number("(-)1,234"), -1234)
        # 원문 오타·여러 숫자가 든 셀은 그럴듯한 숫자로 만들지 않는다
        for text in ("1,306,067,33", "771,73", "1,915,4492", "109건 91건 18건", "1,234 5,678"):
            self.assertTrue(math.isnan(parse_number(text)), text)
        self.assertEqual(parse_number("6,791,600 주"), 6791600)

    def test_parse_ratio(self) -> None:
        from ipo_ml.dart_documents import parse_ratio

        self.assertEqual(parse_ratio("346.45 : 1"), 346.45)
        self.assertEqual(parse_ratio("1 : 127.30"), 127.30)
        self.assertEqual(parse_ratio("60.08"), 60.08)
        self.assertTrue(math.isnan(parse_ratio("771,73 : 1")))


class DemandForecastTests(unittest.TestCase):
    def test_2010_table_without_ratio_column(self) -> None:
        result = total(extract_demand_forecast(load(KCS_2010)))

        self.assertEqual((result.count, result.shares), (139, 276_383_000))
        self.assertTrue(math.isnan(result.ratio))

    def test_2011_long_table_by_investor_group(self) -> None:
        groups = extract_demand_forecast(load(HIMART_2011))

        self.assertEqual([group.name for group in groups], ["국내 기관투자자", "해외 기관투자자", "합계"])
        self.assertEqual((total(groups).count, total(groups).shares, total(groups).ratio), (95, 12_716_643, 2.98))

    def test_2013_single_row_without_label_column(self) -> None:
        result = total(extract_demand_forecast(load(SINGSONG_2013)))

        self.assertEqual((result.count, result.shares, result.ratio), (383, 737_655_000, 346.45))

    def test_2018_wide_table_matches_38_communication(self) -> None:
        groups = extract_demand_forecast(load(ABL_2018))

        self.assertEqual((total(groups).count, total(groups).shares, total(groups).ratio), (460, 288_384_000, 60.08))
        foreign = next(group for group in groups if group.name == "해외기관투자자/거래실적(유) *")
        self.assertEqual(foreign.shares, 79_168_000)

    def test_2024_three_level_header(self) -> None:
        groups = extract_demand_forecast(load(TOPRUN_2024))

        self.assertEqual(total(groups).ratio, 841.12)
        private = next(group for group in groups if group.name == "국내기관투자자/운용사(집합)/사모")
        self.assertEqual((private.count, private.shares), (779, 705_042_000))


class SummaryFinancialTests(unittest.TestCase):
    def test_2010_values_are_scaled_from_million_won(self) -> None:
        records = extract_summary_financials(load(KCS_2010))

        self.assertEqual(value(records, "separate", "자산총계", "2009년"), 18_921_000_000)
        self.assertEqual(value(records, "separate", "주당순이익(원)", "2009년"), 221)
        self.assertEqual({record.unit for record in records}, {"백만원"})

    def test_2011_separate_and_consolidated_tables(self) -> None:
        records = extract_summary_financials(load(HIMART_2011))

        self.assertEqual(value(records, "separate", "매출액", "2010년"), 3_046_679_000_000)
        self.assertEqual(value(records, "consolidated", "매출액", "2010년"), 3_052_258_000_000)

    def test_2013_parenthesized_losses_are_negative(self) -> None:
        records = extract_summary_financials(load(SINGSONG_2013))

        self.assertEqual(value(records, "separate", "당기순이익", "제44기"), -206_000_000)

    def test_2018_income_rows_follow_balance_sheet_in_same_table(self) -> None:
        records = extract_summary_financials(load(ABL_2018))

        self.assertEqual(value(records, "separate", "자본총계", "2017년"), -85_955_000_000)
        self.assertEqual(value(records, "separate", "당기순손실", "2018년"), -110_275_000_000)

    def test_2024_won_unit_and_consolidated_income_table(self) -> None:
        records = extract_summary_financials(load(TOPRUN_2024))

        self.assertEqual(value(records, "consolidated", "자산총계", "제21기2024년 6월"), 390_553_752_270)
        self.assertEqual(value(records, "consolidated", "매출액", "제21기"), 255_556_736_319)
        self.assertEqual(value(records, "separate", "매출액", "제21기"), 60_671_506_513)


if __name__ == "__main__":
    unittest.main()
