# Open PDKs for ngspice

One command to set up eight open process design kits (2 nm – 1 µm) for analog
and mixed-signal simulation in [ngspice](https://ngspice.sourceforge.io) on
macOS or Linux. Every upstream source is pinned by commit or SHA-256, fetched
on demand, and verified across **2,151 cited device, corner, mismatch, noise
and interconnect checks** (plus 91 documented upstream deviations).

**Interactive Web Instrument → [pdks.2amlogic.com](https://pdks.2amlogic.com)**
*(Curve Tracer & `gm/Id` Workbench · 2,151-Check Audit Matrix · BEOL Stackups & `.sp` Rosetta Stone)*

```sh
git clone https://github.com/2AMLogic/pdks && cd pdks
./bootstrap.sh --pdk sky130                          # or gt2n,asap5,asap7,gf180mcu,ihp-sg13g2,ihp-sg13cmos5l,tr1um,all
. ~/pdks/env.sh && ngspice -b ~/pdks/sky130/ngspice/example.sp
```

[![8-PDK ngspice subthreshold I-V and gm/Id transit-frequency curves](site/assets/subthreshold.svg)](https://pdks.2amlogic.com)

| `--pdk` | Node & Process | Models | Fetch | Checks | Mismatch | Noise |
|---|---|---|---|---|---|---|
| `gt2n` | 2 nm predictive nanosheet GAAFET (Georgia Tech) | BSIM-CMG 111 (OSDI) | 53 KB | **263/263** (+1 dev) | GAP (0 stat params) | BSIM-CMG defaults (level: GAP; Nyquist DEV) |
| `asap5` | 5 nm predictive GAA nanowire (`r0p4`, ASU) | BSIM-CMG 107 (OSDI) | 0.3 MB | **116/116** (+1 dev) | GAP (0 stat params) | BSIM-CMG defaults (level: GAP) |
| `asap7` | 7 nm predictive FinFET (`r1p7`, ASU / Arm) | BSIM-CMG 107 (OSDI) | 9 MB | **134/134** | GAP (0 stat params) | BSIM-CMG defaults (level: GAP) |
| `sky130` | 130 nm SkyWater CMOS (`sky130A`; `B` identical) | BSIM4 (native) | 21 MB | **681/681** (+43 dev) | `*_mm` (`9×` FETs, 1.8 V to 5 V) | nFET `ef=0.84`, pFET `ef=1.0` (level: GAP; γ nFET, Nyquist DEV) |
| `ihp-sg13g2` | 130 nm IHP SiGe BiCMOS (353 GHz HBT + wafer Si) | PSP 103 (OSDI), VBIC | 3 MB | **294/294** (+18 dev) | `mos_tt_mismatch`, `res/cap/hbt_typ_mismatch` (`mm_ok=1`) | PSP 103 `4×` MOS (level: GAP) |
| `ihp-sg13cmos5l` | 130 nm IHP 5-metal CMOS | PSP 103 (OSDI) | 5 MB | **240/240** (+8 dev) | `mos_tt_mismatch`, `res_typ_mismatch` (default `mm_ok=0`), `moscap_tt_mismatch` (default `mm_ok=1`) | PSP 103 `4×` MOS (level: GAP) |
| `gf180mcu` | 180 nm GlobalFoundries MCU (3.3 V / 5 V / 6 V / 10 V) | BSIM4 (native) | 1.4 MB | **389/389** (+18 dev) | `fets_mm` (6 FETs), `bjt_mc` (4 PNPs) | `ef=0.95` nFET, `1.12` pFET (level: GAP) |
| `tr1um` | 1 µm Tokai Rika 5 V CMOS (OpenSUSI) | BSIM3v3 (native) | 35 KB | **34/34** (+2 dev) | GAP (not provided) | `kf=0`, flicker=0 (level: GAP) |

## Setup notes

The first `./bootstrap.sh` run takes about 3 minutes (ngspice 47 is built from
source with OSDI enabled); each PDK then takes seconds to a minute. The SKY130
sanity suite is the slowest (~2 minutes). Re-runs skip finished steps; pass
`--prefix DIR` to choose an install root (default `~/pdks`).

You need the Xcode Command Line Tools on macOS, or `build-essential bison
flex curl git python3` on Debian/Ubuntu, plus `libllvm18` for the OSDI-based
PDKs (`gt2n`, `asap7`, `asap5`, `ihp-*`) and `zstd` for SKY130.
Bootstrap installs what it can with apt-get or Homebrew (`--no-prereqs` to
skip).

## Using a PDK in your own deck

Each `<prefix>/<pdk>/ngspice/` holds a working `example.sp` and, where the
PDK needs ngspice settings, a `spiceinit`. Copy that file to
`~/.spiceinit`, or to your simulation directory as `.spiceinit`.

| PDK | Load models with | Devices | spiceinit |
|---|---|---|---|
| gt2n | `.lib ".../gt2n/ngspice/models/gt2n.lib" tt` | `Nn1 d g s 0 0 gt2_w31_lvt_nmos` (l = 14 nm, 3 sheets) | loads the BSIM-CMG 111 OSDI |
| asap7 | `.lib ".../asap7/ngspice/models/asap7.lib" tt` | `Nn1 d g s b nmos_rvt l=20n nfin=3` | loads the BSIM-CMG OSDI |
| asap5 | `.lib ".../asap5/ngspice/models/asap5.lib" tt` | `Nn1 d g s b nmos_rvt nfin=2` (one "fin" = 2 nanowires) | loads the BSIM-CMG OSDI |
| sky130 | `.lib ".../sky130/sky130A/libs.tech/ngspice/sky130.lib.spice" tt` | `X1 d g s b sky130_fd_pr__nfet_01v8 w=1 l=0.15` (µm) | `ngbehavior=hsa`, `ng_nomodcheck` |
| gf180mcu | `.include ".../design.spice"` then `.lib ".../sm141064.spice" typical` | `M1 d g s b nfet_03v3 w=1u l=0.28u` | none |
| ihp-* | `.lib ".../libs.tech/ngspice/models/cornerMOSlv.lib" mos_tt` (3.3 V: `cornerMOShv.lib`) | `X1 d g s b sg13_lv_nmos w=1u l=0.13u ng=1` | loads the PSP/R3/MOSVAR OSDI |
| tr1um | `.include ".../tr1um/TR-1um/libs.tech/spice/models/ip62_models"` | `X1 d g s b NMOS w=10u l=1u` | none |

## What `bootstrap.sh` does

1. Checks prerequisites, installing them where it can.
2. Fetches and verifies every pinned source:

   | Component | Pin | Verified by |
   |---|---|---|
   | ngspice | 47, source release | SHA-256 (`tools/versions.lock`) |
   | OpenVAF-reloaded | v24.0.2mob release binary | SHA-256 per platform |
   | BSIM-CMG Verilog-A (ASAP7, ASAP5) | 107.0.0, CedarEDA/CMC.jl @ `548cc7a` | SHA-256 per file |
   | BSIM-CMG Verilog-A 111 (GT2N) | 111.2.1, the BSIM Group's release archive | SHA-256 of the archive and per file |
   | each PDK | commit or release asset, see `pdks/<pdk>/README.md` | git commit id or SHA-256 |

3. Builds ngspice with OSDI support and compiles the Verilog-A models the
   PDK needs.
4. Applies the minimum adaptations. Every one is listed, with its reason, in
   [`ngspice/ADAPTATIONS.md`](ngspice/ADAPTATIONS.md). ASAP7, ASAP5 and
   GT2N need a few, none of which changes a result; the others need none to
   PDK files.
5. Runs a smoke test and the sanity checks.

Directories it creates carry a stamp file. It refuses to overwrite a
directory it did not create.

## Sanity checks

`sanity/run.py --pdk NAME --prefix DIR` runs `sanity/<pdk>/`. Every check
cites its source and is labelled **published** (a printed value or
window), **bound** (a published limit) or **derived** (no published value;
a physics check). Where a source doesn't state its extraction method, the
definition used is documented next to the reference values.

The table's `Checks` column is what `sanity/run.py --json` records in
`<prefix>/<pdk>/sanity-results.json`: the passed and the total of a PDK's
checks, and the known deviations beside them. `scripts/check-readme-counts.py`
holds the README to it. CI compares each PDK's row with its results file on
every platform that runs it (Linux arm64 runs only sky130, gf180mcu and
tr1um), and the headline totals with the sums of the rows, which needs no
install. The counts are the same on every platform; should one differ, that
job fails with the measured counts, and the difference is noted here.

- **GT2N.** The ISCAS 2026 paper is linked to IEEE Xplore only, which
  returned an empty page to every fetch made for these checks, so none of
  its tables is transcribed. The 263 passing checks cover 180 published values
  and 83 derived ones. The Nyquist comparison records one **known deviation**.
  - The installed set is the 20 models of the ten cards, each defined once
    under its contract name, `gt2_w{13,31}_{elvt,ulvt,lvt,svt,hvt}_{nmos,pmos}`,
    and a deck that loads all of them runs without a warning.
  - GT2N's cards are HSPICE: four parameters per polarity come as quoted
    expressions (`VSAT1="10**4.41992"`), which ngspice would cut to their
    leading number. The adaptation evaluates them, and the checks read them
    back from the simulator and compare with the expression's value.
  - At VDD 0.7 V, 25 °C, every card at its own 14 nm gate and 3-sheet stack:
    the threshold magnitude rises from `elvt` to `hvt` for each width and
    polarity (the flavours differ only in a fixed threshold shift), and the
    on- and the off-current both fall with it (the `w31` n-FET: 223 down to
    131 µA on, 54.8 nA down to 0.042 nA off); the 31 nm sheet conducts 2.05×
    to 2.10× what the 13 nm one does, the on-current sign follows the
    polarity and the off-current stays below it.
  - Two instances of the `w13` ELVT n-FET exercise geometry overrides at the
    same bias. Going from 3 to 6 sheets doubles on-current. Going from a 14 nm
    to a 28 nm gate lowers on-current from 108.9 to 73.48 µA.
  - The inverter of every card (upstream's `gt2_6t_inv_x1`: the card's own
    n-FET and p-FET) reaches both rails within 0.1 mV and has a peak gain of
    19 to 43. The `w31` LVT one switches at 0.343 V, 7 mV under VDD/2.
  - A ring of eleven of them oscillates at 53.4 GHz: 18.72 ps a period,
    0.85 ps a stage, five consecutive periods equal within 5·10⁻⁶. Its nodes
    reach both rails and overshoot them by 37 to 50 mV through gate-drain
    coupling.
  - Noise (the `w31` LVT n-FET at Vg = VDD): the flicker slope is −1.00002
    against the model's `ef` = 1.0. At Vds = VDD the 1 MHz sample includes
    flicker noise, so the thermal coefficient remains undetermined. The
    drain noise at Vds = 0 is **0.526 of
    the Nyquist value `4kT·gds`**. BSIM-CMG
    111.2.1 takes the thermal-noise charge from its C-V model (`LeffCV`,
    `coxeff`) and the conductance from its I-V model (`Leff`, `cox`); for
    the n-FET cards the two differ by 2.029 × 0.255. Overriding `dlc` and
    `qmtcencv` on a copy of the card confirms it: 0.259 with `dlc = 0`, 2.06
    with `qmtcencv = 0` and 1.015 with both.
  - Each of the ten Liberty libraries gives a single `cell_leakage_power`
    for `gt2_6t_inv_x1`. The input state used for characterization is
    unknown. The report records the published value alongside the simulated
    supply power at A = 0 and A = VDD as informational data.
  - The Liberty's delay, slew and pin-capacitance tables are a gap. The
    schematic cell does not reproduce them: the printed input capacitance
    (0.469 fF) is twice the two gates' own charge (0.228 fF) and the printed
    delays are 1.4× to 1.5× the schematic's, so the characterized netlist
    carries parasitics that are not published.
  - Mismatch is a gap: no card sets a statistical or a noise parameter, so
    BSIM-CMG 111's generic defaults apply and nothing is estimated.
  - The interconnect table (`interconnect.csv`) cites a file and line for
    each published value from `qrc/GT2.ict`, `nxtgrd/GT2.itf` or
    `techlib/gt2_tech.lef` in the pinned tree.
    The ICT gives widths and spacings for GATE, M0-M13, RDL and V0-V13.
    The LEF confirms them for the routing and via layers and lists GATE
    only as a masterslice. The ITF gives sheet resistance as `RPSQ`, which
    matches the ICT's `resistivity` number. The table preserves both via
    resistance values where the ICT and ITF disagree (V4, V12 and V13).
    Pitch is derived (width + spacing). The `wire.inc` ladder runs on
    M1 against the closed-form Elmore delay, with a synthetic capacitance
    and load. Capacitance per length and the sheet-resistance temperature
    coefficient are not published, so they are explicit gaps, not estimates.
    Sources, definitions and gaps: `sanity/gt2n/reference.py`; details:
    `pdks/gt2n/README.md`.
- **ASAP7.** Compared with Clark et al. 2016, Tables 3–4, for all eight
  devices:
  - Idsat and Ieff within 0.04 %, Vt within 5 mV, SS within 0.4 mV/dec.
  - FO4 delay is checked as below the published post-layout values.
  - The VTC and an 11-stage ring oscillator are derived checks, because
    no published values exist.
  - The paper doesn't state its extraction methods. The definitions that
    reproduce its tables for every device at once are: Ioff is channel
    current, which excludes GIDL; Vt is taken at 10 nA per fin; SS is the
    10–100 nA decade; DIBL divides Vtlin − Vtsat by 0.85 V, not by the
    0.65 V its own two drain biases span.
  - That 0.85 V span was recovered by solving the printed column for the
    denominator it implies, device by device: the eight come out between
    0.8424 and 0.8629 V (mean 0.8543 V), and 0.9 − 0.05 V is the only
    round value inside that range. DIBL is now checked within 1.0 mV/V,
    the assumption stated next to the reference values. Two things it
    doesn't settle are recorded in `sanity/asap7/reference.py`: the
    paper's own prose targets "around 30 mV/V", which our *un*-normalised
    numbers match and its table doesn't, and ASAP5 uses the
    un-normalised span.
  - Interconnect: the layer table (`interconnect.csv`) is checked against
    the paper's Table 1 (width, pitch; spacing and thickness derived from
    them and the stated 2:1 aspect ratio), and the `wire.inc` RC ladder
    against the closed-form Elmore delay. Sheet resistance, via
    resistance and capacitance per length are not published in the pinned
    repository, so they are explicit gaps, not estimates.
- **ASAP5.** All eight nanowire FETs against Vashishtha and Clark 2022,
  Tables 8–9:
  - Idsat and Vtsat match every printed digit. Vtsat uses the paper's
    stated 50 nA criterion.
  - Ioff is within 5 %, and DIBL within 0.1 mV/V for seven devices.
  - SS reads 0.6–0.9 mV/dec low; the paper doesn't state its definition.
  - nmos_sram's DIBL (22.1 vs 20.06) is a known deviation. The paper
    says its SRAM models came from an earlier calibration.
  - Interconnect: the layer table (`interconnect.csv`) is checked against
    the paper's Table 5 (width, pitch; spacing and thickness derived from
    them and the stated 2:1 aspect ratio), and the `wire.inc` RC ladder
    against the closed-form Elmore delay. Sheet resistance, via
    resistance and capacitance per length are not published as numbers,
    so they are explicit gaps, not estimates.
- **SKY130.** Vt, Idsat and leakage of the 1.8 V FETs (standard, plus
  the LVT nFET and LVT/HVT pFETs), against SkyWater's e-test MIN–MAX
  windows ("Device Details" tables):
  - The tables' TT column matches SkyWater's continuous ("combined")
    models, which ship in the same build but aren't the default.
    - Against those, Idsat is within 0.4 %, and this is checked.
    - The default binned models sit +4.7 % (n) and +7.7 % (p) above the
      column, which is printed for information.
  - Two threshold rows are **known deviations**, reported on every run:
    the narrow 0.42/1 µm nFET's Vt (0.60 V) is above its window, and the
    narrow 0.42/8 µm LVT pFET's EDR window lies entirely outside the
    table's own TT value, which looks like a source typo (model 0.714 V).
  - Resistors, against SkyWater's e-test NOM / LSL / USL tables at TT:
    all 24 P+ precision poly geometries (end-to-end Ω) and 13 generic
    sheet-resistance rows (Ω/□), from diffusion and wells to poly, li1 and
    met1–met5. The tables give no test conditions, so 30 °C, 10 mV, the
    bulk connection and the generic geometry are our choices
    (`sanity/sky130/reference.py`).
    - The precision models are voltage dependent, so those 24 windows are
      shown to hold at 10 mV only.
    - `ll` < `tt` < `hh` holds for every row.
    - Two **known deviations**: N-well is 1700 Ω/□ (550–1350) and isolated
      P-well 3817 Ω/□ (2565–3535). Both are also held to their model-card
      values.
    - The li1 card sits 4.7 % under NOM, inside its limits.
    - Not covered: deep N-well (`RSDNW`, no model found), the electrical
      linewidths `WN`, `WP` and `WGPUC15`, and `RP0P69NONLIN` (voltages not
      published).
- **SKY130 vertical BJTs and capacitors.** At 30 °C, all 16 forward gain
  and base-emitter voltage rows for the two NPN and two PNP sizes pass their
  e-test limits. Both MiM layers meet the area and perimeter limits. Of 17
  VPP cells measured at 1 MHz, two exceed their upper limits with the body
  and shields grounded. `VPP_100_M3S` gives 116.14 fF (limit 110.79) and
  `VPP_100_POLYM5S` gives 162.26 fF (limit 161.57). Both cells have
  separate checks against their pinned model capacitance. The LVT and HVT MOS
  varactors have derived bias and corner checks. Their absolute e-test
  limits need an unpublished device multiplicity.
  [Measurement conditions and omitted rows](pdks/sky130/README.md#vertical-bjts-and-capacitors).
- **SKY130 5 V and native FETs** (`sanity/sky130/hv.py`, sources and
  definitions in `hv_reference.py`). The tables state no temperature, bias
  or Vt method, so these are this repo's conventions: 27 °C, Vds 50 mV for
  Vt (max-gm) and VDD (5 V; 3.3 V for the 3.3 V native) for Idsat.
  - `nfet_g5v0d10v5` and `pfet_g5v0d10v5`: Vt at 7/8 and 7/0.5 µm, Idsat at
    7/0.5 µm. TT against the e-test MIN–MAX window; ff, ss, sf and fs
    relative to TT, within 3 % (Idsat) and 15 mV (Vt).
  - `nfet_03v3_nvt` (10/0.5, 0.42/0.5) and `nfet_05v0_nvt` (10/4, 10/0.9,
    0.42/0.9): TT only; Idsat at 10/0.5 and 10/0.9. The source's TT model
    values of the 10/0.9 Vt and Idsat rows are swapped and are used after
    reassignment (the e-test windows are in the right rows).
  - **Known deviations.** The published 5 V Idsat at 7/0.5 µm (12.1 and
    7.02 mA) is about 2.8 times the model's (4.36 and 2.49 mA). At W = 20 µm
    the models give 12.23 and 7.14 mA, so the rows look like another width
    was measured; that is an inference, printed as information and not
    checked. Absolute 5 V drive current therefore has **no passing check**;
    only its corner-to-TT ratio does. The 3.3 V native nFET's Idsat (5.47 mA)
    is above its window (max 5.291), and the 5 V pFET's FS/SF Idsat columns
    are transposed as the 1.8 V pFET's are.
  - Not compared: the narrow (0.42 µm) 5 V rows, leakage rows, and 10/4 for
    `nfet_03v3_nvt`, which has no model bin there.
- **SKY130 16 V, 20 V and ESD nFETs/pFETs** (`sanity/sky130/power_esd.py`,
  sources, biases and evidence in `power_esd_reference.py`): five 20 V
  devices, both 16 V devices and the 5 V and 1.8 V ESD nFETs. Vt and drain
  currents at TT against the e-test MIN–MAX window, on-resistance where the
  table gives it, and ff, ss, sf and fs relative to TT.
  - The tables state no temperature or bias. The released TT models
    reproduce the printed values at 30 °C, `m=2` for the 20 V devices and
    R<sub>on</sub> = 0.5 V / I<sub>d</sub>(Vg 5 V, Vd 0.5 V).
  - Each device uses its own gate bias. The 1.8 V ESD nFET's Vt sweep
    spans 0 to 1.95 V. The `pfet_g5v0d16v0` 20/2.2 µm rows are gaps
    because the installed long bin spans 2.15–2.17 µm.
  - **Known deviations**, each with a counted check of its explanation:
    FS and SF are exchanged on 20 corner rows (`pfet_20v0`, the 16 V nFET
    current, the 16 V pFET R<sub>on</sub> and the ESD nFET current); the
    zero-VT nFET's model columns disagree with its own EDR (four Vt shifts);
    and the 1.8 V ESD nFET's current is outside its EDR window, as the
    table's own TT column is.
  - Gaps: body-biased Vt, breakdown, body current, leakage, specific
    on-resistance, and installed models with no table row.
    [Full list](pdks/sky130/README.md#16-v-20-v-and-esd-transistors).
  - Interconnect: the layer table (`interconnect.csv`) is checked against
    SkyWater's periphery design rules (width, spacing of li1, met1–met5
    and the cuts), the RCX sheet resistance and the three published
    layer-to-layer capacitance matrices; pitch is derived, and the
    capacitance is checked to fall with separation (derived). The
    `wire.inc` RC ladder is checked against the closed-form Elmore delay,
    using the published met1 sheet resistance. Thickness, capacitance per
    length to the substrate and via resistance are not published, so
    they are explicit gaps, not estimates.
  - BSIM4 code version: the 6115 binned MOS cards (including all corner
    variants and one MOS card in the VPP capacitor model) and 373 continuous
    MOS cards are read for `level` and `version`, and one device per implementation is
    asked with `showmod`. 6108 binned and 372 continuous cards declare
    level 54, version 4.5 and run as BSIM4v5 (the nine devices checked
    below, and the continuous `nfet_01v8`/`pfet_01v8`); the one `pfet_20v0`
    card of each set declares 4.62 and runs as BSIM4v6; the six latch and
    pass cards are BSIM3 (level 49, version 3.2: BSIM3v32). The separately
    installed SONOS flash BSIM3 cards are outside the sanity-suite inventory.
- **GF180MCU.** Idsat and Vth0 of five FETs against GF's typical EP
  targets (the 5 V, SAB and resistor rows are listed below). All match to printed precision (e.g. 510.0 vs 510 µA/µm,
  0.630 vs 0.63 V). Ioff and subthreshold slope are checked against the
  electrical-spec limits.
  - BSIM4 code version: all 198 MOS cards in `sm141064.spice` and both 10 V
    asymmetric core cards in `smbb000149.spice` are read for `level` and
    `version`. Each library's inventory check names cards from unexpected
    families. The JSON results give the observed card count and declared
    version for each expected family, listing distinct versions if bins
    disagree. One device per family is asked with `showmod` which
    implementation ngspice 47 picked, including the two 10 V subcircuits
    under their `typical` library section. The `nfet_03v3`, `pfet_03v3` and
    `nfet_06v0` cards declare 4.5 and run as BSIM4v5. `pfet_06v0`,
    `nfet_06v0_nvt` and both asymmetric cores declare 4.6 and run as
    BSIM4v6. The 6 V nfet/pfet split is a **known deviation**, recorded from
    `mithro/gf180-tcad`: an engine with no BSIM4 before 4.6.1 (Xyce 7.10)
    reads 0.555–0.61 % more nfet subthreshold current. Reproduced without
    Xyce: the `nfet_06v0` card copied with `version=4.6` into the run's
    scratch directory (`altermod` cannot change it) and swept beside the
    pinned one at 10/0.6 µm, Vds = 5 V gives 0.587 % more current at
    Vg = 0.41 V, a gate shift of −0.229 / −0.237 / −0.254 mV at 1 nA /
    100 nA / 1 µA (upstream's Xyce: −0.229 / −0.237 / −0.254), fading to
    7·10⁻⁵ at Vgs = 5 V. The pinned card's own gate voltages match
    upstream's table to all six digits, so the card at our pin is theirs.
    [ADAPTATIONS.md](ngspice/ADAPTATIONS.md) records the generated card's hash.
  - Interconnect: the layer table (`interconnect.csv`) is checked against
    GF's design rules (M1–M5 width and spacing, via size), the EP sheet
    resistance, its temperature coefficient and via resistance, and the
    application note's metal thickness; pitch is derived. The `wire.inc`
    RC ladder is checked against the closed-form Elmore delay with the
    published M1 sheet resistance. Capacitance per length exists only as
    plots, so it is an explicit gap, as is the via height.
  - 5 V `nfet_05v0` (10/0.6 µm) and `pfet_05v0` (10/0.5 µm) at ss, typical
    and ff: Idsat and Vth0 against GF's 5 V targets, Ioff at 5.5 V against
    the 10 pA/µm limit. Seven **known deviations**: nFET Vth0 is 0.842 V at
    ss and 0.716 V typical (printed 0.82, 0.70); pFET Vth0 is 0.976, 0.846
    and 0.715 V (printed 0.96, 0.83, 0.70); and pFET Idsat is 189 and
    235 µA/µm at ss and typical (printed 200, 240). GF's 5 V SAB table
    prints different values for the same cards (e.g. 0.72 / 0.84 V typical
    Vth0), and the pFET model follows that one.
  - SAB (`*_dss`) MOSFETs at 3.3 V (10/0.28 µm), 5 V (10/0.6, 10/0.5) and
    6 V (10/0.7, 10/0.55), each polarity: Idsat, Vth0 and Idlin at ss,
    typical and ff. All match. GF states no Idlin bias: |Vds| = 0.1 V is
    assumed.
  - `nfet_06v0_nvt` gated-off leakage (Vgs = Vt0 − 0.5 V, 6.6 V) against
    the 50 µA/µm limit, with the model's own extracted Vt0. The model gives
    about 1.3·10⁻⁶ µA/µm, so the limit as printed is very loose (the printed
    typical of 1 would match if the unit were pA/µm; that is not assumed).
  - `ppolyf_u_3k` sheet resistance at `res_ff`, `res_typical` and `res_ss`
    (2250, 3000, 3750 Ω/□, the film between the two end resistors) against
    GF's 2250–3750 window. Its TCR1 and VCR1 are gaps.
  - 10 V asymmetric LDMOS (`nfet_10v0_asym`, `pfet_10v0_asym`, 25/0.6 µm)
    at slow, typical and fast: Idsat and Vtlin against GF's HV targets,
    Idlin and Ioff (Vgs = 0 assumed) against the electrical-spec limits.
    Idsat matches within 1 % and the nFET's Vtlin within 2 mV. Four
    **known deviations**: GF's table prints the pFET's slow and fast Vtlin
    the other way round from the model (−1.163 V slow against −0.88 V
    printed; −0.887 V fast against −1.16 V), so both rows and the slow-to-fast
    order deviate; and the nFET's fast Idlin is 33.51 against a 33.5 µA/µm
    maximum.
  - Schottky diode `sc_diode` (0.62/20 µm, m = 4) at the three diode
    corners: Von, breakdown and leakage against the EP nominal table, at the
    biases of the Model Reference Guide 3.2. Typical gives 0.321 V, 17.3 V
    and 35.4 nA/µm² (published 0.32, 17, 35). Three **known deviations**:
    slow Von is 0.4207 V (max 0.42), fast leakage 206 nA/µm² (max 200), and
    ngspice 47 applies `m` twice to an instance given by `w` and `l` (16×
    the current at `m=4`): give `area` and `pj` instead.
- **IHP SG13G2 / SG13CMOS5L.** Every MOS row of IHP's process
  specification, for both the 1.2 V and the 3.3 V devices: Vt at three
  geometries, Idsat, Ioff, DIBL and SS. Each uses the spec's own
  extraction definition and is checked within its MIN–MAX window.
  SG13G2 adds three HBTs, against β, Ic at VBE 0.7 V, fT and fmax:
  - npn13G2: β 722 (spec 650 typ), Ic 3.69 µA (3.8), fT 353 GHz (≥ 300),
    fmax 456 GHz (≥ 400).
  - npn13G2l (1 µm emitter): β 718, Ic 3.82 µA (3.8), fT 351 GHz (≥ 280),
    fmax 457 GHz (≥ 380).
  - npn13G2v (high voltage): β 773, Ic 4.72 µA (4.7), fT 105 GHz (≥ 90).
    Its fmax, 267.5 GHz (≥ 280), is a **known deviation**.
  - The Early voltage has a target (150 V) but no limits, so it is printed
    as information and not checked.
  - The SG13G2 Schottky diode gives 0.3761 V at 100 µA/µm² and
    −0.07731 µA/µm² at −2.5 V. Both meet the published limits at 27 °C.
  - Both PDKs have six S-varicap deviations at 15.8 GHz. At −3, 0 and
    +3 V gate-to-well bias, differential capacitance is 22.56, 34.79 and
    40.99 fF. Those numbers are close to the table's targets in fF/µm².
    Dividing by its stated 11.22 µm² gives 2.011, 3.101 and 3.653 fF/µm²,
    all below the published minima. Q is 38.72, 31.44 and 27.77 against
    minima of 50, 35 and 35. The differential port follows IHP's 15.8 GHz
    example. The specification leaves the terminal connections unspecified.
  - Interconnect: the layer table (`interconnect.csv`) is checked against
    the process specification and layout rules (width, spacing, thickness,
    sheet resistance and its temperature coefficient, area capacitance, via
    width and resistance; pitch and via height derived), Rs × t is bounded
    below by bulk aluminium, and the shared `wire.inc` ladder against the
    closed-form Elmore delay. Capacitance per length is not published
    (area capacitance only), so it is an explicit gap, not an estimate, as
    are the two quantities SG13CMOS5L's spec prints as `tbd`.
- **TR-1um.** Drain current of the 5 V NMOS and PMOS at 17 bias points,
  against the simulated curves in Tokai Rika's reference manual (Table
  I-2-7).
  - The manual prints no numbers, so we digitised the figures and check
    within ±5 %.
  - NMOS matches within 2 %. PMOS runs 1–5 % low, and one point is a
    known deviation.
  - The silicon measurements in the same figure are printed for
    information.
  - Interconnect: the layer table (`interconnect.csv`) is checked against
    the design-rule table in the repository (M1, M2 and V1 width and
    spacing; pitch derived), and the `wire.inc` RC ladder against the
    closed-form Elmore delay. Thickness, sheet resistance, capacitance
    per length and via resistance are printed by no public document, so
    they are explicit gaps, not estimates.

### Corners

Where a PDK publishes corner values, the corners are checked too. How strong
each check is depends on what was published:

- **GF180MCU (published).** The ss and ff models land on GF's slow and fast
  EP targets for Idsat and Vth0, for all five 3.3 V, 6 V and native FETs,
  within 2 % / 10 mV. The SAB FETs do too, as do the 10 V LDMOS apart from
  the pFET Vtlin columns and the 5 V FETs apart from the rows listed above.
- **SKY130 (published, relative to TT).** Each corner's shift from TT
  matches the table's own shift: Idsat within 3 %, Vt within 15 mV.
  - FF and SS check out fully.
  - The table's FS and SF columns contradict each other. In the nFET Vt
    row and the pFET Idsat row they are swapped relative to the other row.
  - Those four entries are reported as known deviations, and each matches
    once FS and SF are swapped.
  - The 5 V devices follow the same rule. Only the pFET's Idsat row is
    transposed (two more known deviations).
  - The 16 V, 20 V and ESD devices follow it too; their exchanged FS/SF
    rows are listed with them above.
- **SKY130 mismatch and noise (derived; nothing published).** SkyWater's
  documentation at the pinned commit gives no Pelgrom coefficient, no
  flicker level and no thermal-noise gamma, so these are gaps, not
  estimates. The checks use the model files and physics:
  - Mismatch is on in the `*_mm` library corners (`mc_mm_switch=1`);
    `tt` gives zero spread. Each instance draws spreads that scale as
    `1/sqrt(l*w*mult)`, on `vth0`, `toxe` and `voff` for the nFET and on
    those plus `nfactor` for the pFET (whose `voff_slope` is 0 — the two
    1.8 V devices do not carry the same set of terms; see
    `pdks/sky130/README.md`). The checks run, **for all nine devices that
    carry the switch** (the five 1.8 V devices `nfet_01v8`, `pfet_01v8`,
    `nfet_01v8_lvt`, `pfet_01v8_lvt` and `pfet_01v8_hvt`, and the 3.3 V /
    5 V `nfet_03v3_nvt`, `nfet_05v0_nvt`, `nfet_g5v0d10v5` and
    `pfet_g5v0d10v5`), 100 samples at three areas (via `mult`) and require
    `sigma*sqrt(area)` to be constant within 3 sampling errors, for the
    pair offset, Vt and beta. Each 3.3 V / 5 V device sits at its shortest
    legal channel (0.5 µm, or 0.9 µm for `nfet_05v0_nvt`) and sweeps its
    own rail. `sigma(Vt)*sqrt(area)` is also bounded below by that device's
    own `vth0` slope, as its bound bin applies it (nFET 3.356, pFET 7.356,
    LVT nFET 5.456, LVT pFET 9.789, HVT pFET 5.50, 3.3 V native nFET 6.0,
    5 V native nFET 1.2 mV µm) and `sigma(dVgs)*sqrt(area)` by `sqrt(2)`
    times it, which together with a mean-Vt window rules out a dead or
    wrongly-wired deck reading as a pass. Both `g5v0d10v5` devices have
    `vth0_slope = 0` in every bin, so for them that bound is a liveness
    floor instead (0.1 mV µm: above the deck's own numerical floor, far
    below their measured 9 to 11 mV µm); their spread is carried by `toxe`,
    `voff` and `nfactor`. Same seed gives identical output.
  - Noise, for both standard 1.8 V devices at 7/8 µm: the flicker exponent
    equals the model's `ef` (nFET 0.84, pFET 1.0, the same in every bin of
    the device). The pFET's thermal gamma is 0.89, inside the long-channel
    range 2/3 to 1. The BSIM4.5 thermal model (`tnoimod=1`) accounts for
    three **known deviations**. The nFET's thermal gamma is 2.05 (its `rnoia`
    is 0.94 against the pFET's 0.69). At Vds = 0 the channel noise is 0.91
    (nFET) and 0.87 (pFET) of the Nyquist value `4kT*gds`. ngspice 47's
    BSIM4v5 implementation subtracts a term set by `rnoib` (0.26 and 0.34)
    from the channel source. It computes series-resistance noise separately.
    The pFET's gate bias of 1.71 V in device terms gives the same 0.66 V
    overdrive as the nFET.
  - 14 of 1308 MOS models lack `ntnoi`/`tnoia` (or `noia`); none has
    `noia = 0`. They are listed in `sanity/sky130/reference.py`.
  - The mismatch checks draw 100 offset pairs and 200 single devices for
    each of nine devices at three areas, plus the switch and seed controls,
    on one core. They draw them in batched decks
    (`sanity/sky130/mismatch_{pairs,devices}.sp.in`): one ngspice process
    holds every device's pairs per library corner and one sweeps each
    device's single devices, so the mismatch stage loads the library in 15
    processes (three run a device's single devices with the switch off, one
    runs the example deck at two samples), against 54 processes and 2781 `reset`s when it drew one sample per `reset`. Measured
    with `sanity/run.py --pdk sky130 --prefix <prefix>`, ngspice 47, both
    versions running side by side on one loaded 16-core / 32-thread AMD Ryzen
    AI MAX+ 395 Linux box (load average 29 to 50): the mismatch stage took
    735 s before and 303 s after, the whole run 1094 s before and 689 s after.
    The "after" times predate the three switch-off processes.
- **IHP mismatch and noise (derived; nothing published).** Neither process
  specification gives a MOS Pelgrom coefficient, a flicker level or a
  thermal-noise gamma ([G2] Attachment A.am defines the matching
  coefficient, but no table row carries a value), so these are gaps, not
  estimates. The checks use all four 1.2 V and 3.3 V MOS model cards
  (`sg13_lv_nmos`, `sg13_lv_pmos`, `sg13_hv_nmos`, `sg13_hv_pmos`), which
  SG13CMOS5L shares with SG13G2 (same values, same results):
  - Mismatch is on in `.lib mos_tt_mismatch` for instances with `mm_ok=1`
    (`mm_ok=0` gives zero spread). Each instance draws `delvto` and
    `factuo` spreads that scale as `1/sqrt(m*l*w)` plus absolute `w`/`l`
    spreads. The checks run 200 pairs at three areas and require
    `sigma(Vt)*sqrt(area)` to be constant within 3 sampling errors and at
    least the model's own `delvto_mm` (1.2 V nMOS 3.9, pMOS 2.2; 3.3 V nMOS
    7, pMOS 4.5 mV µm); the beta spread must match the quadrature sum of
    `factuo_mm` and the `dw`/`dl` terms. Same seed gives identical output.
  - Noise: the flicker exponent equals the model's `efo` — 1.0 on three
    cards, 1.152 on the 3.3 V pMOS, the only one where it is not 1 — and the
    thermal gamma lies between 2/3 and 1. The gamma and the Nyquist ratio are
    checked after division by the card's own `fnto`, PSP 103's "thermal noise
    coefficient", which both are exactly proportional to; that is a no-op for
    the three cards with `fnto` = 1.0 and divides out the 1.85 of the 1.2 V
    pMOS. The raw, un-normalised model levels are reported alongside. One
    **known deviation** per PDK: the 1.2 V nMOS channel noise at Vds = 0 is
    1.026 of the Nyquist value `4kT*gds`.
  - The mismatch and noise checks add about a minute of single-core ngspice
    per PDK, 1.6 times what the nMOS-only checks took (measured 84 s against
    52 s on the same host: four devices instead of two).
