#!/usr/bin/env python3
"""Check the README's check counts against its table and the sanity results.

    scripts/check-readme-counts.py
    scripts/check-readme-counts.py --pdk <pdk> --results PREFIX/<pdk>/sanity-results.json [--results ...]

Without results, the headline's totals must equal the sums of the table's
rows, and the table must have exactly one row for each directory under
pdks/. With results files, which bootstrap.sh writes for each PDK it checks,
the row of the PDK each file records must show the passed, total and
known-deviation counts the file does, and --pdk holds every file to the PDK
it names. Either way a row that cannot be parsed is a failure, never a skip.
Exit status 0 when every check passes, 1 otherwise; a failure gives the PDK,
the README's numbers and the measured ones.

The table is read as GitHub renders it. GitHub shows no table without a
|---|---| line of the header's width under it, the table runs to the next blank line, and
the pipes at a row's two ends are optional.
"""

import argparse
import collections
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# "**1,635 cited device, corner, mismatch, noise and interconnect checks** (plus 30 documented upstream deviations)"
HEADLINE = re.compile(r"\*\*([\d,]+) [^*]*checks\*\* \(plus (\d+) documented upstream deviations\)")
# Another README table has rows that start "| sky130 |" too: the checks table is the one with this header.
TABLE = "| `--pdk` |"
# The Checks cell: "**285/285**" or "**259/259** (+1 dev)".
CHECKS = re.compile(r"\*\*(\d+)/(\d+)\*\*(?: \(\+(\d+) dev\))?")
PDK = re.compile(r"`([a-z0-9-]+)`")
# A cell ends at a pipe that no backslash escapes: GitHub keeps "\|" in its cell.
CELL = re.compile(r"(?<!\\)\|")


def cells(line):
    """A Markdown table line's cells. The pipes at the two ends are optional."""
    s = line.strip()
    s = s[1:] if s.startswith("|") else s
    s = s[:-1] if s.endswith("|") and not s.endswith("\\|") else s
    return [c.strip() for c in CELL.split(s)]


def separator(line):
    """True for a table's |---|---| line."""
    return all(re.fullmatch(r":?-+:?", c) for c in cells(line))


def show(counts):
    """The Checks cell for (passed, total, known deviations), as the README writes it."""
    passed, total, deviations = counts
    return "**%d/%d**" % (passed, total) + (" (+%d dev)" % deviations if deviations else "")


def shown(path):
    """A path relative to the working directory when it is under it, as given otherwise."""
    rel = os.path.relpath(path)
    return rel if not rel.startswith("..") else path


def read_row(line, number, col):
    """The table row at line `number`: dict(line, pdk, cell, counts), with
    counts (passed, total, known deviations). pdk, cell and counts are None
    where the row does not parse."""
    row = dict(line=number, pdk=None, cell=None, counts=None)
    parts = cells(line)
    m = PDK.fullmatch(parts[0])
    if m:
        row["pdk"] = m.group(1)
    if col < len(parts):
        row["cell"] = parts[col]
        m = CHECKS.fullmatch(parts[col])
        if m:
            row["counts"] = (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))
    return row


def fault(text, row, width):
    """What keeps the table row `row`, whose line is `text`, from being read
    in a table of `width` columns; None when it reads."""
    if "|" not in text:
        return "a line without a pipe: leave a blank line after the table"
    if row["pdk"] is None:
        return "cannot read a PDK name"
    if row["counts"] is None:
        if row["cell"] is None:
            return "cannot read a Checks cell: the row has fewer cells than the header's %d" % width
        return 'cannot read "**passed/total**" from the Checks cell %r' % row["cell"]
    return None


def read(readme):
    """(headline, rows, problems): the headline's (checks, deviations), the
    checks table's rows, and what could not be read. The headline is None
    when README.md has not exactly one; rows is empty when the table does
    not render or has no Checks column."""
    with open(readme) as f:
        text = f.read()
    lines = text.splitlines()
    found = HEADLINE.findall(text)
    headline = (int(found[0][0].replace(",", "")), int(found[0][1])) if len(found) == 1 else None
    problems = []
    rows = []
    if headline is None:
        problems.append('headline: expected one "**N ... checks** (plus N documented upstream deviations)" in %s, found %d'
                        % (readme, len(found)))
    starts = [i for i, line in enumerate(lines) if line.startswith(TABLE)]
    if len(starts) != 1:
        problems.append('table: expected one row starting "%s" in %s, found %d' % (TABLE, readme, len(starts)))
        return headline, rows, problems
    header = starts[0]
    columns = cells(lines[header])
    rule = lines[header + 1] if header + 1 < len(lines) else ""
    if "Checks" not in columns:
        problems.append("table: the header at %s line %d has no Checks column" % (readme, header + 1))
        return headline, rows, problems
    if not separator(rule) or len(cells(rule)) != len(columns):
        problems.append("table: %s line %d needs a |---|---| line of %d cells under it, or GitHub renders no table"
                        % (readme, header + 1, len(columns)))
        return headline, rows, problems
    col = columns.index("Checks")
    # GitHub adds every line after that one to the table, up to the next blank line.
    for i in range(header + 2, len(lines)):
        if not lines[i].strip():
            break
        row = read_row(lines[i], i + 1, col)
        rows.append(row)
        bad = fault(lines[i], row, len(columns))
        if bad:
            where = "%s line %d" % (readme, i + 1) + (" (%s)" % row["pdk"] if row["pdk"] else "")
            problems.append("%s: %s: %r" % (where, bad, lines[i]))
    return headline, rows, problems


