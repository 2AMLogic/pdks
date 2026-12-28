"""Run the installed update-tools recipes in scratch directories."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
GUIDES = [
    ROOT / runtime / "skills/repo/references/update-tools-update.md"
    for runtime in (".claude", ".agents")
]
LANDING_GUIDES = [guide.with_name("update-tools-landing.md") for guide in GUIDES]
VERSION_GUIDES = [guide.with_name("update-tools-versions.md") for guide in GUIDES]
PIN_CHECK = "check_update_pins() ("
PREFLIGHT = 'git -C "$LAND" diff --cached --quiet'
STAGE = "Missing or ambiguous Loom staging recipe"
REVIEW = "diff --stat"
COMMIT = "Commit refused."
COMMANDS = [
    ROOT / ".claude/commands/repo/update-tools.md",
    ROOT / ".agents/skills/repo-update-tools/SKILL.md",
]


def recipe(marker, guide=GUIDES[0]):
    blocks = guide.read_text().split("```bash\n")[1:]
    blocks = [block.split("```")[0] for block in blocks]
    (block,) = (block for block in blocks if marker in block)
    return block


def run_recipe(tmp, block, transcript, status, **env):
    # Feed a recorded updater response to the published Bash block.
    setup = """
UPDATE_CONFIRMED=1
LAND=$PWD
APPLY=$PWD/worktree
RESYNC=(bash -c 'printf "%s\\n" "$1"; exit "$2"' _ "$1" "$2")
"""
    return subprocess.run(
        ["bash", "-c", setup + block, "_", transcript, str(status)],
        cwd=tmp, capture_output=True, text=True, env={**os.environ, **env},
    )


class UpdateToolsTest(unittest.TestCase):
    def test_runtime_guides_match(self):
        self.assertEqual(GUIDES[0].read_bytes(), GUIDES[1].read_bytes())
        self.assertEqual(LANDING_GUIDES[0].read_bytes(), LANDING_GUIDES[1].read_bytes())
        self.assertEqual(VERSION_GUIDES[0].read_bytes(), VERSION_GUIDES[1].read_bytes())

    def test_backported_guides_are_pinned(self):
        pins = {
            line.partition("#")[0].strip()
            for line in (ROOT / ".repo/resync-ignore").read_text().splitlines()
        }
        for guide in GUIDES + LANDING_GUIDES + VERSION_GUIDES + COMMANDS:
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
            preview = recipe('> "$PREVIEW_DIR/would-update.txt"')
            # Two invocations use the same temp root. Read the first one's
            # confirmation inputs only after the second preview has finished.
            runs = []
            for name, report, status in (("patched", transcript, 2), ("clean", "already current", 0)):
                checkout = Path(tmp) / name
                checkout.mkdir()
                result = run_recipe(checkout, preview, report, status, TMPDIR=tmp)
                self.assertEqual(result.returncode, 0, result.stderr)
                runs.append(Path(result.stdout.splitlines()[-1].removeprefix("PREVIEW_DIR=")))
            patched, clean = runs
            self.assertNotEqual(patched, clean)
            self.assertEqual(clean.parent, Path(tmp))
            self.assertEqual(patched.parent, Path(tmp))
            self.assertEqual((clean / "would-update.txt").read_text(), "")
            self.assertEqual((patched / "dryrun.txt").read_text().splitlines(), transcript.splitlines())
            self.assertEqual(
                (patched / "would-update.txt").read_text().splitlines(),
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


class LandingTest(unittest.TestCase):
    def setUp(self):
        # git must be able to execute the checkout hook, even on hosts with noexec /tmp.
        scratch = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.land = self.root / "landing"
        self.stage = self.root / "staging checkout"
        self.land.mkdir()
        self.env = os.environ.copy()
        for name in subprocess.check_output(["git", "rev-parse", "--local-env-vars"], text=True).splitlines():
            self.env.pop(name, None)
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", TMPDIR=str(self.root))
        self.git(self.land, "init", "-q", "--template=", "-b", "main")
        self.git(self.land, "config", "user.name", "Fixture")
        self.git(self.land, "config", "user.email", "test@example.org")
        self.hooks = self.land / ".git/hooks"
        self.hooks.mkdir()
        self.git(self.land, "config", "core.hooksPath", str(self.hooks))
        self.loom_source = self.root / "source"
        self.loom_source.mkdir()
        self.git(self.loom_source, "init", "-q", "--template=", "-b", "main")
        self.git(self.loom_source, "config", "user.name", "Fixture")
        self.git(self.loom_source, "config", "user.email", "test@example.org")
        version = "0.20.192"
        installed = "installed\n"
        self.loom_release(version, {"ci-principles.md": installed})
        self.loom_receipt = ".loom/install-metadata.json"
        self.docs = self.land / ".loom/docs"
        self.docs.mkdir(parents=True)
        (self.docs / "ci-principles.md").write_text(installed)
        (self.land / self.loom_receipt).write_text(json.dumps({
            "loom_version": version,
            "loom_commit": self.git(self.loom_source, "rev-parse", "HEAD").strip(),
        }, separators=(",", ":")) + "\n")
        self.install_loom_updater()
        (self.land / "retired").write_text("tracked\n")
        self.git(self.land, "add", "--", ".loom", "retired")
        self.git(self.land, "commit", "-qm", "base")
        self.base = self.git(self.land, "rev-parse", "HEAD").strip()

    def git(self, checkout, *args):
        return subprocess.check_output(["git", "-C", checkout, *args], text=True, env=self.env)

    def loom_release(self, version, docs):
        (self.loom_source / "package.json").write_text(json.dumps({"version": version}))
        source_docs = self.loom_source / "defaults/docs"
        source_docs.mkdir(parents=True, exist_ok=True)
        for name, contents in docs.items():
            (source_docs / name).write_text(contents)
        self.git(self.loom_source, "add", "--", "package.json", "defaults")
        self.git(self.loom_source, "commit", "-qm", f"Loom {version}")
        self.git(self.loom_source, "tag", f"v{version}")

    def install_loom_updater(self):
        # Model the released command's source, base, receipt and path recipe.
        path = self.land / ".loom/scripts/resync-installed.sh"
        path.parent.mkdir()
        path.write_text("""#!/bin/bash
set -eu
[[ "$1" = --source ]]
source=$2
shift 2
out=$PWD
if [[ "${1:-}" = --output ]]; then
  out=$2
  [[ "$3" = --base ]]
  base=$4
  shift 4
fi
if [[ "${1:-}" = --dry-run ]]; then
  drift=0
  # The merge driver is a generated file. Loom reports the missing rule
  # without counting it as drift in the dry-run exit status.
  if [[ -f "$source/generate-attributes" && ! -f .gitattributes ]]; then
    echo "  would add .loom/install-metadata.json merge=ours rule to .gitattributes"
  fi
  for file in "$source"/defaults/docs/*; do
    rel="docs/${file##*/}"
    if grep -Fxq -- "$rel" .loom/resync-ignore 2>/dev/null; then continue; fi
    if ! cmp -s "$file" ".loom/$rel"; then
      if [[ -e ".loom/$rel" ]]; then echo "  would update $rel"; else echo "  would create $rel"; fi
      drift=2
    fi
  done
  exit "$drift"
fi
if [[ "$out" != "$PWD" ]]; then git worktree add --detach -q "$out" "$base"; fi
hook_paths=$(git -C "$out" diff --name-only)
for file in "$source"/defaults/docs/*; do
  if grep -Fxq -- "docs/${file##*/}" "$out/.loom/resync-ignore" 2>/dev/null; then continue; fi
  cp "$file" "$out/.loom/docs/"
done
if [[ -f "$source/generate-attributes" && ! -f "$out/.gitattributes" ]]; then
  echo '.loom/install-metadata.json merge=ours' > "$out/.gitattributes"
