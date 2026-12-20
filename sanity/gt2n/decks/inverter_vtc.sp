* GT2N inverter transfer curve (template; filled in by sanity/gt2n/checks.py)
*
* The upstream cell gt2_6t_inv_x1 of one card (cdl/gt2_6t_<W>_<VT>.cdl): one
* n-FET and one p-FET, each the card's own device (l = 14 nm, 3 sheets, the
* card's sheet width). VDD 0.7 V, 25 C, the output unloaded, no wire. The
* input is swept from 0 to VDD and the output written out. The supply current
* is written out too: at vin = 0 it is the n-FET's off-current, at vin = VDD
* the p-FET's.
.lib "@MODELS@" tt
.temp @TEMP@
vdd vdd 0 @VDD@
vin a 0 0
Np y a vdd vdd @CARD@_pmos
Nn y a 0 0 @CARD@_nmos
.control
pre_osdi '@OSDI@'
dc vin 0 @VDD@ 0.001
wrdata @OUT@.vtc v(y)
wrdata @OUT@.idd i(vdd)
.endc
.end
