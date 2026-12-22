# Batch Agent Mapping <100

`mapping_status` of `DATA/5_EvaluateHarmonisedData/evaluatedHarmonisedKantaAgregatedTable.tsv` after the
full batch run (`f7a1836`) was copied into `mapping.tsv` (`aa023ae`). A pair is one
`TEST_NAME[MEASUREMENT_UNIT]` row of the table; records are the sum of `n`.

| mapping_status | n pairs | % pairs | n records | % records |
|---|---:|---:|---:|---:|
| MAPPED | 11,581 | 40.2% | 271,938,660 | 96.8% |
| NOT-MAPPED | 16,335 | 56.8% | 2,599,269 | 0.9% |
| ERROR:MissingConversion | 60 | 0.2% | 204,104 | 0.1% |
| ERROR:PropertyUnitMismatch | 321 | 1.1% | 3,306,759 | 1.2% |
| ERROR:SharedProperty | 66 | 0.2% | 154,505 | 0.1% |
| ERROR:SpecimenMismatch | 174 | 0.6% | 805,989 | 0.3% |
| IGNORE | 238 | 0.8% | 1,950,345 | 0.7% |
| **Total** | 28,775 | 100.0% | 280,959,631 | 100.0% |

# Stability errors

The batch agent mapping (`Batch_AgentMapping`) was run twice on the pairs with over 100 records:

- **First iteration:** run 1 (`49c7646`, pairs over 500 records, `group_id` 1-136) and run 2 (`03c8489`, pairs
  over 100 records, `group_id` 1001-1161). Their concepts were copied into `mapping.tsv`.
- **Second iteration:** one full run from scratch (`f7a1836`, `group_id` 1-281) with a few improvements
  (`44c1926`). A pair with no unit keeps the LLM's answer when it is a panel, where before it took the concept
  of its `TEST_NAME` with a unit. The prompts also got three more panel signals. Its concepts replaced the
  first ones in `mapping.tsv` (`aa023ae`).

A **stability error** is a pair whose `concept_id` in `mapping.tsv` is different after the second iteration
(`aa023ae`) than after the first one (`aa023ae^`). Some changes are fixes the improvements made on purpose,
such as panel orders that were mapped to one of their analytes. The others are noise of the model, with a
different prompt and different neighbours in the call. Either way, one of the two answers is wrong, and the
pair needs a review.

They are found by joining `mapping.tsv` at the two commits on `TEST_NAME[UNIT]`: 1,599 of the 30,153 pairs of
`mapping.tsv` changed `concept_id`. The table below counts their 1,600 rows in the evaluated table. The kind of
change comes from comparing the old and the new concept in `DATA/3_Target/4_BuildTargetTable/targetTable.tsv`:
the first rule that applies, in the order of the table.

