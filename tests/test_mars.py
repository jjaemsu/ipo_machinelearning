import unittest

import numpy as np
import pandas as pd

from ipo_ml.mars import build_jobs


def _data() -> pd.DataFrame:
    years = np.repeat(np.arange(2010, 2026), 10)
    rng = np.random.default_rng(0)
    return pd.DataFrame({"year": years, "x": rng.normal(size=len(years)), "industry": "a",
                         "first_day_return": rng.normal(0.3, 0.5, size=len(years))})


class BuildJobsTests(unittest.TestCase):
    def test_time_windows_match_modeling_split(self) -> None:
        data = _data()
        y = data["first_day_return"]
        jobs, windows = build_jobs(data, y, "time", "reg", ["x", "industry"])
        self.assertEqual(sorted(windows), [str(year) for year in range(2017, 2026)])
        tune = jobs[jobs["job"] == "tune|2017|1"]
        fit_years = set(data.loc[tune.loc[tune["role"] == "fit", "row"], "year"])
        eval_years = set(data.loc[tune.loc[tune["role"] == "eval", "row"], "year"])
        self.assertEqual(fit_years, set(range(2010, 2015)))
        self.assertEqual(eval_years, {2015, 2016})
        final = jobs[jobs["job"] == "final|2017"]
        self.assertEqual(set(data.loc[final.loc[final["role"] == "eval", "row"], "year"]), {2017})

    def test_preparation_is_fitted_on_fit_rows_only(self) -> None:
        data = _data()
        jobs, _ = build_jobs(data, data["first_day_return"], "time", "reg", ["x", "industry"])
        fit = jobs[(jobs["job"] == "tune|2017|1") & (jobs["role"] == "fit")]
        self.assertAlmostEqual(fit["x"].mean(), 0.0, places=10)  # 적합 부분 기준 표준화

    def test_random_has_five_folds_and_holdout(self) -> None:
        data = _data()
        jobs, windows = build_jobs(data, data["first_day_return"], "random", "reg", ["x", "industry"])
        self.assertEqual(sorted(jobs["job"].unique()), ["final|random"] + [f"tune|random|{k}" for k in range(1, 6)])
        train, test = windows["random"]
        self.assertEqual(int(test.sum()), 32)
        final_eval = jobs[(jobs["job"] == "final|random") & (jobs["role"] == "eval")]
        self.assertEqual(set(final_eval["row"]), set(np.flatnonzero(test)))


if __name__ == "__main__":
    unittest.main()
