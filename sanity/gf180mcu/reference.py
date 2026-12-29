"""Reference values for the GF180MCU sanity checks.

Sources (both from google/gf180mcu-pdk at de3240d7529a6970437ac3344820aaae7839f215,
published at gf180mcu-pdk.readthedocs.io):

[MRG]  "Model vs. EP Nominal Target", Spice Model Reference Guide section 2.5,
       docs/analog/model_parameters/LV/tables_clear/19_mos_3p3.csv and
       21_mos_6p0.csv. EP specification targets for the slow / typical / fast
       models: Idsat at |Vds| = |Vgs| = VDD, Vbs = 0, and Vth0 by the max-gm
       method (Vds = 0.05 V; 0.1 V for the native device).
[EPS]  "Electrical Parameters Specification", sections 1.0 (3.3 V) and 2.0
       (6 V): docs/analog/spice/elec_specs/tables_clear/1_Low_Voltage_Devices.csv
       and 2_Medium_Voltage_Devices6v.csv. Ioff at |Vds| = 1.1 * VDD, 25 C,
       and subthreshold slope, with min/typ/max limits.

Conditions: 25 C (the temperature [EPS] states), W = 10 um. [MRG] gives
targets for the slow, typical and fast models; they are checked at the
model library's ss, typical and ff corners.

Extraction definitions:
  Vth0: [MRG] says only "max Gm". Taking the tangent at peak gm, its Vgs
        intercept, minus Vds/2 (the usual linear-extrapolation convention)
        reproduces all five typical values to the printed 10 mV; without the
        Vds/2 term every device is off by Vds/2. Inferred, not stated.
  SS:   steepest swing over a 60 mV gate window in subthreshold, at
        |Vds| = 0.05 V. [EPS] gives only an upper limit, so any reasonable
        definition serves.
"""

TEMP = 25

# device: W, L (um), VDD, Vds for Vth0, Idsat typ (uA/um), Vth0 typ (V),
# Ioff limit (pA/um, None = not specified), Vds for Ioff
DEVICES = {
    "nfet_03v3":     dict(w=10, l=0.28, vdd=3.3, vlin=0.05, idsat=510, vth0=0.63, ioff_max=100, voff=3.63),
    "pfet_03v3":     dict(w=10, l=0.28, vdd=3.3, vlin=0.05, idsat=250, vth0=0.73, ioff_max=20, voff=3.63),
    "nfet_06v0":     dict(w=10, l=0.70, vdd=6.0, vlin=0.05, idsat=570, vth0=0.73, ioff_max=10, voff=6.6),
    "pfet_06v0":     dict(w=10, l=0.55, vdd=6.0, vlin=0.05, idsat=290, vth0=0.85, ioff_max=10, voff=6.6),
    "nfet_06v0_nvt": dict(w=10, l=1.80, vdd=6.0, vlin=0.10, idsat=535, vth0=-0.12, ioff_max=None, voff=6.6),
}
# Magnitudes: pFET Idsat and Vth0 are negative in the tables.

# [MRG] slow and fast EP targets: corner -> device -> (Idsat uA/um, Vth0 V)
CORNERS = {
    "ss": {"nfet_03v3": (430, 0.73), "pfet_03v3": (210, 0.85), "nfet_06v0": (480, 0.85),
           "pfet_06v0": (240, 0.98), "nfet_06v0_nvt": (430, 0.08)},
    "ff": {"nfet_03v3": (590, 0.53), "pfet_03v3": (290, 0.61), "nfet_06v0": (660, 0.61),
           "pfet_06v0": (340, 0.72), "nfet_06v0_nvt": (640, -0.32)},
}

SS_MAX = 150.0  # mV/dec, [EPS] max for the four 3.3 V and 6 V devices

# Passives and temperature, [EPS] sections 5.7 (metal TC, from
# 5_General_Specification7.csv), 6.1A/B (high-resistance poly, from
# 6_Passive_Elements1/2.csv) and 6.2 (MIM, 6_Passive_Elements4/5/6.csv).
# [EPS] gives TCs as MIN/TYP/MAX with no temperature range or fit stated.
# We take TC1 as the linear coefficient of a quadratic fit of X(T) about
# 25 C over -40 to 125 C, the range the models were extracted over
# (Spice Model Reference Guide 2.1), and check it within [EPS]'s window.
# Rsheet: R * W / L of a W = 10 um, L = 200 um resistor at 25 C ([EPS]
# monitors film Rs at W = 10 um). C: per area of a 350 x 50 um capacitor at
# V = 0 ([EPS]'s structure). Contact and via TCs are not checked: they have
# no standalone model device.
TEMPS = (-40, -15, 10, 25, 60, 95, 125)
# (model, kind, instance geometry, Rsheet or C/area window, TC1 window ppm/K)
PASSIVES = [
    ("ppolyf_u_1k", "res", "r_width=10u r_length=200u", (800, 1000, 1200), (-1200, -1000, -800)),
    ("ppolyf_u_2k", "res", "r_width=10u r_length=200u", (1600, 2000, 2400), (-1900, -1650, -1300)),
    ("rm1", "metal", "r_width=1u r_length=2000u", None, (2800, 3300, 3800)),
    ("rm2", "metal", "r_width=1u r_length=2000u", None, (2800, 3300, 3800)),
    ("rm3", "metal", "r_width=1u r_length=2000u", None, (2800, 3300, 3800)),
    ("rm4", "metal", "r_width=1u r_length=2000u", None, (2800, 3300, 3800)),
    ("tm6k", "metal", "r_width=2u r_length=2000u", None, (3000, 3500, 4000)),
    ("tm9k", "metal", "r_width=2u r_length=2000u", None, (3100, 3700, 4300)),
    ("tm11k", "metal", "r_width=2u r_length=2000u", None, (3100, 3700, 4300)),
    ("tm30k", "metal", "r_width=2u r_length=2000u", None, (3300, 3900, 4500)),
    ("cap_mim_1f5fF", "cap", "c_width=350u c_length=50u", (1.27, 1.5, 1.73), (9.9, 13.3, 16.6)),
    ("cap_mim_1f0fF", "cap", "c_width=350u c_length=50u", (0.9, 1.0, 1.1), (None, 10, 20)),
    ("cap_mim_2f0fF", "cap", "c_width=350u c_length=50u", (1.8, 2.0, 2.2), (None, 18.8, None)),
]
KNOWN_DEVIATIONS = {
    ("cap_mim_1f5fF", "tc1"): "the model sets c_tc1 = 40.6 ppm/K, outside GF's own 9.9-16.6 ppm/K "
                              "window for the 1.5 fF/um2 MIM (reported: gf180mcu_fd_pr#46; per the "
                              "maintainer, no open-PDK run has used this option, all used 2.0 fF/um2)",
}

TOL = dict(
    idsat=0.02,  # relative; printed to 3 significant figures
    vth0=0.010,  # V; printed to 2 decimals (+-5 mV) plus 5 mV margin
)

