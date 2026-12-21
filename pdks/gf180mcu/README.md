# GF180MCU (pinned upstream)

| | |
|---|---|
| What | GlobalFoundries 180 nm MCU process, primitive device models (3.3 V, 5 V, 6 V MOSFETs and passives) |
| Upstream | fossi-foundation/globalfoundries-pdk-libs-gf180mcu_fd_pr (the maintained fork of the archived google repository) |
| Pin | commit `b6866b82`, the commit open_pdks `f6eeac7` records for gf180mcu_fd_pr (it replaces `faef89e8`, recorded by `c6d73a35`). The four ngspice model files (`*.spice` upstream) are fetched one by one and checked against `files.sha256` (1.4 MB). |
| Licence | Apache-2.0. `LICENSE` and `AUTHORS` here are upstream's, verbatim. No upstream NOTICE file. |
| Adaptations | none. The cards are ngspice-native BSIM4; no spiceinit settings are needed. |

The full open_pdks build of gf180mcu is a 334 MB tarball, most of it
standard cells and layout; ngspice device simulation needs only these
four files.

## Interconnect

Source research (public documentation of `google/gf180mcu-pdk` at commit
`de3240d7529a6970437ac3344820aaae7839f215`, published at
gf180mcu-pdk.readthedocs.io; fetched only to read, nothing is committed):

| Quantity | Published in | File (SHA-256 below) |
|---|---|---|
| Width, spacing (M1–M5), via size and spacing (V1–V5) | Design Rule Manual, Metaln and Vian rules | `docs/physical_verification/design_manual/tables_clear/22_Metaln_58.csv`, `23_Vian_59.csv` |
| Sheet resistance, via resistance, temperature coefficient | Electrical Parameters Specification 5.1, 5.2, 5.7 | `docs/analog/spice/elec_specs/tables_clear/5_General_Specification1.csv`, `…2.csv`, `…7.csv` |
| Thickness (M1–M5) and the same sheet resistance | Interconnect application note | `docs/analog/layout/inter_specs/tables_clear/3_General_conductor.csv`, `5_Sheet_Rho_table.csv` |

`22_Metaln_58.csv` `5b2d176a4273ffe18c38a4a2f851b344b4d756d6bf8ea18b26b0abfb1bce6f05`;
`23_Vian_59.csv` `94606470dba70a4a4267227dc21bf226cb0dd14de91a93df0760b5898f69a6e4`;
`5_General_Specification1.csv` `a20ccbc509cefd992e733472b96a6712efc65793b823a2ccd1aa90d7727c25af`;
`5_General_Specification2.csv` `eb9a9e7983bd4f83205a329b99e9a0516cba079d9067357d5e899c73b584980e`;
`5_General_Specification7.csv` `a5ff93e99b7ed0813cf15d059b59334ef173d560587fd023726f0dacedb766a9`;
`3_General_conductor.csv` `8cc79cb291280a03bed6d08d5bf440cabe81b0e22381a0c358b99d8be6e44114`;
`5_Sheet_Rho_table.csv` `98e9a330fcfea7e1918fa9b90ca7cac457456f29174447337a3c793794e1ce17`.

Bootstrap installs, next to the example in `<prefix>/gf180mcu/ngspice/`:

- `interconnect.csv`: per layer (M1–M5, V1–V5), one row per quantity with
  its status (`published`, `derived` or `gap`) and source. Width and spacing
  are the design rules (M1 0.23 µm, M2–M5 0.28 µm; vias 0.26 µm); pitch is
  their sum; thickness is the application note's "typical cap" value
  (0.55 µm, a simulation parameter, not an EP limit); sheet resistance is
  the EP typical value (90 mΩ/sq, window 76–104) and its temperature
  coefficient 0.33 %/°C; via resistance is 4.5 Ω typical. MetalTop is not
  tabulated: it has four thickness options (6, 9, 11, 30 kÅ).
  **Gaps:** capacitance per length (isolated and at minimum pitch), which
  the application note gives only as plots, and the via height. Nothing is
  estimated.
- `interconnect.inc`: the published and derived values as
  `.param gf180mcu_<layer>_<w|s|p|t>` (metres) and `gf180mcu_<layer>_rsh` (ohm/sq).
- `wire.inc`: `wire`, `wire1` … `wire64`, the same pi ladder and interface
  as ASAP7: `X1 a b wire16 l=100u w={gf180mcu_m1_w} rsh={gf180mcu_m1_rsh} cpl=<F/m>`.
  `cpl` has no default (it is a gap), so omitting `w`, `rsh` or `cpl` stops
  ngspice with an unknown-parameter error.

Nothing here adapts upstream files, so `ngspice/ADAPTATIONS.md` has no
entry.

## Mismatch and noise

GF publishes the 3.3 V mismatch only as plotted fit lines (Spice Model
Reference Guide 9.4) and, for noise, only the measurement conditions (2.3),
so the checks (`sanity/gf180mcu/reference.py`) are derived from the model
files plus a comparison with the digitised 3.3 V nFET and pFET lines; the
gaps are listed there. Line numbers are in `models/ngspice/sm141064.spice`
at the pin.

