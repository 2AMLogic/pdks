# GT2N (pinned upstream)

| | |
|---|---|
| What | GT2N: 2 nm nanosheet GAAFET PDK with a backside power distribution network (Georgia Institute of Technology) |
| Upstream | https://github.com/azadnaeemi/GT2N |
| Pin | commit `fe179cb2` (`upstream.lock`). Sparse, blob-filtered fetch of `LICENSE` and the ten TT transistor cards, about 53 KB. Both are also checked against `models.sha256`. |
| Licence | BSD-3-Clause. `LICENSE` here is upstream's, verbatim. Each card carries its own BSD-3-Clause header, "Copyright 2025 Dongwon Jang, Nahid Shazon, Azad Naeemi, or Georgia Institute of Technology"; the adapted copies keep it, and it is reproduced in the top-level `NOTICE`. Upstream ships no NOTICE file. |
| Used here | `device/tt/gt2_w{13,31}_{elvt,ulvt,lvt,svt,hvt}_tt.sp`: BSIM-CMG 111 cards for two sheet widths and five threshold flavours, n-FET and p-FET, TT only. Adapted for ngspice as recorded in `ngspice/ADAPTATIONS.md`, without changing any result. |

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

## Interconnect: a gap

No interconnect table is installed, and `wire.inc` is not either. The
pinned tree does carry interconnect data: `qrc/GT2.ict` gives, per conductor
(GATE, M0-M13, RDL), a minimum width and spacing, a height, a thickness and
a resistivity; per via (V0-V13) a minimum width and spacing and an area
resistance; and a thickness and resistivity for the source/drain diffusion.
`techlib/gt2_tech.lef` gives a width and spacing per layer. No capacitance
table is published: the QRC techfile and the nxtgrd file are extractor
inputs. None of it is transcribed or checked here, so this install has no
wire model and no interconnect value.

## Mismatch and noise

The cards are a calibrated academic model with no variability data:

| | |
|---|---|
| Authors' recommendation | None stated in the README, which documents a Custom Compiler setup only. |
| Mismatch | Not modelled. `sanity/predictive.py scan_cards` finds no statistical construct in the ten cards (20 models). `delvtrand` is a fixed threshold shift, the knob the five flavours are made with, not a random draw. No coefficient is estimated. |
| Noise parameters | None set, so BSIM-CMG 111.2.1's defaults apply: `tnoimod = 0` and `ntnoi = 1.0` for thermal noise, and the release's `ef`, `em`, `noia`, `noib` and `noic` for flicker noise. They are the model's generic values, not extracted for GT2N. |
| Checks | None yet. |

What the sanity suite checks today is the installation itself, all derived:
the 20 definitions and their names, a clean simulator log, the four
evaluated expressions read back from the simulator, the threshold order of
the five flavours for each width and polarity, the wider sheet conducting
more, the on-current sign and the on/off ratio, and the default geometry.
Definitions: `sanity/gt2n/reference.py`. No published device number is
compared yet.

Please cite the PDK when you publish results that use it. The upstream
README asks for:

> D. Jang, P. Kumar, M. N. H. Shazon, S. J. Ram, A. Svizhenko, V. Moroz,
> A. Ceyhan, N. A. Radhakrishn and A. Naeemi, "GT2N: An Open-Source 2nm
> Nanosheet PDK Enabling Multi-Width/VT Benchmarking," *IEEE International
> Symposium on Circuits and Systems (ISCAS)*, 2026.
