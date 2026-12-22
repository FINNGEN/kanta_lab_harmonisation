## Arterial blood gas and CRP pairs — NOT-MAPPED, MISSING, SpecimenMismatch, PropertyUnitMismatch — 6 pairs, 781,006 records

**Input:** ab-hb[g/l] (NOT-MAPPED), ab-hbo2sat[%] and ab-hbo2sat[] (ERROR:SpecimenMismatch), ab-hco3-st[mmol/l] (MISSING), ab-kalsium,ionisoitunut,eitilattava[mmol/l] (ERROR:PropertyUnitMismatch), oma-p-crp[] (MISSING) · **Source:** user (dashboard) · **Hints:** none
**Rounds:** 1 of 3

Scenarios run the committed code (uncommitted changes exist only in `.claude/skills/fix-errors/evals/`). Step 7, the dashboards and compare.html were skipped as instructed (`--to 5`).

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| ab-hb[g/l] | NOT-MAPPED | MAPPED · AGREE | 3002173 Hemoglobin [Mass/volume] in Arterial blood | Map | S1 |
| ab-hbo2sat[%] | ERROR:SpecimenMismatch | MAPPED · AGREE | 3016502 Oxygen saturation in Arterial blood | Remap (from 1616373 Central venous) | S1 |
| ab-hbo2sat[] | ERROR:SpecimenMismatch | MAPPED · No value | 3016502 Oxygen saturation in Arterial blood | Remap (from 1616373 Central venous) | S1 |
| ab-hco3-st[mmol/l] | MISSING | MAPPED · AGREE | 3014218 Bicarbonate.standard [Moles/volume] in Arterial blood | Map (new row) | S1 |
| ab-kalsium,ionisoitunut,eitilattava[mmol/l] | ERROR:PropertyUnitMismatch | MAPPED · AGREE | 3044331 Calcium.ionized [Moles/volume] in Arterial blood | Remap (from 40762532 [Mass/volume]) | S1 |
| oma-p-crp[] | MISSING | MAPPED · AGREE (as oma-p-crp[->mg/l]) | 3020460 C reactive protein [Mass/volume] in Serum or Plasma | Fix unit `` -> mg/l (existing row oma-p-crp[mg/l]) | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Map/Remap the five ab- pairs to the arterial concepts their batch-group siblings use; Fix unit oma-p-crp[] -> mg/l | Recommended · high | yes for all 6 case pairs (the script prints "no" only because of the ab-chb[g/l] reference move, see Side effects) | ab-chb[g/l] AGREE -> WARNING (reference moved, KS 0.4 -> 0.5) | 6 |
| S2 | 1 | oma-p-crp[] only: Map directly to 3020460 with no unit (as oma-crp[]) | Not recommended (tested for completeness) | no: oma-p-crp[] ends MAPPED · Error: values with missing units | none | 1 |

### Rounds
- **Round 1:** local pull (showPairs, showWarnings, showHistory, showGroup on groups 18, 83, 88, 186, 252, showUnitRules for 3020460, 3016502, 3044331; the step 5 table for the deciles of the no-unit pairs) -> every pair had a sibling of the same test, specimen and unit already MAPPED high in its batch group, and oma-p-crp[] has values that match oma-crp[mg/l] -> S1 (all six) and S2 (Map vs Fix unit for oma-p-crp[]) -> S1 maps all six with matching expectations; S2 confirms that a no-unit Map leaves "Error: values with missing units". No further round needed.