# ---------------------------------------------------------------------------
# 5 V MOSFETs, SAB (salicide block, *_dss) MOSFETs, native nFET gated-off
# leakage and 3 kohm/sq poly (issue #252).
#
# Same repository and commit as [MRG] / [EPS] above. Each file read, with its
# SHA-256, under docs/analog/; spice/... is spice/elec_specs/tables_clear/,
# LV/... is model_parameters/LV/tables_clear/.
#
# [EPS5]  spice/.../3_Medium_Voltage_Devices5v.csv  (section 3.0)
#         778515e2603aeafffa5d350d7167fbf4223551aac5af531572c493d1f52aaf65
#         5 V Vt0, Idsat (MIN / TYP / MAX), Ioff at |Vds| = 5.5 V, 25 C.
# [MRG5]  LV/22_mos_6p0_1.csv
#         1c562ac0866d4c6e8b1a9feca78b60841b3d4d4f3729d4657fa1a6afb6cd85bc
#         5 V slow / typical / fast EP targets.
# [SAB33] LV/20_MOS_3p3_SAB.csv
#         513819f509328b86974dfae968939cd5ef6f04532194998376b27d68226d55b9
# [SAB5]  LV/22_mos_6p0_2.csv
#         709cc2ed457467c5b9e2dd5664a04ef1a33fefc512ae6f797314745a79d5cdda
# [SAB6]  LV/21_mos_6p0_2.csv
#         e5ee8cfe8f35c2b193041d014b9ad7db6305695fe3d7c501182cbf3f841d7123
#         3.3 V, 5 V and 6 V *_dss slow / typical / fast Idsat, Vth0, Idlin.
#         The same values appear as MIN / TYP / MAX in spice/.../7_SAB1..6.csv
#         (sections 7.1 3.3 V, 7.2 5 V, 7.3 6 V; N then P), which also give
#         W/L and the SAB lengths (DOP drain side, SOP source side):
#         7_SAB1 dd0a6df60dcc9275fc1f5e5270e850f41be50b49eb81cee983fa7ff81b86d2cb
#         7_SAB2 a4141c18645bf0a352265cb36bb7f25ea9e1da1c48ecab2d67ea75e1c71c84ec
#         7_SAB3 d84f088df2469b56ed147847bc71cbb0967dca08b941f2694d9db0dda9c2541c
#         7_SAB4 810ee067118ce8ff278ec268cb45db72e453849866d298c24fb691ab00a01b58
#         7_SAB5 f53021f0c0632dfc30187e560d284c7501824598c5dbdec9428d5ef41c527cc0
#         7_SAB6 744dfb8cefe1b80c04736ddf7bf2e2bbe53085c835ead483bc5d4975ad6a1025
# [EPSN]  spice/.../4_Native_Vt_transistor.csv  (section 4.0)
#         39b2e0357f8e6ea9d2cc548455a80d04b6da7e0052b885dd4fd6686042a8801a
#         Ioff at |Vds| = 6.6 V, Vgs = Vt0 - 0.5 V, 25 C: typ 1, max 50 uA/um,
#         no minimum. The unit is uA/um as printed. The model gives about
#         1.3e-6 uA/um (1.3 pA/um) typical: that matches the printed "1" only
#         if the unit were meant as pA/um. Not assumed: the bound is applied as
#         printed, so it is a very loose one.
# [EPSR3] spice/.../6_Passive_Elements3.csv
#         cf126655817402457026da93917ce236e5527663012bda5ba65a3c2f3b0ce1dc
#         ppolyf_u_3k Rsheet 2250 / 3000 / 3750 ohm/sq at W = 10 um; TCR1 and
#         VCR1 are "--" (gaps).
# [LV25]  model_parameters/LV/LV_2_5.rst
#         4c6580655db93edcbda59bec3285b14960d82a1ef8d380119361b79bf89e824b
#         which table is 5 V, the SAB lengths, Vth0 by max gm at Vd = 0.05 V.
#
# Extraction definitions and assumptions (25 C, source and bulk at 0 V, pFET
# magnitudes; currents divided by W = 10 um):
#   Idsat  |Id| at |Vds| = |Vgs| = VDD.
#   Vth0   max gm at |Vds| = 0.05 V, as for the rows above.
#   Idlin  |Id| at |Vgs| = VDD, |Vds| = 0.1 V. ASSUMED: none of the files above
#          states a bias; 0.1 V is the |Vds| GF states for its LDMOS Idlin
#          ([HVEPS] below).
#   Ioff   5 V: |Id| at Vgs = 0, |Vds| = 5.5 V.
#   native gated-off Ioff: |Id| at |Vds| = 6.6 V, Vgs = Vt0 - 0.5 V. ASSUMED:
#          Vt0 is the value extracted from the same model and corner (max gm,
#          |Vds| = 0.1 V), as a measurement would use the die's own threshold,
#          not the printed target; [EPSN] does not say which.
#   3k Rsheet: film sheet resistance of a W = 10 um, L = 200 um resistor at
#          0.1 V: the voltage across the subcircuit's body resistor rb (nodes
#          11 to 21, so without the two end resistors) over the signed current,
#          times the effective (W - 2 r_dw) / (L - 2 r_dl) of the subcircuit
#          (unlike PASSIVES, which divides the terminal resistance by drawn
#          L / W). The library's res_ss / res_typical / res_ff sections (not
#          the MOS ss / typical / ff) are checked. [EPSR3] is a process window,
#          not a set of corner targets, so every section must lie in MIN..MAX
#          (published); TYP is shown beside it. The order res_ff < res_typical
#          < res_ss is a derived check.
# Tolerances: Idsat and Vth0 as TOL. Idlin is printed to two figures, so it is
# given the larger of TOL["idsat"] and half a unit of the last printed figure
# (0.5 uA/um). Limits (bounds, windows) are applied as printed.
#
# nfet_05v0 / pfet_05v0 are subcircuits over the nfet_06v0 / pfet_06v0 cards.
# The 3.3 V and 5 V *_dss rows use the subcircuits' default l, d_sab and s_sab
# (given explicitly anyway); the 6 V rows are longer. There is no 05v0_dss
# subcircuit.
SECTIONS_MOS = ("ss", "typical", "ff")
IDLIN_VDS = 0.1
IDLIN_ABS_TOL = 0.5  # uA/um

# [EPS5] / [MRG5]: device -> W, L (um), corner -> (Idsat uA/um, Vth0 V), magnitudes
MOS_5V_VDD, MOS_5V_VOFF, MOS_5V_IOFF_MAX = 5.0, 5.5, 10.0  # V, V, pA/um
MOS_5V = {
    "nfet_05v0": dict(w=10, l=0.6, targets={"ss": (400, 0.82), "typical": (500, 0.70), "ff": (600, 0.58)}),
    "pfet_05v0": dict(w=10, l=0.5, targets={"ss": (200, 0.96), "typical": (240, 0.83), "ff": (280, 0.70)}),
}


def _sab(dev, vdd, l, d_sab, s_sab, ss, typical, ff):
    return dict(dev=dev, vdd=vdd, w=10, l=l, d_sab=d_sab, s_sab=s_sab,
                targets={"ss": ss, "typical": typical, "ff": ff})


