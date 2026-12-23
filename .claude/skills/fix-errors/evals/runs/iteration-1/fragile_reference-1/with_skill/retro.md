## 1. Time lost
- Almost none. The one avoidable cost: `showGroup.py 'b-tacro[ug/l]'` without `--brief` printed all 61 pairs of batch group 81 (platelets, trimethoprim, troponin...), ~30 KB, of which only the 6 tacrolimus rows mattered. `showPairs.py 40653800` already gave the siblings.
- The rerun was fast (~8 s for steps 4-5).

## 2. Unclear instructions
- "Siblings come from the batch group (`showGroup.py`), not from matching strings of `TEST_NAME`": here the batch group is alphabetical-ish (group 81 = "tr*/ta*" codes) and mostly unrelated; the LOINC Group (`showPairs.py <group_id>`) was the useful sibling set for a values case. I used the LOINC Group instead.
- "Web: ... Not needed when the error is about a concept (a target unit, a Group's units) or a pure 10^n factor." A factor 2 in a concept rule is not 10^n, so it was not literally covered; I skipped the web because the raw deciles were identical across the pairs. A line like "or a conversion rule whose factor contradicts the identical raw values" would cover it.
- `--expect` uses `|` as separator: fine, but undocumented whether pair names with commas (b-takrolimuusi,massaspektrometrinen) are safe. They were.

## 3. Evidence
- `showPairs.py`: gave the FRAGILE reference (2 pairs) and the raw deciles; decisive with `showReference.py`.
- `showReference.py`: decisive. Raw deciles of the pair vs "deciles harmonised" of the reference showed the doubling in one glance. (Its reference table has no CONVERSION or raw-deciles column, so I needed `showPairs.py 40653800` to confirm the raw values; adding both columns would make it self-sufficient.)
- `showUnitRules.py 44786754 --unit ug/l`: decisive, its CONFLICT line named the fix.
- `showWarnings.py`, `showHistory.py`: confirmed only one warning and no history; did not change the decision.
- `showGroup.py`: the batch reasons confirmed the tacrolimus mappings are high confidence (rules out Remap), but the reflection and the other 55 rows did not help.
- Web, Hecate, `--candidates`, `findConcepts.py`: not fetched, not needed.

## 4. Loop
- One round. The errors.md first check for values mismatch ("the reference ... When the pair is right and another pair of its reference is off, fix that pair instead"; "a concept rule that overrides the property rule ... CONFLICT") led straight to the fix.

## 5. First change
- In SKILL.md step 2 table, for "Values mismatch", put `showUnitRules.py <concept of each reference pair>` explicitly, and make `showReference.py` print each reference pair's CONVERSION and raw deciles plus any CONFLICT rule of its concept: then a doubled-reference case is diagnosed by one script.
