# IHP SG13CMOS5L (pinned upstream)

| | |
|---|---|
| What | IHP SG13CMOS5L, the 130 nm CMOS-only, 5-metal derivative of SG13G2 |
| Upstream | https://github.com/IHP-GmbH/IHP-Open-PDK, `dev` branch, `ihp-sg13cmos5l/` |
| Pin | IHP-Open-PDK dev commit `8e07a1f1` (the dev tip on 2026-10-05). SG13CMOS5L's MOS models and Verilog-A are symlinks into `../ihp-sg13g2`, so both directories are fetched. Release v0.3.0 predates SG13CMOS5L. Sparse, blob-filtered fetch, about 5 MB. |
| Licence | Apache-2.0: `LICENSE` here, verbatim (identical in both repositories). Bundled Verilog-A: PSP 103.8.2 and JUNCAP 200 (NXP Semiconductors, TU Delft and CEA terms in `releasenotesPSP103.8.2.txt`: modify, copy and redistribute; no charge for their code itself; acknowledge them in product documentation; keep the copyright notice, disclaimer and conditions, including with binaries), R3_CMC (ECL-2.0; `r3_cmc-*.txt` here, verbatim), MOSVAR (ASU / Si2 terms), cap_cmomi / cap_cmomf (Apache-2.0). |
| Adaptations | none to PDK files. Bootstrap compiles psp103, psp103_nqs, r3_cmc, mosvar, cap_cmomi and cap_cmomf to OSDI into `ihp-sg13cmos5l/ngspice/osdi/`. The repository's own prebuilt `cap_cmom*.osdi` are Linux x86-64 binaries and are not used. |
| Sanity checks | 240/240 passed, with 8 known deviations reported. |

For `sg13_hv_svaricap`, the differential gate port at 15.8 GHz gives
2.011, 3.101 and 3.653 fF/µm² and Q of 38.72, 31.44 and 27.77 at −3, 0
and +3 V respectively. All six are below the minima in section 2.2.4 of
the process specification. The geometry and port extraction are documented
in `sanity/ihp_spec.py`.

History: until 2026-09-23, SG13CMOS5L was a separate repository
(IHP-GmbH/ihp-sg13cmos5l, now archived) meant to be checked out inside
IHP-Open-PDK dev. This repo first pinned that layout (ihp-sg13cmos5l
`607e18d4` inside IHP-Open-PDK `34fd0c72`). Moving to the single dev commit
left every sanity-check value unchanged.

Release v.0.4.0 (`266cbed6`, 2026-11-19) carries SG13CMOS5L in the same
tree and contains this pin, 137 commits further on. In the files bootstrap
fetches, its MOS, MOSCAP, varactor and MoM capacitor libraries and all of
its Verilog-A are identical to `8e07a1f1`. The antenna-diode update changes
SG13CMOS5L's own `diodes.lib`, a regular file included by `cornerDIO.lib`
at line 20. The resistor changes reach SG13CMOS5L through symlinks to
SG13G2's `resistors_mod.lib`, `resistors_stat.lib` and `cornerRES.lib`.
`resistors_mod_mismatch.lib` is deleted (`1d12af5a`), and its symlink with
it, which is the file this PDK's resistor mismatch checks read. The tracked
`cap_cmom*.osdi` binaries are gone too; bootstrap does not use them.
SG13CMOS5L was not run at v.0.4.0. The SG13G2 comparison is in
`pdks/ihp-sg13g2/README.md`.

## Mismatch and noise

Neither IHP specification publishes a MOS matching coefficient, a noise
level, or a matching coefficient for any passive, so the checks
(`sanity/ihp_spec.py`, shared with SG13G2) are derived from the model files,
and the gaps are listed there. Files and lines are in IHP-Open-PDK dev
`8e07a1f1`: `ihp-sg13cmos5l/libs.tech/ngspice/models/` holds the PDK's own
files and symlinks into `ihp-sg13g2/libs.tech/ngspice/models/` of the same
commit (the MOS, varactor and resistor files are the latter). ngspice's
`agauss(nom, avar, sigma)` is `nom + avar/sigma · N(0,1)` and returns `nom`
when `sigma` is 0, so every term below is `agauss(..., (mm_ok != 1 ? 0 : 1))`:
`mm_ok = 1` draws, anything else draws nothing.