# [SAB33] / [SAB5] / [SAB6]: corner -> (Idsat uA/um, Vth0 V, Idlin uA/um), magnitudes
SAB = (
    _sab("nfet_03v3_dss", 3.3, 0.28, 1.78, 0.48, (426, 0.73, 52), (505, 0.63, 57), (586, 0.53, 63)),
    _sab("pfet_03v3_dss", 3.3, 0.28, 1.78, 0.48, (206, 0.84, 18), (245, 0.72, 20), (286, 0.60, 23)),
    _sab("nfet_06v0_dss", 5.0, 0.60, 3.78, 0.28, (398, 0.84, 39), (498, 0.72, 46), (598, 0.58, 53)),
    _sab("pfet_06v0_dss", 5.0, 0.50, 2.78, 0.28, (187, 0.97, 12), (233, 0.84, 14), (280, 0.71, 17)),
    _sab("nfet_06v0_dss", 6.0, 0.70, 3.78, 0.28, (477, 0.85, 38), (568, 0.73, 44), (657, 0.60, 49)),
    _sab("pfet_06v0_dss", 6.0, 0.55, 2.78, 0.28, (238, 0.98, 12), (288, 0.85, 15), (338, 0.72, 17)),
)

# [EPSN]: nfet_06v0_nvt 10/1.8 (DEVICES); offset below Vt0 (V), |Vds| (V), uA/um
NVT_OFF = dict(below_vt0=0.5, vds=6.6, typ=1.0, max=50.0, vgstart=-1.0)

# [EPSR3]
# w, l drawn (um); dw, dl (m) are the pinned subcircuit's r_dw and r_dl
RES_3K = dict(model="ppolyf_u_3k", w=10, l=200, dw=0.02256e-6, dl=-0.0932e-6, window=(2250, 3000, 3750))
# library section, in the order of rising resistance
RES_SECTIONS = ("res_ff", "res_typical", "res_ss")

# Report row name -> (window, reason), as HV_KNOWN below, for the rows of this
# section.
_N5_VT = ("nfet_05v0 and nfet_06v0_dss (5 V) are the same nfet_06v0 card at 10/0.6 and give 0.716 / 0.714 V "
          "typical; [MRG5] prints 0.70 V here and [SAB5] 0.72 V, and the model sits between, high of [MRG5]")
_P5_VT = ("pfet_05v0 and pfet_06v0_dss (5 V) are the same pfet_06v0 card at 10/0.5 and give 0.846 / 0.844 V "
          "typical; [MRG5] prints 0.83 V here and [SAB5] 0.84 V, and the model follows the latter")
_P5_ID = ("the model gives %s uA/um against %s in [MRG5] / [EPS5]; its values agree with the 5 V SAB table "
          "[SAB5] for the same card and size (187 / 233 / 280), not with the non-SAB one")
# Windows are the observed values: +-5 mV for Vth0, +-1 % for Idsat, +-0.5 % for Rsheet.
MOS_KNOWN = {
    "nfet_05v0 ss Vth0": ((0.837, 0.847), _N5_VT),
    "nfet_05v0 typical Vth0": ((0.711, 0.721), _N5_VT),
    "pfet_05v0 ss Vth0": ((0.971, 0.981), _P5_VT),
    "pfet_05v0 typical Vth0": ((0.841, 0.851), _P5_VT),
    "pfet_05v0 ff Vth0": ((0.710, 0.720), _P5_VT),
    "pfet_05v0 ss Idsat": ((187.1, 190.9), _P5_ID % (189, 200)),
    "pfet_05v0 typical Idsat": ((232.5, 237.1), _P5_ID % (235, 240)),
}

# ---------------------------------------------------------------------------
# 10 V asymmetric LDMOS and Schottky diode (issue #242).
#
# Same repository and commit as [MRG] / [EPS] above. SHA-256 of each file
# (under docs/analog/):
#
# [HVMRG] model_parameters/HV/tables_clear/5_Nominal1.csv
#         b373ec0fb81e711f7fc31612acdfe33d4efaaf27f5674816598d9765867c2db0
#         EP targets, slow / typical / fast, W/L = 25/0.6, nf=1; and
#         .../5_Nominal2.csv
#         aaaac0f8413ff709bad45924770d7a5508efe2e11c9bdde9ca323c5d7dfa87c7
#         its biases: Idsat at |Vds| = 10 V, |Vgs| = 6 V; Vtlin at
#         |Vds| = 0.05 V, |Id| = 0.1 * (W/L) uA.
# [HVEPS] spice/elec_specs/tables_clear/8_LDMOS1.csv (LDNMOS)
#         00361dbfaeeb4ac29266e640e576cad4bb6fdbafe30b55528ca6fc581e6099f8
#         and .../8_LDMOS2.csv (LDPMOS)
#         4a5a1b7cde281e97ed68ef409d6fefd6d6955c002d725e36e8c68921a22d0932
#         Idlin at |Vgs| = 6 V, |Vds| = 0.1 V (MIN / TYP / MAX) and Ioff at
#         |Vds| = 11 V, 25 C (upper limit on the magnitude: 20 pA/um).
# [SCEP]  model_parameters/LV/tables_clear/24_EP_Nominal.csv
#         9ec52b0321b2dbeb566b57a40391580a453c59adde7fd6bd3550c3d697ac55ae
#         sc_diode, W/L/m = 0.62u/20u/4: BV min -10, typ -17 V; I_leak typ 35,
#         max 200 nA/um^2; Von 0.22 / 0.32 / 0.42 V. The CSV has no bias; the
#         page that includes it (model_parameters/LV/LV_3.rst, section 3.2)
#         states them: Von at a forward 1 uA/um^2, BV at a reverse
#         10 uA/um^2, I_leak at 6.6 V reverse.
#
# Assumptions and normalisation:
#   LDMOS  currents are divided by W = 25 um; source and bulk at 0 V; pFET
#          values carry GF's negative sign. [HVEPS] gives no gate bias for
#          Ioff: Vgs = 0 is assumed. Vtlin is interpolated in log(|Id|). The
#          simulated Ioff includes ngspice's gmin (about 0.4 pA/um here).
#   diode  area = W * L * m = 0.62 * 20 * 4 = 49.6 um^2 (inferred: m parallel
#          fingers); current densities are per that area. The instance is
#          given as area = 12.4 um^2, pj = 41.24 um, m = 4. The card's
#          sidewall terms (jsw, cjp) are zero. 25 C.
# Tolerances. The tables above state no model-to-target tolerance.
#   LDMOS Idsat: 2 % (TOL["idsat"]). This is not the printed rounding, which
#     is only +-0.5 uA/um (0.09 to 0.25 %). It is this repository's allowance
#     for how closely a model is centred on an EP target, the one already
#     applied to the 3.3 V and 6 V [MRG] Idsat rows; it predates these rows
#     and is an engineering choice, not a GF figure.
#   Vtlin 10 mV (TOL["vth0"], likewise shared). The diode's typical targets
#     get an allowance for the printed rounding (Von 2 decimals, 10 mV; I_leak
#     2 figures, 2 % (+-0.5 nA/um^2 is 1.4 %); BV a whole volt, +-0.5 V).
#     Published MIN / MAX limits are applied as printed, with no allowance.
LDMOS = dict(w=25, l=0.6, vg=6.0, vlin=0.05, vidlin=0.1, vsat=10.0, voff=11.0, vstep=0.005)
LDMOS_ICC = 0.1 * LDMOS["w"] / LDMOS["l"] * 1e-6  # A
# GF corner name -> smbb000149.spice section
LDMOS_SECTIONS = {"slow": "ss", "typical": "typical", "fast": "ff"}
# [HVMRG], signed: device -> corner -> (Idsat uA/um, Vtlin V), as printed
LDMOS_TARGETS = {
    "nfet_10v0_asym": {"slow": (444, 0.97), "typical": (535, 0.84), "fast": (626, 0.71)},
    "pfet_10v0_asym": {"slow": (-200, -0.88), "typical": (-260, -1.02), "fast": (-320, -1.16)},
}
# [HVEPS] Idlin (uA/um), ordered numerically, and |Ioff| max (pA/um)
LDMOS_IDLIN = {"nfet_10v0_asym": (20.1, 33.5), "pfet_10v0_asym": (-11.3, -6.75)}
LDMOS_IOFF_MAX = 20.0

