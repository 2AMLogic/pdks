# Roadmap

This repository sets up open process design kits for ngspice with one command
and checks each one against its foundry's or authors' published values.

Status as of 2026-12-20, `main` @ `ec2c04d`.

## Where it stands

Eight PDKs install and pass their sanity checks in CI on `ubuntu-24.04` and
`macos-15` (`ci` is green on `ec2c04d`). The counts below are that snapshot;
the README table is the live source and grows as new checks land.

| PDK | Checks | Known deviations | Interconnect | Mismatch | Noise |
|---|---|---|---|---|---|
| `gt2n` | 51/51 | 1 | gap: no table transcribed | gap: not modelled (predictive) | BSIM-CMG 111 defaults (level: gap; Nyquist ratio: deviation) |
| `asap5` | 116/116 | 1 | checked, gaps marked | not modelled (predictive) | derived checks on BSIM-CMG defaults (level: gap) |
| `asap7` | 134/134 | 0 | checked, gaps marked | not modelled (predictive) | derived checks on BSIM-CMG defaults (level: gap) |
| `sky130` | 275/275 | 9 | checked, gaps marked | all nine `*_mm` FETs, 1.8 V to 5 V, derived | nFET `ef=0.84`, pFET `ef=1.0` (level: gap; nFET γ and both Nyquist ratios: deviations) |
| `ihp-sg13g2` | 284/284 | 11 | checked, gaps marked | 1.2 V and 3.3 V MOS, resistors, MIM, varactor and HBT, derived | PSP 103, all four MOS (level: gap; Nyquist ratio: deviation) |
| `ihp-sg13cmos5l` | 240/240 | 2 | checked, gaps marked | 1.2 V and 3.3 V MOS, resistors, varactor and MOS caps, derived | PSP 103, all four MOS (level: gap; Nyquist ratio: deviation) |
| `gf180mcu` | 265/265 | 3 | checked, gaps marked | six `fets_mm` FETs and four vertical PNPs, derived; the 3.3 V pair also against GF's plotted lines | `ef=0.95` nFET, `1.12` pFET (level: gap) |
| `tr1um` | 34/34 | 2 | checked, gaps marked | none published (gap) | BSIM3v3 defaults (level: gap; Nyquist ratio: deviation) |

What landed to get here, all merged:

- **Device checks** for every PDK, and corner and temperature checks for
  the PDKs that publish them (not GT2N: its suite runs the TT cards at 25 °C,
  and its corners and temperature data are under "Blocked and waiting"). Each
  check is labelled published, bound or derived (`sanity/<pdk>/reference.py`,
  `sanity/ihp_spec.py`). SKY130's LVT and HVT 1.8 V FETs were added in #31.
