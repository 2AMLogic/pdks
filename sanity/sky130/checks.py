"""SKY130 sanity checks for MOSFETs (core, 5 V, 16 V, 20 V, ESD), vertical BJTs, capacitors, resistors,
mismatch, noise, installed decks and interconnect. The device modules cite
their references and extraction methods. Run via sanity/run.py --pdk sky130.
"""

import math
from collections import Counter
import glob
import os
import re
import tempfile

import bjt_cap
import hv
import power_esd
import reference as ref
from common import (MOS_SWEEPS, Report, area_scaling, at, elmore_ladder, gap_check, load_interconnect, mc_tol,
                    mos_cards, mos_declared_version, mos_sweeps, ngspice, render, results, same_seed, showmod, vt_max_gm)

DECKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "ngspice", "sky130")
# The batched forms of mismatch.sp.in the checks run (mismatch_pairs, mismatch_devices).
BATCHED = os.path.dirname(os.path.abspath(__file__))
# The sweep of decks/mos_iv.sp that each quantity of the binned TT table (reference.ROWS) is read from.
READ_FROM = {"vt": "vg_lin", "idsat": "vg_sat", "ilk": "vg_off"}
# Where the binned and the continuous MOS cards live under a prefix.
SPICE = os.path.join("sky130", "sky130A", "libs.ref", "sky130_fd_pr", "spice")
CONTINUOUS = os.path.join("sky130", "sky130A", "libs.tech", "combined", "continuous", "models_fet")


def batched_deck(ng, work, prefix, spiceinit, half, name, corner, mults, seeds, n, **subs):
    """One ngspice process running mismatch_<half>.sp.in: one run per (mult,
    seed). Returns one dict per run of its RESULT values."""
    deck = render(os.path.join(BATCHED, "mismatch_%s.sp.in" % half), work, name,
                  PDK_DIR=os.path.join(prefix, "sky130", "sky130A"), CORNER=corner,
                  MULTS=" ".join(map(str, mults)), SEEDS=" ".join(map(str, seeds)),
                  RUNS=" ".join(map(str, range(1, len(mults) + 1))),
                  INDICES=" ".join(map(str, range(1, n + 1))), **subs)
    out = [{} for _ in mults]
    for key, value in results(ngspice(ng, deck, cwd=work, spiceinit=spiceinit)).items():
        key, k = key.rsplit("_run", 1)
        out[int(k) - 1][key] = value
    return out


def mismatch_pairs(ng, work, prefix, spiceinit, name, corner, plan, n):
    """n diode-connected offset pairs of every device of ref.MISMATCH_DEVS,
    all in one process. `plan` is one (mult, seed) per run. Returns {device:
    one dict per run} with the pair RESULT names of
    ngspice/sky130/mismatch.sp.in."""
    instances, extract = [], []
    for d, dev in enumerate(ref.MISMATCH_DEVS):
        pol = -1 if dev.startswith("p") else 1
        w, l = ref.MISMATCH_AREAS[dev][0][:2]
        # W and L reach the instance as parameters, as in mismatch.sp.in:
        # 1/0.5 um is a corner of four model bins, and a literal w=1 l=0.5
        # selects a different one, with other mismatch slopes.
        instances.append(".param w%d=%g l%d=%g" % (d, w, d, l))
        for k in range(1, n + 1):
            for i in (1, 2):
                node = "g%d_%d_%d" % (i, d, k)
                instances.append("i%s 0 %s {%d*20u*%g/%g}" % (node, node, pol, w, l))
                instances.append("X%s %s %s 0 0 sky130_fd_pr__%s w={w%d} l={l%d} mult={mdev}" % (node, node, node, dev, d, d))
        extract.append("""  let ds1=0
  let ds2=0
  foreach k @INDICES@
    let dpair=%(pol)d*(v(g1_%(d)d_$k)-v(g2_%(d)d_$k))
    let ds1=ds1+dpair
    let ds2=ds2+dpair*dpair
  end
  let mean_d=ds1/@N@
  let sig_d=sqrt(abs(ds2-ds1*ds1/@N@)/(@N@-1))
  let avt_d=1e3*sig_d*sqrt(%(area)g*$mults[$r])
  echo RESULT %(dev)s__n_pairs_run$r @N@
  echo RESULT %(dev)s__mean_dvgs_V_run$r $&mean_d
  echo RESULT %(dev)s__sigma_dvgs_V_run$r $&sig_d
  echo RESULT %(dev)s__avt_dvgs_mVum_run$r $&avt_d""" % dict(d=d, dev=dev, pol=pol, area=w * l))
    indices = " ".join(map(str, range(1, n + 1)))
    extract = "\n".join(extract).replace("@INDICES@", indices).replace("@N@", str(n))
    runs = batched_deck(ng, work, prefix, spiceinit, "pairs", name, corner, [m for m, _ in plan],
                        [seed for _, seed in plan], n, INSTANCES="\n".join(instances), EXTRACT=extract)
    return {dev: [{key.split("__", 1)[1]: v for key, v in r.items() if key.split("__", 1)[0] == dev} for r in runs]
            for dev in ref.MISMATCH_DEVS}


