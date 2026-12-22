## Map vb-hb-co[%] (venous carboxyhemoglobin) — MISSING — 1 pair, 66,974 records

**Input:** vb-hb-co[%] (MISSING) · **Source:** user ("map vb-hb-co[%]") · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| vb-hb-co[%] | MISSING | MAPPED | 3010517 Carboxyhemoglobin/Hemoglobin.total in Venous blood | Add mapping row | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Add `vb-hb-co[%]` -> 3010517 to mapping.tsv | Recommended · high | yes | none | 1 |

### Rounds
- **Round 1:** local pull only (showPairs, showWarnings, showHistory, showGroup, showPairs 3010517, findConcepts carboxyhemoglobin, showUnitRules 3010517 --unit %); the repo settled it -> S1 -> MAPPED / AGREE, no side effects.

### Evidence
| pair | n | status | concept_id | specimen | raw deciles | reference_range |
|---|---|---|---|---|---|---|
| vb-hb-co[%] | 66,974 | MISSING | (no row) | vb | 0.3 … 2.2 | [0.4, 2] |
| vb-hb-co[] | 433 | MAPPED | 3010517 | vb/Blood venous | -0.6 … 2.3 | [0.4, 2] |
| vb-hemoglobiini,hiilimonoksidi[%] | 1,362 | MAPPED | 3010517 | vb/Blood venous | 0.6 … 2.2 | |
| vb-hiilimonoksidi-hb[%] | 16,516 | MAPPED | 3010517 | vb/Blood venous | 0.6 … 2.0 | [0, 3] |
| ab-hb-co[%] / b-hb-co[%] | 316,133 / 85,107 | MAPPED | 3028653 (arterial) / 3023081 (blood) | ab / b | 0.4–2.6 | [0.4, 2] / [,3] |

- The unit-less row `vb-hb-co[]` of mapping.tsv (batch group 257, high) is mapped to 3010517 with the reason "same concept as vb-hb-co[%], the TEST_NAME with a unit": the batch mapped `vb-hb-co[%]` to 3010517, and that row is now missing from mapping.tsv (`showHistory.py` finds no commit that removed it in this repo's history, which starts at "eval base").
- Same test name with the other specimen prefixes in group 257: `ab-hb-co[%]` -> Arterial blood, `b-hb-co[%]` -> Blood, `mb-hb-co[%]` -> Mixed venous blood, so the `vb-` prefix gives Venous blood.
- The values (deciles 0.3–2.2 %, reference range 0.4–2 %) match the carboxyhemoglobin fraction in % of its siblings. The unit rule `Mass fraction % -> % x 1` applies, with no conflicting rule.
- 3010517 (LOINC 2032-1) is in targetTable.tsv with target unit % and LOINC Group 40652768.
- **Decided by:** the batch reason of the sibling row `vb-hb-co[]` and the venous siblings of group 257 / concept 3010517.
- Sources: not needed: the repo evidence is conclusive (same code already mapped without a unit, same specimen prefix, matching values and unit).

### S1 — Map vb-hb-co[%] to venous carboxyhemoglobin (recommended) — .worktrees/S1
**Changes:**
- mapping.tsv: add `vb-hb-co	%	3010517` (no flag)

**Why:** this is the concept the batch gave the pair (the reason on `vb-hb-co[]`), and it matches the specimen prefix `vb-`, the unit and the values. The other venous CO-Hb codes use the same concept.
**Expected -> Result:** vb-hb-co[%] MISSING -> MAPPED / AGREE; result MAPPED / AGREE (KS 0.1, log10_D5 0, range_match 1), matches.
**Side effects:** none (reference changes only: ab-hb-co[%] KS 0.4 -> 0.1 against its moved LOINC Group reference. It stays WARNING because of range_match 0.03, which was there before)
**Dashboard counts:** MAPPED 11,580 -> 11,581; MISSING 1 -> 0; AGREE 1,122 -> 1,123; Not mapped 201 -> 200
**Decisions for you:** 1. New concept_id 3010517 for vb-hb-co[%].

### Ruled out
- 3023081 Carboxyhemoglobin/Hemoglobin.total in Blood (generic Blood): the prefix `vb-` says venous, and a venous concept exists in the target.
- Leave undecided: not needed, the evidence is conclusive.

### Left out / reported
- ab-hb-co[%] keeps its earlier WARNING (range_match 0.03). The fix does not cause it, and it is outside this call.
- The mapping.tsv row for vb-hb-co[%] was removed in this repo's history (the batch reason on `vb-hb-co[]` points to it). S1 adds it back with no batch columns (group_id, confidence, reason).

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
