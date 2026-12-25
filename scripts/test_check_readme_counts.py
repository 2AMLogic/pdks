"""Controls for scripts/check-readme-counts.py. A README whose headline
equals its rows passes, and reads a PDK without a known deviation and rows
with a "(+N dev)" note alike. A changed headline, a changed row, a missing
row and a results file with one more check each fail, naming the PDK where
one is at fault, and a row that cannot be parsed fails instead of being
skipped. The table is read as GitHub renders it: a row without its leading
pipe counts, a line after the rows is a row too, and a missing or
wrong-width |---|---| line is a failure. A results file of another PDK fails with --pdk.

    python3 -m unittest scripts.test_check_readme_counts
"""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check-readme-counts.py")
spec = importlib.util.spec_from_file_location("check_readme_counts", SCRIPT)
crc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(crc)

# The README's checks table: pdk -> (passed, total, known deviations).
ROWS = {
    "gt2n": (259, 259, 1),
    "asap5": (116, 116, 1),
    "asap7": (134, 134, 0),
    "sky130": (285, 285, 9),
    "ihp-sg13g2": (284, 284, 11),
    "ihp-sg13cmos5l": (240, 240, 2),
    "gf180mcu": (283, 283, 4),
    "tr1um": (34, 34, 2),
}
HEADLINE = ("One command to set up eight open process design kits for ngspice, verified across\n"
            "**%s cited device, corner, mismatch, noise\n"
            "and interconnect checks** (plus %d documented upstream deviations).")
# Another table in the README, with a row that starts "| sky130 |".
OTHER_TABLE = "| PDK | Load models with |\n|---|---|\n| sky130 | `.lib \".../sky130.lib.spice\" tt` |\n"
HEADER = "| `--pdk` | Node & Process | Models | Fetch | Checks | Mismatch | Noise |"
RULE = "|---|---|---|---|---|---|---|"
LAST_ROW = "| `tr1um` | node | models | 1 MB | **34/34** (+2 dev) | mm | noise |"


def table(rows):
    """The checks table for `rows`, in the README's column order."""
    lines = [HEADER, RULE]
    for pdk, (passed, total, deviations) in rows.items():
        lines.append("| `%s` | node | models | 1 MB | **%d/%d**%s | mm | noise |"
                     % (pdk, passed, total, " (+%d dev)" % deviations if deviations else ""))
    return "\n".join(lines) + "\n"


def totals(rows):
    """(checks, deviations) the headline must show for `rows`."""
    return sum(c[1] for c in rows.values()), sum(c[2] for c in rows.values())


class ReadmeCountsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        self.readme = os.path.join(tmp, "README.md")
        self.pdks = os.path.join(tmp, "pdks")
        self.prefix = os.path.join(tmp, "prefix")
        for pdk in ROWS:
            os.makedirs(os.path.join(self.pdks, pdk))
        # pdks/ holds shared shell scripts too: only its directories are PDKs.
        open(os.path.join(self.pdks, "bsimcmg.sh"), "w").close()
        self.write_readme()

    def write_readme(self, headline=None, rows=ROWS, table_text=None):
        """README.md with the headline (checks, deviations) and the rows, or the table text."""
        checks, deviations = headline or totals(rows)
        text = "# Open PDKs for ngspice\n\n" + HEADLINE % (format(checks, ","), deviations) + "\n\n"
        text += OTHER_TABLE + "\n" + (table_text if table_text is not None else table(rows)) + "\n## Setup notes\n"
        with open(self.readme, "w") as f:
            f.write(text)

    def write_results(self, pdk, counts, platform="ubuntu"):
        """The path of a <prefix>/<platform>/<pdk>/sanity-results.json that records `counts` (passed, total, deviations)."""
        passed, total, deviations = counts
        checks = [dict(check="c%d" % i, kind="published", ok=i < passed) for i in range(total)]
        checks += [dict(check="dev%d" % i, kind="known-deviation", ok=True, reason="upstream") for i in range(deviations)]
        path = os.path.join(self.prefix, platform, pdk, "sanity-results.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(dict(pdk=pdk, results={}, checks=checks), f)
        return path

    def check(self, *args):
        """(exit status, output) of the script on this README."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = crc.main(["--readme", self.readme, "--pdks-dir", self.pdks] + list(args))
        return status, out.getvalue()

    def line_of(self, fragment):
        """The 1-based number of the first README line holding `fragment`."""
        with open(self.readme) as f:
            lines = f.read().splitlines()
        return next(i + 1 for i, line in enumerate(lines) if fragment in line)

    def test_headline_equal_to_the_rows_passes(self):
        status, out = self.check()
        self.assertEqual(status, 0, out)
        self.assertIn("ok   headline: %s says 1,635 checks and 30 deviations; its 8 rows sum to 1,635 checks "
                      "and 30 deviations (1,635 passed)\n" % self.readme, out)
        self.assertIn("ok   table: one row for each of the 8 directories under %s\n" % self.pdks, out)

    def test_rows_with_and_without_a_deviation_note_are_read(self):
        headline, rows, problems = crc.read(self.readme)
        self.assertEqual((headline, problems), ((1635, 30), []))
        self.assertEqual({r["pdk"]: r["counts"] for r in rows}, ROWS)

    def test_changed_headline_fails(self):
        # The headline of #203, which the table had outgrown.
        self.write_readme(headline=(1607, 29))
        status, out = self.check()
        self.assertEqual(status, 1)
        self.assertIn("FAIL headline: %s says 1,607 checks and 29 deviations; its 8 rows sum to 1,635 checks "
                      "and 30 deviations (1,635 passed)\n" % self.readme, out)

    def test_changed_row_without_the_headline_fails(self):
        rows = dict(ROWS, sky130=(288, 288, 9))
        self.write_readme(headline=totals(ROWS), rows=rows)
        status, out = self.check()
        self.assertEqual(status, 1)
        self.assertIn("FAIL headline: %s says 1,635 checks and 30 deviations; its 8 rows sum to 1,638 checks "
                      "and 30 deviations (1,638 passed)\n" % self.readme, out)

    def test_changed_row_fails_against_the_results_naming_the_pdk(self):
        rows = dict(ROWS, sky130=(275, 275, 9))
        self.write_readme(headline=totals(rows), rows=rows)
        path = self.write_results("sky130", ROWS["sky130"])
        status, out = self.check("--pdk", "sky130", "--results", path)
        self.assertEqual(status, 1)
        self.assertIn("FAIL sky130: %s line %d says **275/275** (+9 dev); %s records **285/285** (+9 dev)\n"
                      % (self.readme, self.line_of("| `sky130` | node"), path), out)

    def test_missing_row_fails_naming_the_pdk(self):
        rows = {p: c for p, c in ROWS.items() if p != "tr1um"}
        self.write_readme(rows=rows)
        status, out = self.check()
        self.assertEqual(status, 1)
        self.assertIn("FAIL tr1um: no row in the table for pdks/tr1um/\n", out)
        path = self.write_results("tr1um", ROWS["tr1um"])
        status, out = self.check("--results", path)
        self.assertEqual(status, 1)
        self.assertIn("FAIL tr1um: no row in the table for the PDK %s records (**34/34** (+2 dev))\n" % path, out)

    def test_row_without_a_directory_fails_naming_the_pdk(self):
        rows = dict(ROWS, sky130b=ROWS["sky130"])
        self.write_readme(rows=rows)
        status, out = self.check()
        self.assertEqual(status, 1)
        self.assertIn("FAIL sky130b: a row in the table, but no pdks/sky130b/ directory\n", out)

    def test_duplicate_row_fails_naming_the_pdk(self):
        self.write_readme(table_text=table(ROWS) + "| `asap7` | node | models | 1 MB | **134/134** | mm | noise |\n")
        status, out = self.check()
        self.assertEqual(status, 1)
        self.assertIn("FAIL asap7: 2 rows in the table\n", out)

    def test_a_row_without_its_leading_pipe_is_read(self):
        # GitHub renders a row without its leading pipe, so it counts like any other.
        self.write_readme(table_text=table(ROWS).replace("| `tr1um` |", "`tr1um` |"))
        status, out = self.check()
        self.assertEqual(status, 0, out)

    def test_a_duplicated_row_without_its_leading_pipe_fails_naming_the_pdk(self):
        # GitHub rendered the copy as a ninth row while the check used to report eight (#204).
        self.write_readme(table_text=table(ROWS) + LAST_ROW[1:] + "\n")
        status, out = self.check()
        self.assertEqual(status, 1)
        self.assertIn("FAIL tr1um: 2 rows in the table\n", out)
        self.assertIn("its 9 rows sum to 1,669 checks and 32 deviations", out)

    def test_a_second_delimiter_line_inside_the_table_does_not_parse(self):
        # GitHub renders it as a row of dashes, so it is not passed over as a delimiter.
        self.write_readme(table_text=table(ROWS) + RULE + "\n")
        status, out = self.check()
        self.assertEqual(status, 1)
        self.assertIn("FAIL %s line %d: cannot read a PDK name: '%s'\n" % (self.readme, self.line_of(LAST_ROW) + 1, RULE), out)

    def test_a_line_after_the_rows_without_a_blank_line_fails(self):
        # Only a blank line ends the table for this check, so nothing GitHub may render as a row is passed over.
        self.write_readme(table_text=table(ROWS) + "- a list item\n")
        status, out = self.check()
        self.assertEqual(status, 1)
        self.assertIn("FAIL %s line %d: a line without a pipe: leave a blank line after the table: '- a list item'\n"
                      % (self.readme, self.line_of(LAST_ROW) + 1), out)

    def test_an_escaped_pipe_stays_in_its_cell(self):
        self.write_readme(table_text=table(ROWS).replace("| node | models | 1 MB | **34/34** (+2 dev)", r"| a \| b | models | 1 MB | **34/34** (+2 dev)"))
        headline, rows, problems = crc.read(self.readme)
        self.assertEqual((headline, problems), ((1635, 30), []))
        self.assertEqual(rows[-1]["counts"], ROWS["tr1um"])

    def test_a_row_with_too_few_cells_fails(self):
        self.write_readme(table_text=table(ROWS).replace("**34/34** (+2 dev) | mm | noise |", ""))
        status, out = self.check()
        self.assertEqual(status, 1)
        self.assertIn("(tr1um): cannot read a Checks cell: the row has fewer cells than the header's 7: ", out)

    def test_table_without_its_delimiter_line_fails(self):
        # GitHub renders no table without a |---|---| line of as many cells as the header under it.
        good = table(ROWS)
        for under in ("", "|---|---|---|", RULE + "---|", RULE.replace("---", "-:-", 1), "| `gt2n` | node | models | 1 KB | **1/1** | mm | noise |"):
            self.write_readme(table_text=good.replace(RULE + "\n", under + "\n" if under else ""))
            status, out = self.check()
            self.assertEqual(status, 1, under)
            self.assertIn("FAIL table: %s line %d needs a |---|---| line of 7 cells under it, or GitHub renders no table\n"
                          % (self.readme, self.line_of(HEADER)), out)

    def test_results_that_differ_from_the_row_fail_naming_the_pdk(self):
        for counts in ((135, 135, 0), (133, 134, 0), (134, 134, 1)):
            path = self.write_results("asap7", counts)
            status, out = self.check("--results", path)
            self.assertEqual(status, 1, counts)
            self.assertIn("FAIL asap7: %s line %d says **134/134**; %s records %s\n"
                          % (self.readme, self.line_of("| `asap7` | node"), path, crc.show(counts)), out)

    def test_results_file_of_another_pdk_fails_naming_both(self):
        # asap7's artifact under sky130's path used to pass while sky130 went unchecked (#204).
        path = os.path.join(self.prefix, "sky130", "sanity-results.json")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as f:
            json.dump(dict(pdk="asap7", results={}, checks=[dict(check="c", kind="published", ok=True)] * 134), f)
        status, out = self.check("--pdk", "sky130", "--results", path)
        self.assertEqual(status, 1)
        self.assertIn("FAIL sky130: %s records the results of asap7\n" % path, out)
        self.assertNotIn("asap7: %s line" % self.readme, out)

    def test_pdk_without_results_is_a_usage_error(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
            crc.main(["--readme", self.readme, "--pdks-dir", self.pdks, "--pdk", "sky130"])
        self.assertEqual(stopped.exception.code, 2)

    def test_results_that_match_the_rows_pass_on_both_platforms(self):
        args = []
        for platform in ("ubuntu", "macos"):
            for pdk, counts in ROWS.items():
                args += ["--results", self.write_results(pdk, counts, platform)]
        status, out = self.check(*args)
        self.assertEqual(status, 0, out)
        self.assertEqual(out.count("\n"), len(args) // 2 + 1, out)
        self.assertNotIn("FAIL", out)

    def test_unreadable_results_file_fails(self):
        missing = os.path.join(self.prefix, "gt2n", "sanity-results.json")
        status, out = self.check("--results", missing)
        self.assertEqual(status, 1)
        self.assertIn("FAIL %s: not a sanity-results.json with a pdk and checks of a kind and an ok: " % missing, out)
        # A check without its kind cannot be counted as a check or as a deviation.
        os.makedirs(os.path.dirname(missing))
        with open(missing, "w") as f:
            json.dump(dict(pdk="gt2n", results={}, checks=[dict(check="threshold", ok=True)]), f)
        status, out = self.check("--results", missing)
        self.assertEqual(status, 1)
        self.assertIn("FAIL %s: not a sanity-results.json with a pdk and checks of a kind and an ok: " % missing, out)

    def test_unparseable_row_fails_instead_of_being_skipped(self):
        broken = "| `sky130` | node | models | 1 MB | 285 checks | mm | noise |"
        self.write_readme(table_text=table(ROWS).replace("**285/285** (+9 dev)", "285 checks"))
        where = "%s line %d" % (self.readme, self.line_of("285 checks"))
        status, out = self.check()
        self.assertEqual(status, 1)
        self.assertIn('FAIL %s (sky130): cannot read "**passed/total**" from the Checks cell \'285 checks\': %r\n' % (where, broken), out)
        self.assertIn("FAIL headline: not compared, as the headline or a row of %s does not parse\n" % self.readme, out)
        path = self.write_results("sky130", ROWS["sky130"])
        status, out = self.check("--results", path)
        self.assertEqual(status, 1)
        self.assertIn("FAIL sky130: %s says nothing readable ('285 checks'); %s records **285/285** (+9 dev)\n"
                      % (where, path), out)

    def test_row_without_a_pdk_name_fails(self):
        self.write_readme(table_text=table(ROWS).replace("| `tr1um` |", "| tr1um |"))
        status, out = self.check()
        self.assertEqual(status, 1)
        self.assertIn("FAIL %s line %d: cannot read a PDK name: '| tr1um | node | models | 1 MB | **34/34** (+2 dev) | mm | noise |'\n"
                      % (self.readme, self.line_of("| tr1um |")), out)
        self.assertIn("FAIL tr1um: no row in the table for pdks/tr1um/\n", out)

    def test_missing_headline_or_table_fails(self):
        with open(self.readme) as f:
            good = f.read()
        for broken, message in ((good.replace("**1,635 cited", "1,635 cited"), "FAIL headline: expected one "),
                                (good.replace(HEADER, "| `--pdk`  | Node & Process | Models | Fetch | Checks | Mismatch | Noise |"),
                                 "FAIL table: expected one ")):
            with open(self.readme, "w") as f:
                f.write(broken)
            status, out = self.check()
            self.assertEqual(status, 1, message)
            self.assertIn(message, out)


if __name__ == "__main__":
    unittest.main()
