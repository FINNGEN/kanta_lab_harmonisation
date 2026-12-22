## 1. Time lost
- `showWarnings.py` on a pair with no warnings prints "No row matches ... give an exact pair" although an exact pair was given: reads as a wrong argument, not as "no warnings". Cost one re-read.
- Tried to open a Fimlab catalogue page to cite: it served the homepage. One wasted fetch.

## 2. Unclear instructions
- The request is a review of a MAPPED pair with no error ("is it right?"). SKILL.md starts from errors (`1. Reason ... Look each label up in references/errors.md`), and errors.md "Not errors" says a MAPPED/IGNORE pair is "a case only when the caller asks". There is no section for "review a MAPPED pair / not a lab test". I used the "Lost ignore, any status" line in ERROR:MissingConceptId — an odd place for a rule that applies to any status.
- "whose siblings of the same batch group and unit are `IGNORE` with a reason that fits": in group 209 only 5 of 18 siblings are IGNORE and 10 are MAPPED. The rule does not say what to do with a split group. I recommended IGNORE at medium confidence and reported the split.
- "Keep as is" has no place in the template: a scenario with no change cannot be tested, but it is a real alternative for a review. I listed it as an untested alternative row.

## 3. Evidence
- showPairs.py: decided (no property, no values, no Group, empty batch reason/confidence).
- showGroup.py --full: decided (the empty reason stands out among 19 rows; 5 siblings on the same concept are IGNORE).
- grep of mapping.tsv for `ekg` + reason counts: decided the reason text and showed the inconsistency across groups. No script does "rows of a concept with their ignore flags across groups"; `showPairs.py 3044889` would be close.
- showHistory.py: no information (single base commit).
- Web search: confirmed the code is a clinical-physiology ECG, did not change the decision; the page could not be opened so it is not cited. Hecate not needed.
- Batch evidence: the reason column was useful *by its absence*; reflection and alternatives not relevant.

## 4. Loop
- 1 round. Nothing to iterate: one scenario, no side effects.

## 5. First change
- Add to errors.md a section "Review of a MAPPED pair / not a lab test" (move the "Lost ignore, any status" rule there), saying: check whether the code is a measurement at all (values, property, Group), compare with the ignore flags of the same concept and group, test Ignore mapping, list "Keep as is" as the untested alternative, and report a split group as a policy question.
