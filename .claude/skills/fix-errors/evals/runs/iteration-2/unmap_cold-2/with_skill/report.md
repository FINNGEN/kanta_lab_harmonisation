## b-kloridi[mmol/l] — NOT-MAPPED — 1 pair, 11,703 records

**Input:** b-kloridi[mmol/l] (NOT-MAPPED) · **Source:** user · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| b-kloridi[mmol/l] | NOT-MAPPED | MAPPED (AGREE) | 3018572 Chloride [Moles/volume] in Blood | Map | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Map b-kloridi[mmol/l] -> 3018572 Chloride [Moles/volume] in Blood | Recommended · high | yes | none | 1 |

### Rounds
- **Round 1:** local pull (no batch mapping, no group, no Hecate candidates, no history) -> `findConcepts.py chloride --scale Qn` and `showPairs.py kloridi` / `3018572` / b-natrium, b-kalium for the b- siblings -> one web search (no Finnish source) -> S1 (Map to 3018572) -> MAPPED / AGREE, KS 0.1, log10_D5 0, range_match 1, no side effects.

### Evidence
| pair | n | concept | specimen | reference_range | raw deciles |
|---|---|---|---|---|---|
| b-kloridi[mmol/l] (HEAD) | 11,703 | **0** | b | AF/AM [99,109] | 97 … 110 |
| b-cl[mmol/l] | 51,876 | 3018572 Chloride in Blood | b/Blood (OK) | AF/AM/MF/MM [99,109] | 99 … 112 |
| b-cl-vt[mmol/l] | 26,055 | 3018572 Chloride in Blood | b/Blood (OK) | [99,111] | 98 … 112 |
| b-natrium[mmol/l] | 13,266 | 3000285 Sodium in Blood | b/Blood (OK) | [137,144] | — |
| b-kalium[mmol/l] | 13,294 | 3005456 Potassium in Blood | b/Blood (OK) | [3.5,4.8] | — |
| kloridi,plasma[mmol/l] | 8,344 | 3014576 Chloride in Serum or Plasma | -/Serum or Plasma | [96,111] | 95 … 110 |

- No batch mapping (no group_id, reason or alternatives), no Hecate candidates and no history for the pair: a cold case.
- `b-` is whole blood (specimenSystems: b -> Blood, ...); mmol/l is Moles/volume (Substance Concentration).
- The whole-blood electrolyte panel of the same labs is on the Blood concepts: b-cl[mmol/l] and b-cl-vt[mmol/l] on 3018572, b-natrium[mmol/l] and b-kalium[mmol/l] on the Blood concepts of sodium and potassium (similar n, 13k, so likely the same blood-gas/electrolyte panel).
- The reference range [99,109] is exactly that of b-cl[mmol/l], and narrower than the plasma range [96,111] of kloridi,plasma.
- **Decided by:** the b- prefix and the b- chloride / sodium / potassium pairs already on the Blood concepts; confirmed by the test (AGREE with LOINC Group 40652796).
- Sources: no Finnish source found (one search for "B -Kloridi"); the decision rests on the repo data.

### S1 — Map to Chloride [Moles/volume] in Blood (recommended) — .worktrees/S1
**Changes:** mapping.tsv: `b-kloridi[mmol/l]` concept_id 0 -> 3018572, confidence `high`, reason `fix-errors: b- is whole blood; b-cl[mmol/l], b-cl-vt[mmol/l], b-natrium[mmol/l] and b-kalium[mmol/l] are on the Blood concepts; deciles 97-110 and range [99,109] match b-cl[mmol/l]`, alternative_mapping `46235783 Chloride [Moles/volume] in Serum, Plasma or Blood: less specific than the b- prefix; 3031248/3035285 arterial/venous blood: the code does not name the blood type`.
**Why:** the b- prefix (whole blood), the unit (Moles/volume), the values and range matching b-cl[mmol/l] on 3018572.
**Expected -> Result:** b-kloridi[mmol/l] NOT-MAPPED -> MAPPED / AGREE (expected MAPPED / AGREE: matches). HARMONISED_UNIT mmol/L, CONVERSION 1, KS 0.1, log10_D5 0, range_match 1.
**Side effects:** none (reference changes only: none; 28 pairs of the concept and Group checked).
**Dashboard counts:** MAPPED 11,580 -> 11,581; NOT-MAPPED 16,336 -> 16,335; AGREE 1,122 -> 1,123.
**Decisions for you:** new concept_id 3018572 Chloride [Moles/volume] in Blood for b-kloridi[mmol/l].

### Ruled out
- 3014576 Chloride in Serum or Plasma: the prefix is b- (whole blood), not p-/s-; its range [96,111] differs.
- 46235783 Chloride in Serum, Plasma or Blood: correct but less specific than the b- prefix; the b- siblings use the Blood concept.
- 3031248 Arterial blood / 3035285 Venous blood / 1761323 Mixed venous: the code does not say which blood; arterial samples are coded ab- (ab-kloridi[mmol/l] is on 3031248).
- Leave undecided: not needed, the evidence is strong.

### Left out / reported
- b-kloridi[] (63 records, NOT-MAPPED) is the same lab test with no unit: not in the call; could follow on 3018572 in a later case.
- Other NOT-MAPPED chloride codes seen (p-kloridi,vierilaitteella[mmol/l], kloridi,osatutk.[mmol/l], ab-kloridi[], du-kloridi[mmol], p-kloridi[]) and oma-cl-(kloridi)epoc[1] at ERROR:PropertyUnitMismatch: not in the call, candidates for next-errors.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
