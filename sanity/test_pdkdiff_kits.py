"""sanity/pdkdiff.py on the ASAP7, ASAP5, GT2N and TR-1um kits.

    [NGSPICE=/path/to/ngspice] [PDKDIFF_PREFIX=/path/to/prefix] \\
        python3 -m unittest sanity.test_pdkdiff_kits

The library cases read stand-in prefixes and need no simulator. The TR-1um
install cases run stand-in BSIM4 subcircuits through ngspice. The ASAP and
GT2N cards need their compiled OSDI models, so their simulations run on
copies of a real bootstrap prefix: PDKDIFF_PREFIX names one, and each kit it
holds (and tr1um) is compared with itself, with a copy, with an edited copy
and with a copy whose compiled library differs. Without PDKDIFF_PREFIX those
cases are skipped. NGSPICE defaults to PDKDIFF_PREFIX's ngspice, else PATH.
"""

import contextlib
import io
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sanity import pdkdiff
from sanity.test_pdkdiff import write

REAL = os.environ.get("PDKDIFF_PREFIX")
_OWN = os.path.join(REAL, "tools", "ngspice", "bin", "ngspice") if REAL else ""
NGSPICE = os.environ.get("NGSPICE") or (_OWN if os.path.isfile(_OWN) else shutil.which("ngspice"))

KITS = ("asap7", "asap5", "gt2n", "tr1um")
OSDI = {"asap7": "bsimcmg107", "asap5": "bsimcmg107", "gt2n": "bsimcmg111"}
COMMIT, DIGEST = "1" * 40, "2" * 64
GT2N_CARDS = tuple("gt2_%s_%s_tt.pm" % (w, v) for w in ("w13", "w31")
                   for v in ("elvt", "hvt", "lvt", "svt", "ulvt"))
TR_CARDS = tuple("models_IP62_%s.lib" % n for n in ("mos_v2", "diode_v2", "cap_v5p1", "res_v5"))


def models_dir(root, pdk):
    if pdk == "tr1um":
        return os.path.join(root, "tr1um", "TR-1um", "libs.tech", "spice", "models")
    return os.path.join(root, pdk, "ngspice", "models")


def osdi_file(root, pdk):
    return os.path.join(root, "tools", OSDI[pdk], OSDI[pdk] + ".osdi")


def stamp_file(root, pdk):
    return os.path.join(root, pdk, ".bootstrap-stamp")


def selected(pdk, corners=("tt",)):
    """The model files a comparison of `corners` reads, selectors first."""
    if pdk == "asap7":
        return ["7nm_%s.pm" % c.upper() for c in corners]
    if pdk == "asap5":
        return ["asap5.lib"] + ["asap5_%s.pm" % c.upper() for c in corners]
    if pdk == "gt2n":
        return ["gt2n.lib"] + list(GT2N_CARDS)
    return ["ip62_models"] + list(TR_CARDS)


def stand_in(root, pdk):
    """A prefix with the kit's files, the selectors naming this prefix's cards
    by absolute path as bootstrap.sh writes them."""
    models = models_dir(root, pdk)
    write(stamp_file(root, pdk), "%s %s %s" % (pdk, COMMIT, DIGEST))
    for name in selected(pdk, ("tt", "ss", "ff")):
        write(os.path.join(models, name), "* stand-in %s of %s\n" % (name, root + os.sep))
    if pdk == "asap5":
        write(os.path.join(models, "asap5.lib"),
              "".join('.lib %s\n.include "%s/asap5_%s.pm"\n.endl %s\n' % (c, models, c.upper(), c)
                      for c in ("tt", "ss", "ff")))
    elif pdk == "gt2n":
        write(os.path.join(models, "gt2n.lib"),
              ".lib tt\n%s.endl tt\n" % "".join('.include "%s/%s"\n' % (models, n) for n in GT2N_CARDS))
    elif pdk == "tr1um":
        write(os.path.join(models, "ip62_models"), "".join(".include %s\n" % n for n in TR_CARDS))
    if pdk in OSDI:
        write(osdi_file(root, pdk), "stand-in\n")
    return root


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        self.tmp = tmp

    def diff(self, pdk, baseline, candidate, *args, ngspice=NGSPICE):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = pdkdiff.main(["--pdk", pdk, "--baseline", baseline, "--candidate", candidate,
                                   "--ngspice", ngspice or "/nonexistent/ngspice"] + list(args))
        return status, out.getvalue(), err.getvalue()

    def refused(self, pdk, baseline, candidate, token, *args):
        status, report, err = self.diff(pdk, baseline, candidate, *args)
        self.assertEqual((status, report), (2, ""), err)
        self.assertTrue(err.splitlines()[-1].startswith("pdkdiff: "), err)
        self.assertIn(token, err)


