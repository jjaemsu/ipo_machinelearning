import unittest

import numpy as np
import pandas as pd

from ipo_ml.strategy import evaluate


class EvaluateTests(unittest.TestCase):
    def test_avoided_captured_forgone_and_net(self) -> None:
        part = pd.DataFrame({"ret": [-0.2, -0.1, 0.5, 1.0], "value": [-20.0, -10.0, 50.0, 100.0]})
        flagged = np.array([True, False, True, False])  # 손실 하나는 잡고, 수익 하나는 잘못 거른다
        result = evaluate(part, flagged)
        self.assertEqual(result["total_loss"], 30.0)
        self.assertEqual(result["avoided_loss"], 20.0)
        self.assertEqual(result["captured_gain"], 100.0)
        self.assertEqual(result["forgone_gain"], 50.0)
        self.assertEqual(result["net_vs_all"], -30.0)
        self.assertAlmostEqual(result["mean_ret_subscribed"], 0.45)

    def test_subscribe_all_captures_everything(self) -> None:
        part = pd.DataFrame({"ret": [-0.2, 0.5], "value": [-20.0, 50.0]})
        result = evaluate(part, np.array([False, False]))
        self.assertEqual((result["avoided_loss"], result["captured_share"], result["net_vs_all"]), (0.0, 1.0, 0.0))


if __name__ == "__main__":
    unittest.main()
