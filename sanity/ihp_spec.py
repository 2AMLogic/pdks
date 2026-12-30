"""IHP process-specification checks, shared by sanity/ihp-sg13g2 and
sanity/ihp-sg13cmos5l.

Sources:
  [G2]  SG13G2 Process Specification, Rev. 1.2 (2023-12-20),
        ihp-sg13g2/libs.doc/doc/SG13G2_os_process_spec.pdf in IHP-Open-PDK
        v0.3.0: section 2.1 (LV NMOS, p. 7), 2.2 (LV PMOS, pp. 7-8),
        3.1-3.3 (npn13g2, npn13g2l, npn13g2v, pp. 20-21), Attachment A
        (measurement conditions, pp. 22-24).
  [C5L] SG13CMOS5L Process Specification, Rev. 0.2,
        ihp-sg13cmos5l/libs.doc/doc/SG13CMOS5L_os_process_spec.pdf in
        IHP-Open-PDK dev 8e07a1f (first read at ihp-sg13cmos5l 607e18d):
        sections 2.1.1-2.1.2 (pp. 8-9), conditions p. 22. Its LV MOS rows and
        conditions are identical to [G2]'s.

Published windows use the specification's MIN-MAX values at its stated
temperature (T0 = 27 C). We use the Attachment A extraction definitions
where supplied and document the port choices below. The typical (target)
value is printed alongside. MOS rows cover the 1.2 V LV devices (sg13_lv_nmos / _pmos,
[G2] 2.1-2.2, [C5L] 2.1.1-2.1.2) and the 3.3 V HV devices (sg13_hv_nmos /
_pmos, [G2] 2.4-2.5; the [C5L] HV rows have the same values).

  A.a1 Vt (LV):    |Vds| = 0.05 V; tangent at maximum slope of the
                   transfer characteristic; Vt = Vgs intercept - Vds/2.
  A.a2 Vt (HV):    the same at |Vds| = 0.1 V.
  A.b1/b2 Idsat:   |Vds| = |Vgs| = 1.2 V (LV) / 3.3 V (HV), per um of width.
  A.c1/c2 Ioff:    |Vds| = 1.2 / 3.3 V, Vgs = 0, drain current, log10(A/um).
  A.d1 DIBL (LV):  [Vgs(|Vds| = 0.1) - Vgs(|Vds| = 1.2)] / 1.1 V at
                   Id = JSS * W/L; JSS = 0.5 nA (n), 0.1 nA (p).
  A.d2 DIBL (HV):  the same between 0.1 and 3.3 V, at ISS * W/L;
                   ISS = 1 nA (n), 0.4 nA (p).
  A.e  SS:         |Vds| = 0.1 V; gate swing between Id = JSS1 * W/L and
                   JSS2 * W/L, one decade: 0.5 / 5 nA (n), 0.1 / 1 nA (p).
  A.am Matching:   Vds = 0.1 V, Id = 2 uA W/L, for every MOS device: one
                   condition, no LV/HV split and no reference to A.a1/A.a2
                   (the least-squares fit of s(dVT) against A^-0.5 that
                   defines the matching coefficient k).
  A.n  BETA:  Ic / Ib at VBE = 0.7 V, VCB = 0 (one emitter).
  A.ai IC07:  Ic at VBE = 0.7 V, VCB = 0 (one emitter).
  A.o  VA:    IB held at IB(VBE = 0.7 V, VCB = 0), VCE = 0.9 +- 0.2 V.
              Information only: the spec gives a target and no MIN-MAX
              window, and no formula. Printed here as Ic(0.9) / slope - 0.9,
              slope the secant from VCE = 0.7 to 1.1 V. The model's Ic(VCE)
              is not a straight line over that span for every type, so the
              number depends on this choice. A zero slope leaves VA undefined.
  A.s  fT:    |h21| at 40 GHz times 40 GHz (a -20 dB/decade extrapolation),
              VCE = 1.2 V, maximum over VBE (four emitters, Nx = 4).
  A.s  fmax:  sqrt(U) at 40 GHz times 40 GHz, U Mason's unilateral gain from
              the two-port y-parameters; same bias, sweep and maximum. No
              de-embedding: the model has no pad or wiring parasitics.
  The spec states one A.s bias, VCE = 1.2 V, also for the high-voltage
  npn13G2v. npn13G2l and npn13G2v are instantiated with le = 1 um, the
  length of the spec's test structure (the subcircuits default to 2.5 um);
  npn13G2 keeps its model default. A peak at either end of the VBE sweep
  stops the run.

Passives and temperature ([G2] 2.7-2.9 and 2.12; [C5L] has the same
resistor rows and no MIM):
  A.i  Rs, DW: from R1 (one W x L stripe) and RN (N stripes of (W/N) x L in
              parallel): R1 = Rs L / (W + DW), RN = Rs (L/N) / (W/N + DW),
              solved for Rs and DW. W = 10 um, L = 100 um, N = 5, 27 C.
  A.af TC1, TC2 (resistors) and A.ad TCMIM1, TCMIM2 (MIM, V = 0, 100 kHz):
              X(T) = X(T0) [1 + TC1 (T - T0) + TC2 (T - T0)^2], T0 = 27 C,
              fitted by least squares over -40 to 125 C, the range the
              spec measures. The spec gives targets only, so TC1 is checked
              within 5 % and TC2 within 10 % of target.
  A.k  CMIMA: capacitance per area at V = 0, 100 kHz, 20 x 20 um.

Schottky diode ([G2] 2.10, p. 12, dio_tt, 27 C): ground cathode C and
  substrate S. Positive voltage is V(A)-V(C), and positive current enters
  anode A. Force 100 uA/um^2 into A (30 uA for 0.3 x 1.0 um) and read
  VFNBL1. For IRNBL1, set A to -2.5 V and divide its signed current by
  0.3 um^2. Reverse current is negative. The substrate is a third current
  path in schottky_nbl1, so both measurements use the anode terminal.

S-varicap ([G2] 2.11, p. 13 and [C5L] 2.2.4, p. 14, mos_tt, 27 C):
  The tables specify geometry and frequency. For the port definition we
  follow IHP's libs.tech/xschem/sg13g2_tests/sp_svaricap_test.sch, which
  extracts differential series C and Q at the same 15.8 GHz. With substrate
  bn grounded and well W at 3.5 V, bias G1 and G2 equally at -3, 0 or +3 V
  relative to W. Apply opposite AC gate voltages (+0.5 and -0.5 V).
  With currents entering the gates, Idiff = (Ig1 - Ig2)/2 and
  Zdiff = (Vg1 - Vg2)/Idiff. C = -1/(2*pi*f*Im(Zdiff)), Q = -Im(Zdiff)/Re(Zdiff).
  The measured C is for the whole gate-to-gate port. For the density use
  the area printed in the table, Nx*w*l = 10*3.74*0.3 = 11.22 um^2.
  Each side of the differential pair has this gate area. The two sides
  are already included in Zdiff.

Mismatch and noise (derived from the model cards; IHP publishes no value):
  Neither specification publishes a MOS Pelgrom coefficient or a noise level.
  [G2] Attachment A.am defines the "MOS Transistor Matching Coefficient k"
  (least-squares fit of s(dVT) against A^-0.5, Vds = 0.1 V, Id = 2 uA W/L) and
  A.al the HBT one, but no table row of [G2] section 2 or 3 carries a value
  for either; [C5L] has no MOS or HBT matching row at all (only resistors,
  A.ac). No spec row mentions flicker or thermal noise. These quantities are
  therefore gaps, not estimates; the checks are derived from the model files
  of the pinned trees (ihp-sg13g2/libs.tech/ngspice/models/), cited by line.
  All four MOS devices are exercised: sg13_{lv,hv}_{n,p}mos.
    sg13g2_moslv_mismatch.lib 20-23 (n), 25-28 (p); sg13g2_moshv_mismatch.lib
    20-23, 25-28: delvto_mm and factuo_mm (V um, um) and dw_mm, dl_mm (m).
    LV nMOS 3.9 mV um, 0.5 %um, 4 nm, 2 nm; LV pMOS 2.2, 0.33, 4, 2;
    HV nMOS 7, 0.5, 3, 3; HV pMOS 4.5, 0.4, 3, 3.
    sg13g2_mos{lv,hv}_mod_mismatch.lib, subckts sg13_{lv,hv}_nmos (line 66)
    and sg13_{lv,hv}_pmos (line 155), which draw the same four terms:
    delvto = agauss(0, delvto_mm/sqrt(m*l*w*1e12), mm_ok), factuo likewise
    about 1, w and l = agauss(w, dw_mm, mm_ok), agauss(l, dl_mm, mm_ok).
    cornerMOS{lv,hv}.lib, .LIB mos_tt_mismatch includes both files.
    sg13g2_mos{lv,hv}_parm.lib, the PSP cards: fnto (thermal), nfalw/nfblw/
    nfclw/efo (flicker). sg13g2_moslv_parm.lib 124-126 (LV nMOS, card at line
    61) and 405-407 (LV pMOS, card at 342); sg13g2_moshv_parm.lib 125-127
    (HV nMOS, card at 62) and 408-410 (HV pMOS, card at 345). Only two values
    differ from 1.0 across the four cards: the LV pMOS fnto (1.85) and the
    HV pMOS efo (1.152).
  SG13CMOS5L links to the same files in its own pinned tree. The mismatch
  and parm values are identical to SG13G2's; one difference matters: the
  default of the instance parameter mm_ok is 1 in SG13G2's
  sg13g2_mos{lv,hv}_mod_mismatch.lib at v0.3.0 and 0 in SG13CMOS5L's and in
  SG13G2's at v.0.4.0 (lines 67, 156), so the decks pass mm_ok explicitly.
  Definitions (ngspice/ihp/mismatch.sp.in, noise.sp.in):
    Vt (mismatch)  Vgs at Id = 2 uA * W/L (m multiplies both), Vds = 0.1 V
                   (A.am, every device), linear interpolation on a 2 mV
                   sweep. This is the matching measurement, not the A.a1/
                   A.a2 threshold extraction: that one keeps its own
                   class-specific bias, |Vds| = 0.05 V LV / 0.1 V HV (the
                   vt rows of the mos checks above).
    beta           peak gm / |Vds|, the 0.1 V A.am magnitude, relative
                   spread.
    sigma(dVt)     standard deviation of Vt1 - Vt2 for the two devices of one
                   Monte Carlo sample.
    gamma          S_id = 4kT*gamma*gm, S_id from the channel thermal source
                   (_idid) at 1 kHz, gm from a +-2 mV gate step.
    Nyquist ratio  S_id / (4kT*gds) with the drain at 0 V; gds from +-1 mV.
    flicker slope  d ln S / d ln f of the _flicker source between 1 and 100 Hz.
  Both quantities taken from _idid are checked after division by the card's
  own fnto. PSP 103 sets the channel thermal source to
  S_idid = FNTO * 4kT * mid * MULT * (1 - c_igid^2) -- the pinned Verilog-A
  has nt = FNT_i * 4.0 * KBOL * TKD (PSP103_macrodefs.include),
  sqid = sqrt(nt * mid) and white_noise(MULT_i * sqid * sqid * (1 - c_igid^2),
  "idid") (PSP103_module.include), with FNT_p = FNTO -- so gamma and the
  Nyquist ratio are both exactly linear in FNTO, which PSP 103 documents as
  the "Thermal noise coefficient". Dividing by it recovers precisely the
  quantity long-channel theory bounds, and is an exact no-op for the three
  cards with fnto = 1.0; the raw model level is reported alongside as
  information. The only card with fnto != 1 is the LV pMOS (1.85), whose
  un-normalised gamma and Nyquist ratio are 1.85 times the normalised ones.
  The bound is a cited normalisation of the measurement, not a fitted
  tolerance: GAMMA_LONG and NYQUIST are unchanged.
  Sampling error: the relative standard error of a standard deviation from n
  samples is 1/sqrt(2(n-1)); tolerances are 3 of those.

Passive and HBT mismatch (derived from the model files; no process
  specification publishes a value for any of them: [G2] A.al defines an HBT
  matching coefficient but no row carries one, and neither specification has
  a resistor, capacitor or varactor matching row). Each PDK is audited at its
  own pin (SG13G2 v0.3.0 5cccb161; SG13CMOS5L dev 8e07a1f1, whose
  ihp-sg13cmos5l/libs.tech/ngspice/models/ holds its own files or symlinks
  into ihp-sg13g2/libs.tech/ngspice/models/ of the same commit). The SG13G2
checks also run at IHP-Open-PDK v.0.4.0 (266cbed6), the candidate release
reached with two scratch assignments of pdks/ihp-sg13g2/upstream.lock
(pdks/ihp-sg13g2/README.md, "Pin held at v0.3.0"). Every check reads its
terms from the installed tree, so one code path serves both releases;
where they differ, both are cited, v0.3.0 first. v.0.4.0 moves the resistor
and HBT mismatch out of their *_mismatch.lib files into the regular model
libraries, switches the mm_ok default of the MOS, MIM, varactor, resistor
and HBT wrappers to 0, and adds the MOS and MoM capacitors. ngspice 47's
  random functions (frontend/numparam/xpressn.c 44-64): agauss(nom, avar,
  sigma) = nom + avar/sigma * N(0,1), gauss(nom, rvar, sigma) = nom * (1 +
  rvar/sigma * N(0,1)), and both return nom unchanged when their third
  argument is 0. So every term below is switched by the third argument
  (mm_ok != 1 ? 0 : 1): mm_ok = 1 draws, any other value draws nothing.
  Decks: sanity/decks/ihp_{res,mim,varicap,moscap,hbt,mom}_mm.sp, each one
  process with `reset` per sample (ngspice evaluates a draw once per parse),
  PM_N = 200 samples per device and geometry, `setseed` + `reset` first.
  Every run forms its per-sample quantity as a small difference from the
  res_typ / cap_typ / mos_tt / hbt_typ value before it leaves the plot,
  because ngspice's $& substitution carries six significant digits.
  - Resistors rsil, rppd, rhigh (both PDKs): cornerRES.lib section
    res_typ_mismatch (also res_bcs_mismatch, res_wcs_mismatch) includes
    the library that holds the subcircuit; res_typ includes
    resistors_mod.lib. r3_cmc draws per instance (r3_cmc.va 400-426, the
    sw_mman = 1 branch; drawn w and l because sw_mmgeo is not set):
      weff += nsmm_w * smm_w / sqrt(m * l)          (um)
      leff += nsmm_l * smm_l / sqrt(m * w)          (um)
      rsh  *= exp(0.01 * nsmm_rsh * smm_rsh / sqrt(m * l * w))   (smm_rsh in %um)
    with l, w the L, W the wrapper passes (leff = l, weff = w + delta) in
    um and m the instance m. The wrapper sets nsmm_* and the card the
    smm_*, and the trees differ here:
      v0.3.0 (SG13G2): res_typ_mismatch includes resistors_mod_mismatch.lib
        (res_typ's resistors_mod.lib has sw_mman = 0); nsmm_* = gauss(1, 1,
        s) at instance lines 73-75, 135-137, 195-197, i.e. 1 + N(0,1) when
        s = 1 and 1 when s = 0; card smm_rsh 1.2 (rsil), 1.5 (rppd), 5
        (rhigh) %um, smm_w = smm_l = 0.01 um^1.5 (lines 101-103, 163-165,
        222-224); mm_ok defaults to 1; weff = w + 0.01, -0.04, +0.006 um
        and xw = 0.01, -0.04, 0.006 um (so the model's effective width is
        w + 0.02, -0.08, +0.012). Because the mean of nsmm is 1, not 0, the
        mismatch library shifts the resistance even with the spread off:
        the body resistance is exp(s_rsh)(1 + s_l)/(1 + s_w) times nominal
        and the two end contacts (rc = rzspec/w each) are not, a known
        deviation reported per resistor.
      dev 8e07a1f1 (SG13CMOS5L): res_typ_mismatch includes
        resistors_mod_mismatch.lib as well, with sw_mman = 1; nsmm_* =
        agauss(0, 1, s), mean 0.
      v.0.4.0 (SG13G2): resistors_mod_mismatch.lib is gone; both sections
        include resistors_mod.lib, whose sw_mman is (mm_ok != 1 ? 0 : 1);
        nsmm_* = agauss(0, 1, s) (lines 73-75, 141-143, 207-209), mean 0, so
        mm_ok = 0 restores res_typ. The smm_* are corner parameters of
        res_typ_mismatch, in both trees: (dev, cornerRES.lib 65-73; v.0.4.0,
        cornerRES.lib 83-91) rsh_{rsil,rppd,rhigh}_mm 1.7, 2.0, 5.0 %um,
        dl/dw_{rsil,rppd}_mm 0.006, dl/dw_rhigh_mm 0.009 um^1.5 (v.0.4.0
        model lines 107-109, 175-177, 240-242); mm_ok defaults to 0; weff =
        w + dw_*_par (0 in res_typ and res_typ_mismatch) and the same xw.
    Checked per resistor at a = 10 x 100 um (the A.i stripe), b = 5 x 20 um
    and m = a with m = 4: sigma(ln R) against the quadrature sum of the
    three terms (each scales as 1/sqrt(m), rsh with the area, w with l, l
    with w), the product sigma * sqrt(m * W * L) constant across the three,
    zero spread with mm_ok = 0, the mean ln R shift against r3_cmc's own
    nsmm mean (0.031 % for rsil at a in v0.3.0; 0 in dev and v.0.4.0), same
    seed. So the v0.3.0 expectation, a spread about a resistance the
    mismatch library itself has raised, becomes at v.0.4.0 a spread about
    the nominal one, with other coefficients.
  - MIM capacitor cap_cmim (SG13G2 only: SG13CMOS5L has no MIM layer, its
    cornerCAP.lib says so, and does not link capacitors_mod_mismatch.lib):
    capacitors_mod_mismatch.lib 58-60 (v0.3.0; 77-79 at v.0.4.0, where the
    MoM wrappers of lines 20-36 push it down), cornerCAP.lib
    cap_typ_mismatch, mm_ok defaults to 1 (v0.3.0) or 0 (v.0.4.0):
    cap_carea_mm = agauss(1, 0.01, s) and the capacitance is scaled by
    1 + (cap_carea_mm - 1)/sqrt(l * w * 1e12), a relative spread of
    0.01/sqrt(area in um^2), Pelgrom coefficient 1 %um, with no
    multiplicity parameter. cap_rfcmim (lines 115-116; 134-135 at v.0.4.0)
    carries the same term and is not exercised. Checked at 20 x 20 and
    10 x 10 um:
    sigma(ln C) against 0.01/sqrt(area), the product constant, zero spread
    and the nominal capacitance with mm_ok = 0, zero mean shift, same seed.
  - HV MOS varactor sg13_hv_svaricap (both PDKs): sg13g2_svaricaphv_mod_
    mismatch.lib 73-80, included by cornerMOShv.lib mos_*_mismatch (the
    varactor has no corner library of its own); the coefficients live in
    sg13g2_moshv_mismatch.lib 30-31: dw_mm = dl_mm = 3e-9 m. Each of the
    subcircuit's two MOS varactors draws w = agauss(w, dw_mm, s) and l =
    agauss(l, dl_mm, s): absolute spreads on the drawn w and l, no 1/sqrt(area)
    and no 1/sqrt(Nx) factor (m = Nx*Ny multiplies the perturbed device).
    mm_ok defaults to 1 (v0.3.0) or 0 (dev, v.0.4.0). The capacitance is not
    proportional to w*l (mosvar.va 417-418, 460: (l + DLQ)(w + DWQ) plus a
    fringe 2(CFRW*w + CFRL*l), and the wrapper adds a gate-to-gate coupling
    capacitance proportional to w), so the two sensitivities dlnC/dlnw and
    dlnC/dlnl are taken from the mismatch-free model at w, l +- 1 % and the
    expected spread is their quadrature sum with dw/w and dl/l. Checked at
    3 x 0.6 um, 2 V, 100 kHz, for Nx = 1, a second Nx = 1 instance and
    Nx = 4: sigma(ln C) against the quadrature sum, the same at Nx = 4 (no
    multiplicity scaling), sigma of the pair difference sqrt(2) times it,
    zero spread and the nominal capacitance with mm_ok = 0, zero mean shift,
    same seed.
  - MOS capacitors sg13_moscap_n, sg13_moscap_p (SG13CMOS5L and SG13G2 at
    v.0.4.0, the same files; no sg13g2_moscap_* file exists at v0.3.0):
    sg13g2_moscap_mod_mismatch.lib
    30-38 (n), 46-54 (p), cornerMOSCAP.lib moscap_tt_mismatch, mm_ok
    defaults to 1. The PSP card draws the four terms of the sg13_lv_{n,p}mos
    wrappers with the LV MOS coefficients (sg13g2_moscap_mismatch.lib 20-28:
    delvto_mm 3.9 mV um / 0.5 %um / 4 nm / 2 nm (n), 2.2 / 0.33 / 4 nm /
    2 nm (p)). delvto shifts the C-V curve sideways (DELVTO enters VFB_T,
    PSP103_macrodefs.include 358), so at a fixed gate voltage on the steep
    part of the inversion edge (0.22 V n, -0.37 V p, 100 kHz) the
    capacitance moves along the curve's own slope C' (the mismatch-free
    model at 5 mV either side): the horizontal displacement (Ctyp - C)/Ctyp'
    has the spread of delvto, 1/sqrt(m*l*w), in quadrature with the w, l
    terms times C/C' (they scale the curve vertically); factuo moves no
    charge. Checked at 10 x 10 um m = 1, 5 x 5 um and m = 4, for both
    polarities: sigma against that quadrature sum, the product sigma*sqrt(A)
    constant over the two sizes, zero spread and the nominal displacement
    with mm_ok = 0, zero mean shift, same seed.
  - npn13G2 (SG13G2 only: SG13CMOS5L is CMOS-only and does not link
    cornerHBT.lib): what cornerHBT.lib hbt_typ_mismatch includes, and the
    terms that library's npn13G2 subcircuit draws. Two models, by release:
      v0.3.0: sg13g2_hbt_mod_mismatch.lib 49-50, mm_ok defaults to 1: one
      term, the VBIC area factor qarea = agauss(1, 0.1, s), a 10 %, 1 sigma
      spread of every current and capacitance with no Nx scaling; the five
      other npn wrappers of the file (npn13G2_5t, npn13G2l, npn13G2l_5t,
      npn13G2v, npn13G2v_5t, lines 159, 289, 397, 528, 636) carry the
      identical term and pnpMPA none.
      v.0.4.0: sg13g2_hbt_mod.lib, the file hbt_typ includes too, mm_ok
      defaults to 0 (line 47): ten terms per instance (lines 50-59), for p
      in is, ibei, iben, cje, cjc, cjcp, re, rcx, rbx, tf,
        p_mm     = agauss(1, p_var_mm, s)
        p_fac_mm = 1 + mm_ok * (p_mm - 1) / sqrt(m * Nx)          (60-69)
      a relative spread p_var_mm at m = Nx = 1 that scales as
      1/sqrt(m * Nx), where the v0.3.0 term had none. Nine factors multiply
      their VBIC card parameter (cje 80; cjc and cjep 86, 90; cjcp 91; is
      98; ibei 100; re 121; rcx 122; rbx and rbi 128-129; tf 134); iben's
      is drawn but no card parameter carries it (iben, 102, has no
      factor): a term without effect, recorded as such. The p_var_mm are
      corner parameters of hbt_typ_mismatch (cornerHBT.lib 63-72), 0 in
      hbt_typ (30-39): is 0.038, ibei 0.130, iben 0.010, cje 0.017, cjc
      0.010, cjcp 0.028, re 0.055, rcx 0.010, rbx 0.010, tf 0.010. The six
      npn wrappers carry the identical ten terms and pnpMPA none.
    Checked at VBE = 0.7 V, VCB = 0 for Nx = 1 and 4. v0.3.0: sigma(ln Ic)
    against 0.1, the same at Nx = 4, ln beta unchanged (within 1 % of the
    Ic spread: Ic and Ib scale alike; the emitter resistance's IR drop is
    what is left). v.0.4.0: the current does not follow every term alike,
    so the expectation is propagated through sensitivities of the nominal
    model: for each of the nine used terms dln(Ic)/dln(p) and
    dln(beta)/dln(p) at both Nx, from hbt_typ with the corner's own
    vbic_p multiplier (1.0) at 1 +- 1 % (a `.param` line after the .lib
    line), in quadrature with p_var_mm/sqrt(Nx): sigma(ln Ic) and
    sigma(ln beta) against that at Nx = 1 and 4, the Nx = 4 spread half the
    Nx = 1 one. With mm_ok = 0, check that beta returns to its nominal
    value at both Nx. In both models: zero spread and the nominal Ic with
    mm_ok = 0, zero mean shift, same seed.
  - MoM capacitors cap_cmomi, cap_cmomf (SG13CMOS5L; SG13G2 from v.0.4.0,
    which adds both): a documented gap. Neither device has a characterised
    mismatch spread: cornerCAP.lib 29-37 says so in SG13CMOS5L, and in
    SG13G2 v.0.4.0 capacitors_mod_mismatch.lib 20-36 does, which
    cap_typ_mismatch (cornerCAP.lib 28-34) includes. The section includes
    the nominal wrappers and their mm_ok is a no-op. Checked: zero spread
    over a few samples in that section. The wrappers call OSDI models, so
    the SG13G2 setup builds and loads cap_cmomi and cap_cmomf when the
    pinned tree has them.
  MM_LIBS records, per PDK and release, every *_mismatch.lib of the models
  directory with its number of statistical terms (non-comment
  agauss/gauss/aunif/unif), and the regular model libraries in which a
  release keeps mismatch terms (SG13G2 v.0.4.0: resistors_mod.lib,
  sg13g2_hbt_mod.lib). SG13G2 has two audited releases, v0.3.0 and v.0.4.0,
  which differ in their *_mismatch.lib set; the installed one is the
  release whose set is present. Changes to the file list or to any term
  count fail a check.

Interconnect (pdks/<pdk>/interconnect.csv, installed as
<prefix>/<pdk>/ngspice/interconnect.csv; `interconnect_checks` below):
  [G2LR]  SG13G2 Layout Rules, Rev. 0.4 (2024-12-19),
          ihp-sg13g2/libs.doc/doc/SG13G2_os_layout_rules.pdf: 5.16 Metal1
          (M1.a, M1.b), 5.17 Metal(n=2-5) (Mn.a, Mn.b), 5.19-5.20 Via1 and
          Via(n=2-4) (V1.a, Vn.a), TopVia1 (TV1.a), TM1.a-b, TopVia2
          (TV2.a), TM2.a-b.
  [C5LR]  SG13CMOS5L Layout Rules, Rev. 0.1 (2025-12-08),
          ihp-sg13cmos5l/libs.doc/doc/SG13CMOS5L_os_layout_rules.pdf: 5.14
          Metal1, 5.15 Metal(n=2-4), 5.17-5.18 Via1 and Via(n=2-3), TV1.a,
          TM1.a-b.
  [G2] 2.13 (sheet resistance RSMETn / RSTMn and TC1RSMETn / TC1RSTMn),
  2.14 (via resistance RVIAn, RTVn), 2.16 (layer and inter-layer dielectric
  thickness) and 2.17 (area capacitance); [C5L] 3.1, 3.4, 3.6 and 3.7.
  Document SHA-256 (the files at the pinned commits) is in the PDK's README.
The BEOL is the same in both PDKs: every [C5L] row below that exists has the
value [G2] gives (SG13CMOS5L stops at Metal4 + TopMetal1: no Metal5, no
TopMetal2). Each table row cites its own document; one reference table
(BEOL) serves both. Targets (the nominal column) are the values taken; the
spec's min-max window is not used.
Derived rows: pitch = width + spacing; via height = the inter-layer
dielectric thickness the via spans (TILDn, TILDTM1, TILTM2), an
interpretation, not a printed via height. Gaps: capacitance per length
(isolated and at minimum pitch; the specs print only area capacitance, with
no fringe or lateral part) for every metal, and the two quantities the
SG13CMOS5L spec prints as "tbd" (Metal4 - TopMetal1 area capacitance,
TopVia1 resistance). They are not estimated.
"""

