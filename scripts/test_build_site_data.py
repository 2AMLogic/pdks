"""Regression cases for the site/ cache-bust hashes build_site_data.py gates on.

The gate fails on a stale ?v= token and names every stale reference at once,
--fix-hashes rewrites exactly the stale tokens and then the gate passes,
stamping writes nothing once every token is current, a reference the HTML does
not carry is reported rather than invented, a longer name sharing a suffix
("mystyles.css") is left alone, and --fix-hashes refuses a mode that promises
not to write.

    python3 -m unittest scripts.test_build_site_data

No ngspice and no sweep artifacts are needed: each case assembles a throwaway
site/ from a few bytes of stand-in asset content.
"""

import hashlib
import os
import shutil
import tempfile
import unittest
from unittest import mock

from scripts import build_site_data


def digest_of(text):
    return hashlib.sha256(text.encode()).hexdigest()[:12]


CSS, JS, DATA = "body{color:red}", "console.log(1)", '{"pdks":[]}'
HTML = (
    '<link rel="stylesheet" href="styles.css?v={css}"/>\n'
    '<script>window.__PDK_DATA_URL__ = "data/pdk_instrument.json?v={data}";</script>\n'
    '<script src="app.js?v={js}"></script>\n'
)
CURRENT = {"css": digest_of(CSS), "js": digest_of(JS), "data": digest_of(DATA)}
STALE = {"css": "c83e94170a2b", "js": "f4c19d0287a3", "data": "3f90fdacbe07"}


class CacheBustHashesTest(unittest.TestCase):
    def setUp(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root)
        self.root = root
        self.write("site/styles.css", CSS)
        self.write("site/app.js", JS)
        self.write("site/data/pdk_instrument.json", DATA)

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        return path

    def read_index(self):
        with open(os.path.join(self.root, "site", "index.html")) as f:
            return f.read()

    def write_index(self, **tokens):
        self.write("site/index.html", HTML.format(**tokens))

    def test_gate_passes_when_every_token_is_current(self):
        self.write_index(**CURRENT)
        build_site_data.check_cache_bust_hashes(self.root)

    def test_gate_names_every_stale_reference(self):
        self.write_index(css=STALE["css"], data=CURRENT["data"], js=STALE["js"])
        with self.assertRaises(SystemExit) as cm:
            build_site_data.check_cache_bust_hashes(self.root)
        message = str(cm.exception.code)
        self.assertIn(f"site/index.html missing cache-busted reference 'styles.css?v={CURRENT['css']}'", message)
        self.assertIn(f"'app.js?v={CURRENT['js']}'", message)
        self.assertNotIn("data/pdk_instrument.json?v=", message)
        self.assertIn("--fix-hashes", message)

    def test_stamp_rewrites_stale_tokens_then_gate_passes(self):
        self.write_index(css=STALE["css"], data=CURRENT["data"], js=STALE["js"])
        changed = build_site_data.stamp_cache_bust_hashes(self.root)
        self.assertEqual(changed, [
            ("styles.css", STALE["css"], CURRENT["css"]),
            ("app.js", STALE["js"], CURRENT["js"]),
        ])
        self.assertEqual(self.read_index(), HTML.format(**CURRENT))
        build_site_data.check_cache_bust_hashes(self.root)

    def test_stamp_writes_nothing_once_every_token_is_current(self):
        self.write_index(css=STALE["css"], data=CURRENT["data"], js=CURRENT["js"])
        build_site_data.stamp_cache_bust_hashes(self.root)
        before = self.read_index()
        self.assertEqual(build_site_data.stamp_cache_bust_hashes(self.root), [])
        self.assertEqual(self.read_index(), before)

    def test_stamp_reports_a_missing_reference_instead_of_inventing_it(self):
        html = HTML.format(**CURRENT).replace(f'<script src="app.js?v={CURRENT["js"]}"></script>\n', "")
        self.write("site/index.html", html)
        self.assertEqual(build_site_data.stamp_cache_bust_hashes(self.root), [])
        self.assertEqual(self.read_index(), html)
        with self.assertRaises(SystemExit) as cm:
            build_site_data.check_cache_bust_hashes(self.root)
        self.assertIn(f"'app.js?v={CURRENT['js']}'", str(cm.exception.code))

    def test_stamp_leaves_a_longer_name_sharing_the_suffix_alone(self):
        self.write_index(css=STALE["css"], data=CURRENT["data"], js=CURRENT["js"])
        decoy = '<link rel="stylesheet" href="mystyles.css?v=deadbeefcafe"/>\n'
        self.write("site/index.html", decoy + self.read_index())
        changed = build_site_data.stamp_cache_bust_hashes(self.root)
        self.assertEqual(changed, [("styles.css", STALE["css"], CURRENT["css"])])
        self.assertTrue(self.read_index().startswith(decoy))

    def test_fix_hashes_refuses_a_mode_that_promises_not_to_write(self):
        for other in ("--validate-only", "--rerender-svg"):
            with self.subTest(other=other), mock.patch("sys.argv", ["build_site_data.py", "--fix-hashes", other]):
                with self.assertRaises(SystemExit) as cm:
                    build_site_data.main()
                self.assertIn(other, str(cm.exception.code))


if __name__ == "__main__":
    unittest.main()
