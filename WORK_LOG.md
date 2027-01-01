# Work Log

Chronological record of merged pull requests and closed issues, newest first.
Maintained by the Guide role's document-maintenance phase; entries are appended
from the tracker, never rewritten. The tracker remains authoritative for
anything still open — see WORK_PLAN.md for current state.

## Entries

## Archives

- [2026-10](work_log/WORK_LOG_2026-10.md)

### 2027-01-01

- **PR #262**: refactor(site): use qfloat’s default precision for sweep data
- **Issue #260** (closed): Simplify site data rounding by using qfloat’s default precision for all 27 qlist calls

### 2026-12-30

- **PR #259**: ci: fold BSIM-CMG 111 geometry checks into GT2N sanity
- **PR #257**: perf(sanity): skip unread DC sweeps in the two IHP sanity suites
- **PR #256**: fix(site): share cache-bust token matching between validation and stamping
- **PR #253**: feat(sanity): check GF180MCU 5 V and SAB MOSFETs, native off-current and 3k poly
- **Issue #217** (closed): Retire the standalone BSIM-CMG 111 check, now largely covered by the GT2N CI job
- **Issue #236** (closed): Skip unread DC sweeps in the two IHP sanity suites
- **Issue #255** (closed): Share cache-bust token matching between site validation and stamping
- **Issue #252** (closed): gf180mcu: check 5 V MOSFET operating rows, SAB MOSFETs and 3k poly resistor against GF's tables

### 2026-12-29

- **PR #251**: Check SKY130 16 V, 20 V and ESD transistors against the published e-test limits
- **PR #249**: Check SG13G2 npn13G2l and npn13G2v HBTs, and HBT fmax, against IHP's specification
- **PR #250**: feat(sanity): measure IHP Schottky and differential varactor spec rows
- **PR #245**: Check SKY130 vertical BJTs and capacitors against e-test limits
- **PR #244**: gf180mcu: check the 10 V asymmetric LDMOS and sc_diode against GF's tables
- **PR #240**: feat(sanity): compare asap7, asap5, gt2n and tr1um pins in pdkdiff.py
- **PR #241**: perf(sanity): batch SKY130 mismatch samples per parse
- **PR #237**: Store sanity check numbers in their labelled unit
- **PR #234**: sky130: check poly and generic resistors against the published e-test limits
- **Issue #247** (closed): Check SKY130 20 V, 16 V and ESD transistors against the published e-test limits
- **Issue #246** (closed): Check the SG13G2 npn13G2l and npn13G2v transistors against IHP's process specification
- **Issue #248** (closed): Check the SG13G2 Schottky diode and MOS varactor against IHP's process specification
- **Issue #243** (closed): Check SKY130 5 V vertical BJTs (npn_05v0, pnp_05v0) and capacitors (cap_mim, cap_vpp, cap_var) against SkyWater e-test limits
- **Issue #242** (closed): Check GF180MCU 10 V asymmetric LDMOS (nfet_10v0_asym, pfet_10v0_asym) and sc_diode against GlobalFoundries' HV/EPS tables
- **Issue #238** (closed): Extend sanity/pdkdiff.py re-pin sweep comparisons to asap7, asap5, gt2n, and tr1um
- **Issue #239** (closed): Batch SKY130 sanity-suite Monte Carlo mismatch pairs per library parse to avoid 2,781 binned-library reloads
- **Issue #235** (closed): sanity-results.json stores unscaled values under scaled unit labels
- **Issue #230** (closed): Check SKY130 poly and diffusion resistors against the published e-test limits

### 2026-12-28

- **PR #233**: Check SKY130 5 V and native transistor Vt and Idsat against SkyWater's tables
- **PR #220**: Bump Repo Skills 0.29.29 -> 0.31.11
- **Issue #231** (closed): Check SKY130 5 V and 3.3 V transistors: threshold and drive current at every corner
- **Issue #226** (closed): Use the CSV gap status as the only sheet-resistance filter
- **PR #229**: Drop the norsheet switch from interconnect_inc
- **Issue #225** (closed): Run GT2N sanity once in the path-with-spaces CI step
- **PR #228**: ci: run GT2N sanity once in the path-with-spaces step
- **Issue #221** (closed): Extend the pin comparison to SKY130 and the IHP kits
- **PR #222**: feat: extend the pin comparison to SKY130 and the IHP kits
- **Issue #223** (closed): Reuse the shared ngspice runner for site sweeps
- **PR #224**: site: reuse the shared ngspice runner for site sweeps