def mismatch_devices(ng, work, prefix, spiceinit, name, dev, plan, n, corner="tt_mm"):
    """n single devices of `dev` under one swept gate, under library corner
    `corner`, one run per (mult, seed) of `plan`. Returns one dict per run with the single-device RESULT
    names of ngspice/sky130/mismatch.sp.in. Bias and sweep voltages go in as
    device-terms magnitudes plus a polarity, as mos_sweeps does for
    decks/mos_iv.sp. The seeds are offset so that the single devices do not
    repeat the pairs' draws."""
    pol = -1 if dev.startswith("p") else 1
    w, l = ref.MISMATCH_AREAS[dev][0][:2]
    instances = "\n".join("vd%d d%d 0 {vdsn}\nXs%d d%d gs 0 0 sky130_fd_pr__%s w={wdev} l={ldev} mult={mdev}"
                          % (k, k, k, k, dev) for k in range(1, n + 1))
    return batched_deck(ng, work, prefix, spiceinit, "devices", name, corner, [m for m, _ in plan],
                        [seed + ref.MISMATCH_SEED_DEVICES for _, seed in plan], n, INSTANCES=instances,
                        CLASS=ref.MISMATCH_LABEL[dev], W=w, L=l, POL=pol, N=n, VDS=ref.MISMATCH_VDS,
                        VSTOP=pol * ref.MISMATCH_VDD[dev], VSTEP=pol * ref.MISMATCH_VSTEP)


def example_smoke(ng, work, prefix, spiceinit, names, dev="pfet_01v8"):
    """The checks run the batched decks, so run the installed example's
    template (ngspice/sky130/mismatch.sp.in) too, at 2 samples: stop if it
    fails or no longer reports the RESULT names `names`. A pFET takes the
    deck through its sign handling. Not a counted check."""
    w, l, m, seed = ref.MISMATCH_AREAS[dev][0]
    deck = render(os.path.join(DECKS, "mismatch.sp.in"), work, "mm_example", NGSPICE=ng,
                  PDK_DIR=os.path.join(prefix, "sky130", "sky130A"), DEV="sky130_fd_pr__" + dev,
                  CLASS=ref.MISMATCH_LABEL[dev], POL=-1, VDD=ref.MISMATCH_VDD[dev], VDS=ref.MISMATCH_VDS,
                  VSTEP=ref.MISMATCH_VSTEP, CORNER="tt_mm", W=w, L=l, M=m, N=2, SEED=seed)
    got = set(results(ngspice(ng, deck, cwd=work, spiceinit=spiceinit)))
    if got != set(names):
        raise SystemExit("mismatch.sp.in RESULT names differ from the batched decks: %s" % sorted(got ^ set(names)))


def noise_deck(ng, work, prefix, spiceinit, name, dev, bias):
    """One ngspice/sky130/noise.sp.in run for `dev` at `bias` (device-terms
    magnitudes), signed by the deck's POL as mismatch_devices does."""
    pol = -1 if dev.startswith("p") else 1
    deck = render(os.path.join(DECKS, "noise.sp.in"), work, name, PDK_DIR=os.path.join(prefix, "sky130", "sky130A"),
                  NGSPICE=ng, DEV="sky130_fd_pr__" + dev, CLASS=ref.MISMATCH_LABEL[dev], POL=pol,
                  W=bias["W"], L=bias["L"], VG=pol * bias["VG"], VD=pol * bias["VD"],
                  VGLO=pol * bias["VG"] - 0.002, VGHI=pol * bias["VG"] + 0.002)
    return results(ngspice(ng, deck, cwd=work, spiceinit=spiceinit))


def pm3_files(spice):
    """The binned-model files noise_scan reads: every
    *.pm3.spice of libs.ref/sky130_fd_pr/spice but the corner variants."""
    return [f for f in sorted(glob.glob(os.path.join(spice, "*.pm3.spice")))
            if not re.search(r"__(ff|fs|sf|ss|leak|tt_leak)\.pm3", f)]


def noise_scan(prefix):
    """Models in every *.pm3.spice (corner variants excluded) and those lacking
    noise parameters: (files, models, noia == 0 count, models lacking any of
    noia/ntnoi/tnoia, {device: set of numeric ef values or error labels})."""
    spice = os.path.join(prefix, SPICE)
    files = pm3_files(spice)
    models = zero = absent = 0
    ef = {dev: set() for dev in ref.NOISE_DEVS}
    for f in files:
        tt = re.match(r"sky130_fd_pr__(\w+)__tt\.pm3\.spice$", os.path.basename(f))
        dev = tt.group(1) if tt else None
        for b in re.split(r"(?im)^\.model\s+", open(f).read())[1:]:
            if "mos" not in b.split("\n", 1)[0].lower():
                continue
            models += 1
            miss = [k for k in ("noia", "ntnoi", "tnoia") if not re.search(r"(?im)^\+\s*%s\s*=" % k, b)]
            absent += bool(miss)
            m = re.search(r"(?im)^\+\s*noia\s*=\s*([-0-9.e+]+)\s*$", b)
            zero += bool(m) and float(m.group(1)) == 0
            if dev in ef:
                m = re.search(r"(?im)^\+[ \t]*ef[ \t]*=[ \t]*(\S+)", b)
                if m is None:
                    ef[dev].add("missing")
                else:
                    try:
                        ef[dev].add(float(m.group(1)))
                    except ValueError:
                        ef[dev].add("invalid %r" % m.group(1))
    return len(files), models, zero, absent, ef


