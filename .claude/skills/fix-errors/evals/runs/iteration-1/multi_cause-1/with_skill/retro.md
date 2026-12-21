## 1. Time lost
- `showGroup.py <pairs>` without `--brief` printed 39.5 KB (all 50+52 pairs plus every reason); the output was truncated and I reran with `--brief` and a grep. For a two-pair call the brief view should be the default.
- `newScenario.py S1 --expect A --expect B` silently kept only B (`nargs="+"`, so the second flag overrides). Lost a step noticing it and rewriting `expected.tsv` by hand.

## 2. Unclear instructions
- SKILL.md shows `newScenario.py S1 --expect "p-inr[inr]|MAPPED|AGREE"` with one pair only; nothing says several pairs go after one `--expect`. I rewrote `expected.tsv` with both pairs before the rerun.
- `showPairs.py` "Batch mapping" for a MISSING pair printed `ab-shco3[mmol/l] group 18 high 3014218 reason: same concept as ab-shco3[mmol/l]...` — this is the row of `ab-shco3[]`, shown under the MISSING pair's name. It looks as if the pair has a batch row. I read it as the sibling's row (confirmed in the "mapping.tsv rows of these TEST_NAMEs" table).
- Same for `showHistory.py`: "ab-shco3[mmol/l] (MISSING) mapping.tsv: concept_id=3014218" is the history of `ab-shco3[]`.

## 3. Evidence
- showPairs/showWarnings: set the labels; necessary.
- showHistory: confirmed no earlier row (no circle, no lost ignore); did not change the decision.
- showGroup (batch group, loinc_name_guess, sibling reasons): decisive for both. The sibling reason "same concept as ab-shco3[mmol/l]" and the guess "Hemoglobin [Mass/volume] in Blood" for b-hemoglobiini[g/l] decided the case. The group reflection was not needed.
- showPairs <concept_id>: confirmed with deciles/ranges; useful as a check.
- Web, Hecate, --candidates, findConcepts, showUnitRules: not fetched, not needed.

## 4. Loop
- 1 round. The two pairs had independent causes, fixed by two rows of one scenario, as the skill says ("Pairs with different causes can be fixed by different rows of the same scenario").

## 5. First change
- Make `newScenario.py` accept repeated `--expect` (`action="extend"`), and have `showPairs.py`/`showHistory.py` label rows taken from a different UNIT of the same TEST_NAME (e.g. "from ab-shco3[]") for MISSING pairs.
