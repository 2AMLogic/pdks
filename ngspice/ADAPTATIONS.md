# Adaptations for ngspice

Every change made to upstream material so ngspice can simulate it, and why.
Upstream files are never edited in place: bootstrap writes adapted copies
and checks them against recorded SHA-256 sums, so every host gets identical
bytes.

## ASAP7 model cards (`asap7/adapt-models.sh`)

Input: `models/hspice/7nm_{TT,FF,SS}_160803.pm` from asap7_pdk_r1p7 at the
pinned commit. Output: `asap7/ngspice/models/7nm_{TT,FF,SS}.pm`.
Hashes: `asap7/adapted.sha256`.

| # | Change | Lines | Reason |
|---|---|---|---|
| A1 | `.model <name> nmos level = 72` → `.model <name> bsimcmg devtype=1`<br>`.model <name> pmos level = 72` → `.model <name> bsimcmg devtype=0` | the 8 `.model` lines per corner | ngspice has no built-in BSIM-CMG. An OSDI model is selected by its Verilog-A module name (`bsimcmg`), not by `level`. Polarity moves from the `nmos`/`pmos` keyword to BSIM-CMG's own `DEVTYPE` parameter (1 = n, 0 = p). |

Nothing else changes. Every parameter value is upstream's. One upstream
parameter has no effect in ngspice: `version = 107`. It is an HSPICE
model-selection key, and BSIM-CMG 107 has no `VERSION` parameter, so
ngspice prints `unrecognized parameter (version) - ignored` once per model.
That warning is expected. We leave the line alone rather than edit cards
for cosmetics.

Because devices are OSDI instances, netlists use the `N` prefix instead of
`M`: `Nn1 d g s b nmos_rvt l=20n nfin=3`.

## BSIM-CMG 107.0.0 Verilog-A (`bsimcmg107/prepare.sh`)

Input: the 12 pristine files from CedarEDA/CMC.jl at the pinned commit
(`tools/bsimcmg107.sha256`). Only `bsimcmg_body.include` changes. The
script checks the result against a recorded SHA-256 and carries only the
edits, none of the Berkeley source.

| # | Change | Reason |
|---|---|---|
| B1 | Prefix 26 parameters with `(*type="instance"*)`: `L D TFIN FPITCH NF NFIN NGCON ASEO ADEO PSEO PDEO ASEJ ADEJ PSEJ PDEJ COVS COVD CGSP CGDP CDSP NRS NRD LRSD DTEMP DELVTRAND U0MULT`. | OpenVAF makes a parameter an OSDI instance parameter only when it carries this attribute; untagged parameters are model-only. BSIM-CMG 107 predates the convention (110+ tag them through `IPRxx` macros), so without it `l=` and `nfin=` could not be set per device. The list is the set Xyce marks as instance parameters in its BSIM-CMG 107 port, plus NF (finger count) and DTEMP (device temperature offset), which are per-device by nature. Values and ranges are unchanged. |
| B2 | `EOTACC` lower bound `[0.1n:inf)` → `[1e-10:inf)`. | OpenVAF evaluates `0.1n` as `0.1 × 1e-9 = 1.0000000000000002e-10`, one ulp above `1e-10`. The ASAP7 cards set `eotacc = 1e-10`, which the bound allows. Without this edit, ngspice rejects it ("Parameter EOTACC is out of bounds") and aborts model setup. Writing the bound as the exact literal restores the intended inclusive limit. Fixing it here rather than nudging the card keeps the ASAP7 values untouched. (EOTACC is only used when `CAPMOD ≠ 0`; the ASAP7 cards use `capmod = 0`.) |

ASAP7 interconnect (`pdks/asap7/interconnect.csv`, `ngspice/wire.inc`) adapts
no upstream file: the table is transcribed from the paper's Table 1, and
`interconnect.inc` is generated from it by `setup.sh`. Nothing to hash.

## ASAP5 model cards (`asap5/adapt-models.sh`)

Input: the 40 cards `models/hspice/allvt_cgp44_210623a/nwfet/<device>_<corner>_hc_nwfet_asap5_210623a.pm`
(eight devices, five corners) from the asap5 repository at the pinned
commit. Output: one file per corner, `asap5/ngspice/models/asap5_{TT,FF,SS,FS,SF}.pm`.
Hashes: `asap5/adapted.sha256`. The cards are BSIM-CMG 107 like ASAP7's, so
they use the same compiled model, including edits B1 and B2 above.