import math
import os
import re
import tempfile

from common import (Report, area_scaling, at, elmore_ladder, gap_check, load_interconnect, mc_tol, mos_sweeps,
                    ngspice, render, results, same_seed, tc_fit, vt_cc, vt_max_gm)

TEMP = 27
VDD = 1.2

# Device classes: library, subcircuit names, supply, and the bias and
# current levels of their Attachment A definitions.
CLASSES = {
    "lv": dict(lib="cornerMOSlv.lib", n="sg13_lv_nmos", p="sg13_lv_pmos", vdd=1.2, vt_vds=0.05,
               jdibl={1: 0.5e-9, -1: 0.1e-9}),
    "hv": dict(lib="cornerMOShv.lib", n="sg13_hv_nmos", p="sg13_hv_pmos", vdd=3.3, vt_vds=0.1,
               jdibl={1: 1e-9, -1: 0.4e-9}),
}

# (name, polarity, W um, L um, quantity, min, typ, max) in device terms:
# pFET values are magnitudes (the spec prints them negative). LV rows:
MOS_ROWS = [
    ("VTN10x013",  1, 10.00, 0.13, "vt",    0.43,  0.50,  0.55),
    ("VTN10x10",   1, 10.00, 10.0, "vt",    0.16,  0.20,  0.24),
    ("VTN015x013", 1, 0.15,  0.13, "vt",    0.40,  0.54,  0.68),
    ("IDSN013",    1, 10.00, 0.13, "idsat", 380,   480,   600),
    ("IOFFN013",   1, 10.00, 0.13, "ioff",  None,  -10,   -9),
    ("DIBLN013",   1, 10.00, 0.13, "dibl",  20,    50,    80),
    ("SSN013",     1, 10.00, 0.13, "ss",    76,    82,    88),
    ("VTP10x013", -1, 10.00, 0.13, "vt",    0.41,  0.47,  0.53),
    ("VTP10x10",  -1, 10.00, 10.0, "vt",    0.31,  0.36,  0.41),
    ("VTP015x013", -1, 0.15, 0.13, "vt",    0.38,  0.48,  0.58),
    ("IDSP013",   -1, 10.00, 0.13, "idsat", 170,   215,   270),
    ("IOFFP013",  -1, 10.00, 0.13, "ioff",  None,  -10.3, -9.3),
    ("DIBLP013",  -1, 10.00, 0.13, "dibl",  25,    50,    75),
    ("SSP013",    -1, 10.00, 0.13, "ss",    75,    81,    87),
]
HV_ROWS = [
    ("VTNHV10x045",  1, 10.00, 0.45, "vt",    0.63,  0.70,  0.77),
    ("VTNHV10x10",   1, 10.00, 10.0, "vt",    0.65,  0.69,  0.73),
    ("VTNHV030x045", 1, 0.30,  0.45, "vt",    0.59,  0.67,  0.75),
    ("IDSNHV045",    1, 10.00, 0.45, "idsat", 480,   560,   640),
    ("IOFFNHV045",   1, 10.00, 0.45, "ioff",  None,  -12.5, -11.0),
    ("DIBLNHV045",   1, 10.00, 0.45, "dibl",  0,     15,    30),
    ("SSNHV045",     1, 10.00, 0.45, "ss",    72,    84,    96),
    ("VTPHV10x04",  -1, 10.00, 0.40, "vt",    0.59,  0.65,  0.71),
    ("VTPHV10x10",  -1, 10.00, 10.0, "vt",    0.64,  0.70,  0.78),
    ("VTPHV03x04",  -1, 0.30,  0.40, "vt",    0.57,  0.64,  0.71),
    ("IDSPHV04",    -1, 10.00, 0.40, "idsat", 190,   240,   290),
    ("IOFFPHV04",   -1, 10.00, 0.40, "ioff",  None,  -12.5, -11.5),
    ("DIBLPHV04",   -1, 10.00, 0.40, "dibl",  0,     5,     15),
    ("SSPHV04",     -1, 10.00, 0.40, "ss",    82,    92,    102),
]
JSS_SS = {1: (0.5e-9, 5e-9), -1: (0.1e-9, 1e-9)}

# HBTs ([G2] sections 3.1-3.3): type -> instance geometry, the VBE values of
# the A.s sweep, the VA target (no window) and the checked rows
# (name, quantity, min, typ, max). npn13G2v peaks sharply and at a lower VBE,
# so its sweep is finer.
def _vbe(first, last, step):
    return [round(first + i * step, 3) for i in range(int(round((last - first) / step)) + 1)]


