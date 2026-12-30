#!/usr/bin/env python3
"""Deterministic SPICE curve-tracer & audit-matrix data builder for pdks.2amlogic.com.

Extracts derived curve coordinates, 10 MHz 2-port .ac Y-parameter gm/Id tables,
IHP SG13G2 npn13G2 (353 GHz SiGe HBT) Gummel & fT sweeps, IC-CAP measured
silicon reference points, BEOL interconnect stackups (pdks/*/interconnect.csv),
and CI sanity audit verdicts into:

  - site/data/pdk_instrument.json   (compact quantized JSON)
  - site/assets/subthreshold.svg    (dark-mode vector figure for README.md)

Strict provenance & licensing guardrails (CLAUDE.md):
  - Emits ONLY derived simulation coordinates, cited spec windows, and repo-authored
    netlist templates. Never embeds or redistributes upstream model card text.
  - Unpublished BEOL / mismatch / noise quantities remain explicit "gap" entries
    and are never estimated.

Usage:
  SHA=$(gh run view "$RUN" --json headSha --jq .headSha)
  gh run download "$RUN" --pattern 'sanity-*-ubuntu-24.04' --dir "$CI_DIR"
  python3 scripts/build_site_data.py --prefix "$PDK_ROOT" --ci-dir "$CI_DIR" --ci-run "$RUN" --ci-commit "$SHA"
  python3 scripts/build_site_data.py --validate-only
  python3 scripts/build_site_data.py --fix-hashes
"""

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
import re
import sys
import tempfile
from collections import Counter

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "sanity"))

from common import at, ngspice, read_xy, ss_decade, ss_min, vt_cc, vt_max_gm  # noqa: E402

# Use the same Markdown parser as the CI sanity jobs.
_spec = importlib.util.spec_from_file_location(
    "check_readme_counts", os.path.join(REPO_ROOT, "scripts", "check-readme-counts.py")
)
readme_counts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(readme_counts)

CACHE_BUSTED_ASSETS = [
    ("styles.css", ("site", "styles.css")),
    ("app.js", ("site", "app.js")),
    ("data/pdk_instrument.json", ("site", "data", "pdk_instrument.json")),
]


def qfloat(val, sig=4):
    """Quantize a float to `sig` significant digits for compact JSON."""
    if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
        return None
    if val == 0:
        return 0.0
    return float(f"{val:.{sig}g}")


def qlist(vals, sig=4):
    return [qfloat(v, sig) for v in vals]


# Ordered by nominal process node, smallest first.
PDK_META = [
    {
        "id": "gt2n",
        "label": "2 nm GT2N",
        "short": "GT2N",
        "node_nm": 2,
        "node_label": "2 nm",
        "arch": "GAA nanosheet (3-stack)",
        "foundry": "Georgia Tech",
        "models": "BSIM-CMG 111 (OSDI)",
        "vdd": 0.7,
        "fetched": "53 KB",
        "license": "BSD-3-Clause",
        "predictive": True,
        "pin": "GT2N @ fe179cb2 + BSIM-CMG 111.2.1",
        "citation": "Jang et al., GT2N, IEEE ISCAS 2026. Device data from the pinned TT cards.",
        "rosetta": {
            "prefix": "N (OSDI)",
            "load": '.lib "$PDK_ROOT/gt2n/ngspice/models/gt2n.lib" tt',
            "instance": "Nn1 d g s 0 0 gt2_w31_lvt_nmos",
            "units": "w13 and w31 select 13 and 31 nm sheets. Each stack has 3 sheets and L = 14 nm.",
            "spiceinit": "osdi $PDK_ROOT/tools/bsimcmg111/bsimcmg111.osdi",
            "mismatch": "GAP — the threshold shifts are fixed, with no statistical parameters",
            "noise": "BSIM-CMG defaults (ef=1.0), published level GAP, Nyquist DEV",
            "landmines": [
                "Load bsimcmg111.osdi for GT2N. ASAP5 and ASAP7 use version 107.",
                "Use five nodes: drain, gate, source, substrate and thermal. Ground the last two.",
                "Select width and threshold by model name. Only TT is published.",
            ],
        },
    },
    dict(
        id="asap5",
        label="5 nm ASAP5",
        short="ASAP5",
        node_nm=5,
        node_label="5 nm",
        arch="GAA Nanowire (2-stack)",
        foundry="ASU Predictive (r0p4)",
        models="BSIM-CMG 107 (OSDI)",
        vdd=0.7,
        fetched="0.3 MB",
        license="BSD-3-Clause",
        predictive=True,
        pin="asap5 @ 97962f34 + BSIM-CMG 107.0.0",
        citation="Vashishtha & Clark, Microelectron. J. 126 (2022) 105481",
        rosetta=dict(
            prefix="N (OSDI)",
            load='.lib "$PDK_ROOT/asap5/ngspice/models/asap5.lib" tt',
            instance="Nn1 d g s 0 nmos_rvt nfin=2",
            units="nfin counts nanowires (1 fin = 2 stacked cylinders); L defaults to card 14 nm",
            spiceinit="osdi $PDK_ROOT/tools/bsimcmg107/bsimcmg107.osdi",
            mismatch="GAP — predictive cards carry 0 statistical parameters",
            noise="BSIM-CMG generic defaults (ef=1.0); no published level (GAP)",
            landmines=[
                "Devices are OSDI instances: use N prefix (Nn1), never M1.",
                "One physical fin in [MEJ22] is a 2-nanowire vertical stack (geomod=3): pass nfin=2 per fin.",
                "Preload bsimcmg107.osdi via .spiceinit (`osdi ...`) or `.control` (`pre_osdi ...`).",
            ],
        ),
    ),
    dict(
        id="asap7",
        label="7 nm ASAP7",
        short="ASAP7",
        node_nm=7,
        node_label="7 nm",
        arch="FinFET",
        foundry="ASU / Arm Predictive (r1p7)",
        models="BSIM-CMG 107 (OSDI)",
        vdd=0.7,
        fetched="9 MB",
        license="BSD-3-Clause",
        predictive=True,
        pin="asap7_pdk_r1p7 @ 58d72c9d + BSIM-CMG 107.0.0",
        citation="Clark et al., Microelectron. J. 53 (2016) 105-115",
        rosetta=dict(
            prefix="N (OSDI)",
            load='.lib "$PDK_ROOT/asap7/ngspice/models/asap7.lib" tt',
            instance="Nn1 d g s 0 nmos_rvt l=20n nfin=3",
            units="SI metres on L (l=20n drawn -> 21 nm actual via xl=1n); integer nfin",
            spiceinit="osdi $PDK_ROOT/tools/bsimcmg107/bsimcmg107.osdi",
            mismatch="GAP — predictive cards carry 0 statistical parameters",
            noise="BSIM-CMG generic defaults (ef=1.0); no published level (GAP)",
            landmines=[
                "Use N prefix (Nn1) for OSDI BSIM-CMG instances and pass l=20n explicitly.",
                "Measure channel Ioff at the source terminal i(vs) to exclude drain-side GIDL.",
                "HSPICE `version = 107` emits one harmless `unrecognized parameter` warning per model.",
            ],
        ),
    ),
    dict(
        id="sky130",
        label="130 nm SKY130",
        short="SKY130",
        node_nm=130,
        node_label="130 nm",
        arch="Planar CMOS + Local Interconnect",
        foundry="SkyWater (sky130A / open_pdks)",
        models="BSIM4.5 (ngspice native, binned)",
        vdd=1.8,
        fetched="21 MB",
        license="Apache-2.0",
        predictive=False,
        pin="open_pdks f6eeac7 / sky130_fd_pr 403964dc",
        citation="SkyWater SKY130 PDK Device Details & Periphery Rules (7198cf64)",
        rosetta=dict(
            prefix="X (subckt)",
            load='.lib "$PDK_ROOT/sky130/sky130A/libs.tech/ngspice/sky130.lib.spice" tt',
            instance="X1 d g s 0 sky130_fd_pr__nfet_01v8 w=1 l=0.15 mult=1",
            units="MICROMETRES WITHOUT SUFFIX (w=1 l=0.15 means 1 um x 0.15 um!)",
            spiceinit="set ngbehavior=hsa\nset ng_nomodcheck",
            mismatch='.lib ".../sky130.lib.spice" tt_mm  (sets mc_mm_switch=1; scale area via mult=)',
            noise="BSIM4 fnoimod=1, tnoimod=1 (ef=0.84); published level is GAP (gamma=2.05 DEV)",
            landmines=[
                "UNIT TRAP: SKY130 sets scale=1e-6 under ngbehavior=hsa — writing w=1u l=0.15u creates a 10^-12 m transistor!",
                "Requires `set ngbehavior=hsa` and `set ng_nomodcheck` in .spiceinit.",
                "Parameter sizes `w={w}` on a bin edge bind the bin BELOW the edge; literals `w=1` bind AT/ABOVE (#132).",
            ],
        ),
    ),
    dict(
        id="ihp-sg13g2",
        label="130 nm BiCMOS SG13G2",
        short="SG13G2",
        node_nm=130,
        node_label="130 nm BiCMOS",
        arch="SiGe BiCMOS (353 GHz HBT + CMOS)",
        foundry="IHP Microelectronics (v0.3.0)",
        models="PSP 103.6 (OSDI) + VBIC HBT",
        vdd=1.2,
        fetched="3 MB",
        license="Apache-2.0 / ECL-2.0",
        predictive=False,
        pin="IHP-Open-PDK v0.3.0 @ 5cccb161",
        citation="IHP SG13G2 Process Spec Rev. 1.2 & Layout Rules Rev. 0.4 + IC-CAP Silicon",
        rosetta=dict(
            prefix="X (subckt)",
            load='.lib "$PDK_ROOT/ihp-sg13g2/IHP-Open-PDK/ihp-sg13g2/libs.tech/ngspice/models/cornerMOSlv.lib" mos_tt',
            instance="X1 d g s 0 sg13_lv_nmos w=1u l=0.13u ng=1 m=1",
            units="SI metres with suffix (`w=1u l=0.13u`); HBT uses `X1 c b e s npn13G2 Nx=1`",
            spiceinit="osdi .../psp103.osdi (+ psp103_nqs, r3_cmc, mosvar)",
            mismatch='.lib ".../cornerMOSlv.lib" mos_tt_mismatch  with instance `mm_ok=1` (default 1 in SG13G2)',
            noise="PSP 103 (LV pMOS fnto=1.85, HV pMOS efo=1.152); published level is GAP",
            landmines=[
                "3.3 V HV MOS lives in `cornerMOShv.lib` (`sg13_hv_nmos`, min L=0.45u; `sg13_hv_pmos`, min L=0.40u).",
                "Preload compiled OSDI binaries (`psp103.osdi`, `r3_cmc.osdi`, `mosvar.osdi`) via .spiceinit.",
                "Pass `mm_ok=1` explicitly on mismatch runs so decks Stay portable with SG13CMOS5L.",
            ],
        ),
    ),
    dict(
        id="ihp-sg13cmos5l",
        label="130 nm SG13CMOS5L",
        short="SG13CMOS5L",
        node_nm=130,
        node_label="130 nm 5L",
        arch="Planar 5-Metal CMOS",
        foundry="IHP Microelectronics",
        models="PSP 103.8.2 (OSDI)",
        vdd=1.2,
        fetched="5 MB",
        license="Apache-2.0 / ECL-2.0",
        predictive=False,
        pin="IHP-Open-PDK dev @ 8e07a1f1",
        citation="IHP SG13CMOS5L Process Spec Rev. 0.2 & Layout Rules Rev. 0.1",
        rosetta=dict(
            prefix="X (subckt)",
            load='.lib "$PDK_ROOT/ihp-sg13cmos5l/IHP-Open-PDK/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerMOSlv.lib" mos_tt',
            instance="X1 d g s 0 sg13_lv_nmos w=1u l=0.13u ng=1 m=1",
            units="SI metres with suffix (`w=1u l=0.13u`); 5-metal BEOL (M1-M4 + TM1, no HBT/MIM)",
            spiceinit="osdi .../psp103.osdi (+ psp103_nqs, r3_cmc, mosvar, cap_cmom)",
            mismatch='.lib ".../cornerMOSlv.lib" mos_tt_mismatch  with explicit `mm_ok=1` (default is 0!)',
            noise="PSP 103.8.2 (identical parm cards to SG13G2; leakage differs slightly from 103.6)",
            landmines=[
                "MISMATCH TRAP: `mm_ok` defaults to 0 in SG13CMOS5L (unlike 1 in SG13G2) — omitting `mm_ok=1` gives zero spread!",
                "Upstream ships Linux-x86_64 `.osdi` files in-tree; bootstrap compiles host-native generic `.osdi`s instead.",
                "BEOL stops at Metal4 + TopMetal1; M4->TM1 area cap and TopVia1 resistance are `tbd` upstream (explicit GAPs).",
            ],
        ),
    ),
    dict(
        id="gf180mcu",
        label="180 nm GF180MCU",
        short="GF180MCU",
        node_nm=180,
        node_label="180 nm",
        arch="Planar MCU CMOS (3.3 V / 6 V)",
        foundry="GlobalFoundries (gf180mcu_fd_pr)",
        models="BSIM4 (ngspice native)",
        vdd=3.3,
        fetched="1.4 MB",
        license="Apache-2.0",
        predictive=False,
        pin="gf180mcu_fd_pr @ b6866b82",
        citation="GF180MCU Spice Model Reference Guide & Electrical Parameters Spec (de3240d7)",
        rosetta=dict(
            prefix="M (nominal) / X (mismatch)",
            load='.include "$PDK_ROOT/gf180mcu/gf180mcu_fd_pr/models/ngspice/design.spice"\n.lib "$PDK_ROOT/gf180mcu/gf180mcu_fd_pr/models/ngspice/sm141064.spice" typical',
            instance="M1 d g s 0 nfet_03v3 w=10u l=0.28u",
            units="SI metres with suffix (`w=10u l=0.28u`); X subckts take `par=1` multiplier",
            spiceinit="none (run `ngspice -b -n`)",
            mismatch="`.param sw_stat_mismatch=1` AFTER design.spice + MUST use `X1` subcircuit (`fets_mm`), NOT `M1`!",
            noise="BSIM4 fnoimod=1, tnoimod=0 (ef=0.95 nFET, 1.12 pFET); published noise level is GAP",
            landmines=[
                "MISMATCH TRAP: `M1` cards have ZERO mismatch even with `sw_stat_mismatch=1`; switch to `X1 ... nfet_03v3`.",
                "Always `.include design.spice` BEFORE `.lib sm141064.spice typical`.",
                "`cap_mim_1f5fF` has model TC1 = 40.6 ppm/K outside GF's 9.9-16.6 window (gf180mcu_fd_pr#46); use `cap_mim_2f0fF`.",
            ],
        ),
    ),
    dict(
        id="tr1um",
        label="1 µm TR-1um",
        short="TR-1um",
        node_nm=1000,
        node_label="1 µm",
        arch="5 V Planar Twin-Well CMOS",
        foundry="Tokai Rika / OpenSUSI (IP62)",
        models="BSIM3v3.24 (level 49 subckt)",
        vdd=5.0,
        fetched="35 KB",
        license="Apache-2.0",
        predictive=False,
        pin="OpenSUSI/TR-1um @ c5bcc378",
        citation="Tokai Rika TR-1um Reference Manual Rev. 1.1 [OS00] Table I-2-7",
        rosetta=dict(
            prefix="X (subckt)",
            load='.include "$PDK_ROOT/tr1um/TR-1um/libs.tech/spice/models/ip62_models"',
            instance="X1 d g s 0 NMOS w=30u l=1u",
            units="SI metres with suffix (`w=30u l=1u`; legal L: 1u..30u, W: 3.4u..60u)",
            spiceinit="none (run `ngspice -b -n`)",
            mismatch="GAP — Manual Table I-1-2 lists Matching as not provided (0 statistical terms)",
            noise="GAP — Manual Table I-1-2 lists Noise model as none (kf=0 -> flicker=0; Nyquist=2/3 DEV)",
            landmines=[
                "MOSFETs are X-prefix subcircuits (`NMOS`, `PMOS`), not bare `M` cards.",
                "Only typical models are public; no corner libraries or statistical hooks exist.",
                "The `CSIO` capacitor subcircuit has a Spectre-ism (`{m}e9` space) unusable in ngspice.",
            ],
        ),
    ),
]


