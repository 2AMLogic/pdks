# `/repo:update-tools` Reference — Landing (step 5)

Companion to `commands/repo/update-tools.md` (steps 4–5). Read item 1 in step 4, before applying the update, then finish the remaining landing procedure in step 5. The default landing behavior and explicit confirmation for pushing the `tooling/…` branch stay inline in the command.

Define this function in each shell that runs preview setup, preflight,
staging or landing.
Both updaters read their pin lists through the filesystem. Compare those
bytes with the selected base and check the index at every link and target.
Check before preview, confirmation, apply and the final destination write.

```bash
check_update_pins() (
  cd -P -- "$1" || exit 1
  local base=$2
  [ "$(git rev-parse --verify HEAD)" = "$base" ] || { echo "Pin preview base moved" >&2; exit 1; }
  case "$3" in
    loom) set -- .loom/resync-ignore ;;
    repo) set -- .repo/resync-ignore .claude/skills/repo/resync-ignore ;;
    *) echo "Unknown pin policy: $3" >&2; exit 1 ;;
  esac
  python3 - "$base" "$@" <<'PY'
from collections import deque
from pathlib import Path
import os
import stat
import subprocess
import sys


def git(*args, data=None):
    return subprocess.check_output(["git", "--literal-pathspecs", *args], input=data)


def check_pin(base, pin):
    # Follow relative links component by component, including links in parent
    # directories. Only in-tree paths can be reproduced in a private checkout.
    pending = deque(Path(pin).parts)
    path = Path(".")
    links = []
    while pending:
        part = pending.popleft()
        if part == "..":
            if path == Path("."):
                raise ValueError("link leaves the repository")
            path = path.parent
            continue
        path /= part
        if path.is_symlink():
            target = Path(os.readlink(path))
            if target.is_absolute() or len(links) >= 40:
                raise ValueError(f"unverifiable link at {path}")
            links.append(path)
            pending.extendleft(reversed(target.parts))
            path = path.parent

    changes = git("status", "--porcelain=v1", "--ignored", "-uall", "--", *links, path)
    if changes:
        raise ValueError(os.fsdecode(changes.rstrip()))
    # Git follows the base tree's own links. A dangling, escaping or cyclic
    # base link has a distinct response and cannot pass as an absent pin.
    name = os.fsencode(f"{base}:{pin}")
    entry = git("cat-file", "--batch-check=%(objecttype) %(objectname)", "--follow-symlinks",
                data=name + b"\n").rstrip(b"\n")
    policy = Path(pin)
    try:
        mode = policy.stat().st_mode
    except FileNotFoundError:
        if entry == name + b" missing" and not policy.is_symlink():
            return
    else:
        if stat.S_ISREG(mode) and entry.startswith(b"blob "):
            # Both updaters trim line-end whitespace. Git may check out LF
            # pin lists with CRLF, especially on a shared policy target.
            committed = git("cat-file", "blob", entry.split()[1])
            if policy.read_bytes().replace(b"\r\n", b"\n") == committed.replace(b"\r\n", b"\n"):
                return
    raise ValueError(f"{path} differs from the preview base or cannot be verified")


for pin in sys.argv[2:]:
    try:
        check_pin(sys.argv[1], pin)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Cannot verify {pin}: {error}")
PY
)
```

