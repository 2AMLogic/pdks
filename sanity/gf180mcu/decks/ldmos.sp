* GF180MCU 10 V asymmetric LDMOS, one device (template; filled in by checks.py)
* Source and bulk at 0 V; a pFET gets negative bias values. Each sweep is two
* columns, gate voltage and drain supply current.
* vg_lin   Id-Vg at Vds = @VLIN@    (Vtlin)
* vg_idlin Id-Vg at Vds = @VIDLIN@  (Idlin)
* vg_sat   Id-Vg at Vds = @VSAT@    (Idsat)
* vg_off   Id-Vg at Vds = @VOFF@    (Ioff, read at Vg = 0)
.include "@MODELS@/design.spice"
.lib "@MODELS@/smbb000149.spice" @CORNER@
.temp @TEMP@
vd d 0 0
vg g 0 0
X1 d g 0 0 @DEV@ w=@W@u l=@L@u nf=1
.control
set wr_singlescale
alter vd dc = @VLIN@
dc vg 0 @VG@ @VSTEP@
wrdata @OUT@.vg_lin i(vd)
alter vd dc = @VIDLIN@
dc vg 0 @VG@ @VSTEP@
wrdata @OUT@.vg_idlin i(vd)
alter vd dc = @VSAT@
dc vg 0 @VG@ @VSTEP@
wrdata @OUT@.vg_sat i(vd)
alter vd dc = @VOFF@
dc vg 0 @VG@ @VSTEP@
wrdata @OUT@.vg_off i(vd)
.endc
.end
