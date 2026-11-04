import unittest
from datetime import date, timedelta

from ipo_ml.ipo_history import market_heat


class MarketHeatTests(unittest.TestCase):
    def test_ratio_of_last_90_days_to_past_average(self) -> None:
        listing = date(2015, 1, 1)
        # 과거 40개 구간마다 1건, 직전 90일에 3건, 상장일 당일 1건(제외)
        dates = [listing - timedelta(days=90 * q + 45) for q in range(1, 41)]
        dates += [listing - timedelta(days=d) for d in (10, 20, 30)] + [listing]
        heat, current, windows = market_heat(listing, dates)
        self.assertEqual((current, windows), (3, 40))
        self.assertAlmostEqual(heat, 3.0)

    def test_needs_nine_years_of_history_from_2000(self) -> None:
        # 2008년 상장: 2000-01-01 이후로 온전한 과거 구간이 36개 미만
        heat, _, windows = market_heat(date(2008, 6, 1), [date(2005, 1, 1)])
        self.assertIsNone(heat)
        self.assertLess(windows, 36)


if __name__ == "__main__":
    unittest.main()
