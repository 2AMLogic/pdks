"""Unit tests of the 10 V LDMOS and Schottky extraction and report rows
(synthetic data; no install or simulator needed)."""

from contextlib import redirect_stdout
import io
import json
import math
import unittest

from sanity.run import json_numbers, load

checks = load("gf180mcu")
ref = checks.ref


def sweeps(vt, idlin, idsat, ioff):
    """Device-terms sweeps: exponential Id through LDMOS_ICC at |vt|, then the
    given currents (A) at Vg = 6 V."""
    vg = [i * 0.01 for i in range(601)]
    lin = [ref.LDMOS_ICC * 10 ** ((v - vt) / 0.1) for v in vg]
    return dict(vg_lin=(vg, lin), vg_idlin=(vg, [idlin * v / 6 for v in vg]),
                vg_sat=(vg, [idsat * v / 6 for v in vg]), vg_off=(vg, [ioff] * len(vg)))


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
        s = sweeps(0.84, 25 * 9e-6, 25 * 260e-6, 25 * 2e-12)
        for pol in (1, -1):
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
                out.append(leak * ref.SC_AREA * 1e-9)
            else:
                out.append(10 * on * 10 ** ((-v - bv) / 2))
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

    def test_limit_failures_and_unreached_breakdown(self):
        rep, rows = report(checks.diode_report, "typical", dict(von_V=0.5, bv_V=float("nan"), i_leak_nA_um2=250.0))
        self.assertFalse(any(r["ok"] for r in rows.values()))
        self.assertEqual(rep.failed, 6)
        for row in json_numbers(rep.rows):
            json.dumps(row, allow_nan=False)


if __name__ == "__main__":
    unittest.main()
