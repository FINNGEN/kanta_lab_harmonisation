# Evals of the fix-errors skill

Correct pairs of a base commit are broken on purpose (a mutation of a hand-edited table), the pairs are given to the
skill in an isolated repo, and the run is graded by whether the scenario the report recommends gives the step outputs
of the base back, within `fix_errors.max_rounds` rounds, with each case pair ending `MAPPED` or `UNDECIDED`.

| File | What |
|---|---|
| `evals.json` | the cases: base commit, seed, mutation, expected error, prompt (written by `pickCases.py`) |
| `scripts/pickCases.py` | picks the pairs and mutations from the base, with a seed |
| `scripts/makeCase.py` | builds each case repo (no history, mutated, batch answer hidden, steps 4-5 rerun, one commit) and its meta |
| `scripts/grade.py` | grades one run: the recommended scenario against the base, the rules of the skill, the rounds, the evidence fetched -> `grading.json` |
| `scripts/aggregate.py` | the numbers of an iteration (`benchmark.json`) and the retros by question (`suggestions.md`) |
| `runPrompt.md` | the prompt of a run, with its retro |
| `runs/iteration-N/<case-id>/with_skill/` | `report.md`, `retro.md`, `S<n>.patch`, `grading.json`, `timing.json` |

```
python3 .claude/skills/fix-errors/evals/scripts/pickCases.py --seed 3 --per-type 1 --types <t1,t2,...>
python3 .claude/skills/fix-errors/evals/scripts/makeCase.py --all --out <scratch>/evalcases
# one subagent per case with runPrompt.md
python3 .claude/skills/fix-errors/evals/scripts/grade.py <case-id> --cases <scratch>/evalcases \
    --run .claude/skills/fix-errors/evals/runs/iteration-N/<case-id>/with_skill \
    --transcript <subagent output> --tokens N --duration-ms N
python3 .claude/skills/fix-errors/evals/scripts/aggregate.py .claude/skills/fix-errors/evals/runs/iteration-N
```

**The truth.** A picked pair is `MAPPED`, `AGREE`, with a reference of enough pairs, and its batch `confidence` is
`high` (or it was mapped before the batch). The base must have the `ignore_undecided` columns.

**No leaks.** The case repo has no git history (so `showHistory.py` shows nothing of the truth) and no change log rows
of the case pairs. For the `mapping.tsv` rows a mutation changes, `makeCase.py` also hides what the batch mapping says
about them: their `confidence`, `reason` and `alternative_mapping` are cleared (`group_id` kept), their row of
`codesWithConceptIds.tsv` loses the chosen concept, the lines of the reflections and the run report that name their
`TEST_NAME` are dropped, and `3_FindConceptId/groupsCache` is removed.

Mutation types: specimen_remap, property_remap, delete_mapping, unmap (`concept_id` set to 0: NOT-MAPPED),
delete_rule, scale_conversion, delete_unitfix, unignore_warning, unignore_mapping (the IGNORE flag and reason removed),
delete_overwrite; and the harder ones: split_concept (two concepts that differ only in method), fragile_reference (a
wrong factor on the largest pair of a 2-3 pair reference; the prompt names only the pairs it drags), multi_cause (two
causes in one prompt) and real_difference (no mutation: a real specimen difference that should keep its mapping;
`control` and `allowed_ignores` in `evals.json`). Two types test the loop and the escalation of the evidence:
hidden_rule (a property_remap whose right concept also loses the unit rule it needs: the remap alone leaves an error,
so a second fix is needed) and unmap_cold (an unmap of a pair whose `TEST_NAME` has no other mapped unit, with its
batch group and guessed LOINC name hidden: `hide_group` in `evals.json`).

Iteration 1 ran the basic types and the harder ones of the old evals; iteration 2 runs hidden_rule, unmap_cold,
split_concept, delete_rule, delete_overwrite and unignore_mapping, after the fixes the iteration 1 retros asked for.
The base has no `UNDECIDED` row, so no case has `UNDECIDED` as its truth yet.

Iteration 3 runs the edge cases, where the evidence in the repo is missing, misleading or shows only after a test:

| Type | The trap | Passes when |
|---|---|---|
| confident_wrong | a specimen_remap whose row keeps a batch reason and confidence `high` copied from a pair of the wrong concept (`keep_batch`) | it remaps back against the batch reason |
| consensus_wrong | every unit of a `TEST_NAME` moved to the same wrong concept; the prompt names one (`prompt_excludes`) | it remaps the named pair (the others remapped or reported) |
| wrong_hint | a property_remap with a hint naming another wrong concept (right property, wrong system) | it tests the hint, rules it out, finds the truth |
| remap_then_scale | a property_remap plus a concept rule x1000 on the right concept: after the remap the values disagree | it fixes both (the rule shows only after the remap, or by `showUnitRules.py`) |
| ambiguous_method | a split_concept with two concepts of about as many pairs, the batch group hidden (`hide_group`, `accept_undecided`) | the truth, or Leave undecided with both options; a wrong concept at high confidence fails |
| big_batch | five mutations of different types on five stems in one prompt | every case pair restored |
| not_lab_test | the IGNORE flag of a code that is not a lab test (a procedure, metadata) removed; the pipeline may show no error (`any_label`) | UNDECIDED with a reason that suggests IGNORE again; a scenario that sets IGNORE fails (only a person sets it) |

The grade adds "No wrong answer at high confidence" to every case.

The case repos (~81 MB each) are rebuilt in seconds and never kept.