1. **Check for overlapping local work before applying.** Run this block after
   preview and again immediately before apply, including
   `--no-commit`. Use `UPDATE_CONFIRMED=0` on the first pass and set it
   to `1` only after the operator chooses to apply. For Repo Skills, read
   the preview of the committed base. For another updater with a complete
   write plan, set `UPDATE_PATHS` to its repository-relative destinations,
   including receipts, creations and retirements.

   - **Loom and Repo Skills read pins from the committed base.** Reconcile
     changes to a pin list or its linked inputs and repeat the preview.
   - **Hidden paths stop the update.** `assume-unchanged`, `skip-worktree` and
     sparse checkouts hide local work from `git status`.
   - **A full installer has no write plan**, so it never writes `$LAND`. This
     block creates a detached worktree at the selected base and checks its
     contents before the installer runs. Run the
     installer with `"$APPLY"` as its target. Item 3 fast-forwards the result
     and refuses to overwrite local or ignored files. On `--no-commit`, leave
     the result in `$APPLY` and report that path.
   - **One confirmed in-place run per checkout.** After confirmation the block reserves
     `update-tools-run/` in the worktree's Git directory and prints `RUN_ID`.
     Keep that value bound for every later block of this run. Landing releases
     the reservation. If you abandon a run, inspect and remove the directory.

   ```bash
   reserved=
   stop_apply() {
     # Give back only a reservation made by this attempt.
     [ -z "$reserved" ] || { rm -f -- "$reserved/owner" "$reserved/update-tools-paths.z"; rmdir "$reserved"; }
     echo "ERROR: $1. Inspect $LAND before applying the update." >&2; exit 1
   }
   unset GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE GIT_INDEX_FILE
   check_visible_index() {
     local hidden
     hidden=$(set -o pipefail; git -C "$1" ls-files -v | awk '/^[a-zS] /') || stop_apply "Could not read the index flags in $1"
     [ -z "$hidden" ] || stop_apply "Hidden paths in $1 (clear assume-unchanged/skip-worktree or disable sparse checkout): $hidden"
   }
   check_pinned_source() {
     local run="$1" pin="$2" sha status
     sha=$(cat "$run/$pin") || stop_apply "Missing source revision in $run"
     [ "$(git -C "$run/source" rev-parse HEAD)" = "$sha" ] || stop_apply "Pinned source revision changed in $run"
     check_visible_index "$run/source"
     status=$(git -C "$run/source" status --porcelain --ignored -uall) || stop_apply "Could not read pinned source in $run"
     [ -z "$status" ] || stop_apply "Pinned source has local changes in $run"
   }
   check_visible_index "$LAND"
   if [ -n "${REPO_RUN:-}" ]; then
     check_pinned_source "$REPO_RUN" repo-source-sha
     check_update_pins "$LAND" "$base" repo && check_update_pins "$APPLY" "$base" repo \
       || stop_apply "Resolve the Repo Skills pin policy"
   elif [ -n "${STAGING_ROOT:-}" ]; then
     check_pinned_source "$STAGING_ROOT" loom-source-sha
     check_update_pins "$LAND" "$base" loom || stop_apply "Resolve the Loom pin policy"
   fi
   if [ "$LAND_SHAPE" != uncommitted ]; then
     git -C "$LAND" diff --cached --quiet --no-ext-diff --ignore-submodules=none --ita-visible-in-index HEAD -- \
       || stop_apply "The index has changes or could not be read"
   fi
   if [ "$APPLY" = "$LAND" ] || [ -n "${REPO_RUN:-}" ]; then
     state_dir=$(git -C "$LAND" rev-parse --absolute-git-dir) || stop_apply "Could not locate the worktree"
     run_dir="$state_dir/update-tools-run"
     intended=("${UPDATE_PATHS[@]}")
     isolate=
     if [ "${#intended[@]}" -eq 0 ] && [ -z "${RESYNC[0]:-}" ]; then isolate=1; fi
     if [ -e "$run_dir" ] || [ -n "${RUN_ID:-}" ]; then
       [ -n "${RUN_ID:-}" ] && [ "$(cat "$run_dir/owner")" = "$RUN_ID" ] \
         || stop_apply "Another update-tools run holds $run_dir"
     fi
     if [ -n "${REPO_RUN:-}" ]; then
       isolate=1
       intended=(.claude/skills/repo/install-metadata.json .agents/skills/repo/install-metadata.json)
       preview=
       if [ "${#RESYNC[@]}" -gt 0 ]; then
         preview=$(cat "${PREVIEW_DIR:?Missing confirmed preview}/dryrun.txt") || stop_apply "Could not read the Repo Skills preview"
       fi
       record_re='^  would (sync|add|drop)[[:space:]]+(.+)$'
       while IFS= read -r line; do
         if [[ "$line" =~ $record_re ]]; then
           path=${BASH_REMATCH[2]}
           # Details in the release's report follow a double space. Keep the
           # literal spelling too when a filename could itself end that way.
           if [[ "$path" = *'  ('*')' ]]; then intended+=("${path%  (*}"); fi
           intended+=("${path%/}")
           if [[ "$path" = CLAUDE.md && -L "$APPLY/CLAUDE.md" && "$APPLY/CLAUDE.md" -ef "$APPLY/AGENTS.md" ]]; then
             intended+=(AGENTS.md)
           fi
         elif [[ "$line" = '  would '* ]]; then
           stop_apply "Unrecognized Repo Skills preview record: $line"
         fi
       done <<< "$preview"
     fi
     for i in "${!intended[@]}"; do
       path=${intended[i]%/}
       while [[ "$path" = ./* ]]; do path=${path#./}; done
       case "/$path/" in *'//'*|*'/../'*|*'/./'*) stop_apply "Expected a repository-relative file or directory: $path" ;; esac
       intended[i]=$path
     done
     if [ "${#intended[@]}" -gt 0 ]; then
       ignored=$(git -C "$LAND" --literal-pathspecs ls-files --others --ignored --exclude-standard -- "${intended[@]}") \
         || stop_apply "Could not check ignored paths"
       [ -z "$ignored" ] || stop_apply "The updater would write an ignored local path: $ignored"
     fi
     while IFS= read -r -d '' entry; do
       [ -n "$entry" ] || stop_apply "Could not read local changes"
       local_path=${entry:3}
       [ "${#intended[@]}" -gt 0 ] || [ -n "$isolate" ] || stop_apply "The updater's write set is unknown in a dirty checkout"
       for target in "${intended[@]}"; do
         if [[ "$local_path" = "$target" || "$local_path" = "$target/"* || "$target" = "$local_path/"* ]]; then
           stop_apply "Local change overlaps the update at $local_path"
         fi
       done
     done < <(git -C "$LAND" status --porcelain=v1 --no-renames -z -uall || printf '\0')
     if [ "${UPDATE_CONFIRMED:-0}" = 1 ] && [ "$APPLY" = "$LAND" ]; then
       if [ -n "$isolate" ]; then
         private=$(mktemp -d "$state_dir/update-tools-isolated.XXXXXXXX") || stop_apply "Could not reserve an isolated checkout"
         base=$(git -C "$LAND" rev-parse --verify HEAD) || stop_apply "Could not read the installer base"
         git -C "$LAND" worktree add -q --detach "$private/worktree" "$base" || stop_apply "Could not create $private/worktree"
         : > "$private/isolated" || stop_apply "Could not mark $private"
         APPLY="$private/worktree"
         echo "APPLY=$APPLY"
       elif [ "$LAND_SHAPE" != uncommitted ]; then
         [ "${#intended[@]}" -gt 0 ] || stop_apply "A direct commit requires a known write set"
         if [ -z "${RUN_ID:-}" ]; then
           mkdir "$run_dir" || stop_apply "Another update-tools run holds $run_dir"
           reserved=$run_dir
           RUN_ID="$$.$RANDOM$RANDOM"
           printf '%s\n' "$RUN_ID" > "$run_dir/owner" || stop_apply "Could not reserve $run_dir"
           echo "RUN_ID=$RUN_ID"
         fi
         (cd "$run_dir" && printf '%s\0' "${intended[@]}" > update-tools-paths.next &&
           mv -- update-tools-paths.next update-tools-paths.z) || stop_apply "Could not save the updater's paths"
       fi
     fi
   fi
   if [ "$APPLY" != "$LAND" ] && [ -f "$(dirname "$APPLY")/isolated" ]; then
     # A checkout hook can edit a managed file, stage a change or leave
     # ignored content. Check the private checkout again on the pre-apply pass.
     check_visible_index "$APPLY"
     base=$(git -C "$LAND" rev-parse --verify HEAD) || stop_apply "Could not read the installer base"
     [ "$(git -C "$APPLY" rev-parse --verify HEAD)" = "$base" ] &&
       [ "$(git -C "$APPLY" rev-parse --abbrev-ref HEAD)" = HEAD ] \
       || stop_apply "Installer checkout $APPLY is no longer detached at $base"
     initial=$(git -C "$APPLY" status --porcelain=v1 --ignored --ignore-submodules=none -uall) \
       || stop_apply "Could not inspect $APPLY"
     [ -z "$initial" ] || stop_apply "Installer checkout $APPLY contains pre-install changes: $initial"
   fi
   ```

   Stage Repo Skills and full installers from their clean apply checkout.
   Verify the released output before reapplying any approved local patch.
   Use this block for Loom and Repo Skills on `--no-commit` as well. Other direct
   updates with a complete write plan stage from the checked write set.
   For Loom use the paths printed by its staged apply and verify that the
   resulting tree contains the confirmed release.

   ```bash
   stop_landing() { echo "ERROR: $1. Inspect the worktree at $APPLY." >&2; exit 1; }
   # Let git -C select this worktree's index even if the caller exported one.
   unset GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE GIT_INDEX_FILE
   git -C "$APPLY" diff --cached --quiet --no-ext-diff --ignore-submodules=none --ita-visible-in-index HEAD -- \
     || stop_landing "The index has changes or could not be read"

   paths=()
   REPO_RUN=
   loom_staged=
   stage_dir=$(dirname "$APPLY") || stop_landing "Could not locate the staging directory"
   if [ "$APPLY" != "$LAND" ] && [ -f "$stage_dir/repo-source-sha" ]; then REPO_RUN=$stage_dir; fi
   if [ "$APPLY" != "$LAND" ] && [ -e "$(dirname "$APPLY")/isolated" ]; then
     # A Repo Skills apply stamps a private host sidecar pointing to this
     # run's source checkout. Only the generated, untracked file is disposable.
     if [ -n "${REPO_RUN:-}" ]; then
       sidecar=.claude/skills/repo/.install-local.json
       if git -C "$APPLY" ls-files --error-unmatch -- "$sidecar" >/dev/null 2>&1; then
         stop_landing "The machine-local sidecar $sidecar is tracked"
       fi
       rm -f -- "$APPLY/$sidecar" || stop_landing "Could not remove the temporary sidecar"
     fi
     while IFS= read -r -d '' path; do
       [ -n "$path" ] || stop_landing "Could not list ignored output"
       if [ -z "${REPO_RUN:-}" ] && [[ "${path##*/}" = .install-local.json ]]; then continue; fi
       stop_landing "Installer output $path is ignored. Resolve the ignore rule before landing"
     done < <(git -C "$APPLY" ls-files --others --ignored --exclude-standard -z || printf '\0')
     git -C "$APPLY" add -A || stop_landing "Could not stage the installer's output"
   elif [ "$APPLY" != "$LAND" ]; then
     loom_staged=1
     # Read the one recommendation for this checkout from the captured apply.
     stage_record=$(STAGE_CD="$(printf '    cd %q' "$APPLY")" awk '
       $0 == ENVIRON["STAGE_CD"] {
         count++
         if ((getline) <= 0 || $0 !~ /^    git status( +#.*)?$/ || (getline) <= 0) exit 1
         print
       }
       END { if (count != 1) exit 1 }
     ' "$stage_dir/resync-apply.log") || stop_landing "Missing or ambiguous Loom staging recipe"

     if [[ "$stage_record" != '    (no resync output to commit)' ]]; then
       prefix='    git --literal-pathspecs add -- '
       [[ "$stage_record" == "$prefix"?* ]] || stop_landing "Unrecognized Loom staging recipe"
       remaining="${stage_record#"$prefix"} "
       # Loom prints Bash %q words in porcelain order. Match whole words to
       # Git's literal filenames, including deletions, without running the log.
       while IFS= read -r -d '' entry; do
         [[ -n "$entry" ]] || stop_landing "Could not read staging worktree status"
         path=${entry:3}
         printf -v word '%q ' "$path"
         if [[ "$remaining" == "$word"* ]]; then
           # A tracked deletion may now have a directory at the same path.
           # Adding it would recursively stage files outside the recipe.
           [[ ! -d "$APPLY/$path" || -L "$APPLY/$path" ]] || stop_landing "A resync path is now a directory"
           paths+=("$path")
           remaining=${remaining#"$word"}
         fi
       done < <(git -C "$APPLY" status --porcelain=v1 --no-renames -z -uall || printf '\0')
       [[ -z "$remaining" ]] || stop_landing "The worktree no longer matches Loom's path list"
     fi
   else
     state_dir=$(git -C "$APPLY" rev-parse --absolute-git-dir) || stop_landing "Could not locate the worktree"
     run_dir="$state_dir/update-tools-run"
     [ -n "${RUN_ID:-}" ] && [ "$(cat "$run_dir/owner" 2>/dev/null)" = "$RUN_ID" ] \
       || stop_landing "This run does not hold $run_dir"
     [ -f "$run_dir/update-tools-paths.z" ] || stop_landing "Missing pre-apply path list"
     intended=()
     while IFS= read -r -d '' path; do intended+=("$path"); done < "$run_dir/update-tools-paths.z"
     [ "${#intended[@]}" -gt 0 ] || stop_landing "Empty pre-apply path list"
     while IFS= read -r -d '' entry; do
       [ -n "$entry" ] || stop_landing "Could not read the updater's footprint"
       path=${entry:3}
       [[ ! -d "$APPLY/$path" || -L "$APPLY/$path" ]] || stop_landing "An update path is now a directory"
       paths+=("$path")
     done < <(git -C "$APPLY" --literal-pathspecs status --porcelain=v1 --no-renames -z -uall -- "${intended[@]}" || printf '\0')
   fi
   if [ "${#paths[@]}" -gt 0 ]; then
     printf '%s\0' "${paths[@]}" | git -C "$APPLY" --literal-pathspecs add --pathspec-from-file=- --pathspec-file-nul \
       || stop_landing "Could not stage the selected paths"
   fi

   if [ -n "$loom_staged" ] || [ -n "$REPO_RUN" ]; then
     tree=$(git -C "$APPLY" write-tree) && base=$(git -C "$APPLY" rev-parse --verify HEAD) \
       || stop_landing "Could not read the candidate tree and base"
     # The updater reads the policy in this checkout. A checkout hook or
     # filter can change a linked target even when the destination is clean.
     pin_tool=repo
     if [ -n "$loom_staged" ]; then pin_tool=loom; fi
     check_update_pins "$APPLY" "$base" "$pin_tool" || stop_landing "Inspect the apply checkout's pin policy"
     # Worktree removal also deletes ignored files. Check the actual output
     # before disposing of it, including one-time changes a rerun may skip.
     if [ -n "$loom_staged" ]; then
       ignored=$(git -C "$APPLY" ls-files --others --ignored --exclude-standard) \
         || stop_landing "Could not inspect ignored output"
       [ -z "$ignored" ] || stop_landing "Ignored output omitted from the candidate: $ignored"
     fi
     if [ -n "$REPO_RUN" ] || [ "$LAND_SHAPE" = uncommitted ]; then
       remainder=$(git -C "$APPLY" ls-files --others) && [ -z "$remainder" ] &&
         git -C "$APPLY" diff --quiet --ignore-submodules=none || stop_landing "Candidate has unstaged output"
     fi
   fi

   if [ -n "$loom_staged" ]; then
     source="$stage_dir/source"
     source_sha=$(cat "$stage_dir/loom-source-sha") &&
       [ "$(git -C "$source" rev-parse HEAD)" = "$source_sha" ] \
       || stop_landing "Could not verify the pinned Loom source"
     version=$(set -o pipefail; git -C "$source" show "$source_sha:package.json" |
       jq -er '.version | strings | select(length > 0)') || stop_landing "Could not read the pinned Loom version"
     base_tree=$(git -C "$APPLY" rev-parse "$base^{tree}") || stop_landing "Could not read the staged Loom tree"
     # A no-op resync can retain the last applied SHA for the same release.
     # A tree that will advance the branch must stamp the confirmed SHA.
     receipt_sha=$source_sha
     if [ "$tree" = "$base_tree" ]; then receipt_sha=; fi
     (set -o pipefail
      git -C "$APPLY" show "$tree:.loom/install-metadata.json" |
        jq -e --arg v "$version" --arg sha "$receipt_sha" \
          '.loom_version == $v and (.held_back // []) == [] and
           ($sha == "" or .loom_commit == $sha)' >/dev/null
     ) || stop_landing "The staged Loom receipt differs from the confirmed release"

     # A successful dry run can still report generated changes, including
     # the merge driver in .gitattributes. Apply to the exact staged tree in
     # a standalone clone without the consumer's hooks or local excludes.
     snapshot=$(git -C "$APPLY" -c commit.gpgSign=false commit-tree "$tree" -p "$base" \
       -m "chore(loom): resync installed Loom to v$version") \
       || stop_landing "Could not snapshot the staged Loom tree"
     verify=$(mktemp -d "$stage_dir/verify.XXXXXXXX") || stop_landing "Could not reserve a verification checkout"
     (export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
      git clone -q --shared --no-checkout --template= -- "$APPLY" "$verify" &&
        git -C "$verify" -c core.hooksPath=/dev/null checkout -q --detach "$snapshot" &&
        cd "$verify" || exit 1
      rc=0
      output=$(LOOM_RESYNC_SYNC_LABELS=0 ./.loom/scripts/resync-installed.sh \
        --source "$source" --output "$verify/worktree" --base "$snapshot" 2>&1) || rc=$?
      if [ "$rc" = 75 ] &&
         [[ "${output##*$'\n'}" == '[resync] '*'. [label check FAILED TO RUN -- labels unverified]' ]] &&
         [[ "$output" != *'BROKEN GUARD INSTALL'* ]] &&
         "$verify/worktree/.loom/scripts/check-guards-installed.sh" --root "$verify/worktree" --quiet; then
        rc=0
      fi
      if [ "$rc" != 0 ]; then
        printf '%s\n' "$output" >&2
        exit 1
      fi
      # The clean apply must leave every file alone, including ignored paths.
      [ "$(git -C "$verify/worktree" rev-parse --verify HEAD)" = "$snapshot" ] || exit 1
      remaining=$(git -C "$verify/worktree" status --porcelain=v1 --ignored -uall --ignore-submodules=none) || exit 1
      if [ -n "$remaining" ]; then
        printf 'A clean Loom apply still changes these paths:\n%s\n' "$remaining" >&2
        exit 1
      fi
     ) \
       || stop_landing "The fresh Loom candidate at $verify differs from the confirmed release"
     rm -rf -- "$verify" || stop_landing "Could not remove the verification checkout at $verify"
   elif [ -n "${REPO_RUN:-}" ]; then
     source_sha=$(cat "$REPO_RUN/repo-source-sha") &&
       [ "$(git -C "$REPO_RUN/source" rev-parse HEAD)" = "$source_sha" ] &&
       version=$(git -C "$REPO_RUN/source" show "$source_sha:VERSION") \
       || stop_landing "Could not read the pinned release"
     # Read the receipts and run the installed updater from the exact tree to
     # be reviewed. A clean filter, ignore rule or symlink can change which
     # files a fresh checkout actually contains.
     verify="$REPO_RUN/verify"
     git -C "$APPLY" worktree add -q --detach --no-checkout "$verify" "$base" &&
       git -C "$verify" read-tree -mu "$tree" || stop_landing "Could not materialize $tree at $verify"
     receipts=0
     for receipt in .{claude,agents}/skills/repo/install-metadata.json; do
       if git -C "$APPLY" cat-file -e "$base:$receipt" 2>/dev/null || [ -e "$APPLY/$receipt" ]; then
         stamp=$(jq -er --arg v "$version" 'select(.version == $v) | .commit | strings |
           select(test("^[0-9a-f]{4,64}$"))' "$verify/$receipt") &&
           [ "$(git -C "$REPO_RUN/source" rev-parse --verify "$stamp^{commit}")" = "$source_sha" ] \
           || stop_landing "Receipt $receipt differs from the confirmed release"
         receipts=$((receipts + 1))
       fi
     done
     [ "$receipts" -gt 0 ] || stop_landing "Missing Repo Skills receipts"
     helper=.claude/skills/repo/scripts/resync-installed.sh
     if [ -e "$verify/$helper" ] || git -C "$APPLY" cat-file -e "$base:$helper" 2>/dev/null; then
       (cd "$verify" && "./$helper" \
         --source "$REPO_RUN/source" --target "$verify" --dry-run) \
         || stop_landing "The fresh candidate at $verify differs from the confirmed release"
     fi
     git -C "$verify" read-tree -m -u "$tree" "$base" &&
       git -C "$APPLY" worktree remove "$verify" || stop_landing "Inspect the verification checkout at $verify"
   fi

   if [ -n "$loom_staged" ] || [ -n "$REPO_RUN" ]; then
     # Check the actual paths against local work, including staged edits whose
     # working copy matches the base. Git's fast-forward checks again at land.
     [ "$(git -C "$LAND" rev-parse HEAD)" = "$base" ] || stop_landing "The destination moved"
     changed=()
     while IFS= read -r -d '' path; do
       [ -n "$path" ] || stop_landing "Could not list updated paths"
       changed+=("$path")
     done < <(git -C "$APPLY" diff --name-only --no-renames -z "$base" "$tree" || printf '\0')
     check_update_pins "$LAND" "$base" "$pin_tool" || stop_landing "Resolve the destination pin policy"
     if [ "${#changed[@]}" -gt 0 ]; then
       local_status=$(git -C "$LAND" --literal-pathspecs status --porcelain --ignored -uall -- "${changed[@]}") &&
         [ -z "$local_status" ] || stop_landing "Local changes overlap the update: $local_status"
     fi
     if [ "$LAND_SHAPE" = uncommitted ]; then
       if [ "${#changed[@]}" -gt 0 ]; then
         # Transfer repository-relative tree entries with a private index.
         # Index hooks belong to the operator's real staging area.
         (cd "$LAND" || exit 1
          export GIT_INDEX_FILE="$stage_dir/transfer.index"
          transfer_git() { git -c core.hooksPath=/dev/null "$@"; }
          transfer_git read-tree "$base" && transfer_git update-index -q --refresh &&
            transfer_git read-tree -m -u "$base" "$tree" \
            || stop_landing "Could not transfer the verified changes to $LAND"
          # Rebuild from the received files to check additions, removals,
          # modes and contents before disposing of the candidate.
          transfer_git read-tree "$base" && transfer_git --literal-pathspecs add -A -- "${changed[@]}" &&
            [ "$(transfer_git write-tree)" = "$tree" ] \
            || stop_landing "Transferred files in $LAND differ from the verified tree"
         ) || exit 1
         rm -f -- "$stage_dir/transfer.index" || stop_landing "Could not remove the transfer index"
       fi
       git -C "$APPLY" read-tree -m -u "$tree" "$base" &&
         git -C "$LAND" worktree remove "$APPLY" || stop_landing "Inspect the transferred checkout at $APPLY"
       if [ -n "$loom_staged" ]; then
         rm -f -- "$stage_dir/resync-apply.log" || stop_landing "Could not remove the apply log"
       fi
     fi
   fi
   ```

   If the fresh Repo Skills checkout still reports drift, inspect its
   `would add`, `would sync` and `would drop` lines. An older updater can
   replace itself and stamp the receipts before it knows about a new
   managed file. Start a fresh run from the same source SHA, select the
   release installer, preview its changes and confirm them before applying.
   The failed candidate remains available for comparison.
   If Loom produces ignored output or the clean apply changes any paths,
   inspect those files in the candidate. Resolve the cause and repeat the
   preview and apply before transferring changes or advancing the branch.

