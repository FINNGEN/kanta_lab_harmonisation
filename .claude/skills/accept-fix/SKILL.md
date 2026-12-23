---
name: accept-fix
description: Use when the user accepts or rejects a fix suggested by the fix-errors skill (e.g. "accept S1", "go with S2", "reject all", "clean up the worktrees"). Accept merges the table changes of .worktrees/S<n> into the main tree, reruns the pipeline, checks every case pair ends MAPPED or UNDECIDED and the result is the one of the worktree, commits it with the case report as the body, logs the commit with the correction (source, reason, confidence, iterations) in DATA/6_TrackChanges/TestCodeUnitChanges.tsv, and removes the worktrees; reject only removes them.
---

# Accept fix

Finishes a case of the `fix-errors` skill: **accept** one scenario (`S1`, `S2`, ...) into the main tree and commit
it, or **reject** all. Either way, every worktree under `.worktrees/` is removed at the end, so the next case starts
clean. The user's choice of a scenario ("accept S2") is the request to merge **and commit** it: this is the one
place where an agent commits without a second ask. It never pushes and never amends.

The final decision of every case pair is `MAPPED` or `UNDECIDED` (the `ignore_undecided` flag of `mapping.tsv`,
with its reason): the scenario already holds it. **`IGNORE` is never merged by this skill**: it is set only by a
person, by hand (`README.md`, "Harmonisation workflow"). If the diff of the scenario sets, removes or changes an
`IGNORE` in `mapping.tsv`, stop and do not merge.

## Accept S<n>

1. **Check.** The main tree has `git status -- DATA` clean, and the worktree is at the same commit
   (`git -C .worktrees/S<n> rev-parse HEAD` = `git rev-parse HEAD`). The case report of `fix-errors` is at hand
   (in the conversation): its Outcome table gives, for each pair, `correction_reason` and `confidence`, and its
   header the **Rounds**. Otherwise stop and say why.
   **Ask the user for the context of the correction** (`correction_source`, one short text for the whole case, e.g.
   "Errors compared to DF13", "Errors from stability check", "Issue #12"), offering the **Source** of the report as the
   default. Do not make one up.
2. **Merge the hand-edited changes** (the tables of `2_Harmonisation` and the `ignore` flags of the warning tables):
   ```
   git -C .worktrees/S<n> diff HEAD --binary -- DATA/2_Harmonisation \
     'DATA/4_BuildHarmonisationTable/*_warning.tsv' 'DATA/5_EvaluateHarmonisedData/*_warning.tsv' | git apply
   ```
   Read `git diff --stat` in the main tree: only those files may have changed.
3. **Rerun** in the main tree, from step 4 (or from step 5 when only the `ignore` flags of step 5 changed), then
   5 and 7, each as `./SCRIPTS/<step>/run.sh DATA --env build`; check each exits with 0.
4. **Verify** the result is the one the user reviewed, and that the case is decided.
   - The step outputs are the same as in the worktree:
     ```
     for f in DATA/4_BuildHarmonisationTable/harmonisationTable.tsv \
              DATA/5_EvaluateHarmonisedData/evaluatedHarmonisedKantaAgregatedTable.tsv; do
       cmp -s "$f" ".worktrees/S<n>/$f" && echo "same: $f" || echo "DIFFERS: $f"; done
     ```
     A difference means the main tree is not at the commit of the worktree or the code changed: stop and report it,
     keep the worktrees.
   - Each case pair has `mapping_status` `MAPPED` or `UNDECIDED` in the evaluated table (the pairs of the Outcome
     table): `python3 .claude/skills/fix-errors/scripts/showPairs.py <pair> ...`. A pair in any other status is not
     decided: stop, say which, and keep the worktrees (the user may still ask to commit it as it is).
5. **Commit the case** with the `commit` skill rules: one `DATA (Harmonisation)` commit of the merged tables and
   the rerun outputs (and any other area the case changed, in the order Infra → SCRIPTS → Docs → DATA). Its body is
   the case report of `fix-errors`, and `#<issue>` when the work was for a GitHub issue. End with the co-author
   trailer.
6. **Log the commit** with the correction of each case pair. Write a TSV outside the repo (the scratchpad or
   `/tmp`) with one row per pair of the Outcome table:

   ```
   TEST_NAME	MEASUREMENT_UNIT	correction_source	correction_reason	correction_reason_confidence	number_of_iterations
   p-inr	inr	Errors compared to DF13	Batch chose a Blood concept for a plasma test; remapped to the Plasma concept	high	1
   ```

   `correction_source` is the context the user gave (the same text on every row); `MEASUREMENT_UNIT` is the unit of the pair as it arrives in Kanta (empty for a MISSING pair or a pair without a
   unit); `correction_reason_confidence` is `high`, `medium` or `low`; `number_of_iterations` is the Rounds of the
   report. Then

   ```
   python3 .claude/skills/commit/scripts/logChanges.py <hash> [<issue_number>] --corrections <the TSV>
   ./SCRIPTS/7_BuildDashboard/run.sh DATA --env build
   ```

   and commit the table as `DATA (TrackChanges): Log <hash> for <n> pairs`. The pairs the commit changed that are
   not in the TSV (side effects) only get the commit in `changes`; a warning says when a pair of the TSV was not
   changed by the commit.
7. **Remove the worktrees** (below).
8. **Report:** the scenario accepted, the files changed, the reruns, the status of each case pair, the commits
   (`<hash>` and subject, in order), and any pair that is not `MAPPED` or `UNDECIDED`.

## Reject

Remove the worktrees (below). The main tree never changed, nothing is committed or logged.

## Remove the worktrees

Every worktree under `.worktrees/`, also those left from an earlier case (e.g. `.worktrees/A`, `.worktrees/B`):

1. List what each holds before removing it, so the report says what was discarded:
   `git -C .worktrees/<X> status --short -- DATA/2_Harmonisation` and its `HEAD`.
2. `git worktree remove --force .worktrees/<X>` for each, then `git worktree prune`, and delete
   `.worktrees/compare.html`.
3. Check `git worktree list` shows only the main tree.
