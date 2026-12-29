"""Regression cases for the resistor deck of sanity/sky130/checks.py, against
a stand-in library (no PDK needed): the p+ diffusion rows must read the driven
terminal's current, not the bulk's, and resistance must keep its sign.

    NGSPICE=/path/to/ngspice python3 -m unittest sanity.sky130.test_resistors

ngspice is taken from NGSPICE or PATH; without one the cases are skipped.
"""

import math
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
# As sanity/run.py does: checks.py imports `common` and `reference` by name.
sys.path[:0] = [os.path.dirname(HERE), HERE]

import checks  # noqa: E402
import reference as ref  # noqa: E402

NGSPICE = os.environ.get("NGSPICE") or shutil.which("ngspice")
PD = "sky130_fd_pr__res_generic_pd"


def library(pd_body="r0 t1 t2 1k", pw_body="r0 t1 t2 1k"):
    """A .lib tt with a 1 kohm stand-in for every model the deck instantiates.
    The p+ wrapper has a resistive bulk path, so that bulk current differs
    from zero whenever the bulk and the driven end differ."""
    out = [".lib tt"]

    def subckt(name, pins, *body):
        out.extend([".subckt %s %s w=1 l=1" % (name, pins)] + list(body) + [".ends"])

    for _, tag, _ in ref.RES_PRECISION:
        subckt("sky130_fd_pr__res_high_po_" + tag, "t1 t2 b", "r0 t1 t2 1k")
    for _, model, _, _, _, form in ref.RES_SHEET:
        name = "sky130_fd_pr__" + model
        if form == "card":
            out.append(".model %s r rsh=1" % name)
        elif form == "poly":
            subckt(name, "t1 t2", "r0 t1 t2 1k")
        elif form == "pw":
            subckt(name, "t1 t2 b", pw_body)
        elif name == PD:
            subckt(name, "t1 t2 b", pd_body, "rb b t2 2k")
        else:
            subckt(name, "t1 t2 b", "r0 t1 t2 1k")
    return "\n".join(out + [".endl"]) + "\n"


@unittest.skipUnless(NGSPICE, "ngspice not found: set NGSPICE or put it on PATH")
class ResistorDeckTest(unittest.TestCase):
    def simulate(self, **bodies):
        with tempfile.TemporaryDirectory() as work:
            lib = os.path.join(work, "stub.lib.spice")
            with open(lib, "w") as f:
                f.write(library(**bodies))
            return checks.resistor_deck(NGSPICE, work, lib, None, "tt")

    def test_bulk_current_is_not_read_as_resistance(self):
        r = self.simulate()
        self.assertAlmostEqual(r["RSP"], 1e3, delta=1)
        self.assertAlmostEqual(r["RSN"], 1e3, delta=1)

    def test_resistor_off_the_driven_terminal_does_not_pass(self):
        r = self.simulate(pd_body="r0 b t2 1k")["RSP"]
        self.assertTrue(math.isnan(r) or abs(r) > 1e9, r)

    def test_negative_resistance_stays_negative(self):
        r = self.simulate(pd_body="r0 t1 t2 -1k", pw_body="r0 t1 t2 -1k")
        self.assertAlmostEqual(r["RSP"], -1e3, delta=1)
        self.assertAlmostEqual(r["RSPW"], -1e3, delta=1)


if __name__ == "__main__":
    unittest.main()
