* IHP MoM capacitors in the mismatch corner (template; filled in by
* sanity/ihp_spec.py)
*
* cap_cmomi (interdigitated) and cap_cmomf (metal fringe), 5 x 5 um (their
* defaults), V = 0, f = 100 kHz, 27 C, in cap_typ_mismatch of cornerCAP.lib:
* the section a user would expect to carry mismatch. It carries none for
* these two devices (SG13CMOS5L: cornerCAP.lib, lines 29-37; SG13G2 from
* IHP-Open-PDK v.0.4.0: capacitors_mod_mismatch.lib, lines 20-36, which the
* section includes): neither has a characterised mismatch spread, and the
* section includes the nominal wrappers (cap_cmomi.lib, cap_cmomf.lib),
* whose mm_ok is documented there as a no-op. Their OSDI models have to be
* loaded (the installed spiceinit). This deck shows it: over N = @N@
* samples (one process, `reset` per sample, `setseed` + `reset` first) the
* capacitance does not move.
*  - c_i, c_f: the capacitance of the last sample, in F.
*  - sigma_i, sigma_f: standard deviation of ln C over the samples.
.lib "@MODELS@/cornerCAP.lib" cap_typ_mismatch
.temp 27
.options reltol=1e-6 vntol=1e-9 abstol=1e-13
vi gi 0 dc 0 ac 1
Xi gi 0 cap_cmomi mm_ok=1
vf gf 0 dc 0 ac 1
Xf gf 0 cap_cmomf mm_ok=1
.control
setplot const
let nrun=@N@
let ln_i=0
let sq_i=0
let ln_f=0
let sq_f=0
let k=0
setseed @SEED@
reset
while k < nrun
  ac lin 1 100k 100k
  let ci=-imag(i(vi))/(2*pi*100e3)
  let cf=-imag(i(vf))/(2*pi*100e3)
  set ac_plot=$curplot
  setplot const
  * Read capacitances directly from the AC plot to retain full precision.
  let ci={$ac_plot}.ci
  let cf={$ac_plot}.cf
  if k = 0
    let ci_ref=ci
    let cf_ref=cf
  end
  let li=log(ci/ci_ref)
  let lf=log(cf/cf_ref)
  let ln_i=ln_i+li
  let sq_i=sq_i+li*li
  let ln_f=ln_f+lf
  let sq_f=sq_f+lf*lf
  reset
  let k=k+1
end
setplot const
let sigma_i=sqrt(max(sq_i-ln_i*ln_i/nrun,0)/max(nrun-1,1))
let sigma_f=sqrt(max(sq_f-ln_f*ln_f/nrun,0)/max(nrun-1,1))
echo RESULT c_i $&ci
echo RESULT c_f $&cf
echo RESULT sigma_i $&sigma_i
echo RESULT sigma_f $&sigma_f
echo RESULT n $&nrun
.endc
.end
