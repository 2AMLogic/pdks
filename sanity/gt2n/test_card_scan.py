"""Regression cases for counting models with noise parameters."""

from pathlib import Path
import tempfile
import unittest

from sanity.run import load


class CardScanTest(unittest.TestCase):
    def test_noise_counts_per_model(self):
        scan = load("gt2n").card_scan
        with tempfile.TemporaryDirectory() as directory:
            card = Path(directory) / "pair.sp"
            for nmos, pmos, total, extra in (
                ("", "", 0, 0),
                ("+ LNOIA2=1e26 MPOWER=1.25", "", 1, 1),
                ("+ RNOIA=0.5 TNOIA=0", "", 1, 1),
                ("+ ef=1", "", 1, 0),
                ("+ EF=1 smooth=2", "P2QSREF=0", 2, 2),
            ):
                with self.subTest(nmos=nmos, pmos=pmos):
                    card.write_text(f".MODEL n NMOS\n* QSREF=0.05\n{nmos}\n"
                                    f".model p PMOS {pmos} $ NOIA=1\n.param MPOWER=2\n")
                    self.assertEqual(scan([card]), dict(files=1, models=2, statistical=0,
                                                        with_noise_params=total, with_noise_params_111=extra))
