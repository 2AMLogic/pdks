"""Run the installed update-tools recipes in scratch directories."""

from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
GUIDES = [
    ROOT / runtime / "skills/repo/references/update-tools-update.md"
    for runtime in (".claude", ".agents")
]


def recipe(marker):
    blocks = GUIDES[0].read_text().split("```bash\n")[1:]
    (block,) = (block.split("```")[0] for block in blocks if marker in block)
    return block


def run_recipe(tmp, block, transcript, status):
    # Feed a recorded updater response to the published Bash block.
    setup = """
LAND=$PWD
APPLY=$PWD/worktree
RESYNC=(bash -c 'printf "%s\\n" "$1"; exit "$2"' _ "$1" "$2")
"""
    return subprocess.run(
        ["bash", "-c", setup + block, "_", transcript, str(status)],
        cwd=tmp, capture_output=True, text=True,
    )


class UpdateToolsTest(unittest.TestCase):
    def test_runtime_guides_match(self):
        self.assertEqual(GUIDES[0].read_bytes(), GUIDES[1].read_bytes())

    def test_backported_guides_are_pinned(self):
        pins = {
            line.partition("#")[0].strip()
            for line in (ROOT / ".repo/resync-ignore").read_text().splitlines()
        }
        for guide in GUIDES:
            with self.subTest(guide=guide):
                self.assertIn(guide.relative_to(ROOT).as_posix(), pins)

    def test_overwrite_candidates(self):
        transcript = """  would sync .claude/commands/repo/tidy.md
  would sync .claude/skills/repo/scripts/resync-installed.sh  (execute bit missing)
  would sync AGENTS.md
  would add .claude/commands/repo/help.md
  would drop .agents/skills/repo-retired/
  would update scripts/example.sh
  would create scripts/new.sh
  would remove scripts/old.sh"""
        with tempfile.TemporaryDirectory() as tmp:
            preview = recipe("update-tools-dryrun.txt").replace("/tmp/", f"{tmp}/")
            result = run_recipe(tmp, preview, transcript, 2)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                (Path(tmp) / "update-tools-would-update.txt").read_text().splitlines(),
                [
                    ".claude/commands/repo/tidy.md",
                    ".claude/skills/repo/scripts/resync-installed.sh",
                    "scripts/example.sh",
                ],
            )

    def test_staged_apply_gate(self):
        apply = recipe("# apply after the confirmation").split("# (Loom's --output")[0]
        summary = "[resync] 1 file(s) updated, 0 removed, 0 unchanged, 0 skipped."
        labels = " [label check FAILED TO RUN -- labels unverified]"
        guards = " [BROKEN GUARD INSTALL -- a wired hook cannot run]"
        for note, healthy, proceeds in [
            (labels, True, True),
            (labels, False, False),
            (guards, False, False),
            (labels + guards, False, False),
            (" [unknown check]", True, False),
        ]:
            with self.subTest(note=note, healthy=healthy), \
                    tempfile.TemporaryDirectory() as tmp:
                stage = Path(tmp) / "worktree"
                scripts = stage / ".loom/scripts"
                scripts.mkdir(parents=True)
                checker = "check-guards-installed.sh"
                (scripts / checker).symlink_to(ROOT / ".loom/scripts" / checker)
                if not healthy:
                    (stage / ".claude").mkdir()
                    (stage / ".claude/settings.json").write_text(
                        '{"hooks":{"PreToolUse":[{"hooks":[{"type":"command",'
                        '"command":".loom/hooks/missing.sh"}]}]}}'
                    )
                result = run_recipe(tmp, apply + "\necho reached-staging", summary + note, 75)
                self.assertEqual(result.returncode == 0, proceeds, result.stderr)
                self.assertEqual("reached-staging" in result.stdout, proceeds)
                self.assertIn(summary + note, result.stdout)
                self.assertTrue(stage.is_dir())
                if not proceeds:
                    self.assertIn(str(stage), result.stderr)
