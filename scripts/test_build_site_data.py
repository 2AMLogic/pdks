"""Regression cases for the committed instrument data and cache-bust hashes.

The gate fails on a stale ?v= token and names every stale reference at once,
--fix-hashes rewrites exactly the stale tokens and then the gate passes,
stamping writes nothing once every token is current, a reference the HTML does
not carry is reported rather than invented, a longer name sharing a suffix
("mystyles.css") is left alone, and --fix-hashes refuses a mode that promises
not to write.

    python3 -m unittest scripts.test_build_site_data

The default tests run offline using a temporary site copy and stand-in assets.
Set SITE_AUDIT_PDK=gf180mcu to also check its per-PDK citation against the
original CI artifact using an authenticated gh CLI.
"""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import build_site_data


class SiteDataTest(unittest.TestCase):
    def setUp(self):
        repo = Path(build_site_data.REPO_ROOT)
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        shutil.copytree(repo / "site", self.root / "site")
        (self.root / "pdks").symlink_to(repo / "pdks")
        shutil.copy(repo / "README.md", self.root)
        self.path = self.root / "site/data/pdk_instrument.json"
        self.data = json.loads(self.path.read_text())

    def check_rejected(self, message):
        self.path.write_text(json.dumps(self.data, separators=(",", ":")))
        build_site_data.stamp_cache_bust_hashes(self.root)
        with self.assertRaisesRegex(SystemExit, message):
            build_site_data.validate_site(self.root)

    def test_missing_pdk_named_even_with_current_hash(self):
        self.data["pdks"] = [p for p in self.data["pdks"] if p["id"] != "asap7"]
        self.check_rejected("asap7")

    def test_check_count_compared_with_readme(self):
        checks = next(p["checks"] for p in self.data["pdks"] if p["id"] == "asap7")
        total = checks["total"]
        checks["total"] += 1
        self.check_rejected(rf"asap7.*README\.md.*{total}.*{total + 1}")

    def test_totals_must_exclude_deviations(self):
        self.data["meta"]["total_checks"] = len(self.data["audit"]["checks"])
        self.check_rejected(r"meta\.total_checks")

    def test_ledger_cannot_lose_a_check(self):
        row = self.data["audit"]["checks"].pop()
        self.check_rejected(self.data["pdks"][row[0]]["id"])

    @unittest.skipUnless(os.environ.get("SITE_AUDIT_PDK"), "opt-in CI artifact comparison")
    def test_cited_audit_matches_ci_artifact(self):
        pid = os.environ["SITE_AUDIT_PDK"]
        index, pdk = next((i, p) for i, p in enumerate(self.data["pdks"]) if p["id"] == pid)
        stamp = self.data["meta"][f"{pid}_audit"]
        run = str(stamp["ci_run_id"])
        repo = build_site_data.REPO_ROOT
        sha = subprocess.check_output(
            ["gh", "run", "view", run, "--json", "headSha", "--jq", ".headSha"], cwd=repo, text=True
        ).strip()
        self.assertEqual(stamp["commit"], sha)
        name = stamp["source"].removeprefix("CI ")
        artifacts = self.root / "ci"
        subprocess.run(["gh", "run", "download", run, "--name", name, "--dir", artifacts / pid],
                       cwd=repo, check=True)
        with mock.patch.object(build_site_data, "PDK_META", [pdk]):
            counts, _, deviations, rows, _ = build_site_data.load_ci_audit(artifacts)

        audit = self.data["audit"]
        ledger = [r for r in audit["checks"] if r[0] == index]
        self.assertEqual(len(ledger), len(rows))
        # The single-PDK import numbers this PDK zero. Compare the data columns.
        for published, expected in zip(ledger, rows):
            with self.subTest(check=expected[1]):
                self.assertEqual(published[1:], expected[1:])
        self.assertEqual([d for d in audit["deviations"] if d["pdk"] == pid], deviations)
        self.assertEqual(pdk["checks"], counts[pid])

    def test_tr1um_deviation_uses_milliamps_in_both_site_tables(self):
        name = "PMOS Id-Vd |Vgs|=3 |Vds|=7"
        audit = self.data["audit"]
        row, = (r for r in audit["checks"]
                if self.data["pdks"][r[0]]["id"] == "tr1um" and r[1] == name)
        dev, = (d for d in audit["deviations"] if d["pdk"] == "tr1um" and d["check"] == name)

        # The [OS00] reference is 1.26 mA with a 5% tolerance.
        self.assertEqual(row[4:7], [1.197, 1.323, "mA"])
        self.assertEqual([dev[key] for key in ("value", "lo", "hi", "unit")], row[3:7])

    def test_model_card_in_json_string(self):
        self.data["meta"]["note"] = "* example\n.MODEL test bsimcmg_va\n+ TYPE=1"
        self.check_rejected(r"\.model")

    def test_gt2n_conductors_have_heights_and_null_gaps(self):
        stack = self.data["beol"]["gt2n"]
        metals = {m["layer"]: m["quantities"] for m in stack["metals"]}
        self.assertEqual(metals["M1"]["height"]["value_nm"], 146)
        self.assertEqual(metals["M1"]["c_iso_per_um"]["status"], "gap")
        self.assertIsNone(metals["M1"]["c_iso_per_um"]["value"])
        self.assertEqual([v["layer"] for v in stack["vias"]], [f"V{i}" for i in range(14)])
        metals["M1"]["c_iso_per_um"]["value"] = 0
        self.check_rejected("gt2n M1.c_iso_per_um gap must have null value")

    def test_gt2n_sweeps_and_sizing_templates(self):
        devices = [d for d in self.data["devices"] if d["pdk"] == "gt2n"]
        self.assertEqual({d["polarity"] for d in devices}, {"nmos", "pmos"})
        for device in devices:
            self.assertTrue(device["id_vg"]["id_sat_a"])
            self.assertTrue(device["id_vd"]["id_a"])
            self.assertTrue(device["gmid"]["gm_id"])
            sizing = device["sizing"]
            self.assertIn("bsimcmg111.osdi", sizing["deck_pre"])
            self.assertIn("gt2n.lib", sizing["deck_load"])
            self.assertIn(" d g 0 0 0 " + device["name"], sizing["deck_inst"])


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

    def check_rejected_then_repaired(self, html, old):
        self.write("site/index.html", html)
        with self.assertRaisesRegex(SystemExit, rf"styles\.css\?v={CURRENT['css']}"):
            build_site_data.check_cache_bust_hashes(self.root)
        self.assertEqual(self.read_index(), html)
        self.assertEqual(build_site_data.stamp_cache_bust_hashes(self.root),
                         [("styles.css", old, CURRENT["css"])])
        build_site_data.check_cache_bust_hashes(self.root)
        self.assertEqual(build_site_data.stamp_cache_bust_hashes(self.root), [])

    def test_gate_rejects_a_digest_followed_by_extra_characters(self):
        long = CURRENT["css"] + "0"
        self.check_rejected_then_repaired(HTML.format(**{**CURRENT, "css": long}), long)

    def test_gate_rejects_a_stale_duplicate_beside_a_current_reference(self):
        duplicate = f'<link rel="preload" href="styles.css?v={STALE["css"]}"/>\n'
        self.check_rejected_then_repaired(HTML.format(**CURRENT) + duplicate, STALE["css"])

    def test_gate_ignores_a_longer_name_carrying_the_digest(self):
        html = HTML.format(**CURRENT).replace('href="styles.css', 'href="mystyles.css')
        self.write("site/index.html", html)
        with self.assertRaisesRegex(SystemExit, rf"styles\.css\?v={CURRENT['css']}"):
            build_site_data.check_cache_bust_hashes(self.root)
        self.assertEqual(build_site_data.stamp_cache_bust_hashes(self.root), [])
        self.assertEqual(self.read_index(), html)

    def test_fix_hashes_refuses_a_mode_that_promises_not_to_write(self):
        for other in ("--validate-only", "--rerender-svg"):
            with self.subTest(other=other), mock.patch("sys.argv", ["build_site_data.py", "--fix-hashes", other]):
                with self.assertRaises(SystemExit) as cm:
                    build_site_data.main()
                self.assertIn(other, str(cm.exception.code))


if __name__ == "__main__":
    unittest.main()
