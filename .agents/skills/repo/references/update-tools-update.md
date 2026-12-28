# `/repo:update-tools` Reference — Update (step 4)

Companion to `commands/repo/update-tools.md` (step 4). Read this before running step 4 of the command, before the first `--dry-run`. Follow the inline order, including the confirmation gates and pre-apply path check, before applying.

**Never offer a dev-mode tool (step 1/3) an update here — not even when its
source clone reports behind in step 3.** There is nothing to update: the
installed files already are the source clone. Running an installer/updater
over a dev install anyway would replace its symlinks with rendered copies,
silently ending the live-editing setup `--dev` exists to provide, with no
signal to the operator that it happened — exactly the harm this whole check
exists to prevent. If the report showed the source clone behind its remote,
the fix is a plain `git -C <source> pull` on that clone, run by the operator
directly — outside this update flow, not through it.

**Commit drift is offered on exactly the same terms as version drift.** A tool
reported `current, but N commits behind source HEAD` (step 3) goes into the same
confirmation prompt as a `STALE` one, with its distance shown, and is updated
only if the user approves it. The update mechanism does not care which signal
triggered it: the resync/installer paths below are idempotent and re-runnable
(Safety Rule 2) and they install whatever is at the source clone's
`origin/HEAD` — which *is* the unreleased work the commit-drift row is
reporting. Two things do not change: it is never auto-applied just because an
unchanged version number makes it look like a no-op (Safety Rule 1 applies
unchanged — it is a real code change), and a tool whose commit drift came back
**unknown** is never offered an update on that basis, because nothing was
actually compared.

**Frozen components are the one status an ordinary re-run does NOT fix, so
report the trade-off instead of quietly escalating.** A skill lands in
`skipped_overrides` precisely because the consumer edited it; the installer's
default is to preserve that edit, and re-running the installer without
`--force` skips it again and reports the identical status next pass. Only
`<source>/scripts/install-anvil.sh --force <this-repo>` overwrites it — and `--force` is
**global, not per-skill**: it overwrites *every* consumer-modified skill body
plus the lib override assets, with no undo. So for a tool reported
`current, but N skill(s) frozen behind`:

- Offer the plain (non-`--force`) re-run only if the status line also
  reports commit drift (`; also M commits behind source HEAD`) — that still upgrades the unmodified components, and leaves the
  frozen ones exactly where they were.
- Never add `--force` on your own initiative, and never treat a frozen count as
  license to escalate. Surface the choice explicitly, with the per-skill frozen
  versions from step 3 and the preview command, and let the operator decide
  which local edits they are willing to lose:

  ```bash
  # Preview exactly what --force would overwrite, per frozen skill:
  diff -ru <source>/anvil/skills/<name> <this-repo>/.anvil/skills/<name>
  ```

- A frozen component the operator intends to keep edited is a legitimate steady
  state, not a defect. Say so rather than re-reporting it as an action item
  every pass: the value of the row is that the gap is *visible*, not that it
  must be closed. It belongs in the report unconditionally, but in the
  confirmation prompt only as information unless the operator asks for
  `--force`.

#### Select the landing checkout before anything is previewed, applied or staged