def build_device_specs(prefix):
    """Return the MOS device characterization configs for the instrument."""
    gt2n_lib = os.path.join(prefix, "gt2n", "ngspice", "models", "gt2n.lib")
    osdi_111 = os.path.join(prefix, "tools", "bsimcmg111", "bsimcmg111.osdi")
    osdi_cmg = os.path.join(prefix, "tools", "bsimcmg107", "bsimcmg107.osdi")
    asap5_lib = os.path.join(prefix, "asap5", "ngspice", "models", "asap5.lib")
    asap7_lib = os.path.join(prefix, "asap7", "ngspice", "models", "asap7.lib")
    sky_lib = os.path.join(prefix, "sky130", "sky130A", "libs.tech", "ngspice", "sky130.lib.spice")
    sky_init = open(os.path.join(prefix, "sky130", "ngspice", "spiceinit")).read()
    ihp_g2_mod = os.path.join(prefix, "ihp-sg13g2", "IHP-Open-PDK", "ihp-sg13g2", "libs.tech", "ngspice", "models")
    ihp_g2_init = open(os.path.join(prefix, "ihp-sg13g2", "ngspice", "spiceinit")).read()
    ihp_5l_mod = os.path.join(prefix, "ihp-sg13cmos5l", "IHP-Open-PDK", "ihp-sg13cmos5l", "libs.tech", "ngspice", "models")
    ihp_5l_init = open(os.path.join(prefix, "ihp-sg13cmos5l", "ngspice", "spiceinit")).read()
    gf_mod = os.path.join(prefix, "gf180mcu", "gf180mcu_fd_pr", "models", "ngspice")
    tr_mod = os.path.join(prefix, "tr1um", "TR-1um", "libs.tech", "spice", "models")

    specs = []

    # GT2N LVT, both sheet widths. Normalize by the gated perimeter of all
    # three rectangular sheets (5 nm thick, sanity/gt2n/reference.py).
    # Tracer metrics are derived: Vt at 100 nA/stack, SS over 100 nA to 1 µA.
    for width in (31, 13):
        weff = 3 * 2 * (width + 5) / 1000
        for polarity, pol in (("nmos", 1), ("pmos", -1)):
            dev = f"gt2_w{width}_lvt_{polarity}"
            specs.append(
                {
                    "pdk": "gt2n",
                    "name": dev,
                    "label": f"2nm GT2N {polarity} LVT",
                    "pol": pol,
                    "vdd": 0.7,
                    "vlin": 0.05,
                    "temp": 25,
                    "header": f'.lib "{gt2n_lib}" tt',
                    "pre": f"pre_osdi {osdi_111}",
                    "spiceinit": None,
                    "inst_fmt": f"N{{idx}} {{d}} {{g}} {{s}} 0 0 {dev}",
                    "imeas": "vd",
                    "norm_kind": "um",
                    "norm_val": weff,
                    "w_eff_um": weff,
                    "l_um": 0.014,
                    "geom_label": f"3 × {width} nm sheets, L=14 nm",
                    "vt_mode": "cc",
                    "icc": 100e-9,
                    "ss_mode": "dec_above",
                    "dibl_span": 0.65,
                    "deck_load": '.lib "$PDK_ROOT/gt2n/ngspice/models/gt2n.lib" tt',
                    "deck_pre": "pre_osdi $PDK_ROOT/tools/bsimcmg111/bsimcmg111.osdi",
                    "deck_inst": f"Nn1 d g 0 0 0 {dev} m={{mult}}",
                    "sizing_mode": "stack",
                }
            )

    # 1. ASAP5 (5 nm GAA nanowire, 1 fin = nfin=2 nanowires, FPITCH = 24 nm, Lg = 14 nm)
    for dev, label, pol in [
        ("nmos_rvt", "5nm nNWFET RVT", 1),
        ("pmos_rvt", "5nm pNWFET RVT", -1),
        ("nmos_lvt", "5nm nNWFET LVT", 1),
        ("nmos_slvt", "5nm nNWFET SLVT", 1),
    ]:
        specs.append(dict(
            pdk="asap5", name=dev, label=label, pol=pol, vdd=0.7, vlin=0.05, temp=25,
            header=f'.lib "{asap5_lib}" tt',
            pre=f"pre_osdi {osdi_cmg}",
            spiceinit=None,
            inst_fmt=f"N{{idx}} {{d}} {{g}} {{s}} 0 {dev} nfin=2",
            imeas="vd",
            norm_kind="fin", norm_val=1.0, w_eff_um=0.048, l_um=0.014,
            geom_label="1 fin (nfin=2 NWs, Lg=14nm)",
            vt_mode="cc", icc=50e-9, ss_mode="dec_below", dibl_span=0.65,
            deck_load='.lib "$PDK_ROOT/asap5/ngspice/models/asap5.lib" tt',
            deck_pre='pre_osdi $PDK_ROOT/tools/bsimcmg107/bsimcmg107.osdi',
            deck_inst=f"Nn1 d g 0 0 {dev} nfin={{nfin}}",
            sizing_mode="nfin", base_nfin=2,
        ))

    # 2. ASAP7 (7 nm FinFET, 1 fin = nfin=1, FPITCH = 27 nm, Ldrawn = 20 nm)
    for dev, label, pol in [
        ("nmos_rvt", "7nm nFinFET RVT", 1),
        ("pmos_rvt", "7nm pFinFET RVT", -1),
        ("nmos_lvt", "7nm nFinFET LVT", 1),
        ("nmos_slvt", "7nm nFinFET SLVT", 1),
    ]:
        specs.append(dict(
            pdk="asap7", name=dev, label=label, pol=pol, vdd=0.7, vlin=0.05, temp=25,
            header=f'.lib "{asap7_lib}" tt',
            pre=f"pre_osdi {osdi_cmg}",
            spiceinit=None,
            inst_fmt=f"N{{idx}} {{d}} {{g}} {{s}} 0 {dev} l=20n nfin=1",
            imeas="vs",
            norm_kind="fin", norm_val=1.0, w_eff_um=0.054, l_um=0.020,
            geom_label="1 fin (nfin=1, L=20nm)",
            vt_mode="cc", icc=10e-9, ss_mode="dec_above", dibl_span=0.85,
            deck_load='.lib "$PDK_ROOT/asap7/ngspice/models/asap7.lib" tt',
            deck_pre='pre_osdi $PDK_ROOT/tools/bsimcmg107/bsimcmg107.osdi',
            deck_inst=f"Nn1 d g 0 0 {dev} l=20n nfin={{nfin}}",
            sizing_mode="nfin", base_nfin=1,
        ))

    # 3. SKY130 (130 nm CMOS, W=7um, L=0.15um reference e-test geometry)
    for dev, label, pol, l_um in [
        ("nfet_01v8", "130nm nFET 1.8V", 1, 0.15),
        ("pfet_01v8", "130nm pFET 1.8V", -1, 0.15),
        ("nfet_01v8_lvt", "130nm nFET 1.8V LVT", 1, 0.15),
        ("pfet_01v8_hvt", "130nm pFET 1.8V HVT", -1, 0.15),
    ]:
        specs.append(dict(
            pdk="sky130", name=dev, label=label, pol=pol, vdd=1.8, vlin=0.05, temp=27,
            header=f'.lib "{sky_lib}" tt',
            pre="",
            spiceinit=sky_init,
            inst_fmt=f"X{{idx}} {{d}} {{g}} {{s}} 0 sky130_fd_pr__{dev} w=7 l={l_um}",
            imeas="vs",
            norm_kind="um", norm_val=7.0, w_eff_um=7.0, l_um=l_um,
            geom_label=f"W=7 µm, L={l_um} µm",
            vt_mode="max_gm", icc=100e-9 * 7.0 / l_um, ss_mode="min_win", dibl_span=1.75,
            deck_load='.lib "$PDK_ROOT/sky130/sky130A/libs.tech/ngspice/sky130.lib.spice" tt',
            deck_pre="* Requires .spiceinit: set ngbehavior=hsa / set ng_nomodcheck",
            deck_inst=f"X1 d g 0 0 sky130_fd_pr__{dev} w={{w_um}} l={l_um} mult={{mult}}",
            sizing_mode="um_bare", base_w_um=7.0,
        ))

    # 4. IHP SG13G2 (130 nm SiGe BiCMOS: 1.2 V LV & 3.3 V HV MOS)
    for dev, label, pol, cls, vdd, vlin, l_um in [
        ("sg13_lv_nmos", "130nm SG13G2 LV nMOS 1.2V", 1, "lv", 1.2, 0.05, 0.13),
        ("sg13_lv_pmos", "130nm SG13G2 LV pMOS 1.2V", -1, "lv", 1.2, 0.05, 0.13),
        ("sg13_hv_nmos", "130nm SG13G2 HV nMOS 3.3V", 1, "hv", 3.3, 0.10, 0.45),
        ("sg13_hv_pmos", "130nm SG13G2 HV pMOS 3.3V", -1, "hv", 3.3, 0.10, 0.40),
    ]:
        lib_file = "cornerMOSlv.lib" if cls == "lv" else "cornerMOShv.lib"
        jss = (0.5e-9 if pol > 0 else 0.1e-9) * (10.0 / l_um)
        specs.append(dict(
            pdk="ihp-sg13g2", name=dev, label=label, pol=pol, vdd=vdd, vlin=vlin, temp=27,
            header=f'.lib "{ihp_g2_mod}/{lib_file}" mos_tt',
            pre="",
            spiceinit=ihp_g2_init,
            inst_fmt=f"X{{idx}} {{d}} {{g}} {{s}} 0 {dev} w=10u l={l_um}u ng=1",
            imeas="vd",
            norm_kind="um", norm_val=10.0, w_eff_um=10.0, l_um=l_um,
            geom_label=f"W=10 µm, L={l_um} µm",
            vt_mode="max_gm", icc=jss, ss_mode="dec_above", dibl_span=vdd - vlin,
            deck_load=f'.lib "$PDK_ROOT/ihp-sg13g2/IHP-Open-PDK/ihp-sg13g2/libs.tech/ngspice/models/{lib_file}" mos_tt',
            deck_pre="* Requires .spiceinit from $PDK_ROOT/ihp-sg13g2/ngspice/spiceinit",
            deck_inst=f"X1 d g 0 0 {dev} w={{w_um}}u l={l_um}u ng=1 m={{mult}}",
            sizing_mode="um_u", base_w_um=10.0,
        ))

    # 5. IHP SG13CMOS5L (130 nm 5L CMOS: PSP 103.8.2)
    for dev, label, pol, cls, vdd, vlin, l_um in [
        ("sg13_lv_nmos", "130nm CMOS5L LV nMOS 1.2V", 1, "lv", 1.2, 0.05, 0.13),
        ("sg13_lv_pmos", "130nm CMOS5L LV pMOS 1.2V", -1, "lv", 1.2, 0.05, 0.13),
        ("sg13_hv_nmos", "130nm CMOS5L HV nMOS 3.3V", 1, "hv", 3.3, 0.10, 0.45),
        ("sg13_hv_pmos", "130nm CMOS5L HV pMOS 3.3V", -1, "hv", 3.3, 0.10, 0.40),
    ]:
        lib_file = "cornerMOSlv.lib" if cls == "lv" else "cornerMOShv.lib"
        jss = (0.5e-9 if pol > 0 else 0.1e-9) * (10.0 / l_um)
        specs.append(dict(
            pdk="ihp-sg13cmos5l", name=dev, label=label, pol=pol, vdd=vdd, vlin=vlin, temp=27,
            header=f'.lib "{ihp_5l_mod}/{lib_file}" mos_tt',
            pre="",
            spiceinit=ihp_5l_init,
            inst_fmt=f"X{{idx}} {{d}} {{g}} {{s}} 0 {dev} w=10u l={l_um}u ng=1",
            imeas="vd",
            norm_kind="um", norm_val=10.0, w_eff_um=10.0, l_um=l_um,
            geom_label=f"W=10 µm, L={l_um} µm",
            vt_mode="max_gm", icc=jss, ss_mode="dec_above", dibl_span=vdd - vlin,
            deck_load=f'.lib "$PDK_ROOT/ihp-sg13cmos5l/IHP-Open-PDK/ihp-sg13cmos5l/libs.tech/ngspice/models/{lib_file}" mos_tt',
            deck_pre="* Requires .spiceinit from $PDK_ROOT/ihp-sg13cmos5l/ngspice/spiceinit",
            deck_inst=f"X1 d g 0 0 {dev} w={{w_um}}u l={l_um}u ng=1 m={{mult}}",
            sizing_mode="um_u", base_w_um=10.0,
        ))

    # 6. GF180MCU (180 nm MCU: 3.3 V & 6.0 V FETs)
    gf_hdr = f'.include "{gf_mod}/design.spice"\n.lib "{gf_mod}/sm141064.spice" typical'
    for dev, label, pol, vdd, l_um in [
        ("nfet_03v3", "180nm GF180 nFET 3.3V", 1, 3.3, 0.28),
        ("pfet_03v3", "180nm GF180 pFET 3.3V", -1, 3.3, 0.28),
        ("nfet_06v0", "180nm GF180 nFET 6.0V", 1, 6.0, 0.70),
        ("pfet_06v0", "180nm GF180 pFET 6.0V", -1, 6.0, 0.55),
    ]:
        specs.append(dict(
            pdk="gf180mcu", name=dev, label=label, pol=pol, vdd=vdd, vlin=0.05, temp=25,
            header=gf_hdr,
            pre="",
            spiceinit=None,
            inst_fmt=f"M{{idx}} {{d}} {{g}} {{s}} 0 {dev} w=10u l={l_um}u",
            imeas="vd",
            norm_kind="um", norm_val=10.0, w_eff_um=10.0, l_um=l_um,
            geom_label=f"W=10 µm, L={l_um} µm",
            vt_mode="max_gm", icc=100e-9 * 10.0 / l_um, ss_mode="min_win", dibl_span=vdd - 0.05,
            deck_load=(
                '.include "$PDK_ROOT/gf180mcu/gf180mcu_fd_pr/models/ngspice/design.spice"\n'
                '.lib "$PDK_ROOT/gf180mcu/gf180mcu_fd_pr/models/ngspice/sm141064.spice" typical'
            ),
            deck_pre="* Use X1 (fets_mm) instead of M1 when running sw_stat_mismatch=1",
            deck_inst=f"M1 d g 0 0 {dev} w={{w_um}}u l={l_um}u m={{mult}}",
            sizing_mode="um_u", base_w_um=10.0,
        ))

    # 7. TR-1um (1 um 5 V CMOS, W=30u, L=1u)
    for dev, label, pol in [
        ("NMOS", "1µm TR-1um NMOS 5.0V", 1),
        ("PMOS", "1µm TR-1um PMOS 5.0V", -1),
    ]:
        specs.append(dict(
            pdk="tr1um", name=dev, label=label, pol=pol, vdd=5.0, vlin=0.05, temp=25,
            header=f'.include "{tr_mod}/ip62_models"',
            pre="",
            spiceinit=None,
            inst_fmt=f"X{{idx}} {{d}} {{g}} {{s}} 0 {dev} w=30u l=1u",
            imeas="vd",
            norm_kind="um", norm_val=30.0, w_eff_um=30.0, l_um=1.0,
            geom_label="W=30 µm, L=1.0 µm",
            vt_mode="max_gm", icc=100e-9 * 30.0 / 1.0, ss_mode="min_win", dibl_span=4.95,
            deck_load='.include "$PDK_ROOT/tr1um/TR-1um/libs.tech/spice/models/ip62_models"',
            deck_pre="* Typical corner only; run ngspice -b -n",
            deck_inst=f"X1 d g 0 0 {dev} w={{w_um}}u l=1u m={{mult}}",
            sizing_mode="um_u", base_w_um=30.0,
        ))

    return specs


