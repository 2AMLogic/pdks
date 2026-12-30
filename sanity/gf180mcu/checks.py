"""GF180MCU sanity checks: Idsat and Vth0 against GF's EP targets, Ioff and
subthreshold slope against the electrical spec limits; the 5 V and SAB
MOSFETs, the native nFET's gated-off leakage and the 3 kohm/sq poly resistor
against theirs; the 10 V asymmetric
LDMOS and the Schottky diode against theirs. Sources, extraction
definitions and tolerances: reference.py. Run via sanity/run.py --pdk gf180mcu.
"""

import math
import os
import re
import statistics
import tempfile

import reference as ref
from common import (Report, area_scaling, at, elmore_ladder, gap_check, load_interconnect, mc_tol, mos_cards, mos_declared_version,
                    mos_sweeps, ngspice, noise_deck, read_xy, render, results, same_seed, showmod, ss_min, tc_fit,
                    vt_cc, vt_max_gm)

DECKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "ngspice", "gf180mcu")
LOCAL_DECKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decks")
PASSIVE_DECK = os.path.join(LOCAL_DECKS, "passive_t.sp")
BSIM46_DECK = os.path.join(LOCAL_DECKS, "bsim46.sp")
LDMOS_DECK = os.path.join(LOCAL_DECKS, "ldmos.sp")
SC_DECK = os.path.join(LOCAL_DECKS, "sc_diode.sp")
NOISE_DECK = os.path.join(DECKS, "noise.sp.in")


def hv_check(rep, name, kind, value, lo, hi, unit, note="", table=None):
    """A row with a windowed known deviation: the LDMOS / Schottky checks and,
    with table=reference.MOS_KNOWN, those of issue #252. It is a known
    deviation only while the value is outside the published limits and inside
    the window recorded for it (reference.HV_KNOWN by default); anything else,
    a value on a limit or NaN included, is checked against the published
    limits."""
    window, reason = (ref.HV_KNOWN if table is None else table).get(name, (None, None))
    if window is not None and window[0] <= value <= window[1] and not lo <= value <= hi:
        rep.known(name, value, lo, hi, unit, 1, reason)
    else:
        rep.check(name, kind, value, lo, hi, unit, 1, note)


def at_bias(xs, ys, x):
    """common.at() for a point the sweep covers, NaN otherwise: at() returns
    the end sample for a bias past the sweep."""
    if not xs or not xs[0] - 1e-9 <= x <= xs[-1] + 1e-9:
        return float("nan")
    return at(xs, ys, x)


def ordering(values, rising):
    """1 if values are strictly in the expected order, 0 if strictly in the
    opposite one, NaN if neither or if one is unavailable."""
    a, b, c = values if rising else values[::-1]
    if a < b < c:
        return 1.0
    return 0.0 if a > b > c else float("nan")


def ldmos_sweeps(prefix, pol):
    """The sweeps decks/ldmos.sp wrote: gate voltage in device terms, drain
    supply current i(vd) with its sign."""
    return {s: read_xy("%s.%s" % (prefix, s), pol, signed_y=True)
            for s in ("vg_lin", "vg_idlin", "vg_sat", "vg_off")}


def ldmos_metrics(sweeps, pol):
    """Signed Idsat (uA/um), Vtlin (V), Idlin (uA/um) and Ioff magnitude
    (pA/um) from ldmos_sweeps(). The drain current is -i(vd). Vtlin and Ioff
    are defined on |Id|. NaN where a sweep does not cover the bias or never
    reaches the threshold current."""
    p = ref.LDMOS
    vg_lin, i_lin = sweeps["vg_lin"]
    return dict(idsat_uA_um=-at_bias(*sweeps["vg_sat"], p["vg"]) / p["w"] * 1e6,
                vtlin_V=pol * vt_cc(vg_lin, [abs(i) for i in i_lin], ref.LDMOS_ICC),
                idlin_uA_um=-at_bias(*sweeps["vg_idlin"], p["vg"]) / p["w"] * 1e6,
                ioff_pA_um=abs(at_bias(*sweeps["vg_off"], 0.0)) / p["w"] * 1e12)


def ldmos_report(rep, dev, corners):
    """Check one device's metrics, {GF corner: ldmos_metrics}."""
    pol = -1 if dev.startswith("p") else 1
    for corner, m in corners.items():
        idsat, vt = ref.LDMOS_TARGETS[dev][corner]
        t = ref.TOL
        name = "%s %s " % (dev, corner)
        lo, hi = sorted((idsat * (1 - t["idsat"]), idsat * (1 + t["idsat"])))
        hv_check(rep, name + "Idsat", "published", m["idsat_uA_um"], lo, hi, "uA/um")
        hv_check(rep, name + "Vtlin", "published", m["vtlin_V"], vt - t["vth0"], vt + t["vth0"], "V")
        hv_check(rep, name + "Idlin", "bound", m["idlin_uA_um"], *ref.LDMOS_IDLIN[dev], "uA/um")
        hv_check(rep, name + "Ioff", "bound", m["ioff_pA_um"], 0, ref.LDMOS_IOFF_MAX, "pA/um")
    order = [corners[c] for c in ("slow", "typical", "fast")]
    idsat = [abs(m["idsat_uA_um"]) for m in order]
    vt = [abs(m["vtlin_V"]) for m in order]
    hv_check(rep, dev + " |Idsat| rises slow to fast", "derived", ordering(idsat, True), 1, 1, "")
    # The order GF's table prints: |Vtlin| falls (nFET) or rises (pFET).
    hv_check(rep, "%s |Vtlin| %s slow to fast" % (dev, "falls" if pol > 0 else "rises"), "derived",
             ordering(vt, pol < 0), 1, 1, "")


def ldmos_checks(rep, data, models, ng, work):
    print("10 V asymmetric LDMOS, 25/0.6 um, nf=1: [HVMRG] targets and [HVEPS] limits\n")
    p = ref.LDMOS
    for dev in ref.LDMOS_TARGETS:
        pol = -1 if dev.startswith("p") else 1
        corners = {}
        for corner, section in ref.LDMOS_SECTIONS.items():
            name = "%s_%s" % (dev, section)
            deck = render(LDMOS_DECK, work, name, MODELS=models, CORNER=section, TEMP=ref.TEMP, DEV=dev,
                          W=p["w"], L=p["l"], VLIN=pol * p["vlin"], VIDLIN=pol * p["vidlin"], VSAT=pol * p["vsat"],
                          VOFF=pol * p["voff"], VG=pol * p["vg"], VSTEP=pol * p["vstep"], OUT=name)
            ngspice(ng, deck, cwd=work)
            sweeps = ldmos_sweeps(os.path.join(work, name), pol)
            corners[corner] = data["%s_%s" % (dev, section)] = ldmos_metrics(sweeps, pol)
        ldmos_report(rep, dev, corners)
        print()


