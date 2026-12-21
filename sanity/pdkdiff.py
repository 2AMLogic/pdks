#!/usr/bin/env python3
"""Compare two installs of one PDK pin, sweep by sweep, as re-pin evidence.

    sanity/pdkdiff.py --baseline PREFIX --candidate PREFIX --ngspice BIN

A re-pin PR shows that the sanity checks still pass inside their windows,
and a real model change can stay inside them. This command answers the
stricter question for GF180MCU: do the devices give the same numbers at two
pins? It runs the typical-corner Id-Vg sweeps vg_lin (Vds = 0.05 V) and
vg_sat (Vds = 3.3 V) of nfet_03v3 and pfet_03v3 from decks/mos_iv.sp on both
installs, with the conditions of sanity/gf180mcu/reference.py (25 C, W/L =
10/0.28 um, Vgs from 0 to 3.3 V in 5 mV steps), and one ngspice binary for
every run. Each sweep is exported with numdgt = 17, which writes every digit
of the double, and compared sample by sample with no tolerance.

Exit status, as diff's: 0 when every sweep is identical, 1 when one moved
(the report is still complete and gives the size of the move), 2 when a
comparison could not be made -- a missing model, a failed simulation, a
missing, incomplete, malformed or non-finite trace, or an invalid or
different bias grid -- and nothing is then called equal. Both installs are
read from their bootstrap prefixes, which record the gf180mcu_fd_pr commit they hold; the models were
named *.ngspice upstream before that library renamed them *.spice, and both
layouts are read. The decks and traces go to a scratch directory. A result
holds for the host it ran on.

Python 3.8+, stdlib only.
"""

import argparse
import hashlib
import importlib.util
import math
import os
import platform
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from common import include_path, mos_deck, ngspice  # noqa: E402

DEVICES = ("nfet_03v3", "pfet_03v3")
SWEEPS = ("vg_lin", "vg_sat")
VSTEP = 0.005
NUMDGT = 17
MODEL_FILES = ("design", "sm141064")
LAYOUTS = (".spice", ".ngspice")


class Invalid(Exception):
    """A comparison that cannot produce an equality result."""