SC_DIODE = dict(w=0.62, l=20.0, m=4)
SC_AREA = SC_DIODE["w"] * SC_DIODE["l"] * SC_DIODE["m"]  # um^2
SC_SECTIONS = {"slow": "diode_ss", "typical": "diode_typical", "fast": "diode_ff"}
SC_BIAS = dict(von_uA_um2=1.0, bv_uA_um2=10.0, vleak=6.6)
SC_SWEEP = dict(start=-25.0, stop=1.0, step=0.005)
SC_VON = (0.22, 0.42)      # V, [SCEP] min, max
SC_BV_MIN = 10.0           # V, magnitude of [SCEP] min -10
SC_LEAK_MAX = 200.0        # nA/um^2
SC_TYP = dict(von=(0.32, 0.010), leak=(35.0, 0.7), bv=(17.0, 0.5))  # (target, +-)

# Report row name -> (window, why the pinned model departs from the printed
# value). The row is a known deviation only while the value is outside the
# published limits and inside the window, the observed behaviour; otherwise the
# published limits decide.
_PFET_VT = ("[HVMRG] prints |Vtlin| 0.88 V for slow and 1.16 V for fast, against its own slow / fast "
            "Idsat and the 3.3 V table's order; the model's slow corner has the larger |Vtlin| (1.163 V) "
            "and fast the smaller (0.887 V), each within 10 mV of the other column")
HV_KNOWN = {
    # the other column +-10 mV
    "pfet_10v0_asym slow Vtlin": ((-1.17, -1.15), _PFET_VT),
    "pfet_10v0_asym fast Vtlin": ((-0.89, -0.87), _PFET_VT),
    # 0: strictly the opposite order
    "pfet_10v0_asym |Vtlin| rises slow to fast": ((0, 0), _PFET_VT),
    # within half a unit of the last printed figure above the maximum
    "nfet_10v0_asym fast Idlin": ((33.5, 33.55),
                                  "the ff model gives 33.51 uA/um, 0.01 above the printed maximum "
                                  "(within the rounding of its 3 figures)"),
    "sc_diode slow Von": ((0.42, 0.425),
                          "the diode_ss model gives 0.4207 V, 0.7 mV above the printed maximum "
                          "(within the rounding of its 2 decimals)"),
    # 206 +-2 %
    "sc_diode fast I_leak": ((201.9, 210.1),
                             "the diode_ff model gives 206 nA/um^2 at 6.6 V, 3 % above the printed maximum"),
    # 16x +-1 %
    "sc_diode w/l instance: current ratio m=4 / m=1":
        ((15.84, 16.16),
         "ngspice 47 applies m twice to a level=3 diode given by w and l (16x instead of 4x); "
         "give area and pj with m instead"),
}

# ---------------------------------------------------------------------------
# BSIM4 code version of the pinned MOS cards (issue #192).
#
# Every MOS card of sm141064.spice and smbb000149.spice at the pin declares
# level = 54 and a version. ngspice picks its BSIM4 implementation from that
# field as it reads the card (ngspice 47, src/spicelib/parser/inpdomod.c:297-309:
# 4.0 .. 4.5 -> BSIM4v5, 4.6 -> BSIM4v6, 4.7 -> BSIM4v7, 4.8 or none ->
# BSIM4). `showmod` heads each card's block with the device it runs as and
# prints the version below it; the checks read both (checks.py
# model_versions). The choice is bound before any analysis runs: `altermod m1
# version=4.6` is accepted and changes nothing (Id, device and version all
# as before, 2026-12-21).
# The nfet/pfet split below is mithro/gf180-tcad@22ca66f,
# docs/limitations/engine-cross-check.md (Apache-2.0, read 2026-12-21; their
# pin is open_pdks 1689ac3f, ours gf180mcu_fd_pr b6866b82, and the version
# fields are the same in both: nfet 4.5, pfet 4.6). Xyce 7.10 has no BSIM4
# older than 4.6.1, so it runs the nfet card as 4.6.1 where ngspice runs
# 4.5; 12 of their 36 typical-corner cases fail their 0.5 % engine agreement
# (nfet_05v0 idvg_lin 0.555-0.562 %, idvg_sat 0.56-0.61 %, all six
# geometries), and forcing the nfet card to 4.6 in ngspice brings every case
# under it. Their metric is the largest |Id,ngspice - Id,Xyce| / max(|Id|)
# over the sweep's points with |Id| > 1 pA (about the gmin leakage floor).
# Their evidence row (nfet 10/0.6 um, Vds 5 V, Vbs 0, 25 C): Xyce's current
# is a nearly constant 0.59 % higher in subthreshold, a gate shift of
# -0.229 / -0.237 / -0.254 mV at 1 nA / 100 nA / 1 uA, fading to 7e-5 at
# Vgs = 5 V.
# Reproduced here with ngspice alone (checks.py bsim46_shift): the card the
# 10/0.6 um nfet_06v0 selects is copied into the run's scratch directory
# with version = 4.6 (the installed file is untouched and nothing is
# committed) and swept beside the pinned card. The pinned card gives Vg =
# 0.281972 / 0.463006 / 0.558662 V at those currents, all six digits of the
# upstream table, and the copy shifts them by -0.229 / -0.237 / -0.254 mV,
# the upstream shifts; the largest current difference is 5.87e-3 (0.587 %)
# at Vg = 0.41 V. With the one field changed the same card gives Vg =
# 0.281743 / 0.462770 / 0.558408 V, their Xyce column to all six digits. So
# the card at our pin is theirs, and ngspice's BSIM4v6 is Xyce's 4.6.1 here:
# the 0.5 % is the nfet card's 4.5 as a second engine reads it, not an error
# in either card.
MOS_LEVEL = 54.0
# family: (declared version, cards in the file, device ngspice runs it as).
# The counts are occurrences in the file, the ones NOISE_SCAN_MODELS totals:
# the 32 3.3 V bins appear in six corner libraries each, nfet_06v0.0 and .1
# once, and the single pfet_06v0.0 and nfet_06v0_nvt.0 cards in the typical
# and the statistical library.
MOS_VERSIONS = {
    "nfet_03v3":     (4.5, 96, "BSIM4v5"),
    "pfet_03v3":     (4.5, 96, "BSIM4v5"),
    "nfet_06v0":     (4.5, 2,  "BSIM4v5"),
    "nfet_06v0_nvt": (4.6, 2,  "BSIM4v6"),
    "pfet_06v0":     (4.6, 2,  "BSIM4v6"),
}
# smbb000149.spice: subcircuit -> (version, cards, implementation).
# Each 10 V asymmetric subcircuit wraps one BSIM4 card,
# <subcircuit>_core.1, shared across corners. Probe the subcircuits under
# typical at their default geometry (25/0.6 um) with zero terminal bias.
MOS_ASYM_VERSIONS = {
    "nfet_10v0_asym": (4.6, 1, "BSIM4v6"),
    "pfet_10v0_asym": (4.6, 1, "BSIM4v6"),
}
# The reproduction at upstream's evidence row: the nfet_06v0 that DEVICES
# simulates, W/L and drain bias as upstream's, gate swept 0 .. VDS at VDS,
# 25 C. Their table and the difference they quote, as the checks use them:
#   vg        Vg of the ngspice-4.5 card at 1 nA / 100 nA / 1 uA (V): the
#             pinned card is checked against it, +-0.5 mV (it prints 1 uV
#             and the 10 mV gate step reproduces it to 1 uV).
#   shift_mV  Xyce against ngspice 4.5 at the same levels (mV): what the
#             version-4.6 copy is expected to give (information).
#   id_max    their stock-card engine difference, 0.555-0.61 % over six
#             nfet_05v0 geometries (idvg_lin and idvg_sat): the window of the
#             known deviation.
#   id_on     the same at Vgs = Vds = 5 V (information).
# Derived from the card; nothing fitted.
BSIM46 = dict(w=10, l=0.6, vds=5.0, vstep=0.01)
BSIM46_FLOOR = 1e-12             # A, upstream's engine_diff floor
BSIM46_LEVELS = (1e-9, 1e-7, 1e-6)  # A, the rows of upstream's Vg table
BSIM46_UPSTREAM = dict(
    vg=(0.281972, 0.463006, 0.558662),
    vg_tol=0.5e-3,
    shift_mV=(-0.229, -0.237, -0.254),
    id_max=(0.0055, 0.0061),
    id_on=7e-5,
)
BSIM46_KNOWN_REASON = (
    "nfet_06v0 declares version 4.5, pfet_06v0 4.6: an engine with no BSIM4 before 4.6.1 "
    "(Xyce 7.10) runs the nfet at 4.6.1 and reads 0.555-0.61 % more subthreshold current "
    "(mithro/gf180-tcad@22ca66f); this is the card copied with version = 4.6, swept beside "
    "the pinned one at 10/0.6 um, Vds 5 V")