| Kind of change | Pairs | % pairs | Records | % records | Old concept from (run 1 / run 2 / before the batch) | New confidence (high / medium / low) | Largest |
|---|---:|---:|---:|---:|---|---|---|
| 0→X: newly mapped | 207 | 0.72% | 252,831 | 0.09% | 0 / 0 / 207 | 6 / 90 / 111 | `u-inf[]`, `-inabrsv[]`, `maksanfibroosijakirroosiriski[]` |
| X→0: lost its concept | 303 | 1.05% | 1,120,413 | 0.40% | 100 / 159 / 44 | no answer | `b-pvk+ne[]`, `pt-notto1[]`, `ts-padcolo[]` |
| X→Y: analyte to panel | 110 | 0.38% | 6,747,175 | 2.40% | 53 / 57 / 0 | 17 / 60 / 33 | `b-pvk+t[]`, `b-pvk[]`, `b-tvk[]` |
| X→Y: panel to analyte | 31 | 0.11% | 41,234 | 0.01% | 13 / 18 / 0 | 0 / 15 / 16 | `s-ebvab[]`, `kilpirauhasentutkimuspaketti[]`, `rr-pa[]` |
| X→Y: panel to another panel | 51 | 0.18% | 551,501 | 0.20% | 29 / 21 / 1 | 2 / 33 / 16 | `u-tutkesi[]`, `u-solu.[]`, `-ctgcnho[]` |
| X→Y: different analyte (`has_component`) | 444 | 1.54% | 1,622,311 | 0.58% | 159 / 280 / 5 | 46 / 280 / 118 | `p-tt[%]`, `ts-pad-1[]`, `ts-pad-3[]` |
| X→Y: different specimen (`has_system`) | 181 | 0.63% | 390,328 | 0.14% | 50 / 130 / 1 | 26 / 126 / 29 | `pu-baktvi1[]`, `10299[mmol/l]`, `oma-gluk[mmol/l]` |
| X→Y: different property (`has_property`) | 83 | 0.29% | 677,817 | 0.24% | 32 / 50 / 1 | 8 / 40 / 35 | `ab-o2-vol[%]`, `hdl/kol[%]`, `vb-hbo2[%]` |
| X→Y: different method (`has_method`) | 173 | 0.60% | 345,611 | 0.12% | 88 / 83 / 2 | 48 / 114 / 11 | `u-ominaispaino[]`, `s-kardab[]`, `u-kemseul,gluk[]` |
| X→Y: different scale (`has_scale_type`) | 3 | 0.01% | 4,608 | 0.00% | 3 / 0 / 0 | 0 / 3 / 0 | `ts-padmakr[]`, `pt-ekgkons[]`, `ts-pad-lau[]` |
| X→Y: different time aspect | 9 | 0.03% | 9,212 | 0.00% | 4 / 5 / 0 | 2 / 7 / 0 | `cu-vm[ml]`, `cu-tilav[ml]`, `virtsam.[ml]` |
| X→Y: other (same axes) | 5 | 0.02% | 1,983 | 0.00% | 1 / 4 / 0 | 0 / 1 / 4 | `pt-iho-r3[]`, `b1-vitentsyymiaktiivisuus[]`, `pt-iho-r1[]` |
| **Total** | **1,600** | **5.56%** | **11,765,024** | **4.19%** | 532 / 807 / 261 | | |

- % pairs and % records are of the whole evaluated table (28,775 pairs, 280,959,631 records).
- "Before the batch" means the pair had no `group_id` in the first iteration: its concept, or its `0`, did not
  come from runs 1 or 2.
- Same LOINC group: 91 of the specimen changes, 94 of the method changes and 6 of the time aspect changes keep
  the old and the new concept in the same LOINC group, so the harmonised values may not change.
- The panel rows (analyte to panel, panel to analyte, panel to another panel) are mostly the improvement of the
  second iteration. For example, `b-pvk+t[]` and `b-pvk[]` were mapped to one analyte of the blood count (RDW,
  Leukocytes) and now map to the CBC panel.

`mapping_status` of the changed pairs now:

| Kind of change | MAPPED | NOT-MAPPED | ERROR | IGNORE |
|---|---:|---:|---:|---:|
| 0→X: newly mapped | 190 | 0 | 13 | 4 |
| X→0: lost its concept | 0 | 292 | 0 | 11 |
| X→Y: analyte to panel | 106 | 0 | 1 | 3 |
| X→Y: panel to analyte | 28 | 0 | 3 | 0 |
| X→Y: panel to another panel | 50 | 0 | 0 | 1 |
| X→Y: different analyte | 377 | 0 | 32 | 35 |
| X→Y: different specimen | 156 | 0 | 22 | 3 |
| X→Y: different property | 70 | 0 | 13 | 0 |
| X→Y: different method | 158 | 0 | 14 | 1 |
| X→Y: different scale | 0 | 0 | 0 | 3 |
| X→Y: different time aspect | 6 | 0 | 3 | 0 |
| X→Y: other | 5 | 0 | 0 | 0 |
| **Total** | **1,146** | **292** | **101** | **61** |

## Resolving the stability errors

Each pair whose `concept_id` differs between the two iterations takes the concept of one of them, by the first rule
that applies:

1. the one with the higher batch `confidence` (high > medium > low > none; none is no concept, or a concept from
   before the batch);