| # | Change | Reason |
|---|---|---|
| A1 | `.model` header line, as for ASAP7. | The same reason. |
| A5 | `lrsd = 0` removed, so LRSD takes BSIM-CMG's default (L). | BSIM-CMG 107 bounds LRSD to `(0:inf)`, and ngspice rejects 0 ("Parameter LRSD is out of bounds"). LRSD is only read when `RGEOMOD = 1` (contact resistance) or `CGEOMOD = 2` (fringe capacitance). All 40 cards set both to 0, so the value has no effect. |
| A6 | `drout = 0.0` → `drout = 1.06`, BSIM-CMG's default. | BSIM-CMG 107 stops with "Fatal: DROUT_i … is non-positive". DROUT only enters `DIBLfactor = 0.5·PDIBL1/(cosh(DROUT·Leff/scl) − 1) + PDIBL2`. All 40 cards set `pdibl1 = 0`, so the factor is PDIBL2 whatever DROUT is. |

Devices are instantiated with `nfin=2`: the paper's "fin" is a stack of two
nanowires, and BSIM-CMG's cylindrical geometry (`geomod = 3`) counts
cylinders. `l` is left at the cards' 14 nm.

ASAP5 interconnect (`pdks/asap5/interconnect.csv`, `ngspice/wire.inc`) adapts
no upstream file: the table is transcribed from the paper's Table 5, and
`interconnect.inc` is generated from it by `setup.sh`. Nothing to hash.

## GT2N model cards (`gt2n/adapt-models.sh`)

Input: the ten cards `device/tt/gt2_w{13,31}_{elvt,ulvt,lvt,svt,hvt}_tt.sp`
of azadnaeemi/GT2N at the pinned commit. Each is an HSPICE library file
with two sections, `nfet_typ` and `pfet_typ`, each a BSIM-CMG 111 card
(`level = 72`, `VERSION = 111`). Output: one file per input in
`gt2n/ngspice/models/`, holding `gt2_<W>_<VT>_nmos` and `gt2_<W>_<VT>_pmos`,
20 models in all. Hashes: `gt2n/adapted.sha256`. They run on the BSIM-CMG
111 OSDI of the next section. Of each file's 319 lines, 262 are kept byte
for byte.

| # | Change | Lines | Reason |
|---|---|---|---|
| G1 | A header line `/* …` → `* …` | the 30 lines of the licence header | ngspice takes a comment only from a leading `*`. A line starting `/*` is a device it does not know ("unknown device type - error"). The notice's text is unchanged, byte for byte: BSD-3-Clause under "Copyright 2025 Dongwon Jang, Nahid Shazon, Azad Naeemi, or Georgia Institute of Technology". The script stops unless the header is upstream's after the marker. |
| G2 | `.LIB nfet_typ`, `.LIB pfet_typ` and their `.ENDL` removed | 4 per file | An HSPICE `.LIB` call picks one polarity from the file. ngspice has no `.lib <section>` outside its compatibility modes ("unimplemented dot command '.lib'"), so both cards go into one file, each under a name of its own. |
| G3 | `.MODEL nmos NMOS l=1.4e-08` → `.model gt2_<W>_<VT>_nmos bsimcmg_va l=1.4e-08`, and likewise `pmos` | 2 per file | `NMOS level = 72` selects HSPICE's built-in BSIM-CMG. In ngspice an OSDI model is selected by its module name, which for BSIM-CMG 111 is `bsimcmg_va` (107: `bsimcmg`). Upstream's `nmos` and `pmos` would be the same name in all ten files, so each takes its width and flavour. `l` stays on the model line as upstream wrote it and is the default gate length of an instance. |
| G4 | `+DEVTYPE=1` → `+TYPE=1`, `+DEVTYPE=0` → `+TYPE=-1` | 2 per file | BSIM-CMG 111.2.1 has no `DEVTYPE`. Its polarity parameter is `TYPE`, 1 for n-type and −1 for p-type (`bsimcmg_parameters.include` of the pinned release). |
| G5 | `+VSAT1="10**4.41992"` → `+VSAT1=26297.835232484656`, and likewise `PDIBL2`, `MEXP` (`"2+10**-0.24068"`) and `PTWG` | 8 per file | HSPICE evaluates a quoted expression. ngspice 47 reads the leading number and drops the rest: `VSAT1` would be 10 m/s instead of 26.3 km/s, `PDIBL2` 10 instead of 4.8e-11, `MEXP` 2 instead of 2.57 and `PTWG` 10 instead of 2.01, which changes every result. Each is evaluated in decimal arithmetic with 50 significant digits and written as the nearest double, so the bytes do not depend on the host's `pow()`. A quoted value that is not a number, `+ - * / **` or parentheses stops the run. The eight expressions and their values are listed in `sanity/gt2n/reference.py`, and the sanity checks read them back from the simulator. |
| G6 | `+level=72`, `+VERSION=111`, `+CAPMOD=1`, `+COREMOD=0`, `+FECH=1`, `+PRWG=0` removed | 12 per file | None is a parameter of BSIM-CMG 111.2.1: its `bsimcmg_parameters.include` defines none of the six names, so none can enter an equation of the compiled model. `level` and `VERSION` are HSPICE's model selectors. `CAPMOD`, `COREMOD` and `FECH` are BSIM-CMG 107's capacitance, core and end-channel selectors. `PRWG` is in neither release (it is BSIM4's name; BSIM-CMG's is `PRWGS`, which the cards set). ngspice silently takes `level` and reports the other five as "unrecognized parameter … - ignored"; without this edit every deck would print five warnings per model. |

