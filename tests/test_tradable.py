import unittest

from ipo_ml.tradable import from_tables, from_text


def table(*rows: list[str]) -> str:
    return "<TABLE>" + "".join(
        "<TR>" + "".join(f"<TD>{cell}</TD>" for cell in row) + "</TR>" for row in rows
    ) + "</TABLE>"


class TradableTests(unittest.TestCase):
    def test_phrase_linked_to_tradable(self) -> None:
        text = "당사의 상장 예정주식수 10,950,000주 중 약 23.97%에 해당하는 2,624,696주는 상장 직후 유통가능물량이며"
        self.assertEqual(from_text(text, 10_950_000)[0], 23.97)
        self.assertEqual(from_text("유통가능물량은 5,470,000주(공모 후 기준 33.93%)입니다", 16_121_000)[0], 33.93)

    def test_other_numbers_in_same_sentence_are_ignored(self) -> None:
        # 태웅로직스: 표가 본문으로 펼쳐진 부분의 최대주주 보유분(25.40%)은 유통가능 물량이 아니다
        text = "[의무보유 및 유통가능 주식수] 최대주주 보통주 4,482,500주 25.40% 상장 후 6개월"
        self.assertIsNone(from_text(text, 17_647_000))

    def test_share_count_must_match_percent(self) -> None:
        self.assertIsNone(from_text("45.00%에 해당하는 1,000,000주는 상장 직후 유통가능", 10_000_000))

    def test_table_subtotal_only_for_whole_tradable_group(self) -> None:
        document = table(
            ["유통가능물량", "벤처금융", "소 계", "555,000", "9.25"],
            ["유통가능물량", "소 계", "소 계", "2,892,210", "48.20"],
        )
        self.assertAlmostEqual(from_tables(document, 6_000_000)[0], 48.2035)


if __name__ == "__main__":
    unittest.main()