| | |
|---|---|
| Mismatch switch (MOS) | `.lib mos_tt_mismatch` (also `_ss`, `_ff`, `_sf`, `_fs`) includes `sg13g2_mos{lv,hv}_mismatch.lib` and `sg13g2_mos{lv,hv}_mod_mismatch.lib`; the instance parameter `mm_ok` (1 draws, 0 switches every term off) is the switch. Plain `mos_tt` has no mismatch. |
| Where (MOS) | `sg13_lv_nmos`, `sg13_lv_pmos`, `sg13_hv_nmos`, `sg13_hv_pmos` (subckts at lines 66 and 155 of each `*_mod_mismatch.lib`); all four are exercised. |
| Model (MOS) | `delvto = agauss(0, delvto_mm/sqrt(m*l*w*1e12), mm_ok)`, `factuo = agauss(1, factuo_mm/sqrt(m*l*w*1e12), mm_ok)`, `w`, `l` = `agauss(w, dw_mm, mm_ok)`, `agauss(l, dl_mm, mm_ok)` (metres). `delvto_mm`, `factuo_mm`, `dw_mm`, `dl_mm` per device: LV nMOS 3.9 mV µm, 0.5 %µm, 4 nm, 2 nm and HV nMOS 7 mV µm, 0.5 %µm, 3 nm, 3 nm (`*_mismatch.lib` lines 20-23); LV pMOS 2.2 mV µm, 0.33 %µm, 4 nm, 2 nm and HV pMOS 4.5 mV µm, 0.4 %µm, 3 nm, 3 nm (lines 25-28) |
| Resistors | `rsil`, `rppd`, `rhigh`: `.lib res_typ_mismatch` of `cornerRES.lib` (also `res_bcs_mismatch`, `res_wcs_mismatch`, `res_stat_mismatch`) includes `resistors_mod_mismatch.lib`, where each subcircuit sets `sw_mman = 1` and `nsmm_rsh`, `nsmm_w`, `nsmm_l = agauss(0, 1, (mm_ok != 1 ? 0 : 1))`, mean 0, so `mm_ok = 0` restores the `res_typ` resistance; `mm_ok` defaults to 0. r3_cmc draws per instance (`r3_cmc.va` 400-426): `rsh · exp(0.01 · nsmm_rsh · smm_rsh/sqrt(m·l·w))`, `weff + nsmm_w · smm_w/sqrt(m·l)`, `leff + nsmm_l · smm_l/sqrt(m·w)`, with the wrapper's `L`, `W` (leff = l, weff = w + dw_*_par, 0 in typ) in µm. The coefficients are corner parameters here (`cornerRES.lib` 65-73): `rsh_rsil_mm` 1.7, `rsh_rppd_mm` 2.0, `rsh_rhigh_mm` 5.0 %·µm, `dl_rsil_mm = dw_rsil_mm` 0.006, `dl_rppd_mm = dw_rppd_mm` 0.006, `dl_rhigh_mm = dw_rhigh_mm` 0.009 µm^1.5. Checked at 10×100 µm, 5×20 µm and m = 4: σ(ln R) 0.051 / 0.172 / 0.026 % for rsil (rppd 0.061 / 0.212 / 0.031 %, rhigh 0.15 / 0.54 / 0.077 %), within 3 sampling errors of the quadrature sum of the three terms. **Differs from SG13G2 v0.3.0**, whose `gauss(1, 1, s)` has mean 1 and whose `smm_rsh` are 1.2 / 1.5 / 5 %·µm with `smm_w = smm_l = 0.01` µm^1.5. |
| Varactor | `sg13_hv_svaricap`: no corner library of its own; `cornerMOShv.lib` `mos_*_mismatch` includes `sg13g2_svaricaphv_mod_mismatch.lib` (line 172), which draws `w = agauss(w, dw_mm, mm_ok)`, `l = agauss(l, dl_mm, mm_ok)` for each of its two MOS varactors (lines 73-80), with `dw_mm = dl_mm = 3e-9` m in `sg13g2_moshv_mismatch.lib` (lines 30-31). Absolute spreads on the drawn `w`, `l`: no 1/√(area) and no 1/√(Nx) factor. `mm_ok` defaults to 0 here (1 in v0.3.0). The capacitance is not ∝ `w·l` (`mosvar.va` 417-418, 460: `(l + DLQ)(w + DWQ)` plus a fringe, and a gate-to-gate coupling capacitance ∝ `w` in the wrapper), so the check takes dlnC/dlnw, dlnC/dlnl from `mos_tt` at `w`, `l` ± 1 % (0.786, 0.931) and expects their quadrature sum with dw/w, dl/l. Checked at 3×0.6 µm, 2 V, 100 kHz: σ(ln C) 0.43 % at Nx = 1, 0.46 % at Nx = 4, √2 times it for a pair. |
| MOS capacitors | `sg13_moscap_n` (gate on the substrate) and `sg13_moscap_p` (gate on the n-well): `.lib moscap_tt_mismatch` of `cornerMOSCAP.lib` (a symlink here) includes `sg13g2_moscap_mismatch.lib` and `sg13g2_moscap_mod_mismatch.lib`; `mm_ok` defaults to 1. The PSP card draws the four terms of the `sg13_lv_{n,p}mos` wrappers, `delvto`, `factuo` with `1/sqrt(m·l·w)` and absolute `w`, `l` (lines 30-38 n, 46-54 p), with the LV MOS coefficients (`sg13g2_moscap_mismatch.lib` 20-28: 3.9 mV µm, 0.5 %µm, 4 nm, 2 nm n; 2.2 mV µm, 0.33 %µm, 4 nm, 2 nm p). `delvto` shifts the C-V curve sideways, so the check measures the horizontal displacement of the curve at a fixed gate voltage on the inversion edge (0.22 V n, −0.37 V p, 100 kHz) through the curve's own slope. Checked at 10×10 µm, 5×5 µm and m = 4: σ 0.41 / 0.78 / 0.23 mV (n), 0.26 / 0.47 / 0.13 mV (p), within 3 sampling errors of `delvto_mm/√(m·A)` in quadrature with the `w`, `l` terms. |
| MoM capacitors | `cap_cmomi`, `cap_cmomf`: **no mismatch model**. `cornerCAP.lib` (lines 29-37) states neither device has a characterised process-corner or mismatch spread, and `cap_typ_mismatch` includes the nominal wrappers (`cap_cmomi.lib`, `cap_cmomf.lib`), whose `mm_ok` is a no-op. Checked: zero spread over a few samples in that section. A documented gap, pending silicon. |
| Not in this PDK | MIM capacitors: `cornerCAP.lib` notes that `cmim`/`rfcmim` need the forbidden MIM layer, and `capacitors_mod_mismatch.lib` is not linked. HBT: CMOS-only, `cornerHBT.lib` is not linked. |
| Examples | `ihp-sg13cmos5l/ngspice/mismatch.sp` and `mismatch_hv.sp` (100 samples of a pair, one process, `setseed` + `reset`) and `noise.sp` and `noise_hv.sp` (`.noise` with per-source spectra). Both templates (`ngspice/ihp/{mismatch,noise}.sp.in`) take a device polarity and serve the pMOS too; the installed examples are the nMOS ones. |
| Noise model | PSP 103 cards in `sg13g2_mos{lv,hv}_parm.lib`: thermal `fnto`, flicker `nfalw`, `nfblw`, `nfclw`, `efo`. LV nMOS (lines 124-126) `fnto` 1.0, 7.616e25, 1.026e9, -5e-8, `efo` 1.0; LV pMOS (405-407) `fnto` **1.85**, 2.209e26, 5.723e8, 5.641e-7, `efo` 1.0; HV nMOS (125-127) `fnto` 1.0, 1.42e25, 5.743e8, -3.015e-8, `efo` 1.0; HV pMOS (408-410) `fnto` 1.0, 1.3e25, 5.289e9, 2e-7, `efo` **1.152**. `fntexcl = 0` in every card. The thermal gamma and Nyquist checks divide by the card's own `fnto`, which both quantities are exactly proportional to (a no-op for the three cards at 1.0). |
| Difference from SG13G2 | none in the MOS values. The default of `mm_ok` is 0 here (1 in SG13G2) for the MOS wrappers and the varactor, so the examples and the checks set it explicitly. The resistor mismatch differs (see above). Its specification has no MOS matching row either. |