HBT_TYPES = {
    "npn13G2": dict(geom="", sweep=_vbe(0.76, 1.04, 0.02), va=150, rows=[
        ("NPN13G2_BETA", "beta", 300, 650, 1200),
        ("NPN13G2_IC07", "ic07", 2.6e-6, 3.8e-6, 5.2e-6),
        ("NPN13G2_FT",   "ft",   300e9, 350e9, None),
        ("NPN13G2_FMAX", "fmax", 400e9, 450e9, None),
    ]),
    "npn13G2l": dict(geom="le=1e-6", sweep=_vbe(0.76, 1.04, 0.02), va=150, rows=[
        ("NPN13G2L_BETA", "beta", 300, 650, 1200),
        ("NPN13G2L_IC07", "ic07", 2.6e-6, 3.8e-6, 5.2e-6),
        ("NPN13G2L_FT",   "ft",   280e9, 330e9, None),
        ("NPN13G2L_FMAX", "fmax", 380e9, 430e9, None),
    ]),
    "npn13G2v": dict(geom="le=1e-6", sweep=_vbe(0.76, 0.90, 0.005), va=150, rows=[
        ("NPN13G2V_BETA", "beta", 300, 650, 1200),
        ("NPN13G2V_IC07", "ic07", 3.4e-6, 4.7e-6, 6.2e-6),
        ("NPN13G2V_FT",   "ft",   90e9, 120e9, None),
        ("NPN13G2V_FMAX", "fmax", 280e9, 330e9, None),
    ]),
}

# Corners. The specification gives MIN-MAX windows, not corner values; the
# models' mos_ss / mos_ff corners are built on those limits: ss at the high
# |Vt| and low Idsat edge, ff at the low |Vt| and high Idsat edge. Checked:
# each lands on its limit within 10 mV (Vt) or 5 % (Idsat), at the 10/L
# test structure of each class; and the order ss < slow-mixed < tt <
# fast-mixed < ff in Idsat (derived). For an nFET the fast-mixed corner is
# mos_fs, for a pFET mos_sf.
# IHP's modelling reports (ihp-sg13g2/libs.doc/meas/MOS/doc/report_*_lv.pdf,
# Rev. 1.2, section 3.1.1) list the targets the LV corners were actually
# fitted to. They equal the spec limits except: pFET Idsat 160 / 205 / 260
# (spec 170 / 215 / 270), pFET ss Vt -0.52 (spec -0.53), nFET ff Idsat 580
# (spec 600) and nFET ff Vt 0.44 (spec 0.43). The checks stay against the
# specification; the reports explain the one known deviation below.
CORNER_ROWS = {
    # class: {polarity: (Vt row, Idsat row)}
    "lv": {1: ("VTN10x013", "IDSN013"), -1: ("VTP10x013", "IDSP013")},
    "hv": {1: ("VTNHV10x045", "IDSNHV045"), -1: ("VTPHV10x04", "IDSPHV04")},
}
CORNER_TOL = dict(vt=0.010, idsat=0.05)
CORNER_KNOWN = {
    ("IDSP013", "mos_ss"): "LV pFET ss corner is 5.3 % under the spec minimum (161 vs 170 uA/um); "
                           "the model follows IHP's modelling targets of 160 / 205 / 260 uA/um "
                           "(libs.doc/meas/MOS/doc/report_pmos_lv.pdf, 3.1.1), not the spec's "
                           "170 / 215 / 270 (IHP-Open-PDK#1259)",
}

# Passives: (device, Rs min/typ/max ohm/sq, DW min/typ/max nm, TC1 ppm/K, TC2 ppm/K^2)
RES_ROWS = [
    ("rsil",  (6.2, 7.0, 7.8),       (-20, 10, 40), 3100, 0.3),
    ("rppd",  (235, 260, 285),       (-24, 6, 36),  170,  0.4),
    ("rhigh", (1160, 1360, 1560),    (-80, -40, 0), -2300, 2.1),
]
MIM_ROW = ((1.35, 1.5, 1.65), 3.6, 0.002)   # CMIMA fF/um^2, TCMIM1 ppm/K, TCMIM2 ppm/K^2
TC_TOL = dict(tc1=0.05, tc2=0.10)
TEMPS = (-40, -15, 10, 27, 60, 95, 125)
RES_DECK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decks", "ihp_res.sp")
MIM_DECK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decks", "ihp_mim.sp")
SCHOTTKY_DECK = os.path.join(os.path.dirname(__file__), "decks", "ihp_schottky.sp")
SVARICAP_DECK = os.path.join(os.path.dirname(__file__), "decks", "ihp_svaricap.sp")

# Bias V, C density (fF/um^2), Q. Each tuple gives the published min/typ/max
# followed by the measured deviation for the differential port at the pins.
SVARICAP_ROWS = [
    (-3, (20.5, 23,   25.5, 2.0110), (50, 62, 75, 38.724)),
    ( 0, (32,   35.3, 37.5, 3.1007), (35, 43, 50, 31.444)),
    ( 3, (37.5, 39.5, 41.5, 3.6534), (35, 43, 50, 27.768)),
]


def schottky_checks(rep, ng, work, models, spiceinit):
    deck = render(SCHOTTKY_DECK, work, "schottky", MODELS=models, TEMP=TEMP)
    r = results(ngspice(ng, deck, cwd=work, spiceinit=spiceinit))
    rep.check("schottky_nbl1 VFNBL1", "published", r["vfnbl1"], 0.34, 0.44, "V", 1,
              "(typ 0.39, anode at 100 uA/um2)")
    rep.check("schottky_nbl1 IRNBL1", "published", r["irnbl1"], -1, 0, "uA/um2", 1,
              "(typ -0.1, anode at -2.5 V)")
    return r


def svaricap_checks(rep, ng, work, models, spiceinit):
    w, l, nx = 3.74, 0.3, 10
    area = nx * w * l
    data = {}
    for bias, c_row, q_row in SVARICAP_ROWS:
        deck = render(SVARICAP_DECK, work, "svaricap", MODELS=models, TEMP=TEMP,
                      W=w, L=l, NX=nx, BIAS=bias)
        r = results(ngspice(ng, deck, cwd=work, spiceinit=spiceinit))
        density = r["c_ff"] / area
        data[bias] = dict(c_ff=r["c_ff"], c_ff_per_um2=density, q=r["q"])
        for qty, value, unit, row in (("C", density, "fF/um2", c_row), ("Q", r["q"], "", q_row)):
            lo, typ, hi, measured = row
            name = f"sg13_hv_svaricap {qty} at {bias} V"
            note = (f"15.8 GHz differential port, {r['c_ff']:g} fF over {area:g} um2, "
                    f"Q {r['q']:g} (spec {qty} target {typ:g})")
            # Allow 0.01% numerical drift when identifying a recorded deviation.
            if value < lo and math.isclose(value, measured, rel_tol=0.0001):
                rep.known(name, value, lo, hi, unit, 1, f"{note}, below the {lo:g} minimum")
            else:
                rep.check(name, "published", value, lo, hi, unit, 1, note)
    return data


def tc_checks(rep, name, ts, ys, tc1, tc2):
    a, b = tc_fit(ts, ys)
    for label, v, want, tol in (("TC1", a, tc1, TC_TOL["tc1"]), ("TC2", b, tc2, TC_TOL["tc2"])):
        lo, hi = sorted((want * (1 - tol), want * (1 + tol)))
        rep.check("%s %s" % (name, label), "published", v, lo, hi,
                  "ppm/K" if label == "TC1" else "ppm/K2", 1, "(target %g, -40..125 C)" % want)
    return a, b


def passive_checks(rep, ng, work, models, spiceinit, mim):
    data = {}
    W, L, N = 10.0, 100.0, 5
    temps = " ".join(str(t) for t in TEMPS)
    for res, rs_w, dw_w, tc1, tc2 in RES_ROWS:
        par = "\n".join("XN%d b 0 0 %s w=%gu l=%gu" % (k, res, W / N, L) for k in range(N))
        deck = render(RES_DECK, work, "res_" + res, MODELS=models, RES=res, W=W, L=L, PARALLEL=par, TEMPS=temps)
        log = ngspice(ng, deck, cwd=work, spiceinit=spiceinit)
        rows = [(float(t), 0.5 / abs(float(i1)), 0.5 / abs(float(i_n)))
                for t, i1, i_n in re.findall(r"^RESULT_R (\S+) (\S+) (\S+)", log, re.M)]
        ts = [r[0] for r in rows]
        r1 = {t: a for t, a, _ in rows}; rn = {t: b for t, _, b in rows}
        a, b = L / r1[27.0], (L / N) / rn[27.0]        # (W + DW) / Rs and (W/N + DW) / Rs, in um / ohm
        rs = W * (1 - 1.0 / N) / (a - b)
        dw = (a * rs - W) * 1000                      # nm
        rep.check("%s Rs (A.i)" % res, "published", rs, rs_w[0], rs_w[2], "ohm/sq", 1, "(typ %g)" % rs_w[1])
        rep.check("%s DW (A.i)" % res, "published", dw, dw_w[0], dw_w[2], "nm", 1, "(typ %g)" % dw_w[1])
        fit = tc_checks(rep, res, ts, [r1[t] for t in ts], tc1, tc2)
        data[res] = dict(rs=rs, dw_nm=dw, tc1=fit[0], tc2=fit[1])
    if mim:
        (c_lo, c_typ, c_hi), tc1, tc2 = MIM_ROW
        side = 20.0
        log = ngspice(ng, render(MIM_DECK, work, "mim", MODELS=models, W=side, L=side, TEMPS=temps),
                      cwd=work, spiceinit=spiceinit)
        rows = [(float(t), float(c)) for t, c in re.findall(r"^RESULT_C (\S+) (\S+)", log, re.M)]
        ts = [r[0] for r in rows]; cs = [r[1] for r in rows]
        cmima = cs[ts.index(27.0)] / (side * side) * 1e15   # fF/um^2
        rep.check("cap_cmim CMIMA (A.k)", "published", cmima, c_lo, c_hi, "fF/um2", 1, "(typ %g)" % c_typ)
        fit = tc_checks(rep, "cap_cmim", ts, cs, tc1, tc2)
        data["cap_cmim"] = dict(cmima=cmima, tc1=fit[0], tc2=fit[1])
    return data


# Measured silicon vs temperature ([G2] only). IHP-Open-PDK ships IC-CAP
# measurements of the LV MOS at 233, 300, 343 and 398 K
# (ihp-sg13g2/libs.doc/meas/MOS, W/L = 10/0.13 um, one die). That die sits
# about 8 % (n) and 10 % (p) below the spec's typical Idsat, so absolute
# values are printed for information only. What is checked is the
# temperature behaviour: each quantity's shift from its 300 K value,
# model vs measured, at Vb = 0.
#   Idsat (|Vgs| = |Vds| = 1.2 V): ratio to 300 K, within 2 %
#   log10 Ioff (Vgs = 0, |Vds| = 1.2 V, drain current): shift, within 0.2 dec
#   Vt lin / sat (constant current 100 nA * W/L at |Vds| = 0.05 / 1.2 V):
#       shift, within 10 mV
# Tolerances were fixed before the first comparison.
MEAS_DIR = "ihp-sg13g2/libs.doc/meas/MOS"
MEAS_FILES = {
    1: "SG13_nmosXm1Y3/SG13_nmos~W10u0_L0u13_S540_2~dc_idvg~%dK.mdm",
    -1: "SG13_pmosXm1Y3/SG13_pmos~W10u0_L0u13_S548_2~dc_idvg~%dK.mdm",
}
MEAS_TEMPS_K = (233, 300, 343, 398)
MEAS_TOL = dict(idsat=0.02, ioff=0.2, vtlin=0.010, vtsat=0.010)
MEAS_KNOWN = {
    (1, "idsat", 233): "at 233 K the model's Idsat rises 5.5 % over 300 K, this die's 8.7 %",
    (1, "ioff", 233): "at 233 K the model's Ioff falls 1.56 decades below 300 K (1.53 at v.0.4.0), this die's 1.09",
    (1, "vtsat", 398): "at 398 K the model's Vtsat falls 87 mV below 300 K, this die's 69 mV",
    (-1, "ioff", 233): "at 233 K the model's Ioff falls 1.49 decades below 300 K (1.45 at v.0.4.0), this die's 1.07",
    (-1, "idsat", 398): "at 398 K the model's Idsat falls 4.3 % below 300 K, this die's 6.7 %",
    (-1, "vtlin", 398): "at 398 K the model's Vtlin falls 80 mV below 300 K, this die's 69 mV",
}


def read_mdm(path):
    """IC-CAP .mdm -> {(vb, vd): (vg list, id list)}."""
    out, cur, rows = {}, None, []
    with open(path) as f:
        for line in f:
            s = line.split()
            if not s:
                continue
            if s[0] == "BEGIN_DB":
                cur, rows = {}, []
            elif s[0] == "ICCAP_VAR" and cur is not None:
                cur[s[1]] = float(s[2])
            elif s[0] == "END_DB" and cur is not None:
                out[(cur["vb"], cur["vd"])] = ([r[0] for r in rows], [r[1] for r in rows])
                cur = None
            elif cur is not None and s[0][0] in "-+0123456789.":
                try:
                    rows.append((float(s[0]), float(s[1])))
                except ValueError:
                    pass
    return out


def _device_terms(vg, i, pol):
    pts = sorted(zip((pol * v for v in vg), (abs(x) for x in i)))
    return [p[0] for p in pts], [p[1] for p in pts]


def _quantities(lin, sat, w, icc):
    return dict(idsat=at(*sat, VDD) / w * 1e6, ioff=math.log10(at(*sat, 0.0) / w),
                vtlin=vt_cc(*lin, icc), vtsat=vt_cc(*sat, icc))


def measured_checks(rep, ng, work, models, spiceinit, src):
    w, l = 10.0, 0.13
    icc = 100e-9 * w / l
    header = '.lib "%s/cornerMOSlv.lib" mos_tt' % models
    data = {}
    for pol, pattern in MEAS_FILES.items():
        dev = "sg13_lv_nmos" if pol > 0 else "sg13_lv_pmos"
        meas, sim = {}, {}
        for tk in MEAS_TEMPS_K:
            db = read_mdm(os.path.join(src, MEAS_DIR, pattern % tk))
            pick = lambda vd: next(v for k, v in db.items() if k[0] == 0 and abs(abs(k[1]) - vd) < 1e-6)  # noqa: E731
            meas[tk] = _quantities(_device_terms(*pick(0.05), pol), _device_terms(*pick(1.2), pol), w, icc)
            sw = mos_sweeps(ng, work, "meas_%s_%d" % (dev, tk), header,
                            "X1 d g s 0 %s w=%gu l=%gu ng=1" % (dev, w, l), pol, VDD, 0.05, None, VDD,
                            tk - 273.15, vstep=0.002, spiceinit=spiceinit, last="vg_sat")
            sim[tk] = _quantities(sw["vg_lin"], sw["vg_sat"], w, icc)
        data[dev] = dict(measured=meas, model=sim)
        m0, s0 = meas[300], sim[300]
        rep.info("%s 300 K Idsat" % dev, s0["idsat"], "uA/um", 1, "(this die %.1f)" % m0["idsat"])
        for tk in (233, 343, 398):
            for q, unit, scale in (("idsat", "x 300K", 1), ("ioff", "dec", 1),
                                   ("vtlin", "mV", 1000), ("vtsat", "mV", 1000)):
                if q == "idsat":
                    mv, sv = meas[tk][q] / m0[q], sim[tk][q] / s0[q]
                    lo, hi = mv * (1 - MEAS_TOL[q]), mv * (1 + MEAS_TOL[q])
                else:
                    mv, sv = meas[tk][q] - m0[q], sim[tk][q] - s0[q]
                    lo, hi = mv - MEAS_TOL[q], mv + MEAS_TOL[q]
                name = "%s %s %d K vs 300 K" % (dev, q, tk)
                if (pol, q, tk) in MEAS_KNOWN:
                    rep.known(name, sv, lo, hi, unit, scale, MEAS_KNOWN[(pol, q, tk)])
                else:
                    rep.check(name, "measured", sv, lo, hi, unit, scale)
    return data


HBT_DECK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decks", "ihp_hbt.sp")


