"""Reference values for the SKY130 16 V, 20 V and ESD transistor checks
(power_esd.py).

Source: SkyWater SKY130 PDK documentation, "Device Details", from
google/skywater-pdk at 7198cf647113f56041e02abf3eb623692820c5e1, under
docs/rules/device-details/<dir>/. SHA-256 of each file read,
<dir>-table0.rst (the values) then index.rst (model names and valid
operating range):
  nfet_20v0
    1c392032265b721b2a1c552cf933aa19aa55c899a095bfced0d6358c8a0c79d3
    8c711761ebae9dee939592a594ca105e29d9c93a9e377e473ab52e5a3a801d8a
  nfet_20v0_iso
    1a050c138b737fe3f20b59d0a18716b19b7b37c63ca02747d1cb045c4e329cc0
    f91d94b9a727709cadadcb91481657521720e43c6567cfc1cbd1f9f30ed24c67
  nfet_20v0_nvt
    3eaaab59cca08b3422f6b71979563457a6d94a16c3680445f750bf9c1f293b41
    d4400085dca8435aea4d97ab6d17788dac155b5fc8a3b444eda62360a72c094f
  nfet_20v0_zvt
    4aeaef6ede088453c4b76cbcfb48b068955a2070c0749d0b5185bbcffa12ef9e
    6484bed8b2fa2646a951bab235773649bfb70b0abff62f57613405b02965b2bb
  pfet_20v0
    2a3106217c382c8855e825d7afc7548245a436754b2bfd120ebf1fad7879f4a5
    f76c71c27843cdb7bb05342dd3aec4ed109e905d5864461f5892be02c4a5fd97
  nfet_g11v0d16v0
    947520e67413d99db87bfc3829165070b02fa7f6e071e95ccc3932d17dda5b6b
    72353d508ed60549bf9bd518a2fb062b51a3a6f1d2df62d0a7de44177e3d314d
  pfet_g5v0d16v0
    222b04bf05b4bf494caf245b3b6d3f8940ddcf9832ac2362f2e22c5a7ff21a51
    05bc7241bf3f3541ac8834d5085d6d4d238f94be80ead3319df6a5310acc44f3
  esd_nfet
    4cbd50dda051d3b9d51080a434f9e7f46bfb72ce36adc78eb4a471fe3f31f48e
    bf3d15435a51a00235ee8122a7b80c7b11c6b6e56a4e1d727145aaebfc9d4486
The models are sky130_fd_pr 403964dc and the library
libs.tech/ngspice/sky130.lib.spice of open_pdks f6eeac7.

The tables state no temperature, bias, sizing convention or extraction.
Each choice below was made where the released TT model reproduces the
table's own TT and EDR NOM numbers (ngspice 47); the index files bound the
valid range (20 V: Vds to 22 V, Vgs to 5.5 V; 16 V: Vds to 11 V nFET and
10 V pFET with the gate on).

Temperature 30 C, the subcircuits' reference (t=30, temper - 30 terms).
  nfet_20v0 ID5 / IDL / IDS come out at 1.528 / 0.3326 / 13.34 mA, the
  printed EDR NOM to all four digits (27 C gives 13.46 mA for IDS).

20 V sizing: "2* 30/1.0" (30/5.5) is one instance with m=2. The subcircuit
  sets its own width (29.41 or 30 um) and drift geometry, so w and l are not
  passed. m=2 gives the NOM currents above and m=1 gives half of them.

Bias, Vs = Vb = 0 (the pin `sub` of nfet_20v0_iso too), |Vg| and |Vd|:
  vt    Vd 0.1 V; linear extrapolation at peak gm, minus Vds/2
        (common.vt_max_gm). nfet_20v0 gives 0.8231 (NOM 0.8231), the zero-VT
        device -0.1224 (NOM -0.1224).
  idl   Vg 5 V, Vd 0.1 V          idl0  Vg 0, Vd 0.1 V
  id5   Vg 5 V, Vd 0.5 V          id50  Vg 0, Vd 0.5 V
  ids   Vg 5 V, Vd VSAT           ids0  Vg 0, Vd VSAT
        VSAT: 20 V for the 20 V devices, 10 V for both 16 V devices (the
        pFET index allows no more with the gate on; the nFET TT current at
        10 V is 9.010 mA against 9.012). The ESD devices use Vg = Vd = their
        rail, 5 V and 1.8 V (IDSNESDLVS: 9.953 mA against 9.954).
  ron   0.5 V / Id(Vg 5 V, Vd 0.5 V). Every RDS row satisfies this: NOM
        327.2 ohm = 0.5 V / 1.528 mA (NOM ID5), and for 16 V, which prints
        no ID5 row, the simulated TT value matches the printed one to 0.1 %.

16 V and ESD sizes are W/L in um as printed, with one exception: the
pfet_g5v0d16v0 "20/2.2" rows are simulated at L = 2.16. No installed bin
holds L = 2.2 (the long bin is 2.15 to 2.17 um, and ngspice stops with no
valid model), while L = 2.16 gives the row's TT Idsat (1.902 mA) and Vt
(1.098 V) exactly.

pFET values are magnitudes (the source prints them negative); nFET values
keep their sign. EDR limits are used as an interval whichever column holds
the lower end (VTXNZVT1 prints them reversed).

Method, as hv.py: TT is checked against the EDR MIN-MAX window. The other
corners are checked relative to TT against the table's model columns:
currents and Ron as the ratio corner / TT, Vt as the shift corner - TT,
within reference.CORNER_TOL. SWAPPED_*, AT_EDR_LIMIT and AT_COLUMN below add checks of each
deviation's explanation.
"""

