## 1. Time lost
- Reading the deciles of the no-unit pairs: `showPairs.py` prints them for oma-p-crp[] but not for oma-crp[] (empty for a "No value" pair), and `showPairs.py` has no column for `value_missing_p`, so to see that oma-p-crp[] has values and oma-crp[] has none I went to the step 5 table with awk (column numbers by trial).
- `setRow.py` prints the full diff of each edit; seven edits in one command overflowed the tool output (30 KB, persisted to a file). I had to rerun `git diff -U0` to check the rows.
- The unitFix column `INJECTION_NOTES` (`VALID`, `PASS,PASS,FAIL`, `OBVIOUS (...)`) is not described in `references/tableFormats.md`; I checked what it means and left it empty.

## 2. Unclear instructions
- errors.md, MISSING: "Fix unit when the same `TEST_NAME` is already mapped with a valid unit and the unit of the pair has no rule for the property" versus the precedent in the data (oma-crp[], cp-crp[], ab-hb[] mapped with no unit). The rule does not say that a no-unit pair *with values* ends "Error: values with missing units" if mapped directly, while one without values ends "No value". I tested both (S1 Fix unit, S2 Map) to settle it; a line would have saved S2.
- compareWithHead: "Fixed: no (new WARNING in ab-chb[g/l] (was no problem))" while SKILL.md says "A pair that is `MAPPED` but brings out an error in other pairs is still done: that error is reported." The script counts a pure reference move (ab-chb's mapping unchanged) as "not fixed". I followed SKILL.md and reported S1 as fixing the case, explaining the side effect.
- tableFormats.md: "the `TEST_NAME` + `MEASUREMENT_UNIT` is not in `mapping.tsv`" — nothing about the unused-row validation count (1,409 -> 1,408) that `rerunWorktrees.py` prints as "NEW" WARNING although it is the same warning with a smaller count. I read the HEAD validation file to see it was not new.

## 3. Evidence
- `showPairs.py` + `showWarnings.py`: set the six problems; the empty `confidence`/`reason` on the four rows in the call (siblings all filled) was the hint that these rows were planted or not batch-chosen.
- `showGroup.py`: decided all five ab- pairs (each had a high-confidence sibling of the same test, specimen and unit with matching deciles). The most useful tool.
- `showUnitRules.py` (3044331, 3020460, 3016502): confirmed the rules exist before testing; useful for the calcium remap and the no-unit question.
- Reflection text of the groups: read, did not change anything (cut at 300 chars anyway).
- `--candidates`, `findConcepts.py`, web, Hecate: not fetched, not needed (siblings agreed). Nothing missed that I know of.
- Batch mapping evidence: the `loinc_name_guess` column of showGroup was right for every pair in the call (e.g. "Oxygen saturation in Arterial blood" for ab-hbo2sat, though its concept was Central venous) and pointed straight at the fix.

## 4. Loop
- One round. S2 could have been skipped with a rule on no-unit pairs with values (see 2), but it ran in parallel with S1, so it cost no wall time.

## 5. First change
- Make `compareWithHead.py` report "Fixed: yes" when every case pair's problem is gone and the only new problems are in pairs whose mapping and conversion did not change (reference moves), listing those as "Brought out by the fix (report)", as it already does in S2 — and add to errors.md, MISSING: "A no-unit pair with values (`value_missing_p` < 100) needs Fix unit; mapping it with no unit ends `Error: values with missing units`."