# ---------------------------------------------------------------------------
# Interconnect (pdks/gf180mcu/interconnect.csv, installed as
# <prefix>/gf180mcu/ngspice/interconnect.csv)
#
# Sources, all from google/gf180mcu-pdk at de3240d7529a6970437ac3344820aaae7839f215
# (docs published at gf180mcu-pdk.readthedocs.io); SHA-256 of each file is in
# pdks/gf180mcu/README.md:
#
# [DRM] docs/physical_verification/design_manual/tables_clear/22_Metaln_58.csv
#       (rules Mn.1 width, Mn.2a space: M1 0.23 um, M2-M5 0.28 um) and
#       23_Vian_59.csv (Vn.1 via size, Vn.2a via space: 0.26 um).
# [EPS] docs/analog/spice/elec_specs/tables_clear/: 5_General_Specification1.csv
#       (metal sheet resistance, MIN/TYP/MAX in mohm/sq), 5_General_Specification2.csv
#       (via resistance, ohm/via) and 5_General_Specification7.csv
#       (temperature coefficient in %/degC).
# [IA]  docs/analog/layout/inter_specs/tables_clear/3_General_conductor.csv
#       (conductor thickness, "for typical cap", the Raphael technology
#       parameters of the interconnect application note) and
#       5_Sheet_Rho_table.csv (the same sheet resistance, 0.090 +/- 0.014).
#
# Definitions: pitch = width + spacing (derived). Metal levels M1-M5 and
# Via1-Via5 only: MetalTop has four thickness options (6, 9, 11, 30 kA) that
# a design picks, so it is not tabulated. The metal thickness is the
# "typical cap" value of [IA], a simulation parameter rather than an EP
# specification limit; the CSV says so. Capacitance per length exists in
# [IA] only as plots (images/2_cross_section_*.png), which are not
# transcribed, so the isolated and minimum-pitch capacitance per length stay
# gaps, as does the via height. Nothing is estimated or fitted.
#
# Layer: (width, spacing) in nm, [DRM].
METALS = {"M1": (230, 230), "M2": (280, 280), "M3": (280, 280), "M4": (280, 280), "M5": (280, 280)}
THICKNESS = 550  # nm, [IA] 3_General_conductor.csv, M1-M5
RSHEET = 0.090   # ohm/sq, [EPS] 5_General_Specification1.csv typ; window below
RSHEET_WINDOW = (0.076, 0.104)  # [EPS] min, max; [IA] prints 0.090 +/- 0.014 (same)
RSHEET_TC = 0.33  # %/degC, [EPS] 5_General_Specification7.csv typ (min 0.28, max 0.38)
VIAS = {"V1": 260, "V2": 260, "V3": 260, "V4": 260, "V5": 260}  # nm, width and spacing, [DRM]
R_VIA = 4.5      # ohm per via, 0.26 x 0.26 um, [EPS] 5_General_Specification2.csv typ (max 15)
GAP_QUANTITIES = ("c_iso_per_um", "c_pitch_per_um")  # per metal
GAP_VIA_QUANTITIES = ("height",)

# Wire-ladder check (derived: it tests our include against the closed form,
# not a published number). The deck drives an ideal step through RS into a
# wire of N pi segments loaded by CL. The simulated value is the first
# moment of the step response, integral of (vin - vout) dt, and the closed
# form is the Elmore delay
#     RS (C + CL) + R (C / 2 + CL),   R = RSH L / W,   C = CPL L.
# RSH and W are the M1 sheet resistance and minimum width from the table
# (published). CPL is a TEST INPUT chosen so the wire dominates; GF180MCU
# publishes no capacitance per length as a table (a gap above).
ELMORE = dict(l="5m", cpl="0.2n", rs="1k", cl="1f", tstop="50n")
ELMORE_L, ELMORE_CPL = 5e-3, 0.2e-9
ELMORE_RS, ELMORE_CL = 1e3, 1e-15
ELMORE_LAYER = "M1"
ELMORE_SEGMENTS = (1, 4, 64)
# Tolerance: trapezoidal integral on a 2 ps step over 50 ns (about 10 time
# constants, a 5 mm wire so that it dominates the 1 ps input edge); 1e-3 leaves margin
# for a different ngspice build (measured error ~1e-5 for the ASAP7 deck).
ELMORE_TOL = 1e-3


