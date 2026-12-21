## Bicarbonate in plasma converted x1000 — ValuesMismatch, RangesMismatch — 2 pairs, 305,517 records

**Input:** p-aktuaalinenbikarbonaatti[mmol/l] (DISAGREE, ValuesMismatch), p-hco3[mmol/l] (DISAGREE, ValuesMismatch + RangesMismatch) · **Source:** user · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| p-hco3[mmol/l] | MAPPED / DISAGREE | MAPPED / AGREE | 3016293 Bicarbonate [Moles/volume] in Serum or Plasma | Fix conversion (delete concept rule) | S1 |
| p-aktuaalinenbikarbonaatti[mmol/l] | MAPPED / DISAGREE | MAPPED / AGREE | 3016293 Bicarbonate [Moles/volume] in Serum or Plasma | Fix conversion (delete concept rule) | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Delete the concept rule `3016293 mmol/l -> mmol/L x1000`; the property rule `Substance Concentration mmol/l -> mmol/L x1` applies | Recommended · high | yes | none | 0 |

### Rounds
- **Round 1:** local pull showed CONVERSION 1000 for mmol/l -> mmol/L and log10_D5 = 3 on both pairs; `showUnitRules.py 3016293 --unit mmol/l` showed a CONFLICT (concept rule x1000 overriding the property rule x1, ratio 10^3); `showReference.py` confirmed the raw values already sit on the reference -> S1 (delete the concept rule) -> both pairs AGREE, ranges match, no side effects.

### Evidence
| pair | n | concept_id | HARMONISED_UNIT | CONVERSION | KS | log10_D5 | range_match | raw deciles | harmonised range |
|---|---|---|---|---|---|---|---|---|---|
| p-hco3[mmol/l] | 303,605 | 3016293 | mmol/L | **1000** | 0.9 | **3** | **0** | [20, 22, ..., 28, 30] | **AF[22000,27000]** |
| p-aktuaalinenbikarbonaatti[mmol/l] | 1,912 | 3016293 | mmol/L | **1000** | 0.9 | **3.033** | | [21, 23, ..., 30, 33] | |

- The source unit and the target unit are the same (mmol/l -> mmol/L), so the factor must be 1; the harmonised deciles were [20000 ... 30000] against a reference (LOINC Group 40652704, 15 pairs, all AGREE) of [20 ... 31.8].
- `unitHarmonisation.tsv` row `3016293	mmol/l	mmol/L	1000` overrides the property rule `Substance Concentration	mmol/l	mmol/L	1`; `showUnitRules.py` flags it: "CONFLICT: 3016293 mmol/l x1000 overrides Substance Concentration mmol/l x1 (ratio 1000) (10^3: a factor error?)".
- The raw values (20-30 mmol/l, ref 22-27) are the usual plasma bicarbonate range; the batch mapping (group 254, high confidence) is right and was not in question.
- The row has no earlier history (only the base commit), so deleting it is not a circle.
- **Decided by:** the CONFLICT of `showUnitRules.py` and the raw deciles against the reference (log10_D5 = 3 exactly).
- Sources: not needed: a pure 10^3 factor on an identity conversion (mmol/l -> mmol/L).

### S1 — Delete the x1000 concept rule of bicarbonate (recommended) — .worktrees/S1
**Changes:**
- unitHarmonisation.tsv: delete `3016293	mmol/l	mmol/L	1000` (the property rule `Substance Concentration	mmol/l	mmol/L	1` applies).
**Why:** identical source and target units; the concept rule only repeats the property rule with a wrong factor (`references/errors.md`: "A concept rule that only repeats the property rule with another factor is deleted").
**Expected -> Result:** p-hco3[mmol/l] MAPPED/DISAGREE -> MAPPED/AGREE (KS 0.9 -> 0.1, log10_D5 3 -> 0, range_match 0 -> 1), p-aktuaalinenbikarbonaatti[mmol/l] MAPPED/DISAGREE -> MAPPED/AGREE (KS 0.9 -> 0.2, log10_D5 3.033 -> 0.033); matches. ValuesMismatch warnings removed (2), RangesMismatch removed (1). Step 4 validation: no new ERROR or WARNING.
**Side effects:** none (55 pairs checked in the concept and its Group; p-hco3[] has no unit and no values test, unchanged). (reference changes only: none)
**Dashboard counts:** harmonisation_values_status AGREE 1,121 -> 1,123, DISAGREE 11 -> 9; mapping_status unchanged.
**Decisions for you:** none (no new concept_id, no flag, no Ignore warning).

### Ruled out
- Set the concept rule's CONVERSION to 1 instead of deleting it: equivalent in effect, but leaves a redundant concept rule that only repeats the property rule (equivalent scenario, not tested).
- Ignore warning ValuesMismatch / RangesMismatch: the difference is a factor error, not a real difference.
- Remap / Fix unit: the concept and the unit are right; only the conversion is wrong.

### Left out / reported
- Not in this call, noticed in `showUnitRules.py`: the property rule `Substance Concentration	ph	mmol/L	1000` looks odd (pH is not a substance concentration unit); worth a separate review.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