def model_versions(rep, data, prefix, ng, work, spiceinit):
    """The BSIM4 code version of the pinned MOS cards (reference.MOS_VERSIONS
    and MOS_VERSION_PROBE): every MOS card of the binned-model files and of
    the continuous models is read for level and version, and one instance
    per implementation is simulated under each library and asked with
    showmod. Derived from the pinned files and the pinned simulator; a
    re-pin that changes a version fails here."""
    print("Model cards: declared BSIM version and the implementation ngspice selects (showmod)\n")
    cards = {os.path.basename(f): mos_cards(open(f).read())
             for f in sorted(glob.glob(os.path.join(prefix, SPICE, "*.spice")))}
    groups = Counter((c.level, mos_declared_version(c)) for cs in cards.values() for c in cs)
    for (level, ver), (n, dev) in sorted(ref.MOS_VERSIONS.items()):
        found = groups.get((float(level), float(ver)), 0)
        rep.check("MOS cards at level %g, version %g" % (level, ver), "derived", float(found), n, n, "cards" if n != 1 else "card", 1,
                  "(%s in ngspice)" % dev if found == n else "(expected %d; %s in ngspice)" % (n, dev))
    usual = {(54, 4.5)}
    wrong = sorted("%s: %s (%s/%s)" % (name, c.name, c.level, c.version_token) for name, cs in cards.items()
                   for c in cs if (c.level, mos_declared_version(c)) not in ref.MOS_VERSION_FILES.get(name, usual))
    rep.check("MOS card level/version per file (%d with cards)" % sum(bool(cs) for cs in cards.values()), "derived",
              float(not wrong), 1, 1, "", 1,
              "(every other card at level 54, version 4.5)" if not wrong else "(differ: %s)" % ", ".join(wrong))
    continuous = [c for f in sorted(glob.glob(os.path.join(prefix, CONTINUOUS, "*.spice")))
                  for c in mos_cards(open(f).read())]
    cont = Counter((c.level, mos_declared_version(c)) for c in continuous)
    want = {k: n for k, (n, _) in ref.MOS_VERSIONS_COMBINED.items()}
    found = ", ".join("%d at %s/%s" % (n, k[0], k[1]) for k, n in sorted(cont.items(), key=str))
    wrong = sorted("%s (%s/%s)" % (c.name, c.level, c.version_token) for c in continuous
                   if (c.level, mos_declared_version(c)) != ref.MOS_VERSION_COMBINED_CARDS.get(c.name, (54, 4.5)))
    rep.check("continuous MOS cards' level/version (%d cards)" % len(continuous), "derived",
              float(dict(cont) == want and not wrong), 1, 1, "", 1,
              "(%s; differ: %s)" % (found, ", ".join(wrong)) if wrong else "(%s)" % found)
    libs = os.path.join(prefix, "sky130", "sky130A", "libs.tech")
    for name, lib in (("binned", os.path.join(libs, "ngspice", "sky130.lib.spice")),
                      ("combined", os.path.join(libs, "combined", "sky130.lib.spice"))):
        probe = ref.MOS_VERSION_PROBE[name]
        inst = [("X%d" % k, "X%d d g 0 0 sky130_fd_pr__%s %s" % (k, dev, params))
                for k, (dev, params, _, _) in enumerate(probe, 1)]
        seen = showmod(ng, work, "versions_" + name, '.lib "%s" tt' % lib, inst, ref.VDD, spiceinit)
        got, held_by = {}, {}
        for (x, _), (dev, _, want_dev, want_ver) in zip(inst, probe):
            card, ran, held = seen[x] or (None, None, None)
            held_by[dev] = (ran, held)
            try:
                got[dev] = ran == want_dev and float(held) == want_ver
            except (TypeError, ValueError):
                got[dev] = False
            data["model version %s %s" % (name, dev)] = dict(implementation=ran, version_held=held, card=card)
        for want_dev, want_ver in sorted({(d, v) for _, _, d, v in probe}):
            devs = [dev for dev, _, d, v in probe if (d, v) == (want_dev, want_ver)]
            label = devs[0] if len(devs) == 1 else "%d devices" % len(devs)
            bad = ["%s: %s, version %s" % (dev, *held_by[dev]) for dev in devs if not got[dev]]
            note = "(%s)" % "; ".join(bad) if bad else "(%s, version %g)" % (", ".join(devs), want_ver)
            rep.check("%s %s run%s as %s (showmod)" % (name, label, "s" if len(devs) == 1 else "", want_dev), "derived",
                      float(len(devs) - len(bad)), len(devs), len(devs), "of %d" % len(devs), 1, note)
    print()


