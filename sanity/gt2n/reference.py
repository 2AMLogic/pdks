"""Reference for the GT2N sanity checks.

GT2N is Georgia Tech's open-source 2 nm nanosheet PDK. Its README asks users
to cite D. Jang, P. Kumar, M. N. H. Shazon, S. J. Ram, A. Svizhenko, V. Moroz,
A. Ceyhan, N. A. Radhakrishn and A. Naeemi, "GT2N: An Open-Source 2nm
Nanosheet PDK Enabling Multi-Width/VT Benchmarking", IEEE ISCAS 2026. No
number of that paper is transcribed: the pinned repository links it to IEEE
Xplore only (document 11562058), which returned an empty page (HTTP 202) to
the two fetches made while writing these checks, and it links no open copy.
That is a gap, listed at the end.

What the pinned cards say (azadnaeemi/GT2N at fe179cb, device/tt, checked
against pdks/gt2n/models.sha256). Ten files gt2_w{13,31}_{elvt,ulvt,lvt,
svt,hvt}_tt.sp, each one n-FET and one p-FET card: 20 models.

  - At fixed polarity and flavour, only hfin changes between w13 and w31.
    It gives the sheet width (13 nm or 31 nm) in BSIM-CMG's quadruple-gate
    geometry (geomod = 2). Every card sets tfin = 5 nm, nfin = 3 sheets,
    fpitch = 30 nm and l = 14 nm.
  - At fixed polarity and width, the five threshold flavours differ in
    delvtrand only. BSIM-CMG 111 has
    VTH = VFB + devsign * (... - DELVTRAND) (bsimcmg_body.include of the
    pinned 111.2.1 release), so the larger delvtrand, the lower |Vth|:

        n-FET   elvt 0.143621  ulvt 0.113286  lvt 0.0941939
                svt 0.024179   hvt -0.0589324
        p-FET   elvt 0.0254994 ulvt 0.00465784 lvt -0.0162038
                svt -0.0926354 hvt -0.176426

    in volts. It is the order the upstream README gives, "HVT > SVT > LVT >
    ULVT > ELVT".
  - Only the p-FET card sets chargewf = 0, the model's default. The other
    parameter names appear in both cards. Their values can differ by
    polarity. In w31 LVT, for example, vsat is 278640 for the n-FET and
    62793.4 for the p-FET.
  - No card sets a series resistance (rdsw = rdswmin = 0), a gate current
    (igcmod = igbmod = 0), a GIDL current (gidlmod = 0) or a bulk junction
    (bulkmod = 0). The two polarities differ in more than hfin: the n-FET
    cards have dlc = -7.20077 nm and qmtcencv = 1.54323, the p-FET cards
    dlc = -3.96294 nm and qmtcencv = 1.2799.
  - The ten pinned files contain 0 statistical constructs. Of their 20 models,
    0 set a noise parameter. with_noise_params counts models setting any
    noise parameter. with_noise_params_111 counts the subset setting at least
    one of the additional names in NOISE_PARAMS_111. delvtrand is a fixed
    threshold shift, the knob the five flavours are made with, not a random draw.

Bias. VDD = 0.7 V and T = 25 C are the nominal conditions of the Liberty
libraries at the pin (lib/tt/*_0p7v25c.lib: nom_voltage 0.7,
nom_temperature 25), and tnom = 25 in every card. Only the TT corner is
published upstream.

The inverter. Every device in the upstream CDLs is one of the card's own (all
4680 device lines of the ten files cdl/gt2_6t_<W>_<VT>.cdl are an nmos_<VT>
or a pmos_<VT> at W = the sheet width, L = 0.014u and an integer M).
gt2_6t_inv_x1 is

    MM0 Y A vdd pmos_<VT> W=0.013u|0.031u L=0.014u M=1
    MM1 Y A vss nmos_<VT> W=0.013u|0.031u L=0.014u M=1

with W the card's sheet width, so in ngspice it is one gt2_<W>_<VT>_pmos and
one gt2_<W>_<VT>_nmos with no geometry parameters. The circuit checks use
that cell at VDD, 25 C, with no wire and nothing but what the deck says on
the output.

Extraction definitions (all derived):

  on:   |Vgs| = |Vds| = VDD, source and substrate at 0 V, the card's own
         l = 14 nm and nfin = 3. ids is the drain current: positive into the
         drain of an n-FET, negative out of the drain of a p-FET whose gate
         and drain are at -VDD.
  off:  the same bias with the gate at 0 V.
  instance geometry: compare two copies of the w13 ELVT n-FET to its default
         instance at the on bias. Read back the single override on each copy.
         With nfin=6, the on-current doubles (relative tolerance 1e-5 for
         ngspice's six printed digits). With l=28n, it falls. In the pinned
         BSIM-CMG 111.2.1 bsimcmg_body.include, drive scales with NFINtotal
         (line 2285) and beta is inversely proportional to Leff (line 2097).
  vth:  the model's own threshold at the on bias (the vth operating point of
         the BSIM-CMG 111 OSDI model, ngspice's @dev[vth]), read as a
         magnitude, pol * vth with pol = +1 for an n-FET and -1 for a p-FET.
  flavour order: |on| and |off| over the five flavours of one width and
         polarity, taken from the signed currents as magnitudes. Both must
         fall strictly from elvt to hvt, each flavour below the one before.
  transfer curve: a DC sweep of the inverter's input from 0 to VDD in 1 mV
         steps. voh = v(out) at vin = 0, vol = v(out) at vin = VDD; vm = the
         first vin at which v(out) <= vin; gain = the largest |dv(out)/dvin|
         between neighbouring points.
  leakage: the inverter's supply current i(vdd) with the input at a rail.
         At vin = 0 it is the n-FET's off-current, at vin = VDD the p-FET's:
         the other device is on without a drain-source voltage, and no gate
         current flows.
  ring: eleven of these inverters in a loop, v(n1) = 0 and v(n2) = VDD at
         t = 0 (uic), a transient over 0 to RING["tstop"] with steps of at
         most RING["tstep"]; v(n1) is written out and read in Python. Rising
         crossings of VDD/2 at n1 are counted from t = 0, each linearly
         between its two samples.
         The window is crossings 5 to 10, five periods after the start-up:
         period is the mean of the five, which must agree within 1 %; the
         stage delay is period / (2 * 11). vhigh and vlow are the largest and
         the smallest v(n1) from RING["tstart"] on; vhigh must reach VDD and
         vlow must reach 0 to within RO_RAIL_TOL. The nodes go past the rails
         by some 40 mV through gate-drain coupling, which is reported, not
         limited.
  noise: the n-FET of the w31 LVT card (the upstream README's own example
         card), 25 C, Vg = VDD.
    gm:      from a +-2 mV gate step at Vd = VDD.
    flicker: at Vd = VDD, S = inoise_spectrum^2 is the input-referred gate
             voltage noise PSD in V^2/Hz. The sweep takes ten points per
             decade from 1 Hz to 1 MHz. Subtract S(1 MHz) from S at 1 and
             100 Hz, then take the slope between those two differences in
             log power versus log frequency. S(1 MHz) still includes flicker
             noise. The reported dimensionless total at 1 MHz is
             S(1 MHz) * gm / (4kT).
    Nyquist: with the drain at 0 V, the drain current noise PSD at 1 kHz
             (onoise_spectrum^2 * gds^2) over 4kT * gds. The sweep starts at
             1 Hz with one point per decade, gds comes from a +-1 mV drain
             step, T = 298.15 K and k = 1.380649e-23 J/K.

What the pinned model says about noise (BSIM-CMG 111.2.1, the eight files
under tools/bsimcmg111.sha256; line numbers are theirs):

  - flicker: I(di, si) <+ flicker_noise(sigvds * FNPowerAt1Hz, EF, "1overf")
    (bsimcmg_body.include:2941), so S falls as f**-EF. The cards set neither
    ef nor fnmod; the defaults are ef = 1.0 (bsimcmg_parameters.include:1896)
    and fnmod = 0 (:104), with noia 6.25e39, noib 3.125e24, noic 8.75e7 and
    em 4.1e7 (:1897-1900). The slope must be -1.
  - thermal, tnoimod = 0 (the default, :97): sid = 4 kT * Gtnoi with
    Gtnoi = ueff * qinv / (ueff * qinv * Rdsi + Leff**2) * NTNOI
    (bsimcmg_noise.include:71-78), NTNOI = 1.0 by default (:1926).
  - The charge qinv is the one of the C-V model: qinv = qg, and
    qg = NFINtotal * WeffCV0 * LeffCV * coxeff * <normalised qg>
    (bsimcmg_body.include:2311-2315). The drain current's conductance comes
    from the I-V model instead, beta = u0 * cox * Weff0 / Leff (:2097), and
    coxeff < cox once qmtcencv is set (:2081-2088). The two charges are the
    same only if LeffCV / Leff and coxeff / cox are 1, and the Nyquist ratio
    is, at Vds = 0, NTNOI * (LeffCV / Leff) * (coxeff / cox), up to the 1.5 %
    left by the model's own terms. For the w31 LVT n-FET LeffCV / Leff is
    28.4 / 14 = 2.029 (the card's dlc = -7.2 nm) and coxeff / cox is 0.255
    (qmtcencv = 1.54, eot = 0.7 nm, the default toxp = 1.2 nm), so 0.526 is
    expected and 0.526 is simulated. Measured on a scratch copy of that card:
    0.259 with dlc = 0, 2.06 with qmtcencv = 0 and 1.015 with both. The
    drain noise at equilibrium is therefore about half of 4kT * gds for this
    card: a known deviation of the model's formulation, not of the install.

The Liberty libraries [LIB] (azadnaeemi/GT2N at fe179cb,
lib/tt/gt2_6t_<W>_<VT>_tt_0p7v25c.lib, ten files of about 1.1 MB; not
installed, the values below were copied from the pinned files, whose
SHA-256 is recorded with them). Their header gives the conditions: time_unit
1ps, capacitive_load_unit 1 pF, leakage_power_unit 1 uW, delay and slew
thresholds 50 % and 30-70 %, slew_derate_from_library 1, nom_voltage 0.7,
nom_temperature 25.

Each gt2_6t_inv_x1 cell gives a scalar cell_leakage_power. The cell has no
state-dependent leakage_power group or when condition establishing its input
state. The report lists the published scalar and the simulated supply power
at A = 0 and A = VDD for each card as informational measurements.

Gaps: not checked, and not estimated (GAPS below repeats them).

  - Every device and benchmark number of the ISCAS paper: inaccessible.
  - The input condition for the published Liberty leakage scalar is unknown.
  - The Liberty delay, slew and pin-capacitance tables. The schematic cell
    does not reproduce them, so the characterized netlist carries more than
    the cards: the printed input capacitance of gt2_6t_inv_x1_w31_lvt is
    0.0004694 pF, where the two gates' own charge over the transfer curve is
    0.228 fF per VDD; at input_net_transition 2 ps and
    total_output_net_capacitance 0.001 pF its cell_fall and cell_rise are
    4.621 and 4.915 ps, where ngspice reads 3.00 and 3.20 ps with the linear
    ramp the library's own driver waveform describes (5 ps for 0 to VDD);
    at 0.3916 pF they are 1029 and 1105 ps against 702 and 753. The
    characterized netlist, its parasitics and the characterization simulator
    are not published, so none of it is a comparison.
  - GT2N publishes neither a flicker-noise level nor a thermal-noise
    coefficient. The finite-bias sweep measures their combined noise.
  - Mismatch: no statistical parameter, so nothing to sweep.
  - Interconnect capacitance per length and the sheet-resistance temperature
    coefficient: not published as a table (the QRC techfile and the nxtgrd
    file are extractor inputs). The geometry, sheet resistance and via
    values that the ICT, the ITF and the tech LEF do publish are
    transcribed and checked.
  - The unit of the ICT resistivity field, and which of the ICT and the ITF
    is right about the resistance of V4, V12 and V13: both are transcribed
    as printed and neither is preferred.

The interconnect sources [ICT], [ITF] and [LEF] (azadnaeemi/GT2N at
fe179cb). The three files are not installed: their numbers were transcribed
by script into pdks/gt2n/interconnect.csv and are repeated below, and each
file's SHA-256 at the pin is recorded with its constants.

  [ICT] qrc/GT2.ict, the QRC techfile. A block per conductor (GATE, M0-M13,
        RDL) with min_width, min_spacing, height, thickness and
        resistivity; a block per via (V0-V13) with min_width, min_spacing
        and the two numbers of area_resistance.
  [ITF] nxtgrd/GT2.itf, the text ITF. A CONDUCTOR line per conductor with
        THICKNESS, WMIN, SMIN and RPSQ; a VIA line per via with AREA and
        RPV.
  [LEF] techlib/gt2_tech.lef. WIDTH, SPACING and PITCH per routing layer
        (M0-M13, RDL) and WIDTH and SPACING per cut layer (V0-V13). GATE is
        a masterslice and has none.

Lengths are printed in um in all three files and are transcribed in nm
(0.012 um is 12 nm; RDL's 1.6 um is 1600 nm). The ICT height is a place in
the stack rather than a size: it is the level of the conductor's bottom,
each conductor's being the one below's plus the thickness of the dielectric
between them (M1's 0.146 is M0's 0.098 plus M0_diel's 0.048, up to RDL's
1.978). It is transcribed as the ICT prints it and used for nothing.

How the three agree, and where they do not:

  - Geometry. The ITF WMIN, SMIN and THICKNESS equal the ICT min_width,
    min_spacing and thickness for all 16 conductors. The LEF WIDTH and
    SPACING equal the ICT's for the 15 routing layers and the 14 cut
    layers, and the LEF PITCH is their sum. GATE has no LEF geometry.
  - Sheet resistance. The ITF prints RPSQ for all 16 conductors, and every
    one equals the ICT's resistivity number (M0: 7.461 at ICT line 67 and
    ITF line 79; M12 and M13: 0.230 and 0.23). The ICT states no unit for
    its field. rsheet is the ITF's RPSQ taken at its name, resistance per
    square in ohm/sq, and the ICT number is kept beside it as printed:
    nothing is divided by a thickness.
  - Vias. The ICT pair is in the ITF's order, (RPV, AREA), and equals it
    for 11 of the 14 vias. They differ on three:

        via    ICT area_resistance     ITF RPV and AREA
        V4     40.52   0.000441        27.8    0.000441
        V12    6.08    0.003136        0.95    0.02016
        V13    6.08    0.003136        0.15    0.1296

    r_via is the ITF's RPV in ohm at its AREA in um2, and both ICT numbers
    are kept in rows of their own. Nothing in the pinned tree says which
    file is right, and no via area is inferred from a minimum width.

No capacitance per length is published as a table: the QRC techfile and the
nxtgrd file are extractor inputs. Neither the ICT nor the ITF gives a
temperature coefficient. Those are gaps. The wire ladder check takes the M1
sheet resistance and width from the table; its capacitance per length and
its load are test inputs (ELMORE below).
"""

