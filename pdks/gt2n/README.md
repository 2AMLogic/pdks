# GT2N (pinned upstream)

| | |
|---|---|
| What | GT2N: 2 nm nanosheet GAAFET PDK with a backside power distribution network (Georgia Institute of Technology) |
| Upstream | https://github.com/azadnaeemi/GT2N |
| Pin | commit `fe179cb2` (`upstream.lock`). Sparse, blob-filtered fetch of `LICENSE` and the ten TT transistor cards, about 53 KB. Both are also checked against `models.sha256`. |
| Licence | BSD-3-Clause. `LICENSE` here is upstream's, verbatim. Each card carries its own BSD-3-Clause header, "Copyright 2025 Dongwon Jang, Nahid Shazon, Azad Naeemi, or Georgia Institute of Technology"; the adapted copies keep it, and it is reproduced in the top-level `NOTICE`. Upstream ships no NOTICE file. |
| Used here | `device/tt/gt2_w{13,31}_{elvt,ulvt,lvt,svt,hvt}_tt.sp`: BSIM-CMG 111 cards for two sheet widths and five threshold flavours, n-FET and p-FET, TT only. Adapted for ngspice as recorded in `ngspice/ADAPTATIONS.md`, without changing any result. |
| Interconnect | Transcribed, not fetched: the per-layer numbers of `qrc/GT2.ict`, `nxtgrd/GT2.itf` and `techlib/gt2_tech.lef` at the pin, into `interconnect.csv` (below). The three files' SHA-256 at the pin is in `sanity/gt2n/reference.py`. |

Not fetched: the standard cells (schematics, layouts, abstract views, LEF,
GDS, CDL and Liberty), the technology files (tech LEF, ICT, QRC techfile,
ITF and nxtgrd), the ICV runsets and the OpenROAD example.

## Devices

Bootstrap installs the adapted cards in `<prefix>/gt2n/ngspice/models/`, and
`gt2n.lib` there selects them all with `.lib ".../gt2n.lib" tt`:

- one file per card, `gt2_<W>_<VT>_tt.pm`, holding `gt2_<W>_<VT>_nmos` and
  `gt2_<W>_<VT>_pmos`, with `W` one of `w13`, `w31` and `VT` one of `elvt`,
  `ulvt`, `lvt`, `svt`, `hvt`: 20 models;
- an instance is an OSDI device with five nodes,
  `Nn1 d g s e t gt2_w31_lvt_nmos`, where `e` is the substrate and `t` the
  thermal node, both at ground in a normal deck;
- without geometry parameters it is the card's own device: `l = 14 nm` and
  `nfin = 3`, a stack of three 5 nm sheets.

The ten pinned cards differ by width, threshold flavour and polarity.

- At fixed polarity and threshold flavour, only the sheet width `hfin`
  changes between `w13` (13 nm) and `w31` (31 nm).