# ---------------------------------------------------------------------------
# Mismatch (Monte Carlo) and noise. Added for issue #43.
#
# What GF publishes. [MRG] (google/gf180mcu-pdk de3240d7, docs/analog/
# model_parameters/LV/LV_9_4.rst, "9.4 Mismatch MOSFET Modeling Results")
# shows the 3.3 V NMOS/PMOS mismatch as plots of sigma(delta Vtlin) (mV) and
# sigma(delta Idsat) (%) against 1/sqrt(W*L) (images/5_Mismatch1.png): simulated
# and measured points, with a straight-line fit through each. It prints no
# coefficient. Reading the fitted line at 1/sqrt(WL) = 2.85 1/um (the right
# end of the x axis, pixel digitisation, about +-5 %):
#   3.3 V NMOS: sigma(dVtlin) 25.5 mV -> 8.9 mV um;  sigma(dIdsat) 1.65 % -> 0.58 % um
#   3.3 V PMOS: sigma(dVtlin) 23.6 mV -> 8.3 mV um;  sigma(dIdsat) 1.97 % -> 0.69 % um
# The PMOS pair were read off the same figure the same way, by a least-squares
# fit of the dashed fit-line pixels of the two right-hand panels, taken midway
# between the "Linear (Sim)" and "Linear (Mea)" lines, with each panel's frame
# mapped to data coordinates and that mapping confirmed against the panel's own
# gridlines. The confirmation matters: the PMOS Idsat panel's y axis runs to
# 2.2, not to the 2.0 of its topmost labelled gridline, and reading it as 2.0
# understates the coefficient by 10 %. Running the same fit on the two NMOS
# panels returns 8.9 mV um and 0.57 % um, reproducing the hand-read values
# above to about 2 %, which is what the +-5 % digitisation figure rests on.
# Figure SHA-256: 426e6dcc63fb7f2d063a9fb33f723f64a4d5ea51201de14416d6e664e2a4c45c
# Definitions (LV_9_4.rst section 9.4.1): Vtlin = Vg at Vds = 0.1 V and
# Id = 0.1 uA * W/L; Idsat = Id at Vg = Vd = 3.3 V, Vbulk = 0 V; with
# "positive sign for NMOS, negative for PMOS". So the pFET deck is the nFET
# deck with the gate and drain drives negated, source and bulk left at 0 V,
# and every reported quantity a magnitude. These are published (digitised),
# as the TR-1um curves are. Noise: LV_2_3.rst ("1/f Noise Measurement conditions") and
# 17_Noise.csv give only the bias conditions (nfet_03v3 10x0.28 um, Vgs 0.8,
# 1.8, 3.3 V, Vds 0.1, 1.8, 3.3 V; pfet_03v3 the same, both negated) and say
# the BSIM unified flicker model was fitted to the median of measured dies.
# No noise level, no thermal-noise figure and no Pelgrom coefficient is
# printed anywhere in docs/ (searched every .rst, .md and .csv for flicker,
# noise, pelgrom). So the noise checks of both 3.3 V devices are derived,
# and the level is a gap.
#
# Mismatch model (pinned tree gf180mcu_fd_pr b6866b82, models/ngspice/).
# design.spice line 63 sets `.param sw_stat_mismatch=0` (default: no mismatch);
# line 62-63 context: sw_stat_global (process variation) is separate and is not
# used here. `.lib typical` (sm141064.spice line 105) includes `.lib fets_mm`
# (line 134), whose X-prefix subcircuits (line 46930 ff.) wrap the BSIM4 card:
#   delvto = agauss(0,var_vth,1)*sw_stat_mismatch    (line 46943)
#   mulu0  = 1 - agauss(0,var_k,1)*sw_stat_mismatch
#   var_vth = 0.7071*par_vth*1e-6/sqrt((l-par_l)*par*(w-par_w))   (lines 46936-46941)
# (nfet_03v3, lines 46931-46944; pfet_03v3, 46945-46958; nfet_05v0,
# 46959-46972; nfet_06v0, 46973-46986; pfet_05v0, 46987-47000; pfet_06v0,
# 47001-47014). Devices: all six fets_mm subcircuits are checked here.
# nfet_05v0 and pfet_05v0 wrap the nfet_06v0 / pfet_06v0 BSIM4 models (lines
# 46971, 46999) with the same mismatch parameters as the 6 V pair, and both
# 5 V / 6 V nFETs set par_k = 0 (mobility mismatch off; Idsat spread comes
# from delvto alone). nfet_06v0_nvt has no mismatch subcircuit; resistors,
# BJTs and MIM capacitors have their own statistical hooks. An M-prefix card
# (as in example.sp) has NO mismatch. The factor 0.7071 makes par_vth the
# pair-difference coefficient: sigma(dVth of a pair) = par_vth/sqrt(leff*weff),
# sigma(Vth single) = 0.7071 x that. All six subcircuits share the same
# 0.7071 pair-difference factor, delvto/mulu0 wiring, d g s b node order and
# par=1 default, differing in par_vth, par_k, par_l, par_w and default W/L.
# Window for the "vs plotted line" checks below (checks.py gates avt_dvt_mVum
# and aidsat_pcum over runs[0], the single 10/1 um par-1 area). Two indicative
# terms, not a traced sum: the +-5 % digitisation of the hand-read fit lines
# (above; the independent least-squares refit confirms it to about 2 %), and
# the one-sigma sampling error of each gated sigma: 5.0 % for the AVT
# estimator, a sigma over 2N = 200 single devices with divisor n2-1 = 199
# (1/sqrt(2*199); checks.py's 2 * n), and 7.1 % for the AIdsat estimator, a
# sigma over the N = 100 pairs with divisor nrun-1 = 99 (1/sqrt(2*99)).
# 0.15 is a round, deliberately generous allowance covering both terms even
# taken together (their straight sum is about 12 %).
PUB_TOL = 0.15      # generous window about the digitised published lines
# Per device: bias polarity ("positive sign for NMOS, negative for PMOS",
# LV_9_4.rst 9.4.1), supply rating (3.3 V from LV_9_4.rst 9.4.1; 5 V from
# [EPS] 3_Medium_Voltage_Devices5v.csv; 6 V from [EPS]
# 2_Medium_Voltage_Devices6v.csv and LV_9_4.rst 9.4.2), the model's own
# mismatch coefficients and effective-area offsets (the derived reference),
# optional digitised published fit lines (3.3 V only; None for 5 V / 6 V),
# and the seeds of the three areas.
# Line numbers are in models/ngspice/sm141064.spice at the pin.
MISMATCH_DEVICES = {
    "nfet_03v3": dict(
        sgn=1, vdd=3.3,
        par_vth=7.148,    # mV um, par_vth 0.007148, line 46932
        par_k=0.7008,     # % um, par_k 0.007008, line 46933
        par_l=0.15,       # um, par_l 1.5e-7, line 46934
        par_w=-0.1,       # um, par_w -1e-7, line 46935
        pub_avt=8.9,      # mV um, sigma(dVtlin)*sqrt(WL), digitised
        pub_aidsat=0.58,  # % um, sigma(dIdsat)*sqrt(WL), digitised
        seeds=(11, 12, 13), off_seed=1, rep_seed=5,
    ),
    "pfet_03v3": dict(
        sgn=-1, vdd=3.3,
        par_vth=6.66,     # mV um, par_vth 0.00666, line 46946
        par_k=0.2833,     # % um, par_k 0.002833, line 46947
        par_l=0.15,       # um, par_l 1.5e-7, line 46948
        par_w=-0.1,       # um, par_w -1e-7, line 46949
        pub_avt=8.3,      # mV um, sigma(dVtlin)*sqrt(WL), digitised
        pub_aidsat=0.69,  # % um, sigma(dIdsat)*sqrt(WL), digitised
        seeds=(21, 22, 23), off_seed=2, rep_seed=6,
    ),
    "nfet_05v0": dict(
        sgn=1, vdd=5.0,   # [EPS] 3_Medium_Voltage_Devices5v.csv; min L 0.6 um, line 46959
        par_vth=11.55,    # mV um, par_vth 0.01155, line 46960
        par_k=0.0,        # % um, par_k 0.0000, line 46961 (Idsat spread from Vth mismatch alone)
        par_l=0.4,        # um, par_l 4e-7, line 46962
        par_w=-0.5,       # um, par_w -5e-7, line 46963
        pub_avt=None,
        pub_aidsat=None,
        seeds=(31, 32, 33), off_seed=3, rep_seed=7,
    ),
    "pfet_05v0": dict(
        sgn=-1, vdd=5.0,  # [EPS] 3_Medium_Voltage_Devices5v.csv; min L 0.5 um, line 46987
        par_vth=10.51,    # mV um, par_vth 0.01051, line 46988
        par_k=0.517,      # % um, par_k 0.00517, line 46989
        par_l=0.3,        # um, par_l 3e-7, line 46990
        par_w=-0.4,       # um, par_w -4e-7, line 46991
        pub_avt=None,
        pub_aidsat=None,
        seeds=(41, 42, 43), off_seed=4, rep_seed=8,
    ),
    "nfet_06v0": dict(
        sgn=1, vdd=6.0,   # [EPS] 2_Medium_Voltage_Devices6v.csv, [MRG] LV_9_4.rst 9.4.2; min L 0.7 um, line 46973
        par_vth=11.55,    # mV um, par_vth 0.01155, line 46974
        par_k=0.0,        # % um, par_k 0.0000, line 46975 (Idsat spread from Vth mismatch alone)
        par_l=0.4,        # um, par_l 4e-7, line 46976
        par_w=-0.5,       # um, par_w -5e-7, line 46977
        pub_avt=None,
        pub_aidsat=None,
        seeds=(51, 52, 53), off_seed=9, rep_seed=15,
    ),
    "pfet_06v0": dict(
        sgn=-1, vdd=6.0,  # [EPS] 2_Medium_Voltage_Devices6v.csv, [MRG] LV_9_4.rst 9.4.2; min L 0.55 um, line 47001
        par_vth=10.51,    # mV um, par_vth 0.01051, line 47002
        par_k=0.517,      # % um, par_k 0.00517, line 47003
        par_l=0.3,        # um, par_l 3e-7, line 47004
        par_w=-0.4,       # um, par_w -4e-7, line 47005
        pub_avt=None,
        pub_aidsat=None,
        seeds=(61, 62, 63), off_seed=10, rep_seed=16,
    ),
}
# Samples: N pairs per area, 2N single devices. Area is scaled with `par` at
# fixed W/L = 10/1 um (par multiplies the width in the spread only; the nominal
# device and its model bin stay the same), (W, L um, par). W/L = 10/1 um is
# legal for all six devices: the largest minimum L is 0.7 um (nfet_06v0, bin
# nfet_06v0.0 runs lmin=0.7..lmax=50 um, wmin=0.3..wmax=100 um, line 37055;
# pfet_06v0.0 runs lmin=0.5..lmax=50 um, line 38091) and l - par_l >= 0.6 um.
# The seeds are per device above, so all six devices are independent sample sets.
MISMATCH_N = 100
MISMATCH_AREAS = [(10.0, 1.0, 1), (10.0, 1.0, 4), (10.0, 1.0, 16)]
# The area-invariance checks allow 3 sampling errors of a standard deviation
# (as sanity/sky130/reference.py): common.mc_tol.

