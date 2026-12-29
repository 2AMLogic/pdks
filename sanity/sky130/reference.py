"""Reference values for the SKY130 sanity checks.

Source [SKY]: SkyWater SKY130 PDK documentation, "Device Details", sections
"1.8V NMOS FET" and "1.8V PMOS FET"
(https://skywater-pdk.readthedocs.io/en/main/rules/device-details.html),
and the 1.8 V LVT/HVT flavours of the same section, tables from
google/skywater-pdk at 7198cf647113f56041e02abf3eb623692820c5e1:
docs/rules/device-details/nfet_01v8/nfet_01v8-table0.rst,
docs/rules/device-details/pfet_01v8/pfet_01v8-table0.rst,
docs/rules/device-details/nfet_01v8_lvt/nfet_01v8_lvt-table0.rst,
docs/rules/device-details/pfet_01v8_lvt/pfet_01v8_lvt-table0.rst and
docs/rules/device-details/pfet_01v8_hvt/pfet_01v8_hvt-table0.rst.

Each row gives model values per corner and an e-test (EDR) NOM / MIN / MAX.
We check against the EDR MIN-MAX window, because the tables' own TT model
column does not match the released models exactly: our Idsat is about 5 %
(nFET) and 8 % (pFET) above it, and nfet VTXNS15's TT model value (0.645 V)
sits below its own EDR minimum (0.661 V). The deviation from the TT column
is printed for information. The tables do not state the extraction method
for VTX. We use the linear-extrapolation (max-gm) threshold at |Vds| = 50 mV
minus Vds/2: it puts 7 of the 8 Vt rows inside their EDR windows, more than
any constant-current criterion we tried (at most 6). Vt is therefore a
window check, not a value match, and the one row outside is listed in
KNOWN_DEVIATIONS below.

Conditions: TT, 27 C, VDD = 1.8 V, W/L in um as printed.
Ioff (ILK rows) is printed as "Max = <log10 A>" in the TT column; the other
columns of those rows are misaligned in the source table, so only the TT
maximum is used, as an upper bound, with Ioff measured at the source
terminal at Vgs = 0, |Vds| = VDD (the drain current at that bias is
dominated by the simulator's gmin floor).

The pfet_01v8_lvt table names its threshold rows VTC... (the others use
VTX...) and uses L = 0.35 um; it states no different extraction for VTC, so
the same max-gm definition applies. Two of its cells are evidently source
typos and are used as printed: VTCPN42L's EDR window (-1.042 .. -0.845) lies
entirely outside its own TT/NOM value (-0.630), and VTCPSN35L's EDR NOM is
-8.505 (NOM is not used here).
"""

TEMP = 27
VDD = 1.8

# name: device, W, L, quantity, EDR min, EDR max, TT model value
#   quantity: vt (V, magnitude), idsat (A), ilk (log10 A, upper bound only)
ROWS = [
    ("VTXNL",     "nfet_01v8", 7.00, 8.00, "vt",    0.515,  0.567,  0.538),
    ("VTXNN42",   "nfet_01v8", 0.42, 1.00, "vt",    0.510,  0.590,  0.550),
    ("VTXNS15",   "nfet_01v8", 7.00, 0.15, "vt",    0.661,  0.739,  0.645),
    ("VTSNSN15",  "nfet_01v8", 0.42, 0.15, "vt",    0.625,  0.852,  0.738),
    ("IDSNS15",   "nfet_01v8", 7.00, 0.15, "idsat", 3.039e-3, 3.981e-3, 3.512e-3),
    ("ILKN15",    "nfet_01v8", 7.00, 0.15, "ilk",   None,   -10.25, None),
    ("VTXPLS",    "pfet_01v8", 7.00, 8.00, "vt",    1.014,  1.086,  1.050),
    ("VTXPN42S",  "pfet_01v8", 0.42, 8.00, "vt",    0.895,  0.985,  0.941),
    ("VTXPS15S",  "pfet_01v8", 7.00, 0.15, "vt",    0.705,  0.858,  0.781),
    ("VTXPSN15S", "pfet_01v8", 0.42, 0.15, "vt",    0.554,  0.856,  0.705),
    ("IDSPS15S",  "pfet_01v8", 7.00, 0.15, "idsat", 0.917e-3, 1.777e-3, 1.347e-3),
    ("ILKP15S",   "pfet_01v8", 7.00, 0.15, "ilk",   None,   -7.58,  None),
    # nfet_01v8_lvt
    ("VTXNLL",    "nfet_01v8_lvt", 7.00, 8.00, "vt",    0.415,  0.465,  0.434),
    ("VTXNN42L",  "nfet_01v8_lvt", 0.42, 1.00, "vt",    0.440,  0.530,  0.485),
    ("VTXNS15L",  "nfet_01v8_lvt", 7.00, 0.15, "vt",    0.556,  0.666,  0.611),
    ("VTXNSN15L", "nfet_01v8_lvt", 0.42, 0.15, "vt",    0.529,  0.750,  0.640),
    ("IDSNS15L",  "nfet_01v8_lvt", 7.00, 0.15, "idsat", 3.527e-3, 4.489e-3, 4.010e-3),
    ("ILKN15L",   "nfet_01v8_lvt", 7.00, 0.15, "ilk",   None,   -9.53,  None),
    # pfet_01v8_lvt
    ("VTCPLL",    "pfet_01v8_lvt", 7.00, 8.00, "vt",    0.518,  0.785,  0.651),
    ("VTCPN42L",  "pfet_01v8_lvt", 0.42, 8.00, "vt",    0.845,  1.042,  0.630),
    ("VTCPS35L",  "pfet_01v8_lvt", 7.00, 0.35, "vt",    0.384,  0.683,  0.533),
    ("VTCPSN35L", "pfet_01v8_lvt", 0.42, 0.35, "vt",    0.316,  0.693,  0.504),
    ("IDSPS35L",  "pfet_01v8_lvt", 7.00, 0.35, "idsat", 1.00e-3, 1.44e-3, 1.22e-3),
    ("ILKP35L",   "pfet_01v8_lvt", 7.00, 0.35, "ilk",   None,   -5.14,  None),
    # pfet_01v8_hvt
    ("VTXPL",     "pfet_01v8_hvt", 7.00, 8.00, "vt",    1.067,  1.141,  1.107),
    ("VTXPN42",   "pfet_01v8_hvt", 0.42, 8.00, "vt",    0.959,  1.056,  1.013),
    ("VTXPS15",   "pfet_01v8_hvt", 7.00, 0.15, "vt",    0.814,  0.963,  0.888),
    ("VTXPSN15",  "pfet_01v8_hvt", 0.42, 0.15, "vt",    0.678,  0.951,  0.819),
    ("IDSPS15",   "pfet_01v8_hvt", 7.00, 0.15, "idsat", 0.697e-3, 1.309e-3, 1.003e-3),
    ("ILKP15",    "pfet_01v8_hvt", 7.00, 0.15, "ilk",   None,   -10.7,  None),
]
# pFET values are magnitudes; the source prints them negative.

# Corners. The same tables give model values at FF, SS, FS and SF. Because
# their TT column is already off the released models, corners are checked
# relative to TT: Idsat as the ratio corner / TT (within 3 %), Vt as the
# shift corner - TT (within 15 mV), both for the 7/0.15 devices.
# (row, device, quantity, TT, {corner: value}); pFET values are magnitudes.
CORNER_ROWS = [
    ("VTXNS15",  "nfet_01v8", "vt",    0.645,  {"ff": 0.615, "ss": 0.677, "fs": 0.603, "sf": 0.689}),
    ("IDSNS15",  "nfet_01v8", "idsat", 3.512,  {"ff": 3.945, "ss": 3.078, "fs": 3.041, "sf": 3.983}),
    ("VTXPS15S", "pfet_01v8", "vt",    0.781,  {"ff": 0.728, "ss": 0.835, "fs": 0.705, "sf": 0.858}),
    ("IDSPS15S", "pfet_01v8", "idsat", 1.347,  {"ff": 1.742, "ss": 0.952, "fs": 0.917, "sf": 1.777}),
]
CORNER_TOL = dict(idsat=0.03, vt=0.015)

# The tables' TT column matches SkyWater's continuous ("combined") models,
# which ship in the same open_pdks build (libs.tech/combined, added to
# sky130_fd_pr in be6d00ed, 2023), rather than the binned models that
# libs.tech/ngspice loads by default. The default models' Idsat is 5-8 %
# above the TT column; the continuous models' is within 0.5 %. So the TT
# Idsat rows are also checked against the continuous models, within 1 %
# (the column prints 4 significant figures). Vt is not: its extraction
# method is unstated, and neither model set matches the TT Vt column.
COMBINED_IDSAT = [("IDSNS15", "nfet_01v8", 3.512e-3), ("IDSPS15S", "pfet_01v8", 1.347e-3)]
COMBINED_TOL = 0.01