class LibraryTest(Base):
    def library(self, pdk, root, corners=("tt",)):
        return pdkdiff.KITS[pdk]()["library"](root, "candidate", corners)

    def test_devices_conditions_and_corners(self):
        want = {"asap7": (8, 25, 0.7, 0.005, "i(vs)", ("ss", "ff")),
                "asap5": (8, 25, 0.7, 0.005, "i(vd)", ("ss", "ff")),
                "gt2n": (20, 25, 0.7, 0.005, "i(vd)", ()),
                "tr1um": (2, 25, 5.0, 0.01, "i(vd)", ())}
        for pdk, (count, temp, vdd, vstep, imeas, corners) in want.items():
            kit = pdkdiff.KITS[pdk]()
            with self.subTest(kit=pdk):
                self.assertEqual((len(kit["devices"]), kit["corners"]), (count, corners))
                for d in kit["devices"]:
                    self.assertEqual((d.temp, d.vdd, d.vlin, d.vstep, d.imeas, d.vgstart),
                                     (temp, vdd, 0.05, vstep, imeas, 0.0))
                    self.assertEqual(d.pol, -1 if re.search("(?i)^pmos|_pmos$", d.name) else 1)
        first = {p: pdkdiff.KITS[p]()["devices"][0].instance for p in KITS}
        self.assertEqual(first, {"asap7": "N1 d g s 0 nmos_sram l=20n nfin=1", "asap5": "N1 d g s 0 nmos_sram nfin=2",
                                 "gt2n": "N1 d g s 0 0 gt2_w13_elvt_nmos", "tr1um": "X1 d g s 0 NMOS w=30u l=1u"})

    def test_a_copy_reads_and_hashes_its_own_files(self):
        for pdk in KITS:
            original = stand_in(os.path.join(self.tmp, pdk + " original"), pdk)
            copy = shutil.copytree(original, os.path.join(self.tmp, pdk + " copy"))
            with self.subTest(kit=pdk):
                lib = self.library(pdk, copy)
                self.assertEqual(dict(lib["files"]), {n: pdkdiff.file_sha256(os.path.join(models_dir(copy, pdk), n))
                                                      for n in selected(pdk)})
                header = lib["header"](pdkdiff.KITS[pdk]()["devices"][0], "tt")
                self.assertNotIn(original, header + lib.get("pre", ""))
                if pdk in OSDI:
                    self.assertIn(copy, header)
                    self.assertEqual(lib["pre"], "pre_osdi '%s'\n" % osdi_file(copy, pdk))
                    self.assertEqual(lib["osdi"], [(OSDI[pdk] + ".osdi", pdkdiff.file_sha256(osdi_file(copy, pdk)))])

    def test_selector_keeps_continuations_after_a_quoted_include(self):
        root = stand_in(os.path.join(self.tmp, "a copy"), "asap5")
        models = models_dir(root, "asap5")
        write(os.path.join(models, "asap5.lib"),
              '.lib tt\n.inc "asap5_TT.pm"\n+ vth0=0.70\n+ tox=2e-8\n.endl tt\n')
        header = self.library("asap5", root)["header"](None, "tt")
        self.assertEqual(header, '.include "%s"\n+ vth0=0.70\n+ tox=2e-8' % os.path.join(models, "asap5_TT.pm"))

    def test_missing_files_and_bad_stamps_are_refused_on_either_side(self):
        for pdk in KITS:
            good = stand_in(os.path.join(self.tmp, pdk), pdk)
            victims = [os.path.join(models_dir(good, pdk), n) for n in selected(pdk)]
            victims += [stamp_file(good, pdk)] + ([osdi_file(good, pdk)] if pdk in OSDI else [])
            stamps = ["incomplete", "%s %s" % (pdk, COMMIT), "%s main %s" % (pdk, DIGEST),
                      "other %s %s" % (COMMIT, DIGEST), "%s %s short" % (pdk, COMMIT)]
            cases = [(v, None) for v in victims] + [(stamp_file(good, pdk), s) for s in stamps]
            for i, (victim, content) in enumerate(cases):
                with self.subTest(kit=pdk, victim=os.path.basename(victim), content=content):
                    bad = shutil.copytree(good, os.path.join(self.tmp, "%s-%d" % (pdk, i)))
                    path = os.path.join(bad, os.path.relpath(victim, good))
                    if content is None:
                        os.remove(path)
                    else:
                        write(path, content)
                    self.refused(pdk, good, bad, os.path.basename(path))
                    self.refused(pdk, bad, good, os.path.basename(path))

    def test_asap_corner_cards_are_needed_only_with_corners(self):
        for pdk in ("asap7", "asap5"):
            with self.subTest(kit=pdk):
                root = stand_in(os.path.join(self.tmp, pdk), pdk)
                files = [n for n, _ in self.library(pdk, root, ("tt", "ss", "ff"))["files"]]
                self.assertEqual(sorted(files), sorted(selected(pdk, ("tt", "ss", "ff"))))
                card = selected(pdk, ("ff",))[-1]
                os.remove(os.path.join(models_dir(root, pdk), card))
                self.library(pdk, root)
                self.refused(pdk, root, root, card, "--corners")

    def test_kits_without_corners_refuse_the_option(self):
        for pdk in ("gt2n", "tr1um"):
            with self.subTest(kit=pdk):
                root = stand_in(os.path.join(self.tmp, pdk), pdk)
                self.refused(pdk, root, root, "no slow and fast corners", "--corners")

    def test_a_directive_that_would_leave_the_install_is_refused(self):
        outside = write(os.path.join(self.tmp, "outside.pm"), "* elsewhere\n")
        for pdk, name, text in (
                ("asap5", "asap5.lib", '.lib tt\n.include "%s"\n.endl\n' % outside),
                ("asap5", "asap5.lib", ".lib tt\n.lib other.lib tt\n.endl\n"),
                ("asap5", "asap5.lib", ".lib ss\n.endl\n"),
                ("asap5", "asap5_TT.pm", '.include "%s"\n' % outside),
                ("asap7", "7nm_TT.pm", ".include %s\n" % outside),
                ("tr1um", "ip62_models", ".include %s\n" % outside),
                ("tr1um", "models_IP62_mos_v2.lib", ".include ../../../../../../outside.pm\n")):
            with self.subTest(kit=pdk, file=name, text=text):
                root = stand_in(os.path.join(self.tmp, "p"), pdk)
                write(os.path.join(models_dir(root, pdk), name), text)
                self.refused(pdk, root, root, name)
                shutil.rmtree(root)

    def test_unsupported_include_variants_are_refused_before_simulation(self):
        for pdk, name, directive in (
                ("tr1um", "ip62_models", ".incpslt"),
                ("tr1um", TR_CARDS[0], ".incl"),
                ("asap5", "asap5.lib", ".IncPsLt"),
                ("asap7", "7nm_TT.pm", ".incpslt")):
            with self.subTest(pdk=pdk, name=name, directive=directive):
                good = stand_in(os.path.join(self.tmp, name), pdk)
                bad = shutil.copytree(good, good + "-copy")
                models = models_dir(bad, pdk)
                card = write(os.path.join(models, "extra.lib"), "* extra model\n")
                body = '%s "%s"\n' % (directive, card)
                if name == "asap5.lib":
                    body = ".lib tt\n" + body + ".endl\n"
                write(os.path.join(models, name), body)
                with mock.patch.object(pdkdiff, "simulator", side_effect=AssertionError("launched simulator")):
                    self.refused(pdk, good, bad, directive.lower())

    def test_links_into_the_other_prefix_are_refused(self):
        for pdk in KITS:
            original = stand_in(os.path.join(self.tmp, pdk), pdk)
            victims = [os.path.join(models_dir(original, pdk), n) for n in selected(pdk)]
            victims += [stamp_file(original, pdk)] + ([osdi_file(original, pdk)] if pdk in OSDI else [])
            if pdk == "tr1um":
                victims.append(models_dir(original, pdk))
            for i, victim in enumerate(victims):
                with self.subTest(kit=pdk, victim=os.path.basename(victim)):
                    copy = shutil.copytree(original, os.path.join(self.tmp, "%s-link-%d" % (pdk, i)))
                    path = os.path.join(copy, os.path.relpath(victim, original))
                    (shutil.rmtree if os.path.isdir(path) else os.remove)(path)
                    os.symlink(victim, path)
                    self.refused(pdk, original, copy, "not under this install's prefix")
                    self.refused(pdk, copy, original, "not under this install's prefix")

    def test_a_prefix_reached_through_a_link_is_accepted(self):
        for pdk in KITS:
            with self.subTest(kit=pdk):
                root = stand_in(os.path.join(self.tmp, pdk), pdk)
                os.symlink(root, root + "-link")
                self.library(pdk, root + "-link")

    def test_tr1um_includes_are_listed_in_ngspice_search_order(self):
        root = stand_in(os.path.join(self.tmp, "p"), "tr1um")
        models = models_dir(root, "tr1um")
        write(os.path.join(models, "ip62_models"), ".include outer/choose.lib\n")
        write(os.path.join(models, "outer", "choose.lib"), ".include inner/select.lib\n")
        write(os.path.join(models, "outer", "inner", "select.lib"), ".include card.lib\n.include only.lib\n")
        with open(os.path.join(models, "outer", "card.lib"), "wb") as f:
            f.write(b"* opened first: \xff\r\n")
        write(os.path.join(models, "outer", "inner", "card.lib"), "* beside the selector\n")
        write(os.path.join(models, "outer", "inner", "only.lib"), "* only beside the selector\n")
        lib = self.library("tr1um", root)
        self.assertEqual([n.replace(os.sep, "/") for n, _ in lib["files"]],
                         ["ip62_models", "outer/choose.lib", "outer/inner/select.lib", "outer/card.lib",
                          "outer/inner/only.lib"])
        self.assertIn(b"* opened first: \xff\r\n", lib["staged"].values())
        self.assertNotIn(b"* beside the selector\n", lib["staged"].values())

    def test_the_sweep_counts_and_each_sides_own_paths_in_the_decks(self):
        roots = [stand_in(os.path.join(self.tmp, side), pdk) for side in ("a", "b") for pdk in KITS][::4]
        decks = []

        def fake(ng, deck, cwd=None, spiceinit=None):
            with open(deck) as f:
                text = f.read()
            decks.append((os.path.basename(deck), text))
            step = float(re.search(r"^dc vg \S+ (\S+) (\S+)$", text, re.M)[2])
            end = float(re.search(r"^dc vg \S+ (\S+) (\S+)$", text, re.M)[1])
            for out, _ in re.findall(r"^wrdata (\S+) (\S+)$", text, re.M):
                write(os.path.join(cwd, out), "".join("%.17e 1e-9\n" % (k * step) for k in range(round(end / step) + 1)))

        sim = dict(path="/ng", version="ngspice-47", sha256="4" * 64)
        cases = [("asap7", (), 16, 141), ("asap7", ("--corners",), 48, 141), ("asap5", (), 16, 141),
                 ("asap5", ("--corners",), 48, 141), ("gt2n", (), 40, 141), ("tr1um", (), 4, 501)]
        with mock.patch.object(pdkdiff, "ngspice", side_effect=fake), \
                mock.patch.object(pdkdiff, "simulator", return_value=sim):
            for pdk, args, count, points in cases:
                with self.subTest(kit=pdk, args=args):
                    del decks[:]
                    status, report, err = self.diff(pdk, roots[0], roots[1], *args)
                    self.assertEqual((status, err), (0, ""))
                    self.assertEqual(report.count(" identical (%d points)" % points), count)
                    self.assertIn("%d comparisons: %d identical, 0 changed" % (count, count), report)
                    if args:
                        self.assertRegex(report, r"(?m)^\S+ ss +vg_lin")
                        self.assertRegex(report, r"(?m)^\S+ ff +vg_sat")
                    for name, text in decks:
                        side = name.split("_", 1)[0]
                        if pdk == "tr1um":
                            self.assertIn(".include tr1um-%s-" % side, text)
                        else:
                            own, other = roots if side == "baseline" else roots[::-1]
                            self.assertIn(own + os.sep, text)
                            self.assertNotIn(other + os.sep, text)


