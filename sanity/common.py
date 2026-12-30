"""Shared helpers for the per-PDK sanity checks (sanity/<pdk>/checks.py).

Python 3.8+, stdlib only.
"""

from collections import namedtuple
import csv
import math
import os
import re
import subprocess
import sys


def render(deck_path, out_dir, name, **subs):
    """Fill @KEY@ placeholders in a deck template and write it to out_dir/name.sp."""
    with open(deck_path) as f:
        text = f.read()
    # One pass over the template: a value, such as model text, is never rescanned.
    left = []

    def fill(m):
        if m[1] in subs:
            return str(subs[m[1]])
        left.append(m[0])
        return m[0]

    text = re.sub(r"@([A-Z0-9_]+)@", fill, text)
    if left:
        raise SystemExit("unfilled placeholders in %s: %s" % (deck_path, sorted(set(left))))
    path = os.path.join(out_dir, name + ".sp")
    with open(path, "w") as f:
        f.write(text)
    return path


def ngspice(binary, deck, cwd=None, spiceinit=None):
    """Run a deck in batch mode. A user's ~/.spiceinit must never change the
    result: with no spiceinit, -n skips it; with one, it is written to the
    run directory, which ngspice reads instead of the home one."""
    if spiceinit is None:
        args = [binary, "-b", "-n", deck]
    else:
        cwd = cwd or os.path.dirname(os.path.abspath(deck))
        with open(os.path.join(cwd, ".spiceinit"), "w") as f:
            f.write(spiceinit)
        args = [binary, "-b", deck]
    p = subprocess.run(args, capture_output=True, text=True, cwd=cwd)
    log = p.stdout + p.stderr
    if p.returncode != 0 or re.search(r"^\s*Error", log, re.M):
        sys.stderr.write(log)
        raise SystemExit("ngspice failed on %s" % deck)
    return log


def results(log):
    """Values printed by decks as 'RESULT name value'."""
    return {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+)", log, re.M)}


def read_xy(path, pol=None, signed_y=False):
    """Two-column wrdata output as (|x|, |y|) lists. With pol (+1 / -1) x is
    instead signed, pol * x, which gives device-terms voltages for a pFET.
    With signed_y, y keeps the sign the simulator wrote."""
    xs, ys = [], []
    with open(path) as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2:
                xs.append(abs(float(parts[0])) if pol is None else pol * float(parts[0]))
                ys.append(float(parts[1]) if signed_y else abs(float(parts[1])))
    return xs, ys


def tc_fit(ts, ys, t0=27.0):
    """Least-squares TC1, TC2 (in ppm/K, ppm/K^2) of y(T) = y0 [1 + a dT + b dT^2]."""
    y0 = ys[ts.index(t0)]
    X = [(t - t0, (t - t0) ** 2) for t in ts]
    Z = [y / y0 - 1 for y in ys]
    sxx = sum(a * a for a, _ in X); sxy = sum(a * b for a, b in X); syy = sum(b * b for _, b in X)
    sxz = sum(a * z for (a, _), z in zip(X, Z)); syz = sum(b * z for (_, b), z in zip(X, Z))
    det = sxx * syy - sxy * sxy
    return (sxz * syy - syz * sxy) / det * 1e6, (syz * sxx - sxz * sxy) / det * 1e6


def mc_tol(n):
    """Fractional allowance on a standard deviation estimated from n samples.

    The sampling error of a standard deviation from n samples is
    1/sqrt(2(n-1)); this returns 3 of them. The area-invariance checks
    (sigma * sqrt(WL) equal at every area, which is the Pelgrom area scaling)
    allow 3 such errors on the deviation of one area from the mean of the
    areas, and the sigma floors allow the same 3 errors on their bound.

    Shared so the multiplier cannot drift between PDKs: sky130, gf180mcu and
    IHP all state their mismatch tolerances as '3 sampling errors', and the
    reports only mean the same thing if the number behind those words agrees."""
    return 3.0 / (2.0 * (n - 1)) ** 0.5


def at(xs, ys, x):
    """Linear interpolation of ys at xs == x (xs ascending)."""
    for i in range(1, len(xs)):
        if xs[i] >= x - 1e-12:
            t = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + t * (ys[i] - ys[i - 1])
    return ys[-1]


def vt_cc(vg, id_, icc):
    """Gate voltage at which Id crosses icc, interpolated in log(Id)."""
    for i in range(1, len(vg)):
        if id_[i - 1] < icc <= id_[i]:
            a, b = math.log10(id_[i - 1]), math.log10(id_[i])
            return vg[i - 1] + (math.log10(icc) - a) / (b - a) * (vg[i] - vg[i - 1])
    return float("nan")


