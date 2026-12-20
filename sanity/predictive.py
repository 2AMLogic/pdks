"""Mismatch and noise checks shared by the two predictive BSIM-CMG PDKs
(ASAP7, ASAP5). Each PDK's reference.py supplies the constants, their sources
and the gap list; see sanity/asap7/reference.py and sanity/asap5/reference.py.

Python 3.8+, stdlib only.
"""

import os
import re

from common import elmore_ladder, gap_check, load_interconnect, ngspice, render, results

# Parameters a card could use to describe variability (statistical functions
# and Monte Carlo hooks of HSPICE/Spectre/ngspice decks).
STATISTICAL = r"\b(agauss|gauss|aunif|unif|mc_\w+|mismatch\w*|monte\w*|sigma\w*|vary|lot|dev)\b\s*[=(/]"
NOISE_PARAMS = ("noia", "noib", "noic", "ntnoi", "ef", "em", "kf", "af", "lintnoi", "tnoimod")


def card_parameters(files):
    """Return the assigned names for each .MODEL and the file-wide statistical hit count."""
    models = []
    stat = 0
    for path in files:
        with open(path, errors="replace") as fh:
            lines = (re.split(r"\$|;|//", line, maxsplit=1)[0].strip() for line in fh)
            text = "\n".join(line for line in lines if line and not line.startswith(("*", "/*")))
        stat += len(re.findall("(?i)" + STATISTICAL, text))
        # Join '+' continuations to their statement before selecting .MODEL lines.
        for block in re.findall(r"(?im)^\.model[ \t]+.*", text.replace("\n+", " ")):
            models.append(set(re.findall(r"\b(\w+)[ \t]*=", block.lower())))
    return models, stat


def scan_cards(files):
    """(models, models with a noise parameter set, statistical hits) for BSIM-CMG 107."""
    models, stat = card_parameters(files)
    return len(models), sum(not params.isdisjoint(NOISE_PARAMS) for params in models), stat


NOISE_DECK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ngspice", "bsimcmg107", "noise.sp.in")


def run_noise(ng, ngdir, work, name, deck_vars, osdi, nfin, vg, vd):
    """Render the shared deck template ngspice/bsimcmg107/noise.sp.in and run it."""
    path = render(NOISE_DECK, work, name, **deck_vars, NGSPICE=ng, MODELS_DIR=os.path.join(ngdir, "models"), OSDI=osdi,
                  NFIN=nfin, VG=vg, VD=vd, VGLO=round(vg - 0.002, 6), VGHI=round(vg + 0.002, 6))
    return results(ngspice(ng, path, cwd=work))


def checks(rep, data, ref, card_files, ngdir, osdi, ng, work):
    print("\nMismatch and noise (predictive PDK: no measured statistics; reference.py)\n")
    models, noisy, stat = scan_cards(card_files)
    data["card_scan"] = dict(files=len(card_files), models=models, with_noise_params=noisy, statistical=stat)
    rep.check("cards: statistical/mismatch parameters", "derived", stat, 0, 0, "", 1,
              "(%d models in %d files; none, so no Monte Carlo deck)" % (models, len(card_files)))
    rep.check("cards: models setting a noise parameter", "derived", noisy, 0, 0, "", 1,
              "(%s default to BSIM-CMG 107's own values)" % "/".join(NOISE_PARAMS[:6]))
    rep.check("cards: model count", "derived", models, ref.CARD_MODELS, ref.CARD_MODELS, "", 1)

    b = ref.NOISE_BIAS
    r = run_noise(ng, ngdir, work, "noise", ref.NOISE_DECK_VARS, osdi, b["nfin"], b["vg"], b["vd"])
    data["noise"] = r
    lo, hi = ref.NYQUIST
    rep.check("Nyquist S_id/(4kT*gds) at Vds=0", "derived", r["nyquist_ratio"], lo, hi, "", 1,
              "(nmos_rvt nfin=%d, Vg %.2f V)" % (b["nfin"], b["vg"]))
    rep.check("flicker slope 1..100 Hz = -ef", "derived", r["flicker_slope"], -ref.EF - ref.FLICKER_SLOPE_TOL,
              -ref.EF + ref.FLICKER_SLOPE_TOL, "", 1, "(BSIM-CMG default ef %.1f; cards set none)" % ref.EF)
    rep.info("thermal gamma (total, 4kT*gamma*gm)", r["gamma_total"], "", 1,
             "(information; includes S/D resistor and gate-current shot noise)")
    rep.info("flicker level at 1 Hz (input, V^2/Hz)", r["sv_input_1Hz_V2"], "V2/Hz", 1,
             "(BSIM-CMG default noia/noib/noic, not extracted: gap)")
    print("\nGaps (not estimated):")
    for g in ref.GAPS:
        print("  - " + g)


def interconnect(ref, pdk, citation, rep, ngdir, ng, work, data):
    _, val, num, wire_inc = load_interconnect(ngdir, pdk)
    print("Interconnect: layer table vs %s (reference.py)\n" % citation)
    for lay, (w, p) in ref.METALS.items():
        rep.check("%s width" % lay, "published", num(lay, "width_min"), w, w, "nm", 1)
        rep.check("%s pitch" % lay, "published", num(lay, "pitch"), p, p, "nm", 1)
        sp, th = num(lay, "spacing_min"), num(lay, "thickness")
        rep.check("%s spacing = pitch - width" % lay, "derived", sp, p - w, p - w, "nm", 1)
        rep.check("%s thickness = %.0f x width" % (lay, ref.ASPECT), "derived", th, ref.ASPECT * w, ref.ASPECT * w, "nm", 1)
    for lay, w in ref.VIAS.items():
        rep.check("%s width" % lay, "published", num(lay, "width_min"), w, w, "nm", 1)
    expect = {(m, q) for m in ref.METALS for q in ref.GAP_QUANTITIES} | {(v, q) for v in ref.VIAS for q in ref.GAP_VIA_QUANTITIES}
    gap_check(rep, data, val, expect)
    print()
    elmore_ladder(rep, data, ng, wire_inc, work, ref.ELMORE_SEGMENTS, ref.ELMORE, ref.ELMORE_RSH,
                  ref.ELMORE_L, ref.ELMORE_W, ref.ELMORE_CPL, ref.ELMORE_RS, ref.ELMORE_CL, ref.ELMORE_TOL)
    print()
