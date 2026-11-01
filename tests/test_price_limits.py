import json
import math
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from ipo_ml.price_limits import (
    POST_CHANGE_REGIME,
    PRE_CHANGE_REGIME,
    listing_day_price_limit_regime,
)


class PriceLimitRegimeTests(unittest.TestCase):
    def test_change_date_is_in_new_regime(self) -> None:
        self.assertEqual(listing_day_price_limit_regime(date(2023, 6, 26)), POST_CHANGE_REGIME)
        self.assertEqual(listing_day_price_limit_regime("2023-06-27"), POST_CHANGE_REGIME)

    def test_previous_day_is_in_pre_change_regime(self) -> None:
        self.assertEqual(listing_day_price_limit_regime(datetime(2023, 6, 25)), PRE_CHANGE_REGIME)

    def test_missing_listing_date_returns_nan_and_is_logged(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            log_path = Path(temp_dir) / "missing.jsonl"

            value = listing_day_price_limit_regime(
                None,
                record_id="sample-1",
                missing_log_path=log_path,
            )

            self.assertTrue(math.isnan(value))
            record = json.loads(log_path.read_text(encoding="utf-8"))
            self.assertEqual(record["field"], "상장일_가격제한제도")
            self.assertEqual(record["reason"], "listing_date_missing")

    def test_nan_listing_date_returns_nan_and_is_logged(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            log_path = Path(temp_dir) / "missing.jsonl"

            value = listing_day_price_limit_regime(
                float("nan"),
                missing_log_path=log_path,
            )

            self.assertTrue(math.isnan(value))
            record = json.loads(log_path.read_text(encoding="utf-8"))
            self.assertEqual(record["reason"], "listing_date_missing")


if __name__ == "__main__":
    unittest.main()