"""Unit tests of the 10 V LDMOS and Schottky extraction and report rows
(synthetic data; no install or simulator needed)."""

from contextlib import redirect_stdout
import io
import json
import math
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

from sanity.run import json_numbers, load

checks = load("gf180mcu")
ref = checks.ref


def sweeps(vt, idlin, idsat, ioff, pol=1):
    """Sweeps as ldmos_sweeps() returns them: gate voltage in device terms and
    i(vd) = -Id (negative for an nFET). Exponential Id through LDMOS_ICC at
    |vt|, then the given current magnitudes (A) at Vg = 6 V."""
    vg = [i * 0.01 for i in range(601)]
    lin = [ref.LDMOS_ICC * 10 ** ((v - vt) / 0.1) for v in vg]
    amps = dict(vg_lin=lin, vg_idlin=[idlin * v / 6 for v in vg],
                vg_sat=[idsat * v / 6 for v in vg], vg_off=[ioff] * len(vg))
    return {s: (vg, [-pol * i for i in y]) for s, y in amps.items()}


def report(fn, *args):
    rep = checks.Report()
    with redirect_stdout(io.StringIO()):
        fn(rep, *args)
    return rep, {r["check"]: r for r in rep.rows}


def nominal(dev):
    mid = sum(ref.LDMOS_IDLIN[dev]) / 2
    return {c: dict(idsat_uA_um=i, vtlin_V=v, idlin_uA_um=mid, ioff_pA_um=1.0)
            for c, (i, v) in ref.LDMOS_TARGETS[dev].items()}


class LdmosTest(unittest.TestCase):
    def test_polarity_and_normalisation(self):
        for pol in (1, -1):
            s = sweeps(0.84, 25 * 9e-6, 25 * 260e-6, 25 * 2e-12, pol)
            m = checks.ldmos_metrics(s, pol)
            self.assertAlmostEqual(m["idsat_uA_um"], pol * 260)
            self.assertAlmostEqual(m["idlin_uA_um"], pol * 9)
            self.assertAlmostEqual(m["vtlin_V"], pol * 0.84)
            self.assertAlmostEqual(m["ioff_pA_um"], 2)

    def test_no_threshold_crossing_fails_and_is_json_null(self):
        s = sweeps(0.84, 1e-3, 1e-2, 1e-12)
        s["vg_lin"] = (s["vg_lin"][0], [1e-12] * 601)
        m = checks.ldmos_metrics(s, 1)
        self.assertTrue(math.isnan(m["vtlin_V"]))
        corners = nominal("nfet_10v0_asym")
        corners["typical"]["vtlin_V"] = m["vtlin_V"]
        rep, rows = report(checks.ldmos_report, "nfet_10v0_asym", corners)
        self.assertFalse(rows["nfet_10v0_asym typical Vtlin"]["ok"])
        self.assertGreater(rep.failed, 0)
        row = json_numbers(rows["nfet_10v0_asym typical Vtlin"])
        self.assertIsNone(row["value"])
        json.dumps(row, allow_nan=False)

    def test_signed_targets_pass_and_a_wrong_sign_fails(self):
        for dev in ref.LDMOS_TARGETS:
            rep, _ = report(checks.ldmos_report, dev, nominal(dev))
            self.assertEqual(rep.failed, 0, dev)
            corners = nominal(dev)
            for key in ("idsat_uA_um", "idlin_uA_um"):
                corners["typical"][key] *= -1
            _, rows = report(checks.ldmos_report, dev, corners)
            self.assertFalse(rows[dev + " typical Idsat"]["ok"])
            self.assertFalse(rows[dev + " typical Idlin"]["ok"])

    def test_limit_failures(self):
        corners = nominal("pfet_10v0_asym")
        corners["typical"].update(idlin_uA_um=-12.0, ioff_pA_um=21.0)
        rep, rows = report(checks.ldmos_report, "pfet_10v0_asym", corners)
        self.assertFalse(rows["pfet_10v0_asym typical Idlin"]["ok"])
        self.assertFalse(rows["pfet_10v0_asym typical Ioff"]["ok"])
        self.assertEqual(rep.failed, 2)

    def test_raw_current_sign_reaches_the_report(self):
        """Through the wrdata files: a reversed i(vd) must not pass."""
        for pol in (1, -1):
            for flip in (1, -1):
                s = sweeps(0.84, 25 * 9e-6, 25 * 260e-6, 25 * 2e-12, pol)
                with tempfile.TemporaryDirectory() as work:
                    prefix = os.path.join(work, "x")
                    for name, (vg, amps) in s.items():
                        with open("%s.%s" % (prefix, name), "w") as f:
                            f.writelines("%r %r\n" % (pol * v, flip * i) for v, i in zip(vg, amps))
                    m = checks.ldmos_metrics(checks.ldmos_sweeps(prefix, pol), pol)
                self.assertAlmostEqual(m["idsat_uA_um"], flip * pol * 260)
                self.assertAlmostEqual(m["idlin_uA_um"], flip * pol * 9)

    def test_truncated_sweep_fails(self):
        """Ending at 5.94 V leaves currents within tolerance of the 6 V ones."""
        s = sweeps(0.84, 25 * 27e-6, 25 * 535e-6, 25 * 1e-12)
        s = {k: (vg[:595], amps[:595]) for k, (vg, amps) in s.items()}
        m = checks.ldmos_metrics(s, 1)
        self.assertTrue(math.isnan(m["idsat_uA_um"]))
        self.assertTrue(math.isnan(m["idlin_uA_um"]))
        corners = nominal("nfet_10v0_asym")
        corners["typical"] = m
        _, rows = report(checks.ldmos_report, "nfet_10v0_asym", corners)
        self.assertFalse(rows["nfet_10v0_asym typical Idsat"]["ok"])
        self.assertFalse(rows["nfet_10v0_asym typical Idlin"]["ok"])

    def test_known_deviation_covers_only_the_observed_value(self):
        dev = "pfet_10v0_asym"
        observed = nominal(dev)
        observed["slow"]["vtlin_V"], observed["fast"]["vtlin_V"] = -1.163, -0.887
        rep, rows = report(checks.ldmos_report, dev, observed)
        self.assertEqual(rep.failed, 0)
        self.assertEqual(sum(r["kind"] == "known-deviation" for r in rows.values()), 3)
        for value in (float("nan"), -1.3):
            observed["slow"]["vtlin_V"] = value
            rep, rows = report(checks.ldmos_report, dev, observed)
            self.assertFalse(rows[dev + " slow Vtlin"]["ok"])
            self.assertEqual(rows[dev + " slow Vtlin"]["kind"], "published")
            self.assertGreater(rep.failed, 0)

    def test_known_deviation_keeps_the_original_limits(self):
        corners = nominal("nfet_10v0_asym")
        corners["fast"]["idlin_uA_um"] = 33.51
        rep, rows = report(checks.ldmos_report, "nfet_10v0_asym", corners)
        row = rows["nfet_10v0_asym fast Idlin"]
        self.assertEqual((row["kind"], row["ok"], row["lo"], row["hi"]), ("known-deviation", False, 20.1, 33.5))
        self.assertEqual(rep.failed, 0)