Of the two devices' Vtlin comparisons with the plotted lines only the nFET's
is a recorded known deviation, but that asymmetry is a statement about the two
extractions and not about model-versus-plot agreement: `par_vth` sits about
20 % below GF's own plotted fit line for both 3.3 V devices, by the same
factor to within 0.1 % (7.148/8.9 nFET, 6.66/8.3 pFET), with the same geometry
factor for each. The constant-current Vtlin extraction is what differs. Its
~7 % swing between the two devices (about 1 % below `par_vth` for the nFET,
about 6 % above it for the pFET) is the pooled estimate of that systematic
offset (three areas, 3 × 2N = 600 devices, one-sigma sampling error of a
sigma 2.9 %, 1/√(2·599)). The two `vs plotted line` rows come from a single
area's run instead (`runs[0]`, the 10/1 µm `par` 1 area, 2N = 200 devices,
one-sigma sampling error 5.0 %, 1/√(2·199)), and it is that sample's ~11.5 %
swing that carries the pFET inside the ±15 % digitisation-plus-sampling
window. As fractions of the measured value, the nFET's 7.324 mV µm misses
its window floor (8.9 × 0.85 = 7.565) by 3.3 % and the pFET's 7.648 mV µm
clears its floor (8.3 × 0.85 = 7.055) by 7.8 %, so the nFET's shortfall sits
inside one sigma of its own sample. The runs are seeded and reproducible, so
that swing is a fixed property of the sample, not run-to-run noise. The
swing itself is not traced.

| | |
|---|---|
| Mismatch switch | `.param sw_stat_mismatch=0` in `design.spice` (line 63); set it to 1 after the include. `sw_stat_global` is process variation, not mismatch. |
| Where | `.lib fets_mm` (included by `.lib typical`, line 134; defined from line 46930): X-prefix subcircuits `nfet_03v3`, `pfet_03v3`, `nfet_05v0`, `pfet_05v0`, `nfet_06v0`, `pfet_06v0` — all six are checked (3.3 V against digitised plotted lines plus derived checks; 5 V and 6 V have no published line, derived checks only). An `M` card has no mismatch. No mismatch in `nfet_06v0_nvt`. |
| Model | `delvto = agauss(0,var_vth,1)`, `mulu0 = 1 - agauss(0,var_k,1)`, `var = 0.7071*par/sqrt((l-par_l)*par*(w-par_w))`, sizes in µm. `nfet_03v3`: `par_vth` 7.148 mV µm, `par_k` 0.7008 % µm, `par_l` 0.15 µm, `par_w` −0.1 µm (lines 46932–46935); `pfet_03v3`: 6.66 mV µm, 0.2833 % µm, 0.15 µm, −0.1 µm (lines 46946–46949); `nfet_05v0` / `nfet_06v0` (both wrap `nfet_06v0`, lines 46971, 46985): 11.55 mV µm, `par_k` 0 (Idsat spread from `delvto` alone), 0.4 µm, −0.5 µm (lines 46960–46963, 46974–46977); `pfet_05v0` / `pfet_06v0` (both wrap `pfet_06v0`, lines 46999, 47013): 10.51 mV µm, 0.517 % µm, 0.3 µm, −0.4 µm (lines 46988–46991, 47002–47005). |
| Polarity | Guide 9.4.1 states the biases with "positive sign for NMOS, negative for PMOS" and `Vbulk = 0 V`, so the pFET deck negates the gate and drain drives, leaves source and bulk at 0 V, and reports magnitudes |
| `par` | Multiplies the width in the spread only (the nominal device is unchanged) |
| Vertical BJTs | In `bjt_mc` (lines 47199–47728), each of the four PNPs draws fractional `IS` and `BF` offsets. At 25 °C, 200 pairs per device at each of `par=1` and `par=4` check the spread of ln(Ic₁/Ic₂) and (β₁−β₂)/mean(β) against the single-instance coefficients times √(2/par). The suite checks halving, collapse with mismatch disabled, and exact same-seed repeatability. The six NPNs model only global variation and give zero per-instance spread. |
| Resistors | In `res` (lines 38571–38970), `nplus_u`, `pplus_u`, `npolyf_u`, and `ppolyf_u` multiply the body resistance by `1+mis_r*sw_stat_mismatch`. The caller supplies `mis_r`, which defaults to zero and has no random source. Pairs at that default and all five high-sheet poly variants give zero resistance spread across three seeds. |
| Capacitors and diodes | With `sw_stat_global=0`, the three generic MIMs and twelve layer-specific MIMs give zero capacitance spread across three seeds in `mimcap_statistical`. The scan of `sm141064.spice` and `sm141064_mim.spice` also checks for new mismatch hooks in MOS capacitor and diode models. |
| Examples | `gf180mcu/ngspice/mismatch.sp` (3.3 V nFET, 100 pairs, one process, `setseed` + `reset`; the template it is rendered from is parameterised by device, supply, polarity, `par_l` and `par_w`, and the sanity checks render all six `fets_mm` devices) and `noise.sp` (3.3 V nFET 10/5 µm, `.noise` with per-source spectra; its template is parameterised by device and polarity, and the sanity checks render `nfet_03v3` and `pfet_03v3`) |
| Noise model | BSIM4 `fnoimod=1` (`noia`, `noib`, `noic` from `.lib noise_corner`, `ef` 0.95 for nfet_03v3 and 1.12 for pfet_03v3) and `tnoimod=0` (`ntnoi=1`); `fnoicor=0` selects the as-extracted flicker level. 2 of 198 MOS models (pfet_06v0) lack `ntnoi` |
| BSIM4 code version | Every MOS card declares `level=54`. `nfet_03v3` and `nfet_06v0` declare `version=4.5` and `pfet_06v0` and `nfet_06v0_nvt` `version=4.6`; ngspice 47 picks the implementation from that field as it reads the card (`inpdomod.c`: BSIM4v5 for 4.0–4.5, BSIM4v6 for 4.6) and `showmod` names it. The choice is bound then: `altermod m1 version=4.6` is accepted and does nothing. An engine with no BSIM4 before 4.6.1 (Xyce 7.10) therefore runs the nFET at 4.6.1 and reads about 0.59 % more subthreshold current (`mithro/gf180-tcad`, engine cross-check); the sanity checks reproduce it from a scratch copy of the card. |
