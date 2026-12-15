* IHP MOS capacitor mismatch (template; filled in by sanity/ihp_spec.py)
*
* Six instances, 27 C, C from the imaginary part of the AC current at 100 kHz:
*   sg13_moscap_n (gate on s, 10 x 10 um m = 1: a; 5 x 5 um m = 1: b;
*   10 x 10 um m = 4: m) and sg13_moscap_p the same (gate on nw).
* The n gates sit at @VN@ V and the p gates at @VP@ V, the steep part of the
* inversion edge. The library section @LIB@ of cornerMOSCAP.lib is moscap_tt
* (no mismatch: sg13g2_moscap_mod.lib) or moscap_tt_mismatch
* (sg13g2_moscap_mod_mismatch.lib, with sg13g2_moscap_mismatch.lib, which
* holds the coefficients). MM = @MM@ is passed to mm_ok explicitly.
*
* sg13g2_moscap_mod_mismatch.lib draws, per instance and per parse, for its
* PSP 103 card (lines 30-38 n, 46-54 p):
*   delvto = agauss(0, sg13g2_moscap_{n,p}_delvto_mm/sqrt(m*l*w*1e12), (mm_ok != 1 ? 0 : 1))
*   factuo = agauss(1, sg13g2_moscap_{n,p}_factuo_mm/sqrt(m*l*w*1e12), (mm_ok != 1 ? 0 : 1))
*   w = agauss(w, sg13g2_moscap_{n,p}_dw_mm, (mm_ok != 1 ? 0 : 1)), l likewise with _dl_mm
* the four terms of the sg13_lv_{n,p}mos transistor wrappers, with the LV
* MOS coefficients.
*
* What it measures, per sample: delvto shifts the C-V curve sideways (PSP
* adds DELVTO to the flat-band voltage, PSP103_macrodefs.include line 358),
* so at a fixed gate voltage the capacitance moves along the curve's own
* slope. With C(V) = g(V - delvto) the horizontal displacement is, to first
* order, (Ctyp - C) / C'typ, where Ctyp and C'typ are the caller's nominal
* capacitance and slope at this voltage (CTYP_<i> in F, GP_<i> in F/V, from
* the moscap_tt run at this voltage and 5 mV either side). A change of w or l
* scales the curve vertically and moves the displacement too, by C/C'typ
* times its relative size; the caller accounts for it with the same slope.
* factuo moves no charge and leaves C alone.
*  - c_<i>: the capacitance of the last sample, in F.
*  - shift_<i>: mean displacement (V); sigma_<i>: its standard deviation (V).
* ngspice evaluates the draws once per parse, so the deck re-parses with
* `reset` for every sample, in one process; `setseed` + `reset` before the
* loop makes the run reproducible.
.lib "@MODELS@/cornerMOSCAP.lib" @LIB@
.temp 27
.options reltol=1e-6 vntol=1e-9 abstol=1e-13
vs s 0 0
vn nw 0 0
vna gna 0 dc @VN@ ac 1
Xna gna s sg13_moscap_n w=@WA@u l=@WA@u m=1 mm_ok=@MM@
vnb gnb 0 dc @VN@ ac 1
Xnb gnb s sg13_moscap_n w=@WB@u l=@WB@u m=1 mm_ok=@MM@
vnm gnm 0 dc @VN@ ac 1
Xnm gnm s sg13_moscap_n w=@WA@u l=@WA@u m=@MA@ mm_ok=@MM@
vpa gpa 0 dc @VP@ ac 1
Xpa gpa nw sg13_moscap_p w=@WA@u l=@WA@u m=1 mm_ok=@MM@
vpb gpb 0 dc @VP@ ac 1
Xpb gpb nw sg13_moscap_p w=@WB@u l=@WB@u m=1 mm_ok=@MM@
vpm gpm 0 dc @VP@ ac 1
Xpm gpm nw sg13_moscap_p w=@WA@u l=@WA@u m=@MA@ mm_ok=@MM@
.control
setplot const
let nrun=@N@
let sum_na=0
let sq_na=0
let sum_nb=0
let sq_nb=0
let sum_nm=0
let sq_nm=0
let sum_pa=0
let sq_pa=0
let sum_pb=0
let sq_pb=0
let sum_pm=0
let sq_pm=0
let k=0
setseed @SEED@
reset
while k < nrun
  ac lin 1 100k 100k
  let c_na=-imag(i(vna))/(2*pi*100e3)
  let c_nb=-imag(i(vnb))/(2*pi*100e3)
  let c_nm=-imag(i(vnm))/(2*pi*100e3)
  let c_pa=-imag(i(vpa))/(2*pi*100e3)
  let c_pb=-imag(i(vpb))/(2*pi*100e3)
  let c_pm=-imag(i(vpm))/(2*pi*100e3)
  set fna=$&c_na
  set fnb=$&c_nb
  set fnm=$&c_nm
  set fpa=$&c_pa
  set fpb=$&c_pb
  set fpm=$&c_pm
  let sna=(@CTYP_NA@-c_na)/@GP_NA@
  let snb=(@CTYP_NB@-c_nb)/@GP_NB@
  let snm=(@CTYP_NM@-c_nm)/@GP_NM@
  let spa=(@CTYP_PA@-c_pa)/@GP_PA@
  let spb=(@CTYP_PB@-c_pb)/@GP_PB@
  let spm=(@CTYP_PM@-c_pm)/@GP_PM@
  set tna=$&sna
  set tnb=$&snb
  set tnm=$&snm
  set tpa=$&spa
  set tpb=$&spb
  set tpm=$&spm
  setplot const
  let sum_na=sum_na+$tna
  let sq_na=sq_na+$tna*$tna
  let sum_nb=sum_nb+$tnb
  let sq_nb=sq_nb+$tnb*$tnb
  let sum_nm=sum_nm+$tnm
  let sq_nm=sq_nm+$tnm*$tnm
  let sum_pa=sum_pa+$tpa
  let sq_pa=sq_pa+$tpa*$tpa
  let sum_pb=sum_pb+$tpb
  let sq_pb=sq_pb+$tpb*$tpb
  let sum_pm=sum_pm+$tpm
  let sq_pm=sq_pm+$tpm*$tpm
  reset
  let k=k+1
