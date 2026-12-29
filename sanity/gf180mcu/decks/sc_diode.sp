* GF180MCU Schottky diode I-V (template; filled in by checks.py). Columns:
* anode voltage, supply current.
.include "@MODELS@/design.spice"
.lib "@MODELS@/sm141064.spice" @CORNER@
.temp @TEMP@
va a 0 0
@INSTANCE@
.control
set wr_singlescale
dc va @SWEEP@
wrdata @OUT@.iv i(va)
.endc
.end