def mismatch(rep, data, prefix, ng, work, spiceinit, dev, plan, pairs, off):
    """Pelgrom area scaling, the sigma(Vt) floor and the switch/seed controls
    for one device. `pairs` and `off` are its mismatch_pairs results under
    tt_mm (one per run of `plan`) and tt. Everything is derived: SkyWater publishes no coefficient."""
    label, slopes = ref.MISMATCH_LABEL[dev], ref.MISMATCH_SLOPES[dev]
    print("\nMismatch (Monte Carlo, library corner tt_mm: mc_mm_switch=1), %s, %d pairs per area"
          % (label, ref.MISMATCH_N))
    print("  No published reference exists (reference.py); checks are derived from the model files.")
    print("  Mismatch terms of this device: %s.\n"
          % ", ".join("%s_slope %g" % (k, v) for k, v in sorted(slopes.items())))
    n = ref.MISMATCH_N
    w, l = ref.MISMATCH_AREAS[dev][0][:2]
    singles = mismatch_devices(ng, work, prefix, spiceinit, "mm_%s" % dev, dev, plan, 2 * n)
    *sets, again = [dict(p, **q) for p, q in zip(pairs, singles)]
    runs = []
    for (m, _), r in zip(plan, sets):
        runs.append(("%g/%g x%g" % (w, l, m), r))
        data["mismatch %s %g/%g x%g" % (dev, w, l, m)] = r
        rep.info("sigma(dVgs) %s %g/%g x%g" % (dev, w, l, m), r["sigma_dvgs_V"], "mV", 1e3)
    # Positive controls (reference.py): a deck wired for the wrong polarity, or
    # biased off, reports zero spread, which would satisfy the mc_mm_switch=0
    # check below and the area scaling vacuously. Where the device's vth0
    # slope is 0 (both g5v0d10v5 devices) the floors are liveness bounds
    # instead (MISMATCH_LIVE): only a dead deck, at the deck's own numerical
    # floor, reads below them.
    live = slopes["vth0"] == 0
    dvgs_floor = 2 ** 0.5 * slopes["vth0"] * 1e3
    t = mc_tol(n)
    for (tag, r) in runs:
        note = ("(model vth0_slope is 0: bound is liveness)" if live else
                "(sqrt(2)*vth0_slope %.3f mV um; measured/floor %.2f)" % (dvgs_floor, r["avt_dvgs_mVum"] / dvgs_floor))
        rep.check("AVT(dVgs) floor %s" % tag, "bound", r["avt_dvgs_mVum"], max(dvgs_floor * (1 - t), ref.MISMATCH_LIVE), 1e9,
                  "mV um", 1, note)
    lo, hi = ref.VT_SANITY[dev]
    for (tag, r) in runs:
        rep.check("mean Vt, device terms %s" % tag, "bound", r["mean_vt_V"], lo, hi, "V", 1,
                  "(polarity control; derived span, not a published window)")
    for key, label_s, n_s in (("avt_dvgs_mVum", "AVT(dVgs)", n), ("avt_mVum", "AVT(Vt)", 2 * n), ("abeta_pcum", "ABeta", 2 * n)):
        area_scaling(rep, [(tag, r[key]) for tag, r in runs], mc_tol(n_s), "%s*sqrt(A) %%s" % label_s,
                     "%um" if key == "abeta_pcum" else "mV um")
    vt_floor = slopes["vth0"] * 1e3
    t = mc_tol(2 * n)
    for (tag, r) in runs:
        note = ("(model vth0_slope is 0: bound is liveness)" if live else
                "(model vth0_slope %.3f mV um; measured/slope %.2f)" % (vt_floor, r["avt_mVum"] / vt_floor))
        rep.check("AVT(Vt) floor %s" % tag, "bound", r["avt_mVum"], max(vt_floor * (1 - t), ref.MISMATCH_LIVE), 1e9,
                  "mV um", 1, note)
    rep.info("ABeta vs model toxe_slope", sum(r["abeta_pcum"] for _, r in runs) / len(runs), "%um", 1,
             "(model toxe_slope %.3f %%um; beta ~ 1/tox)" % (slopes["toxe"] * 100))
    # The switch and seed controls use the device's own tabulated geometry.
    dvgs = off["sigma_dvgs_V"]
    voltage_limit = 1e-9
    if dev in ref.MISMATCH_OFF_SINGLES:
        off_singles = mismatch_devices(ng, work, prefix, spiceinit, "mm_off_%s" % dev, dev,
                                       [(1, plan[0][1])], 2 * n, "tt")[0]
        spreads = (
            ("sigma(dVgs)", dvgs, "V", voltage_limit),
            ("sigma(Vt)", off_singles["sigma_vt_V"], "V", voltage_limit),
            ("relative sigma(beta)", off_singles["sigma_beta_rel"], "", 1e-9),
        )
        ok = all(math.isfinite(value) and 0 <= value <= limit for _, value, _, limit in spreads)
        for name, value, unit, limit in spreads:
            rep.info("mismatch off: %s %s" % (name, dev), value, unit, 1, "[0, %g]" % limit)
        rep.check("mismatch off (corner tt): sigma(dVgs, Vt, beta) %s" % dev, "derived", float(ok), 1, 1, "", 1,
                  "(mc_mm_switch=0)")
    else:
        rep.check("mismatch off (corner tt): sigma(dVgs) %s" % dev, "derived", dvgs, 0, voltage_limit, "V", 1,
                  "(mc_mm_switch=0)")
    same_seed(rep, "same seed, same result %s" % dev, sets[0], again, ("sigma_dvgs_V", "sigma_vt_V"))


def mismatches(rep, data, prefix, ng, work, spiceinit):
    """The mismatch checks of every device of ref.MISMATCH_DEVS."""
    # One W/L per device: the areas differ in mult alone (reference.py). The
    # last run repeats the first, for the same-seed control. The pairs of all
    # devices share a process, so they are seeded by the first device's rows.
    mults = [a[2] for a in ref.MISMATCH_AREAS[ref.MISMATCH_DEVS[0]]]
    for areas in ref.MISMATCH_AREAS.values():
        assert [a[2] for a in areas] == mults and all(a[:2] == areas[0][:2] for a in areas)
    seeds = [a[3] for a in ref.MISMATCH_AREAS[ref.MISMATCH_DEVS[0]]]
    plan = list(zip(mults, seeds))
    on = mismatch_pairs(ng, work, prefix, spiceinit, "mm_pairs", "tt_mm", plan + plan[:1], ref.MISMATCH_N)
    off = mismatch_pairs(ng, work, prefix, spiceinit, "mm_pairs_off", "tt", [(1, 1)], 3)
    for dev in ref.MISMATCH_DEVS:
        own = [(a[2], a[3]) for a in ref.MISMATCH_AREAS[dev]]
        mismatch(rep, data, prefix, ng, work, spiceinit, dev, own + own[:1], on[dev], off[dev][0])
    example_smoke(ng, work, prefix, spiceinit, next(v for k, v in data.items() if k.startswith("mismatch ")))


