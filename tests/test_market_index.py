import unittest
from datetime import date

from ipo_ml.market_index import trailing_return


SERIES = [
    (date(2023, 10, 30), 100.0),  # 12개월 전 날짜(10-31) 직전 거래일
    (date(2023, 11, 1), 101.0),
    (date(2024, 10, 30), 118.0),
    (date(2024, 10, 31), 120.0),  # 상장일 전 거래일
    (date(2024, 11, 1), 150.0),  # 상장일 당일: 쓰지 않는다
]


class TrailingReturnTests(unittest.TestCase):
    def test_uses_previous_trading_day_and_twelve_months_before(self) -> None:
        value, start, end = trailing_return(SERIES, date(2024, 11, 1))
        self.assertEqual((start, end), (date(2023, 10, 30), date(2024, 10, 31)))
        self.assertAlmostEqual(value, 120 / 100 - 1)

    def test_not_enough_history(self) -> None:
        self.assertEqual(trailing_return(SERIES, date(2023, 10, 30)), (None, None, None))
        self.assertEqual(trailing_return(SERIES, date(2023, 11, 1)), (None, None, None))


if __name__ == "__main__":
    unittest.main()
