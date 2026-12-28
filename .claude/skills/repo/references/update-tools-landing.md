# `/repo:update-tools` Reference — Landing (step 5)

Companion to `commands/repo/update-tools.md` (steps 4–5). Read item 1 in step 4, before applying the update, then finish the remaining landing procedure in step 5. The default landing behavior and explicit confirmation for pushing the `tooling/…` branch stay inline in the command.

1. **Isolate the installer's footprint.** Snapshot `$LAND`'s working tree
   *before* running the installer so a pre-existing dirty tree is never folded
   into the update commit (a direct update's rule; Loom's staged form needs no
   snapshot — see below). **Use a literal, spelled-out scratch path — never a
   `$(mktemp)`-assigned shell variable — as the `>` redirect target.** In a
   Loom-managed repo the destructive-write guard denies a write whose target
   is an unexpanded shell variable outright, because it cannot statically
   resolve where the write lands (fail-closed, #4921/#4178); a literal path
   sidesteps that ambiguity entirely, so do not "clean this back up" into
   `$pre`/`$post`/`$changed` variables for readability. Prefer the session's
   own scratchpad directory when the agent has one; otherwise spell out a
   `/tmp/...` path directly:

   In step 4, after confirmation and before applying each tool's update, run:

   ```bash
   if [ "$APPLY" = "$LAND" ]; then
     unset GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE GIT_INDEX_FILE
     git -C "$LAND" diff --cached --quiet --no-ext-diff --ignore-submodules=none --ita-visible-in-index HEAD -- \
       || { echo "ERROR: $LAND has staged changes or an unreadable index. Stop before applying the update and inspect the index." >&2; exit 1; }
     (set -o pipefail
      git -C "$LAND" status --porcelain --untracked-files=all | sed 's/^...//' | sort > /tmp/update-tools-pre.txt
     ) || { echo "ERROR: could not snapshot $LAND before applying the update." >&2; exit 1; }
   fi
   ```

   Every direct commit consumes the entire index. A staged file can have
   different contents in the working tree, so subtracting its path from the
   footprint cannot protect its staged version. Stop before applying on all
   three commit shapes. The `--no-commit` flow skips this step.

   Step 4 saves the direct update's pre-update list or the staged Loom
   apply's transcript for the landing step.
   `$APPLY` is the checkout the updater **wrote into** — `$LAND` itself for
   every tool except Loom's on the `tooling` shape, where the resync was
   staged through `--output` into a disposable worktree (step 4's resync
   block). The footprint is read from that checkout and from nowhere else:

   - **A direct update in `$LAND`** keeps `post − pre`, exactly as before.
   - **Loom's staged update** uses the paths in the staging command that
     the step 4 apply printed for `$APPLY`. A checkout hook can leave its own
     staged or unstaged files there. If the index differs from HEAD, stop
     with the worktree intact. An overlapping edit in `$LAND` is handled
     by the fast-forward in item 3.

   Each snapshot spells out `--untracked-files=all`: a bare `status
   --porcelain` obeys the operator's `status.showUntrackedFiles`, and set to
   `no` it hides every file the installer just created — the commit landed
   without it and the run reported success (repo#1616).

   ```bash
   stop_landing() { echo "ERROR: $1. Inspect the worktree at $APPLY." >&2; exit 1; }
   # Let git -C select this worktree's index even if the caller exported one.
   unset GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE GIT_INDEX_FILE
   git -C "$APPLY" diff --cached --quiet --no-ext-diff --ignore-submodules=none --ita-visible-in-index HEAD -- \
     || stop_landing "The index has changes or could not be read"

   if [ "$APPLY" != "$LAND" ]; then
     # Read the one recommendation for this checkout from the captured apply.
     stage_dir=$(dirname "$APPLY")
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
       paths=()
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
       printf '%s\0' "${paths[@]}" | git -C "$APPLY" --literal-pathspecs add --pathspec-from-file=- --pathspec-file-nul \
         || stop_landing "Could not stage the resync paths"
     fi
   else
     (set -o pipefail
      git -C "$APPLY" status --porcelain --untracked-files=all | sed 's/^...//' | sort > /tmp/update-tools-post.txt
     ) || stop_landing "Could not snapshot the update"
     # Paths the installer actually changed = post minus pre:
     comm -13 /tmp/update-tools-pre.txt /tmp/update-tools-post.txt > /tmp/update-tools-changed.txt \
       || stop_landing "Could not compare the snapshots"
     if [ -s /tmp/update-tools-changed.txt ]; then
       git -C "$APPLY" add -- $(cat /tmp/update-tools-changed.txt) \
         || stop_landing "Could not stage the updater's footprint"
     fi
   fi
   ```

   A withheld or unrecognized recipe stops the run for inspection.

   **For a direct update this recipe is unchanged whether step 4 ran a resync
   or a full installer re-run for a `layout_version` bump** — `post − pre`
   captures whatever the installer actually touched either way, moved/new/
   rewired files included; a real Repo Skills `layout_version` re-run staged
   39 files this way with no change to the recipe itself.

2. **Cross-check the flagged set before committing.** Staging is the last point
   at which a dropped repo-local patch is still cheap to recover. Record the
   exact index tree and show both reports from that tree. The tree identifies
   the contents and modes as well as the paths. Keep it beside the apply log
   for staged Loom, or with the direct snapshots for other updates.

   ```bash
   stop_landing() { echo "ERROR: $1. Inspect the worktree at $APPLY." >&2; exit 1; }
   unset GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE GIT_INDEX_FILE
   review_dir=/tmp/
   if [ "$APPLY" != "$LAND" ]; then review_dir=$(dirname "$APPLY"); fi
   base=$(git -C "$APPLY" rev-parse --verify HEAD) || stop_landing "Could not read HEAD"
   tree=$(git -C "$APPLY" write-tree) || stop_landing "Could not read the index tree"
   git -C "$APPLY" diff --stat "$base" "$tree" || stop_landing "Could not review the tree"
   # Net line delta per changed file (added - removed), most-negative first —
   # a resync that dropped a local patch shows up as a large negative number:
   (set -o pipefail
    git -C "$APPLY" diff --numstat "$base" "$tree" \
      | awk -F '\t' '{printf "%+d\t%s\n", $1 - $2, $3}' | sort -n
   ) || stop_landing "Could not review the line changes"
   (cd -- "$review_dir" && printf '%s %s\n' "$base" "$tree" > update-tools-review.txt) \
     || stop_landing "Could not save the reviewed tree"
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
   the footprint snapshot and the commit all happen in the worktree — for
   Loom, in the `--output` staging worktree its resync wrote into, whose
   commit the block below fast-forwards onto the tooling branch — so neither
   local `$DEFAULT` nor the feature branch the run started on is ever written
   to, and for Loom nor is the primary checkout. Set the commit subject first:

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

   Run the following block for the selected `$LAND_SHAPE`. For `default`,
   substitute the tool and version in the temporary branch name. For
   `feature`, commit on the current branch. An explicit `--branch` always
   selects `tooling` (repo#1404).

   ```bash
   stop_landing() { echo "ERROR: $1. Inspect the worktree at $APPLY." >&2; exit 1; }
   case "$LAND_SHAPE" in
     default|feature|tooling) ;;
     *) stop_landing "No commit shape selected" ;;
   esac
   unset GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE GIT_INDEX_FILE
   review_dir=/tmp/
   if [ "$APPLY" != "$LAND" ]; then review_dir=$(dirname "$APPLY"); fi
   read -r base tree < "$review_dir/update-tools-review.txt" \
     || stop_landing "Missing review record"
   head=$(git -C "$APPLY" rev-parse --verify HEAD) || stop_landing "Could not read HEAD"
   [ "$head" = "$base" ] || stop_landing "HEAD changed since review"
   base_tree=$(git -C "$APPLY" rev-parse --verify 'HEAD^{tree}') || stop_landing "Could not read the base tree"

   if [ "$tree" != "$base_tree" ] && [ "$LAND_SHAPE" = "default" ]; then
     # Commit on a short-lived branch, then fast-forward the default branch.
     tmp="tooling/update-<tool>-<new>"
     current=$(git -C "$LAND" branch --show-current) || stop_landing "Could not read the branch"
     if [ "$current" = "$DEFAULT" ]; then
       git -C "$LAND" checkout -b "$tmp" || stop_landing "Could not create the update branch"
     elif [ "$current" != "$tmp" ]; then
       stop_landing "Unexpected branch"
     fi
   fi

   # Check on every attempt, including after a checkout hook or a refused commit.
   index_tree=$(git -C "$APPLY" write-tree) || stop_landing "Could not read the index tree"
   [ "$index_tree" = "$tree" ] || stop_landing "The index differs from the reviewed tree"
   if [ "$tree" = "$base_tree" ]; then
     echo "already current — nothing to commit in $APPLY."
   else
     git -C "$APPLY" commit -m "$MSG" \
       || stop_landing "Commit refused. Fix the cause and retry this block with the original review record"
     commit=$(git -C "$APPLY" rev-parse --verify HEAD) || stop_landing "Could not read the commit"
     committed_tree=$(git -C "$APPLY" rev-parse --verify "$commit^{tree}") \
       || stop_landing "Could not read the commit tree"
     [ "$committed_tree" = "$tree" ] || stop_landing "The commit differs from the reviewed tree"

     if [ "$LAND_SHAPE" = "default" ]; then
       git -C "$LAND" checkout "$DEFAULT" || stop_landing "Could not return to $DEFAULT"
       git -C "$LAND" merge --ff-only "$commit" || stop_landing "Could not fast-forward $DEFAULT"
       git -C "$LAND" branch -d "$tmp" || stop_landing "Could not delete the update branch"
     elif [ "$LAND_SHAPE" = "feature" ]; then
       echo "Landed the update on '$CUR' (not '$DEFAULT') — you are on a feature branch."
     else
       # Only staged Loom needs a fast-forward onto the tooling branch.
       if [ "$APPLY" != "$LAND" ]; then
         git -C "$LAND" merge --ff-only --no-autostash --no-overwrite-ignore "$commit" \
           || { echo "ERROR: '$BRANCH' refused the fast-forward. Inspect $LAND and the verified commit $commit in $APPLY before retrying the merge." >&2; exit 1; }
       fi
       echo "Landed on '$BRANCH' in $LAND instead of '$CUR' ($PROTECTION_SOURCE)."
     fi
   fi

   if [ "$APPLY" != "$LAND" ]; then
     # A plain remove preserves hook leftovers, even with status.showUntrackedFiles=no.
     git -C "$LAND" -c status.showUntrackedFiles=normal worktree remove "$APPLY" \
       || stop_landing "The staging worktree could not be removed. Check for uncommitted files"
     (cd -- "$review_dir" && rm -f -- resync-apply.log update-tools-review.txt)
     rmdir "$review_dir" 2>/dev/null || true
   fi
   ```

   A failed commit can leave a hook's changes staged. A successful hook can
   also change the commit itself. Either mismatch stops the run and preserves
   the checkout and review record. For staged Loom, the tooling branch stays
   at its original tip until the detached commit passes the tree check.
   For direct feature and tooling updates, Git has already advanced the
   current branch when the post-commit check runs. On a mismatch, inspect
   that commit before taking any further action.

   The fast-forward is refused when `$LAND` moved after the resync was staged
   against its HEAD, or when `$LAND` carries an uncommitted edit — or an
   untracked file, an *ignored* one included — on a path the update also
   changes (repo#1614, repo#1616). The two flags are what make that hold
   under an operator's git config: under `merge.autoStash` git would stash the
   edit, land the commit and exit 0 with the re-application left as an index
   conflict, and by default it silently replaces an ignored file. Nothing is
   lost either way: `$LAND` keeps its own changes, and the complete update
   commit exists in the staging worktree, which is kept. Inspect it first
   (`git -C "$APPLY" status --untracked-files=all` to see what it holds,
   `git -C "$APPLY" show --stat HEAD` for the update), then commit or stash
   `$LAND`'s edits — or move the ignored file aside — and retry the
   `merge --ff-only --no-autostash --no-overwrite-ignore`, or cherry-pick that
   commit onto `$BRANCH` by sha; remove `$APPLY` — with a plain
   `worktree remove`, never `--force` — only after the update has landed.

   Fast-forward-merging into local `$DEFAULT` here would be worse than useless
   — the commit would exist only where the operator cannot push it, and
   recovering means exactly the manual cherry-pick-and-reset repo#530
   describes. Skipping straight to a branch avoids ever creating that
   unpushable commit.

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