2. with the same confidence, the one with no error (`MAPPED`);
3. with the same confidence and both in error, the error first in this order: `MissingConversion`,
   `PropertyUnitMismatch`, `SharedProperty` (any other status, such as `SpecimenMismatch`, `NOT-MAPPED` or `IGNORE`,
   comes after them);
4. otherwise, the second iteration.

The status of each option is its `mapping_status` in its own iteration (the evaluated table at `aa023ae^` and at
`e0bcf4c`). A pair that takes the first iteration gets back its `concept_id` and the batch columns of the first
iteration (`group_id`, `confidence`, `reason`, `alternative_mapping`); its `ignore_undecided` flag is kept.

Decision for the 1,598 pairs (`b-pvk+ne[]` was already fixed):

| Rule | First iteration: pairs (records) | Second iteration: pairs (records) |
|---|---:|---:|
| 1. Higher confidence | 412 (2,015,918) | 476 (2,392,792) |
| 2. Same confidence, no error | 26 (46,763) | 7 (31,726) |
| 2-3. Same confidence, the other one in an unlisted status | 39 (371,315) | 16 (37,062) |
| 3. Same confidence, order of the errors | 0 | 3 (3,951) |
| 4. Otherwise, the second iteration | – | 619 (6,563,775) |
| **Total** | **477 (2,433,996)** | **1,121 (9,029,306)** |

| Kind of change | First iteration | Second iteration |
|---|---:|---:|
| 0→X: newly mapped | 0 | 207 |
| X→0: lost its concept | 289 (gets it back) | 13 (stays not mapped) |
| X→Y: different concept | 188 | 901 |

Applied: 464 pairs take the first iteration. The 13 `IGNORE` pairs among the 477 are left as they are (`IGNORE` is
changed only by a person, by hand): `aika/ed.virt[h]`, `fish-dg[]`, `neuvola1[]`, `ts-padendo[]`, `ras.aika[]`,
`oma-hba1c[]`, `oma-ghb-a1c[]`, `oma-ghb-a1[]`, `ts-padgas2[]`, `pt-pef-vrk[]`,
`pt-yöpolygrafia,ambulatorinen,hyvinsuppeaunirekisteröintikotona[]`, `ihottumanäytteenhistologinentutkimus[]`,
`sk-ihottumanäytteenhistologinentutkimus[]`.

`mapping_status` of the evaluated table, before -> after (steps 4, 5 and 7 rerun, all exit 0):

| mapping_status | pairs before | pairs after | records before | records after |
|---|---:|---:|---:|---:|
| MAPPED | 11,582 | 11,890 | 272,240,382 | 273,233,734 |
| NOT-MAPPED | 16,334 | 16,052 | 2,297,547 | 1,621,995 |
| ERROR:MissingConversion | 60 | 50 | 204,104 | 193,948 |
| ERROR:PropertyUnitMismatch | 321 | 328 | 3,306,759 | 2,982,623 |
| ERROR:SharedProperty | 66 | 40 | 154,505 | 163,606 |
| ERROR:SpecimenMismatch | 174 | 177 | 805,989 | 813,380 |
| IGNORE | 238 | 238 | 1,950,345 | 1,950,345 |

- The 465 rows of the reverted pairs (2,365,124 records): NOT-MAPPED -> MAPPED 262; MAPPED -> MAPPED 136; ERROR ->
  MAPPED 37; NOT-MAPPED -> ERROR 20 (12 PropertyUnitMismatch, 8 SpecimenMismatch); MAPPED -> ERROR 2; still in error 8.
- Other pairs (side effects): 13 leave `SharedProperty` (their units agree again, e.g. `album[g/l]`, `cd4[]`); 2
  enter it, `s-hepyabg[]` and `s-hepyabg[u/ml]`.
- `harmonisation_values_status` of the MAPPED pairs: AGREE 1,123 -> 1,135; WARNING 145 -> 148; DISAGREE 9 -> 9.
- To review: `b-pvk[]` (1,119,310 records) is back on 3002385 Erythrocyte [DistWidth] in Red Blood Cells (first
  iteration, high). That high confidence came from copying the concept of `b-pvk[%]`, the behaviour `44c1926` fixed;
  the second iteration had the CBC panel.
