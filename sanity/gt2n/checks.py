"""GT2N sanity checks: the installed TT cards at their nominal bias, the
inverter of every card, a ring oscillator, noise, the interconnect layer
table with the wire ladder, and informational leakage data from the pinned
Liberty libraries. Sources, extraction definitions and tolerances:
reference.py. Run via sanity/run.py --pdk gt2n.
"""

import glob
import math
import os
import re
import tempfile

import predictive
import reference as ref
from common import (Report, elmore_ladder, gap_check, load_interconnect, ngspice, render,
                    results)

DECKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decks")
MODEL = re.compile(r"(?im)^\.model\s+(\S+)\s+bsimcmg_va")
TERM = re.compile(r"([+-]?)(\d+(?:\.\d*)?(?:\*\*[+-]?\d+(?:\.\d*)?)?)")
# A source of the interconnect table: one of the three pinned files and a
# line in it.
CITATION = re.compile(r"\[ICT\] qrc/GT2\.ict:\d+|\[ITF\] nxtgrd/GT2\.itf:\d+|\[LEF\] techlib/gt2_tech\.lef:\d+")
# The ten pinned cards as upstream wrote them, under the install prefix.
CARDS = ("gt2n", "GT2N", "device", "tt", "*.sp")


def definitions(models):
    """{model name: how many cards define it} over the installed cards."""
    found = {}
    for f in sorted(os.listdir(models)):
        if f.endswith(".pm"):
            with open(os.path.join(models, f), encoding="utf-8") as fh:
                for m in MODEL.finditer(fh.read()):
                    name = m.group(1).lower()
                    found[name] = found.get(name, 0) + 1
    return found


def evaluate(expr):
    """A card expression (reference.QUOTED) in ordinary double arithmetic:
    decimal literals, a**b powers, joined by + and -. Anything else stops."""
    total, end = 0.0, 0
    for sign, term in TERM.findall(expr):
        end += len(sign) + len(term)
        base, _, power = term.partition("**")
        v = float(base) ** float(power) if power else float(base)
        total += -v if sign == "-" else v
    if end != len(expr):
        raise SystemExit("gt2n: unsupported card expression \"%s\"" % expr)
    return total


def pol(dev):
    """+1 for an n-FET, -1 for a p-FET."""
    return ref.POLARITY[dev.rsplit("_", 1)[1]]


def card(w, vt):
    return "gt2_%s_%s" % (w, vt)


def deck(work, header, pre):
    """cards.sp with every device biased on: drain and gate at VDD in device
    terms (negative for a p-FET), source and substrate at 0 V. The control
    block reads ids and vth of each device and four model parameters of each
    card, moves every gate to 0 V and reads the drain currents again."""
    devs, on, quoted, off, gates_off, geometry = [], [], [], [], [], []
    for k, dev in enumerate(ref.DEVICES, 1):
        p = ref.QUOTED[dev.rsplit("_", 1)[1]]
        devs.append("vd%d d%d 0 %g\nvg%d g%d 0 %g\nn%d d%d g%d 0 0 %s\n"
                    % (k, k, pol(dev) * ref.VDD, k, k, pol(dev) * ref.VDD, k, k, k, dev))
        # ids and vth go into a vector of their own: @n<k>[..] is the device.
        on.append("let on%d = @n%d[ids]\nlet vth%d = @n%d[vth]\n"
                  "echo RESULT on_%s $&on%d\necho RESULT vth_%s $&vth%d\n"
                  % (k, k, k, k, dev, k, dev, k))
        # @<model>[<parameter>] is a model parameter as the simulator holds it.
        quoted.append("".join("let %s%d = @%s[%s]\necho RESULT %s_%s $&%s%d\n"
                              % (name, k, dev, name, name, dev, name, k) for name in p))
        gates_off.append("alter vg%d dc=0" % k)
        off.append("let off%d = @n%d[ids]\necho RESULT off_%s $&off%d\n" % (k, k, dev, k))
        if k in (1, 2):  # the first n-FET and the first p-FET
            geometry.append("let l%d = @n%d[l]\nlet nfin%d = @n%d[nfin]\n"
                            "echo RESULT l_%s $&l%d\necho RESULT nfin_%s $&nfin%d\n"
                            % (k, k, k, k, dev, k, dev, k))
    return render(os.path.join(DECKS, "cards.sp"), work, "gt2n_cards", HEADER=header, PRE=pre,
                  TEMP=ref.TEMP, DEVICES="".join(devs), GEOMETRY_MODEL=ref.DEVICES[0],
                  MEASURE_ON="".join(on + geometry + quoted),
                  GATE_OFF="\n".join(gates_off), MEASURE_OFF="".join(off))