def mos_checks(rep, ng, work, models, spiceinit, cls, rows):
    c = CLASSES[cls]
    header = '.lib "%s/%s" mos_tt' % (models, c["lib"])
    vdd, vt_vds = c["vdd"], c["vt_vds"]
    sweeps, data = {}, {}
    for name, pol, w, l, qty, lo, typ, hi in rows:
        key = (pol, w, l)
        if key not in sweeps:
            dev = c["n"] if pol > 0 else c["p"]
            inst = "X1 d g s 0 %s w=%gu l=%gu ng=1" % (dev, w, l)
            tag = cls + ("n" if pol > 0 else "p") + ("_%g_%g" % (w, l)).replace(".", "p")
            # vg_lin at the Vt bias (A.a1/a2), vg_aux at 0.1 V (A.d, A.e),
            # vg_sat at VDD (A.b, A.c, A.d)
            sweeps[key] = mos_sweeps(ng, work, tag, header, inst, pol, vdd, vt_vds, 0.1, vdd,
                                     TEMP, vstep=0.002, spiceinit=spiceinit, last="vg_sat")
        sw, wl = sweeps[key], w / l
        if qty == "vt":
            v, unit = vt_max_gm(*sw["vg_lin"], vt_vds), "V"
        elif qty == "idsat":
            v, unit = at(*sw["vg_sat"], vdd) / w * 1e6, "uA/um"
        elif qty == "ioff":
            v, unit = math.log10(at(*sw["vg_sat"], 0.0) / w), "log A/um"
        elif qty == "dibl":
            i = c["jdibl"][pol] * wl
            v, unit = 1000 * (vt_cc(*sw["vg_aux"], i) - vt_cc(*sw["vg_sat"], i)) / (vdd - 0.1), "mV/V"
        else:  # ss
            i1, i2 = JSS_SS[pol]
            v, unit = 1000 * (vt_cc(*sw["vg_aux"], i2 * wl) - vt_cc(*sw["vg_aux"], i1 * wl)), "mV/dec"
        data[name] = v
        rep.check("%s %g/%g" % (name, w, l), "published", v, -99 if lo is None else lo, hi, unit, 1,
                  "(typ %g)" % typ)
    return data


def corner_checks(rep, ng, work, models, spiceinit, cls, rows):
    c = CLASSES[cls]
    byname = {r[0]: r for r in rows}
    vdd, vt_vds = c["vdd"], c["vt_vds"]
    data = {}
    for pol, (vt_row, id_row) in CORNER_ROWS[cls].items():
        _, _, w, l, _, vt_lo, _, vt_hi = byname[vt_row]
        _, _, _, _, _, id_lo, _, id_hi = byname[id_row]
        dev = c["n"] if pol > 0 else c["p"]
        vals = {}
        for corner in ("mos_ss", "mos_sf", "mos_tt", "mos_fs", "mos_ff"):
            sw = mos_sweeps(ng, work, "%s_%s_%s" % (cls, dev, corner), '.lib "%s/%s" %s' % (models, c["lib"], corner),
                            "X1 d g s 0 %s w=%gu l=%gu ng=1" % (dev, w, l), pol, vdd, vt_vds, None, vdd,
                            TEMP, vstep=0.002, spiceinit=spiceinit, last="vg_sat")
            vals[corner] = (vt_max_gm(*sw["vg_lin"], vt_vds), at(*sw["vg_sat"], vdd) / w * 1e6)
        data[dev] = vals
        t = CORNER_TOL
        for corner, vt_lim, id_lim in (("mos_ss", vt_hi, id_lo), ("mos_ff", vt_lo, id_hi)):
            vt, idsat = vals[corner]
            rep.check("%s %s Vt at limit" % (vt_row, corner), "published", vt, vt_lim - t["vt"], vt_lim + t["vt"], "V", 1,
                      "(spec limit %g)" % vt_lim)
            name, lo, hi = "%s %s Idsat at limit" % (id_row, corner), id_lim * (1 - t["idsat"]), id_lim * (1 + t["idsat"])
            if (id_row, corner) in CORNER_KNOWN:
                rep.known(name, idsat, lo, hi, "uA/um", 1, CORNER_KNOWN[(id_row, corner)])
            else:
                rep.check(name, "published", idsat, lo, hi, "uA/um", 1, "(spec limit %g)" % id_lim)
        fast, slow = ("mos_fs", "mos_sf") if pol > 0 else ("mos_sf", "mos_fs")
        order = [vals[k][1] for k in ("mos_ss", slow, "mos_tt", fast, "mos_ff")]
        rep.check("%s corner order ss<%s<tt<%s<ff" % (dev, slow[4:], fast[4:]), "derived",
                  float(all(a < b for a, b in zip(order, order[1:]))), 1, 1, "", 1)
    return data


def hbt_peak(dev, sweep, values):
    """Return the peak gain of a complete VBE sweep with lower gain at both endpoints."""
    if len(values) != len(sweep) or len(values) < 3:
        raise SystemExit(f"{dev}: cannot establish a peak from {len(values)} of {len(sweep)} VBE points")
    if not all(math.isfinite(value) for value in values):
        raise SystemExit(f"{dev}: non-finite gain in the VBE sweep")
    peak = max(values)
    if peak in (values[0], values[-1]):
        raise SystemExit(f"{dev}: maximum gain at an endpoint of the VBE sweep {sweep[0]:g}..{sweep[-1]:g} V")
    return peak


def hbt_checks(rep, ng, work, models, spiceinit):
    units = dict(beta=("", 1), ic07=("uA", 1e6), ft=("GHz", 1e-9), fmax=("GHz", 1e-9))
    data = {}
    for dev, t in HBT_TYPES.items():
        deck = render(HBT_DECK, work, "hbt_" + dev, MODELS=models, TEMP=TEMP, DEV=dev, GEOM=t["geom"],
                      SWEEP=" ".join("%g" % v for v in t["sweep"]))
        log = ngspice(ng, deck, cwd=work, spiceinit=spiceinit)
        r = results(log)
        ac = [(float(vbe), float(h21), float(u))
              for vbe, h21, u in re.findall(r"^RESULT_AC (\S+) (\S+) (\S+)", log, re.M)]
        biases = [vbe for vbe, _, _ in ac]
        if biases != t["sweep"]:
            raise SystemExit(f"{dev}: expected VBE sweep {t['sweep']}, received {biases}")
        vals = dict(beta=abs(r["ic07"] / r["ib07"]), ic07=abs(r["ic07"]),
                    ft=hbt_peak(f"{dev} fT", biases, [h21 for _, h21, _ in ac]) * 40e9,
                    fmax=math.sqrt(hbt_peak(f"{dev} fmax", biases, [u for _, _, u in ac])) * 40e9)
        for name, qty, lo, typ, hi in t["rows"]:
            u, s = units[qty]
            hi = float("inf") if hi is None else hi
            value = vals[qty]
            # The pinned fmax is recorded to the nearest 0.1 GHz.
            if name == "NPN13G2V_FMAX" and value < lo and abs(value - 267.5e9) <= 0.05e9:
                rep.known(name, value, lo, hi, u, s,
                          "model peak fmax is under the spec minimum (267.5 vs 280 GHz at VBE = 0.825 V, "
                          "VCE = 1.2 V, the same at v0.3.0 and v.0.4.0); fT of the same sweep is inside "
                          "(105 vs at least 90 GHz)")
            else:
                rep.check(name, "published", value, lo, hi, u, s, "(typ %g %s)" % (typ * s, u))
        slope = (abs(r["ic_va_hi"]) - abs(r["ic_va_lo"])) / 0.4
        if slope == 0:
            vals["va"] = None
            note = "(undefined: zero slope of Ic from VCE = 0.7 to 1.1 V)"
        else:
            vals["va"] = abs(r["ic_va"]) / slope - 0.9
            note = "(target %g V, no window; A.o, not checked)" % t["va"]
        rep.info("%s_VA" % dev.upper(), vals["va"], "V", 1, note)
        data[dev] = vals
        if dev == "npn13G2":
            # Preserve the original results.hbt fields alongside the per-device results.
            data.update(beta=vals["beta"], ic07=vals["ic07"], ft=vals["ft"])
    return data


# ---------------------------------------------------------------------------
# Mismatch (Monte Carlo) and noise: see the module docstring.
MISMATCH_DECK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ngspice", "ihp", "mismatch.sp.in")
NOISE_DECK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ngspice", "ihp", "noise.sp.in")
# The matching bias of [G2] Attachment A.am ("VDS=0.1 V; ID=2 uA W/L", p. 24
# of the pinned Rev. 1.2 specification), in device-terms magnitude. A.am
# states one condition for all four MOS devices, so this is class-independent;
# the decks multiply it by the polarity. It is not the A.a1/A.a2
# threshold-extraction bias, which stays class-specific
# (CLASSES[cls]["vt_vds"]: 0.05 V LV, 0.1 V HV).
MM_VDS = 0.1
# The checks run over (class, polarity): +1 nFET, -1 pFET. The subcircuit and
# the PSP card of a pair come from CLASSES[cls]["n"/"p"], so the four devices
# are sg13_{lv,hv}_{n,p}mos; the supply and the report tag of a pair come from
# CLASSES[cls]["vdd"] and cls.upper(). Every bias below is a device-terms
# magnitude; the decks take it multiplied by the polarity, as
# sanity/decks/mos_iv.sp does.
MM_POLS = (1, -1)
MM_AREAS = [(2.0, 2.0, 11), (4.0, 4.0, 12), (8.0, 8.0, 13)]   # (W, L um, seed); W*L = 4, 16, 64 um^2
MM_N = 200            # pairs per area; 2N single devices
# Noise bias: 10/10 um, strong inversion, saturation. |Vgs| is about 0.5 V (LV)
# or 0.8 V (HV) above the device's own 10/10 um |Vt| typical from the
# specification (MOS_ROWS VTN10x10 0.20, VTP10x10 0.36; HV_ROWS VTNHV10x10
# 0.69, VTPHV10x10 0.70). 10/L_min is information only, L_min being each
# device's own spec test structure (0.13 um both LV, 0.45 um HV nMOS, 0.40 um
# HV pMOS -- the HV pMOS rows are measured at 0.40, not 0.45).
NOISE_BIAS = {
    ("lv", 1): dict(W=10, L=10, VG=0.7, VD=1.2),
    ("lv", -1): dict(W=10, L=10, VG=0.86, VD=1.2),
    ("hv", 1): dict(W=10, L=10, VG=1.5, VD=3.3),
    ("hv", -1): dict(W=10, L=10, VG=1.5, VD=3.3),
}
NOISE_BIAS_SHORT = {
    ("lv", 1): dict(W=10, L=0.13, VG=0.7, VD=1.2),
    ("lv", -1): dict(W=10, L=0.13, VG=0.86, VD=1.2),
    ("hv", 1): dict(W=10, L=0.45, VG=1.5, VD=3.3),
    ("hv", -1): dict(W=10, L=0.40, VG=1.5, VD=3.3),
}
# Long-channel theory (van der Ziel; Tsividis, "Operation and Modeling of the MOS
# Transistor"): gamma = 2/3 in strong-inversion saturation, rising to 1 as Vds -> 0.
# The bound is on the fnto-normalised gamma; see the module docstring.
GAMMA_LONG = (2.0 / 3.0, 1.0)
# A conductor in equilibrium has S_id = 4kT*gds exactly; 2 % allows for the 1 mV
# finite-difference gds. Normalised by fnto as well, for the same reason.
NYQUIST = (0.98, 1.02)
# Keyed by (class, polarity): each device's residual is its own.
NYQUIST_KNOWN = {
    ("lv", 1): "the PSP 103 channel thermal source at Vds = 0 is 2.6 % above 4kT*gds at LV nMOS "
               "10/10 um (HV nMOS 10/10 um: 0.9 %); the cause was not traced",
}
FLICKER_SLOPE_TOL = 0.01       # the term is f^-efo; the allowance is numerical
NOISE_SCAN_MODELS = 10         # PSP cards in sg13g2_moslv_parm.lib (6) and sg13g2_moshv_parm.lib (4)
NOISE_KEYS = ("fnto", "nfalw", "nfblw", "nfclw", "efo")
MM_GAPS = [
    "Pelgrom coefficients AVT, ABeta of the MOS devices: neither process specification publishes a value "
    "([G2] A.am defines the matching coefficient, no table row carries it; [C5L] has no MOS matching row); "
    "the model's own delvto_mm / factuo_mm are used as a floor and as the expectation, never as a published value",
    "flicker-noise level of the MOS devices: no published value; the model's level is printed as information only",
    "published thermal-noise gamma: none; only the long-channel theory range is used",
    "published mismatch coefficients of the passives and the HBT: none ([G2] A.al defines an HBT matching coefficient "
    "but no row carries a value, and neither specification has a resistor, capacitor or varactor matching row), so "
    "every passive and HBT check uses the model files' own terms as its expectation",
    "SG13G2 HBT noise: no published value; not exercised (its mismatch is checked)",
    "HBT Early voltage VA (npn13G2, npn13G2l, npn13G2v): [G2] gives a target only (150 V), no MIN-MAX window "
    "and no extraction formula; printed as information, not checked",
    "MoM capacitors cap_cmomi / cap_cmomf (SG13CMOS5L; SG13G2 from v.0.4.0): no mismatch model (SG13CMOS5L "
    "cornerCAP.lib 29-37; SG13G2 v.0.4.0 capacitors_mod_mismatch.lib 20-36); zero spread checked",
    "cap_rfcmim (SG13G2): carries cap_cmim's term (capacitors_mod_mismatch.lib 115-116 at v0.3.0, 134-135 at "
    "v.0.4.0); not exercised",
    "npn13G2_5t, npn13G2l, npn13G2l_5t, npn13G2v, npn13G2v_5t (SG13G2): carry npn13G2's statistical terms (its area "
    "term at v0.3.0, its ten parameter terms at v.0.4.0; checked identical); their mismatch is not exercised",
    "process spread (*_stat.lib and the *_stat library sections): not exercised",
    "excess thermal noise: fntexcl = 0 in every PSP card, so no length-dependent excess is modelled",
]


def _mm_param(models, lib, name):
    """Value of '.param <name> = <number>' in a model file of the pinned tree."""
    with open(os.path.join(models, lib)) as f:
        m = re.search(r"(?im)^\.param\s+%s\s*=\s*([-0-9.e+]+)" % re.escape(name), f.read())
    return float(m.group(1))


def _mm_ok_default(models, lib):
    with open(os.path.join(models, lib)) as f:
        return int(re.search(r"mm_ok=(\d)", f.read()).group(1))


def _mm_dev(cls, pol):
    """Mismatch subcircuit of one (class, polarity): sg13_{lv,hv}_{n,p}mos."""
    return CLASSES[cls]["n" if pol > 0 else "p"]


def _mm_prefix(cls, pol):
    """Mismatch .param prefix in sg13g2_mos<cls>_mismatch.lib."""
    return "sg13g2_%s_%smos" % (cls, "n" if pol > 0 else "p")


def _mm_card(cls, pol):
    """PSP card of one (class, polarity) in sg13g2_mos<cls>_parm.lib."""
    return _mm_prefix(cls, pol) + "_psp"


def _mm_tag(cls, pol):
    """Report tag of one (class, polarity): "LV nMOS", "HV pMOS", ..."""
    return "%s %sMOS" % (cls.upper(), "n" if pol > 0 else "p")


def _mm_key(cls, pol):
    """Short key for deck file names and result keys: lvn, lvp, hvn, hvp."""
    return "%s%s" % (cls, "n" if pol > 0 else "p")


def _mismatch_run(ng, work, models, spiceinit, pdk, cls, pol, name, w, l, n, mm, seed, m=1):
    deck = render(MISMATCH_DECK, work, name, PDK=pdk, CLASS=cls.upper(), DECK=name + ".sp", MODELS_DIR=models,
                  NGSPICE=ng, LIBTAG=cls, DEV=_mm_dev(cls, pol), POL=pol, VDD=pol * CLASSES[cls]["vdd"],
                  MMVDS=MM_VDS, VGSTEP=pol * 0.002, W=w, L=l, M=m, N=n, MM=mm, SEED=seed)
    return results(ngspice(ng, deck, cwd=work, spiceinit=spiceinit))


def _noise_run(ng, work, models, spiceinit, pdk, cls, pol, name, bias):
    vg = pol * bias["VG"]
    deck = render(NOISE_DECK, work, name, PDK=pdk, CLASS=cls.upper(), DECK=name + ".sp", MODELS_DIR=models,
                  NGSPICE=ng, LIBTAG=cls, DEV=_mm_dev(cls, pol), POL=pol, W=bias["W"], L=bias["L"],
                  VG=vg, VD=pol * bias["VD"], VGLO=vg - 0.002, VGHI=vg + 0.002)
    return results(ngspice(ng, deck, cwd=work, spiceinit=spiceinit))