def vt_max_gm(vg, id_, vds):
    """Linear-extrapolation threshold: tangent at peak transconductance,
    intercept with Id = 0, minus Vds/2."""
    best, k = -1.0, 1
    for i in range(1, len(vg) - 1):
        g = (id_[i + 1] - id_[i - 1]) / (vg[i + 1] - vg[i - 1])
        if g > best:
            best, k = g, i
    return vg[k] - id_[k] / best - vds / 2


def ss_decade(vg, id_, i0):
    """Gate swing (mV) across the decade of drain current from i0 to 10*i0."""
    return 1000 * (vt_cc(vg, id_, 10 * i0) - vt_cc(vg, id_, i0))


class Report:
    """Collects the checks of one PDK. value, lo and hi arrive in the deck's
    units; the rows (serialized to sanity-results.json) and the console hold
    them multiplied by `scale`, that is, in `unit`. Verdicts are decided on
    the numbers as passed in."""

    def __init__(self):
        self.rows, self.failed = [], 0

    def info(self, name, value, unit, scale, note=""):
        """Print an informational measurement, or a gap when it is unavailable."""
        measurement = "gap" if value is None else "%.4g" % (value * scale)
        print("%-4s %-38s %-9s %10s %-6s  %s" % ("--", name, "info", measurement, unit, note))

    def check(self, name, kind, value, lo, hi, unit, scale, note=""):
        ok = math.isfinite(value) and lo <= value <= hi
        self.failed += not ok
        self.rows.append(dict(check=name, kind=kind, value=value * scale, lo=lo * scale, hi=hi * scale,
                              unit=unit, ok=ok))
        fmt = lambda x: "%.4g" % (x * scale)  # noqa: E731
        print("%-4s %-38s %-9s %10s %-6s  [%s, %s] %s" % (
            "ok" if ok else "FAIL", name, kind, fmt(value), unit, fmt(lo), fmt(hi), note))

    def known(self, name, value, lo, hi, unit, scale, reason):
        """A recorded upstream discrepancy: shown on every run (and in the
        README) but not counted as a failure. `reason` must say why."""
        fmt = lambda x: "%.4g" % (x * scale)  # noqa: E731
        ok = lo <= value <= hi
        self.rows.append(dict(check=name, kind="known-deviation", value=value * scale, lo=lo * scale,
                              hi=hi * scale, unit=unit, ok=ok, reason=reason))
        print("%-4s %-38s %-9s %10s %-6s  [%s, %s] %s" % (
            "ok" if ok else "DEV", name, "known", fmt(value), unit, fmt(lo), fmt(hi), reason))

    def summary(self):
        checked = [r for r in self.rows if r["kind"] != "known-deviation"]
        known = len(self.rows) - len(checked)
        print("\n%d/%d checks passed%s" % (len(checked) - self.failed, len(checked),
              "; %d known deviation(s) reported" % known if known else ""))
        return 1 if self.failed else 0


def ss_min(vg, id_, ceiling, window=0.06):
    """Steepest subthreshold swing (mV/dec) below Id = ceiling, over gate
    windows of about `window` volts."""
    best = float("inf")
    step = vg[1] - vg[0]
    k = max(1, int(round(window / step)))
    for i in range(k, len(vg)):
        if id_[i] >= ceiling:
            break
        if id_[i - k] > 0:
            d = math.log10(id_[i]) - math.log10(id_[i - k])
            if d > 0:
                best = min(best, 1000 * (vg[i] - vg[i - k]) / d)
    return best


MosCard = namedtuple("MosCard", "name kind level version text version_token")


def mos_cards(text):
    """MOS .model cards of netlist text, in file order: (name, nmos or pmos,
    level, version, text, version_token). level and version are numeric
    where possible, or None where the card declares none; text retains the
    .model line and its continuation lines, including leading whitespace.
    version_token is the original version string ngspice selects from.
    A continuation may be interrupted by comment and blank lines. Only the
    active part of each line is read for the two fields (excluding inline
    comments), and a key = value pair may sit anywhere on a line (sky130's
    combined models put several there)."""
    out = []
    for m in re.finditer(r"(?im)^[ \t]*\.model[ \t]+(\S+)[ \t]+(\S+)", text):
        lines = text[m.start():].split("\n")
        body = [lines[0]]
        for ln in lines[1:]:
            s = ln.strip()
            if s.startswith("+") or s == "" or s.startswith("*"):
                body.append(ln)
            else:
                break
        if "mos" not in m.group(2).lower():
            continue
        card = "\n".join(body).rstrip()
        set_values = "\n".join(re.split(r"\$|;|//", ln, maxsplit=1)[0]
                               for ln in body if not ln.strip().startswith("*"))
        numbers = []
        for k in ("level", "version"):
            v = re.search(r"(?im)\b%s\s*=\s*(\S+)" % k, set_values)
            token = v.group(1) if v else None
            try:
                numbers.append(float(token) if token is not None else None)
            except ValueError:
                numbers.append(token)
        out.append(MosCard(m.group(1), m.group(2).lower(), numbers[0], numbers[1], card, token))
    return out