def diode_metrics(vs, currents):
    """Von (V), BV (V, magnitude) and leakage (nA/um^2) of the Schottky diode
    from an ascending anode-voltage sweep and the signed anode current at each
    point, normalised to reference.SC_AREA. Current must flow into the anode
    under forward bias and out of it under reverse bias. NaN where the sweep
    does not cover the bias or a current is never reached; a leakage of the
    wrong direction is negative."""
    b = ref.SC_BIAS
    area = ref.SC_AREA
    fwd_v = [v for v in vs if v >= 0]
    fwd_i = [i for v, i in zip(vs, currents) if v >= 0]
    rev_v = [-v for v in vs[::-1] if v <= 0]
    rev_i = [-i for v, i in zip(vs[::-1], currents[::-1]) if v <= 0]
    # vt_cc interpolates in log(I): floor the zero-bias and wrong-way samples.
    reach = lambda v, i, j: vt_cc(v, [max(x, 1e-30) for x in i], j * area * 1e-6)  # noqa: E731
    return dict(von_V=reach(fwd_v, fwd_i, b["von_uA_um2"]),
                bv_V=reach(rev_v, rev_i, b["bv_uA_um2"]),
                i_leak_nA_um2=at_bias(rev_v, rev_i, b["vleak"]) / area * 1e9)


def diode_sweep(path):
    """Anode voltage and anode current, -i(va), from decks/sc_diode.sp."""
    vs, supply = read_xy(path, 1, signed_y=True)
    return vs, [-i for i in supply]


def wl_ratio(one, many):
    """Ratio of two reverse currents; NaN unless both flow out of the anode."""
    return many / one if one < 0 and many < 0 else float("nan")


def diode_report(rep, corner, m):
    name = "sc_diode %s " % corner
    hv_check(rep, name + "Von", "bound", m["von_V"], *ref.SC_VON, "V")
    hv_check(rep, name + "BV", "bound", m["bv_V"], ref.SC_BV_MIN, math.inf, "V")
    hv_check(rep, name + "I_leak", "bound", m["i_leak_nA_um2"], 0, ref.SC_LEAK_MAX, "nA/um2")
    if corner == "typical":
        for key, field, label, unit in (("von", "von_V", "Von", "V"), ("bv", "bv_V", "BV", "V"),
                                        ("leak", "i_leak_nA_um2", "I_leak", "nA/um2")):
            target, tol = ref.SC_TYP[key]
            hv_check(rep, name + label + " vs typ", "published", m[field], target - tol, target + tol, unit)


def diode_checks(rep, data, models, ng, work):
    print("Schottky diode sc_diode, 0.62/20 um, m=4: [SCEP]\n")
    d, sw = ref.SC_DIODE, ref.SC_SWEEP
    geometry = "area=%.6gp pj=%.6gu" % (d["w"] * d["l"], 2 * (d["w"] + d["l"]))
    for corner, section in ref.SC_SECTIONS.items():
        deck = render(SC_DECK, work, section, MODELS=models, CORNER=section, TEMP=ref.TEMP,
                      INSTANCE="D1 a 0 sc_diode %s m=%d" % (geometry, d["m"]),
                      SWEEP="%g %g %g" % (sw["start"], sw["stop"], sw["step"]), OUT=section)
        ngspice(ng, deck, cwd=work)
        m = diode_metrics(*diode_sweep(os.path.join(work, section + ".iv")))
        data["sc_diode_" + section] = m
        diode_report(rep, corner, m)
    # The w/l form of the instance: m parallel devices must draw m times one.
    currents = []
    for mult in (1, d["m"]):
        name = "sc_wl_m%d" % mult
        deck = render(SC_DECK, work, name, MODELS=models, CORNER=ref.SC_SECTIONS["typical"], TEMP=ref.TEMP,
                      INSTANCE="D1 a 0 sc_diode w=%gu l=%gu m=%d" % (d["w"], d["l"], mult),
                      SWEEP="%g %g 1" % (-ref.SC_BIAS["vleak"], -ref.SC_BIAS["vleak"]), OUT=name)
        ngspice(ng, deck, cwd=work)
        vs, i = diode_sweep(os.path.join(work, name + ".iv"))
        currents.append(at_bias(vs, i, -ref.SC_BIAS["vleak"]))
    ratio = wl_ratio(*currents)
    data["sc_diode_wl_m_ratio"] = ratio
    hv_check(rep, "sc_diode w/l instance: current ratio m=4 / m=1", "derived", ratio, 0.99 * d["m"], 1.01 * d["m"], "")
    print()


def model_declarations(rep, data, models, library, versions):
    """Check the MOS families and declarations in one library. Keep the cards
    themselves for the forced-version sweep."""
    with open(os.path.join(models, library)) as f:
        cards = mos_cards(f.read())
    families = {}
    for card in cards:
        family = card[0].split(".", 1)[0]
        families.setdefault(family, []).append(card)

    unexpected = sorted(card[0] for fam in families.keys() - versions.keys() for card in families[fam])
    inventory = library + " unexpected MOS cards"
    data[inventory] = unexpected
    rep.check(inventory, "derived", len(unexpected), 0, 0, "cards", 1, ", ".join(unexpected))

    for fam, (ver, n, _) in versions.items():
        mine = families.get(fam, [])
        found = sorted({(c.level, c.version_token) for c in mine}, key=str)
        declared = sorted({mos_declared_version(c) for c in mine}, key=str)
        tokens = sorted({c.version_token for c in mine}, key=str)
        data["model version " + fam] = dict(cards=len(mine), declared=declared[0] if len(declared) == 1 else declared,
                                          version_tokens=tokens)
        wrong = sorted({"%s (%s/%s)" % (c.name, c.level, c.version_token) for c in mine
                        if (c.level, mos_declared_version(c)) != (ref.MOS_LEVEL, ver)})
        ok = len(mine) == n and not wrong
        note = ("(%d cards, all level %g)" % (n, ref.MOS_LEVEL) if ok else
                "(found %d cards, level/version %s; differ: %s)" %
                (len(mine), ", ".join("%s/%s" % f for f in found) or "none", ", ".join(wrong) or "none"))
        rep.check("%s cards declare version %g" % (fam, ver), "derived", float(ok), 1, 1, "", 1, note)
    return cards