def run_ngspice(ng, deck_text, work, spiceinit=None):
    sp = os.path.join(work, "run.sp")
    with open(sp, "w") as f:
        f.write(deck_text)
    return ngspice(ng, sp, cwd=work, spiceinit=spiceinit)


def sweep_mos_device(ng, spec):
    """Run Id-Vg (lin + sat), 5-curve Id-Vd family, and 10 MHz 2-port .ac gm/Id sweep."""
    pol = spec["pol"]
    vdd = spec["vdd"]
    vlin = spec["vlin"]
    n_iv = 50
    vstep = vdd / n_iv
    vgs_fam = [round(vdd * frac, 4) for frac in (0.28, 0.46, 0.64, 0.82, 1.00)]
    n_vd = 30
    vd_step = vdd / n_vd
    vds_ac = round(vdd * 0.5, 4)
    n_ac = 38
    ac_grid = [round(vdd * i / n_ac, 5) for i in range(1, n_ac + 1)]

    with tempfile.TemporaryDirectory(prefix=f"pdk-sw-{spec['pdk']}-") as work:
        out_base = os.path.join(work, "iv")
        inst1 = spec["inst_fmt"].format(idx="1", d="d1", g="g1", s="s1")
        inst2 = spec["inst_fmt"].format(idx="2", d="d2", g="g2", s="s2")
        im1 = f"i({spec['imeas']}1)"

        fam_cmds = []
        for idx, vg_f in enumerate(vgs_fam):
            fam_cmds.append(f"alter vg1 dc = {pol * vg_f:.6g}")
            fam_cmds.append(f"dc vd1 0 {pol * vdd:.6g} {pol * vd_step:.6g}")
            fam_cmds.append(f"wrdata {out_base}.vd_{idx} {im1}")

        ac_vals = " ".join(f"{pol * v:.6g}" for v in ac_grid)
        deck = f"""* Curve tracer + 2-port 10 MHz Y-param sweep: {spec['pdk']} {spec['name']}
{spec['header']}
.temp {spec['temp']}
vg1 g1 0 dc 0 ac 1
vd1 d1 0 dc 0 ac 0
vs1 s1 0 0
{inst1}

vg2 g2 0 dc 0 ac 0
vd2 d2 0 dc {pol * vds_ac:.6g} ac 1
vs2 s2 0 0
{inst2}

.control
{spec['pre']}
set wr_singlescale
alter vd1 dc = {pol * vlin:.6g}
dc vg1 0 {pol * vdd:.6g} {pol * vstep:.6g}
wrdata {out_base}.vg_lin {im1}

alter vd1 dc = {pol * vdd:.6g}
dc vg1 0 {pol * vdd:.6g} {pol * vstep:.6g}
wrdata {out_base}.vg_sat {im1}

{chr(10).join(fam_cmds)}

alter vd1 dc = {pol * vds_ac:.6g}
alter vd2 dc = {pol * vds_ac:.6g}
foreach v {ac_vals}
  alter vg1 dc = $v
  alter vg2 dc = $v
  op
  let id_dc = abs({im1})
  set ids = $&id_dc
  ac lin 1 10e6 10e6
  let gm_v = -real(i(vd1))
  let cgg_v = -imag(i(vg1)) / (2 * 3.141592653589793 * 10e6)
  let gds_v = -real(i(vd2))
  let cgd_v = imag(i(vg2)) / (2 * 3.141592653589793 * 10e6)
  echo "ACROW $v $ids $&gm_v $&gds_v $&cgg_v $&cgd_v"
end
.endc
.end
"""
        log = run_ngspice(ng, deck, work, spiceinit=spec["spiceinit"])
        vg_lin_x, id_lin_y = read_xy(f"{out_base}.vg_lin", pol)
        vg_sat_x, id_sat_y = read_xy(f"{out_base}.vg_sat", pol)

        vd_x = None
        vd_curves = []
        for idx in range(len(vgs_fam)):
            vx, iy = read_xy(f"{out_base}.vd_{idx}", pol)
            if vd_x is None:
                vd_x = vx
            vd_curves.append(iy)

        # Parse 10 MHz AC Y-parameter rows
        gmid_vg, gmid_id, gmid_gm, gmid_gds, gmid_cgg, gmid_cgd = [], [], [], [], [], []
        gmid_val, gmgds_val, ft_ghz_val, id_norm_val = [], [], [], []
        two_pi = 2.0 * math.pi
        for m in re.finditer(r"^ACROW\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", log, re.M):
            vg_v = abs(float(m.group(1)))
            id_a = float(m.group(2))
            gm_s = float(m.group(3))
            gds_s = float(m.group(4))
            cgg_f = float(m.group(5))
            cgd_f = float(m.group(6))
            # Filter out deep-off GIDL/leakage reversal where gm <= 0 or gm/Id is non-physical
            if id_a <= 1e-13 or gm_s <= 1e-13 or gds_s <= 1e-15 or cgg_f <= 1e-19:
                continue
            ratio_gmid = gm_s / id_a
            if ratio_gmid < 0.5 or ratio_gmid > 42.0:
                continue
            gmid_vg.append(vg_v)
            gmid_id.append(id_a)
            gmid_gm.append(gm_s)
            gmid_gds.append(gds_s)
            gmid_cgg.append(cgg_f)
            gmid_cgd.append(max(0.0, cgd_f))
            gmid_val.append(ratio_gmid)
            gmgds_val.append(gm_s / gds_s)
            ft_ghz_val.append(gm_s / (two_pi * cgg_f) * 1e-9)
            id_norm_val.append((id_a / spec["norm_val"]) * 1e6)

        # Extract device figures of merit matching sanity/<pdk>/checks.py conventions
        idsat_a = at(vg_sat_x, id_sat_y, vdd)
        ioff_a = at(vg_sat_x, id_sat_y, 0.0)
        if spec["vt_mode"] == "cc":
            vt_lin = vt_cc(vg_lin_x, id_lin_y, spec["icc"])
            vt_sat = vt_cc(vg_sat_x, id_sat_y, spec["icc"])
        else:
            vt_lin = vt_max_gm(vg_lin_x, id_lin_y, vlin)
            vt_sat = vt_cc(vg_sat_x, id_sat_y, spec["icc"])

        if spec["ss_mode"] == "dec_below":
            ss_mv = ss_decade(vg_sat_x, id_sat_y, spec["icc"] / 10.0)
        elif spec["ss_mode"] == "dec_above":
            ss_mv = ss_decade(vg_sat_x, id_sat_y, spec["icc"])
        else:
            ss_mv = ss_min(vg_sat_x, id_sat_y, max(spec["icc"] * 10.0, 1e-7))

        vt_cc_lin = vt_cc(vg_lin_x, id_lin_y, spec["icc"])
        vt_cc_sat = vt_cc(vg_sat_x, id_sat_y, spec["icc"])
        dibl = 1000.0 * (vt_cc_lin - vt_cc_sat) / spec["dibl_span"] if not (
            math.isnan(vt_cc_lin) or math.isnan(vt_cc_sat)
        ) else None

        norm = spec["norm_val"]
        norm_unit = "µA/fin" if spec["norm_kind"] == "fin" else "µA/µm"

        return dict(
            id=f"{spec['pdk']}:{spec['name']}",
            pdk=spec["pdk"],
            name=spec["name"],
            label=spec["label"],
            polarity="nmos" if pol > 0 else "pmos",
            vdd=vdd,
            temp_c=spec["temp"],
            geom_label=spec["geom_label"],
            norm_kind=spec["norm_kind"],
            norm_unit=norm_unit,
            w_eff_um=spec["w_eff_um"],
            l_um=spec["l_um"],
            sizing=dict(
                mode=spec["sizing_mode"],
                base_nfin=spec.get("base_nfin"),
                base_w_um=spec.get("base_w_um"),
                deck_load=spec["deck_load"],
                deck_pre=spec["deck_pre"],
                deck_inst=spec["deck_inst"],
            ),
            metrics=dict(
                idsat_norm=qfloat(idsat_a / norm * 1e6, 4),
                ioff_pA_norm=qfloat(ioff_a / norm * 1e12, 4),
                vt_lin_v=qfloat(vt_lin, 4),
                vt_sat_v=qfloat(vt_sat, 4),
                ss_mv_dec=qfloat(ss_mv, 4),
                dibl_mv_v=qfloat(dibl, 4),
                peak_ft_ghz=qfloat(max(ft_ghz_val) if ft_ghz_val else None, 4),
                peak_gm_gds=qfloat(max(gmgds_val) if gmgds_val else None, 4),
                peak_gm_id=qfloat(max(gmid_val) if gmid_val else None, 4),
            ),
            id_vg=dict(
                vg=qlist(vg_sat_x, 4),
                id_sat_a=qlist(id_sat_y, 4),
                id_lin_a=qlist(id_lin_y, 4),
            ),
            id_vd=dict(
                vd=qlist(vd_x, 4),
                id_a=[qlist(c, 4) for c in vd_curves],
            ),
            gmid=dict(
                vds_bias=vds_ac,
                vg=qlist(gmid_vg, 4),
                id_a=qlist(gmid_id, 4),
                id_norm_ua=qlist(id_norm_val, 4),
                gm_s=qlist(gmid_gm, 4),
                gds_s=qlist(gmid_gds, 4),
                cgg_f=qlist(gmid_cgg, 4),
                cgd_f=qlist(gmid_cgd, 4),
                gm_id=qlist(gmid_val, 4),
                gm_gds=qlist(gmgds_val, 4),
                ft_ghz=qlist(ft_ghz_val, 4),
            ),
        )


