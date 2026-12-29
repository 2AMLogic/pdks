# IHP SG13G2 (pinned upstream)

| | |
|---|---|
| What | IHP SG13G2 130 nm SiGe BiCMOS (HBTs with fT about 350 GHz) |
| Upstream | https://github.com/IHP-GmbH/IHP-Open-PDK |
| Pin | release v0.3.0, commit `5cccb161` (`upstream.lock`). Sparse, blob-filtered fetch of `ihp-sg13g2/libs.tech/{ngspice,verilog-a}` and `LICENSE` only, about 2.5 MB. Plus eight measured-MOS files from `ihp-sg13g2/libs.doc/meas/MOS` (four temperatures, about 0.65 MB), fetched from the same commit and checked against `meas.sha256`. Release v.0.4.0 was evaluated on 2026-12-19 and not adopted; see *Pin held at v0.3.0* below, which also gives the two lock assignments that select it: the sanity checks run at both releases. |
| Licence | Apache-2.0: `LICENSE` here, verbatim. The bundled Verilog-A models carry their own terms: PSP 103.6 and JUNCAP 200 (ECL-2.0, in the file headers), R3_CMC (ECL-2.0; `r3_cmc-LICENSE.txt` and `r3_cmc-NOTICE.txt` here, verbatim), MOSVAR (ASU / Si2 terms in its header). |
| Adaptations | none to PDK files. Bootstrap compiles psp103, psp103_nqs, r3_cmc and mosvar to OSDI with IHP's own flags into `ihp-sg13g2/ngspice/osdi/`, and writes a spiceinit that loads them by absolute path (see `ngspice/ADAPTATIONS.md`). A tree that has the MoM capacitors (v.0.4.0) also gets cap_cmomi and cap_cmomf compiled and loaded: the OSDI set of the PDK's own `.spiceinit`. The HBTs are VBIC, built into ngspice. |
| Sanity checks | 294/294 passed, with 18 known deviations reported. At v.0.4.0 (the candidate lock assignments), 319/319 passed, with 15 known deviations reported. |

At 27 °C the `schottky_nbl1` anode measures 0.3761 V at 30 µA and
−0.07731 µA/µm² at −2.5 V, within the specification's VFNBL1 and IRNBL1
windows. For `sg13_hv_svaricap`, the differential gate port at 15.8 GHz
gives 2.011, 3.101 and 3.653 fF/µm² and Q of 38.72, 31.44 and 27.77 at
−3, 0 and +3 V respectively. All six are below their published minima.
The geometry and port extraction are documented in `sanity/ihp_spec.py`.

## HBTs against the process specification

Process Specification Rev. 1.2, sections 3.1-3.3 (pp. 20-21), measurement
conditions in Attachment A; definitions in `sanity/ihp_spec.py`. `hbt_typ`,
27 °C, measured at v0.3.0 (v.0.4.0 gives the same values). BETA and IC07:
one emitter, VBE = 0.7 V, VCB = 0. fT and fmax: four emitters, VCE = 1.2 V,
40 GHz, the peak over VBE. `npn13G2l` and `npn13G2v` are given `le=1e-6`,
the emitter length of the specification's test structure (their subcircuits
default to 2.5 µm).

| Type | β (300 to 1200) | Ic at 0.7 V, µA | fT, GHz | fmax, GHz | VA, V (target 150) |
|---|---|---|---|---|---|
| `npn13G2` (0.07×0.9 µm²) | 722 | 3.69 (2.6 to 5.2) | 353 (≥ 300) | 456 (≥ 400) | 14 |
| `npn13G2l` (0.07×1 µm²) | 718 | 3.82 (2.6 to 5.2) | 351 (≥ 280) | 457 (≥ 380) | 15 |
| `npn13G2v` (0.12×1 µm²) | 773 | 4.72 (3.4 to 6.2) | 105 (≥ 90) | **267.5 (≥ 280)** | 231 |

- **Known deviation**: the `npn13G2v` model's peak fmax is 267.5 GHz, under
  the 280 GHz minimum. The specification states one bias for fT and fmax,
  VCE = 1.2 V, with no separate condition for the high-voltage type.
