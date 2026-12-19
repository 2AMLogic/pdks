* IHP resistor mismatch (template; filled in by sanity/ihp_spec.py)
*
* Three instances of @RES@: a is @WA@ x @LA@ um, m = 1 (the A.i stripe);
* b is @WB@ x @LB@ um, m = 1, a hundredth of that area; m is the a
* geometry with m = @MA@ stripes in parallel. 0.5 V across each (A.i), bn
* at 0 V, 27 C. The library section @LIB@ of cornerRES.lib is res_typ (no
* mismatch) or res_typ_mismatch; each includes the resistor library the
* release keeps its mismatch terms in, and MM = @MM@ is passed to mm_ok
* explicitly because its default differs between the trees (v0.3.0: 1;
* SG13CMOS5L dev and v.0.4.0: 0):
*   v0.3.0       res_typ -> resistors_mod.lib (sw_mman = 0),
*                res_typ_mismatch -> resistors_mod_mismatch.lib
*   dev 8e07a1f1 res_typ -> resistors_mod.lib,
*                res_typ_mismatch -> resistors_mod_mismatch.lib (sw_mman = 1)
*   v.0.4.0      both -> resistors_mod.lib, sw_mman = (mm_ok != 1 ? 0 : 1);
*                the sections differ in the corner's *_mm coefficients only
*
* r3_cmc draws, per instance and per parse, in its sw_mman = 1 branch
* (r3_cmc.va lines 400-426, drawn w and l because sw_mmgeo is 0):
*   weff = weff + nsmm_w * smm_w / sqrt(m * l)
*   leff = leff + nsmm_l * smm_l / sqrt(m * w)
*   rsh  = rsh * exp(0.01 * nsmm_rsh * smm_rsh / sqrt(m * l * w))
* with l, w in um, smm_rsh in %um and smm_w, smm_l in um^1.5. The wrapper
* sets nsmm_* = gauss(1, 1, s) (v0.3.0) or agauss(0, 1, s) (dev, v.0.4.0),
* s = 1 for mm_ok = 1 and 0 otherwise; ngspice's gauss/agauss return the
* nominal unchanged when their third argument is 0.
*
* What it reports, over N = @N@ samples:
*  - sigma_a, sigma_b, sigma_m: standard deviation of ln R, R = 0.5 / |I|.
*  - shift_*: mean of ln R minus ln of the caller's nominal resistance for
*    that instance (RTYP_A, RTYP_B, RTYP_M in ohm, from the res_typ run; 1
*    gives the plain mean). The per-sample value is formed as this small
*    difference before it leaves the operating-point plot, because ngspice's
*    $& substitution carries six significant digits only.
*  - r_*: the resistance of the last sample, in ohm (the res_typ run is
*    N = 1, so this is the nominal resistance the caller passes back).
* ngspice evaluates the draws once per parse, so the deck re-parses with
* `reset` for every sample, in one process; `setseed` + `reset` before the
* loop makes the run reproducible.
.lib "@MODELS@/cornerRES.lib" @LIB@
.temp 27
.options reltol=1e-6 vntol=1e-9 abstol=1e-13
va na 0 0.5
Xa na 0 0 @RES@ w=@WA@u l=@LA@u m=1 mm_ok=@MM@
vb nb 0 0.5
Xb nb 0 0 @RES@ w=@WB@u l=@LB@u m=1 mm_ok=@MM@
vm nm 0 0.5
Xm nm 0 0 @RES@ w=@WA@u l=@LA@u m=@MA@ mm_ok=@MM@
.control
setplot const
let nrun=@N@
let ln_a=0
let sq_a=0
let ln_b=0
let sq_b=0
let ln_m=0
let sq_m=0
let k=0
setseed @SEED@
reset
while k < nrun
  op
  let ra=0.5/abs(i(va))
  let rb=0.5/abs(i(vb))
  let rm=0.5/abs(i(vm))
  set fa=$&ra
  set fb=$&rb
  set fm=$&rm
  let sa=log(ra)-log(@RTYP_A@)
  let sb=log(rb)-log(@RTYP_B@)
  let sm=log(rm)-log(@RTYP_M@)
  set ta=$&sa
  set tb=$&sb
  set tm=$&sm
  setplot const
  let ln_a=ln_a+$ta
  let sq_a=sq_a+$ta*$ta
  let ln_b=ln_b+$tb
  let sq_b=sq_b+$tb*$tb
  let ln_m=ln_m+$tm
  let sq_m=sq_m+$tm*$tm
  reset
  let k=k+1
end
setplot const
let mean_a=ln_a/nrun
let mean_b=ln_b/nrun
let mean_m=ln_m/nrun
let sigma_a=sqrt(abs(sq_a-ln_a*ln_a/nrun)/max(nrun-1,1))
let sigma_b=sqrt(abs(sq_b-ln_b*ln_b/nrun)/max(nrun-1,1))
let sigma_m=sqrt(abs(sq_m-ln_m*ln_m/nrun)/max(nrun-1,1))
echo RESULT r_a $fa
echo RESULT r_b $fb
echo RESULT r_m $fm
echo RESULT shift_a $&mean_a
echo RESULT shift_b $&mean_b
echo RESULT shift_m $&mean_m
echo RESULT sigma_a $&sigma_a
echo RESULT sigma_b $&sigma_b
echo RESULT sigma_m $&sigma_m
echo RESULT n $&nrun
.endc
.end