# Rows where the released models disagree with the published table itself,
# reported on every run but not counted as failures.
KNOWN_DEVIATIONS = {
    "RSNW": "the released TT card sets rnw=1700 ohm/sq ("
            "r+c/res_typical__cap_typical.spice), above the table's USL of 1350",
    "RSPW": "the released TT card sets rspwres=3816 ohm/sq, above the table's USL of 3535",
    "VTXNN42": "narrow 0.42/1 nFET: the released TT model gives about 0.60 V, "
               "above both the table's own TT model value (0.550) and its EDR "
               "max; no single Vt definition puts all eight Vt rows in their windows",
    "VTCPN42L": "narrow 0.42/8 LVT pFET: the table's EDR window (0.845 .. 1.042 V) "
                "lies entirely outside its own TT/NOM value (0.630 V), so it looks "
                "like a source typo; the released TT model gives 0.714 V, closer to "
                "the table's TT value than to the window",
    # The table's FS and SF columns contradict each other: for the nFET its
    # Idsat row makes FS the slow corner but its Vt row makes FS fast, and
    # for the pFET the reverse. The models agree with the nFET Idsat row and
    # the pFET Vt row, so the other two rows' FS/SF entries are reported here.
    ("VTXNS15", "fs"): "table's FS/SF Vt columns contradict its own Idsat row; with FS/SF swapped it matches (+0.044); skywater-pdk#450",
    ("VTXNS15", "sf"): "table's FS/SF Vt columns contradict its own Idsat row; with FS/SF swapped it matches (-0.042); skywater-pdk#450",
    ("IDSPS15S", "fs"): "table's FS/SF Idsat columns contradict its own Vt row; with FS/SF swapped it matches (1.319); skywater-pdk#450",
    ("IDSPS15S", "sf"): "table's FS/SF Idsat columns contradict its own Vt row; with FS/SF swapped it matches (0.681); skywater-pdk#450",
}


