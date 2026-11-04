import math
import unittest

import numpy as np
import pandas as pd

from ipo_ml.modeling import FEATURE_SETS, LinearPrep, strata, target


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


if __name__ == "__main__":
    unittest.main()
