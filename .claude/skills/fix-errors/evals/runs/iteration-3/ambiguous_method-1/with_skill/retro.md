## 1. Time lost
- Very little. The case took one local pull, one group and concept lookup, and one test round.
- `showWarnings.py` on a MISSING pair prints "No row matches ... A plain term is a part of TEST_NAME". That reads like an input error, when it really means "no warnings for this pair".
- `grep ... DATA/3_Target/*.tsv` failed because the target sits two levels down. I had to look for the targetTable path, because `findConcepts.py` lists only 40 of the 71 concepts and 1619025 (CKD-EPI 2021) was not in the list shown.

## 2. Unclear instructions
- "A MISSING pair takes the group of the other units of its `TEST_NAME` (`showGroup.py` shows it). **No group at all** ... find the siblings by the analyte part of the name (`showPairs.py <analyte>`...)". Here the misspelt analyte (`glomerulussuodus`) matched only the case pair itself. Despite printing "no other unit of its TEST_NAME has a group", `showGroup.py --full` printed the related eGFR rows (I am not sure on what basis). That output was what helped. The instruction could say: try a spelling variant, or start from the candidate concept (`showPairs.py <concept_id>`).
- "Web ... Not needed when ... the repo siblings of the same test already agree on the concept". I followed it and fetched nothing. But the case is about the method (CKD-EPI 2009 vs 2021), and the siblings agreeing may only mean the batch was uniformly blind to 2021. The skill does not say whether a target concept nobody uses (1619025) should trigger a web check.

## 3. Evidence
- `showPairs.py` (deciles, ranges): used to confirm that the values match the siblings.
- `showGroup.py --full --guess --candidates`: decisive. It listed the eGFR rows with their reasons, and the ckd-epi-yhtälö row with the 2021 and cystatin C alternatives.
- `showPairs.py 40764999`: decisive. It showed 30+ `ckd-epi-kaava` spellings on 40764999, all AGREE.
- `findConcepts.py glomerular`: useful to list the formula variants, but its 40-row cap hid 1619025.
- Batch alternatives (on ckd-epi-yhtälö): useful, because they named the real alternative (2021).
- `showHistory.py`: empty, did not help.
- Web and Hecate: not fetched. A Finnish lab catalogue page (HUSLAB/Fimlab, Pt-GFRe) saying which CKD-EPI version is reported would have been the one piece of evidence I missed.

## 4. Loop
- 1 round. One scenario at high confidence, tested MAPPED / AGREE with no side effects. Nothing earlier would have saved a round.

## 5. First change
- `findConcepts.py`: when output is truncated, show first the concepts in the same LOINC Group or with the same property as the top hit, or add a `--all` option. Then a variant of the method (here CKD-EPI 2021) cannot drop out of the list, and the "ambiguous method" alternatives are always visible.
