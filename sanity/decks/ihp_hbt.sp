* IHP HBT checks, one type per run (template; filled in by sanity/ihp_spec.py)
*   X1: one emitter, VBE = 0.7 V, VCB = 0      -> BETA, IC07 (A.n, A.ai)
*   X2: one emitter, IB held at X1's, VCE swept -> VA (A.o)
*   X4: four emitters, VCE = 1.2 V, VBE swept  -> |h21| and U at 40 GHz (A.s)
.lib "@MODELS@/cornerHBT.lib" hbt_typ
.temp @TEMP@
.param vbe=0.85
vc1 c1 0 0.7
vb1 b1 0 0.7
X1 c1 b1 0 0 @DEV@ Nx=1 @GEOM@
ib2 0 b2 1n
vc2 c2 0 0.9
X2 c2 b2 0 0 @DEV@ Nx=1 @GEOM@
vc4 c4 0 dc 1.2 ac 0
vb4 b4 0 dc {vbe} ac 1
X4 c4 b4 0 0 @DEV@ Nx=4 @GEOM@
.control
op
echo "RESULT ic07 $&@vc1[i]"
echo "RESULT ib07 $&@vb1[i]"
let ib = -@vb1[i]
alter ib2 dc = $&ib
alter vc2 dc = 0.7
op
echo "RESULT ic_va_lo $&@vc2[i]"
alter vc2 dc = 0.9
op
echo "RESULT ic_va $&@vc2[i]"
alter vc2 dc = 1.1
op
echo "RESULT ic_va_hi $&@vc2[i]"
foreach v @SWEEP@
  alterparam vbe=$v
  reset
* port 1 (base) driven: y11, y21
  alter vb4 ac = 1
  alter vc4 ac = 0
  ac lin 1 40e9 40e9
  let y11 = -i(vb4)
  let y21 = -i(vc4)
  set p1 = $curplot
* port 2 (collector) driven: y12, y22
  alter vb4 ac = 0
  alter vc4 ac = 1
  ac lin 1 40e9 40e9
  let y12 = -i(vb4)
  let y22 = -i(vc4)
  let y11 = {$p1}.y11
  let y21 = {$p1}.y21
  let h21 = abs(y21/y11)
* Mason's unilateral gain
  let u = abs(y21-y12)^2/(4*(real(y11)*real(y22)-real(y12)*real(y21)))
  echo "RESULT_AC $v $&h21 $&u"
end
.endc
.end
