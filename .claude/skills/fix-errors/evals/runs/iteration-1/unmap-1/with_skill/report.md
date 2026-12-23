## Map p-psa[ug/l] to total PSA — NOT-MAPPED — 1 pair, 469,764 records

**Input:** p-psa[ug/l] (NOT-MAPPED) · **Source:** user · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| p-psa[ug/l] | NOT-MAPPED | MAPPED / AGREE | 3013603 Prostate specific Ag [Mass/volume] in Serum or Plasma | Map | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | mapping.tsv: p-psa[ug/l] concept_id 0 -> 3013603 | Recommended · high | yes | none | 1 |

### Rounds
- **Round 1:** local pull (showPairs, showWarnings, showHistory) and `showGroup.py --brief` of batch group 200, plus `showPairs.py 3013603` to see the concept's pairs -> S1 (Map to 3013603) -> MAPPED / AGREE, KS 0.1, log10_D5 0.094, range_match 1, no side effects.

### Evidence
| pair | n | concept_id | unit | reference_range | raw deciles |
|---|---|---|---|---|---|
| p-psa[ug/l] (HEAD) | 469,764 | **0** | ug/l | AM[0,6.5] | 0.26, 0.53, 0.82, 1.2, 1.7, 2.47, 3.6, 5.6, 9.64 |
| p-psa[] | 66,771 | 3013603 (high) | — | AM[0,6.5] | — |
| s-psa[ug/l] | 103,374 | 3013603 (high) | ug/l | AM[,4.5] | 0.39, 0.57, 0.75, 0.96, 1.24, 1.63, 2.26, 3.3, 5.4 |
| p-psa-t[ug/l] | 11,085 | 3013603 (high) | ug/l | AM[,6.5] | 0.1, 0.5, 0.8, 1.1, 1.6, 2.3, 3.4, 5.2, 8.7 |

- The row has no batch confidence, reason or alternatives (empty in mapping.tsv); the batch's `loinc_name_guess` for it is "Prostate specific Ag [Mass/volume] in Serum or Plasma".
- The same TEST_NAME with no unit, p-psa[], is already mapped to 3013603 with high confidence, and so are s-psa[ug/l], p-psa-t[ug/l] and the long-name total PSA codes of group 200. The free PSA codes (-v) go to 3005013 and the ratio codes (-suh) to 3001784. Plain p-psa is total PSA.
- ug/l is the target unit of 3013603 (ug/L, lab2clean); the conversion is 1. The deciles (median 1.7 ug/l) and the age-dependent reference range (AM[0,6.5]) are the usual ones for total PSA.
- No earlier history and no warnings for the pair: no circle.
- **Decided by:** the sibling p-psa[] and the total-PSA pairs of batch group 200 (all on 3013603), with matching deciles, confirmed by the test (AGREE against LOINC Group 40653611).
- Sources: not needed: the repo evidence settles the case (same code already mapped without unit; unit is the target unit).

### S1 — Map p-psa[ug/l] to 3013603 (recommended) — .worktrees/S1
**Changes:** mapping.tsv: `p-psa	ug/l` concept_id `0` -> `3013603` (no flag).
**Why:** p-psa is total PSA in plasma; its unitless row and the other total-PSA codes are on 3013603; ug/l is the concept's target unit.
**Expected -> Result:** p-psa[ug/l] NOT-MAPPED -> MAPPED / AGREE (KS 0.1, log10_D5 0.094, range_match 1); matches.
**Side effects:** none (reference changes only: 8 pairs of 3013603 see their KS / D5 move slightly as p-psa joins the reference; all keep their status, e.g. s-psa[ug/l] KS 0.1 -> 0.2, still AGREE).
**Dashboard counts:** MAPPED 11,580 -> 11,581; NOT-MAPPED 16,336 -> 16,335; AGREE 1,122 -> 1,123; newly mapped records 469,764.
**Decisions for you:** new concept_id 3013603 for p-psa[ug/l].

### Ruled out
- 3005013 Prostate specific Ag.free: p-psa has no -v (vapaa) suffix; free PSA has its own codes.
- 3001784 free/total ratio: not a ratio code (that is -suh), and the unit is ug/l.
- Leave undecided: not needed, the evidence is strong.

### Left out / reported
- p-psasäde[ug/l] and p-psagen[ug/l] remain WARNING (shift) in HEAD and S1: special patient groups (after radiotherapy / surgery, low values); not part of this call.
- p-psa-suh[form] is ERROR:PropertyUnitMismatch in group 200: not part of this call.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped)
**Next:** accept-fix S1 | reject