# ---------------------------------------------------------------------------
# Mismatch (Monte Carlo) and noise. Added for issue #35.
#
# What SkyWater publishes. Searched at the commit above: all 125 .rst files
# under docs/ of google/skywater-pdk 7198cf64 (the "Device Details" tables
# included) contain no Pelgrom coefficient (AVT, ABeta), no mismatch figure,
# no flicker-noise level and no thermal-noise gamma ("mismatch", "pelgrom",
# "flicker" and "noise" appear only in unrelated rows of the layer-key,
# periphery-rule and glossary pages). So there is NO published reference for
# any quantity below; every check is derived from the model files or from
# physics, and the gaps are listed in GAPS.
#
# Mismatch model (pinned tree, sky130_fd_pr 403964dc as built into open_pdks
# f6eeac7). The library corners tt_mm, ff_mm, ... (sky130.lib.spice, e.g.
# `.lib tt_mm` at line 343) set `.param mc_mm_switch=1`; the plain corners set
# it to 0. Each bin of a device's <dev>__tt.pm3.spice adds, to each of its
# mismatch-carrying parameters,
#   p = p_nom + MC_MM_SWITCH*AGAUSS(0,1,1)*(<scale>*<dev>__<p>_slope/sqrt(l*w*mult))
# with l, w in um (<scale> is p_nom for toxe, which is relative, and 1 for the
# rest). Each instance draws its own independent Gaussian per parameter. In
# sky130_fd_pr__nfet_01v8__tt.pm3.spice:
#   toxe = 4.148e-09 + ... (4.148e-09*toxe_slope/sqrt(l*w*mult))   (line 62)
#   vth0 = 0.5190093 + ... (vth0_slope/sqrt(l*w*mult))             (line 76)
#   voff = -0.1052686 + ... (voff_slope/sqrt(l*w*mult))            (line 102)
# The `.lib mc` corner (mc_pr_switch=1) is process variation, not mismatch,
# and is not used here.
# Devices carrying the switch (a `<dev>__mismatch.corner.spice` file included
# by corners/tt.spice): nfet_01v8, nfet_01v8_lvt, pfet_01v8, pfet_01v8_lvt,
# pfet_01v8_hvt, nfet_03v3_nvt, nfet_05v0_nvt, nfet_g5v0d10v5,
# pfet_g5v0d10v5. Not covered here: resistors, capacitors, BJTs.
#
# Which parameters carry mismatch differs between the five checked 1.8 V
# devices, counted over every bin of each tt.pm3.spice (2026-11-14 for the
# two standard devices, 2026-12-05 for the other three; pinned tree):
# all 180 nfet_01v8 bins carry it on {toxe, voff, vth0}; all 108 pfet_01v8
# bins carry it on {toxe, voff, vth0, nfactor}. nfactor (subthreshold-slope
# factor) is a fourth pFET term; the nFET corner file defines
# nfet_01v8__nfactor_slope = 0.0 (line 18) and no nFET bin references it.
# The pFET's voff_slope is 0.0, so for the pFET voff contributes no variance.
# The three LVT/HVT devices are not copies of their standard counterparts
# (issue #128): every bin of each references all four terms, including the
# nfactor no nfet_01v8 bin references, and which slopes are zero differs
# device by device:
#   nfet_01v8_lvt   88 bins: voff_slope (0.00, line 20) and nfactor_slope
#                   (0.0, line 19) are zero, so only toxe and vth0 vary.
#   pfet_01v8_lvt   48 bins: voff_slope (0.0, line 26) and nfactor_slope
#                   (0.0, line 25) are zero.
#   pfet_01v8_hvt  198 bins: nfactor_slope (0.0, line 18) is zero, but unlike
#                   the two other pFETs its voff_slope is 0.01 (line 20), so
#                   for it voff does vary.
# (Line numbers are those of the device's own <dev>__mismatch.corner.spice.)
#
# The four 3.3 V and 5 V devices (issue #142), read on the same pinned tree
# (2026-12-15). Their corner files define the same four terms plus two more,
# lint and wint: lint_slope and wint_slope are 0.0 in all four files
# (nfet_03v3_nvt lines 20-21, nfet_05v0_nvt lines 22-23, nfet_g5v0d10v5 and
# pfet_g5v0d10v5 lines 23-24) and no bin of any device references either, so
# they are unwired and add nothing. Counted over every bin of the file the
# tt and tt_mm corners load (the g5v0d10v5 counts are of the __tt file, see
# the probe below):
#   nfet_03v3_nvt    9 bins: all four terms, unsuffixed slopes only;
#                   nfactor_slope (0, line 19) is zero, so toxe, vth0 and
#                   voff vary.
#   nfet_05v0_nvt   11 bins: vth0, voff and nfactor unsuffixed in all 11;
#                   toxe unsuffixed in 7, toxe_slope1 (line 17) in 3 and
#                   toxe_slope2 (line 18) in 1.
#   nfet_g5v0d10v5  88 bins: vth0, voff and nfactor unsuffixed in all 88;
#                   toxe unsuffixed in 43, _slope1 (line 17) in 11, _slope2
#                   (line 18) in 23 and _slope3 (line 19) in 11. The file's
#                   own comments: slope1 "All W with L=0.5um", slope2 "All W
#                   with L=0.8um & L=0.6um" (and W=3 L=1 um, model.44),
#                   slope3 "All W with L=4.0um".
#   pfet_g5v0d10v5  88 bins: vth0, voff and nfactor unsuffixed in all 88;
#                   toxe unsuffixed in 77, _slope1 (line 17) in 7, _slope2
#                   (line 18) in 1 and _slope3 (line 19) in 3.
# vth0_slope is 0.000 in BOTH g5v0d10v5 files (nfet line 20, pfet line 20,
# "All devices"): those two devices draw no vth0 mismatch in any bin, and
# their spread is carried by toxe, voff and nfactor alone (the nFET's
# voff_slope, 0.13 V um, is nearly 20 times the 1.8 V nFET's 0.007).
#
# THE TWO nvt DEVICES ARE BINNED AT DISCRETE SIZES, unlike every other device
# here. Their bins are +-5 nm bands about tabulated (L, W) points, in
# <dev>.pm3.spice rather than <dev>__tt.pm3.spice: the corner shifts come
# from <dev>__tt.corner.spice as <dev>__<p>_diff_N parameters, which
# corners/tt.spice includes next to the mismatch file.
#   nfet_03v3_nvt  L = 0.5 um with W = 0.42, 0.7, 1.0, 4.0, 10.0 um; L = 0.6
#                  um with W = 0.42, 0.7, 1.0; L = 0.8 um with W = 0.42.
#   nfet_05v0_nvt  L = 0.9 um with W = 0.42, 0.7, 1.0, 10.0 um; L = 2.0 and
#                  4.0 um with W = 1.0, 10.0; L = 8.0 and 25.0 um with
#                  W = 1.0; L = 1.0 um with W = 0.42.
# A size off these points matches no bin and ngspice 47 stops with "Error:
# incomplete or empty netlist" (seen at 1/0.7 um for nfet_03v3_nvt and at
# 1/0.5 and 2/2 um for nfet_05v0_nvt, with and without the library's
# ng_nomodcheck). So their legal geometries are the tabulated points, and
# their shortest legal channels are 0.5 um and 0.9 um, as SkyWater's device
# pages state ("the minimum gate length for 3V operation is 0.5 um"; "The 5V
# device has minimum gate length of 0.9 um"). The g5v0d10v5 devices have the
# full grid: 8 L bins from 0.5 um by 11 W bins from 0.42 um.
#
# WHICH SLOPE VALUE APPLIES DEPENDS ON THE BIN. A corner file can define
# _slope1 and _slope2 variants beside the unsuffixed slope (pfet_01v8_lvt
# also a toxe_slope3), and a bin references exactly one variant per
# parameter. The pfet_01v8 file carries all three variants of all four of its
# mismatch terms (lines 16-18, 20-22, 23-25, 26-28); the nfet_01v8 file
# carries only one extra, vth0_slope1 (line 21), referenced by 4 of its 180
# bins. The LVT/HVT files' variants, with the number of bins referencing each:
#   nfet_01v8_lvt  toxe_slope1 (line 17) 22 of 88; vth0_slope1 (line 22, the
#                  same value as the unsuffixed one) 21 and vth0_slope2
#                  (line 23) 2.
#   pfet_01v8_lvt  toxe_slope2 (line 18) 7 and toxe_slope3 (line 19) 6 of
#                  48; vth0_slope1 (line 21) 16 and vth0_slope2 (line 22) 1.
#                  No bin references its toxe_slope1 (line 17).
#   pfet_01v8_hvt  none: all 198 bins reference the unsuffixed slopes, and
#                  no bin references the file's nfactor_slope1 and
#                  voff_slope1 (lines 19, 21).
# WHICH BIN APPLIES DEPENDS ON HOW THE SIZE IS WRITTEN. MISMATCH_AREAS uses
# W/L = 1/0.5 um, exactly a bin edge in L and in W for all five devices, and
# at an edge the mismatch deck's instances do not bind the bin a probe with
# literal sizes reports. The deck writes its sizes as parameters
# (w={wdev} l={ldev} mult={mdev}). For such an instance ngspice 47 keeps
# every bin of the subcircuit -- its expander prunes the bins to the one
# containing l and w only when the instance line states them as numbers
# (src/frontend/inpcom.c; subckt.c, doit) -- and leaves the choice to
# INPgetModBin (src/spicelib/parser/inpgmod.c), which treats a size within
# 1e-9 m of an edge as on it and takes the last-defined of the matching
# bins. So a parameter-valued size on an edge binds the bin BELOW it in L
# and in W, the same size written as a literal (w=1 l=0.5) the bin at or
# above it, and off an edge both bind the bin that contains the size.
# Verified on the pinned tree (2026-12-05) two ways. (1) `op` + `showmod` in
# a deck whose instance line is copied from the rendered mismatch deck,
# printing the bound bin's vth0/lvth0:
#   nfet_01v8      lvth0 -1.99009e-08 -> model.69, l[2.5e-07, 5e-07]
#     w[8.4e-07, 1e-06] (nfet_01v8__tt.pm3.spice line 18738), which
#     references the UNSUFFIXED toxe / vth0 / voff (lines 18761, 18775,
#     18801).
#   pfet_01v8      lvth0 5.35374e-09 -> model.78, l[2.5e-07, 5e-07]
#     w[8.4e-07, 1e-06] (pfet_01v8__tt.pm3.spice line 21718; model.69
#     beside it in W, line 19216, has the same parameter values to 12
#     significant digits, so showmod cannot tell the two apart): the
#     _slope1 variants, toxe line 21770, vth0 line 21778, voff line 21823,
#     nfactor line 21825.
#   nfet_01v8_lvt  lvth0 -3.12334e-08 -> model.61, l[2.5e-07, 5e-07]
#     w[8.4e-07, 1e-06] (nfet_01v8_lvt__tt.pm3.spice line 17053; model.53
#     beside it in W, line 14821, has the same parameter values), which
#     references the UNSUFFIXED toxe / vth0 / voff / nfactor (lines 17105,
#     17113, 17159, 17161).
#   pfet_01v8_lvt  lvth0 -7.2226e-08 -> model.39, l[3.5e-07, 5e-07]
#     w[5.5e-07, 1e-06] (pfet_01v8_lvt__tt.pm3.spice line 10876): vth0 line
#     10936 is the _slope1 VARIANT and toxe line 10928 the _slope3 one;
#     voff line 10981 and nfactor line 10983 are unsuffixed.
#   pfet_01v8_hvt  lvth0 1.23793e-09 -> model.87, l[2.5e-07, 5e-07]
#     w[9.4e-07, 1e-06] (pfet_01v8_hvt__tt.pm3.spice line 23705; model.78
#     and model.69 beside it in W have the same parameter values), which
#     references the UNSUFFIXED toxe / vth0 / voff / nfactor (lines 23728,
#     23742, 23768, 23770).
# (2) The slopes those bins apply, measured: the same rendered decks with
# `showmod` after each sample's dc print every instance's own perturbed vth0
# and toxe, and over 60 samples x 4 instances at 1/0.5 um sigma*sqrt(W*L)
# came to (the sampling error of each is about 5 %):
#   nfet_01v8      3.54 mV um, 0.325 %um   (unsuffixed 3.356, 0.344)
#   pfet_01v8      7.46 mV um, 0.704 %um   (_slope1 7.356, 0.644; not the
#                  unsuffixed 5.856, 0.444)
#   nfet_01v8_lvt  5.55 mV um, 0.373 %um   (unsuffixed 5.456, 0.344)
#   pfet_01v8_lvt  9.85 mV um, 2.44 %um    (_slope1 9.789, _slope3 23.89;
#                  not toxe_slope2 16.89 nor the unsuffixed 3.689)
#   pfet_01v8_hvt  5.14 mV um, 0.514 %um   (unsuffixed 5.50, 5.00)
# A probe written with literal sizes (w=1 l=0.5) reports instead the bins at
# the edge: nfet_01v8 model.59 (vth0 0.587006, lvth0 -3.69211e-09, line
# 16065) and pfet_01v8 model.68 (vth0 -1.04411, lvth0 3.42349e-08, line
# 18938). That was the 2026-11-14 reading; for nfet_01v8 the values are the
# same (model.69 applies the same unsuffixed slopes), but model.68 applies
# the pfet_01v8 unsuffixed slopes, 5.856 and 0.444, which understate the
# vth0 and toxe the deck applies by 20 % and 31 %. The pfet_01v8 entry below
# therefore carries model.78's _slope1 values (issue #132), as the other
# four entries carry their own bound bins'. A change of
# MISMATCH_AREAS' W or L, of the deck's instance line or of the ngspice pin
# must re-run probe (1) with the deck's own instance line.
#
# Both probes for the four 3.3 V / 5 V devices, at the sizes MISMATCH_AREAS
# gives them (2026-12-15).
# (1) With the deck's instance line:
#   nfet_03v3_nvt  W/L 1/0.5 -> model.1, l[4.95e-07, 5.05e-07]
#     w[9.95e-07, 1.005e-06] (nfet_03v3_nvt.pm3.spice line 312; toxe line 364,
#     vth0 372, voff 417, nfactor 419, all unsuffixed); vth0 -0.0160577. The
#     size is a tabulated point, not an edge: written as a literal it binds
#     the same bin.
#   nfet_05v0_nvt  W/L 1/0.9 -> model.7, l[8.95e-07, 9.05e-07]
#     w[9.95e-07, 1.005e-06] (nfet_05v0_nvt.pm3.spice line 1982; toxe line
#     2034 is the _slope1 VARIANT, vth0 2042, voff 2087 and nfactor 2089
#     unsuffixed); vth0 0.037746. Same bin as a literal.
#   nfet_g5v0d10v5 W/L 1/0.5 -> model.71, l[5e-07, 6e-07] w[7.5e-07, 1e-06]
#     (nfet_g5v0d10v5__tt.pm3.spice line 19772; toxe line 19824 is the
#     _slope1 variant, vth0 19832, voff 19877 and nfactor 19879 unsuffixed);
#     vth0 0.918523. 0.5 um is the lowest L edge (one L bin matches) and
#     1.0 um a W edge, so the parameter-valued size binds the bin below it
#     in W.
#   pfet_g5v0d10v5 W/L 1/0.5 -> model.71, the same window
#     (pfet_g5v0d10v5__tt.pm3.spice line 19772; toxe 19824 _slope1, vth0
#     19832, voff 19877, nfactor 19879 unsuffixed); vth0 -0.278991.
# For the g5v0d10v5 devices a LITERAL w=1 l=0.5 binds model.71 as well,
# unlike the 1.8 V devices above. Each also has a second file,
# <dev>.pm3.spice (49 bins, reached through all.spice), that defines the
# same subcircuit: it has no [0.5, 0.6] x [0.75, 1.0] bin and does not carry
# the vth0 the probe printed, so the bins the deck applies are the __tt
# file's.
# (2) The slopes those bins apply, `showmod` on every instance after each
# sample's `op`, 30 samples x 4 instances (sampling error about 6 %); the
# cited slope in brackets:
#   nfet_03v3_nvt   vth0 5.79 mV um [6],   toxe 0.406 %um [0.45], voff
#                   7.16 mV um [6.5], nfactor 0 [0]
#   nfet_05v0_nvt   vth0 1.15 mV um [1.2], toxe 1.206 %um [_slope1 1.205,
#                   not the unsuffixed 0.105], voff 3.26 mV um [3.5],
#                   nfactor 0.0203 um [0.02]
#   nfet_g5v0d10v5  vth0 0 [0], toxe 1.93 %um [_slope1 2.05, not the
#                   unsuffixed 0.80], voff 121 mV um [130], nfactor 0.126
#                   um [0.12]
#   pfet_g5v0d10v5  vth0 0 [0], toxe 1.88 %um [_slope1 2.00, not the
#                   unsuffixed 1.20], voff 8.40 mV um [9], nfactor 0.0210
#                   um [0.02]
MISMATCH_SLOPES = {
    # device: {parameter: slope as the bound bin applies it}, with the line of
    # the .param in that device's own <dev>__mismatch.corner.spice.
    "nfet_01v8": {
        "toxe": 3.443e-3,      # relative, um; nfet_01v8__mismatch.corner.spice line 16
        "voff": 0.007,         # V um; same file line 19
        "vth0": 3.356e-3,      # V um; same file line 20
    },
    # The deck's bin applies the _slope1 variants (above): these are their lines.
    "pfet_01v8": {
        "toxe": 6.443e-3,      # relative, um; pfet_01v8__mismatch.corner.spice line 17
        "nfactor": 0.1,        # um (nfactor is dimensionless); same file line 21
        "voff": 0.0,           # V um; same file line 24 -- zero, so no variance
        "vth0": 7.356e-3,      # V um; same file line 27
    },
    "nfet_01v8_lvt": {
        "toxe": 3.443e-3,      # relative, um; nfet_01v8_lvt__mismatch.corner.spice line 16
        "nfactor": 0.0,        # um (nfactor is dimensionless); same file line 19 -- zero, so no variance
        "voff": 0.0,           # V um; same file line 20 -- zero, so no variance
        "vth0": 5.456e-3,      # V um; same file line 21
    },
    "pfet_01v8_lvt": {
        # toxe and vth0 are the _slope3 and _slope1 variants because those are what the bound
        # bin (model.39) applies; the file's unsuffixed toxe_slope (line 16) and vth0_slope
        # (line 20) are other bins'.
        "toxe": 2.389e-2,      # relative, um; pfet_01v8_lvt__mismatch.corner.spice line 19
        "vth0": 9.789e-3,      # V um; same file line 21
        "nfactor": 0.0,        # um (nfactor is dimensionless); same file line 25 -- zero, so no variance
        "voff": 0.0,           # V um; same file line 26 -- zero, so no variance
    },
    "pfet_01v8_hvt": {
        "toxe": 5.00e-3,       # relative, um; pfet_01v8_hvt__mismatch.corner.spice line 16
        "vth0": 5.50e-3,       # V um; same file line 17
        "nfactor": 0.0,        # um (nfactor is dimensionless); same file line 18 -- zero, so no variance
        "voff": 0.01,          # V um; same file line 20
    },
    # The 3.3 V and 5 V devices (issue #142), each at its shortest legal channel.
    "nfet_03v3_nvt": {
        "toxe": 4.5e-3,        # relative, um; nfet_03v3_nvt__mismatch.corner.spice line 16
        "vth0": 6.0e-3,        # V um; same file line 17
        "voff": 6.5e-3,        # V um; same file line 18
        "nfactor": 0.0,        # um (nfactor is dimensionless); same file line 19 -- zero, so no variance
    },
    # The deck's bin (model.7) applies the _slope1 variant: that is this line.
    "nfet_05v0_nvt": {
        "toxe": 1.205e-2,      # relative, um; nfet_05v0_nvt__mismatch.corner.spice line 17
        "vth0": 1.2e-3,        # V um; same file line 19
        "voff": 3.5e-3,        # V um; same file line 20
        "nfactor": 0.02,       # um (nfactor is dimensionless); same file line 21
    },
    # The deck's bin (model.71) applies the _slope1 variant: that is this line.
    "nfet_g5v0d10v5": {
        "toxe": 2.05e-2,       # relative, um; nfet_g5v0d10v5__mismatch.corner.spice line 17
        "vth0": 0.0,           # V um; same file line 20 -- zero in every bin of the device, so no vth0 variance
        "voff": 0.13,          # V um; same file line 21
        "nfactor": 0.12,       # um (nfactor is dimensionless); same file line 22
    },
    # The deck's bin (model.71) applies the _slope1 variant: that is this line.
    "pfet_g5v0d10v5": {
        "toxe": 2.00e-2,       # relative, um; pfet_g5v0d10v5__mismatch.corner.spice line 17
        "vth0": 0.0,           # V um; same file line 20 (0.00e-2) -- zero in every bin of the device, so no vth0 variance
        "voff": 9.0e-3,        # V um; same file line 21
        "nfactor": 0.02,       # um (nfactor is dimensionless); same file line 22
    },
}
# The two standard 1.8 V devices, the three LVT/HVT ones on the same rail,
# and the four 3.3 V / 5 V devices: every device that carries the switch.
MISMATCH_DEVS = ("nfet_01v8", "pfet_01v8", "nfet_01v8_lvt", "pfet_01v8_lvt", "pfet_01v8_hvt",
                 "nfet_03v3_nvt", "nfet_05v0_nvt", "nfet_g5v0d10v5", "pfet_g5v0d10v5")
