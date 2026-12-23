## Map pt-glomerulussuodusnopeus,estimoitu,ckd-epi-kaava (eGFR CKD-EPI) — MISSING — 1 pair, 15,418 records

**Input:** pt-glomerulussuodusnopeus,estimoitu,ckd-epi-kaava[ml/min/173m2] (MISSING) · **Source:** user · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| pt-glomerulussuodusnopeus,estimoitu,ckd-epi-kaava[ml/min/173m2] | MISSING | MAPPED / AGREE | 40764999 Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | Add mapping | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Add mapping row -> 40764999 (CKD-EPI creatinine /1.73 sq M) | Recommended · high | yes | none | 1 |

### Rounds
- **Round 1:** local pull (no batch row, no group; the only other row of the TEST_NAME is `[]` at 0) -> siblings by analyte (`showGroup.py --full`, `showPairs.py 40764999`, `findConcepts.py glomerular`) and a check that the 2021 concept 1619025 is in the target and unused -> S1 -> MAPPED / AGREE (KS 0.2, log10_D5 -0.04, range_match 1), no side effects.

### Evidence
| pair | n | concept | unit | ranges | raw deciles |
|---|---|---|---|---|---|
| pt-glomerulussuodusnopeus,estimoitu,ckd-epi-kaava[ml/min/173m2] (the case) | 15,418 | (none) | ml/min/173m2 | AF[60,];AM[60,] | 40, 50, 58, 65, 72, 78, 84, 88, 95 |
| pt-glomerulussuodosnopeus,estimoitu,ckd-epi-kaava[ml/min/173m2] | 309,174 | 40764999 | ml/min/173m2 | AF[60,];AM[60,] | 35, 49, 59, ... |
| pt-glomerulustensuodatusnopeus,estimoitu,ckd-epi-kaava[ml/min/173m2] | 54,186 | 40764999 | ml/min/173m2 | AF[59,];AM[59,] | 41, 53, 63, ... |
| ckd-epi-yhtälö[ml/min/173m2] | 12,952 | 40764999 | ml/min/173m2 | AF[59,];AM[59,] | 38, 50, 59, 66, 72, 79, 85, 91, 99 |
| pt-glomerulussuodosnopeus,estimoitu[ml/min/173m2] (no formula named) | — | 40771922 | ml/min/173m2 | — | 40..101 |

- The code is a misspelling ("suodus" for "suodos") of the Finnish eGFR code Pt-Glomerulussuodosnopeus, estimoitu, CKD-EPI-kaava. The prefix pt- is a patient-level computed value, as in its siblings.
- Ambiguous method: the eGFR concepts in the target split by formula: 40764999 CKD-EPI creatinine (38 pairs, 3.7 M records), 1619025 CKD-EPI 2021 (in the target, no Kanta pair mapped), 36660257 creatinine + cystatin C, 3029859 cystatin C, 46236952 MDRD, 40771922 no formula. The name says `ckd-epi-kaava` with no `kys`/cystatin C and no 2021, so it is the creatinine CKD-EPI formula. The repo maps every `ckd-epi-kaava` spelling to 40764999, and a code with no formula in its name to 40771922.
- Batch: the pair has no batch row and no group. The batch's ckd-epi-yhtälö row (group 115, medium) listed 1619025 (2021) and 36660257 (cystatin C) as alternatives. The batch did not take either one, and no pair in the repo did.
- Unit ml/min/173m2 is Volume Rate/Area. It needs no unitFix: it is the same unit string as all the siblings, and the existing rule converts it to mL/min with factor 1.
- **Decided by:** the 30+ `ckd-epi-kaava` siblings on 40764999, all AGREE, with the same unit, deciles and ranges (AF/AM[60,]), and the test confirming AGREE (KS 0.2, D5 -0.04, range 1).
- Sources: I did not open any web page. The skill skips the web when the repo siblings of the same test agree on the concept and their deciles and ranges match.

### S1 — Add mapping to 40764999 CKD-EPI (recommended) — .worktrees/S1
**Changes:** mapping.tsv: new row `pt-glomerulussuodusnopeus,estimoitu,ckd-epi-kaava	ml/min/173m2	40764999`, confidence `high`, reason `fix-errors: ckd-epi-kaava names the creatinine CKD-EPI formula (no kys/cystatin C, no 2021); the 30+ ckd-epi-kaava ml/min/173m2 spellings ... are on 40764999 and AGREE; deciles 40-95 and ranges AF/AM[60,] match them`, alternative_mapping 1619025 (CKD-EPI 2021) and 40771922 (no formula).
**Why:** the name states CKD-EPI and the same test in every other spelling is on 40764999. Values and ranges match them.
**Expected -> Result:** MISSING -> MAPPED / AGREE; matches.
**Side effects:** none (reference changes only: none; 96 pairs checked in the concept and LOINC Group 36662614).
**Dashboard counts:** MAPPED 11,580 -> 11,581; MISSING 1 -> 0; AGREE 1,122 -> 1,123; Not mapped 201 -> 200. Newly mapped: 15,418 records.
**Decisions for you:** new concept_id 40764999 for pt-glomerulussuodusnopeus,estimoitu,ckd-epi-kaava[ml/min/173m2] (choice of CKD-EPI 2009 creatinine over CKD-EPI 2021 1619025).

### Ruled out
- 1619025 CKD-EPI 2021: the code does not name 2021, and no Kanta eGFR pair is mapped to it. If the lab later turns out to report the 2021 equation, all the CKD-EPI siblings should move together, not this one alone.
- 40771922 (based on 1.73 sq M, no formula): this is for codes that name no equation, and this one names CKD-EPI.
- 36660257 / 3029859 (cystatin C): the name has no `kys`/cystatin.
- unitFix: not needed, because ml/min/173m2 is already the unit of the siblings and has a conversion.

### Left out / reported
- `pt-glomerulussuodusnopeus,estimoitu,ckd-epi-kaava[]` (same TEST_NAME, empty unit) is in mapping.tsv at concept_id 0 (NOT-MAPPED). It was not part of the call. Its `[]` siblings (e.g. pt-glomerulussuodosnopeus,estimoitu,ckd-epi-kaava[]) are on 40764999, so it can be fixed in its own call.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
