* The pinned nfet_06v0 card against a scratch copy of it with version=4.6
* (template; filled in by sanity/gf180mcu/checks.py). Both at the W, L and
* Vds of reference.BSIM46, Vsb = 0, 25 C; the gate of each is swept 0 ..
* Vds and each drain current is written as two columns, the swept voltage
* and the current. The copy is written by the checks into their run
* directory from the card itself; the installed library is not touched.
.include "@MODELS@/design.spice"
.lib "@MODELS@/sm141064.spice" typical
.include "@FORCED@"
.temp @TEMP@
vd1 d1 0 @VDS@
vg1 g1 0 0
vd2 d2 0 @VDS@
vg2 g2 0 0
@PINNED@
@COPY@
.control
dc vg1 0 @VDS@ @VSTEP@
wrdata @OUT@.45 i(vd1)
dc vg2 0 @VDS@ @VSTEP@
wrdata @OUT@.46 i(vd2)
.endc
.end
