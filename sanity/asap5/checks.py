"""ASAP5 r0p4 sanity checks: per-fin device parameters of all eight
nanowire FETs against Vashishtha and Clark 2022, Tables 8-9. Sources,
definitions and tolerances: reference.py. Run via sanity/run.py --pdk asap5.
"""

import glob
import os
import tempfile

import predictive
import reference as ref
from common import Report, at, mos_sweeps, ngspice, vt_cc

CITATION = "[MEJ22] Table 5 and section 5.1"
DECKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decks")


def run(prefix, ng):
    models = os.path.join(prefix, "asap5", "ngspice", "models", "asap5.lib")
    osdi = os.path.join(prefix, "tools", "bsimcmg107", "bsimcmg107.osdi")
    for f in (models, osdi):
        if not os.path.exists(f):
            raise SystemExit("not found: %s (run bootstrap.sh --pdk asap5)" % f)
    header = '.lib "%s" tt' % models
    rep, data = Report(), {}
    print("ASAP5 TT, %d C, VDD %.2f V, per fin (nfin = 2 nanowires). "
          "Sources: sanity/asap5/reference.py\n" % (ref.TEMP, ref.VDD))
    t = ref.TOL
    with tempfile.TemporaryDirectory(prefix="asap5-sanity-") as work:
        for dev, p in ref.DEVICES.items():
            pol = -1 if dev.startswith("p") else 1
            # No check reads vg_aux. vd_full gives the Idsat/Idlin ratio.
            sw = mos_sweeps(ng, work, dev, header, "N1 d g s 0 %s nfin=2" % dev, pol, ref.VDD,
                            0.05, None, ref.VDD, ref.TEMP, pre="pre_osdi '%s'" % osdi)
            vtl, vts = vt_cc(*sw["vg_lin"], ref.ICC), vt_cc(*sw["vg_sat"], ref.ICC)
            m = dict(
                idsat=at(*sw["vg_sat"], ref.VDD) * 1e6,
                ioff=at(*sw["vg_sat"], 0.0) * 1e12,
                vtsat=vts,
                dibl=1000 * (vtl - vts) / (ref.VDD - 0.05),
                ss=1000 * (vt_cc(*sw["vg_sat"], ref.ICC) - vt_cc(*sw["vg_sat"], ref.ICC / 10)),
                idsat_over_idlin=at(*sw["vd_full"], ref.VDD) / at(*sw["vd_full"], 0.05),
            )
            data[dev] = m
            for q, unit, rel in (("idsat", "uA", True), ("ioff", "pA", True), ("vtsat", "V", False),
                                 ("dibl", "mV/V", False), ("ss", "mV/dec", False)):
                lo, hi = (p[q] * (1 - t[q]), p[q] * (1 + t[q])) if rel else (p[q] - t[q], p[q] + t[q])
                name = "%s %s" % (dev, q)
                if (dev, q) in ref.KNOWN_DEVIATIONS:
                    rep.known(name, m[q], lo, hi, unit, 1, ref.KNOWN_DEVIATIONS[(dev, q)])
                else:
                    rep.check(name, "published", m[q], lo, hi, unit, 1)
            if dev in ref.IDSAT_OVER_IDLIN:
                rep.info(dev + " Idsat/Idlin", m["idsat_over_idlin"], "", 1,
                         "(paper %.2f, bias unstated)" % ref.IDSAT_OVER_IDLIN[dev])
            print()

        # Corners: [MEJ22] Fig. 16 shows them only as plots, so the check is
        # derived: Idsat orders ss < slow-mixed < tt < fast-mixed < ff. The
        # first letter of a corner is the nFET's, so an nFET is fast in fs,
        # a pFET in sf.
        print("Corners: ordering (derived; the paper plots corners, no table)\n")
        for dev in ref.DEVICES:
            pol = -1 if dev.startswith("p") else 1
            ids = {}
            for c in ("ss", "sf", "tt", "fs", "ff"):
                if c == "tt":
                    ids[c] = data[dev]["idsat"]
                    continue
                # Only Idsat is read here, so the deck stops at vg_sat.
                sw = mos_sweeps(ng, work, "%s_%s" % (dev, c), '.lib "%s" %s' % (models, c),
                                "N1 d g s 0 %s nfin=2" % dev, pol, ref.VDD, 0.05, None, ref.VDD, ref.TEMP,
                                pre="pre_osdi '%s'" % osdi, last="vg_sat")
                ids[c] = at(*sw["vg_sat"], ref.VDD) * 1e6
            data[dev + "_corners_idsat_uA"] = ids
            fast, slow = ("fs", "sf") if pol > 0 else ("sf", "fs")
            order = [ids[c] for c in ("ss", slow, "tt", fast, "ff")]
            rep.check("%s Idsat ss<%s<tt<%s<ff" % (dev, slow, fast), "derived",
                      float(all(a < b for a, b in zip(order, order[1:]))), 1, 1, "", 1,
                      "(%s uA)" % " / ".join("%.1f" % v for v in order))

        cards = sorted(glob.glob(os.path.join(prefix, "asap5", "asap5", ref.CARD_DIR, "*_210623a.pm")))
        predictive.checks(rep, data, ref, cards, os.path.join(prefix, "asap5", "ngspice"), osdi, ng, work)
        predictive.interconnect(ref, "asap5", CITATION, rep, os.path.join(prefix, "asap5", "ngspice"), ng, work, data)

    return rep.summary(), data, rep.rows