TEMP = 30
VSTEP = 0.01
VG_SWEEP = (-0.6, 2.5)
VDS_LIN, VDS_MID, VDS_VT = 0.1, 0.5, 0.1
CORNERS = ("ff", "ss", "sf", "fs")

# key: (model, instance parameters, polarity, gate-on |Vg|, VSAT)
DEVICES = {
    "nfet_20v0": ("nfet_20v0", "m=2", 1, 5.0, 20.0),
    "nfet_20v0_iso": ("nfet_20v0_iso", "m=2", 1, 5.0, 20.0),
    "nfet_20v0_nvt": ("nfet_20v0_nvt", "m=2", 1, 5.0, 20.0),
    "nfet_20v0_zvt": ("nfet_20v0_zvt", "m=2", 1, 5.0, 20.0),
    "pfet_20v0": ("pfet_20v0", "m=2", -1, 5.0, 20.0),
    "nfet_g5v0d16v0 20/0.7": ("nfet_g5v0d16v0", "w=20 l=0.7", 1, 5.0, 10.0),
    "nfet_g5v0d16v0 20/2.2": ("nfet_g5v0d16v0", "w=20 l=2.2", 1, 5.0, 10.0),
    "pfet_g5v0d16v0 20/0.66": ("pfet_g5v0d16v0", "w=20 l=0.66", -1, 5.0, 10.0),
    "pfet_g5v0d16v0 20/2.2": ("pfet_g5v0d16v0", "w=20 l=2.16", -1, 5.0, 10.0),
    "esd_nfet_g5v0d10v5": ("esd_nfet_g5v0d10v5", "w=21.5 l=0.55", 1, 5.0, 5.0),
    "esd_nfet_01v8": ("esd_nfet_01v8", "w=20.35 l=0.165", 1, 1.8, 1.8),
}
# Subcircuits with a fifth pin, tied to 0 V.
FIVE_PIN = ("nfet_20v0_iso",)