def sweep_ihp_hbt_and_silicon(ng, prefix):
    """Extract IHP SG13G2 npn13G2 353 GHz HBT curves + IC-CAP 300 K wafer points."""
    models = os.path.join(prefix, "ihp-sg13g2", "IHP-Open-PDK", "ihp-sg13g2", "libs.tech", "ngspice", "models")
    spiceinit = open(os.path.join(prefix, "ihp-sg13g2", "ngspice", "spiceinit")).read()

    gummel_vbe = [round(0.52 + 0.015 * i, 4) for i in range(36)]  # 0.52 .. 1.045 V
    ft_vbe = [round(0.68 + 0.01 * i, 4) for i in range(37)]       # 0.68 .. 1.04 V
    ib_steps_ua = [0.5, 1.5, 3.0, 5.0, 8.0]

    with tempfile.TemporaryDirectory(prefix="pdk-hbt-") as work:
        out_base = os.path.join(work, "hbt")
        fam_lines = []
        for idx, ib_ua in enumerate(ib_steps_ua):
            fam_lines.append(f"alter ibf dc = {ib_ua * 1e-6:.6g}")
            fam_lines.append(f"dc vcf 0 1.6 0.04")
            fam_lines.append(f"wrdata {out_base}.icvce_{idx} i(vcf)")

        deck = f"""* IHP SG13G2 npn13G2 Gummel, 40 GHz |h21| fT, and Ic-Vce collector family
.lib "{models}/cornerHBT.lib" hbt_typ
.temp 27
.param vbe_g=0.70
.param vbe_f=0.85

vc1 c1 0 0.7
vb1 b1 0 { '{vbe_g}' }
X1 c1 b1 0 0 npn13G2 Nx=1

vc4 c4 0 1.2
vb4 b4 0 dc { '{vbe_f}' } ac 1
X4 c4 b4 0 0 npn13G2 Nx=4

vcf cf 0 0
ibf 0 bf 1u
Xf cf bf 0 0 npn13G2 Nx=1

.control
set wr_singlescale
foreach v {' '.join(f'{v:.4f}' for v in gummel_vbe)}
  alterparam vbe_g=$v
  reset
  alter vc1 dc = $v
  op
  let ic_v = -i(vc1)
  let ib_v = -i(vb1)
  echo "GUM $v $&ic_v $&ib_v"
end

foreach v {' '.join(f'{v:.4f}' for v in ft_vbe)}
  alterparam vbe_f=$v
  reset
  op
  let ic4 = -i(vc4)
  set ic4s = $&ic4
  ac lin 1 40e9 40e9
  let h21 = abs(i(vc4)/i(vb4))
  let ft = h21 * 40
  echo "FTROW $v $ic4s $&h21 $&ft"
end

{chr(10).join(fam_lines)}
.endc
.end
"""
        log = run_ngspice(ng, deck, work, spiceinit=spiceinit)

        g_vbe, g_ic, g_ib, g_beta = [], [], [], []
        for m in re.finditer(r"^GUM\s+(\S+)\s+(\S+)\s+(\S+)", log, re.M):
            v, ic, ib = float(m.group(1)), abs(float(m.group(2))), abs(float(m.group(3)))
            if ic > 0 and ib > 0:
                g_vbe.append(v)
                g_ic.append(ic)
                g_ib.append(ib)
                g_beta.append(ic / ib)

        f_vbe, f_ic_ma, f_ft = [], [], []
        for m in re.finditer(r"^FTROW\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", log, re.M):
            f_vbe.append(float(m.group(1)))
            f_ic_ma.append(abs(float(m.group(2))) * 1e3)
            f_ft.append(float(m.group(4)))

        vce_x = None
        ic_curves_ma = []
        for idx in range(len(ib_steps_ua)):
            vx, iy = read_xy(f"{out_base}.icvce_{idx}")
            if vce_x is None:
                vce_x = vx
            ic_curves_ma.append([y * 1e3 for y in iy])

    # Read sparse IC-CAP 300 K measured silicon Id-Vg reference points (Apache-2.0, IHP-Open-PDK)
    import ihp_spec  # noqa: E402
    meas_root = os.path.join(prefix, "ihp-sg13g2", "IHP-Open-PDK", ihp_spec.MEAS_DIR)
    iccap_300k = {}
    for pol, dev_name in [(1, "sg13_lv_nmos"), (-1, "sg13_lv_pmos")]:
        mdm_path = os.path.join(meas_root, ihp_spec.MEAS_FILES[pol] % 300)
        db = ihp_spec.read_mdm(mdm_path)
        pick = lambda vd: next(v for k, v in db.items() if k[0] == 0 and abs(abs(k[1]) - vd) < 1e-6)  # noqa: E731
        vg_s, id_s = ihp_spec._device_terms(*pick(1.2), pol)
        vg_l, id_l = ihp_spec._device_terms(*pick(0.05), pol)
        # Subsample every 3rd point for compact wafer-marker overlay
        step = max(1, len(vg_s) // 25)
        iccap_300k[dev_name] = dict(
            temp_k=300,
            geom="W=10 µm, L=0.13 µm (1 measured die, Vb=0)",
            vg=qlist(vg_s[::step], 4),
            id_sat_a=qlist(id_s[::step], 4),
            id_lin_a=qlist(id_l[::step], 4),
        )

    # Find exact Vbe=0.70V Gummel point
    idx07 = min(range(len(g_vbe)), key=lambda i: abs(g_vbe[i] - 0.70))
    return dict(
        device="npn13G2",
        pdk="ihp-sg13g2",
        arch="130 nm SiGe:C Heterojunction Bipolar Transistor (VBIC)",
        emitter_geom="0.07 µm × 0.90 µm per emitter finger",
        spec_checks=dict(
            beta_0v7=qfloat(g_beta[idx07], 4),
            beta_window=[300, 650, 1200],
            ic07_ua=qfloat(g_ic[idx07] * 1e6, 4),
            ic07_window_ua=[2.6, 3.8, 5.2],
            peak_ft_ghz=qfloat(max(f_ft), 4),
            ft_min_ghz=300,
            ft_typ_ghz=350,
            citation="[G2] SG13G2 Process Spec Rev. 1.2 §3.1 & Attachment A.n / A.ai / A.s (40 GHz |h21|)",
        ),
        gummel=dict(
            nx=1,
            vcb_v=0.0,
            vbe=qlist(g_vbe, 4),
            ic_a=qlist(g_ic, 4),
            ib_a=qlist(g_ib, 4),
            beta=qlist(g_beta, 4),
        ),
        ft_curve=dict(
            nx=4,
            vce_v=1.2,
            f_meas_ghz=40.0,
            vbe=qlist(f_vbe, 4),
            ic_ma=qlist(f_ic_ma, 4),
            ft_ghz=qlist(f_ft, 4),
        ),
        ic_vce=dict(
            nx=1,
            vce=qlist(vce_x, 4),
            ib_steps_ua=ib_steps_ua,
            ic_ma=[qlist(c, 4) for c in ic_curves_ma],
        ),
    ), iccap_300k


def load_tr1um_silicon_points():
    """Digitized simulation & measured silicon reference points from Tokai Rika Table I-2-7."""
    import tr1um.reference as tr_ref  # noqa: E402
    out = {"NMOS": [], "PMOS": []}
    for dev, curve, vgs, vds, sim_a, meas_a in tr_ref.POINTS:
        if curve == "Id-Vg":
            out[dev].append(dict(vg=vgs, vds=vds, sim_a=sim_a, silicon_a=meas_a))
    return out


UPSTREAM_BUG_LINKS = {
    "skywater-pdk#450": "https://github.com/google/skywater-pdk/issues/450",
    "gf180mcu_fd_pr#46": "https://github.com/fossi-foundation/globalfoundries-pdk-libs-gf180mcu_fd_pr/issues/46",
    "IHP-Open-PDK#1259": "https://github.com/IHP-GmbH/IHP-Open-PDK/issues/1259",
}


def load_ci_audit(ci_dir):
    """Parse sanity-results.json for each PDK from CI artifacts (or prefix)."""
    pdk_ids = [p["id"] for p in PDK_META]
    per_pdk_counts = {}
    all_checks = []
    deviations = []
    iccap_shifts = None

    for p_idx, pid in enumerate(pdk_ids):
        candidates = [
            os.path.join(ci_dir, f"sanity-{pid}-macos-15", "sanity-results.json"),
            os.path.join(ci_dir, f"sanity-{pid}-ubuntu-24.04", "sanity-results.json"),
            os.path.join(ci_dir, pid, "sanity-results.json"),
        ]
        path = next((c for c in candidates if os.path.exists(c)), None)
        if not path:
            raise SystemExit(f"missing sanity-results.json for {pid} under {ci_dir}")
        with open(path) as f:
            payload = json.load(f)
        if payload["pdk"] != pid:
            raise SystemExit(f"{path}: expected {pid}, found {payload['pdk']}")
        rows = payload["checks"]
        by_kind = {}
        for r in rows:
            k = r["kind"]
            by_kind[k] = by_kind.get(k, 0) + 1
            all_checks.append([
                p_idx,
                r["check"],
                k,
                qfloat(r["value"], 5),
                qfloat(r["lo"], 5),
                qfloat(r["hi"], 5),
                r.get("unit", ""),
                bool(r["ok"]),
            ])
            if k == "known-deviation":
                reason = r.get("reason", "")
                issue_tag = next((tag for tag in UPSTREAM_BUG_LINKS if tag in reason), None)
                deviations.append(dict(
                    pdk=pid,
                    check=r["check"],
                    value=qfloat(r["value"], 5),
                    lo=qfloat(r["lo"], 5),
                    hi=qfloat(r["hi"], 5),
                    unit=r.get("unit", ""),
                    reason=reason,
                    upstream_issue=issue_tag,
                    upstream_url=UPSTREAM_BUG_LINKS.get(issue_tag),
                ))

        passed = sum(1 for r in rows if r["kind"] != "known-deviation" and r["ok"])
        total = sum(1 for r in rows if r["kind"] != "known-deviation")
        per_pdk_counts[pid] = dict(
            passed=passed,
            total=total,
            known_deviations=by_kind.get("known-deviation", 0),
            published=by_kind.get("published", 0),
            derived=by_kind.get("derived", 0),
            bound=by_kind.get("bound", 0),
            measured=by_kind.get("measured", 0),
        )
        if pid == "ihp-sg13g2" and "measured" in payload.get("results", {}):
            iccap_shifts = payload["results"]["measured"]

    # Domain capability & provenance matrix
    def cell(status, detail, devs=0):
        return {"status": status, "detail": detail, "devs": devs}

    domain_matrix = [
        dict(
            domain="MOS DC I–V (Vt, Idsat, Ioff, SS, DIBL)",
            cells={
                "gt2n": cell("derived", "TT current and threshold ordering across both widths and five Vt flavours"),
                "asap5": cell("published", "[MEJ22] Tables 8–9", devs=1),
                "asap7": cell("published", "[MEJ16] Tables 3–4 + FO4/RO"),
                "sky130": cell("published", "EDR windows (1.8 V, 5 V, native, 16 V, 20 V, ESD) + continuous TT", devs=6),
                "ihp-sg13g2": cell("published", "[G2] LV 1.2V & HV 3.3V spec"),
                "ihp-sg13cmos5l": cell("published", "[C5L] LV 1.2V & HV 3.3V spec"),
                "gf180mcu": cell("published", "[MRG] EP targets, [EPS], 5 V and SAB rows, BSIM4 version and Schottky instance form", devs=5),
                "tr1um": cell("published", "[OS00] digitized I–V curves", devs=1),
            },
        ),
        dict(
            domain="Process Corners (SS / TT / FF / FS / SF)",
            cells={
                "gt2n": cell("gap", "GAP — only TT is published"),
                "asap5": cell("derived", "SS < slow-mix < TT < fast-mix < FF"),
                "asap7": cell("derived", "SS < TT < FF Idsat & Ioff ordering"),
                "sky130": cell("published", "1.8 V, 5 V, 16 V, 20 V and ESD corner shifts (FS/SF transposed)", devs=30),
                "ihp-sg13g2": cell("published", "MIN/MAX spec edges (#1259)", devs=1),
                "ihp-sg13cmos5l": cell("published", "MIN/MAX spec edges (#1259)", devs=1),
                "gf180mcu": cell("published", "Slow/fast EP targets incl. 5 V and SAB; 10 V LDMOS and Schottky corners", devs=10),
                "tr1um": cell("gap", "GAP — corner models are not public upstream"),
            },
        ),
        dict(
            domain="Pelgrom Mismatch (Monte Carlo 1/√WL)",
            cells={
                "gt2n": cell("gap", "GAP — fixed Vt shifts, no statistical parameters"),
                "asap5": cell("gap", "GAP — 0 statistical params in predictive cards"),
                "asap7": cell("gap", "GAP — 0 statistical params in predictive cards"),
                "sky130": cell("derived", "9 FETs from 1.8 to 5 V (published AVT: GAP)"),
                "ihp-sg13g2": cell("derived", "LV/HV FETs, passives and HBT (resistor mismatch-off shifts)", devs=3),
                "ihp-sg13cmos5l": cell("derived", "LV/HV FETs, resistors and MOS caps"),
                "gf180mcu": cell("published", "6 fets_mm, 3.3 V digitized plot fit, BJTs and passives", devs=2),
                "tr1um": cell("gap", "GAP — Table I-1-2 Matching: none (0 terms)"),
            },
        ),
        dict(
            domain="Thermal & 1/f Flicker Noise (.noise)",
            cells={
                "gt2n": cell("derived", "w31 LVT nFET: Nyquist ratio 0.526, ef=1, level GAP", devs=1),
                "asap5": cell("derived", "Nyquist 4kT·gds & BSIM-CMG ef=1 (level: GAP)"),
                "asap7": cell("derived", "Nyquist 4kT·gds & BSIM-CMG ef=1 (level: GAP)"),
                "sky130": cell("derived", "nFET and pFET Nyquist, γ and flicker slopes (ef=0.84 and 1)", devs=3),
                "ihp-sg13g2": cell("derived", "fnto-norm γ & efo across 4 PSP cards", devs=1),
                "ihp-sg13cmos5l": cell("derived", "fnto-norm γ & efo across 4 PSP cards", devs=1),
                "gf180mcu": cell("derived", "198-model scan + nFET/pFET γ=0.92/0.99, Nyquist=1.006/1.015, ef slopes 0.95/1.12"),
                "tr1um": cell("derived", "BSIM3v3 kf=0 (flicker=0; Nyquist=2/3 DEV)", devs=1),
            },
        ),
        dict(
            domain="Passives, MIM Caps & TCR (−40..125 °C)",
            cells={
                "gt2n": cell("gap", "GAP — no passive models in the TT device set"),
                "asap5": cell("gap", "GAP — no passive device models in ASAP5"),
                "asap7": cell("gap", "GAP — no passive device models in ASAP7"),
                "sky130": cell("published", "Poly R, Rsh, MiM area/perimeter and 17 VPP cells; derived varactor tuning (TCR: GAP)", devs=4),
                "ihp-sg13g2": cell("published", "Poly resistors, MIM, Schottky VF/IR and 15.8 GHz S-varicap C/Q", devs=6),
                "ihp-sg13cmos5l": cell("published", "Poly resistor TC1/TC2 and 15.8 GHz S-varicap C/Q", devs=6),
                "gf180mcu": cell("published", "poly/metal TCR, 3 kΩ poly + MIM (#46 1.5fF DEV)", devs=1),
                "tr1um": cell("gap", "GAP — R(T)/C(T) plotted only, no printed window"),
            },
        ),
        dict(
            domain="Bipolar Devices & Wafer Silicon vs Temp",
            cells={
                "gt2n": cell("gap", "GAP — predictive nanosheet PDK, no wafer data"),
                "asap5": cell("gap", "GAP — predictive CMOS nanowire PDK (no silicon)"),
                "asap7": cell("gap", "GAP — predictive FinFET PDK (no silicon)"),
                "sky130": cell("published", "5 V NPN/PNP gain and VBE at 30 °C (wafer MDM: GAP)"),
                "ihp-sg13g2": cell("measured", "HBTs (npn13G2 fT 353 GHz; l, v) + IC-CAP temperature shifts (233–398 K)", devs=7),
                "ihp-sg13cmos5l": cell("gap", "GAP — pure CMOS variant (no HBT / MDM files)"),
                "gf180mcu": cell("gap", "GAP — upstream regression CSV is model output"),
                "tr1um": cell("published", "Table I-2-7 silicon points plotted as info"),
            },
        ),
        dict(
            domain="BEOL Interconnect & wire16 Elmore Delay",
            cells={
                "gt2n": cell("published", "GATE, M0–M13, RDL and V0–V13 (C/L and TCR: GAP)"),
                "asap5": cell("published", "M1–M12 + V1–V12 (Rsh, C/L: GAP)"),
                "asap7": cell("published", "M1–M9 + V1–V8 (Rsh, C/L: GAP)"),
                "sky130": cell("published", "li1 + met1–5 + 45-entry cap matrices"),
                "ihp-sg13g2": cell("published", "M1–M5 + TM1–TM2 + ρ ≥ bulk Al bound"),
                "ihp-sg13cmos5l": cell("published", "M1–M4 + TM1 (2 spec `tbd` GAPs)"),
                "gf180mcu": cell("published", "M1–M5 + V1–V5 Rsh, TCR & via R"),
                "tr1um": cell("published", "M1–M2 + V1 geometry (Rsh, t, C: GAP)"),
            },
        ),
    ]

    return per_pdk_counts, domain_matrix, deviations, all_checks, iccap_shifts


def load_beol_tables(repo_root):
    """Parse pdks/<pdk>/interconnect.csv preserving explicit GAPs."""
    beol = {}
    for p in PDK_META:
        pid = p["id"]
        csv_path = os.path.join(repo_root, "pdks", pid, "interconnect.csv")
        with open(csv_path) as f:
            rows = list(csv.DictReader(f))

        layer_order = []
        by_layer = {}
        sources = []
        src_idx_map = {}

        def intern_src(s):
            if s not in src_idx_map:
                src_idx_map[s] = len(sources)
                sources.append(s)
            return src_idx_map[s]

        for r in rows:
            lay = r["layer"]
            qty = r["quantity"]
            if lay not in by_layer:
                layer_order.append(lay)
                by_layer[lay] = {}
            unit = r["unit"]
            status = r["status"]
            raw_val = r["value"]
            val = None if status == "gap" or raw_val == "gap" else float(raw_val)
            # Normalize um lengths to nm for cross-PDK SVG stackup geometry while preserving display unit
            val_nm = None
            if val is not None and qty in ("width_min", "spacing_min", "pitch", "thickness", "height"):
                val_nm = val * 1000.0 if unit == "um" else val

            sidx = intern_src(r["source"])
            if not qty.startswith(("c_area_to_", "c_fringe_up_to_", "c_fringe_down_to_")):
                by_layer[lay][qty] = dict(
                    value=qfloat(val, 5),
                    value_nm=qfloat(val_nm, 5) if val_nm is not None else None,
                    unit=unit,
                    status=status,
                    src=sidx,
                )

        metals, vias = [], []
        for lay in layer_order:
            qmap = by_layer[lay]
            # GT2N reports height for conductors, too.
            is_via = "r_via" in qmap or lay.lower().startswith(("v", "tv", "mcon"))
            entry = dict(layer=lay, quantities=qmap)
            if is_via:
                vias.append(entry)
            else:
                metals.append(entry)

        beol[pid] = dict(
            metals=metals,
            vias=vias,
            sources=sources,
            param_prefix=pid.replace("-", "_"),
        )
    return beol


def render_readme_svg(data):
    """Render a nocturnal 2-panel dark-mode SVG for README.md directly from real ngspice sweeps."""
    meta = data["meta"]
    # Representative NMOS per PDK for the cross-PDK plot
    picks = [
        ("gt2n:gt2_w31_lvt_nmos", "2nm GT2N", "#ff7387", "2.4"),
        ("asap5:nmos_rvt", "5nm ASAP5", "#ffa028", "2.4"),
        ("asap7:nmos_rvt", "7nm ASAP7", "#ffbe5c", "2.1"),
        ("ihp-sg13g2:sg13_lv_nmos", "130nm SG13G2", "#3ee0e8", "2.2"),
        ("ihp-sg13cmos5l:sg13_lv_nmos", "130nm CMOS5L", "#2aa8b0", "1.6"),
        ("sky130:nfet_01v8", "130nm SKY130", "#7cf3f8", "2.0"),
        ("gf180mcu:nfet_03v3", "180nm GF180", "#c6cdd6", "1.9"),
        ("tr1um:NMOS", "1µm TR-1um", "#8d97a5", "1.9"),
    ]
    dev_map = {d["id"]: d for d in data["devices"]}
    if {dev_map[did]["pdk"] for did, *_ in picks} != {p["id"] for p in data["pdks"]}:
        raise SystemExit("README figure needs a representative device for every PDK")

    W, H = 960, 406
    # Panel 1: Subthreshold & Saturation Id/Weff vs Normalized Gate Drive |Vgs|/VDD
    p1 = dict(x0=68, y0=64, w=384, h=252)
    # Panel 2: Analog gm/Id Frontier: fT (log GHz) vs gm/Id (V^-1) + 353 GHz HBT marker
    p2 = dict(x0=534, y0=64, w=392, h=252)

    lines = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
            f'aria-label="{meta["pdk_count"]}-PDK ngspice subthreshold I-V and gm/Id transit-frequency curves ({meta["node_span"]})">'
        ),
        "<defs>",
        '  <filter id="glow-orange" x="-20%" y="-20%" width="140%" height="140%">',
        '    <feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>',
        "  </filter>",
        '  <filter id="glow-cyan" x="-20%" y="-20%" width="140%" height="140%">',
        '    <feGaussianBlur stdDeviation="2.0" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>',
        "  </filter>",
        "</defs>",
        f'<rect width="{W}" height="{H}" rx="6" fill="#0b0e13" stroke="#232a36" stroke-width="1.5"/>',
        f'<rect x="14" y="12" width="{W - 28}" height="32" rx="3" fill="#161b24" stroke="#232a36" stroke-width="1"/>',
        '<text x="26" y="32" fill="#ffa028" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="12" font-weight="700" letter-spacing="1.4">2AM LOGIC // PDKS</text>',
        (
            '<text x="192" y="32" fill="#8d97a5" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="11">'
            f'NGSPICE {meta["ngspice_version"]} + OSDI · {meta["pdk_count"]} OPEN PDKS ({meta["node_span"]}) · '
            f'{meta["total_passed_checks"]}/{meta["total_checks"]} CHECKS + {meta["total_known_deviations"]} DEV</text>'
        ),
        '<text x="932" y="32" text-anchor="end" fill="#3ee0e8" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="11">pdks.2amlogic.com →</text>',
    ]

    # Helper mappings
    # Panel 1: X = Vgs / VDD in [0, 1], Y = log10(Id / w_eff_um) in [-13, -2] (A/um)
    y1_min, y1_max = -13.0, -2.0

    def map_p1(x_norm, log_id):
        clamped = max(y1_min, min(y1_max, log_id))
        px = p1["x0"] + x_norm * p1["w"]
        py = p1["y0"] + p1["h"] - ((clamped - y1_min) / (y1_max - y1_min)) * p1["h"]
        return px, py

    # Panel 2: X = gm/Id in [2, 34] V^-1, Y = log10(fT_GHz) in [-2.0, 3.05] (0.01 GHz .. 1.1 THz)
    x2_min, x2_max = 2.0, 34.0
    y2_min, y2_max = -2.0, 3.05

    def map_p2(gmid_v, ft_ghz):
        gx = max(x2_min, min(x2_max, gmid_v))
        ly = max(y2_min, min(y2_max, math.log10(max(1e-3, ft_ghz))))
        px = p2["x0"] + ((gx - x2_min) / (x2_max - x2_min)) * p2["w"]
        py = p2["y0"] + p2["h"] - ((ly - y2_min) / (y2_max - y2_min)) * p2["h"]
        return px, py

    # Draw graticule boxes
    for p, title in [
        (p1, "01A // SUBTHRESHOLD &amp; ON-CURRENT · log10(Id/Weff) vs Vgs/VDD"),
        (p2, "01B // ANALOG SIZING FRONTIER · fT (GHz) vs gm/Id (V⁻¹) @ Vds=VDD/2"),
    ]:
        lines.append(f'<rect x="{p["x0"]}" y="{p["y0"]}" width="{p["w"]}" height="{p["h"]}" fill="#10141b" stroke="#232a36" stroke-width="1"/>')
        lines.append(f'<text x="{p["x0"]}" y="{p["y0"] - 7}" fill="#c6cdd6" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="10" font-weight="600">{title}</text>')

    # Panel 1 grid & labels
    for i in range(6):
        xn = i * 0.2
        gx, _ = map_p1(xn, y1_min)
        lines.append(f'<line x1="{gx:.1f}" y1="{p1["y0"]}" x2="{gx:.1f}" y2="{p1["y0"] + p1["h"]}" stroke="#232a36" stroke-width="0.7" stroke-dasharray="2,3"/>')
        lines.append(f'<text x="{gx:.1f}" y="{p1["y0"] + p1["h"] + 14}" text-anchor="middle" fill="#8d97a5" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="9.5">{xn:.1f}</text>')
    for exp in range(-12, -1, 2):
        _, gy = map_p1(0, exp)
        lines.append(f'<line x1="{p1["x0"]}" y1="{gy:.1f}" x2="{p1["x0"] + p1["w"]}" y2="{gy:.1f}" stroke="#232a36" stroke-width="0.7" stroke-dasharray="2,3"/>')
        lines.append(f'<text x="{p1["x0"] - 6}" y="{gy + 3:.1f}" text-anchor="end" fill="#8d97a5" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="9.5">10^{exp}</text>')
    lines.append(f'<text x="{p1["x0"] + p1["w"] / 2:.1f}" y="{p1["y0"] + p1["h"] + 28}" text-anchor="middle" fill="#8d97a5" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="9.5">Normalized Gate Drive |Vgs| / VDD (0.7 V → 5.0 V)</text>')
    lines.append(f'<text x="18" y="{p1["y0"] + p1["h"] / 2:.1f}" text-anchor="middle" transform="rotate(-90 18 {p1["y0"] + p1["h"] / 2:.1f})" fill="#8d97a5" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="9.5">Id / Weff (A/µm)</text>')

    # Panel 2 grid & labels
    for gm_tick in (5, 10, 15, 20, 25, 30):
        gx, _ = map_p2(gm_tick, 1.0)
        lines.append(f'<line x1="{gx:.1f}" y1="{p2["y0"]}" x2="{gx:.1f}" y2="{p2["y0"] + p2["h"]}" stroke="#232a36" stroke-width="0.7" stroke-dasharray="2,3"/>')
        lines.append(f'<text x="{gx:.1f}" y="{p2["y0"] + p2["h"] + 14}" text-anchor="middle" fill="#8d97a5" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="9.5">{gm_tick}</text>')
    for ft_tick, label in [(0.01, "10M"), (0.1, "100M"), (1, "1G"), (10, "10G"), (100, "100G"), (353, "353G"), (1000, "1T")]:
        _, gy = map_p2(10, ft_tick)
        stroke = "#2aa8b0" if ft_tick == 353 else "#232a36"
        lines.append(f'<line x1="{p2["x0"]}" y1="{gy:.1f}" x2="{p2["x0"] + p2["w"]}" y2="{gy:.1f}" stroke="{stroke}" stroke-width="0.7" stroke-dasharray="2,3"/>')
        lines.append(f'<text x="{p2["x0"] - 6}" y="{gy + 3:.1f}" text-anchor="end" fill="#8d97a5" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="9.5">{label}</text>')
    lines.append(f'<text x="{p2["x0"] + p2["w"] / 2:.1f}" y="{p2["y0"] + p2["h"] + 28}" text-anchor="middle" fill="#8d97a5" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="9.5">Transconductance Efficiency gm/Id (V⁻¹)</text>')

    # Plot curves on both panels
    for did, lbl, color, sw in picks:
        d = dev_map[did]
        vdd = d["vdd"]
        weff = d["w_eff_um"]
        pts1 = []
        for vg, ida in zip(d["id_vg"]["vg"], d["id_vg"]["id_sat_a"]):
            if ida and ida > 0:
                px, py = map_p1(vg / vdd, math.log10(ida / weff))
                pts1.append(f"{px:.1f},{py:.1f}")
        filt = ' filter="url(#glow-orange)"' if color == "#ffa028" else (' filter="url(#glow-cyan)"' if color == "#3ee0e8" else "")
        dash = ' stroke-dasharray="5,3"' if did == "ihp-sg13cmos5l:sg13_lv_nmos" else ""
        lines.append(f'<polyline fill="none" stroke="{color}" stroke-width="{sw}"{dash}{filt} points="{" ".join(pts1)}"/>')

        pts2 = []
        for gmid_v, ft_v in zip(d["gmid"]["gm_id"], d["gmid"]["ft_ghz"]):
            if gmid_v and ft_v and ft_v > 0:
                px, py = map_p2(gmid_v, ft_v)
                pts2.append(f"{px:.1f},{py:.1f}")
        if pts2:
            lines.append(f'<polyline fill="none" stroke="{color}" stroke-width="{sw}"{dash}{filt} points="{" ".join(pts2)}"/>')

    # Add IHP SG13G2 npn13G2 353 GHz HBT peak callout on Panel 2
    peak_ft = data["hbt"]["spec_checks"]["peak_ft_ghz"]
    hx, hy = map_p2(27.5, peak_ft)
    lines.append(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="4.2" fill="#0b0e13" stroke="#3ee0e8" stroke-width="2" filter="url(#glow-cyan)"/>')
    lines.append(f'<path d="M{hx:.1f},{hy + 6:.1f} v35 h-6" fill="none" stroke="#3ee0e8" stroke-width="0.8"/>')
    lines.append(f'<text x="{hx - 10:.1f}" y="{hy + 44:.1f}" text-anchor="end" fill="#3ee0e8" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="9.5" font-weight="700">SG13G2 npn13G2 HBT · {peak_ft:.0f} GHz fT</text>')

    # Bottom legend strip
    lines.append(f'<rect x="14" y="350" width="{W - 28}" height="46" rx="3" fill="#161b24" stroke="#232a36" stroke-width="1"/>')
    for idx, (did, lbl, color, _) in enumerate(picks):
        d = dev_map[did]
        ss_val = d["metrics"]["ss_mv_dec"]
        ly = 367 + (idx // 4) * 20
        cx = 42 + (idx % 4) * 230
        lines.append(f'<line x1="{cx}" y1="{ly - 4}" x2="{cx + 14}" y2="{ly - 4}" stroke="{color}" stroke-width="2.4"/>')
        lines.append(f'<text x="{cx + 20}" y="{ly}" fill="#c6cdd6" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="11">{lbl} ({ss_val:.0f} mV/dec)</text>')

    lines.append("</svg>\n")
    return "\n".join(lines)


def cache_bust_hashes(repo_root):
    """Return [(name, path, digest)] for every asset site/index.html cache-busts.

    CACHE_BUSTED_ASSETS pairs the name as the HTML references it with the file
    it resolves to under repo_root. digest is the first 12 hex characters of
    that file's SHA-256, i.e. the exact value the HTML must carry as
    ``<name>?v=<digest>``.
    """
    out = []
    for name, rel in CACHE_BUSTED_ASSETS:
        path = os.path.join(repo_root, *rel)
        if not os.path.exists(path):
            raise SystemExit(f"missing {path}")
        with open(path, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()[:12]
        out.append((name, path, digest))
    return out


def cache_bust_token_re(name):
    """Match each ``<name>?v=<token>`` reference; the gate and --fix-hashes share it.

    Group 1 is ``<name>?v=`` and group 2 the whole token, up to the closing
    quote. A longer name sharing the suffix ("mystyles.css") does not match.
    """
    return re.compile(rf"(?<![\w.-])({re.escape(name)}\?v=)([^\"'\s<>]*)")


def check_cache_bust_hashes(repo_root):
    """Fail unless site/index.html references each cache-busted asset as <name>?v=<digest>.

    At least one reference is required, and every reference must carry exactly
    the current digest.

    Every stale reference is named in the one error, so the log shows the whole
    set rather than only the first mismatch.
    """
    html_path = os.path.join(repo_root, "site", "index.html")
    if not os.path.exists(html_path):
        return
    with open(html_path) as f:
        html = f.read()
    stale = [
        f"{name}?v={digest}"
        for name, _path, digest in cache_bust_hashes(repo_root)
        if {m.group(2) for m in cache_bust_token_re(name).finditer(html)} != {digest}
    ]
    if stale:
        raise SystemExit(
            "site/index.html missing cache-busted reference "
            + ", ".join(f"'{ref}'" for ref in stale)
            + " (run: python3 scripts/build_site_data.py --fix-hashes)"
        )


def stamp_cache_bust_hashes(repo_root):
    """Rewrite the ?v= token of every cache-busted asset in site/index.html to its current digest.

    Returns [(name, old, new)], one entry per reference that moved; nothing is
    written when every reference is already current. A reference the HTML does
    not carry at all is left for check_cache_bust_hashes() to report, never
    invented here. Only what cache_bust_token_re() matches is rewritten.
    """
    html_path = os.path.join(repo_root, "site", "index.html")
    if not os.path.exists(html_path):
        return []
    with open(html_path) as f:
        html = f.read()
    changed = []
    for name, _path, digest in cache_bust_hashes(repo_root):
        def stamp(m):
            if m.group(2) != digest:
                changed.append((name, m.group(2), digest))
            return m.group(1) + digest

        html = cache_bust_token_re(name).sub(stamp, html)
    if changed:
        with open(html_path, "w") as f:
            f.write(html)
    return changed


def node_span(pdks):
    ordered = sorted(pdks, key=lambda p: p["node_nm"])
    return f"{ordered[0]['node_label']} – {ordered[-1]['node_label']}"


def check_site_counts(repo_root, data):
    """Cross-check the site against pdks/, the README and the audit rows."""
    pdk_dir = os.path.join(repo_root, "pdks")
    pdks, meta, audit = data["pdks"], data["meta"], data["audit"]
    readme = os.path.join(repo_root, "README.md")
    headline, rows, problems = readme_counts.read(readme)
    if problems:
        raise SystemExit("\n".join(problems))
    # Each list must independently have exactly one row per pdks/ directory.
    for source, entries in (("site", [{"pdk": p["id"]} for p in pdks]), ("README.md", rows)):
        ok, message = readme_counts.check_table(entries, pdk_dir)
        if not ok:
            raise SystemExit(f"{source}: {message}")

    table = {r["pdk"]: r["counts"] for r in rows}
    receipts = Counter(d["pdk"] for d in audit["deviations"])
    for idx, pdk in enumerate(pdks):
        pid, c = pdk["id"], pdk["checks"]
        counts = c["passed"], c["total"], c["known_deviations"]
        if counts != table[pid]:
            raise SystemExit(
                f"{pid}: README.md says {readme_counts.show(table[pid])}, site says {readme_counts.show(counts)}"
            )
        ledger = [r for r in audit["checks"] if r[0] == idx]
        kinds = Counter(r[2] for r in ledger)
        checks = [r for r in ledger if r[2] != "known-deviation"]
        if counts != (sum(r[7] for r in checks), len(checks), kinds["known-deviation"]):
            raise SystemExit(f"{pid}: audit rows disagree with site counts {counts}")
        for kind in ("published", "derived", "bound", "measured"):
            if c[kind] != kinds[kind]:
                raise SystemExit(f"{pid}: {c[kind]} {kind} checks but {kinds[kind]} in audit")
        badges = sum(row["cells"][pid]["devs"] for row in audit["domain_matrix"])
        if receipts[pid] != c["known_deviations"] or badges != c["known_deviations"]:
            raise SystemExit(f"{pid}: {receipts[pid]} receipts, {badges} badges, {c['known_deviations']} deviations")

    ok, message = readme_counts.check_headline(headline, rows, readme)
    if not ok:
        raise SystemExit(message)
    totals = {
        "pdk_count": len(pdks),
        "node_span": node_span(pdks),
        "device_count": len(data["devices"]) + 1,
        "total_passed_checks": sum(c[0] for c in table.values()),
        "total_checks": headline[0],
        "total_known_deviations": headline[1],
    }
    for key, value in totals.items():
        if meta[key] != value:
            raise SystemExit(f"meta.{key}: site says {meta[key]}, expected {value}")
    if len(audit["checks"]) != sum(headline) or len(audit["deviations"]) != headline[1]:
        raise SystemExit("audit row counts disagree with README.md")
    if not re.fullmatch("[0-9a-f]{40}", meta.get("ci_commit", "")) or not meta.get("ci_run_id"):
        raise SystemExit("missing CI commit or run ID")


def validate_site(repo_root):
    """Validate site/data/pdk_instrument.json, SVG asset, and HTML cache-busting hashes."""
    json_path = os.path.join(repo_root, "site", "data", "pdk_instrument.json")
    svg_path = os.path.join(repo_root, "site", "assets", "subthreshold.svg")

    for p in (json_path, svg_path):
        if not os.path.exists(p):
            raise SystemExit(f"missing required artifact: {p}")

    with open(json_path) as f:
        raw_json = f.read()
    size_kb = len(raw_json.encode("utf-8")) / 1024.0
    data = json.loads(raw_json)
    # A card (including BSIM-CMG 111's bsimcmg_va) would be inside a JSON
    # string, where newlines are escaped. Reject the directive for any model.
    if re.search(r"\.model\b", json.dumps(data), re.IGNORECASE):
        raise SystemExit("pdk_instrument.json contains raw .model card text (forbidden)")
    check_site_counts(repo_root, data)
    # Includes the full audit ledger and GT2N's per-quantity BEOL citations.
    if not (120.0 <= size_kb <= 544.0):
        raise SystemExit(f"pdk_instrument.json size {size_kb:.1f} KB outside expected 120..544 KB budget")

    assert len(data["devices"]) >= 20, "expected >= 20 characterized MOS devices"
    assert data["hbt"]["spec_checks"]["peak_ft_ghz"] >= 300.0, "expected HBT peak fT >= 300 GHz"

    # Verify every BEOL gap in pdks/<pdk>/interconnect.csv stays an explicit gap (never estimated)
    for p in data["pdks"]:
        pid = p["id"]
        csv_path = os.path.join(repo_root, "pdks", pid, "interconnect.csv")
        with open(csv_path) as f:
            csv_gaps = {(r["layer"], r["quantity"]) for r in csv.DictReader(f) if r["status"] == "gap"}
        json_gaps = set()
        for group in ("metals", "vias"):
            for lay_obj in data["beol"][pid][group]:
                for qk, qv in lay_obj["quantities"].items():
                    if qv["status"] == "gap":
                        if qv["value"] is not None or qv["value_nm"] is not None:
                            raise SystemExit(f"{pid} {lay_obj['layer']}.{qk} gap must have null value")
                        json_gaps.add((lay_obj["layer"], qk))
        if csv_gaps != json_gaps:
            raise SystemExit(f"{pid}: BEOL gap set mismatch: csv={len(csv_gaps)} vs json={len(json_gaps)}")

    # The README figure and static descriptions must match the same data.
    import xml.etree.ElementTree as ET

    with open(svg_path) as f:
        svg = f.read()
    ET.fromstring(svg)
    if svg != render_readme_svg(data):
        raise SystemExit("stale README figure (run with --rerender-svg)")
    meta = data["meta"]
    with open(os.path.join(repo_root, "README.md")) as f:
        readme = f.read()
    if (
        f"{meta['total_checks']:,}-Check Audit Matrix" not in readme
        or f"![{meta['pdk_count']}-PDK " not in readme
        or "](site/assets/subthreshold.svg)" not in readme
    ):
        raise SystemExit("README.md instrument count or figure link is stale")
    summary = (
        f"{meta['pdk_count']} open PDKs ({meta['node_span']}), "
        f"{meta['total_checks']:,} cited checks and {meta['total_known_deviations']} known deviations"
    )
    with open(os.path.join(repo_root, "site", "index.html")) as f:
        if summary not in f.read():
            raise SystemExit(f"site/index.html description should include {summary!r}")

    check_cache_bust_hashes(repo_root)

    print(
        f"VALIDATED: {len(data['pdks'])} PDKs, {len(data['devices'])} MOS devices + npn13G2 HBT, "
        f"{data['meta']['total_passed_checks']}/{data['meta']['total_checks']} checks + "
        f"{data['meta']['total_known_deviations']} deviations, JSON {size_kb:.1f} KB."
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--prefix", help="Bootstrapped PDK prefix containing tools/ngspice and all PDKs")
    ap.add_argument("--ci-dir", help="Directory containing sanity-<pdk>-*/sanity-results.json artifacts")
    ap.add_argument("--ci-run", type=int, help="GitHub Actions run ID for the artifacts")
    ap.add_argument("--ci-commit", help="Full commit SHA tested by that run")
    ap.add_argument("--out", default=os.path.join(REPO_ROOT, "site", "data", "pdk_instrument.json"))
    ap.add_argument("--svg", default=os.path.join(REPO_ROOT, "site", "assets", "subthreshold.svg"))
    ap.add_argument("--validate-only", action="store_true", help="Validate committed site artifacts without running ngspice")
    ap.add_argument("--fix-hashes", action="store_true", help="Rewrite the ?v= cache-bust tokens in site/index.html to the assets on disk, then validate")
    ap.add_argument("--rerender-svg", action="store_true", help="Re-render SVG from existing pdk_instrument.json and validate")
    args = ap.parse_args()

    if args.fix_hashes and (args.validate_only or args.rerender_svg):
        raise SystemExit("--fix-hashes cannot be combined with --validate-only or --rerender-svg")

    if args.fix_hashes:
        changed = stamp_cache_bust_hashes(REPO_ROOT)
        for name, old, new in changed:
            print(f"STAMPED: site/index.html {name}?v={old} -> {new}")
        if not changed:
            print("site/index.html cache-bust hashes already current")
        validate_site(REPO_ROOT)
        return 0

    if args.rerender_svg:
        with open(args.out) as f:
            data = json.load(f)
        os.makedirs(os.path.dirname(args.svg), exist_ok=True)
        with open(args.svg, "w") as f:
            f.write(render_readme_svg(data))
        validate_site(REPO_ROOT)
        return 0

    if args.validate_only:
        validate_site(REPO_ROOT)
        return 0

    if not args.prefix or not args.ci_dir or not args.ci_run or not args.ci_commit:
        ap.error("regeneration requires --prefix, --ci-dir, --ci-run and --ci-commit")

    prefix = os.path.abspath(os.path.expanduser(args.prefix))
    ng = os.path.join(prefix, "tools", "ngspice", "bin", "ngspice")
    if not os.path.exists(ng):
        raise SystemExit(f"ngspice binary not found at {ng}")

    specs = build_device_specs(prefix)
    print(f"1/4 Sweeping {len(specs)} MOS devices across {len(PDK_META)} PDKs (DC Id-Vg, Id-Vd, 10 MHz 2-port .ac Y-params)...")
    devices = []
    for sp in specs:
        d = sweep_mos_device(ng, sp)
        devices.append(d)
        print(
            f"  {d['id']:32s} Vt={d['metrics']['vt_lin_v']} V  SS={d['metrics']['ss_mv_dec']} mV/dec  "
            f"Idsat={d['metrics']['idsat_norm']} {d['norm_unit']}  fT_peak={d['metrics']['peak_ft_ghz']} GHz"
        )

    print("2/4 Sweeping IHP SG13G2 npn13G2 (353 GHz SiGe HBT) + reading IC-CAP 300 K wafer points...")
    hbt, iccap_300k = sweep_ihp_hbt_and_silicon(ng, prefix)
    tr1um_pts = load_tr1um_silicon_points()
    for d in devices:
        if d["pdk"] == "ihp-sg13g2" and d["name"] in iccap_300k:
            d["silicon_ref"] = iccap_300k[d["name"]]
        elif d["pdk"] == "tr1um" and d["name"] in tr1um_pts:
            d["silicon_ref"] = dict(
                source="Tokai Rika [OS00] Table I-2-7 digitized silicon & sim points (|Vds|=5V)",
                points=tr1um_pts[d["name"]],
            )

    print("3/4 Aggregating CI sanity-results.json verdicts & BEOL interconnect.csv tables...")
    per_pdk_counts, domain_matrix, deviations, all_checks, iccap_shifts = load_ci_audit(args.ci_dir)
    beol = load_beol_tables(REPO_ROOT)

    pdks_out = []
    for p in PDK_META:
        entry = dict(p)
        entry["checks"] = per_pdk_counts[p["id"]]
        pdks_out.append(entry)

    total_passed = sum(c["passed"] for c in per_pdk_counts.values())
    total_checks = sum(c["total"] for c in per_pdk_counts.values())
    total_devs = sum(c["known_deviations"] for c in per_pdk_counts.values())

    payload = dict(
        meta=dict(
            instrument="2AM LOGIC // pdks",
            ngspice_version="47",
            openvaf_version="v24.0.2mob",
            bsimcmg_version=["107.0.0", "111.2.1"],
            ci_run_id=args.ci_run,
            ci_commit=args.ci_commit,
            pdk_count=len(pdks_out),
            device_count=len(devices) + 1,
            node_span=node_span(pdks_out),
            total_passed_checks=total_passed,
            total_checks=total_checks,
            total_known_deviations=total_devs,
            ac_probe_freq_hz=10e6,
        ),
        pdks=pdks_out,
        devices=devices,
        hbt=hbt,
        iccap_temp_shifts=iccap_shifts,
        audit=dict(
            domain_matrix=domain_matrix,
            deviations=deviations,
            checks_columns=["pdk_idx", "check", "kind", "value", "lo", "hi", "unit", "ok"],
            checks=all_checks,
        ),
        beol=beol,
    )

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(payload, f, separators=(",", ":"))

    print("4/4 Rendering dark-mode vector SVG for README.md...")
    os.makedirs(os.path.dirname(args.svg), exist_ok=True)
    svg_text = render_readme_svg(payload)
    with open(args.svg, "w") as f:
        f.write(svg_text)

    for name, old, new in stamp_cache_bust_hashes(REPO_ROOT):
        print(f"  stamped site/index.html {name}?v={old} -> {new}")
    validate_site(REPO_ROOT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
