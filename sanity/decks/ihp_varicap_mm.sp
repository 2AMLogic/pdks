* IHP HV MOS varactor mismatch (template; filled in by sanity/ihp_spec.py)
*
* Three instances of sg13_hv_svaricap at @VBIAS@ V on gate 1 (accumulation),
* well, gate 2 and substrate at 0 V, f = 100 kHz, 27 C:
*   X1: @WA@ x @LA@ um, Nx = 1    X2: @WB@ x @LB@ um, Nx = 1 (an independent draw)
*   X4: @WM@ x @LM@ um, Nx = @NX@
* The library section @LIB@ of cornerMOShv.lib is mos_tt (no mismatch:
* sg13g2_svaricaphv_mod.lib) or mos_tt_mismatch (sg13g2_svaricaphv_mod_mismatch.lib,
* with sg13g2_moshv_mismatch.lib, which holds the coefficients). The varactor
* has no corner library of its own; cornerMOShv.lib carries it (lines 121,
* 172). MM = @MM@ is passed to mm_ok explicitly because its default differs
* between the PDKs (SG13G2 v0.3.0: 1; SG13CMOS5L dev: 0).
*
* sg13g2_svaricaphv_mod_mismatch.lib draws, per instance and per parse, for
* each of its two MOS varactors (lines 73-80),
*   w = agauss(w, sg13g2_hv_svaricap_dw_mm, (mm_ok != 1 ? 0 : 1))
*   l = agauss(l, sg13g2_hv_svaricap_dl_mm, (mm_ok != 1 ? 0 : 1))
* with dw_mm = dl_mm = 3e-9 m (sg13g2_moshv_mismatch.lib lines 30-31):
* absolute spreads on the drawn w and l, with no 1/sqrt(area) factor and
* no 1/sqrt(Nx) factor (the draw is per instance, m = Nx*Ny multiplies the
* perturbed device). The spread of a derived quantity Y is therefore the
* quadrature sum of (dlnY/dlnw * dw/w)^2 and (dlnY/dlnl * dl/l)^2, with the
* two sensitivities taken by the caller from the mismatch-free model, this
* deck at w, l +-1 % (the capacitance is not simply proportional to w*l:
* mosvar uses (l + DLQ)(w + DWQ) plus a fringe 2(CFRW*w + CFRL*l), mosvar.va
* lines 417-418 and 460, and the wrapper adds a gate-to-gate coupling
* capacitance proportional to w).
*
* What it reports, over N = @N@ samples (C from the imaginary part of the
* AC current through gate 1):
*  - sigma_1, sigma_2, sigma_4: standard deviation of ln C of X1, X2, X4.
*  - shift_*: mean of ln C minus ln of the caller's nominal capacitance for
*    that instance (CTYP_1, CTYP_2, CTYP_4 in F, from the mos_tt run; 1
*    gives the plain mean). The per-sample value is formed as this small
*    difference before it leaves the AC plot, because ngspice's $&
*    substitution carries six significant digits only.
*  - sigma_d: standard deviation of ln C(X1) - ln C(X2), two independent
*    devices of one sample (a matched pair).
*  - c_*: the capacitance of the last sample, in F (the mos_tt run is N = 1,
*    so these are the nominal capacitances the caller passes back).
* ngspice evaluates the draws once per parse, so the deck re-parses with
* `reset` for every sample, in one process; `setseed` + `reset` before the
* loop makes the run reproducible.
.lib "@MODELS@/cornerMOShv.lib" @LIB@
.temp 27
.options reltol=1e-6 vntol=1e-9 abstol=1e-13
v1 g1 0 dc @VBIAS@ ac 1
X1 g1 0 0 0 sg13_hv_svaricap w=@WA@u l=@LA@u Nx=1 mm_ok=@MM@
v2 g2 0 dc @VBIAS@ ac 1
X2 g2 0 0 0 sg13_hv_svaricap w=@WB@u l=@LB@u Nx=1 mm_ok=@MM@
v4 g4 0 dc @VBIAS@ ac 1
X4 g4 0 0 0 sg13_hv_svaricap w=@WM@u l=@LM@u Nx=@NX@ mm_ok=@MM@
.control
setplot const
let nrun=@N@
let ln_1=0
let sq_1=0
let ln_2=0
let sq_2=0
let ln_4=0
let sq_4=0
let ln_d=0
let sq_d=0
let k=0
setseed @SEED@
reset
while k < nrun
  ac lin 1 100k 100k
  let c1=-imag(i(v1))/(2*pi*100e3)
  let c2=-imag(i(v2))/(2*pi*100e3)
  let c4=-imag(i(v4))/(2*pi*100e3)
  set f1=$&c1
  set f2=$&c2
  set f4=$&c4
  let s1=log(c1)-log(@CTYP_1@)
  let s2=log(c2)-log(@CTYP_2@)
  let s4=log(c4)-log(@CTYP_4@)
  let pair_ratio=c1/c2
  set t1=$&s1
  set t2=$&s2
  set t4=$&s4
  set ac_plot=$curplot
  setplot const
  let ln_1=ln_1+$t1
  let sq_1=sq_1+$t1*$t1
  let ln_2=ln_2+$t2
  let sq_2=sq_2+$t2*$t2
  let ln_4=ln_4+$t4
  let sq_4=sq_4+$t4*$t4
  * Center on the first ratio at full precision so a fixed offset gives zero spread.
  let ratio={$ac_plot}.pair_ratio
  if k = 0
    let ratio_ref=ratio
  end
  let dd=log(ratio/ratio_ref)
  let ln_d=ln_d+dd
  let sq_d=sq_d+dd*dd
  reset
  let k=k+1
end
setplot const
let mean_1=ln_1/nrun
let mean_2=ln_2/nrun
let mean_4=ln_4/nrun
let sigma_1=sqrt(abs(sq_1-ln_1*ln_1/nrun)/max(nrun-1,1))
let sigma_2=sqrt(abs(sq_2-ln_2*ln_2/nrun)/max(nrun-1,1))
let sigma_4=sqrt(abs(sq_4-ln_4*ln_4/nrun)/max(nrun-1,1))
let sigma_d=sqrt(max(sq_d-ln_d*ln_d/nrun,0)/max(nrun-1,1))
echo RESULT c_1 $f1
echo RESULT c_2 $f2
echo RESULT c_4 $f4
echo RESULT shift_1 $&mean_1
echo RESULT shift_2 $&mean_2
echo RESULT shift_4 $&mean_4
echo RESULT sigma_1 $&sigma_1
echo RESULT sigma_2 $&sigma_2
echo RESULT sigma_4 $&sigma_4
echo RESULT sigma_d $&sigma_d
echo RESULT n $&nrun
.endc
.end
