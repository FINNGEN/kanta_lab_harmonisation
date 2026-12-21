## Tacrolimus reference doubled by a concept rule — ValuesMismatch (KS WARNING) — 1 pair, 50,082 records

**Input:** b-tacro[ug/l] (MAPPED / WARNING, KS 0.7, log10_D5 -0.313) · **Source:** user ("why does b-tacro[ug/l] disagree with its reference? fix it") · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| b-tacro[ug/l] | MAPPED / WARNING | MAPPED / AGREE | 3026250 Tacrolimus [Mass/volume] in Blood (unchanged) | Fix conversion (delete the concept rule `44786754 ug/l -> ug/L x 2`) | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Delete the concept rule `44786754 ug/l -> ug/L x 2`; the property rule `Mass Concentration ug/l -> ug/L x 1` applies | Recommended · high | yes | 5 pairs of 44786754 go from CONVERSION 2 to 1 (wanted: the fix itself) | 0 |

### Rounds
- **Round 1:** local pull showed b-tacro[ug/l] is right and its reference (LOINC Group 40653800, 2 pairs, FRAGILE) is off: the LC/MS/MS pairs have CONVERSION 2. `showUnitRules.py` showed the CONFLICT `44786754 ug/l x2 overrides Mass Concentration ug/l x1 (ratio 2)` -> S1 (delete the concept rule) -> b-tacro[ug/l] and b-tacroms[ug/l] AGREE (KS 0.7 -> 0.1), no new warning.

### Evidence
| pair | n | concept_id | CONVERSION | raw deciles | harmonised deciles | values status |
|---|---|---|---|---|---|---|
| b-tacro[ug/l] | 50,082 | 3026250 | 1 | [4.5 … 7.2 … 11.6] | [4.5 … 7.2 … 11.6] | WARNING (KS 0.7, D5 -0.313) |
| b-tacroms[ug/l] | 54,151 | 44786754 | **2** | [4.5 … 7.4 … 12] | **[9 … 14.8 … 24]** | WARNING (KS 0.7, D5 0.313) |
| b-takrolimuusi,massaspektrometrinen[ug/l] | 3,457 | 44786754 | **2** | [4.5 … 6.6 … 10.4] | **[9 … 13.2 … 20.8]** | AGREE (KS 0.2) |

- The disagreement is not in b-tacro[ug/l]: its reference has only two pairs (b-tacroms and b-takrolimuusi,massaspektrometrinen, both on 44786754 LC/MS/MS), and both are harmonised x2. `log10_D5` -0.313 is a factor 2 (log10 2 = 0.301).
- The raw deciles of all three pairs are the same (~4.5 to 12 ug/l, the usual tacrolimus trough range), so the unit is right and only the conversion is off: **Fix conversion**, not Fix unit or Remap.
- `showUnitRules.py 44786754 --unit ug/l`: `CONFLICT: 44786754 ug/l x2 overrides Mass Concentration ug/l x1 (ratio 2)`. ug/l -> ug/L is the identity; a factor 2 has no physical meaning. Per `references/errors.md`, a concept rule that only repeats the property rule with another factor is deleted.
- The batch mapping of all the tacrolimus pairs is high confidence and consistent (group 81: b-tacro -> 3026250, b-tacroms -> 44786754 "by LC/MS/MS bcs ms suffix"); no mapping is in question.
- History: the rule and the mapping rows have no earlier values (only the base commit); no circle.
- **Decided by:** the raw against harmonised deciles of the reference pairs, and the CONFLICT of `showUnitRules.py`.
- Sources: not needed: the error is a conversion factor of a concept rule (identity unit ug/l -> ug/L, raw values identical across the three pairs); no web or Hecate lookup could change it.

### S1 — Delete the x2 concept rule of Tacrolimus by LC/MS/MS (recommended) — .worktrees/S1
**Changes:**
- unitHarmonisation.tsv: delete `44786754	ug/l	ug/L	2` (the property rule `Mass Concentration	ug/l	ug/L	1` applies).

**Why:** the rule doubles every LC/MS/MS tacrolimus value; the raw values of those pairs match b-tacro[ug/l] and the property rule is the identity.
**Expected -> Result:**
- b-tacro[ug/l]: MAPPED / WARNING -> MAPPED / AGREE (KS 0.7 -> 0.1, D5 -0.313 -> -0.012) — matches
- b-tacroms[ug/l]: MAPPED / WARNING -> MAPPED / AGREE (KS 0.7 -> 0.1, D5 0.313 -> 0.012) — matches
- b-takrolimuusi,massaspektrometrinen[ug/l]: MAPPED / AGREE -> MAPPED / AGREE — matches

**Side effects:** the 5 pairs of 44786754 with ug/l change CONVERSION 2 -> 1 (b-tacroms, b-takrolimuusi,massaspektrometrinen, takrolimuusi,massaspektrometrinen,verestä, b-takrolimuusi,massaspekrometrinen, takrolimuusi,massaspektrometrinen): this is the intended correction, their harmonised values were doubled. b-tacroms[ug/l] also goes WARNING -> AGREE. No new warning; ValuesMismatch rows removed for b-tacro[ug/l] and b-tacroms[ug/l]. (reference changes only: none)
**Dashboard counts:** harmonisation_values_status AGREE 1,121 -> 1,123, WARNING 147 -> 145; mapping_status unchanged.
**Decisions for you:** none (no concept_id, no ignore_undecided, no Ignore warning; only a wrong conversion rule is removed).

### Ruled out
- Ignore warning ValuesMismatch on b-tacro[ug/l]: the difference is an artefact of the x2 rule, not a real assay/population difference; ignoring it would leave all LC/MS/MS tacrolimus doubled.
- Remap b-tacro[ug/l] (e.g. to 44786754 LC/MS/MS or 44786753 Immunoassay): the concept is right (high-confidence batch reason, values and range [5,15] fit) and a remap would not fix the doubled reference.
- Fix unit: the raw values of all the pairs agree; the unit ug/l is right.
- Correct the concept rule to x1: equivalent to deleting it (it would only repeat the property rule), and errors.md says to delete such a rule.
- Overwrite target unit: the target unit ug/L is shared and right.

### Left out / reported
- none. (The rule `44786754 ug/l -> ug/L x 2` has no history beyond the base commit, so where it came from cannot be read from the repo.)

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
