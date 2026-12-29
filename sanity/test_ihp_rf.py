"""Exercise the IHP extraction decks with circuits of known impedance."""

import contextlib
import io
import math
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Report
from ihp_spec import schottky_checks, svaricap_checks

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
