import math
import unittest

import numpy as np
import pandas as pd

from ipo_ml.modeling import FEATURE_SETS, LinearPrep, choose_threshold, metrics, strata, target, time_masks


class LinearPrepTests(unittest.TestCase):
    def test_statistics_come_from_training_data_only(self) -> None:
        train = pd.DataFrame({"x": [1.0, 2.0, 3.0, np.nan, 5.0, 6.0], "industry": ["a"] * 5 + ["b"]})
        test = pd.DataFrame({"x": [np.nan, 1000.0], "industry": ["a", "z"]})
        prep = LinearPrep(min_industry=5, lower=0.0, upper=1.0).fit(train)
        # 학습 데이터의 업종 a 중앙값(2.75 아님: a 행 [1,2,3,nan,5]의 중앙값 2.5)으로 채운다
        self.assertAlmostEqual(prep.industry_.loc["a", "x"], 2.5)
        filled = prep._fill(test)
        self.assertAlmostEqual(filled.iloc[0, 0], 2.5)
        # 테스트의 극단값 1000은 학습 최대값(6)으로 잘린다 -> 테스트 값이 기준에 영향을 주지 않는다
        transformed = prep.transform(test)
        expected_max = (6.0 - prep.mean_["x"]) / prep.std_["x"]
        self.assertAlmostEqual(transformed[1, 0], expected_max)

    def test_unknown_or_small_industry_uses_overall_median(self) -> None:
        train = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0], "industry": ["a", "a", "b", "b"]})
        prep = LinearPrep(min_industry=5).fit(train)
        self.assertAlmostEqual(prep._fill(pd.DataFrame({"x": [np.nan], "industry": ["a"]})).iloc[0, 0], 2.5)


class TargetTests(unittest.TestCase):
    def test_classes(self) -> None:
        data = pd.DataFrame({"first_day_return": [-0.1, 0.0, 0.3, 0.5, 0.51, 1.6]})
        self.assertEqual(target(data, "bin").tolist(), [1, 1, 0, 0, 0, 0])
        self.assertEqual(target(data, "tri").tolist(), [0, 0, 1, 1, 2, 2])
        # 무작위 분할 층화는 과제와 무관하게 0% / 100% 경계로 고정
        self.assertEqual(strata(data).tolist(), [0, 0, 1, 1, 1, 2])

    def test_feature_sets(self) -> None:
        self.assertEqual((len(FEATURE_SETS["A"]), len(FEATURE_SETS["B"]), len(FEATURE_SETS["C"])), (12, 21, 30))
        self.assertNotIn("band_position", FEATURE_SETS["C"])
        self.assertTrue(math.isfinite(len(set(FEATURE_SETS["C"]))) and len(set(FEATURE_SETS["C"])) == 30)

    def test_tri_cutoff_option(self) -> None:
        data = pd.DataFrame({"first_day_return": [-0.1, 0.6, 1.2]})
        self.assertEqual(target(data, "tri", tri_cutoff=1.0).tolist(), [0, 1, 2])


class RareDummyTests(unittest.TestCase):
    def test_rare_dummy_is_not_winsorized_away(self) -> None:
        # 1의 비율이 0.5%인 더미: 99% 분위수가 0이라 예전에는 1이 모두 0으로 잘렸다
        n = 400
        train = pd.DataFrame({"d": [1.0, 1.0] + [0.0] * (n - 2), "x": np.arange(n, dtype=float), "industry": "a"})
        prep = LinearPrep().fit(train)
        transformed = pd.DataFrame(prep.transform(train), columns=prep.columns_)
        self.assertEqual(transformed["d"].nunique(), 2)
        self.assertIn("d", prep.binary_)
        # 연속 변수는 그대로 1/99%에서 잘린다
        self.assertNotIn("x", prep.binary_)
        self.assertAlmostEqual(prep.high_["x"], train["x"].quantile(0.99))


class ThresholdTests(unittest.TestCase):
    def test_threshold_maximizes_balanced_accuracy_on_validation(self) -> None:
        y = np.array([0, 0, 0, 0, 0, 0, 1, 1])
        p = np.array([0.05, 0.1, 0.1, 0.2, 0.25, 0.3, 0.35, 0.4])
        cut = choose_threshold(y, p)
        self.assertTrue(0.3 < cut <= 0.35)  # 0.5 기준이면 손실을 하나도 못 잡는다
        self.assertEqual(choose_threshold(np.zeros(5), np.linspace(0, 1, 5)), 0.5)

    def test_confusion_metrics_use_threshold(self) -> None:
        y = np.array([1, 1, 0, 0])
        p1 = np.array([0.4, 0.2, 0.1, 0.45])
        result = metrics(y, np.column_stack([1 - p1, p1]), "bin", threshold=0.3)
        self.assertEqual((result["tp"], result["fn"]), (0, 2))  # 0.5 기준
        self.assertEqual((result["tp_t"], result["fp_t"], result["fn_t"]), (1, 1, 1))
        self.assertAlmostEqual(result["recall_t"], 0.5)


class PreSubscriptionSetTests(unittest.TestCase):
    def test_p_is_b_without_retail_subscription(self) -> None:
        self.assertNotIn("log_retail_subscription_ratio", FEATURE_SETS["P"])
        self.assertEqual(set(FEATURE_SETS["B"]) - set(FEATURE_SETS["P"]), {"log_retail_subscription_ratio"})


class TimeMaskTests(unittest.TestCase):
    def test_full_sample_uses_two_previous_years(self) -> None:
        years = pd.Series(range(2010, 2026))
        train, valid = time_masks(years, 2017)
        self.assertEqual(list(years[valid]), [2015, 2016])
        self.assertEqual(list(years[train]), list(range(2010, 2015)))

    def test_skips_removed_years(self) -> None:
        years = pd.Series([y for y in range(2010, 2026) if y not in (2020, 2021)])
        train, valid = time_masks(years, 2022)
        self.assertEqual(list(years[valid]), [2018, 2019])
        self.assertEqual(int(years[train].max()), 2017)
        _, valid = time_masks(years, 2023)
        self.assertEqual(list(years[valid]), [2019, 2022])


if __name__ == "__main__":
    unittest.main()
