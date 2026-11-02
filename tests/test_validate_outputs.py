import unittest

from ipo_ml.validate_outputs import balance_sheet_flags, demand_flags, return_flags, timing_flags


def financial(item, value, period="2010년", unit="백만원"):
    return {"stock_code": "000010", "basis": "separate", "item": item, "period": period, "value": str(value), "unit": unit}


def sample_row(**overrides):
    row = {
        "stock_code": "000010", "listing_date": "2010-04-14", "prospectus_rcept_no": "20100402001284",
        "offer_price": "10000", "offer_amount_thousand_won": "10000000",  # 공모주식 1,000,000주
        "demand_total_count": "139", "demand_total_shares": "60000000", "demand_total_ratio": "100",
        "first_day_return": "0.5", "post_2023_price_limit": "0",
    }
    row.update(overrides)
    return row


class ValidateOutputsTests(unittest.TestCase):
    def test_balance_sheet_identity(self) -> None:
        ok = [financial("자산총계", 100e6), financial("부채총계", 60e6), financial("자본총계", 41e6)]
        broken = [financial("자산총계", 100e6, "2009년"), financial("부채총계", 60e6, "2009년"),
                  financial("자본총계", 100e6, "2009년")]

        flags = balance_sheet_flags(ok + broken, {"000010"})

        self.assertEqual([flag["detail"].split(":")[0] for flag in flags], ["separate 2009년"])

    def test_demand_institution_share(self) -> None:
        # 60,000,000주 / 100:1 = 600,000주 = 공모주식의 60%
        self.assertEqual(demand_flags([sample_row()]), [])
        self.assertEqual(demand_flags([sample_row(demand_total_ratio="10")])[0]["check"], "수요예측 정합성")
        self.assertEqual(demand_flags([sample_row(demand_total_count="")])[0]["check"], "수요예측 값")

    def test_return_bounds_by_regime(self) -> None:
        prices = {"000010": {"kind_offer_price": "10000.0"}}
        self.assertEqual(return_flags([sample_row(first_day_return="1.6")], prices), [])
        self.assertEqual(len(return_flags([sample_row(first_day_return="2.0")], prices)), 1)
        self.assertEqual(return_flags([sample_row(first_day_return="2.0", post_2023_price_limit="1")], prices), [])

    def test_prospectus_after_listing_is_flagged(self) -> None:
        flags = timing_flags([sample_row(prospectus_rcept_no="20100501000001")])
        self.assertEqual(flags[0]["check"], "투자설명서 시점")


if __name__ == "__main__":
    unittest.main()