def measurements(log):
    """The deck's RESULT values, or a stop naming every one that is missing
    or not a finite number."""
    want = ["%s_%s" % (s, d) for d in ref.DEVICES for s in ("on", "off", "vth")]
    want += ["%s_%s" % (name, d) for d in ref.DEVICES for name in ref.QUOTED[d.rsplit("_", 1)[1]]]
    want += ["%s_%s" % (s, d) for d in ref.DEVICES[:2] for s in ("l", "nfin")]
    want += ["stack_nfin", "stack_ids", "long_l", "long_ids"]
    r = results(log)
    bad = [k for k in want if k not in r or not math.isfinite(r[k])]
    if bad:
        raise SystemExit("gt2n: %d of %d expected measurements missing or not a number; "
                         "first: %s" % (len(bad), len(want), " ".join(bad[:12])))
    return r


def rail_sample(inputs, values, rail):
    """Read a sample at the requested input bias, allowing only roundoff
    (1 pV versus the deck's 1 mV step). An absent sample is unavailable."""
    return next((y for x, y in zip(inputs, values) if math.isclose(x, rail, rel_tol=0, abs_tol=1e-12)), math.nan)


def inverter(ng, models, osdi, work, w, vt):
    """The transfer curve of gt2_6t_inv_x1 of one card (definitions:
    reference.py): voh, vol, vm, gain, and the supply current at each input
    rail, the off-current of the device that is off there (the n-FET at
    vin = 0, the p-FET at vin = VDD)."""
    name = "vtc_%s_%s" % (w, vt)
    path = render(os.path.join(DECKS, "inverter_vtc.sp"), work, name, MODELS=models,
                  OSDI=osdi, TEMP=ref.TEMP, VDD=ref.VDD, CARD=card(w, vt), OUT=name)
    ngspice(ng, path, cwd=work)
    vin, vout = read_wave(os.path.join(work, name + ".vtc"))
    voh, vol = rail_sample(vin, vout, 0), rail_sample(vin, vout, ref.VDD)
    vm = gain = math.nan
    if math.isfinite(voh) and math.isfinite(vol):
        vm = next((x for x, y in zip(vin, vout) if y <= x), math.nan)
        gain = max(abs((vout[i + 1] - vout[i]) / (vin[i + 1] - vin[i])) for i in range(len(vin) - 1))
    vin_idd, idd = read_wave(os.path.join(work, name + ".idd"))
    return dict(voh=voh, vol=vol, vm=vm, gain=gain,
                ioff_n=abs(rail_sample(vin_idd, idd, 0)), ioff_p=abs(rail_sample(vin_idd, idd, ref.VDD)))


def read_wave(path):
    """wrdata output of one vector as signed (x, y) lists."""
    xs, ys = [], []
    with open(path) as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2:
                xs.append(float(parts[0]))
                ys.append(float(parts[1]))
    return xs, ys


def rising(ts, vs, level):
    """Times at which v rises through level, linear between the two samples."""
    out = []
    for i in range(1, len(vs)):
        if vs[i - 1] < level <= vs[i]:
            out.append(ts[i - 1] + (level - vs[i - 1]) / (vs[i] - vs[i - 1]) * (ts[i] - ts[i - 1]))
    return out