end
setplot const
let mean_na=sum_na/nrun
let mean_nb=sum_nb/nrun
let mean_nm=sum_nm/nrun
let mean_pa=sum_pa/nrun
let mean_pb=sum_pb/nrun
let mean_pm=sum_pm/nrun
let sigma_na=sqrt(abs(sq_na-sum_na*sum_na/nrun)/max(nrun-1,1))
let sigma_nb=sqrt(abs(sq_nb-sum_nb*sum_nb/nrun)/max(nrun-1,1))
let sigma_nm=sqrt(abs(sq_nm-sum_nm*sum_nm/nrun)/max(nrun-1,1))
let sigma_pa=sqrt(abs(sq_pa-sum_pa*sum_pa/nrun)/max(nrun-1,1))
let sigma_pb=sqrt(abs(sq_pb-sum_pb*sum_pb/nrun)/max(nrun-1,1))
let sigma_pm=sqrt(abs(sq_pm-sum_pm*sum_pm/nrun)/max(nrun-1,1))
echo RESULT c_na $fna
echo RESULT c_nb $fnb
echo RESULT c_nm $fnm
echo RESULT c_pa $fpa
echo RESULT c_pb $fpb
echo RESULT c_pm $fpm
echo RESULT shift_na $&mean_na
echo RESULT shift_nb $&mean_nb
echo RESULT shift_nm $&mean_nm
echo RESULT shift_pa $&mean_pa
echo RESULT shift_pb $&mean_pb
echo RESULT shift_pm $&mean_pm
echo RESULT sigma_na $&sigma_na
echo RESULT sigma_nb $&sigma_nb
echo RESULT sigma_nm $&sigma_nm
echo RESULT sigma_pa $&sigma_pa
echo RESULT sigma_pb $&sigma_pb
echo RESULT sigma_pm $&sigma_pm
echo RESULT n $&nrun
.endc
.end
