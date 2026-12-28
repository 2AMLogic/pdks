"""Serialization of the 5 V and native rows (sanity/sky130/hv.py): the JSON
numbers must be in the unit the row names, for a passing row and for a known
deviation.

    python3 -m unittest sanity.sky130.test_hv
"""

import contextlib
import io
import json
import os
import sys
import unittest

# hv.py imports its neighbours by bare name, as run.py loads them.
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]

import hv  # noqa: E402
from common import Report  # noqa: E402
from run import json_numbers  # noqa: E402


class SerializedUnitTest(unittest.TestCase):
    def test_current_rows_are_stored_in_mA(self):
        rep = Report()
        with contextlib.redirect_stdout(io.StringIO()):
            hv.judge(rep, ("IDSNS90NTH", "nfet_05v0_nvt", "tt"), "passing", 5.9203e-3,
                     5.558e-3, 6.069e-3, "mA", 1e3, "")
            hv.judge(rep, ("IDSNS50H", "nfet_g5v0d10v5", "tt"), "deviation", 4.357e-3,
                     11.1e-3, 13.1e-3, "mA", 1e3, "")
        passing, deviation = json.loads(json.dumps(json_numbers(rep.rows)))
        for row, kind, ok, numbers in ((passing, "published", True, (5.9203, 5.558, 6.069)),
                                       (deviation, "known-deviation", False, (4.357, 11.1, 13.1))):
            self.assertEqual((row["kind"], row["ok"], row["unit"]), (kind, ok, "mA"))
            for key, want in zip(("value", "lo", "hi"), numbers):
                self.assertAlmostEqual(row[key], want, msg="%s %s" % (row["check"], key))


if __name__ == "__main__":
    unittest.main()
