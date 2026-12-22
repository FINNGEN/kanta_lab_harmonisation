---
name: fix-errors
description: Use when the user (or another step) gives one or more Kanta pairs TEST_NAME[UNIT] to fix, with or without hints on why or how (e.g. "fix p-inr SpecimenMismatch", "why does s-tsh disagree", "map p-xyz", "fix these errors, the unit is mmol/l"). With DATA committed, it iterates: reads the pairs' status, reasons about what is missing, fetches only the evidence that helps (repo first, then Finnish lab catalogues online, then Hecate), tests fixes in git worktrees against HEAD, and repeats until each pair is MAPPED or, after the rounds allowed, UNDECIDED with its options. It does not choose the pairs, nor merge the result into the working branch (accept-fix).
---

# Fix errors

**Given one or more pairs, and optionally hints on them, make each pair `MAPPED`, or leave it `UNDECIDED` with
the options a person has to choose from** (when the evidence shows the code should not be mapped, it is left
`UNDECIDED` with a reason that suggests `IGNORE`: **the skill never sets `IGNORE`**, a person does, by hand). This is the **fix-errors** action of the Harmonisation workflow
(`README.md`): fix, test, and fix again until the errors are gone, or until they cannot be fixed with certainty.

**Fetch only what helps.** Each round starts from what the last one showed and asks what is still unknown. The
repo is cheap and always read first; the web and Hecate are slow and read only when the repo cannot settle the case.

```
pairs + hints
 └─ 0 local pull: status, batch mapping, warnings, history (always, once for all the pairs)
    1 reason:  what is the problem of each pair, and what would settle it?
    2 fetch:   only that, cheapest source first
    3 propose: one or more fixes (scenarios)
    4 test:    one worktree each, rerun, compare with HEAD
    5 judge:   MAPPED                          -> done for that pair
               not settled, rounds left         -> back to 1 with what the test showed
               nothing left, or no rounds left  -> UNDECIDED (options + reason)
    6 present: one case report for the call
```

Who picks the pairs, and who merges the result into the working branch (`accept-fix`), is outside this skill.

## Input

