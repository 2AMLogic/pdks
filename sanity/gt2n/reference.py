"""Reference for the GT2N sanity checks.

GT2N is Georgia Tech's open-source 2 nm nanosheet PDK. Its README asks users
to cite D. Jang, P. Kumar, M. N. H. Shazon, S. J. Ram, A. Svizhenko, V. Moroz,
A. Ceyhan, N. A. Radhakrishn and A. Naeemi, "GT2N: An Open-Source 2nm
Nanosheet PDK Enabling Multi-Width/VT Benchmarking", IEEE ISCAS 2026. No
number of that paper is checked here: none of its tables has been
transcribed, so every check is derived from the pinned cards themselves.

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
  - 0 noise parameters and 0 statistical constructs (sanity/predictive.py
    scan_cards, run on the ten pinned files). delvtrand is a fixed threshold
    shift, the knob the five flavours are made with, not a random draw.

Bias. VDD = 0.7 V and T = 25 C are the nominal conditions of the Liberty
libraries at the pin (lib/tt/*_0p7v25c.lib: nom_voltage 0.7,
nom_temperature 25), and tnom = 25 in every card. Only the TT corner is
published upstream.

Extraction definitions (all derived):

  on:   |Vgs| = |Vds| = VDD, source and substrate at 0 V, the card's own
        l = 14 nm and nfin = 3. ids is the drain current: positive into the
        drain of an n-FET, negative out of the drain of a p-FET whose gate
        and drain are at -VDD.
  off:  the same bias with the gate at 0 V.
  vth:  the model's own threshold at the on bias (the vth operating point of
        the BSIM-CMG 111 OSDI model, ngspice's @dev[vth]), read as a
        magnitude, pol * vth with pol = +1 for an n-FET and -1 for a p-FET.

Not checked, and not estimated (gaps):
  - every published device number of the ISCAS paper (Idsat, Ioff, Vt, SS);
  - noise: no card sets a noise parameter, so BSIM-CMG 111's generic
    defaults apply, and no level is published;
  - mismatch: no statistical parameter, so nothing to sweep;
  - interconnect: no RC table is transcribed into this install.
"""

TEMP = 25
VDD = 0.7

WIDTHS = ("w13", "w31")
# Rising |Vth|, the order of the delvtrand values above.
FLAVOURS = ("elvt", "ulvt", "lvt", "svt", "hvt")
POLARITY = {"nmos": 1, "pmos": -1}
DEVICES = tuple("gt2_%s_%s_%s" % (w, vt, p) for w in WIDTHS for vt in FLAVOURS for p in POLARITY)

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
