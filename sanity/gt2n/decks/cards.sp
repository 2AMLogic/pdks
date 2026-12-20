* GT2N: every n-FET and p-FET card at its nominal bias (template; filled in
* by sanity/gt2n/checks.py). Source and substrate at 0 V, so a p-FET takes
* negative gate and drain voltages. "on" is |Vgs| = |Vds| = VDD with each
* device at its card's own l and nfin; "off" is the gate at 0 V. The control
* block also reads four model parameters back from each card.
.temp @TEMP@
@HEADER@
@DEVICES@
.control
@PRE@
op
@MEASURE_ON@
* --- gate off
@GATE_OFF@
op
@MEASURE_OFF@
.endc
.end
