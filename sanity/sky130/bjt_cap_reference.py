"""SkyWater SKY130 Device Details, google/skywater-pdk commit
7198cf647113f56041e02abf3eb623692820c5e1. Each SHA-256 names the file
docs/rules/device-details/<dir>/<dir>-table0.rst (directory in the left column).

npn_05v0  70f622f92d98f62bcd55f00ce93f90fa8c073d38d5c127e317629a8c37626b4f
pnp_05v0  a15cb3188a07c1e140223557c42333af54ca1cb8ebfa27fcd7381dd3de1538bc
cap_mim   4dcab6b9d0fc9c843828d7c9363603de497edd82589d1a8297e0ea24a32bf37f
cap_vpp   f9e66a54dc6ea093db51b51c5d58a9c70230d1ef4538d80008dc39fa1f8716ad
cap_var   88a17467cbaf061177d1403b9d47a1294e219d6960a4057ce3103b3db8727a30

Published checks compare sky130_fd_pr 403964dc at TT with the table's LSL
and USL. The library and subcircuit paths are from open_pdks f6eeac7.
The tables do not specify temperature, collector bias, AC frequency or
shield termination. We use 30 C (the BJT cards' tref), VCB = 0, NPN
substrate grounded. Force the stated emitter current and read IC/IB and
forward VBE (magnitude). At 30 C the eight pairs reproduce NOM to within
rounding of BF and 1 mV of VBE. At 25 C all four PNP VBE values exceed USL.

For BF3P4_10 and VBE3P4_10 the row IDs imply 10 uA, their prose says 1 uA.
At 1 uA, TT gives 14.50 and 0.6738 V. At 10 uA it gives the published NOM
of 14.65 and 0.7351 V. Use the row IDs for this pair.

For capacitors drive c0 with a unit small-signal voltage at 1 MHz, and
measure C = Im(Yin)/(2*pi*f). Ground c1, body and all exposed shield pins.
DC bias is zero except CGGIVPPNATIVE (+1.8 V for inversion) and varactors
(+1.8 V accumulation, -1.8 V inversion). For either accumulation-mode
varactor, check the model's tuning direction for one W/L = 5/5 um device.
No e-test row mapping or multiplicity is needed for this derived check.

Derived corner ordering follows the pinned library: corners/{ff,ss}/nonfet.spice
varies the varactor oxide thickness and depletion capacitance. Both bias
extremes increase from ss to ff. The ll/hh sections of sky130.lib.spice
select the low/high r+c files for MiM and VPP. Only the TT capacitance is
compared to the published limits.
"""

TEMP = 30
FREQ_HZ = 1e6
ACTIVE_CORNERS = ("ss", "tt", "ff")
PASSIVE_CORNERS = ("ll", "tt", "hh")
VPP_BIAS = {"CGGIVPPNATIVE": 1.8}
VAR_BIASES = (("acc", 1.8), ("inv", -1.8))

# BF/VBE row suffix, 05v5 subcircuit, |IE| (uA), BF and VBE (NOM, LSL, USL).
BJT = [
    ("NPN1X1_1P0",  "npn_05v5_W1p00L1p00", 1,    (36.72, 17.97, 55.38), (0.7120, 0.7020, 0.7220)),
    ("NPN1X1_10P0", "npn_05v5_W1p00L1p00", 10,   (37.5,  18.14, 56.93), (0.7745, 0.7645, 0.7845)),
    ("NPN1X2_1P75", "npn_05v5_W1p00L2p00", 1.75, (34.57, 16.89, 52.20), (0.7120, 0.7020, 0.7220)),
    ("NPN1X2_17P5", "npn_05v5_W1p00L2p00", 17.5, (35.14, 16.98, 53.37), (0.7745, 0.7645, 0.7845)),
    ("0P68_0P5",    "pnp_05v5_W0p68L0p68", 0.5,  (14.29, 7.51,  21.02), (0.7180, 0.7120, 0.7240)),
    ("0P68_5",      "pnp_05v5_W0p68L0p68", 5,    (12.58, 6.59,  18.59), (0.7847, 0.7790, 0.7904)),
    ("3P4_0P1",     "pnp_05v5_W3p40L3p40", 0.1,  (13.20, 5.93,  20.20), (0.6129, 0.6087, 0.6172)),
    ("3P4_10",      "pnp_05v5_W3p40L3p40", 10,   (14.65, 6.10,  23.10), (0.7351, 0.7308, 0.7393)),
]

# Subcircuit, area and perimeter rows. Each coefficient has the same limits
# on both layers. Use two drawn squares; the model's effective side in um is
# s + (mN_dw + tol_mN)*1e6, N = 3 or 4. Read the offset under the active .lib.
MIM = [
    ("cap_mim_m3_1", 3, "CMIMA", "CMIMP"),
    ("cap_mim_m3_2", 4, "CMIM2A", "CMIM2P"),
]
MIM_SIDES = (10, 30)
MIM_AREA = (2.0, 1.8, 2.2)        # fF/um^2
MIM_PERIM = (0.19, 0.11, 0.27)    # fF/um

