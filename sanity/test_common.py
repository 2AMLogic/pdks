"""Regression cases for the shared helpers (sanity/common.py): the Elmore
deck and the no-w guard must include wire.inc from an install prefix that
contains a space, the guard must stop on the missing width alone, mos_cards
must read a MOS card's level and version however the card is laid out, and
showmod must report the implementation ngspice picked for a top-level and
for a subcircuit instance alike.

    NGSPICE=/path/to/ngspice python3 -m unittest sanity.test_common

ngspice is taken from NGSPICE or PATH; without one the cases that need it
are skipped.
"""

import contextlib
import io
import json
import math
import os
import shutil
import tempfile
import unittest

from sanity import common, run

NGSPICE = os.environ.get("NGSPICE") or shutil.which("ngspice")
WIRE_INC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ngspice", "wire.inc")
# Test inputs, as a PDK's reference constants state them: a 20 um line.
ELMORE = dict(l="20u", w="1u", rsh=1.0, cpl="1e-10", rs="1k", cl="10f", tstop="10n")
RSH, L, W, CPL, RS, CL = 1.0, 20e-6, 1e-6, 1e-10, 1e3, 10e-15


class RenderTest(unittest.TestCase):
    def test_values_are_not_rescanned_for_placeholders(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        template = os.path.join(tmp, "t.sp")
        with open(template, "w") as f:
            f.write("@HEADER@\n.temp @TEMP@\n")
        with open(common.render(template, tmp, "d", HEADER="* @TEMP@ @OTHER@", TEMP=25)) as f:
            self.assertEqual(f.read(), "* @TEMP@ @OTHER@\n.temp 25\n")
        with self.assertRaisesRegex(SystemExit, "TEMP"):
            common.render(template, tmp, "d", HEADER="")


class ReportSerializationTest(unittest.TestCase):
    """The rows written to sanity-results.json are in the unit they name."""

    def report(self, *calls):
        rep, out = common.Report(), io.StringIO()
        with contextlib.redirect_stdout(out):
            for method, args in calls:
                getattr(rep, method)(*args)
        rows = json.loads(json.dumps(run.json_numbers(rep.rows), allow_nan=False))
        return rep, rows, out.getvalue()

    def test_scaled_check_and_known_deviation(self):
        rep, rows, out = self.report(
            ("check", ("in", "published", 0.002, 0.001, 0.003, "mA", 1000)),
            ("known", ("out", 0.004, 0.001, 0.003, "mA", 1000, "why")))
        self.assertEqual(rows, [
            dict(check="in", kind="published", value=2.0, lo=1.0, hi=3.0, unit="mA", ok=True),
            dict(check="out", kind="known-deviation", value=4.0, lo=1.0, hi=3.0, unit="mA", ok=False,
                 reason="why")])
        self.assertEqual(rep.failed, 0)
        self.assertEqual([line.split()[3:7] for line in out.splitlines()],
                         [["2", "mA", "[1,", "3]"], ["4", "mA", "[1,", "3]"]])

    def test_scale_1_keeps_numbers_already_in_the_unit(self):
        _, rows, _ = self.report(("check", ("x", "bound", 3.6758, 3.039, 3.981, "mA", 1)))
        self.assertEqual((rows[0]["value"], rows[0]["lo"], rows[0]["hi"]), (3.6758, 3.039, 3.981))

    def test_unbounded_and_unavailable_stay_null(self):
        rep, rows, _ = self.report(("check", ("x", "bound", math.nan, 3e11, math.inf, "GHz", 1e-9)),
                                   ("check", ("y", "bound", 1e11, -math.inf, 3e11, "GHz", 1e-9)))
        self.assertEqual([(r["value"], r["lo"], r["hi"], r["ok"]) for r in rows],
                         [(None, 300.0, None, False), (100.0, None, 300.0, True)])
        self.assertEqual(rep.failed, 1)


@unittest.skipUnless(NGSPICE, "ngspice not found: set NGSPICE or put it on PATH")
class WireLadderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        # ngspice echoes this path in circuit titles and missing-include errors.
        self.ngdir = os.path.join(tmp, "w_not_given prefix", "pdk", "ngspice")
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

# The layouts the two BSIM4 PDKs use: sky130's binned cards put one
# parameter a line and interleave comment lines; its combined cards put
# several parameters on a line; gf180mcu's continuation runs unbroken.
PM3_CARD = """.subckt  sky130_fd_pr__nfet_01v8 d g s b
.model sky130_fd_pr__nfet_01v8__model.0 nmos
* Model Flag Parameters
+ lmin = 2.0e-05 lmax = 0.0001 wmin = 7.0e-06 wmax = 0.0001
+ level = 54.0
+ version = 4.5
+ binunit = 2.0

.model sky130_fd_pr__pfet_g5v0d16v0__model.0 pmos
+ level = 5.400000e+1
+ version = 4.500000e+0
+ tox = 4.1e-9
"""
COMBINED_CARD = """.model nshort_model.8 nmos
+ level = 54 lmin = 1.5E-7 lmax = 1.8E-7 wmin = 7E-6
+ wmax = 1.01E-3 version = 4.5
+ binunit = 2 mobmod = 0
.model sky130_fd_pr__pfet_20v0__base.0 pmos
+ level = 54.0
+ version = 4.62
"""


class MosCardsTest(unittest.TestCase):
    def test_reads_a_card_whose_continuation_is_interrupted_by_comments(self):
        name, kind, level, version, card, _ = common.mos_cards(PM3_CARD)[0]
        self.assertEqual((name, kind, level, version),
                         ("sky130_fd_pr__nfet_01v8__model.0", "nmos", 54.0, 4.5))
        self.assertEqual(card, PM3_CARD.split("\n", 1)[1].split("\n\n")[0])

    def test_numbers_printed_in_exponent_notation_are_their_values(self):
        cards = {c[0]: (c[2], c[3]) for c in common.mos_cards(PM3_CARD)}
        self.assertEqual(cards["sky130_fd_pr__pfet_g5v0d16v0__model.0"], (54.0, 4.5))

    def test_preserves_indented_model_and_continuation_lines(self):
        text = "  .model m1 nmos\n\t+ level=54\n  + version=4.5\n"
        card, = common.mos_cards(text)
        self.assertEqual(card[:5], ("m1", "nmos", 54.0, 4.5, text.rstrip()))

    def test_version_spelling_is_preserved(self):
        for level, token, numeric, declared in (
            (54, "4.5", 4.5, 4.5),
            (54, "4.500000e+0", 4.5, 4.5),
            (54, "45e-1", 4.5, "45e-1"),
            (54, "4.62", 4.62, 4.62),
            (54, "462e-2", 4.62, "462e-2"),
            (49, "3.2", 3.2, 3.2),
            (49, "32e-1", 3.2, "32e-1"),
        ):
            with self.subTest(token=token):
                card, = common.mos_cards(".model m1 nmos level=%d version=%s" % (level, token))
                self.assertEqual(card.version, numeric)
                self.assertEqual(card.version_token, token)
                self.assertEqual(common.mos_declared_version(card), declared)

    def test_reads_several_parameters_on_one_line(self):
        cards = {c[0]: (c[2], c[3]) for c in common.mos_cards(COMBINED_CARD)}
        self.assertEqual(cards, {"nshort_model.8": (54.0, 4.5), "sky130_fd_pr__pfet_20v0__base.0": (54.0, 4.62)})

    def test_none_where_the_card_declares_no_version(self):
        (name, kind, level, version, card, token), = common.mos_cards(".model a nmos\n+ level = 54\n+ tox = 4e-9\n")
        self.assertEqual((level, version), (54.0, None))
        self.assertIsNone(token)

    def test_keeps_only_mos_cards(self):
        names = [c[0] for c in common.mos_cards(
            ".model r1 res\n+ level = 54 version = 4.5\n.model d1 d\n+ level = 3\n"
            ".model q1 npn\n+ version = 4.5\n.model m1 pmos\n+ level = 54 version = 4.6\n"
            "* .model commented nmos\n+ level = 54\n")]
        self.assertEqual(names, ["m1"])

    def test_a_comment_inside_the_card_is_not_read_as_a_field(self):
        name, kind, level, version, card, _ = common.mos_cards(
            ".model m1 nmos\n* level = 49 version = 3.2 as in the BSIM3 cards\n+ level = 54\n+ version = 4.5\n")[0]
        self.assertEqual((level, version), (54.0, 4.5))
        self.assertIn("* level = 49", card)

    def test_inline_comments_are_not_read_as_fields(self):
        for comment in ("$", ";", "//"):
            with self.subTest(comment=comment):
                text = ".model m1 nmos\n+ level=54 %s version=4.5\n" % comment
                (name, kind, level, version, card, _), = common.mos_cards(text)
                self.assertEqual((level, version), (54.0, None))
                self.assertEqual(card, text.rstrip())

    def test_active_declaration_after_inline_comment(self):
        text = ".model m1 nmos $ level=49\n+ level=54 $ version=4.5\n+ version=4.6 ; version=4.7\n"
        (name, kind, level, version, card, _), = common.mos_cards(text)
        self.assertEqual((level, version), (54.0, 4.6))

    def test_card_ends_at_the_next_statement(self):
        name, kind, level, version, card, _ = common.mos_cards(".model m1 nmos\n+ level = 54\n\nx1 d g s b m1\n.model m2 nmos\n")[0]
        self.assertEqual(card, ".model m1 nmos\n+ level = 54")


# Minimal BSIM4 cards, so the cases need no PDK: ngspice picks the
# implementation from `version` alone. msub is defined inside its subcircuit,
# as every sky130 *.pm3.spice card is, so ngspice copies it per instance.
SHOWMOD_HEADER = """.model m45 nmos level=54 version=4.5 toxe=4e-9 vth0=0.4 u0=0.04
.model m46 nmos level=54 version=4.6 toxe=4e-9 vth0=0.4 u0=0.04
.model mdef nmos level=54 toxe=4e-9 vth0=0.4 u0=0.04
.subckt wrap d g
M0 d g 0 0 msub w=1u l=0.15u
.model msub nmos level=54 version=4.5 toxe=4e-9 vth0=0.4 u0=0.04
.ends wrap
"""


@unittest.skipUnless(NGSPICE, "ngspice not found: set NGSPICE or put it on PATH")
class ShowmodTest(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.work)

    def instances(self):
        return [("M1", "M1 d g 0 0 m45 w=1u l=0.15u"),
                ("M2", "M2 d g 0 0 m46 w=1u l=0.15u"),
                ("M3", "M3 d g 0 0 mdef w=1u l=0.15u"),
                ("X4", "X4 d g wrap")]

    def test_reports_the_implementation_ngspice_picked_for_each_instance(self):
        out = common.showmod(NGSPICE, self.work, "showmod", SHOWMOD_HEADER, self.instances(), 1.8)
        self.assertEqual(out["M1"], ("m45", "BSIM4v5", "4.5"))
        self.assertEqual(out["M2"], ("m46", "BSIM4v6", "4.6"))
        self.assertEqual(out["M3"][1], "BSIM4")

    def test_a_card_defined_inside_a_subcircuit_is_found_by_its_instance_prefix(self):
        out = common.showmod(NGSPICE, self.work, "showmod", SHOWMOD_HEADER, self.instances(), 1.8)
        card, device, version = out["X4"]
        self.assertTrue(card.startswith("x4:"), card)
        self.assertEqual((device, version), ("BSIM4v5", "4.5"))

    def test_pinned_exponent_spelling_selects_bsim4v5(self):
        header = SHOWMOD_HEADER.replace("version=4.5", "version=4.500000e+0")
        out = common.showmod(NGSPICE, self.work, "showmod_exponent", header, self.instances()[:1], 1.8)
        card, device, version = out["M1"]
        self.assertEqual((card, device, float(version)), ("m45", "BSIM4v5", 4.5))

    def test_none_for_an_instance_that_resolved_to_no_model(self):
        header = SHOWMOD_HEADER + ".subckt ideal d g\nR1 d g 1k\n.ends ideal\n"
        out = common.showmod(NGSPICE, self.work, "showmod", header,
                             [("M1", "M1 d g 0 0 m45 w=1u l=0.15u"), ("X2", "X2 d g ideal")], 1.8)
        self.assertEqual(out["M1"], ("m45", "BSIM4v5", "4.5"))
        self.assertIsNone(out["X2"])
