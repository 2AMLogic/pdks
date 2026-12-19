* IHP npn13G2 HBT mismatch (template; filled in by sanity/ihp_spec.py)
*
* Two instances at VBE = 0.7 V, VCB = 0 (the A.n / A.ai bias), 27 C:
*   X1: Nx = 1 (one emitter)    X4: Nx = 4 (four emitters)
* The library section @LIB@ of cornerHBT.lib is hbt_typ (no mismatch) or
* hbt_typ_mismatch; MM = @MM@ is passed to mm_ok explicitly. ngspice
* evaluates a subcircuit's model expressions when the instance is expanded,
* so a `.param` line after the .lib line replaces a parameter the section
* defines. @OVERRIDE@ is such a line for the caller's sensitivity runs (the
* corner's vbic_<p> multiplier of one model parameter), or a comment.
*
* Two statistical models share this deck (sanity/ihp_spec.py reads the one
* the section includes):
*  - IHP-Open-PDK v.0.4.0, sg13g2_hbt_mod.lib (lines 50-69): ten terms per
*    instance and parse, for p in is, ibei, iben, cje, cjc, cjcp, re, rcx,
*    rbx and tf,
*      <p>_mm     = agauss(1, <p>_var_mm, (mm_ok != 1 ? 0 : 1))
*      <p>_fac_mm = 1 + mm_ok * (<p>_mm - 1) / sqrt(m * Nx)
*    a relative spread <p>_var_mm (cornerHBT.lib hbt_typ_mismatch) that
*    scales as 1/sqrt(m * Nx). Nine factors multiply their VBIC parameter;
*    iben's is drawn and left unused (the card's iben line has no factor).
*  - v0.3.0, sg13g2_hbt_mod_mismatch.lib (lines 49-50): one term,
*      qarea = agauss(1, 0.1, (mm_ok != 1 ? 0 : 1))
*      Qnpn13G2 c b e s1 t npn13G2_NX_vbic dtemp=dtemp m=1 area=qarea
*    the VBIC area factor: a 10 %, 1 sigma spread of every current and
*    capacitance (the resistances divide by it), with no Nx scaling. A
*    current at fixed VBE follows it (to first order), and beta = Ic / Ib
*    does not depend on it.
* MM != 1 draws nothing (ngspice's agauss returns its nominal when the
* third argument is 0).
*
* What it reports, over N = @N@ samples:
*  - sigma_ic1, sigma_ic4: standard deviation of ln Ic of X1 and X4.
*  - sigma_beta1, sigma_beta4: standard deviation of ln beta = ln (Ic / Ib).
*  - shift_ic1, shift_ic4, shift_beta1, shift_beta4: mean log current or
*    gain relative to the caller's nominal for that instance. ICTYP_1 and
*    ICTYP_4 are in A, and BETATYP_1 and BETATYP_4 are log gains. The deck
*    centers each sample in the operating-point plot because ngspice's
*    $& substitution carries only six significant digits.
*  - ic_1, ic_4: the collector current of the last sample, in A, and
*    lnbeta_1, lnbeta_4: ln beta of it (the hbt_typ run is N = 1 with
*    BETATYP = 0, so these are the nominal values the caller passes back).
* ngspice evaluates each draw once per parse, so the deck re-parses with
* `reset` for every sample, in one process; `setseed` + `reset` before the
* loop makes the run reproducible.
.lib "@MODELS@/cornerHBT.lib" @LIB@
@OVERRIDE@
.temp 27
.options reltol=1e-6 vntol=1e-9 abstol=1e-13
vc1 c1 0 0.7
vb1 b1 0 0.7
X1 c1 b1 0 0 npn13G2 Nx=1 mm_ok=@MM@
vc4 c4 0 0.7
vb4 b4 0 0.7
X4 c4 b4 0 0 npn13G2 Nx=4 mm_ok=@MM@
.control
setplot const
let nrun=@N@
let ln_1=0
let sq_1=0
let ln_4=0
let sq_4=0
let lb_1=0
let qb_1=0
let lb_4=0
let qb_4=0
let k=0
setseed @SEED@
reset
while k < nrun
  op
  let ic1=abs(i(vc1))
  let ib1=abs(i(vb1))
  let ic4=abs(i(vc4))
  let ib4=abs(i(vb4))
  set f1=$&ic1
  set f4=$&ic4
  let s1=log(ic1)-log(@ICTYP_1@)
  let s4=log(ic4)-log(@ICTYP_4@)
  let lnbeta1=log(ic1/ib1)
  let lnbeta4=log(ic4/ib4)
  let b1=lnbeta1-@BETATYP_1@
  let b4=lnbeta4-@BETATYP_4@
  set t1=$&s1
  set t4=$&s4
  set tb=$&b1
  set tg=$&b4
  set last_lnbeta1=$&lnbeta1
  set last_lnbeta4=$&lnbeta4
  setplot const
  let ln_1=ln_1+$t1
  let sq_1=sq_1+$t1*$t1
  let ln_4=ln_4+$t4
  let sq_4=sq_4+$t4*$t4
  let lb_1=lb_1+$tb
  let qb_1=qb_1+$tb*$tb
  let lb_4=lb_4+$tg
  let qb_4=qb_4+$tg*$tg
  reset
  let k=k+1
end
setplot const
let mean_1=ln_1/nrun
let mean_4=ln_4/nrun
let mean_b1=lb_1/nrun
let mean_b4=lb_4/nrun
let sigma_ic1=sqrt(abs(sq_1-ln_1*ln_1/nrun)/max(nrun-1,1))
let sigma_ic4=sqrt(abs(sq_4-ln_4*ln_4/nrun)/max(nrun-1,1))
let sigma_beta1=sqrt(abs(qb_1-lb_1*lb_1/nrun)/max(nrun-1,1))
let sigma_beta4=sqrt(abs(qb_4-lb_4*lb_4/nrun)/max(nrun-1,1))
echo RESULT ic_1 $f1
echo RESULT ic_4 $f4
echo RESULT lnbeta_1 $last_lnbeta1
echo RESULT lnbeta_4 $last_lnbeta4
echo RESULT shift_ic1 $&mean_1
echo RESULT shift_ic4 $&mean_4
echo RESULT shift_beta1 $&mean_b1
echo RESULT shift_beta4 $&mean_b4
echo RESULT sigma_ic1 $&sigma_ic1
echo RESULT sigma_ic4 $&sigma_ic4
echo RESULT sigma_beta1 $&sigma_beta1
echo RESULT sigma_beta4 $&sigma_beta4
echo RESULT n $&nrun
.endc
.end
