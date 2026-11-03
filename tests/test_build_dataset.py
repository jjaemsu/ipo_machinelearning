import csv
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ipo_ml import build_dataset


class BuildDatasetTests(unittest.TestCase):
    def test_merge_normalizes_missing_and_derives_columns(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for name, source_columns in build_dataset.SOURCES:
                columns = list(dict.fromkeys(["stock_code", *source_columns]))
                values = {column: "1" for column in columns}
                values.update(stock_code="000001", market="KOSDAQ", offer_amount_thousand_won="1000",
                              demand_total_ratio="nan", roa="nan")
                with (folder / name).open("w", encoding="utf-8-sig", newline="") as file:
                    writer = csv.DictWriter(file, fieldnames=columns)
                    writer.writeheader()
                    writer.writerow({column: values[column] for column in columns})
            with mock.patch.object(build_dataset, "INTERIM", folder):
                [row] = build_dataset.build()
        self.assertEqual(row["roa"], "")
        self.assertEqual(row["demand_total_ratio"], "")
        self.assertEqual(row["log_demand_ratio"], "")
        self.assertEqual(row["kosdaq"], 1)
        self.assertAlmostEqual(row["log_offer_amount"], 13.815510557964274)  # log(1,000,000원)
        # stale_financials=1(테스트 값 "1")이면 재무 변수는 결측, 다른 변수는 유지
        self.assertTrue(all(row[column] == "" for column in build_dataset.STALE_FINANCIAL_COLUMNS))
        self.assertEqual(row["price_revision"], "1")


if __name__ == "__main__":
    unittest.main()
