"""IHP SG13G2 sanity checks: LV and HV MOS and the npn13G2, npn13G2l and
npn13G2v HBTs against the SG13G2 process specification, plus derived mismatch and noise checks of the four MOS
model cards (LV and HV, nMOS and pMOS) and derived mismatch checks of the
resistors (rsil, rppd, rhigh), the MIM capacitor, the HV varactor and the HBT,
and at IHP-Open-PDK v.0.4.0 of the MOS capacitors and the MoM capacitors too
(a documented gap). The checks read whichever release the lock selects.
Sources and definitions: sanity/ihp_spec.py.
Run via sanity/run.py --pdk ihp-sg13g2.
"""

import os

import ihp_spec


def run(prefix, ng):
    models = os.path.join(prefix, "ihp-sg13g2", "IHP-Open-PDK", "ihp-sg13g2", "libs.tech", "ngspice", "models")
    src = os.path.join(prefix, "ihp-sg13g2", "IHP-Open-PDK")
    return ihp_spec.run(prefix, "ihp-sg13g2", models, hbt=True, meas_src=src, beol=ihp_spec.BEOL["ihp-sg13g2"])
