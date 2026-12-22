## l-metamye remapped to Metamyelocytes/Leukocytes in Blood — ERROR:SpecimenMismatch — 2 pairs, 155,080 records

**Input:** l-metamye[%], l-metamye[] (ERROR:SpecimenMismatch) · **Source:** user · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| l-metamye[%] | ERROR:SpecimenMismatch | MAPPED (AGREE) | 3002179 Metamyelocytes/Leukocytes in Blood | Remap | S1 |
| l-metamye[] | ERROR:SpecimenMismatch | MAPPED (No value: fewer than 1000 values) | 3002179 Metamyelocytes/Leukocytes in Blood | Remap | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Remap both pairs 36660650 -> 3002179 | Recommended · high | yes | none | 1 |

### Rounds
- **Round 1:** local pull + `showGroup.py` (which concept the metamyelocyte pairs of batch group 72 took) and `findConcepts.py metamyelocytes` (concepts in Blood); one web search (no Finnish catalogue page found) -> S1 remap to 3002179 -> both pairs MAPPED, l-metamye[%] AGREE, no side effects.

### Evidence
| pair | n | concept_id | concept_name | system | specimen check | group 72 loinc_name_guess | confidence / reason |
|---|---|---|---|---|---|---|---|
| l-metamye[%] | 19,420 | 36660650 | Metamyelocytes/Leukocytes in **Stem cell product** by Manual count | **^Stem cell product** | **l/^Stem cell product MISMATCH** | Metamyelocytes/100 leukocytes in Blood | **empty / empty** |
| l-metamye[] | 135,660 | 36660650 | idem | **^Stem cell product** | **MISMATCH** | Metamyelocytes/100 leukocytes in Blood | **empty / empty** |

- Prefix `l-` is "leukocytes (differential count in blood)" in `specimenSystems.tsv` (systems Blood, Blood venous, ...): a stem cell product is not a specimen of a Finnish `L-` differential. The current concept is a near-identical name with the wrong system — the case `references/errors.md` describes ("a wrong pick among near-identical names: Remap to the plain concept those pairs use").
- The two rows have no batch confidence, reason or alternative, while the batch's own `loinc_name_guess` for them is "Metamyelocytes/100 leukocytes in Blood": the concept in mapping.tsv disagrees with the batch's guess.
- Batch group 72: every other metamyelocyte differential is on Blood — l-metmye[], l-metmye[%], l-metam[%], l-meta[%], l-meta[], l-metamyel[%], l-metamy[%], metam[%], meta[%] on **3002179** (high/medium); only l-meta-m[%], l-meta-m[] on 3000666 (by Manual count, from the `-m` suffix). 3002179 holds 17 mapped pairs (92,398 records).
- `l-metamye` has no `-m` suffix and no method in its name, so the plain concept 3002179 (no method) fits, as for its siblings.
- Values: l-metamye[%] deciles 0–3 % (a normal metamyelocyte fraction in blood); after the remap it AGREEs with the other pairs of 3002179. l-metamye[] has deciles 0–1 and too few values to be compared.
- No previous value in history (only the base commit); no CIRCLE.
- **Decided by:** the batch group (the siblings' concept 3002179) and the prefix-system table; confirmed by the AGREE in S1.
- Sources: no Finnish source found (one search, no Finnish lab catalogue page for L -Metamye); the decision rests on the repo data.

### S1 — Remap to 3002179 Metamyelocytes/Leukocytes in Blood (recommended) — .worktrees/S1
**Changes:** mapping.tsv: `l-metamye[%]` concept_id 36660650 -> 3002179; `l-metamye[]` concept_id 36660650 -> 3002179.
**Why:** `l-` is a blood differential; 3002179 is the concept of the same component and property in Blood that the other metamyelocyte pairs of the batch group use, and the batch's own LOINC guess for these rows.
**Expected -> Result:** l-metamye[%] MAPPED -> MAPPED / AGREE (matches); l-metamye[] MAPPED -> MAPPED / No value: fewer than 1000 values or 60 subjects (matches). Warning rows SpecimenMismatch removed (2). Validation step 4: no new ERROR or WARNING.
**Side effects:** none (reference changes only: none; 19 pairs checked in the concepts).
**Dashboard counts:** mapping_status ERROR 623 -> 621, MAPPED 11,579 -> 11,581 (155,080 records newly MAPPED); values AGREE 1,122 -> 1,123, Not mapped 201 -> 200.
**Decisions for you:** new concept_id 3002179 for l-metamye[%] and l-metamye[] (one decision: the plain concept, not 3000666 "by Manual count", following the siblings without `-m`).

### Ruled out
- Remap to 3000666 Metamyelocytes/Leukocytes in Blood by Manual count: only the `-m` (manual) codes of the group use it; `l-metamye` states no method. Not tested: a valid Blood concept, but no evidence for the method (would pass the same checks).
- Ignore warning SpecimenMismatch: there is a concept in Blood, and a stem cell product is not a specimen of an `L-` code.
- Remap to 44787071 Metamyelocytes.neutrophilic/Leukocytes in Blood by Manual count: narrower component and a method not stated.

### Left out / reported
- nothing.

**Dashboard (HEAD):** not built (step 7 skipped by the caller)
**Side by side:** not built (step 7 skipped by the caller)
**Next:** accept-fix S1 | reject