fi
version=$(jq -r .version "$source/package.json")
sha=$(git -C "$source" rev-parse HEAD)
printf '{"loom_version":"%s","loom_commit":"%s"}\\n' "$version" "$sha" > "$out/.loom/install-metadata.json"
if [[ "$out" = "$PWD" ]]; then exit 0; fi
printf '    cd %q\\n    git status\\n' "$out"
paths=()
while IFS= read -r entry; do
  rel=${entry:3}
  case "$rel" in
    .loom/docs/*|.loom/install-metadata.json|.gitattributes)
      if ! grep -Fxq -- "$rel" <<< "$hook_paths"; then paths+=("$rel"); fi ;;
  esac
done < <(git -C "$out" status --porcelain -uall)
if (( ${#paths[@]} )); then
  printf '    git --literal-pathspecs add --'
  printf ' %q' "${paths[@]}"
  printf '\\n'
else
  echo '    (no resync output to commit)'
fi
""")
        path.chmod(0o755)

    def checkout_with_hook(self, stage_note):
        hook = self.hooks / "post-checkout"
        hook.write_text(
            "#!/bin/sh\n"
            "echo 'hook index' > review-note.txt\n"
            + ("git add -- review-note.txt || exit 1\n" if stage_note else "")
            + "echo 'hook working tree' > review-note.txt\n"
        )
        hook.chmod(0o755)
        self.git(self.land, "worktree", "add", "-q", "--detach", str(self.stage), "HEAD")

    def run_landing(self, guide, marker, shape="tooling", direct=False, **git_overrides):
        block = (recipe(PIN_CHECK, guide) + "\n" + recipe(marker, guide)).replace("/tmp/", f"{self.root}/")
        setup = """LAND=$1 APPLY=$2 LAND_SHAPE=$3
DEFAULT=main CUR=feature BRANCH=tooling PROTECTION_SOURCE=fixture MSG="update tools"
UPDATE_CONFIRMED=${UPDATE_CONFIRMED:-1}
UPDATE_PATHS=(update.txt)
# One invocation keeps RUN_ID across its blocks.
if [ -z "${RUN_ID+set}" ]; then
  RUN_ID=$(cat "$(git -C "$LAND" rev-parse --absolute-git-dir)/update-tools-run/owner" 2>/dev/null)
fi
"""
        return subprocess.run(
            ["bash", "-c", setup + block, "_", self.land, self.land if direct else self.stage, shape],
            cwd=self.land, capture_output=True, text=True, env={**self.env, **git_overrides},
        )

    def landing(self, record, guide=LANDING_GUIDES[0], **git_overrides):
        # Replay the uncolored output of the --output apply through both guides' steps.
        header = subprocess.check_output(
            ["bash", "-c", "printf '    cd %q\\n' \"$1\"", "_", str(self.stage)], text=True,
        )
        transcript = (header + "    git status   # confirm only expected resync output is dirty\n"
                      + record + "\n[resync] 1 file(s) updated, 0 removed, 0 unchanged, 0 skipped.")
        apply = recipe("# apply after the confirmation").split("# (Loom's --output")[0]
        setup = 'LAND=$1 APPLY=$2 UPDATE_CONFIRMED=1\n'
        subprocess.run(
            ["bash", "-c", setup + 'RESYNC=(printf "%s\\n" "$3")\n' + apply,
             "_", self.land, self.stage, transcript],
            cwd=self.land, capture_output=True, text=True, env=self.env, check=True,
        )
        (self.root / "loom-source-sha").write_text(self.git(self.loom_source, "rev-parse", "HEAD"))
        return self.run_landing(guide, STAGE, **git_overrides)

    def prepare_review(self, guide):
        self.git(self.land, "switch", "-qc", "tooling")
        self.git(self.land, "worktree", "add", "-q", "--detach", str(self.stage), "HEAD")
        (self.stage / "update.txt").write_text("reviewed\n")
        result = self.landing("    git --literal-pathspecs add -- update.txt", guide)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.run_landing(guide, REVIEW)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("update.txt", result.stdout)

    def test_retry_rejects_hook_staged_note(self):
        self.prepare_review(LANDING_GUIDES[0])
        hook = self.hooks / "pre-commit"
        hook.write_text("#!/bin/sh\necho note > review-note.txt\ngit add review-note.txt\nexit 1\n")
        hook.chmod(0o755)
        result = self.run_landing(LANDING_GUIDES[0], COMMIT)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.git(self.stage, "show", ":review-note.txt"), "note\n")
        hook.unlink()
        # A retry runs just the commit block in a fresh shell.
        result = self.run_landing(LANDING_GUIDES[1], COMMIT)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(self.stage), result.stderr)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertEqual(self.git(self.stage, "rev-parse", "HEAD").strip(), self.base)
        self.assertEqual(self.git(self.stage, "show", ":review-note.txt"), "note\n")

    def test_successful_hook_cannot_land_a_different_tree(self):
        self.prepare_review(LANDING_GUIDES[1])
        hook = self.hooks / "pre-commit"
        hook.write_text("#!/bin/sh\necho changed > update.txt\ngit add update.txt\n")
        hook.chmod(0o755)
        result = self.run_landing(LANDING_GUIDES[1], COMMIT)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(self.stage), result.stderr)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertEqual(self.git(self.stage, "show", "HEAD:update.txt"), "changed\n")

    def test_clean_retry_lands_reviewed_tree(self):
        self.prepare_review(LANDING_GUIDES[0])
        hook = self.hooks / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        result = self.run_landing(LANDING_GUIDES[0], COMMIT)
        self.assertNotEqual(result.returncode, 0)
        hook.unlink()
        result = self.run_landing(LANDING_GUIDES[0], COMMIT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.land, "show", "HEAD:update.txt"), "reviewed\n")
        self.assertFalse(self.stage.exists())

    def direct_update(self, guide, shape, *, commit=True):
        result = self.run_landing(guide, PREFLIGHT, shape, direct=True)
        if result.returncode:
            return result
        (self.land / "update.txt").write_text("updater\n")
        for marker in (STAGE, REVIEW, COMMIT) if commit else (STAGE, REVIEW):
            result = self.run_landing(guide, marker, shape, direct=True)
            if result.returncode:
                break
        return result

    def test_direct_update_stops_before_apply_with_staged_note(self):
        note = self.land / "review-note.txt"
        note.write_text("prepared\n")
        self.git(self.land, "add", "review-note.txt")
        note.write_text("still editing\n")
        for shape in ("default", "feature", "tooling"):
            if shape != "default":
                self.git(self.land, "checkout", "-q", "-b", shape)
            for guide in LANDING_GUIDES:
                with self.subTest(guide=guide, shape=shape):
                    result = self.direct_update(guide, shape)
                    self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
                    self.assertFalse((self.land / "update.txt").exists())
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(str(self.land), result.stderr)
                    self.assertEqual(self.git(self.land, "show", ":review-note.txt"), "prepared\n")
                    self.assertEqual(note.read_text(), "still editing\n")

    def test_direct_update_with_unstaged_note(self):
        note = self.land / "review-note.txt"
        note.write_text("still editing\n")
        for shape, branch in (("default", "main"), ("feature", "feature"), ("tooling", "tooling")):
            with self.subTest(shape=shape):
                if shape != "default":
                    self.git(self.land, "checkout", "-q", "-b", branch, self.base)
                result = self.direct_update(LANDING_GUIDES[0], shape)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.git(self.land, "branch", "--show-current").strip(), branch)
                self.assertEqual(self.git(self.land, "diff", "--name-only", self.base, "HEAD"), "update.txt\n")
                self.assertEqual(note.read_text(), "still editing\n")

    def test_direct_hook_mismatch_preserves_destination_and_candidate(self):
        for shape, guide in zip(("feature", "tooling"), LANDING_GUIDES):
            with self.subTest(shape=shape):
                self.git(self.land, "switch", "-qc", shape, self.base)
                result = self.direct_update(guide, shape, commit=False)
                self.assertEqual(result.returncode, 0, result.stderr)
                hook = self.hooks / "pre-commit"
                hook.write_text("#!/bin/sh\necho unreviewed > hook-note\ngit add hook-note\n")
                hook.chmod(0o755)
                result = self.run_landing(guide, COMMIT, shape, direct=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.git(self.land, "rev-parse", shape).strip(), self.base)
                self.assertEqual(self.git(self.land, "rev-parse", "main").strip(), self.base)
                worktrees = self.git(self.land, "worktree", "list", "--porcelain").splitlines()
                candidate, = (Path(line.removeprefix("worktree ")) for line in worktrees
                              if line.startswith("worktree ") and line != f"worktree {self.land}")
                self.assertEqual(self.git(candidate, "show", "HEAD:hook-note"), "unreviewed\n")
                self.assertIn(str(candidate), result.stderr)
                self.assertIn(self.git(candidate, "rev-parse", "HEAD").strip(), result.stderr)
                hook.unlink()
                self.git(self.land, "worktree", "remove", str(candidate))
                self.git(self.land, "restore", "--staged", "update.txt")
                (self.land / "update.txt").unlink()

    def test_same_sha_branch_switch_refuses_direct_landing_and_retry(self):
        self.git(self.land, "switch", "-qc", "feature")
        result = self.direct_update(LANDING_GUIDES[0], "feature", commit=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        hook = self.hooks / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        self.assertNotEqual(self.run_landing(LANDING_GUIDES[0], COMMIT, "feature", direct=True).returncode, 0)
        hook.unlink()

        self.git(self.land, "switch", "-q", "main")
        result = self.run_landing(LANDING_GUIDES[1], COMMIT, "feature", direct=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("destination changed", result.stderr)
        for branch in ("main", "feature"):
            self.assertEqual(self.git(self.land, "rev-parse", branch).strip(), self.base)
        self.assertEqual(self.git(self.land, "show", ":update.txt"), "updater\n")

        self.git(self.land, "switch", "-q", "feature")
        result = self.run_landing(LANDING_GUIDES[1], COMMIT, "feature", direct=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.land, "show", "feature:update.txt"), "updater\n")
        self.assertEqual(self.git(self.land, "rev-parse", "main").strip(), self.base)

    def test_destination_rechecked_after_commit_hook(self):
        self.git(self.land, "switch", "-qc", "feature")
        result = self.direct_update(LANDING_GUIDES[0], "feature", commit=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        hook = self.hooks / "post-commit"
        hook.write_text(
            "#!/bin/sh\nunset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR\n"
            'git -C "$DESTINATION" switch -q main\n'
        )
        hook.chmod(0o755)
        result = self.run_landing(LANDING_GUIDES[0], COMMIT, "feature", direct=True, DESTINATION=str(self.land))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("destination changed", result.stderr)
        self.assertEqual(self.git(self.land, "branch", "--show-current").strip(), "main")
        for branch in ("main", "feature"):
            self.assertEqual(self.git(self.land, "rev-parse", branch).strip(), self.base)
        self.assertEqual(self.git(self.land, "show", ":update.txt"), "updater\n")

        # The verified commit survived. Retrying does not re-run the hook.
        self.git(self.land, "switch", "-q", "feature")
        result = self.run_landing(LANDING_GUIDES[1], COMMIT, "feature", direct=True, DESTINATION=str(self.land))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.land, "show", "feature:update.txt"), "updater\n")
        self.assertEqual(self.git(self.land, "rev-parse", "main").strip(), self.base)

    def test_loom_update_lands_the_confirmed_source_on_primary_feature_branch(self):
        self.git(self.land, "switch", "-qc", "feature")
        payload = {"ci-principles.md": "confirmed\n", "private-session-dispatch.md": "new\n"}
        self.loom_release("0.20.193", payload)
        self.loom_release("0.20.194", {"ci-principles.md": "later\n", "later.md": "later\n"})
        self.git(self.loom_source, "switch", "-q", "--detach", "v0.20.193")
        result = self.loom_update(
            shape="feature", after_confirmation='git -C "$SOURCE" switch -q --detach v0.20.194',
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.git(self.land, "diff", "--name-only", self.base, "HEAD").splitlines(),
            [".loom/docs/" + path for path in payload] + [self.loom_receipt],
        )
        for path, contents in payload.items():
            self.assertEqual(self.git(self.land, "show", f"HEAD:.loom/docs/{path}"), contents)
        meta = json.loads(self.git(self.land, "show", f"HEAD:{self.loom_receipt}"))
        self.assertEqual(meta["loom_version"], "0.20.193")
        self.assertEqual(meta["loom_commit"], self.git(self.loom_source, "rev-parse", "v0.20.193").strip())
        self.assertEqual(self.git(self.land, "log", "-1", "--format=%s").strip(),
                         "chore(loom): resync installed Loom to v0.20.193")
        self.assertEqual(self.git(self.land, "status", "--porcelain"), "")
        self.assertEqual(self.git(self.land, "rev-parse", "main").strip(), self.base)
        self.assertEqual(self.git(self.loom_source, "worktree", "list", "--porcelain").count("worktree "), 1)

    def test_loom_ignored_creation_prevents_landing(self):
        path = ".loom/docs/champion-pr-merge-rationale.md"
        self.loom_release("0.20.197", {Path(path).name: "new managed file\n"})
        (self.land / ".git/info").mkdir()
        (self.land / ".git/info/exclude").write_text(path + "\n")
        result = self.loom_update(runtime=1)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Ignored output omitted from the candidate", result.stderr)
        self.assertIn(path, result.stderr)
        self.assertIn("would create docs/champion-pr-merge-rationale.md", result.stdout)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertEqual(self.git(self.land, "ls-tree", "HEAD", "--", path), "")
        candidate, = self.root.glob("update-tools-loom-*/worktree")
        self.assertEqual((candidate / path).read_text(), "new managed file\n")

    def test_uncommitted_loom_preserves_ignored_local_note(self):
        path = ".loom/docs/champion-pr-merge-rationale.md"
        self.loom_release("0.20.197", {Path(path).name: "new managed file\n"})
        (self.land / ".git/info").mkdir()
        (self.land / ".git/info/exclude").write_text(path + "\n")
        original = b"project note\r\nwith no final newline"
        (self.land / path).write_bytes(original)
        self.assertEqual(self.git(self.land, "status", "--porcelain"), "")
        index = self.git(self.land, "write-tree")
        result = self.loom_update(shape="uncommitted", runtime=1)
        self.assertEqual((self.land / path).read_bytes(), original)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(path, result.stderr)
        self.assertEqual(self.git(self.land, "write-tree"), index)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertEqual((self.docs / "ci-principles.md").read_text(), "installed\n")
        self.assertEqual(json.loads((self.land / self.loom_receipt).read_text())["loom_version"], "0.20.192")

    def test_uncommitted_loom_transfers_verified_changes_only(self):
        self.loom_release("0.20.197", {"ci-principles.md": "updated\n", "new.md": "new\n"})
        note = self.land / "note"
        note.write_text("staged\n")
        self.git(self.land, "add", "note")
        note.write_text("still editing\n")
        index = self.git(self.land, "write-tree")
        result = self.loom_update(shape="uncommitted")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.land, "write-tree"), index)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertEqual(note.read_text(), "still editing\n")
        self.assertEqual((self.docs / "ci-principles.md").read_text(), "updated\n")
        self.assertEqual((self.docs / "new.md").read_text(), "new\n")
        self.assertEqual(json.loads((self.land / self.loom_receipt).read_text())["loom_version"], "0.20.197")
        self.assertFalse(list(self.root.glob("update-tools-loom-*")))
        self.assertEqual(self.git(self.land, "worktree", "list", "--porcelain").count("worktree "), 1)

    def test_uncommitted_loom_uses_repository_relative_paths(self):
        self.loom_release("0.20.197", {"ci-principles.md": "updated\n"})
        self.git(self.land, "config", "diff.noprefix", "true")
        # Both stripped paths exist and contain the old blobs. A misdirected
        # patch can therefore report success while updating these copies.
        copies = {}
        for managed in (self.docs / "ci-principles.md", self.land / self.loom_receipt):
            copy = self.land / managed.relative_to(self.land / ".loom")
            copy.parent.mkdir(exist_ok=True)
            copies[copy] = managed.read_bytes()
            copy.write_bytes(copies[copy])

        index = self.git(self.land, "write-tree")
        result = self.loom_update(shape="uncommitted", runtime=1)
        self.assertEqual(result.returncode, 0, result.stderr)
        for copy, original in copies.items():
            self.assertEqual(copy.read_bytes(), original, copy)
        self.assertEqual((self.docs / "ci-principles.md").read_text(), "updated\n")
        receipt = json.loads((self.land / self.loom_receipt).read_text())
        self.assertEqual(receipt["loom_commit"], self.git(self.loom_source, "rev-parse", "HEAD").strip())
        self.assertEqual(self.git(self.land, "write-tree"), index)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)

    def test_uncommitted_transfer_checks_the_received_tree(self):
        self.loom_release("0.20.197", {"ci-principles.md": "updated\n"})
        (self.land / ".git/info").mkdir()
        (self.land / ".git/info/attributes").write_text(".loom/docs/ci-principles.md filter=local\n")
        # A destination-only smudge filter changes the bytes during checkout.
        self.git(self.land, "config", "filter.local.smudge",
                 'if [ "$PWD" = "$FILTER_DESTINATION" ]; then sed s/updated/different/; else cat; fi')
        self.env["FILTER_DESTINATION"] = str(self.land)
        index = self.git(self.land, "write-tree")
        result = self.loom_update(shape="uncommitted")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("differ from the verified tree", result.stderr)
        candidate, = self.root.glob("update-tools-loom-*/worktree")
        self.assertEqual((candidate / ".loom/docs/ci-principles.md").read_bytes(), b"updated\n")
        self.assertEqual(self.git(self.land, "write-tree"), index)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)

    def test_loom_refuses_a_local_pin_before_confirmation(self):
        pins = self.land / ".loom/resync-ignore"
        pins.write_text("# Project pins\n")
        self.git(self.land, "add", "--", ".loom/resync-ignore")
        self.git(self.land, "commit", "-qm", "record Loom pin policy")
        pins.write_text("# Project pins\ndocs/ci-principles.md\n")
        self.loom_release("0.20.197", {"ci-principles.md": "updated\n"})
        receipt = (self.land / self.loom_receipt).read_bytes()
        for skip in (True, False):
            with self.subTest(skip=skip):
                result = self.loom_update(shape="uncommitted", skip=skip)
                self.assertEqual((self.docs / "ci-principles.md").read_bytes(), b"installed\n")
                self.assertEqual((self.land / self.loom_receipt).read_bytes(), receipt)
                self.assertIn("docs/ci-principles.md", pins.read_text())
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(".loom/resync-ignore", result.stderr)

    def test_loom_rechecks_pin_changes_before_apply_and_transfer(self):
        self.loom_release("0.20.197", {"ci-principles.md": "updated\n"})
        (self.land / ".git/info").mkdir()
        (self.land / ".git/info/exclude").write_text(".loom/resync-ignore\n")
        receipt = (self.land / self.loom_receipt).read_bytes()
        for timing in ("before_apply_check", "after_apply"):
            with self.subTest(timing=timing):
                result = self.loom_update(
                    shape="uncommitted", runtime=1,
                    **{timing: 'echo docs/ci-principles.md > "$LAND/.loom/resync-ignore"'},
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(".loom/resync-ignore", result.stderr)
                self.assertEqual((self.docs / "ci-principles.md").read_bytes(), b"installed\n")
                self.assertEqual((self.land / self.loom_receipt).read_bytes(), receipt)
                self.assertEqual(any(self.root.glob("update-tools-loom-*/resync-apply.log")), timing == "after_apply")
                (self.land / ".loom/resync-ignore").unlink()

    def test_uncommitted_loom_rechecks_destinations_after_apply(self):
        path = ".loom/docs/ci-principles.md"
        self.loom_release("0.20.197", {Path(path).name: "updated\n"})
        result = self.loom_update(shape="uncommitted", after_apply=(
            f'echo local > "$LAND/{path}"\n'
            f'git -C "$LAND" add -- "{path}"\n'
            f'git -C "$LAND" restore --worktree --source=HEAD -- "{path}"'
        ))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Local changes overlap the update", result.stderr)
        self.assertEqual(self.git(self.land, "show", f":{path}"), "local\n")
        self.assertEqual((self.land / path).read_text(), "installed\n")
        self.assertEqual((self.land / self.loom_receipt).read_text(),
                         self.git(self.land, "show", f"HEAD:{self.loom_receipt}"))

    def prepare_loom_merge_rule(self):
        (self.loom_source / "generate-attributes").touch()
        self.git(self.loom_source, "add", "generate-attributes")
        self.loom_release("0.20.197", {"ci-principles.md": "updated\n"})

    def test_loom_lands_generated_merge_rule(self):
        self.prepare_loom_merge_rule()
        result = self.loom_update(runtime=1)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.land, "show", "HEAD:.gitattributes"),
                         ".loom/install-metadata.json merge=ours\n")

    def test_loom_ignored_merge_rule_prevents_landing(self):
        self.prepare_loom_merge_rule()
        (self.land / ".git/info").mkdir()
        (self.land / ".git/info/exclude").write_text(".gitattributes\n")
        result = self.loom_update()
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(".gitattributes", result.stderr)
        self.assertFalse((self.land / ".gitattributes").exists())
        candidate, = self.root.glob("update-tools-loom-*/worktree")
        self.assertIn("merge=ours", (candidate / ".gitattributes").read_text())

    def test_loom_clean_apply_detects_generated_file_missing_from_recipe(self):
        self.prepare_loom_merge_rule()
        # Model a staging recommendation that omitted a generated file even
        # though it was visible to Git. Dry-run alone would return success.
        result = self.loom_update(after_apply=r"""
sed 's/ \.gitattributes$//' "$STAGING_ROOT/resync-apply.log" > "$STAGING_ROOT/recipe"
mv "$STAGING_ROOT/recipe" "$STAGING_ROOT/resync-apply.log"
""")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("A clean Loom apply still changes these paths", result.stderr)
        self.assertIn("?? .gitattributes", result.stderr)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertFalse((self.land / ".gitattributes").exists())

    def test_loom_checkout_hook_omission_prevents_landing(self):
        path = ".loom/docs/ci-principles.md"
        self.loom_release("0.20.197", {Path(path).name: "updated principles\n"})
        hook = self.hooks / "post-checkout"
        hook.write_text(f"#!/bin/sh\necho note >> {path}\n")
        hook.chmod(0o755)
        result = self.loom_update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("fresh Loom candidate", result.stderr)
        self.assertIn("would update docs/ci-principles.md", result.stdout)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertEqual(self.git(self.land, "show", f"HEAD:{path}"), "installed\n")
        candidate, = self.root.glob("update-tools-loom-*/worktree")
        self.assertEqual((candidate / path).read_text(), "updated principles\n")
        self.assertEqual(self.git(candidate, "show", f":{path}"), "installed\n")

    def test_loom_wrong_receipt_prevents_landing(self):
        self.loom_release("0.20.197", {"ci-principles.md": "updated principles\n"})
        result = self.loom_update(after_apply=(
            'jq --arg old "$(git -C "$SOURCE" rev-parse v0.20.192)" '
            '\'.loom_commit = $old\' "$APPLY/.loom/install-metadata.json" > "$STAGING_ROOT/receipt"\n'
            'mv "$STAGING_ROOT/receipt" "$APPLY/.loom/install-metadata.json"'
        ))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("staged Loom receipt differs", result.stderr)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)

    def test_loom_skip_releases_the_pinned_source(self):
        self.loom_release("0.20.197", {"ci-principles.md": "updated principles\n"})
        skipped = self.loom_update(skip=True)
        self.assertEqual(skipped.returncode, 0, skipped.stderr)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertFalse(list(self.root.glob("update-tools-loom-*")))
        self.assertEqual(self.git(self.loom_source, "worktree", "list", "--porcelain").count("worktree "), 1)

    def test_direct_preflight_preserves_ignored_target(self):
        (self.land / ".git/info/exclude").parent.mkdir(exist_ok=True)
        (self.land / ".git/info/exclude").write_text("update.txt\n")
        target = self.land / "update.txt"
        target.write_text("local\n")
        result = self.run_landing(LANDING_GUIDES[0], PREFLIGHT, "default", direct=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("update.txt", result.stderr)
        self.assertEqual(target.read_text(), "local\n")

    def test_same_sha_branch_switch_refuses_staged_landing(self):
        self.prepare_review(LANDING_GUIDES[0])
        self.git(self.land, "switch", "-q", "main")
        result = self.run_landing(LANDING_GUIDES[1], COMMIT)
        self.assertNotEqual(result.returncode, 0)
        for branch in ("main", "tooling"):
            self.assertEqual(self.git(self.land, "rev-parse", branch).strip(), self.base)
        self.assertEqual(self.git(self.stage, "rev-parse", "HEAD").strip(), self.base)
        self.assertEqual(self.git(self.stage, "show", ":update.txt"), "reviewed\n")

    def test_missing_review_preserves_staged_update(self):
        self.prepare_review(LANDING_GUIDES[0])
        (self.root / "update-tools-review.txt").unlink()
        result = self.run_landing(LANDING_GUIDES[0], COMMIT)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.git(self.stage, "show", ":update.txt"), "reviewed\n")
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)

    def test_hook_staged_blob_survives_landing(self):
        self.checkout_with_hook(stage_note=True)
        (self.stage / "update.txt").write_text("updater\n")
        index_before = self.git(self.stage, "ls-files", "--stage")
        self.assertEqual(self.git(self.stage, "show", ":review-note.txt"), "hook index\n")
        for record in ("WARN: Commit recipe withheld.", "    git --literal-pathspecs add -- update.txt"):
            # The live index must also be checked if the hook's changes were
            # staged after Loom printed a valid recommendation.
            with self.subTest(record=record):
                result = self.landing(record)
                self.assertEqual(self.git(self.stage, "ls-files", "--stage"), index_before)
                self.assertEqual((self.stage / "review-note.txt").read_text(), "hook working tree\n")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(str(self.stage), result.stderr)

    def test_only_updater_paths_are_staged(self):
        self.checkout_with_hook(stage_note=False)
        owned = "payload [ab].txt"
        (self.stage / "retired").unlink()
        for name in (owned, "payload a.txt", "update\nnotes"):
            (self.stage / name).write_text("contents\n")
        # Model a Git caller that exports its own clean index and checkout.
        index = self.land / ".git/index"
        original = index.read_bytes()
        result = self.landing(
            r"    git --literal-pathspecs add -- retired payload\ \[ab\].txt $'update\nnotes'",
            GIT_DIR=str(self.land / ".git"), GIT_WORK_TREE=str(self.land), GIT_INDEX_FILE=str(index),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(index.read_bytes(), original)
        self.assertEqual(
            self.git(self.stage, "diff", "--cached", "--name-only", "-z"),
            owned + "\0retired\0update\nnotes\0",
        )
        self.assertEqual((self.stage / "review-note.txt").read_text(), "hook working tree\n")

    def test_missing_or_incomplete_recipe_preserves_clean_index(self):
        self.checkout_with_hook(stage_note=False)
        (self.stage / "update.txt").touch()
        for record in ("", "    git add -A", "    git --literal-pathspecs add -- update.txt missing"):
            with self.subTest(record=record):
                result = self.landing(record)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.git(self.stage, "diff", "--cached", "--name-only"), "")

    def test_no_resync_output_leaves_hook_file_unstaged(self):
        self.checkout_with_hook(stage_note=False)
        result = self.landing("    (no resync output to commit)")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.stage, "diff", "--cached", "--name-only"), "")

    def test_directory_at_retired_path_is_not_staged_recursively(self):
        self.checkout_with_hook(stage_note=False)
        retired = self.stage / "retired"
        retired.unlink()
        retired.mkdir()
        (retired / "local.txt").write_text("unrelated\n")
        result = self.landing("    git --literal-pathspecs add -- retired")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.git(self.stage, "diff", "--cached", "--name-only"), "")

    def test_direct_preflight_refuses_hidden_paths(self):
        for flag in ("--assume-unchanged", "--skip-worktree"):
            with self.subTest(flag=flag):
                self.git(self.land, "update-index", flag, "retired")
                (self.land / "retired").write_text("local\n")
                result = self.run_landing(LANDING_GUIDES[0], PREFLIGHT, "default", direct=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("retired", result.stderr)
                self.assertEqual((self.land / "retired").read_text(), "local\n")
                self.assertFalse((self.land / ".git/update-tools-run").exists())
                self.git(self.land, "update-index", flag.replace("--", "--no-"), "retired")

    def full_installer(self, content, *, shape="default"):
        # No write plan and no resync helper: the recipes choose APPLY.
        block = "UPDATE_PATHS=() RESYNC=()\n" + recipe(PREFLIGHT, LANDING_GUIDES[0]) + 'printf "APPLY_IS=%s\\n" "$APPLY"\n'
        setup = 'LAND=$1 APPLY=$1 LAND_SHAPE=$2 DEFAULT=main UPDATE_CONFIRMED=1 MSG="update tools"\n'

        def run(script, apply):
            return subprocess.run(
                ["bash", "-c", setup.replace("APPLY=$1", "APPLY=$3") + script, "_", self.land, shape, apply],
                cwd=self.land, capture_output=True, text=True, env=self.env,
            )

        result = run(block, self.land)
        self.assertEqual(result.returncode, 0, result.stderr)
        apply = Path(result.stdout.rsplit("APPLY_IS=", 1)[1].strip())
        self.assertNotEqual(apply, self.land)
        (apply / "update.txt").write_text(content)
        for marker in (STAGE, REVIEW, COMMIT):
            result = run(recipe(marker, LANDING_GUIDES[0]), apply)
            if result.returncode:
                break
        return result, apply

    def test_resync_with_unknown_write_set_stops_before_direct_apply(self):
        script = ('LAND=$PWD APPLY=$PWD LAND_SHAPE=feature UPDATE_CONFIRMED=1 UPDATE_PATHS=() RESYNC=(resync)\n'
                  + recipe(PREFLIGHT, LANDING_GUIDES[0]) + '\ntouch "$LAND/applied"')
        result = subprocess.run(["bash", "-c", script], cwd=self.land, env=self.env,
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("known write set", result.stderr)
        self.assertFalse((self.land / "applied").exists())
        self.assertFalse((self.land / ".git/update-tools-run").exists())

    def test_full_installer_refuses_new_ignored_payload(self):
        (self.land / ".git/info").mkdir(exist_ok=True)
        (self.land / ".git/info/exclude").write_text("update.txt\n")
        result, apply = self.full_installer("release\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("update.txt", result.stderr)
        self.assertEqual((apply / "update.txt").read_text(), "release\n")
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertFalse((self.land / "update.txt").exists())

    def test_full_installer_rejects_checkout_hook_output_before_apply(self):
        hook = self.hooks / "post-checkout"
        (self.land / ".git/info").mkdir(exist_ok=True)
        (self.land / ".git/info/exclude").write_text("ignored-note\n")
        for change in ("echo hook >> retired", "echo hook >> retired && git add retired",
                       "echo hook > ignored-note", "echo hook > untracked-note"):
            with self.subTest(change=change):
                hook.write_text("#!/bin/sh\n" + change + "\n")
                hook.chmod(0o755)
                script = ('LAND=$PWD APPLY=$PWD LAND_SHAPE=default UPDATE_CONFIRMED=1 UPDATE_PATHS=() RESYNC=()\n'
                          + recipe(PREFLIGHT, LANDING_GUIDES[0]) + '\ntouch "$APPLY/installer-ran"')
                result = subprocess.run(["bash", "-c", script], cwd=self.land, env=self.env,
                                        capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("worktree", result.stderr)
                self.assertFalse(list(self.land.glob(".git/update-tools-isolated.*/worktree/installer-ran")))
                self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)

    def test_full_installer_preserves_ignored_local_file(self):
        (self.land / ".git/info").mkdir(exist_ok=True)
        (self.land / ".git/info/exclude").write_text("update.txt\n")
        target = self.land / "update.txt"
        target.write_text("local\n")
        result, apply = self.full_installer("release\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("update.txt", result.stderr)
        self.assertEqual(target.read_text(), "local\n")
        self.assertEqual((apply / "update.txt").read_text(), "release\n")
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)

    def test_full_installer_preserves_untracked_local_file(self):
        target = self.land / "update.txt"
        target.write_text("local\n")
        result, apply = self.full_installer("release\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(target.read_text(), "local\n")
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertEqual(self.git(apply, "show", "HEAD:update.txt"), "release\n")

    def test_full_installer_lands_from_private_checkout(self):
        note = self.land / "review-note.txt"
        note.write_text("still editing\n")
        result, apply = self.full_installer("release\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.land, "diff", "--name-only", self.base, "HEAD"), "update.txt\n")
        self.assertEqual(note.read_text(), "still editing\n")
        self.assertFalse(apply.parent.exists())

    def test_pre_confirmation_check_does_not_reserve_direct_checkout(self):
        for guide in LANDING_GUIDES:
            result = self.run_landing(guide, PREFLIGHT, "default", direct=True, UPDATE_CONFIRMED="0")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((self.land / ".git/update-tools-run").exists())
        result = self.direct_update(LANDING_GUIDES[0], "default")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_second_run_cannot_take_over_a_reserved_checkout(self):
        record = self.land / ".git/update-tools-run/update-tools-paths.z"
        first = self.run_landing(LANDING_GUIDES[0], PREFLIGHT, "default", direct=True)
        self.assertEqual(first.returncode, 0, first.stderr)
        owner = first.stdout.strip().removeprefix("RUN_ID=")
        saved = record.read_bytes()
        # A second invocation has no RUN_ID. It may not preview over, or land, the first.
        for marker in (PREFLIGHT, STAGE, REVIEW, COMMIT):
            with self.subTest(marker=marker):
                result = self.run_landing(LANDING_GUIDES[1], marker, "default", direct=True, RUN_ID="")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(record.read_bytes(), saved)
        (self.land / "update.txt").write_text("updater\n")
        for marker in (STAGE, REVIEW, COMMIT):
            result = self.run_landing(LANDING_GUIDES[0], marker, "default", direct=True, RUN_ID=owner)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(record.parent.exists())

    def prepare_repo_resync(self):
        """Two source revisions and a consumer with mirrored receipts and an instruction symlink."""
        self.source = self.root / "Repo Skills"
        self.git(self.land, "clone", "--quiet", str(self.land), str(self.source))
        self.git(self.source, "config", "user.name", "Fixture")
        self.git(self.source, "config", "user.email", "test@example.org")
        for version in ("1.0", "2.0"):
            (self.source / "VERSION").write_text(version + "\n")
            (self.source / "payload.md").write_text(version + "\n")
            self.git(self.source, "add", "VERSION", "payload.md")
            self.git(self.source, "commit", "-qm", "release " + version)
            self.git(self.source, "tag", "v" + version)
        self.git(self.source, "switch", "-q", "--detach", "v1.0")

        self.resync = self.land / ".claude/skills/repo/scripts/resync-installed.sh"
        self.resync.parent.mkdir(parents=True)
        # This updater reports CLAUDE.md but writes its target. It also
        # writes a release-specific payload and a machine-local sidecar.
        self.resync.write_text("""#!/usr/bin/env bash
set -eu
[[ "$1" = --source && "$3" = --target ]]
source_dir=$2
cd "$4"
version=$(cat "$source_dir/VERSION")
stamp=$(git -C "$source_dir" rev-parse --short HEAD)
if [[ "${5:-}" = --dry-run ]]; then
  drift=0
  for path in CLAUDE.md payload.md; do
    input=VERSION
    if [[ "$path" = payload.md ]]; then input=payload.md; fi
    if ! cmp -s "$source_dir/$input" "$path"; then echo "  would sync $path"; drift=2; fi
  done
  if [[ -e retired ]]; then echo '  would drop retired/  (retired)'; drift=2; fi
  if [[ "$version" = 2.0 && ! -f extra ]]; then echo '  would add extra'; drift=2; fi
  exit "$drift"
fi
cat "$source_dir/VERSION" > CLAUDE.md
cp "$source_dir/payload.md" payload.md
if ! grep -Fxq keep.md .repo/resync-ignore .claude/skills/repo/resync-ignore 2>/dev/null; then cp "$source_dir/VERSION" keep.md; fi
[[ "$version" != 2.0 ]] || cp "$source_dir/VERSION" extra
rm -f retired/note
for receipt in .{claude,agents}/skills/repo/install-metadata.json; do
  printf '{"version":"%s","commit":"%s"}\\n' "$version" "$stamp" > "$receipt"
done
printf '%s\\n' "$source_dir" > .claude/skills/repo/.install-local.json
""")
        self.resync.chmod(0o755)
        self.receipts = [f".{runtime}/skills/repo/install-metadata.json" for runtime in ("claude", "agents")]
        for receipt in self.receipts:
            file = self.land / receipt
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text('{"version":"0.9","commit":"deadcafe"}\n')
        (self.land / "AGENTS.md").write_text("0.9\n")
        (self.land / "CLAUDE.md").symlink_to("AGENTS.md")
        (self.land / "payload.md").write_text("0.9\n")
        (self.land / "retired").unlink()
        (self.land / "retired").mkdir()
        (self.land / "retired/note").write_text("installed\n")
        (self.land / ".repo").mkdir()
        (self.land / ".repo/resync-ignore").write_text("keep.md\n")
        (self.land / "keep.md").write_text("consumer patch\n")
        self.git(self.land, "add", "-A")
        self.git(self.land, "commit", "-qm", "installed release")
        self.base = self.git(self.land, "rev-parse", "HEAD").strip()

    def source_remote(self, source, default):
        """Publish the selected commit as the remote's default branch."""
        remote = self.root / (source.name + "-upstream.git")
        self.git(source, "init", "--bare", "--quiet", "-b", "main", str(remote))
        if "origin" in self.git(source, "remote").splitlines():
            self.git(source, "remote", "set-url", "origin", str(remote))
        else:
            self.git(source, "remote", "add", "origin", str(remote))
        self.git(source, "push", "-q", "origin", f"{default}:refs/heads/main")
        self.git(source, "remote", "set-head", "origin", "main")

    def tool_update(self, tool_root, source, *, shape="default", runtime=0,
                    after_report="", before_apply_check="", after_confirmation="", after_apply="", skip=False):
        update, landing = GUIDES[runtime], LANDING_GUIDES[runtime]
        if not (self.root / (source.name + "-upstream.git")).exists():
            self.source_remote(source, "HEAD")
        report = recipe("refs/remotes/origin/HEAD^{commit}", VERSION_GUIDES[runtime]).replace("<source>", "$SOURCE")
        setup = recipe("STAGING_ROOT=", update).replace("<tool-root>", tool_root).replace("<source>", "$SOURCE")
        cleanup = recipe('worktree remove "$REPO_RUN/source"', update)
        blocks = [
            "set -eu", 'LAND=$PWD CUR=feature DEFAULT=main MSG="update tool"', report, after_report,
            recipe(PIN_CHECK, landing), setup,
            recipe('> "$PREVIEW_DIR/would-update.txt"', update), recipe(PREFLIGHT, landing),
        ]
        if not skip:
            blocks.extend([
                "UPDATE_CONFIRMED=1", before_apply_check, recipe(PREFLIGHT, landing), after_confirmation,
                recipe("# apply after the confirmation", update), after_apply,
            ])
            blocks.append(recipe(STAGE, landing))
            if shape != "uncommitted":
                blocks.extend([recipe(REVIEW, landing), recipe(COMMIT, landing)])
        blocks.append(cleanup)
        return subprocess.run(["bash", "-c", "\n".join(blocks)], cwd=self.land, capture_output=True, text=True,
                              env={**self.env, "LAND_SHAPE": shape, "SOURCE": str(source)})

    def repo_update(self, **options):
        return self.tool_update(".claude/skills/repo", self.source, **options)

    def loom_update(self, **options):
        return self.tool_update(".loom", self.loom_source, **options)

    def check_same_version_branches(self, source, source_file, installed_file, receipts, update):
        reported = self.git(source, "rev-parse", "HEAD").strip()
        expected = (source / source_file).read_bytes()
        self.source_remote(source, reported)
        self.git(source, "switch", "-qc", "maintenance")
        (source / source_file).write_text("maintenance branch payload\n")
        self.git(source, "commit", "-qam", "maintenance payload at the same version")
        self.git(source, "push", "-qu", "origin", "maintenance")
        self.assertEqual(self.git(source, "status", "--porcelain"), "")
        # The default remote ref also moves after step 2. Only the commit
        # captured for the report still identifies the selected payload.
        result = update(after_report='git -C "$SOURCE" push -q origin HEAD:main')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.land, "show", f"HEAD:{installed_file}").encode(), expected)
        for receipt, key in receipts:
            stamp = json.loads(self.git(self.land, "show", f"HEAD:{receipt}"))[key]
            self.assertEqual(self.git(source, "rev-parse", stamp).strip(), reported)
        self.assertIn(f"({reported})", result.stdout)
        self.assertEqual(self.git(source, "branch", "--show-current").strip(), "maintenance")

    def test_loom_lands_the_reported_commit_from_a_clean_maintenance_branch(self):
        self.loom_release("0.20.197", {"ci-principles.md": "default branch payload\n"})
        self.check_same_version_branches(
            self.loom_source, "defaults/docs/ci-principles.md", ".loom/docs/ci-principles.md",
            [(self.loom_receipt, "loom_commit")], self.loom_update,
        )

    def test_repo_lands_the_reported_commit_from_a_clean_maintenance_branch(self):
        self.prepare_repo_resync()
        self.check_same_version_branches(
            self.source, "payload.md", "payload.md", [(path, "commit") for path in self.receipts],
            self.repo_update,
        )

    def link_pins(self, pin, contents):
        pins = self.land / pin
        pins.unlink(missing_ok=True)
        directory = self.land / "config"
        directory.mkdir(exist_ok=True)
        target = directory / "project pins"
        target.write_bytes(contents)
        (directory / "active").symlink_to(target.name)
        pins.symlink_to(os.path.relpath(directory / "active", pins.parent))
        self.git(self.land, "add", "-A")
        self.git(self.land, "commit", "-qm", "shared pin policy")
        return target

    def check_linked_pin_edit(self, pin, entry, installed, receipts, update):
        target = self.link_pins(pin, b"# project pins\n")
        original = {path: (self.land / path).read_bytes() for path in [installed, *receipts]}
        base = self.git(self.land, "rev-parse", "HEAD")
        index = self.git(self.land, "write-tree")
        target.write_text(entry + "\n")
        # A new pin is visible only through the tracked target, before preview.
        for skip in (True, False):
            with self.subTest(skip=skip):
                result = update(shape="uncommitted", skip=skip)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(pin, result.stderr)
                self.assertIn("project pins", result.stderr)
                for path, contents in original.items():
                    self.assertEqual((self.land / path).read_bytes(), contents, path)
                self.assertEqual(self.git(self.land, "rev-parse", "HEAD"), base)
                self.assertEqual(self.git(self.land, "write-tree"), index)
        # With the same bytes committed, the isolated updater can honor the pin.
        self.git(self.land, "commit", "-qam", "pin project file")
        result = update(runtime=1)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.land / installed).read_bytes(), original[installed])
        for receipt in receipts:
            self.assertNotEqual((self.land / receipt).read_bytes(), original[receipt])

    def test_loom_honors_the_effective_symlinked_pins(self):
        self.loom_release("0.20.197", {"ci-principles.md": "new release\n"})
        self.check_linked_pin_edit(
            ".loom/resync-ignore", "docs/ci-principles.md", ".loom/docs/ci-principles.md",
            [self.loom_receipt], self.loom_update,
        )

    def test_repo_honors_the_effective_symlinked_pins(self):
        self.prepare_repo_resync()
        self.check_linked_pin_edit(".repo/resync-ignore", "keep.md", "keep.md", self.receipts, self.repo_update)

    def test_pin_edits_after_preview_stop_transfer_and_fast_forward(self):
        self.prepare_repo_resync()
        (self.land / ".repo/resync-ignore").write_text("")
        target = self.link_pins(".claude/skills/repo/resync-ignore", b"# legacy pins\n")
        base = self.git(self.land, "rev-parse", "HEAD")
        receipt = (self.land / self.receipts[0]).read_bytes()
        for timing in ("before_apply_check", "after_apply", "commit_hook"):
            with self.subTest(timing=timing):
                edit = 'echo keep.md > "$LAND/config/project pins"'
                if timing == "commit_hook":
                    hook = self.hooks / "post-commit"
                    hook.write_text(f'#!/bin/sh\necho keep.md > "{target}"\n')
                    hook.chmod(0o755)
                    options = {"shape": "default"}
                else:
                    options = {"shape": "uncommitted", timing: edit}
                result = self.repo_update(**options)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(".claude/skills/repo/resync-ignore", result.stderr)
                self.assertEqual(target.read_bytes(), b"keep.md\n")
                self.assertEqual((self.land / "keep.md").read_bytes(), b"consumer patch\n")
                self.assertEqual((self.land / self.receipts[0]).read_bytes(), receipt)
                self.assertEqual(self.git(self.land, "rev-parse", "HEAD"), base)
                target.write_bytes(b"# legacy pins\n")

    def test_loom_checks_the_pins_read_in_the_apply_checkout(self):
        self.loom_release("0.20.197", {"ci-principles.md": "updated\n"})
        target = self.link_pins(".loom/resync-ignore", b"docs/ci-principles.md\n")
        base = self.git(self.land, "rev-parse", "HEAD")
        hook = self.hooks / "post-checkout"
        hook.write_text('#!/bin/sh\n: > "config/project pins"\n')
        hook.chmod(0o755)
        result = self.loom_update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(".loom/resync-ignore", result.stderr)
        self.assertEqual(target.read_bytes(), b"docs/ci-principles.md\n")
        self.assertEqual((self.docs / "ci-principles.md").read_bytes(), b"installed\n")
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD"), base)

    def test_pin_target_bytes_are_verified_even_when_git_reports_clean(self):
        self.loom_release("0.20.197", {"ci-principles.md": "updated\n"})
        target = self.link_pins(".loom/resync-ignore", b"# project pins\n")
        info = self.land / ".git/info"
        info.mkdir(exist_ok=True)
        (info / "attributes").write_text('config/** text eol=crlf filter=pincomments\n')
        self.git(self.land, "config", "filter.pincomments.clean", "sed -n '/^#/p'")
        index = self.git(self.land, "write-tree")
        target.write_bytes(b"# project pins\r\n")
        self.git(self.land, "add", "--", str(target))
        self.assertEqual(self.git(self.land, "status", "--porcelain"), "")
        current = self.loom_update(shape="uncommitted", skip=True)
        self.assertEqual(current.returncode, 0, current.stderr)
        target.write_bytes(b"# project pins\r\ndocs/ci-principles.md\r\n")
        self.git(self.land, "add", "--", str(target))
        self.assertEqual(self.git(self.land, "status", "--porcelain"), "")
        self.assertEqual(self.git(self.land, "write-tree"), index)
        changed = self.loom_update(shape="uncommitted")
        self.assertNotEqual(changed.returncode, 0)
        self.assertIn(".loom/resync-ignore", changed.stderr)
        self.assertEqual((self.docs / "ci-principles.md").read_bytes(), b"installed\n")

    def test_unverifiable_pin_links_stop_before_confirmation(self):
        self.loom_release("0.20.197", {"ci-principles.md": "updated\n"})
        pin = self.land / ".loom/resync-ignore"
        outside = self.root / "outside"
        outside.write_text("docs/ci-principles.md\n")
        for target in ("../../outside", "../missing", "resync-ignore"):
            with self.subTest(target=target):
                pin.unlink(missing_ok=True)
                pin.symlink_to(target)
                self.git(self.land, "add", "--", ".loom/resync-ignore")
                self.git(self.land, "commit", "-qm", "unverifiable pin policy")
                result = self.loom_update(shape="uncommitted", skip=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(".loom/resync-ignore", result.stderr)
                self.assertEqual((self.docs / "ci-principles.md").read_text(), "installed\n")

    def test_source_move_cannot_change_confirmed_release_or_omit_symlink_target(self):
        self.prepare_repo_resync()
        result = self.repo_update(after_confirmation='git -C "$SOURCE" switch -q --detach v2.0')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.land, "status", "--porcelain"), "")
        fresh = self.root / "fresh"
        self.git(self.land, "clone", "-q", str(self.land), str(fresh))
        self.assertTrue((fresh / "CLAUDE.md").is_symlink())
        self.assertEqual((fresh / "AGENTS.md").read_text(), "1.0\n")
        self.assertEqual((fresh / "payload.md").read_text(), "1.0\n")
        self.assertFalse((fresh / "extra").exists())
        self.assertFalse((fresh / "retired/note").exists())
        for receipt in self.receipts:
            meta = json.loads((fresh / receipt).read_text())
            self.assertEqual(meta["version"], "1.0")
            self.assertEqual(self.git(self.source, "rev-parse", meta["commit"]), self.git(self.source, "rev-parse", "v1.0"))
        self.assertFalse(list((self.land / ".git").glob("update-tools-*")))

    def test_ignored_repo_creation_prevents_landing(self):
        self.prepare_repo_resync()
        self.git(self.source, "switch", "-q", "--detach", "v2.0")
        (self.land / ".git/info").mkdir(exist_ok=True)
        (self.land / ".git/info/exclude").write_text("extra\n")
        result = self.repo_update(runtime=1)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("extra is ignored", result.stderr)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertEqual(self.git(self.land, "status", "--porcelain"), "")
        self.assertFalse((self.land / "extra").exists())

    def test_direct_update_preserves_dirty_managed_file(self):
        self.prepare_repo_resync()
        # Working content can coincide with the incoming release and hide an
        # update. Include the symlink referent, a nested retirement and pins.
        for path in ("payload.md", "AGENTS.md", "retired/note", self.receipts[0], ".repo/resync-ignore"):
            local = self.land / path
            previous = local.read_bytes()
            local.write_text("1.0\n")
            for shape, runtime in (("default", 0), ("uncommitted", 1)):
                with self.subTest(path=path, shape=shape):
                    result = self.repo_update(shape=shape, runtime=runtime)
                    self.assertNotEqual(result.returncode, 0)
                    diagnostic = "Cannot verify " if path == ".repo/resync-ignore" else "Local change overlaps the update at "
                    self.assertIn(diagnostic + path, result.stderr)
                    self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
                    self.assertEqual(local.read_text(), "1.0\n")
                    self.assertEqual(self.git(self.land, "diff", "--cached", "--name-only"), "")
            local.write_bytes(previous)

    def test_repo_rechecks_pins_before_landing(self):
        self.prepare_repo_resync()
        result = self.repo_update(after_confirmation=': > "$LAND/.repo/resync-ignore"')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(".repo/resync-ignore", result.stderr)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertEqual(self.git(self.land, "show", "HEAD:keep.md"), "consumer patch\n")
        self.assertEqual(self.git(self.land, "show", "HEAD:.repo/resync-ignore"), "keep.md\n")
        self.assertEqual((self.land / ".repo/resync-ignore").read_text(), "")

    def test_repo_skip_releases_preview_for_the_next_update(self):
        self.prepare_repo_resync()
        result = self.repo_update(skip=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertFalse(list((self.land / ".git").glob("update-tools-*")))
        self.assertEqual(self.git(self.source, "worktree", "list", "--porcelain").count("worktree "), 1)
        result = self.repo_update(runtime=1)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_repo_requires_matching_staged_receipts(self):
        self.prepare_repo_resync()
        result = self.repo_update(after_apply='git -C "$APPLY" restore .agents/skills/repo/install-metadata.json')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Receipt " + self.receipts[1], result.stderr)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)

    def test_fresh_candidate_detects_omitted_content(self):
        self.prepare_repo_resync()
        # A clean filter can make the index agree with status while a fresh
        # checkout has different bytes from those the updater just wrote.
        (self.land / ".gitattributes").write_text("payload.md filter=oldrelease\n")
        self.git(self.land, "add", ".gitattributes")
        self.git(self.land, "commit", "-qm", "configure payload filter")
        self.git(self.land, "config", "filter.oldrelease.clean", "sed s/1.0/0.9/")
        base = self.git(self.land, "rev-parse", "HEAD")
        result = self.repo_update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("fresh candidate", result.stderr)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD"), base)

    def test_uncommitted_repo_update_transfers_payload_and_preserves_index(self):
        self.prepare_repo_resync()
        note = self.land / "note"
        note.write_text("staged\n")
        self.git(self.land, "add", "note")
        note.write_text("still editing\n")
        index = self.git(self.land, "write-tree")
        result = self.repo_update(shape="uncommitted", runtime=1)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.land, "write-tree"), index)
        self.assertEqual(self.git(self.land, "rev-parse", "HEAD").strip(), self.base)
        self.assertEqual((self.land / "AGENTS.md").read_text(), "1.0\n")
        self.assertEqual((self.land / "payload.md").read_text(), "1.0\n")
        self.assertTrue((self.land / "CLAUDE.md").is_symlink())
        self.assertFalse((self.land / "retired/note").exists())
        self.assertEqual(note.read_text(), "still editing\n")
        self.assertFalse(list((self.land / ".git").glob("update-tools-*")))
