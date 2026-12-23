## 1. Time lost
- `setRow.py ks_test_warning ...` failed: the table key is the label (`ValuesMismatch`), not the file name. SKILL.md step 4 only shows `setRow.py mapping`; tableFormats.md says "a `_warning.tsv` (Ignore warning)" without naming the keys. One wasted call.
- Checking why the pair stayed WARNING after the ignore: had to read `SCRIPTS/5_EvaluateHarmonisedData/README.md` to learn a KS ignore does not change `harmonisation_values_status`.
- Two web searches with no Finnish result (expected for an aB- blood-gas code).

## 2. Unclear instructions
- `newScenario.py S1 --expect "p-inr[inr]|MAPPED|AGREE"` plus "Ignore warning ... The mapping is right; the pair ends `MAPPED`" suggests the values status becomes AGREE. For a KS ignore it stays WARNING. I expected AGREE, got a DIFFERS, and explained it. The skill should say: for Ignore warning ValuesMismatch expect `MAPPED|WARNING` (or `|MAPPED|`).
- "Ignore warning `<label>`: ... Only ... with evidence that the difference is real" — no guidance on what counts as evidence when no Finnish page exists (blood-gas codes rarely have catalogue pages). I used sibling pairs of the same concept + specimen-mixed Group, per outsideEvidence.md "No Finnish source found does not lower the confidence".
- compareWithHead "Dashboard counts" in the template: nothing shows the warning count change (reviewed warnings) when step 7 is skipped; I wrote it by hand.

## 3. Evidence
- `showPairs.py` / `showWarnings.py` / `showHistory.py`: framed the case (KS 0.6, D5 -0.037, high confidence, no history). Useful.
- `showReference.py`: decisive — showed the Group mixes specimens and that plasma hospital pairs share the same shift.
- `showPairs.py 3044331`: decisive — the other arterial pairs have the same distribution.
- `showPairs.py 3041706 3016431`: ruled out the pH-adjusted remap. Useful.
- `showUnitRules.py 3044331 --unit mmol/l`: confirmed no conflict; did not change the decision.
- `showGroup.py --brief`: confirmed the ph7.4-korjattu arterial sibling exists separately. Mildly useful.
- Web searches: no Finnish source; did not change the decision. Hecate: not needed.
- Batch evidence (reason, high confidence, no alternatives): useful only to confirm there was no doubt about the concept.

## 4. Loop
- One round. Nothing would have saved a round; the only surprise (status stays WARNING) was a wrong expectation, not a wrong fix.

## 5. First change
- In errors.md, Values mismatch, add: "Ignore warning ValuesMismatch leaves `harmonisation_values_status` = WARNING/DISAGREE (only a RangesMismatch ignore counts as passing); expect `<pair>|MAPPED|` and check the `ignore` column. setRow table name: `ValuesMismatch`."
