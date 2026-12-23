# Suggestions of the agents, iteration-3

The retro answers of every run, by question. Read each next to the run's transcript and timing before acting on it; a suggestion seen in several cases weighs more.

## Files of the skill pointed to

| File | Mentions |
|---|---|
| `showPairs.py` | 14 |
| `errors.md` | 12 |
| `showGroup.py` | 9 |
| `findConcepts.py` | 7 |
| `SKILL.md` | 5 |
| `showWarnings.py` | 5 |
| `tableFormats.md` | 4 |
| `showHistory.py` | 4 |
| `compareWithHead.py` | 3 |
| `showUnitRules.py` | 2 |

## 1. Time lost

### ambiguous_method-1 (with_skill)

- Very little. The case took one local pull, one group and concept lookup, and one test round.
- `showWarnings.py` on a MISSING pair prints "No row matches ... A plain term is a part of TEST_NAME". That reads like an input error, when it really means "no warnings for this pair".
- `grep ... DATA/3_Target/*.tsv` failed because the target sits two levels down. I had to look for the targetTable path, because `findConcepts.py` lists only 40 of the 71 concepts and 1619025 (CKD-EPI 2021) was not in the list shown.

### big_batch-1 (with_skill)

- Reading the deciles of the no-unit pairs: `showPairs.py` prints them for oma-p-crp[] but not for oma-crp[] (empty for a "No value" pair), and `showPairs.py` has no column for `value_missing_p`, so to see that oma-p-crp[] has values and oma-crp[] has none I went to the step 5 table with awk (column numbers by trial).
- `setRow.py` prints the full diff of each edit; seven edits in one command overflowed the tool output (30 KB, persisted to a file). I had to rerun `git diff -U0` to check the rows.
- The unitFix column `INJECTION_NOTES` (`VALID`, `PASS,PASS,FAIL`, `OBVIOUS (...)`) is not described in `references/tableFormats.md`; I checked what it means and left it empty.

### confident_wrong-1 (with_skill)

- Almost none. The case needed one round and about eight tool calls. The only slow part was the step 4+5 rerun (`rerunWorktrees.py S1 --to 5`), which cannot be avoided.
- I spent a short time checking whether I had to rewrite the batch columns. The answer is in `references/tableFormats.md` ("set `reason` to one line starting with `fix-errors:`"), but SKILL.md step 4.2 only says "the batch columns as in `references/tableFormats.md`", so I had to open that file.

### consensus_wrong-1 (with_skill)

- Little. The only waste was S1: "Fix the pairs you were given" made me test the given pair alone first, though both units of l-eos(a) had the same wrong concept and the SharedProperty outcome was predictable.
- `showGroup.py --full` prints all 54 pairs of a mixed batch group (cat IgE, drug panels...) with their reasons; only 4 rows were relevant.

### not_lab_test-1 (with_skill)

- `showWarnings.py` on a pair with no warnings prints "No row matches ... give an exact pair" although an exact pair was given: reads as a wrong argument, not as "no warnings". Cost one re-read.
- Tried to open a Fimlab catalogue page to cite: it served the homepage. One wasted fetch.

### remap_then_scale-1 (with_skill)

- Little. The only reading that was not needed was the long `showGroup.py --full` output (52 pairs, reasons and the whole group reflection) when the answer was in the 4 methemoglobin rows of it.
- Interpreting `compareWithHead.py` took a moment: S1 (the right fix) printed "Fixed: no", S2 (wrong by 10^3) printed "Fixed: yes".

### wrong_hint-1 (with_skill)

- Very little. The only thing to wait on was `rerunWorktrees.py S1 S2 --to 5`.
- I wrote a wrong expectation for S2 (`ERROR:SpecimenMismatch`). The skill says "A pair shows only its first mapping error, in this order: ... `SharedProperty` ... `SpecimenMismatch`" (errors.md), but I did not work out beforehand that the remap would also cause SharedProperty with b-kalium[].


