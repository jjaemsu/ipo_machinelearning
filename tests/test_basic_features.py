import math
import unittest
from datetime import date

from ipo_ml.basic_features import (
    annual_volatilities,
    band_position,
    free_float,
    prior_market_return,
    waiting_days,
)


def record(item, value, year, basis="consolidated", kind="annual"):
    return {"basis": basis, "period_kind": kind, "fiscal_year": str(year), "item": item, "value": str(value)}


class BasicFeatureTests(unittest.TestCase):
    def test_free_float(self) -> None:
        # 공모금액 9,000,000천원 / 공모가 6,000원 = 1,500,000주, 상장주식수 5,000,000주
        self.assertAlmostEqual(free_float(9_000_000, 6_000, 5_000_000), 0.3)
        self.assertTrue(math.isnan(free_float(9_000_000, 0, 5_000_000)))

    def test_band_position(self) -> None:
        self.assertAlmostEqual(band_position(14_000, 12_000, 14_000), 1.0)
        self.assertAlmostEqual(band_position(18_000, 12_000, 14_000), 3.0)
        self.assertAlmostEqual(band_position(9_000, 18_000, 22_000), -2.25)
        self.assertTrue(math.isnan(band_position(10_000, 10_000, 10_000)))

    def test_waiting_days(self) -> None:
        self.assertEqual(waiting_days(date(2024, 11, 1), "20240920000215"), 42)
        self.assertTrue(math.isnan(waiting_days(date(2024, 11, 1), "")))

    def test_prior_market_return_excludes_listing_day_and_incomplete_window(self) -> None:
        history = [(date(2020, 1, 1), 0.9), (date(2020, 2, 1), 0.2), (date(2020, 3, 1), 0.4), (date(2020, 3, 31), 5.0)]
        # 창: 2020-01-01 <= d < 2020-03-31 -> 같은 날 상장(5.0)은 빼고 첫날(0.9)은 넣는다
        value, count = prior_market_return(date(2020, 3, 31), history)
        self.assertEqual(count, 3)
        self.assertAlmostEqual(value, 0.5)
        # 창이 수익률 이력 시작일(2009-10-01) 앞으로 나가면 결측, 안이면 계산
        early = [(date(2009, 10, 5), 0.3), (date(2009, 12, 1), 0.1)]
        self.assertTrue(math.isnan(prior_market_return(date(2009, 12, 20), early)[0]))
        self.assertAlmostEqual(prior_market_return(date(2010, 1, 2), early)[0], 0.2)  # 창 2009-10-04~

    def test_annual_volatilities_use_same_year_assets_and_selected_basis(self) -> None:
        records = [
            record("total_assets", 100, 2021), record("net_income", 10, 2021), record("operating_income", 5, 2021),
            record("total_assets", 200, 2022), record("net_income", -20, 2022), record("operating_income", 10, 2022),
            # 상장 직전 회계연도(t-1 = 2022) 이후, 중간기, 다른 기준은 쓰지 않는다
            record("total_assets", 300, 2023), record("net_income", 90, 2023),
            record("total_assets", 150, 2022, kind="interim"), record("net_income", 99, 2022, kind="interim"),
            record("total_assets", 50, 2021, basis="separate"), record("net_income", 40, 2021, basis="separate"),
        ]
        roa_vol, oi_vol, years = annual_volatilities(records, "consolidated", 2022)
        self.assertEqual(years, 2)
        self.assertAlmostEqual(roa_vol, math.sqrt(((0.1 - (-0.1)) ** 2) / 2))  # ROA 0.1, -0.1
        self.assertAlmostEqual(oi_vol, 0.0)  # 영업이익/자산 0.05, 0.05

    def test_single_year_has_no_volatility(self) -> None:
        roa_vol, _, years = annual_volatilities(
            [record("total_assets", 100, 2021), record("net_income", 10, 2021)], "consolidated", 2021
        )
        self.assertEqual(years, 1)
        self.assertTrue(math.isnan(roa_vol))


if __name__ == "__main__":
    unittest.main()
