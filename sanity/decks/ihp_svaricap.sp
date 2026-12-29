* SG13G2 2.11 / SG13CMOS5L 2.2.4. Differential gate port, 1 V AC.
.lib "@MODELS@/cornerMOShv.lib" mos_tt
.temp @TEMP@
Vwell w 0 3.5
Vg1 g1 w dc @BIAS@ ac 0.5
Vg2 g2 w dc @BIAS@ ac 0.5 180
Xvar g1 w g2 0 sg13_hv_svaricap w=@W@u l=@L@u Nx=@NX@
.control
ac lin 1 15.8G 15.8G
let idiff = (i(Vg2)-i(Vg1))/2
let zdiff = v(g1,g2)/idiff
let c_ff = -1e15/(2*pi*real(frequency)*imag(zdiff))
let q = -imag(zdiff)/real(zdiff)
echo RESULT c_ff $&c_ff
echo RESULT q $&q
quit
.endc
.end