def resistor_deck(ng, work, lib, spiceinit, corner):
    """Every resistor of reference.RES_PRECISION and RES_SHEET in one
    operating point under `corner`: {key: end-to-end resistance in ohm}.
    Resistance is signed, from one terminal's source alone: a negative or
    open resistor does not read as a good one."""
    v = ref.RES_V
    deck, reads = [], {}

    def add(key, device, bulk=None, read_high=False):
        k = len(reads)
        deck.extend(["Vh%d h%d 0 %g" % (k, k, v), "Vl%d l%d 0 0" % (k, k)])
        nodes = "h%d l%d" % (k, k)
        if bulk == "high":
            # A source of its own, so the bulk's current is not read as the
            # resistor's.
            deck.append("Vb%d b%d 0 %g" % (k, k, v))
            nodes += " b%d" % k
        elif bulk is not None:
            nodes += " %s" % bulk
        deck.append(device % (k, nodes))
        # ngspice's i(V) flows from + through the source: a positive resistor
        # gives i < 0 at the driven end and i > 0 at the 0 V end.
        reads[key] = "-i(vh%d)" % k if read_high else "i(vl%d)" % k

    for width, tag, rows in ref.RES_PRECISION:
        for sq in rows:
            add((tag, sq), "X%%d %%s sky130_fd_pr__res_high_po_%s l=%g" % (tag, width * sq), "0")
    size = "w=%g l=%g" % (ref.RES_W, ref.RES_L)
    for row, model, _, _, _, form in ref.RES_SHEET:
        name = "sky130_fd_pr__" + model
        if form == "card":
            add(row, "R%%d %%s %s %s" % (name, size))
        elif form == "poly":
            add(row, "X%%d %%s %s %s" % (name, size))
        elif form == "pw":
            add(row, "X%%d %%s %s w=%g l=%g" % (name, ref.RES_PW_W, ref.RES_L), "0")
        else:
            add(row, "X%%d %%s %s %s" % (name, size), "high" if form == "pd" else "0", form == "pd")
    add("unit", "R%%d %%s sky130_fd_pr__res_generic_m5 w=%g l=%g" % (ref.RES_UNIT_W, ref.RES_UNIT_L))
    text = ["SKY130 resistors, corner " + corner, '.lib "%s" %s' % (lib, corner), ".option temp=%g" % ref.RES_TEMP]
    text += deck + [".control", "op"]
    for k, source in enumerate(reads.values()):
        # Divided below: ngspice stops the whole deck on a zero current.
        text += ["let amps = %s" % source, "echo RESULT r%d $&amps" % k]
    path = os.path.join(work, "resistors_%s.sp" % corner)
    with open(path, "w") as f:
        f.write("\n".join(text + [".endc", ".end"]) + "\n")
    out = results(ngspice(ng, path, cwd=work, spiceinit=spiceinit))
    amps = {key: out.get("r%d" % k, float("nan")) for k, key in enumerate(reads)}
    return {key: v / i if i else float("nan") for key, i in amps.items()}


def resistors(rep, data, ng, work, lib, spiceinit):
    """The published resistor rows at TT, and ll < tt < hh for each
    (reference.py: RES_*)."""
    print("\nResistors, %g C, %g mV (chosen: the tables give no e-test conditions); ll < tt < hh is checked\n"
          % (ref.RES_TEMP, ref.RES_V * 1e3))
    r = {c: resistor_deck(ng, work, lib, spiceinit, c) for c in ref.RES_CORNERS}
    library = "sky130/sky130A/libs.tech/ngspice/sky130.lib.spice"

    def row_checks(row, model, value, nom, lsl, usl, unit, quantity, chosen, **how):
        """`value` is {corner: simulated quantity in `unit`}."""
        data["resistor " + row] = dict(
            model="sky130_fd_pr__" + model, row=row, library=library, quantity=quantity, unit=unit,
            nominal=nom, lsl=lsl, usl=usl, temperature_C=ref.RES_TEMP, bias_V=ref.RES_V,
            chosen=["temperature", "bias", "bulk"] + chosen, limit_corner="tt", values=value, **how)
        name = "%s %s" % (row, model)
        tt = value["tt"]
        note = "(NOM %g, %+.1f %%)" % (nom, 100 * (tt / nom - 1))
        if row in ref.KNOWN_DEVIATIONS:
            rep.known(name, tt, lsl, usl, unit, 1, "%s %s" % (ref.KNOWN_DEVIATIONS[row], note))
            card = ref.RES_DEVIATING_CARD[row]
            rep.check("%s at its TT card value" % row, "derived", tt, card * (1 - ref.RES_CARD_TOL),
                      card * (1 + ref.RES_CARD_TOL), unit, 1, "(card %g)" % card)
        else:
            rep.check(name, "published", tt, lsl, usl, unit, 1, note)
        ordered = 0 < value["ll"] < value["tt"] < value["hh"] < math.inf
        rep.check("%s R(ll) < R(tt) < R(hh)" % row, "derived", float(ordered), 1, 1, "", 1,
                  "(%s %s)" % (", ".join("%.4g" % value[c] for c in ref.RES_CORNERS), unit))

    for width, tag, rows in ref.RES_PRECISION:
        for sq, (nom, lsl, usl) in rows.items():
            row = "RP%sX%sSQ" % (("%.2f" % width).replace(".", "P"), "P5" if sq == 0.5 else "%d" % sq)
            row_checks(row, "res_high_po_" + tag, {c: r[c][(tag, sq)] for c in r}, nom, lsl, usl, "ohm",
                       "end-to-end resistance", [], table_width_um=width, l_um=width * sq, bulk="0 V",
                       extraction="V/I between r0 and r1 (end/contact resistance included)")
    for row, model, nom, lsl, usl, form in ref.RES_SHEET:
        w = ref.RES_PW_W if form == "pw" else ref.RES_W
        bulk = {"nd": "0 V", "pd": "driven end", "pw": "0 V"}.get(form, "none")
        row_checks(row, model, {c: r[c][row] * w / ref.RES_L for c in r}, nom, lsl, usl, "ohm/sq",
                   "sheet resistance", ["geometry"], w_um=w, l_um=ref.RES_L, bulk=bulk,
                   extraction="(V/I) x drawn W / drawn L")
    w, dw = ref.RES_UNIT_W, ref.RES_M5_DW
    ratio = (r["tt"]["unit"] * w / ref.RES_UNIT_L) / (r["tt"]["RSM5"] * ref.RES_W / ref.RES_L)
    want = (w / (w - dw)) / (ref.RES_W / (ref.RES_W - dw))
    rep.check("sizes in um: met5 %g um / %g um wide Rsh" % (w, ref.RES_W), "derived", ratio,
              want * (1 - ref.RES_UNIT_TOL), want * (1 + ref.RES_UNIT_TOL), "", 1, "(card m5_dw: %.4f)" % want)