MISMATCH_LABEL = {"nfet_01v8": "1.8 V nFET", "pfet_01v8": "1.8 V pFET",
                  "nfet_01v8_lvt": "1.8 V LVT nFET", "pfet_01v8_lvt": "1.8 V LVT pFET",
                  "pfet_01v8_hvt": "1.8 V HVT pFET",
                  "nfet_03v3_nvt": "3.3 V native nFET", "nfet_05v0_nvt": "5 V native nFET",
                  "nfet_g5v0d10v5": "5 V nFET", "pfet_g5v0d10v5": "5 V pFET"}
MISMATCH_AREAS = {   # (W, L um, mult, seed) per device; seeds differ so the
                     # devices are independent sample sets. 1/0.5 um is a bin of every device but
                      # nfet_05v0_nvt, whose shortest channel is 0.9 um (the probes above).
    "nfet_01v8": [(1.0, 0.5, 1, 11), (1.0, 0.5, 4, 12), (1.0, 0.5, 16, 13)],
    "pfet_01v8": [(1.0, 0.5, 1, 21), (1.0, 0.5, 4, 22), (1.0, 0.5, 16, 23)],
    "nfet_01v8_lvt": [(1.0, 0.5, 1, 31), (1.0, 0.5, 4, 32), (1.0, 0.5, 16, 33)],
    "pfet_01v8_lvt": [(1.0, 0.5, 1, 41), (1.0, 0.5, 4, 42), (1.0, 0.5, 16, 43)],
    "pfet_01v8_hvt": [(1.0, 0.5, 1, 51), (1.0, 0.5, 4, 52), (1.0, 0.5, 16, 53)],
    # The 3.3 V / 5 V devices at their shortest legal channel, each a
    # tabulated bin of its device (above); the g5v0d10v5 devices share the
    # 1.8 V devices' 1/0.5 um.
    "nfet_03v3_nvt": [(1.0, 0.5, 1, 61), (1.0, 0.5, 4, 62), (1.0, 0.5, 16, 63)],
    "nfet_05v0_nvt": [(1.0, 0.9, 1, 71), (1.0, 0.9, 4, 72), (1.0, 0.9, 16, 73)],
    "nfet_g5v0d10v5": [(1.0, 0.5, 1, 81), (1.0, 0.5, 4, 82), (1.0, 0.5, 16, 83)],
    "pfet_g5v0d10v5": [(1.0, 0.5, 1, 91), (1.0, 0.5, 4, 92), (1.0, 0.5, 16, 93)],
}
# Area is scaled with mult at fixed W/L: the model divides every mismatch term
# by sqrt(l*w*mult) and uses mult nowhere else (the device line,
# nfet_01v8__tt.pm3.spice line 38, has no m=, and neither do the LVT/HVT
# device lines nor the 3.3 V / 5 V devices': nfet_03v3_nvt.pm3.spice line 33,
# nfet_05v0_nvt.pm3.spice line 35, nfet_g5v0d10v5__tt.pm3.spice line 33 and
# pfet_g5v0d10v5__tt.pm3.spice line 33), so the nominal device, its bias and
# its model bin are the
# same at every area. Scaling W and L instead changes bin, and with it the
# nominal parameters that turn the model's vth0/toxe spreads into the
# extracted Vt and beta spreads, so the extracted sigma*sqrt(WL) is not
# constant across bins (seen: 4/2 um gives AVT(Vt) 6.6 against 4.7 mV um at
# 1/0.5).
MISMATCH_N = 100        # pairs per area; 2N single devices
# The checks draw the pairs and the single devices in two decks
# (mismatch_pairs.sp.in, mismatch_devices.sp.in); this is added to a row's seed
# for the second, so the two do not repeat each other's draws. The pairs of all
# devices share a deck per run and are seeded by the first device's rows.
MISMATCH_SEED_DEVICES = 1000
# The devices whose single-device deck also runs under tt (switch off), one
# process each: an ordinary 1.8 V device, an LVT pFET and one with vth0_slope 0.
MISMATCH_OFF_SINGLES = ("nfet_01v8", "pfet_01v8_lvt", "nfet_g5v0d10v5")
# Deck bias and sweep (ngspice/sky130/mismatch.sp.in), in device terms
# (positive = on for either polarity), signed by the deck's POL as
# sanity/decks/mos_iv.sp does: gate sweep 0 .. the device's MISMATCH_VDD in
# MISMATCH_VSTEP, single-device extraction at |Vds| = MISMATCH_VDS.
# The gate sweep ends at the device's own rail: 1.8 V for the five 1.8 V
# devices, 3.3 V for nfet_03v3_nvt and 5 V for the three 5 V devices, each
# inside the Vgs range its "Device Details" page states (0 .. 3.3 V,
# 0 .. 5.5 V, 0 .. 5.5 V and 0 .. -5.5 V). Peak gm falls inside the sweep for
# all four, at Vg 0.17, 0.25, 1.10 and 1.13 V (`op` + a dc at corner tt,
# 2026-12-15).
MISMATCH_VDD = {d: VDD for d in MISMATCH_DEVS}
MISMATCH_VDD.update({"nfet_03v3_nvt": 3.3, "nfet_05v0_nvt": 5.0, "nfet_g5v0d10v5": 5.0, "pfet_g5v0d10v5": 5.0})
MISMATCH_VDS = 0.05
MISMATCH_VSTEP = 0.002
# Positive controls. A deck wired for the wrong polarity, or biased off, both
# measures nothing and reports zero spread -- which would satisfy the
# mc_mm_switch=0 check and the area-scaling checks vacuously. Two bounds that
# only a live, correctly biased deck can meet:
#   sigma(dVgs) floor: at equal current dVgs = (Vt1 - Vt2) + the pair's beta
#     mismatch referred to the gate, independent contributions, so
#     sigma(dVgs)^2 >= 2*sigma(Vt)^2 and sigma(Vt)*sqrt(WL) is itself bounded
#     below by vth0_slope (above). Hence sigma(dVgs)*sqrt(WL) >=
#     sqrt(2)*vth0_slope, with the same 3-sampling-error allowance. Zero fails.
#     Where vth0_slope is 0 (both g5v0d10v5 devices) that floor is 0 and a
#     dead deck would pass it, so there the bound is MISMATCH_LIVE instead
#     (below): the device's toxe, voff and nfactor slopes are all nonzero,
#     so a live deck reads far above it and only a dead one reads the deck's
#     numerical floor.
#   mean Vt: a polarity error shows up as a Vt of the wrong sign or a
#     nonsensical magnitude long before it shows up in a sigma. The mismatch
#     decks' geometries have NO e-test window of their own, so this is a
#     derived bound, not a published one: the full span of that device's
#     published Vt windows (magnitudes; nfet_01v8 0.510 .. 0.852 V,
#     pfet_01v8 0.554 .. 1.086 V, nfet_01v8_lvt 0.415 .. 0.750 V,
#     pfet_01v8_lvt 0.316 .. 1.042 V, pfet_01v8_hvt 0.678 .. 1.141 V, and
#     VT_ROWS below for the 3.3 V / 5 V devices: nfet_03v3_nvt -0.142 ..
#     0.164 V, nfet_05v0_nvt -0.002 .. 0.164 V, nfet_g5v0d10v5 0.625 .. 0.937 V,
#     pfet_g5v0d10v5 0.695 .. 1.107 V), widened by VT_SANITY_MARGIN either
#     side to cover a geometry those windows do not cover. It is deliberately
#     loose: its job is to catch a broken deck, not to grade the model.
VT_SANITY_MARGIN = 0.25   # V
# The liveness floor. With the switch off (corner tt, N = 100, 2026-12-15) a
# deck reads AVT(dVgs) below 3e-20 mV um, but AVT(Vt) up to 2.4e-4 mV um at
# mult 16 (pfet_01v8_hvt; 1.6e-4 for the 5 V devices): the cancellation
# residual of the deck's sums of squares at |Vt| near 1 V, not spread. So
# "above 0" is not enough, and the bound is 0.1 mV um: 400x above that
# floor and at least 90x below the live AVT(Vt) of either g5v0d10v5 device
# (11.1 and 9.2 mV um at N = 100).
MISMATCH_LIVE = 0.1       # mV um; the floor where vth0_slope is 0: a dead deck reads below it
# The 3.3 V / 5 V devices' Vt windows, from the "Device Details" tables at
# the same commit. Only their span enters VT_SANITY; the rows are not
# checked against the models here (hv.py does that, from
# hv_reference.py).
#   nfet_03v3_nvt and nfet_05v0_nvt share docs/rules/device-details/
#   nfet_03v3_nvt-and-nfet_05v0_nvt/nfet_03v3_nvt-and-nfet_05v0_nvt-table0.rst
#   (SHA-256 24b94fa78cda3462d288d47cd6023b0c7fe9ab01ec099d9b7e12c521cccc1712):
#   its L = 0.5 rows are the 3.3 V device's and its L = 0.9 rows the 5 V
#   device's. Its one long-channel row, 10/4.0 um, is legal for both, which
#   SkyWater says "differ in the minimum gate length and the VDS
#   requirements" only, so it is counted for both. The VTXNS90NVH and
#   IDSNS90NTH rows carry each other's MODEL columns in the source (a Vt of
#   5.855 V, an Idsat of 0.097 mA); their EDR columns, the only ones used,
#   agree with the row names.
#   nfet_g5v0d10v5: docs/rules/device-details/nfet_g5v0d10v5/nfet_g5v0d10v5-table0.rst
#   (SHA-256 02b09108883fe13be9e0e104dbdceae78e5b795dce196a528f006a89e48e60af)
#   pfet_g5v0d10v5: docs/rules/device-details/pfet_g5v0d10v5/pfet_g5v0d10v5-table0.rst
#   (SHA-256 bc915d74392f60293692f93eface2a274f62cdf2046724d982b4ca91663e496c)
# name: row, device, W, L (um), EDR min, EDR max (magnitudes)
VT_ROWS = [
    ("VTXNLNVH",    "nfet_03v3_nvt", 10.00, 4.00, 0.079, 0.164),
    ("VTXNS50NTH",  "nfet_03v3_nvt", 10.00, 0.50, -0.089, 0.031),
    ("VTXNSN50NTH", "nfet_03v3_nvt", 0.42, 0.50, -0.142, 0.050),
    ("VTXNLNVH",    "nfet_05v0_nvt", 10.00, 4.00, 0.079, 0.164),   # the same row, legal for both devices
    ("VTXNS90NVH",  "nfet_05v0_nvt", 10.00, 0.90, 0.044, 0.150),
    ("VTXNSN90NVH", "nfet_05v0_nvt", 0.42, 0.90, -0.002, 0.152),
    ("VTXNLH",      "nfet_g5v0d10v5", 7.00, 8.00, 0.767, 0.856),
    ("VTXNN42H",    "nfet_g5v0d10v5", 0.42, 20.00, 0.743, 0.883),
    ("VTXNS50H",    "nfet_g5v0d10v5", 7.00, 0.50, 0.711, 0.933),
    ("VTXNSN50H",   "nfet_g5v0d10v5", 0.42, 0.50, 0.625, 0.937),
    ("VTXPLH",      "pfet_g5v0d10v5", 7.00, 8.00, 0.947, 1.107),
    ("VTXPN42H",    "pfet_g5v0d10v5", 0.42, 20.00, 0.87, 1.00),
    ("VTXPS50H",    "pfet_g5v0d10v5", 7.00, 0.50, 0.859, 1.049),
    ("VTXPSN50H",   "pfet_g5v0d10v5", 0.42, 0.50, 0.695, 0.967),
]
_VT_WINDOWS = ([(r[1], r[5], r[6]) for r in ROWS if r[4] == "vt"]      # the 1.8 V devices' checked rows
               + [(r[1], r[4], r[5]) for r in VT_ROWS])