- **VA is information, not a check.** The specification gives a target with
  no MIN-MAX window and no formula. The value here is Ic(0.9 V)/slope − 0.9,
  with IB held at its VBE = 0.7 V, VCB = 0 value and the slope taken from
  VCE = 0.7 to 1.1 V. It depends on that choice where the model's Ic(VCE)
  is curved.
- Not checked: the breakdown voltages, ICMAX and the `_5t` variants.

## Mismatch and noise

Neither IHP specification publishes a MOS matching coefficient, a noise
level, or a matching coefficient for any passive or the HBT, so the checks
(`sanity/ihp_spec.py`, shared with SG13CMOS5L) are derived from the model
files, and the gaps are listed there. Files and lines are in
IHP-Open-PDK `ihp-sg13g2/libs.tech/ngspice/models/` (v0.3.0 `5cccb161`);
Verilog-A sources in `libs.tech/verilog-a/`. A v.0.4.0 (`266cbed6`) line
or value is given in brackets, after v0.3.0's: the checks read whichever
tree is installed. ngspice's `agauss(nom, avar,
sigma)` is `nom + avar/sigma · N(0,1)` and returns `nom` when `sigma` is 0,
so every term below is `agauss(..., (mm_ok != 1 ? 0 : 1))`: `mm_ok = 1`
draws, anything else draws nothing.

| | |
|---|---|
| Mismatch switch (MOS) | `.lib mos_tt_mismatch` (also `_ss`, `_ff`, `_sf`, `_fs`) includes `sg13g2_mos{lv,hv}_mismatch.lib` and `sg13g2_mos{lv,hv}_mod_mismatch.lib`; the instance parameter `mm_ok` (1 draws, 0 switches every term off) is the switch; its default is 1 [0] (lines 67, 156 of each `*_mod_mismatch.lib`), so the decks pass it. Plain `mos_tt` has no mismatch. |
| Where (MOS) | `sg13_lv_nmos`, `sg13_lv_pmos`, `sg13_hv_nmos`, `sg13_hv_pmos` (subckts at lines 66 and 155 of each `*_mod_mismatch.lib`); all four are exercised. |
| Model (MOS) | `delvto = agauss(0, delvto_mm/sqrt(m*l*w*1e12), mm_ok)`, `factuo = agauss(1, factuo_mm/sqrt(m*l*w*1e12), mm_ok)`, `w`, `l` = `agauss(w, dw_mm, mm_ok)`, `agauss(l, dl_mm, mm_ok)` (metres). `delvto_mm`, `factuo_mm`, `dw_mm`, `dl_mm` per device: LV nMOS 3.9 mV µm, 0.5 %µm, 4 nm, 2 nm and HV nMOS 7 mV µm, 0.5 %µm, 3 nm, 3 nm (`*_mismatch.lib` lines 20-23); LV pMOS 2.2 mV µm, 0.33 %µm, 4 nm, 2 nm and HV pMOS 4.5 mV µm, 0.4 %µm, 3 nm, 3 nm (lines 25-28) |
| Resistors | `rsil`, `rppd`, `rhigh`: `.lib res_typ_mismatch` of `cornerRES.lib` (also `res_bcs_mismatch`, `res_wcs_mismatch`) includes `resistors_mod_mismatch.lib`, where each subcircuit sets `sw_mman = 1` and `nsmm_rsh`, `nsmm_w`, `nsmm_l = gauss(1, 1, (mm_ok != 1 ? 0 : 1))` (lines 73-75, 135-137, 195-197); `mm_ok` defaults to 1. r3_cmc then draws per instance (`r3_cmc.va` 400-426): `rsh · exp(0.01 · nsmm_rsh · smm_rsh/sqrt(m·l·w))`, `weff + nsmm_w · smm_w/sqrt(m·l)`, `leff + nsmm_l · smm_l/sqrt(m·w)`, with the wrapper's `L`, `W` (leff = l, weff = w + 0.01 / −0.04 / +0.006 µm) in µm. Card values `smm_rsh` 1.2 (rsil), 1.5 (rppd), 5 (rhigh) %·µm, `smm_w = smm_l = 0.01` µm^1.5 (lines 101-103, 163-165, 222-224). Checked at 10×100 µm, 5×20 µm and m = 4: σ(ln R) 0.038 / 0.123 / 0.019 % for rsil (0.15 / 0.54 / 0.077 % rhigh), within 3 sampling errors of the quadrature sum of the three terms. **Known deviation**: `gauss(1, 1, s)` has mean 1, not 0, so with the spread off the mismatch library still raises R by `exp(0.01·smm_rsh/√(m·L·W))` on the body (+0.031 % rsil, +0.040 % rppd, +0.15 % rhigh at 10×100 µm); the plain `res_typ` is unaffected. IHP's dev tree (`8e07a1f1`, the SG13CMOS5L pin) draws `agauss(0, 1, s)`, mean 0. [v.0.4.0: `resistors_mod_mismatch.lib` is gone and both `res_typ` and `res_typ_mismatch` include `resistors_mod.lib`, where `sw_mman = (mm_ok != 1 ? 0 : 1)`, `nsmm_rsh`, `nsmm_w`, `nsmm_l = agauss(0, 1, (mm_ok != 1 ? 0 : 1))` (lines 73-75, 141-143, 207-209) and `mm_ok` defaults to 0. The card's `smm_*` are corner parameters of `res_typ_mismatch` (`cornerRES.lib` 83-91): `smm_rsh` 1.7 (rsil), 2.0 (rppd), 5 (rhigh) %·µm, `smm_w = smm_l` 0.006 (rhigh 0.009) µm^1.5, and `weff = w + dw_*_par`, 0 in both sections. The draws are zero-centred, so the spread is about the nominal resistance and nothing shifts with the spread off: the three known deviations do not occur. Same geometries: σ(ln R) 0.051 / 0.061 / 0.152 % at 10×100 µm (0.17 / 0.21 / 0.54 % at 5×20 µm), within 3 sampling errors of the quadrature sum.] |
| MIM capacitor | `cap_cmim`: `.lib cap_typ_mismatch` of `cornerCAP.lib` includes `capacitors_mod_mismatch.lib`; `mm_ok` defaults to 1 [0]. `cap_carea_mm = agauss(1, 0.01, mm_ok)` and the capacitance is scaled by `1 + (cap_carea_mm − 1)/sqrt(l·w·1e12)` (lines 58-60; 77-79): σ(C/C) = 1 %·µm/√(area), no multiplicity parameter. Checked at 20×20 and 10×10 µm, V = 0, 100 kHz: σ(ln C) 0.050 % and 0.103 %. `cap_rfcmim` (lines 115-116; 134-135) carries the same term; not exercised. |
| Varactor | `sg13_hv_svaricap`: no corner library of its own; `cornerMOShv.lib` `mos_*_mismatch` includes `sg13g2_svaricaphv_mod_mismatch.lib` (line 172), which draws `w = agauss(w, dw_mm, mm_ok)`, `l = agauss(l, dl_mm, mm_ok)` for each of its two MOS varactors (lines 73-80), with `dw_mm = dl_mm = 3e-9` m in `sg13g2_moshv_mismatch.lib` (lines 30-31). Absolute spreads on the drawn `w`, `l`: no 1/√(area) and no 1/√(Nx) factor. `mm_ok` defaults to 1 [0]. The capacitance is not ∝ `w·l` (`mosvar.va` 417-418, 460: `(l + DLQ)(w + DWQ)` plus a fringe, and a gate-to-gate coupling capacitance ∝ `w` in the wrapper), so the check takes dlnC/dlnw, dlnC/dlnl from `mos_tt` at `w`, `l` ± 1 % (0.786, 0.931) and expects their quadrature sum with dw/w, dl/l. Checked at 3×0.6 µm, 2 V, 100 kHz: σ(ln C) 0.43 % at Nx = 1, 0.46 % at Nx = 4, √2 times it for a pair. |
| HBT | `npn13G2`: `.lib hbt_typ_mismatch` of `cornerHBT.lib` (also `hbt_bcs_mismatch`, `hbt_wcs_mismatch`) includes `sg13g2_hbt_mod_mismatch.lib`; `mm_ok` defaults to 1. One term: `qarea = agauss(1, 0.1, mm_ok)`, the VBIC `area` of the transistor (lines 49-50), a 10 %, 1σ spread of every current and capacitance (the resistances divide by it) with no Nx scaling. The five other `npn13G2` wrappers of the file (`_5t`, `l`, `l_5t`, `v`, `v_5t`; lines 159, 289, 397, 528, 636) carry the identical term (checked); `pnpMPA` has none. Checked at VBE 0.7 V, VCB 0: σ(ln Ic) 10.7 % at Nx = 1 and 10.8 % at Nx = 4; β unchanged (3e-5). The `ihp-sg13g2` tree of dev `8e07a1f1` replaces this with ten parameter terms scaled `1/sqrt(m·Nx)` (`sg13g2_hbt_mod.lib` 50-69); that is not the SG13G2 pin. [v.0.4.0: `hbt_typ_mismatch` includes `sg13g2_hbt_mod.lib`, the file `hbt_typ` includes too, and `mm_ok` defaults to 0 (line 47). Ten terms per instance (lines 50-59), for `p` in `is`, `ibei`, `iben`, `cje`, `cjc`, `cjcp`, `re`, `rcx`, `rbx`, `tf`: `p_mm = agauss(1, p_var_mm, mm_ok)` and `p_fac_mm = 1 + mm_ok·(p_mm − 1)/sqrt(m·Nx)` (60-69), a relative spread `p_var_mm` that scales as `1/sqrt(m·Nx)`, where the v0.3.0 term has none. Nine factors multiply their VBIC parameter (`is` 98, `ibei` 100, `cje` 80, `cjc` 86 and with it `cjep` 90, `cjcp` 91, `re` 121, `rcx` 122, `rbx` 128 and with it `rbi` 129, `tf` 134); `iben`'s is drawn but `iben` (102) does not use it, which the checks record. `hbt_typ_mismatch` sets `is_var_mm` 0.038, `ibei_var_mm` 0.130, `iben_var_mm` 0.010, `cje_var_mm` 0.017, `cjc_var_mm` 0.010, `cjcp_var_mm` 0.028, `re_var_mm` 0.055 and `rcx_var_mm`, `rbx_var_mm`, `tf_var_mm` 0.010 (`cornerHBT.lib` 63-72); `hbt_typ` sets them to 0. A current does not follow every term alike, so the expectation is each term's variation, scaled `1/sqrt(m·Nx)`, in quadrature through the nominal model's own sensitivities dln(Ic)/dln(p) and dln(β)/dln(p) at each Nx, taken from `hbt_typ` with the corner's `vbic_p` multiplier at 0.99 and 1.01, dividing the change in log current or log gain by ln(1.01) − ln(0.99). Checked at VBE 0.7 V, VCB 0: dln(Ic)/dln(is) 0.996 and dln(Ic)/dln(re) −0.004, the other seven within 3e-5 of zero, so σ(ln Ic) 3.69 % at Nx = 1 (expectation 3.785 %) and 1.70 % at Nx = 4 (1.893 %); dln(β)/dln(ibei) −0.985, so σ(ln β) 13.3 % at Nx = 1 (13.36 %) and 6.49 % at Nx = 4 (6.68 %). With `mm_ok = 0` the factors are 1 and `hbt_typ_mismatch` reproduces both `hbt_typ` Ic and β at Nx = 1 and 4. The six npn wrappers carry the identical ten terms (checked); `pnpMPA` has none.] |
| Not in this PDK | MOS capacitors: no `sg13g2_moscap_*` file and no `cornerMOSCAP.lib` exist at v0.3.0 (they appear in dev and in v.0.4.0, identical files, where SG13CMOS5L's 16 MOSCAP checks run and pass). |
| MoM capacitors (v.0.4.0) | `cap_cmomi`, `cap_cmomf` do not exist at v0.3.0. At v.0.4.0 `cap_typ_mismatch` of `cornerCAP.lib` (28-34) includes `capacitors_mod_mismatch.lib`, which includes their nominal wrappers (lines 20-36) and states that neither has a characterised mismatch spread; `mm_ok` is a no-op in both. A documented gap, checked at 5×5 µm, V = 0, 100 kHz: zero spread over the samples (26.2 fF and 39.8 fF). Their models are Verilog-A, so bootstrap compiles and loads `cap_cmomi` and `cap_cmomf` when the pinned tree has them. |
| Examples | `ihp-sg13g2/ngspice/mismatch.sp` and `mismatch_hv.sp` (100 samples of a pair, one process, `setseed` + `reset`) and `noise.sp` and `noise_hv.sp` (`.noise` with per-source spectra). Both templates (`ngspice/ihp/{mismatch,noise}.sp.in`) take a device polarity and serve the pMOS too; the installed examples are the nMOS ones. |
| Noise model | PSP 103 cards in `sg13g2_mos{lv,hv}_parm.lib`: thermal `fnto`, flicker `nfalw`, `nfblw`, `nfclw`, `efo`. LV nMOS (lines 124-126) `fnto` 1.0, 7.616e25, 1.026e9, -5e-8, `efo` 1.0; LV pMOS (405-407) `fnto` **1.85**, 2.209e26, 5.723e8, 5.641e-7, `efo` 1.0; HV nMOS (125-127) `fnto` 1.0, 1.42e25, 5.743e8, -3.015e-8, `efo` 1.0; HV pMOS (408-410) `fnto` 1.0, 1.3e25, 5.289e9, 2e-7, `efo` **1.152**. `fntexcl = 0` in every card. The thermal gamma and Nyquist checks divide by the card's own `fnto`, which both quantities are exactly proportional to (a no-op for the three cards at 1.0). |

## Interconnect

Bootstrap installs, next to the models in `<prefix>/ihp-sg13g2/ngspice/`:

- `interconnect.csv`: per layer (None), one row per quantity with its
  status (`published`, `derived` or `gap`) and one source citation. From
  IHP's process specification and layout rules: minimum width and spacing,
  thickness, sheet resistance and its first-order temperature coefficient,
  area capacitance to the layer above, and per via the width and resistance.
  Pitch is width + spacing, and via height is the inter-layer dielectric
  thickness the via spans (both `derived`). **Capacitance per length
  (isolated and at minimum pitch) is a gap on every metal**: the
  specification prints area capacitance only, with no fringe or lateral
  component, and it is not estimated.
- `interconnect.inc`: the published and derived values as
  `.param ihp_sg13g2_<layer>_<w|s|t|p|h|rsh>` (`m2_w`, `m2_rsh`, `v1_w`, …),
  geometry in metres and `rsh` in ohm/sq.
- `wire.inc`: `wire`, `wire1` … `wire64`, the same N-segment pi ladder as
  ASAP7's, shared by both IHP PDKs:
  `X1 a b wire16 l=100u w={ihp_sg13g2_m2_w} rsh={ihp_sg13g2_m2_rsh} cpl=<F/m>`.
  `w`, `rsh` and `cpl` have no default, so a deck that omits one stops with an
  unknown-parameter error. `cpl` is yours to supply from a source you cite.

Sources, at the pinned commit (SHA-256 of each PDF, which bootstrap does not
fetch):

- Process Specification Rev. 1.2 (2023-12-20), `ihp-sg13g2/libs.doc/doc/SG13G2_os_process_spec.pdf`: `974d505886ee62932a50c52c22fbc290db4a70d8a7ce129c0ca8d7934aee160e`, sections 2.13, 2.14, 2.16, 2.17.
- Layout Rules Rev. 0.4 (2024-12-19), `ihp-sg13g2/libs.doc/doc/SG13G2_os_layout_rules.pdf`: `66125e97386dd88ed058b50f4f8e8814c9633069e4060c2b19459d3e3e6450a2`, sections 5.16-5.20, TM1 and TM2.

Nothing here adapts upstream files, so `ngspice/ADAPTATIONS.md` has no entry;
the table is transcribed from the documents above and carries no upstream
file. The sanity checks (`sanity/ihp_spec.py`) compare every row with the
cited value and check the ladder against the closed-form Elmore delay.

## Pin held at v0.3.0

IHP-Open-PDK `v.0.4.0` (commit `266cbed6`, 2026-11-19) was installed and
compared with this pin on 2026-12-19. It **does change checked values**, and
it moves the resistor and HBT mismatch into other libraries. The mismatch
checks now read either release, so the suite finishes at both. The pin
stays at v0.3.0 all the same: adopting v.0.4.0 is a separate decision, and
it brings two HV leakage values 0.69 and 0.36 decades closer to their
limits.

**How the two were compared.** Both checkouts used this repository at
`f9ad188c` on one host (Linux x86_64, Ubuntu 24.04, gcc 13.3). The baseline
used the checked-in lock. In the candidate checkout, replace these two
assignments in `pdks/ihp-sg13g2/upstream.lock` to fetch the models and
measured MOS files from the same release commit:

```sh
IHP_SG13G2_COMMIT=266cbed6138836b16a0e19f3728d1f515007870a
IHP_SG13G2_RAW=https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/266cbed6138836b16a0e19f3728d1f515007870a
```

Each checkout ran `./bootstrap.sh --pdk ihp-sg13g2 --jobs 2 --prefix <scratch>`
with its own prefix and the same ngspice 47 and OpenVAF-reloaded
v24.0.2mob builds. The candidate's stages were then run one at a time in
the order of `ihp_spec.run()`, a failing stage recorded instead of ending
the run. On the baseline that reproduces `sanity-results.json` row for
row, and a second run at the same seeds is identical. The seeds are those
of `sanity/ihp_spec.py`: MOS mismatch 11, 12, 13 (2/2, 4/4, 8/8 µm), its
off and repeat runs 1 and 5, resistors 21, MIM 22, varactor 23, MOSCAP 24,
HBT 25 and MoM 26. Every other check is a deterministic DC, AC or noise run.

**What v.0.4.0 contains.** `v0.3.0` (`5cccb161`) is an ancestor of
`v.0.4.0`, 1154 commits back. The release adds 8 files, removes 2 and
modifies 18 under `ihp-sg13g2/libs.tech/ngspice/`, taking the file count
from 34 to 40. In the Verilog-A sources, PSP moves from 103.6.0 to 103.8.2
and JUNCAP from 200.5.0 to 200.6.2 (`f664c1d4`, IHP-Open-PDK PR #931).
The table lists every addition and deletion under the two model directories.
Git detects no renames in either directory.

| Directory under `ihp-sg13g2/libs.tech/` | Added | Removed |
|---|---|---|
| `ngspice/models/` | `cap_cmomf.lib`, `cap_cmomi.lib`, `cornerMOSCAP.lib`, `sg13g2_moscap_mismatch.lib`, `sg13g2_moscap_mod.lib`, `sg13g2_moscap_mod_mismatch.lib`, `sg13g2_moscap_parm.lib`, `sg13g2_moscap_stat.lib` | `resistors_mod_mismatch.lib`, `sg13g2_hbt_mod_mismatch.lib` |
| `verilog-a/` | `cap_cmomf/cap_cmomf.va`, `cap_cmomi/cap_cmomi.va` | — |
| `verilog-a/psp103/` | `JUNCAP200_varlist.include`, `PSP103_parlist.include`, `PSP103_scaling.include`, `releasenotesPSP103.8.2.txt` | `JUNCAP200_varlist1.include`, `JUNCAP200_varlist2.include`, `PSP103_ChargesNQS.include`, `PSP103_InitNQS.include`, `PSP103_SPCalculation.include`, `PSP103_binning.include`, `PSP103_binpars.include`, `releasenotesPSP103p6.txt` |
| `verilog-a/vbic_1p3/` | `LICENSE.txt`, `cmcGeneralMacrosAndDefines.va`, `cmcStandardModelMacros.va`, `vbic_1p3.va` | — |

To reproduce the inventory from the IHP-Open-PDK checkout, run

```sh
git diff --name-status -M --diff-filter=ADR v0.3.0 v.0.4.0 -- \
  ihp-sg13g2/libs.tech/ngspice ihp-sg13g2/libs.tech/verilog-a
