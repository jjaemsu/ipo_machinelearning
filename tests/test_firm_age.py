import unittest
from datetime import date

from ipo_ml.firm_age import firm_age


class FirmAgeTests(unittest.TestCase):
    def test_years_from_founding_year_to_listing_year(self) -> None:
        self.assertEqual(firm_age("20040524", date(2024, 11, 1)), (20, ""))
        # 분할 신설법인: 설립 다음 해 상장 -> 업력 2(연도 차이)
        self.assertEqual(firm_age("20201201", date(2022, 1, 27)), (2, ""))

    def test_missing_or_future_founding_date(self) -> None:
        self.assertEqual(firm_age("", date(2024, 1, 1)), ("", "설립일 없음"))
        self.assertEqual(firm_age("20250101", date(2024, 1, 1)), ("", "설립일이 상장일보다 뒤"))


if __name__ == "__main__":
    unittest.main()
