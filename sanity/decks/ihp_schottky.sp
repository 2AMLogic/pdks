* SG13G2 process specification 2.10, schottky_nbl1 A C S.
.lib "@MODELS@/cornerDIO.lib" dio_tt
.temp @TEMP@
.options reltol=1e-6 abstol=1e-14
.param w_um=0.3 l_um=1 area_um2={w_um*l_um}
Ifwd 0 af {100u*area_um2}
Xfwd af 0 0 schottky_nbl1 w={w_um*1u} l={l_um*1u}
Vrev ar 0 -2.5
Xrev ar 0 0 schottky_nbl1 w={w_um*1u} l={l_um*1u}
.csparam area_um2={area_um2}
.control
op
let vf = v(af)
let jr = -i(Vrev)*1e6/const.area_um2
echo RESULT vfnbl1 $&vf
echo RESULT irnbl1 $&jr
quit
.endc
.end