# Vertical BJTs and passives (derived from gf180mcu_fd_pr b6866b82).
# sm141064.spice, bjt_mc lines 47200-47431: one independent agauss(0,s,1)
# for each of IS and BF, as fractional single-instance standard deviations.
# At fixed forward-active |VBE|=0.70 V, |VCE|=1 V, 25 C, Ic is proportional
# to IS and beta=|Ic/Ib| approaches BF in the diffusion-current regime.
# To first order the paired sigma of ln(Ic1/Ic2) and (beta1-beta2)/mean(beta)
# is sqrt(2/par) times the corresponding coefficient. Terminal currents also
# include base recombination, series resistance and high-injection effects.
# Check each sigma within three sampling errors (mc_tol), then check halving
# directly using identical draws at par=1 and 4. Allow 2% on this ratio for
# the small nonlinear terms (the largest single-instance sigma is 1.19%).
PNP_SIGMA = {  # device: (mis_is, mis_bf), dimensionless
    "pnp_10p00x00p42": (0.00150, 0.01088),
    "pnp_05p00x00p42": (0.00170, 0.01190),
    "pnp_10p00x10p00": (0.00077, 0.00130),
    "pnp_05p00x05p00": (0.00052, 0.00310),
}
PNP_PAIRS = 200
PNP_SEED = 101
PNP_SCALING_TOL = 0.02
NPN_DEVICES = ("npn_10p00x10p00", "npn_05p00x05p00", "npn_00p54x16p00",
               "npn_00p54x08p00", "npn_00p54x04p00", "npn_00p54x02p00")
UNSALICIDED = ("nplus_u", "pplus_u", "npolyf_u", "ppolyf_u")
HIGH_SHEET = ("ppolyf_u_1k", "ppolyf_u_2k", "ppolyf_u_1k_6p0", "ppolyf_u_2k_6p0", "ppolyf_u_3k")
MIM_DEVICES = ["cap_mim_" + density + suffix for density in ("1f0", "1f5", "2f0")
               for suffix in ("ff", "_m2m3_noshield", "_m3m4_noshield", "_m4m5_noshield", "_m5m6_noshield")]

# Derived audit of both sm141064*.spice files: (sw_stat_mismatch references,
# random functions, caller's mis_r default on rb). All other non-FET
# subcircuits and all library-level parameters have zero mismatch hooks.
# Global process draws in *_statistical are separate from per-instance draws.
MISMATCH_HOOKS = {
    **dict.fromkeys(UNSALICIDED, (1, (), "0")),          # res, lines 38572-38742
    **dict.fromkeys(PNP_SIGMA, (2, ("agauss", "agauss"), None)),
    **dict.fromkeys(NPN_DEVICES, (0, (), None)),         # bjt_mc, lines 47432-47728
}

# Derived zero-spread controls: two physical instances at each seed, global
# variation disabled. Compare the sample SD of ln(X) across all six values,
# so a shared shift across seeds is also visible. X is |Ic| or beta for BJTs,
# R=0.1 V/I for 10 x 2 um resistors (length x width), C=-Im(I)/(2*pi*f)
# at 0 V DC, 1 V AC, 100 kHz for 350 x 50 um MIMs. The 1e-9 relative floor
# allows numerical roundoff and is over five orders below the smallest draw.
GAP_SEEDS = (101, 202, 303)
ZERO_SPREAD = 1e-9