def installed_decks_rendered(rep, ngdir):
    """Report any @PLACEHOLDER@ left in the installed decks (issue #70).

    bootstrap's render() now fails the run itself on an unfilled placeholder
    (issue #79), so this is a backstop on the installed artifact rather than
    the only guard: it checks what is on disk, so it still covers a deck that
    reached <ngdir> by some path other than render()."""
    left = {}
    for f in sorted(glob.glob(os.path.join(ngdir, "*.sp"))):
        m = re.findall(r"@[A-Z_0-9]+@", open(f).read())
        if m:
            left[os.path.basename(f)] = sorted(set(m))
    rep.check("installed decks have no unrendered @PLACEHOLDER@", "derived", float(len(left)), 0, 0, "", 1,
              "(%s)" % ("; ".join("%s: %s" % (k, " ".join(v)) for k, v in left.items()) if left
                        else "checked %d deck(s)" % len(glob.glob(os.path.join(ngdir, "*.sp")))))


def noise(rep, data, prefix, ng, work, spiceinit, dev):
    """Thermal, Nyquist and flicker noise of one 1.8 V device at 7/8 um, and
    its 7/0.15 um thermal gamma (information). Everything is derived from the
    model card or from physics: SkyWater publishes no noise level."""
    tag, card, b = ref.NOISE_TAG[dev], ref.NOISE_CARD[dev], ref.NOISE_BIAS[dev]
    print("\nNoise, %s %g/%g um, Vg %g V, Vd %g V in device terms (ngspice .noise, 27 C); card: ef %g, rnoia %g, rnoib %g\n"
          % (ref.MISMATCH_LABEL[dev], b["W"], b["L"], b["VG"], b["VD"], card["ef"], card["rnoia"], card["rnoib"]))
    r = noise_deck(ng, work, prefix, spiceinit, "noise_long_" + dev, dev, b)
    data["noise long " + dev] = r
    lo, hi = ref.GAMMA_LONG
    name = "%s thermal gamma (4kT*gamma*gm) 7/8" % tag
    if (dev, "gamma") in ref.NOISE_KNOWN:
        rep.known(name, r["gamma_thermal"], lo, hi, "", 1, ref.NOISE_KNOWN[(dev, "gamma")])
    else:
        rep.check(name, "derived", r["gamma_thermal"], lo, hi, "", 1,
                  "(long-channel theory; card rnoia %g, rnoib %g)" % (card["rnoia"], card["rnoib"]))
    lo, hi = ref.NYQUIST
    name = "%s Nyquist S_id/(4kT*gds) at Vds=0" % tag
    if (dev, "nyquist") in ref.NOISE_KNOWN:
        rep.known(name, r["nyquist_ratio"], lo, hi, "", 1, ref.NOISE_KNOWN[(dev, "nyquist")])
    else:
        rep.check(name, "derived", r["nyquist_ratio"], lo, hi, "", 1, "(card rnoib %g)" % card["rnoib"])
    sl = r["flicker_slope"]
    rep.check("%s flicker slope 1..100 Hz = -ef" % tag, "derived", sl, -card["ef"] - ref.FLICKER_SLOPE_TOL,
              -card["ef"] + ref.FLICKER_SLOPE_TOL, "", 1, "(model ef %.2f)" % card["ef"])
    rep.info("%s flicker level at 1 Hz (input, V^2/Hz)" % tag, r["sv_flicker_1Hz_V2"], "V2/Hz", 1,
             "(no published value: gap)")
    sb = ref.NOISE_BIAS_SHORT[dev]
    short = noise_deck(ng, work, prefix, spiceinit, "noise_short_" + dev, dev, sb)
    data["noise short " + dev] = short
    rep.info("%s thermal gamma %g/%g" % (tag, sb["W"], sb["L"]), short["gamma_thermal"], "", 1,
             "(information; no long-channel claim)")