- **IHP passives and HBT mismatch (derived; nothing published).** Neither
  specification publishes a resistor, capacitor, varactor or HBT matching
  coefficient ([G2] Attachment A.al defines the HBT one, but no table row
  carries a value), so the checks take each `*_mod_mismatch.lib` of the
  pinned tree as the model and verify that the simulator reproduces it:
  zero spread with the switch off, identical output for identical seeds, and
  the spread against the file's own terms across sizes and multiplicities,
  within 3 sampling errors of 200 samples. Every PDK is audited at its own
  pin, and the two differ:
  - Resistors `rsil`, `rppd`, `rhigh` (both PDKs, r3_cmc): the sheet
    resistance is log-normal with `smm_rsh/sqrt(m·L·W)` and `w`, `l` take
    absolute spreads `smm_w/sqrt(m·L)`, `smm_l/sqrt(m·W)`. Checked at
    10×100 µm, 5×20 µm and m = 4: `sigma(ln R)` within 3 sampling errors of
    the quadrature sum (rsil 0.038 % at 10×100 µm) and the product
    `sigma·sqrt(m·W·L)` constant. v0.3.0 (SG13G2) draws `nsmm = gauss(1, 1, s)`,
    whose mean is 1, so `res_typ_mismatch` raises R even with the spread off
    (+0.031 % for rsil at 10×100 µm, +0.15 % for rhigh): three **known
    deviations**, fixed in IHP's dev tree as `agauss(0, 1, s)`, which
    SG13CMOS5L is pinned to. The coefficients differ too: `smm_rsh` 1.2 /
    1.5 / 5 %·µm in v0.3.0, 1.7 / 2.0 / 5.0 %·µm in dev; `smm_w = smm_l`
    0.01 µm^1.5 against 0.006 (rhigh 0.009).
  - MIM `cap_cmim` (SG13G2 only; SG13CMOS5L has no MIM layer): the
    capacitance is scaled by `1 + (agauss(1, 0.01, s) − 1)/sqrt(l·w)`, a
    Pelgrom coefficient of 1 %·µm: `sigma(ln C)` 0.050 % at 20×20 µm and
    0.103 % at 10×10 µm, the product constant.
  - HV varactor `sg13_hv_svaricap` (both): absolute `w`, `l` spreads of 3 nm
    each, with no area and no `Nx` scaling, because the draw is per instance.
    The capacitance is not proportional to `w·l`, so the two sensitivities
    come from the mismatch-free model at `w`, `l` ± 1 %: `sigma(ln C)`
    0.43 % at 3×0.6 µm, the same at `Nx` = 4, and √2 times it for a pair.
  - MOS caps `sg13_moscap_n`, `sg13_moscap_p` (SG13CMOS5L only; no such file
    at v0.3.0): the LV MOS terms on a PSP card. `delvto` shifts the C-V curve
    sideways, so the gate voltage at which C crosses a fixed level on the
    inversion edge moves by it: `sigma` 0.41 mV (n) and 0.26 mV (p) at
    10×10 µm, within 3 sampling errors of `delvto_mm/sqrt(m·A)` in quadrature
    with the `w`/`l` terms; 0.78 and 0.47 mV at 5×5 µm, 0.23 and 0.13 mV at
    m = 4.
  - HBT `npn13G2` (SG13G2 only; SG13CMOS5L is CMOS-only): one term, the VBIC
    area factor `agauss(1, 0.1, s)`, a 10 % spread of every current and
    capacitance with no `Nx` scaling: `sigma(ln Ic)` 10.7 % at `Nx` = 1 and
    10.8 % at `Nx` = 4 (VBE 0.7 V, VCB 0), and β unchanged (3e-5). The file's
    five other `npn13G2` wrappers carry the identical term (checked).
  - SG13CMOS5L's MoM capacitors `cap_cmomi`, `cap_cmomf` have no mismatch
    model: `cornerCAP.lib` says so, `cap_typ_mismatch` is the nominal model
    and gives zero spread, a documented gap.
  - Every `*_mismatch.lib` of the pinned tree (8 per PDK) is listed with its
    number of statistical terms. Changes to the file list or to any term
    count fail a check. These checks add 3 s (SG13G2) and 5 s (SG13CMOS5L)
    of single-core ngspice. Details per PDK: `pdks/ihp-*/README.md`.
