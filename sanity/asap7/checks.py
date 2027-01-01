"""ASAP7 r1p7 sanity checks: device I-V against Clark et al. 2016, plus
inverter VTC, FO4, an 11-stage ring oscillator, the interconnect table
and derived noise checks (no mismatch statistics exist). Sources, extraction
definitions and tolerances: reference.py. Run via sanity/run.py --pdk asap7.
"""

import glob
import os
import tempfile

import predictive
import reference as ref
from common import MOS_SWEEPS, Report, at, mos_sweeps, ngspice, read_xy, render, results, ss_decade, vt_cc

CITATION = "[MEJ16] Table 1 and section 4.4"
DECKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decks")


def sweeps(ng, models, osdi, work, device, tag=None, last=MOS_SWEEPS[-1]):
    """One device's sweeps under one model file, through `last`."""
    pol = -1 if device.startswith("pmos") else 1
    # Current is measured at the SOURCE (i(vs)), not the drain: [MEJ16]'s Ioff
    # values equal the model's channel current IDS exactly, i.e. they exclude
    # gate-induced drain leakage (GIDL), which flows into the drain terminal.
    # One fin, l = 20n drawn (the cell libraries' value; the cards add xl = 1n,
    # giving the paper's 21 nm actual gate length). No aux sweep is needed,
    # and Ioff is read at Vgs = 0, Vds = VDD.
    return mos_sweeps(ng, work, tag or device, '.include "%s"' % models,
                      "N1 d g s 0 %s l=20n nfin=1" % device, pol, ref.VDD,
                      0.05, None, ref.VDD, 25, imeas="i(vs)", pre="pre_osdi '%s'" % osdi, last=last)


def idsat_ioff(sat):
    """Idsat (Vgs = VDD) and Ioff (Vgs = 0) from the vg_sat sweep, Vds = VDD."""
    return at(*sat, ref.VDD), at(*sat, 0.0)


def characterise(ng, models, osdi, work, device):
    sw = sweeps(ng, models, osdi, work, device)
    lin, sat, vd_full = sw["vg_lin"], sw["vg_sat"], sw["vd_full"]
    vdd, h = ref.VDD, ref.VDD / 2
    idsat, ioff = idsat_ioff(sat)
    vtlin, vtsat = vt_cc(*lin, ref.ICC), vt_cc(*sat, ref.ICC)
    return dict(
        idsat=idsat,
        ieff=(at(*vd_full, h) + at(*sat, h)) / 2,
        ioff=ioff,
        vtlin=vtlin,
        vtsat=vtsat,
        ss=ss_decade(*sat, ref.ICC),
        # the 0.85 V span is an assumed extraction definition, not the paper's
        # own bias points; reference.py documents how it was recovered
        dibl=1000 * (vtlin - vtsat) / ref.DIBL_VDS_SPAN,
        idsat_over_idlin=at(*vd_full, vdd) / at(*vd_full, 0.05),
        # the Id-Vg and Id-Vd sweeps must agree where they meet, (VDD, VDD)
        sweep_mismatch=abs(at(*vd_full, vdd) - idsat) / idsat,
    )


def vtc(ng, models, osdi, work, vt):
    out = os.path.join(work, "vtc_" + vt)
    ngspice(ng, render(os.path.join(DECKS, "inverter_vtc.sp"), work, "vtc_" + vt, MODELS=models, OSDI=osdi,
                       VT=vt, VDD=ref.VDD, OUT=out))
    vin, vout = read_xy(out + ".vtc")
    vm = next(vin[i] for i in range(len(vin)) if vout[i] <= vin[i])
    gain = max(abs((vout[i + 1] - vout[i]) / (vin[i + 1] - vin[i])) for i in range(len(vin) - 1))
    return dict(vm=vm, gain=gain, voh=vout[0], vol=vout[-1])


def fo4(ng, models, osdi, work, vt):
    r = results(ngspice(ng, render(os.path.join(DECKS, "fo4.sp"), work, "fo4_" + vt, MODELS=models, OSDI=osdi,
                                   VT=vt, VDD=ref.VDD, VMID=ref.VDD / 2)))
    return dict(tphl=r["tphl"], tplh=r["tplh"], fo4=(r["tphl"] + r["tplh"]) / 2)


def ring(ng, models, osdi, work, vt):
    r = results(ngspice(ng, render(os.path.join(DECKS, "ring11.sp"), work, "ring11_" + vt, MODELS=models, OSDI=osdi,
                                   VT=vt, VDD=ref.VDD, VMID=ref.VDD / 2)))
    period = r["five_periods"] / 5
    return dict(period=period, freq=1 / period, stage=period / (2 * ref.RO_STAGES))