# Thermal and flicker noise, both 3.3 V devices at the nFET's bias: 10/5 um
# (long channel), Vg 1.8 V, Vd 1.65 V, saturation (ngspice .noise, 27 C).
# BSIM4 fnoimod=1 (flicker from noia, noib, noic, em, ef; noia = 3.2e41,
# noib = 1.2e20, noic = 6.0e8 at fnoicor = 0; lines 763-839 and 675-678 of
# sm141064.spice) and tnoimod=0 (thermal from ntnoi = 1) in the nfet_03v3
# cards. The pfet_03v3 cards set the same switches with ef = 1.12 and their
# own noia = 3.2e41, noib = 1.8e20, noic = 3.0e9 (pfet_03v3_noia/noib/noic,
# lines 679-681); em = 4.1e7 and ntnoi = 1 as the nFET. Identical in all 16
# bins of each of the five corner libraries (typical: pfet_03v3.0, lines
# 18803-18932; the two bins checked, 10/0.28 um -> pfet_03v3.12, lines
# 21608-21717, and 10/5 um -> pfet_03v3.14, lines 22025-22136).
EF = 0.95       # nfet_03v3
EF_P = 1.12     # pfet_03v3
FLICKER_SLOPE_TOL = 0.01      # the term is exactly f^-ef; allowance is numerical
# Long-channel theory (van der Ziel; Tsividis): gamma = 2/3 in strong inversion
# saturation, rising to 1 as Vds -> 0; a 5 um channel is expected inside that range.
GAMMA_LONG = (2.0 / 3.0, 1.0)
# Nyquist: a conductor in equilibrium has channel noise current 4kT*gds; with
# the drain at 0 V the ratio is exactly 1. The 2 % window covers what the
# model's tnoimod=0 conductance (ueff*|qinv| over leff^2 plus the rdsw term,
# ngspice b4noi.c) leaves against the card's own gds: 1.006 (nFET) and 1.015
# (pFET) at |Vg| = 1.8 V, growing toward threshold (pFET 1.056 at |Vg| =
# 1.0 V), so it holds at this bias and not any other. The 1 mV gds step is
# not the cause: the I-V is odd in Vds about 0, so the symmetric step cancels.
NYQUIST = (0.98, 1.02)
# Bias magnitudes; the deck takes gate and drain multiplied by the polarity.
NOISE_BIAS = dict(W=10, L=5, VG=1.8, VD=1.65)
NOISE_BIAS_SHORT = dict(W=10, L=0.28, VG=1.8, VD=1.65)   # [MRG] noise-device geometry; information only
# The checked devices: polarity ("positive sign for NMOS, negative for PMOS",
# LV_9_4.rst 9.4.1, as MISMATCH_DEVICES), the flicker exponent of the card,
# the header's device name, the tag of the report rows and the suffix of the
# `noise long` / `noise short` result keys. The nFET's tag and suffix are
# empty: its rows are issue #43's. The pFET takes the nFET's biases ([MRG]
# lists |Vgs| 1.8 V among its pfet_03v3 conditions, not |Vds| 1.65 V).
NOISE_DEVICES = {
    "nfet_03v3": dict(sgn=1, ef=EF, name="nFET", tag="", suffix=""),
    "pfet_03v3": dict(sgn=-1, ef=EF_P, name="pFET", tag="pFET ", suffix=" pfet_03v3"),
}

# Noise-parameter scan of every MOS .model in sm141064.spice: 198 models
# (nfet_03v3 96, pfet_03v3 96, nfet_06v0 2, nfet_06v0_nvt 2, pfet_06v0 2).
# Every one sets noia (a parameter from `.lib noise_corner`, nonzero),
# fnoimod = 1 and tnoimod = 0, so tnoia, tnoib, rnoia, rnoib (tnoimod = 1 only)
# and kf, af are absent everywhere and unused. Absent where the nFETs carry it:
# ntnoi and em in the 2 pfet_06v0 models (BSIM4 defaults ntnoi = 1, em = 4.1e7
# equal the values the other models set).
NOISE_SCAN_MODELS = 198
NOISE_ABSENT_MODELS = 2

GAPS = [
    "ppolyf_u_3k TCR1 and VCR1: [EPS] 6_Passive_Elements3.csv prints '--'; neither is checked",
    "noise level (flicker and thermal): GF publishes only the measurement conditions, no numbers; the model's level is printed as information only",
    "published Pelgrom coefficients exist only as plotted fit lines (digitised above for 3.3 V nfet_03v3 and pfet_03v3); 5 V and 6 V have no published/digitised line (derived checks only)",
    "four unsalicided resistors expose caller-supplied mis_r=0 without a random draw (default zero spread checked)",
    "other resistor, MIM, MOS capacitor and diode models have no per-instance mismatch hook (zero spread checked for high-sheet poly and MIMs)",
    "all six vertical NPNs have only global process variation (zero Ic and beta spread checked)",
    "nfet_06v0_nvt has no mismatch model. MOS noise coverage is limited to nfet_03v3 and pfet_03v3",
]
# Of the two devices' `AVT vs plotted line` comparisons only the nFET's is a
# recorded deviation below, but that asymmetry is a statement about the two
# Vtlin extractions, not about model-versus-plot agreement. The model's
# par_vth sits about 20 % below GF's own plotted fit line for BOTH devices,
# by the same factor to within 0.1 %: 7.148/8.9 = 0.803 (nFET) and
# 6.66/8.3 = 0.802 (pFET). The drawn-W*L geometry factor sqrt(W*L/Aeff) = 1.079
# at 10/1 um is identical for the two as well (same par_l, par_w, above).
# What separates the verdicts is the constant-current Vtlin extraction. The
# pooled deck avt_model_mVum runs about 1 % below par_vth for the nFET
# (7.054/7.148) and about 6 % above it for the pFET (7.037/6.66): pooled over
# the three areas (3 x 2N = 600 devices), that ~7 % swing (0.0698) is the
# pooled estimate of the systematic offset, with a one-sigma sampling error of
# 2.9 % of a sigma (1/sqrt(2*599)); the "AVT vs model par_vth" check allows 3
# of them (mc_tol(600) = 0.0867). The pooled mean is not what the two
# `vs plotted line` rows test: checks.py takes runs[0], the single 10/1 um
# par-1 area, 2N = 200 devices, whose own swing is ~11.5 % (0.1146: 6.786/7.148
# and 7.086/6.66, the runs[0] avt_dvt values 7.324 and 7.648 divided by the
# 1.079 geometry factor), with a one-sigma sampling error of 5.0 %
# (1/sqrt(2*199); the area-scaling checks allow 3 of them, mc_tol(200) =
# 0.1504). It is that single-area sample's swing, not the pooled ~7 %, that
# carries the pFET's measured 7.648 mV um inside the +-PUB_TOL window centred
# on 8.3 while the nFET's 7.324 stays outside the window centred on 8.9.
# Fractions of the measured value, one denominator for both devices: the nFET
# misses its window floor (8.9*0.85 = 7.565) by 0.241 = 3.3 %, the pFET clears
# its floor (8.3*0.85 = 7.055) by 0.593 = 7.8 %, so the nFET's shortfall is
# less than one sigma of its own single-area sample. The runs are seeded
# (per-area seeds above, setseed in mismatch.sp.in) and the checks verify
# same-seed same-output, so that swing is this sample's fixed, reproducible
# value, not run-to-run wobble. The swing itself is
# not traced. (#85)
# (device, deck result key) -> why the measured value misses the digitised
# line. An entry here makes the comparison a recorded known deviation; a
# device/quantity absent from it is checked against the line directly.
MISMATCH_KNOWN = {
    ("nfet_03v3", "avt_dvt_mVum"): "the model's coefficient (par_vth 7.148 mV um, effective area (l-0.15)(w+0.1)) is about 20 % below the plotted nFET fit (8.9 mV um at drawn W*L); the plot's simulated points scatter about its line",
    ("nfet_03v3", "aidsat_pcum"): "the model gives about 0.8 %um (Vth mismatch plus par_k mobility mismatch) against the plotted 0.58 %um; not traced",
}