VT_SANITY = {d: (min(lo for dev, lo, hi in _VT_WINDOWS if dev == d) - VT_SANITY_MARGIN,
                 max(hi for dev, lo, hi in _VT_WINDOWS if dev == d) + VT_SANITY_MARGIN)
             for d in MISMATCH_DEVS}
# Bias: Id = 20 uA * W/L per device (the same at every area, and the same for
# every device); single-device extraction at Vds = 50 mV. The pFET being the
# weaker device, the same current puts its diode-connected pair at a higher
# overdrive than the nFET's (|Vgs| about 1.70 V against 1.07 V at 1/0.5 um,
# both inside the 1.8 V rail), so more of its sigma(dVgs) is beta mismatch and
# less is Vt mismatch. The LVT devices take less overdrive still (0.93 V for
# the nFET, 1.21 V for the pFET) and the HVT pFET more (1.80 V, inside the
# rail by 5 mV; `op` at corner tt, 2026-12-05). The 3.3 V / 5 V devices take
# less overdrive than their rails allow: |Vgs| 0.29 V for the 3.3 V native
# nFET at 1/0.5 um, 0.55 V for the 5 V native nFET at 1/0.9 um, 1.15 V for
# the 5 V nFET and 1.88 V for the 5 V pFET at 1/0.5 um (`op` at corner tt,
# 2026-12-15). That shifts no check: the area
# scaling is a statement about sqrt(area), and Vt and beta are extracted from
# the separate single-device sweep at peak gm, not at the diode bias.
# Extraction definitions (the same ones the deck prints):
#   sigma(dVgs): std of Vgs1 - Vgs2 of two diode-connected devices at equal
#     current, the input-referred offset of a pair at equal drain currents.
#   Vt: linear-extrapolation threshold at the peak of gm = dId/dVg,
#     Vgs - Id/gm - Vds/2, the same definition as the Vt rows above (the
#     deck uses a 10 mV gate grid and the derivative ngspice interpolates).
#   beta = gm,peak / Vds; sigma(beta)/beta = std(gm,peak)/mean(gm,peak).
# The area-invariance checks (sigma * sqrt(WL) equal at every area, which is
# the Pelgrom area scaling) allow 3 sampling errors of a standard deviation on
# the deviation of one area from the mean of the three: common.mc_tol.
# sigma(Vt) floor: Vt moves with vth0 one-for-one, and the device's other
# mismatch terms add independent variance on top (nfet_01v8: toxe and voff;
# pfet_01v8: toxe and nfactor; nfet_01v8_lvt and pfet_01v8_lvt: toxe only;
# pfet_01v8_hvt: toxe and voff; nfet_03v3_nvt: toxe and voff; nfet_05v0_nvt:
# toxe, voff and nfactor; every other slope being 0), so
# sigma(Vt)*sqrt(WL) cannot be below that device's vth0 slope in
# MISMATCH_SLOPES (a bound, with the same 3-error allowance). The two
# g5v0d10v5 devices have no vth0 term (toxe, voff and nfactor only), so for
# them the bound is MISMATCH_LIVE.