### 2026-12-25

- **PR #215**: fix(site): include GT2N and validate audit counts against the repository
- **PR #213**: Remove the unreferenced site/favicon.svg (#211)
- **Issue #202** (closed): Add GT2N and current check counts to the web instrument data, and make its validator catch a stale PDK set
- **Issue #211** (closed): Remove the unreferenced site/favicon.svg left over from the earlier page design
- **PR #210**: Let bootstrap.sh install sky130, gf180mcu and tr1um on Linux arm64
- **Issue #201** (closed): Let bootstrap.sh install sky130, gf180mcu and tr1um on Linux arm64, which need no OpenVAF
- **PR #204**: Check the README's check counts against its table and the sanity results in CI
- **PR #208**: Remove six unread fields from the web instrument data
- **PR #209**: Fix stale site cache-bust hashes and add --fix-hashes to build_site_data.py
- **Issue #203** (closed): Check the README's per-PDK and headline check counts against the sanity results in CI
- **Issue #205** (closed): Remove six fields from the web instrument data that the page never reads
- **Issue #207** (closed): site CI gate fails on main: stale cache-bust hash for styles.css in site/index.html

### 2026-12-22

- **PR #197**: Bump Repo Skills 0.29.20 -> 0.29.29

### 2026-12-21

- **PR #196**: feat: check each BSIM4 card's version and ngspice's implementation
- **Issue #192** (closed): GF180MCU/SKY130 sanity: report each BSIM4 card's declared version and the nfet_06v0 4.5-vs-4.6 current shift
- **PR #195**: feat: add pdkdiff to compare two GF180MCU pins sweep by sweep
- **Issue #193** (closed): Re-pin evidence: diff simulator outputs between two pins of a PDK, not only the sanity windows
- **PR #189**: docs: refresh the ROADMAP snapshot to eight PDKs
- **PR #188**: fix: quote ASAP5 and ASAP7 deck paths for prefixes with spaces
- **PR #184**: feat(gt2n): transcribe the pinned interconnect data and check the wire RC ladder
- **Issue #187** (closed): ROADMAP.md: refresh the 2026-11-13 snapshot (eight PDKs incl. gt2n, completed SKY130 timing item, stale #24)
- **Issue #185** (closed): bootstrap: asap7 and asap5 write an unquoted osdi path, so a prefix with a space fails the example deck
- **Issue #181** (closed): gt2n: transcribe the pinned per-layer interconnect data into interconnect.csv and enable the wire RC checks

### 2026-12-20

- **PR #186**: fix: quote the wire.inc include so a prefix with a space works
- **Issue #183** (closed): sanity: the shared wire-ladder helper writes an unquoted include path, so a prefix with a space aborts the run
- **PR #179**: feat: add GT2N inverter, ring, noise and Liberty leakage checks
- **Issue #167** (closed): Add GT2N 2 nm nanosheet PDK setup for ngspice (BSIM-CMG 111 OSDI, example deck, and sanity checks)
- **Issue #170** (closed): Complete GT2N device, circuit, noise and reference sanity checks
- **PR #177**: fix: read the loader cache whole in the libLLVM prerequisite check
- **Issue #176** (closed): bootstrap.sh reports libLLVM-18 missing on a host that has it (SIGPIPE race in the prerequisite check)
- **PR #174**: feat: install GT2N 2 nm nanosheet cards with an ngspice smoke deck
- **Issue #169** (closed): Install pinned GT2N TT model cards and provide an ngspice smoke deck
- **PR #172**: feat(bootstrap): pin and build the BSIM-CMG 111.2.1 OSDI model
- **Issue #168** (closed): GT2N prerequisite: pin and build BSIM-CMG 111 OSDI

### 2026-12-19

- **PR #165**: feat(ihp): make SG13G2 mismatch checks run at IHP-Open-PDK v.0.4.0
- **PR #163**: docs(ihp): keep SG13G2 at v0.3.0 and record what v.0.4.0 changes
- **Issue #164** (closed): ihp-sg13g2: adapt mismatch checks for IHP-Open-PDK v.0.4.0
- **Issue #161** (closed): ihp-sg13g2: evaluate IHP-Open-PDK v.0.4.0 against the v0.3.0 pin and report which checked values change

### 2026-12-17