TEMP = 25
VDD = 0.7

WIDTHS = ("w13", "w31")
# Rising |Vth|, the order of the delvtrand values above.
FLAVOURS = ("elvt", "ulvt", "lvt", "svt", "hvt")
POLARITY = {"nmos": 1, "pmos": -1}
DEVICES = tuple("gt2_%s_%s_%s" % (w, vt, p) for w in WIDTHS for vt in FLAVOURS for p in POLARITY)
# The card of the circuit and noise checks: (width, flavour).
CELL = ("w31", "lvt")

# Every card: l = 1.4e-08 on the .MODEL line, +NFIN=3. An instance with no
# geometry parameters is this device.
CARD_L = 14e-9
CARD_NFIN = 3

# The quoted expressions every card carries, verbatim, per polarity: HSPICE
# evaluates them, ngspice 47 would read only the leading number, so
# adapt-models.sh writes their values into the installed cards (G5 in
# ngspice/ADAPTATIONS.md). The checks read them back from the simulator and
# compare with an evaluation of the expression in ordinary double arithmetic.
QUOTED = {
    "nmos": {"vsat1": "10**4.41992", "pdibl2": "10**-10.3218",
             "mexp": "2+10**-0.24068", "ptwg": "10**0.304056"},
    "pmos": {"vsat1": "10**4.2653", "pdibl2": "10**-1.72726",
             "mexp": "2+10**0.0678074", "ptwg": "10**-4.9995"},
}

