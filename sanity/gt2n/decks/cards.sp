* GT2N: every n-FET and p-FET card at its nominal bias (template; filled in
* by sanity/gt2n/checks.py). Source and substrate at 0 V, so a p-FET takes
* negative gate and drain voltages. "on" is |Vgs| = |Vds| = VDD and "off"
* is the gate at 0 V. The twenty reference devices use their card's geometry.
.temp @TEMP@
@HEADER@
@DEVICES@
* Two copies of the first n-FET share its drain and gate bias.
Nstack d1 g1 0 0 @GEOMETRY_MODEL@ nfin=6
Nlong d1 g1 0 0 @GEOMETRY_MODEL@ l=28n
.control
@PRE@
op
@MEASURE_ON@
let stack_nfin = @nstack[nfin]
let stack_ids = @nstack[ids]
let long_l = @nlong[l]
let long_ids = @nlong[ids]
echo RESULT stack_nfin $&stack_nfin
echo RESULT stack_ids $&stack_ids
echo RESULT long_l $&long_l
echo RESULT long_ids $&long_ids
* --- gate off
@GATE_OFF@
op
@MEASURE_OFF@
.endc
.end
