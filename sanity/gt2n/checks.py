"""GT2N sanity checks: the installed TT cards at their nominal bias. Every
check is derived from the pinned cards (reference.py); no published device
value is compared yet. Run via sanity/run.py --pdk gt2n.
"""

import math
import os
import re
import tempfile

import reference as ref
from common import Report, ngspice, render, results

DECKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decks")
MODEL = re.compile(r"(?im)^\.model\s+(\S+)\s+bsimcmg_va")
TERM = re.compile(r"([+-]?)(\d+(?:\.\d*)?(?:\*\*[+-]?\d+(?:\.\d*)?)?)")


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
                  TEMP=ref.TEMP, DEVICES="".join(devs), MEASURE_ON="".join(on + geometry + quoted),
                  GATE_OFF="\n".join(gates_off), MEASURE_OFF="".join(off))


def measurements(log):
    """The deck's RESULT values, or a stop naming every one that is missing
    or not a finite number."""
    want = ["%s_%s" % (s, d) for d in ref.DEVICES for s in ("on", "off", "vth")]
    want += ["%s_%s" % (name, d) for d in ref.DEVICES for name in ref.QUOTED[d.rsplit("_", 1)[1]]]
    want += ["%s_%s" % (s, d) for d in ref.DEVICES[:2] for s in ("l", "nfin")]
    r = results(log)
    bad = [k for k in want if k not in r or not math.isfinite(r[k])]
    if bad:
        raise SystemExit("gt2n: %d of %d expected measurements missing or not a number; "
                         "first: %s" % (len(bad), len(want), " ".join(bad[:12])))
    return r


def run(prefix, ng):
    ngdir = os.path.join(prefix, "gt2n", "ngspice")
    models = os.path.join(ngdir, "models")
    osdi = os.path.join(prefix, "tools", "bsimcmg111", "bsimcmg111.osdi")
    for f in (os.path.join(models, "gt2n.lib"), osdi):
        if not os.path.exists(f):
            raise SystemExit("not found: %s (run bootstrap.sh --pdk gt2n)" % f)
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
        path = deck(work, '.lib "%s" tt' % os.path.join(models, "gt2n.lib"), "pre_osdi '%s'" % osdi)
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
            vth = [data["gt2_%s_%s_%s" % (w, vt, p)]["vth"] for vt in ref.FLAVOURS]
            rep.check("%s %s: |Vth| rises elvt < ulvt < lvt < svt < hvt" % (w, p), "derived",
                      float(all(a < b for a, b in zip(vth, vth[1:]))), 1, 1, "", 1,
                      "(%s V)" % " / ".join("%.3f" % v for v in vth))

    # Width: the w31 card is the w13 card with a 31 nm sheet for a 13 nm one.
    for p in ref.POLARITY:
        ratios = [abs(data["gt2_w31_%s_%s" % (vt, p)]["ids_on"]) / abs(data["gt2_w13_%s_%s" % (vt, p)]["ids_on"])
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

    return rep.summary(), data, rep.rows