# Row, cap_vpp_ suffix, optional fourth (grounded) terminal, NOM/LSL/USL
# in fF/cell. None for NOM is the source's TBD; both limits are published.
VPP = [
    ("CGGIVPPNATIVE",    "11p3x11p8_l1m1m2m3m4_shieldm5_nhv",   "m5", (340.9, 310.8, 386)),
    ("VPP100LISM1M2M3",  "11p5x11p7_m1m2m3_shieldl1",           "",   (96.99, 82.92, 111.05)),
    ("VPP100M1M2",       "11p5x11p7_m1m2_noshield",             "",   (74.60, 57.82, 91.39)),
    ("VPP100M1M4M5S",    "11p5x11p7_m1m2m3m4_shieldm5",         "m5", (108.4, 92.79, 124.0)),
    ("VPP12LISM1M2M3",   "04p4x04p6_m1m2m3_shieldl1",           "",   (10.69, 8.29, 13.10)),
    ("VPP12M1M2",        "04p4x04p6_m1m2_noshield",             "",   (7.81, 6.05, 9.57)),
    ("VPP1LIM1M2",       "01p8x01p8_m1m2_noshield",             "",   (0.78, 0.62, 0.95)),
    ("VPP50LISM123M5S",  "08p6x07p8_m1m2m3_shieldl1m5_floatm4", "m5", (42.75, 33.35, 50.87)),
    ("VPP50LISM1M2M3",   "08p6x07p8_m1m2m3_shieldl1",           "",   (None, 34.63, 50.87)),
    ("VPPSYM3",          "08p6x07p8_m1m2_noshield",             "",   (35, 24.5, 45.5)),
    ("VPPSYM5",          "02p4x04p6_m1m2_noshield",             "",   (4.37, 3.06, 5.68)),
    ("VPP_100_LIM5S",    "11p5x11p7_m1m2m3m4_shieldl1m5",       "m5", (116.75, 99.94, 133.56)),
    ("VPP_100_M3S",      "11p5x11p7_l1m1m2_shieldpom3",         "m3", (97.56, 84.63, 110.79)),
    ("VPP_100_M4S",      "11p5x11p7_l1m1m2m3_shieldm4",         "m4", (118.5, 94.82, 142.2)),
    ("VPP_100_M5S",      "11p5x11p7_l1m1m2m3m4_shieldm5",       "m5", (137.45, 117.66, 157.24)),
    ("VPP_100_POLYM4S",  "11p5x11p7_l1m1m2m3_shieldpom4",       "m4", (121.9, 97.51, 146.30)),
    ("VPP_100_POLYM5S",  "11p5x11p7_l1m1m2m3m4_shieldpom5",     "m5", (141.23, 120.89, 161.57)),
]

# Present in libs.ref but omitted from the binned .lib at this pin.
VPP_INCLUDE = {"VPP100M1M2", "VPP12M1M2", "VPP1LIM1M2", "VPPSYM3", "VPPSYM5", "VPP_100_M3S"}
VARACTORS = ("cap_var_lvt", "cap_var_hvt")

# Pinned cap_vpp_<suffix>.model.spice, in fF/cell: ctot_a (the rat_*
# fractions sum to 1), cm3_c0 or cm5_c0, and cpl2s. At TT the corner
# multipliers are one and MC_MM_SWITCH is zero. The shield term on
# c1 contributes nothing because both of its terminals are grounded.
# Allow 0.02 fF for the low-frequency sum versus the 1 MHz extraction
# through the card's series resistances and ngspice's output rounding.
VPP_TT_CARD_TOL_FF = 0.02
VPP_TT_CARD_COMPONENTS = {
    "VPP_100_M3S": (93.41, 7.16, 15.567),
    "VPP_100_POLYM5S": (141.23, 5.11, 18.06 - 2.14),
}

LEFT_OUT = [
    ("BFNPNPOLY_3P16, BFNPNPOLY_P316, VBENPNPOLY_3P16, VBENPNPOLY_P316: no poly-gated 05v5 "
     "model. The NPN index describes the poly-gated device as npn_11v0."),
    ("RSCAPM (both MiM layers): the series terms model bottom metal and vias "
     "(rm3/rcvia3 or rm4/rcvia4). Neither subcircuit models top-plate sheet resistance."),
    "VPPSYM4: no xcmppp4 in the pinned library.",
    "VPP25PYSM1M4M5S: the named shieldpo_floatm5 subcircuit is absent and both limits are TBD.",
    ("VC_CMAX_5_5, VC_CMAX_5_P5, VC_CMIN_5_5, VC_CMIN_5_P5, VC2_CMAX_5_5, VC2_CMAX_5_P5, "
     "VC2_CMIN_5_5, VC2_CMIN_5_P5: neither the table nor cap_var/index.rst gives test multiplicity. "
     "The descriptions disagree with the row IDs on geometry and bias."),
]
