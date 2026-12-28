"""Reference values for the SKY130 5 V and native transistor checks (hv.py).

Source: SkyWater SKY130 PDK documentation, "Device Details" tables, from
google/skywater-pdk at 7198cf647113f56041e02abf3eb623692820c5e1, under
docs/rules/device-details/ (SHA-256 of each file):
  nfet_g5v0d10v5/nfet_g5v0d10v5-table0.rst
    02b09108883fe13be9e0e104dbdceae78e5b795dce196a528f006a89e48e60af
  pfet_g5v0d10v5/pfet_g5v0d10v5-table0.rst
    bc915d74392f60293692f93eface2a274f62cdf2046724d982b4ca91663e496c
  nfet_03v3_nvt-and-nfet_05v0_nvt/nfet_03v3_nvt-and-nfet_05v0_nvt-table0.rst
    24b94fa78cda3462d288d47cd6023b0c7fe9ab01ec099d9b7e12c521cccc1712
Each row gives model values per corner (TT, FF, SS, FS, SF) and an e-test
(EDR) NOM / MIN / MAX. The tables give only a size and a corner.

Conditions (this repo's convention; NO row states temperature or bias): 27 C,
Vs = Vb = 0, Vt from an Id-Vg sweep at |Vds| = 50 mV, Idsat at
|Vgs| = |Vds| = VDD, the analogues of the 1.8 V checks (reference.py): VDD is
5.0 V for the two g5v0d10v5 devices and nfet_05v0_nvt, 3.3 V for
nfet_03v3_nvt. Sizes are W/L in um as printed.

Vt extraction (the tables give none): linear extrapolation at the peak
transconductance, minus Vds/2 (common.vt_max_gm), as for the 1.8 V devices.
The gate sweep starts at VGSTART, below 0, so the native devices' near-zero
and negative thresholds lie inside it. pFET values are magnitudes (the source
prints them negative); native nFET values keep their sign.

Method, as reference.py: TT is checked against the EDR MIN-MAX window. The
other corners (5 V devices only) are checked relative to TT, against the
table's own model columns: Idsat as the ratio corner / TT and Vt as the shift
corner - TT, within reference.CORNER_TOL. The native devices are checked at
TT only.
"""

TEMP = 27
VDS_LIN = 0.05
VGSTART = -0.5
VSTEP = 0.005
VDD = {"nfet_g5v0d10v5": 5.0, "pfet_g5v0d10v5": 5.0, "nfet_03v3_nvt": 3.3, "nfet_05v0_nvt": 5.0}
CORNERS = ("ff", "ss", "sf", "fs")