- At fixed polarity and width, only `delvtrand` changes across the five
  threshold flavours. BSIM-CMG 111 subtracts it from the threshold,
  so `elvt` has the lowest |Vth| and `hvt`
  the highest, the order the upstream README gives ("HVT > SVT > LVT >
  ULVT > ELVT").
- Only the p-FET card sets `chargewf = 0`, the model's default. Both cards
  use the same names for the remaining parameters. Values can differ by
  polarity. For example, the `w31` LVT card sets `vsat` to 278640 for the
  n-FET and 62793.4 for the p-FET.

VDD is 0.7 V and the nominal temperature 25 °C: both are in the names of
the Liberty libraries (`lib/tt/*_0p7v25c.lib`), which state
`nom_voltage : 0.7` and `nom_temperature : 25`, and `tnom = 25` in every
card. The README announces three process corners "under development"; at
the pin, `device/tt/` and `lib/tt/` are the only ones in the tree.

## Interconnect

Bootstrap installs a per-layer table, `<prefix>/gt2n/ngspice/interconnect.csv`,
with the shared `wire.inc` and a generated `interconnect.inc`. Its rows are
transcribed from three files of the pinned tree, none of which is fetched:
`qrc/GT2.ict` (the QRC techfile), `nxtgrd/GT2.itf` (the text ITF) and
`techlib/gt2_tech.lef`. Each row cites its file and line.

| | |
|---|---|
| Conductors | The ICT gives minimum width, spacing, height, thickness and its own `resistivity` number for GATE, M0-M13 and RDL. The ITF repeats width, spacing and thickness and gives sheet resistance as `RPSQ` in ohm/sq. Pitch is width + spacing. For M0-M13 and RDL, the LEF confirms width, spacing and pitch. Its GATE entry declares only `TYPE MASTERSLICE`. |
| Vias | V0-V13: minimum width and spacing (ICT, which the LEF repeats), resistance per via and the area it is given for (the ITF's `RPV` and `AREA`), and the two numbers of the ICT's `area_resistance`. |
| Gaps | Capacitance per length, isolated and at minimum pitch, and the temperature coefficient of the sheet resistance: published nowhere as a table. The QRC techfile and the nxtgrd file are extractor inputs, and none of it is transcribed or estimated. |

Lengths are printed in um upstream and in nm in the table (RDL's 1.6 um is
1600 nm). The ICT `height` is the level of a conductor's bottom in the ICT
stack, not a size: each conductor's is the one below's plus the thickness of
the dielectric between them.

`interconnect.inc` gives `.param gt2n_<layer>_<w|s|p|h|t>` in metres and
`gt2n_<layer>_rsh` in ohm/sq for every conductor, and
`.param gt2n_v<n>_<w|s>` for every via. So a wire is

    X1 a b wire16 l=100u w={gt2n_m1_w} rsh={gt2n_m1_rsh} cpl=<F/m>

with `cpl` the caller's own: no capacitance per length is published, and
`wire.inc` has no default for it.

Two things a user of the resistance columns should know:

- Sheet resistance. The ITF prints `RPSQ` for all 16 conductors, and each
  equals the ICT's `resistivity` number, for which the ICT states no unit.
  The table takes the ITF's field at its name, ohm/sq, and keeps the ICT
  number in a row of its own (`resistivity_ict`): nothing is divided by a
  thickness.
- Via resistance. The ICT's pair is the ITF's (`RPV`, `AREA`) for 11 of the
  14 vias. They differ on three, and the table keeps both:

      via    ICT area_resistance    ITF RPV, AREA
      V4     40.52  0.000441        27.8,  0.000441
      V12    6.08   0.003136        0.95,  0.02016
      V13    6.08   0.003136        0.15,  0.1296

  `r_via` is the ITF's; `r_via_ict` and `via_area_ict` are the ICT's. Nothing
  in the pinned tree says which is right.

The sanity suite reads the installed table back: every published row against
its constant in `sanity/gt2n/reference.py`, each pitch against its width and
spacing, the gaps, and the `wire.inc` ladder on M1 against the closed-form
Elmore delay at 1, 4 and 64 segments, with a synthetic capacitance and load.

## Mismatch and noise

The cards are a calibrated academic model with no variability data:

| | |
|---|---|
| Authors' recommendation | None stated in the README, which documents a Custom Compiler setup only. |
| Mismatch | Not modelled. The GT2N card scan finds no statistical construct in the ten cards (20 models). `delvtrand` is a fixed threshold shift, the knob the five flavours are made with, not a random draw. No coefficient is estimated. |
| Noise parameters | None set, so BSIM-CMG 111.2.1's defaults apply: `tnoimod = 0` and `ntnoi = 1.0` for thermal noise, and the release's `ef`, `em`, `noia`, `noib` and `noic` for flicker noise. They are the model's generic values, not extracted for GT2N. |
| Checks | The ten pinned cards contain 0 statistical constructs. Of their 20 models, 0 set a noise parameter, including the BSIM-CMG 111 flicker and thermal parameters. `.noise` on the `w31` LVT n-FET at Vg = VDD: the flicker slope is −1.00002 against `ef` = 1. At Vds = 0 the drain noise is 0.526 of `4kT·gds`, a known deviation: BSIM-CMG 111.2.1's thermal term takes its charge from the C-V model (`LeffCV`, `coxeff`) while the conductance comes from the I-V model (`Leff`, `cox`), which differ by 2.029 × 0.255 for the n-FET cards (`dlc` = −7.2 nm, `qmtcencv` = 1.54). The level of neither noise is published. |

## Standard cells and the Liberty libraries

Not installed. Upstream's CDL makes every cell from the card's own devices:
`gt2_6t_inv_x1` is `MM0 Y A vdd pmos_<VT> W=<13 or 31 nm> L=0.014u M=1` and
`MM1 Y A vss nmos_<VT> W=<13 or 31 nm> L=0.014u M=1`. The sanity suite
simulates it, pre-layout:

- The inverter of each of the ten cards reaches both rails within 0.1 mV and
  has a peak gain of 19 to 43; the `w31` LVT one switches at 0.343 V.
- A ring of eleven `w31` LVT inverters oscillates at 53.4 GHz: 18.72 ps a
  period, 0.85 ps a stage.

The Liberty libraries `lib/tt/gt2_6t_<W>_<VT>_tt_0p7v25c.lib` at the pin are
not fetched (about 1.1 MB each). Their `cell_leakage_power` of
`gt2_6t_inv_x1` is copied into `sanity/gt2n/reference.py` with each file's
SHA-256. The cell gives a single leakage power and leaves its input state
unspecified. The report lists this scalar beside the simulated supply power
at A = 0 and A = VDD for each card. The missing state prevents a leakage check.

The libraries' delay, slew and pin-capacitance tables are also a gap.
The printed input capacitance
(0.469 fF) is twice the two gates' own charge (0.228 fF), and the printed
delays are 1.4× to 1.5× the schematic cell's, so the characterized netlist
carries parasitics that are not published.

The sanity suite runs 263 checks of the installation and circuits, covering
180 published values and 83 derived ones. The Nyquist ratio is the one known
deviation. Definitions, sources and gaps: `sanity/gt2n/reference.py`.

Please cite the PDK when you publish results that use it. The upstream
README asks for:

> D. Jang, P. Kumar, M. N. H. Shazon, S. J. Ram, A. Svizhenko, V. Moroz,
> A. Ceyhan, N. A. Radhakrishn and A. Naeemi, "GT2N: An Open-Source 2nm
> Nanosheet PDK Enabling Multi-Width/VT Benchmarking," *IEEE International
> Symposium on Circuits and Systems (ISCAS)*, 2026.
