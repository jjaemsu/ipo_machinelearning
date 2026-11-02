import math
import unittest
from datetime import date

from ipo_ml.dart_documents import extract_demand_forecast, extract_summary_financials
from ipo_ml.dart_filings import select_filings


# 케이씨에스(2010-04-14 상장) list.json 응답의 발행공시 목록
KCS_FILINGS = [
    ("20100409000129", "20100409", "증권발행실적보고서"),
    ("20100402001263", "20100402", "[발행조건확정]증권신고서(지분증권)"),
    ("20100402001284", "20100402", "[기재정정]투자설명서"),
    ("20100401001021", "20100401", "[발행조건확정]증권신고서(지분증권)"),
    ("20100401001030", "20100401", "[기재정정]투자설명서"),
    ("20100329000031", "20100329", "투자설명서"),
    ("20100326000544", "20100326", "[기재정정]증권신고서(지분증권)"),
    ("20100311000920", "20100311", "증권신고서(지분증권)"),
]


def filings(rows):
    return [{"rcept_no": no, "rcept_dt": dt, "report_nm": name} for no, dt, name in rows]


class SelectFilingsTests(unittest.TestCase):
    def test_last_prospectus_and_result_report(self) -> None:
        prospectus, report = select_filings(filings(KCS_FILINGS), date(2010, 4, 14))

        self.assertEqual(prospectus["rcept_no"], "20100402001284")
        self.assertEqual(report["rcept_no"], "20100409000129")

    def test_filings_after_listing_and_older_reports_are_ignored(self) -> None:
        rows = KCS_FILINGS + [
            ("20100601000001", "20100601", "투자설명서"),
            ("20090101000001", "20090101", "증권발행실적보고서"),
        ]
        prospectus, report = select_filings(filings(rows), date(2010, 4, 14))

        self.assertEqual(prospectus["rcept_no"], "20100402001284")
        self.assertEqual(report["rcept_no"], "20100409000129")

    def test_missing_filings(self) -> None:
        self.assertEqual(select_filings([], date(2010, 4, 14)), (None, None))


class DemandAnchorTests(unittest.TestCase):
    def test_anchor_with_spaces(self) -> None:
        document = (
            "<P>(13) 수요예측 결과 ① 수요예측 참여 내역</P>"
            "<TABLE><TR><TD>구 분</TD><TD>참여건수</TD><TD>참여수량</TD><TD>단순경쟁률</TD></TR>"
            "<TR><TD>기관투자자</TD><TD>124 건</TD><TD>28,134,000 주</TD><TD>30.92 : 1</TD></TR></TABLE>"
        )
        [total] = extract_demand_forecast(document)

        self.assertEqual((total.name, total.count, total.shares, total.ratio), ("합계", 124, 28_134_000, 30.92))

    def test_price_distribution_table_is_not_read_as_groups(self) -> None:
        document = (
            "<P>① 수요예측 참여 내역</P>"
            "<TABLE><TR><TD>가격</TD><TD>참여건수</TD><TD>참여수량</TD></TR>"
            "<TR><TD>가격미제시</TD><TD>104</TD><TD>314,078,000주</TD></TR>"
            "<TR><TD>5,500원 이상</TD><TD>73</TD><TD>275,667,000주</TD></TR></TABLE>"
        )
        self.assertEqual(extract_demand_forecast(document), [])

    def test_label_variants(self) -> None:
        document = (
            "<P>① 수요예측 참여 내역</P>"
            "<TABLE><TR><TD>기관구분</TD><TD>참여기관수</TD><TD>신청주량(주)</TD><TD>단순경쟁률</TD></TR>"
            "<TR><TD>국내</TD><TD>163</TD><TD>557,137,000</TD><TD>71.21 : 1</TD></TR>"
            "<TR><TD>계</TD><TD>182</TD><TD>603,171,000</TD><TD>77.09 : 1</TD></TR></TABLE>"
        )
        total = extract_demand_forecast(document)[-1]

        self.assertEqual((total.name, total.count, total.shares, total.ratio), ("합계", 182, 603_171_000, 77.09))

    def test_wide_table_with_ratio_typo(self) -> None:
        document = (
            "<P>(가) 수요예측 참여내 역</P>"
            "<TABLE><TR><TD>구분</TD><TD>국내</TD><TD>합계</TD></TR>"
            "<TR><TD>건수</TD><TD>106</TD><TD>737</TD></TR>"
            "<TR><TD>수량</TD><TD>142,706,000</TD><TD>940,197,905</TD></TR>"
            "<TR><TD>경쟁율</TD><TD>91.83</TD><TD>605.02</TD></TR></TABLE>"
        )
        total = extract_demand_forecast(document)[-1]

        self.assertEqual((total.name, total.ratio), ("합계", 605.02))