class DiodeTest(unittest.TestCase):
    def curve(self, von, bv, leak):
        """Exponential forward and reverse branches through the three targets."""
        vs = [i * 0.01 - 20 for i in range(2101)]
        on = ref.SC_AREA * 1e-6
        out = []
        for v in vs:
            if v >= 0:
                out.append(on * 10 ** ((v - von) / 0.1))
            elif -v <= 6.6:
                out.append(-leak * ref.SC_AREA * 1e-9)
            else:
                out.append(-10 * on * 10 ** ((-v - bv) / 2))
        return vs, out

    def test_extraction_and_area_scaling(self):
        m = checks.diode_metrics(*self.curve(0.32, 17.0, 35.0))
        self.assertAlmostEqual(ref.SC_AREA, 49.6)
        self.assertAlmostEqual(m["von_V"], 0.32, places=6)
        self.assertAlmostEqual(m["bv_V"], 17.0, places=6)
        self.assertAlmostEqual(m["i_leak_nA_um2"], 35.0)
        rep, rows = report(checks.diode_report, "typical", m)
        self.assertEqual(rep.failed, 0)
        self.assertEqual(rows["sc_diode typical I_leak"]["unit"], "nA/um2")
        self.assertAlmostEqual(rows["sc_diode typical I_leak"]["value"], 35.0)

    def test_materially_different_leakage_is_not_a_known_deviation(self):
        for value, kind, failed in ((205.94, "known-deviation", 0), (1001.95, "bound", 1)):
            rep, rows = report(checks.diode_report, "fast", dict(von_V=0.3, bv_V=14.0, i_leak_nA_um2=value))
            self.assertEqual((rows["sc_diode fast I_leak"]["kind"], rep.failed), (kind, failed))

    def test_truncated_reverse_sweep_has_no_leakage(self):
        vs, currents = self.curve(0.32, 17.0, 35.0)
        kept = [(v, i) for v, i in zip(vs, currents) if v >= -6.5]
        self.assertTrue(math.isnan(checks.diode_metrics(*zip(*kept))["i_leak_nA_um2"]))

    def test_raw_current_direction_reaches_the_report(self):
        """Through the wrdata file: i(va) is the supply current, minus the
        anode current, and either branch flowing the wrong way must fail."""
        vs, currents = self.curve(0.32, 17.0, 35.0)
        for fwd, rev in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            with tempfile.TemporaryDirectory() as work:
                path = os.path.join(work, "x.iv")
                with open(path, "w") as f:
                    f.writelines("%r %r\n" % (v, -(fwd if v >= 0 else rev) * i) for v, i in zip(vs, currents))
                m = checks.diode_metrics(*checks.diode_sweep(path))
            _, rows = report(checks.diode_report, "typical", m)
            self.assertEqual(rows["sc_diode typical Von"]["ok"], fwd > 0)
            self.assertEqual(rows["sc_diode typical BV"]["ok"], rev > 0)
            self.assertEqual(rows["sc_diode typical I_leak"]["ok"], rev > 0)

    def test_geometry_ratio_needs_reverse_current(self):
        self.assertAlmostEqual(checks.wl_ratio(-1e-9, -4e-9), 4)
        for one, many in ((1e-9, 4e-9), (-1e-9, 4e-9), (0.0, -4e-9)):
            self.assertTrue(math.isnan(checks.wl_ratio(one, many)))

    def test_one_sided_sweep_keeps_the_other_branch(self):
        vs, currents = self.curve(0.32, 17.0, 35.0)
        forward = [(v, i) for v, i in zip(vs, currents) if v > 0]
        reverse = [(v, i) for v, i in zip(vs, currents) if v < 0]
        m = checks.diode_metrics(*zip(*forward))
        self.assertAlmostEqual(m["von_V"], 0.32, places=6)
        self.assertTrue(math.isnan(m["bv_V"]) and math.isnan(m["i_leak_nA_um2"]))
        m = checks.diode_metrics(*zip(*reverse))
        self.assertTrue(math.isnan(m["von_V"]))
        self.assertAlmostEqual(m["bv_V"], 17.0, places=6)
        self.assertAlmostEqual(m["i_leak_nA_um2"], 35.0)

    def test_value_on_a_limit_passes(self):
        cases = [(checks.diode_report, "slow", dict(von_V=von, bv_V=14.0, i_leak_nA_um2=30.0), "sc_diode slow Von", kind)
                 for von, kind in ((ref.SC_VON[1], "bound"), (0.4207, "known-deviation"))]
        for idlin, kind in ((33.5, "bound"), (33.51, "known-deviation")):
            corners = nominal("nfet_10v0_asym")
            corners["fast"]["idlin_uA_um"] = idlin
            cases.append((checks.ldmos_report, "nfet_10v0_asym", corners, "nfet_10v0_asym fast Idlin", kind))
        for fn, first, second, name, kind in cases:
            _, rows = report(fn, first, second)
            self.assertEqual((rows[name]["kind"], rows[name]["ok"]), (kind, kind == "bound"))

    def test_breakdown_has_no_upper_limit(self):
        _, rows = report(checks.diode_report, "slow", dict(von_V=0.3, bv_V=10.5, i_leak_nA_um2=30.0))
        self.assertIsNone(json_numbers(rows["sc_diode slow BV"])["hi"])

    def test_limit_failures_and_unreached_breakdown(self):
        rep, rows = report(checks.diode_report, "typical", dict(von_V=0.5, bv_V=float("nan"), i_leak_nA_um2=250.0))
        self.assertFalse(any(r["ok"] for r in rows.values()))
        self.assertEqual(rep.failed, 6)
        for row in json_numbers(rep.rows):
            json.dumps(row, allow_nan=False)


class LoadTest(unittest.TestCase):
    def test_another_pdks_reference_module_is_neither_used_nor_replaced(self):
        other = types.ModuleType("reference")
        with mock.patch.dict(sys.modules, {"reference": other}):
            self.assertTrue(load("gf180mcu").ref.HV_KNOWN)
            self.assertIs(sys.modules["reference"], other)


if __name__ == "__main__":
    unittest.main()
