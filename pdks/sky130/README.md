# SKY130 (pinned upstream)

| | |
|---|---|
| What | SkyWater SKY130 130 nm CMOS, the `sky130A` variant, as built by open_pdks |
| Upstream | open_pdks build `f6eeac7`, from the ciel release assets at github.com/fossi-foundation/ciel-releases (`upstream.lock`). Device models are skywater-pdk-libs-sky130_fd_pr `403964dc`. |
| Pin | SHA-256 of `common.tar.zst` and `sky130_fd_pr.tar.zst`, 21 MB together |
| Extracted | `sky130A/libs.tech/ngspice` (the default, binned models), `sky130A/libs.tech/combined` (SkyWater's continuous models, used by the sanity checks) and `sky130A/libs.ref/sky130_fd_pr/spice` only (about 55 MB) |
| Licence | Apache-2.0. `LICENSE` here is sky130_fd_pr's, verbatim (open_pdks' is byte-identical). No upstream NOTICE file. |
| Adaptations | none. The library is ngspice-native BSIM4. It expects `set ngbehavior=hsa` and `set ng_nomodcheck` (the PDK's own spinit settings), which bootstrap writes to `sky130/ngspice/spiceinit`. |

`f6eeac7` is the build the 2AM fleet uses. It replaces `c6d73a35`, which was
installed with volare (its release feed stopped in Aug 2025). Newer builds are
published at fossi-foundation/ciel-releases.

## Mismatch and noise

SkyWater's documentation at the pinned commit publishes no mismatch
coefficient and no noise level, so the checks (`sanity/sky130/reference.py`)
are derived from the model files, and the gaps are listed there.

| | |
|---|---|
| Mismatch switch | `.lib tt_mm` (and every other `*_mm` corner) sets `mc_mm_switch=1`; `tt` sets 0. `.lib mc` is process variation (`mc_pr_switch`), not mismatch. |
| Where | Each `*__mismatch.corner.spice` (nfet_01v8, nfet_01v8_lvt, pfet_01v8, pfet_01v8_lvt, pfet_01v8_hvt, nfet_03v3_nvt, nfet_05v0_nvt, nfet_g5v0d10v5, pfet_g5v0d10v5) carries the `*_slope` parameters; the `*.pm3.spice` bins apply them, e.g. nfet_01v8 `vth0` at line 76 of `sky130_fd_pr__nfet_01v8__tt.pm3.spice` |
| Model | `param + MC_MM_SWITCH*AGAUSS(0,1,1)*slope/sqrt(l*w*mult)`, `l` and `w` in µm, one independent Gaussian per parameter per instance |
| Which parameters | **Not the same set for the two standard 1.8 V devices.** All 180 `nfet_01v8` bins carry mismatch on `vth0`, `toxe` (relative) and `voff`; all 108 `pfet_01v8` bins carry it on those three **plus `nfactor`**, the subthreshold-slope factor — a fourth term with no nFET counterpart (the nFET corner file defines `nfactor_slope = 0.0` and no nFET bin references it). The pFET's `voff_slope` is **0.0**, so for the pFET `voff` contributes no variance, where for the nFET it is the largest of the three slopes. The LVT/HVT devices are checked too, and are not copies of their standard counterparts: every bin of each references all four terms, and which slopes are zero differs device by device — `nfet_01v8_lvt` (88 bins) has `voff_slope = 0` and `nfactor_slope = 0`, so only `vth0` and `toxe` vary; `pfet_01v8_lvt` (48 bins) the same two are zero; `pfet_01v8_hvt` (198 bins) has `nfactor_slope = 0` but a nonzero `voff_slope` (0.01). The four 3.3 V / 5 V devices are checked too (issue #142). Each references the same four terms in every bin, and their corner files also define `lint_slope` and `wint_slope`, both 0.0 and referenced by no bin. `nfet_03v3_nvt` (9 bins) has `nfactor_slope = 0`, so `toxe`, `vth0` and `voff` vary; `nfet_05v0_nvt` (11 bins) varies in all four. Both `g5v0d10v5` devices (88 bins each) have **`vth0_slope = 0`**: they draw no `vth0` mismatch in any bin, and their spread is carried by `toxe`, `voff` and `nfactor` — the nFET's `voff_slope` of 0.13 V µm is nearly 20 times the 1.8 V nFET's 0.007 |
| Slopes | Values as the bin the mismatch deck binds at W/L = 1/0.5 µm applies them. nFET: `vth0` 3.356 mV µm, `toxe` 0.344 %µm, `voff` 7 mV µm. pFET: `vth0` 7.356 mV µm (2.19x the nFET's), `toxe` 0.644 %µm, `nfactor` 0.1 µm, `voff` 0. LVT nFET: `vth0` 5.456 mV µm, `toxe` 0.344 %µm, `voff` 0, `nfactor` 0. LVT pFET: `vth0` **9.789** mV µm (`vth0_slope1`), `toxe` **2.389** %µm (`toxe_slope3`), `voff` 0, `nfactor` 0. HVT pFET: `vth0` 5.50 mV µm, `toxe` 0.500 %µm, `voff` 10 mV µm, `nfactor` 0. 3.3 V native nFET (1/0.5 µm): `vth0` 6.0 mV µm, `toxe` 0.450 %µm, `voff` 6.5 mV µm, `nfactor` 0. 5 V native nFET (1/0.9 µm): `vth0` 1.2 mV µm, `toxe` 1.205 %µm (`toxe_slope1`), `voff` 3.5 mV µm, `nfactor` 0.02 µm. 5 V nFET (1/0.5 µm): `vth0` **0**, `toxe` 2.05 %µm (`toxe_slope1`), `voff` 130 mV µm, `nfactor` 0.12 µm. 5 V pFET (1/0.5 µm): `vth0` **0**, `toxe` 2.00 %µm (`toxe_slope1`), `voff` 9 mV µm, `nfactor` 0.02 µm |
| Slope variants | The corner files also define `_slope1` and `_slope2` variants beside the unsuffixed slopes (the LVT pFET's `toxe` also a `_slope3`), and **each model bin references exactly one variant per parameter**, so the value a run sees depends on the bin its W/L selects — and at a bin edge, on how W/L is written. The mismatch deck passes its sizes as parameters (`w={wdev} l={ldev}`), and a parameter-valued size on an edge binds the bin **below** it, in L and in W, where the same size written as a literal binds the bin at or above it. At the deck's 1/0.5 µm — an edge in L and W for all five devices — that bin applies the unsuffixed slopes for `nfet_01v8`, `nfet_01v8_lvt` and `pfet_01v8_hvt`, and the `_slope1` variants for `pfet_01v8` and `pfet_01v8_lvt` (whose `toxe` is the `_slope3` one). Of the 3.3 V / 5 V devices, `nfet_03v3_nvt` binds `model.1` with unsuffixed slopes, `nfet_05v0_nvt` `model.7` and both `g5v0d10v5` devices `model.71`, the last three applying the `toxe_slope1` variant. The two native devices are binned only at discrete (L, W) points (`nfet_03v3_nvt` at L = 0.5, 0.6 and 0.8 µm, `nfet_05v0_nvt` from L = 0.9 µm), so their checks use the tabulated 1/0.5 µm and 1/0.9 µm; a size between the points stops ngspice with no matching bin. `sanity/sky130/reference.py` records the `op` + `showmod` probes, the ngspice mechanism behind that rule and the slopes measured in the deck itself |
| `mult` | Appears only in these terms; the device line has no `m=` |
| Examples | `sky130/ngspice/mismatch.sp` (100 samples of an nFET pair, one process, `setseed` + `reset`) and `noise.sp` (`.noise` with per-source spectra on the nFET). Both deck templates are parameterised by device and polarity: the sanity checks draw each of the nine checked devices' mismatch samples in batched forms of the mismatch deck (`sanity/sky130/mismatch_{pairs,devices}.sp.in`), at its own rail (1.8, 3.3 or 5 V), run the template itself at two samples, and render the noise deck for `nfet_01v8` and `pfet_01v8` |
| Noise model | BSIM4 `fnoimod=1`, `tnoimod=1`, the same in every bin of each device. Flicker: `noia=2.5e42`, `ef=0.84` (nFET); `noia=1.5e42`, `ef=1.0` (pFET). Thermal: `rnoia=0.94`, `rnoib=0.26`, `tnoia=1.5e7`, `tnoib=9.9e6` (nFET); `rnoia=0.69`, `rnoib=0.34`, `tnoia=25e6`, `tnoib=0` (pFET). `kf=0` and unused |
| BSIM4 code version | Of the 6,115 primitive-library MOS cards and 373 continuous MOS cards read by the sanity suite, all declare `level=54` except the six latch and pass cards, which are BSIM3 (`level=49`, `version=3.2`). The separate SONOS flash BSIM3 library is excluded from this inventory. `version=4.5` on every other scanned binned and continuous card except `pfet_20v0` (`4.62`); ngspice 47 runs them as BSIM4v5, BSIM4v6 and BSIM3v32 respectively, choosing from that field as it reads the card. `showmod` names the choice, and `altermod` cannot change it. |

## Resistors

Checked at TT against the e-test tables at the pinned documentation commit
(`sanity/sky130/reference.py`, `RES_*`): all 24 P+ precision poly geometries
as end-to-end resistance, and 13 generic sheet-resistance rows. The tables
publish no test conditions; 30 °C (the cards' `tnom`), 10 mV and a drawn
100 × 1000 µm generic geometry are chosen. The isolated P-well row (`RSPW`)
is the exception: it is 2.65 × 1000 µm, because `res_iso_pw` keeps its default
width of 2.65 µm. Each row's model, limits, applied
size, bulk connection and the `ll` / `tt` / `hh` values are written to
`sanity-results.json` under `results`.

The primitive library has subcircuits for the diffusion, isolated P-well and
poly generic resistors. `res_generic_nw`, `_l1` and `_m1`–`_m5` exist only as
`.model` cards (`sky130_fd_pr__model__r+c.model.spice`), so they are used as
`R` instances. Instance `w` and `l` are in µm (`.option scale=1.0u`).

## Vertical BJTs and capacitors

The checks use the binned `sky130.lib.spice` at 30 °C. The reference module
records each table's SHA-256 and the extraction conventions.
[SkyWater Device Details](https://github.com/google/skywater-pdk/tree/7198cf647113f56041e02abf3eb623692820c5e1/docs/rules/device-details) ·
[bjt_cap_reference.py](../../sanity/sky130/bjt_cap_reference.py)

| Device | Measurement at TT | Corner check |
|---|---|---|
| 5 V vertical NPN and PNP | Force emitter current with collector and base at 0 V. Read IC/IB and forward VBE for both currents on each of the four emitter sizes. All 16 values pass. | Forward gain increases from SS to TT to FF. VBE decreases. |
| MiM `cap_mim_m3_1` and `cap_mim_m3_2` | Measure 10 µm and 30 µm squares. Correct each side for the layer's linewidth offset and solve for area and perimeter capacitance. Both layers give 2.00 fF/µm² and 0.19 fF/µm. | Both coefficients increase from LL to TT to HH. |
| VPP | Measure input capacitance per cell on c0 with c1, body and any metal shield grounded. Use 0 V DC except for `CGGIVPPNATIVE`, which needs inversion (+1.8 V). The deck explicitly includes six cells omitted by the binned library. | All 17 increase from LL to TT to HH. |
| LVT and HVT varactors | One 5 × 5 µm cell per bias, with c1 and body grounded. Accumulation (+1.8 V) gives more capacitance than inversion (−1.8 V) at each corner. | Capacitance at each bias increases from SS to TT to FF. |

The capacitor measurements use the imaginary part of the input admittance
at 1 MHz. The e-test tables leave temperature, AC frequency and shield
termination unspecified. For the 3.4 µm PNP, `BF3P4_10` and `VBE3P4_10`
describe 1 µA. At 30 °C, 1 µA gives 14.50 and 0.6738 V, while 10 µA gives
the printed nominals of 14.65 and 0.7351 V. The checks use 10 µA.

Two VPP input capacitances exceed their published upper limits. For
`VPP_100_M3S`, grounded shield and body coupling adds 22.73 fF to the
93.41 fF finger network, giving 116.14 fF (USL 110.79). For
`VPP_100_POLYM5S`, the corresponding terms add 21.03 fF to 141.23 fF,
giving 162.26 fF (USL 161.57). Each cell has a counted check against
the sum of its pinned TT model terms, with a tolerance of ±0.02 fF.
A measurement is reported as a known deviation when it matches that
sum within tolerance and exceeds the published upper limit.

The pinned primitives lack a poly-gated 05v5 NPN and the VPP models named
by `VPPSYM4` and `VPP25PYSM1M4M5S`. Both MiM `RSCAPM` rows describe
top-plate sheet resistance. The models contain bottom-metal and via
resistance only. The eight absolute varactor rows remain gaps because
the public table omits test multiplicity and its descriptions conflict
with the row IDs on geometry and bias.

## 16 V, 20 V and ESD transistors

The checks use the binned `sky130.lib.spice` at 30 °C.
[power_esd_reference.py](../../sanity/sky130/power_esd_reference.py) records
the SHA-256 of each table and index file, and the evidence for every
condition the tables do not state.

| Table | Simulated as | Checked rows |
|---|---|---|
| `nfet_20v0`, `_iso`, `_nvt`, `pfet_20v0` | one instance, `m=2` (the subcircuit sets W and L) | Vt, ID5, IDL, IDS, RDS |
| `nfet_20v0_zvt` | `m=2` | Vt, ID5, IDL, IDS at Vg 5 V and at Vg 0, RDS |
| `nfet_g11v0d16v0` (`nfet_g5v0d16v0`) | 20/0.7 and 20/2.2 µm | Vt, IDS, RDS |
| `pfet_g5v0d16v0` | 20/0.66 µm | Vt, IDS, RDS |
| `esd_nfet` | `esd_nfet_g5v0d10v5` 21.5/0.55, `esd_nfet_01v8` 20.35/0.165 µm | Vt, IDS |

| Quantity | Bias (magnitudes; source and bulk at 0 V) |
|---|---|
| Vt | Vd 0.1 V, sweep Vg from 0 to 2.5 V (1.95 V for the 1.8 V ESD nFET), peak-gm extrapolation minus Vd/2 |
| IDL / ID5 | Vg 5 V, Vd 0.1 / 0.5 V |
| IDS | Vg 5 V, Vd 20 V (20 V devices) or 10 V (16 V devices); ESD: Vg = Vd = 5 or 1.8 V |
| RDS | 0.5 V / Id at Vg 5 V, Vd 0.5 V |

Not compared:

- `pfet_g5v0d16v0` 20/2.2 µm Vt, IDS and RDS at all five corners: the
  installed long bin spans 2.15–2.17 µm and excludes L = 2.2 µm;
- body-biased Vt (`VTB…`): Vbs is not stated;
- drain breakdown (`BV…`) and body current (`IBB…`): no model column and no
  stated bias or criterion;
- specific on-resistance (`RSPO…`): no source states the device area;
- leakage (`ILK…`, `IOFF…`): the drain bias is not stated;
- `nfet_20v0_nvt_iso`, `nfet_20v0_reverse_iso`, `esd_nfet_05v0_nvt`,
  `esd_pfet_g5v0d10v5` and the `esd_rf_nfet_20v0_*` cards: installed, with
  no table row.

Known deviations: the library's FS and SF sections are exchanged relative to
20 corner rows (for `pfet_20v0`, its `fs` section includes the file `ff` does
and `sf` the file `ss` does); the `nfet_20v0_zvt` Vt model columns disagree
with that table's EDR limits, which the FF and SS models approach within about 4 mV; and
`IDSNESDLVS` TT reproduces its model column, which lies above the EDR window.

## Interconnect

Source research (all public documentation of `google/skywater-pdk` at commit
`7198cf647113f56041e02abf3eb623692820c5e1`, published at
skywater-pdk.readthedocs.io; fetched only to read, nothing is committed):

| Quantity | Published in | File (SHA-256 below) |
|---|---|---|
| Width, spacing (li1, met1–met5; mcon, via–via4 cut size and spacing) | periphery design rules | `docs/rules/periphery-rules.rst` |
| Sheet resistance (li1, met1–met5) | RCX "Resistances" | `docs/rules/rcx/resistance-values.tsv` |
| Parallel-plate and fringe capacitance, layer to layer | RCX "Capacitance Values" | `docs/rules/rcx/capacitance-parallel.tsv`, `capacitance-fringe-upward.tsv`, `capacitance-fringe-downward.tsv` |

Full SHA-256 values: `periphery-rules.rst`
`a4fec57aa417caa1b52d67b684a6b17dfc1ed0b69724ffe121de421bd938d44e`;
`resistance-values.tsv`
`02426104d3a472dd40ecc974bb4421d92096f1a4dc26c9b64d6324eb6d84dbc3`;
`capacitance-parallel.tsv`
`3a89a1081802e5080a8959e6eaa0d1bb0ccdc315a162843e6e3fdbd0d733a4b0`;
`capacitance-fringe-upward.tsv`
`74826cbd1d41fbf81667a5b5d062b041db558429f6de2b8197c455a94c2f719e`;
`capacitance-fringe-downward.tsv`
`420b00a9516b460924b2500f305ebcc9318271bca242ddc51707b222d614cc49`.

Bootstrap installs, next to the models in `<prefix>/sky130/ngspice/`:

- `interconnect.csv`: per layer (li1, met1–met5; mcon, via, via2–via4), one
  row per quantity with its status (`published`, `derived` or `gap`) and
  source. Width and spacing are the design rules; pitch is their sum;
  sheet resistance is the RCX value (mΩ/sq ÷ 1000); the 45 layer-to-layer
  capacitance rows (`c_area_to_<layer>`, `c_fringe_up_to_<layer>`,
  `c_fringe_down_to_<layer>`) are the three published matrices.
  **Gaps:** thickness (it appears only in a figure, `metal_stack.svg`), the
  temperature coefficient, capacitance per length to the substrate
  (isolated and at minimum pitch: the tables are layer-to-layer only) and
  via resistance (the RCX table prints cut values under the label
  "mohms/sq" with no per-cut definition). Nothing is estimated.
- `interconnect.inc`: the published and derived values as
  `.param sky130_<layer>_<w|s|p>` (metres) and `sky130_<layer>_rsh` (ohm/sq).
- `wire.inc`: `wire`, `wire1` … `wire64`, the same pi ladder and interface
  as ASAP7: `X1 a b wire16 l=100u w={sky130_met1_w} rsh={sky130_met1_rsh} cpl=<F/m>`.
  `cpl` has no default (it is a gap), so a deck cannot pick up a made-up
  wire; omitting `w`, `rsh` or `cpl` stops ngspice with an unknown-parameter error.

Nothing here adapts upstream files, so `ngspice/ADAPTATIONS.md` has no
entry; the table is transcribed from the documentation and carries no
upstream file.