def noise_scan(models):
    """PSP cards in sg13g2_mos{lv,hv}_parm.lib: (count, cards missing any of
    NOISE_KEYS, cards with nfalw = 0)."""
    n = missing = zero = 0
    for lib in ("sg13g2_moslv_parm.lib", "sg13g2_moshv_parm.lib"):
        with open(os.path.join(models, lib)) as f:
            text = f.read().replace("\n+", " ")
        for blk in re.split(r"(?im)^\.model\s+", text)[1:]:
            if not re.match(r"\S+\s+psp", blk, re.I):
                continue
            n += 1
            vals = {k: re.search(r"(?i)(?<![a-z0-9_])%s\s*=\s*(\S+)" % k, blk) for k in NOISE_KEYS}
            missing += any(v is None for v in vals.values())
            zero += bool(vals["nfalw"]) and float(vals["nfalw"].group(1)) == 0
    return n, missing, zero


def mismatch_checks(rep, ng, work, models, spiceinit, pdk, cls, pol):
    n = MM_N
    dev, dtag, key = _mm_dev(cls, pol), _mm_tag(cls, pol), _mm_key(cls, pol)
    p = _mm_prefix(cls, pol)
    lib = "sg13g2_mos%s_mismatch.lib" % cls
    avt = _mm_param(models, lib, p + "_delvto_mm") * 1e3      # mV um
    abeta = _mm_param(models, lib, p + "_factuo_mm") * 100    # % um
    dw = _mm_param(models, lib, p + "_dw_mm") * 1e6           # um
    dl = _mm_param(models, lib, p + "_dl_mm") * 1e6
    print("\n%s %s %s mismatch (Monte Carlo, mos_tt_mismatch, mm_ok = 1), %d pairs per area; model: "
          "delvto_mm %.3g mV um, factuo_mm %.3g %%um, dw %.0f nm, dl %.0f nm\n"
          % (pdk, dtag, dev, n, avt, abeta, dw * 1e3, dl * 1e3))
    data = {}
    t_s, t_d = mc_tol(2 * n), mc_tol(n)
    for w, l, seed in MM_AREAS:
        tag = "%s %g/%g" % (dtag, w, l)
        r = _mismatch_run(ng, work, models, spiceinit, pdk, cls, pol,
                          "mm_%s_%g_%g" % (key, w, l), w, l, n, 1, seed)
        data["mismatch " + tag] = r
        area = w * l
        rep.check("AVT(Vt)*sqrt(A) >= delvto_mm %s" % tag, "bound", r["avt_mVum"], avt * (1 - t_s), 1e9, "mV um", 1,
                  "(model %.3g mV um; measured/model %.2f)" % (avt, r["avt_mVum"] / avt))
        rep.check("sigma(dVt)/sigma(Vt) %s" % tag, "derived", r["sigma_dvt_V"] / r["sigma_vt_V"],
                  math.sqrt(2) * (1 - t_s - t_d), math.sqrt(2) * (1 + t_s + t_d), "", 1, "(independent devices: sqrt 2)")
        # beta ~ W/L: relative variance = factuo term + (dw/W)^2 + (dl/L)^2
        exp = math.sqrt((abeta / 100) ** 2 / area + (dw / w) ** 2 + (dl / l) ** 2)
        rep.check("sigma(beta) %s" % tag, "derived", r["sigma_beta_rel"], exp * (1 - t_s), exp * (1 + t_s), "%", 100,
                  "(sqrt((factuo_mm)^2/A + (dw/W)^2 + (dl/L)^2) = %.3g %%, +-%.0f %%)" % (exp * 100, 100 * t_s))
    area_scaling(rep, [("%s %g/%g" % (dtag, w, l), data["mismatch %s %g/%g" % (dtag, w, l)]["avt_mVum"])
                       for w, l, _ in MM_AREAS], t_s, "AVT(Vt)*sqrt(A) area scaling %s", "mV um")
    off = _mismatch_run(ng, work, models, spiceinit, pdk, cls, pol, "mm_off_" + key, 4, 4, 3, 0, 1)
    rep.check("mismatch off (mm_ok = 0) %s: sigma(Vt)" % dtag, "derived", off["sigma_vt_V"], 0, 1e-6, "V", 1,
              "(numerical floor)")
    rep.check("mismatch off (mm_ok = 0) %s: sigma(dVt)" % dtag, "derived", off["sigma_dvt_V"], 0, 1e-9, "V", 1)
    a = _mismatch_run(ng, work, models, spiceinit, pdk, cls, pol, "mm_rep1_" + key, 4, 4, 3, 1, 5)
    b = _mismatch_run(ng, work, models, spiceinit, pdk, cls, pol, "mm_rep2_" + key, 4, 4, 3, 1, 5)
    same_seed(rep, "same seed, same result %s" % dtag, a, b, ("sigma_vt_V", "sigma_dvt_V"))
    return data


def noise_checks(rep, ng, work, models, spiceinit, pdk, cls, pol):
    dev, dtag, key = _mm_dev(cls, pol), _mm_tag(cls, pol), _mm_key(cls, pol)
    bias = NOISE_BIAS[(cls, pol)]
    parm, card = "sg13g2_mos%s_parm.lib" % cls, _mm_card(cls, pol)
    efo = _mm_param_model(models, parm, card, "efo")
    # PSP 103's channel thermal source is S_idid = FNTO * 4kT * mid * MULT *
    # (1 - c_igid^2) (PSP103_macrodefs.include nt = FNT_i * 4 * KBOL * TKD;
    # PSP103_module.include sqid = sqrt(nt * mid) and the "idid" white_noise),
    # so both the thermal gamma and the Nyquist ratio this deck derives from it
    # are exactly proportional to the card's FNTO, the "Thermal noise
    # coefficient". The long-channel bound is therefore taken on the
    # fnto-normalised value, with the raw model level reported alongside. It is
    # a no-op for the three cards with fnto = 1.0.
    fnto = _mm_param_model(models, parm, card, "fnto")
    print("\n%s %s %s noise, %g/%g um, Vg %g V, Vd %g V (ngspice .noise, 27 C); card %s: "
          "fnto %g (%s), efo %g\n"
          % (pdk, dtag, dev, bias["W"], bias["L"], pol * bias["VG"], pol * bias["VD"], card,
             fnto, parm, efo))
    r = _noise_run(ng, work, models, spiceinit, pdk, cls, pol, "noise_" + key, bias)
    data = {"noise " + key: r}
    rep.info("%s thermal gamma, raw" % dtag, r["gamma_thermal"], "", 1,
             "(model level, not normalised; card fnto %g)" % fnto)
    rep.info("%s Nyquist ratio, raw" % dtag, r["nyquist_ratio"], "", 1,
             "(model level, not normalised; card fnto %g)" % fnto)
    lo, hi = GAMMA_LONG
    rep.check("%s thermal gamma/fnto (4kT*gamma*gm) 2/3..1" % dtag, "derived",
              r["gamma_thermal"] / fnto, lo, hi, "", 1,
              "(long-channel theory; fnto %g, %s)" % (fnto, parm))
    lo, hi = NYQUIST
    name = "%s Nyquist S_id/(fnto*4kT*gds) at Vds=0" % dtag
    if (cls, pol) in NYQUIST_KNOWN:
        rep.known(name, r["nyquist_ratio"] / fnto, lo, hi, "", 1, NYQUIST_KNOWN[(cls, pol)])
    else:
        rep.check(name, "derived", r["nyquist_ratio"] / fnto, lo, hi, "", 1, "(fnto %g)" % fnto)
    rep.check("%s flicker slope 1..100 Hz = -efo" % dtag, "derived", r["flicker_slope"],
              -efo - FLICKER_SLOPE_TOL, -efo + FLICKER_SLOPE_TOL, "", 1, "(model efo %.3g)" % efo)
    rep.info("%s flicker level at 1 Hz (input, V^2/Hz)" % dtag, r["sv_flicker_1Hz_V2"], "V2/Hz", 1,
             "(no published value: gap)")
    sb = NOISE_BIAS_SHORT[(cls, pol)]
    short = _noise_run(ng, work, models, spiceinit, pdk, cls, pol, "noise_short_" + key, sb)
    data["noise short " + key] = short
    rep.info("%s thermal gamma/fnto %g/%g" % (dtag, sb["W"], sb["L"]), short["gamma_thermal"] / fnto, "", 1,
             "(information; no long-channel claim; card fnto %g)" % fnto)
    return data


def _mm_param_model(models, lib, model, key):
    """Value of a PSP card parameter in a pinned parm library."""
    with open(os.path.join(models, lib)) as f:
        text = f.read().replace("\n+", " ")
    blk = re.split(r"(?im)^\.model\s+", text)
    blk = next(b for b in blk[1:] if b.split()[0] == model)
    return float(re.search(r"(?i)(?<![a-z0-9_])%s\s*=\s*([-0-9.e+]+)" % key, blk).group(1))


def mismatch_and_noise(rep, ng, work, models, spiceinit, pdk):
    data = {}
    mm_def = _mm_ok_default(models, "sg13g2_moslv_mod_mismatch.lib")
    rep.info("mm_ok default in sg13g2_mos{lv,hv}_mod_mismatch.lib", mm_def, "", 1, "(decks pass mm_ok explicitly)")
    for cls in ("lv", "hv"):
        for pol in MM_POLS:
            key = _mm_key(cls, pol)
            data["mismatch_" + key] = mismatch_checks(rep, ng, work, models, spiceinit, pdk, cls, pol)
            data["noise_" + key] = noise_checks(rep, ng, work, models, spiceinit, pdk, cls, pol)
    nm, miss, zero = noise_scan(models)
    rep.check("noise scan: PSP cards in sg13g2_mos{lv,hv}_parm.lib", "derived", float(nm), NOISE_SCAN_MODELS,
              NOISE_SCAN_MODELS, "", 1)
    rep.check("noise scan: cards missing fnto/nfalw/nfblw/nfclw/efo", "derived", float(miss), 0, 0, "", 1,
              "(%d cards)" % nm)
    rep.check("noise scan: cards with nfalw = 0", "bound", float(zero), 0, 0, "", 1)
    return data


# ---------------------------------------------------------------------------
# Passives and the HBT: mismatch (Monte Carlo). See the module docstring.
_DECKS = os.path.dirname(os.path.abspath(__file__))
RES_MM_DECK = os.path.join(_DECKS, "decks", "ihp_res_mm.sp")
MIM_MM_DECK = os.path.join(_DECKS, "decks", "ihp_mim_mm.sp")
VAR_MM_DECK = os.path.join(_DECKS, "decks", "ihp_varicap_mm.sp")
MOSCAP_MM_DECK = os.path.join(_DECKS, "decks", "ihp_moscap_mm.sp")
HBT_MM_DECK = os.path.join(_DECKS, "decks", "ihp_hbt_mm.sp")
MOM_MM_DECK = os.path.join(_DECKS, "decks", "ihp_mom_mm.sp")
PM_N = 200                # samples per device and geometry (the mismatch-on runs)
PM_OFF_N = 3              # samples of the mismatch-off controls
PM_ZERO = 1e-9            # standard-deviation floor with the draws off (measured below 1e-11)
# |ln(X/X_typ)| window with the draws off: solver noise at reltol 1e-6 and the six digits of X_typ
PM_NOMINAL = 1e-5
# Resistor geometries (W um, L um, m): a is the A.i stripe, b a hundredth of
# its area, m the a geometry with four stripes in parallel.
RES_MM_GEOM = dict(a=(10.0, 100.0, 1), b=(5.0, 20.0, 1), m=(10.0, 100.0, 4))
RES_MM_SEED = 21
MIM_MM = dict(a=20.0, b=10.0)      # MIM square side, um (a is the A.k structure)
MIM_MM_SEED = 22
# Varactor: w, l (um), Nx of the multiplicity instance, V on gate 1 (accumulation), and the
# +-sens of the two sensitivities dlnC/dlnw, dlnC/dlnl.
VAR_MM = dict(w=3.0, l=0.6, nx=4, vbias=2.0, sens=0.01)
VAR_MM_SEED = 23
# MOS capacitors: square sides a, b (um), m of the a geometry, the gate voltage vn (n) and vp (p)
# on the steep part of the inversion edge, and +-dv for the curve's slope there.
MOSCAP_MM = dict(a=10.0, b=5.0, m=4, vn=0.22, vp=-0.37, dv=0.005)
MOSCAP_MM_SEED = 24
MOSCAP_MM_INST = ("na", "nb", "nm", "pa", "pb", "pm")
MOSCAP_MM_GEOM = dict(a=(MOSCAP_MM["a"], MOSCAP_MM["a"], 1), b=(MOSCAP_MM["b"], MOSCAP_MM["b"], 1),
                      m=(MOSCAP_MM["a"], MOSCAP_MM["a"], MOSCAP_MM["m"]))
HBT_MM = dict(nx=4)                # the second instance has Nx emitters
HBT_MM_SEED = 25
MOM_MM_SEED = 26
# sigma(ln beta) of the HBT under the v0.3.0 area term: 1 % of the Ic spread. The area term scales
# Ic and Ib alike; what is left is the emitter resistance's IR drop.
HBT_MM_BETA_MAX = 1e-3
# The v.0.4.0 mismatch terms of npn13G2: <p>_mm = agauss(1, <p>_var_mm, s), entering the VBIC
# card as <p>_fac_mm = 1 + mm_ok*(<p>_mm - 1)/sqrt(m*Nx). HBT_MM_TERMS is the audited list;
# HBT_MM_UNUSED are drawn but multiplied into no card parameter. The expectation for a current is
# each term's variation, scaled 1/sqrt(m*Nx), times the sensitivity of ln(current) to the card
# parameter, taken from the nominal model with the corner's vbic_<p> multiplier at 1 +- HBT_MM_SENS.
HBT_MM_TERMS = ("is", "ibei", "iben", "cje", "cjc", "cjcp", "re", "rcx", "rbx", "tf")
HBT_MM_UNUSED = ("iben",)
HBT_MM_SENS = 0.01
# The audit, per PDK and release: every *_mismatch.lib of the models directory with the number of
# statistical terms in each (the MOS libraries included, those mismatch_checks above uses), and the
# regular model libraries in which the release keeps mismatch terms. SG13G2 is audited at both
# releases its checks run at: v0.3.0, the checked-in pin, and v.0.4.0, the candidate lock
# assignments. They differ in their *_mismatch.lib set, by which mm_lib_scan tells them apart.
MM_LIBS = {
    "ihp-sg13g2": {
        "v0.3.0": {
            "capacitors_mod_mismatch.lib": 2, "resistors_mod_mismatch.lib": 9,
            "sg13g2_hbt_mod_mismatch.lib": 6, "sg13g2_svaricaphv_mod_mismatch.lib": 4,
            "sg13g2_moshv_mismatch.lib": 0, "sg13g2_moshv_mod_mismatch.lib": 48,
            "sg13g2_moslv_mismatch.lib": 0, "sg13g2_moslv_mod_mismatch.lib": 48,
        },
        "v.0.4.0": {
            "capacitors_mod_mismatch.lib": 2, "sg13g2_moscap_mismatch.lib": 0,
            "sg13g2_moscap_mod_mismatch.lib": 8, "sg13g2_svaricaphv_mod_mismatch.lib": 4,
            "sg13g2_moshv_mismatch.lib": 0, "sg13g2_moshv_mod_mismatch.lib": 48,
            "sg13g2_moslv_mismatch.lib": 0, "sg13g2_moslv_mod_mismatch.lib": 48,
            # three r3_cmc draws per resistor; ten terms per npn wrapper, six wrappers
            "resistors_mod.lib": 9, "sg13g2_hbt_mod.lib": 60,
        },
    },
    "ihp-sg13cmos5l": {
        "dev 8e07a1f1": {
            "resistors_mod_mismatch.lib": 9, "sg13g2_moscap_mismatch.lib": 0,
            "sg13g2_moscap_mod_mismatch.lib": 8, "sg13g2_svaricaphv_mod_mismatch.lib": 4,
            "sg13g2_moshv_mismatch.lib": 0, "sg13g2_moshv_mod_mismatch.lib": 48,
            "sg13g2_moslv_mismatch.lib": 0, "sg13g2_moslv_mod_mismatch.lib": 48,
        },
    },
}


def _text(models, name):
    """A pinned library file (latin-1: IHP's headers carry a few non-ASCII bytes)."""
    with open(os.path.join(models, name), encoding="latin-1") as f:
        return f.read()


