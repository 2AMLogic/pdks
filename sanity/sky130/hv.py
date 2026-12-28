"""SKY130 5 V (g5v0d10v5) and native nFET checks: threshold voltage and
saturation current against SkyWater's tables. Sources and definitions:
hv_reference.py. Called by checks.py (sanity/run.py --pdk sky130).
"""

import os

import hv_reference as ref
from common import at, ngspice, read_xy, vt_max_gm
from reference import CORNER_TOL


def simulate(ng, work, lib, corner, sizes, spiceinit):
    """Vt and Idsat of every (device, W, L) in `sizes` under one library
    corner, all in ONE deck: the library is read once, which dominates the run
    time. Each instance has its own gate, drain and source sources, and the
    others sit at 0 V while one is swept. Returns {size: {quantity: value}}."""
    deck = ["* SKY130 5 V and native transistors (sanity/sky130/hv.py)", '.lib "%s" %s' % (lib, corner),
            ".temp %g" % ref.TEMP]
    control = ["set wr_singlescale"]
    for i, (dev, w, l) in enumerate(sizes):
        pol = -1 if dev.startswith("p") else 1
        deck += ["X{0} d{0} g{0} s{0} 0 sky130_fd_pr__{1} w={2:g} l={3:g}".format(i, dev, w, l),
                 "vd{0} d{0} 0 0".format(i), "vg{0} g{0} 0 0".format(i), "vs{0} s{0} 0 0".format(i)]
        for tag, vds in (("lin", ref.VDS_LIN), ("sat", ref.VDD[dev])):
            control += ["alter vd%d dc = %g" % (i, pol * vds),
                        "dc vg%d %g %g %g" % (i, pol * ref.VGSTART, pol * ref.VDD[dev], pol * ref.VSTEP),
                        "wrdata hv_%s.%s%d i(vs%d)" % (corner, tag, i, i),
                        "alter vd%d dc = 0" % i, "alter vg%d dc = 0" % i]
    path = os.path.join(work, "hv_%s.sp" % corner)
    with open(path, "w") as f:
        f.write("\n".join(deck + [".control"] + control + [".endc", ".end", ""]))
    ngspice(ng, path, cwd=work, spiceinit=spiceinit)
    out = {}
    for i, (dev, w, l) in enumerate(sizes):
        pol = -1 if dev.startswith("p") else 1
        lin, sat = (read_xy(os.path.join(work, "hv_%s.%s%d" % (corner, tag, i)), pol) for tag in ("lin", "sat"))
        out[dev, w, l] = dict(vt=vt_max_gm(*lin, ref.VDS_LIN), idsat=at(*sat, ref.VDD[dev]))
    return out


def judge(rep, key, label, value, lo, hi, unit, scale, note):
    """One report row. `value`, `lo` and `hi` come in SI units; `scale` turns
    them into `unit` here, because Report stores the numbers it is given (its
    own scale only affects printing) and the site shows them with that unit."""
    value, lo, hi = value * scale, lo * scale, hi * scale
    if key in ref.KNOWN_DEVIATIONS:
        rep.known(label, value, lo, hi, unit, 1, ref.KNOWN_DEVIATIONS[key])
    else:
        rep.check(label, "published", value, lo, hi, unit, 1, note)


def run(rep, data, lib, ng, work, spiceinit):
    print("\n5 V and native transistors, %g C (sanity/sky130/hv_reference.py)\n" % ref.TEMP)
    sizes = list(dict.fromkeys((dev, w, l) for _, dev, w, l, *_ in ref.ROWS))
    info = [(dev, w, l) for _, dev, w, l in ref.INFO_SIZES]
    tt = simulate(ng, work, lib, "tt", sizes + info, spiceinit)
    for row, dev, w, l, qty, lo, hi, model in ref.ROWS:
        v = tt[dev, w, l][qty]
        label = "%s %s %g/%g %s" % (row, dev, w, l, "Vt" if qty == "vt" else "Idsat")
        data[label] = v
        unit, scale = ("V", 1) if qty == "vt" else ("mA", 1e3)
        judge(rep, (row, dev, "tt"), label, v, lo, hi, unit, scale,
              "(TT column %.4g %s, Vds %g V)" % (model["tt"] * scale, unit,
                                                 ref.VDS_LIN if qty == "vt" else ref.VDD[dev]))
    for row, dev, w, l in ref.INFO_SIZES:
        v = tt[dev, w, l]["idsat"]
        data["%s %s %g/%g Idsat" % (row, dev, w, l)] = v
        rep.info("%s %s %g/%g Idsat" % (row, dev, w, l), v, "mA", 1e3, "(size not in the table; information only)")

    cornered = [r for r in ref.ROWS if set(ref.CORNERS) <= set(r[7])]
    sizes = list(dict.fromkeys((dev, w, l) for _, dev, w, l, *_ in cornered))
    for corner in ref.CORNERS:
        sim = simulate(ng, work, lib, corner, sizes, spiceinit)
        for row, dev, w, l, qty, _, _, model in cornered:
            label = "%s %s %g/%g %s %s" % (row, dev, w, l, corner, "Idsat/TT" if qty == "idsat" else "Vt-TT")
            if qty == "idsat":
                v, want, unit = sim[dev, w, l][qty] / tt[dev, w, l][qty], model[corner] / model["tt"], "x TT"
                lo, hi = want * (1 - CORNER_TOL[qty]), want * (1 + CORNER_TOL[qty])
            else:
                v, want, unit = sim[dev, w, l][qty] - tt[dev, w, l][qty], model[corner] - model["tt"], "V vs TT"
                lo, hi = want - CORNER_TOL[qty], want + CORNER_TOL[qty]
            data[label] = v
            judge(rep, (row, dev, corner), label, v, lo, hi, unit, 1, "(table %+.3f)" % want)

    print("\nTable rows not compared:")
    for line in ref.LEFT_OUT:
        print("  - " + line)
