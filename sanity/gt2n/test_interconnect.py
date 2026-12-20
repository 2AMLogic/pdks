"""Regression cases for the installed GT2N interconnect table."""

import csv
import io
from contextlib import redirect_stdout
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from sanity.run import load


REPO = Path(__file__).resolve().parents[2]


class InterconnectTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checks = load("gt2n")
        with (REPO / "pdks/gt2n/interconnect.csv").open() as table:
            reader = csv.DictReader(table)
            cls.fields = reader.fieldnames
            cls.rows = list(reader)

    def check_table(self, layer=None, quantity=None, **changes):
        with tempfile.TemporaryDirectory() as directory:
            ngdir = Path(directory)
            shutil.copyfile(REPO / "ngspice/wire.inc", ngdir / "wire.inc")
            with (ngdir / "interconnect.csv").open("w", newline="") as table:
                writer = csv.DictWriter(table, fieldnames=self.fields)
                writer.writeheader()
                for row in self.rows:
                    if (row["layer"], row["quantity"]) == (layer, quantity):
                        row = dict(row, **changes)
                    writer.writerow(row)

            rep, data, output = self.checks.Report(), {}, io.StringIO()
            # Exercise the installed CSV reader and checks without a simulator.
            with patch.object(self.checks, "elmore_ladder"), redirect_stdout(output):
                self.checks.interconnect(rep, ngdir, None, directory, data)
            return rep, output.getvalue()

    def assert_invalid(self, layer, quantity, **changes):
        rep, output = self.check_table(layer, quantity, **changes)
        self.assertIn("table: units, statuses, citations and gap values",
                      [row["check"] for row in rep.rows if not row["ok"]])
        self.assertIn("%s.%s" % (layer, quantity), output)

    def test_pinned_table_passes(self):
        rep, output = self.check_table()
        self.assertEqual(rep.failed, 0, output)

    def test_wrong_unit(self):
        for layer, quantity, unit in (
            ("M1", "width_min", "um"),
            ("M1", "rsheet", "ohm"),
            ("M1", "resistivity_ict", "ohm/sq"),
            ("M1", "c_iso_per_um", "fF/um"),
            ("V4", "via_area", "nm^2"),
            ("V4", "r_via_ict", "ohm/sq"),
        ):
            with self.subTest(layer=layer, quantity=quantity, unit=unit):
                self.assert_invalid(layer, quantity, unit=unit)

    def test_wrong_status_with_valid_citation(self):
        for layer, quantity, changes in (
            ("M1", "pitch", dict(status="published")),
            ("V4", "r_via", dict(status="derived", source="width_min + spacing_min")),
        ):
            with self.subTest(layer=layer, quantity=quantity):
                self.assert_invalid(layer, quantity, **changes)

    def test_gap_requires_literal_sentinel(self):
        for quantity in ("c_iso_per_um", "c_pitch_per_um", "rsheet_tcr"):
            for value in ("5", "inf", "nan", "", "unknown"):
                with self.subTest(quantity=quantity, value=value):
                    self.assert_invalid("M1", quantity, value=value)