# (row, device key, quantity, (EDR min, EDR max), model {corner: value})
#   units as printed: V, mA, ohm
ROWS = [
    # nfet_20v0
    ("VTXN20VHV1", "nfet_20v0", "vt", (0.6432, 1.004), dict(tt=0.823, ff=0.643, ss=1.004, fs=1.004, sf=0.643)),
    ("ID5N20VHV1", "nfet_20v0", "id5", (0.8892, 2.556), dict(tt=1.537, ff=2.579, ss=0.892, fs=0.892, sf=2.579)),
    ("IDLN20VHV1", "nfet_20v0", "idl", (0.1903, 0.5709), dict(tt=0.335, ff=0.577, ss=0.191, fs=0.191, sf=0.577)),
    ("IDSN20VHV1", "nfet_20v0", "ids", (9.335, 17.34), dict(tt=13.35, ff=17.34, ss=9.34, fs=9.34, sf=17.34)),
    ("RDSN20VHV1", "nfet_20v0", "ron", (195.6, 562.3), dict(tt=327.2, ff=195.6, ss=562.3, fs=562.3, sf=195.6)),
    # nfet_20v0_iso
    ("VTXN20VHVISO1", "nfet_20v0_iso", "vt", (0.6372, 0.9981), dict(tt=0.817, ff=0.637, ss=0.998, fs=0.998, sf=0.637)),
    ("ID5N20VHVISO1", "nfet_20v0_iso", "id5", (0.8033, 2.526), dict(tt=1.506, ff=2.550, ss=0.806, fs=0.806, sf=2.550)),
    ("IDLN20VHVISO1", "nfet_20v0_iso", "idl", (0.1732, 0.5718), dict(tt=0.336, ff=0.578, ss=0.174, fs=0.174, sf=0.578)),
    ("IDSN20VHVISO1", "nfet_20v0_iso", "ids", (11.32, 19.32), dict(tt=15.33, ff=19.34, ss=11.32, fs=11.32, sf=19.34)),
    ("RDSP20VHVISO1", "nfet_20v0_iso", "ron", (197.9, 622.4), dict(tt=333.7, ff=197.9, ss=622.4, fs=622.4, sf=197.9)),
    # nfet_20v0_nvt
    ("VTXN20VHV1L", "nfet_20v0_nvt", "vt", (0.0676, 0.4276), dict(tt=0.246, ff=0.068, ss=0.428, fs=0.428, sf=0.068)),
    ("ID5N20VHV1L", "nfet_20v0_nvt", "id5", (1.082, 2.18), dict(tt=1.621, ff=2.197, ss=1.086, fs=1.086, sf=2.197)),
    ("IDLN20VHV1L", "nfet_20v0_nvt", "idl", (0.246, 0.4872), dict(tt=0.366, ff=0.492, ss=0.247, fs=0.247, sf=0.492)),
    ("IDSN20VHV1L", "nfet_20v0_nvt", "ids", (10.1, 18.8), dict(tt=14.44, ff=18.8, ss=10.1, fs=10.1, sf=18.8)),
    ("RDSP20VHV1L", "nfet_20v0_nvt", "ron", (229.4, 462), dict(tt=310.2, ff=229.3, ss=462.0, fs=462.0, sf=229.3)),
    # nfet_20v0_zvt
    ("VTXNZVT1", "nfet_20v0_zvt", "vt", (-0.0228, -0.2228), dict(tt=-0.03, ff=-0.025, ss=-0.024, fs=-0.024, sf=-0.025)),
    ("ID5N0ZVT1", "nfet_20v0_zvt", "id50", (0.00354, 0.1695), dict(tt=0.0279, ff=0.1698, ss=0.0035, fs=0.0035, sf=0.1698)),
    ("ID5NZVT1", "nfet_20v0_zvt", "id5", (0.8477, 1.84), dict(tt=1.376, ff=1.854, ss=0.850, fs=0.850, sf=1.854)),
    ("IDLN0ZVT1", "nfet_20v0_zvt", "idl0", (0.00202, 0.0688), dict(tt=0.0134, ff=0.0689, ss=0.0020, fs=0.0020, sf=0.0689)),
    ("IDLNZVT1", "nfet_20v0_zvt", "idl", (0.18, 0.3777), dict(tt=0.284, ff=0.381, ss=0.181, fs=0.181, sf=0.381)),
    ("IDSN0ZVT1", "nfet_20v0_zvt", "ids0", (0.00447, 0.2104), dict(tt=0.0336, ff=0.2108, ss=0.0044, fs=0.0044, sf=0.2108)),
    ("IDSNZVT1", "nfet_20v0_zvt", "ids", (8.366, 17.38), dict(tt=12.85, ff=17.50, ss=8.35, fs=8.35, sf=17.50)),
    ("RDSNZVT1", "nfet_20v0_zvt", "ron", (271.7, 589.8), dict(tt=365.2, ff=271.7, ss=589.8, fs=589.8, sf=271.7)),
    # pfet_20v0
    ("VTXP20VHV1", "pfet_20v0", "vt", (-1.243, -0.843), dict(tt=-1.043, ff=-0.843, ss=-1.243, fs=-1.243, sf=-0.843)),
    ("ID5P20VHV1", "pfet_20v0", "id5", (0.7691, 1.805), dict(tt=1.292, ff=1.818, ss=0.772, fs=0.772, sf=1.818)),
    ("IDLP20VHV1", "pfet_20v0", "idl", (0.156, 0.364), dict(tt=0.261, ff=0.367, ss=0.157, fs=0.157, sf=0.367)),
    ("IDSP20VHV1", "pfet_20v0", "ids", (6.94, 16.2), dict(tt=11.67, ff=16.31, ss=6.97, fs=6.97, sf=16.31)),
    ("RDSP20VHV1", "pfet_20v0", "ron", (277.0, 650.1), dict(tt=388.9, ff=277.0, ss=650.1, fs=650.1, sf=277.0)),
    # nfet_g11v0d16v0
    ("VTXNVHV20P00P7D", "nfet_g5v0d16v0 20/0.7", "vt", (0.5612, 0.9234), dict(tt=0.743, ff=0.616, ss=0.87, fs=0.924, sf=0.562)),
    ("VTXNVHV20P02P2D", "nfet_g5v0d16v0 20/2.2", "vt", (0.6150, 0.9191), dict(tt=0.767, ff=0.661, ss=0.874, fs=0.919, sf=0.615)),
    ("IDSNVHV20P00P7D", "nfet_g5v0d16v0 20/0.7", "ids", (6.430, 11.51), dict(tt=9.012, ff=11.337, ss=6.68, fs=11.542, sf=6.477)),
    ("IDSNVHV20P02P2D", "nfet_g5v0d16v0 20/2.2", "ids", (3.232, 5.656), dict(tt=4.444, ff=5.56, ss=3.329, fs=5.657, sf=3.232)),
    ("RDSNVHV20P00P7D", "nfet_g5v0d16v0 20/0.7", "ron", (270.3, 828.2), dict(tt=457.3, ff=266.1, ss=819.4, fs=826.4, sf=269.6)),
    ("RDSNVHV20P02P2D", "nfet_g5v0d16v0 20/2.2", "ron", (499.3, 1099.0), dict(tt=702.8, ff=499.7, ss=1087.8, fs=1097.7, sf=498.7)),
    # pfet_g5v0d16v0
    ("VTXPVHV20P00P66", "pfet_g5v0d16v0 20/0.66", "vt", (-1.24, -0.98), dict(tt=-1.105, ff=-1.015, ss=-1.196, fs=-0.975, sf=-1.235)),
    ("VTXPVHV20P02P20", "pfet_g5v0d16v0 20/2.2", "vt", (-1.23, -0.97), dict(tt=-1.098, ff=-1.006, ss=-1.189, fs=-0.967, sf=-1.229)),
    ("IDSPVHV20P00P66", "pfet_g5v0d16v0 20/0.66", "ids", (3.505, 6.393), dict(tt=4.912, ff=6.258, ss=3.593, fs=6.393, sf=3.505)),
    ("IDSPVHV20P02P20", "pfet_g5v0d16v0 20/2.2", "ids", (1.343, 2.448), dict(tt=1.902, ff=2.403, ss=1.392, fs=2.448, sf=1.343)),
    ("RDSPVHV20P00P66", "pfet_g5v0d16v0 20/0.66", "ron", (482.9, 1279), dict(tt=754.8, ff=483.1, ss=1269.0, fs=1274.7, sf=481.6)),
    ("RDSPVHV20P02P20", "pfet_g5v0d16v0 20/2.2", "ron", (1016, 2167), dict(tt=1407, ff=1021, ss=2128, fs=2163, sf=1015)),
    # esd_nfet
    ("IDSNESDHVS55", "esd_nfet_g5v0d10v5", "ids", (10.57, 12.35), dict(tt=12.172, ff=13.073, ss=11.277, fs=13.144, sf=11.207)),
    ("VTXNESDHVS55", "esd_nfet_g5v0d10v5", "vt", (0.752, 0.871), dict(tt=0.817, ff=0.776, ss=0.858, fs=0.876, sf=0.758)),
    ("IDSNESDLVS", "esd_nfet_01v8", "ids", (7.216, 9.075), dict(tt=9.954, ff=11.027, ss=8.877, fs=11.055, sf=8.84)),
    ("VTXNESDLVS", "esd_nfet_01v8", "vt", (0.5706, 0.7125), dict(tt=0.669, ff=0.621, ss=0.715, fs=0.737, sf=0.599)),
]