def _block(text, start, end):
    """Text from the first match of `start` through the first `end` after it."""
    m = re.search(start, text, re.I | re.M)
    e = re.search(end, text[m.end():], re.I | re.M)
    return text[m.start():m.end() + e.end()]


def _subckt(models, lib, name):
    """One subcircuit of a pinned library: '.subckt <name>' through '.ends'."""
    return _block(_text(models, lib), r"^\.subckt\s+%s\b" % re.escape(name), r"^\.ends\b")


def _lib_section(models, lib, section):
    """One section of a pinned corner library: '.LIB <section>' through '.ENDL'."""
    return _block(_text(models, lib), r"^\.LIB\s+%s[ \t]*$" % re.escape(section), r"^\.ENDL\b")


def _includes(text):
    """The files a block of library text includes, in order."""
    return re.findall(r"(?im)^\s*\.include\s+\"?([^\"\s]+)\"?", text)


def _param_in(text, name):
    """Value of '.param <name> = <number>' in a block of library text."""
    return float(re.search(r"(?im)^[ \t]*\.param\s+%s\s*=\s*([-0-9.eE+]+)" % re.escape(name), text).group(1))


def _num(expr, scope):
    """A card value that is a number, or a parameter name resolved in `scope`."""
    try:
        return float(expr)
    except ValueError:
        return _param_in(scope, expr)


def _card(block_text, key):
    """Raw value of `key = ...` in a model card or instance-line block."""
    return re.search(r"(?i)(?<![a-z0-9_])%s\s*=\s*('[^']*'|\S+)" % key, block_text).group(1)


def _mm_default(block_text):
    """The mm_ok default of a subcircuit block."""
    return int(re.search(r"mm_ok=(\d)", block_text).group(1))


def _agauss(block_text, name):
    """nominal, variation of '<name>=agauss(nominal, variation, ...)' in a block."""
    m = re.search(r"%s\s*=\s*'agauss\((\S+),\s*(\S+)," % re.escape(name), block_text)
    return float(m.group(1)), float(m.group(2))


def _res_mm(models, res):
    """The r3_cmc mismatch coefficients of one resistor in the pinned tree:
    the library its subcircuit lives in (the one cornerRES.lib's
    res_typ_mismatch section includes: resistors_mod_mismatch.lib at v0.3.0
    and in SG13CMOS5L, resistors_mod.lib at v.0.4.0); smm_rsh (%um), smm_w
    and smm_l (um^1.5), xw (um, the card's width offset), dwp (um, what the
    wrapper's weff adds to the drawn width), rzspec (ohm um: rc = rzspec/w
    per end contact), mm_ok (its default) and nsmm_mean (the mean of the
    wrapper's nsmm draw when it is on: 1 for v0.3.0's gauss(1, 1, s), 0 for
    agauss(0, 1, s), which SG13CMOS5L and v.0.4.0 draw)."""
    corner = _lib_section(models, "cornerRES.lib", "res_typ_mismatch")
    lib = _includes(corner)[0]
    sub = _subckt(models, lib, res)
    model = _block(sub, r"^\.model\s+\S+\s+r3_cmc", r"^\.ends")
    weff = _card(sub, "weff")
    m = re.fullmatch(r"w\s*([+-])\s*([0-9.eE+-]+)", weff)
    if m:
        dwp = float(m.group(2)) * 1e6 * (1 if m.group(1) == "+" else -1)
    else:                                   # w + dw_<res>_par, a corner parameter
        dwp = _param_in(corner, weff[1:].strip(" +")) * 1e6
    return dict(lib=lib, smm_rsh=_num(_card(model, "smm_rsh"), corner), smm_w=_num(_card(model, "smm_w"), corner),
                smm_l=_num(_card(model, "smm_l"), corner), xw=float(_card(model, "xw")), dwp=dwp,
                rzspec=float(_card(sub, "rzspec")), mm_ok=_mm_default(sub),
                nsmm_mean=float(re.search(r"nsmm_rsh='\w+\((\S+),", sub).group(1)))


def _res_mm_terms(a, w, l, m):
    """r3_cmc's three relative terms of ln R at W = w, L = l (um), multiplicity m:
    (sigma, s_rsh, s_w, s_l), the quadrature sum being the expected spread."""
    wp, we = w + a["dwp"], w + a["dwp"] + a["xw"]
    s_rsh = 0.01 * a["smm_rsh"] / math.sqrt(m * l * wp)
    s_w = a["smm_w"] / math.sqrt(m * l) / we
    s_l = a["smm_l"] / math.sqrt(m * wp) / l
    return math.sqrt(s_rsh ** 2 + s_w ** 2 + s_l ** 2), s_rsh, s_w, s_l


def _res_mm_shift(a, w, l, m, rtyp):
    """Expected ln(R/R_typ) with nsmm at its mean: the body resistance follows
    the three draws, the two end contacts (rc = rzspec/w each, m in parallel)
    do not."""
    _, s_rsh, s_w, s_l = _res_mm_terms(a, w, l, m)
    mu = a["nsmm_mean"]
    if mu == 0:
        return 0.0
    body = 1.0 - 2.0 * a["rzspec"] / w / (m * rtyp)
    return math.log(body * math.exp(mu * s_rsh) * (1.0 + mu * s_l) / (1.0 + mu * s_w) + 1.0 - body)


def _res_mm_run(ng, work, models, spiceinit, res, name, lib, mm, n, seed, typ):
    g = RES_MM_GEOM
    deck = render(RES_MM_DECK, work, name, MODELS=models, LIB=lib, RES=res, MM=mm, WA=g["a"][0], LA=g["a"][1],
                  WB=g["b"][0], LB=g["b"][1], MA=g["m"][2], N=n, SEED=seed,
                  RTYP_A=typ["a"], RTYP_B=typ["b"], RTYP_M=typ["m"])
    return results(ngspice(ng, deck, cwd=work, spiceinit=spiceinit))


def _constant(rep, name, prod, tol, unit, note):
    """Pelgrom check: every sigma*sqrt(area) in `prod` within `tol` of their mean."""
    mean = sum(prod) / len(prod)
    rep.check(name, "derived", float(all(abs(p - mean) <= tol * mean for p in prod)), 1, 1, unit, 1, note % (
        ", ".join("%.3g" % p for p in prod), 100 * tol))


def resistor_mismatch(rep, ng, work, models, spiceinit, pdk, res):
    a = _res_mm(models, res)
    n, g, t = PM_N, RES_MM_GEOM, mc_tol(PM_N)
    print("\n%s %s mismatch (Monte Carlo, res_typ_mismatch, %s, mm_ok default %d, decks pass mm_ok), %d samples; model: "
          "smm_rsh %.3g %%um, smm_w %.3g, smm_l %.3g um^1.5, xw %.3g um, weff = w %+.3g um; nsmm mean %g\n"
          % (pdk, res, a["lib"], a["mm_ok"], n, a["smm_rsh"], a["smm_w"], a["smm_l"], a["xw"], a["dwp"],
             a["nsmm_mean"]))
    typ = _res_mm_run(ng, work, models, spiceinit, res, "res_mm_typ_" + res, "res_typ", 1, 1, RES_MM_SEED,
                      dict(a=1, b=1, m=1))
    rtyp = {k: typ["r_" + k] for k in "abm"}
    off = _res_mm_run(ng, work, models, spiceinit, res, "res_mm_off_" + res, "res_typ_mismatch", 0, PM_OFF_N,
                      RES_MM_SEED, rtyp)
    r1 = _res_mm_run(ng, work, models, spiceinit, res, "res_mm_1_" + res, "res_typ_mismatch", 1, n, RES_MM_SEED, rtyp)
    r2 = _res_mm_run(ng, work, models, spiceinit, res, "res_mm_2_" + res, "res_typ_mismatch", 1, n, RES_MM_SEED, rtyp)
    data = dict(typ=typ, off=off, mismatch=r1)
    for k, (w, l, m) in g.items():
        exp, s_rsh, s_w, s_l = _res_mm_terms(a, w, l, m)
        data["expected_sigma_" + k] = exp
        rep.check("%s sigma(lnR) %g/%g m=%d vs r3_cmc" % (res, w, l, m), "derived", r1["sigma_" + k],
                  exp * (1 - t), exp * (1 + t), "", 1,
                  "(sqrt(s_rsh^2 + s_w^2 + s_l^2) = %.3g: %.3g, %.3g, %.3g; +-%.0f %%)" % (exp, s_rsh, s_w, s_l, 100 * t))
    _constant(rep, "%s sigma(lnR)*sqrt(m*W*L) a,b,m constant" % res,
              [100 * r1["sigma_" + k] * math.sqrt(m * w * l) for k, (w, l, m) in g.items()], t, "",
              "(%%um: %s, +-%.0f %%)")
    rep.check("%s mismatch off (mm_ok = 0): sigma(lnR)" % res, "derived", max(off["sigma_" + k] for k in "abm"), 0,
              PM_ZERO, "", 1, "(numerical floor)")
    exp = _res_mm_shift(a, *g["a"], rtyp["a"])
    rep.check("%s mismatch off: lnR shift = r3_cmc nsmm mean" % res, "derived", off["shift_a"], exp - PM_NOMINAL,
              exp + PM_NOMINAL, "", 1, "(%.3g at 10/100)" % exp)
    if exp != 0:
        rep.known("%s mismatch off (mm_ok = 0) restores res_typ R" % res, off["shift_a"], -PM_NOMINAL, PM_NOMINAL, "", 1,
                  "IHP-Open-PDK v0.3.0 draws nsmm_* = gauss(1, 1, s) in resistors_mod_mismatch.lib, mean 1: with the "
                  "spread off r3_cmc still multiplies the sheet resistance by exp(0.01*smm_rsh/sqrt(m*L*W)) and moves w "
                  "and l by their smm terms (%+.3g %% here); IHP's dev tree 8e07a1f1, the SG13CMOS5L pin, and release "
                  "v.0.4.0 draw agauss(0, 1, s), mean 0" % (100 * off["shift_a"]))
    se = 3 * r1["sigma_a"] / math.sqrt(n)
    rep.check("%s mean lnR shift 10/100" % res, "derived", r1["shift_a"], exp - se, exp + se, "", 1,
              "(r3_cmc nsmm mean %.3g, +-3 standard errors %.3g)" % (exp, se))
    same_seed(rep, "same seed, same result %s mismatch" % res, r1, r2,
              ("sigma_a", "sigma_b", "sigma_m", "shift_a", "shift_b", "shift_m"), "", 1)
    return data


def mim_mismatch(rep, ng, work, models, spiceinit, pdk):
    sub = _subckt(models, "capacitors_mod_mismatch.lib", "cap_cmim")
    nom, ac = _agauss(sub, "cap_carea_mm")
    n, t = PM_N, mc_tol(PM_N)
    print("\n%s cap_cmim mismatch (Monte Carlo, cap_typ_mismatch, mm_ok default %d, decks pass mm_ok), %d samples; "
          "model: scale = 1 + (agauss(%g, %g, s) - 1)/sqrt(l*w*1e12)\n" % (pdk, _mm_default(sub), n, nom, ac))

    def run(name, lib, mm, samples, seed, typ):
        deck = render(MIM_MM_DECK, work, name, MODELS=models, LIB=lib, MM=mm, WA=MIM_MM["a"], WB=MIM_MM["b"], N=samples,
                      SEED=seed, CTYP_A=typ["a"], CTYP_B=typ["b"])
        return results(ngspice(ng, deck, cwd=work, spiceinit=spiceinit))

    typ = run("mim_mm_typ", "cap_typ", 1, 1, MIM_MM_SEED, dict(a=1, b=1))
    rtyp = {k: typ["c_" + k] for k in "ab"}
    off = run("mim_mm_off", "cap_typ_mismatch", 0, PM_OFF_N, MIM_MM_SEED, rtyp)
    r1 = run("mim_mm_1", "cap_typ_mismatch", 1, n, MIM_MM_SEED, rtyp)
    r2 = run("mim_mm_2", "cap_typ_mismatch", 1, n, MIM_MM_SEED, rtyp)
    data = dict(typ=typ, off=off, mismatch=r1)
    for k, side in MIM_MM.items():
        exp = ac / side                                  # 0.01 / sqrt(area in um^2) for a square of side um
        rep.check("cap_cmim sigma(lnC) %gx%g vs agauss" % (side, side), "derived", r1["sigma_" + k], exp * (1 - t),
                  exp * (1 + t), "", 1, "(%.3g %%um / sqrt(area) = %.3g; +-%.0f %%)" % (100 * ac, exp, 100 * t))
    _constant(rep, "cap_cmim sigma(lnC)*sqrt(area) 20x20,10x10 constant",
              [100 * r1["sigma_" + k] * side for k, side in MIM_MM.items()], t, "", "(%%um: %s, +-%.0f %%)")
    rep.check("cap_cmim mismatch off (mm_ok = 0): sigma(lnC)", "derived", max(off["sigma_a"], off["sigma_b"]), 0, PM_ZERO,
              "", 1, "(numerical floor)")
    rep.check("cap_cmim mismatch off (mm_ok = 0): C = cap_typ C", "derived",
              max(abs(off["shift_a"]), abs(off["shift_b"])), 0, PM_NOMINAL, "", 1)
    se = 3 * r1["sigma_a"] / math.sqrt(n)
    rep.check("cap_cmim mean lnC shift 20x20", "derived", r1["shift_a"], -se, se, "", 1,
              "(+-3 standard errors %.3g)" % se)
    same_seed(rep, "same seed, same result cap_cmim mismatch", r1, r2, ("sigma_a", "sigma_b", "shift_a", "shift_b"),
              "", 1)
    return data


def varactor_mismatch(rep, ng, work, models, spiceinit, pdk):
    v = VAR_MM
    sub = _subckt(models, "sg13g2_svaricaphv_mod_mismatch.lib", "sg13_hv_svaricap")
    lib = "sg13g2_moshv_mismatch.lib"
    dw, dl = _mm_param(models, lib, "sg13g2_hv_svaricap_dw_mm"), _mm_param(models, lib, "sg13g2_hv_svaricap_dl_mm")
    n, t = PM_N, mc_tol(PM_N)
    print("\n%s sg13_hv_svaricap mismatch (Monte Carlo, mos_tt_mismatch of cornerMOShv.lib, mm_ok default %d, decks pass "
          "mm_ok), %d samples at %g/%g um, %g V; model: w = agauss(w, dw_mm), l = agauss(l, dl_mm), "
          "dw %.3g m, dl %.3g m\n"
          % (pdk, _mm_default(sub), n, v["w"], v["l"], v["vbias"], dw, dl))

    def run(name, lib, mm, samples, seed, typ, **geom):
        base = dict(WA=v["w"], LA=v["l"], WB=v["w"], LB=v["l"], WM=v["w"], LM=v["l"])
        base.update(geom)
        deck = render(VAR_MM_DECK, work, name, MODELS=models, LIB=lib, MM=mm, NX=v["nx"], VBIAS=v["vbias"], N=samples,
                      SEED=seed, CTYP_1=typ["1"], CTYP_2=typ["2"], CTYP_4=typ["4"], **base)
        return results(ngspice(ng, deck, cwd=work, spiceinit=spiceinit))

    unit = dict(zip("124", (1, 1, 1)))
    typ = run("var_mm_typ", "mos_tt", 1, 1, VAR_MM_SEED, unit)
    rtyp = {k: typ["c_" + k] for k in "124"}
    # the two sensitivities of ln C, from the mismatch-free model at w, l +- 1 %
    s = v["sens"]
    wp = run("var_mm_wp", "mos_tt", 1, 1, VAR_MM_SEED, unit, WA=v["w"] * (1 + s), WB=v["w"] * (1 - s))
    lp = run("var_mm_lp", "mos_tt", 1, 1, VAR_MM_SEED, unit, LA=v["l"] * (1 + s), LB=v["l"] * (1 - s))
    span = math.log1p(s) - math.log1p(-s)
    sw = (math.log(wp["c_1"]) - math.log(wp["c_2"])) / span
    sl = (math.log(lp["c_1"]) - math.log(lp["c_2"])) / span
    exp = math.sqrt((sw * dw / (v["w"] * 1e-6)) ** 2 + (sl * dl / (v["l"] * 1e-6)) ** 2)
    off = run("var_mm_off", "mos_tt_mismatch", 0, PM_OFF_N, VAR_MM_SEED, rtyp)
    r1 = run("var_mm_1", "mos_tt_mismatch", 1, n, VAR_MM_SEED, rtyp)
    r2 = run("var_mm_2", "mos_tt_mismatch", 1, n, VAR_MM_SEED, rtyp)
    data = dict(typ=typ, off=off, mismatch=r1, dlnC_dlnw=sw, dlnC_dlnl=sl, expected_sigma=exp)
    for k, tag in (("1", "Nx=1"), ("4", "Nx=%d" % v["nx"])):
        rep.check("sg13_hv_svaricap sigma(lnC) %s vs dw,dl" % tag, "derived", r1["sigma_" + k], exp * (1 - t),
                  exp * (1 + t), "", 1,
                  "(sqrt((dlnC/dlnw*dw/w)^2 + (dlnC/dlnl*dl/l)^2) = %.3g: %.4g, %.4g; +-%.0f %%)"
                  % (exp, sw, sl, 100 * t))
    rt = math.sqrt(2)
    single_sigma = r1["sigma_1"]
    if single_sigma > PM_ZERO:
        ratio = r1["sigma_d"] / single_sigma
        note = "(independent devices: sqrt 2)"
    else:
        ratio = 0
        note = "(undefined: single-device spread at the numerical floor)"
    rep.check("sg13_hv_svaricap sigma(lnC1-lnC2)/sigma(lnC) Nx=1", "derived", ratio,
              rt * (1 - 2 * t), rt * (1 + 2 * t), "", 1, note)
    rep.check("sg13_hv_svaricap mismatch off (mm_ok = 0): sigma(lnC)", "derived",
              max(off["sigma_1"], off["sigma_2"], off["sigma_4"], off["sigma_d"]), 0, PM_ZERO, "", 1, "(numerical floor)")
    rep.check("sg13_hv_svaricap mismatch off (mm_ok = 0): C = mos_tt C", "derived",
              max(abs(off["shift_1"]), abs(off["shift_2"]), abs(off["shift_4"])), 0, PM_NOMINAL, "", 1)
    se = 3 * r1["sigma_1"] / math.sqrt(n)
    rep.check("sg13_hv_svaricap mean lnC shift Nx=1", "derived", r1["shift_1"], -se, se, "", 1,
              "(+-3 standard errors %.3g)" % se)
    same_seed(rep, "same seed, same result sg13_hv_svaricap mismatch", r1, r2,
              ("sigma_1", "sigma_2", "sigma_4", "sigma_d", "shift_1", "shift_2", "shift_4"), "", 1)
    return data


