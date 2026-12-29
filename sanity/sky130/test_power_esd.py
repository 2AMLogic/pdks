"""The 16 V, 20 V and ESD row definitions (sanity/sky130/power_esd.py).

    python3 -m unittest sanity.sky130.test_power_esd
"""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# power_esd.py imports its neighbours by bare name, as run.py loads them.
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
saved = sys.modules.pop("reference", None)

import power_esd  # noqa: E402
import power_esd_reference as ref  # noqa: E402

sys.modules.pop("reference", None)
if saved is not None:
    sys.modules["reference"] = saved


NGSPICE = os.environ.get("NGSPICE") or shutil.which("ngspice")


class RowTest(unittest.TestCase):
    def test_unbinned_pfet_is_a_gap_at_every_corner(self):
        self.assertNotIn("pfet_g5v0d16v0 20/2.2", ref.DEVICES)
        for row in ("VTXPVHV20P02P20", "IDSPVHV20P02P20", "RDSPVHV20P02P20"):
            self.assertNotIn(row, {r[0] for r in ref.ROWS})
            self.assertTrue(any(row in gap and "2.2" in gap for gap in ref.LEFT_OUT))

    @unittest.skipUnless(NGSPICE, "ngspice not found")
    def test_drain_branch_and_gate_ranges(self):
        # The drain supplies both the channel and a separate body current.
        # A quadratic channel gives peak gm at the last interior sweep point.
        devices = {dev: ref.DEVICES[dev] for dev in ("nfet_20v0", "pfet_20v0", "esd_nfet_01v8")}
        rows = [r for r in ref.ROWS if r[1] in devices]
        with tempfile.TemporaryDirectory(prefix="power esd ") as work:
            lib = Path(work) / "test.lib"
            models = [".lib tt"]
            for model, params, pol, _, _ in devices.values():
                models.extend([f".subckt sky130_fd_pr__{model} d g s b {params}",
                               f"bchannel d s i={pol}*0.001*v(g)*v(g)",
                               "rbody d b 1k", ".ends"])
            lib.write_text("\n".join(models + [".endl", ""]))
            with mock.patch.multiple(ref, DEVICES=devices, ROWS=rows):
                result = power_esd.simulate(NGSPICE, work, lib, "tt", None)
            deck = (Path(work) / "pe_tt.sp").read_text()
            self.assertIn("eg2 g2 0 xvg1 0 1", deck)
            self.assertIn("dc vg1 0 1.95 0.01", deck)
            self.assertEqual({line for line in deck.splitlines() if line.startswith("alter vg1 ")},
                             {"alter vg1 dc = 0", "alter vg1 dc = 1.8"})

        for dev in ("nfet_20v0", "pfet_20v0"):
            self.assertAlmostEqual(result[dev, "ids"], 25 + 20)
            self.assertAlmostEqual(result[dev, "ron"], 500 / 25.5)
        self.assertAlmostEqual(result["esd_nfet_01v8", "ids"], 1.8**2 + 1.8)
        # Id in mA is Vg² + 0.1 at Vd = 0.1 V. Peak gm is at 1.94 V.
        self.assertAlmostEqual(result["esd_nfet_01v8", "vt"], 1.94 - (1.94**2 + 0.1) / 3.88 - 0.05, delta=1e-4)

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