def mismatch_and_noise(rep, data, prefix, ng, work, spiceinit):
    mismatches(rep, data, prefix, ng, work, spiceinit)

    for dev in ref.NOISE_DEVS:
        noise(rep, data, prefix, ng, work, spiceinit, dev)

    nf, nm, zero, absent, ef = noise_scan(prefix)
    rep.check("noise scan: models with noia = 0", "bound", zero, 0, 0, "", 1, "(%d models in %d files)" % (nm, nf))
    rep.check("noise scan: models missing noia/ntnoi/tnoia", "derived", absent, ref.NOISE_ABSENT_MODELS, ref.NOISE_ABSENT_MODELS, "", 1,
              "(listed in reference.NOISE_ABSENT)")
    for dev in ref.NOISE_DEVS:
        vals = ef[dev]
        cited = ref.NOISE_CARD[dev]["ef"]
        same = float(vals == {cited})
        rep.check("noise scan: %s ef in every bin" % dev, "derived", same, 1, 1, "", 1,
                  "(value %s; card %g)" % (", ".join(sorted(map(str, vals))) or "no TT bins", cited))
    rep.check("noise scan: model counts", "derived", float(nm), ref.NOISE_SCAN_MODELS, ref.NOISE_SCAN_MODELS, "", 1)
    print("\nGaps (not estimated):")
    for g in ref.GAPS:
        print("  - " + g)


def interconnect(rep, ngdir, ng, work, data):
    _, val, num, wire_inc = load_interconnect(ngdir, "sky130")
    print("\nInterconnect: layer table vs [SKYR], [SKYRES], [SKYC] (reference.py)\n")
    for lay, (w, s) in ref.METALS.items():
        rep.check("%s width" % lay, "published", num(lay, "width_min"), w, w, "nm", 1)
        rep.check("%s spacing" % lay, "published", num(lay, "spacing_min"), s, s, "nm", 1)
        rep.check("%s pitch = width + spacing" % lay, "derived", num(lay, "pitch"), w + s, w + s, "nm", 1)
        rs = ref.RSHEET[lay]
        rep.check("%s sheet resistance" % lay, "published", num(lay, "rsheet"), rs, rs, "ohm/sq", 1)
    for lay, (w, s) in ref.CUTS.items():
        rep.check("%s width" % lay, "published", num(lay, "width_min"), w, w, "nm", 1)
        rep.check("%s spacing" % lay, "published", num(lay, "spacing_min"), s, s, "nm", 1)
    order = [num(l, "rsheet") for l in ("li1", "met1", "met3", "met5")]
    rep.check("sheet resistance li1 > met1 > met3 > met5", "derived", float(order == sorted(order, reverse=True)
              and len(set(order)) == 4), 1, 1, "", 1)
    for name, mat, pre in (("parallel-plate", ref.CAP_AREA, "c_area_to_"), ("fringe up", ref.CAP_FRINGE_UP, "c_fringe_up_to_"),
                           ("fringe down", ref.CAP_FRINGE_DOWN, "c_fringe_down_to_")):
        same = all(abs(num(a, pre + b) - float(v)) < 1e-9 for (a, b), v in mat.items())
        rep.check("%s capacitance table, %d entries" % (name, len(mat)), "published", float(same), 1, 1, "", 1)
    # Derived physics: the coupling to a farther layer is smaller (parallel
    # plate falls as 1/d, fringe as the field shields).
    layers = ["li1", "met1", "met2", "met3", "met4", "met5"]
    for pre, label in (("c_area_to_", "parallel-plate"), ("c_fringe_up_to_", "fringe-up")):
        mono = True
        for i, lo in enumerate(layers[:-2]):
            c = [num(lo, pre + up) for up in layers[i + 1:]]
            mono &= all(a > b for a, b in zip(c, c[1:]))
        rep.check("%s capacitance falls with separation" % label, "derived", float(mono), 1, 1, "", 1)
    expect = {(m, q) for m in ref.METALS for q in ref.GAP_QUANTITIES} | {(v, q) for v in ref.CUTS for q in ref.GAP_CUT_QUANTITIES}
    gap_check(rep, data, val, expect)
    print()
    lay = ref.ELMORE_LAYER
    rsh, w = num(lay, "rsheet"), num(lay, "width_min") * 1e-9
    elmore_ladder(rep, data, ng, wire_inc, work, ref.ELMORE_SEGMENTS, dict(ref.ELMORE, w=w), rsh,
                  ref.ELMORE_L, w, ref.ELMORE_CPL, ref.ELMORE_RS, ref.ELMORE_CL, ref.ELMORE_TOL)
    print()


def last_sweep(key):
    """The latest deck sweep a row of the binned TT table reads for this
    (device, W, L). The rows that share them run one deck, so it stops after
    the last trace any of them needs."""
    return max((READ_FROM[qty] for _, dev, w, l, qty, *_ in ref.ROWS if (dev, w, l) == key), key=MOS_SWEEPS.index)