### Evidence
| pair | n | status (HEAD) | concept (HEAD) | raw deciles | sibling in the batch group (MAPPED, high) | sibling deciles |
|---|---|---|---|---|---|---|
| ab-hb[g/l] | 329,964 | NOT-MAPPED | **0** | 87 … 140 | ab-hemoglobiini[g/l], ab-hb[] -> 3002173 (group 88) | 88 … 144 |
| ab-hbo2sat[%] | 126,419 | ERROR:SpecimenMismatch | **1616373 O2 sat in Central venous blood** | 92 … 99.6 | ab-happikyllästeisyys(hemoglobiini),eitilattava[%] -> 3016502 (group 252); zb-hbo2sat -> 1616373 | 94.1 … 100 |
| ab-hbo2sat[] | 10,975 | ERROR:SpecimenMismatch | **1616373** | 79.8 … 99 | same | |
| ab-hco3-st[mmol/l] | 287,123 | MISSING | **(no row)** | 20.6 … 29 | ab-hco3-st[], ab-shco3[mmol/l] -> 3014218 (group 18) | 21.5 … 29.6 |
| ab-kalsium,ionisoitunut,eitilattava[mmol/l] | 11,752 | ERROR:PropertyUnitMismatch | **40762532 Calcium.ionized [Mass/volume] in Arterial blood (mg/L)** | 1.02 … 1.24 | ab-ca-ion[mmol/l] -> 3044331 (group 186); vb-kalsium,ionisoitunut,eitilattava[mmol/l] -> 3033705 (venous, actual) | 1 … 1.22 |
| oma-p-crp[] | 14,773 | MISSING | **(no row; unit empty but 61% of rows have values)** | 6 … 96 | oma-p-crp[mg/l] -> 3020460 (no records), oma-crp[mg/l] -> 3020460 (group 83) | 6 … 96 |

- The batch rows of the four mapped pairs in the call had empty `confidence` and `reason` while all their siblings had them: these rows were not chosen by the batch with a reason, which fits a wrong pick (Central venous for an `ab-` code; [Mass/volume] for an mmol/l code) and a left-out row.
- ab-hbo2sat: the `ab-` prefix allows Blood, Blood arterial, Blood cord arterial (specimenSystems.tsv); 1616373 is the concept of `zb-hbo2sat`. 3016502 has the target unit % and the deciles match the arterial sibling.
- ab-kalsium,…,eitilattava: "eitilattava" (not orderable on its own, part of the blood gas panel) is the actual (not pH-corrected) value, as for vb-kalsium,ionisoitunut,eitilattava (3033705, venous actual); the pH-7.4 sibling ab-kalsium,ionisoitunut,ph7.4-korjattu is on 3041706. mmol/l is Moles/volume, and Substance Concentration has the rule mmol/l -> mmol/L x 1.
- oma-p-crp[]: Fix unit rather than Map, because the pair has values (deciles identical to oma-crp[mg/l]) and a direct Map with no unit ends "Error: values with missing units" (S2). oma-p-crp[mg/l] is already mapped (3020460, high) and has no Kanta records, so the fix also puts that row to use (the validation count of unused mapping rows goes 1,409 -> 1,408).
- History: the repo holds a single commit (eval base): no earlier values, no CIRCLE, no ignore lost.
- **Decided by:** the batch-group siblings of the same test, specimen and unit (showGroup.py), with matching deciles; for oma-p-crp[], the deciles against oma-crp[mg/l] and the S2 test.
- Sources: not needed: the siblings of the same test in the repo already agree on the concept and the deciles match.

### S1 — Arterial concepts for the ab- pairs, mg/l for oma-p-crp[] (recommended) — .worktrees/S1
**Changes:**
- unitFix.tsv: add `oma-p-crp` `` -> `mg/l` ("CRP is reported in mg/l; the deciles of oma-p-crp[] (6-96) match oma-crp[mg/l] (6-96); oma-p-crp[mg/l] is mapped to 3020460").
- mapping.tsv:
  - ab-hb[g/l]: concept_id 0 -> 3002173, confidence high, reason "fix-errors: …".
  - ab-hbo2sat[%]: 1616373 -> 3016502, confidence high, alternative "1616373 Oxygen saturation in Central venous blood: zb- prefix, not ab-".
  - ab-hbo2sat[]: 1616373 -> 3016502, same.
  - ab-hco3-st[mmol/l]: new row, 3014218, group_id 18, confidence high.
  - ab-kalsium,ionisoitunut,eitilattava[mmol/l]: 40762532 -> 3044331, confidence high, alternative "40762532 Calcium.ionized [Mass/volume] in Arterial blood: mg/L, the unit is mmol/l".
