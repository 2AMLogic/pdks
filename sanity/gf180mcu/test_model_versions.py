"""Regression cases against a bootstrapped GF180MCU install (set PREFIX)."""

from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from sanity.run import load


def header(models):
    return f'.include "{models}/design.spice"\n.lib "{models}/sm141064.spice" typical'


@unittest.skipUnless(os.environ.get("PREFIX"), "set PREFIX to a GF180MCU install")
class ModelVersionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prefix = Path(os.environ["PREFIX"]).resolve()
        cls.checks = load("gf180mcu")
        cls.models = prefix / "gf180mcu/gf180mcu_fd_pr/models/ngspice"
        cls.ng = prefix / "tools/ngspice/bin/ngspice"

    def test_forced_version_sweep_in_directory_with_spaces(self):
        rep, data = self.checks.Report(), {}
        cards = self.checks.mos_cards((self.models / "sm141064.spice").read_text())
        with tempfile.TemporaryDirectory(prefix="gf180 sweep ") as work, redirect_stdout(io.StringIO()) as log:
            self.checks.bsim46_shift(rep, data, self.ng, work, self.models, header(self.models), cards)
        self.assertEqual(rep.failed, 0, log.getvalue())
        self.assertGreater(data["nfet_06v0 version 4.5 vs 4.6"]["id_max_rel"], 0)

    def test_forced_version_sweep_preserves_an_indented_card(self):
        rep, data = self.checks.Report(), {}
        with tempfile.TemporaryDirectory() as work:
            models = Path(work) / "models"
            shutil.copytree(self.models, models)
            library = models / "sm141064.spice"
            text = library.read_text()
            card = next(c.text for c in self.checks.mos_cards(text) if c.name == "nfet_06v0.1")
            indented = "\n".join("  " + line for line in card.splitlines())
            library.write_text(text.replace(card, indented, 1))
            cards = self.checks.mos_cards(library.read_text())
            with redirect_stdout(io.StringIO()) as log:
                self.checks.bsim46_shift(rep, data, self.ng, work, models, header(models), cards)
            forced = (Path(work) / "nfet_06v0_v46.sp").read_text()
        self.assertEqual(rep.failed, 0, log.getvalue())
        self.assertEqual(forced, indented.replace("nfet_06v0.1", "nfet_06v0_v46", 1).replace("+ version=4.5", "+ version=4.6") + "\n")

    def test_report_reflects_changed_and_additional_cards(self):
        rep, data = self.checks.Report(), {}
        with tempfile.TemporaryDirectory() as work:
            models = Path(work) / "models"
            shutil.copytree(self.models, models)
            asym = models / "smbb000149.spice"
            asym.write_text(asym.read_text().replace("+ version=4.6", "+ version=4.5", 1))
            # An unprobed section adds a bin to an existing family and a new family to each library.
            with asym.open("a") as f:
                f.write("\n.lib extra\n  .model additional_asym.1 nmos\n\t+ level=54 version=4.7\n.endl extra\n")
            with (models / "sm141064.spice").open("a") as f:
                f.write("\n.lib extra\n.model nfet_06v0.2 nmos level=54 version=4.6\n"
                        ".model additional_fet.1 nmos level=54 version=4.7\n.endl extra\n")
            with redirect_stdout(io.StringIO()) as log:
                self.checks.model_versions(rep, data, self.ng, work, models, header(models))

        self.assertEqual({row["check"] for row in rep.rows if not row["ok"]}, {
            "sm141064.spice unexpected MOS cards", "smbb000149.spice unexpected MOS cards",
            "nfet_06v0 cards declare version 4.5", "nfet_10v0_asym_core cards declare version 4.6",
            "nfet_10v0_asym_core runs as BSIM4v6 (showmod)",
        }, log.getvalue())
        self.assertEqual(data["sm141064.spice unexpected MOS cards"], ["additional_fet.1"])
        self.assertEqual(data["smbb000149.spice unexpected MOS cards"], ["additional_asym.1"])
        family = data["model version nfet_06v0"]
        self.assertEqual((family["cards"], family["declared"]), (3, [4.5, 4.6]))
        asym_nfet = data["model version nfet_10v0_asym_core"]
        self.assertEqual((asym_nfet["declared"], asym_nfet["implementation"]), (4.5, "BSIM4v5"))

    def test_rejects_a_version_token_ngspice_cannot_select(self):
        rep, data = self.checks.Report(), {}
        with tempfile.TemporaryDirectory() as work:
            models = Path(work) / "models"
            shutil.copytree(self.models, models)
            library = models / "sm141064.spice"
            text = library.read_text()
            card = next(c.text for c in self.checks.mos_cards(text) if c.name == "nfet_06v0.0")
            library.write_text(text.replace(card, card.replace("+ version=4.5", "+ version=45e-1"), 1))
            with redirect_stdout(io.StringIO()) as log:
                self.checks.model_versions(rep, data, self.ng, work, models, header(models))
        self.assertEqual([row["check"] for row in rep.rows if not row["ok"]],
                         ["nfet_06v0 cards declare version 4.5"], log.getvalue())
        self.assertIn("nfet_06v0.0 (54.0/45e-1)", log.getvalue())
        self.assertEqual(data["model version nfet_06v0"]["declared"], [4.5, "45e-1"])
        self.assertIn("45e-1", data["model version nfet_06v0"]["version_tokens"])