# Thermal and flicker noise of the two standard 1.8 V devices, added for
# issues #35 (nFET) and #139 (pFET): 7/8 um (long channel) at |Vd| = 0.9 V in
# saturation, the nFET at Vg 1.2 V (Id 44 uA) and the pFET at 1.71 V (12.7 uA);
# ngspice .noise, 27 C. The model is BSIM4 with fnoimod = 1 and tnoimod = 1 in
# every bin of both devices. The noise parameters of the FIRST bin of each
# device's own <dev>__tt.pm3.spice (the pinned tree; every bin of the device
# has the same values, 180 nFET and 108 pFET bins counted 2026-12-15):
#                 nfet_01v8              pfet_01v8
#   fnoimod       1        (line 57)     1        (line 67)
#   tnoimod       1        (58)          1        (68)
#   ef            0.84     (211)         1.0      (227)
#   noia          2.5e42   (212)         1.5e42   (222)
#   noib, noic    0        (213, 214)    0        (223, 224)
#   em            4.1e7    (215)         4.1e7    (225)
#   kf            0        (219)         0        (228)
#   lintnoi      -1.0e-7   (217)        -2.0e-7   (73)
#   rnoia         0.94     (222)         0.69     (79)
#   rnoib         0.26     (223)         0.34     (80)
#   tnoia         1.5e7    (220)         25.0e6   (81)
#   tnoib         9.9e6    (221)         0        (82)
#   ntnoi         1.0      (216)         1.0      (229)
# Both TT cards set level=54, version=4.5. In the ngspice 47 source pinned
# in tools/versions.lock, src/spicelib/parser/inpdomod.c:297-300 selects
# BSIM4v5. The line numbers below refer to src/spicelib/devices/bsim4v5/b4v5noi.c.
# Flicker (fnoimod = 1): both terms of the ".1overf" source scale as f^-ef
# (lines 55-72 and 351-367), so the measured slope is -ef. The level (noia,
# em, lintnoi) has no published value and is information.
# Thermal (tnoimod = 1): lines 167-172 and 323-332 give the channel ".id"
# source in terms of the intrinsic operating point, with D = BSIM4v5IdovVds
# (Id/Vdseff in saturation) and EsatL = 2*vsat*Leff/ueff:
#   S_id = 4kT * [(B*(gm + gmbs) + gds)^2 - T^2*(gm + gmbs + gds)^2] / D
#   B = rnoia * (1 + tnoia * Leff * (Vgsteff/EsatL)^2)
#   T = rnoib * (1 + tnoib * Leff * (Vgsteff/EsatL)^2)
# At Vds = 0, gm and gmbs vanish. Dividing S_id by 4kT*gds leaves
# (1 - T^2)*gds/D. For these biases T is close to rnoib and gds/D is about
# 0.98. Lines 183-199 separately divide the series conductance G by
# (1 + T^2*G/D) when evaluating ".rs" (or ".rd" for negative intrinsic Vds).
# In saturation, gamma = S_id/(4kT*gm) is approximately
# (rnoia^2 - rnoib^2)*(1 + gmbs/gm)^2*Vdseff*gm/Id. Checked against the simulator
# (2026-12-15): with the card altered by altermod the expression returns the
# measured S_id to five digits (rnoia/rnoib = 1/0, 0/0, 0.94/0 and 0.5/0.1 on
# the nFET, 1/0, 0/0 and 0.69/0 on the pFET, tnoia = tnoib = 0), and with the
# cards as shipped, (Vgsteff/EsatL)^2 from the cards' own mobility and vsat
# (mobmod = 0: 3.0e-4 for the nFET, 7e-6 for the pFET) returns S_id within
# 1e-4: gamma 2.05 and 0.890 against the measured 2.049 and 0.890. The Leff
# terms raise the nFET's gamma by 7 % (1.91 without them) and the pFET's by
# 0.4 %. Which is a deviation and which is not is the card's choice of rnoia,
# not the simulator's: NOISE_KNOWN.
NOISE_DEVS = ("nfet_01v8", "pfet_01v8")
NOISE_TAG = {"nfet_01v8": "nFET", "pfet_01v8": "pFET"}
NOISE_CARD = {    # the cited values, as the report prints them
    "nfet_01v8": dict(ef=0.84, rnoia=0.94, rnoib=0.26),
    "pfet_01v8": dict(ef=1.0, rnoia=0.69, rnoib=0.34),
}
FLICKER_SLOPE_TOL = 0.01      # the term is exactly f^-ef; allowance is numerical
# Thermal noise as 4kT*gamma*gm. Long-channel theory (van der Ziel; Tsividis,
# "Operation and Modeling of the MOS Transistor"): gamma = 2/3 in strong
# inversion saturation, rising to 1 as Vds -> 0. A long-channel device
# (7/8 um) is expected inside that range.
GAMMA_LONG = (2.0 / 3.0, 1.0)
# Nyquist: a conductor in equilibrium has channel noise current 4kT*gds. With
# the drain at 0 V the ratio S_id / (4kT*gds0) is exactly 1; 2 % allows for
# the 1 mV finite-difference gds0.
NYQUIST = (0.98, 1.02)
# Bias in device terms (positive = on for either polarity), the deck signing
# it with POL as the mismatch deck does: the gate 0.66 V above the device's
# own 7/8 um threshold, so both devices are checked at one inversion level.
# That is the nFET's existing 1.2 V, 0.662 V above its table's TT Vt 0.538 V
# (VTXNL); the pFET's is 1.71 V, the same overdrive above its 1.050 V
# (VTXPLS). 7/0.15 um at the same gate is information only.
NOISE_BIAS = {
    "nfet_01v8": dict(W=7, L=8, VG=1.2, VD=0.9),
    "pfet_01v8": dict(W=7, L=8, VG=1.71, VD=0.9),
}
NOISE_BIAS_SHORT = {   # information only
    "nfet_01v8": dict(W=7, L=0.15, VG=1.2, VD=0.9),
    "pfet_01v8": dict(W=7, L=0.15, VG=1.71, VD=0.9),
}

# Noise-parameter scan of every *.pm3.spice in the extracted sky130_fd_pr
# (corner variants ff/fs/sf/ss/leak/tt_leak excluded; they repeat the
# parameter set): 50 files, 1308 MOS models. None has noia = 0. Models
# lacking a parameter that the nFET/pFET bins carry (so the model falls back
# to the BSIM4 default for it):
NOISE_SCAN_FILES = 50
NOISE_SCAN_MODELS = 1308
NOISE_ABSENT = {
    "sky130_fd_pr__nfet_g5v0d16v0.pm3.spice": (5, ("ntnoi",)),
    "sky130_fd_pr__pfet_g5v0d16v0.pm3.spice": (2, ("ntnoi", "tnoia")),
    "sky130_fd_pr__special_nfet_latch.pm3.spice": (1, ("ntnoi", "tnoia")),
    "sky130_fd_pr__special_nfet_pass.pm3.spice": (1, ("ntnoi", "tnoia")),
    "sky130_fd_pr__special_nfet_pass_flash.pm3.spice": (2, ("ntnoi", "tnoia")),
    "sky130_fd_pr__special_nfet_pass_lvt.pm3.spice": (1, ("ntnoi",)),
    "sky130_fd_pr__special_pfet_latch.pm3.spice": (2, ("ntnoi", "tnoia", "noia (1 of the 2)")),
}
NOISE_ABSENT_MODELS = 14
# kf is 0 in every model that has it, noib and noic are 0 in most; with
# fnoimod=1 these are not what sets the flicker level (nFET flicker is
# nonzero with kf = 0).

# Known deviations of the noise model from the references above, keyed by
# (device, quantity), with the card parameters that set each one (above).
NOISE_KNOWN = {
    ("nfet_01v8", "gamma"): "the released nfet_01v8 gives gamma about 2.05 at 7/8 um (1.21 at 7/0.15), "
                            "2 to 3 times the long-channel 2/3 .. 1; the excess is the card's own "
                            "thermal noise term (BSIM4 tnoimod=1): with rnoia = 0.94 and rnoib = 0.26 "
                            "(nfet_01v8__tt.pm3.spice lines 222-223) its expression returns 2.05 here, "
                            "1.91 without the tnoia term",
    ("nfet_01v8", "nyquist"): "BSIM4v5 subtracts the theta-squared term from channel .id (b4v5noi.c:323-332). "
                              "At Vds = 0 the ratio to 4kT*gds is about (1 - 0.26^2) * 0.98 = 0.91 "
                              "(rnoib = 0.26, nfet_01v8__tt.pm3.spice line 223)",
    ("pfet_01v8", "nyquist"): "BSIM4v5 subtracts the theta-squared term from channel .id (b4v5noi.c:323-332). "
                              "At Vds = 0 the ratio to 4kT*gds is about (1 - 0.34^2) * 0.98 = 0.87 "
                              "(rnoib = 0.34, pfet_01v8__tt.pm3.spice line 80)",
}
# The pFET's long-channel gamma (0.89) is inside GAMMA_LONG and is a check:
# its card carries the smaller rnoia = 0.69 (line 79), where the nFET's 0.94
# puts 0.816 * (1 + gmbs/gm)^2 * Vdseff * gm/Id above the range.

