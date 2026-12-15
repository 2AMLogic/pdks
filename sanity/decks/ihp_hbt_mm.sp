* IHP npn13G2 HBT mismatch (template; filled in by sanity/ihp_spec.py)
*
* Two instances at VBE = 0.7 V, VCB = 0 (the A.n / A.ai bias), 27 C:
*   X1: Nx = 1 (one emitter)    X4: Nx = 4 (four emitters)
* The library section @LIB@ of cornerHBT.lib is hbt_typ (no mismatch:
* sg13g2_hbt_mod.lib) or hbt_typ_mismatch (sg13g2_hbt_mod_mismatch.lib);
* MM = @MM@ is passed to mm_ok explicitly.
*
* sg13g2_hbt_mod_mismatch.lib draws, per instance and per parse, one term
* (lines 49-50):
*   qarea = agauss(1, 0.1, (mm_ok != 1 ? 0 : 1))
*   Qnpn13G2 c b e s1 t npn13G2_NX_vbic dtemp=dtemp m=1 area=qarea
* the VBIC area factor: a 10 %, 1 sigma spread of every current and
* capacitance (the resistances divide by it), with no Nx scaling at all. A
* current at fixed VBE follows it (to first order), and beta = Ic / Ib does
* not depend on it. MM != 1 draws nothing (ngspice's agauss returns its
* nominal when the third argument is 0).
*
* What it reports, over N = @N@ samples:
*  - sigma_ic1, sigma_ic4: standard deviation of ln Ic of X1 and X4.
*  - shift_ic1, shift_ic4: mean of ln Ic minus ln of the caller's nominal
*    Ic for that instance (ICTYP_1, ICTYP_4 in A, from the hbt_typ run; 1
*    gives the plain mean). The per-sample value is formed as this small
*    difference before it leaves the operating-point plot, because ngspice's
*    $& substitution carries six significant digits only.
*  - ic_*: the collector current of the last sample, in A (the hbt_typ run
*    is N = 1, so this is the nominal current the caller passes back), and
*    lnbeta_1: ln beta of it, the caller's BETATYP_1 (BETATYP_1 = 0 in the
*    hbt_typ run gives the plain value).
*  - sigma_beta1: standard deviation of ln beta of X1, which the area term
*    leaves unchanged (Ic and Ib scale alike).
* ngspice evaluates the draw once per parse, so the deck re-parses with
* `reset` for every sample, in one process; `setseed` + `reset` before the
* loop makes the run reproducible.
.lib "@MODELS@/cornerHBT.lib" @LIB@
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
let k=0
setseed @SEED@
reset
while k < nrun
  op
  let ic1=abs(i(vc1))
  let ib1=abs(i(vb1))
  let ic4=abs(i(vc4))
  set f1=$&ic1
  set f4=$&ic4
  let s1=log(ic1)-log(@ICTYP_1@)
  let s4=log(ic4)-log(@ICTYP_4@)
  let b1=log(ic1/ib1)-@BETATYP_1@
  set t1=$&s1
  set t4=$&s4
  set tb=$&b1
  set fb=$&b1
  setplot const
  let ln_1=ln_1+$t1
  let sq_1=sq_1+$t1*$t1
  let ln_4=ln_4+$t4
  let sq_4=sq_4+$t4*$t4
  let lb_1=lb_1+$tb
  let qb_1=qb_1+$tb*$tb
  reset
  let k=k+1
end
setplot const
let mean_1=ln_1/nrun
let mean_4=ln_4/nrun
let sigma_ic1=sqrt(abs(sq_1-ln_1*ln_1/nrun)/max(nrun-1,1))
let sigma_ic4=sqrt(abs(sq_4-ln_4*ln_4/nrun)/max(nrun-1,1))
let sigma_beta1=sqrt(abs(qb_1-lb_1*lb_1/nrun)/max(nrun-1,1))
echo RESULT ic_1 $f1
echo RESULT ic_4 $f4
echo RESULT lnbeta_1 $fb
echo RESULT shift_ic1 $&mean_1
echo RESULT shift_ic4 $&mean_4
echo RESULT sigma_ic1 $&sigma_ic1
echo RESULT sigma_ic4 $&sigma_ic4
echo RESULT sigma_beta1 $&sigma_beta1
echo RESULT n $&nrun
.endc
.end
