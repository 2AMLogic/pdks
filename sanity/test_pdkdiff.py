"""Cases for sanity/pdkdiff.py, the re-pin comparison of two installs of one kit.

    NGSPICE=/path/to/ngspice python3 -m unittest sanity.test_pdkdiff

The comparison cases read and compare traces written here and need no
simulator. The kit cases read stand-in prefixes no simulator sees. The
install cases stand small prefixes up in temporary directories and run the
real decks/mos_iv.sp through them; without ngspice (NGSPICE, else PATH) they
are skipped. A stand-in GF180MCU prefix is a bootstrap stamp, then
design.<ext> and sm141064.<ext> holding one generic BSIM4 card per device,
in the *.ngspice and *.spice layouts. A stand-in SKY130 prefix is the stamp,
nodeinfo.json, the spiceinit and the binned library's layout
(sky130.lib.spice, corners/<corner>.spice, all.spice and the two devices' pm3 files)
with one BSIM4 subcircuit per device and corner. A stand-in IHP prefix is
the stamp, the spiceinit, two dummy .osdi files and the six MOS model files
with one BSIM4 subcircuit per device; its spiceinit loads no OSDI, since a
BSIM4 card needs none and a dummy .osdi cannot be loaded.
"""

import contextlib
import io
import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sanity import pdkdiff

NGSPICE = os.environ.get("NGSPICE") or shutil.which("ngspice")
OLD, NEW = "faef89e8c1b392733c32820a7b12e3a3847cc18c", "b6866b82e2bd560a29f3576c19106ff7b8b41b10"
CARDS = {".ngspice": OLD, ".spice": NEW}
HEX = "%064x" % 0xABCDEF
OPEN_PDKS, FD_PR = "d658698bd8bcf4e05fc7b5991a701247ba0d744c", "403964dc7f9cca5ec1a8cc7b4f2a6f532b781676"
IHP_COMMIT = "737ab476b1b6e89618458b739af5df9b67e2d3b2"
IHP_PKGS = ("ihp-sg13g2", "ihp-sg13cmos5l")
CARD = ".model %(m)s %(kind)s level=14 version=4.7 vth0=%(vt)g tox=4.1e-9 u0=0.040 npeak=1.0e17\n"
NOTE = ("note       compiled .osdi libraries that differ between the installs: psp103.osdi "
        "(the sweeps decide the exit status)")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    return path


def kit(name):
    return pdkdiff.KITS[name]()


def ihp_stamp(pdk, commit=IHP_COMMIT):
    return "%s %s openvaf-r v24.0.2mob target generic %s\n" % (pdk, commit, HEX)


def sky130_card(root, dev, corner):
    """A stand-in pm3 file of a SKY130 prefix."""
    return os.path.join(root, "sky130", "sky130A", "libs.ref", "sky130_fd_pr", "spice",
                       "sky130_fd_pr__%s__%s.pm3.spice" % (dev, corner))


def sky130_libraries(root):
    """Write the top-level and corner selectors shared by the stand-ins."""
    models = os.path.join(root, pdkdiff.SKY_NGSPICE)
    write(os.path.join(models, "sky130.lib.spice"),
          "".join('.lib %s\n.include "corners/%s.spice"\n.endl %s\n' % (c, c, c) for c in ("tt", "ss", "ff")))
    write(os.path.join(models, "all.spice"), ".option scale=1.0u\n")
    for corner in ("tt", "ss", "ff"):
        selector = os.path.join(models, "corners", corner + ".spice")
        nfet = sky130_card(root, "nfet_01v8", corner)
        pfet = sky130_card(root, "pfet_01v8", corner)
        wrapper = pfet.replace(".pm3.spice", ".corner.spice")
        write(wrapper, '.include "%s"\n' % os.path.basename(pfet))
        paths = (os.path.join(models, "all.spice"), nfet, wrapper)
        write(selector, "".join('.include "%s"\n' % os.path.relpath(path, os.path.dirname(selector))
                                for path in paths))


def ihp_model(pdk, root, name):
    """A stand-in MOS model file of an IHP prefix."""
    return os.path.join(root, pdk, "IHP-Open-PDK", pdk, "libs.tech", "ngspice", "models", name)