# The installed example deck (ngspice/gt2n/example.sp.in): an inverter, then
# one n-FET and one p-FET of this card at the bias above.
EXAMPLE_CARD = "gt2_w31_lvt"

# ---- Inverter transfer curve (derived; the windows are ASAP7's, the same
# conventions in sanity/asap7/reference.py: no published transfer curve
# exists for GT2N either).
VTC_RAIL_TOL = 0.010        # maximum absolute distance from each DC rail, V
VTC_MIN_GAIN = 5.0
# Only the example card's switching point is windowed: the other flavours
# move it by design, and it is reported for them.
VTC_VM_TOL = 0.050          # V around VDD / 2

# ---- Ring oscillator (derived)
RO_STAGES = 11
# Times in seconds: the largest internal step (and output interval), the end
# of the transient, and where the amplitude is read from.
RING = dict(tstep=0.05e-12, tstop=500e-12, tstart=40e-12)
RING_CROSSINGS = range(5, 11)
RO_PERIOD_TOL = 0.01        # the five periods against their mean
RO_RAIL_TOL = 0.010         # V: vhigh reaches VDD - tol and vlow stays under tol

# ---- Noise (derived from the pinned model; nothing published)
NOISE_BIAS = dict(vg=VDD, vd=VDD)
EF = 1.0                    # BSIM-CMG 111 default (the cards set none)
FLICKER_SLOPE_TOL = 0.01    # the model term is exactly f**-ef; allowance is numerical
# Nyquist: a conductor in equilibrium has drain current noise 4kT*gds. With
# the model's charges as they are (the module docstring) 0.98 to 1.02 cannot
# be met by this card, so the comparison is reported as a known deviation
# against that window.
NYQUIST = (0.98, 1.02)
# For the documented deviation, apply the same relative window to the
# pinned card's equilibrium prediction, (LeffCV / Leff) * (coxeff / cox).
NYQUIST_MODEL_RATIO = (28.4 / 14) * 0.255
NYQUIST_KNOWN = ("BSIM-CMG 111.2.1 takes the thermal-noise charge from the C-V model "
                 "(LeffCV, coxeff) and the conductance from the I-V model (Leff, cox). "
                 "For this n-FET card the model predicts about 0.52 of 4kT*gds (reference.py)")
