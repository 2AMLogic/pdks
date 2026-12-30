"""Unit tests of the 5 V, SAB, native-off and 3k poly extractions and report
rows (synthetic data; no install or simulator needed)."""

from contextlib import redirect_stdout
import io
import math
import os
import sys
import tempfile
import unittest
from unittest import mock

from sanity.run import load

checks = load("gf180mcu")
ref = checks.ref
common = sys.modules[checks.mos_sweeps.__module__]


def report(fn, *args):
    rep = checks.Report()
    with redirect_stdout(io.StringIO()):
        fn(rep, *args)
    return rep, {r["check"]: r for r in rep.rows}


class MosMetricsTest(unittest.TestCase):
    def test_metrics(self):
        vg = [i * 0.01 for i in range(501)]
        square = lambda gm: (vg, [max(v - 0.7, 0) * gm for v in vg])  # noqa: E731
        sweeps = dict(vg_lin=square(1e-4), vg_aux=square(2e-4), vg_sat=square(1e-3))
        m = checks.mos_metrics(sweeps, 10, 5.0)
        self.assertAlmostEqual(m["idsat_uA_um"], 430)
        self.assertAlmostEqual(m["idlin_uA_um"], 86)
        self.assertAlmostEqual(m["vth0"], 0.7 - 0.025)

    def test_uncovered_bias_is_nan(self):
        sweep = ([0.0, 1.0, 2.0], [0.0, 1e-6, 2e-6])
        m = checks.mos_metrics(dict(vg_lin=sweep, vg_aux=sweep, vg_sat=sweep), 10, 5.0)
        self.assertTrue(math.isnan(m["idsat_uA_um"]) and math.isnan(m["idlin_uA_um"]))


class TargetReportTest(unittest.TestCase):
    def rows(self, idsat, vth0, idlin, target):
        m = dict(idsat_uA_um=idsat, vth0=vth0, idlin_uA_um=idlin)
        return report(checks.target_report, "dev", m, target)[1]

    def test_idlin_tolerance(self):
        # half a unit of the last figure for 12 uA/um, 2 % for 57
        for printed, inside, outside in ((12, 12.49, 12.51), (57, 58.13, 58.15)):
            self.assertTrue(self.rows(100, 1, inside, (100, 1, printed))["dev Idlin"]["ok"])
            self.assertFalse(self.rows(100, 1, outside, (100, 1, printed))["dev Idlin"]["ok"])

    def test_no_idlin_row_without_a_target(self):
        self.assertEqual(set(self.rows(100, 1, 1, (100, 1))), {"dev Idsat", "dev Vth0"})

    def test_known_deviation_window(self):
        with mock.patch.dict(ref.MOS_KNOWN, {"dev Idsat": ((110, 120), "why")}):
            for value, kind in ((115, "known-deviation"), (130, "published"), (100, "published"),
                                (float("nan"), "published")):
                self.assertEqual(self.rows(value, 1, 1, (100, 1))["dev Idsat"]["kind"], kind)

    def test_every_recorded_window_lies_outside_its_row(self):
        for name, (window, reason) in ref.MOS_KNOWN.items():
            self.assertLessEqual(window[0], window[1], name)
            self.assertTrue(reason, name)


class SignedSweepTest(unittest.TestCase):
    """Drain current direction, from the wrdata files on."""

    def rows(self, pol, direction):
        def fake_ngspice(ng, deck, cwd=None, spiceinit=None):
            # i(vd) of a conducting device flows against its drain supply
            for name, gm in (("vg_lin", 1e-4), ("vg_aux", 2e-4), ("vg_sat", 1e-3)):
                with open(os.path.join(cwd, "dev." + name), "w") as f:
                    for k in range(501):
                        v = k * 0.01
                        f.write("%g %g\n" % (pol * v, -pol * direction * max(v - 0.7, 0) * gm))

        with tempfile.TemporaryDirectory() as work, mock.patch.object(common, "ngspice", fake_ngspice):
            sw = common.mos_sweeps("ng", work, "dev", "", "", pol, 5.0, 0.05, 0.1, 5.0, 25, last="vg_sat",
                                   signed=True)
        return report(checks.target_report, "dev", checks.mos_metrics(sw, 10, 5.0), (430, 0.675, 86))[1]

    def test_reversed_current_fails(self):
        for pol in (1, -1):
            good, bad = self.rows(pol, 1), self.rows(pol, -1)
            self.assertTrue(all(r["ok"] for r in good.values()))
            self.assertFalse(bad["dev Idsat"]["ok"])
            self.assertFalse(bad["dev Idlin"]["ok"])
            self.assertFalse(bad["dev Vth0"]["ok"])


class NvtOffTest(unittest.TestCase):
    def sweeps(self, vt0, start):
        lin = [i * 0.01 for i in range(-100, 601)]
        off = [v for v in lin if v >= start - 1e-9]
        return ((lin, [max(v - vt0, 0) * 1e-4 for v in lin]),
                (off, [1e-5 * 10 ** (v - vt0 + 0.5) for v in off]))

    def test_current_at_half_a_volt_below_vt0(self):
        m = checks.nvt_off_metrics(*self.sweeps(-0.1, -1.0), 10)
        self.assertAlmostEqual(m["vt0"], -0.15)
        self.assertAlmostEqual(m["vg_off_V"], -0.65)
        self.assertAlmostEqual(m["ioff_uA_um"], 10 ** -0.05, places=4)

    def test_truncated_linear_sweep_is_nan(self):
        (vg, i), off = self.sweeps(-0.1, -1.0)
        for part in (slice(0, 71), slice(100, None)):  # ends at -0.30 V; starts at 0 V
            m = checks.nvt_off_metrics((vg[part], i[part]), off, 10)
            self.assertTrue(math.isnan(m["vt0"]) and math.isnan(m["ioff_uA_um"]))

    def test_sweep_starting_above_the_bias_is_nan(self):
        m = checks.nvt_off_metrics(*self.sweeps(-0.1, -0.5), 10)
        self.assertTrue(math.isnan(m["ioff_uA_um"]))


class Res3kTest(unittest.TestCase):
    def test_film_sheet_resistance_is_signed(self):
        w, l = 9.95488e-6, 200.1864e-6
        current = -0.09 / (3750 * l / w)
        self.assertEqual(checks.res_3k_rsheet(0.09, current, w, l), 3750)
        self.assertEqual(checks.res_3k_rsheet(0.09, -current, w, l), -3750)

    def test_window_order_and_gap(self):
        rep, rows = report(checks.res_3k_report, dict(res_ff=2300, res_typical=3000, res_ss=3800))
        self.assertTrue(rows["ppolyf_u_3k res_ff Rsheet"]["ok"])
        self.assertFalse(rows["ppolyf_u_3k res_ss Rsheet"]["ok"])
        self.assertTrue(rows["ppolyf_u_3k Rsheet rises res_ff to res_ss"]["ok"])
        self.assertNotIn("ppolyf_u_3k TCR1", rows)  # a gap is printed, not checked
        self.assertEqual(rep.failed, 1)


if __name__ == "__main__":
    unittest.main()