- **PR #158**: perf(sky130): move mismatch reset to the top of the sample loop
- **Issue #157** (closed): Avoid the unused final model reload in SKY130 mismatch runs
- **PR #156**: perf(sky130): drop the unused auxiliary sweep from MOS decks
- **Issue #155** (closed): Skip the unconsumed auxiliary DC sweep in SKY130 MOS checks
- **PR #154**: perf(gf180mcu): stop MOS sweeps at the last measured trace
- **Issue #153** (closed): Skip unused trailing DC sweeps in the GF180MCU MOS checks

### 2026-12-16

- **PR #152**: Bump Repo Skills 0.27.8 -> 0.29.20

### 2026-12-15

- **PR #151**: test: verify GF180MCU passive and vertical BJT mismatch
- **Issue #150** (closed): gf180mcu: Check Monte Carlo mismatch for unsalicided resistors and BJTs and record high-sheet poly and MIM gaps
- **PR #149**: perf(sky130): stop MOS decks after the last trace each check reads
- **Issue #145** (closed): Stop SKY130 MOS decks after the last trace used by sanity checks
- **PR #146**: feat(ihp): add Monte Carlo mismatch checks for passives and HBT
- **PR #147**: feat(sky130): check mismatch of the 3.3 V and 5 V FETs
- **Issue #143** (closed): ihp: Add derived Monte Carlo mismatch sanity checks for passives and the SG13G2 HBT
- **Issue #142** (closed): sky130: Check or document mismatch coverage for the four 3.3 V and 5 V MOS devices in mismatch.corner.spice
- **PR #141**: feat(sky130): check pfet_01v8 noise alongside the nFET
- **PR #140**: feat(gf180mcu): check pfet_03v3 noise alongside nfet_03v3
- **Issue #139** (closed): sky130: add derived pMOS (pfet_01v8) noise sanity checks alongside nfet_01v8
- **Issue #138** (closed): gf180mcu: add derived pMOS (pfet_03v3) noise sanity checks alongside nfet_03v3

### 2026-12-08

- **PR #136**: feat(site): nocturnal curve tracer, 1,089-check audit matrix & BEOL Rosetta (pdks.2amlogic.com)

### 2026-12-06

- **PR #134**: fix(sky130): cite the _slope1 pFET mismatch slopes the deck applies
- **PR #133**: feat(sky130): check mismatch of the LVT nFET and LVT/HVT pFETs
- **Issue #132** (closed): sky130: pfet_01v8 MISMATCH_SLOPES gives model.68's unsuffixed slopes, but mismatch.sp binds a _slope1 bin
- **Issue #128** (closed): sky130: check mismatch of the 1.8 V LVT nFET and LVT/HVT pFETs (nfet_01v8_lvt, pfet_01v8_lvt, pfet_01v8_hvt)
- **Issue #24** (closed): CI: intermittent 'example deck failed' in bootstrap smoke test on ubuntu runners (asap5/asap7)

### 2026-12-05

- **PR #130**: feat(gf180mcu): check mismatch of 5 V and 6 V FETs
- **Issue #129** (closed): gf180mcu: check mismatch of the 5 V and 6 V FETs (nfet_05v0, pfet_05v0, nfet_06v0, pfet_06v0)
- **PR #126**: Bump Repo Skills 0.27.4 -> 0.27.8

### 2026-12-04

- **PR #124**: perf(sky130): reuse measured TT values for corner checks
- **Issue #122** (closed): Reuse the SKY130 TT measurements for corner comparisons
- **PR #120**: Bump Repo Skills 0.27.3 -> 0.27.4

### 2026-12-02

- **PR #118**: Bump Repo Skills 0.26.1 -> 0.27.3

### 2026-11-29

- **PR #115**: chore: resync installed Loom surfaces

### 2026-11-26

- **PR #113**: perf(asap5): reuse TT saturation current in corner checks
- **Issue #111** (closed): Reuse ASAP5 typical-corner Idsat to skip eight duplicate ngspice runs

### 2026-11-19

- **PR #107**: fix(ngspice): bias the IHP mismatch deck at A.am's 0.1 V for every device
- **Issue #95** (closed): Use the 0.1 V Attachment A.am bias for IHP MOS mismatch decks
- **Issue #88** (closed): Follow-on: Work identified in PR #76

### 2026-11-17

- **PR #103**: docs: list every top-level file in README's Repository layout block
- **Issue #102** (closed): README "Repository layout" block does not list WORK_LOG.md and WORK_PLAN.md

### 2026-11-15