CARD_MODELS = 20
# Additional names in BSIM-CMG 111.2.1, bsimcmg_parameters.include:104
# (flicker selector) and :1895-1937 (flicker and thermal noise parameters).
# NOIA2, MPOWER and QSREF each have five geometry-dependent coefficients.
NOISE_PARAMS_111 = (
    "fnmod", "smooth",
    "noia2", "lnoia2", "nnoia2", "pnoia2", "wnoia2", "p2noia2",
    "mpower", "lmpower", "nmpower", "pmpower", "wmpower", "p2mpower",
    "qsref", "lqsref", "nqsref", "pqsref", "wqsref", "p2qsref",
    "rnoia", "rnoib", "rnoic", "rnoik", "tnoia", "tnoib", "tnoic", "tnoik", "tnoik2",
)

# ---- Liberty [LIB]: cell_leakage_power of gt2_6t_inv_x1_<W>_<VT>, in uW as
# printed in the pinned library lib/tt/gt2_6t_<W>_<VT>_tt_0p7v25c.lib, with
# that file's SHA-256. Copied by script from the pinned files and checked
# against them.
LIBERTY_LEAKAGE = {
    "w13_elvt": ("6a2e12802bd451d4fb3f1a793bd92bb2fdb1ee34158736ded676cf71a5c997e4", 0.009047),
    "w13_ulvt": ("f9d07108abc1356151de1c484ca805a82a2795318d3fdf8fd32869bdf562c438", 0.002974),
    "w13_lvt":  ("2de815a2020703916bd02bc4bdbbaf271705c0ef49ca94dcf8b39c5e2e0d786a", 0.001475),
    "w13_svt":  ("b084f9bde3d3ea4535a2e2aa3130a1558f000af27b5a0841b4da459952a06d79", 0.000112),
    "w13_hvt":  ("6573c173bfd9b982100cb16abcbbbb86aa0684d5f8aab05077171e1ba5ac6327", 5.243e-06),
    "w31_elvt": ("9bdc0e5a3944fc1b2217d5f6426db3cf20b65bb6401b0ab063917d418505c473", 0.03768),
    "w31_ulvt": ("691a61e6735afa28e14b26e2df9985c4472ce59ae41bb828da5ed0b1f16e21e5", 0.01294),
    "w31_lvt":  ("64301c8a4845e9fc4c6f128901db48ff3ca39437e7242ae660a2ebf69efe0bbc", 0.006581),
    "w31_svt":  ("bd33106a96262ef134830a3441f417e1c64bc97b0126db33ec89160294cf5df6", 0.0005475),
    "w31_hvt":  ("a48d5c16641aac4a09403a0caca8227c47ace8596add11f7520a8e22a8e2616f", 2.852e-05),
}

