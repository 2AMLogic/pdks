* GT2N 11-stage ring oscillator (template; filled in by sanity/gt2n/checks.py)
*
* Eleven inverters of the upstream cell gt2_6t_inv_x1 of one card (the
* card's own n-FET and p-FET, 14 nm gate, 3 sheets) in a loop, each loaded
* only by the next stage's gate. Pre-layout: no wire RC. Two nodes are given
* a start-up state and the rest start at 0. The voltage of n1 is written
* out; the crossings, the period and the amplitude are read from it by
* sanity/gt2n/checks.py (definitions: sanity/gt2n/reference.py).
.lib "@MODELS@" tt
.temp @TEMP@
.subckt inv in out vdd
Nn out in 0 0 @CARD@_nmos
Np out in vdd vdd @CARD@_pmos
.ends
vdd vdd 0 @VDD@
X1  n1  n2  vdd inv
X2  n2  n3  vdd inv
X3  n3  n4  vdd inv
X4  n4  n5  vdd inv
X5  n5  n6  vdd inv
X6  n6  n7  vdd inv
X7  n7  n8  vdd inv
X8  n8  n9  vdd inv
X9  n9  n10 vdd inv
X10 n10 n11 vdd inv
X11 n11 n1  vdd inv
.ic v(n1)=0 v(n2)=@VDD@
.control
pre_osdi '@OSDI@'
tran @TSTEP@ @TSTOP@ @TSTEP@ uic
wrdata ring11.ring v(n1)
.endc
.end