- **PR #100**: docs(gf180mcu): state PUB_TOL's real window terms, not a sum that misses it
- **PR #101**: refactor(sanity): share the mismatch area-scaling and same-seed check emitters
- **Issue #91** (closed): Dedupe the triplicated mismatch area-scaling and same-seed checks into sanity/common.py
- **Issue #99** (closed): gf180mcu PUB_TOL comment: the sampling term names 100 pairs (7 %), but the window gates a 200-device sigma (5.0 %)

### 2026-11-14

- **PR #98**: docs: give the gf180mcu mismatch notes their sampling-error terms
- **PR #97**: refactor: take the IHP mismatch supply and tag from CLASSES
- **PR #96**: chore: make root package.json scripts honest — point at bootstrap.sh, exit 1
- **PR #92**: docs: record that both gf180mcu 3.3 V par_vth sit ~20 % below their plotted line
- **PR #87**: refactor(sanity): share mc_tol and noise_deck from sanity/common.py
- **PR #82**: fix: fail bootstrap's render() on unfilled @KEY@ placeholders
- **PR #67**: docs: roadmap as of 2026-11-13
- **Issue #94** (closed): gf180mcu mismatch note: the ~7 % Vtlin swing is pooled, the verdict is one area's sample
- **Issue #90** (closed): Remove or make honest the Loom-scaffold package.json: four npm scripts that exit 0 saying this repo has no tests
- **Issue #89** (closed): Fold MM_CLASSES's duplicated vdd and derivable tag into CLASSES, finishing PR #75's dedup
- **Issue #85** (closed): gf180mcu mismatch: record that both 3.3 V par_vth sit ~20 % below their plotted fit line
- **Issue #84** (closed): Dedupe two shared sanity helpers: three identical mc_tol copies and a one-token-apart noise_deck pair
- **Issue #79** (closed): bootstrap.sh's render() ships unfilled @KEY@ placeholders silently, unlike sanity/common.py's
- **PR #86**: refactor: read SKY130's installed spiceinit instead of a hardcoded copy
- **PR #83**: refactor: call the num accessor in tr1um and predictive interconnect checks
- **PR #77**: feat(sky130): check pfet_01v8 mismatch, parameterising the deck by device
- **PR #76**: feat(gf180mcu): check pfet_03v3 mismatch against GF's plotted PMOS lines
- **PR #75**: feat: extend IHP mismatch and noise checks to the pMOS devices
- **PR #74**: refactor(sanity): share the interconnect table load, gap check and Elmore loop
- **PR #73**: feat(asap7): check DIBL against a recovered 0.85 V normalisation
- **Issue #81** (closed): Use the num accessor load_interconnect already returns: tr1um and predictive still inline float(val[...]["value"])
- **Issue #80** (closed): Remove the hardcoded SPICEINIT literal in sanity/sky130/checks.py: read the installed spiceinit, as IHP already does
- **Issue #72** (closed): Dedupe the interconnect sanity boilerplate: five copies of the table load, gap check and Elmore loop
- **Issue #71** (closed): ASAP7 sanity: test whether the paper's DIBL column is normalised to a 0.9 V supply
- **Issue #70** (closed): SKY130 sanity: add a pfet_01v8 mismatch check
- **Issue #69** (closed): IHP sanity: add pMOS mismatch and noise checks for the 1.2 V and 3.3 V devices
- **Issue #68** (closed): GF180MCU sanity: add a pfet_03v3 mismatch check against GF's plotted PMOS lines

### 2026-11-12

- **PR #65**: Bump Repo Skills 0.25.10 -> 0.26.1

### 2026-11-10

