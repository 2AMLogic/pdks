# IHP SG13G2 (pinned upstream)

| | |
|---|---|
| What | IHP SG13G2 130 nm SiGe BiCMOS (HBTs with fT about 350 GHz) |
| Upstream | https://github.com/IHP-GmbH/IHP-Open-PDK |
| Pin | release v0.3.0, commit `5cccb161` (`upstream.lock`). Sparse, blob-filtered fetch of `ihp-sg13g2/libs.tech/{ngspice,verilog-a}` and `LICENSE` only, about 2.5 MB. Plus eight measured-MOS files from `ihp-sg13g2/libs.doc/meas/MOS` (four temperatures, about 0.65 MB), fetched from the same commit and checked against `meas.sha256`. Release v.0.4.0 was evaluated on 2026-12-19 and not adopted; see *Pin held at v0.3.0* below. |
| Licence | Apache-2.0: `LICENSE` here, verbatim. The bundled Verilog-A models carry their own terms: PSP 103.6 and JUNCAP 200 (ECL-2.0, in the file headers), R3_CMC (ECL-2.0; `r3_cmc-LICENSE.txt` and `r3_cmc-NOTICE.txt` here, verbatim), MOSVAR (ASU / Si2 terms in its header). |
| Adaptations | none to PDK files. Bootstrap compiles psp103, psp103_nqs, r3_cmc and mosvar to OSDI with IHP's own flags into `ihp-sg13g2/ngspice/osdi/`, and writes a spiceinit that loads them by absolute path (see `ngspice/ADAPTATIONS.md`). The HBTs are VBIC, built into ngspice. |
| Sanity checks | 284/284 passed, with 11 known deviations reported. |

## Mismatch and noise

