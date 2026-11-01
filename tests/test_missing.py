import json
import math
import tempfile
import unittest
from pathlib import Path

from ipo_ml.missing import missing_value


class MissingValueTests(unittest.TestCase):
    def test_returns_nan_and_logs_source_field_and_reason(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            log_path = Path(temp_dir) / "missing.jsonl"

            value = missing_value(
                "기관경쟁률",
                "KIND",
                record_id="sample-1",
                reason="not_found",
                log_path=log_path,
            )

            self.assertTrue(math.isnan(value))
            record = json.loads(log_path.read_text(encoding="utf-8"))
            self.assertEqual(record["source"], "KIND")
            self.assertEqual(record["record_id"], "sample-1")
            self.assertEqual(record["field"], "기관경쟁률")
            self.assertEqual(record["reason"], "not_found")


if __name__ == "__main__":
    unittest.main()