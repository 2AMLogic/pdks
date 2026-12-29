"""BJT terminal currents, capacitor port admittance and MiM extraction.

    NGSPICE=/path/to/ngspice python3 -m unittest sanity.sky130.test_bjt_cap
"""

import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

import bjt_cap
import bjt_cap_reference as ref
from common import Report

NGSPICE = os.environ.get("NGSPICE") or shutil.which("ngspice")


class ExtractionTest(unittest.TestCase):
    def test_mim_separates_area_and_perimeter_on_effective_squares(self):
        offset = -0.125
        caps = [1.7 * (s + offset)**2 + 4 * (s + offset) * 0.42 for s in ref.MIM_SIDES]
        area, perim = bjt_cap.mim_coefficients(*caps, offset)
        self.assertAlmostEqual(area, 1.7)
        self.assertAlmostEqual(perim, 0.42)

    @unittest.skipUnless(NGSPICE, "ngspice not found")
    def test_tt_deck_reads_signed_currents_at_the_driven_terminal(self):
        # Known branch currents at either emitter polarity: IC/IB = 20,
        # |VBE| = |IE| * (21k || 420k) = |IE| * 20k. The VPP port has a
        # conductive path as well as capacitance to c1, substrate and shield.
        npn, pnp = ref.BJT[0], ref.BJT[-1]
        vpp, = (r for r in ref.VPP if r[0] == "VPP_100_M3S")
        with tempfile.TemporaryDirectory(prefix="bjt cap ") as work:
            lib = Path(work) / "test.lib"
            lib.write_text(f""".lib tt
.subckt sky130_fd_pr__{npn[1]} c b e s
rc c e 21k
rb b e 420k
.ends
.subckt sky130_fd_pr__{pnp[1]} c b e
rc c e 21k
rb b e 420k
.ends
.endl
""")
            model = "sky130_fd_pr__cap_vpp_" + vpp[1]
            (Path(work) / (model + ".model.spice")).write_text(f""".subckt {model} c0 c1 b m3
rport c0 c1 10k
cplate c0 c1 90f
cbody c0 b 16f
cshield c0 m3 7f
.ends
""")
            with mock.patch.multiple(ref, BJT=[npn, pnp], MIM=[], VPP=[vpp], VARACTORS=[]):
                result = bjt_cap.simulate(NGSPICE, work, lib, work, "tt", None)
        for suffix, _, ie, _, _ in (npn, pnp):
            self.assertAlmostEqual(result["BF" + suffix], 20)
            self.assertAlmostEqual(result["VBE" + suffix], ie * 0.02)
        self.assertAlmostEqual(result["VPP_100_M3S"], 113)  # fF, including both grounded parasitics

    def test_report_preserves_vpp_windows_and_checks_varactor_tuning(self):
        names = ("VPP100LISM1M2M3", "VPP_100_M3S", "VPP_100_POLYM5S")
        rows = [r for r in ref.VPP if r[0] in names]
        var = "cap_var_lvt"

        def simulate(ng, directory, lib, spice, corner, spiceinit):
            # An inverted bias response should fail tuning even when both
            # capacitances have the expected ss < tt < ff corner ordering.
            factor = {"ss": 0.9, "ll": 0.9, "tt": 1, "ff": 1.1, "hh": 1.1}[corner]
            return {key: value * factor for key, value in
                    (("VPP100LISM1M2M3", 100), ("VPP_100_M3S", 116.137), ("VPP_100_POLYM5S", 162.26),
                     (var + "_acc", 20), (var + "_inv", 200))}

        rep, data = Report(), {}
        with tempfile.TemporaryDirectory() as work, contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.multiple(ref, BJT=[], MIM=[], VPP=rows, VARACTORS=[var]), \
                mock.patch.object(bjt_cap, "simulate", side_effect=simulate) as ng:
            bjt_cap.run(rep, data, None, None, None, work, None)
        self.assertCountEqual([c.args[4] for c in ng.call_args_list], ["tt", "ss", "ff", "ll", "hh"])
        checks = {r["check"]: r for r in rep.rows}
        expected = (
            ("VPP100LISM1M2M3", "published", (100, 82.92, 111.05)),
            ("VPP_100_M3S", "known-deviation", (116.137, 84.63, 110.79)),
            ("VPP_100_POLYM5S", "known-deviation", (162.26, 120.89, 161.57)),
        )
        for name, kind, numbers in expected:
            r = checks[name]
            self.assertEqual((r["kind"], r["unit"]), (kind, "fF/cell"))
            self.assertEqual(tuple(r[k] for k in ("value", "lo", "hi")), numbers)
            self.assertEqual(data[name]["values"]["tt"], r["value"])
            if kind == "known-deviation":
                card = checks[f"{name} at its TT card capacitance"]
                self.assertEqual((card["kind"], card["unit"], card["value"]),
                                 ("derived", "fF/cell", r["value"]))
                self.assertTrue(card["ok"])
        self.assertEqual(rep.failed, 3)
        for corner in ("ss", "tt", "ff"):
            self.assertFalse(checks[f"{var} C(acc) > C(inv) at {corner}"]["ok"])

    def test_vpp_card_mismatch_fails_even_with_ordered_corners(self):
        def simulate(ng, directory, lib, spice, corner, spiceinit):
            return {name: values[corner]} if corner in values else {}

        for name in ("VPP_100_M3S", "VPP_100_POLYM5S"):
            row, = (r for r in ref.VPP if r[0] == name)
            _, lsl, usl = row[-1]
            for tt in (23.6611, (lsl + usl) / 2, 300):
                with self.subTest(name=name, tt=tt):
                    values = {"ll": 0.67 * tt, "tt": tt, "hh": 1.49 * tt}
                    rep = Report()
                    with tempfile.TemporaryDirectory() as work, contextlib.redirect_stdout(io.StringIO()), \
                            mock.patch.multiple(ref, BJT=[], MIM=[], VPP=[row], VARACTORS=[]), \
                            mock.patch.object(bjt_cap, "simulate", side_effect=simulate):
                        bjt_cap.run(rep, {}, None, None, None, work, None)
                        self.assertEqual(rep.summary(), 1)
                    checks = {r["check"]: r for r in rep.rows}
                    self.assertTrue(checks[f"{name} ll < tt < hh"]["ok"])
                    self.assertFalse(checks[f"{name} at its TT card capacitance"]["ok"])
                    published = checks[name]
                    self.assertEqual((published["kind"], published["lo"], published["hi"]),
                                     ("published", lsl, usl))
                    self.assertEqual(published["ok"], lsl <= tt <= usl)


if __name__ == "__main__":
    unittest.main()
