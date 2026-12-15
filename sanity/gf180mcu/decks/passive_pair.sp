* Default per-instance mismatch at 25 C. Each seed re-parses both instances.
.include "@MODELS@/design.spice"
.param sw_stat_global=0 sw_stat_mismatch=1
.lib "@MODELS@/sm141064.spice" res_statistical
.lib "@MODELS@/sm141064.spice" mimcap_statistical
.lib "@MODELS@/sm141064.spice" cap_mim
.temp 25
v1 a 0 dc @VDC@ ac 1
v2 b 0 dc @VDC@ ac 1
x1 a 0 @DEVICE@
x2 b 0 @DEVICE@
.control
set numdgt=15
foreach seed @SEEDS@
  setseed $seed
  reset
  @ANALYSIS@
  let value1 = @VALUE1@
  let value2 = @VALUE2@
  print value1 value2
  destroy $curplot
end
quit
.endc
.end
