## l-eos(a): eosinophil % on the pleural-fluid concept — SpecimenMismatch — 2 pairs, 143,038 records

**Input:** l-eos(a)[] ERROR:SpecimenMismatch (l-eos(a)[%] added: same cause, and the test showed it must move with it) · **Source:** user (dashboard) · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| l-eos(a)[] | ERROR:SpecimenMismatch | MAPPED | 3006504 Eosinophils/Leukocytes in Blood | Remap | S2 |
| l-eos(a)[%] | ERROR:SpecimenMismatch | MAPPED (AGREE) | 3006504 Eosinophils/Leukocytes in Blood | Remap | S2 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S2 | 1 | Remap l-eos(a)[] and l-eos(a)[%] from 3001893 (Pleural fluid) to 3006504 (Blood) | Recommended · high | yes | none (1 reference change only) | 2 |
| S1 | 1 | Remap only l-eos(a)[] to 3006504 | Not recommended: the two units of l-eos(a) end on two concepts of the same property -> ERROR:SharedProperty on both | no | none | 1 |

### Rounds
- **Round 1:** local pull (showPairs, showWarnings, showHistory, showGroup --full, findConcepts --property "Number Fraction", showPairs on the concepts) -> the cause is a wrong pick of the batch among near-identical names (Pleural fluid instead of Blood), shared by both units of l-eos(a) -> S1 (only the pair asked) and S2 (both units) -> S1 trades SpecimenMismatch for SharedProperty; S2 makes both MAPPED, l-eos(a)[%] AGREE with the Blood eosinophil reference.

### Evidence
| pair | n | concept_id | system | specimen check | batch confidence / reason | raw deciles | reference range |
|---|---|---|---|---|---|---|---|
| l-eos(a)[%] | 142,543 | **3001893 Eosinophils/Leukocytes in Pleural fluid** | **Pleural fluid** | l/Pleural fluid MISMATCH | **empty / empty** | 0,1,2,2,2,3,4,4,6 | 1-6 % |
| l-eos(a)[] | 495 | **3001893** | **Pleural fluid** | l/Pleural fluid MISMATCH | **empty / empty** | – | 1-6 % |
| l-mono(a)[%] (group 130) | 680,666 | 3019069 Monocytes/Leukocytes in Blood | Blood | OK | high | 6-13 | 1-11 |
| l-baso(a)[%] (group 130) | 142,479 | 3022096 Basophils/Leukocytes in Blood | Blood | OK | high | – | 0-1 |
| l-eos[%] | 1,021,444 | 3006504 Eosinophils/Leukocytes in Blood | Blood | OK | – | – | 1-6 % |

- `specimenSystems.tsv`: prefix `l` = "leukocytes (differential count in blood)", blood systems only; Pleural fluid is not one of them.
- Both l-eos(a) rows are the only rows of group 130 with no `confidence`, `reason` or `alternative_mapping`: the batch left no justification for 3001893, while the sibling l-mono(a) / l-baso(a) rows (same "(a)" differential) chose the methodless Blood concept "bcs standard blood leukocyte differential".
- The pleural-fluid pairs on 3001893 are pf-eos, pf-eosinof and eosinofiilit,pleuraneste; deciles 0-7, ranges absent. l-eos(a)[%] has blood ranges 1-6 % (same as l-eos[%] on 3006504) and 142k records from 38k subjects: a routine blood differential, not pleural fluid.
- The "consensus" of the two l-eos(a) units (both on 3001893) is itself the error: following it for the [] row would be wrong.
- No history: neither row was changed by an earlier case (no circle).
- **Decided by:** the prefix definition in specimenSystems.tsv plus the group-130 siblings l-mono(a)/l-baso(a) on plain Blood concepts and the l-eos pairs on 3006504; S1's SharedProperty showed both units must move together.
- Sources: not needed: the repo siblings of the same blood differential agree on the Blood concepts, and l-eos(a)[%] AGREEs with the 3006504 reference (KS 0.1, log10_D5 0, range_match 1).

### S2 — Remap both units of l-eos(a) to Eosinophils/Leukocytes in Blood (recommended) — .worktrees/S2
**Changes:** mapping.tsv: `l-eos(a)[]` and `l-eos(a)[%]` concept_id 3001893 -> 3006504, confidence=high, reason="fix-errors: prefix l- is the blood differential; its group-130 siblings l-mono(a), l-baso(a) and the l-eos pairs (l-eos[%], l-eos[]) are on the plain Blood concepts; 3001893 is pleural fluid", alternative_mapping="3010457 Eosinophils/Leukocytes in Blood by Automated count: if (a) means automated count; the sibling l-mono(a), l-baso(a) rows use the methodless concept" (group_id 130 kept).
**Why:** l- is the blood leukocyte differential; the methodless Blood concept is the one the sibling "(a)" differentials and the l-eos codes use; the values agree with it.
**Expected -> Result:** l-eos(a)[] ERROR:SpecimenMismatch -> MAPPED / No value (fewer than 1000 values) — matches; l-eos(a)[%] ERROR:SpecimenMismatch -> MAPPED / AGREE (KS 0.1, log10_D5 0, range_match 1) — matches.
**Side effects:** none (reference changes only: l-eos[%] log10_D5 -0.13 -> 0 now that l-eos(a)[%] joins the 3006504 reference, still AGREE).
**Dashboard counts:** ERROR 623 -> 621; MAPPED 11,579 -> 11,581 (+143,038 records); AGREE 1,122 -> 1,123.
**Decisions for you:** concept_id 3006504 for l-eos(a)[]; concept_id 3006504 for l-eos(a)[%] (a pair not named in the request, included because S1 shows it cannot stay on 3001893 once [] moves); methodless 3006504 chosen over 3010457 "by Automated count" to match the sibling rows.

### Ruled out
- S1, remap only l-eos(a)[]: tested, leaves both rows ERROR:SharedProperty (one TEST_NAME on two Number Fraction concepts).
- Ignore warning SpecimenMismatch: not a LOINC convention, and a concept of the right system exists (3006504).
- 3010457 Eosinophils/Leukocytes in Blood by Automated count: possible if "(a)" means automaatti, but the siblings l-mono(a)/l-baso(a) were deliberately put on the methodless concepts; equivalent for the error, kept as alternative_mapping.
- 44787048 Eosinophils/Leukocytes in Cord blood: no cord-blood sign in the code or values.

### Left out / reported
- Batch: both l-eos(a) rows of group 130 have empty confidence/reason/alternatives, the only ones of the group: the batch output for them looks lost or truncated; worth checking for other rows of the batch with an empty reason and a concept.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S2 | reject