- **Pairs:** one or more `TEST_NAME[MEASUREMENT_UNIT]` (any unitFix form, see "Selecting pairs").
- **Hints (optional):** why the pair fails, how to fix it, or knowledge about it ("remap to 3022217", "the unit is
  mmol/l", "this is a rapid test", issue #n). A hint is evidence to test, never assumed right.
- **Output instructions (optional):** where or how to give the report (a file, a short summary), or a step to skip
  (e.g. step 7). By default, in the chat, with every step.

**One loop per call.** The pairs of a call share the rounds: fetch what any of them needs, and test one scenario
per alternative across all of them when they share a cause. Pairs with different causes can be fixed by
different rows of the same scenario.

**Rounds.** A round is one set of scenarios tested in worktrees (step 4). At most `fix_errors.max_rounds` rounds
per call (`DATA/settings.yaml`). Gathering evidence is not a round.

**Preconditions:** stop and say so when one fails.

- `git status -- DATA` is clean: `HEAD` is the baseline of every scenario, and one call is one commit.
  Uncommitted code, docs or skills are fine, but say the scenarios run the committed code.
- `git worktree list` shows no `.worktrees/` left from another call: ask the user to finish it with `accept-fix`
  (accept or reject) first.

## Guardrails

- Edit only the tables of `DATA/2_Harmonisation/` and the `ignore` column of the warning tables, and only in the
  worktrees (`scripts/setRow.py` refuses the main tree). The main tree stays at `HEAD`. Never edit a step output
  or `3_Target` by hand.
- A problem in the code or the input data is reported, not fixed (mode 1 or the user).
- **No circles.** Never set a row back to a value it had before (`showHistory.py` prints `CIRCLE`, or shows the
  earlier value) unless the evidence that changed it is shown wrong. Read the commit that changed it first.
- Three ways to set a finding aside, always named like this (`references/errors.md`):
  - **Ignore warning `<label>`**: `ignore` = `TRUE` in a `_warning.tsv`. The mapping is right; the pair ends
    `MAPPED`. Only for a warning of the pairs of the call, and only with evidence that the difference is real.
  - **Leave undecided**: `ignore_undecided` = `UNDECIDED` and an `ignore_undecided_reason` in `mapping.tsv`. The
    errors cannot be fixed with certainty; the reason names the options left (`<concept_id> <name>: <for/against>`).
  - **Ignore mapping** (`ignore_undecided` = `IGNORE`): **NEVER set by the skill, not even in a worktree.** It is
    set only by a person, by hand (`README.md`, "Harmonisation workflow"). When the evidence points to it (a code
    that is not a lab test; a lost ignore: siblings of the same group or unit are `IGNORE` with a reason that fits),
    the scenario is **Leave undecided** with the reason `Suggest IGNORE (<the reason to reuse>): <evidence>`, listed
    under Decisions for you and under Left out / reported. Never remove an `IGNORE` either, nor edit a row that has
    it: report it. `setRow.py` refuses all of these.
- Never leave a pair at `concept_id` = `0` with no flag (`NOT-MAPPED`) as an outcome: map it, or Leave undecided.
- Fix the pairs you were given. Errors a fix brings out in other pairs (a reference that moves, a sibling that now
  disagrees) are reported under "Left out / reported", not fixed. Two exceptions, listed under Decisions for you: the
  other units of the same `TEST_NAME` on the same wrong concept move with the pair (a remap of one unit alone gives
  `SharedProperty`); a rule that causes the error of the pair is fixed even when other pairs use it.
- Never commit, never commit in a worktree, never merge a worktree into the main tree.

## 0. Local pull (always, once)

Run for all the pairs of the call at once, from the root of the repo:

```
S=.claude/skills/fix-errors/scripts
python3 $S/showPairs.py <pairs>       # status, values, concept, specimen, batch confidence / reason / alternatives
python3 $S/showWarnings.py <pairs>    # every warning row of the pairs, with message and ignore
python3 $S/showHistory.py <pairs>     # the values each row had, and CIRCLE; the cases logged for the pairs
```

- `showPairs.py` reads `DATA/5_EvaluateHarmonisedData/evaluatedHarmonisedKantaAgregatedTable.tsv`: the current
  `mapping_status` and `harmonisation_values_status` say where each pair stands. A pair shows only its first
  mapping error: `showWarnings.py` gives all of them.
- The batch mapping (`group_id`, `confidence`, `reason`, `alternative_mapping` of `mapping.tsv`) says how the concept
  was chosen and what else was considered. A `low` or `medium` confidence, or an alternative that fits the error,
  is often the fix.
- `showHistory.py`: was this decided before, and why (`git show <hash>`)?

## 1. Reason

For each pair: what is the error, what is its likely cause, and what single piece of evidence would tell the
scenarios apart? Look each label up in **`references/errors.md`** (its first check, its scenarios, its pitfalls).
Group the pairs that share a cause. If the cause is in the code or the input, report it and stop for that pair.

## 2. Fetch (only what is missing)

Pick the cheapest source that can answer the question of step 1. Say in the report which evidence decided.

| Order | Question | Tool |
|---|---|---|
| repo | How were the other pairs of its batch group mapped, and what did the batch find hard there? | `showGroup.py <pairs> [--full] [--guess]` |
| repo | Which concepts did Hecate already return for the batch's guessed LOINC name? | `showGroup.py <pairs> --candidates` |
| repo | Which concepts of the target fit (property, system, scale)? | `findConcepts.py <word> ... [--property P] [--system S] [--scale Qn]` (P a `has_property` name: `references/errors.md`, "Reading a unit") |
| repo | Which unit rules apply, and do they conflict? | `showUnitRules.py <has_property\|concept_id> [--unit U]` |
| repo | What is the pair compared with (values errors)? | `showReference.py <pairs>`, then `showUnitRules.py` on the concepts of the reference pairs |
| repo | The rows of a concept or a LOINC Group | `showPairs.py <concept_id\|group_concept_id>` |
| web | What is the lab test: specimen, method, unit, ranges? | web search, Finnish sources only (`references/outsideEvidence.md`) |
| Hecate | A concept no one has suggested yet, or a replacement | `hecate.py search "<LOINC long name>"`, `similar`, `concept` (`references/hecate.md`) |

- **Siblings come from the batch group** (`showGroup.py`), not from matching strings of `TEST_NAME`: the group
  holds the codes the batch saw together, with the reason of each choice. For a values error the siblings are the
  reference (the pairs of its concept or LOINC Group), not the batch group. A MISSING pair takes the group of the
  other units of its `TEST_NAME` (`showGroup.py` shows it). **No group at all** (the batch never saw the code): find
  the siblings by the analyte part of the name (`showPairs.py <analyte>`, e.g. `kloridi`, `kokojakauma`) and by the
  candidate concepts (`findConcepts.py <analyte>`, then `showPairs.py <concept_id>`).
- **Web**: one or two targeted searches; never risteys.finngen.fi (it is made from this harmonisation). Not
  needed when the error is about a concept (a target unit, a Group's units) or a pure 10^n factor, or when the
  repo siblings of the same test already agree on the concept and the deciles and ranges match. Cite only pages you
  opened (never a search result you did not open). No Finnish source found does not lower the confidence when the repo evidence is strong.
- **Hecate**: write the query as a LOINC long name (`<Component> [<Property>] in <System>[ by <Method>]`); check
  `--candidates` first, the batch may have searched it already. A concept not in `targetTable.tsv` cannot be mapped:
  report it as a gap of the target.

Usual first evidence per error (a guide, not a limit):

| Error | Usually decides it |
|---|---|
| `NOT-MAPPED`, `MISSING` | batch reason and alternatives, `showGroup.py`, `--candidates`, `findConcepts.py`; then web, Hecate |
| `MissingConceptId` | `hecate.py concept <id>` (replacement) |
| `PropertyUnitMismatch` | the deciles and the unit against the concept's property, `findConcepts.py --property`, `showUnitRules.py` |
| `SharedProperty` | deciles per unit, `showWarnings.py` (precedents), web |
| `MissingConversion`, `LoincGroupUnitsMissmatch` | `showUnitRules.py --unit`, deciles |
| `SpecimenMismatch` | `showGroup.py` (which system the group's pairs took), `findConcepts.py --system`, web |
| Values mismatch (KS, shift) | raw deciles against the reference (`showReference.py`), `showUnitRules.py` (conflicts), web |
| Reference ranges mismatch | ranges per bin, `test_outcome`, `showReference.py`, web (rapid test, therapeutic range) |

## 3. Propose

- Go through the scenarios of the label in `references/errors.md`; keep or rule out each with a reason from the
  evidence. Add the hint of the caller, if any: test it when it is plausible; when the evidence already contradicts it
  (the prefix, the unit, the siblings), test it only to show the caller its effect, ranked Not recommended.
- Each scenario is concrete: the exact rows of each table, for all the pairs of the call it touches.
- **One scenario is enough at high confidence.** Test two or more only when the evidence leaves a real choice.
  Don't test scenarios equivalent by construction: list them as equivalent.
- **Leave undecided** is the scenario of a pair when no other one is reliable and nothing is left to fetch, or when
  the rounds run out. Its reason names the options and what would decide between them: they are assessed again
  when the pair is taken up later, not now.
- **A pair left undecided is in one scenario only.** Never test two scenarios that both leave the same pair
  `UNDECIDED`, whether they differ in its reason or in what they do to other pairs of the call. When the other pairs
  still have a real choice, test their alternatives in scenarios that do not touch the undecided pair, or list them
  as untested alternatives; never multiply them by the undecided pair.

## 4. Test, in parallel worktrees

Number the scenarios across the rounds of the call (`S1`, `S2` in round 1, `S3` in round 2, ...). For each one:

1. Create the worktree and write what it is expected to do, **before** the edit:
   ```
   python3 $S/newScenario.py S1 --expect "p-inr[inr]|MAPPED|AGREE" "p-inr[]|MAPPED|"
   ```
   (`expected.tsv`: one value per pair; a pair that starts with `-` goes as `--expect=-h-ind[]|MAPPED|`; a status is matched as a prefix, empty = any. An Ignore warning
   ValuesMismatch leaves the values status as it is: expect `<pair>|MAPPED|`.) A scenario of a later round that builds on an
   earlier one starts from its tables: copy the changed files of `2_Harmonisation` (and `ignore` flags) into the
   new worktree before the new edit.
2. Write the rows, tested **as accepted** (the `concept_id` set with no flag, the batch columns left as the batch
   wrote them, see `references/tableFormats.md`; `ignore` = `TRUE`; `ignore_undecided` and its reason):
   ```
   cd .worktrees/S1 && python3 ../../$S/setRow.py mapping --key TEST_NAME=p-inr UNIT=inr --set concept_id=3022217
   ```
   Formats and rules of each table: `references/tableFormats.md`.
3. Rerun all the worktrees of the round in parallel: from step 4 for `2_Harmonisation` and step 4 `ignore` flags,
   from 5 for step 5 `ignore` flags; then 5 and 7, unless step 7 is skipped (`--to 5`):
   ```
   python3 $S/rerunWorktrees.py S1 S2 [--from 5] [--to 5]
   ```
   Keep your own logs out of `.worktrees/`.

## 5. Judge, and loop

In each worktree:

```
cd .worktrees/S1 && python3 ../../$S/compareWithHead.py --case <pairs of the call>
```

It prints **Expected -> result** (explain every `DIFFERS`: a wrong expectation is a finding), **Fixed: yes / no**
(the README rule: the problem of every pair is gone, and no pair of the call or of their concepts and Groups has a
new problem), **Side effects** (pairs whose mapping or conversion changed or with a new problem: explain each; an
unwanted one means the change is too wide), **Reference changes only** (one line), the warning rows added or
removed, and the change of the status counts.

Then, per pair:

- **`MAPPED`, no unwanted side effect:** done.
- **Not settled, and rounds left:** what did the test show that was not known (a new error, a reference that
  disagrees, a factor off by 10^n)? Go back to step 1 with that question only, and fetch what answers it.
- **Nothing left to fetch, or `max_rounds` reached:** the last round includes **Leave undecided** for it, tested
  like any scenario, with the options in the reason.

A pair that is `MAPPED` but brings out an error in other pairs is still done: that error is reported.

**Rank** the final scenarios: those that make the pairs `MAPPED` first; among them the fewest changes and Decisions
for you, then no unwanted side effects, then strength of evidence. One is **Recommended** (high / medium / low
confidence, about the error of the call); the rest **Alternative** or **Not recommended (tested for completeness)**.

## 6. Present

When step 7 ran, give the dashboard links with the filter of the call (URL parameters:
`SCRIPTS/7_BuildDashboard/README.md`; `|` separates alternatives, `/.../` is a regular expression, URL-encode the
values; open with `osascript -e 'open location "<url>"'`) and the side-by-side view:

```
python3 $S/compareDashboards.py "tab=mappingtable&testcodeunit=<...>" S1 S2
```

Then one case report for the call, in this layout. If accepted, it becomes the body of the `DATA (Harmonisation)`
commit. The worktrees stay for `accept-fix`.

The last two columns of the Outcome table are what `accept-fix` logs for each pair in
`DATA/6_TrackChanges/TestCodeUnitChanges.tsv` and the dashboard shows in the hover of Mapping Notes:
`correction_reason` is one or two plain sentences (under ~250 characters, no tabs or line breaks) saying what was
wrong and what the correction is, and `confidence` (`high`, `medium` or `low`) is how sure you are of the correction
of that pair (for `UNDECIDED`: how sure you are that it cannot be decided now). The number of iterations logged is
the **Rounds** of the report.

```
## <Case title> — <label(s)> — <n pairs, records>

**Input:** <pairs and labels> · **Source:** <pipeline flag | user | another step | issue #n> · **Hints:** <none | ...>
**Rounds:** <n of max_rounds>

### Outcome
| pair | before | after | concept | how | worktree | correction_reason | confidence |
|---|---|---|---|---|---|---|---|
| p-inr[inr] | ERROR:SpecimenMismatch | MAPPED | 3022217 <name> | Remap | S3 | Batch chose a Blood concept for a plasma test; remapped to the Plasma concept | high |
| p-xyz[u/l] | NOT-MAPPED | UNDECIDED | <options> | Leave undecided | S3 | Two equally likely concepts (<a> or <b>); a person must choose | medium |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S3 | 2 | <one line> | Recommended · high | yes | none | 1 |
| S1 | 1 | <one line> | superseded by S3: <what it showed> | no | ... | ... |

### Rounds
- **Round 1:** <what was fetched and why> -> <scenarios> -> <what the test showed>
- **Round 2:** <the new question> -> <what was fetched> -> <scenarios> -> <result>

### Evidence
<table of the pairs in HEAD, only the relevant columns; the cells that make no sense in **bold**>
- <one point per finding, the batch reason and alternatives when they mattered>
- **Decided by:** <the evidence that carried the decision>
- Sources: <URLs of the pages opened | "no Finnish source found; the decision rests on the repo data" | "not needed: <why>">

### S<n> — <title> (recommended) — .worktrees/S<n>
**Changes:** <rows per table, in the order unitFix, mapping, unitHarmonisation, harmonisedUnitOverwrite, Ignore warning flags>
**Why:** <the evidence that supports it>
**Expected -> Result:** <pairs before -> after; matches / differs, why>
**Side effects:** <none | each pair and why> (reference changes only: <one line>)
**Dashboard counts:** <before -> after>
**Decisions for you:** <each new concept_id, each ignore_undecided set, each Ignore warning, each pair mapped through an existing row, each choice between concepts or equivalent scenarios>

### Ruled out
- <scenario>: <why not> (equivalent scenarios: <which>)

### Left out / reported
- <errors the fix brings out in other pairs; gaps of the target; code or input problems; pairs left UNDECIDED with "Suggest IGNORE", for a person to set IGNORE by hand>

**Dashboard (HEAD):** file://<repo>/DATA/7_BuildDashboard/dashboard.html?tab=mappingtable&<filter> | not built (<reason>)
**Side by side:** file://<repo>/.worktrees/compare.html | not built (<reason>)
**Next:** accept-fix S<n> | reject
```

## Selecting pairs

Every script takes the same terms, each its own argument (split a comma-separated list of the user, quote each
pair for the shell): an exact pair `TEST_NAME[UNIT]` (any unitFix form: `p-tsh[mlu/l]`,
`p-tsh[miu/l]`, `p-tsh[mlu/l->miu/l]`), a `/regex/` on `TEST_NAME[UNIT]`, a `concept_id` or Group id, or a part of
`TEST_NAME` (prefer exact pairs). Put `--` before a term that starts with `-`. Scripts run from the root of the
repo, or inside a worktree to read that scenario's tables (`cd .worktrees/S1 && python3 ../../$S/<script>`).

## Learning

Each call is recorded in the body of the commit that fixes it, and logged against its pairs in
`DATA/6_TrackChanges/TestCodeUnitChanges.tsv`. When a call teaches a general rule, add it as one line where it
belongs (`references/errors.md` for an error, this file for the procedure), with no case narrative. The evals of
this skill (`evals/`) test these rules on cases made from correct data.