def model_versions(rep, data, ng, work, models, header):
    """The BSIM4 code version of the pinned MOS cards, as the cards declare
    it and as ngspice runs them (reference.MOS_VERSIONS and MOS_ASYM_VERSIONS):
    read sm141064.spice and smbb000149.spice, then probe one device per family
    under each library's typical section with showmod. Derived from the pinned
    files and simulator; a re-pin that changes a version fails here. Returns
    the sm141064.spice cards, for bsim46_shift."""
    print("Model cards: declared BSIM4 version and the implementation ngspice selects (showmod)\n")
    asym_versions = {subckt + "_core": spec for subckt, spec in ref.MOS_ASYM_VERSIONS.items()}
    cards = model_declarations(rep, data, models, "sm141064.spice", ref.MOS_VERSIONS)
    model_declarations(rep, data, models, "smbb000149.spice", asym_versions)
    inst = [("M%d" % k, "M%d d g 0 0 %s w=%gu l=%gu" % (k, fam, ref.DEVICES[fam]["w"], ref.DEVICES[fam]["l"]))
            for k, fam in enumerate(ref.MOS_VERSIONS, 1)]
    seen = showmod(ng, work, "versions", header, inst, 6.0)
    asym_inst = [("X%d" % k, "X%d d g 0 0 %s w=25u l=0.6u" % (k, subckt))
                 for k, subckt in enumerate(ref.MOS_ASYM_VERSIONS, 1)]
    asym_header = '.include "%s/design.spice"\n.lib "%s/smbb000149.spice" typical' % (models, models)
    seen.update(showmod(ng, work, "versions_asym", asym_header, asym_inst, 0.0))
    versions = {**ref.MOS_VERSIONS, **asym_versions}
    for (name, _), (fam, (ver, _, dev)) in zip(inst + asym_inst, versions.items()):
        card, ran, held = seen[name] or (None, None, None)
        try:
            ok = ran == dev and float(held) == ver
        except (TypeError, ValueError):
            ok = False
        data["model version " + fam].update(implementation=ran, version_held=held, card=card)
        rep.check("%s runs as %s (showmod)" % (fam, dev), "derived", float(ok), 1, 1, "", 1,
                  "(card %s, version %s)" % (card, held) if ok else "(showmod: card %s, %s, version %s)" % (card, ran, held))
    print()
    return cards


def bsim46_shift(rep, data, ng, work, models, header, cards):
    """The known deviation of the nfet_06v0 card (reference.py, BSIM46): the
    pinned card against a copy of itself at version 4.6, gate-swept side by
    side. The copy is the card the pinned device selects at that size, which
    showmod names, with its model renamed and the one field changed; it is
    written into the run directory and simulated beside the original. The
    relative current difference is upstream's engine metric, and the gate
    shifts are read at the current levels of their table. `cards` is what
    model_versions read from sm141064.spice."""
    b = ref.BSIM46
    size = "w=%gu l=%gu" % (b["w"], b["l"])
    stock, forced_dev = "nfet_06v0 %s" % size, "nfet_06v0_v46 %s" % size
    both = [("M1", "M1 d g 0 0 " + stock), ("M2", "M2 d g 0 0 " + forced_dev)]
    card = showmod(ng, work, "bsim46_card", header, both[:1], b["vds"])["M1"][0]
    text = next(c[4] for c in cards if c[0] == card)
    text = re.sub(r"(?im)^([ \t]*\.model\s+)%s\s+(\S+)" % re.escape(card), r"\1nfet_06v0_v46 \2", text, count=1)
    text, changed = re.subn(r"(?im)^([ \t]*\+\s*version\s*=\s*)\S+", r"\g<1>4.6", text, count=1)
    if not re.match(r"(?i)^[ \t]*\.model[ \t]+nfet_06v0_v46[ \t]+", text) or changed != 1:
        raise SystemExit("%s: could not copy the card as nfet_06v0_v46 at version 4.6" % card)
    forced = os.path.join(work, "nfet_06v0_v46.sp")
    with open(forced, "w") as f:
        f.write(text + "\n")
    seen = showmod(ng, work, "bsim46_mod", header + '\n.include "%s"' % forced, both, b["vds"])
    ok = seen["M2"][1:] == ("BSIM4v6", "4.6") and seen["M1"][1:] == ("BSIM4v5", "4.5")
    rep.check("nfet_06v0 copy at 4.6 runs as BSIM4v6 (showmod)", "derived", float(ok), 1, 1, "", 1,
              "(the pinned card %s runs as %s, version %s)" % seen["M1"])
    out = os.path.join(work, "bsim46")
    deck = render(BSIM46_DECK, work, "bsim46", MODELS=models, FORCED=forced, TEMP=ref.TEMP, VDS=b["vds"], VSTEP=b["vstep"],
                  PINNED="M1 d1 g1 0 0 " + stock, COPY="M2 d2 g2 0 0 " + forced_dev, OUT=os.path.basename(out))
    ngspice(ng, deck, cwd=work)
    vg45, i45 = read_xy(out + ".45")
    vg46, i46 = read_xy(out + ".46")
    up = ref.BSIM46_UPSTREAM
    floor = ref.BSIM46_FLOOR
    diffs = [abs(b_ - a) / max(a, b_) for a, b_ in zip(i45, i46) if max(a, b_) > floor]
    if not diffs:
        raise SystemExit("bsim46: no gate point draws more than %g A; the sweep did not run" % floor)
    shift = max(diffs)
    vg = [vt_cc(vg45, i45, icc) for icc in ref.BSIM46_LEVELS]
    shifts = [1e3 * (vt_cc(vg46, i46, icc) - v) for icc, v in zip(ref.BSIM46_LEVELS, vg)]
    within = sum(abs(v - u) <= up["vg_tol"] for v, u in zip(vg, up["vg"]))
    rep.check("nfet_06v0 Vg vs upstream table (10/0.6 um, Vds 5 V)", "published",
              float(within), len(vg), len(vg), "of %d" % len(vg), 1,
              "(upstream ngspice-4.5 at 1 nA / 100 nA / 1 uA: %s V; measured %s V)"
              % (", ".join("%g" % u for u in up["vg"]), ", ".join("%.6f" % v for v in vg)))
    rep.known("nfet_06v0 Id, version 4.5 vs 4.6 (10/0.6 um)", shift, up["id_max"][0], up["id_max"][1], "%", 100,
              ref.BSIM46_KNOWN_REASON)
    on = abs(i46[-1] - i45[-1]) / i45[-1]
    rep.info("nfet_06v0 Vg shift at 1 uA, version 4.5 vs 4.6", shifts[-1], "mV", 1,
             "(at 1 nA / 100 nA / 1 uA: %s mV; upstream's Xyce against ngspice 4.5: %s)"
             % (" / ".join("%+.3f" % s for s in shifts), " / ".join("%+.3f" % u for u in up["shift_mV"])))
    rep.info("nfet_06v0 Id shift at Vgs = Vds, 4.5 vs 4.6", on, "", 1, "(fades in strong inversion; upstream: %g)" % up["id_on"])
    data["nfet_06v0 version 4.5 vs 4.6"] = dict(
        card=card, vg_V={"%g" % k: v for k, v in zip(ref.BSIM46_LEVELS, vg)}, id_max_rel=shift,
        vg_shift_mV={"%g" % k: v for k, v in zip(ref.BSIM46_LEVELS, shifts)}, id_rel_at_vds=on)
    print()


def mos_metrics(sweeps, w, vdd):
    """Idsat (uA/um), Vth0 (V) and Idlin (uA/um) from mos_sweeps() run with
    vlin = 0.05 V and vaux = reference.IDLIN_VDS and signed=True: the currents
    are positive in the device's conducting direction, so a reversed one comes
    out negative and fails its target. Vth0 is NaN unless the linear sweep
    reaches VDD with a conducting-direction current there."""
    whole = at_bias(*sweeps["vg_lin"], vdd) > 0  # False for NaN
    return dict(idsat_uA_um=at_bias(*sweeps["vg_sat"], vdd) / w * 1e6,
                vth0=vt_max_gm(*sweeps["vg_lin"], 0.05) if whole else float("nan"),
                idlin_uA_um=at_bias(*sweeps["vg_aux"], vdd) / w * 1e6)