Every other parameter line is upstream's. Devices are OSDI instances with
five nodes, `Nn1 d g s e t model`: the substrate `e` and the thermal node
`t` are both at ground in a normal deck. Without geometry parameters an
instance is the card's own device, `l = 14 nm` and `nfin = 3`, a 3-sheet
stack. The ten cards differ only in `hfin` (13 nm for `w13`, 31 nm for `w31`)
and in `delvtrand`, the threshold shift that makes the five flavours.

## BSIM-CMG 111.2.1 Verilog-A (no changes)

Input: the 8 Verilog-A and include files of the BSIM Group's standard release
`BSIM-CMG_111.2.1_06062022.tar.gz` (`tools/versions.lock`; per-file SHA-256
in `tools/bsimcmg111.sha256`). `build_bsimcmg111` (`pdks/bsimcmg.sh`)
compiles them as released: there is no `prepare.sh` and no adapted copy, so
there is no output hash to record, and `scripts/check-bsimcmg111.sh` verifies
the compiled sources against the pins. OpenVAF-reloaded v24.0.2mob compiles
the release without a warning.

| # | Edit the 107 sources need | Why 111.2.1 needs none |
|---|---|---|
| B1 | Tag 26 parameters `(*type="instance"*)`. | The release tags them itself. Each parameter is defined through a macro, and the ones for parameters that can be set per device already carry `type = "instance"`: `BPRxx`/`BPIxx` for a parameter that is both a model and an instance one, `IPIxx` for an instance-only integer (`NF`). That covers all 26 of the 107 list, `L`, `NFIN` and `NF` included. |
| B2 | Write the lower bound of `EOTACC` as `1e-10`. | Already `from[1.0e-10 : inf]` in this release. |

For a deck, the compiled model is selected by its module name, `bsimcmg_va`
(107: `bsimcmg`), and the polarity parameter is `TYPE`: 1 for n-type, -1 for
p-type (107: `DEVTYPE`, 1 and 0). The release has no `VERSION` parameter.

## macOS: OpenVAF-reloaded signature

The macOS release binaries of OpenVAF-reloaded v24.0.2mob carry
linker-only code signatures, and macOS kills the process on launch
(exit 137). Bootstrap re-signs `bin/openvaf-r` and `lib/*.dylib` ad hoc
(`codesign --force --sign -`) after verifying the tarball's SHA-256. This
changes the signature only, not the code.

## ngspice build options

ngspice 47 is built from its source release with `--enable-osdi
--with-x=no --with-readline=no --disable-openmp --disable-debug`.
OpenMP is off because Apple clang ships no `omp.h`, and it is off on
Linux too so both platforms build the same way. The sanity decks never
read a user's `~/.spiceinit`, so a compatibility mode set there (for
example `ngbehavior=hsa`) cannot change results. Where the PDK needs no
settings they run `ngspice -b -n`; where it does, its `.spiceinit` is
written to the run directory, which ngspice reads in place of the home
one.