# ---------------------------------------------------------------------------
# Interconnect (pdks/gt2n/interconnect.csv, installed as
# <prefix>/gt2n/ngspice/interconnect.csv with wire.inc and interconnect.inc).
# Transcribed by script from three files of azadnaeemi/GT2N at fe179cb that
# are not installed (the module docstring says what each publishes and how
# they agree); their SHA-256 at the pin:
ICT_SHA256 = "4f0204ef2c298230f65e0c5c2d02ae730f28a872d5eb57a387ac94d9f8732bf6"  # qrc/GT2.ict
ITF_SHA256 = "df6115e5f9d8de171d00a48f98c0c7dbe1d9ab7411e97b6637e6f9351120e69b"  # nxtgrd/GT2.itf
LEF_SHA256 = "b92496071aa09cd07c5ae9a0b7e126202700fe6a50e1ec6096c578107ec4b0ea"  # techlib/gt2_tech.lef

# [ICT] conductors in file order: (min_width, min_spacing, height,
# thickness) in nm, and resistivity as the file prints it (no unit stated).
ICT = {
    "GATE": ((15, 27, 10, 65), 6.9565),
    "M0": ((12, 12, 98, 24), 7.461),
    "M1": ((14, 14, 146, 28), 6.125),
    "M2": ((12, 12, 202, 24), 7.461),
    "M3": ((14, 14, 250, 28), 6.125),
    "M4": ((21, 21, 306, 42), 3.506),
    "M5": ((21, 21, 390, 42), 3.506),
    "M6": ((38, 38, 474, 76), 1.009),
    "M7": ((38, 38, 626, 76), 1.009),
    "M8": ((38, 38, 778, 76), 1.009),
    "M9": ((38, 38, 930, 76), 1.009),
    "M10": ((56, 56, 1082, 112), 0.419),
    "M11": ((56, 56, 1306, 112), 0.419),
    "M12": ((360, 360, 1530, 112), 0.230),
    "M13": ((360, 360, 1754, 112), 0.230),
    "RDL": ((1600, 1600, 1978, 500), 0.01),
}
# [ITF] conductors: (WMIN, SMIN, THICKNESS) in nm, and RPSQ.
ITF = {
    "GATE": ((15, 27, 65), 6.9565),
    "M0": ((12, 12, 24), 7.461),
    "M1": ((14, 14, 28), 6.125),
    "M2": ((12, 12, 24), 7.461),
    "M3": ((14, 14, 28), 6.125),
    "M4": ((21, 21, 42), 3.506),
    "M5": ((21, 21, 42), 3.506),
    "M6": ((38, 38, 76), 1.009),
    "M7": ((38, 38, 76), 1.009),
    "M8": ((38, 38, 76), 1.009),
    "M9": ((38, 38, 76), 1.009),
    "M10": ((56, 56, 112), 0.419),
    "M11": ((56, 56, 112), 0.419),
    "M12": ((360, 360, 112), 0.23),
    "M13": ((360, 360, 112), 0.23),
    "RDL": ((1600, 1600, 500), 0.01),
}
# [LEF] routing layers: (WIDTH, SPACING, PITCH) in nm; GATE is a masterslice.
LEF = {
    "GATE": None,
    "M0": (12, 12, 24),
    "M1": (14, 14, 28),
    "M2": (12, 12, 24),
    "M3": (14, 14, 28),
    "M4": (21, 21, 42),
    "M5": (21, 21, 42),
    "M6": (38, 38, 76),
    "M7": (38, 38, 76),
    "M8": (38, 38, 76),
    "M9": (38, 38, 76),
    "M10": (56, 56, 112),
    "M11": (56, 56, 112),
    "M12": (360, 360, 720),
    "M13": (360, 360, 720),
    "RDL": (1600, 1600, 3200),
}
# [ICT] vias, bottom up: (min_width, min_spacing) in nm, and the two numbers
# of area_resistance: the first in the position the ITF names RPV, the
# second in the position it names AREA.
ICT_VIAS = {
    "V0": ((12, 12), (54.99, 0.000168)),
    "V1": ((12, 12), (54.99, 0.000168)),
    "V2": ((12, 12), (54.99, 0.000168)),
    "V3": ((14, 14), (45.78, 0.000294)),
    "V4": ((21, 21), (40.52, 0.000441)),
    "V5": ((21, 21), (14.89, 0.000798)),
    "V6": ((38, 38), (13.26, 0.001444)),
    "V7": ((38, 38), (13.26, 0.001444)),
    "V8": ((38, 38), (13.26, 0.001444)),
    "V9": ((38, 38), (7.65, 0.002128)),
    "V10": ((56, 56), (6.08, 0.003136)),
    "V11": ((56, 56), (6.08, 0.003136)),
    "V12": ((56, 56), (6.08, 0.003136)),
    "V13": ((56, 56), (6.08, 0.003136)),
}
# [ITF] vias: (RPV in ohm, AREA in um2).
ITF_VIAS = {
    "V0": (54.99, 0.000168),
    "V1": (54.99, 0.000168),
    "V2": (54.99, 0.000168),
    "V3": (45.78, 0.000294),
    "V4": (27.8, 0.000441),
    "V5": (14.89, 0.000798),
    "V6": (13.26, 0.001444),
    "V7": (13.26, 0.001444),
    "V8": (13.26, 0.001444),
    "V9": (7.65, 0.002128),
    "V10": (6.08, 0.003136),
    "V11": (6.08, 0.003136),
    "V12": (0.95, 0.02016),
    "V13": (0.15, 0.1296),
}
# [LEF] cut layers: (WIDTH, SPACING) in nm.
LEF_VIAS = {
    "V0": (12, 12),
    "V1": (12, 12),
    "V2": (12, 12),
    "V3": (14, 14),
    "V4": (21, 21),
    "V5": (21, 21),
    "V6": (38, 38),
    "V7": (38, 38),
    "V8": (38, 38),
    "V9": (38, 38),
    "V10": (56, 56),
    "V11": (56, 56),
    "V12": (56, 56),
    "V13": (56, 56),
}
# The vias whose ICT pair differs from the ITF's (the module docstring).
VIA_DIFFERENCES = ("V4", "V12", "V13")
# The table's rows per conductor and per via, with the required (unit, status).
# The ICT does not specify a unit for resistivity.
CONDUCTOR_QUANTITIES = {
    "width_min": ("nm", "published"),
    "spacing_min": ("nm", "published"),
    "pitch": ("nm", "derived"),
    "height": ("nm", "published"),
    "thickness": ("nm", "published"),
    "rsheet": ("ohm/sq", "published"),
    "resistivity_ict": ("unspecified", "published"),
    "rsheet_tcr": ("1/K", "gap"),
    "c_iso_per_um": ("aF/um", "gap"),
    "c_pitch_per_um": ("aF/um", "gap"),
}
VIA_QUANTITIES = {
    "width_min": ("nm", "published"),
    "spacing_min": ("nm", "published"),
    "r_via": ("ohm", "published"),
    "via_area": ("um^2", "published"),
    "r_via_ict": ("ohm", "published"),
    "via_area_ict": ("um^2", "published"),
}
CAP_GAP_QUANTITIES = ("c_iso_per_um", "c_pitch_per_um")
GAP_QUANTITIES = ("rsheet_tcr",) + CAP_GAP_QUANTITIES