def target_report(rep, name, m, target):
    """Check mos_metrics() against (Idsat, Vth0) or (Idsat, Vth0, Idlin)."""
    t = ref.TOL
    idsat, vth0 = target[:2]
    hv_check(rep, name + " Idsat", "published", m["idsat_uA_um"], idsat * (1 - t["idsat"]),
             idsat * (1 + t["idsat"]), "uA/um", table=ref.MOS_KNOWN)
    hv_check(rep, name + " Vth0", "published", m["vth0"], vth0 - t["vth0"], vth0 + t["vth0"], "V",
             table=ref.MOS_KNOWN)
    if len(target) > 2:
        tol = max(target[2] * t["idsat"], ref.IDLIN_ABS_TOL)
        hv_check(rep, name + " Idlin", "published", m["idlin_uA_um"], target[2] - tol, target[2] + tol,
                 "uA/um", table=ref.MOS_KNOWN)


def corner_header(models, section):
    return '.include "%s/design.spice"\n.lib "%s/sm141064.spice" %s' % (models, models, section)


def mos_5v_checks(rep, data, models, ng, work):
    print("5 V MOSFETs: [EPS5] / [MRG5] targets and Ioff limit\n")
    vdd = ref.MOS_5V_VDD
    for dev, p in ref.MOS_5V.items():
        pol = -1 if dev.startswith("p") else 1
        inst = "X1 d g s 0 %s w=%gu l=%gu" % (dev, p["w"], p["l"])
        for corner in ref.SECTIONS_MOS:
            sw = mos_sweeps(ng, work, "%s_%s" % (dev, corner), corner_header(models, corner), inst, pol, vdd,
                            0.05, ref.IDLIN_VDS, ref.MOS_5V_VOFF, ref.TEMP, last="vg_off", signed=True)
            m = mos_metrics(sw, p["w"], vdd)
            m["ioff_pA_um"] = at_bias(*sw["vg_off"], 0.0) / p["w"] * 1e12
            data["%s_%s" % (dev, corner)] = m
            name = "%s %s" % (dev, corner)
            target_report(rep, name, m, p["targets"][corner])
            hv_check(rep, name + " Ioff", "bound", m["ioff_pA_um"], 0, ref.MOS_5V_IOFF_MAX, "pA/um",
                     table=ref.MOS_KNOWN)
        print()


def sab_checks(rep, data, models, ng, work):
    print("SAB MOSFETs (*_dss) at 3.3, 5 and 6 V: [SAB33] / [SAB5] / [SAB6] targets\n")
    for p in ref.SAB:
        dev, vdd = p["dev"], p["vdd"]
        pol = -1 if dev.startswith("p") else 1
        inst = "X1 d g s 0 %s w=%gu l=%gu d_sab=%gu s_sab=%gu" % (dev, p["w"], p["l"], p["d_sab"], p["s_sab"])
        for corner in ref.SECTIONS_MOS:
            tag = "%s %gV %s" % (dev, vdd, corner)
            sw = mos_sweeps(ng, work, tag.replace(" ", "_").replace(".", "p"), corner_header(models, corner), inst,
                            pol, vdd, 0.05, ref.IDLIN_VDS, vdd, ref.TEMP, last="vg_sat", signed=True)
            m = data[tag] = mos_metrics(sw, p["w"], vdd)
            target_report(rep, tag, m, p["targets"][corner])
        print()


def nvt_off_metrics(vg_lin, vg_off, w):
    """Vt0 (V, max gm at 0.1 V) and the drain current (uA/um) at Vgs = Vt0 -
    reference.NVT_OFF["below_vt0"]; NaN where the off sweep does not reach
    that gate voltage, or where the linear sweep does not span NVT_OFF
    "vgstart" to VDD: the gm peak of a partial trace is not the threshold."""
    p, vg = ref.DEVICES["nfet_06v0_nvt"], vg_lin[0]
    whole = vg and vg[0] <= ref.NVT_OFF["vgstart"] + 1e-9 and vg[-1] >= p["vdd"] - 1e-9
    vt0 = vt_max_gm(*vg_lin, p["vlin"]) if whole else float("nan")
    vg = vt0 - ref.NVT_OFF["below_vt0"]
    return dict(vt0=vt0, vg_off_V=vg, ioff_uA_um=at_bias(*vg_off, vg) / w * 1e6)


def nvt_off_checks(rep, data, models, ng, work):
    p, off = ref.DEVICES["nfet_06v0_nvt"], ref.NVT_OFF
    print("Native nFET %g/%g um gated-off leakage, Vds %g V, Vgs = Vt0 - %g V: [EPSN]\n"
          % (p["w"], p["l"], off["vds"], off["below_vt0"]))
    inst = "M1 d g s 0 nfet_06v0_nvt w=%gu l=%gu" % (p["w"], p["l"])
    for corner in ref.SECTIONS_MOS:
        name = "nfet_06v0_nvt %s" % corner
        sw = mos_sweeps(ng, work, "nvt_off_%s" % corner, corner_header(models, corner), inst, 1, p["vdd"],
                        p["vlin"], None, off["vds"], ref.TEMP, vgstart=off["vgstart"], last="vg_off",
                        signed=True)
        m = data["nfet_06v0_nvt_off_%s" % corner] = nvt_off_metrics(sw["vg_lin"], sw["vg_off"], p["w"])
        hv_check(rep, name + " gated-off Ioff", "bound", m["ioff_uA_um"], 0, off["max"], "uA/um",
                 "(typ %g; Vt0 %.3f V)" % (off["typ"], m["vt0"]), table=ref.MOS_KNOWN)
    print()


def res_3k_report(rep, rsheet):
    """Check {library section: Rsheet} of the 3 kohm/sq poly resistor."""
    r = ref.RES_3K
    lo, typ, hi = r["window"]
    for section in ref.RES_SECTIONS:
        hv_check(rep, "%s %s Rsheet" % (r["model"], section), "published", rsheet[section], lo, hi, "ohm/sq",
                 "(typ %g)" % typ, table=ref.MOS_KNOWN)
    hv_check(rep, r["model"] + " Rsheet rises res_ff to res_ss", "derived",
             ordering([rsheet[s] for s in ref.RES_SECTIONS], True), 1, 1, "", table=ref.MOS_KNOWN)
    rep.info(r["model"] + " TCR1", None, "ppm/K", 1, "([EPS] prints '--')")


def res_3k_rsheet(vbody, ivsrc, w, l):
    """Film sheet resistance (ohm/sq) from the voltage across the body resistor
    rb, the source current i(v1) (negative when v1 drives the device) and the
    film's effective w and l. Negative for a reversed current. Rounded to 0.01 ohm/sq,
    so the simulator's print precision does not move a film off a limit."""
    return round(vbody / -ivsrc * w / l, 2)


