import unittest

import pandas as pd

from generate import comparator_group_losses


class ComparatorReductionTest(unittest.TestCase):
    def test_equal_rotation_and_row_weight_before_group_average(self):
        cases = pd.DataFrame({
            "method": ["centrality"] * 5,
            "group": ["a", "a", "a", "a", "b"],
            "row": [0, 0, 0, 1, 2],
            "rotation": [0, 0, 1, 0, 0],
            "truth": [0.0] * 5,
            "prediction": [0., 0., 1., 0., .75],
        })
        result = comparator_group_losses(cases, "method").set_index("group")
        self.assertAlmostEqual(result.loc["a", "ae"], .25)
        self.assertAlmostEqual(result.loc["b", "ae"], .75)
        self.assertAlmostEqual(result.ae.mean(), .50)