def mos_declared_version(card):
    """Numeric BSIM version if its spelling has the expected ngspice selector.

    ngspice 47 (inpdomod.c, levels 49 and 54) chooses the implementation
    from the initial three characters of the version token. Return the raw
    token when that prefix differs from the numeric version's prefix, so
    45e-1 differs from 4.5 while 4.500000e+0 agrees.
    """
    if isinstance(card.version, float) and not card.version_token.startswith(str(card.version)[:3]):
        return card.version_token
    return card.version


def showmod(ng, work, name, header, instances, vdd, spiceinit=None):
    """ngspice's view of the model cards behind `instances`, a sequence of
    (instance name, instance line) pairs simulated together under `header`,
    drains at `vdd` and gates at 0 V. Returns {instance name: (card, device,
    version)}: the card's name as showmod prints it, the device name heading
    its block (BSIM4v5, BSIM4v6, BSIM3v32, ...) and the version value under
    it; None for an instance that resolved to no model. The device is the
    implementation ngspice picked for the card's declared version, bound
    when the card was read: `altermod` cannot change it. `set altshow` gives
    one block per card. A top-level instance is asked for by name; a card
    defined inside a subcircuit body is copied for each instance of it, and
    prints as "x7:..." in `showmod all`, cut to 21 characters, so only that
    prefix is matched."""
    top = [n for n, line in instances if line[:1] in "Mm"]
    script = "".join('echo "@@@ %s"\nshowmod %s : version\n' % (n.lower(), n.lower()) for n in top)
    deck = os.path.join(work, name + ".sp")
    with open(deck, "w") as f:
        f.write("* model cards as ngspice reports them (sanity/common.py)\n%s\nvd d 0 %s\nvg g 0 0\n%s\n"
                ".control\nop\nset altshow\n%s"
                'echo "@@@ all"\nshowmod all : version\n.endc\n.end\n'
                % (header, vdd, "\n".join(line for _, line in instances), script))
    log = ngspice(ng, deck, cwd=work, spiceinit=spiceinit)
    block = re.compile(r"^\s*(\S+) models \([^\n]*\)\n\s*model\s+(\S+)\n\s*version\s+(\S+)", re.M)
    found = {}
    parts = re.split(r"^@@@ (\S+)$", log, flags=re.M)
    for key, text in zip(parts[1::2], parts[2::2]):
        found[key] = [(card, dev, ver) for dev, card, ver in block.findall(text)]
    out = {}
    for inst, line in instances:
        key = inst.lower()
        if line[:1] in "Mm":
            out[inst] = found.get(key, [None])[0]
        else:
            out[inst] = next((b for b in found.get("all", []) if b[0].lower().startswith(key + ":")), None)
    return out


MOS_DECK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decks", "mos_iv.sp")
# The sweeps decks/mos_iv.sp runs, in its order.
MOS_SWEEPS = ("vg_lin", "vg_aux", "vg_sat", "vg_off", "vd_full")


def mos_deck(work, name, header, instance, pol, vdd, vlin, vaux, voff,
             temp, vstep=0.005, vgstart=0.0, imeas="i(vd)", pre="", last=MOS_SWEEPS[-1]):
    """Render decks/mos_iv.sp for one device through its sweep `last` (all
    five by default) and without vg_aux when vaux is None, as
    <work>/<name>.sp writing <work>/<name>.<sweep>. Voltages are given in
    device terms (positive = on for either polarity); pol = -1 for a pFET.
    The deck uses scratch-relative output filenames and runs with cwd=work.
    Returns (deck, output path prefix, the sweeps the deck runs)."""
    out = os.path.join(work, name)
    deck = render(MOS_DECK, work, name, HEADER=header, INSTANCE=instance, PRE=pre,
                  TEMP=temp, OUT=name, IMEAS=imeas, VDD=pol * vdd, VLIN=pol * vlin,
                  VAUX="omitted" if vaux is None else pol * vaux, VOFF=pol * voff, VSTEP=pol * vstep,
                  VGSTART=pol * vgstart)
    run = [s for s in MOS_SWEEPS[:MOS_SWEEPS.index(last) + 1] if s != "vg_aux" or vaux is not None]
    if len(run) < len(MOS_SWEEPS):
        # Only `run` is simulated: every other sweep's alter, dc and wrdata lines are dropped.
        with open(deck) as f:
            lines = f.readlines()
        for s in [s for s in MOS_SWEEPS if s not in run]:
            k = lines.index("wrdata %s.%s %s\n" % (name, s, imeas))
            del lines[k - 2:k + 1]
        with open(deck, "w") as f:
            f.writelines(lines)
    return deck, out, run


