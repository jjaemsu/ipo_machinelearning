import unittest

import numpy as np
from sklearn.metrics import roc_auc_score

from ipo_ml.significance import default_lag, delong, diebold_mariano, newey_west_variance


class DieboldMarianoTests(unittest.TestCase):
    def test_default_lag_is_exact_integer_cube_root(self) -> None:
        # 세제곱수에서 n ** (1/3)의 부동소수 오차로 1 작게 나오던 문제
        for n, expected in [(1, 1), (7, 1), (8, 2), (63, 3), (64, 4), (125, 5), (215, 5), (216, 6), (602, 8), (729, 9)]:
            self.assertEqual(default_lag(n), expected, n)
        rng = np.random.default_rng(3)
        a, b = rng.normal(size=64) ** 2, rng.normal(size=64) ** 2
        self.assertEqual(diebold_mariano(a, b), diebold_mariano(a, b, lag=4))

    def test_no_lag_matches_simple_t_statistic(self) -> None:
        rng = np.random.default_rng(0)
        a, b = rng.normal(1.0, 1.0, 200) ** 2, rng.normal(0.0, 1.0, 200) ** 2
        mean_diff, statistic, _ = diebold_mariano(a, b, lag=0)
        d = a - b
        expected = d.mean() / (d.std(ddof=0) / np.sqrt(len(d))) * np.sqrt((len(d) - 1) / len(d))
        self.assertAlmostEqual(mean_diff, d.mean())
        self.assertAlmostEqual(statistic, expected)

    def test_better_model_has_negative_significant_statistic(self) -> None:
        rng = np.random.default_rng(1)
        y = rng.normal(size=500)
        good, bad = y + rng.normal(0, 0.3, 500), y + rng.normal(0, 1.0, 500)
        _, statistic, p_value = diebold_mariano((y - good) ** 2, (y - bad) ** 2)
        self.assertLess(statistic, 0)
        self.assertLess(p_value, 0.01)
        # 순서를 바꾸면 부호만 바뀐다
        _, flipped, flipped_p = diebold_mariano((y - bad) ** 2, (y - good) ** 2)
        self.assertAlmostEqual(flipped, -statistic)
        self.assertAlmostEqual(flipped_p, p_value)

    def test_identical_losses_give_nan(self) -> None:
        loss = np.array([1.0, 2.0, 3.0])
        self.assertTrue(np.isnan(diebold_mariano(loss, loss)[1]))

    def test_positive_autocorrelation_increases_variance(self) -> None:
        d = np.repeat([1.0, -1.0], 50)  # 같은 부호가 몰려 있는 차이(뭉친 오차)
        self.assertGreater(newey_west_variance(d, 4), newey_west_variance(d, 0))


class DeLongTests(unittest.TestCase):
    def test_auc_matches_sklearn_and_is_symmetric(self) -> None:
        rng = np.random.default_rng(2)
        y = rng.integers(0, 2, 300)
        a = y + rng.normal(0, 0.8, 300)
        b = np.round(y + rng.normal(0, 1.5, 300), 1)  # 동점 포함
        auc_a, auc_b, z, p_value = delong(y, a, b)
        self.assertAlmostEqual(auc_a, roc_auc_score(y, a))
        self.assertAlmostEqual(auc_b, roc_auc_score(y, b))
        self.assertGreater(z, 0)
        _, _, flipped, flipped_p = delong(y, b, a)
        self.assertAlmostEqual(flipped, -z)
        self.assertAlmostEqual(flipped_p, p_value)


if __name__ == "__main__":
    unittest.main()