# Table rows not compared, and why.
LEFT_OUT = [
    "VTBN20VHV1, VTBN20VHVISO1, VTBN20VHV1L, VTBNZVT1, VTBP20VHV1: body-biased Vt, and no table or index "
    "states Vbs (the valid range is 0 to 2 V in magnitude)",
    "BVN20VHV1, BVN20VHVISO1, BVN20VHV1L, BVNZVT1, BVP20VHV1: drain breakdown, no model column and no "
    "stated current criterion",
    "IBB20N20VHV1, IBB20N20VHVISO1, IBB20N20VHV1L, IBBNZVT1: body current, no model column and no stated bias",
    "RSPON20VHV1, RSPOP20VHVISO1, RSPOP20VHV1L, RSPONZVT1, RSPOP20VHV1: specific on-resistance in mohm mm2, "
    "and no source states the device area",
    "ILKN20VHV1, ILKN20VHVISO1, ILKN20VHV1L, ILKP20VHV1, IOFFNZVT1, ILKNVHV20P00P7D (printed for both 20/0.7 "
    "and 20/2.2), ILKPVHV20P00P66, ILKPVHV20P02P20, ILKNESDHVS55, ILKNESDLVS: leakage, at a drain bias no "
    "table states",
    "nfet_20v0_nvt_iso, nfet_20v0_reverse_iso, esd_nfet_05v0_nvt, esd_pfet_g5v0d10v5 and the "
    "esd_rf_nfet_20v0_* cards: installed, with no table row",
]