## Interconnect

Bootstrap installs, next to the models in `<prefix>/ihp-sg13cmos5l/ngspice/`:

- `interconnect.csv`: per layer (None), one row per quantity with its
  status (`published`, `derived` or `gap`) and one source citation. From
  IHP's process specification and layout rules: minimum width and spacing,
  thickness, sheet resistance and its first-order temperature coefficient,
  area capacitance to the layer above, and per via the width and resistance.
  Pitch is width + spacing, and via height is the inter-layer dielectric
  thickness the via spans (both `derived`). **Capacitance per length
  (isolated and at minimum pitch) is a gap on every metal**: the
  specification prints area capacitance only, with no fringe or lateral
  component, and it is not estimated. SG13CMOS5L's specification prints two quantities as `tbd` (Metal4 to TopMetal1 area capacitance and TopVia1 resistance); they are gaps too.
- `interconnect.inc`: the published and derived values as
  `.param ihp_sg13cmos5l_<layer>_<w|s|t|p|h|rsh>` (`m2_w`, `m2_rsh`, `v1_w`, …),
  geometry in metres and `rsh` in ohm/sq.
- `wire.inc`: `wire`, `wire1` … `wire64`, the same N-segment pi ladder as
  ASAP7's, shared by both IHP PDKs:
  `X1 a b wire16 l=100u w={ihp_sg13cmos5l_m2_w} rsh={ihp_sg13cmos5l_m2_rsh} cpl=<F/m>`.
  `w`, `rsh` and `cpl` have no default, so a deck that omits one stops with an
  unknown-parameter error. `cpl` is yours to supply from a source you cite.

Sources, at the pinned commit (SHA-256 of each PDF, which bootstrap does not
fetch):

- Process Specification Rev. 0.2, `ihp-sg13cmos5l/libs.doc/doc/SG13CMOS5L_os_process_spec.pdf`: `26e28c28024411a98b7f3dd586f2c4c8bba832904e5a75935cebeb3264b378cd`, sections 3.1, 3.4, 3.6, 3.7.
- Layout Rules Rev. 0.1 (2025-12-08), `ihp-sg13cmos5l/libs.doc/doc/SG13CMOS5L_os_layout_rules.pdf`: `6c921a403b30c30950b43664204ee6a567e7a33166a74a0e48cabd2a0c7bbc1d`, sections 5.14-5.18, TV1 and TM1.
- The BEOL values are the same as SG13G2's (SG13CMOS5L stops at Metal4 and TopMetal1); each row's `source` names the SG13CMOS5L section and says so.

Nothing here adapts upstream files, so `ngspice/ADAPTATIONS.md` has no entry;
the table is transcribed from the documents above and carries no upstream
file. The sanity checks (`sanity/ihp_spec.py`) compare every row with the
cited value and check the ladder against the closed-form Elmore delay.
