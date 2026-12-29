"""Regression cases for the SKY130 mismatch switch-off check."""

import contextlib
import io
import unittest
from unittest.mock import patch

from sanity.run import load

checks = load("sky130")


class MismatchOffTest(unittest.TestCase):
    def run_control(self, dvgs="0", vt="0", beta="0"):
        dev = "nfet_01v8"
        plan = [(m, seed) for _, _, m, seed in checks.ref.MISMATCH_AREAS[dev]]
        plan += plan[:1]
        pairs = [dict(sigma_dvgs_V=0.01, avt_dvgs_mVum=10)] * len(plan)
        singles = [dict(mean_vt_V=0.5, sigma_vt_V=0.01, avt_mVum=7, abeta_pcum=1)] * len(plan)
        off_pair = checks.results("RESULT sigma_dvgs_V %s" % dvgs)
        off_singles = checks.results("RESULT sigma_vt_V %s\nRESULT sigma_beta_rel %s" % (vt, beta))
        rep, output = checks.Report(), io.StringIO()
        with patch.object(checks, "mismatch_devices", side_effect=[singles, [off_singles]]):
            with contextlib.redirect_stdout(output):
                checks.mismatch(rep, {}, None, None, None, None, dev, plan, pairs, off_pair)
        control, = [row for row in rep.rows if row["check"].startswith("mismatch off")]
        self.assertEqual(rep.failed, int(not control["ok"]))
        return control, output.getvalue()

    def test_nan_single_device_spread_fails_with_zero_pair_spread(self):
        for measurement in ("vt", "beta"):
            with self.subTest(measurement=measurement):
                row, _ = self.run_control(**{measurement: "-NAN"})
                self.assertFalse(row["ok"])

    def test_each_spread_must_be_finite_nonnegative_and_within_limit(self):
        for measurement in ("dvgs", "vt", "beta"):
            for value in ("inf", "-1e-12", "1.1e-9"):
                with self.subTest(measurement=measurement, value=value):
                    row, _ = self.run_control(**{measurement: value})
                    self.assertFalse(row["ok"])

    def test_valid_spreads_give_one_dimensionless_row(self):
        row, output = self.run_control(dvgs="9e-10", vt="1e-9", beta="8e-10")
        self.assertEqual((row["ok"], row["unit"], row["value"], row["lo"], row["hi"]), (True, "", 1, 1, 1))
        self.assertRegex(output, r"mismatch off: sigma\(dVgs\) nfet_01v8\s+info\s+9e-10\s+V\s")
        self.assertRegex(output, r"mismatch off: sigma\(Vt\) nfet_01v8\s+info\s+1e-09\s+V\s")
        self.assertRegex(output, r"mismatch off: relative sigma\(beta\) nfet_01v8\s+info\s+8e-10\s+\[")


if __name__ == "__main__":
    unittest.main()