# Where the released models disagree with the published table, keyed
# (row, corner): reported on every run, not counted as failures. Each also has
# a counted "derived" check of the explanation (power_esd.explained), so a
# different miss on the same row fails. Measured on the pinned tree with
# ngspice 47.
_SWAP = "the table's FS and SF columns are exchanged relative to the library; with them swapped it matches"
_PSWAP = ("the table pairs FS with SS and SF with FF, but the library's pfet_20v0 fs section includes the "
          "file ff does and sf the file ss does; with FS and SF swapped it matches")
_ZVT = ("the table's model columns (TT -0.030, corners within 0.006 V of it) disagree with its own EDR: "
        "the model gives TT -0.1224 (NOM) and FF / SS -0.2228 / -0.0228 (the two EDR limits)")
_ESD = ("the table's own TT model column (9.954 mA) is outside its EDR window, and the released model "
        "reproduces the column")

# Corner rows to compare with the other of the FS / SF columns: (row, corner).
SWAPPED_PFET20 = [(row, corner) for row in ("VTXP20VHV1", "ID5P20VHV1", "IDLP20VHV1", "IDSP20VHV1", "RDSP20VHV1")
                  for corner in ("fs", "sf")]
# These rows' FS and SF also contradict the same table's Vt rows.
SWAPPED_OTHER = [(row, corner) for row in ("IDSNVHV20P00P7D", "IDSNVHV20P02P2D", "RDSPVHV20P00P66",
                                           "RDSPVHV20P02P20", "IDSNESDHVS55", "IDSNESDLVS")
                 for corner in ("fs", "sf")]
# Rows explained by the model giving the table's EDR limit: (row, corner) -> V.
AT_EDR_LIMIT = {("VTXNZVT1", "ff"): -0.2228, ("VTXNZVT1", "sf"): -0.2228,
                ("VTXNZVT1", "ss"): -0.0228, ("VTXNZVT1", "fs"): -0.0228}
# Rows explained by the model reproducing the table's model column.
AT_COLUMN = [("IDSNESDLVS", "tt")]

KNOWN_DEVIATIONS = {
    ("IDSNESDLVS", "tt"): _ESD,
}
KNOWN_DEVIATIONS.update({key: _PSWAP for key in SWAPPED_PFET20})
KNOWN_DEVIATIONS.update({key: _SWAP for key in SWAPPED_OTHER})
KNOWN_DEVIATIONS.update({key: _ZVT for key in AT_EDR_LIMIT})