def ring(ng, models, osdi, work):
    """Eleven inverters of the example card in a loop (definitions:
    reference.py): the crossings of VDD/2, the period over RING_CROSSINGS
    once there are enough of them, and the amplitude. Without them the period
    is missing (nan) and its checks fail."""
    path = render(os.path.join(DECKS, "ring11.sp"), work, "ring11", MODELS=models, OSDI=osdi,
                  TEMP=ref.TEMP, VDD=ref.VDD, CARD=card(*ref.CELL),
                  TSTEP="%gp" % (ref.RING["tstep"] * 1e12), TSTOP="%gp" % (ref.RING["tstop"] * 1e12))
    ngspice(ng, path, cwd=work)
    ts, vs = read_wave(os.path.join(work, "ring11.ring"))
    t = rising(ts, vs, ref.VDD / 2)
    late = [v for x, v in zip(ts, vs) if x >= ref.RING["tstart"]] or vs
    r = dict(crossings=len(t), vhigh=max(late), vlow=min(late), period=float("nan"))
    if len(t) >= max(ref.RING_CROSSINGS):
        w = [t[k - 1] for k in ref.RING_CROSSINGS]
        periods = [b - a for a, b in zip(w, w[1:])]
        r["window"], r["periods"] = w, periods
        r["period"] = sum(periods) / len(periods)
        r["freq"], r["stage"] = 1 / r["period"], r["period"] / (2 * ref.RO_STAGES)
    return r


def noise(ng, models, osdi, work):
    """The noise deck of the example card's n-FET at reference.NOISE_BIAS."""
    b = ref.NOISE_BIAS
    path = render(os.path.join(DECKS, "noise.sp"), work, "noise", MODELS=models, OSDI=osdi,
                  TEMP=ref.TEMP, CARD=card(*ref.CELL), VG=b["vg"], VD=b["vd"],
                  VGLO=b["vg"] - 0.002, VGHI=b["vg"] + 0.002)
    return results(ngspice(ng, path, cwd=work))


def card_scan(files):
    """Count models with any noise assignment and the subset with 111-specific names."""
    models, stat = predictive.card_parameters(files)
    noise_params = predictive.NOISE_PARAMS + ref.NOISE_PARAMS_111
    return dict(files=len(files), models=len(models), statistical=stat,
                with_noise_params=sum(not params.isdisjoint(noise_params) for params in models),
                with_noise_params_111=sum(not params.isdisjoint(ref.NOISE_PARAMS_111) for params in models))