- **ASAP7 and ASAP5 mismatch and noise (predictive: no measured statistics).**
  Neither paper nor the PDK notes give a variability, mismatch or noise
  recommendation for the devices (ASAP5's paper treats lithography
  variability for the layout rules only), so the mismatch column reads "not
  modelled" and no Monte Carlo deck exists; no variability value is estimated.
  The checks scan the pinned cards (0 statistical constructs, 0 noise
  parameters set: BSIM-CMG 107's generic defaults apply), and run `.noise` on
  an `nmos_rvt` (10 fins): the drain noise at Vds = 0 equals `4kT*gds` within
  2 % (derived; read at a bias where gate-current shot noise is small) and the
  flicker exponent equals the default `ef` = 1. Details: `pdks/<pdk>/README.md`.
- **GT2N mismatch and noise (predictive: no measured statistics).** The
  README and the cards give no variability, mismatch or noise data, so the
  mismatch column reads "not modelled" and no value is estimated. The scan
  found 0 statistical constructs across the ten pinned cards. None of the
  20 models set a flicker or thermal noise parameter. On the `w31` LVT n-FET
  at Vg = VDD, the flicker exponent from `.noise` equals the default `ef` = 1.
  The drain noise at Vds = 0 is 0.526 of the
  Nyquist value `4kT·gds`, a **known deviation** of BSIM-CMG 111.2.1's
  formulation: its charge-based thermal term uses the C-V charge (`LeffCV`,
  `coxeff`) against the I-V conductance (`Leff`, `cox`), which differ by
  2.029 × 0.255 for the n-FET cards (`dlc` = −7.2 nm, `qmtcencv` = 1.54).
  Details: `pdks/gt2n/README.md`.
- **GF180MCU mismatch and noise.** GF publishes the 3.3 V mismatch only as
  plots of `sigma(dVtlin)` and `sigma(dIdsat)` against `1/sqrt(W*L)`
  (Model Reference Guide 9.4), and for noise only the measurement
  conditions, no level.
  - Mismatch is off by default (`sw_stat_mismatch=0` in `design.spice`);
    the checks set it to 1. The MOS checks use the `X` subcircuits of
    `fets_mm` (`M` cards, as in `example.sp`, have no mismatch). Each instance draws
    `delvto` and a `mulu0` factor from `par_vth` and `par_k`, divided by
    `sqrt(leff*weff)`: 7.148 mV µm and 0.70 % µm for `nfet_03v3`, 6.66 mV µm
    and 0.28 % µm for `pfet_03v3`. The two subcircuits are otherwise
    identical, so one deck serves both — the guide gives the biases with
    "positive sign for NMOS, negative for PMOS" and `Vbulk = 0 V`, so the
    pFET run negates the gate and drain drives and reports magnitudes.
  - 100 pairs at three areas (via `par`, which scales the spread only), for
    each device: `sigma*sqrt(Aeff)` constant within 3 sampling errors, equal
    to `par_vth` within 3 errors of the pooled sample (derived),
    `sigma(dIdsat)` bounded below by `par_k`. Mismatch off gives zero spread;
    the same seed gives identical output.
  - Against the plotted lines (read off the figure, about ±5 %). The pFET
    matches both within the digitisation: 7.6 against 8.3 mV µm for Vtlin,
    and 0.70 against 0.69 % µm for Idsat. The nFET's two are **known
    deviations**: 7.3 against 8.9 mV µm, and 0.80 against 0.58 % µm.
    Those Vtlin verdicts are not a statement that GF's pFET model agrees
    with GF's plotted pFET data better than the nFET's does with its own:
    `par_vth` sits about 20 % below the plotted line for both devices, by
    the same factor to within 0.1 % (7.148/8.9 and 6.66/8.3), and the
    geometry factor is the same for both. What differs is the
    constant-current Vtlin extraction. Its ~7 % swing between the two
    devices (about 1 % below `par_vth` for the nFET, about 6 % above it for
    the pFET) is the **pooled** estimate of that systematic offset — three
    areas, 3 × 2N = 600 devices, one-sigma sampling error of a sigma 2.9 %
    (1/√(2·599)). The two `vs plotted line` rows come from a single area's
    run instead — `runs[0]`, the 10/1 µm `par` 1 area, 2N = 200 devices —
    whose own swing is ~11.5 %, with a one-sigma sampling error of 5.0 %
    (1/√(2·199)); it is that single-area swing that carries the pFET inside
    the ±15 % window. As fractions of the measured value, the nFET's
    7.324 mV µm misses its window floor (8.9 × 0.85 = 7.565) by 3.3 % and
    the pFET's 7.648 mV µm clears its floor (8.3 × 0.85 = 7.055) by 7.8 %,
    so the nFET's shortfall sits inside one sigma of its own sample. The
    runs are seeded and reproducible, so that swing is a fixed property of
    the sample, not run-to-run noise. The swing itself is not traced.
  - All four vertical PNP models draw independent fractional changes in
    saturation current (`IS`) and forward gain (`BF`). For 200 forward-active
    pairs per device, the spreads in ln(Ic₁/Ic₂) and the relative gain
    difference follow the model coefficients and halve from
    `par=1` to `par=4`. Switching mismatch off collapses both spreads.
  - The four unsalicided diffusion and poly resistor models accept a
    caller-supplied `mis_r` that defaults to zero and has no random source.
    With global variation off, paired devices across three seeds verify zero
    spread at that default and for all six NPNs, five high-sheet poly resistors
    and 15 MIM capacitors. A scan of both model files checks the mismatch
    switch references and per-instance draw counts.
  - Noise, both 3.3 V devices at the nFET's bias (Vg 1.8 V, Vd 1.65 V; the
    pFET's drives negated, source and bulk at 0 V): the flicker exponent
    equals the card's `ef` (0.95 nFET, 1.12 pFET), thermal gamma of the
    10/5 µm device is 0.92 and 0.99 (theory 2/3 to 1) and the Nyquist ratio
    at Vds = 0 is 1.006 and 1.015. The 10/0.28 µm pFET's thermal gamma
    (1.02) and input-referred flicker level at 1 Hz (4.8e-10 V²/Hz) are
    information only: GF publishes conditions, not levels, so the level
    stays a gap. All 198 MOS models set `noia`; 2 (pfet_06v0) lack `ntnoi`.
- **TR-1um mismatch and noise (gaps).** The reference manual's Table I-1-2
  lists "Noise model" and "Matching" as not provided. The cards carry no
  statistical terms (scanned) and no noise parameter, so BSIM3v3 defaults
  apply: flicker is 0 and thermal noise is `2/3*4kT*(gm+gmbs+gds)`. Checked:
  thermal gamma 0.94 of the 30/10 µm NMOS (theory 2/3 to 1) and that scan.
  One **known deviation**: the Nyquist ratio at Vds = 0 is 0.667.
- **IHP (published limits).** The specification gives MIN–MAX windows, and
  the `mos_ss` and `mos_ff` corners are built on their edges.
  - Each ss/ff corner lands on its limit within 10 mV or 5 %, for the
    1.2 V and the 3.3 V devices.
  - The corners also order correctly. The LV pFET ss Idsat is 5 % under
    its limit and is reported as a known deviation: the model was fitted
    to lower targets than the spec's (see below).
- **ASAP7, ASAP5 (derived).** Their papers show corners only as plots, so
  the check is the ordering: SS < TT < FF (and the mixed corners in
  between) for every device.
- **TR-1um.** No public corners.
- **GT2N.** TT only. The upstream README announces three corners "under
  development"; at the pin the tree holds `tt` alone.

### Temperature

Temperature checks mostly cover passive devices, whose temperature
coefficients the foundries publish. Each is swept from −40 to 125 °C.
Transistors are checked over temperature for IHP SG13G2 only, against
IHP's measured silicon.

- **IHP SG13G2 / SG13CMOS5L (published).**
  - The resistors (Rsil, Rppd, Rhigh) are checked against the spec's own
    definitions, which state both the structures and the formula:
    - A.i: sheet resistance and line-width delta, from one W-wide stripe
      and N parallel W/N stripes.
    - A.af: R(T) = R(T0)·[1 + TC1·ΔT + TC2·ΔT²], T0 = 27 °C.
  - SG13G2's MIM capacitor is checked the same way (A.k, A.ad).
  - The fitted TCs land on IHP's targets: for example Rsil 3100 ppm/K vs
    3100, Rhigh −2300 vs −2300, MIM 3.60 vs 3.6.
  - The spec gives TCs as targets without limits, so TC1 is checked
    within 5 % and TC2 within 10 %.
  - Rhigh's line-width delta (−79.9 nm) sits 0.1 nm inside its −80 nm
    limit.
- **GF180MCU (published windows; method assumed).** The TCs of the
  high-resistance poly resistors, metals M1–M4 and top metals, and MIM
  capacitors are checked against GF's MIN–MAX windows, along with their
  sheet resistance or capacitance.
  - GF states no fit range or method. We use the linear coefficient of a
    quadratic fit over −40 to 125 °C, the models' extraction range.
  - GF's own 1.5 fF/µm² MIM model has TC1 = 40.6 ppm/K, outside GF's
    9.9–16.6 window. It is reported as a known deviation. No open-PDK
    run has manufactured this option; all used the 2.0 fF/µm² MIM.
- **IHP SG13G2 transistors (measured silicon).** IHP-Open-PDK ships IC-CAP
  measurements of the 1.2 V n- and pFET (10/0.13 µm) at 233, 300, 343
  and 398 K.
  - The measured die sits 8–10 % below the spec's typical Idsat, so
    absolute values are printed for information only.
  - What is checked is each quantity's shift from 300 K, model against
    silicon:
    - Idsat ratio within 2 %;
    - Ioff within 0.2 decade;
    - Vtlin and Vtsat within 10 mV.
  - 18 of the 24 shifts match.
  - The other 6 are reported as known deviations, all at the
    temperature extremes:
    - At 233 K the model's leakage falls about 0.45 decade more than
      silicon's.
    - At 398 K the model's thresholds drop 11–18 mV more than silicon's.
  - This is one die, so it shows where the model's temperature
    behaviour departs from silicon, not a production spread.
- **Not checked.**
  - SKY130, ASAP7, ASAP5 and GT2N publish no temperature data.
  - TR-1um publishes R(T) and C(T) only as plots. Its models follow its
    plotted simulation, which differs from its plotted measurements.

### Related work and explanations

A web search (October 2026) found no earlier report of any of the known
deviations recorded at that time (the GF180MCU 5 V ones are
later and were not searched for), and no other cross-PDK suite like this one. Related work:

- GF180MCU's model repository has its own regression suite. It compares
  ngspice with foundry measurements (`models/ngspice/testing/regression`,
  data in `180MCU_SPICE_DATA`). However, its "measured" MIM C(T) data
  reproduces the model's 40.6 ppm/K exactly, so it is model output, not
  independent silicon.
- IHP's `libs.tech/gnucap/tests` compares simulator outputs against
  stored golden outputs. It doesn't check against the spec or silicon.

The same search explained several deviations:

- **ASAP5.** The author's dissertation (Vashishtha, ASU 2019) confirms
  the DIBL method: 50 mV linear drain bias, Vt at 50 nA. Its earlier
  tables give different SRAM values, so the shipped nmos_sram card was
  revised after the paper's Table 8 was made.
- **IHP SG13CMOS5L vs SG13G2 v0.3.0.** Leakage differs between them
  because PSP's model code moved from 103.6 to 103.8.2 (IHP-Open-PDK
  PR #931). Their parameter files are identical.
- **IHP SG13G2's pin stays at v0.3.0.** IHP-Open-PDK v.0.4.0 (2026-11-19)
  carries that PSP update, so it moves SG13G2's leakage too (HV, +0.36 to
  +0.69 decades), and halves the resistors' line-width delta, which lands
  on the specification's typical values. It also moves the resistor and HBT
  mismatch into other libraries; the checks read both releases, so the
  suite finishes against it too. The comparison is in
  `pdks/ihp-sg13g2/README.md`.