@unittest.skipUnless(NGSPICE, "ngspice not found: set NGSPICE or put it on PATH")
class TR1umInstallTest(Base):
    """Stand-in BSIM4 subcircuits run through decks/mos_iv.sp."""

    def install(self, name):
        root = stand_in(os.path.join(self.tmp, name), "tr1um")
        write(os.path.join(models_dir(root, "tr1um"), "models_IP62_mos_v2.lib"), "".join(
            ".subckt %s d g s b w=1u l=1u\nM1 d g s b %s_card w=w l=l\n"
            ".model %s_card %s level=14 version=4.7 vth0=%g tox=2e-8\n.ends\n" % (d, d, d, kind, vt)
            for d, kind, vt in (("NMOS", "nmos", 0.7), ("PMOS", "pmos", -0.8))))
        return root

    def test_identical_then_edited(self):
        original = self.install("original")
        copy = shutil.copytree(original, os.path.join(self.tmp, "copy"))
        for candidate in (original, copy):
            status, report, err = self.diff("tr1um", original, candidate)
            self.assertEqual((status, err), (0, ""))
            self.assertEqual(report.count(" identical (501 points)"), 4)
        card = os.path.join(models_dir(copy, "tr1um"), "models_IP62_mos_v2.lib")
        with open(card) as f:
            text = f.read()
        write(card, text.replace("vth0=0.7 ", "vth0=0.71 "))
        status, report, err = self.diff("tr1um", original, copy)
        self.assertEqual((status, err), (1, ""))
        self.assertIn("models_IP62_mos_v2.lib sha256 %s" % pdkdiff.file_sha256(card),
                      report.split("\ncandidate  ")[1])
        self.assertIn("4 comparisons: 2 identical, 2 changed", report)

    def test_candidate_include_needs_a_filename_on_its_own_line(self):
        original = self.install("original")
        copy = shutil.copytree(original, os.path.join(self.tmp, "copy"))
        entry = Path(models_dir(copy, "tr1um")) / "ip62_models"
        entry.write_text(entry.read_text().replace(".include ", ".include\n+ ", 1))
        self.refused("tr1um", original, copy, "candidate: missing or invalid filename for .include in %s" % entry)

    def test_bom_prefixed_include_is_staged_and_hashed(self):
        original = self.install("original")
        entry = Path(models_dir(original, "tr1um")) / "ip62_models"
        entry.write_text(".include %s\n" % TR_CARDS[0], encoding="utf-8-sig")
        copy = shutil.copytree(original, os.path.join(self.tmp, "copy"))

        status, report, err = self.diff("tr1um", original, copy)
        self.assertEqual((status, err), (0, ""), report + err)
        self.assertIn("4 comparisons: 4 identical, 0 changed", report)
        self.assertEqual(report.count("sha256 " + pdkdiff.file_sha256(entry)), 2)

        # An absolute include can simulate successfully even if the manifest misses it.
        models = Path(models_dir(copy, "tr1um"))
        card = models / TR_CARDS[0]
        entry = models / "ip62_models"
        entry.write_text('.include "%s"\n' % card, encoding="utf-8-sig")
        card.write_text(card.read_text().replace("vth0=0.7 ", "vth0=0.71 "))
        status, report, err = self.diff("tr1um", original, copy)
        self.assertEqual((status, err), (1, ""), report + err)
        self.assertIn("4 comparisons: 2 identical, 2 changed", report)
        candidate = report.split("\ncandidate  ")[1]
        for path in (entry, card):
            self.assertIn("%-14s sha256 %s" % (path.name, pdkdiff.file_sha256(path)), candidate)

    def test_continuation_after_include_matches_native_ngspice(self):
        original = self.install("original")
        models = models_dir(original, "tr1um")
        card = os.path.join(models, TR_CARDS[0])
        with open(card) as f:
            text = f.read()
        # The + line extends the last statement of the included file.
        write(os.path.join(models, "nmos_base.lib"), ".model NMOS_card nmos level=14 version=4.7 tox=2e-8\n")
        text = text.replace(".model NMOS_card nmos level=14 version=4.7 vth0=0.7 tox=2e-8",
                            ".include nmos_base.lib\n+ vth0=0.70")
        write(card, text)
        copy = shutil.copytree(original, os.path.join(self.tmp, "copy"))
        write(os.path.join(models_dir(copy, "tr1um"), TR_CARDS[0]), text.replace("0.70", "0.71"))

        def native(entry, models, prefix, side):
            return ".include " + pdkdiff.include_path(entry), [], {}

        with mock.patch.object(pdkdiff, "included_models", native), \
                mock.patch.object(pdkdiff, "compare", wraps=pdkdiff.compare) as reference:
            status, report, err = self.diff("tr1um", original, copy)
        self.assertEqual((status, err), (1, ""), report + err)
        with mock.patch.object(pdkdiff, "compare", wraps=pdkdiff.compare) as staged:
            status, report, err = self.diff("tr1um", original, copy)
        self.assertEqual((status, err), (1, ""), report + err)
        self.assertIn("4 comparisons: 2 identical, 2 changed", report)
        for sweep in ("vg_lin", "vg_sat"):
            self.assertRegex(report, r"(?m)^NMOS +%s +changed: 501 of 501 points" % sweep)
        self.assertEqual(staged.call_args_list, reference.call_args_list)

    def test_a_card_name_in_two_directories_is_listed_as_simulated(self):
        original = self.install("original")
        models = models_dir(original, "tr1um")
        card = os.path.join(models, "models_IP62_mos_v2.lib")
        with open(card) as f:
            text = f.read()
        write(os.path.join(models, "nested", "selector.lib"), ".include models_IP62_mos_v2.lib\n")
        write(os.path.join(models, "nested", "models_IP62_mos_v2.lib"), text)
        write(os.path.join(models, "ip62_models"), ".include nested/selector.lib\n")
        for name, edited, status, summary in (
                ("models_IP62_mos_v2.lib", True, 1, "2 identical, 2 changed"),
                (os.path.join("nested", "models_IP62_mos_v2.lib"), False, 0, "4 identical, 0 changed")):
            with self.subTest(edited=name):
                copy = shutil.copytree(original, os.path.join(self.tmp, "copy-%d" % status))
                path = write(os.path.join(models_dir(copy, "tr1um"), name), text.replace("vth0=0.7 ", "vth0=0.71 "))
                got, report, err = self.diff("tr1um", original, copy)
                self.assertEqual((got, err), (status, ""))
                self.assertIn(summary, report)
                self.assertEqual("sha256 %s" % pdkdiff.file_sha256(path) in report, edited)

    def test_nested_includes_select_the_same_card_across_a_copy_with_spaces(self):
        original = self.install("original")
        models = models_dir(original, "tr1um")
        with open(os.path.join(models, "models_IP62_mos_v2.lib")) as f:
            text = f.read()
        write(os.path.join(models, "ip62_models"), ".include outer/choose.lib\n")
        write(os.path.join(models, "outer", "choose.lib"), ".include inner/select.lib\n")
        write(os.path.join(models, "outer", "inner", "select.lib"), ".include card.lib\n")
        selected = os.path.join("outer", "card.lib")
        shadowed = os.path.join("outer", "inner", "card.lib")
        original_card = write(os.path.join(models, selected), text)
        write(os.path.join(models, shadowed), text.replace("vth0=0.7 ", "vth0=0.71 "))
        copy = shutil.copytree(original, os.path.join(self.tmp, "the copy"))
        status, report, err = self.diff("tr1um", original, copy)
        self.assertEqual((status, err), (0, ""), report + err)
        self.assertIn("4 comparisons: 4 identical, 0 changed", report)
        selected_hash = "%-14s sha256 %s" % (selected, pdkdiff.file_sha256(original_card))
        self.assertEqual(report.count(selected_hash), 2)
        self.assertNotIn(shadowed, report)

        card = write(os.path.join(models_dir(copy, "tr1um"), selected),
                     text.replace("vth0=0.7 ", "vth0=0.72 "))
        status, report, err = self.diff("tr1um", original, copy)
        self.assertEqual((status, err), (1, ""))
        self.assertIn("4 comparisons: 2 identical, 2 changed", report)
        for sweep in ("vg_lin", "vg_sat"):
            self.assertRegex(report, r"(?m)^NMOS +%s +changed:" % sweep)
        baseline, candidate = report.split("\ncandidate  ")
        self.assertIn(selected_hash, baseline)
        self.assertIn("%-14s sha256 %s" % (selected, pdkdiff.file_sha256(card)), candidate)
        self.assertNotIn(shadowed, report)

    def test_placeholder_text_in_a_model_is_left_alone(self):
        root = self.install("original")
        card = os.path.join(models_dir(root, "tr1um"), "models_IP62_mos_v2.lib")
        with open(card) as f:
            text = f.read()
        write(card, "* Model revision: @REVISION@ @TEMP@\n" + text)
        status, report, err = self.diff("tr1um", root, root)
        self.assertEqual((status, err), (0, ""))
        self.assertIn("4 comparisons: 4 identical, 0 changed", report)