def interconnect(rep, ngdir, ng, work, data):
    """The installed layer table against the pinned [ICT], [ITF] and [LEF]
    (definitions: reference.py): its shape, units, statuses and citations,
    each published row against its reference constant, each derived pitch,
    the agreements the three files make with one another, the gaps, and the
    wire ladder on M1 with synthetic capacitance and load."""
    rows, val, _, wire_inc = load_interconnect(ngdir, "gt2n")

    def value(lay, quantity):
        """A row's number, or nan for a gap or for anything that does not
        parse: the row then fails its check instead of stopping the run."""
        try:
            return float(val[lay, quantity]["value"])
        except (TypeError, ValueError):
            return math.nan

    print("\nInterconnect: layer table vs [ICT], [ITF] and [LEF] (reference.py)\n")
    expected = {(c, q): spec for c in ref.ICT for q, spec in ref.CONDUCTOR_QUANTITIES.items()}
    expected.update({(v, q): spec for v in ref.ICT_VIAS for q, spec in ref.VIA_QUANTITIES.items()})
    want = set(expected)
    rep.check("table: unique (layer, quantity) keys", "derived", float(len(val) == len(rows)), 1, 1, "", 1,
              "(%d rows)" % len(rows))
    have = set(val)
    rep.check("table: all expected (layer, quantity) rows", "derived", float(have == want), 1, 1, "", 1,
              "(missing %s; unexpected %s)"
              % (" ".join("%s.%s" % k for k in sorted(want - have)) or "none",
                 " ".join("%s.%s" % k for k in sorted(have - want)) or "none"))
    problems = []
    for r in rows:
        key = (r["layer"], r["quantity"])
        if key not in expected:
            continue  # The shape check already identifies unexpected rows.
        label = "%s.%s" % key
        unit, status = expected[key]
        if r["unit"] != unit:
            problems.append("%s unit %r (expected %r)" % (label, r["unit"], unit))
        if r["status"] != status:
            problems.append("%s status %r (expected %r)" % (label, r["status"], status))
        source = r["source"] or ""
        if not ((status == "published" and CITATION.search(source))
                or (status == "derived" and "width_min + spacing_min" in source)
                or (status == "gap" and source.startswith("not published"))):
            problems.append("%s missing %s citation" % (label, status))
        # Test the raw field: both a nonfinite number and an arbitrary
        # nonnumeric string could otherwise be serialized as JSON null.
        if status == "gap" and r["value"] != "gap":
            problems.append("%s value %r (expected 'gap')" % (label, r["value"]))
    rep.check("table: units, statuses, citations and gap values", "derived", float(not problems), 1, 1, "", 1,
              "(%s)" % ("; ".join(problems) or "all %d rows" % len(rows)))

    # What the three files say of one another (reference.py, module
    # docstring): compared on the reference constants, so the agreements the
    # table's citations claim stay true of them.
    same = float(all(ref.ITF[c][0] == (ref.ICT[c][0][0], ref.ICT[c][0][1], ref.ICT[c][0][3]) for c in ref.ICT))
    rep.check("ITF geometry equals the ICT (16 conductors)", "derived", same, 1, 1, "", 1)
    same = float(all(ref.ITF[c][1] == ref.ICT[c][1] for c in ref.ICT))
    rep.check("ITF RPSQ equals the ICT resistivity (16 conductors)", "derived", same, 1, 1, "", 1,
              "(why rsheet is the ITF field and the ICT number sits beside it)")
    same = float(all(ref.LEF[c] == (ref.ICT[c][0][0], ref.ICT[c][0][1], ref.ICT[c][0][0] + ref.ICT[c][0][1])
                     for c in ref.LEF if ref.LEF[c] is not None))
    rep.check("LEF geometry equals the ICT (15 routing layers)", "derived", same, 1, 1, "", 1,
              "(GATE is a masterslice with no LEF geometry)")
    same = float(all(ref.LEF_VIAS[v] == ref.ICT_VIAS[v][0] for v in ref.ICT_VIAS))
    rep.check("LEF via geometry equals the ICT (14 cut layers)", "derived", same, 1, 1, "", 1)
    differ = sorted(v for v in ref.ICT_VIAS if ref.ICT_VIAS[v][1] != ref.ITF_VIAS[v])
    rep.check("ICT and ITF via pairs differ on V4, V12 and V13 only", "derived",
              float(differ == sorted(ref.VIA_DIFFERENCES)), 1, 1, "", 1, "(%s)" % " ".join(differ))

    # The table as installed, for the report: a gap, or a value that does
    # not parse, is null.
    data["interconnect"] = {}
    for r in rows:
        v = value(r["layer"], r["quantity"])
        data["interconnect"].setdefault(r["layer"], {})[r["quantity"]] = None if math.isnan(v) else v
    gap_check(rep, data, val, {(c, q) for c in ref.ICT for q in ref.GAP_QUANTITIES})
    if have != want:
        # A row is missing or unexpected: the two checks above name it. An
        # absent key cannot be read, so the rows present are not compared.
        return
    print()

    # Each published row against its constant, each derived pitch against
    # its inputs.
    for lay, (geom, resistivity) in ref.ICT.items():
        w, s, h, t = geom
        rep.check("%s width" % lay, "published", value(lay, "width_min"), w, w, "nm", 1)
        rep.check("%s spacing" % lay, "published", value(lay, "spacing_min"), s, s, "nm", 1)
        rep.check("%s pitch = width + spacing" % lay, "derived", value(lay, "pitch"), w + s, w + s, "nm", 1)
        rep.check("%s height" % lay, "published", value(lay, "height"), h, h, "nm", 1)
        rep.check("%s thickness" % lay, "published", value(lay, "thickness"), t, t, "nm", 1)
        rep.check("%s sheet resistance" % lay, "published", value(lay, "rsheet"), ref.ITF[lay][1], ref.ITF[lay][1],
                  "ohm/sq", 1, "[ITF] RPSQ")
        rep.check("%s ICT resistivity (as printed)" % lay, "published", value(lay, "resistivity_ict"), resistivity,
                  resistivity, "", 1)
    for lay, ((w, s), (r, a)) in ref.ICT_VIAS.items():
        rpv, area = ref.ITF_VIAS[lay]
        rep.check("%s width" % lay, "published", value(lay, "width_min"), w, w, "nm", 1)
        rep.check("%s spacing" % lay, "published", value(lay, "spacing_min"), s, s, "nm", 1)
        rep.check("%s via resistance" % lay, "published", value(lay, "r_via"), rpv, rpv, "ohm", 1, "[ITF] RPV")
        rep.check("%s via area" % lay, "published", value(lay, "via_area"), area, area, "um2", 1, "[ITF] AREA")
        rep.check("%s ICT via resistance" % lay, "published", value(lay, "r_via_ict"), r, r, "ohm", 1,
                  "[ICT] area_resistance")
        rep.check("%s ICT via area" % lay, "published", value(lay, "via_area_ict"), a, a, "um2", 1,
                  "[ICT] area_resistance")
    print()

    # The M1 sheet resistance and width from the table; the capacitance per
    # length and the load are the test inputs of reference.ELMORE.
    # The table checks above report any invalid resistance or width.
    # The include path is quoted: CI runs GT2N from a prefix with a space in it.
    lay = ref.ELMORE_LAYER
    rsh = value(lay, "rsheet")
    w = value(lay, "width_min") * 1e-9
    if 0 < rsh < math.inf and 0 < w < math.inf:
        elmore_ladder(rep, data, ng, '"%s"' % wire_inc, work, ref.ELMORE_SEGMENTS, dict(ref.ELMORE, w=w), rsh,
                      ref.ELMORE_L, w, ref.ELMORE_CPL, ref.ELMORE_RS, ref.ELMORE_CL, ref.ELMORE_TOL)
    print()