## SKY130 (`pdks/sky130/setup.sh`)

No changes to PDK files. The library needs two ngspice settings, the same
ones the PDK's own `libs.tech/ngspice/spinit` makes: `set ngbehavior=hsa`
(HSPICE-compatible parsing for its model files) and `set ng_nomodcheck`.
Bootstrap writes them to `sky130/ngspice/spiceinit` and to a `.spiceinit` beside
`example.sp`.

## GF180MCU (`pdks/gf180mcu/setup.sh`)

The installed cards are ngspice-native BSIM4 and need no settings.

The sanity comparison in `sanity/gf180mcu/checks.py` (`bsim46_shift`) generates
one scratch card, `nfet_06v0_v46.sp`, in its temporary run directory from
`models/ngspice/sm141064.spice` at the pinned gf180mcu_fd_pr commit
`b6866b82e2bd560a29f3576c19106ff7b8b41b10`.
The 10/0.6 µm nFET selects bin `nfet_06v0.1` in the typical library.
The comparison renames that card to `nfet_06v0_v46`, sets `version=4.6`
(from 4.5), and writes the extracted card with a final newline.
This selects BSIM4v6 when ngspice reads the card and reproduces the
cross-engine current shift reported by `mithro/gf180-tcad@22ca66f`.
The SHA-256 of the generated file at this pin is
`9a60ca2691ae4f1457cfacd09cd24dbe5ed478ac78228ebe53992d815e2504a5`.
The installed model file is untouched.

## IHP SG13G2 and SG13CMOS5L (`pdks/ihp-common.sh`)

No changes to PDK files. Two differences from the PDKs' own setup:

| # | What | Reason |
|---|---|---|
| I1 | OSDI models are compiled into `<pdk>/ngspice/osdi/` with the flags of the PDK's `openvaf-compile-va.sh` (`-D__NGSPICE__`), instead of running that script. | The script writes into the PDK's tracked tree. For SG13CMOS5L that tree holds prebuilt `cap_cmom*.osdi`, which are Linux x86-64 binaries and would be overwritten (and don't load on macOS). |
| I2 | Our spiceinit loads each `.osdi` by absolute path; the PDKs' `.spiceinit` uses `$PDK_ROOT/$PDK`. | Works without setting environment variables, and from any directory. |

The mismatch example deck (`ngspice/ihp/mismatch.sp.in`) is repo-authored —
bootstrap renders it; it adapts no upstream file, so there is no upstream
diff and no `adapted.sha256` entry. It is recorded here because it carries a
cited spec condition:

| # | Change | Reason |
|---|---|---|
| I3 | The mismatch deck's drain bias is one class-independent magnitude (0.1 V, applied to both devices with the deck multiplying by the device polarity), where the LV render passed 0.05 V. | The deck cites SG13G2 process specification Attachment A.am, which states a single matching condition for every MOS device ("VDS=0.1 V; ID=2µA W/L", p. 24 of the pinned Rev. 1.2 PDF) — no LV/HV split, no reference to A.a1/A.a2. The LV deck was pairing A.am's current criterion with A.a1's 0.05 V threshold-extraction bias. The LV simulation therefore changes operating point: a behaviour change for the LV devices only (the HV ones were already at 0.1 V); the derived mismatch bounds stay the model cards' own `delvto_mm`/`factuo_mm`, and the A.a1/A.a2 threshold extraction keeps |Vds| = 0.05 V LV / 0.1 V HV. |

For SG13CMOS5L, both `ihp-sg13cmos5l/` and `ihp-sg13g2/` are fetched from
the one pinned IHP-Open-PDK dev commit, because SG13CMOS5L's MOS models
and Verilog-A are symlinks into `../ihp-sg13g2`.

## TR-1um (`pdks/tr1um/setup.sh`)

No changes. The MOSFETs are BSIM3v3 subcircuits that ngspice reads as they
are. The HSPICE/Spectre-isms it tolerates without edits are the
`* simulator lang=spectre` comment line, `.parameters`, `//` comments and a
mismatched `.ends` name. The capacitor model CSIO is not usable in ngspice:
its voltage-dependent `C ... c='...' m=m` becomes `{m}e9` with a stray space.
It is left unedited, because fixing it would mean dropping CSIO's
multiplicity.