# Wire-ladder check (derived: it tests our include against the closed form,
# not a published number). The deck drives an ideal step through RS into a
# wire of N pi segments loaded by CL. The simulated value is the first
# moment of the step response, integral of (vin - vout) dt, and the closed
# form is the Elmore delay
#     RS (C + CL) + R (C / 2 + CL),  R = RSH L / W,  C = CPL L.
# RSH and W are the M1 sheet resistance and minimum width from the table
# (published). CPL, RS and CL are TEST INPUTS chosen so the wire dominates;
# GT2N publishes no capacitance per length as a table (a gap above). With
# rsh 6.125 ohm/sq over 14 nm, a 100 um wire is 43.75 kohm against RS 1 kohm
# and 20 fF against CL 1 fF.
ELMORE = dict(l="100u", cpl="0.2n", rs="1k", cl="1f", tstop="10n")
ELMORE_L, ELMORE_CPL = 100e-6, 0.2e-9
ELMORE_RS, ELMORE_CL = 1e3, 1e-15
ELMORE_LAYER = "M1"
ELMORE_SEGMENTS = (1, 4, 64)
# Tolerance: trapezoidal integral on a 2 ps step over 10 ns, about 20 time
# constants of the line; 1e-3 leaves margin for a different ngspice build
# (measured error below 1e-15 with the bootstrap ngspice 47).
ELMORE_TOL = 1e-3

