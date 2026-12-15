* IHP MIM capacitor mismatch (template; filled in by sanity/ihp_spec.py)
*
* Two instances of cap_cmim: a is @WA@ x @WA@ um (the A.k square), b is
* @WB@ x @WB@ um, a quarter of that area. V = 0, f = 100 kHz (A.k), 27 C.
* The library section @LIB@ of cornerCAP.lib is cap_typ (no mismatch:
* capacitors_mod.lib) or cap_typ_mismatch (capacitors_mod_mismatch.lib);
* MM = @MM@ is passed to mm_ok explicitly.
*
* capacitors_mod_mismatch.lib draws, per instance and per parse,
*   cap_carea_mm = agauss(1, 0.01, (mm_ok != 1 ? 0 : 1))
*   C1 1 MINUS cmim_core l=l/sf w=w/sf scale='(1+(cap_carea_mm-1)/sqrt(l*w*1e12))'
* (lines 58-60): a relative capacitance spread of 0.01 / sqrt(area in um^2),
* i.e. a Pelgrom coefficient of 1 %um, and exactly none when mm_ok != 1,
* because ngspice's agauss returns its nominal when the third argument is 0.
*
* What it reports, over N = @N@ samples (C from the imaginary part of the
* AC current):
*  - sigma_a, sigma_b: standard deviation of ln C.
*  - shift_*: mean of ln C minus ln of the caller's nominal capacitance for
*    that instance (CTYP_A, CTYP_B in F, from the cap_typ run; 1 gives the
*    plain mean). The per-sample value is formed as this small difference
*    before it leaves the AC plot, because ngspice's $& substitution carries
*    six significant digits only.
*  - c_*: the capacitance of the last sample, in F (the cap_typ run is
*    N = 1, so this is the nominal capacitance the caller passes back).
* ngspice evaluates the draw once per parse, so the deck re-parses with
* `reset` for every sample, in one process; `setseed` + `reset` before the
* loop makes the run reproducible.
.lib "@MODELS@/cornerCAP.lib" @LIB@
.temp 27
.options reltol=1e-6 vntol=1e-9 abstol=1e-13
va na 0 dc 0 ac 1
Xa na 0 cap_cmim w=@WA@u l=@WA@u mm_ok=@MM@
vb nb 0 dc 0 ac 1
Xb nb 0 cap_cmim w=@WB@u l=@WB@u mm_ok=@MM@
.control
setplot const
let nrun=@N@
let ln_a=0
let sq_a=0
let ln_b=0
let sq_b=0
let k=0
setseed @SEED@
reset
while k < nrun
  ac lin 1 100k 100k
  let ca=-imag(i(va))/(2*pi*100e3)
  let cb=-imag(i(vb))/(2*pi*100e3)
  set fa=$&ca
  set fb=$&cb
  let sa=log(ca)-log(@CTYP_A@)
  let sb=log(cb)-log(@CTYP_B@)
  set ta=$&sa
  set tb=$&sb
  setplot const
  let ln_a=ln_a+$ta
  let sq_a=sq_a+$ta*$ta
  let ln_b=ln_b+$tb
  let sq_b=sq_b+$tb*$tb
  reset
  let k=k+1
end
setplot const
let mean_a=ln_a/nrun
let mean_b=ln_b/nrun
let sigma_a=sqrt(abs(sq_a-ln_a*ln_a/nrun)/max(nrun-1,1))
let sigma_b=sqrt(abs(sq_b-ln_b*ln_b/nrun)/max(nrun-1,1))
echo RESULT c_a $fa
echo RESULT c_b $fb
echo RESULT shift_a $&mean_a
echo RESULT shift_b $&mean_b
echo RESULT sigma_a $&sigma_a
echo RESULT sigma_b $&sigma_b
echo RESULT n $&nrun
.endc
.end
