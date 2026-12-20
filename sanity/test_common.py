"""Regression cases for the shared wire-ladder helpers (sanity/common.py):
the Elmore deck and the no-w guard must include wire.inc from an install
prefix that contains a space, and the guard must stop on the missing width
alone.

    NGSPICE=/path/to/ngspice python3 -m unittest sanity.test_common

ngspice is taken from NGSPICE or PATH; without one the cases are skipped.
"""

import contextlib
import io
import os
import shutil
import tempfile
import unittest

from sanity import common

NGSPICE = os.environ.get("NGSPICE") or shutil.which("ngspice")
WIRE_INC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ngspice", "wire.inc")
# Test inputs, as a PDK's reference constants state them: a 20 um line.
ELMORE = dict(l="20u", w="1u", rsh=1.0, cpl="1e-10", rs="1k", cl="10f", tstop="10n")
RSH, L, W, CPL, RS, CL = 1.0, 20e-6, 1e-6, 1e-10, 1e3, 10e-15


@unittest.skipUnless(NGSPICE, "ngspice not found: set NGSPICE or put it on PATH")
class WireLadderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        # <prefix>/<pdk>/ngspice/ as bootstrap.sh installs it, under a prefix with a space.
        self.ngdir = os.path.join(tmp, "prefix with space", "pdk", "ngspice")
        self.work = os.path.join(tmp, "work")
        os.makedirs(self.ngdir)
        os.makedirs(self.work)
        self.wire_inc = self.install("wire.inc")
        # The helpers must neither leave the path bare nor quote a caller's quotes twice.
        self.paths = (self.wire_inc, '"%s"' % self.wire_inc)

    def install(self, name, replace=("", "")):
        """ngspice/wire.inc under the prefix, with `replace` (from, to) applied."""
        with open(WIRE_INC) as f:
            text = f.read().replace(*replace)
        path = os.path.join(self.ngdir, name)
        with open(path, "w") as f:
            f.write(text)
        return path

    def test_elmore_delay_from_a_prefix_with_a_space(self):
        for wire_inc in self.paths:
            for n in (1, 64):
                sim, closed = common.elmore(NGSPICE, wire_inc, self.work, n, ELMORE, RSH, L, W, CPL, RS, CL)
                self.assertAlmostEqual(sim, closed, delta=0.01 * closed)

    def test_ladder_without_w_stops_on_the_missing_width(self):
        for wire_inc in self.paths:
            common.require_wire_w(NGSPICE, wire_inc, self.work)

    def test_guard_refuses_an_include_that_did_not_resolve(self):
        # The guard prints ngspice's log before it aborts.
        with self.assertRaises(SystemExit) as stopped, contextlib.redirect_stderr(io.StringIO()):
            common.require_wire_w(NGSPICE, os.path.join(self.ngdir, "absent.inc"), self.work)
        self.assertIn("w_not_given", str(stopped.exception))
        self.assertNotIn("accepted", str(stopped.exception))

    def test_guard_refuses_a_wire_that_supplies_w(self):
        default = self.install("wire_default_w.inc", ("w=w_not_given", "w=1u"))
        with self.assertRaises(SystemExit) as stopped:
            common.require_wire_w(NGSPICE, default, self.work)
        self.assertIn("accepted a ladder with no w", str(stopped.exception))