def run(prefix, ng):
    models = os.path.join(prefix, "asap7", "ngspice", "models", "7nm_TT.pm")
    osdi = os.path.join(prefix, "tools", "bsimcmg107", "bsimcmg107.osdi")
    for f in (models, osdi):
        if not os.path.exists(f):
            raise SystemExit("not found: %s (run bootstrap.sh --pdk asap7)" % f)
    rep = Report()
    data = {}
    with tempfile.TemporaryDirectory(prefix="asap7-sanity-") as work:
        print("ASAP7 TT, 25 C, VDD %.2f V. Sources and tolerances: sanity/asap7/reference.py\n" % ref.VDD)
        for dev, pub in ref.DEVICES.items():
            m = characterise(ng, models, osdi, work, dev)
            data[dev] = m
            t = ref.TOL
            rep.check(dev + " Idsat", "published", m["idsat"], pub["idsat"] * (1 - t["idsat"]), pub["idsat"] * (1 + t["idsat"]), "uA", 1e6)
            rep.check(dev + " Ieff", "published", m["ieff"], pub["ieff"] * (1 - t["ieff"]), pub["ieff"] * (1 + t["ieff"]), "uA", 1e6)
            rep.check(dev + " Ioff", "published", m["ioff"], pub["ioff"] / 10 ** t["ioff_dec"], pub["ioff"] * 10 ** t["ioff_dec"], "nA", 1e9)
            rep.check(dev + " Vtlin", "published", m["vtlin"], pub["vtlin"] - t["vt"], pub["vtlin"] + t["vt"], "V", 1)
            rep.check(dev + " Vtsat", "published", m["vtsat"], pub["vtsat"] - t["vt"], pub["vtsat"] + t["vt"], "V", 1)
            rep.check(dev + " SS", "published", m["ss"], pub["ss"] - t["ss"], pub["ss"] + t["ss"], "mV/dec", 1)
            rep.check(dev + " Id-Vg/Id-Vd agree", "derived", m["sweep_mismatch"], 0, 1e-3, "", 1)
            rep.check(dev + " DIBL", "published", m["dibl"], pub["dibl"] - t["dibl"], pub["dibl"] + t["dibl"], "mV/V", 1,
                      "(/ %.2f V assumed, not stated: see reference.py)" % ref.DIBL_VDS_SPAN)
            rep.info(dev + " Idsat/Idlin", m["idsat_over_idlin"], "", 1, "(paper's design target ~%.1f)" % ref.IDSAT_OVER_IDLIN)
            print()

        v = vtc(ng, models, osdi, work, "rvt")
        data["vtc_rvt"] = v
        rep.check("INVx1 RVT VTC switching point", "derived", v["vm"], ref.VDD / 2 - ref.VTC_VM_TOL, ref.VDD / 2 + ref.VTC_VM_TOL, "V", 1)
        rep.check("INVx1 RVT VTC peak gain", "derived", v["gain"], ref.VTC_MIN_GAIN, float("inf"), "", 1)
        rep.check("INVx1 RVT VTC VOH", "derived", v["voh"], ref.VDD - ref.VTC_RAIL_TOL, ref.VDD, "V", 1)
        rep.check("INVx1 RVT VTC VOL", "derived", v["vol"], 0, ref.VTC_RAIL_TOL, "V", 1)
        print()

        fo4s = {}
        for vt, pub in ref.FO4_POSTLAYOUT.items():
            f = fo4(ng, models, osdi, work, vt)
            data["fo4_" + vt] = f
            fo4s[vt] = f["fo4"]
            rep.check("FO4 delay %s (pre-layout)" % vt.upper(), "bound", f["fo4"], pub * ref.FO4_LOWER_FRACTION, pub, "ps", 1e12)
        rep.check("FO4 ordering RVT > LVT > SLVT", "derived", float(fo4s["rvt"] > fo4s["lvt"] > fo4s["slvt"]), 1, 1, "", 1)
        print()

        r = ring(ng, models, osdi, work, "rvt")
        data["ring11_rvt"] = r
        lo, hi = ref.RO_FO1_OVER_FO4
        rep.check("11-stage RO RVT stage delay / FO4", "derived", r["stage"] / fo4s["rvt"], lo, hi, "", 1,
                  "(f = %.2f GHz, stage %.2f ps)" % (r["freq"] / 1e9, r["stage"] * 1e12))
        print()

        # Corners: [MEJ16] shows FF/SS only as plots (Figs. 9-10), so the
        # check is derived: Idsat and Ioff order SS < TT < FF for every device.
        print("Corners: SS < TT < FF ordering (derived; the paper plots corners, no table)\n")
        mdir = os.path.dirname(models)
        for dev in ref.DEVICES:
            cs = {}
            for c in ("SS", "TT", "FF"):
                if c == "TT":
                    idsat, ioff = data[dev]["idsat"], data[dev]["ioff"]
                else:
                    # Both values come from vg_sat, so a corner's deck stops there.
                    sw = sweeps(ng, os.path.join(mdir, "7nm_%s.pm" % c), osdi, work, dev, dev + "_" + c, last="vg_sat")
                    idsat, ioff = idsat_ioff(sw["vg_sat"])
                cs[c] = dict(idsat=idsat, ioff=ioff)
            data[dev + "_corners"] = cs
            ok = all(cs["SS"][q] < cs["TT"][q] < cs["FF"][q] for q in ("idsat", "ioff"))
            rep.check("%s SS<TT<FF (Idsat, Ioff)" % dev, "derived", float(ok), 1, 1, "", 1,
                      "(Idsat %.1f / %.1f / %.1f uA)" % tuple(cs[c]["idsat"] * 1e6 for c in ("SS", "TT", "FF")))

        predictive.interconnect(ref, "asap7", CITATION, rep, os.path.join(prefix, "asap7", "ngspice"), ng, work, data)

        cards = sorted(glob.glob(os.path.join(prefix, "asap7", "asap7_pdk_r1p7", "models", "hspice", "7nm_*_160803.pm")))
        ngdir = os.path.join(prefix, "asap7", "ngspice")
        predictive.checks(rep, data, ref, cards, ngdir, osdi, ng, work)

    return rep.summary(), data, rep.rows