# BSIM4 code version of the pinned MOS cards (issue #192). Every *.spice
# file in libs.ref/sky130_fd_pr/spice (including all 104 *.pm3.spice files
# and the MOS card in cap_vpp_11p3x11p8_l1m1m2m3m4_shieldm5_nhv__base.model.spice)
# and SkyWater's continuous models (libs.tech/combined/continuous/models_fet,
# 22 files; the library
# COMBINED_IDSAT runs from) are read card by card for level and version:
# 6115 and 373 MOS cards, counted 2026-12-21. Every card declares level 54
# but the six BSIM3 latch and pass cards; pfet_g5v0d16v0 prints the same
# numbers as 5.400000e+1 and 4.500000e+0. The version is 4.5 on 6108 binned
# and 372 continuous cards and 4.62 on the one pfet_20v0 card of each set;
# the latch and pass cards are level 49, version 3.2. ngspice 47 picks the
# implementation from these as it reads the card (src/spicelib/parser/
# inpdomod.c:297-309: 4.0 .. 4.5 -> BSIM4v5, 4.6 -> BSIM4v6 (so 4.62 too),
# 4.7 -> BSIM4v7, 4.8 or none -> BSIM4; level 49 version 3.2 -> BSIM3v32,
# line 280). `showmod` heads each card's block with the device it runs as
# and prints the version below it. The checks read every card for the two
# fields and ask showmod for one instance per implementation and library
# (MOS_VERSION_PROBE); the choice is bound when the card is read, and
# `altermod` cannot change it. A card with no version would run as BSIM4
# (v8) after a warning; none of these does. Not scanned: the SONOS flash
# library (`libs.tech/{ngspice,combined}/sonos_*`, `sky130_fd_bs_flash`:
# BSIM3, level 49, version 3.2), which no sanity deck loads.
# (level, version): (cards, device ngspice runs it as), including corner variants.
MOS_VERSIONS = {
    (54, 4.5):  (6108, "BSIM4v5"),
    (54, 4.62): (1, "BSIM4v6"),     # pfet_20v0__subcircuit.pm3.spice
    (49, 3.2):  (6, "BSIM3v32"),
}
# Files whose MOS cards declare a level/version other than (54, 4.5).
MOS_VERSION_FILES = {
    "sky130_fd_pr__pfet_20v0__subcircuit.pm3.spice": {(54, 4.62)},
    "sky130_fd_pr__special_nfet_latch.pm3.spice": {(49, 3.2)},
    "sky130_fd_pr__special_nfet_pass.pm3.spice": {(49, 3.2)},
    "sky130_fd_pr__special_nfet_pass_flash.pm3.spice": {(49, 3.2)},
    "sky130_fd_pr__special_pfet_latch.pm3.spice": {(49, 3.2)},
}
MOS_VERSIONS_COMBINED = {(54, 4.5): (372, "BSIM4v5"), (54, 4.62): (1, "BSIM4v6")}  # the 4.62 card: models_fet/sky130_fd_pr__pfet_20v0.spice
# Continuous cards with a level/version other than (54, 4.5), by model name.
MOS_VERSION_COMBINED_CARDS = {"sky130_fd_pr__pfet_20v0_base.0": (54, 4.62)}
# What showmod is asked, under each library: (device, instance parameters,
# device ngspice runs it as, version). The binned nine are MISMATCH_DEVS
# at their first MISMATCH_AREAS size; the 20 V
# pFET takes its subcircuit's defaults; the two latch devices take a size
# inside their single bins (0.21 x 0.15 and 0.14 x 0.15 um; the pass devices
# are read, not simulated); the two continuous 1.8 V devices are
# COMBINED_IDSAT at 7/0.15 um. The continuous 20 V pFET uses 100/0.5 um
# with nf=1, inside its bin.
MOS_VERSION_PROBE = {
    "binned": [(dev, "w=%g l=%g" % MISMATCH_AREAS[dev][0][:2], "BSIM4v5", 4.5) for dev in MISMATCH_DEVS] + [
        ("pfet_20v0", "", "BSIM4v6", 4.62),
        ("special_nfet_latch", "w=0.21 l=0.15", "BSIM3v32", 3.2),
        ("special_pfet_latch", "w=0.14 l=0.15", "BSIM3v32", 3.2),
    ],
    "combined": [
        ("nfet_01v8", "w=7 l=0.15", "BSIM4v5", 4.5),
        ("pfet_01v8", "w=7 l=0.15", "BSIM4v5", 4.5),
        ("pfet_20v0", "w=100 l=0.5 nf=1", "BSIM4v6", 4.62),
    ],
}

# Quantities for which no value could be found or derived; listed, not estimated.
GAPS = [
    "Pelgrom coefficients AVT, ABeta: SkyWater publishes none (only the model's own slopes, used above as a floor and as information)",
    "flicker-noise level of the 1.8 V nFET and pFET: no published value; the model's level is printed as information only",
    "published thermal-noise gamma: none; only the long-channel theory range is used",
    "resistors: RSDNW (deep N-well; no resistor model found); WN, WP, WGPUC15 (electrical "
    "linewidths, not a resistance); RP0P69NONLIN (the voltages defining it are not published); "
    "res_xhigh_po (no e-test limits published)",
    "mismatch of resistors, capacitors and BJTs; mismatch of the other devices "
    "(checked here: every device that carries the switch, nfet_01v8, pfet_01v8, "
    "nfet_01v8_lvt, pfet_01v8_lvt, pfet_01v8_hvt, nfet_03v3_nvt, nfet_05v0_nvt, "
    "nfet_g5v0d10v5 and pfet_g5v0d10v5); noise of every device but nfet_01v8 and pfet_01v8",
    "noise of the models in NOISE_ABSENT: parameters absent, BSIM4 defaults apply",
]


# ---------------------------------------------------------------------------
# Interconnect (pdks/sky130/interconnect.csv, installed as
# <prefix>/sky130/ngspice/interconnect.csv)
#
# Sources, all from google/skywater-pdk at 7198cf647113f56041e02abf3eb623692820c5e1
# (docs published at skywater-pdk.readthedocs.io); SHA-256 of each file is in
# pdks/sky130/README.md:
#
# [SKYR]   docs/rules/periphery-rules.rst: the periphery design rules. Width
#          and spacing of li1, met1-met5 (rules li.1/li.3, m1.1/m1.2, m2.1/
#          m2.2, m3.1/m3.2, m4.1/m4.2, m5.1/m5.2) and the cut size and spacing of
#          mcon, via, via2, via3, via4 (ct.1/ct.2, via.1a/via.2, via2.1a/via2.2,
#          via3.1/via3.2, via4.1/via4.2).
# [SKYRES] docs/rules/rcx/resistance-values.tsv: "Resistances", the RCX
#          sheet resistance in mohms/sq for local interconnect and Metal1-5.
#          The same table prints contact and via values under the same unit
#          label with no per-cut definition, so they are NOT used (gap).
# [SKYC]   docs/rules/rcx/capacitance-parallel.tsv, capacitance-fringe-upward.tsv
#          and capacitance-fringe-downward.tsv: interlayer parallel-plate
#          (aF/um2) and fringe (aF/um) capacitance. They are layer-to-layer
#          only: there is no capacitance to the substrate, so the isolated and
#          minimum-pitch capacitance per length stay gaps.
# Layer thickness appears only in a figure (docs/_static/metal_stack.svg) and
# is a gap. Nothing below is estimated or fitted.
#
# Definitions: pitch = width + spacing (derived). The CSV prints sheet
# resistance in ohm/sq (table value in mohms/sq / 1000) and widths in nm
# (rule value in um x 1000).
#
# Layer: (width, spacing) in nm, [SKYR].
METALS = {"li1": (170, 170), "met1": (140, 140), "met2": (140, 140),
          "met3": (300, 300), "met4": (300, 300), "met5": (1600, 1600)}