class MultilineFinancialTests(unittest.TestCase):
    def test_items_and_values_split_by_paragraphs(self) -> None:
        document = (
            "<TITLE>Ⅲ. 재무에 관한 사항</TITLE><TITLE>1. 요약재무정보</TITLE><P>(단위 : 백만원)</P>"
            "<TABLE><TR><TD>사업연도<P>구분</P></TD><TD>2015년</TD><TD>2016년<P>(제1기)</P></TD></TR>"
            "<TR><TD><P>자산총계</P>\n<P>  유동자산</P></TD><TD><P>135,876</P>\n<P>35,626</P></TD>"
            "<TD>229,24483,107</TD></TR></TABLE>"
        )
        records = {(record.item, record.period): record.value for record in extract_summary_financials(document)}

        self.assertEqual(records[("자산총계", "2015년")], 135_876_000_000)
        self.assertEqual(records[("유동자산", "2015년")], 35_626_000_000)
        self.assertTrue(math.isnan(records[("유동자산", "2016년 (제1기)")]))

    def test_cr_lines_keep_position_of_empty_values(self) -> None:
        document = (
            "<TITLE>Ⅲ. 재무에 관한 사항</TITLE><TITLE>1. 요약재무정보</TITLE><P>(단위 : 백만원)</P>"
            "<TABLE><TR><TD>구분</TD><TD>2010년도</TD><TD>2009년도</TD><TD>2008년도</TD></TR>"
            "<TR><TD>자산총계&cr; 유동자산&cr; ·기타</TD>"
            "<TD>150,495&cr;107,494&cr;464</TD><TD>136,256&cr;94,691&cr;</TD><TD>&cr;88,279&cr;81</TD></TR></TABLE>"
        )
        records = {(record.item, record.period): record.value for record in extract_summary_financials(document)}

        self.assertEqual(records[("기타", "2010년도")], 464_000_000)
        self.assertTrue(math.isnan(records[("기타", "2009년도")]))
        # 첫 줄이 빈 셀: 값이 위로 밀리지 않는다
        self.assertTrue(math.isnan(records[("자산총계", "2008년도")]))
        self.assertEqual(records[("유동자산", "2008년도")], 88_279_000_000)

    def test_mismatched_line_counts_are_not_guessed(self) -> None:
        document = (
            "<TITLE>Ⅲ. 재무에 관한 사항</TITLE><TITLE>1. 요약재무정보</TITLE><P>(단위 : 원)</P>"
            "<TABLE><TR><TD>구분</TD><TD>2010년도</TD></TR>"
            "<TR><TD>자산총계&cr;유동자산&cr;비유동자산</TD><TD>10&cr;4</TD></TR></TABLE>"
        )
        records = extract_summary_financials(document)

        self.assertTrue(all(math.isnan(record.value) for record in records))


class BasisHeadingTests(unittest.TestCase):
    def test_heading_variants(self) -> None:
        from ipo_ml.dart_documents import _basis

        cases = {
            "2. 요약 연결 재무 정 보": "consolidated",
            "가. 연결요약재무정보": "consolidated",
            "가. 요약재무정보(연결)": "consolidated",
            "나.요약재무현황-별도": "separate",
            "1) 요약연결재무정보": "consolidated",
            "1. K-IFRS 적용 요약연결재무정보 (단위: 백만원)": "consolidated",
            "2. 별도 K-IFRS 요약 재무정보": "separate",
            "1. 요약재무정보\n연결재무제표": "consolidated",
            " [요약 연결 재무정보]": "consolidated",
            "(연결기준) (단위: 천원)": "consolidated",
            "[Δ는 부(-)의 수치임] 나. 재무제표 (1) 재무상태표": "separate",
            "1. 요약재무정보": "separate",
            # 개별 재무제표 이름만 있는 제목은 앞 표의 구분을 따른다
            "[손익계산서]": None,
            # 각주·문장 속 표현은 제목이 아니다
            "주) 상기 연결재무제표는 검토받지 않았습니다.": None,
            "작성하였습니다. 연결재무제표": None,
            '주2) 유의사항은 "연결재무제표 주석"을 참조하시기 바랍니다. 나. 요약별도(개별)재무제표': "separate",
        }
        for context, expected in cases.items():
            self.assertEqual(_basis(context), expected, context)


if __name__ == "__main__":
    unittest.main()
