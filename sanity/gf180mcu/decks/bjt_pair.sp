* Matched vertical BJTs at fixed forward-active bias, 25 C.
.include "@MODELS@/design.spice"
.param sw_stat_global=0 sw_stat_mismatch=@MM@
.lib "@MODELS@/sm141064.spice" bjt_statistical
.temp 25
.options reltol=1e-8 abstol=1e-15
vc1 c1 0 '@POL@*1.0'
vc2 c2 0 '@POL@*1.0'
vb1 b1 0 '@POL@*0.70'
vb2 b2 0 '@POL@*0.70'
x1 c1 b1 0 @SUBSTRATE@ @DEV@ par=@PAR@
x2 c2 b2 0 @SUBSTRATE@ @DEV@ par=@PAR@
.control
set numdgt=15
foreach seed @SEEDS@
  setseed $seed
  repeat @N@
    reset
    op
    let ic1 = -(@POL@)*i(vc1)
    let ic2 = -(@POL@)*i(vc2)
    let beta1 = i(vc1)/i(vb1)
    let beta2 = i(vc2)/i(vb2)
    print ic1 ic2 beta1 beta2
    destroy $curplot
  end
end
quit
.endc
.end
