# Roadmap

This repository sets up open process design kits for ngspice with one command
and checks each one against its foundry's or authors' published values.

Status as of 2026-11-13, `main` @ `c58e634`.

## Where it stands

Seven PDKs install and pass their sanity checks in CI on `ubuntu-24.04` and
`macos-15` (`ci` is green on `c58e634`). The counts below are that snapshot;
the README table is the live source and grows as new checks land.

| PDK | Checks | Known deviations | Mismatch | Noise |
|---|---|---|---|---|
| `asap7` | 126/126 | 0 | not modelled (predictive) | derived checks |
| `asap5` | 116/116 | 1 | not modelled (predictive) | derived checks |
| `sky130` | 105/105 | 8 | nFET `nfet_01v8`, derived | derived checks |
| `gf180mcu` | 120/120 | 3 | `nfet_03v3`, derived and against GF's plotted lines | derived checks |
| `ihp-sg13g2` | 200/200 | 8 | 1.2 V and 3.3 V nMOS, derived | derived checks |
| `ihp-sg13cmos5l` | 153/153 | 2 | 1.2 V and 3.3 V nMOS, derived | derived checks |
| `tr1um` | 34/34 | 2 | none published (gap) | BSIM3v3 defaults |

What landed to get here, all merged:

- **Device, corner and temperature checks** for every PDK, each labelled
  published, bound or derived (`sanity/<pdk>/reference.py`,
  `sanity/ihp_spec.py`). SKY130's LVT and HVT 1.8 V FETs were added in #31.
- **Interconnect** for all seven: a per-layer `interconnect.csv` with each
  quantity marked published, derived or gap, a shared `ngspice/wire.inc` RC
  ladder and Elmore-delay checks (#33, #34; PRs #36, #46, #47, #48, #52).
- **Mismatch and noise** examples and checks for all seven, or a documented
  "not modelled" where the cards carry no statistics (#35, #37; PRs #38, #49,
  #50, #51). SKY130's `pfet_01v8` (#70), GF180MCU's `pfet_03v3` against GF's
  plotted PMOS lines (#68) and the IHP 1.2 V and 3.3 V pMOS devices (#69)
  followed, extending mismatch to the pFET side. The IHP passives and HBT
  followed that: every `*_mod_mismatch.lib` of both pinned IHP trees has a
  derived check (resistors, varactor; SG13G2's MIM and HBT; SG13CMOS5L's
  MOS caps) or a recorded gap.
- **ASAP7's DIBL normalisation** tested and turned into a checked quantity
  within 1.0 mV/V (#71). What the README used to call its "one untested guess"
  — a 0.9 V supply — gave way to a 0.85 V span, recovered device by device by
  solving the printed column for the denominator it implies.
- **Deduplication** of the helpers those efforts copied (#53, #54, #57, #60,
  #63).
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

- **Mismatch for the remaining MOS devices**: GF180MCU 5 V and 6 V FETs, and
  SKY130's LVT, HVT, 3.3 V and 5 V devices that carry the switch. Follows the
  1.8 V and 3.3 V pFET checks — SKY130's (#70) and GF180MCU's (#68) landed
  above — which set the pFET pattern. Done when each device listed in the PDK
  README's mismatch "Where" row has a check or a stated reason it has none.
  pMOS noise for both PDKs follows the pattern the IHP pMOS checks set.
- **Measure where the SKY130 sanity time goes.** The README's own measurement
  (481 s → 542 s when the `pfet_01v8` check doubled the Monte Carlo sample
  count) attributes the run to the device and corner sweeps rather than the
  loop. Done when the dominant component is identified by measurement; any
  optimisation that follows keeps identical `sanity-results.json` values for
  the same seeds.
- **Mismatch of passives and the HBT** where the PDK ships a statistical
  model: GF180MCU resistors, BJTs and MIM capacitors. The IHP half landed:
  both IHP PDKs now check every `*_mod_mismatch.lib` of their pinned tree
  (resistors, varactor; SG13G2's MIM and HBT; SG13CMOS5L's MOS caps), with
  the MoM capacitors of SG13CMOS5L recorded as a gap (no model). Follows
  the MOS mismatch checks above. Done when each GF180MCU device has a
  derived check or a documented gap.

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

- **#24, intermittent "example deck failed" on the Ubuntu ASAP legs.** The
  diagnostic shipped in PR #26 and `ci` has been green since; the issue now
  waits on a maintainer to re-run the two jobs, compare
  `sanity-results.json`, and close it or file a root-cause follow-up. It is
  labelled `loom:operator`, so it is not agent work.
- **#66** is an automated digest, not a work item; it reports no held PRs.
- **Gaps that only an upstream publication can close**: capacitance per
  length on every PDK, sheet and via resistance for ASAP7, ASAP5 and TR-1um,
  noise levels and Pelgrom coefficients everywhere. They stay marked `gap` in
  `interconnect.csv` and the reference files until a source prints a value.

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