- **Reported upstream** (October 2026), with the maintainers' replies:
  - [IHP-Open-PDK#1259](https://github.com/IHP-GmbH/IHP-Open-PDK/issues/1259):
    the LV pFET's Idsat is about 5 % low at all corners, and `mos_ss` is
    below the spec minimum.
    - Reply: the model is right and the spec should be updated.
    - IHP's modelling report (`libs.doc/meas/MOS/doc/report_pmos_lv.pdf`,
      section 3.1.1) lists the corner targets the model was fitted to:
      160 / 205 / 260 µA/µm, against the spec's 170 / 215 / 270. The
      model lands on them (161 / 203 / 261).
    - The measured die is lower still, at 193 µA/µm.
  - [gf180mcu_fd_pr#46](https://github.com/fossi-foundation/globalfoundries-pdk-libs-gf180mcu_fd_pr/issues/46):
    the 1.5 fF/µm² MIM's TC1 is outside the spec.
    - Reply: this option has never been manufactured from the open PDK;
      every run used the 2.0 fF/µm² MIM. Whether 40.6 ppm/K is intended
      was not answered.
  - [skywater-pdk#450](https://github.com/google/skywater-pdk/issues/450):
    the device tables' FS/SF columns contradict each other.
    - Reply: the google repository is deprecated and archived. The
      maintained models are in
      `fossi-foundation/skywater-pdk-libs-sky130_fd_pr`, which doesn't
      carry these tables. The transposition is not yet confirmed.
- **Still unexplained:**
  - SKY130's narrow-nFET Vt;
  - why SkyWater's FS/SF columns are transposed in some rows (two of the
    1.8 V tables' and the 5 V pFET's Idsat; the models themselves are
    consistent);
  - why ASAP7's DIBL column is normalised to a 0.85 V drain-bias span
    when the paper's own biases span 0.65 V and its supply is 0.7 V. The
    0.9 V guess listed here before has now been tested and confirmed as
    the arithmetic (above, and `sanity/asap7/reference.py`), so DIBL is a
    check; what is still unexplained is why, given that the paper's prose
    targets "around 30 mV/V" — which the un-normalised numbers match and
    the printed column does not — and that ASAP5 needs no normalisation.
    A residual scatter about the 0.85 V span also remains, −0.9 % to
    +1.5 %, which is 5× looser than ASAP5's agreement;
  - ASAP5's SS offset.

## Re-pin evidence: comparing two pins

A re-pin PR shows that the sanity checks still pass inside their windows,
and a model change small enough to stay inside a window passes them
unnoticed. `sanity/pdkdiff.py --pdk <kit>` answers the stricter question:
do the devices give the same numbers at two pins? It runs the typical-corner
Id–Vg sweeps `vg_lin` (low Vds) and `vg_sat` (Vds = VDD) of a kit's compared
FETs on both installs, with the conditions the kit's own sanity checks use
and one ngspice binary, and compares every exported bias and current sample
exactly (`numdgt = 17`, no tolerance). Every valid comparison gives a report
for the PR: each sweep is `identical`, or `changed` with the number of points
that moved and the largest shift's bias and size in amperes, inside a sanity
window or not.

| Kit | Devices | Conditions (their sanity checks') | Corners |
|---|---|---|---|
| `gf180mcu` (default) | `nfet_03v3`, `pfet_03v3` at W/L = 10/0.28 µm | 25 °C, Vds 0.05 / 3.3 V, Vgs 0 to 3.3 V in 5 mV steps | `typical`, `ss`, `ff` |
| `sky130` | `nfet_01v8`, `pfet_01v8` at 7/0.15 µm | 27 °C, Vds 0.05 / 1.8 V, 5 mV steps, current `i(vs)`, under the install's `spiceinit` | `tt`, `ss`, `ff` |
| `asap7` | the 8 FETs, `{n,p}mos_{sram,rvt,lvt,slvt}`, at l = 20 nm, nfin = 1 | 25 °C, Vds 0.05 / 0.7 V, 5 mV steps, current `i(vs)`; cards `7nm_TT.pm`, `7nm_SS.pm`, `7nm_FF.pm` | `tt`, `ss`, `ff` |
| `asap5` | the 8 FETs of the same names, at nfin = 2 and the cards' length | 25 °C, Vds 0.05 / 0.7 V, 5 mV steps; `asap5.lib` sections (the mixed `sf` and `fs` are not compared) | `tt`, `ss`, `ff` |
| `gt2n` | all 20 FETs (widths `w13`, `w31`; `elvt` to `hvt`; both polarities) at the cards' l = 14 nm, nfin = 3 | 25 °C, Vds 0.05 / 0.7 V, 5 mV steps; `gt2n.lib` section `tt` | `tt` only |
| `tr1um` | `NMOS`, `PMOS` at W/L = 30/1 µm | 25 °C, Vds 0.05 / 5 V, Vgs 0 to 5 V in 10 mV steps; `ip62_models` | typical only |
| `ihp-sg13g2`, `ihp-sg13cmos5l` | `sg13_lv_nmos`, `sg13_lv_pmos` at 10/0.13 µm; `sg13_hv_nmos` at 10/0.45 µm and `sg13_hv_pmos` at 10/0.40 µm | 27 °C, Vds 0.05 V (LV) or 0.1 V (HV) and VDD 1.2 / 3.3 V, 2 mV steps, under the install's `spiceinit` | `mos_tt`, `mos_ss`, `mos_ff` |

A default comparison of `asap7` or `asap5` is 16 sweeps (48 with
`--corners`), of `gt2n` 40 and of `tr1um` 4, each of 141 points at 0.7 V or
501 at 5 V. `gt2n` and `tr1um` have no slow or fast models at their pins, so
`--corners` exits 2 for them.

Each side of an ASAP or GT2N comparison reads the cards under its own
`<prefix>/<kit>/ngspice/models` and loads its own
`<prefix>/tools/bsimcmg107/bsimcmg107.osdi` (ASAP) or
`<prefix>/tools/bsimcmg111/bsimcmg111.osdi` (GT2N). The installed `asap5.lib`
and `gt2n.lib` name their cards by absolute path; the comparison reads each
`.include` of a compared section from the card of that name in the side's own
`models` directory, so a copied prefix does not fall back to the original. An
`.include` pointing anywhere else is refused. A copy used for comparison needs
`<kit>/` and the kit's `tools/bsimcmg*/` directory.

A selected ASAP, GT2N or TR-1um file (stamp, selector, card or `.osdi`) that
links out of its side's prefix exits 2. Starting at `ip62_models`, the TR-1um
comparison resolves each relative include by searching the model directories
in the order first opened, then beside the including file. It hashes the
original files and points each include at its selected copy in the simulation
directory. A space in either prefix therefore preserves the model selection.
The comparison follows `.include` and `.inc` with a filename on the same
line. Other include variants, such as `.incpslt`, exit 2 before simulation.

Prepare two prefixes, one per pin, and compare them with one binary:

```sh
# Baseline: the pin compared against, here the commit before the re-pin.
git worktree add ../pdks-base <commit>
../pdks-base/bootstrap.sh --pdk gf180mcu --prefix ~/pdks-gf180mcu-base --skip-sanity
# Candidate: the pin in the working tree.
./bootstrap.sh --pdk gf180mcu --prefix ~/pdks-gf180mcu-new --skip-sanity
python3 sanity/pdkdiff.py --baseline ~/pdks-gf180mcu-base --candidate ~/pdks-gf180mcu-new \
  --ngspice ~/pdks-gf180mcu-new/tools/ngspice/bin/ngspice > pdkdiff-gf180mcu.txt
# Another kit, with its slow and fast corners added (--corners).
python3 sanity/pdkdiff.py --pdk ihp-sg13g2 --corners --baseline ~/pdks-base --candidate ~/pdks-new \
  --ngspice ~/pdks-new/tools/ngspice/bin/ngspice > pdkdiff-ihp-sg13g2.txt
```

Attach the report to the re-pin PR next to the sanity results. It records
each prefix's path, what its bootstrap stamp holds (the `gf180mcu_fd_pr`
commit; the IHP-Open-PDK commit and the OpenVAF-reloaded version; the
SKY130 tarball SHA-256s, with the open_pdks and `sky130_fd_pr` commits read
from the prefix's own `sky130A/.config/nodeinfo.json`, since its stamp holds
no commit; the upstream commit and setup digest for ASAP7, ASAP5, GT2N and
TR-1um) and the SHA-256 of the model files the decks read, then the
simulator's path, version and SHA-256, so a reviewer can check the inputs
against `pdks/<pdk>/*.{sha256,lock}` at each pin. For SKY130 this includes each
compared corner's selector, shared settings such as `all.spice`, and the model
files for the compared devices.
For the IHP kits, model paths are relative to the install's `IHP-Open-PDK`
checkout. A linked SG13CMOS5L corner library can select cards in the SG13G2
directory. The report gives the compiler's CPU target when the stamp records
it. It also hashes every compiled `.osdi`, since the compiler can change
the result; a differing `.osdi` hash is noted in the report and does not by
itself give exit 1 — the sweeps decide. An IHP prefix's `spiceinit` loads its
`.osdi` files by absolute path, so a copied prefix still names the original's
files; the comparison points every load at the prefix's own `ngspice/osdi/`
and refuses if one is missing. The historical GF180MCU `*.ngspice` model
names and the current `*.spice` ones are both read, so a prefix from before
the rename compares against one after it.

The exit status follows `diff`: 0 when every sweep is identical, 1 when one
moved (the report is complete either way), 2 when a comparison could not be
made. A missing model file or OSDI, a failed simulation, a missing,
incomplete, malformed or non-finite trace, and an invalid or different bias
grid all exit 2 with a diagnostic on stderr and an empty report. `--corners`
adds one header line, `Corners compared: ...`, and names each off-typical
result by device and corner (`nfet_03v3 ss vg_lin`); without it the GF180MCU
report is the one before the other kits were added, byte for byte apart from
its timestamp.

Scope: the devices and corners above, on one host; the report says which.
Mismatch, noise and passives are not compared, and a result on one host says
nothing about another host's arithmetic. The sanity checks stay in the
re-pin workflow; this adds to them.

Recorded comparisons (Linux x86_64, ngspice 47, 2026-12-28; the GF180MCU
pair on 2026-12-21):

| Kit | Current pin | Against | Result |
|---|---|---|---|
| GF180MCU | open_pdks `f6eeac7` (#16, PR #21), `gf180mcu_fd_pr` `b6866b82` | `faef89e8` | 4 sweeps identical, as were two installs of the same pin |
| SKY130 | open_pdks `f6eeac7`, `sky130_fd_pr` `403964dc` | ciel release `d658698b` (2026-07-04, the release before the pin; `sky130_fd_pr` `403964dc`) | 4 identical. The main library and both device PM3 files matched byte for byte |
| SKY130 | the same | ciel release `a492ff78` (2025-08-13, the nearest asset to the previous pin `c6d73a35` of 2025-08-09, which has none and no longer installs; `sky130_fd_pr` `1232782c`) | 4 identical: the 1.8 V devices' `tt` files did not change across that `sky130_fd_pr` move |
| SG13G2 | IHP-Open-PDK v0.3.0 `5cccb161` | `737ab476` (2025-11-18, the dev commit before "Split ngspice simulation library for cmos and rf-cmos") | 8 changed. LV: 62–86 of 601 points per sweep move, by at most 2e-18 A (last-bit roundoff). HV: every point; the `vg_lin` shifts are at most 2e-17 A, `sg13_hv_nmos vg_sat` moves by −1.5e-6 A at Vgs = 1.804 V (0.08 %) and `sg13_hv_pmos vg_sat` by +5.2e-9 A at Vgs = −1.534 V (0.0014 %). `psp103.osdi` and `psp103_nqs.osdi` differ too (compiled from the two trees) and are noted. v0.2.0 `ae3c7428` cannot be installed: its tree has no `libs.tech/verilog-a` to compile |
| SG13CMOS5L | IHP-Open-PDK dev `8e07a1f1` (2026-10-05) | `719b8fd6` (2026-09-18, the merge before the guard-ring work) | 8 identical: the six MOS model files and all six `.osdi` byte-identical |
| SG13CMOS5L | the same | `a8ab5d4e` (2026-08-31, the commit that moved it into IHP-Open-PDK and fixed its osdi symlinks) | 8 identical, and the report notes that `psp103.osdi` and `psp103_nqs.osdi` differ: the model files are byte-identical, but `PSP103_module.include` changed in between, so the compiled models did. No commit since the move changes the six MOS model files |

An install compared with itself reports every sweep identical for all eight
kits, with and without `--corners` where the kit has them (12 sweeps for
GF180MCU and SKY130, 24 for the IHP kits, 48 for the ASAP kits). CI runs that
self-comparison for every kit, with `--corners` for GF180MCU, the IHP and the
ASAP kits; SKY130's `ss`/`ff` libraries take
minutes a sweep, so CI compares its corners only through the stand-in
prefixes of `sanity/test_pdkdiff.py`. That suite also edits one parameter of
a copied install per kit and checks that the copy's sweeps are the ones named
and the copy's files the ones hashed; for the IHP kits CI does the same on
the real install, and removes the copy's `psp103.osdi` to check that the
comparison refuses rather than simulate the original's models.
`sanity/test_pdkdiff_kits.py` covers ASAP7, ASAP5, GT2N and TR-1um: stand-in
prefixes without a simulator (TR-1um also simulated), and, in each of those
kits' CI jobs, copies of the real install with one model parameter edited or
another compiled library.

## Licences

This repository's own files are **MIT** ([LICENSE](LICENSE)). Each PDK's
upstream LICENSE and NOTICE files are kept verbatim in `pdks/<pdk>/`.
Nothing else upstream is committed here: bootstrap downloads it. Notices:
[NOTICE](NOTICE).

| Component | SPDX | Applies to | Redistribution terms |
|---|---|---|---|
| ASAP7 PDK r1p7 | `BSD-3-Clause` | the asap7_pdk_r1p7 repository | Permitted with the copyright notice and disclaimer; ASU's or the authors' names may not be used to endorse derived products. Its `docs/` include the journal paper, which is under the publisher's copyright; we don't redistribute it. Its Calibre decks are distributed separately by ASU and are not fetched. |
| SKY130: sky130_fd_pr and the open_pdks build | `Apache-2.0` | model files, ngspice library | Permitted with the licence and notices kept. No upstream NOTICE file. |
| GF180MCU: gf180mcu_fd_pr | `Apache-2.0` | model files | As above; `AUTHORS` kept. |
| IHP-Open-PDK, ihp-sg13cmos5l | `Apache-2.0` | model files, specs | As above. |
| ↳ PSP 103.6, JUNCAP 200 (SG13G2) | `ECL-2.0` | Verilog-A, compiled `.osdi` | Permitted under ECL-2.0. |
| ↳ PSP 103.8.2, JUNCAP 200 (SG13CMOS5L) | none (NXP / TU Delft / CEA terms) | Verilog-A, compiled `.osdi` | Modify, copy and redistribute; no charge for their code itself; acknowledge them in product documentation; keep the notice, disclaimer and conditions, including with binaries. |
| ↳ R3_CMC | `ECL-2.0` | Verilog-A, `.osdi` | `LICENSE.txt` and `NOTICE.txt` kept in `pdks/ihp-*/`. |
| ↳ MOSVAR | none (ASU / Si2 terms) | Verilog-A, `.osdi` | Terms in the file header; same four conditions as PSP 103.8.2. |
| ASAP5 r0p4 | `BSD-3-Clause` | the asap5 repository | As ASAP7. Only `LICENSE` and the model cards are fetched; its `docs/` also ship the journal paper. |
| GT2N | `BSD-3-Clause` | the GT2N repository and its model cards | Permitted with the copyright notice and disclaimer; the copyright holders' and contributors' names may not be used to endorse derived products. The cards carry their own notice, which the adapted copies keep; it is reproduced in [NOTICE](NOTICE). |
| TR-1um | `Apache-2.0` | model files, docs | Permitted with the licence and notices kept; `LICENSE` and `IP62-LICENSE.txt` are kept verbatim. Corner models are not public, and aren't shipped. |
| BSIM-CMG 107.0.0 (ASAP7, ASAP5) | none (`LicenseRef-BSIM-CMG`) | Verilog-A and `.osdi` | UC Berkeley grants the right to modify, copy and redistribute, on four conditions: no charge for the UC code itself; acknowledge UC Berkeley; obey US export rules; keep the copyright notice. The header is titled "NONDISCLOSURE STATEMENT", but its text grants these rights. We commit none of it; `prepare.sh` carries only the edits. |
| BSIM-CMG 111.2.1 (GT2N) | `ECL-2.0` | Verilog-A and `.osdi` | Permitted under ECL-2.0: pass the licence on, mark any file you change, keep the copyright and notice attributions. We commit none of it and `bootstrap.sh` changes nothing in it; the licence and notices are reproduced in [NOTICE](NOTICE). |
| OpenVAF-reloaded v24.0.2mob | `GPL-3.0-only` | the compiler binary | Redistributing the binary requires offering the source. We don't redistribute it, and we don't publish compiled `.osdi` files. |
| ngspice 47 | `BSD-3-Clause` (core) plus `LGPL-2.0-or-later`, `MPL-2.0` (`src/osdi`), `GPL-2.0-or-later` (one XSPICE model) and public-domain parts | the simulator | Built locally from the pinned source; not redistributed. |

## Limitations

- **ASAP7, ASAP5 and GT2N are predictive, not foundry-accurate.** They are
  academic models of plausible 7 nm, 5 nm and 2 nm processes; no fab
  manufactures them. The other five are
  real processes, but their open models are what the foundries published,
  not a substitute for a foundry's sign-off flow.
- Device simulation only. No DRC, LVS or extraction, and no standard-cell
  libraries are fetched.
- Corner checks are only as strong as the published corner data (see
  "Corners"). Temperature checks cover passives, plus the SG13G2 1.2 V
  FETs against one measured die (see "Temperature"). No other PDK's
  transistors are checked away from nominal temperature. TR-1um has only
  a typical corner.
- Platforms: tested on macOS arm64 and Linux x86_64 (Ubuntu 24.04), and on
  Linux arm64 (Ubuntu 24.04) for `sky130`, `gf180mcu` and `tr1um` only.
  macOS x86_64 should work, since OpenVAF-reloaded publishes a build, but
  it is untested. There is no Linux arm64 build of OpenVAF-reloaded, so the
  OSDI-based PDKs (`gt2n`, `asap7`, `asap5`, `ihp-sg13g2`, `ihp-sg13cmos5l`)
  do not run on Linux arm64: `bootstrap.sh` stops before fetching anything if
  the selection includes one of them (`--pdk all` does).

## Considered and not included

We surveyed the open PDKs available in October 2026. These were left out:

| PDK | Why not |
|---|---|
| sky130B | Its ngspice library and device models are byte-identical to sky130A's in the pinned release; use `sky130`. |
| GF180MCU A–D variants | They differ only in metal stack and share the same device models. |
| FreePDK3 (NCSU) | Runs with one edit, but there are no published device values to check against, and the authors call the models a preliminary "first glimpse". |
| FreePDK45 / FreePDK15 (NCSU) | Download behind a registration wall. FreePDK15 is non-commercial and never shipped models. |
| PTM model cards (ASU / UMN) | No stated licence, Google Drive hosting, no reference values. |
| ICsprout55 | No SPICE models in the release. |
| SKY90-FD | Announced in 2022, archived without models. |
| MOSIS SCMOS | Design rules only; the model cards are no longer published. |
| Cadence GPDK, Synopsys SAED | Licence agreements required. |

## Repository layout

```
bootstrap.sh              one-command setup (core); per-PDK logic in pdks/<pdk>/setup.sh
tools/                    pinned toolchain (versions.lock, bsimcmg107.sha256, bsimcmg111.sha256)
pdks/<pdk>/               pins, checksums, upstream LICENSE/NOTICE files, README
ngspice/                  model-loading glue and ADAPTATIONS.md
sanity/                   run.py, pdkdiff.py, shared helpers and decks; sanity/<pdk>/ per PDK
scripts/build_site_data.py  deterministic ngspice sweep + CI audit extractor for site/; --validate-only is the CI gate, --fix-hashes refreshes its ?v= cache-bust hashes
scripts/check-platform.sh  checks the Linux arm64 and unknown-platform refusals of bootstrap.sh
scripts/check-prereqs.sh  checks the Linux libLLVM lookup in bootstrap.sh against a stubbed loader cache
scripts/check-readme-counts.py  holds the README's check counts to its table and to the sanity results
scripts/test_build_site_data.py  unittest cases for the site data, cache-bust hash gate and --fix-hashes
site/                     static web instrument (https://pdks.2amlogic.com)
.github/workflows/ci.yml  bootstrap, sanity and mixed 107/111 installs on Linux and macOS. Linux also checks the site, prerequisites and README counts. Linux arm64 covers sky130, gf180mcu, tr1um and platform refusals.
.github/dependabot.yml    Dependabot: update PRs for the pinned GitHub Actions only
README.md                 this document: quickstart, PDK table, sanity results
ROADMAP.md                hand-written plan: Next / Later
WORK_LOG.md               merged-PR history; generated by Guide, not hand-edited
WORK_PLAN.md              backlog snapshot; generated by Guide, not hand-edited
LICENSE, NOTICE           this repo's MIT licence and third-party notices
CLAUDE.md, AGENTS.md      conventions and orchestration notes for AI coding agents
.gitattributes            git merge driver for Loom install metadata
.gitignore                git: ignored runtime and scratch paths
.loom/, .claude/, .agents/, loom.sh, package.json  Loom orchestration tooling, not part of the PDK setup
```

## Citing

If you publish results that use ASAP7, cite: L. T. Clark et al., "ASAP: A
7-nm finFET predictive process design kit," *Microelectronics Journal*
53 (2016) 105–115, doi:10.1016/j.mejo.2016.04.006. For ASAP5: V.
Vashishtha and L. T. Clark, "ASAP5: A predictive PDK for the 5 nm node,"
*Microelectronics Journal* 126 (2022) 105481,
doi:10.1016/j.mejo.2022.105481. For GT2N, as its README asks: D. Jang,
P. Kumar, M. N. H. Shazon, S. J. Ram, A. Svizhenko, V. Moroz, A. Ceyhan,
N. A. Radhakrishn and A. Naeemi, "GT2N: An Open-Source 2nm Nanosheet PDK
Enabling Multi-Width/VT Benchmarking," *IEEE International Symposium on
Circuits and Systems (ISCAS)*, 2026. BSIM-CMG is by the BSIM
Group, UC Berkeley. PSP and JUNCAP are by NXP Semiconductors, TU Delft and
CEA-Leti.