def res_3k_checks(rep, data, models, ng, work):
    r = ref.RES_3K
    print("3 kohm/sq poly %s, W = %g um: [EPSR3] window at the res_* sections\n" % (r["model"], r["w"]))
    rsheet = {}
    for section in ref.RES_SECTIONS:
        deck = render(PASSIVE_DECK, work, "%s_%s" % (r["model"], section), MODELS=models, RES=section, VDC=0.1,
                      INSTANCE="X1 a 0 0 %s r_width=%gu r_length=%gu" % (r["model"], r["w"], r["l"]),
                      TEMPS=ref.TEMP,
                      MEASURE='set numdgt=10\n  op\n  let vb = v(x1.11) - v(x1.21)\n  let iv = i(v1)\n'
                              '  print vb iv')
        log = ngspice(ng, deck, cwd=work)
        (vbody,), (ivsrc,) = (re.findall(r"^%s = (\S+)" % n, log, re.M) for n in ("vb", "iv"))
        rsheet[section] = res_3k_rsheet(float(vbody), float(ivsrc), r["w"] * 1e-6 - 2 * r["dw"],
                                        r["l"] * 1e-6 - 2 * r["dl"])
    data[r["model"] + " rsheet"] = rsheet
    res_3k_report(rep, rsheet)
    print()


def passives(rep, ng, work, models, data):
    print("Passives and temperature coefficients (-40 to 125 C)\n")
    temps = " ".join(str(t) for t in ref.TEMPS)
    for model, kind, geom, win, tcw in ref.PASSIVES:
        nodes = "a 0 0" if kind == "res" else "a 0"
        measure = ('op\n  echo "RESULT_X $t $&@v1[i]"' if kind != "cap" else
                   'ac lin 1 100k 100k\n  let cc = -imag(i(v1))/(2*pi*100e3)\n  echo "RESULT_X $t $&cc"')
        deck = render(PASSIVE_DECK, work, "p_" + model, MODELS=models, VDC=0 if kind == "cap" else 0.1,
                      RES="res_typical",
                      INSTANCE="X1 %s %s %s" % (nodes, model, geom), TEMPS=temps, MEASURE=measure)
        log = ngspice(ng, deck, cwd=work)
        xs = [(float(t), abs(float(v))) for t, v in re.findall(r"^RESULT_X (\S+) (\S+)", log, re.M)]
        ts = [x[0] for x in xs]
        ys = [x[1] for x in xs] if kind == "cap" else [0.1 / x[1] for x in xs]
        y25 = ys[ts.index(25.0)]
        tc1 = tc_fit(ts, ys, 25.0)[0]
        data[model] = dict(tc1_ppm=tc1)
        if kind == "res":
            rs = y25 * 10 / 200
            data[model]["rsheet"] = rs
            rep.check(model + " Rsheet", "published", rs, win[0], win[2], "ohm/sq", 1, "(typ %g)" % win[1])
        elif kind == "cap":
            ca = y25 / (350 * 50) * 1e15
            data[model]["c_fF_um2"] = ca
            rep.check(model + " C/area", "published", ca, win[0], win[2], "fF/um2", 1, "(typ %g)" % win[1])
        lo, typ, hi = tcw
        name = model + " TC1"
        if lo is None and hi is None:
            rep.info(name, tc1, "ppm/K", 1, "(typ %g; no window published)" % typ)
        elif (model, "tc1") in ref.KNOWN_DEVIATIONS:
            rep.known(name, tc1, lo, hi, "ppm/K", 1, ref.KNOWN_DEVIATIONS[(model, "tc1")])
        else:
            rep.check(name, "published" if lo is not None else "bound", tc1,
                      -1e9 if lo is None else lo, hi, "ppm/K", 1, "(typ %g)" % typ)


def interconnect(rep, ngdir, ng, work, data):
    _, val, num, wire_inc = load_interconnect(ngdir, "gf180mcu")
    print("\nInterconnect: layer table vs [DRM], [EPS], [IA] (reference.py)\n")
    lo, hi = ref.RSHEET_WINDOW
    for lay, (w, s) in ref.METALS.items():
        rep.check("%s width" % lay, "published", num(lay, "width_min"), w, w, "nm", 1)
        rep.check("%s spacing" % lay, "published", num(lay, "spacing_min"), s, s, "nm", 1)
        rep.check("%s pitch = width + spacing" % lay, "derived", num(lay, "pitch"), w + s, w + s, "nm", 1)
        rep.check("%s thickness" % lay, "published", num(lay, "thickness"), ref.THICKNESS, ref.THICKNESS, "nm", 1)
        rep.check("%s sheet resistance" % lay, "published", num(lay, "rsheet"), lo, hi, "ohm/sq", 1,
                  "(typ %g)" % ref.RSHEET)
        rep.check("%s sheet resistance temperature coefficient" % lay, "published", num(lay, "rsheet_tcr"),
                  ref.RSHEET_TC, ref.RSHEET_TC, "%/degC", 1)
    for lay, w in ref.VIAS.items():
        rep.check("%s width" % lay, "published", num(lay, "width_min"), w, w, "nm", 1)
        rep.check("%s spacing" % lay, "published", num(lay, "spacing_min"), w, w, "nm", 1)
        rep.check("%s resistance per via" % lay, "published", num(lay, "r_via"), ref.R_VIA, ref.R_VIA, "ohm", 1)
    expect = {(m, q) for m in ref.METALS for q in ref.GAP_QUANTITIES} | {(v, q) for v in ref.VIAS for q in ref.GAP_VIA_QUANTITIES}
    gap_check(rep, data, val, expect)
    print()
    lay = ref.ELMORE_LAYER
    rsh, w = num(lay, "rsheet"), num(lay, "width_min") * 1e-9
    elmore_ladder(rep, data, ng, wire_inc, work, ref.ELMORE_SEGMENTS, dict(ref.ELMORE, w=w), rsh,
                  ref.ELMORE_L, w, ref.ELMORE_CPL, ref.ELMORE_RS, ref.ELMORE_CL, ref.ELMORE_TOL)
    print()

def mismatch_deck(ng, work, models, name, dev, mm, w, l, par, n, seed):
    """One Monte Carlo run of ngspice/gf180mcu/mismatch.sp.in. The template
    serves every fets_mm device: `dev` picks the subcircuit, `vdd`/`par_l`/
    `par_w` set its supply and effective-area offsets, and `sgn` negates the
    gate and drain drives for the pFETs ("positive sign for NMOS, negative for
    PMOS", Model Reference Guide 9.4.1). Source and bulk stay at 0 V for all
    devices (GF's Vbulk = 0 V), and the deck reports magnitudes."""
    p = ref.MISMATCH_DEVICES[dev]
    deck = render(os.path.join(DECKS, "mismatch.sp.in"), work, name, MODELS_DIR=models, NGSPICE=ng,
                  DEV=dev, POL=p["sgn"], VLIN=0.1, VDD="%g" % p["vdd"], VSTEP=0.01,
                  PAR_L=p["par_l"], PAR_W=p["par_w"],
                  MM=mm, W=w, L=l, PAR=par, N=n, SEED=seed)
    return results(ngspice(ng, deck, cwd=work))


