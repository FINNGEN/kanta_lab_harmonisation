## Venous blood-gas total hemoglobin mapped to arterial — ERROR:SpecimenMismatch — 1 pair, 18,294 records

**Input:** vb-kokonaishemoglobiini,verikaasuanalysaattorista[g/l] (ERROR:SpecimenMismatch) · **Source:** user · **Hints:** none
**Rounds:** 1 of max_rounds

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| vb-kokonaishemoglobiini,verikaasuanalysaattorista[g/l] | ERROR:SpecimenMismatch | MAPPED / AGREE | 3004119 Hemoglobin [Mass/volume] in Venous blood | Remap | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Remap 3002173 (Arterial blood) -> 3004119 (Venous blood) | Recommended · high | yes | none | 1 |

### Rounds
- **Round 1:** local pull (showPairs, showWarnings, showHistory), then showGroup.py (group 233) and findConcepts.py hemoglobin --property "Mass Concentration", showPairs.py 3004119, the `vb` rows of specimenSystems.tsv -> S1 (Remap to 3004119) -> MAPPED / AGREE, no side effects.

### Evidence
| pair | n | concept_id | specimen (prefix/has_system) | batch confidence | batch reason (specimen part) | loinc_name_guess | raw deciles |
|---|---|---|---|---|---|---|---|
| vb-kokonaishemoglobiini,verikaasuanalysaattorista[g/l] | 18294 | **3002173 Arterial blood** | vb / **Blood arterial (MISMATCH)** | **high** | **"in Arterial blood bcs prefix ab- (Arterial blood)"** | Hemoglobin [Mass/volume] in Venous blood | 95 … 157 |
| ab-kokonaishemoglobiini,verikaasuanalysaattorista[g/l] (group 233 sibling) | 4918 | 3002173 Arterial blood | ab / Blood arterial (OK) | high | prefix ab- | … in Arterial blood | |
| vb-hb[g/l] | 65623 | 3004119 Venous blood | vb / Blood venous (OK) | high | prefix vb- | | 89 … 152 |
| vb-thb[g/l] | 31094 | 3004119 Venous blood | vb / Blood venous (OK) | high | prefix vb | | 96 … 156 |

- The batch picked the arterial concept with `high` confidence, but its reason cites the prefix `ab-`, which this code does not have: it was copied from the `ab-` sibling of the same group 233. The batch's own `loinc_name_guess` for this pair is "… in Venous blood", so the guess and the pick contradict each other. The high confidence was wrong.
- `vb` in `specimenSystems.tsv` is venous blood (Blood, Blood venous, Blood mixed venous, Blood central venous). Arterial is not one of them, so the warning is real and not a LOINC convention: Ignore warning does not apply.
- Every other `vb-` hemoglobin g/l pair (vb-hb, vb-thb, vb-hemoglobiini, vb-hb-vt, vb-hemoglobiini(totaali),laskimoveri) is on 3004119, at high confidence. The deciles (95–157 g/l) and reference ranges (AF[117,155], AM[134,167]) match theirs.
- No history: the row has had only this value (no CIRCLE).
- **Decided by:** the `vb` prefix in specimenSystems.tsv, plus the vb- hemoglobin siblings on 3004119 with matching deciles.
- Sources: not needed. The specimen is written in the prefix, and the repo siblings of the same test agree on the concept, with matching deciles and ranges.

### S1 — Remap to Hemoglobin [Mass/volume] in Venous blood (recommended) — .worktrees/S1
**Changes:** mapping.tsv `vb-kokonaishemoglobiini,verikaasuanalysaattorista[g/l]`: concept_id 3002173 -> 3004119; confidence high; reason "fix-errors: prefix vb- is venous blood (specimenSystems.tsv); the vb- hemoglobin g/l pairs (vb-hb, vb-thb, vb-hemoglobiini) are on 3004119; the batch reason cited prefix ab- by mistake"; alternative_mapping "3002173 Hemoglobin [Mass/volume] in Arterial blood: the ab- sibling, not this vb- code"; group_id 233 kept.
**Why:** the prefix vb- is venous blood, and the same test in venous blood is on 3004119 throughout the repo.
**Expected -> Result:** MAPPED / AGREE -> MAPPED / AGREE (matches). KS 0.2, log10_D5 0.046, range_match 1 against the 3004119 pairs.
**Side effects:** none. Reference changes only: hemoglobiini(totaali),laskimoveri[g/l] stays AGREE, with KS 0.2 -> 0.1 and log10_D5 0.046 -> 0.003. The SpecimenMismatch warning row of the pair is removed. Step 4 validation shows no new ERROR or WARNING.
**Dashboard counts:** mapping_status ERROR 622 -> 621, MAPPED 11,580 -> 11,581; values AGREE 1,122 -> 1,123 (+18,294 records MAPPED)
**Decisions for you:** 1. New concept_id 3004119 for vb-kokonaishemoglobiini,verikaasuanalysaattorista[g/l], replacing 3002173.

### Ruled out
- Ignore warning SpecimenMismatch: arterial is not a system of `vb`, and a venous concept exists in the target with many pairs on it.
- Remap to 3000963 Hemoglobin [Mass/volume] in Blood (plain Blood is also allowed for vb): it fits, but it is less specific than the prefix, and the vb- siblings use 3004119.
- Mixed or central venous, by Oximetry or by calculation (e.g. 1091321): nothing in the code names those. "verikaasuanalysaattorista" (from a blood-gas analyser) is the instrument, and no vb- hemoglobin from a blood-gas analyser is mapped to a method concept.

### Left out / reported
- vb-kokonaishemoglobiini,verikaasuanalysaattorista[] (empty unit) is NOT-MAPPED (concept_id 0). It is outside this call. Once S1 is accepted, mapping it to 3004119 like the other `[]` vb- hemoglobin pairs is the likely next fix.
- Group 233 of the batch mixes unrelated codes (metanephrines, renin, amphetamines, genetics, blood gas). The wrong specimen was copied from the ab- sibling in that group. Other pairs of the group with a high-confidence reason that names a prefix the code does not have may hide the same error; u-kivi[] and u-kivianalyysi[] are also SpecimenMismatch.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