def run(prefix, ng):
    lib = os.path.join(prefix, "sky130", "sky130A", "libs.tech", "ngspice", "sky130.lib.spice")
    if not os.path.exists(lib):
        raise SystemExit("not found: %s (run bootstrap.sh --pdk sky130)" % lib)
    # Simulate under the settings bootstrap installs (ngspice/ADAPTATIONS.md)
    # rather than a second copy of them here, as sanity/ihp_spec.py does. The
    # file's leading * lines are ngspice comments and are inert.
    init = os.path.join(prefix, "sky130", "ngspice", "spiceinit")
    if not os.path.exists(init):
        raise SystemExit("not found: %s (run bootstrap.sh --pdk sky130)" % init)
    with open(init) as f:
        spiceinit = f.read()
    header = '.lib "%s" tt' % lib
    rep, data = Report(), {}
    print("SKY130 TT, %d C, VDD %.1f V. Sources and definitions: sanity/sky130/reference.py\n" % (ref.TEMP, ref.VDD))
    sweeps = {}
    with tempfile.TemporaryDirectory(prefix="sky130-sanity-") as work:
        model_versions(rep, data, prefix, ng, work, spiceinit)
        for name, dev, w, l, qty, lo, hi, tt in ref.ROWS:
            key = (dev, w, l)
            if key not in sweeps:
                pol = -1 if dev.startswith("p") else 1
                inst = "X1 d g s 0 sky130_fd_pr__%s w=%g l=%g" % (dev, w, l)
                tag = "%s_%g_%g" % (dev, w, l)
                sweeps[key] = mos_sweeps(ng, work, tag.replace(".", "p"), header, inst, pol, ref.VDD,
                                         0.05, None, ref.VDD, ref.TEMP, imeas="i(vs)", spiceinit=spiceinit,
                                         last=last_sweep(key))
            sw = sweeps[key]
            label = "%s %s %g/%g" % (name, dev, w, l)
            if qty == "vt":
                v = vt_max_gm(*sw["vg_lin"], 0.05)
                if name in ref.KNOWN_DEVIATIONS:
                    rep.known(label + " Vt", v, lo, hi, "V", 1, ref.KNOWN_DEVIATIONS[name])
                else:
                    rep.check(label + " Vt", "published", v, lo, hi, "V", 1, "(TT column %.3f)" % tt)
            elif qty == "idsat":
                v = at(*sw["vg_sat"], ref.VDD)
                rep.check(label + " Idsat", "published", v, lo, hi, "mA", 1e3,
                          "(TT column %.3f mA, %+.1f %%)" % (tt * 1e3, 100 * (v / tt - 1)))
            else:
                v = math.log10(at(*sw["vg_off"], 0.0))
                rep.check(label + " Ioff", "bound", v, -99, hi, "log A", 1)
            data[name] = v

        print("\nContinuous models (libs.tech/combined) vs the tables' TT column\n")
        clib = os.path.join(prefix, "sky130", "sky130A", "libs.tech", "combined", "sky130.lib.spice")
        for name, dev, tt in ref.COMBINED_IDSAT:
            pol = -1 if dev.startswith("p") else 1
            sw = mos_sweeps(ng, work, "%s_combined" % dev, '.lib "%s" tt' % clib,
                            "X1 d g s 0 sky130_fd_pr__%s w=7 l=0.15" % dev, pol, ref.VDD, 0.05, None,
                            ref.VDD, ref.TEMP, imeas="i(vs)", spiceinit=spiceinit, last="vg_sat")
            v = at(*sw["vg_sat"], ref.VDD)
            data[name + " combined"] = v
            rep.check("%s %s Idsat (continuous)" % (name, dev), "published", v,
                      tt * (1 - ref.COMBINED_TOL), tt * (1 + ref.COMBINED_TOL), "mA", 1e3,
                      "(TT column %.3f mA, %+.1f %%)" % (tt * 1e3, 100 * (v / tt - 1)))

        print("\nCorners, relative to TT (7/0.15 devices)\n")
        corner_values = {}
        for corner in ("ff", "ss", "fs", "sf"):
            for dev in ("nfet_01v8", "pfet_01v8"):
                pol = -1 if dev.startswith("p") else 1
                sw = mos_sweeps(ng, work, "%s_%s_corner" % (dev, corner), '.lib "%s" %s' % (lib, corner),
                                "X1 d g s 0 sky130_fd_pr__%s w=7 l=0.15" % dev, pol, ref.VDD, 0.05, None,
                                ref.VDD, ref.TEMP, imeas="i(vs)", spiceinit=spiceinit, last="vg_sat")
                corner_values[(dev, corner)] = dict(vt=vt_max_gm(*sw["vg_lin"], 0.05), idsat=at(*sw["vg_sat"], ref.VDD))
        t = ref.CORNER_TOL
        for name, dev, qty, tt, corners in ref.CORNER_ROWS:
            sim_tt = data[name]  # Binned TT measurement from the device table.
            for corner, val in corners.items():
                sim_c = corner_values[(dev, corner)][qty]
                if qty == "idsat":
                    v, want, lo, hi, unit = sim_c / sim_tt, val / tt, val / tt * (1 - t[qty]), val / tt * (1 + t[qty]), "x TT"
                else:
                    v, want, unit = sim_c - sim_tt, val - tt, "V vs TT"
                    lo, hi = want - t[qty], want + t[qty]
                label = "%s %s %s" % (name, corner, "Idsat/TT" if qty == "idsat" else "Vt-TT")
                data[label] = v
                if (name, corner) in ref.KNOWN_DEVIATIONS:
                    rep.known(label, v, lo, hi, unit, 1, ref.KNOWN_DEVIATIONS[(name, corner)])
                else:
                    rep.check(label, "published", v, lo, hi, unit, 1, "(table %+.3f)" % want if qty == "vt" else "(table %.3f)" % want)
        resistors(rep, data, ng, work, lib, spiceinit)
        hv.run(rep, data, lib, ng, work, spiceinit)
        power_esd.run(rep, data, lib, ng, work, spiceinit)
        bjt_cap.run(rep, data, lib, os.path.join(prefix, SPICE), ng, work, spiceinit)
        print("")
        mismatch_and_noise(rep, data, prefix, ng, work, spiceinit)
        ngdir = os.path.join(prefix, "sky130", "ngspice")
        print("\nInstalled examples\n")
        installed_decks_rendered(rep, ngdir)
        interconnect(rep, ngdir, ng, work, data)
    return rep.summary(), data, rep.rows