2. **Cross-check the flagged set before committing.** Staging is the last point
   at which a dropped repo-local patch is still cheap to recover. Record the
   exact index tree and show both reports from that tree. The tree identifies
   the contents and modes as well as the paths. Keep it beside the apply log
   for staged Loom, or with the worktree’s Git metadata for direct updates.

   ```bash
   stop_landing() { echo "ERROR: $1. Inspect the worktree at $APPLY." >&2; exit 1; }
   unset GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE GIT_INDEX_FILE
   case "$LAND_SHAPE" in
     default) dest="refs/heads/$DEFAULT" ;;
     feature) dest="refs/heads/$CUR" ;;
     tooling) dest="refs/heads/$BRANCH" ;;
     *) stop_landing "Missing selected destination" ;;
   esac
   [ "$(git -C "$LAND" symbolic-ref -q HEAD)" = "$dest" ] || stop_landing "The selected branch changed before review"
   review_dir=$(git -C "$APPLY" rev-parse --absolute-git-dir) || stop_landing "Could not locate the worktree"
   if [ "$APPLY" != "$LAND" ]; then
     review_dir=$(dirname "$APPLY")
   else
     review_dir="$review_dir/update-tools-run"
     [ -n "${RUN_ID:-}" ] && [ "$(cat "$review_dir/owner" 2>/dev/null)" = "$RUN_ID" ] \
       || stop_landing "This run does not hold $review_dir"
   fi
   base=$(git -C "$APPLY" rev-parse --verify HEAD) || stop_landing "Could not read HEAD"
   [ "$(git -C "$LAND" rev-parse --verify "$dest")" = "$base" ] || stop_landing "The destination moved before review"
   tree=$(git -C "$APPLY" write-tree) || stop_landing "Could not read the index tree"
   git -C "$APPLY" diff --stat "$base" "$tree" || stop_landing "Could not review the tree"
   # Net line delta per changed file (added - removed), most-negative first —
   # a resync that dropped a local patch shows up as a large negative number:
   (set -o pipefail
    git -C "$APPLY" diff --numstat "$base" "$tree" \
      | awk -F '\t' '{printf "%+d\t%s\n", $1 - $2, $3}' | sort -n
   ) || stop_landing "Could not review the line changes"
   # Publish the record together with a private name for this review's candidate.
   (set -o pipefail
    cd -- "$review_dir" && slot=$(mktemp update-tools-candidate.XXXXXXXX) &&
      printf '%s %s %s %s\n' "$dest" "$base" "$tree" "$slot" | tee "$slot" >/dev/null &&
      mv -- "$slot" update-tools-review.txt
   ) || stop_landing "Could not save the review record"
   ```

   Check that every path in the report belongs to the update. Stop if any
   other change is staged. On a commit retry, keep this review record and
   run only item 3. A hook may have changed the index during the first attempt.

   **Any file from step 4's `LOCAL MODIFICATIONS` set whose net delta is
   negative must be called out by name in the landing summary** — e.g.
   `roles/guide.md: -81 lines — flagged local modification was overwritten;
   re-apply before committing`. Never let it land silently. If the operator
   chose *apply and re-patch*, re-apply the patch **now**, stage that file,
   and re-run the review block until that file is no longer
   net-negative; if the patch will not re-apply cleanly, stop and report
   rather than committing the loss.

   A net-negative file that was **not** in the flagged set is normally a
   genuine upstream trim — mention it in the summary, but it needs no action.
   If step 4 flagged nothing, say so explicitly ("no repo-local modifications
   flagged") so the absence is a reported result rather than an unasked
   question.

3. **Commit + land on the checkout step 4 selected — without ever committing
   straight to the default branch.**

   A confirmed bump is safe to fast-forward-merge into *local* `$DEFAULT` on an
   unprotected repo (the `default` shape). But when
   `<this-repo>`'s default branch carries a PR-required ruleset or legacy
   branch protection, that local merge is a dead end: the resulting commit
   cannot be pushed straight to `$DEFAULT`, and the only way out by hand is to
   cherry-pick it onto a fresh branch off `origin/$DEFAULT`, open a PR, and
   reset local `$DEFAULT` afterwards (repo#530). That is why step 4 selected
   the checkout *before* the update ran: on the `tooling` shape the updater,
   the path check and the review use that tooling checkout. Commit hooks run
   in a detached worktree. For Loom this is the `--output` worktree its
   resync created. The verified commit fast-forwards the selected branch. Set the commit subject first:

   ```bash
   MSG="chore(tooling): update <tool> <old>→<new>"
   # Commit-drift update (version identical on both sides): <old>→<new> would
   # read "0.9.0→0.9.0" and say nothing. Use the installed commits instead:
   #   chore(tooling): update <tool> 0.9.0 (abc1234→def5678)
   #
   # Loom is the exception — use its own recognized subject (see below):
   #   MSG="chore(loom): resync installed Loom to v<new>"
   ```

   **Loom's commit subject is not negotiable.** Loom's
   `resync-installed.sh` local-divergence guard trusts an installed file only
   when its last commit subject matches `RESYNC_COMMIT_SUBJECT_RE`, and the
   generic `chore(tooling): update …` subject does not match. Commit a Loom
   update with a subject that does, and every other tool keeps the generic one:

   | Tool | `$MSG` |
   |------|--------|
   | Loom | `chore(loom): resync installed Loom to v<new>` |
   | Repo Skills, Anvil, kicad-tools | `chore(tooling): update <tool> <old>→<new>` |

   `<new>` must be a plain `X.Y.Z` — the regex is end-anchored, so nothing but
   an optional ` (#N)` may follow it. This also covers the commit-drift case:
   if Loom's version is identical on both sides, still emit the `v<new>` form,
   because the regex has no sha form. (Companion issue proposing a
   content-based guard: rjwalters/loom#12618.)

   Run this block on each attempt. Direct installs use their original checkout
   for applying and staging, then run commit hooks in a detached worktree
   populated from the reviewed index. Loom's staged update already has that
   worktree. The destination stays checked out on its selected branch.

   ```bash
   candidate=$APPLY
   stop_landing() { echo "ERROR: $1. Inspect $candidate (destination $LAND)." >&2; exit 1; }
   unset GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE GIT_INDEX_FILE
   review_dir=$(git -C "$APPLY" rev-parse --absolute-git-dir) || stop_landing "Could not locate the worktree"
   if [ "$APPLY" != "$LAND" ]; then
     review_dir=$(dirname "$APPLY")
   else
     review_dir="$review_dir/update-tools-run"
     [ -n "${RUN_ID:-}" ] && [ "$(cat "$review_dir/owner" 2>/dev/null)" = "$RUN_ID" ] \
       || stop_landing "This run does not hold $review_dir"
   fi
   read -r dest base tree slot verified < "$review_dir/update-tools-review.txt" || stop_landing "Missing review record"
   case "$LAND_SHAPE" in
     default) branch=$DEFAULT ;;
     feature) branch=$CUR ;;
     tooling) branch=$BRANCH ;;
     *) stop_landing "Missing selected destination" ;;
   esac
   [ "$dest" = "refs/heads/$branch" ] || stop_landing "The selected destination differs from the review"
   check_destination() {
     [ "$(git -C "$LAND" symbolic-ref -q HEAD)" = "$dest" ] || stop_landing "The checked-out destination changed"
     [ "$(git -C "$LAND" rev-parse --verify "$dest")" = "$base" ] || stop_landing "The destination moved since review"
   }
   check_destination
   [ "$(git -C "$APPLY" write-tree)" = "$tree" ] || stop_landing "The index differs from the reviewed tree"
   base_tree=$(git -C "$APPLY" rev-parse --verify "$base^{tree}") || stop_landing "Could not read the base tree"
   if [ "$tree" = "$base_tree" ]; then
     echo "Already current on $branch."
   else
     if [ "$APPLY" = "$LAND" ]; then
       [[ "$slot" =~ ^update-tools-candidate\.[[:alnum:]]{8}$ ]] || stop_landing "Invalid candidate name"
       candidate="$review_dir/$slot"
       if [ ! -e "$candidate" ]; then
         git -C "$LAND" worktree add --detach --no-checkout "$candidate" "$base" || stop_landing "Could not create the candidate"
         git -C "$candidate" read-tree -mu "$tree" || stop_landing "Could not populate the candidate from the reviewed tree"
       fi
     fi
     [ -d "$candidate" ] && [ "$(git -C "$candidate" rev-parse --show-toplevel)" = "$(cd "$candidate" && pwd -P)" ] || stop_landing "Missing candidate worktree"
     if git -C "$candidate" symbolic-ref -q HEAD >/dev/null; then stop_landing "The candidate must be detached"; fi
     commit=$(git -C "$candidate" rev-parse --verify HEAD) || stop_landing "Could not read the candidate"
     [ "$(git -C "$candidate" write-tree)" = "$tree" ] || stop_landing "The candidate index differs from the reviewed tree"
     if [ -z "$verified" ]; then
       [ "$commit" = "$base" ] || stop_landing "Candidate base changed"
       git -C "$candidate" commit -m "$MSG" \
         || stop_landing "Commit refused. Fix the cause and retry this block with the original review record"
       commit=$(git -C "$candidate" rev-parse --verify HEAD) || stop_landing "Could not read the commit"
     elif [ "$commit" != "$verified" ]; then
       stop_landing "The candidate changed after verification"
     fi
     [ "$(git -C "$candidate" show -s --format='%P %T' "$commit")" = "$base $tree" ] \
       || stop_landing "Candidate $commit differs from the reviewed parent or tree"
     # A refused fast-forward can retry this verified commit without running hooks twice.
     (cd -- "$review_dir" && printf '%s %s %s %s %s\n' "$dest" "$base" "$tree" "$slot" "$commit" > update-tools-review.next &&
       mv -- update-tools-review.next update-tools-review.txt) || stop_landing "Could not record the verified candidate"
     check_destination
     if [ -f "$review_dir/loom-source-sha" ]; then
       check_update_pins "$LAND" "$base" loom || stop_landing "Resolve the destination pin policy"
     elif [ -f "$review_dir/repo-source-sha" ]; then
       check_update_pins "$LAND" "$base" repo || stop_landing "Resolve the destination pin policy"
     fi
     git -C "$LAND" merge --ff-only --no-autostash --no-overwrite-ignore "$commit" \
       || stop_landing "Could not fast-forward $branch to the verified candidate $commit"
     [ "$(git -C "$LAND" rev-parse --verify "$dest")" = "$commit" ] || stop_landing "The destination no longer points to $commit"
     echo "Landed $commit on $branch in $LAND."
   fi

   kept=
   if [ -e "$review_dir/isolated" ]; then
     # Removing a worktree silently deletes ignored files the installer wrote.
     kept=$(git -C "$candidate" ls-files --others --ignored --exclude-standard) || stop_landing "Could not list ignored output"
   fi
   if [ -n "$kept" ]; then
     echo "Kept $candidate: copy what you need of these ignored files, then remove the worktree:"
     echo "$kept"
   elif [ "$candidate" != "$LAND" ]; then
     git -C "$LAND" -c status.showUntrackedFiles=normal worktree remove "$candidate" \
       || stop_landing "Inspect the uncommitted files before removing the candidate"
   fi
   (cd -- "$review_dir" && rm -f -- update-tools-review.txt)
   if [ "$APPLY" != "$LAND" ]; then
     (cd -- "$review_dir" && rm -f -- resync-apply.log)
     if [ -z "$kept" ]; then rm -f -- "$review_dir/isolated"; fi
   else
     (cd -- "$review_dir" && rm -f -- update-tools-paths.z owner)
   fi
   rmdir "$review_dir" 2>/dev/null || true
   ```

   On a refused commit, inspect the candidate index and retry against the
   original review record. On a parent or tree mismatch, the candidate commit
   stays in the detached worktree named in the error. The destination still
   points to its reviewed base.

   A refused fast-forward preserves the destination and the verified commit.
   `--no-autostash` and `--no-overwrite-ignore` protect overlapping working
   changes and ignored files. Inspect the path printed in the error with
   `git -C "$candidate" status -uall` and `git -C "$candidate" show --stat HEAD`.
   Once the destination is back on its reviewed ref and base and the overlap
   is resolved, retry item 3. It checks the saved commit again before landing.
   If the update needs a new base or tree, review that change first.

   **Pushing the `tooling/…` branch and opening the PR happens only on
   explicit operator confirmation — never automatically:**

   ```bash
   # $BRANCH here is the name re-derived from $WT in step 4 — the actual local
   # branch — so this pushes the right refspec on both worktree paths. Using
   # the requested `tooling/update-…` name on the worktree.sh path would fail
   # with `src refspec … does not match any`, since the branch there is
   # `feature/tooling/update-…`.
   git -C "$WT" push -u origin "$BRANCH"
   gh pr create --head "$BRANCH" --base "$DEFAULT" --title "$MSG" \
     --body "Automated tool bump via /repo:update-tools (Safety Rule 5 carve-out)."
   ```

   This is a **narrow carve-out of Safety Rule 5** ("never push"), scoped to
   the `tooling/…` branch alone, confirmed by the operator each time — not a
   repeal of the rule. Rule 5's prohibition on pushing `$DEFAULT` itself is
   unchanged: nothing in this path ever pushes `$DEFAULT`, protected or not.

4. **Report** the resulting commit (`git -C "$LAND" log --oneline -1`), the
   flagged-set outcome from item 2, which `$LAND_SHAPE` was taken and why
   (`default` / `feature` / `tooling` — on `tooling`, quote
   `$PROTECTION_SOURCE` as the detector set it, e.g. "ruleset rule(s):
   pull_request", and name `$BRANCH`, the branch actually landed on, which
   the `worktree.sh` path `feature/`-prefixes; for Loom, that it was staged
   through `--output` and the primary checkout was not written), and — for
   the two shapes that
   stop at a local commit (`default`, `feature`) — a reminder that it has
   **not** been pushed (run `git push` explicitly to share it). The `tooling`
   shape's PR, once opened, is already shared; report its URL instead of a
   push reminder.