# Cut layer: (width, spacing) in nm, [SKYR].
CUTS = {"mcon": (170, 190), "via": (150, 170), "via2": (200, 200), "via3": (200, 200), "via4": (800, 800)}
# Sheet resistance in ohm/sq, [SKYRES] (mohms/sq: 12800, 125, 125, 47, 47, 29).
RSHEET = {"li1": 12.8, "met1": 0.125, "met2": 0.125, "met3": 0.047, "met4": 0.047, "met5": 0.029}
GAP_QUANTITIES = ("thickness", "rsheet_tcr", "c_iso_per_um", "c_pitch_per_um")  # per metal
GAP_CUT_QUANTITIES = ("r_via",)
# [SKYC] matrices, keyed (lower layer, upper layer). Strings, as printed.
CAP_AREA = {
    ("li1", "met1"): 114.1970,
    ("li1", "met2"): 37.5647,
    ("li1", "met3"): 20.7915,
    ("li1", "met4"): 11.6705,
    ("li1", "met5"): 8.0265,
    ("met1", "met2"): 133.8610,
    ("met1", "met3"): 34.5350,
    ("met1", "met4"): 15.0275,
    ("met1", "met5"): 9.4789,
    ("met2", "met3"): 86.1861,
    ("met2", "met4"): 20.3321,
    ("met2", "met5"): 11.3410,
    ("met3", "met4"): 84.0346,
    ("met3", "met5"): 19.6269,
    ("met4", "met5"): 68.3252,
}
# aF/um, fringe towards the upper layer.
CAP_FRINGE_UP = {
    ("li1", "met1"): 34.7,
    ("li1", "met2"): 21.739,
    ("li1", "met3"): 15.078,
    ("li1", "met4"): 10.141,
    ("li1", "met5"): 7.6366,
    ("met1", "met2"): 48.193,
    ("met1", "met3"): 26.676,
    ("met1", "met4"): 16.421,
    ("met1", "met5"): 12.017,
    ("met2", "met3"): 44.432,
    ("met2", "met4"): 22.332,
    ("met2", "met5"): 15.693,
    ("met3", "met4"): 42.643,
    ("met3", "met5"): 27.836,
    ("met4", "met5"): 46.976,
}
# aF/um, keyed (upper layer, lower layer).
CAP_FRINGE_DOWN = {
    ("met1", "li1"): 59.496,
    ("met2", "li1"): 46.277,
    ("met2", "met1"): 67.045,
    ("met3", "li1"): 46.708,
    ("met3", "met1"): 54.814,
    ("met3", "met2"): 69.846,
    ("met4", "li1"): 39.709,
    ("met4", "met1"): 42.563,
    ("met4", "met2"): 46.382,
    ("met4", "met3"): 70.522,
    ("met5", "li1"): 41.147,
    ("met5", "met1"): 43.188,
    ("met5", "met2"): 45.592,
    ("met5", "met3"): 54.152,
    ("met5", "met4"): 82.819,
}

# Wire-ladder check (derived: it tests our include against the closed form,
# not a published number). The deck drives an ideal step through RS into a
# wire of N pi segments loaded by CL. The simulated value is the first
# moment of the step response, integral of (vin - vout) dt, and the closed
# form is the Elmore delay
#     RS (C + CL) + R (C / 2 + CL),   R = RSH L / W,   C = CPL L.
# RSH and W are the met1 sheet resistance and minimum width from the table
# (published). CPL is a TEST INPUT chosen so the wire dominates; SKY130
# publishes no capacitance per length to the substrate (a gap above).
ELMORE = dict(l="5m", cpl="0.2n", rs="1k", cl="1f", tstop="50n")
ELMORE_L, ELMORE_CPL = 5e-3, 0.2e-9
ELMORE_RS, ELMORE_CL = 1e3, 1e-15
ELMORE_LAYER = "met1"
ELMORE_SEGMENTS = (1, 4, 64)
# Tolerance: trapezoidal integral on a 2 ps step over 50 ns (about 10 time
# constants, a 5 mm wire so that it dominates the 1 ps input edge); 1e-3 leaves margin
# for a different ngspice build (measured error ~1e-5 for the ASAP7 deck).
ELMORE_TOL = 1e-3


# ---------------------------------------------------------------------------
# Resistors. Added for issue #230.
#
# Sources, google/skywater-pdk at 7198cf647113f56041e02abf3eb623692820c5e1:
# [SKYRH] docs/rules/device-details/res_high/res_high-table0.rst: P+ precision
#         poly e-test NOM / LSL / USL, END-TO-END resistance in ohm, by width
#         and number of squares.
# [SKYRG] docs/rules/device-details/res_generic/res_generic-table0.rst: e-test
#         NOM / LSL / USL, SHEET resistance in ohm/sq.
# docs/rules/device-details.rst ("P+ poly precision resistors") defines the
# length as measured between the front ends of the slot licons and gives the
# model's operating range, |V(r0)-V(r1)| 0 to 5 V.
#
# The publication gives NO e-test bias, temperature, bulk connection or
# generic-resistor geometry. The values below are CHOSEN, not published:
#   temperature 30 C: the tnom / tref of the model cards;
#   bias 10 mV: small-signal. The precision models are voltage dependent, most
#     at short lengths (0.35 um, 1 square: about 1234 ohm at 10 mV and 977 ohm
#     at 1.7 V), so these windows hold at this bias only;
#   low end of the resistor and the substrate at 0 V (bulk of the p+ diffusion
#     resistors: see RES_SHEET).
# Corners: the published limits are compared with `tt`. `ll` and `hh` (low and
# high resistance with the TT MOS models) are only checked for direction.
RES_TEMP = 30
RES_V = 0.01
RES_CORNERS = ("ll", "tt", "hh")

# Precision rows: (table width in um, model suffix, {squares: (NOM, LSL, USL) ohm}).
# The model called 2p85 carries the table's 2.83 um rows (device-details.rst
# lists "2.85 (2p83)"). Length = squares x table width.
RES_PRECISION = [
    (0.35, "0p35", {1: (964.2, 593.5, 1335), 2: (1326, 944.1, 1708), 4: (2054, 1624, 2484),
                    20: (7888, 6691, 9086)}),
    (0.69, "0p69", {0.5: (575.3, 366.8, 783.8), 1: (738, 528, 948.1), 2: (1075, 846.2, 1303),
                    4: (1754, 1458, 2050), 20: (7201, 6095, 8307)}),
    (1.41, "1p41", {0.5: (428.9, 312.1, 545.6), 1: (585.9, 463.8, 708), 2: (908.5, 760.4, 1057),
                    4: (1558, 1332, 1784), 20: (6764, 5774, 7754)}),
    (2.83, "2p85", {0.5: (296.8, 232.2, 361.3), 1: (457.1, 381.5, 532.8), 2: (780.9, 669.9, 891.9),
                    4: (1430, 1233, 1627), 20: (6626, 5683, 7568)}),
    (5.73, "5p73", {0.5: (236.1, 195.4, 276.7), 1: (395.3, 339, 451.7), 2: (718.2, 620.9, 815.6),
                    4: (1366, 1180, 1553), 20: (6556, 5636, 7475)}),
]

# Sheet-resistance extraction (CHOSEN): a drawn W x L = 100 x 1000 um resistor,
# Rsh = R x W / L from the DRAWN sizes. Primitive instance sizes are in um
# (all.spice: .option scale=1.0u). The cards' width corrections (dw: ngspice
# uses W - 2 dw) are at most 0.09 um, 0.09 % of 100 um, so none is removed.
# res_iso_pw computes r = rspwres (l + dl)/w itself, l and w plain numbers in
# um: it keeps its default w = 2.65, and dl = 0.52 um is 0.05 % of l.
# The diffusion wrappers carry junction diodes to the bulk. Current is read at
# a terminal whose diodes are at 0 V: n+ has bulk 0 V and is read at the 0 V
# end; p+ has bulk at the driven end's potential, from a separate source, and
# is read at the driven end.
RES_W, RES_L, RES_PW_W = 100.0, 1000.0, 2.65
# (row, model without the sky130_fd_pr__ prefix, NOM, LSL, USL ohm/sq,
#  form): "nd"/"pd" 3-terminal diffusion wrappers, "pw" the isolated P-well
# subcircuit, "poly" the 2-terminal wrapper, "card" a bare R with the .model
# (the library ships no wrapper).
RES_SHEET = [
    ("RSN", "res_generic_nd", 120, 108, 132, "nd"),
    ("RSNH", "res_generic_nd__hv", 114, 102, 126, "nd"),
    ("RSP", "res_generic_pd", 197, 166, 228, "pd"),
    ("RSPH", "res_generic_pd__hv", 191, 160, 228, "pd"),
    ("RSNW", "res_generic_nw", 950, 550, 1350, "card"),
    ("RSPW", "res_iso_pw", 3050, 2565, 3535, "pw"),
    ("RSGPVDP", "res_generic_po", 48.2, 42.2, 55.8, "poly"),
    ("RSLI", "res_generic_l1", 12.8, 9.2, 17.0, "card"),
    ("RSM1", "res_generic_m1", 0.125, 0.105, 0.145, "card"),
    ("RSM2", "res_generic_m2", 0.125, 0.105, 0.145, "card"),
    ("RSM3", "res_generic_m3", 0.047, 0.038, 0.056, "card"),
    ("RSM4", "res_generic_m4", 0.047, 0.038, 0.056, "card"),
    ("RSM5", "res_generic_m5", 0.0285, 0.0212, 0.0358, "card"),
]
# A known deviation never fails, so the two deviating rows are also held to the
# TT card value they report (rnw, rspwres), within RES_CARD_TOL.
RES_DEVIATING_CARD = {"RSNW": 1700.0, "RSPW": 3816.0}
RES_CARD_TOL = 2e-3
# Geometry-unit control (derived): a 1 um wide met5 resistor must show the
# card's width correction, m5_dw = -0.09 um, so its apparent Rsh is
# W/(W - 0.09) times the card's, against the 100 um one. If sizes were no
# longer read in um the correction would vanish and the ratio would be 1.
RES_UNIT_W, RES_UNIT_L, RES_M5_DW = 1.0, 10.0, 0.09
RES_UNIT_TOL = 1e-3