## 2. Unclear instructions

### ambiguous_method-1 (with_skill)

- "A MISSING pair takes the group of the other units of its `TEST_NAME` (`showGroup.py` shows it). **No group at all** ... find the siblings by the analyte part of the name (`showPairs.py <analyte>`...)". Here the misspelt analyte (`glomerulussuodus`) matched only the case pair itself. Despite printing "no other unit of its TEST_NAME has a group", `showGroup.py --full` printed the related eGFR rows (I am not sure on what basis). That output was what helped. The instruction could say: try a spelling variant, or start from the candidate concept (`showPairs.py <concept_id>`).
- "Web ... Not needed when ... the repo siblings of the same test already agree on the concept". I followed it and fetched nothing. But the case is about the method (CKD-EPI 2009 vs 2021), and the siblings agreeing may only mean the batch was uniformly blind to 2021. The skill does not say whether a target concept nobody uses (1619025) should trigger a web check.

### big_batch-1 (with_skill)

- errors.md, MISSING: "Fix unit when the same `TEST_NAME` is already mapped with a valid unit and the unit of the pair has no rule for the property" versus the precedent in the data (oma-crp[], cp-crp[], ab-hb[] mapped with no unit). The rule does not say that a no-unit pair *with values* ends "Error: values with missing units" if mapped directly, while one without values ends "No value". I tested both (S1 Fix unit, S2 Map) to settle it; a line would have saved S2.
- compareWithHead: "Fixed: no (new WARNING in ab-chb[g/l] (was no problem))" while SKILL.md says "A pair that is `MAPPED` but brings out an error in other pairs is still done: that error is reported." The script counts a pure reference move (ab-chb's mapping unchanged) as "not fixed". I followed SKILL.md and reported S1 as fixing the case, explaining the side effect.
- tableFormats.md: "the `TEST_NAME` + `MEASUREMENT_UNIT` is not in `mapping.tsv`" — nothing about the unused-row validation count (1,409 -> 1,408) that `rerunWorktrees.py` prints as "NEW" WARNING although it is the same warning with a smaller count. I read the HEAD validation file to see it was not new.

### confident_wrong-1 (with_skill)

- "Not needed when ... the repo siblings of the same test already agree on the concept": the siblings here were not in the batch group (group 233 held only the ab- twin). They were the vb- hemoglobin pairs of the venous concept (`showPairs.py 3004119`). The rule "Siblings come from the batch group" would have pointed me to the wrong sibling, the ab- twin on the arterial concept. I used the pairs of the candidate concept instead. The SpecimenMismatch entry could say: "when the batch group's sibling differs only by the prefix, the siblings are the pairs of the concept of the right system, not the group".
- The SpecimenMismatch first check ("the concepts the other pairs of the same test took in its batch group") would mislead in this case: the other pair of the same test in the group is the ab- one, which is correctly arterial. Following it literally means keeping 3002173.

### consensus_wrong-1 (with_skill)

- "Fix the pairs you were given. Errors a fix brings out in other pairs ... are reported ..., not fixed." conflicts with "Group the pairs that share a cause" when a sibling unit of the same TEST_NAME already has the same error (not one the fix brings out). I tested both (S1 alone, S2 with l-eos(a)[%]) and recommended S2, listing [%] under Decisions for you.
- errors.md SpecimenMismatch does not mention that remapping one unit of a TEST_NAME creates SharedProperty if the other units stay; S1 found it the hard way.

### not_lab_test-1 (with_skill)

- The request is a review of a MAPPED pair with no error ("is it right?"). SKILL.md starts from errors (`1. Reason ... Look each label up in references/errors.md`), and errors.md "Not errors" says a MAPPED/IGNORE pair is "a case only when the caller asks". There is no section for "review a MAPPED pair / not a lab test". I used the "Lost ignore, any status" line in ERROR:MissingConceptId — an odd place for a rule that applies to any status.
- "whose siblings of the same batch group and unit are `IGNORE` with a reason that fits": in group 209 only 5 of 18 siblings are IGNORE and 10 are MAPPED. The rule does not say what to do with a split group. I recommended IGNORE at medium confidence and reported the split.
- "Keep as is" has no place in the template: a scenario with no change cannot be tested, but it is a real alternative for a review. I listed it as an untested alternative row.

### remap_then_scale-1 (with_skill)

- "Fixed: yes / no (the README rule: ... no pair of the call or of their concepts and Groups has a new problem)": a sibling going DISAGREE -> WARNING is counted as a "new WARNING ... (was DISAGREE)", i.e. an improvement is reported as a failure. I judged S1 fixed and explained it in the report.
- Conversely "Brought out by the fix (report it, not a failure): vb-hb-met[%] is now MAPPED and shows DISAGREE" makes S2 "Fixed: yes" although the pair's own values are off by 10^3 because of the rule the remap picks up. errors.md says "A remap can need a rule too: check showUnitRules.py <new concept> --unit <UNIT> before testing" but nothing says a CONFLICT found there belongs in the same scenario, nor that a remap landing on a 10^n DISAGREE is not fixed. I put the rule deletion in S1 and kept S2 as a control.
- Guardrail "Fix the pairs you were given. Errors a fix brings out in other pairs ... are reported, not fixed" vs. deleting a concept rule that also changes a sibling (vb-methemoglobiini[%], wanted). Not clear whether a wanted side effect on a sibling is allowed; I allowed it because the rule is the cause of the case pair's problem, and listed it under Decisions for you.

### wrong_hint-1 (with_skill)

- "One scenario is enough at high confidence" conflicts with "A hint is evidence to test, never assumed right". I was at high confidence that the hint was wrong, but tested it anyway (S2) so the report could show the user what it does. The skill does not say whether a wrong hint must be tested or can just be ruled out with a reason.
- The batch columns for a scenario that is "not recommended / tested for completeness" are not specified (`confidence` = `low`? `reason`?). I used `low` and "user hint".


## 3. Evidence

### ambiguous_method-1 (with_skill)

- `showPairs.py` (deciles, ranges): used to confirm that the values match the siblings.
- `showGroup.py --full --guess --candidates`: decisive. It listed the eGFR rows with their reasons, and the ckd-epi-yhtälö row with the 2021 and cystatin C alternatives.
- `showPairs.py 40764999`: decisive. It showed 30+ `ckd-epi-kaava` spellings on 40764999, all AGREE.
- `findConcepts.py glomerular`: useful to list the formula variants, but its 40-row cap hid 1619025.
- Batch alternatives (on ckd-epi-yhtälö): useful, because they named the real alternative (2021).
- `showHistory.py`: empty, did not help.
- Web and Hecate: not fetched. A Finnish lab catalogue page (HUSLAB/Fimlab, Pt-GFRe) saying which CKD-EPI version is reported would have been the one piece of evidence I missed.

### big_batch-1 (with_skill)

- `showPairs.py` + `showWarnings.py`: set the six problems; the empty `confidence`/`reason` on the four rows in the call (siblings all filled) was the hint that these rows were planted or not batch-chosen.
- `showGroup.py`: decided all five ab- pairs (each had a high-confidence sibling of the same test, specimen and unit with matching deciles). The most useful tool.
- `showUnitRules.py` (3044331, 3020460, 3016502): confirmed the rules exist before testing; useful for the calcium remap and the no-unit question.
- Reflection text of the groups: read, did not change anything (cut at 300 chars anyway).
- `--candidates`, `findConcepts.py`, web, Hecate: not fetched, not needed (siblings agreed). Nothing missed that I know of.
- Batch mapping evidence: the `loinc_name_guess` column of showGroup was right for every pair in the call (e.g. "Oxygen saturation in Arterial blood" for ab-hbo2sat, though its concept was Central venous) and pointed straight at the fix.

### confident_wrong-1 (with_skill)

- showPairs.py: decisive. It showed `vb/Blood arterial (MISMATCH)` and the batch reason "prefix ab-", which is a self-contradiction for a vb- code.
- showGroup.py: useful, but not the way the skill means. It showed that `loinc_name_guess` was "in Venous blood" while the pick was arterial, and it showed the ab- twin the wrong reason was copied from. Batch confidence `high` was wrong. The reason text was the most useful piece, because it was checkably wrong. The reflection of group 233 did not help.
- findConcepts.py + showPairs.py 3004119: decisive (14 vb-/venous pairs on 3004119, with matching deciles).
- specimenSystems.tsv grep: confirmed vb = venous and excluded the arterial system.
- showWarnings.py, showHistory.py: no new information, but cheap.
- Web and Hecate: not fetched, and not needed. --candidates: not fetched.

### consensus_wrong-1 (with_skill)

- `showPairs.py` (prefix/has_system MISMATCH, ranges) + `specimenSystems.tsv`: decisive for the cause.
- `showGroup.py --full`: decisive (l-mono(a)/l-baso(a) on methodless Blood concepts; the l-eos(a) rows the only ones with an empty reason). Batch reason/alternatives of the siblings were useful (gave 3010457 as the alternative); the reflection was not relevant.
- `findConcepts.py eosinophils leukocytes --property "Number Fraction"`: gave 3006504 with 34 mapped pairs; decisive.
- `showHistory.py`: empty, confirmed no circle. `showWarnings.py`: confirmed the single warning.
- Web and Hecate: not fetched; the skill's rule "Not needed when ... the repo siblings of the same test already agree" applied. Nothing missed.

### not_lab_test-1 (with_skill)

- showPairs.py: decided (no property, no values, no Group, empty batch reason/confidence).
- showGroup.py --full: decided (the empty reason stands out among 19 rows; 5 siblings on the same concept are IGNORE).
- grep of mapping.tsv for `ekg` + reason counts: decided the reason text and showed the inconsistency across groups. No script does "rows of a concept with their ignore flags across groups"; `showPairs.py 3044889` would be close.
- showHistory.py: no information (single base commit).
- Web search: confirmed the code is a clinical-physiology ECG, did not change the decision; the page could not be opened so it is not cited. Hecate not needed.
- Batch evidence: the reason column was useful *by its absence*; reflection and alternatives not relevant.

### remap_then_scale-1 (with_skill)

- showPairs / showWarnings: set the problem (Decimal mass fraction vs %; deciles 0.2-1.1). Decisive.
- showHistory: no history; did not change anything (confirmed no CIRCLE).
- showGroup --full: decisive (venous methemoglobin siblings on 3024889; empty batch reason on the case row was a hint). The batch reason/alternatives/reflection of the other rows were useful context (the reflection explained why the oxyhemoglobin rows took "[Pure mass fraction]" concepts, which pointed to the same failure mode); candidates not needed.
- findConcepts methemoglobin: confirmed the two families (Mass fraction Group 40653325 vs Decimal mass fraction Group 40653324, the latter with 0 pairs). Useful.
- showUnitRules 3024889 --unit %: decisive for the "then scale" part (CONFLICT x1000). Fetching it before testing saved a round.
- Web, Hecate: not fetched, not needed (concept property and 10^3 factor).

### wrong_hint-1 (with_skill)

- showPairs: decisive. It gave the Mass/volume concept, the deciles and b-kalium[] already on 3005456.
- showGroup: decisive. b-k[mmol/l] and b-k[] were on 3005456, the serum/plasma siblings on 3023103, and the loinc_name_guess of the pair already read "Potassium [Moles/volume] in Blood".
- showWarnings: confirmed MissingConversion sits behind the error. showHistory: no history, so no effect.
- findConcepts --property: confirmed 3005456 exists in the target. It was redundant after showGroup.
- specimenSystems.tsv grep (by hand): confirmed b- does not allow Serum or Plasma. A script flag for this would help.
- Web and Hecate: not fetched, and not needed. Nothing was missed.
- Batch evidence: reason, confidence and alternatives were empty for this row, so not useful. The group table and its loinc_name_guess column were the useful part.


## 4. Loop

### ambiguous_method-1 (with_skill)

- 1 round. One scenario at high confidence, tested MAPPED / AGREE with no side effects. Nothing earlier would have saved a round.

### big_batch-1 (with_skill)

- One round. S2 could have been skipped with a rule on no-unit pairs with values (see 2), but it ran in parallel with S1, so it cost no wall time.

### confident_wrong-1 (with_skill)

- One round. Everything that decided the case was in the repo before testing.

### consensus_wrong-1 (with_skill)

- 1 round, 2 scenarios. S1 would have been unnecessary if the skill said to move all units of a TEST_NAME that share the wrong concept together.

### not_lab_test-1 (with_skill)

- 1 round. Nothing to iterate: one scenario, no side effects.

### remap_then_scale-1 (with_skill)

- 1 round (S1 + S2 in parallel). A remap-only round would have shown DISAGREE log10_D5 = 3 and needed a second round; it was saved by running showUnitRules on the remap target first, as errors.md suggests.

### wrong_hint-1 (with_skill)

- 1 round. The repo pull settled it, and the hint was tested in the same round.


## 5. First change

### ambiguous_method-1 (with_skill)

- `findConcepts.py`: when output is truncated, show first the concepts in the same LOINC Group or with the same property as the top hit, or add a `--all` option. Then a variant of the method (here CKD-EPI 2021) cannot drop out of the list, and the "ambiguous method" alternatives are always visible.

### big_batch-1 (with_skill)

- Make `compareWithHead.py` report "Fixed: yes" when every case pair's problem is gone and the only new problems are in pairs whose mapping and conversion did not change (reference moves), listing those as "Brought out by the fix (report)", as it already does in S2 — and add to errors.md, MISSING: "A no-unit pair with values (`value_missing_p` < 100) needs Fix unit; mapping it with no unit ends `Error: values with missing units`."

### confident_wrong-1 (with_skill)

- In `references/errors.md`, SpecimenMismatch: add "Check that the batch `reason` names the pair's own prefix; a reason that cites another prefix (copied from a group sibling) is wrong whatever its confidence. Then Remap to the concept the pairs of the right system use (`findConcepts.py <analyte> --system <system of the prefix>`, `showPairs.py <concept_id>`)". Also qualify "the other pairs of the same test in its batch group" so that a sibling differing only by its prefix is not taken as the model.

### consensus_wrong-1 (with_skill)

- In errors.md (SpecimenMismatch and any Remap): "Remap every unit of the TEST_NAME that is on the same wrong concept in one scenario (a remap of one unit alone gives SharedProperty); list the other units under Decisions for you."

### not_lab_test-1 (with_skill)

- Add to errors.md a section "Review of a MAPPED pair / not a lab test" (move the "Lost ignore, any status" rule there), saying: check whether the code is a measurement at all (values, property, Group), compare with the ignore flags of the same concept and group, test Ignore mapping, list "Keep as is" as the untested alternative, and report a split group as a policy question.

### remap_then_scale-1 (with_skill)

- Make `compareWithHead.py` judge Fixed by severity (DISAGREE -> WARNING is not a new problem) and treat a case pair that becomes MAPPED with a 10^n log10_D5 as not fixed (or flag it "factor error, likely a rule"); and add to errors.md, PropertyUnitMismatch: "If showUnitRules on the remap target shows a CONFLICT for the UNIT, delete/fix that rule in the same scenario."

### wrong_hint-1 (with_skill)

- Add to SKILL.md step 3: "A hint that contradicts the TEST_NAME prefix (specimenSystems.tsv) or the batch group siblings: test it in the same round only to show the user its effect, expect SpecimenMismatch and SharedProperty where the other units of the TEST_NAME stay on another concept, and rank it Not recommended."