def moscap_mismatch(rep, ng, work, models, spiceinit, pdk):
    c = MOSCAP_MM
    cards = {}
    for pol in "np":
        sub = _subckt(models, "sg13g2_moscap_mod_mismatch.lib", "sg13_moscap_" + pol)
        p = "sg13g2_moscap_%s_" % pol
        cards[pol] = dict(mm_ok=_mm_default(sub), avt=_mm_param(models, "sg13g2_moscap_mismatch.lib", p + "delvto_mm"),
                          dw=_mm_param(models, "sg13g2_moscap_mismatch.lib", p + "dw_mm"),
                          dl=_mm_param(models, "sg13g2_moscap_mismatch.lib", p + "dl_mm"))
    n, t = PM_N, mc_tol(PM_N)
    print("\n%s sg13_moscap_n, sg13_moscap_p mismatch (Monte Carlo, moscap_tt_mismatch, mm_ok default %d, %d; decks pass "
          "mm_ok), %d samples at %g V (n) and %g V (p); model: delvto_mm %.3g mV um (n), %.3g (p); "
          "dw %.0f nm (n), %.0f (p); dl %.0f (n), %.0f (p)\n"
          % (pdk, cards["n"]["mm_ok"], cards["p"]["mm_ok"], n, c["vn"], c["vp"], 1e3 * cards["n"]["avt"],
             1e3 * cards["p"]["avt"], 1e9 * cards["n"]["dw"], 1e9 * cards["p"]["dw"], 1e9 * cards["n"]["dl"],
             1e9 * cards["p"]["dl"]))

    def run(name, lib, mm, samples, seed, ct, gp, vn=c["vn"], vp=c["vp"]):
        subs = dict(MODELS=models, LIB=lib, MM=mm, VN=vn, VP=vp, WA=c["a"], WB=c["b"], MA=c["m"], N=samples, SEED=seed)
        for i in MOSCAP_MM_INST:
            subs["CTYP_" + i.upper()] = ct[i]
            subs["GP_" + i.upper()] = gp[i]
        return results(ngspice(ng, render(MOSCAP_MM_DECK, work, name, **subs), cwd=work, spiceinit=spiceinit))

    unit = {i: 1 for i in MOSCAP_MM_INST}
    typ = run("moscap_mm_typ", "moscap_tt", 1, 1, MOSCAP_MM_SEED, unit, unit)
    lo = run("moscap_mm_lo", "moscap_tt", 1, 1, MOSCAP_MM_SEED, unit, unit, vn=c["vn"] - c["dv"], vp=c["vp"] - c["dv"])
    hi = run("moscap_mm_hi", "moscap_tt", 1, 1, MOSCAP_MM_SEED, unit, unit, vn=c["vn"] + c["dv"], vp=c["vp"] + c["dv"])
    ct = {i: typ["c_" + i] for i in MOSCAP_MM_INST}
    gp = {i: (hi["c_" + i] - lo["c_" + i]) / (2 * c["dv"]) for i in MOSCAP_MM_INST}  # dC/dV at the signed gate voltage
    off = run("moscap_mm_off", "moscap_tt_mismatch", 0, PM_OFF_N, MOSCAP_MM_SEED, ct, gp)
    r1 = run("moscap_mm_1", "moscap_tt_mismatch", 1, n, MOSCAP_MM_SEED, ct, gp)
    r2 = run("moscap_mm_2", "moscap_tt_mismatch", 1, n, MOSCAP_MM_SEED, ct, gp)
    data = dict(typ=typ, slope=gp, off=off, mismatch=r1)
    for pol, dev in (("n", "sg13_moscap_n"), ("p", "sg13_moscap_p")):
        card = cards[pol]
        for k, (w, l, m) in MOSCAP_MM_GEOM.items():
            i = pol + k
            wl = math.sqrt((card["dw"] / (w * 1e-6)) ** 2 + (card["dl"] / (l * 1e-6)) ** 2)      # sigma(wl)/wl
            exp = math.sqrt((card["avt"] / math.sqrt(m * w * l)) ** 2 + ((ct[i] / gp[i]) * wl) ** 2)
            data["expected_sigma_" + i] = exp
            rep.check("%s sigma(dV) %g/%g m=%d vs delvto, w, l" % (dev, w, l, m), "derived", r1["sigma_" + i],
                      exp * (1 - t), exp * (1 + t), "mV", 1e3,
                      "(sqrt((delvto_mm/sqrt(m*A))^2 + (C/C' * sigma_wl)^2) = %.3g mV; +-%.0f %%)" % (1e3 * exp, 100 * t))
        _constant(rep, "%s sigma(dV)*sqrt(area) 10x10,5x5 constant" % dev,
                  [1e3 * r1["sigma_" + pol + k] * MOSCAP_MM_GEOM[k][0] for k in "ab"], t, "mV um",
                  "(%s mV um, +-%.0f %%)")
        insts = [pol + k for k in MOSCAP_MM_GEOM]
        rep.check("%s mismatch off (mm_ok = 0): sigma(dV)" % dev, "derived", max(off["sigma_" + i] for i in insts), 0,
                  PM_ZERO, "V", 1, "(numerical floor)")
        rep.check("%s mismatch off (mm_ok = 0): dV = 0" % dev, "derived", max(abs(off["shift_" + i]) for i in insts), 0,
                  PM_NOMINAL, "V", 1)
        i = pol + "a"
        se = 3 * r1["sigma_" + i] / math.sqrt(n)
        rep.check("%s mean dV 10/10" % dev, "derived", r1["shift_" + i], -se, se, "V", 1,
                  "(+-3 standard errors %.3g)" % se)
        same_seed(rep, "same seed, same result %s mismatch" % dev, r1, r2,
                  tuple(q + i for i in insts for q in ("sigma_", "shift_")), "V", 1)
    return data


def _hbt_terms(block_text):
    """The per-parameter mismatch terms an npn13G2 subcircuit block draws:
    {p: variation parameter} from '.param p_mm = agauss(1, <variation>, s)'."""
    return dict(re.findall(r"(?im)^\s*\.param\s+(\w+)_mm\s*=\s*'agauss\(1,\s*(\w+)\s*,\s*\(mm_ok != 1 \? 0 : 1\)\s*\)'",
                           block_text))


def _hbt_scaled(block_text):
    """The parameters whose mismatch factor is '1 + mm_ok*(p_mm - 1)/sqrt(m*Nx)'."""
    return set(re.findall(r"(?im)^\s*\.param\s+(\w+)_fac_mm\s*=\s*'1\+mm_ok\*\(\1_mm\s*-1\)/sqrt\(m\*Nx\)'",
                          block_text))


def _hbt_mm(models):
    """npn13G2's mismatch model in the pinned SG13G2 tree: the library
    cornerHBT.lib's hbt_typ_mismatch section includes, its mm_ok default and
    its terms. Two models, by release. v0.3.0's sg13g2_hbt_mod_mismatch.lib
    draws one term, the VBIC area qarea = agauss(1, 0.1, s): kind "area",
    spread 0.1. v.0.4.0 includes sg13g2_hbt_mod.lib, the file hbt_typ
    includes too, whose subcircuit draws ten terms p_mm = agauss(1,
    p_var_mm, s) entering the card as p_fac_mm = 1 + mm_ok*(p_mm - 1)/
    sqrt(m*Nx): kind "params", `names` each term's variation parameter and
    `terms` its value in the corner section, `used` the terms whose factor a
    card parameter multiplies and `knob` whether the card scales that
    parameter with the corner's vbic_<p> multiplier, the handle of the
    sensitivity runs."""
    corner = _lib_section(models, "cornerHBT.lib", "hbt_typ_mismatch")
    lib = _includes(corner)[0]
    sub = _subckt(models, lib, "npn13G2")
    a = dict(lib=lib, mm_ok=_mm_default(sub))
    if re.search(r"qarea\s*=\s*'agauss\(", sub):
        nom, spread = _agauss(sub, "qarea")
        a.update(kind="area", nom=nom, spread=spread)
        return a
    card = _block(sub, r"^\.model\s+\S+\s+npn", r"^\.ends")
    names = _hbt_terms(sub)
    # each term's variation, a parameter of the corner section (0 in hbt_typ)
    terms = {p: _param_in(corner, var) for p, var in names.items()}
    used = {p for p in terms if re.search(r"(?i)(?<![a-z0-9_])%s_fac_mm(?![a-z0-9_])" % p, card)}
    a.update(kind="params", terms=terms, names=names, used=used,
             knob={p: re.search(r"(?i)(?<![a-z0-9_])vbic_%s(?![a-z0-9_])" % p, card) is not None for p in used})
    return a


def hbt_mismatch(rep, ng, work, models, spiceinit, pdk):
    a = _hbt_mm(models)
    lib, kind = a["lib"], a["kind"]
    n, t = PM_N, mc_tol(PM_N)
    head = "\n%s npn13G2 mismatch (Monte Carlo, hbt_typ_mismatch, %s, mm_ok default %d, decks pass mm_ok), " \
           "%d samples at VBE 0.7 V, VCB 0; model: " % (pdk, lib, a["mm_ok"], n)
    if kind == "area":
        nom, spread = a["nom"], a["spread"]
        print(head + "area = agauss(%g, %g, s), no Nx scaling\n" % (nom, spread))
    else:
        print(head + "p_mm = agauss(1, p_var_mm, s), p_fac_mm = 1 + mm_ok*(p_mm - 1)/sqrt(m*Nx); p_var_mm %s\n"
              % ", ".join("%s %g" % kv for kv in sorted(a["terms"].items())))

    def run(name, lib, mm, samples, seed, typ, knob=None, value=1.0):
        # A `.param` after the .lib line replaces the corner section's own vbic_<p>.
        override = "* no parameter override" if knob is None else ".param vbic_%s=%r" % (knob, value)
        deck = render(HBT_MM_DECK, work, name, MODELS=models, LIB=lib, MM=mm, N=samples, SEED=seed,
                      ICTYP_1=typ["ic1"], ICTYP_4=typ["ic4"], BETATYP_1=typ["beta1"], BETATYP_4=typ["beta4"],
                      OVERRIDE=override)
        return results(ngspice(ng, deck, cwd=work, spiceinit=spiceinit))

    plain = dict(ic1=1, ic4=1, beta1=0, beta4=0)
    typ = run("hbt_mm_typ", "hbt_typ", 1, 1, HBT_MM_SEED, plain)
    rtyp = dict(ic1=typ["ic_1"], ic4=typ["ic_4"], beta1=typ["lnbeta_1"], beta4=typ["lnbeta_4"])
    off = run("hbt_mm_off", "hbt_typ_mismatch", 0, PM_OFF_N, HBT_MM_SEED, rtyp)
    r1 = run("hbt_mm_1", "hbt_typ_mismatch", 1, n, HBT_MM_SEED, rtyp)
    r2 = run("hbt_mm_2", "hbt_typ_mismatch", 1, n, HBT_MM_SEED, rtyp)
    data = dict(typ=typ, off=off, mismatch=r1)
    model = re.sub(r"(?m)^\s*\*.*$", "", _text(models, lib))
    keys = ("sigma_ic1", "sigma_ic4", "sigma_beta1", "sigma_beta4", "shift_ic1", "shift_ic4")
    nx4 = HBT_MM["nx"]
    if kind == "area":
        nom, spread = a["nom"], a["spread"]
        # every statistical term of the file is the same area draw (six npn wrappers)
        terms = set(re.findall(r"agauss\(([^)]*)\)", model))
        rep.check("npn13G2 wrappers share one area term (6)", "derived",
                  float(terms == {"%g, %g, (mm_ok != 1 ? 0 : 1" % (nom, spread)}), 1, 1, "", 1,
                  "(%s)" % "; ".join(sorted(terms)))
        for k, nx in (("1", 1), ("4", nx4)):
            rep.check("npn13G2 sigma(lnIc) Nx=%d vs area" % nx, "derived", r1["sigma_ic" + k], spread * (1 - t),
                      spread * (1 + t), "", 1, "(agauss variation %g; +-%.0f %%)" % (spread, 100 * t))
        rep.check("npn13G2 sigma(ln beta) Nx=1 <= 1 % of Ic spread", "bound", r1["sigma_beta1"], 0, HBT_MM_BETA_MAX, "",
                  1, "(Ic and Ib scale alike; the emitter resistance's IR drop is what is left)")
        keys = keys[:3] + keys[4:]
    else:
        terms, used, sens = a["terms"], a["used"], {}
        wrappers = re.findall(r"(?im)^\.subckt\s+(npn13G2\w*)", model)
        # the audited ten terms, identical in the six npn wrappers
        rep.check("npn13G2 wrappers share the parameter terms (%d)" % len(terms), "derived",
                  float(set(terms) == set(HBT_MM_TERMS) and len(wrappers) == 6 and all(
                      _hbt_terms(_block(model, r"^\.subckt\s+%s\b" % w, r"^\.ends")) == a["names"] for w in wrappers)),
                  1, 1, "", 1, "(%s: %s)" % (", ".join(wrappers), ", ".join(sorted(terms))))
        rep.check("npn13G2 terms scale 1/sqrt(m*Nx) (%d)" % len(terms), "derived",
                  float(_hbt_scaled(_subckt(models, lib, "npn13G2")) == set(terms)), 1, 1, "", 1,
                  "(p_fac_mm = 1 + mm_ok*(p_mm - 1)/sqrt(m*Nx))")
        rep.check("npn13G2 drawn terms no card parameter uses = %s" % ", ".join(HBT_MM_UNUSED), "derived",
                  float(set(terms) - used == set(HBT_MM_UNUSED)), 1, 1, "", 1,
                  "(%s: p_fac_mm multiplies no card parameter)" % (", ".join(sorted(set(terms) - used)) or "none"))
        rep.check("npn13G2 card scales every used term by vbic_<p> (%d)" % len(used), "derived",
                  float(all(a["knob"].values())), 1, 1, "", 1,
                  "(the multiplier the sensitivity runs perturb: %s)" % ", ".join(sorted(used)))
        if not all(a["knob"].values()):
            raise SystemExit("npn13G2 in %s: a used mismatch term has no vbic_<p> multiplier to perturb" % lib)
        # dln(X)/dln(p) from the nominal model at both Nx: the corner's vbic_<p> at 1 +- HBT_MM_SENS
        span = math.log1p(HBT_MM_SENS) - math.log1p(-HBT_MM_SENS)
        for p in sorted(used):
            lo = run("hbt_mm_s_%s_lo" % p, "hbt_typ", 1, 1, HBT_MM_SEED, rtyp, knob=p, value=1.0 - HBT_MM_SENS)
            hi = run("hbt_mm_s_%s_hi" % p, "hbt_typ", 1, 1, HBT_MM_SEED, rtyp, knob=p, value=1.0 + HBT_MM_SENS)
            sens[p] = {q: (hi[k] - lo[k]) / span for q, k in (("ic1", "shift_ic1"), ("ic4", "shift_ic4"),
                                                            ("beta1", "shift_beta1"), ("beta4", "shift_beta4"))}
            print("   dln/dln %-5s Ic %+.4g at Nx=1, %+.4g at Nx=%d; beta %+.4g, %+.4g"
                  % (p, sens[p]["ic1"], sens[p]["ic4"], nx4, sens[p]["beta1"], sens[p]["beta4"]))
        # each term: its variation in quadrature, scaled 1/sqrt(m*Nx) at m = 1
        exp = {q: {k: math.sqrt(sum((sens[p][q + k] * terms[p]) ** 2 for p in used)) / math.sqrt(nx)
                   for k, nx in (("1", 1), ("4", nx4))} for q in ("ic", "beta")}
        data.update(sensitivity=sens, expected=exp)
        label = dict(ic="lnIc", beta="ln beta")
        for k, nx in (("1", 1), ("4", nx4)):
            for q in ("ic", "beta"):
                rep.check("npn13G2 sigma(%s) Nx=%d vs parameter terms" % (label[q], nx), "derived",
                          r1["sigma_%s%s" % (q, k)], exp[q][k] * (1 - t), exp[q][k] * (1 + t), "", 1,
                          "(sqrt(sum((d%s/dlnp * p_var_mm)^2))/sqrt(Nx) = %.3g; +-%.0f %%)"
                          % (label[q], exp[q][k], 100 * t))
        want = exp["ic"]["4"] / exp["ic"]["1"]
        rep.check("npn13G2 sigma(lnIc) Nx=%d / Nx=1" % nx4, "derived", r1["sigma_ic4"] / r1["sigma_ic1"],
                  want * (1 - 2 * t), want * (1 + 2 * t), "", 1,
                  "(every term scales 1/sqrt(m*Nx): %.4g; +-%.0f %%)" % (want, 200 * t))
    rep.check("npn13G2 mismatch off (mm_ok = 0): sigma(lnIc)", "derived",
              max(off[k] for k in keys if k.startswith("sigma")), 0, PM_ZERO, "", 1, "(numerical floor)")
    rep.check("npn13G2 mismatch off (mm_ok = 0): Ic = hbt_typ Ic", "derived",
              max(abs(off["shift_ic1"]), abs(off["shift_ic4"])), 0, PM_NOMINAL, "", 1)
    if kind == "params":
        rep.check("npn13G2 mismatch off (mm_ok = 0): beta = hbt_typ beta", "derived",
                  max(abs(off["shift_beta1"]), abs(off["shift_beta4"])), 0, PM_NOMINAL, "", 1)
    se = 3 * r1["sigma_ic1"] / math.sqrt(n)
    rep.check("npn13G2 mean lnIc shift Nx=1", "derived", r1["shift_ic1"], -se, se, "", 1,
              "(+-3 standard errors %.3g)" % se)
    same_seed(rep, "same seed, same result npn13G2 mismatch", r1, r2, keys, "", 1)
    return data