@unittest.skipUnless(REAL, "set PDKDIFF_PREFIX to a bootstrap prefix holding asap7, asap5, gt2n or tr1um")
class RealInstallTest(Base):
    # A current-affecting parameter: the card it is in, and its name.
    EDITS = {"asap7": ("7nm_TT.pm", "phig"), "asap5": ("asap5_TT.pm", "phig"),
             "gt2n": ("gt2_w31_lvt_tt.pm", "phig"), "tr1um": ("models_IP62_mos_v2.lib", "vth0")}
    COUNTS = {"asap7": (16, 141), "asap5": (16, 141), "gt2n": (40, 141), "tr1um": (4, 501)}

    def installed(self):
        found = [p for p in KITS if os.path.isfile(stamp_file(REAL, p))]
        self.assertTrue(found, "PDKDIFF_PREFIX holds none of %s" % ", ".join(KITS))
        return found

    def copy(self, pdk, name):
        """The kit and its compiled library under another prefix."""
        root = os.path.join(self.tmp, name)
        shutil.copytree(os.path.join(REAL, pdk), os.path.join(root, pdk), symlinks=True,
                        ignore=shutil.ignore_patterns(".git"))
        if pdk in OSDI:
            os.makedirs(os.path.dirname(osdi_file(root, pdk)))
            shutil.copy(osdi_file(REAL, pdk), osdi_file(root, pdk))
        return root

    def identical(self, pdk, candidate, *args):
        count, points = self.COUNTS[pdk]
        count *= 3 if args else 1
        status, report, err = self.diff(pdk, REAL, candidate, *args)
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(report.count(" identical (%d points)" % points), count)
        self.assertIn("%d comparisons: %d identical, 0 changed" % (count, count), report)
        return report

    def test_self_and_unchanged_copy(self):
        for pdk in self.installed():
            copy = self.copy(pdk, "copy-" + pdk)
            for args in ((), ("--corners",)) if pdk in ("asap7", "asap5") else ((),):
                for candidate in (REAL, copy):
                    with self.subTest(kit=pdk, args=args, candidate=candidate):
                        self.identical(pdk, candidate, *args)

    def test_an_edited_copy_is_reported_as_its_samples_say(self):
        for pdk in self.installed():
            with self.subTest(kit=pdk):
                copy = self.copy(pdk, "edited-" + pdk)
                name, parameter = self.EDITS[pdk]
                card = os.path.join(models_dir(copy, pdk), name)
                with open(card) as f:
                    text = f.read()
                text, n = re.subn(r"(?i)\b(%s\s*=\s*'?)([-+]?[\d.]+(?:e[-+]?\d+)?)" % parameter,
                                  lambda m: m[1] + repr(float(m[2]) * 1.001), text, count=1)
                self.assertEqual(n, 1)
                write(card, text)
                traces = {}

                def keep(path, read=pdkdiff.read_trace):
                    traces[os.path.basename(path)] = read(path)
                    return traces[os.path.basename(path)]

                with mock.patch.object(pdkdiff, "read_trace", side_effect=keep):
                    status, report, err = self.diff(pdk, REAL, copy)
                self.assertEqual((status, err), (1, ""))
                self.assertIn("%-14s sha256 %s" % (name, pdkdiff.file_sha256(card)), report.split("\ncandidate  ")[1])
                rows = re.findall(r"^(\S+) +(vg_lin|vg_sat) +(identical \(\d+ points\)|changed: (\d+) of (\d+) points)(?:\n +"
                                  r"largest \|shift\| at Vgs = (\S+) V: .*candidate - baseline (\S+) A)?$", report, re.M)
                self.assertEqual(len(rows), self.COUNTS[pdk][0])
                corner = "typical" if pdk == "tr1um" else "tt"
                changed = 0
                for dev, sweep, _, moved, points, bias, shift in rows:
                    base, cand = (traces["%s_%s_%s.%s" % (side, dev, corner, sweep)]
                                  for side in ("baseline", "candidate"))
                    deltas = [c - b for b, c in zip(base[1], cand[1])]
                    self.assertEqual(sum(d != 0 for d in deltas), int(moved or 0))
                    if moved:
                        changed += 1
                        k = max(range(len(deltas)), key=lambda i: abs(deltas[i]))
                        self.assertEqual((int(points), float(bias), float(shift)), (len(deltas), base[0][k], deltas[k]))
                self.assertTrue(changed)

    def test_each_side_loads_its_own_compiled_library(self):
        for pdk in self.installed():
            if pdk not in OSDI:
                continue
            with self.subTest(kit=pdk):
                copy = self.copy(pdk, "binary-" + pdk)
                with open(osdi_file(copy, pdk), "ab") as f:
                    f.write(b"\0")  # trailing bytes: still loadable, another hash
                report = self.identical(pdk, copy)
                for root in (REAL, copy):
                    self.assertIn("sha256 %s" % pdkdiff.file_sha256(osdi_file(root, pdk)), report)
                self.assertIn("libraries that differ between the installs: %s.osdi" % OSDI[pdk], report)
                # A candidate library the simulator cannot load fails: it is not replaced by the baseline's.
                write(osdi_file(copy, pdk), "not a library\n")
                self.refused(pdk, REAL, copy, "candidate ")
                os.remove(osdi_file(copy, pdk))
                self.refused(pdk, REAL, copy, osdi_file(copy, pdk))


if __name__ == "__main__":
    unittest.main()