def noise_scan(models):
    """MOS .models in sm141064.spice: (count, number missing noia/ntnoi/ef)."""
    text = open(os.path.join(models, "sm141064.spice")).read()
    n = absent = 0
    for b in re.split(r"(?im)^\.model\s+", text)[1:]:
        if b.split("\n", 1)[0].split()[1].lower() not in ("nmos", "pmos"):
            continue
        n += 1
        absent += any(not re.search(r"(?im)^\+\s*%s\s*=" % k, b) for k in ("noia", "ntnoi", "ef"))
    return n, absent


def mismatch_device(rep, data, models, ng, work, dev):
    """The Monte Carlo mismatch checks for one fets_mm device: the subcircuit,
    supply, polarity, model coefficients, effective-area offsets, optional
    digitised fit lines and seeds come from reference.py MISMATCH_DEVICES."""
    p = ref.MISMATCH_DEVICES[dev]
    n = ref.MISMATCH_N
    has_pub = p["pub_avt"] is not None or p["pub_aidsat"] is not None
    print("\nMismatch (Monte Carlo, sw_stat_mismatch=1), %g V %s, %d pairs per area" % (p["vdd"], dev, n))
    if has_pub:
        print("  Published: only plotted fit lines (digitised); the model's own coefficients are the derived reference.\n")
    else:
        print("  No published line; checks are derived from the model's own coefficients.\n")
    runs = []
    for (w, l, par), seed in zip(ref.MISMATCH_AREAS, p["seeds"]):
        tag = "%g/%g par %g" % (w, l, par)
        r = mismatch_deck(ng, work, models, "mm_%s_%g_%g_%g" % (dev, w, l, par), dev, 1, w, l, par, n, seed)
        runs.append((tag, r))
        data["mismatch %s %s" % (dev, tag)] = r
        rep.info("%s sigma(Vtlin) %s" % (dev, tag), r["sigma_vtlin_V"], "mV", 1e3)
    # The constant-current Vtlin is a magnitude for both devices, so a sign
    # error that stopped the sweep crossing the threshold would leave it at
    # the deck's 0 sentinel rather than fail outright. Catch that directly.
    rep.check("%s mean Vtlin magnitude" % dev, "bound", runs[0][1]["mean_vtlin_V"], 0.3, 1.5, "V", 1,
              "(sane |Vtlin| of a 10/1 um device; catches a polarity error leaving the deck's 0 sentinel)")
    for key, label, n_s in (("avt_model_mVum", "AVT", 2 * n), ("aidsat_model_pcum", "AIdsat", n)):
        area_scaling(rep, [(tag, r[key]) for tag, r in runs], mc_tol(n_s), "%s %s*sqrt(Aeff) %%s" % (dev, label),
                     "mV um" if key.startswith("avt") else "%um")
    mean_avt = sum(r["avt_model_mVum"] for _, r in runs) / len(runs)
    t = mc_tol(6 * n)
    rep.check("%s AVT vs model par_vth" % dev, "derived", mean_avt, p["par_vth"] * (1 - t), p["par_vth"] * (1 + t), "mV um", 1,
              "(model par_vth %.3f; 3 sampling errors of 3x2N devices)" % p["par_vth"])
    t = mc_tol(n)
    for tag, r in runs:
        note = ("(model par_k %.3f %%um; Vth mismatch adds to it: measured/par_k %.2f)"
                % (p["par_k"], r["aidsat_model_pcum"] / p["par_k"])
                if p["par_k"] > 0 else
                "(model par_k 0 %um; Idsat spread is from Vth mismatch alone)")
        rep.check("%s AIdsat floor %s" % (dev, tag), "bound", r["aidsat_model_pcum"], p["par_k"] * (1 - t), 1e9, "%um", 1, note)
    # Against the plotted (digitised) fit lines where available: a check where
    # the measured value lands inside the digitisation-plus-sampling window, a
    # recorded known deviation with both numbers where it does not.
    if has_pub:
        r = runs[0][1]
        for key, pub, label, unit in (("avt_dvt_mVum", p["pub_avt"], "AVT", "mV um"),
                                      ("aidsat_pcum", p["pub_aidsat"], "AIdsat", "%um")):
            if pub is None:
                continue
            name = "%s %s vs plotted line" % (dev, label)
            lo, hi = pub * (1 - ref.PUB_TOL), pub * (1 + ref.PUB_TOL)
            reason = ref.MISMATCH_KNOWN.get((dev, key))
            if reason is None:
                rep.check(name, "published", r[key], lo, hi, unit, 1,
                          "(digitised %.3g %s at drawn W*L, +-%.0f %%)" % (pub, unit, 100 * ref.PUB_TOL))
            else:
                rep.known(name, r[key], lo, hi, unit, 1, reason)
    else:
        print("--   %-38s %-9s  no published line" % (dev + " vs plotted line", "note"))
    off = mismatch_deck(ng, work, models, "mm_off_" + dev, dev, 0, 10, 1, 1, 3, p["off_seed"])
    rep.check("%s mismatch off: sigma(Vtlin)" % dev, "derived", off["sigma_vtlin_V"], 0, 1e-7, "V", 1,
              "(sw_stat_mismatch=0; 0.1 uV allows for the solver noise of the interpolated Vtlin, 1e4 below the spread)")
    a = mismatch_deck(ng, work, models, "mm_rep1_" + dev, dev, 1, 10, 1, 1, 3, p["rep_seed"])
    b = mismatch_deck(ng, work, models, "mm_rep2_" + dev, dev, 1, 10, 1, 1, 3, p["rep_seed"])
    same_seed(rep, "%s same seed, same result" % dev, a, b, ("sigma_vtlin_V", "sigma_didsat_rel"))


