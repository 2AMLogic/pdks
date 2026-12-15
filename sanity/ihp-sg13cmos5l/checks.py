"""IHP SG13CMOS5L sanity checks: LV MOS against the SG13CMOS5L process
specification (same rows and definitions as SG13G2's), plus the same derived
mismatch and noise checks of the four MOS model cards (LV and HV, nMOS and
pMOS) and derived mismatch checks of the resistors (rsil, rppd, rhigh), the HV
varactor and the MOS capacitors (the PDK has no MIM and no HBT; its MoM
capacitors have no mismatch model, a documented gap).
Sources and definitions: sanity/ihp_spec.py.
Run via sanity/run.py --pdk ihp-sg13cmos5l.
"""

import os

import ihp_spec


def run(prefix, ng):
    models = os.path.join(prefix, "ihp-sg13cmos5l", "IHP-Open-PDK", "ihp-sg13cmos5l", "libs.tech", "ngspice", "models")
    return ihp_spec.run(prefix, "ihp-sg13cmos5l", models, hbt=False, beol=ihp_spec.BEOL["ihp-sg13cmos5l"])