- **PR #64**: refactor(bootstrap): share one interconnect.inc generator across all PDKs
- **PR #62**: refactor(ngspice): share one BSIM-CMG noise deck across ASAP7 and ASAP5
- **PR #61**: refactor(sanity): use common.elmore in sky130 and gf180mcu, drop duplicate decks
- **PR #59**: docs(ngspice): cite shared wire.inc in ADAPTATIONS.md
- **PR #56**: refactor(ngspice): share one wire.inc across PDKs, make w required
- **PR #55**: refactor(sanity): share Elmore helper, wire deck and ASAP interconnect checks
- **PR #52**: feat: add SKY130 and GF180MCU interconnect tables, wire ladders and Elmore checks
- **PR #51**: feat(ihp): add nMOS mismatch and noise examples with derived sanity checks
- **PR #50**: feat(asap): add noise decks and derived checks; document no mismatch model
- **PR #49**: feat(gf180mcu,tr1um): add mismatch and noise examples with derived sanity checks
- **PR #48**: feat(ihp): add interconnect table, shared wire ladder and Elmore checks for SG13G2 and SG13CMOS5L
- **PR #47**: feat(asap5): add interconnect layer table, RC wire ladder and Elmore sanity checks
- **PR #46**: feat(tr1um): add M1/M2/V1 interconnect table, wire include and Elmore sanity checks
- **PR #38**: feat(sky130): add mismatch and noise examples with derived sanity checks
- **PR #36**: feat(asap7): interconnect layer table, RC wire ladder and Elmore checks
- **Issue #63** (closed): Dedupe interconnect.inc generator: five setup.sh copy the awk that ihp_interconnect already shares
- **Issue #60** (closed): Dedupe ASAP5/ASAP7 noise.sp.in into one shared template
- **Issue #58** (closed): ADAPTATIONS.md names deleted per-PDK wire.inc paths
- **Issue #57** (closed): Remove duplicate Elmore helper and wire decks in sky130/gf180mcu sanity checks
- **Issue #54** (closed): Share one wire.inc ladder across PDKs (follow-up to #53)
- **Issue #53** (closed): Dedupe ASAP5/ASAP7 interconnect and Elmore sanity checks into one shared helper
- **Issue #45** (closed): Mismatch and noise models and checks: ASAP7 and ASAP5 (predictive) (part of #37)
- **Issue #44** (closed): Mismatch and noise models and checks: IHP SG13G2 and SG13CMOS5L (part of #37)
- **Issue #43** (closed): Mismatch and noise models and checks: gf180mcu and tr1um (part of #37)
- **Issue #42** (closed): Interconnect parasitics table and checks for tr1um (part of #34)
- **Issue #41** (closed): Interconnect parasitics table and checks for ihp-sg13g2 and ihp-sg13cmos5l (part of #34)
- **Issue #40** (closed): Interconnect parasitics table and checks for sky130 and gf180mcu (part of #34)
- **Issue #39** (closed): Interconnect parasitics table and checks for ASAP5 (part of #34)
- **Issue #37** (closed): Mismatch and noise models and checks for the PDKs other than SKY130 (follow-up to #35)
- **Issue #35** (closed): Mismatch (Monte Carlo) and noise models per PDK, with examples and published-value checks
- **Issue #34** (closed): Interconnect parasitics tables and checks for the PDKs other than ASAP7 (follow-up to #33)
- **Issue #33** (closed): Interconnect parasitics per metal layer for each PDK, with an RC-ladder include and published-value checks (ASAP7 first)

### 2026-11-07

- **PR #32**: Bump Repo Skills 0.19.9 -> 0.25.10

### 2026-11-06

- **PR #31**: feat(sanity): check SKY130 LVT nFET and LVT/HVT pFET against e-test windows
- **PR #26**: fix(bootstrap): print full ngspice output when the smoke test fails
- **Issue #30** (closed): SKY130 sanity: check the 1.8 V LVT and HVT FETs against SkyWater's e-test windows

### 2026-11-05

- **PR #29**: refactor(sanity): share wrdata parser, tc_fit and render across PDK checks
- **PR #28**: fix(bootstrap): compile OSDI for a generic CPU target
- **PR #23**: refactor(sanity): run ASAP7 device sweeps through shared mos_sweeps
- **Issue #27** (closed): Compile OSDI models for a portable CPU target so cached .osdi files don't SIGILL
- **Issue #25** (closed): Consolidate duplicated sanity helpers (tc_fit, wrdata parser, render wrapper)
- **Issue #22** (closed): Remove ASAP7 private sweep deck: duplicate of shared mos_iv.sp

### 2026-11-04

- **PR #21**: chore(pdks): re-pin sky130 and gf180mcu to open_pdks f6eeac7
- **PR #20**: ci: move macOS matrix leg from retired macos-14 to macos-15
- **PR #19**: chore(loom): Install Loom 0.19.1262
- **PR #17**: Build(deps): bump actions/upload-artifact from 7.0.1 to 7.0.2 in the github-actions group across 1 directory
- **Issue #18** (closed): CI: move macos-14 runner pins to macos-15 before the 2026-11-02 image retirement
- **Issue #16** (closed): Re-pin open_pdks to f6eeac7 (ciel) — fleet retires volare c6d73a3