- **Interconnect** for seven of the eight: a per-layer `interconnect.csv`
  with each quantity marked published, derived or gap, a shared
  `ngspice/wire.inc` RC ladder and Elmore-delay checks (#33, #34; PRs #36,
  #46, #47, #48, #52). GT2N has none of it yet; that is the first item under
  "Next".
- **Mismatch and noise** examples and checks for all eight, or a documented
  "not modelled" where the cards carry no statistics (#35, #37; PRs #38, #49,
  #50, #51). SKY130's `pfet_01v8` (#70), GF180MCU's `pfet_03v3` against GF's
  plotted PMOS lines (#68) and the IHP 1.2 V and 3.3 V pMOS devices (#69)
  followed, extending mismatch to the pFET side. The remaining MOS devices
  followed too: SKY130's LVT/HVT 1.8 V FETs (#128) and 3.3 V / 5 V FETs
  (#142), and GF180MCU's 5 V and 6 V FETs (#129), so every device in both
  PDK READMEs' mismatch "Where" rows now has a check. pMOS noise landed for
  both (GF180MCU `pfet_03v3`, #138; SKY130 `pfet_01v8`, #139). The IHP
  passives and HBT followed that: every `*_mod_mismatch.lib` of both pinned
  IHP trees has a derived check (resistors, varactor; SG13G2's MIM and HBT;
  SG13CMOS5L's MOS caps) or a recorded gap. GF180MCU now checks both
  mismatch draws on all four vertical PNPs and their `1/sqrt(par)` scaling
  (#150). Three-seed controls verify zero spread for the four unsalicided
  resistors at their caller-supplied `mis_r=0` default, the six NPNs,
  high-sheet poly resistors and MIM capacitors. A scan of the pinned models
  checks for changes to their per-instance statistical hooks.
- **GT2N**, the eighth PDK (PRs #172, #174, #179): BSIM-CMG 111.2.1 pinned
  and built for the OSDI, Georgia Tech's ten TT nanosheet cards installed
  with an ngspice smoke deck, and 51 derived checks: the installed card set
  (each model defined once, the quoted HSPICE expressions evaluated), the
  threshold-flavour and sheet-width order of every card at VDD 0.7 V and
  25 °C, each card's inverter, an 11-stage ring at 53.4 GHz, noise on the
  `w31` LVT n-FET, and the Liberty `cell_leakage_power` of `gt2_6t_inv_x1`
  recorded as informational data. All 51 pass; the Nyquist ratio (0.526 of
  `4kT·gds`) is the one known deviation. Nothing of the ISCAS 2026 paper is
  transcribed, because IEEE Xplore served an empty page to every fetch, and
  no interconnect table is either.
- **ASAP7's DIBL normalisation** tested and turned into a checked quantity
  within 1.0 mV/V (#71). What the README used to call its "one untested guess"
  — a 0.9 V supply — gave way to a 0.85 V span, recovered device by device by
  solving the printed column for the denominator it implies.
- **Deduplication** of the helpers those efforts copied (#53, #54, #57, #60,
  #63).
- **Where the SKY130 sanity time goes**, measured (#145, #155, #157; PRs
  #149, #156, #158). A binned device or corner deck costs about 10.4 s to
  launch whether it runs one sweep or five, nearly all of it loading the
  binned library (the continuous-library deck took about 2.85 s), so the 30 of them take about 300 s of a 1,324 s run and fewer
  sweeps would not shorten them. Most of the rest is the mismatch loop, where
  each of the 2,781 Monte Carlo samples reloads the library: PR #158 timed it
  at about 930 s on another host. The unread sweeps were removed anyway, 150
  DC sweeps down to 50, and the mismatch decks now reload once per sample
  rather than once more, 2,835 reloads down to 2,781. Each change left the
  results it touched byte-identical before and after, and none claimed a
  wall-clock saving. What is left to shorten is the mismatch loop, not the
  sweeps.
- **Pins**: SKY130 and GF180MCU re-pinned to open_pdks `f6eeac7` (#16);
  OSDI models compile for a generic CPU target (PR #28).
- **Upstream reports** filed for three deviations, with the maintainers'
  replies recorded in the README ("Related work and explanations").

The tracker carries the open issues and pull requests for the items below; see
also "Blocked and waiting".

## Next

Each item fits one pull request. Check the tracker before starting one: it is
authoritative for whether an item is already filed, in review or merged, and
this file does not track that.

- **GT2N's interconnect table.** Upstream's `qrc/GT2.ict` gives, per
  conductor (GATE, M0–M13, RDL), a minimum width and spacing, a height, a
  thickness and a resistivity, and, per via (V0–V13), a minimum width and
  spacing and an area resistance; `techlib/gt2_tech.lef` gives a width and
  spacing per layer. None of it is transcribed, so the install has no
  `interconnect.csv`, no `wire.inc` and no wire model. Done when the table is
  in the shared column format and installed, the shared RC ladder runs its
  Elmore check on a layer with a published sheet resistance, and capacitance
  per length stays a `gap`, since no capacitance table is published. Source:
  README, "Sanity checks" under "GT2N", and `pdks/gt2n/README.md`,
  "Interconnect: a gap". Already filed as #181: reference only, do not
  duplicate it.

No other GT2N check the README lists as missing is ready: its remaining
gaps wait on access to the ISCAS paper or on upstream ("Blocked and
waiting").

## Later

- **The four deviations the README lists as "still unexplained"** (SKY130
  narrow-nFET Vt, the FS/SF transposition, ASAP7's DIBL column, ASAP5's SS
  offset). Question first: is there a published source or maintainer reply
  that settles each one? ASAP7's is now the narrower question of why the
  column implies a 0.85 V span at all, given that the paper's own biases span
  0.65 V, its supply is 0.7 V, and its prose targets "around 30 mV/V" — which
  the un-normalised numbers match and the printed column does not — with a
  residual −0.9 % to +1.5 % scatter about the span still open. For FS/SF, the
  reply to skywater-pdk#450 leaves open which maintained repository owns the
  tables.
- **Pin refreshes** (ngspice, OpenVAF-reloaded, each PDK). Question first:
  does the newer release change any checked value? A pin change means a new
  checksum file and a full sanity re-run (`CLAUDE.md`).
- **Linux arm64 and macOS x86_64.** The README says there is no Linux arm64
  build of OpenVAF-reloaded and that macOS x86_64 is untested. Question first:
  has upstream published an arm64 build, and is there a runner to test on?
- **More PDKs.** "Considered and not included" in the README gives the reason
  for each one left out. Question first: has that reason changed, and does
  the PDK publish values to check against?

## Blocked and waiting

- **Access to GT2N's ISCAS 2026 paper.** The document exists, but the
  pinned repository links only IEEE Xplore, which returned an empty page
  (HTTP 202) to every fetch, and no open copy is linked
  (`sanity/gt2n/reference.py`, `GAPS`). An accessible copy would let a
  contributor inspect its tables for reference values; none is transcribed
  now.
- **#66** is an automated digest of merge-risk holds, not a work item.
- **Gaps that only an upstream publication can close**: capacitance per
  length on every PDK (GT2N publishes no capacitance table at all), sheet
  and via resistance for ASAP7, ASAP5 and TR-1um, noise levels and Pelgrom
  coefficients everywhere, and, for GT2N, the characterized netlist and
  input state behind its Liberty tables, and its three process corners and
  its temperature data, which upstream has yet to publish. They stay marked
  `gap` in `interconnect.csv` and the reference files until a source prints
  a value.

For what is open right now — issues and pull requests alike — read the tracker
rather than this file. At this repository's merge rate a checked-in census of
either is false within hours, so this roadmap deliberately keeps none.

## Not planned

- **Estimating a value nobody published.** Gaps stay gaps; references are
  cited, not fitted (`CLAUDE.md`).
- **Committing upstream PDK files, Verilog-A sources or compiled `.osdi`
  files.** They are pinned and fetched at setup; only upstream LICENSE and
  NOTICE files are kept here.
- **DRC, LVS, extraction or standard-cell libraries.** The README's
  "Limitations" scopes this repository to device simulation; "Considered and
  not included" rules out PDKs behind a licence agreement or registration.
