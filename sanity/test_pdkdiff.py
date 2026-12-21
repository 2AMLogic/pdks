"""Cases for sanity/pdkdiff.py, the re-pin comparison of two GF180MCU installs.

    NGSPICE=/path/to/ngspice python3 -m unittest sanity.test_pdkdiff

The comparison cases read and compare traces written here and need no
simulator. The install cases stand two small prefixes in temporary
directories (a bootstrap stamp, then design.<ext> and sm141064.<ext> holding
one generic BSIM4 card per device) and run the real decks/mos_iv.sp through
them; without ngspice (NGSPICE, else PATH) they are skipped.
"""

import contextlib
import io
import os
import re
import shutil
import tempfile
import unittest
from unittest import mock

from sanity import pdkdiff

NGSPICE = os.environ.get("NGSPICE") or shutil.which("ngspice")
OLD, NEW = "faef89e8c1b392733c32820a7b12e3a3847cc18c", "b6866b82e2bd560a29f3576c19106ff7b8b41b10"
CARDS = {".ngspice": OLD, ".spice": NEW}


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    return path


class CompareTest(unittest.TestCase):
    def test_equal_traces_are_identical(self):
        trace = ([0.0, 0.005, 0.01], [-1e-12, -2e-12, -4e-12])
        r = pdkdiff.compare(trace, (list(trace[0]), list(trace[1])))
        self.assertIs(r["identical"], True)
        self.assertEqual((r["points"], r["changed"]), (3, 0))
        self.assertEqual((r["bias"], r["base"], r["cand"], r["shift"]), (None,) * 4)

    def test_a_small_current_change_on_the_same_grid_is_reported(self):
        bias = [0.0, 0.005, 0.01, 0.015]
        base = [-1e-12, -2e-12, -4e-12, -8e-12]
        cand = list(base)
        cand[2] *= 1 + 1e-15  # one part in 1e15 at one point
        r = pdkdiff.compare((bias, base), (list(bias), cand))
        self.assertIs(r["identical"], False)
        self.assertEqual((r["points"], r["changed"]), (4, 1))
        self.assertEqual(r["bias"], 0.01)
        self.assertEqual((r["base"], r["cand"]), (-4e-12, cand[2]))
        self.assertEqual(r["shift"], cand[2] - base[2])
        self.assertLess(r["shift"], 0)  # signed: a current that fell is negative

    def test_the_largest_shift_is_reported_and_a_tie_takes_the_lower_bias(self):
        bias = [0.0, 1.0, 2.0, 3.0]
        base = [1e-3] * 4
        cand = [1e-3, 1e-3 + 3e-5, 1e-3 - 3e-6, 1e-3 + 2e-5]
        r = pdkdiff.compare((bias, base), (list(bias), cand))
        self.assertEqual(r["changed"], 3)
        self.assertEqual((r["bias"], r["shift"]), (1.0, cand[1] - base[1]))
        cand = [1e-3, 1e-3 + 2e-6, 1e-3 - 2e-6, 1e-3]
        r = pdkdiff.compare((bias, base), (list(bias), cand))
        self.assertEqual((r["changed"], r["bias"]), (2, 1.0))

    def test_a_sign_flip_is_a_change(self):
        base = ([0.0, 3.3], [-1e-3, -2e-3])
        r = pdkdiff.compare(base, ([0.0, 3.3], [-1e-3, 2e-3]))
        self.assertEqual((r["changed"], r["bias"], r["shift"]), (1, 3.3, 4e-3))

    def test_different_bias_grids_are_refused(self):
        base = ([0.0, 0.005, 0.01], [-1e-12, -2e-12, -4e-12])
        for cand in ([0.0, 0.005], [-1e-12, -2e-12]), ([0.0, 0.005, 0.01 + 1e-15], [-1e-12, -2e-12, -4e-12]):
            with self.subTest(cand=cand), self.assertRaises(pdkdiff.Invalid) as refused:
                pdkdiff.compare(base, cand)
            self.assertIn("bias grid", str(refused.exception))


class GridTest(unittest.TestCase):
    def test_complete_signed_grids_allow_ngspice_roundoff(self):
        for dev in pdkdiff.DEVICES:
            config = pdkdiff.conditions(dev)
            bias = [0.0]
            for _ in range(660):
                bias.append(bias[-1] + config["pol"] * config["vstep"])
            with self.subTest(device=dev):
                pdkdiff.validate_grid(bias, "trace", config)

    def test_full_length_grids_with_wrong_samples_are_refused(self):
        for dev in pdkdiff.DEVICES:
            config = pdkdiff.conditions(dev)
            bias = [config["pol"] * i * config["vstep"] for i in range(661)]
            for point in (0, 330, 660):
                bad = list(bias)
                bad[point] += 0.001
                with self.subTest(device=dev, point=point), self.assertRaises(pdkdiff.Invalid) as refused:
                    pdkdiff.validate_grid(bad, "trace", config)
                self.assertIn("invalid bias grid in trace at point %d" % point, str(refused.exception))


class TraceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        self.tmp = tmp

    def read(self, text, name="trace"):
        return pdkdiff.read_trace(write(os.path.join(self.tmp, name), text))

    def test_the_exported_numbers_are_read_exactly(self):
        text = "".join("% .17e  % .17e\n" % (x, -x * 1e-3) for x in (0.0, 0.005, 3.299999999999952))
        bias, current = self.read(text)
        self.assertEqual((bias, current), ([0.0, 0.005, 3.299999999999952], [-0.0, -5e-06, -3.299999999999952e-03]))

    def test_a_missing_trace_is_refused(self):
        with self.assertRaises(pdkdiff.Invalid) as refused:
            pdkdiff.read_trace(os.path.join(self.tmp, "absent"))
        self.assertIn("missing trace", str(refused.exception))

    def test_a_malformed_trace_is_refused(self):
        good = "% .17e  % .17e\n" % (0.0, 1e-12)
        for bad, line in ((good + "x\n", 2), (good + "1 2 3\n", 2), (good + "\n" + good, 2), (good + "vgs id\n", 2),
                          ("0.0\n", 1), (good.replace("e+00", "e", 1), 1), ("", None)):
            with self.subTest(bad=bad), self.assertRaises(pdkdiff.Invalid) as refused:
                self.read(bad)
            message = str(refused.exception)
            self.assertIn("malformed", message)
            if line is None:
                self.assertIn("no samples", message)
            else:
                self.assertIn("line %d is" % line, message)

    def test_a_non_utf8_trace_is_refused(self):
        path = os.path.join(self.tmp, "invalid")
        with open(path, "wb") as f:
            f.write(b"0.0 1e-12\n\xff")
        with self.assertRaises(pdkdiff.Invalid) as refused:
            pdkdiff.read_trace(path)
        self.assertIn("malformed trace", str(refused.exception))
        self.assertIn(path, str(refused.exception))

    def test_a_non_finite_value_is_refused(self):
        for token in ("nan", "-nan", "inf", "-inf", "1e999"):
            with self.subTest(token=token), self.assertRaises(pdkdiff.Invalid) as refused:
                self.read("% .17e  %s\n" % (0.0, token))
            self.assertIn("non-finite", str(refused.exception))
            self.assertIn("line 1", str(refused.exception))