def mom_gap(rep, ng, work, models, spiceinit, pdk):
    deck = render(MOM_MM_DECK, work, "mom_mm", MODELS=models, N=PM_OFF_N + 2, SEED=MOM_MM_SEED)
    r = results(ngspice(ng, deck, cwd=work, spiceinit=spiceinit))
    for k, dev in (("i", "cap_cmomi"), ("f", "cap_cmomf")):
        rep.check("%s cap_typ_mismatch: sigma(lnC)" % dev, "derived", r["sigma_" + k], 0, PM_ZERO, "", 1,
                  "(gap: no characterised mismatch spread; SG13CMOS5L cornerCAP.lib 29-37, SG13G2 v.0.4.0 "
                  "capacitors_mod_mismatch.lib 20-36)")
    return dict(mismatch_mom=r)


def _mm_files(models):
    """The *_mismatch.lib files of a models directory, sorted."""
    return sorted(f for f in os.listdir(models) if f.endswith("_mismatch.lib"))


def mm_lib_scan(rep, models, pdk):
    """Compare the installed release's mismatch libraries and statistical
    term counts with MM_LIBS: its *_mismatch.lib files, and the regular
    model libraries the audit names. The release is the audited one whose
    *_mismatch.lib set is installed (the first audited one if none is, so
    the file-set check fails instead of the run)."""
    present = _mm_files(models)
    audits = MM_LIBS[pdk]
    audited = {r: sorted(f for f in audit if f.endswith("_mismatch.lib")) for r, audit in audits.items()}
    release = next((r for r, files in audited.items() if present == files), next(iter(audits)))
    audit = audits[release]
    rep.check("*_mismatch.lib files = audited set (%d)" % len(present), "derived",
              float(present == sorted(f for f in audit if f.endswith("_mismatch.lib"))), 1, 1, "", 1,
              "(%s: %s)" % (release, ", ".join(present)))
    regular = sorted(f for f in audit if not f.endswith("_mismatch.lib"))
    files = present + [f for f in regular if os.path.exists(os.path.join(models, f))]
    if regular:
        rep.check("regular libraries with mismatch terms = audited set (%d)" % len(regular), "derived",
                  float(files == present + regular), 1, 1, "", 1, "(%s: %s)" % (release, ", ".join(regular)))
    terms = {}
    for f in files:
        model = re.sub(r"(?m)^\s*\*.*$", "", _text(models, f))
        terms[f] = len(re.findall(r"\b(?:agauss|gauss|aunif|unif)\s*\(", model, re.I))
    rep.check("statistical terms per audited mismatch library", "derived", float(terms == audit), 1, 1, "", 1,
              "(%s)" % ", ".join("%s %d" % kv for kv in sorted(terms.items())))
    return terms


def passive_mismatch(rep, ng, work, models, spiceinit, pdk):
    """Mismatch of the passives and the HBT that the PDK has a statistical
    model for; the devices a PDK lacks are gaps (MM_GAPS). Each stage runs
    when the files it reads are in the pinned tree: the HBT when
    cornerHBT.lib is (SG13G2 only), whatever library its hbt_typ_mismatch
    section includes: the standalone mismatch file of v0.3.0 or the regular
    sg13g2_hbt_mod.lib of v.0.4.0."""
    data = dict(mm_libs=mm_lib_scan(rep, models, pdk))
    for res in ("rsil", "rppd", "rhigh"):
        data["mismatch_" + res] = resistor_mismatch(rep, ng, work, models, spiceinit, pdk, res)
    data["mismatch_sg13_hv_svaricap"] = varactor_mismatch(rep, ng, work, models, spiceinit, pdk)
    for key, libs, fn in (("cap_cmim", ("capacitors_mod_mismatch.lib",), mim_mismatch),
                          ("npn13G2", ("cornerHBT.lib",), hbt_mismatch),
                          ("sg13_moscap", ("sg13g2_moscap_mod_mismatch.lib",), moscap_mismatch),
                          ("mom", ("cap_cmomi.lib", "cap_cmomf.lib"), mom_gap)):
        if all(os.path.exists(os.path.join(models, lib)) for lib in libs):
            data["mismatch_" + key] = fn(rep, ng, work, models, spiceinit, pdk)
    return data

# ---------------------------------------------------------------------------
# Interconnect. Metal layer: width, spacing (nm), thickness (nm), sheet
# resistance (ohm/sq), its TC1 (1/K), area capacitance to the next layer up
# (aF/um2, None where no layer is above or the spec prints none). All
# nominal (target) values; see the module docstring for the rows.
METALS = {
    "M1": (160, 180, 420, 0.110, 3400e-6, 68.0),
    "M2": (200, 210, 490, 0.088, 3500e-6, 68.0),
    "M3": (200, 210, 490, 0.088, 3500e-6, 68.0),
    "M4": (200, 210, 490, 0.088, 3500e-6, 68.0),
    "M5": (200, 210, 490, 0.088, 3500e-6, 42.5),
    "TM1": (1640, 1640, 2000, 0.018, 3700e-6, 13.0),
    "TM2": (2000, 2000, 3000, 0.011, 3800e-6, None),
}
# Via: width (nm), resistance (ohm per via), dielectric thickness spanned (nm).
VIAS = {
    "V1": (190, 9.0, 540), "V2": (190, 9.0, 540), "V3": (190, 9.0, 540), "V4": (190, 9.0, 540),
    "TV1": (420, 2.2, 850), "TV2": (900, 1.1, 2800),
}
# Per PDK: the layers present and what the spec leaves as "tbd" (explicit
# gaps). SG13CMOS5L has Metal1-4 + TopMetal1 and TopVia1 only; its Metal4 ->
# TopMetal1 area capacitance and TopVia1 resistance are "tbd" in Rev. 0.2.
BEOL = {
    "ihp-sg13g2": dict(metals=("M1", "M2", "M3", "M4", "M5", "TM1", "TM2"), vias=("V1", "V2", "V3", "V4", "TV1", "TV2"),
                       tbd=set()),
    "ihp-sg13cmos5l": dict(metals=("M1", "M2", "M3", "M4", "TM1"), vias=("V1", "V2", "V3", "TV1"),
                           tbd={("M4", "c_area_up"), ("TV1", "r_via")}),
}
GAP_PER_METAL = ("c_iso_per_um", "c_pitch_per_um")
# Aluminium: the lower bound on a film's resistivity is the bulk value,
# 2.65e-8 ohm m at 20 C (CRC Handbook of Chemistry and Physics, "Electrical
# resistivity of pure metals"). A thin-film Rs * t cannot be below it.
RHO_AL_BULK = 2.65e-8
# Elmore check: l, w, rs, cl, tstop in ngspice notation and as numbers. RSH is
# read from the table (Metal2); CPL is a test input, not an IHP value.
ELMORE = dict(l="1m", w="200n", cpl="0.2n", rs="100", cl="1f", tstop="2n")
ELMORE_L, ELMORE_W, ELMORE_CPL, ELMORE_RS, ELMORE_CL = 1e-3, 200e-9, 0.2e-9, 100.0, 1e-15
ELMORE_SEGMENTS = (1, 4, 64)
ELMORE_TOL = 1e-3  # trapezoidal integral on a 2 ps step, ~30 time constants
def interconnect_checks(rep, ng, work, ngdir, pdk, pdk_beol):
    rows, val, num, wire_inc = load_interconnect(ngdir, pdk, extra=(os.path.join(ngdir, "interconnect.inc"),))
    data = {}

    def chk(name, kind, lay, q, want, unit, scale, tol=1e-9):
        got = num(lay, q)
        rep.check(name, kind, got, want * (1 - tol), want * (1 + tol), unit, scale)
        assert val[lay, q]["status"] == kind, "%s %s: status %s, expected %s" % (lay, q, val[lay, q]["status"], kind)

    for lay in pdk_beol["metals"]:
        w, s, t, rsh, tc, cup = METALS[lay]
        chk("%s width" % lay, "published", lay, "width_min", w, "nm", 1)
        chk("%s spacing" % lay, "published", lay, "spacing_min", s, "nm", 1)
        chk("%s pitch = width + spacing" % lay, "derived", lay, "pitch", w + s, "nm", 1)
        chk("%s thickness" % lay, "published", lay, "thickness", t, "nm", 1)
        chk("%s sheet resistance" % lay, "published", lay, "rsheet", rsh, "mohm/sq", 1e3)
        chk("%s TC1 of sheet resistance" % lay, "published", lay, "rsheet_tcr", tc, "ppm/K", 1e6)
        if cup is not None and (lay, "c_area_up") not in pdk_beol["tbd"]:
            chk("%s area cap to layer above" % lay, "published", lay, "c_area_up", cup, "aF/um2", 1)
        # Bound: Rs * t is the film's effective resistivity; it cannot be
        # below bulk aluminium's.
        rho = num(lay, "rsheet") * num(lay, "thickness") * 1e-9
        rep.check("%s effective resistivity >= bulk Al" % lay, "bound", rho, RHO_AL_BULK, float("inf"), "uohm cm", 1e8)
    for lay in pdk_beol["vias"]:
        w, r, h = VIAS[lay]
        chk("%s width" % lay, "published", lay, "width_min", w, "nm", 1)
        chk("%s height = dielectric spanned" % lay, "derived", lay, "height", h, "nm", 1)
        if (lay, "r_via") not in pdk_beol["tbd"]:
            chk("%s resistance" % lay, "published", lay, "r_via", r, "ohm", 1)
    expect = {(m, q) for m in pdk_beol["metals"] for q in GAP_PER_METAL} | pdk_beol["tbd"]
    gap_check(rep, data, val, expect)
    rep.check("every row cites a source", "derived", float(all(r["source"].strip() for r in rows)), 1, 1, "", 1)
    layers = {r["layer"] for r in rows}
    rep.check("table has exactly the PDK's layers", "derived",
              float(layers == set(pdk_beol["metals"]) | set(pdk_beol["vias"])), 1, 1, "", 1)
    print()
    elmore_ladder(rep, data, ng, wire_inc, work, ELMORE_SEGMENTS, ELMORE, num("M2", "rsheet"),
                  ELMORE_L, ELMORE_W, ELMORE_CPL, ELMORE_RS, ELMORE_CL, ELMORE_TOL)
    return data


def run(prefix, pdk, models, hbt, meas_src=None, beol=None):
    osdi = os.path.join(prefix, pdk, "ngspice", "spiceinit")
    if not os.path.exists(osdi):
        raise SystemExit("not found: %s (run bootstrap.sh --pdk %s)" % (osdi, pdk))
    with open(osdi) as f:
        spiceinit = f.read()
    ng = os.path.join(prefix, "tools", "ngspice", "bin", "ngspice")
    rep, data = Report(), {}
    print("%s, typical (LV and HV mos_tt%s), %d C. Sources and definitions: sanity/ihp_spec.py\n"
          % (pdk, ", hbt_typ" if hbt else "", TEMP))
    with tempfile.TemporaryDirectory(prefix=pdk + "-sanity-") as work:
        data["mos"] = mos_checks(rep, ng, work, models, spiceinit, "lv", MOS_ROWS)
        print()
        data["mos_hv"] = mos_checks(rep, ng, work, models, spiceinit, "hv", HV_ROWS)
        print("\nCorners: mos_ss / mos_ff against the spec limits\n")
        data["corners_lv"] = corner_checks(rep, ng, work, models, spiceinit, "lv", MOS_ROWS)
        data["corners_hv"] = corner_checks(rep, ng, work, models, spiceinit, "hv", HV_ROWS)
        print("\nPassives and temperature coefficients (-40 to 125 C)\n")
        data["passives"] = passive_checks(rep, ng, work, models, spiceinit, mim=hbt)
        print("\nNominal device checks at 27 C\n")
        if pdk == "ihp-sg13g2":
            data["schottky"] = schottky_checks(rep, ng, work, models, spiceinit)
        data["svaricap"] = svaricap_checks(rep, ng, work, models, spiceinit)
        if meas_src:
            print("\nMeasured silicon vs temperature: shifts from 300 K, model vs one measured die\n")
            data["measured"] = measured_checks(rep, ng, work, models, spiceinit, meas_src)
        if hbt:
            print()
            data["hbt"] = hbt_checks(rep, ng, work, models, spiceinit)
        data["mismatch_noise"] = mismatch_and_noise(rep, ng, work, models, spiceinit, pdk)
        print("\nPassives and the HBT: mismatch (Monte Carlo)")
        data["passive_mismatch"] = passive_mismatch(rep, ng, work, models, spiceinit, pdk)
        print("\nGaps (not estimated):")
        for g in MM_GAPS:
            print("  - " + g)
        if beol:
            print("\nInterconnect: layer table vs the process specification and layout rules\n")
            data["interconnect"] = interconnect_checks(rep, ng, work, os.path.join(prefix, pdk, "ngspice"), pdk, beol)
    return rep.summary(), data, rep.rows
