# 6_TrackChanges

Keeps, for every `TEST_NAME[MEASUREMENT_UNIT]` pair, the list of commits that changed its harmonisation. The
details of each change (what was checked, what was decided, the result) are in the body of the commit, so the
git history is the log of the cases and this table is its index by pair.

This step has no scripts and no `run.sh`: the table is written when committing, by the `accept-fix` skill
(`.claude/skills/accept-fix/SKILL.md`) and the `commit` skill (`.claude/skills/commit/SKILL.md`).

## Inputs

None. The table is updated from the git history: `evaluatedHarmonisedKantaAgregatedTable.tsv` of
`DATA/5_EvaluateHarmonisedData/` before and after a commit.

## Outputs

In `DATA/6_TrackChanges/`:

- `TestCodeUnitChanges.tsv` — one row per pair with at least one change:

| Column | Description |
|---|---|
| `TEST_NAME` | The test of the pair |
| `MEASUREMENT_UNIT` | The unit of the pair as it arrives in Kanta (empty when there is none) |
| `changes` | Comma separated list of the commits that changed the pair, oldest first: the short commit hash (`a4bcce7`), or `#<issue>:<commit>` (`#12:a4bcce7`) when the change was made for a GitHub issue |
| `correction_source` | The context of the correction, asked from the user by `accept-fix` (e.g. "Errors compared to DF13", "Errors from stability check"). Empty for a pair never corrected by the skill |
| `correction_reason` | One or two sentences of the `fix-errors` case report: what was wrong and what the correction is. Empty for a pair never corrected by the skill; a later correction replaces it |
| `correction_reason_confidence` | `high`, `medium` or `low`: the confidence of the correction (the dashboard shows it in the Mapping Notes box in place of the batch confidence) |
| `number_of_iterations` | The rounds of the `fix-errors` call that made the correction |

## Action

After a commit that changes `evaluatedHarmonisedKantaAgregatedTable.tsv` (a `DATA` commit, from an edit of
`2_Harmonisation` or a rerun after a change of the code), the commit skill runs

```
python3 .claude/skills/commit/scripts/logChanges.py <commit> [<issue_number>] [--corrections <file>]
```

`--corrections` is given by `accept-fix`: a TSV with the columns `TEST_NAME`, `MEASUREMENT_UNIT`,
`correction_source`, `correction_reason`, `correction_reason_confidence` and `number_of_iterations` of the pairs of the case (from the
Outcome table of the `fix-errors` report). The pairs of the file that the commit changed get those four values;
the other pairs the commit changed only get the commit in `changes`.

which adds the commit to the `changes` of every pair whose row differs from the parent commit in
`mapping_status`, `harmonisation_values_status`, `UNIT`, `concept_id`, `target_unit`, `HARMONISED_UNIT`,
`CONVERSION` or `mapping_warning_messages`, or that is new and mapped (not `MISSING`). A change of the KS alone
(e.g. because the reference of the pair changed) is not logged. The skill then commits the table and reruns
`7_BuildDashboard` (the dashboard is gitignored, so only the local copy is refreshed).

`7_BuildDashboard` shows the commits (the changelog) and the correction in the hover of the Mapping Notes column
of the Mapping Table.

## Env vars

None.

## How to run

Nothing to run: see Action.