GAPS = [
    ("ISCAS 2026 paper: linked to IEEE Xplore only, which returned an empty page (HTTP 202) to every "
     "fetch; no open copy is linked from the pinned repository. No device or benchmark number of it "
     "is transcribed"),
    ("Liberty leakage: the input state for gt2_6t_inv_x1 cell_leakage_power is unknown. The published "
     "scalar and simulated power at each input rail are informational"),
    ("Liberty delay, slew and pin-capacitance tables: the schematic cell does not reproduce them "
     "(the characterized netlist, its parasitics and the characterization simulator are not "
     "published)"),
    ("mismatch (threshold, current factor, Pelgrom coefficients): not modelled; the cards carry no "
     "statistical parameters and GT2N publishes none"),
    ("GT2N publishes neither a flicker-noise level nor a thermal-noise coefficient. The simulated "
     "total at 1 MHz includes flicker, so the thermal coefficient remains undetermined"),
    ("interconnect capacitance per length (isolated and at minimum pitch) and the sheet-resistance temperature "
     "coefficient: not published as a table; the QRC techfile and the nxtgrd file are extractor inputs. The "
     "geometry, sheet resistance and via values of the ICT, the ITF and the tech LEF are transcribed and checked"),
    ("the ICT states no unit for its resistivity field, and its via resistances disagree with the ITF's RPV on "
     "V4, V12 and V13: both are transcribed as printed and neither is preferred"),
]