def check_headline(headline, rows, readme):
    """(ok, message): the headline's totals against the sums of the rows."""
    if headline is None or not rows or not all(r["counts"] for r in rows):
        return False, "headline: not compared, as the headline or a row of %s does not parse" % readme
    passed, total, deviations = (sum(r["counts"][i] for r in rows) for i in range(3))
    said = "%s checks and %d deviations" % (format(headline[0], ","), headline[1])
    measured = "%s checks and %d deviations" % (format(total, ","), deviations)
    ok = (total, deviations) == headline
    return ok, "headline: %s says %s; its %d rows sum to %s (%s passed)" % (
        readme, said, len(rows), measured, format(passed, ","))


def check_table(rows, pdks):
    """(ok, message): one row for each directory under pdks/."""
    named = collections.Counter(r["pdk"] for r in rows if r["pdk"])
    dirs = sorted(d for d in os.listdir(pdks) if os.path.isdir(os.path.join(pdks, d)))
    problems = []
    for pdk in sorted(set(dirs) | set(named)):
        if not named[pdk]:
            problems.append("%s: no row in the table for pdks/%s/" % (pdk, pdk))
        elif named[pdk] > 1:
            problems.append("%s: %d rows in the table" % (pdk, named[pdk]))
        elif pdk not in dirs:
            problems.append("%s: a row in the table, but no pdks/%s/ directory" % (pdk, pdk))
    if problems:
        return False, "; ".join(problems)
    return True, "table: one row for each of the %d directories under %s" % (len(dirs), pdks)


def check_results(path, expected, rows, readme):
    """(ok, message): the PDK's row against the counts its sanity-results.json
    records: total and passed over the checks that are not known deviations,
    and the known deviations. The file's own pdk picks the row unless `expected` names it."""
    try:
        with open(path) as f:
            data = json.load(f)
        checks = data["checks"]
        known = [c for c in checks if c["kind"] == "known-deviation"]
        rest = [c for c in checks if c["kind"] != "known-deviation"]
        pdk = data["pdk"]
        counts = (sum(c["ok"] for c in rest), len(rest), len(known))
        row = [r for r in rows if r["pdk"] == pdk]
    except (OSError, ValueError, KeyError, TypeError) as e:
        return False, "%s: not a sanity-results.json with a pdk and checks of a kind and an ok: %s" % (path, e)
    if expected is not None and pdk != expected:
        return False, "%s: %s records the results of %s" % (expected, path, pdk)
    if not row:
        return False, "%s: no row in the table for the PDK %s records (%s)" % (pdk, path, show(counts))
    row = row[0]
    said = show(row["counts"]) if row["counts"] else "nothing readable (%r)" % row["cell"]
    ok = row["counts"] == counts
    return ok, "%s: %s line %d says %s; %s records %s" % (pdk, readme, row["line"], said, path, show(counts))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--readme", default=os.path.join(ROOT, "README.md"))
    ap.add_argument("--pdks-dir", default=os.path.join(ROOT, "pdks"), help="the directory holding one directory per PDK")
    ap.add_argument("--results", action="append", default=[], metavar="Sanity-results.json",
                    help="compare the row of the PDK this file records with its counts, instead of the headline; repeatable")
    ap.add_argument("--pdk", help="with --results, the PDK every file must record; without it each file's own pdk picks its row")
    a = ap.parse_args(argv)
    if a.pdk and not a.results:
        ap.error("--pdk goes with --results")
    readme, pdks = shown(a.readme), shown(a.pdks_dir)
    headline, rows, problems = read(readme)
    reports = [(False, p) for p in problems]
    if a.results:
        reports += [check_results(shown(path), a.pdk, rows, readme) for path in a.results]
    else:
        reports.append(check_headline(headline, rows, readme))
    reports.append(check_table(rows, pdks))
    for ok, message in reports:
        print("%-4s %s" % ("ok" if ok else "FAIL", message))
    return 1 if any(not ok for ok, _ in reports) else 0


if __name__ == "__main__":
    sys.exit(main())