def noise_checks(rep, data, models, ng, work, dev):
    """The .noise rows of one device of reference.NOISE_DEVICES at the two
    geometries of reference.NOISE_BIAS and NOISE_BIAS_SHORT. The bias
    magnitudes go into the deck in circuit terms, gate and drain multiplied
    by the polarity (source and bulk at 0 V, as sanity/ihp_spec.py does), so
    every RESULT is a magnitude. The nFET's rows and result keys are issue
    #43's; the pFET's carry its tag and report the 10/0.28 um flicker level
    in place of the nFET's 10/5 um one (issue #138)."""
    p = ref.NOISE_DEVICES[dev]
    tag, ef = p["tag"], p["ef"]
    runs = {}
    for geom, bias in (("long", ref.NOISE_BIAS), ("short", ref.NOISE_BIAS_SHORT)):
        runs[geom] = noise_deck(ng, work, models, "noise_%s_%s" % (geom, dev),
                                dict(bias, DEV=dev, POL=p["sgn"], VG=p["sgn"] * bias["VG"], VD=p["sgn"] * bias["VD"]), NOISE_DECK)
        data["noise " + geom + p["suffix"]] = runs[geom]
    r, short = runs["long"], runs["short"]
    b = ref.NOISE_BIAS
    print("\nNoise, 3.3 V %s %g/%g um, Vg %g V, Vd %g V (ngspice .noise, 27 C; card ef %.2f)\n"
          % (p["name"], b["W"], b["L"], p["sgn"] * b["VG"], p["sgn"] * b["VD"], ef))
    lo, hi = ref.GAMMA_LONG
    rep.check(tag + "thermal gamma (4kT*gamma*gm) 10/5", "derived", r["gamma_thermal"], lo, hi, "", 1, "(long-channel theory 2/3 .. 1)")
    lo, hi = ref.NYQUIST
    rep.check(tag + "Nyquist S_id/(4kT*gds) at Vds=0", "derived", r["nyquist_ratio"], lo, hi, "", 1)
    rep.check(tag + "flicker slope 1..100 Hz = -ef", "derived", r["flicker_slope"], -ef - ref.FLICKER_SLOPE_TOL,
              -ef + ref.FLICKER_SLOPE_TOL, "", 1, "(model ef %.2f)" % ef)
    if tag:
        rep.info(tag + "thermal gamma 10/0.28", short["gamma_thermal"], "", 1, "(information; no long-channel claim)")
        rep.info(tag + "10/0.28 flicker level at 1 Hz", short["sv_flicker_1Hz_V2"], "V2/Hz", 1,
                 "(input-referred; information; no published value: gap)")
    else:
        rep.info("flicker level at 1 Hz (input, V^2/Hz)", r["sv_flicker_1Hz_V2"], "V2/Hz", 1, "(no published value: gap)")
        rep.info("thermal gamma 10/0.28", short["gamma_thermal"], "", 1, "(information; no long-channel claim)")


def audit_mismatch_hooks(rep, models):
    """Audit local draws separately from the process draws in the corner libraries."""
    subckt = re.compile(r"^[ \t]*\.subckt[ \t]+(\S+).*?^[ \t]*\.ends\b", re.M | re.S)
    switch = re.compile(r"\bsw_stat_mismatch\b")
    found = {}
    outside = 0
    for filename in ("sm141064.spice", "sm141064_mim.spice"):
        with open(os.path.join(models, filename)) as f:
            netlist = re.sub(r"^[ \t]*\*.*$|(?:[$;]|//).*$", "", f.read().lower(), flags=re.M)
        netlist = re.sub(r"\n[ \t]*\+[ \t]*", " ", netlist)
        outside += len(switch.findall(subckt.sub("", netlist)))
        for match in subckt.finditer(netlist):
            dev, body = match[1], match[0]
            if dev.startswith(("nfet_", "pfet_")):
                continue
            refs = len(switch.findall(body))
            draws = tuple(re.findall(r"\b(a?gauss|a?unif)\s*\(", body))
            if refs or draws or dev.startswith(("pnp_", "npn_")) or dev in ref.MISMATCH_HOOKS:
                default = re.search(r"\bmis_r\s*=\s*(\S+)", body.splitlines()[0])
                mis_r = default[1] if default else None
                if default and not re.search(r"^[ \t]*rb\s+.*\bmis_r\s*\*\s*sw_stat_mismatch\b", body, re.M):
                    mis_r = "disconnected"
                found.setdefault(dev, []).append((refs, draws, mis_r))
    # Preserve each occurrence so an extra corner definition is visible.
    expected = {dev: [hooks] for dev, hooks in ref.MISMATCH_HOOKS.items()}
    differences = ["%s: found %s, expected %s" % (dev, found.get(dev, []), expected.get(dev, []))
                   for dev in sorted(found.keys() | expected.keys()) if found.get(dev) != expected.get(dev)]
    rep.check("non-FET subcircuit mismatch hook discrepancies", "derived", len(differences), 0, 0, "", 1,
              ", ".join(differences))
    rep.check("mismatch switch references outside subcircuits", "derived", outside, 0, 0, "", 1)


def pair_samples(ng, work, deck, quantities, n):
    """Read each measured quantity for both instances at full print precision."""
    log = ngspice(ng, deck, cwd=work)
    samples = {}
    for quantity in quantities:
        pair = []
        for side in (1, 2):
            name = "%s%d" % (quantity, side)
            values = [float(v) for v in re.findall(r"^%s = (\S+)" % name, log, re.M)]
            if len(values) != n or not all(math.isfinite(v) and v > 0 for v in values):
                raise ValueError("%s: expected %d positive finite measurements of %s" % (deck, n, name))
            pair.append(values)
        samples[quantity] = pair
    return samples


def bjt_samples(ng, work, models, dev, par, mm, seeds, n):
    pnp = dev in ref.PNP_SIGMA
    deck = render(os.path.join(LOCAL_DECKS, "bjt_pair.sp"), work, "pair_" + dev,
                  MODELS=models, DEV=dev, PAR=par, MM=mm, POL=-1 if pnp else 1,
                  SUBSTRATE="" if pnp else "0", SEEDS=" ".join(map(str, seeds)), N=n)
    return pair_samples(ng, work, deck, ("ic", "beta"), len(seeds) * n)


def zero_spread(rep, name, values):
    sigma = statistics.stdev(math.log(v) for side in values for v in side)
    rep.check(name, "derived", sigma, 0, ref.ZERO_SPREAD, "", 1)
    return sigma


def pnp_spreads(samples):
    ic = [math.log(a / b) for a, b in zip(*samples["ic"])]
    beta = [2 * (a - b) / (a + b) for a, b in zip(*samples["beta"])]
    return {"dlnIc": statistics.stdev(ic), "dbeta_rel": statistics.stdev(beta)}


def bjt_mismatch(rep, ng, work, models, dev):
    pnp = dev in ref.PNP_SIGMA
    mm = 0 if pnp else 1
    control = bjt_samples(ng, work, models, dev, 1, mm, ref.GAP_SEEDS, 1)
    label = "mismatch off" if pnp else "mismatch on"
    data = {label: {}}
    for key, pair in control.items():
        name = "%s %s sigma(ln %s)" % (dev, label, key)
        data[label]["sigma_ln_" + key] = zero_spread(rep, name, pair)
    if not pnp:
        return data

    n, seeds = ref.PNP_PAIRS, (ref.PNP_SEED,)
    tol = mc_tol(n)
    for par in (1, 4):
        spread = pnp_spreads(bjt_samples(ng, work, models, dev, par, 1, seeds, n))
        data["par%d" % par] = spread
        for key, coeff in zip(("dlnIc", "dbeta_rel"), ref.PNP_SIGMA[dev]):
            target = math.sqrt(2 / par) * coeff
            rep.check("%s par=%d sigma(%s)" % (dev, par, key), "derived", spread[key],
                      target * (1 - tol), target * (1 + tol), "", 1)
    tol = ref.PNP_SCALING_TOL
    for key, sigma in data["par1"].items():
        rep.check("%s par=4 sigma(%s) vs half at par=1" % (dev, key), "derived", data["par4"][key],
                  sigma / 2 * (1 - tol), sigma / 2 * (1 + tol), "", 1)
    repeat = pnp_spreads(bjt_samples(ng, work, models, dev, 1, 1, seeds, n))
    same_seed(rep, dev + " same seed, same result", data["par1"], repeat, ("dlnIc", "dbeta_rel"), unit="")
    return data


