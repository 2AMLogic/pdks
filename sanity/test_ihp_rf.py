"""Regression tests for the IHP RF extraction decks and reported measurements."""

import contextlib
import io
import json
import math
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Report
from ihp_spec import HBT_TYPES, hbt_checks, schottky_checks, svaricap_checks
from run import json_numbers

NGSPICE = os.environ.get("NGSPICE") or shutil.which("ngspice")


@unittest.skipUnless(NGSPICE, "ngspice not found")
class PortExtractionTest(unittest.TestCase):
    def test_schottky_uses_signed_anode_current_including_substrate_path(self):
        with tempfile.TemporaryDirectory() as work, contextlib.redirect_stdout(io.StringIO()):
            (Path(work) / "cornerDIO.lib").write_text(""".lib dio_tt
.subckt schottky_nbl1 a c s w=0.3u l=1u
rac a c 20k
ras a s 60k
.ends
.endl
""")
            r = schottky_checks(Report(), NGSPICE, work, work, None)
        self.assertAlmostEqual(r["vfnbl1"], 30e-6 * 15000)
        self.assertAlmostEqual(r["irnbl1"], -2.5 / 15000 * 1e6 / 0.3, places=3)

    def test_differential_series_capacitance_loss_and_gate_bias(self):
        with tempfile.TemporaryDirectory() as work, contextlib.redirect_stdout(io.StringIO()):
            (Path(work) / "cornerMOShv.lib").write_text(""".lib mos_tt
.subckt sg13_hv_svaricap g1 w0 g2 bn w=1u l=1u nx=1
r1 g1 a r={0.3+0.02*v(g1,w0)}
c1 a w0 785.4f
r2 g2 b r={0.3+0.02*v(g2,w0)}
c2 b w0 785.4f
.ends
.endl
""")
            rep = Report()
            data = svaricap_checks(rep, NGSPICE, work, work, None)
        for bias in (-3, 0, 3):
            self.assertAlmostEqual(data[bias]["c_ff"], 785.4 / 2)
            self.assertAlmostEqual(data[bias]["c_ff_per_um2"], 35)
            q = 1 / (2 * math.pi * 15.8e9 * 785.4e-15 * (0.3 + 0.02 * bias))
            self.assertAlmostEqual(data[bias]["q"], q, places=3)
        # 35 fF/um2 passes only the zero-bias window. Neither of the two
        # other results reproduces the documented deviation.
        self.assertEqual({r["kind"] for r in rep.rows}, {"published"})
        self.assertEqual([r["check"] for r in rep.rows if not r["ok"]],
                         ["sg13_hv_svaricap C at -3 V", "sg13_hv_svaricap C at 3 V"])


