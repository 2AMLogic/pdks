# Open PDKs for ngspice

One command to set up open process design kits for analog and mixed-signal
simulation in [ngspice](https://ngspice.sourceforge.io), on a fresh macOS
or Linux host. Each upstream source is pinned by commit or SHA-256 and
fetched at setup, so the clone is small. The setup is reproducible, and
results are checked against each foundry's or author's published values.

| `--pdk` | Process | Models | Fetched | Sanity checks | Mismatch (Monte Carlo) | Noise |
|---|---|---|---|---|---|---|
| `asap7` | ASAP7 r1p7: 7 nm predictive FinFET (ASU / Arm) | BSIM-CMG 107, compiled to OSDI | 9 MB | 134/134: 81 device checks against the PDK paper, 48 interconnect, 5 derived card and noise checks | not modelled: predictive, cards carry no statistical parameters (authors recommend none) | `noise.sp` example; Nyquist thermal and flicker exponent checked (BSIM-CMG defaults, no extracted level: gap) |
| `asap5` | ASAP5 r0p4: 5 nm predictive gate-all-around nanowire FET (ASU) | BSIM-CMG 107, compiled to OSDI | 0.3 MB | 116/116: 47 device checks against the PDK paper, 64 interconnect, 5 derived card and noise checks, plus 1 known deviation | not modelled: predictive, cards carry no statistical parameters (authors recommend none) | `noise.sp` example; Nyquist thermal and flicker exponent checked (BSIM-CMG defaults, no extracted level: gap) |
| `sky130` | SkyWater SKY130 (`sky130A`; `sky130B`'s ngspice libraries are identical in this release) | BSIM4, built in | 21 MB | 192/192 against SkyWater's e-test windows, device tables (continuous models) and corner tables, the derived mismatch and noise checks, and the interconnect table (44 interconnect) below, plus 8 known deviations | `mc_mm_switch` via the `*_mm` corners; `mismatch.sp` example; Pelgrom area scaling of five 1.8 V devices checked (derived; SkyWater publishes no coefficient): `nfet_01v8`, `pfet_01v8`, `nfet_01v8_lvt`, `pfet_01v8_lvt` and `pfet_01v8_hvt`. They do not carry the same mismatch terms: the pFET adds `nfactor` and its `voff_slope` is 0; the LVT nFET and LVT pFET have zero `voff` and `nfactor` slopes | `noise.sp` example; flicker exponent and thermal noise checked (no published level: gap) |
| `gf180mcu` | GlobalFoundries GF180MCU | BSIM4, built in | 1.4 MB | 188/188 against GF's slow/typical/fast EP targets and spec limits, incl. passives and their temperature coefficients, the derived mismatch and noise checks below, and the interconnect table (49 interconnect), plus 3 known deviations | `sw_stat_mismatch` (default 0) with the `X` subcircuits of `fets_mm`; `mismatch.sp` example; Pelgrom area scaling checked (derived) for all six devices (`nfet_03v3`, `pfet_03v3`, `nfet_05v0`, `pfet_05v0`, `nfet_06v0`, `pfet_06v0`); the 3.3 V pair are compared with GF's plotted fit lines (digitised; the pFET matches, the nFET's two are known deviations — `par_vth` is about 20 % below the plotted line for *both* devices, and it is the `Vtlin` extraction that differs), while 5 V and 6 V have no published line | `noise.sp` example; flicker exponent and thermal noise checked (GF publishes only the measurement conditions, no level: gap) |
| `ihp-sg13g2` | IHP SG13G2 SiGe BiCMOS | PSP 103 (OSDI), VBIC HBT | 3 MB | 236/236 against IHP's process spec and layout rules (1.2 V and 3.3 V MOS, corners, resistors and MIM with their temperature coefficients, the HBT, 79 interconnect), IHP's measured silicon over temperature, and the derived mismatch and noise checks below, plus 8 known deviations | `mm_ok` via the `mos_tt_mismatch` corner; `mismatch.sp` and `mismatch_hv.sp` examples; Pelgrom area scaling checked for all four MOS devices, nMOS and pMOS (derived; IHP publishes no coefficient) | `noise.sp` and `noise_hv.sp` examples; flicker exponent and thermal noise checked for all four MOS devices (no published level: gap) |
| `ihp-sg13cmos5l` | IHP SG13CMOS5L CMOS | PSP 103 (OSDI) | 5 MB | 189/189 against IHP's process spec and layout rules: 1.2 V and 3.3 V MOS, corners, resistors and their temperature coefficients, 56 interconnect, and the derived mismatch and noise checks below, plus 2 known deviations | `mm_ok` via the `mos_tt_mismatch` corner (default 0 here: the decks set it); `mismatch.sp` and `mismatch_hv.sp` examples; Pelgrom area scaling checked for all four MOS devices, nMOS and pMOS (derived; IHP publishes no coefficient) | `noise.sp` and `noise_hv.sp` examples; flicker exponent and thermal noise checked for all four MOS devices (no published level: gap) |
| `tr1um` | Tokai Rika TR-1um 1 µm CMOS (OpenSUSI) | BSIM3v3, built in | 35 KB | 34/34 against Tokai Rika's published I-V curves (digitised, 16) and design rules (interconnect, 12), and the derived noise, model-scan and wire-ladder checks, plus 2 known deviations | none: the manual lists "Matching" as not provided and the cards have no statistical parameters (gap) | `noise.sp` example on the BSIM3v3 defaults (no noise model published; flicker is 0) |

## Quick start

```sh
git clone https://github.com/2AMLogic/pdks && cd pdks
./bootstrap.sh --pdk sky130            # or asap7,gf180mcu,... or all; --prefix DIR (default ~/pdks)
. ~/pdks/env.sh                        # puts the pinned ngspice on PATH
cd ~/pdks/sky130/ngspice && ngspice -b example.sp
```

The first run takes about 3 minutes: ngspice is built from source. Each PDK
then takes seconds to a minute to set up. The SKY130 checks are the slowest,
at a little over 2 minutes. A re-run skips finished steps.

You need the Xcode Command Line Tools on macOS, or `build-essential bison
flex curl git python3 libllvm18` on Debian/Ubuntu, plus `zstd` for SKY130.
Bootstrap installs what it can with apt-get or Homebrew (`--no-prereqs` to
skip).

## Using a PDK in your own deck

Each `<prefix>/<pdk>/ngspice/` holds a working `example.sp` and, where the
PDK needs ngspice settings, a `spiceinit`. Copy that file to
`~/.spiceinit`, or to your simulation directory as `.spiceinit`.

| PDK | Load models with | Devices | spiceinit |
|---|---|---|---|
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
   | each PDK | commit or release asset, see `pdks/<pdk>/README.md` | git commit id or SHA-256 |

3. Builds ngspice with OSDI support and compiles the Verilog-A models the
   PDK needs.
4. Applies the minimum adaptations. Every one is listed, with its reason, in
   [`ngspice/ADAPTATIONS.md`](ngspice/ADAPTATIONS.md). ASAP7 and ASAP5
   need a few, none of which changes a result; the others need none to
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
  - Interconnect: the layer table (`interconnect.csv`) is checked against
    SkyWater's periphery design rules (width, spacing of li1, met1–met5
    and the cuts), the RCX sheet resistance and the three published
    layer-to-layer capacitance matrices; pitch is derived, and the
    capacitance is checked to fall with separation (derived). The
    `wire.inc` RC ladder is checked against the closed-form Elmore delay,
    using the published met1 sheet resistance. Thickness, capacitance per
    length to the substrate and via resistance are not published, so
    they are explicit gaps, not estimates.
- **GF180MCU.** Idsat and Vth0 of five FETs against GF's typical EP
  targets. All match to printed precision (e.g. 510.0 vs 510 µA/µm,
  0.630 vs 0.63 V). Ioff and subthreshold slope are checked against the
  electrical-spec limits.
  - Interconnect: the layer table (`interconnect.csv`) is checked against
    GF's design rules (M1–M5 width and spacing, via size), the EP sheet
    resistance, its temperature coefficient and via resistance, and the
    application note's metal thickness; pitch is derived. The `wire.inc`
    RC ladder is checked against the closed-form Elmore delay with the
    published M1 sheet resistance. Capacitance per length exists only as
    plots, so it is an explicit gap, as is the via height.
- **IHP SG13G2 / SG13CMOS5L.** Every MOS row of IHP's process
  specification, for both the 1.2 V and the 3.3 V devices: Vt at three
  geometries, Idsat, Ioff, DIBL and SS. Each uses the spec's own
  extraction definition and is checked within its MIN–MAX window.
  SG13G2 adds the npn13G2 HBT: β 722 (spec 650 typ), Ic 3.69 µA (3.8),
  fT 353 GHz (≥ 300).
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
  EP targets for Idsat and Vth0, for all five FETs, within 2 % / 10 mV.
- **SKY130 (published, relative to TT).** Each corner's shift from TT
  matches the table's own shift: Idsat within 3 %, Vt within 15 mV.
  - FF and SS check out fully.
  - The table's FS and SF columns contradict each other. In the nFET Vt
    row and the pFET Idsat row they are swapped relative to the other row.
  - Those four entries are reported as known deviations, and each matches
    once FS and SF are swapped.
- **SKY130 mismatch and noise (derived; nothing published).** SkyWater's
  documentation at the pinned commit gives no Pelgrom coefficient, no
  flicker level and no thermal-noise gamma, so these are gaps, not
  estimates. The checks use the model files and physics:
  - Mismatch is on in the `*_mm` library corners (`mc_mm_switch=1`);
    `tt` gives zero spread. Each instance draws spreads that scale as
    `1/sqrt(l*w*mult)`, on `vth0`, `toxe` and `voff` for the nFET and on
    those plus `nfactor` for the pFET (whose `voff_slope` is 0 — the two
    1.8 V devices do not carry the same set of terms; see
    `pdks/sky130/README.md`). The checks run, **for the five 1.8 V devices**
    (`nfet_01v8`, `pfet_01v8`, `nfet_01v8_lvt`, `pfet_01v8_lvt` and
    `pfet_01v8_hvt`), 100 samples at three areas (via `mult`) and require
    `sigma*sqrt(area)` to be constant within 3 sampling errors, for the
    pair offset, Vt and beta. `sigma(Vt)*sqrt(area)` is also bounded below
    by that device's own `vth0` slope, as its bound bin applies it (nFET
    3.356, pFET 7.356, LVT nFET 5.456, LVT pFET 9.789, HVT pFET 5.50 mV µm)
    and `sigma(dVgs)*sqrt(area)` by `sqrt(2)` times it, which together with
    a mean-Vt window rules out a dead or wrongly-wired deck reading as a
    pass. Same seed gives identical output.
  - Noise: the flicker exponent equals the model's `ef` (0.84).
    Two **known deviations**: thermal gamma of the 7/8 µm nFET is 2.05
    (long-channel theory: 2/3 to 1), and the channel noise at Vds = 0 is
    0.91 of the Nyquist value `4kT*gds`.
  - 14 of 1308 MOS models lack `ntnoi`/`tnoia` (or `noia`); none has
    `noia = 0`. They are listed in `sanity/sky130/reference.py`.
  - The mismatch checks run 1545 single-core Monte Carlo samples (five
    devices x three areas x 100 pairs, plus the switch and seed controls),
    each re-reading the library. Adding the pFET doubled that sample count
    but raised the whole SKY130 sanity run by only about 13 % (measured
    481 s -> 542 s on one 8-core Linux box), because the device and corner
    sweeps, not the Monte Carlo loop, dominate the run. Adding the three
    LVT/HVT devices took the sample count to 1545 and raised the run by a
    further 58 % (measured 562 s -> 890 s on one shared 16-core Linux box).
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
- **GF180MCU mismatch and noise.** GF publishes the 3.3 V mismatch only as
  plots of `sigma(dVtlin)` and `sigma(dIdsat)` against `1/sqrt(W*L)`
  (Model Reference Guide 9.4), and for noise only the measurement
  conditions, no level.
  - Mismatch is off by default (`sw_stat_mismatch=0` in `design.spice`);
    the checks set it to 1. Only the `X` subcircuits of `fets_mm` carry it
    (`M` cards, as in `example.sp`, have none). Each instance draws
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
  - Noise: flicker exponent equals `ef` (0.95), thermal gamma of the 10/5 µm
    nFET is 0.92 (theory 2/3 to 1) and the Nyquist ratio at Vds = 0 is
    1.006. All 198 MOS models set `noia`; 2 (pfet_06v0) lack `ntnoi`.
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
  - SKY130, ASAP7 and ASAP5 publish no temperature data.
  - TR-1um publishes R(T) and C(T) only as plots. Its models follow its
    plotted simulation, which differs from its plotted measurements.

### Related work and explanations

A web search (October 2026) found no earlier report of any of these known
deviations, and no other cross-PDK suite like this one. Related work:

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
  - why SkyWater's FS/SF columns are transposed in two rows (the models
    themselves are consistent);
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
| TR-1um | `Apache-2.0` | model files, docs | Permitted with the licence and notices kept; `LICENSE` and `IP62-LICENSE.txt` are kept verbatim. Corner models are not public, and aren't shipped. |
| BSIM-CMG 107.0.0 (ASAP7, ASAP5) | none (`LicenseRef-BSIM-CMG`) | Verilog-A and `.osdi` | UC Berkeley grants the right to modify, copy and redistribute, on four conditions: no charge for the UC code itself; acknowledge UC Berkeley; obey US export rules; keep the copyright notice. The header is titled "NONDISCLOSURE STATEMENT", but its text grants these rights. We commit none of it; `prepare.sh` carries only the edits. |
| OpenVAF-reloaded v24.0.2mob | `GPL-3.0-only` | the compiler binary | Redistributing the binary requires offering the source. We don't redistribute it, and we don't publish compiled `.osdi` files. |
| ngspice 47 | `BSD-3-Clause` (core) plus `LGPL-2.0-or-later`, `MPL-2.0` (`src/osdi`), `GPL-2.0-or-later` (one XSPICE model) and public-domain parts | the simulator | Built locally from the pinned source; not redistributed. |

## Limitations

- **ASAP7 and ASAP5 are predictive, not foundry-accurate.** They are
  academic models of plausible 7 nm and 5 nm processes; no fab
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
- Platforms: tested on macOS arm64 and Linux x86_64 (Ubuntu 24.04).
  macOS x86_64 should work, since OpenVAF-reloaded publishes a build, but
  it is untested. There is no Linux arm64 build of OpenVAF-reloaded, which
  the OSDI-based PDKs (`asap7`, `asap5`, `ihp-*`) need, and `bootstrap.sh`
  stops on that platform for every PDK.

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
tools/                    pinned toolchain (versions.lock, bsimcmg107.sha256)
pdks/<pdk>/               pins, checksums, upstream LICENSE/NOTICE files, README
ngspice/                  model-loading glue and ADAPTATIONS.md
sanity/                   run.py, shared helpers and decks; sanity/<pdk>/ per PDK
.github/workflows/ci.yml  Linux + macOS: bootstrap and sanity for every PDK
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
doi:10.1016/j.mejo.2022.105481. BSIM-CMG is by the BSIM
Group, UC Berkeley. PSP and JUNCAP are by NXP Semiconductors, TU Delft and
CEA-Leti.