def run(prefix, ng):
    ngdir = os.path.join(prefix, "gt2n", "ngspice")
    models = os.path.join(ngdir, "models")
    lib = os.path.join(models, "gt2n.lib")
    osdi = os.path.join(prefix, "tools", "bsimcmg111", "bsimcmg111.osdi")
    cards = sorted(glob.glob(os.path.join(prefix, *CARDS)))
    for f in (lib, osdi):
        if not os.path.exists(f):
            raise SystemExit("not found: %s (run bootstrap.sh --pdk gt2n)" % f)
    if len(cards) != len(ref.WIDTHS) * len(ref.FLAVOURS):
        raise SystemExit("gt2n: expected the ten pinned cards under %s, found %d (run bootstrap.sh --pdk gt2n)"
                         % (os.path.join(prefix, *CARDS[:-1]), len(cards)))
    rep, data = Report(), {}
    print("GT2N TT, %d C, VDD %.1f V, every card at its own l = %g nm and nfin = %d. "
          "Sources: sanity/gt2n/reference.py\n" % (ref.TEMP, ref.VDD, ref.CARD_L * 1e9, ref.CARD_NFIN))

    # The installed cards: each of the twenty models once, under its contract name.
    found = definitions(models)
    stray = sorted(set(found) - set(ref.DEVICES))
    missing = sorted(d for d in ref.DEVICES if found.get(d) != 1)
    rep.check("20 model definitions, each named once", "derived",
              float(not stray and not missing), 1, 1, "", 1,
              "(%d definitions; missing or repeated: %s; unexpected: %s)"
              % (sum(found.values()), " ".join(missing) or "none", " ".join(stray) or "none"))
    data["definitions"] = found

    with tempfile.TemporaryDirectory(prefix="gt2n-sanity-") as work:
        path = deck(work, '.lib "%s" tt' % lib, "pre_osdi '%s'" % osdi)
        log = ngspice(ng, path, cwd=work)
    clean = not re.search(r"Warning|Error|unrecognized", log)
    rep.check("no warning or error in the ngspice log", "derived", float(clean), 1, 1, "", 1)
    r = measurements(log)

    for dev in ref.DEVICES:
        data[dev] = dict(ids_on=r["on_" + dev], ids_off=r["off_" + dev], vth=pol(dev) * r["vth_" + dev])

    # The quoted expressions, as the simulator holds them, are the values of
    # the expressions themselves (the simulator prints 6 significant digits).
    for p in ref.POLARITY:
        errs, shown = [], []
        for name, expr in ref.QUOTED[p].items():
            v = evaluate(expr)
            shown.append("%s = %.6g" % (name, v))
            errs += [abs(r["%s_%s" % (name, d)] - v) / abs(v) for d in ref.DEVICES if d.endswith(p)]
        rep.check("%s: simulator holds the four evaluated expressions, all ten cards" % p, "derived",
                  max(errs), 0, 1e-5, "", 1, "(largest relative error; %s)" % ", ".join(shown))

    # Threshold flavour: the cards differ in delvtrand only, and the model
    # subtracts it, so |Vth| rises from elvt to hvt for each width and polarity.
    for w in ref.WIDTHS:
        for p in ref.POLARITY:
            vth = [data[card(w, vt) + "_" + p]["vth"] for vt in ref.FLAVOURS]
            rep.check("%s %s: |Vth| rises elvt < ulvt < lvt < svt < hvt" % (w, p), "derived",
                      float(all(a < b for a, b in zip(vth, vth[1:]))), 1, 1, "", 1,
                      "(%s V)" % " / ".join("%.3f" % v for v in vth))

    # A higher |Vth| means less current at every bias: both currents must
    # fall from flavour to flavour, read as magnitudes of the signed values.
    for w in ref.WIDTHS:
        for p in ref.POLARITY:
            for key, label, unit, scale in (("ids_on", "on-current", "uA", 1e6),
                                            ("ids_off", "off-current", "nA", 1e9)):
                cur = [abs(data[card(w, vt) + "_" + p][key]) for vt in ref.FLAVOURS]
                rep.check("%s %s: |%s| falls elvt > ulvt > lvt > svt > hvt" % (w, p, label), "derived",
                          float(all(a > b for a, b in zip(cur, cur[1:]))), 1, 1, "", 1,
                          "(%s %s)" % (" / ".join("%.4g" % (c * scale) for c in cur), unit))

    # Width: the w31 card is the w13 card with a 31 nm sheet for a 13 nm one.
    for p in ref.POLARITY:
        ratios = [abs(data[card("w31", vt) + "_" + p]["ids_on"]) / abs(data[card("w13", vt) + "_" + p]["ids_on"])
                  for vt in ref.FLAVOURS]
        rep.check("%s: on-current of w31 above w13, all five flavours" % p, "derived",
                  float(all(x > 1 for x in ratios)), 1, 1, "", 1,
                  "(Id(w31) / Id(w13) %s)" % " / ".join("%.2f" % x for x in ratios))

    rep.check("on-current sign follows the polarity (20 devices)", "derived",
              float(all(data[d]["ids_on"] * pol(d) > 0 for d in ref.DEVICES)), 1, 1, "", 1)
    rep.check("off-current below on-current (20 devices)", "derived",
              float(all(abs(data[d]["ids_off"]) < abs(data[d]["ids_on"]) for d in ref.DEVICES)), 1, 1, "", 1,
              "(largest |Ioff| / |Ion| %.2e)"
              % max(abs(data[d]["ids_off"]) / abs(data[d]["ids_on"]) for d in ref.DEVICES))

    # An instance with no geometry parameters is the card's own device.
    n, pmos = ref.DEVICES[0], ref.DEVICES[1]
    rep.check("default gate length is the card's 14 nm (both polarities)", "derived",
              max(abs(r["l_" + d] - ref.CARD_L) / ref.CARD_L for d in (n, pmos)), 0, 1e-6, "", 1,
              "(%.4g and %.4g nm)" % (r["l_" + n] * 1e9, r["l_" + pmos] * 1e9))
    rep.check("default nfin is the card's 3 sheets (both polarities)", "derived",
              max(abs(r["nfin_" + d] - ref.CARD_NFIN) for d in (n, pmos)), 0, 0, "", 1,
              "(%g and %g)" % (r["nfin_" + n], r["nfin_" + pmos]))

    # Each copy overrides just one parameter at the same on-bias as the default n-FET.
    ref_on = r["on_" + n]
    rep.check("instance nfin is 6 sheets", "derived", r["stack_nfin"], 6, 6, "", 1)
    rep.check("doubling nfin doubles on-current", "derived",
              r["stack_ids"] / ref_on, 2 * (1 - 1e-5), 2 * (1 + 1e-5), "", 1)
    rep.check("instance gate length is 28 nm", "derived", r["long_l"], 28e-9, 28e-9, "nm", 1e9)
    rep.check("longer gate lowers on-current", "derived", float(0 < r["long_ids"] < ref_on), 1, 1, "", 1,
              f"({1e6 * r['long_ids']:.4g} vs {1e6 * ref_on:.4g} uA)")

    # The pinned cards as upstream wrote them: no variability, no noise parameter.
    print("\nMismatch and noise: the ten pinned cards (reference.py)\n")
    scan = data["card_scan"] = card_scan(cards)
    rep.check("cards: statistical/mismatch parameters", "derived", scan["statistical"], 0, 0, "", 1,
              "(%d models in %d files; none, so no Monte Carlo deck)" % (scan["models"], len(cards)))
    rep.check("cards: models setting a noise parameter", "derived", scan["with_noise_params"], 0, 0, "", 1,
              "(%s default to BSIM-CMG 111.2.1's own values)" % "/".join(predictive.NOISE_PARAMS[:6]))
    rep.check("cards: models setting a BSIM-CMG 111 noise parameter", "derived",
              scan["with_noise_params_111"], 0, 0, "", 1, "(additional flicker and thermal noise parameters)")
    rep.check("cards: model count", "derived", scan["models"], ref.CARD_MODELS, ref.CARD_MODELS, "", 1)

    # Every card's inverter, then the example card's ring oscillator and
    # n-FET noise.
    with tempfile.TemporaryDirectory(prefix="gt2n-sanity-") as work:
        print("\nInverters: the upstream cell gt2_6t_inv_x1 of each card, VDD %.1f V, no load\n" % ref.VDD)
        for w in ref.WIDTHS:
            for vt in ref.FLAVOURS:
                v = inverter(ng, lib, osdi, work, w, vt)
                data["inv_x1_%s_%s" % (w, vt)] = v
                name = "inv_x1 %s %s" % (w, vt)
                rail_samples = (("V(out)", 0, v["voh"]), ("V(out)", ref.VDD, v["vol"]),
                                ("I(VDD)", 0, v["ioff_n"]), ("I(VDD)", ref.VDD, v["ioff_p"]))
                missing = ["%s at A=%g V" % (trace, bias) for trace, bias, value in rail_samples
                           if not math.isfinite(value)]
                if missing:
                    rep.check("%s: missing %s" % (name, ", ".join(missing)), "derived", len(missing), 0, 0, "", 1)
                else:
                    rep.check("%s: both rails within %d mV" % (name, ref.VTC_RAIL_TOL * 1e3), "derived",
                              max(abs(ref.VDD - v["voh"]), abs(v["vol"])), 0, ref.VTC_RAIL_TOL, "V", 1,
                              "(VOH %.4f, VOL %.4f, VM %.4f V)" % (v["voh"], v["vol"], v["vm"]))
                rep.check("%s: peak gain" % name, "derived", v["gain"], ref.VTC_MIN_GAIN, float("inf"), "", 1)
                if (w, vt) == ref.CELL:
                    rep.check("%s: switching point" % name, "derived", v["vm"],
                              ref.VDD / 2 - ref.VTC_VM_TOL, ref.VDD / 2 + ref.VTC_VM_TOL, "V", 1,
                              "(VDD / 2 %+.4f V)" % (v["vm"] - ref.VDD / 2))

        print("\nRing oscillator: eleven %s %s inverters (reference.py)\n" % ref.CELL)
        g = ring(ng, lib, osdi, work)
        data["ring11"] = g
        need = max(ref.RING_CROSSINGS)
        rep.check("oscillates: rising crossings of VDD/2 up to %.0f ps" % (ref.RING["tstop"] * 1e12),
                  "derived", g["crossings"], need, float("inf"), "", 1,
                  "(%d crossings, %d open the window)" % (g["crossings"], need))
        if "periods" in g:
            drift = max(abs(t / g["period"] - 1) for t in g["periods"])
            note = "(window %.1f to %.1f ps, period %.4f ps, %.2f GHz, %.3f ps a stage)" % (
                g["window"][0] * 1e12, g["window"][-1] * 1e12, g["period"] * 1e12, g["freq"] / 1e9,
                g["stage"] * 1e12)
        else:
            drift, note = g["period"], "(no window: fewer than %d crossings)" % need
        rep.check("period: five periods agree within 1 %", "derived", drift, 0, ref.RO_PERIOD_TOL, "", 1, note)
        rep.check("nodes reach both rails within %d mV" % (ref.RO_RAIL_TOL * 1e3), "derived",
                  max(ref.VDD - g["vhigh"], g["vlow"]), -float("inf"), ref.RO_RAIL_TOL, "V", 1,
                  "(high %.4f, low %.4f V from %.0f ps on; past the rails through gate-drain coupling)"
                  % (g["vhigh"], g["vlow"], ref.RING["tstart"] * 1e12))

        print("\nNoise: the %s n-FET at Vg = %.1f V, BSIM-CMG 111.2.1's defaults (reference.py)\n"
              % (card(*ref.CELL), ref.NOISE_BIAS["vg"]))
        nz = noise(ng, lib, osdi, work)
        data["noise"] = nz
        lo, hi = ref.NYQUIST
        name = "Nyquist S_id/(4kT*gds) at Vds=0"
        ratio = nz.setdefault("nyquist_ratio", math.nan)
        if lo * ref.NYQUIST_MODEL_RATIO <= ratio <= hi * ref.NYQUIST_MODEL_RATIO:
            rep.known(name, ratio, lo, hi, "", 1, ref.NYQUIST_KNOWN)
        else:
            rep.check(name, "derived", ratio, lo, hi, "", 1)
        rep.check("flicker slope 1..100 Hz = -ef", "derived", nz["flicker_slope"],
                  -ref.EF - ref.FLICKER_SLOPE_TOL, -ref.EF + ref.FLICKER_SLOPE_TOL, "", 1,
                  "(BSIM-CMG default ef %.1f; cards set none)" % ref.EF)
        rep.info("total normalized noise at 1 MHz", nz["normalized_total_1MHz"], "", 1,
                 "(input PSD * gm / (4kT), includes flicker)")
        rep.info("total input noise PSD at 1 Hz", nz["sv_input_1Hz_V2"], "V2/Hz", 1,
                 "(BSIM-CMG default noia/noib/noic, not extracted: gap)")

    with tempfile.TemporaryDirectory(prefix="gt2n-sanity-") as work:
        interconnect(rep, ngdir, ng, work, data)

    # The Liberty scalar has no input condition. Report both simulated states.
    print("\nLiberty: cell_leakage_power of gt2_6t_inv_x1 in the ten libraries (reference.py)\n")
    leak = {}
    for w in ref.WIDTHS:
        for vt in ref.FLAVOURS:
            name = "%s_%s" % (w, vt)
            v = data["inv_x1_" + name]
            sha, published_uW = ref.LIBERTY_LEAKAGE[name]
            nmos_off, pmos_off = ref.VDD * v["ioff_n"], ref.VDD * v["ioff_p"]
            leak[name] = dict(library_sha256=sha, published_W=published_uW * 1e-6,
                              nmos_off_W=nmos_off, pmos_off_W=pmos_off)
            rep.info("%s published cell_leakage_power" % name, published_uW * 1e-6, "nW", 1e9,
                     "(simulated at A=0: %.4g nW, A=VDD: %.4g nW)" % (nmos_off * 1e9, pmos_off * 1e9))
    data["liberty_leakage"] = leak

    # What no source publishes: kept explicit, in the report and in the JSON.
    data["gaps"] = list(ref.GAPS)
    print("\nGaps (not estimated):")
    for gap in ref.GAPS:
        print("  - " + gap)
    return rep.summary(), data, rep.rows