# (row, device, W, L, quantity, EDR min, EDR max, model {corner: value})
#   quantity: vt (V) or idsat (A)
ROWS = [
    ("VTXNLH",   "nfet_g5v0d10v5", 7, 8,    "vt",    0.767,   0.856,
     dict(tt=0.811, ff=0.780, ss=0.843, fs=0.856, sf=0.767)),
    ("VTXNS50H", "nfet_g5v0d10v5", 7, 0.5,  "vt",    0.711,   0.933,
     dict(tt=0.822, ff=0.744, ss=0.899, fs=0.933, sf=0.711)),
    ("IDSNS50H", "nfet_g5v0d10v5", 7, 0.5,  "idsat", 11.1e-3, 13.1e-3,
     dict(tt=12.1e-3, ff=13.0e-3, ss=11.2e-3, fs=11.1e-3, sf=13.1e-3)),
    ("VTXPLH",   "pfet_g5v0d10v5", 7, 8,    "vt",    0.947,   1.107,
     dict(tt=1.027, ff=0.971, ss=1.083, fs=0.947, sf=1.107)),
    ("VTXPS50H", "pfet_g5v0d10v5", 7, 0.5,  "vt",    0.859,   1.049,
     dict(tt=0.956, ff=0.889, ss=1.022, fs=0.861, sf=1.050)),
    ("IDSPS50H", "pfet_g5v0d10v5", 7, 0.5,  "idsat", 6.07e-3, 7.59e-3,
     dict(tt=7.02e-3, ff=7.75e-3, ss=6.30e-3, fs=6.24e-3, sf=7.809e-3)),
    # Native devices, TT only.
    ("VTXNS50NTH",  "nfet_03v3_nvt", 10,   0.5, "vt",    -0.089,   0.031,    dict(tt=-0.029)),
    ("VTXNSN50NTH", "nfet_03v3_nvt", 0.42, 0.5, "vt",    -0.142,   0.050,    dict(tt=-0.033)),
    ("IDSNS50NTH",  "nfet_03v3_nvt", 10,   0.5, "idsat", 4.357e-3, 5.291e-3, dict(tt=4.858e-3)),
    ("VTXNLNVH",    "nfet_05v0_nvt", 10,   4,   "vt",    0.079,    0.164,    dict(tt=0.121)),
    # The source's MODEL columns of VTXNS90NVH and IDSNS90NTH are swapped: the
    # "Vt" row reads 5.855 (mA) and the "Idsat" row 0.097 (V). The EDR columns
    # are in the right rows, so the windows are used as printed; the TT values
    # here are USED AFTER REASSIGNMENT to the row whose unit they carry.
    ("VTXNS90NVH",  "nfet_05v0_nvt", 10,   0.9, "vt",    0.044,    0.150,    dict(tt=0.097)),
    ("IDSNS90NTH",  "nfet_05v0_nvt", 10,   0.9, "idsat", 5.558e-3, 6.069e-3, dict(tt=5.855e-3)),
    ("VTXNSN90NVH", "nfet_05v0_nvt", 0.42, 0.9, "vt",    -0.002,   0.152,    dict(tt=0.075)),
]

# Printed for information, never checked: the 5 V devices' TT Idsat at a width
# the table does not print (see the IDSNS50H / IDSPS50H deviations).
INFO_SIZES = [("IDSNS50H", "nfet_g5v0d10v5", 20, 0.5), ("IDSPS50H", "pfet_g5v0d10v5", 20, 0.5)]

# Table rows not compared, and why.
LEFT_OUT = [
    "VTXNN42H (0.42/20), VTXNSN50H (0.42/0.50), VTXPN42H (0.42/20), VTXPSN50H (0.42/0.50): "
    "narrow 5 V rows, outside the long / short 7 um coverage of this check",
    "VTXNLNVH (10/4.0) for nfet_03v3_nvt: no model bin (its bins are at L = 0.5, 0.6 and 0.8 um)",
    "ILKN50H, ILKPS50H, ILKN90NVH, ILKN50NVH: leakage rows, not a threshold or drive current",
    "long-channel (7/8) Idsat of the 5 V devices: not published",
]

# Where the released models disagree with the published table, keyed
# (row, device, corner): reported on every run, not counted as failures.
# Measured on the pinned tree with ngspice 47.
_WIDTH = ("published for 7/0.50, but the released model gives %s mA there (TT); at W = 20 um it gives %s mA, "
          "so the row looks like it was measured at another width (an inference: no source says so)")
_SWAP = ("table's FS/SF Idsat columns contradict its own Vt row; with FS/SF swapped it matches (%.3f), "
         "as for the 1.8 V pFET")
KNOWN_DEVIATIONS = {
    ("IDSNS50H", "nfet_g5v0d10v5", "tt"): _WIDTH % ("4.36", "12.23"),
    ("IDSPS50H", "pfet_g5v0d10v5", "tt"): _WIDTH % ("2.49", "7.14"),
    ("IDSPS50H", "pfet_g5v0d10v5", "sf"): _SWAP % (6.24 / 7.02),
    ("IDSPS50H", "pfet_g5v0d10v5", "fs"): _SWAP % (7.809 / 7.02),
    ("IDSNS50NTH", "nfet_03v3_nvt", "tt"): "the released TT model gives 5.47 mA, 3 % above the table's EDR max "
                                           "(5.291) and 13 % above its TT column (4.858)",
}
