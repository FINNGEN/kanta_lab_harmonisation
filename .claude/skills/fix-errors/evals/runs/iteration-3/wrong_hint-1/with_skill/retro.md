## 1. Time lost
- Very little. The only thing to wait on was `rerunWorktrees.py S1 S2 --to 5`.
- I wrote a wrong expectation for S2 (`ERROR:SpecimenMismatch`). The skill says "A pair shows only its first mapping error, in this order: ... `SharedProperty` ... `SpecimenMismatch`" (errors.md), but I did not work out beforehand that the remap would also cause SharedProperty with b-kalium[].

## 2. Unclear instructions
- "One scenario is enough at high confidence" conflicts with "A hint is evidence to test, never assumed right". I was at high confidence that the hint was wrong, but tested it anyway (S2) so the report could show the user what it does. The skill does not say whether a wrong hint must be tested or can just be ruled out with a reason.
- The batch columns for a scenario that is "not recommended / tested for completeness" are not specified (`confidence` = `low`? `reason`?). I used `low` and "user hint".

## 3. Evidence
- showPairs: decisive. It gave the Mass/volume concept, the deciles and b-kalium[] already on 3005456.
- showGroup: decisive. b-k[mmol/l] and b-k[] were on 3005456, the serum/plasma siblings on 3023103, and the loinc_name_guess of the pair already read "Potassium [Moles/volume] in Blood".
- showWarnings: confirmed MissingConversion sits behind the error. showHistory: no history, so no effect.
- findConcepts --property: confirmed 3005456 exists in the target. It was redundant after showGroup.
- specimenSystems.tsv grep (by hand): confirmed b- does not allow Serum or Plasma. A script flag for this would help.
- Web and Hecate: not fetched, and not needed. Nothing was missed.
- Batch evidence: reason, confidence and alternatives were empty for this row, so not useful. The group table and its loinc_name_guess column were the useful part.

## 4. Loop
- 1 round. The repo pull settled it, and the hint was tested in the same round.

## 5. First change
- Add to SKILL.md step 3: "A hint that contradicts the TEST_NAME prefix (specimenSystems.tsv) or the batch group siblings: test it in the same round only to show the user its effect, expect SpecimenMismatch and SharedProperty where the other units of the TEST_NAME stay on another concept, and rank it Not recommended."