def mos_sweeps(ng, work, name, header, instance, pol, vdd, vlin, vaux, voff,
               temp, vstep=0.005, vgstart=0.0, imeas="i(vd)", pre="", spiceinit=None,
               last=MOS_SWEEPS[-1], signed=False):
    """Run decks/mos_iv.sp for one device through its sweep `last` (all five
    by default) and without vg_aux when vaux is None. Voltages are given in
    device terms (positive = on for either polarity); pol = -1 for a pFET.
    Returns {sweep: (V list in device terms, |I| list)} for the sweeps run.
    With signed=True the current keeps its direction instead: it is -pol * the
    default imeas i(vd), positive for a conducting device of either polarity."""
    deck, out, run = mos_deck(work, name, header, instance, pol, vdd, vlin, vaux, voff,
                              temp, vstep, vgstart, imeas, pre, last)
    ngspice(ng, deck, cwd=work, spiceinit=spiceinit)
    if not signed:
        return {s: read_xy("%s.%s" % (out, s), pol) for s in run}
    sweeps = {s: read_xy("%s.%s" % (out, s), pol, signed_y=True) for s in run}
    return {s: (v, [-pol * y for y in i]) for s, (v, i) in sweeps.items()}


def noise_deck(ng, work, models, name, bias, deck):
    """Run a PDK's noise.sp.in template at one bias. `deck` is that PDK's own
    template path; `bias` holds the deck's remaining @KEY@ values (VG, VD, ...).
    VGLO/VGHI are the +-2 mV gate pair the deck finite-differences for gds0.
    Returns the deck's RESULT rows."""
    path = render(deck, work, name, MODELS_DIR=models, NGSPICE=ng,
                  VGLO=bias["VG"] - 0.002, VGHI=bias["VG"] + 0.002, **bias)
    return results(ngspice(ng, path, cwd=work))


WIRE_DECK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decks", "wire_elmore.sp")


def include_path(path):
    """A file path as a deck's .include line reads it. ngspice ends an unquoted
    path at its first space, so an install prefix such as ~/my pdks needs the
    quotes; a path the caller already quoted is returned as it is."""
    return path if path[:1] in "'\"" else '"%s"' % path


def require_wire_w(ng, wire_inc, work):
    """wire.inc gives `w` no default: a ladder instance without it must stop
    ngspice on w_not_given. Aborts the run if one simulates instead, and also
    if it stops for any other reason (an include that did not resolve, say),
    so a guard deck that never reached the width cannot pass as a guard.
    Not a Report row, so the per-PDK check counts are unchanged."""
    deck = os.path.join(work, "wire_no_w.sp")
    with open(deck, "w") as f:
        f.write(".include %s\nvin in 0 1\nX1 in 0 wire l=100u rsh=1 cpl=1e-10\n.op\n.end\n" % include_path(wire_inc))
    p = subprocess.run([ng, "-b", "-n", deck], capture_output=True, text=True, cwd=work)
    log = p.stdout + p.stderr
    missing_width = "Undefined parameter [w_not_given]"
    if p.returncode != 0 and missing_width in log.splitlines():
        return
    if p.returncode == 0 and not re.search(r"^\s*Error", log, re.M):
        raise SystemExit("wire.inc accepted a ladder with no w; it must be a required parameter")
    sys.stderr.write(log)
    raise SystemExit("expected ngspice to fail with '%s' for a ladder with no w (see the log above)" % missing_width)