Neither IHP specification publishes a MOS matching coefficient, a noise
level, or a matching coefficient for any passive or the HBT, so the checks
(`sanity/ihp_spec.py`, shared with SG13CMOS5L) are derived from the model
files, and the gaps are listed there. Files and lines are in
IHP-Open-PDK `ihp-sg13g2/libs.tech/ngspice/models/` (v0.3.0 `5cccb161`);
Verilog-A sources in `libs.tech/verilog-a/`. ngspice's `agauss(nom, avar,
sigma)` is `nom + avar/sigma · N(0,1)` and returns `nom` when `sigma` is 0,
so every term below is `agauss(..., (mm_ok != 1 ? 0 : 1))`: `mm_ok = 1`
draws, anything else draws nothing.

| | |
|---|---|
| Mismatch switch (MOS) | `.lib mos_tt_mismatch` (also `_ss`, `_ff`, `_sf`, `_fs`) includes `sg13g2_mos{lv,hv}_mismatch.lib` and `sg13g2_mos{lv,hv}_mod_mismatch.lib`; the instance parameter `mm_ok` (1 draws, 0 switches every term off) is the switch. Plain `mos_tt` has no mismatch. |
| Where (MOS) | `sg13_lv_nmos`, `sg13_lv_pmos`, `sg13_hv_nmos`, `sg13_hv_pmos` (subckts at lines 66 and 155 of each `*_mod_mismatch.lib`); all four are exercised. |
| Model (MOS) | `delvto = agauss(0, delvto_mm/sqrt(m*l*w*1e12), mm_ok)`, `factuo = agauss(1, factuo_mm/sqrt(m*l*w*1e12), mm_ok)`, `w`, `l` = `agauss(w, dw_mm, mm_ok)`, `agauss(l, dl_mm, mm_ok)` (metres). `delvto_mm`, `factuo_mm`, `dw_mm`, `dl_mm` per device: LV nMOS 3.9 mV µm, 0.5 %µm, 4 nm, 2 nm and HV nMOS 7 mV µm, 0.5 %µm, 3 nm, 3 nm (`*_mismatch.lib` lines 20-23); LV pMOS 2.2 mV µm, 0.33 %µm, 4 nm, 2 nm and HV pMOS 4.5 mV µm, 0.4 %µm, 3 nm, 3 nm (lines 25-28) |
| Resistors | `rsil`, `rppd`, `rhigh`: `.lib res_typ_mismatch` of `cornerRES.lib` (also `res_bcs_mismatch`, `res_wcs_mismatch`) includes `resistors_mod_mismatch.lib`, where each subcircuit sets `sw_mman = 1` and `nsmm_rsh`, `nsmm_w`, `nsmm_l = gauss(1, 1, (mm_ok != 1 ? 0 : 1))` (lines 73-75, 135-137, 195-197); `mm_ok` defaults to 1. r3_cmc then draws per instance (`r3_cmc.va` 400-426): `rsh · exp(0.01 · nsmm_rsh · smm_rsh/sqrt(m·l·w))`, `weff + nsmm_w · smm_w/sqrt(m·l)`, `leff + nsmm_l · smm_l/sqrt(m·w)`, with the wrapper's `L`, `W` (leff = l, weff = w + 0.01 / −0.04 / +0.006 µm) in µm. Card values `smm_rsh` 1.2 (rsil), 1.5 (rppd), 5 (rhigh) %·µm, `smm_w = smm_l = 0.01` µm^1.5 (lines 101-103, 163-165, 222-224). Checked at 10×100 µm, 5×20 µm and m = 4: σ(ln R) 0.038 / 0.123 / 0.019 % for rsil (0.15 / 0.54 / 0.077 % rhigh), within 3 sampling errors of the quadrature sum of the three terms. **Known deviation**: `gauss(1, 1, s)` has mean 1, not 0, so with the spread off the mismatch library still raises R by `exp(0.01·smm_rsh/√(m·L·W))` on the body (+0.031 % rsil, +0.040 % rppd, +0.15 % rhigh at 10×100 µm); the plain `res_typ` is unaffected. IHP's dev tree (`8e07a1f1`, the SG13CMOS5L pin) draws `agauss(0, 1, s)`, mean 0. |
| MIM capacitor | `cap_cmim`: `.lib cap_typ_mismatch` of `cornerCAP.lib` includes `capacitors_mod_mismatch.lib`; `mm_ok` defaults to 1. `cap_carea_mm = agauss(1, 0.01, mm_ok)` and the capacitance is scaled by `1 + (cap_carea_mm − 1)/sqrt(l·w·1e12)` (lines 58-60): σ(C/C) = 1 %·µm/√(area), no multiplicity parameter. Checked at 20×20 and 10×10 µm, V = 0, 100 kHz: σ(ln C) 0.050 % and 0.103 %. `cap_rfcmim` (lines 115-116) carries the same term; not exercised. |
| Varactor | `sg13_hv_svaricap`: no corner library of its own; `cornerMOShv.lib` `mos_*_mismatch` includes `sg13g2_svaricaphv_mod_mismatch.lib` (line 172), which draws `w = agauss(w, dw_mm, mm_ok)`, `l = agauss(l, dl_mm, mm_ok)` for each of its two MOS varactors (lines 73-80), with `dw_mm = dl_mm = 3e-9` m in `sg13g2_moshv_mismatch.lib` (lines 30-31). Absolute spreads on the drawn `w`, `l`: no 1/√(area) and no 1/√(Nx) factor. `mm_ok` defaults to 1. The capacitance is not ∝ `w·l` (`mosvar.va` 417-418, 460: `(l + DLQ)(w + DWQ)` plus a fringe, and a gate-to-gate coupling capacitance ∝ `w` in the wrapper), so the check takes dlnC/dlnw, dlnC/dlnl from `mos_tt` at `w`, `l` ± 1 % (0.790, 0.936) and expects their quadrature sum with dw/w, dl/l. Checked at 3×0.6 µm, 2 V, 100 kHz: σ(ln C) 0.43 % at Nx = 1, 0.46 % at Nx = 4, √2 times it for a pair. |
| HBT | `npn13G2`: `.lib hbt_typ_mismatch` of `cornerHBT.lib` (also `hbt_bcs_mismatch`, `hbt_wcs_mismatch`) includes `sg13g2_hbt_mod_mismatch.lib`; `mm_ok` defaults to 1. One term: `qarea = agauss(1, 0.1, mm_ok)`, the VBIC `area` of the transistor (lines 49-50), a 10 %, 1σ spread of every current and capacitance (the resistances divide by it) with no Nx scaling. The five other `npn13G2` wrappers of the file (`_5t`, `l`, `l_5t`, `v`, `v_5t`; lines 159, 289, 397, 528, 636) carry the identical term (checked); `pnpMPA` has none. Checked at VBE 0.7 V, VCB 0: σ(ln Ic) 10.7 % at Nx = 1 and 10.8 % at Nx = 4; β unchanged (3e-5). The `ihp-sg13g2` tree of dev `8e07a1f1` replaces this with ten parameter terms scaled `1/sqrt(m·Nx)` (`sg13g2_hbt_mod.lib` 50-69); that is not the SG13G2 pin. |
| Not in this PDK | MOS capacitors: no `sg13g2_moscap_*` file and no `cornerMOSCAP.lib` exist at v0.3.0 (they appear in dev). |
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
it removes two libraries the mismatch checks read, so the suite stops before
it finishes. The pin stays at v0.3.0 until those checks are rewritten for
the new statistical model. Nothing under `sanity/` changed.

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

**Checked values that move.** Both runs produce 260 rows in common: 177 are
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

Of the checks both runs produce, only the two audit rows change verdict,
from pass to FAIL: the `*_mismatch.lib` file set and its statistical terms
are no longer the audited ones.

**What cannot run at v.0.4.0.** The stock suite stops in `passive_mismatch`
and writes no `sanity-results.json`: `resistor_mismatch` opens
`resistors_mod_mismatch.lib`, which no longer exists. Upstream moved the
resistor mismatch into `resistors_mod.lib` (`sw_mman` and
`nsmm_* = agauss(0, 1, s)` switched by `mm_ok`, which now defaults to 0;
`1d12af5a`), so the 24 resistor mismatch checks and their 3 known
deviations, the `gauss(1, 1, s)` ones, have no counterpart yet. The file
guard skips the 8 `npn13G2` mismatch checks, whose library is gone too: the
HBT mismatch is now ten parameter terms per wrapper (`is`, `ibei`, `iben`,
`cje`, `cjc`, `cjcp`, `re`, `rcx`, `rbx`, `tf`) in `sg13g2_hbt_mod.lib`
(`7b10545e`, `af6b1ebc`). Two stages are new to this PDK.
`sg13g2_moscap_mod_mismatch.lib` exists, so the MOSCAP mismatch checks run:
16 checks, SG13CMOS5L's definitions, all pass. The stage-by-stage run on
the stock candidate installation reports 276 rows (266 passed, 2 failed and
8 known deviations), compared with 295 at the pin.

The MoM stage reaches both nominal wrappers through `cap_typ_mismatch`.
`cornerCAP.lib` includes `capacitors_mod_mismatch.lib` at line 33, which in
turn includes `cap_cmomi.lib` and `cap_cmomf.lib` at lines 27 and 36.
The stock SG13G2 setup builds and loads four OSDI modules. Neither provides
the MoM models, so ngspice stops at the first device with
`Unable to find definition of model xi:cap_cmomi_mod`. In a separate run
with the same deck and seed 26, compiling `cap_cmomi.va` and `cap_cmomf.va`
and loading both additional modules made both checks pass with σ(ln C) = 0,
as expected for nominal wrappers without characterised mismatch spread.
[Candidate corner](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/266cbed6138836b16a0e19f3728d1f515007870a/ihp-sg13g2/libs.tech/ngspice/models/cornerCAP.lib#L29-L34) · [MoM wrapper includes](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/266cbed6138836b16a0e19f3728d1f515007870a/ihp-sg13g2/libs.tech/ngspice/models/capacitors_mod_mismatch.lib#L20-L36)

**What adopting v.0.4.0 takes.** Rewrite the resistor and HBT mismatch
checks using expectations derived from the new model files. Update the
audit table and the affected line citations here and in `sanity/ihp_spec.py`.
Add `cap_cmomi` and `cap_cmomf` to both the `ihp_osdi` build list and the
`ihp_glue` load list in the SG13G2 setup. The two HV leakage margins in
the table shrink by 0.69 and 0.36 decades.