@unittest.skipUnless(NGSPICE, "ngspice not found: set NGSPICE or put it on PATH")
class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        self.tmp = tmp

    def install(self, name, layout, vth0=(0.60, -0.60), models=True):
        """A stand-in GF180MCU prefix: the bootstrap stamp, then design.<ext>
        and sm141064.<ext> with one generic BSIM4 card per device."""
        root = os.path.join(self.tmp, name)
        ngspice = os.path.join(root, "gf180mcu", "gf180mcu_fd_pr", "models", "ngspice")
        write(os.path.join(root, "gf180mcu", ".bootstrap-stamp"), "gf180mcu %s %064x\n" % (CARDS[layout], 0xABCDEF))
        if models:
            write(os.path.join(ngspice, "design" + layout), "* stand-in for the GF180MCU design file\n")
            write(os.path.join(ngspice, "sm141064" + layout),
                  "* stand-in for the GF180MCU device library: one generic BSIM4 card per device\n"
                  ".lib typical\n"
                  ".model nfet_03v3 nmos level=14 version=4.7 vth0=%g tox=6e-9 u0=0.040 npeak=1.7e17\n"
                  ".model pfet_03v3 pmos level=14 version=4.7 vth0=%g tox=6e-9 u0=0.010 npeak=1.7e17\n"
                  ".endl typical\n" % vth0)
        return root

    def diff(self, baseline, candidate, ngspice=NGSPICE):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = pdkdiff.main(["--baseline", baseline, "--candidate", candidate, "--ngspice", ngspice])
        return status, out.getvalue(), err.getvalue()

    def results(self, report):
        """The report's result lines as {device sweep: rest of line}."""
        rows = [line.split(None, 2) for line in report.splitlines() if line.startswith(pdkdiff.DEVICES)]
        return {" ".join(row[:2]): row[2] for row in rows}

    def test_one_library_in_both_layouts_compares_identical(self):
        status, report, err = self.diff(self.install("baseline", ".ngspice"), self.install("candidate", ".spice"))
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(self.results(report), {"%s %s" % (dev, sweep): "identical (661 points)"
                                                for dev in pdkdiff.DEVICES for sweep in pdkdiff.SWEEPS})
        self.assertIn("4 comparisons: 4 identical, 0 changed", report)
        for token in (OLD, NEW, "gf180mcu_fd_pr", ".ngspice", ".spice", "ngspice-", "sha256", "numdgt = 17", "25 C"):
            self.assertIn(token, report)

    def test_matching_interrupted_sweeps_are_refused(self):
        baseline = self.install("baseline", ".ngspice")
        candidate = self.install("candidate", ".spice")
        for prefix, layout in ((baseline, ".ngspice"), (candidate, ".spice")):
            write(os.path.join(prefix, "gf180mcu", "gf180mcu_fd_pr", "models", "ngspice", "design" + layout),
                  "* Interrupt the nFET sweeps at 1 V\n.control\nstop when v(g) > 1\n.endc\n")
        status, report, err = self.diff(baseline, candidate)
        self.assertEqual((status, report), (2, ""))
        self.assertIn("baseline_nfet_03v3.vg_lin", err)
        self.assertIn("201", err)
        self.assertIn("661", err)

    def test_scratch_directory_with_spaces(self):
        baseline = self.install("baseline", ".ngspice")
        candidate = self.install("candidate", ".spice")
        scratch = os.path.join(self.tmp, "scratch space")
        os.mkdir(scratch)
        with mock.patch.object(tempfile, "tempdir", scratch):
            status, report, err = self.diff(baseline, candidate)
        self.assertEqual((status, err), (0, ""))
        self.assertIn("4 comparisons: 4 identical, 0 changed", report)

    def test_unlaunchable_simulator_fails_with_a_diagnostic(self):
        invalid = write(os.path.join(self.tmp, "invalid-ngspice"), "not an executable format\n")
        os.chmod(invalid, 0o755)
        status, report, err = self.diff(self.install("baseline", ".ngspice"),
                                       self.install("candidate", ".spice"), invalid)
        self.assertEqual((status, report), (2, ""))
        self.assertIn(invalid, err)

    def test_undecodable_trace_fails_with_a_diagnostic(self):
        def corrupt_trace(ng, deck, cwd):
            path = os.path.splitext(deck)[0] + ".vg_lin"
            with open(path, "wb") as f:
                f.write(b"0.0 1e-12\n\xff")

        with mock.patch.object(pdkdiff, "ngspice", side_effect=corrupt_trace):
            status, report, err = self.diff(self.install("baseline", ".ngspice"),
                                           self.install("candidate", ".spice"))
        self.assertEqual((status, report), (2, ""))
        self.assertIn("baseline_nfet_03v3.vg_lin", err)
        self.assertIn("malformed trace", err)

    def test_undecodable_stamp_fails_with_a_diagnostic(self):
        baseline = self.install("baseline", ".ngspice")
        stamp = os.path.join(baseline, "gf180mcu", ".bootstrap-stamp")
        with open(stamp, "wb") as f:
            f.write(b"\xff")
        status, report, err = self.diff(baseline, self.install("candidate", ".spice"))
        self.assertEqual((status, report), (2, ""))
        self.assertIn(stamp, err)

    def test_a_moved_device_is_reported_with_its_largest_shift(self):
        status, report, err = self.diff(self.install("baseline", ".ngspice"),
                                       self.install("candidate", ".spice", (0.60, -0.6001)))
        self.assertEqual((status, err), (1, ""))
        rows = self.results(report)
        self.assertEqual([rows["nfet_03v3 %s" % s] for s in pdkdiff.SWEEPS], ["identical (661 points)"] * 2)
        self.assertIn("4 comparisons: 2 identical, 2 changed", report)
        for sweep in pdkdiff.SWEEPS:
            self.assertIn("changed: 661 of 661 points", rows["pfet_03v3 " + sweep])
        changed = [line for line in report.splitlines() if "candidate - baseline" in line]
        self.assertEqual(len(changed), 2)
        for line in changed:
            values = [float(v) for v in re.findall(r"[-+]?\d+\.\d+e[-+]\d+", line)]
            bias, base, cand, shift = values[-4:]
            self.assertTrue(-3.3 <= bias <= 0.0, line)
            self.assertLess(cand, base, "a higher |Vth0| lowers the pFET current")
            self.assertEqual(shift, cand - base)

    def test_missing_models_fail_with_a_diagnostic(self):
        candidate = self.install("candidate", ".spice", models=False)
        status, report, err = self.diff(self.install("baseline", ".ngspice"), candidate)
        self.assertEqual((status, report), (2, ""))
        self.assertIn("candidate", err)
        self.assertIn(os.path.join(candidate, "gf180mcu", "gf180mcu_fd_pr", "models", "ngspice"), err)

    def test_a_failed_simulation_fails_with_a_diagnostic(self):
        baseline = self.install("baseline", ".ngspice")
        with open(os.path.join(baseline, "gf180mcu", "gf180mcu_fd_pr", "models", "ngspice", "sm141064.ngspice")) as f:
            library = f.read().replace("nfet_03v3 nmos", "nfet_03v3_x nmos")
        write(os.path.join(baseline, "gf180mcu", "gf180mcu_fd_pr", "models", "ngspice", "sm141064.ngspice"), library)
        status, report, err = self.diff(baseline, self.install("candidate", ".spice"))
        self.assertEqual((status, report), (2, ""))
        self.assertIn("baseline nfet_03v3", err)
        self.assertIn("ngspice failed", err)


if __name__ == "__main__":
    unittest.main()
