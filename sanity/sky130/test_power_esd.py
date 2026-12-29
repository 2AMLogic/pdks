"""The 16 V, 20 V and ESD row definitions (sanity/sky130/power_esd.py). No
simulator is needed.

    python3 -m unittest sanity.sky130.test_power_esd
"""

import os
import sys
import unittest

# power_esd.py imports its neighbours by bare name, as run.py loads them.
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
saved = sys.modules.pop("reference", None)

import power_esd  # noqa: E402
import power_esd_reference as ref  # noqa: E402

sys.modules.pop("reference", None)
if saved is not None:
    sys.modules["reference"] = saved


class RowTest(unittest.TestCase):
    def test_every_deviation_names_a_row_and_has_one_explanation(self):
        rows = {r[0] for r in ref.ROWS}
        explanations = ref.SWAPPED_PFET20 + ref.SWAPPED_OTHER + list(ref.AT_EDR_LIMIT) + ref.AT_COLUMN
        self.assertEqual(sorted(explanations), sorted(ref.KNOWN_DEVIATIONS))
        for row, _ in explanations:
            self.assertIn(row, rows)

    def test_row_names_are_unique_and_every_device_has_rows(self):
        self.assertEqual(len({r[0] for r in ref.ROWS}), len(ref.ROWS))
        self.assertEqual({r[1] for r in ref.ROWS}, set(ref.DEVICES))

    def test_pfet_and_reversed_windows_are_intervals(self):
        self.assertEqual(power_esd.window("pfet_20v0", "vt", -1.243, -0.843), (0.843, 1.243))
        self.assertEqual(power_esd.window("nfet_20v0_zvt", "vt", -0.0228, -0.2228), (-0.2228, -0.0228))

    def test_bias(self):
        self.assertEqual(power_esd.bias("nfet_20v0", "ron"), (5.0, 0.5))
        self.assertEqual(power_esd.bias("nfet_20v0_zvt", "ids0"), (0.0, 20.0))
        self.assertEqual(power_esd.bias("esd_nfet_01v8", "ids"), (1.8, 1.8))


if __name__ == "__main__":
    unittest.main()