def elmore(ng, wire_inc, work, nseg, e, rsh, L, W, cpl, rs, cl):
    """Simulated and closed-form Elmore delay of the wire.inc ladder with nseg
    segments (sanity/decks/wire_elmore.sp). `e` holds the ngspice-notation
    strings (l, w, cpl, rs, cl, tstop); rsh, L, W, cpl, rs, cl are the same
    quantities as numbers, from the caller's reference constants. Closed form:
    rs (C + cl) + R (C / 2 + cl), R = rsh L / W, C = cpl L."""
    r = results(ngspice(ng, render(WIRE_DECK, work, "wire_elmore_%d" % nseg, WIRE_INC=include_path(wire_inc),
                                   N=nseg, L=e["l"], W=e["w"], RSH=rsh, CPL=e["cpl"], RS=e["rs"],
                                   CL=e["cl"], TSTOP=e["tstop"])))
    R = rsh * L / W
    C = cpl * L
    return r["elmore"], rs * (C + cl) + R * (C / 2 + cl)


def load_interconnect(ngdir, pdk, extra=()):
    """The installed interconnect table of one PDK, with the existence guard
    every caller needs. `extra` names further required files (a design-rule
    table, an interconnect.inc) that are checked for but not read here.
    Returns (rows, val, num, wire_inc): `rows` the CSV rows in file order,
    `val` them keyed {(layer, quantity): row}, and `num(layer, quantity)` one
    row's value as a float."""
    table = os.path.join(ngdir, "interconnect.csv")
    wire_inc = os.path.join(ngdir, "wire.inc")
    for f in (table, wire_inc) + tuple(extra):
        if not os.path.exists(f):
            raise SystemExit("not found: %s (run bootstrap.sh --pdk %s)" % (f, pdk))
    with open(table) as f:
        rows = list(csv.DictReader(f))
    val = {(r["layer"], r["quantity"]): r for r in rows}
    return rows, val, lambda lay, q: float(val[lay, q]["value"]), wire_inc


def gap_check(rep, data, val, expect):
    """A value appearing where the PDK's sources publish none must come with a
    source added to its reference constants, so a gap turning into a number
    fails here. `expect` is the set of (layer, quantity) the caller's own
    reference constants say are gaps, so no citation moves out of the PDK.
    Records the gaps in `data` and returns them."""
    gaps = {k for k, r in val.items() if r["status"] == "gap"}
    rep.check("unpublished quantities stay explicit gaps (%d)" % len(gaps), "derived",
              float(gaps == set(expect)), 1, 1, "", 1)
    data["interconnect_gaps"] = sorted("%s.%s" % k for k in gaps)
    return gaps


def area_scaling(rep, items, tol, name, unit, scale=1, note="(area scaling; mean %.3g, +-%.0f %%)"):
    """Pelgrom area scaling: sigma * sqrt(A) constant across the simulated
    areas, each within `tol` of their mean (the derived definition documented
    at README.md:278-282). `items` is a sequence of (tag, value), one per
    simulated area; `tol` the fractional sampling allowance (mc_tol at the
    caller's own sample count); `name` a format string with one %s for the
    tag. Emits one derived check per item against mean * (1 - tol) /
    mean * (1 + tol). Every number comes from the caller, so no citation
    moves out of the PDK."""
    vals = [v for _, v in items]
    mean = sum(vals) / len(vals)
    for tag, v in items:
        rep.check(name % tag, "derived", v, mean * (1 - tol), mean * (1 + tol), unit, scale,
                  note % (mean, 100 * tol))


def same_seed(rep, name, a, b, keys, unit="V", scale=1, note="(setseed + reset)"):
    """Same-seed repeatability: two runs at one seed must agree exactly (the
    derived definition documented at README.md:278-282), so the total
    absolute difference over `keys` is checked against the exact [0, 0]
    window (sum starts from 0 and every term is non-negative, so this is the
    same number a hand-summed abs() + abs() gives)."""
    rep.check(name, "derived", sum(abs(a[k] - b[k]) for k in keys), 0, 0, unit, scale, note)


def elmore_ladder(rep, data, ng, wire_inc, work, segments, e, rsh, L, W, cpl, rs, cl, tol):
    """The wire.inc ladder check: require_wire_w, then simulated against
    closed-form Elmore delay at each segment count in `segments`, each within
    the fractional window `tol`. `e` and the numeric quantities are elmore()'s
    arguments, from the caller's reference constants and layer table."""
    require_wire_w(ng, wire_inc, work)
    for n in segments:
        sim, closed = elmore(ng, wire_inc, work, n, e, rsh, L, W, cpl, rs, cl)
        data["wire_elmore_%d" % n] = dict(simulated=sim, closed_form=closed)
        rep.check("wire ladder Elmore delay, %d segment%s" % (n, "" if n == 1 else "s"), "derived", sim,
                  closed * (1 - tol), closed * (1 + tol), "ps", 1e12,
                  "(closed form %.3f ps)" % (closed * 1e12))