def passive_mismatch(rep, ng, work, models):
    print("\nVertical BJT and passive mismatch (paired instances, global variation off)\n")
    audit_mismatch_hooks(rep, models)
    data = {dev: bjt_mismatch(rep, ng, work, models, dev) for dev in (*ref.PNP_SIGMA, *ref.NPN_DEVICES)}
    for dev in (*ref.UNSALICIDED, *ref.HIGH_SHEET, *ref.MIM_DEVICES):
        if dev in ref.MIM_DEVICES:
            device = dev + " c_width=350u c_length=50u"
            vdc, analysis, measure, key = 0, "ac lin 1 100k 100k", "-imag(i(v%d))/(2*pi*100e3)", "sigma_lnC"
        else:
            device = "0 " + dev + " r_length=10u r_width=2u"
            vdc, analysis, measure, key = 0.1, "op", "-0.1/i(v%d)", "sigma_lnR"
        deck = render(os.path.join(LOCAL_DECKS, "passive_pair.sp"), work, "pair_" + dev, MODELS=models,
                      DEVICE=device, VDC=vdc, ANALYSIS=analysis,
                      VALUE1=measure % 1, VALUE2=measure % 2, SEEDS=" ".join(map(str, ref.GAP_SEEDS)))
        pair = pair_samples(ng, work, deck, ("value",), len(ref.GAP_SEEDS))["value"]
        data[dev] = {key: zero_spread(rep, "%s mismatch on %s" % (dev, key), pair)}
    return data


def mismatch_and_noise(rep, data, models, ng, work):
    for dev in ref.MISMATCH_DEVICES:
        mismatch_device(rep, data, models, ng, work, dev)

    data["passive_mismatch"] = passive_mismatch(rep, ng, work, models)
    for dev in ref.NOISE_DEVICES:
        noise_checks(rep, data, models, ng, work, dev)

    nm, absent = noise_scan(models)
    rep.check("noise scan: MOS model count", "derived", float(nm), ref.NOISE_SCAN_MODELS, ref.NOISE_SCAN_MODELS, "", 1)
    rep.check("noise scan: models missing noia/ntnoi/ef", "derived", float(absent), ref.NOISE_ABSENT_MODELS, ref.NOISE_ABSENT_MODELS, "", 1,
              "(the 2 pfet_06v0 lack ntnoi; BSIM4 default equals the others' value)")
    print("\nGaps (not estimated):")
    for g in ref.GAPS:
        print("  - " + g)


def run(prefix, ng):
    models = os.path.join(prefix, "gf180mcu", "gf180mcu_fd_pr", "models", "ngspice")
    if not os.path.exists(os.path.join(models, "sm141064.spice")):
        raise SystemExit("GF180MCU models not found under %s (run bootstrap.sh --pdk gf180mcu)" % models)
    header = '.include "%s/design.spice"\n.lib "%s/sm141064.spice" typical' % (models, models)
    rep, data = Report(), {}
    print("GF180MCU typical, %d C, W = 10 um. Sources and tolerances: sanity/gf180mcu/reference.py\n" % ref.TEMP)
    with tempfile.TemporaryDirectory(prefix="gf180-sanity-") as work:
        cards = model_versions(rep, data, ng, work, models, header)
        bsim46_shift(rep, data, ng, work, models, header, cards)
        for dev, p in ref.DEVICES.items():
            pol = -1 if dev.startswith("p") else 1
            inst = "M1 d g s 0 %s w=%gu l=%gu" % (dev, p["w"], p["l"])
            sw = mos_sweeps(ng, work, dev, header, inst, pol, p["vdd"], p["vlin"], p["vlin"],
                            p["voff"], ref.TEMP, vgstart=-0.5 if p["vth0"] < 0 else 0.0, last="vg_off")
            w_um = p["w"]
            idsat = at(*sw["vg_sat"], p["vdd"]) / w_um * 1e6            # uA/um
            vg, il = sw["vg_lin"]
            vth0 = vt_max_gm(vg, il, p["vlin"])
            ioff = at(*sw["vg_off"], 0.0) / w_um * 1e12                   # pA/um at Vgs = 0
            ss = ss_min(vg, il, 1e-7 * p["w"] / p["l"])
            data[dev] = dict(idsat_uA_um=idsat, vth0=vth0, ioff_pA_um=ioff, ss=ss)
            t = ref.TOL
            rep.check(dev + " Idsat", "published", idsat, p["idsat"] * (1 - t["idsat"]), p["idsat"] * (1 + t["idsat"]), "uA/um", 1)
            rep.check(dev + " Vth0", "published", vth0, p["vth0"] - t["vth0"], p["vth0"] + t["vth0"], "V", 1)
            if p["ioff_max"] is not None:
                rep.check(dev + " Ioff", "bound", ioff, 0, p["ioff_max"], "pA/um", 1)
                rep.check(dev + " SS", "bound", ss, 0, ref.SS_MAX, "mV/dec", 1)
            print()

        print("Corners: [MRG] slow / fast EP targets at the ss / ff models\n")
        for corner, targets in ref.CORNERS.items():
            hdr = '.include "%s/design.spice"\n.lib "%s/sm141064.spice" %s' % (models, models, corner)
            for dev, (idsat_t, vth_t) in targets.items():
                p = ref.DEVICES[dev]
                pol = -1 if dev.startswith("p") else 1
                inst = "M1 d g s 0 %s w=%gu l=%gu" % (dev, p["w"], p["l"])
                sw = mos_sweeps(ng, work, "%s_%s" % (dev, corner), hdr, inst, pol, p["vdd"], p["vlin"],
                                p["vlin"], p["voff"], ref.TEMP, vgstart=-0.5 if min(p["vth0"], vth_t) < 0 else 0.0,
                                last="vg_sat")
                idsat = at(*sw["vg_sat"], p["vdd"]) / p["w"] * 1e6
                vth0 = vt_max_gm(*sw["vg_lin"], p["vlin"])
                data["%s_%s" % (dev, corner)] = dict(idsat_uA_um=idsat, vth0=vth0)
                t = ref.TOL
                rep.check("%s %s Idsat" % (dev, corner), "published", idsat,
                          idsat_t * (1 - t["idsat"]), idsat_t * (1 + t["idsat"]), "uA/um", 1)
                rep.check("%s %s Vth0" % (dev, corner), "published", vth0,
                          vth_t - t["vth0"], vth_t + t["vth0"], "V", 1)
            print()

        mos_5v_checks(rep, data, models, ng, work)
        sab_checks(rep, data, models, ng, work)
        nvt_off_checks(rep, data, models, ng, work)
        res_3k_checks(rep, data, models, ng, work)
        ldmos_checks(rep, data, models, ng, work)
        diode_checks(rep, data, models, ng, work)
        passives(rep, ng, work, models, data)
        interconnect(rep, os.path.join(prefix, "gf180mcu", "ngspice"), ng, work, data)
        mismatch_and_noise(rep, data, models, ng, work)
    return rep.summary(), data, rep.rows