def ihp_osdi(pdk, root, name="psp103.osdi"):
    return os.path.join(root, pdk, "ngspice", "osdi", name)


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
    def grids(self, dev):
        config = dict(vdd=dev.vdd, vgstart=dev.vgstart, vstep=dev.vstep, pol=dev.pol)
        count = round((dev.vdd - dev.vgstart) / dev.vstep) + 1
        stepped = [dev.vgstart]
        for _ in range(count - 1):
            stepped.append(stepped[-1] + dev.pol * dev.vstep)
        exact = [dev.pol * (dev.vgstart + i * dev.vstep) for i in range(count)]
        return config, stepped, exact

    def test_complete_signed_grids_allow_ngspice_roundoff(self):
        for name in pdkdiff.KITS:
            for dev in kit(name)["devices"]:
                config, stepped, _ = self.grids(dev)
                with self.subTest(kit=name, device=dev.name):
                    pdkdiff.validate_grid(stepped, "trace", config)

    def test_full_length_grids_with_wrong_samples_are_refused(self):
        for name in pdkdiff.KITS:
            for dev in kit(name)["devices"]:
                config, _, exact = self.grids(dev)
                for point in sorted({0, len(exact) // 2, len(exact) - 1}):
                    bad = list(exact)
                    bad[point] += 0.001
                    with self.subTest(kit=name, device=dev.name, point=point), self.assertRaises(pdkdiff.Invalid) as refused:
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


class KitTest(unittest.TestCase):
    """What each kit compares, with which conditions, and how its library is
    read from a prefix. No simulator."""

    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        self.tmp = tmp

    def main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = pdkdiff.main(list(args))
        return status, out.getvalue(), err.getvalue()

    def test_the_default_kit_is_gf180mcu(self):
        none = os.path.join(self.tmp, "none")
        status, _, err = self.main("--baseline", none, "--candidate", none, "--ngspice", "/nonexistent/ngspice")
        self.assertEqual(status, 2)
        self.assertIn(os.path.join(none, "gf180mcu", "gf180mcu_fd_pr", "models", "ngspice"), err)

    def test_an_unknown_kit_is_refused(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            pdkdiff.main(["--pdk", "no-such-kit", "--baseline", "a", "--candidate", "b", "--ngspice", "n"])

    def test_corners_are_the_typical_one_plus_the_slow_and_fast_pair_on_request(self):
        for name, typical, pair in (("gf180mcu", "typical", ("ss", "ff")), ("sky130", "tt", ("ss", "ff")),
                                    ("ihp-sg13g2", "mos_tt", ("mos_ss", "mos_ff")),
                                    ("ihp-sg13cmos5l", "mos_tt", ("mos_ss", "mos_ff"))):
            k = kit(name)
            with self.subTest(kit=name):
                self.assertEqual((k["typical"], k["corners"]), (typical, pair))
                self.assertEqual(pdkdiff.corners_of(k, False), (typical,))
                self.assertEqual(pdkdiff.corners_of(k, True), (typical,) + pair)

    def test_the_devices_are_the_sanity_checks_tables_at_their_own_conditions(self):
        cols = "name pol w l vdd vlin temp vstep imeas vgstart".split()
        table = {name: [tuple(getattr(d, c) for c in cols) for d in kit(name)["devices"]] for name in pdkdiff.KITS}
        self.assertEqual(table["gf180mcu"], [("nfet_03v3", 1, 10, 0.28, 3.3, 0.05, 25, 0.005, "i(vd)", 0.0),
                                             ("pfet_03v3", -1, 10, 0.28, 3.3, 0.05, 25, 0.005, "i(vd)", 0.0)])
        self.assertEqual(table["sky130"], [("nfet_01v8", 1, 7.00, 0.15, 1.8, 0.05, 27, 0.005, "i(vs)", 0.0),
                                           ("pfet_01v8", -1, 7.00, 0.15, 1.8, 0.05, 27, 0.005, "i(vs)", 0.0)])
        ihp = [("sg13_lv_nmos", 1, 10.00, 0.13, 1.2, 0.05, 27, 0.002, "i(vd)", 0.0),
               ("sg13_lv_pmos", -1, 10.00, 0.13, 1.2, 0.05, 27, 0.002, "i(vd)", 0.0),
               ("sg13_hv_nmos", 1, 10.00, 0.45, 3.3, 0.1, 27, 0.002, "i(vd)", 0.0),
               ("sg13_hv_pmos", -1, 10.00, 0.40, 3.3, 0.1, 27, 0.002, "i(vd)", 0.0)]
        self.assertEqual((table["ihp-sg13g2"], table["ihp-sg13cmos5l"]), (ihp, ihp))
        for name, inst in (("sky130", "X1 d g s 0 sky130_fd_pr__nfet_01v8 w=7 l=0.15"),
                           ("ihp-sg13g2", "X1 d g s 0 sg13_hv_pmos w=10u l=0.4u ng=1")):
            self.assertIn(inst, [d.instance for d in kit(name)["devices"]])

    def test_a_device_is_named_with_its_corner_off_the_typical_one(self):
        dev = kit("sky130")["devices"][0]
        self.assertEqual((pdkdiff.label(dev, "tt", "tt"), pdkdiff.label(dev, "ss", "tt")), ("nfet_01v8", "nfet_01v8 ss"))

    def test_the_report_names_the_conditions_the_corners_and_a_differing_osdi(self):
        revision = "IHP-Open-PDK c%d, OpenVAF-reloaded v9 (generic target), libs.tech/ngspice/models"
        sides = (("baseline", dict(prefix="/a", files=[("m.lib", "1" * 64)], osdi=[("psp103.osdi", "2" * 64)],
                                  revision=[revision % 1])),
                 ("candidate", dict(prefix="/b", files=[("m.lib", "1" * 64)], osdi=[("psp103.osdi", "3" * 64)],
                                    revision=[revision % 2])))
        same = dict(points=601, changed=0, identical=True, bias=None, base=None, cand=None, shift=None)
        results = [("sg13_lv_nmos", s, same) for s in pdkdiff.SWEEPS]
        sim = dict(path="/ng", version="ngspice-47", sha256="4" * 64)
        text = pdkdiff.report(kit("ihp-sg13g2"), sides, sim, results, ("mos_tt", "mos_ss", "mos_ff"))
        self.assertIn("IHP-Open-PDK ihp-sg13g2 re-pin comparison", text)
        self.assertIn("Conditions: mos_tt corner, 27 C; source and bulk at 0 V; Vgs swept from 0 V in 2 mV steps\n"
                      "  sg13_lv_nmos at W/L = 10/0.13 um and sg13_lv_pmos at W/L = 10/0.13 um: Vgs to 1.2 V, "
                      "vg_lin at Vds = 0.05 V, vg_sat at Vds = 1.2 V\n"
                      "  sg13_hv_nmos at W/L = 10/0.45 um and sg13_hv_pmos at W/L = 10/0.4 um: Vgs to 3.3 V, "
                      "vg_lin at Vds = 0.1 V, vg_sat at Vds = 3.3 V; biases negative for the pFETs\n", text)
        self.assertIn("Corners compared: mos_tt, mos_ss, mos_ff\n", text)
        self.assertIn("           IHP-Open-PDK c1, OpenVAF-reloaded v9 (generic target), libs.tech/ngspice/models\n", text)
        self.assertIn("osdi psp103.osdi    sha256 %s\n" % ("2" * 64), text)
        self.assertIn("osdi psp103.osdi    sha256 %s\n" % ("3" * 64), text)
        self.assertIn(NOTE + "\n", text)
        self.assertIn("2 comparisons: 2 identical, 0 changed", text)
        one = [("baseline", dict(prefix="/a", files=[], osdi=[], revision=["r"])),
               ("candidate", dict(prefix="/b", files=[], osdi=[], revision=["r"]))]
        text = pdkdiff.report(kit("sky130"), one, sim, [], ("tt",))
        self.assertIn("Conditions: tt corner, 27 C; source and bulk at 0 V; Vgs swept from 0 to 1.8 V in 5 mV steps\n"
                      "  vg_lin at Vds = 0.05 V, vg_sat at Vds = 1.8 V; nfet_01v8 and pfet_01v8 at W/L = 7/0.15 um, "
                      "biases negative for the pFET; current read as i(vs)\n", text)
        self.assertNotIn("Corners compared", text)
        self.assertNotIn("differ between the installs", text)
        text = pdkdiff.report(kit("gf180mcu"), one, sim, [], ("typical", "ss", "ff"))
        self.assertIn("GF180MCU re-pin comparison", text)
        self.assertIn("Corners compared: typical, ss, ff\n", text)

    # --- SKY130 prefixes ---

    def sky130(self, name, commit=FD_PR, pm3=True, spiceinit=True, stamp="sky130 %s %s %s\n" % ("5" * 64, "6" * 64, HEX)):
        root = os.path.join(self.tmp, name)
        a = os.path.join(root, "sky130", "sky130A")
        write(os.path.join(root, "sky130", ".bootstrap-stamp"), stamp)
        write(os.path.join(a, ".config", "nodeinfo.json"),
              json.dumps(dict(commit=dict(open_pdks=OPEN_PDKS), reference=dict(sky130_fd_pr=commit))))
        if spiceinit:
            write(os.path.join(root, "sky130", "ngspice", "spiceinit"), "set ngbehavior=hsa\nset ng_nomodcheck\n")
        sky130_libraries(root)
        if pm3:
            for dev in ("nfet_01v8", "pfet_01v8"):
                for corner in ("tt", "ss", "ff"):
                    write(sky130_card(root, dev, corner), "* stand-in\n")
        return root

    def test_sky130_reads_the_stamp_the_build_commits_and_the_device_files(self):
        root = self.sky130("a")
        lib = kit("sky130")["library"](root, "baseline", ("tt", "ss", "ff"))
        self.assertEqual(lib["revision"], [
            "open_pdks %s, sky130_fd_pr %s (sky130A/.config/nodeinfo.json)" % (OPEN_PDKS, FD_PR),
            "stamp: common.tar.zst %s, sky130_fd_pr.tar.zst %s" % ("5" * 64, "6" * 64)])
        library = os.path.join(root, "sky130", "sky130A", "libs.tech", "ngspice", "sky130.lib.spice")
        expected = {"sky130.lib.spice": pdkdiff.file_sha256(library)}
        expected["all.spice"] = pdkdiff.file_sha256(os.path.join(os.path.dirname(library), "all.spice"))
        for corner in ("tt", "ss", "ff"):
            selector = "corners/%s.spice" % corner
            expected[selector] = pdkdiff.file_sha256(os.path.join(os.path.dirname(library), selector))
            nfet = sky130_card(root, "nfet_01v8", corner)
            pfet = sky130_card(root, "pfet_01v8", corner)
            for path in (nfet, pfet, pfet.replace(".pm3.spice", ".corner.spice")):
                expected[os.path.basename(path)] = pdkdiff.file_sha256(path)
        self.assertEqual(dict(lib["files"]), expected)
        self.assertEqual(lib["spiceinit"], "set ngbehavior=hsa\nset ng_nomodcheck\n")
        self.assertEqual(lib["osdi"], [])
        self.assertEqual(lib["header"](kit("sky130")["devices"][0], "ss"), '.lib "%s" ss' % library)

    def test_sky130_without_nodeinfo_says_so_and_still_compares(self):
        root = self.sky130("a")
        nodeinfo = os.path.join(root, "sky130", "sky130A", ".config", "nodeinfo.json")
        os.remove(nodeinfo)
        for content in (None, "not json", "null", "[]", '"metadata"'):
            with self.subTest(content=content):
                if content is not None:
                    write(nodeinfo, content)
                lib = kit("sky130")["library"](root, "baseline", ("tt",))
                self.assertEqual(lib["revision"][0], "open_pdks not recorded, sky130_fd_pr not recorded "
                                                       "(sky130A/.config/nodeinfo.json)")

    def test_sky130_without_a_model_file_or_the_spiceinit_is_refused(self):
        root = self.sky130("a")
        victim = sky130_card(root, "pfet_01v8", "ss")
        os.remove(victim)
        with self.assertRaises(pdkdiff.Invalid) as refused:
            kit("sky130")["library"](root, "candidate", ("tt", "ss", "ff"))
        self.assertIn(os.path.realpath(victim), str(refused.exception))
        files = dict(kit("sky130")["library"](root, "candidate", ("tt",))["files"])
        self.assertIn("sky130_fd_pr__pfet_01v8__tt.pm3.spice", files)
        self.assertNotIn("corners/ss.spice", files)
        os.remove(os.path.join(root, "sky130", "ngspice", "spiceinit"))
        with self.assertRaises(pdkdiff.Invalid) as refused:
            kit("sky130")["library"](root, "candidate", ("tt",))
        self.assertIn(os.path.join(root, "sky130", "ngspice", "spiceinit"), str(refused.exception))

    def test_sky130_with_a_stamp_of_another_pdk_is_refused(self):
        root = self.sky130("a", stamp="gf180mcu %s %s\n" % (OLD, HEX))
        with self.assertRaises(pdkdiff.Invalid) as refused:
            kit("sky130")["library"](root, "baseline", ("tt",))
        self.assertIn("does not record the common.tar.zst and sky130_fd_pr.tar.zst SHA-256s", str(refused.exception))

    # --- IHP prefixes ---

    def ihp(self, pdk, name, spiceinit="* stand-in: BSIM4 cards, no OSDI\n", osdi=("psp103.osdi", "r3_cmc.osdi"),
            stamp=None):
        root = os.path.join(self.tmp, name)
        write(os.path.join(root, pdk, ".bootstrap-stamp"), stamp or ihp_stamp(pdk))
        for cls in ("lv", "hv"):
            write(ihp_model(pdk, root, "cornerMOS%s.lib" % cls),
                  ".LIB mos_tt\n.include sg13g2_mos%s_mod.lib\n.ENDL\n" % cls)
            write(ihp_model(pdk, root, "sg13g2_mos%s_mod.lib" % cls), ".include sg13g2_mos%s_parm.lib\n" % cls)
            write(ihp_model(pdk, root, "sg13g2_mos%s_parm.lib" % cls), "* stand-in\n")
        write(os.path.join(root, pdk, "ngspice", "spiceinit"), spiceinit)
        for n in osdi or ():
            write(ihp_osdi(pdk, root, n), "stand-in %s\n" % n)
        return root

    def test_ihp_reads_the_stamp_and_hashes_the_model_and_osdi_files(self):
        for pdk in IHP_PKGS:
            with self.subTest(pdk=pdk):
                root = self.ihp(pdk, "a_" + pdk)
                lib = kit(pdk)["library"](root, "baseline", ("mos_tt",))
                self.assertEqual(lib["revision"], ["IHP-Open-PDK %s, OpenVAF-reloaded v24.0.2mob (generic target), "
                                                   "libs.tech/ngspice/models" % IHP_COMMIT])
                tree = Path(root) / pdk / "IHP-Open-PDK"
                self.assertEqual(dict(lib["files"]), {str(path.relative_to(tree)): pdkdiff.file_sha256(path)
                                                      for path in tree.rglob("*.lib")})
                self.assertEqual(lib["osdi"], [(n, pdkdiff.file_sha256(ihp_osdi(pdk, root, n)))
                                               for n in ("psp103.osdi", "r3_cmc.osdi")])
                dev = kit(pdk)["devices"][3]
                self.assertEqual(lib["header"](dev, "mos_ff"),
                                 '.lib "%s/cornerMOShv.lib" mos_ff' % os.path.dirname(ihp_model(pdk, root, "x")))

    def test_ihp_points_every_osdi_load_at_the_prefixes_own_models(self):
        # A copied prefix keeps the original's absolute paths in its spiceinit text.
        root = self.ihp("ihp-sg13g2", "copied install",
                        spiceinit="* copy\nosdi '/original install/ihp-sg13g2/ngspice/osdi/psp103.osdi'\n"
                                  "osdi \"/original install/ihp-sg13g2/ngspice/osdi/r3_cmc.osdi\"\nosdi /elsewhere/r3_cmc.osdi\n"
                                  "set noaskquit\n")
        own = os.path.join(root, "ihp-sg13g2", "ngspice", "osdi")
        lib = kit("ihp-sg13g2")["library"](root, "candidate", ("mos_tt",))
        self.assertEqual(lib["spiceinit"], "* copy\nosdi '%s/psp103.osdi'\nosdi '%s/r3_cmc.osdi'\nosdi '%s/r3_cmc.osdi'\n"
                                              "set noaskquit\n" % (own, own, own))

    def test_ihp_spiceinit_loading_an_osdi_the_install_lacks_is_refused(self):
        root = self.ihp("ihp-sg13g2", "a", spiceinit="osdi '/original/ihp-sg13g2/ngspice/osdi/psp103.osdi'\n"
                                                 "osdi '/x/mosvar.osdi'\n")
        with self.assertRaises(pdkdiff.Invalid) as refused:
            kit("ihp-sg13g2")["library"](root, "candidate", ("mos_tt",))
        init = os.path.join(root, "ihp-sg13g2", "ngspice", "spiceinit")
        self.assertEqual(str(refused.exception),
                         "candidate: %s loads OSDI mosvar.osdi, which is not under %s (a copied install keeps the "
                         "original's paths; bootstrap.sh --pdk ihp-sg13g2 writes the set it compiled)"
                         % (init, os.path.dirname(ihp_osdi("ihp-sg13g2", root))))
        status, report, err = self.main("--pdk", "ihp-sg13g2", "--baseline", root, "--candidate", root,
                                        "--ngspice", "/nonexistent/ngspice")
        self.assertEqual((status, report), (2, ""))
        self.assertIn("mosvar.osdi", err)
        stale = "osdi '%s'\n" % ihp_osdi("ihp-sg13g2", os.path.join(self.tmp, "b"))  # this prefix's own, never written
        bare = self.ihp("ihp-sg13g2", "b", osdi=(), spiceinit=stale)
        with self.assertRaises(pdkdiff.Invalid) as refused:
            kit("ihp-sg13g2")["library"](bare, "baseline", ("mos_tt",))
        self.assertIn("baseline: %s loads OSDI psp103.osdi, which is not under"
                      % os.path.join(bare, "ihp-sg13g2", "ngspice", "spiceinit"), str(refused.exception))
        empty = self.ihp("ihp-sg13g2", "c", osdi=())
        self.assertEqual(kit("ihp-sg13g2")["library"](empty, "baseline", ("mos_tt",))["osdi"], [])

    def test_unparseable_osdi_directive_is_refused(self):
        for line in ("osdi", "osdi '/original install/psp103.osdi", "osdi psp103.osdi second.osdi"):
            with self.subTest(line=line):
                root = self.ihp("ihp-sg13g2", "bad", spiceinit=line + "\n")
                with self.assertRaisesRegex(pdkdiff.Invalid, "cannot parse OSDI"):
                    kit("ihp-sg13g2")["library"](root, "candidate", ("mos_tt",))

    def test_an_osdi_symlink_to_the_original_prefix_is_refused(self):
        pdk = "ihp-sg13g2"
        original = self.ihp(pdk, "original")
        copy = self.ihp(pdk, "copy", spiceinit="osdi '%s'\n" % ihp_osdi(pdk, original), osdi=("r3_cmc.osdi",))
        os.symlink(ihp_osdi(pdk, original), ihp_osdi(pdk, copy))
        with self.assertRaisesRegex(pdkdiff.Invalid, "loads OSDI psp103.osdi"):
            kit(pdk)["library"](copy, "candidate", ("mos_tt",))

    def test_ihp_without_a_model_file_is_refused(self):
        root = self.ihp("ihp-sg13cmos5l", "a")
        victim = ihp_model("ihp-sg13cmos5l", root, "cornerMOShv.lib")
        os.remove(victim)
        with self.assertRaises(pdkdiff.Invalid) as refused:
            kit("ihp-sg13cmos5l")["library"](root, "baseline", ("mos_tt",))
        self.assertIn("baseline: cannot read ihp-sg13cmos5l model file " + os.path.realpath(victim), str(refused.exception))

    def test_ihp_with_a_stamp_of_another_pdk_or_without_the_compiler_is_refused(self):
        for stamp in (ihp_stamp("ihp-sg13g2").replace("ihp-sg13g2", "gf180mcu", 1),
                      "ihp-sg13g2 %s openvaf v24.0.2mob target generic %s\n" % (IHP_COMMIT, HEX),
                      "ihp-sg13g2 %s\n" % IHP_COMMIT):
            with self.subTest(stamp=stamp):
                root = self.ihp("ihp-sg13g2", "s", stamp=stamp)
                with self.assertRaises(pdkdiff.Invalid) as refused:
                    kit("ihp-sg13g2")["library"](root, "baseline", ("mos_tt",))
                self.assertIn("does not record the IHP-Open-PDK commit", str(refused.exception))
                self.assertIn(os.path.join(root, "ihp-sg13g2", ".bootstrap-stamp"), str(refused.exception))

    def test_ihp_hashes_the_includes_of_only_the_requested_corners(self):
        pdk = "ihp-sg13g2"
        root = self.ihp(pdk, "corners")
        for cls in ("lv", "hv"):
            corner = ihp_model(pdk, root, "cornerMOS%s.lib" % cls)
            with open(corner, "a") as f:
                f.write('.lib mos_ss\n.inc "slow/%s card.lib"\n.endl\n' % cls)
        library = kit(pdk)["library"]
        typical = library(root, "baseline", ("mos_tt",))
        self.assertEqual(len(typical["files"]), 6)
        tree = Path(root) / pdk / "IHP-Open-PDK"
        extra = {}
        for cls in ("lv", "hv"):
            path = Path(write(ihp_model(pdk, root, "slow/%s card.lib" % cls), "* slow %s\n" % cls))
            extra[str(path.relative_to(tree))] = pdkdiff.file_sha256(path)
        slow = library(root, "baseline", ("mos_tt", "mos_ss"))
        self.assertEqual(dict(slow["files"]), dict(typical["files"], **extra))

    def test_ihp_refuses_an_unresolved_nested_library_section(self):
        pdk = "ihp-sg13g2"
        baseline = self.ihp(pdk, "baseline")
        candidate = self.ihp(pdk, "candidate")
        write(ihp_model(pdk, candidate, "cornerMOSlv.lib"), ".lib mos_tt\n.lib lv-models.lib nominal\n.endl\n")
        nested = ihp_model(pdk, candidate, "lv-models.lib")
        for exists in (False, True):
            with self.subTest(exists=exists):
                if exists:
                    write(nested, ".lib other\n.endl\n")
                status, report, err = self.main("--pdk", pdk, "--baseline", baseline, "--candidate", candidate,
                                                "--ngspice", "/nonexistent/ngspice")
                self.assertEqual((status, report), (2, ""))
                self.assertIn(nested, err)
                if exists:
                    self.assertIn("nominal", err)

    def test_ihp_hashes_each_requested_section_of_the_same_nested_library(self):
        pdk = "ihp-sg13g2"
        root = self.ihp(pdk, "baseline")
        models = Path(ihp_model(pdk, root, "cornerMOSlv.lib")).parent
        write(models / "cornerMOSlv.lib", ".lib mos_tt\n.lib lv-models.lib nominal\n.endl\n"
                                         ".lib mos_ss\n.lib lv-models.lib slow\n.endl\n")
        with (models / "cornerMOShv.lib").open("a") as f:
            f.write(".lib mos_ss\n.include sg13g2_moshv_mod.lib\n.endl\n")
        write(models / "lv-models.lib", ".lib nominal\n.include sg13g2_moslv_mod.lib\n.endl\n"
                                       ".lib slow\n.include slow.lib\n.endl\n")
        write(models / "slow.lib", "* slow models\n")

        library = kit(pdk)["library"]
        relative = models.relative_to(Path(root) / pdk / "IHP-Open-PDK")
        slow = str(relative / "slow.lib")
        typical_files = dict(library(root, "baseline", ("mos_tt",))["files"])
        self.assertNotIn(slow, typical_files)
        files = library(root, "baseline", ("mos_tt", "mos_ss"))["files"]
        self.assertEqual(dict(files), {**typical_files, slow: pdkdiff.file_sha256(models / "slow.lib")})
        self.assertEqual(len(files), len(typical_files) + 1)


@unittest.skipUnless(NGSPICE, "ngspice not found: set NGSPICE or put it on PATH")
class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        self.tmp = tmp

    def diff(self, baseline, candidate, *args, ngspice=NGSPICE):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = pdkdiff.main(list(args) + ["--baseline", baseline, "--candidate", candidate, "--ngspice", ngspice])
        return status, out.getvalue(), err.getvalue()

    def rows(self, report):
        """The report's result lines as {device [corner] sweep: rest of line}."""
        found = re.findall(r"^(.+?) +(vg_lin|vg_sat) +(identical.*|changed:.*)$", report, re.M)
        return {"%s %s" % (dev, sweep): rest for dev, sweep, rest in found}

    def copy(self, root, name):
        return shutil.copytree(root, os.path.join(self.tmp, name))

    def edit(self, path, old, new):
        with open(path) as f:
            text = f.read()
        self.assertIn(old, text)
        write(path, text.replace(old, new))

    # --- GF180MCU stand-ins ---

    def gf180mcu(self, name, layout, vth0=(0.60, -0.60), models=True):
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

    def test_one_library_in_both_layouts_compares_identical(self):
        status, report, err = self.diff(self.gf180mcu("baseline", ".ngspice"), self.gf180mcu("candidate", ".spice"))
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(self.rows(report), {"%s %s" % (dev, sweep): "identical (661 points)"
                                             for dev in pdkdiff.GF_DEVICES for sweep in pdkdiff.SWEEPS})
        self.assertIn("4 comparisons: 4 identical, 0 changed", report)
        for token in (OLD, NEW, "gf180mcu_fd_pr", ".ngspice", ".spice", "ngspice-", "sha256", "numdgt = 17", "25 C"):
            self.assertIn(token, report)

    def test_matching_interrupted_sweeps_are_refused(self):
        baseline = self.gf180mcu("baseline", ".ngspice")
        candidate = self.gf180mcu("candidate", ".spice")
        for prefix, layout in ((baseline, ".ngspice"), (candidate, ".spice")):
            write(os.path.join(prefix, "gf180mcu", "gf180mcu_fd_pr", "models", "ngspice", "design" + layout),
                  "* Interrupt the nFET sweeps at 1 V\n.control\nstop when v(g) > 1\n.endc\n")
        status, report, err = self.diff(baseline, candidate)
        self.assertEqual((status, report), (2, ""))
        self.assertIn("baseline_nfet_03v3_typical.vg_lin", err)
        self.assertIn("201", err)
        self.assertIn("661", err)

    def test_scratch_directory_with_spaces(self):
        baseline = self.gf180mcu("baseline", ".ngspice")
        candidate = self.gf180mcu("candidate", ".spice")
        scratch = os.path.join(self.tmp, "scratch space")
        os.mkdir(scratch)
        with mock.patch.object(tempfile, "tempdir", scratch):
            status, report, err = self.diff(baseline, candidate)
        self.assertEqual((status, err), (0, ""))
        self.assertIn("4 comparisons: 4 identical, 0 changed", report)

    def test_unlaunchable_simulator_fails_with_a_diagnostic(self):
        invalid = write(os.path.join(self.tmp, "invalid-ngspice"), "not an executable format\n")
        os.chmod(invalid, 0o755)
        status, report, err = self.diff(self.gf180mcu("baseline", ".ngspice"), self.gf180mcu("candidate", ".spice"),
                                        ngspice=invalid)
        self.assertEqual((status, report), (2, ""))
        self.assertIn(invalid, err)

    def test_undecodable_trace_fails_with_a_diagnostic(self):
        def corrupt_trace(ng, deck, cwd=None, spiceinit=None):
            path = os.path.splitext(deck)[0] + ".vg_lin"
            with open(path, "wb") as f:
                f.write(b"0.0 1e-12\n\xff")

        with mock.patch.object(pdkdiff, "ngspice", side_effect=corrupt_trace):
            status, report, err = self.diff(self.gf180mcu("baseline", ".ngspice"), self.gf180mcu("candidate", ".spice"))
        self.assertEqual((status, report), (2, ""))
        self.assertIn("baseline_nfet_03v3_typical.vg_lin", err)
        self.assertIn("malformed trace", err)

    def test_undecodable_stamp_fails_with_a_diagnostic(self):
        baseline = self.gf180mcu("baseline", ".ngspice")
        stamp = os.path.join(baseline, "gf180mcu", ".bootstrap-stamp")
        with open(stamp, "wb") as f:
            f.write(b"\xff")
        status, report, err = self.diff(baseline, self.gf180mcu("candidate", ".spice"))
        self.assertEqual((status, report), (2, ""))
        self.assertIn(stamp, err)

    def test_a_moved_device_is_reported_with_its_largest_shift(self):
        status, report, err = self.diff(self.gf180mcu("baseline", ".ngspice"),
                                        self.gf180mcu("candidate", ".spice", (0.60, -0.6001)))
        self.assertEqual((status, err), (1, ""))
        rows = self.rows(report)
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
        candidate = self.gf180mcu("candidate", ".spice", models=False)
        status, report, err = self.diff(self.gf180mcu("baseline", ".ngspice"), candidate)
        self.assertEqual((status, report), (2, ""))
        self.assertIn("candidate", err)
        self.assertIn(os.path.join(candidate, "gf180mcu", "gf180mcu_fd_pr", "models", "ngspice"), err)

    def test_a_failed_simulation_fails_with_a_diagnostic(self):
        baseline = self.gf180mcu("baseline", ".ngspice")
        with open(os.path.join(baseline, "gf180mcu", "gf180mcu_fd_pr", "models", "ngspice", "sm141064.ngspice")) as f:
            library = f.read().replace("nfet_03v3 nmos", "nfet_03v3_x nmos")
        write(os.path.join(baseline, "gf180mcu", "gf180mcu_fd_pr", "models", "ngspice", "sm141064.ngspice"), library)
        status, report, err = self.diff(baseline, self.gf180mcu("candidate", ".spice"))
        self.assertEqual((status, report), (2, ""))
        self.assertIn("baseline nfet_03v3", err)
        self.assertIn("ngspice failed", err)

    def test_gf180mcu_corners_compare_the_ss_and_ff_sections_too(self):
        baseline, candidate = self.gf180mcu("baseline", ".ngspice"), self.gf180mcu("candidate", ".spice")
        for prefix, layout in ((baseline, ".ngspice"), (candidate, ".spice")):
            path = os.path.join(prefix, "gf180mcu", "gf180mcu_fd_pr", "models", "ngspice", "sm141064" + layout)
            with open(path) as f:
                text = f.read()
            ss = text.replace("typical", "ss").replace("vth0=0.6 ", "vth0=0.65 ").replace("vth0=-0.6 ", "vth0=-0.65 ")
            ff = text.replace("typical", "ff").replace("vth0=0.6 ", "vth0=0.55 ").replace("vth0=-0.6 ", "vth0=-0.55 ")
            write(path, text + ss + ff)
        status, report, err = self.diff(baseline, candidate, "--corners")
        self.assertEqual((status, err), (0, ""))
        self.assertIn("Corners compared: typical, ss, ff", report)
        self.assertEqual(len(self.rows(report)), 12)
        self.assertIn("12 comparisons: 12 identical, 0 changed", report)

    # --- SKY130 stand-ins ---

    def sky130(self, name):
        """A stand-in SKY130 prefix in the binned library's layout: the
        stamp, nodeinfo.json, the spiceinit, sky130.lib.spice with a tt, ss
        and ff section including corners/<corner>.spice, which includes
        all.spice and the two devices' pm3 files, each holding one BSIM4 subcircuit."""
        root = os.path.join(self.tmp, name)
        a = os.path.join(root, "sky130", "sky130A")
        write(os.path.join(root, "sky130", ".bootstrap-stamp"), "sky130 %s %s %s\n" % ("5" * 64, "6" * 64, HEX))
        write(os.path.join(a, ".config", "nodeinfo.json"),
              json.dumps(dict(commit=dict(open_pdks=OPEN_PDKS), reference=dict(sky130_fd_pr=FD_PR))))
        write(os.path.join(root, "sky130", "ngspice", "spiceinit"), "set ngbehavior=hsa\nset ng_nomodcheck\n")
        sky130_libraries(root)
        for corner, dv in (("tt", 0.0), ("ss", 0.05), ("ff", -0.05)):
            for dev, kind, vt in (("nfet_01v8", "nmos", 0.45), ("pfet_01v8", "pmos", -0.45)):
                card = CARD % dict(m="%s_%s" % (dev, corner), kind=kind, vt=vt + (dv if kind == "nmos" else -dv))
                write(sky130_card(root, dev, corner),
                      "* stand-in bin\n.subckt sky130_fd_pr__%s d g s b w=1 l=1\nM1 d g s b %s_%s w=w l=l\n"
                      % (dev, dev, corner) + card + ".ends\n")
        return root

    def test_sky130_stand_ins_compare_identical_under_the_spiceinit(self):
        status, report, err = self.diff(self.sky130("baseline"), self.sky130("candidate"), "--pdk", "sky130")
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(self.rows(report), {"%s %s" % (dev, sweep): "identical (361 points)"
                                             for dev in ("nfet_01v8", "pfet_01v8") for sweep in pdkdiff.SWEEPS})
        for token in (OPEN_PDKS, FD_PR, "open_pdks", "stamp: common.tar.zst", "sky130_fd_pr__nfet_01v8__tt.pm3.spice sha256",
                      "27 C", "i(vs)", "tt corner"):
            self.assertIn(token, report)
        self.assertIn("4 comparisons: 4 identical, 0 changed", report)

    def test_a_model_parameter_edited_in_a_copied_sky130_install_moves_its_device(self):
        original = self.sky130("original")
        edited = self.copy(original, "edited")
        self.edit(sky130_card(edited, "nfet_01v8", "tt"), "vth0=0.45", "vth0=0.46")
        status, report, err = self.diff(original, edited, "--pdk", "sky130")
        self.assertEqual((status, err), (1, ""))
        rows = self.rows(report)
        self.assertEqual([rows["nfet_01v8 %s" % s] for s in pdkdiff.SWEEPS], ["changed: 361 of 361 points"] * 2)
        self.assertEqual([rows["pfet_01v8 %s" % s] for s in pdkdiff.SWEEPS], ["identical (361 points)"] * 2)
        self.assertIn("nfet_01v8  vg_lin changed: 361 of 361 points", report)
        self.assertIn("4 comparisons: 2 identical, 2 changed", report)
        # The copy's files, not the original's, were hashed: its path and its edited card are the candidate's lines.
        head, cand = report.split("\ncandidate  ")
        self.assertTrue(cand.startswith(edited + "\n"))
        line = "sky130_fd_pr__nfet_01v8__tt.pm3.spice sha256 %s"
        edited_hash = pdkdiff.file_sha256(sky130_card(edited, "nfet_01v8", "tt"))
        original_hash = pdkdiff.file_sha256(sky130_card(original, "nfet_01v8", "tt"))
        self.assertIn(line % edited_hash, cand)
        self.assertIn(line % original_hash, head)
        self.assertNotIn(line % original_hash, cand)
        self.assertNotIn(line % edited_hash, head)

    def test_sky130_reports_the_corner_selector_and_the_cards_it_includes(self):
        original = self.sky130("original")
        edited = self.copy(original, "edited")
        selector = os.path.join(pdkdiff.SKY_NGSPICE, "corners", "tt.spice")
        tt = sky130_card(edited, "nfet_01v8", "tt")
        ff = sky130_card(edited, "nfet_01v8", "ff")
        self.edit(os.path.join(edited, selector), os.path.basename(tt), os.path.basename(ff))

        status, report, err = self.diff(original, edited, "--pdk", "sky130")
        self.assertEqual((status, err), (1, ""))
        self.assertEqual(self.rows(report), {"nfet_01v8 vg_lin": "changed: 361 of 361 points",
                                             "nfet_01v8 vg_sat": "changed: 361 of 361 points",
                                             "pfet_01v8 vg_lin": "identical (361 points)",
                                             "pfet_01v8 vg_sat": "identical (361 points)"})
        baseline, candidate = report.split("\ncandidate  ")
        self.assertIn("corners/tt.spice sha256 %s" % pdkdiff.file_sha256(os.path.join(original, selector)), baseline)
        self.assertIn("corners/tt.spice sha256 %s" % pdkdiff.file_sha256(os.path.join(edited, selector)), candidate)
        self.assertIn(os.path.basename(tt) + " sha256", baseline)
        self.assertIn("%s sha256 %s" % (os.path.basename(ff), pdkdiff.file_sha256(ff)), candidate)
        self.assertNotIn(os.path.basename(tt) + " sha256", candidate)

    def test_sky130_hashes_the_shared_scale_file_in_each_install(self):
        original = self.sky130("original")
        edited = self.copy(original, "edited")
        shared = os.path.join(pdkdiff.SKY_NGSPICE, "all.spice")
        self.edit(os.path.join(edited, shared), "scale=1.0u", "scale=1.01u")

        status, report, err = self.diff(original, edited, "--pdk", "sky130")
        self.assertEqual((status, err), (1, ""))
        self.assertIn("4 comparisons: 0 identical, 4 changed", report)
        baseline, candidate = report.split("\ncandidate  ")
        for root, section in ((original, baseline), (edited, candidate)):
            digest = pdkdiff.file_sha256(os.path.join(root, shared))
            self.assertIn("all.spice      sha256 %s" % digest, section)

    def test_a_corner_card_edited_in_a_copied_sky130_install_moves_that_corner_only(self):
        original = self.sky130("original")
        edited = self.copy(original, "edited")
        self.edit(sky130_card(edited, "pfet_01v8", "ss"), "vth0=-0.5", "vth0=-0.51")  # the ss pFET card: -0.45 - 0.05
        status, report, err = self.diff(original, edited, "--pdk", "sky130", "--corners")
        self.assertEqual((status, err), (1, ""))
        rows = self.rows(report)
        self.assertEqual([rows["pfet_01v8 ss %s" % s] for s in pdkdiff.SWEEPS], ["changed: 361 of 361 points"] * 2)
        self.assertEqual(len(rows), 12)
        self.assertEqual(sum(v.startswith("identical") for v in rows.values()), 10)
        self.assertIn("12 comparisons: 10 identical, 2 changed", report)

    def test_sky130_without_the_spiceinit_a_model_file_or_a_loadable_card_fails(self):
        original = self.sky130("original")
        noinit = self.copy(original, "noinit")
        os.remove(os.path.join(noinit, "sky130", "ngspice", "spiceinit"))
        status, report, err = self.diff(original, noinit, "--pdk", "sky130")
        self.assertEqual((status, report), (2, ""))
        self.assertIn("candidate", err)
        self.assertIn("spiceinit", err)
        nomodel = self.copy(original, "nomodel")
        victim = sky130_card(nomodel, "pfet_01v8", "tt")
        os.remove(victim)
        status, report, err = self.diff(original, nomodel, "--pdk", "sky130")
        self.assertEqual((status, report), (2, ""))
        self.assertIn(os.path.realpath(victim), err)
        broken = self.copy(original, "broken")
        self.edit(sky130_card(broken, "nfet_01v8", "tt"), "sky130_fd_pr__nfet_01v8 d", "sky130_fd_pr__nfet_01v8_x d")
        status, report, err = self.diff(broken, original, "--pdk", "sky130")
        self.assertEqual((status, report), (2, ""))
        self.assertIn("baseline nfet_01v8", err)
        self.assertIn("ngspice failed", err)

    # --- IHP stand-ins ---

    def ihp(self, pdk, name):
        """A stand-in IHP prefix: the stamp, a spiceinit that loads no OSDI,
        two dummy .osdi files, and the six MOS model files: each corner
        library section includes the class's wrapper file, which includes
        the class's parameter file with one BSIM4 card per device."""
        root = os.path.join(self.tmp, name)
        write(os.path.join(root, pdk, ".bootstrap-stamp"), ihp_stamp(pdk))
        for cls, devs in (("lv", (("sg13_lv_nmos", "nmos", 0.45), ("sg13_lv_pmos", "pmos", -0.40))),
                          ("hv", (("sg13_hv_nmos", "nmos", 0.50), ("sg13_hv_pmos", "pmos", -0.45)))):
            write(ihp_model(pdk, root, "cornerMOS%s.lib" % cls),
                  "".join(".LIB mos_%s\n.include sg13g2_mos%s_mod.lib\n.ENDL mos_%s\n" % (c, cls, c)
                          for c in ("tt", "ss", "ff")))
            write(ihp_model(pdk, root, "sg13g2_mos%s_mod.lib" % cls),
                  ".include sg13g2_mos%s_parm.lib\n" % cls + "".join(
                      ".subckt %s d g s b w=1 l=1 ng=1\nM1 d g s b %s_%s w=w l=l\n.ends\n" % (d, d, cls)
                      for d, _, _ in devs))
            write(ihp_model(pdk, root, "sg13g2_mos%s_parm.lib" % cls),
                  "".join(CARD % dict(m="%s_%s" % (d, cls), kind=kind, vt=vt) for d, kind, vt in devs))
        write(os.path.join(root, pdk, "ngspice", "spiceinit"), "* stand-in: BSIM4 cards, no OSDI\n")
        for n in ("psp103.osdi", "r3_cmc.osdi"):
            write(ihp_osdi(pdk, root, n), "stand-in %s\n" % n)
        return root

    def test_ihp_stand_ins_compare_identical(self):
        for pdk in IHP_PKGS:
            with self.subTest(pdk=pdk):
                status, report, err = self.diff(self.ihp(pdk, "baseline"), self.ihp(pdk, "candidate"), "--pdk", pdk)
                self.assertEqual((status, err), (0, ""))
                lv, hv = ("identical (601 points)",) * 2, ("identical (1651 points)",) * 2
                want = {"%s %s" % (dev, s): rest
                        for dev, rests in (("sg13_lv_nmos", lv), ("sg13_lv_pmos", lv), ("sg13_hv_nmos", hv),
                                           ("sg13_hv_pmos", hv))
                        for s, rest in zip(pdkdiff.SWEEPS, rests)}
                self.assertEqual(self.rows(report), want)
                for token in (IHP_COMMIT, "OpenVAF-reloaded v24.0.2mob", "osdi psp103.osdi", "sg13g2_moslv_parm.lib sha256",
                              "27 C", "2 mV steps", "mos_tt corner"):
                    self.assertIn(token, report)
                self.assertNotIn("differ between the installs", report)
                self.assertIn("8 comparisons: 8 identical, 0 changed", report)
                status, report, err = self.diff(self.ihp(pdk, "b2"), self.ihp(pdk, "c2"), "--pdk", pdk, "--corners")
                self.assertEqual((status, err), (0, ""))
                self.assertIn("Corners compared: mos_tt, mos_ss, mos_ff", report)
                self.assertIn("24 comparisons: 24 identical, 0 changed", report)

    def test_a_model_parameter_edited_in_a_copied_ihp_install_moves_its_device_and_is_hashed(self):
        for pdk in IHP_PKGS:
            with self.subTest(pdk=pdk):
                original = self.ihp(pdk, "original_" + pdk)
                edited = self.copy(original, "edited_" + pdk)
                self.edit(ihp_model(pdk, edited, "sg13g2_moslv_parm.lib"), "vth0=0.45", "vth0=0.46")
                with open(ihp_osdi(pdk, edited), "a") as f:
                    f.write("recompiled\n")
                status, report, err = self.diff(original, edited, "--pdk", pdk)
                self.assertEqual((status, err), (1, ""))
                rows = self.rows(report)
                self.assertEqual([rows["sg13_lv_nmos %s" % s] for s in pdkdiff.SWEEPS], ["changed: 601 of 601 points"] * 2)
                self.assertEqual(sum(v.startswith("identical") for v in rows.values()), 6)
                self.assertIn("sg13_lv_nmos vg_sat changed: 601 of 601 points", report)
                self.assertIn("8 comparisons: 6 identical, 2 changed", report)
                # The copy, not the original, was simulated and hashed: its path, its edited parameter file and its
                # recompiled .osdi are the candidate's lines, and the original's parameter file the baseline's.
                head, cand = report.split("\ncandidate  ")
                self.assertTrue(cand.startswith(edited + "\n"))
                parm = "sg13g2_moslv_parm.lib sha256 %s"
                self.assertIn(parm % pdkdiff.file_sha256(ihp_model(pdk, edited, "sg13g2_moslv_parm.lib")), cand)
                self.assertIn(parm % pdkdiff.file_sha256(ihp_model(pdk, original, "sg13g2_moslv_parm.lib")), head)
                self.assertNotIn(parm % pdkdiff.file_sha256(ihp_model(pdk, edited, "sg13g2_moslv_parm.lib")), head)
                self.assertIn("psp103.osdi    sha256 %s" % pdkdiff.file_sha256(ihp_osdi(pdk, edited)), cand)
                self.assertIn(NOTE, report)

    def test_sg13cmos5l_hashes_the_card_selected_through_linked_models(self):
        pdk = "ihp-sg13cmos5l"
        baseline = self.ihp(pdk, "original")
        candidate = self.copy(baseline, "copy")
        tree = Path(candidate) / pdk / "IHP-Open-PDK"
        models = Path("libs.tech/ngspice/models")
        cmos, g2 = tree / pdk / models, tree / "ihp-sg13g2" / models
        shutil.copytree(cmos, g2)
        card = "sg13g2_moslv_parm.lib"
        self.edit(g2 / card, "vth0=0.45", "vth0=0.46")

        # A linked .include keeps the wrapper's include directory. Linking
        # the .lib too switches that directory to the SG13G2 corner's tree.
        for name, active, inactive, status in (
                ("sg13g2_moslv_mod.lib", cmos, g2, 0), ("cornerMOSlv.lib", g2, cmos, 1)):
            with self.subTest(link=name):
                (cmos / name).unlink()
                (cmos / name).symlink_to(os.path.relpath(g2 / name, cmos))
                result, report, err = self.diff(baseline, candidate, "--pdk", pdk)
                self.assertEqual((result, err), (status, ""))
                rows = self.rows(report)
                changed = {s for s, value in rows.items() if value.startswith("changed")}
                self.assertEqual(changed, {"sg13_lv_nmos vg_lin", "sg13_lv_nmos vg_sat"} if status else set())
                self.assertEqual(len(rows), 8)
                candidate_report = report.split("\ncandidate  ")[1]
                self.assertIn(str((active / card).relative_to(tree)) + " sha256 " + pdkdiff.file_sha256(active / card),
                              candidate_report)
                self.assertNotIn(pdkdiff.file_sha256(inactive / card), candidate_report)

    def test_ihp_hashes_the_card_from_a_nested_library_section(self):
        pdk = "ihp-sg13g2"
        baseline = self.ihp(pdk, "original")
        corner = ihp_model(pdk, baseline, "cornerMOSlv.lib")
        nested = "nested/lv models.lib"
        self.edit(corner, ".LIB mos_tt\n.include sg13g2_moslv_mod.lib",
                  '.LIB mos_tt\n.LIB "%s"\n* selected LV models\n+ NOMINAL $ typical\n' % nested)
        write(ihp_model(pdk, baseline, nested),
              ".lib inactive\n.lib missing.lib unused\n.endl\n"
              ".lib nominal\n.include sg13g2_moslv_mod.lib\n.endl nominal\n")
        # ngspice searches the top-level library's directory before the nested one.
        unused_wrapper = write(ihp_model(pdk, baseline, "nested/sg13g2_moslv_mod.lib"), "* shadowed wrapper\n")
        candidate = self.copy(baseline, "copy")
        card = "sg13g2_moslv_parm.lib"
        self.edit(ihp_model(pdk, candidate, card), "vth0=0.45", "vth0=0.46")

        status, report, err = self.diff(baseline, candidate, "--pdk", pdk)
        self.assertEqual((status, err), (1, ""))
        rows = self.rows(report)
        self.assertEqual({name: value for name, value in rows.items() if value.startswith("changed")},
                         {"sg13_lv_nmos %s" % sweep: "changed: 601 of 601 points" for sweep in pdkdiff.SWEEPS})
        self.assertIn("8 comparisons: 6 identical, 2 changed", report)
        baseline_report, candidate_report = report.split("\ncandidate  ")
        for root, section in ((baseline, baseline_report), (candidate, candidate_report)):
            for model in (nested, card):
                self.assertIn("%s sha256 %s" % (model, pdkdiff.file_sha256(ihp_model(pdk, root, model))), section)
            self.assertNotIn(pdkdiff.file_sha256(unused_wrapper), section)

    def test_a_recompiled_osdi_alone_is_shown_and_changes_no_exit_status(self):
        original = self.ihp("ihp-sg13g2", "original")
        recompiled = self.copy(original, "recompiled")
        with open(ihp_osdi("ihp-sg13g2", recompiled), "a") as f:
            f.write("recompiled\n")
        status, report, err = self.diff(original, recompiled, "--pdk", "ihp-sg13g2")
        self.assertEqual((status, err), (0, ""))
        self.assertIn(NOTE, report)
        self.assertIn("8 comparisons: 8 identical, 0 changed", report)

    def test_osdi_additions_and_removals_are_both_reported(self):
        pdk = "ihp-sg13g2"
        original = self.ihp(pdk, "original")
        extra = self.copy(original, "extra")
        write(ihp_osdi(pdk, extra, "cap_cmomi.osdi"), "stand-in\n")
        for baseline, candidate in ((original, extra), (extra, original)):
            with self.subTest(candidate=candidate):
                status, report, err = self.diff(baseline, candidate, "--pdk", pdk)
                self.assertEqual((status, err), (0, ""))
                self.assertIn(NOTE.replace("psp103.osdi", "cap_cmomi.osdi"), report)

    def test_ihp_compares_a_baseline_with_a_stamp_from_before_target_was_recorded(self):
        for pdk in IHP_PKGS:
            with self.subTest(pdk=pdk):
                baseline = self.ihp(pdk, "baseline")
                write(os.path.join(baseline, pdk, ".bootstrap-stamp"),
                      "%s %s openvaf-r v24.0.2mob %s\n" % (pdk, IHP_COMMIT, HEX))
                status, report, err = self.diff(baseline, self.ihp(pdk, "candidate"), "--pdk", pdk)
                self.assertEqual((status, err), (0, ""))
                self.assertIn("IHP-Open-PDK %s, OpenVAF-reloaded v24.0.2mob (target not recorded)" % IHP_COMMIT, report)
                self.assertIn("8 comparisons: 8 identical, 0 changed", report)

    def test_original_sg13cmos5l_stamp_records_both_repositories(self):
        pdk = "ihp-sg13cmos5l"
        prefix = self.ihp(pdk, "original")
        cmos = "607e18d4bd9214a52575c194b4181ef449f9252f"
        base = "34fd0c727ad066a7785e19e2f578fc2b324c8592"
        write(os.path.join(prefix, pdk, ".bootstrap-stamp"),
              "%s %s %s openvaf-r v24.0.2mob %s\n" % (pdk, cmos, base, HEX))
        status, report, err = self.diff(prefix, prefix, "--pdk", pdk)
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(report.count("ihp-sg13cmos5l %s, IHP-Open-PDK %s, "
                                      "OpenVAF-reloaded v24.0.2mob (target not recorded)" % (cmos, base)), 2)
        self.assertIn("8 comparisons: 8 identical, 0 changed", report)

    def test_ihp_without_an_osdi_the_spiceinit_loads_a_model_file_or_a_loadable_card_fails(self):
        for pdk in IHP_PKGS:
            with self.subTest(pdk=pdk):
                original = self.ihp(pdk, "original install " + pdk)
                noosdi = self.copy(original, "noosdi_" + pdk)
                write(os.path.join(noosdi, pdk, "ngspice", "spiceinit"),
                      "osdi '%s'\n" % ihp_osdi(pdk, original))
                os.remove(ihp_osdi(pdk, noosdi))
                with mock.patch.object(pdkdiff, "sweep", wraps=pdkdiff.sweep) as sweep:
                    status, report, err = self.diff(original, noosdi, "--pdk", pdk)
                self.assertEqual((status, report), (2, ""))
                self.assertIn("candidate:", err)
                self.assertIn("loads OSDI psp103.osdi", err)
                sweep.assert_not_called()
                nomodel = self.copy(original, "nomodel_" + pdk)
                victim = ihp_model(pdk, nomodel, "cornerMOSlv.lib")
                os.remove(victim)
                status, report, err = self.diff(original, nomodel, "--pdk", pdk)
                self.assertEqual((status, report), (2, ""))
                self.assertIn(os.path.realpath(victim), err)
                broken = self.copy(original, "broken_" + pdk)
                self.edit(ihp_model(pdk, broken, "sg13g2_moshv_parm.lib"), "sg13_hv_pmos_hv pmos", "sg13_hv_pmos_x pmos")
                status, report, err = self.diff(broken, original, "--pdk", pdk)
                self.assertEqual((status, report), (2, ""))
                self.assertIn("baseline sg13_hv_pmos", err)
                self.assertIn("ngspice failed", err)


if __name__ == "__main__":
    unittest.main()