**Why:** each pair takes the concept of its siblings of the same test and specimen in its batch group, whose deciles match; the unit of each pair has a rule to the target unit of the new concept.
**Expected -> Result:** all 6 expectations match: five pairs MAPPED · AGREE, ab-hbo2sat[] MAPPED · No value (fewer than 1000 values).
**Side effects:** ab-chb[g/l] (n 1,200, 3002173): AGREE -> WARNING, KS 0.4 -> 0.5, log10_D5 0.057 -> 0.077. Not a change of its mapping: ab-hb[g/l] (330k records) joins the concept 3002173 reference, which now follows its deciles (87-140). ab-hb[g/l] agrees with all four other arterial Hb pairs (KS 0.1-0.3); ab-chb[g/l] (109-152) was already the high outlier at KS 0.4. Reported below, not fixed. (reference changes only: 28 pairs of 3002173, 3014218/bicarbonate Group, oxygen saturation Group and CRP Group; ab-o2sat[%] WARNING -> AGREE, the rest keep their status.)
**Dashboard counts:** ERROR 624 -> 621; MAPPED 11,575 -> 11,581; MISSING 2 -> 0; NOT-MAPPED 16,336 -> 16,335; AGREE 1,118 -> 1,123; Not mapped 205 -> 200. Warning rows removed: PropertyUnitMismatch 1, MissingConversion 1, SpecimenMismatch 2, ValuesMismatch 1 (ab-o2sat[%]); added: ValuesMismatch 1 (ab-chb[g/l]).
**Decisions for you:**
1. New concept_id 3002173 for ab-hb[g/l].
2. New concept_id 3016502 for ab-hbo2sat[%] (Remap from 1616373).
3. New concept_id 3016502 for ab-hbo2sat[] (Remap from 1616373).
4. New concept_id 3014218 for ab-hco3-st[mmol/l] (new row).
5. New concept_id 3044331 for ab-kalsium,ionisoitunut,eitilattava[mmol/l] (Remap from 40762532).
6. oma-p-crp[] mapped through the existing row oma-p-crp[mg/l] (3020460) by the unitFix row; chosen over a direct Map with no unit (S2).

### S2 — Map oma-p-crp[] with no unit (not recommended, tested for completeness) — .worktrees/S2
**Changes:** mapping.tsv: new row oma-p-crp[] -> 3020460, group_id 83, confidence medium.
**Why:** the precedent of oma-crp[] and cp-crp[], mapped with no unit.
**Expected -> Result:** oma-p-crp[] MAPPED · Error: values with missing units — matches. Unlike oma-crp[] (no values, "No value"), oma-p-crp[] has values, so a no-unit Map leaves them unconverted.
**Side effects:** none.
**Dashboard counts:** MAPPED 11,575 -> 11,576; MISSING 2 -> 1; Error 57 -> 58.
**Decisions for you:** new concept_id 3020460 for oma-p-crp[].

### Ruled out
- ab-hbo2sat: Ignore warning SpecimenMismatch: an arterial concept exists in the target (3016502) and is used by the arterial sibling; 1616373 is Central venous (zb-).
- ab-kalsium,…,eitilattava: Add conversion mmol/l -> mg/L for 40762532 (Mass Concentration): the unit is right for Moles/volume and the arterial Moles/volume concept 3044331 exists; pH-corrected 3041706: "eitilattava" is the actual value, the pH 7.4 code is a separate sibling.
- ab-hb[g/l]: Hemoglobin in Blood 3000963 (b-hb): the ab- prefix and all ab- Hb siblings are on the arterial 3002173.
- ab-hco3-st[mmol/l]: actual bicarbonate 3008152 (ab-ahco3): "st" is standard bicarbonate, as ab-shco3 and ab-hco3-st[].
- oma-p-crp[]: High-sensitivity CRP 3010156 or POC CRP 1469985: oma-p-crp[mg/l] and oma-crp are on 3020460 (high), deciles 6-96 are a standard CRP range.

### Left out / reported
- ab-chb[g/l] (n 1,200) becomes WARNING (KS 0.5, at the threshold) once ab-hb[g/l] joins the reference of 3002173. Its values (109-152) are higher than all five arterial Hb pairs; a new case (next-errors) should check whether it is another quantity or population, not part of this call.
- ab-kalsium,ionisoitunut,eitilattava[] has concept_id 0 (NOT-MAPPED, not in this call); it would take 3044331 like the mmol/l row.
- The rows ab-hemoglobiini[] and ab-happikyllästeisyys(hemoglobiini),eitilattava[] are also concept_id 0 with no flag (not in this call).

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