```

The `r3_cmc` and `mosvar` sources, the MOS card files the checks read
(`cornerMOS{lv,hv}.lib`, `sg13g2_mos{lv,hv}_{parm,mismatch}.lib`),
`LICENSE` and the specification and layout-rule PDFs are identical, and so
are the eight measured MOS files of `meas.sha256` (SHA-256 at the new
commit).

**Checked values that move.** This comparison predates the `npn13G2l`,
`npn13G2v` and fmax checks. Both runs produced 260 rows in common: 177 are
identical and 83 change. 63 of the 83 move by under 0.02 % and not at the
four significant digits the report prints. The others:

| Check | v0.3.0 | v.0.4.0 | Window | Upstream change |
|---|---|---|---|---|
| `IOFFNHV045` 10/0.45 (log A/µm) | −13.078 | −12.384 | at most −11.0 | PSP 103.8.2: 4.9× the drain current at Vgs = 0, Vds = 3.3 V. 2.08 decades inside the limit before, 1.38 after |
| `IOFFPHV04` 10/0.4 (log A/µm) | −12.599 | −12.235 | at most −11.5 | the same, 2.3× (1.10 decades inside before, 0.74 after) |
| `IOFFN013`, `IOFFP013` 10/0.13 (log A/µm) | −10.2018, −10.4562 | −10.2010, −10.4547 | at most −9, at most −9.3 | PSP 103.8.2 |
| `rsil DW (A.i)` (nm) | 19.74 | 9.87 | [−20, 40], typical 10 | `res_typ` sets `dw_rsil_par` to 0, so the card's `xw` is the only width offset. `58d1f3d8` (PR #844) moved v0.3.0's `weff = w + 0.01 µm` into that corner parameter with its value unchanged; `4b7d7422` zeroed it. v0.3.0 added the 10 nm twice, in `weff` and in `xw` |
| `rppd DW (A.i)` (nm) | 11.97 | 5.98 | [−24, 36], typical 6 | the same, 6 nm |
| `rhigh DW (A.i)` (nm) | −79.91 | −39.96 | [−80, 0], typical −40 | the same, 40 nm |
| `rsil TC2`, `rppd TC2` (ppm/K²) | 0.3002, 0.3995 | 0.2998, 0.3987 | 0.3, 0.4 within 10 % | the resistor library revision (`resistors_mod.lib`, `cornerRES.lib`); TC1 moves by under 0.02 % |
| `sg13_lv_nmos ioff 233 K vs 300 K` (dec) | −1.555 | −1.526 | [−1.295, −0.895] | PSP 103.8.2; still a known deviation |
| `sg13_lv_pmos ioff 233 K vs 300 K` (dec) | −1.487 | −1.445 | [−1.270, −0.870] | the same |
| the four Ioff shifts at 343 and 398 K (dec) | | | | each moves by 0.0007 to 0.0015 and still passes |
| `DIBLP013`, `DIBLPHV04` (mV/V) | 39.22, 6.800 | 39.23, 6.803 | [25, 75], [0, 15] | under 0.06 % |
| `AVT(Vt)*sqrt(A)` HV pMOS 8/8 (mV·µm) | 5.3065 | 5.3067 | at least 4.02 | 0.004 %: the same seeds through the changed model code |

Of the checks the two runs produced with the checks as they stood, only
the two audit rows changed verdict, from pass to FAIL: the `*_mismatch.lib`
file set and its statistical terms were not the audited ones.

**What the suite runs at v.0.4.0.** With the two lock assignments above and
the checks as they are now, the candidate bootstrap completes: 334 rows,
319 passed and 15 known deviations, against 312 rows (294 passed, 18 known
deviations) at the pin. What the two releases differ in:

- **Resistors** (24 checks, both releases). Upstream moved the resistor
  mismatch into `resistors_mod.lib`: `sw_mman` is now `(mm_ok != 1 ? 0 : 1)`,
  `nsmm_* = agauss(0, 1, s)` and `mm_ok` defaults to 0 (`1d12af5a`). The
  check reads the subcircuit from the library `res_typ_mismatch` includes
  and the coefficients from that corner section, so at v.0.4.0 it expects
  `smm_rsh` 1.7 / 2.0 / 5.0 %·µm and `smm_w = smm_l` 0.006 (rhigh 0.009)
  µm^1.5 about the nominal resistance. The v0.3.0 expectation was a spread
  about a resistance the mismatch library itself had raised, because
  `gauss(1, 1, s)` has mean 1; with `agauss(0, 1, s)` nothing shifts with
  the spread off, and the three known deviations do not occur. At 10×100 µm:
  σ(ln R) 0.051 % (rsil), 0.061 % (rppd) and 0.152 % (rhigh), against 0.038,
  0.047 and 0.152 % at v0.3.0.
- **HBT** (14 checks at v.0.4.0, 8 at v0.3.0). `hbt_typ_mismatch` now
  includes `sg13g2_hbt_mod.lib`, whose `npn13G2` draws ten parameter terms
  (`is`, `ibei`, `iben`, `cje`, `cjc`, `cjcp`, `re`, `rcx`, `rbx`, `tf`),
  each `agauss(1, p_var_mm, s)` entering the VBIC card as
  `1 + mm_ok·(p_mm − 1)/sqrt(m·Nx)` (`7b10545e`, `af6b1ebc`). The checks
  read the terms and their corner values from the tree, verify that the six
  npn wrappers share them and that each scales `1/sqrt(m·Nx)`, and record
  that `iben`'s factor is drawn but used by no card parameter. The
  expectation for Ic and β is each term's variation in quadrature through
  the nominal model's own sensitivity to it at each Nx (the *Mismatch and
  noise* table has the numbers): σ(ln Ic) 3.69 % at Nx = 1 and 1.70 % at
  Nx = 4, σ(ln β) 13.3 % and 6.49 %. With `mm_ok = 0`, Ic and β return to their
  nominal values at both sizes. The same seed repeats exactly. At v0.3.0 one area term gives 10.7 %
  for Ic at both Nx and none for β.
- **Library audit** (3 checks at v.0.4.0, 2 at v0.3.0). `MM_LIBS` in
  `sanity/ihp_spec.py` has an entry per release, and the installed one is
  told by its `*_mismatch.lib` set: v0.3.0 has 8 such files, v.0.4.0 has 8
  others (`resistors_mod_mismatch.lib` and `sg13g2_hbt_mod_mismatch.lib`
  gone, `sg13g2_moscap_mismatch.lib` and `sg13g2_moscap_mod_mismatch.lib`
  added). The v.0.4.0 entry also audits the mismatch terms left in the
  regular model libraries: 9 in `resistors_mod.lib` and 60 in
  `sg13g2_hbt_mod.lib`.
- **MOS capacitors** (16 checks, new to this PDK). `sg13g2_moscap_mod_
  mismatch.lib` exists, so SG13CMOS5L's MOSCAP checks run; the files are
  identical in both trees.
- **MoM capacitors** (2 checks, new to this PDK). The MoM stage reaches
  both nominal wrappers through `cap_typ_mismatch`: `cornerCAP.lib` includes
  `capacitors_mod_mismatch.lib` at line 33, which in turn includes
  `cap_cmomi.lib` and `cap_cmomf.lib` at lines 27 and 36. The SG13G2 setup
  now compiles and loads `cap_cmomi` and `cap_cmomf` when the pinned tree
  has their Verilog-A, the OSDI set of the PDK's own `.spiceinit`; without
  them ngspice stops at the first device with `Unable to find definition of
  model xi:cap_cmomi_mod`. With the existing deck at seed 26 both devices
  give σ(ln C) = 0, as expected for nominal wrappers without
  characterised mismatch spread: a documented gap.
  [Candidate corner](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/266cbed6138836b16a0e19f3728d1f515007870a/ihp-sg13g2/libs.tech/ngspice/models/cornerCAP.lib#L29-L34) · [MoM wrapper includes](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/266cbed6138836b16a0e19f3728d1f515007870a/ihp-sg13g2/libs.tech/ngspice/models/capacitors_mod_mismatch.lib#L20-L36)

Also new at v.0.4.0: every `mm_ok` default except the MOS capacitors' is 0,
and the MIM term moves down to lines 77-79 of
`capacitors_mod_mismatch.lib`. The decks pass `mm_ok` explicitly and read
the terms by name, so no other check changes.

**What adopting v.0.4.0 takes.** The checks and the setup are ready for
it. What remains is to move the two lock assignments above into
`upstream.lock` and to update the values quoted in this README and in the
root `README.md` (the sanity counts and the resistor `DW` rows of the
table above, which land on the specification's typical values). The two HV
leakage margins shrink by 0.69 and 0.36 decades.