def reference():
    """sanity/gf180mcu/reference.py: the devices, geometry and temperature the sanity checks sweep with."""
    spec = importlib.util.spec_from_file_location("gf180mcu_reference", os.path.join(HERE, "gf180mcu", "reference.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ref = reference()


def conditions(dev):
    """One device's sweep conditions as mos_deck takes them: reference.py's
    geometry, supplies and temperature, in device terms (pol = -1 negates
    them for the pFET)."""
    p = ref.DEVICES[dev]
    return dict(instance="M1 d g s 0 %s w=%gu l=%gu" % (dev, p["w"], p["l"]), pol=-1 if dev.startswith("p") else 1,
                vdd=p["vdd"], vlin=p["vlin"], vaux=None, voff=p["voff"], temp=ref.TEMP, vstep=VSTEP,
                vgstart=-0.5 if p["vth0"] < 0 else 0.0, pre="set numdgt=%d" % NUMDGT, last=SWEEPS[-1])


def file_sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def library(prefix, side):
    """The GF180MCU models of one bootstrap prefix: the gf180mcu_fd_pr commit
    its bootstrap stamp records, the layout (file extension) and the two files
    the decks load, with their SHA-256. A prefix without exactly one layout,
    or without a complete stamp, is Invalid."""
    root = os.path.join(prefix, "gf180mcu")
    models = os.path.join(root, "gf180mcu_fd_pr", "models", "ngspice")
    found = [ext for ext in LAYOUTS if all(os.path.isfile(os.path.join(models, n + ext)) for n in MODEL_FILES)]
    if not found:
        raise Invalid("%s: no GF180MCU models under %s (expected design and sm141064 as .spice or .ngspice; "
                      "install with bootstrap.sh --pdk gf180mcu --prefix ...)" % (side, models))
    if len(found) > 1:
        raise Invalid("%s: both the .spice and the .ngspice models are under %s; refusing to choose" % (side, models))
    stamp = os.path.join(root, ".bootstrap-stamp")
    try:
        with open(stamp, encoding="utf-8") as f:
            fields = f.read().split()
    except (OSError, UnicodeError) as e:
        raise Invalid("%s: cannot read bootstrap stamp %s (%s)" % (side, stamp, e)) from None
    if len(fields) < 3 or fields[0] != "gf180mcu":
        raise Invalid("%s: %s does not record the gf180mcu_fd_pr commit (bootstrap.sh writes "
                      "'gf180mcu <commit> <files id>' when the install completes)" % (side, stamp))
    files = {n: os.path.join(models, n + found[0]) for n in MODEL_FILES}
    design, cards = (include_path(files[n]) for n in MODEL_FILES)
    return dict(prefix=prefix, revision=fields[1], ext=found[0], files=files,
                header=".include %s\n.lib %s typical" % (design, cards))


def simulator(path):
    """The ngspice binary as the report records it: its path, its version line
    and the SHA-256 of the file, so a reader sees that one binary ran both
    installs."""
    if not os.path.isfile(path) or not os.access(path, os.X_OK):
        raise Invalid("ngspice not found or not executable: %s" % path)
    try:
        p = subprocess.run([path, "-v"], capture_output=True, text=True)
    except (OSError, UnicodeError) as e:
        raise Invalid("could not read the version of %s (%s)" % (path, e)) from None
    m = re.search(r"^\*\*\s*(ngspice-\S.*?)\s*$", p.stdout + p.stderr, re.M)
    if p.returncode != 0 or not m:
        raise Invalid("could not read the version of %s (ngspice -v exited %d)" % (path, p.returncode))
    return dict(path=os.path.abspath(path), version=m.group(1), sha256=file_sha256(path))


def read_trace(path):
    """One wrdata file as (bias, current) lists, the numbers as exported.
    Every line is two finite numbers; anything else, or no line at all, is
    Invalid."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        raise Invalid("missing trace %s (%s)" % (path, e.strerror)) from None
    except UnicodeError as e:
        raise Invalid("malformed trace %s (%s)" % (path, e)) from None
    bias, current = [], []
    for n, line in enumerate(text.splitlines(), 1):
        try:
            x, y = (float(v) for v in line.split())
        except ValueError:
            raise Invalid("malformed trace %s: line %d is %r, not two numbers" % (path, n, line)) from None
        if not (math.isfinite(x) and math.isfinite(y)):
            raise Invalid("non-finite value in trace %s: line %d is %r" % (path, n, line))
        bias.append(x)
        current.append(y)
    if not bias:
        raise Invalid("malformed trace %s: no samples" % path)
    return bias, current


def e(x):
    """A number at the exported precision."""
    return "%.17e" % x


def validate_grid(bias, path, config):
    """Require every point of the configured signed gate sweep. ngspice
    accumulates the voltage steps in floating point (e.g. 3.299999999999952
    at the 3.3 V endpoint), so allow roundoff when checking the nominal grid.
    compare() still compares the exported biases and currents exactly."""
    count = round((config["vdd"] - config["vgstart"]) / config["vstep"]) + 1
    if len(bias) != count:
        raise Invalid("invalid bias grid in %s: %d points, expected %d" % (path, len(bias), count))
    for k, x in enumerate(bias):
        expected = config["pol"] * (config["vgstart"] + k * config["vstep"])
        if not math.isclose(x, expected, rel_tol=0.0, abs_tol=1e-12):
            raise Invalid("invalid bias grid in %s at point %d: %s V, expected %s V" % (path, k, e(x), e(expected)))


def compare(base, cand):
    """Compare two traces of one sweep, sample by sample and exactly. The bias
    grids must agree, or the comparison is Invalid. Returns the point count,
    how many currents moved, and for a sweep that moved the bias of the
    largest absolute shift (the first one on a tie) with the baseline
    current, the candidate current and the signed candidate-minus-baseline
    shift there, as exported (V, A)."""
    vb, ib = base
    vc, ic = cand
    if len(vb) != len(vc):
        raise Invalid("bias grids differ: %d points against %d" % (len(vb), len(vc)))
    for k, (x, y) in enumerate(zip(vb, vc)):
        if x != y:
            raise Invalid("bias grids differ at point %d: %s V against %s V" % (k, e(x), e(y)))
    moved = [k for k, (x, y) in enumerate(zip(ib, ic)) if x != y]
    r = dict(points=len(ib), changed=len(moved), identical=not moved, bias=None, base=None, cand=None, shift=None)
    if moved:
        k = max(moved, key=lambda k: abs(ic[k] - ib[k]))
        r.update(bias=vb[k], base=ib[k], cand=ic[k], shift=ic[k] - ib[k])
    return r


def sweep(ng, work, side, dev, lib):
    """Run one device's sweeps on one install and return {sweep: trace}. The
    deck is decks/mos_iv.sp as the sanity checks render it, through vg_sat
    and without vg_aux. A failed run is common.ngspice's SystemExit, which
    comes after it has printed the log; it becomes Invalid here so the exit
    status stays 2."""
    c = conditions(dev)
    deck, out, run = mos_deck(work, "%s_%s" % (side, dev), lib["header"], **c)
    try:
        ngspice(ng, deck, cwd=work)
    except SystemExit as failed:
        raise Invalid("%s %s: %s (the ngspice log is above)" % (side, dev, failed)) from None
    except (OSError, UnicodeError) as failed:
        raise Invalid("%s %s: could not run %s with %s (%s)" % (side, dev, deck, ng, failed)) from None
    traces = {}
    for s in run:
        path = "%s.%s" % (out, s)
        trace = read_trace(path)
        validate_grid(trace[0], path, c)
        traces[s] = trace
    return traces


def run(baseline, candidate, ng):
    """Compare the two installs. Returns (report, number of sweeps that moved)."""
    sides = (("baseline", library(baseline, "baseline")), ("candidate", library(candidate, "candidate")))
    sim = simulator(ng)
    results = []
    with tempfile.TemporaryDirectory(prefix="pdkdiff-") as work:
        for dev in DEVICES:
            base, cand = [sweep(ng, work, side, dev, lib) for side, lib in sides]
            results += [(dev, s, compare(base[s], cand[s])) for s in SWEEPS]
    return report(sides, sim, results), sum(not r["identical"] for _, _, r in results)


def report(sides, sim, results):
    """The report as text: each install's path, gf180mcu_fd_pr commit, layout
    and model-file SHA-256s; the simulator's path, version and SHA-256; the
    conditions; one result per device and sweep; the totals."""
    c = conditions(DEVICES[0])
    p = ref.DEVICES[DEVICES[0]]
    lines = ["GF180MCU re-pin comparison (sanity/pdkdiff.py), %s, %s"
             % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), platform.platform()),
             "Conditions: typical corner, %d C; source and bulk at 0 V; Vgs swept from %g to %g V in %g mV steps"
             % (ref.TEMP, c["vgstart"], c["vdd"], c["vstep"] * 1e3),
             "  vg_lin at Vds = %g V, vg_sat at Vds = %g V; %s at W/L = %g/%g um, biases negative for the pFET"
             % (c["vlin"], c["vdd"], " and ".join(DEVICES), p["w"], p["l"]),
             "  Deck sanity/decks/mos_iv.sp, wrdata with numdgt = %d; every bias and current sample compared exactly"
             % NUMDGT,
             ""]
    for side, lib in sides:
        lines.append("%-10s %s" % (side, lib["prefix"]))
        lines.append("%-10s gf180mcu_fd_pr %s, models/ngspice/*%s" % ("", lib["revision"], lib["ext"]))
        for name, path in sorted(lib["files"].items()):
            lines.append("%-10s   %-14s sha256 %s" % ("", name + lib["ext"], file_sha256(path)))
    lines += ["%-10s %s" % ("ngspice", sim["path"]),
              "%-10s %s" % ("", sim["version"]),
              "%-10s sha256 %s" % ("", sim["sha256"]), ""]
    for dev, s, r in results:
        if r["identical"]:
            lines.append("%-10s %-6s identical (%d points)" % (dev, s, r["points"]))
        else:
            lines.append("%-10s %-6s changed: %d of %d points" % (dev, s, r["changed"], r["points"]))
            lines.append("%-17s largest |shift| at Vgs = %s V: baseline %s A, candidate %s A, candidate - baseline %s A"
                         % ("", e(r["bias"]), e(r["base"]), e(r["cand"]), e(r["shift"])))
    changed = sum(not r["identical"] for _, _, r in results)
    lines += ["", "%d comparisons: %d identical, %d changed" % (len(results), len(results) - changed, changed)]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--baseline", required=True, help="bootstrap.sh --prefix holding the pin compared against")
    ap.add_argument("--candidate", required=True, help="bootstrap.sh --prefix holding the new pin")
    ap.add_argument("--ngspice", required=True,
                    help="the ngspice binary for every run, e.g. <prefix>/tools/ngspice/bin/ngspice")
    a = ap.parse_args(argv)
    try:
        text, changed = run(*(os.path.abspath(os.path.expanduser(p)) for p in (a.baseline, a.candidate, a.ngspice)))
    except (Invalid, OSError) as invalid:
        sys.stderr.write("pdkdiff: %s\n" % invalid)
        return 2
    sys.stdout.write(text)
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main())