Select **one destination checkout** for the whole update. Its location depends on the branch
`<this-repo>` is on, on push protection and on `--branch`. Decide it here,
once, **before the first `--dry-run`**, and run the rest of step 4 and all of
step 5 against the result — `$LAND`. Deciding after the update had run is
what let an explicit `--branch` from a feature checkout commit on the
feature branch (the flag only fed the protection detector, and the detector
was consulted only when the current branch *was* the default), and what
stranded the updater's changes in `<this-repo>` while the commit went to a
worktree (repo#1404).

Detect whether `<this-repo>`'s own default branch is push-protected,
mirroring `.loom/scripts/land-resync-commit.sh`'s
`default_branch_requires_pr()` exactly — same fail-closed-on-error /
fail-open-when-undetectable split, same `PROTECTION_SOURCE` side effect
(lines 598–625 as of commit `082176e`). Reuse the *pattern* here; this
command does not source that script:

```bash
DEFAULT=$(git -C <this-repo> symbolic-ref --quiet --short refs/remotes/origin/HEAD | sed 's#^origin/##')
DEFAULT=${DEFAULT:-main}
CUR=$(git -C <this-repo> symbolic-ref --short HEAD)

# Try the rulesets API, fall back to legacy branch protection, and treat
# ANY API failure or unparseable answer as protected — never assume
# unprotected on ambiguity. {owner}/{repo} here is gh's own placeholder for
# *this* repo's `origin` remote (the consumer being updated) — resolved
# from cwd, exactly like step 1's tool discovery. Do NOT substitute the
# tool-source-repo slug step 2's version check reads; that is a different
# repo answering a different question.
#
# Records WHY in PROTECTION_SOURCE at each protected return, so step 5's
# report can name the reason instead of just "protected" (same side effect,
# same strings as the mirrored function).
PROTECTION_SOURCE=""
default_branch_requires_pr() {
  if [ "$FORCE_BRANCH" = "1" ]; then
    PROTECTION_SOURCE="--branch forced the branch + PR path (detection skipped)"
    return 0
  fi
  # Fail OPEN in the two cases where detection cannot run *at all*, exactly
  # as the mirrored function does — a Gitea forge, or no `gh` on PATH.
  # This is deliberate, not an oversight: these are the scenarios `--branch`
  # exists for, and failing closed here would both diverge silently from
  # land-resync-commit.sh and make the flag redundant (every non-GitHub repo
  # would take the branch + PR path whether or not it needed one).
  case "$(printf '%s' "${LOOM_FORGE_TYPE:-}" | tr '[:upper:]' '[:lower:]')" in
    gitea) return 1 ;;                         # fail open — pass --branch if it does need a PR
  esac
  command -v gh >/dev/null 2>&1 || return 1    # fail open — same reason
  # From here on the forge *was* asked, so an unhelpful answer fails CLOSED.
  local rule_types
  if ! rule_types="$(cd <this-repo> && gh api "repos/{owner}/{repo}/rules/branches/$DEFAULT" --jq '.[].type' 2>/dev/null)"; then
    PROTECTION_SOURCE="rules API call failed — assumed protected (fail closed)"
    return 0
  fi
  if grep -qvE '^[A-Za-z0-9_]*$' <<< "$rule_types"; then
    PROTECTION_SOURCE="rules API answer unparseable — assumed protected (fail closed)"
    return 0
  fi
  if grep -qxE 'pull_request|required_status_checks' <<< "$rule_types"; then
    PROTECTION_SOURCE="ruleset rule(s): $(grep -xE 'pull_request|required_status_checks' <<< "$rule_types" | tr '\n' ' ' | sed 's/ $//')"
    return 0
  fi
  local legacy
  legacy="$(cd <this-repo> && gh api "repos/{owner}/{repo}/branches/$DEFAULT/protection" \
    --jq '[.required_pull_request_reviews, .required_status_checks] | map(select(. != null)) | length' 2>/dev/null || true)"
  if [[ "$legacy" =~ ^[0-9]+$ && "$legacy" -gt 0 ]]; then
    PROTECTION_SOURCE="legacy branch protection (PR reviews / status checks required)"
    return 0
  fi
  return 1   # the forge definitively answered "no rules"
}
```

`FORCE_BRANCH=1` is what `--branch` sets — the escape hatch for exactly the
two fail-open cases above, where the detection cannot run at all (a
non-GitHub remote with no `gh api` to answer it, or a Gitea forge). On
those remotes the detector reports "unprotected" because it has no evidence
either way, so `--branch` is how the operator supplies that evidence by
hand and forces the branch + PR path.

Now choose the checkout, in this priority order: `--branch` wins from
**either** branch; a feature checkout keeps its ordinary path only when the
flag is absent; an ordinary default-branch call still gets the protection
check; and `--no-commit` / `--stage-only` (`NO_COMMIT=1`) lands nothing, so
it selects nothing:

```bash
# Select the destination whose branch will receive the reviewed tree.
LAND="<this-repo>"
if [ "${NO_COMMIT:-0}" = "1" ]; then
  LAND_SHAPE="uncommitted"        # --no-commit / --stage-only: nothing is landed
elif [ "${FORCE_BRANCH:-0}" = "1" ]; then
  default_branch_requires_pr      # FORCE_BRANCH short-circuits it: "protected", with PROTECTION_SOURCE set
  LAND_SHAPE="tooling"            # --branch wins from EITHER branch
elif [ "$CUR" != "$DEFAULT" ]; then
  LAND_SHAPE="feature"            # on a feature branch, no --branch: commit right here
elif default_branch_requires_pr; then
  LAND_SHAPE="tooling"            # on the default branch, and it is protected
else
  LAND_SHAPE="default"            # on the default branch, unprotected: land on it
fi

if [ "$LAND_SHAPE" = "tooling" ]; then
  WANT_BRANCH="tooling/update-<tool>-<new>"   # requested name; may be rewritten below
  git -C <this-repo> fetch origin "$DEFAULT" --quiet
  if [ -x <this-repo>/.loom/scripts/worktree.sh ] && [ -n "${ISSUE_NUMBER:-}" ]; then
    # A Loom-managed repo, and this run is already attached to a real issue
    # number: use the repo's own worktree helper — never a bare
    # `git worktree add` — it is what writes the `.loom-managed` sentinel
    # that authorizes later cleanup. Do not invent an issue number to
    # unlock this arm; the ordinary ad hoc invocation has none.
    #
    # Ask for JSON and take the path the helper REPORTS. Its directory is
    # not always `.loom/worktrees/issue-$ISSUE_NUMBER`: under an external
    # worktree root (`worktree.root`, LOOM_WORKTREE_ROOT) it is namespaced
    # as `.loom/worktrees/<repo-basename>/issue-$ISSUE_NUMBER`, and a path
    # reconstructed from the number does not exist (repo#1404).
    #
    # NOTE: worktree.sh ALWAYS rewrites a custom branch argument to
    # `feature/<arg>` (BRANCH_NAME="feature/$CUSTOM_BRANCH", and it prints
    # "Custom branch '…' resolved to '…' (feature/ prefix applied)"), so the
    # branch this creates is `feature/tooling/update-<tool>-<new>`, NOT the
    # name passed in — read the real one below, never $WANT_BRANCH.
    if ! WT_JSON="$(<this-repo>/.loom/scripts/worktree.sh --json "$ISSUE_NUMBER" "$WANT_BRANCH")"; then
      echo "ERROR: worktree.sh could not prepare the tooling worktree for issue $ISSUE_NUMBER — stopping before any update." >&2
      exit 1
    fi
    WT="$(printf '%s\n' "$WT_JSON" | jq -r '.worktreePath // empty' 2>/dev/null)"
  else
    # No issue number in scope (the normal case for an ad hoc
    # /repo:update-tools run): a plain worktree following the same
    # conventions the helper would use — off origin/$DEFAULT, not off
    # local $DEFAULT, under .loom/worktrees/ when this is a Loom-managed
    # repo, otherwise a sibling scratch directory. `git worktree add -b`
    # takes the name literally — no prefix is applied on this path.
    WT_ROOT="<this-repo>/.loom/worktrees"; [ -d "<this-repo>/.loom" ] || WT_ROOT="/tmp"
    WT="$WT_ROOT/tooling-update-<tool>-<new>"
    git -C <this-repo> worktree add -b "$WANT_BRANCH" "$WT" "origin/$DEFAULT" \
      || { echo "ERROR: could not create the tooling worktree $WT — stopping before any update." >&2; exit 1; }
  fi
  # Either arm: $WT must be an existing checkout that is its own repo root.
  # `git -C` on any other existing directory under <this-repo> walks UP into
  # <this-repo>, and the commit would land on whatever branch it is on — the
  # very thing the tooling shape exists to avoid.
  if [ ! -d "$WT" ] || [ "$(cd "$WT" && pwd -P)" != "$(git -C "$WT" rev-parse --show-toplevel 2>/dev/null)" ]; then
    echo "ERROR: no usable tooling worktree at '$WT' — stopping before any update." >&2
    exit 1
  fi
  # The two paths above end up with differently-shaped branch names
  # (`feature/tooling/update-…` vs. `tooling/update-…`). Never reuse
  # $WANT_BRANCH for the push or the PR — ask the worktree what it is
  # actually on, which also covers worktree.sh's "directory already exists"
  # fast path (it reuses that worktree's current branch, typically
  # `feature/issue-$ISSUE_NUMBER`, and creates nothing new):
  BRANCH="$(git -C "$WT" symbolic-ref --short HEAD)"
  # …and because of that fast path the answer must be CHECKED, not just read
  # (repo#1611). When `.loom/worktrees/issue-$ISSUE_NUMBER` already exists,
  # worktree.sh hands it back as is — on whatever branch it is on,
  # `feature/issue-$ISSUE_NUMBER` typically — while its JSON still reports
  # the REQUESTED name under `branchName`, so neither that field nor
  # $WANT_BRANCH says where a commit would land. The only tooling branches
  # are the two names the arms above create; anything else, or a detached
  # HEAD (which prints nothing), is some other work's branch.
  if [ "$BRANCH" != "$WANT_BRANCH" ] && [ "$BRANCH" != "feature/$WANT_BRANCH" ]; then
    echo "ERROR: the worktree at '$WT' is on '${BRANCH:-a detached HEAD}', not a tooling branch — worktree.sh reused the existing issue-$ISSUE_NUMBER worktree instead of creating one. Re-run with no issue number in scope, so the plain arm creates a separate tooling worktree — stopping before any update." >&2
    exit 1
  fi
  LAND="$WT"
fi
# The per-tool setup below selects the apply checkout.
APPLY="$LAND"
```

The four shapes, and what each means for the rest of the run:

- **`uncommitted`** — `--no-commit` / `--stage-only`. Nothing is landed, so
  the destination is `<this-repo>`. Loom and Repo Skills transfer their verified changes
  there for review. A full installer without a write plan reports its private checkout.
- **`feature`** — on a feature branch, and no `--branch`. The update is applied
  there. Step 5 fast-forwards the feature branch to the verified commit.
- **`tooling`** — the default branch is protected, or `--branch` was passed from
  any checkout. The verified commit lands on a `tooling/…` branch in
  a fresh worktree off `origin/$DEFAULT`; `$CUR` and local `$DEFAULT` are never
  touched. On the managed arm `$WT` is whatever `worktreePath` the helper
  **reports**, and a failed or unusable answer — a path that is not its own
  checkout root, or a checkout on anything but the tooling branch (the helper
  reuses an existing `issue-N` worktree as is) — stops the run *before* any
  update is applied. `$LAND` is a linked worktree on this shape by
  construction, which is why Loom's resync stages through `--output` here
  (see its row below).
- **`default`** — on the default branch, unprotected, and no `--branch`. The
  update lands on the primary checkout. Step 5 verifies the detached commit
  and fast-forwards `$DEFAULT`.

If the block stopped with an `ERROR:` line, report it and do not run the
update: nothing has been applied or committed yet.

For each non-dev tool selected for update — whether it was reported `STALE`
(version drift) or `current, but N commits behind source HEAD` (commit drift) —
use a clean source checkout. For Loom and Repo Skills, restore the full
`REPORTED_SOURCE_SHA` saved with the selected tool's step 2 row. If that
commit is unavailable, repeat the report. The setup below checks out the
reported commit directly and leaves the source branch in place. Compare
`layout_version` and select the updater or installer from that pinned release.
For other Git-backed tools, run `git -C "<source>" pull --ff-only` and
stop this tool on failure.

Bind these variables once per tool and keep them through confirmation and
landing. Loom and Repo Skills use a private source checkout for preview,
apply, and verification. Both modes start from the previewed destination base. Load
`check_update_pins` from the start of the landing guide before this block.

```bash
unset GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE GIT_INDEX_FILE
unset PREVIEW_DIR RUN_ID STAGING_ROOT
UPDATE_CONFIRMED=0
UPDATE_PATHS=()
INSTALL_ARGS=()
REPO_RUN=
APPLY="$LAND"
RESYNC=("$LAND/<tool-root>/scripts/resync-installed.sh")
case "<tool-root>" in
  .loom|.claude/skills/repo)
    SOURCE_CHECKOUT=$(git -C "<source>" rev-parse --show-toplevel) || exit 1
    source_sha=$(git -C "$SOURCE_CHECKOUT" rev-parse --verify --end-of-options \
      "${REPORTED_SOURCE_SHA:?Missing step 2 source commit}^{commit}") || exit 1
    [ "$source_sha" = "$REPORTED_SOURCE_SHA" ] || { echo "Expected the full reported source SHA" >&2; exit 1; }
    status=$(git -C "$SOURCE_CHECKOUT" status --porcelain -uall) || exit 1
    [ -z "$status" ] || { echo "Source checkout has local changes: $status" >&2; exit 1; }
    base=$(git -C "$LAND" rev-parse --verify 'HEAD^{commit}') || exit 1
    ;;
esac
pin_source() {
  local run="$1" pin="$2"
  git -C "$SOURCE_CHECKOUT" worktree add -q --detach --no-checkout "$run/source" "$source_sha" &&
    git -C "$run/source" read-tree -mu HEAD &&
    printf '%s\n' "$source_sha" > "$run/$pin"
}
if [ "<tool-root>" = .claude/skills/repo ]; then
  check_update_pins "$LAND" "$base" repo || exit 1
  state_dir=$(git -C "$LAND" rev-parse --absolute-git-dir) || exit 1
  REPO_RUN=$(mktemp -d "$state_dir/update-tools-repo.XXXXXXXX") || exit 1
  APPLY="$REPO_RUN/worktree"
  pin_source "$REPO_RUN" repo-source-sha || exit 1
  version=$(git -C "$REPO_RUN/source" show "$REPORTED_SOURCE_SHA:VERSION") || exit 1
  echo "Previewing Repo Skills $version ($REPORTED_SOURCE_SHA) on $base in $REPO_RUN"
  git -C "$LAND" worktree add -q --detach --no-checkout "$APPLY" "$base" &&
    git -C "$APPLY" read-tree -mu HEAD &&
    touch "$REPO_RUN/isolated" || exit 1
  RESYNC=("$APPLY/.claude/skills/repo/scripts/resync-installed.sh" --source "$REPO_RUN/source" --target "$APPLY")
fi
# For a full installer, set RESYNC=(). For Repo Skills also set INSTALL_ARGS
# to the existing installation's options (for example --no-codex or --skills=...).
# Preview that invocation with --dry-run before confirmation.
if [ "<tool-root>" = .loom ]; then
  check_update_pins "$LAND" "$base" loom || exit 1
  # Wired hooks must be executable here. If /tmp is mounted noexec, set
  # TMPDIR to an absolute path on a filesystem that permits execution.
  STAGING_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/update-tools-loom-XXXXXXXX")" \
    || { echo "ERROR: could not reserve a Loom staging directory — stopping before any update." >&2; exit 1; }
  pin_source "$STAGING_ROOT" loom-source-sha || exit 1
  version=$(set -o pipefail; git -C "$STAGING_ROOT/source" show "$REPORTED_SOURCE_SHA:package.json" |
    jq -er '.version | strings | select(length > 0)') || exit 1
  echo "Previewing Loom $version ($REPORTED_SOURCE_SHA) on $base in $STAGING_ROOT"
  APPLY="$STAGING_ROOT/worktree"
  RESYNC+=(--source "$STAGING_ROOT/source" --output "$APPLY" --base "$base")
  MSG="chore(loom): resync installed Loom to v$version"
fi
```

For a C7 resync, run the overwrite-set capture block below. For the Repo
Skills installer, preview with
`"$REPO_RUN/source/install.sh" --dry-run "${INSTALL_ARGS[@]}" "$APPLY"`.
Then run landing item 1 with `UPDATE_CONFIRMED=0`. Show the preview and flagged files
before asking for confirmation. On **skip** or **abort**, release this tool's
private preview resources with the cleanup block below. After confirmation
set `UPDATE_CONFIRMED=1` and repeat landing item 1 immediately before apply,
including for `--no-commit`.

```bash
cd "$LAND" || exit 1
[ "${UPDATE_CONFIRMED:-0}" = 1 ] || { echo "Update requires confirmation" >&2; exit 1; }
if [ -n "${REPO_RUN:-}" ]; then
  if [ "${#RESYNC[@]}" -gt 0 ]; then
    (cd "$APPLY" && "${RESYNC[@]}") || exit 1
  else
    "$REPO_RUN/source/install.sh" --yes "${INSTALL_ARGS[@]}" "$APPLY" || exit 1
  fi
elif [ "$APPLY" != "$LAND" ] && [ "${#RESYNC[@]}" -gt 0 ]; then
  # Loom uses 75 for a failed label check, broken guards, or both. Capture
  # the uncolored summary from this run and verify the staged hooks directly.
  rc=0; output=$("${RESYNC[@]}" 2>&1) || rc=$?
  printf '%s\n' "$output"
  summary=${output##*$'\n'}
  if [ "$rc" = 75 ] &&
     [[ "$summary" == '[resync] '*'. [label check FAILED TO RUN -- labels unverified]' ]] &&
     [[ "$output" != *'BROKEN GUARD INSTALL'* ]] &&
     "$APPLY/.loom/scripts/check-guards-installed.sh" --root "$APPLY" --quiet; then
    rc=0
  fi
  if [ "$rc" != 0 ]; then
    echo "ERROR: the staged resync exited $rc — stopping before staging or commit. Review the output above and the worktree at $APPLY, which is left in place. If --output already existed, leave the other run's checkout intact and start a fresh invocation." >&2
    exit 1
  fi
  # Keep this apply's recommendation beside its worktree for the landing step.
  (cd -- "$(dirname "$APPLY")" && printf '%s\n' "$output" > resync-apply.log) \
    || { echo "ERROR: could not save the staging recipe for $APPLY." >&2; exit 1; }
elif [ "${#RESYNC[@]}" -gt 0 ]; then
  "${RESYNC[@]}" || exit 1     # apply after the confirmation and path checks
fi
# (Loom's --output staging form was selected once, in the resync block above —
# never --allow-worktree, which writes the primary checkout.)
# Installer-only tools — $APPLY is the positional target. Without a write plan
# the landing guide's item 1 has rebound it to a private worktree, never $LAND:
# Anvil:       <source>/scripts/install-anvil.sh "$APPLY"
# kicad-tools: <source>/scripts/install-kct.sh "$APPLY"
# squad:       <source>/scripts/release-install.sh                      # in the source clone, builds the release
#              bash <SQUAD_HOME>/current/install.sh [--no-codex] [--no-link] "$APPLY"
#              (squad ships no C7 resync-installed.sh)
# Unknown tools: look for <tool-root>/scripts/resync-installed.sh first (contract
#                C7); failing that, install.sh / scripts/install-*.sh in the source
```

**squad's update is two commands, and its source is a release install.** Run
`scripts/release-install.sh` in the squad source clone first (do not `git pull`
`<SQUAD_HOME>/current`, which is not a clone), then the installer from
`<SQUAD_HOME>/current`. If the installer exits `1` with `differs from its
installed copy`, report the tool as a **legacy (pre-receipt) install needing
manual adoption** — squad's installer cannot upgrade a pre-receipt install
(e.g. v0.1.0) until it is adopted — and point the operator at the upstream
migration issue in `2AMLogic/squad`. Do not report it as a generic failure,
and do not retry or force it.

**Prefer a tool's C7 resync over its installer.** [Contract][contract] C7 gives
every conforming tool the same consumer-side entry point —
`<tool-root>/scripts/resync-installed.sh`, with `--dry-run` / `--quiet` and the
same exit codes (`0` in sync, `2` drift found, `1` error) — so the same two
commands drive any tool that ships one. Run `--dry-run` first, report it, check
local modifications, obtain confirmation and run the landing guide's index
and overlap checks before applying. Loom and Repo Skills
ship one today; Anvil and kicad-tools do not, so
their rows re-run the installer (see the verified note below).

Run the resync script installed in the consumer. Loom runs from `$LAND`
and uses `--output` for every update. Repo Skills receives explicit
`--source` and `--target` paths. A full installer takes the selected
apply checkout as its positional destination.

- **Loom** resolves its target via `git rev-parse --git-common-dir`, which points
  at the **primary** checkout even from a linked worktree — so running it from a
  worktree writes to the main checkout. It re-stamps `loom_version` /
  `loom_commit` / `last_resync` into `.loom/install-metadata.json` on a
  successful non-dry-run. `<source>/install.sh --quick -y <this-repo>` is **not**
  an update command for it: Loom's installer refuses a non-interactive reinstall
  over an existing `.loom/` and exits with an error, which is the only situation
  this step ever runs in.

  **Use `--output <dir>` for every Loom update, including `--no-commit`.**
  Invoke it from `$LAND` with the bound `--base` and `--source` arguments.
  The apply prints the paths for the staging checkout. Landing item 1
  stages those paths, checks the receipt and applies the pinned release
  again in a clean copy of the staged tree. Any further file changes stop
  the update. On `--no-commit`, transfer the verified diff to `$LAND` after
  checking its destinations. For a commit, continue to review and landing.
  Each invocation reserves a private parent with `mktemp -d`. If the output
  worktree already exists, keep it for inspection and start a new invocation.
  **The apply's exit status is a gate** (the apply block above). Exit `0`
  proceeds to step 5. Exit `75` requires both a final summary naming only the
  failed forge label check and a successful guard check in `$APPLY`. A broken
  guard, a missing checker or an unknown reason for `75` stops the run before
  staging or commit. Keep `$APPLY` for inspection. If the filesystem prevents
  hooks from running, set `TMPDIR` to an absolute path on an executable
  filesystem and start a fresh invocation. Exit `1` reports an error or a
  refusal and `3` means the local-divergence protection held files back.
  Both stop the run and preserve the staging worktree. On `3`, show the
  `blocked` lines and let the operator choose: land the partial update by hand
  from `$APPLY` (stage the paths the resync reported `updated` or `created`,
  commit with `$MSG`, fast-forward `$LAND` as the tooling block does), or —
  only on explicit confirmation, since the held-back files' local lines go
  away — bind a fresh staging path by re-running the staging block, re-run the
  apply there with `--force`, and repeat step 5; deal with the superseded
  `$APPLY` only after the update has landed.
  Always use the staged flow from linked worktrees. `--allow-worktree` writes
  to the primary checkout, including its `.loom/install-metadata.json`.
- **Repo Skills** previews and applies from the same committed destination
  base, using the source SHA printed during setup. Landing stages the actual
  output in that checkout, including updates made through supported symlinks.
  It verifies the tracked receipts against the pinned source. The generated
  machine-local sidecar belongs to the temporary checkout.

**Release preview resources** on skip or abort before apply, and after a
successful landing or uncommitted transfer. Run this block for the current
tool only. A failed apply or landing keeps its candidate for inspection and
retry. Git will refuse to remove a worktree with outstanding tracked edits.

```bash
if [ -n "${REPO_RUN:-}" ]; then
  if [ -d "$REPO_RUN/worktree" ]; then
    git -C "$LAND" worktree remove "$REPO_RUN/worktree" || exit 1
  fi
  git -C "$SOURCE_CHECKOUT" worktree remove "$REPO_RUN/source" || exit 1
  rm -f -- "$REPO_RUN/isolated" "$REPO_RUN/repo-source-sha"
  rmdir "$REPO_RUN" || exit 1
fi
if [ -n "${PREVIEW_DIR:-}" ]; then
  rm -f -- "$PREVIEW_DIR/dryrun.txt" "$PREVIEW_DIR/would-update.txt"
  rmdir "$PREVIEW_DIR" || exit 1
fi
if [ -n "${STAGING_ROOT:-}" ] && [ -d "$STAGING_ROOT" ] && [ ! -e "$STAGING_ROOT/worktree" ]; then
  git -C "$SOURCE_CHECKOUT" worktree remove "$STAGING_ROOT/source" || exit 1
  rm -f -- "$STAGING_ROOT/loom-source-sha"
  rmdir "$STAGING_ROOT" || exit 1
fi
```

#### A `layout_version` bump needs the installer re-run, not resync

**Resync only refreshes file contents at their existing destinations — it
cannot move a file to a new destination or rewire a new hook.** C5's tracked
metadata carries `layout_version` alongside `version`/`commit` for exactly
this reason: content and placement/wiring drift independently, and only the
former is resync's job. `resync-installed.sh` says so itself when it hits
this case: "only refreshes file contents. Re-run install.sh to pick up moved
destinations or changed wiring." So before trusting a `0`/`2` resync exit
code as sufficient, compare the installed `layout_version` against the
source's: if the source has bumped it, resync alone is not enough — the
installer has to run so it can move files, add new surfaces, and rewire
hooks. This is a separate trigger from "resync cannot resolve the drift"
below; check `layout_version` first.

**That installer re-run is not automatically the destructive path — its
safety differs per tool, and "fallback" should not be read as "destructive"
across the board:**

- **Repo Skills**: safe/idempotent. Verified going 0.10.0 → 0.11.2 across a
  `layout_version` bump (1 → 2) — the re-run added the new
  `.agents/skills/repo/` surface and respected existing hook wiring, with no
  uninstall step and no confirmation flag needed.
- **Anvil** and **kicad-tools**: already verified safe/idempotent (issue
  #135, below), independent of `layout_version` — a second installer run
  succeeds cleanly with no duplication.
- **Loom**: the one tool here where the installer re-run is *not* the plain
  path — its installer refuses a non-interactive reinstall over an existing
  `.loom/` and exits with an error instead, so a Loom `layout_version` bump
  falls back to resync (which will warn it cannot fully resolve the drift)
  rather than to a bare installer re-run. `--confirm-reinstall` (below) is
  Loom's genuinely destructive path — it is a different action from "the
  installer re-run" that Repo Skills, Anvil, and kicad-tools all perform
  safely, and the two must not be conflated under one "fallback" label.

#### Between the dry-run and the apply: flag repo-local modifications

**A path the dry-run would overwrite — `would update <rel>` (Loom) or
`would sync <path>` (Repo Skills) — that upstream never touched is a
repo-local modification about to be destroyed — diff the dry-run against
upstream before applying.** A resync rewrites managed files wholesale, so any
repo-local patch to one of them is silently reverted. That has already eaten
the same `.loom/roles/guide.md` patch three times in this repo, and the third
time the only thing that caught it was a session memory note — nothing in this
flow (repo#405). The signal was in the dry-run output every time, and reading
it costs one `git diff --name-only` per candidate file:

1. **Capture the dry-run's overwrite set.** Exit `2` means drift was found,
   and each tool spells its per-file records its own way (repo#1619):

   | record | Loom | Repo Skills |
   |---|---|---|
   | overwrite | `would update <rel>` | `would sync <path>` |
   | new file | `would create <rel>` | `would add <path>` |
   | retirement | `would remove <rel>` | `would drop <path>` |

   Only an overwrite can destroy local content — a new file has nothing to
   overwrite yet, and a retirement is the blind spot named below. A record may
   carry a parenthesised detail after the path (`would sync <path>  (execute
   bit missing)`); the path is the record's first whitespace-delimited field.
   The pointer blocks' version-token restamp (`would sync CLAUDE.md` or
   `AGENTS.md`) is dropped rather than captured: it rewrites one token inside
   the REPO-SKILLS marker block and preserves everything else in the file, and
   it has no source file for step 2 to map, so step 3 would read an ordinary
   version bump as a local modification. Capture both streams from one preview.
   Check the updater's status before filtering the captured output. Exit `0`
   means in sync and `2` means drift. Report any other status and stop.

   ```bash
   PREVIEW_DIR=$(mktemp -d "${TMPDIR:-/tmp}/update-tools-preview.XXXXXXXX") || exit 1
   rc=0
   ( cd "$LAND" && "${RESYNC[@]}" --dry-run ) > "$PREVIEW_DIR/dryrun.txt" 2>&1 || rc=$?
   # 0 = in sync, 2 = drift found — both are answers. Anything else leaves the
   # flagged set UNKNOWN (not empty): stop, and show what the dry-run said.
   case "$rc" in
     0|2) ;;
     *)
       echo "ERROR: the resync --dry-run exited $rc — the local-modification set is unknown, not empty — stopping before the apply:" >&2
       sed 's/^/  /' "$PREVIEW_DIR/dryrun.txt" >&2
       exit 1 ;;
   esac
   cat "$PREVIEW_DIR/dryrun.txt" || exit 1
   sed -nE \
     -e '/^[[:space:]]*would sync[[:space:]]+(CLAUDE|AGENTS)\.md([[:space:]]|$)/d' \
     -e 's/^[[:space:]]*would (update|sync)[[:space:]]+([^[:space:]]+).*/\2/p' \
     "$PREVIEW_DIR/dryrun.txt" > "$PREVIEW_DIR/would-update.txt" || exit 1
   printf 'PREVIEW_DIR=%s\n' "$PREVIEW_DIR"
   ```

   For Repo Skills the bound `--target` selects the private checkout even
   when the preview runs from `$LAND`. For Loom the bound
   `--base` selects the same destination commit in preview and apply. The
   transcript includes stderr to capture updater refusals, and redirection
   disables ANSI colors.

   Keep the printed `PREVIEW_DIR` with this tool and checkout through
   classification, confirmation and the landing cross-check. Read candidates from
   `"$PREVIEW_DIR/would-update.txt"`. Run the preview cleanup block when finished.

2. **Map each `<rel>` back to a path in the source clone.** The two trees
   mirror each other, but the prefix is per tool and is documented in that
   tool's own resync script header — do not guess it:
   - **Loom** — `<rel>` is relative to `defaults/`: installed `roles/guide.md`
     <- `defaults/roles/guide.md`, installed `scripts/x.sh` <-
     `defaults/scripts/x.sh`.
   - **Repo Skills** — the header comment table in
     `scripts/repo/resync-installed.sh` gives the mapping, e.g. installed
     `.claude/commands/repo/<cmd>.md` <- `commands/repo/<cmd>.md`.

3. **Ask whether upstream actually changed that file** across the
   installed→HEAD range. `<installed-commit>` is the metadata `commit` field
   from step 1 (`loom_commit` for Loom's legacy inline shape). Use the
   selected tool's step 2 commit for the upstream end of the comparison:

   ```bash
   source_for_diff="<source>"
   source_ref=$REPORTED_SOURCE_SHA
   if [ -n "${REPO_RUN:-}" ]; then source_for_diff="$REPO_RUN/source"; fi
   if [ -n "${STAGING_ROOT:-}" ]; then source_for_diff="$STAGING_ROOT/source"; fi
   git -C "$source_for_diff" diff --name-only "<installed-commit>..$source_ref" -- <source-path>
   ```

4. **Classify the installed copy separately from uncommitted edits.**
   Empty output identifies an installed copy that diverged while upstream
   stayed unchanged. Non-empty output identifies an upstream change. In
   either case, check the updater's intended destinations against local Git
   changes using item 1 of the landing guide before confirmation and apply.
   An overlap stops a direct apply, including when the file already matches
   the incoming version. Preserve or reconcile the local edit before retrying.

**A large `blocked` count right after an update-tools commit is usually a
subject mismatch, not real local edits.** If the dry-run reports most Loom files
as blocked (local-divergence guard, needs `--force`) and the last Loom update in
this repo was committed as `chore(tooling): update loom …` (the subject earlier
versions of this command prescribed), the guard failed to recognize that commit
as a resync, so it read every file in it as a local fix. The upstream-diff check
above tells the two apart: a genuinely modified file has no upstream change.
Future Loom updates use the recognized subject (step 5); see
rjwalters/loom#12618 for the content-based guard.

Report the flagged set as its own block **before** the confirmation prompt,
naming what would be lost:

```
LOCAL MODIFICATIONS — will be overwritten by resync
===================================================
  roles/guide.md   (upstream unchanged since <installed-commit>)
```

```bash
# Per flagged file, show exactly what the resync would destroy — the source
# copy that would be written vs the installed copy that would go away. The
# installed path is the resync's own destination for that <rel> (for Loom,
# $LAND/.loom/<rel>; for Repo Skills, the header table's destination):
git diff --no-index -- "$source_for_diff/<source-path>" "$LAND/<installed-path>"
```

**The confirmation prompt must list these files by name and offer three
choices for the affected tool**, not a bare yes/no:

- **apply and re-patch** — run the resync and re-apply the approved local
  patch before final review. Run landing item 1’s verification first for
  Repo Skills and Loom updates. Re-patch in the candidate, or in
  `$LAND` after a `--no-commit` transfer.
- **skip this tool** — leave it stale for this run and keep the local patch;
- **abort** — stop the whole update run.

Never fold a flagged tool into a blanket "update all?" confirmation: the
operator cannot consent to losing a patch they were never shown.

**Former recurring case in this repo — `.loom/roles/guide.md` (resolved).**
Through Loom 0.18.121 this file carried a repo-local
`preflight_refresh_docs_pr_exclude()` block (repo#280, restored by repo#391 and
again at the 0.18.121 resync) that upstream's `defaults/roles/guide.md` lacked,
and every resync stripped it. loom#6627 landed in Loom 0.18.130: upstream now
ships the equivalent `refresh_docs_pr_exclude_from_origin()` (same behavior,
different contract — it reads and rewrites `GUIDE_DOCS_PR_EXCLUDE` in place
instead of taking a positional argument), and
`commands/repo/tests/test-work-log-docs-pr-self-loop.sh` targets that name.
**Do not re-apply the old patch from history** — it would duplicate upstream's
logic. A flagged `roles/guide.md` from this point on means a *new* local
divergence and should be investigated, not re-patched. The recipe it replaces
is kept here only as the shape to use for any future genuine local patch:

```bash
git log --oneline -- .loom/roles/guide.md          # find <last-restoring-commit>
git show <last-restoring-commit> -- .loom/roles/guide.md | (cd "$APPLY" && git apply)
(cd "$APPLY" && bash commands/repo/tests/test-work-log-docs-pr-self-loop.sh)   # must pass again
```

**Two blind spots, so an empty flagged set is not proof nothing will be lost:**

- A file that upstream changed **and** carries a previously committed repo-local patch has a
  non-empty diff, so it is reported as an ordinary update. Step 5's
  net-negative-lines cross-check is the backstop for that case.
- Retirement lines — `would remove` (Loom) and `would drop` (Repo Skills), for
  a payload file retired upstream — delete the installed copy outright rather
  than rewriting it, so the filter in step 1 leaves them out: they are not
  overwrites, and there is no upstream copy to diff. If such a file holds
  repo-local content, save it before applying — the diff check above says
  nothing about it.

For **Loom specifically**, `--confirm-reinstall` is the **destructive
fallback**, used only when resync cannot resolve the drift (including a
`layout_version` bump — see above, since Loom's plain installer re-run is not
available as a middle option the way it is for the other three tools):

```bash
# Destructive — uninstalls the existing Loom payload before writing the new version.
# Inventory and back up project-owned Loom hooks, scripts, and agent configuration first.
"$STAGING_ROOT/source/install.sh" --quick -y --confirm-reinstall <this-repo>
```

Confirm that separately with the user; do not escalate to it just because a
resync pass exited non-zero — see the re-run caveat first. This flag, and the
uninstall-then-reinstall it performs, is what "destructive" refers to
throughout this doc — it is **not** a description of the plain installer
re-run that Repo Skills, Anvil, and kicad-tools perform for a `layout_version`
bump (above), which is a normal, non-destructive, idempotent update for those
three.

**Anvil and kicad-tools rows verified correct as written (issue #135) — do not
re-investigate.** Unlike Loom, neither installer refuses a non-interactive
reinstall over an existing install, so `<source>/scripts/install-anvil.sh
<this-repo>` and `<source>/scripts/install-kct.sh <this-repo>` both succeed on
a second run and need no resync-equivalent or destructive-fallback split:

- **Anvil** (`2AMLogic/anvil` `scripts/install-anvil.sh`, checked at `8302890`):
  Stage 3's "active-install guard" only sets `UPGRADE=true` when `.anvil/`
  already exists and proceeds — no exit, no confirmation gate bypassed by
  `-y`. The installer's own `--help` text tells consumers to "re-run
  `install-anvil.sh .` from the anvil checkout" to upgrade.
- **kicad-tools** (`2AMLogic/kicad-tools` `scripts/install-kct.sh`, checked at
  `87561cf`): the header comment states outright "Re-running the installer is
  the upgrade/idempotency path: a second run with the same args adds no
  duplicate CLAUDE.md block and no duplicate dependency" — Stage 5 explicitly
  no-ops when the dependency is already present and up to date.

**Re-run caveat: `resync-installed.sh` syncs itself.** The script is part of the
`.loom/scripts/` payload it updates, so the copy that starts the run is the
*old* one. A stale copy carrying a bug can die partway through (observed going
0.16.0 → 0.18.0: `line 509: verb_past: unbound variable`) after it has already
written the newer script to disk. Re-running it once is expected to pick up the
freshly-synced copy and complete cleanly (in that case, 70 further files
updated). Treat a single failed pass as "retry once", not as a broken update or
a reason to reach for `--confirm-reinstall`.

If the source clone has local modifications or `--ff-only` fails, report it
and skip that tool rather than resolving on your own.

For Loom and Repo Skills, run the staging block in landing item 1 even on
`--no-commit`. It verifies the output and transfers the patch to `$LAND`
with its existing index intact. Read the updated metadata and show
`git -C "$LAND" status --short` after transfer, or inspect `$APPLY` before
committing. Then run the preview cleanup block.

[contract]: https://github.com/2AMLogic/repo/blob/main/INSTALLER-CONTRACT.md
