## 1. Time lost
- `newScenario.py S1 --expect "a" --expect "b"`: the second `--expect` silently replaced the first (`nargs="+"` without `action="append"`); `expected.tsv` had only `l-metamye[]`. Noticed from the output, rewrote `expected.tsv` by hand. The SKILL example (`--expect "p-inr[inr]|MAPPED|AGREE"`) shows a single pair, nothing on several.
- One web search returned only risteys (forbidden) and foreign pages: no Finnish source. Low cost, no value.

## 2. Unclear instructions
- "Test two or more only when the evidence leaves a real choice" vs. 3000666 (same component, Blood, "by Manual count"): unclear whether a method-variant of the right system is a "real choice". I did not test it, listed it under Ruled out with the reason.
- "Decisions for you: ... each new concept_id": does a remap of two pairs to the same concept count as 1 or 2 decisions? I counted 1.

## 3. Evidence
- `showPairs.py`: decisive (concept system `^Stem cell product` vs prefix `l`; empty batch reason while `loinc_name_guess` says Blood).
- `showGroup.py --brief`: decisive — 9+ metamyelocyte siblings on 3002179, the `-m` ones on 3000666. The loinc_name_guess column and the reflection (the `-m` suffix note) were useful.
- `findConcepts.py metamyelocytes`: confirmed 3002179 is in the target, with its mapped-pair count; useful.
- `showWarnings.py`, `showHistory.py`: confirmed nothing else / no circle; did not change the decision.
- Web search: did not help (no Finnish page). Not needed given the repo evidence; the skill allows skipping it, I would skip it next time.
- Hecate / `--candidates`: not fetched, not needed.

## 4. Loop
- 1 round: the group evidence was unambiguous and S1 fixed both pairs with no side effects.

## 5. First change
- Make `newScenario.py --expect` accept repeated flags (`action="extend"`), or document in SKILL.md step 4 that several pairs go after one `--expect` ("--expect "a|MAPPED|" "b|MAPPED|""), and print every pair written so a lost one is visible.