class HBTChecksTest(unittest.TestCase):
    sweep = [0.80, 0.825, 0.85, 0.875]

    def log(self, h21, u, biases=None, ic07=4.7e-6, va_lo=4.6e-6):
        log = [f"RESULT ic07 {-ic07}", "RESULT ib07 -6e-9",
               f"RESULT ic_va_lo {-va_lo}", "RESULT ic_va -4.7e-6", "RESULT ic_va_hi -4.8e-6"]
        for vbe, gain, power_gain in zip(self.sweep if biases is None else biases, h21, u):
            log.append(f"RESULT_AC {vbe} {gain} {power_gain}")
        return "\n".join(log)

    def report(self, h21, u, biases=None):
        hv = dict(HBT_TYPES["npn13G2v"], sweep=self.sweep)
        output = self.log(h21, u, biases)
        rep = Report()
        with tempfile.TemporaryDirectory() as work, contextlib.redirect_stdout(io.StringIO()):
            with patch("ihp_spec.HBT_TYPES", {"npn13G2v": hv}), patch("ihp_spec.ngspice", return_value=output):
                hbt_checks(rep, None, work, work, None)
        return rep

    def serialized_report(self, flat_va=False):
        logs = []
        for dev, ic07, ft, fmax in (("npn13G2", 3.6e-6, 350, 450),
                                    ("npn13G2l", 3.9e-6, 330, 430),
                                    ("npn13G2v", 4.7e-6, 105, 267.5)):
            sweep = HBT_TYPES[dev]["sweep"]
            h21 = [1] * len(sweep)
            u = [1] * len(sweep)
            h21[1], u[1] = ft / 40, (fmax / 40) ** 2
            va_lo = 4.8e-6 if flat_va and dev == "npn13G2" else 4.6e-6
            logs.append(self.log(h21, u, sweep, ic07, va_lo))
        rep, out = Report(), io.StringIO()
        with tempfile.TemporaryDirectory() as work, contextlib.redirect_stdout(out):
            with patch("ihp_spec.ngspice", side_effect=logs):
                hbt = hbt_checks(rep, None, work, work, None)
        payload = dict(results=dict(hbt=hbt), checks=rep.rows)
        return json.loads(json.dumps(json_numbers(payload), allow_nan=False)), out.getvalue()

    def test_json_preserves_default_hbt_fields_and_per_device_results(self):
        payload, _ = self.serialized_report()
        hbt = payload["results"]["hbt"]
        for key, expected in (("beta", 600), ("ic07", 3.6e-6), ("ft", 350e9)):
            self.assertEqual(hbt[key], hbt["npn13G2"][key])
            self.assertAlmostEqual(hbt[key], expected)
        self.assertEqual(hbt["npn13G2l"]["ft"], 330e9)
        self.assertEqual(hbt["npn13G2v"]["ft"], 105e9)

    def test_flat_va_slope_is_an_informational_gap(self):
        payload, out = self.serialized_report(flat_va=True)
        hbt = payload["results"]["hbt"]
        self.assertIsNone(hbt["npn13G2"]["va"])
        self.assertAlmostEqual(hbt["npn13G2l"]["va"], 8.5)
        self.assertAlmostEqual(hbt["npn13G2v"]["va"], 8.5)
        self.assertRegex(out, r"NPN13G2_VA .*info.*gap.*zero slope")
        self.assertEqual(len(payload["checks"]), 12)
        self.assertEqual(payload["checks"][-1]["check"], "NPN13G2V_FMAX")

    def test_fmax_deviation_regression_and_recovery(self):
        for ghz, kind, ok, failures in ((267.46, "known-deviation", False, 0),
                                        (242.4, "published", False, 1),
                                        (267.56, "published", False, 1),
                                        (280.0, "published", True, 0),
                                        (292.4, "published", True, 0)):
            with self.subTest(ghz=ghz):
                rep = self.report([2, 2.625, 2.5, 2], [1, (ghz / 40) ** 2, 2, 1])
                row = next(r for r in rep.rows if r["check"] == "NPN13G2V_FMAX")
                self.assertEqual((row["kind"], row["ok"], rep.failed), (kind, ok, failures))
                self.assertAlmostEqual(row["value"], ghz)
                self.assertEqual(row["lo"], 280)

    def test_peak_must_exceed_both_endpoints_on_a_complete_finite_sweep(self):
        valid = [6, 8, 8, 6]  # An interior plateau is a valid peak.
        self.report(valid, valid)
        for invalid in ([], [6, 8, 7], [8, 8, 7, 6], [6, 8, 8, 8],
                        [6, 8, 7, math.nan], [6, math.inf, 7, 6], [6, 8, -math.inf, 6]):
            for h21, u in ((invalid, valid), (valid, invalid)):
                with self.subTest(h21=h21, u=u), self.assertRaises(SystemExit):
                    self.report(h21, u)

    def test_missing_bias_replaced_by_duplicate(self):
        with self.assertRaises(SystemExit):
            self.report([6, 8, 7, 6], [6, 8, 7, 6], biases=[0.80, 0.825, 0.85, 0.85])
