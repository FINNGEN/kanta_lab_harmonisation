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

## Status after the stability errors

`mapping_status` of the evaluated table after resolving the stability errors (`72cade0`):

| mapping_status | n pairs | % pairs | n records | % records |
|---|---:|---:|---:|---:|
| MAPPED | 11,890 | 41.3% | 273,233,734 | 97.3% |
| NOT-MAPPED | 16,052 | 55.8% | 1,621,995 | 0.6% |
| ERROR:MissingConversion | 50 | 0.2% | 193,948 | 0.1% |
| ERROR:PropertyUnitMismatch | 328 | 1.1% | 2,982,623 | 1.1% |
| ERROR:SharedProperty | 40 | 0.1% | 163,606 | 0.1% |
| ERROR:SpecimenMismatch | 177 | 0.6% | 813,380 | 0.3% |
| IGNORE | 238 | 0.8% | 1,950,345 | 0.7% |
| **Total** | 28,775 | 100.0% | 280,959,631 | 100.0% |

# Manual mapping differences

Before the batch agent mapping, `mapping.tsv` was made by hand: it is the one in the `master` branch (7,760 pairs,
607 of them with `concept_id` `0`, 241 `IGNORE`). The current mapping (`72cade0`) is compared to it by joining the two
`mapping.tsv` on `TEST_NAME[UNIT]`, for the 28,775 pairs of the current evaluated table. The kind of difference is
the first rule that applies, in the order of the table, with the same comparison of the two concepts in
`targetTable.tsv` as for the stability errors. "Same LOINC group" comes before the other X→Y rules: the two concepts
share a `group_concept_id`, so the harmonised values may not change.

| Kind group | Kind of difference | Pairs | % pairs | Records | % records | Current batch confidence (high / medium / low) | Largest |
|---|---|---:|---:|---:|---:|---|---|
| IGNORE | by hand (still `IGNORE`) | 238 | 0.83% | 1,950,345 | 0.69% | 40 / 103 / 15 | `ekg-12[]`, `ekg-atk[]`, `ottotapa[]` |
| Same | same concept | 4,591 | 15.95% | 230,757,043 | 82.13% | 2,371 / 649 / 37 | `b-hb[g/l]`, `e-mch[pg]`, `e-mcv[fl]` |
| Same | both not mapped | 106 | 0.37% | 4,261 | 0.00% | 0 / 0 / 1 | `s-enaab[ratio]`, `b-diffi[%]`, `sy-diffi[%]` |
| Not in the hand mapping | mapped now | 6,456 | 22.44% | 7,638,842 | 2.72% | 2,752 / 2,897 / 807 | `b-perusverenkuva+trombosyytit[]`, `u-ctgcnho[]`, `b-perusverenkuva[]` |
| Not in the hand mapping | not mapped now | 15,937 | 55.38% | 1,530,169 | 0.54% | 3 / 21 / 9 | `b-bio-0[]`, `b-perusverenkuva,trombosyytitjaneutrofiilit[]`, `otettujenpurkkien/putkienlkm[u]` |
| 0→X | mapped now, not by hand | 156 | 0.54% | 831,365 | 0.30% | 108 / 40 / 8 | `pt-glomerulussuodosnopeus,estimoitu,ckd-epi-kaava[ml/min/173m2]`, `glomerulussuodosnopeus,estimoitu,ckd-epi-kaava[ml/min/173m2]`, `pt-glomerulussuodosnopeus,estimoitu,ckd-epi-kaava(pt-gfre-3osatutkimus)[ml/min/173m2]` |
| X→0 | mapped by hand, not now | 9 | 0.03% | 87,565 | 0.03% | 2 / 6 / 1 | `ts-padcolo[]`, `s-myosab[]`, `-borrnho[]` |
| X→Y | same LOINC group | 347 | 1.21% | 12,773,107 | 4.55% | 183 / 111 / 5 | `pt-gfre[ml/min/173m2]`, `b-neut[e9/l]`, `u-nitr-o[]` |
| X→Y | analyte to panel | 42 | 0.15% | 342,442 | 0.12% | 12 / 26 / 4 | `pt-ekg,12kytkentäälevossa[]`, `u-huum-o[]`, `b-pvk+tmd[]` |
| X→Y | panel to analyte | 16 | 0.06% | 1,760,067 | 0.63% | 4 / 10 / 2 | `b-pvk[]`, `b-xkoe[]`, `s-hivagab[]` |
| X→Y | panel to another panel | 24 | 0.08% | 2,798,427 | 1.00% | 6 / 14 / 4 | `u-solut[]`, `b-tvk[]`, `b-pvk+tkd[]` |
| X→Y | different analyte (`has_component`) | 426 | 1.48% | 7,113,862 | 2.53% | 207 / 155 / 26 | `b-erybla[e9/l]`, `b-erblast[e9/l]`, `u-leuk-o[]` |
| X→Y | different specimen (`has_system`) | 164 | 0.57% | 4,684,148 | 1.67% | 89 / 44 / 7 | `p-tt-inr[inr]`, `p-inr[inr]`, `-cv19nho[]` |
| X→Y | different property (`has_property`) | 120 | 0.42% | 5,024,953 | 1.79% | 60 / 38 / 22 | `b-hba1c[mmol/mol]`, `u-baktvi[]`, `ab-hbo2[%]` |
| X→Y | different method (`has_method`) | 142 | 0.49% | 3,654,667 | 1.30% | 99 / 25 / 3 | `b-la[mm/h]`, `l-neut(a)[%]`, `l-lymf(a)[%]` |
| X→Y | other (same axes) | 1 | 0.00% | 8,368 | 0.00% | 0 / 1 / 0 | `p-trombot[]` |
| **Total** | | **28,775** | **100.00%** | **280,959,631** | **100.00%** | | |

- % pairs and % records are of the whole evaluated table.
- Current batch confidence is the `confidence` of the current `mapping.tsv`; a pair with none got its concept, or
  its `0`, before the batch.
- The 238 `IGNORE` pairs are the same in both mappings. 147 of them had `concept_id` `0` by hand and have a concept
  now; the flag keeps them out either way.
- The X→Y rows, the pairs both mappings map to a different concept, are 1,282 pairs and 38,160,041 records (13.58%);
  935 pairs and 25,386,934 records (9.04%) without the same LOINC group. The same LOINC group pairs would otherwise be
  165 specimen, 177 method and 5 time aspect changes.
- 1,408 pairs of the hand mapping are not in the current evaluated table (their `TEST_NAME[UNIT]` is not in the
  data, or `unitFix.tsv` gives it another unit), so they are not compared.

The largest pairs of each X→Y kind (the ones in the Largest column), with the concept of the hand mapping
(`master`) and of the current batch mapping:

| Kind of difference | Pair | Records | Manual mapping | Batch mapping |
|---|---|---:|---|---|
| same LOINC group | `pt-gfre[ml/min/173m2]` | 2,844,821 | 40764999 Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | 40771922 Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by based on 1.73 sq M |
| same LOINC group | `b-neut[e9/l]` | 2,638,717 | 3013650 Neutrophils [#/volume] in Blood by Automated count | 3017732 Neutrophils [#/volume] in Blood |
| same LOINC group | `u-nitr-o[]` | 711,532 | 3021601 Nitrite [Presence] in Urine by Test strip | 3042812 Nitrite [Presence] in Urine |
| analyte to panel | `pt-ekg,12kytkentäälevossa[]` | 91,606 | 3013512 EKG study | 3044889 12 lead EKG panel |
| analyte to panel | `u-huum-o[]` | 38,099 | 3011288 Drugs identified in Urine by Screen method Nominal | 42870589 Drugs of abuse panel - Urine by Screen method |
| analyte to panel | `b-pvk+tmd[]` | 32,630 | 3007461 Platelets [#/volume] in Blood | 40760140 CBC W Auto Differential panel - Blood |
| panel to analyte | `b-pvk[]` | 1,119,310 | 40761511 CBC panel - Blood by Automated count | 3002385 Erythrocyte [DistWidth] in Red Blood Cells |
| panel to analyte | `b-xkoe[]` | 379,116 | 3044640 Blood type and Crossmatch panel - Blood | 3004592 Major crossmatch [Interpretation] |
| panel to analyte | `s-hivagab[]` | 225,882 | 46235355 HIV 1 and 2 tests - Meaningful Use set | 1091714 HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma |
| panel to another panel | `u-solut[]` | 603,516 | 3029287 Urinalysis microscopic panel [#/volume] - Urine by Automated count | 3022113 Urinalysis microscopic panel - Urine sediment |
| panel to another panel | `b-tvk[]` | 495,921 | 40760892 CBC W Ordered Manual Differential panel - Blood | 42870592 CBC W Differential panel, method unspecified - Blood |
| panel to another panel | `b-pvk+tkd[]` | 348,491 | 40758558 Short blood count panel - Blood | 40760140 CBC W Auto Differential panel - Blood |
| different analyte (`has_component`) | `b-erybla[e9/l]` | 1,256,425 | 3021589 Normoblasts [#/volume] in Blood | 3001490 Nucleated erythrocytes [#/volume] in Blood |
| different analyte (`has_component`) | `b-erblast[e9/l]` | 677,775 | 3021589 Normoblasts [#/volume] in Blood | 3001490 Nucleated erythrocytes [#/volume] in Blood |
| different analyte (`has_component`) | `u-leuk-o[]` | 627,136 | 40763086 Leukocyte esterase [Presence] in Urine by Automated test strip | 3045414 Leukocytes [Presence] in Urine |
| different specimen (`has_system`) | `p-tt-inr[inr]` | 1,436,496 | 3032080 INR in Blood by Coagulation assay | 3022217 INR in Platelet poor plasma by Coagulation assay |
| different specimen (`has_system`) | `p-inr[inr]` | 1,170,946 | 3032080 INR in Blood by Coagulation assay | 3022217 INR in Platelet poor plasma by Coagulation assay |
| different specimen (`has_system`) | `-cv19nho[]` | 900,997 | 706163 SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | 706170 SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| different property (`has_property`) | `b-hba1c[mmol/mol]` | 2,160,569 | 3004410 Hemoglobin A1c/Hemoglobin.total in Blood | 40762352 Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| different property (`has_property`) | `u-baktvi[]` | 1,406,212 | 3031040 Bacteria [#/volume] in Urine by Automated count | 3026008 Bacteria identified in Urine by Culture |
| different property (`has_property`) | `ab-hbo2[%]` | 323,634 | 3014007 Fractional oxyhemoglobin in Arterial blood | 42869594 Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood |
| different method (`has_method`) | `b-la[mm/h]` | 1,479,880 | 3013707 Erythrocyte sedimentation rate [Velocity] in Red Blood Cells by Westergren method | 3015183 Erythrocyte sedimentation rate [Velocity] in Red Blood Cells |
| different method (`has_method`) | `l-neut(a)[%]` | 681,298 | 3018010 Neutrophils/Leukocytes in Blood | 3008342 Neutrophils/Leukocytes in Blood by Automated count |
| different method (`has_method`) | `l-lymf(a)[%]` | 681,212 | 3002030 Lymphocytes/Leukocytes in Blood | 3037511 Lymphocytes/Leukocytes in Blood by Automated count |
| other (same axes) | `p-trombot[]` | 8,368 | 4195642 Thrombophilia screening test | 4106876 Coagulation panel for thrombosis |

`mapping_status` of the pairs now:

| Kind group | Kind of difference | MAPPED | NOT-MAPPED | ERROR | IGNORE |
|---|---|---:|---:|---:|---:|
| IGNORE | by hand | 0 | 0 | 0 | 238 |
| Same | same concept | 4,516 | 0 | 75 | 0 |
| Same | both not mapped | 0 | 106 | 0 | 0 |
| Not in the hand mapping | mapped now | 6,106 | 0 | 350 | 0 |
| Not in the hand mapping | not mapped now | 0 | 15,937 | 0 | 0 |
| 0→X | mapped now, not by hand | 92 | 0 | 64 | 0 |
| X→0 | mapped by hand, not now | 0 | 9 | 0 | 0 |
| X→Y | same LOINC group | 329 | 0 | 18 | 0 |
| X→Y | analyte to panel | 42 | 0 | 0 | 0 |
| X→Y | panel to analyte | 14 | 0 | 2 | 0 |
| X→Y | panel to another panel | 24 | 0 | 0 | 0 |
| X→Y | different analyte | 393 | 0 | 33 | 0 |
| X→Y | different specimen | 147 | 0 | 17 | 0 |
| X→Y | different property | 89 | 0 | 31 | 0 |
| X→Y | different method | 137 | 0 | 5 | 0 |
| X→Y | other | 1 | 0 | 0 | 0 |
| **Total** | | **11,890** | **16,052** | **595** | **238** |

## Reviewing the differences

The X→Y pairs are reviewed by hand, largest first, on a web page that shows for each pair the hand concept
(`master`) and the batch concept, how they differ (the LOINC axes, manual → batch), the status of each option
(`mapping_status / harmonisation_values_status`: the manual one from the evaluated table of `master`, the batch one
from the current one), links to the pair in both dashboards, and a first guess. The reviewer picks one option per
pair. The first round is the top 100 pairs by records.

![Manual vs Batch Picks review page](manualVsBatchPicks.png)

Some doubts come back for many pairs, so they are decided once for every pair they apply to:

### HbA1c in mmol/mol: manual (`aa46947`)

The batch mapping gave the IFCC results (mmol/mol) 40762352 Hemoglobin A1c/Hemoglobin.total in Blood by IFCC
protocol (Substance Fraction). In `targetTable.tsv` that concept has no LOINC group and its harmonised unit is `%`,
so its mmol/mol pairs were in `ERROR:PropertyUnitMismatch`. The hand mapping gave them 3004410 Hemoglobin
A1c/Hemoglobin.total in Blood (Mass fraction, `%`), with the conversion of `unitHarmonisation.tsv`
`3004410 mmol/mol -> % (X+23.50)/10.93`. That is the NGSP master equation, NGSP % = 0.09148 × IFCC + 2.152
([ngsp.org](https://ngsp.org/ifccngsp.asp)): 53 mmol/mol gives 7.0 %.

- Decided: all HbA1c on 3004410, so the IFCC and the NGSP results are in one LOINC group (1621295), in %.
- Applied: the 59 rows of `mapping.tsv` on 40762352 now map to 3004410 (the batch columns are unchanged); logged in
  `TestCodeUnitChanges.tsv` with the source "Manual mapping differences".
- Result: 37 pairs `ERROR:PropertyUnitMismatch` -> `MAPPED` (2,340,896 records) and 20 `MAPPED` pairs change concept
  (168,776 records). `b-hba1c[mmol/mol]` (deciles 5.17-7.64 %) AGREE with `b-ghb-a1c[%]` (5.2-8.1 %).
- Left: `b-hba1c[mmol]`, `oma-hba1c[mmol]`, `b-hba1c[mmol/ml]` and `b-hba1c[mmol/l]` (2,224 records) stay in
  `ERROR:PropertyUnitMismatch`: their unit is written wrongly in the source.

### By test strip or not, by automated count or not: batch

On one side the method is a test strip (`Test strip`, `Test strip automated`) or an automated count (`Automated
count`, `Automated`), on the other there is none. For example `u-gluk-o[]` Glucose [Presence] in Urine by Test strip
(manual) or Glucose [Presence] in Urine (batch), and `l-neut(a)[%]` Neutrophils/Leukocytes in Blood (manual) or ...
by Automated count (batch). The other axes may differ too, as they often come with the method: `u-leuk-o[]`
Leukocyte esterase [Presence] in Urine by Automated test strip (manual) or Leukocytes [Presence] in Urine (batch),
`u-solut[]` Urinalysis microscopic panel [#/volume] - Urine by Automated count (manual) or Urinalysis microscopic
panel - Urine sediment (batch).

- Decided: keep the batch concept. The batch mapping writes a method only when the test name states it (e.g. `(a)`,
  automated), and the method does not change the value.
- Applies to 145 pairs (10,873,539 records): 55 test strip (5,466,510 records) and 90 automated count (5,407,029
  records), 18 of them differing in another axis too; 26 in the top 100. Nothing changes in `mapping.tsv`.
- Not included: a panel that changes for another panel or for an analyte, where the question is which panel, not
  the method (e.g. `b-pvk[]` CBC panel - Blood by Automated count or RDW, `b-pvk+ne[]` Short blood count panel or CBC
  panel by Automated count); they stay in the review.

### One option in `ERROR:SpecimenMismatch`: the one with no error (`b2a88b4`)

When one of the two concepts is in `ERROR:SpecimenMismatch` (its specimen does not fit the prefix of the
`TEST_NAME`, `specimenSystems.tsv`), the pair takes the other one; when both are in error, the batch one. The status
of the manual option is the one in the evaluated table of `master`, of the batch option the current one.

- Hand concept, the batch one in `SpecimenMismatch` and the hand one `MAPPED`: 17 pairs. E.g. `ap-na`, `vp-na`,
  `cp-na`, `ap-cl` -> Sodium / Chloride in Serum or Plasma (the batch had arterial, venous or capillary blood);
  `ap-gluk` -> Glucose in Serum or Plasma; `cp-crp-lb` -> CRP in Serum or Plasma; `b-xkoe[]` (379,116 records) ->
  Blood type and Crossmatch panel - Blood (the batch had Major crossmatch [Interpretation], Serum or Plasma);
  `b-sop.koe[]` -> Erythrocyte agglutination [Presence] in Blood; `b-sikiörh[]` -> RHD gene allele in Blood or
  Tissue; `b-kllfish[]` -> Chromosome 12 trisomy and 13q14 deletion. `ap-gluk[]` follows `ap-gluk[mmol/l]` (one
  concept per `TEST_NAME`). `li-igg-ind[]` keeps the batch concept: the hand one put it in `SharedProperty` with
  its siblings.
  Result: 17 pairs `ERROR:SpecimenMismatch` -> `MAPPED` (453,005 records), no other pair changes; logged in
  `TestCodeUnitChanges.tsv` with the source "Manual mapping differences".
- Batch concept, nothing changes in `mapping.tsv`: 139 pairs where the hand concept is in `SpecimenMismatch` and the
  batch one `MAPPED` (3,535,911 records; e.g. `p-tt-inr[inr]`, `p-inr[inr]` INR in Platelet poor plasma rather than
  Blood, `b-k[mmol/l]`, `b-na[mmol/l]` in Blood rather than Serum or Plasma); 12 where the batch one is in another
  error (12,125 records); 9 where both are in `SpecimenMismatch` (73,742 records, e.g. `ap-laktaat[mmol/l]`).

### Ionized calcium adjusted to pH 7.4 or not: manual (`d74442b`)

The hand mapping gave `s-ca-ion`, `p-ca-ion` and `p-ca-ion.` 3016431 Calcium.ionized adjusted to pH 7.4 in Serum or
Plasma; the batch mapping 3021347 Calcium.ionized in Serum or Plasma, as the name does not say "7.4". The Finnish
catalogues name the two values differently:

| Lab | Measured at the sample's pH | Adjusted to pH 7.4 |
|---|---|---|
| HUS (9010 S-Ca-Ion) | `S-Ca-IonA` | `S-Ca-Ion` |
| NordLab (2019 S-Ca-Ion) | `S-Ca-Ion` | `S-Ca-I7.4` |

HUS: "Tutkimuksesta vastataan ... sekä näytteen alkuperäisessä pH:ssa (S -Ca-IonA, aktuaalinen mitattu pitoisuus)
että laskennallisesti pH 7,40 tasoon normalisoituna (S -Ca-Ion)", with the reference ranges in mmol/l/pH7.4.
Each lab reports its two values together, so the size of the companion code tells which naming dominates:
`s-ca-iona` (HUS style, 416,822 records) against `s-ca-i7.4` (NordLab style, 48,174): about 90 % of
`s-ca-ion[mmol/l]` (548,003 records) follows HUS, the value adjusted to pH 7.4.

- Decided: `Ca-Ion` is the value adjusted to pH 7.4; `Ca-IonA` stays the measured one (3021347), and `Ca-I7.4` the
  adjusted one.
- Applied: `s-ca-ion`, `p-ca-ion`, `p-ca-ion.` (`[mmol/l]` and no unit) -> 3016431, and
  `cb-kalsium,ionisoitunut` (`[mmol/l]` and no unit) -> 3039602 Calcium.ionized adjusted to pH 7.4 in Capillary
  blood; logged in `TestCodeUnitChanges.tsv` with the source "Manual mapping differences".
- Result: 8 pairs change concept (1,280,737 records), all stay `MAPPED` and AGREE where compared; side effect:
  `ab-kalsium,ionisoitunut,eitilattava[mmol/l]` AGREE -> WARNING.
- Known limit: the NordLab-style `s-ca-ion` records (about 10 %) are measured values labelled as adjusted; with no
  lab in the data they cannot be told apart.

### Cholesterol ratios, mass or molar: Mass Ratio (`020e472`)

The batch mapping gave the total/HDL ratios (`kol/hdlsuh`, `kolesteroli/hdl-suhde`, `kol/hdl`, `s-kol/hdl`,
`kol.kvot`, ...) 3016087 Cholesterol.total/Cholesterol in HDL [Molar ratio], and two HDL/total ratios 42868674
Cholesterol in HDL/Cholesterol.total [Molar ratio]; the hand mapping used the Mass Ratio concepts (for `kol/hdlsuh`
3002109, though, which is LDL/HDL, the wrong analyte). Both parts of the ratio are cholesterol, so the molar mass
cancels and the mass and the molar ratio are the same number (deciles 2.3-5.3 for total/HDL, 0.20-0.47 for
HDL/total). The molar concepts have no usable harmonised unit in `targetTable.tsv` (3016087 none, so
`ERROR:MissingConversion`); the Mass Ratio ones have `1`, with the conversions of the property.

- Decided: every cholesterol ratio on its Mass Ratio concept, as in the hand mapping: total/HDL 3011163, HDL/total
  3023884 (the concept of `hdl/kol[%]`, already there), LDL/HDL 3002109 (no pair now).
- Applied: 15 rows 3016087 -> 3011163 and 2 rows 42868674 -> 3023884 (`hdl-kol/kol-suhde[ratio]`,
  `kol-hdl/kol[mmol/l]`); logged in `TestCodeUnitChanges.tsv` with the source "Manual mapping differences".
- Result: 17 pairs change concept (130,433 records); 5 `ERROR:MissingConversion` -> `MAPPED` (120,280 records:
  `kol/hdlsuh[]`, `kolesteroli/hdl-suhde[]`, `kol/hdl-su[]`, `kol/hdl[]`, `kolesterolinjahdl-kolest.suhde[]`).
- Left: `kol-hdl/kol[mmol/l]` (129 records) stays in `ERROR:PropertyUnitMismatch`: its values are a ratio but its
  unit is written mmol/l.

### Oxyhemoglobin in %: manual (`f89baa8`)

The batch mapping gave `ab-hbo2[%]` (323,634 records) 42869594 Oxyhemoglobin/Hemoglobin.total [Pure mass fraction]
in Arterial blood, the decimal form (Decimal mass fraction, 0-1); the hand mapping 3014007 Fractional oxyhemoglobin
in Arterial blood (Mass fraction, %). The values are percent (deciles 90.7-98, reference range [94,98]), and the
decimal concepts have no harmonised unit, so the pairs were in `ERROR:PropertyUnitMismatch`. The same happened to
`ab-o2hb[%]`, `cb-o2hb[%]` and `vb-o2hb[%]`.

- Decided: oxyhemoglobin in % on the Fractional oxyhemoglobin concept of its specimen (LOINC group 40653482, with
  `vb-hbo2[%]`). Oxygen saturation (`ab-hbo2sat`, `ab-o2sat` on 3016502) stays a separate group: the fractional
  oxyhemoglobin counts the total Hb, carboxy- and methemoglobin included, and reads lower (median 95.5 against
  97.2-97.7).
- Applied: `ab-hbo2` (`[%]` and no unit) and `ab-o2hb[%]` -> 3014007, `cb-o2hb[%]` -> 3022806 (Capillary blood),
  `vb-o2hb[%]` -> 3019230 (Venous blood); logged in `TestCodeUnitChanges.tsv` with the source "Manual mapping
  differences".
- Result: 4 pairs `ERROR:PropertyUnitMismatch` -> `MAPPED` (335,215 records); WARNING for `ab-hbo2[%]`,
  `cb-o2hb[%]` and `vb-hbo2[%]`, as the group pools arterial, capillary and venous values (medians about 95 against
  70 %).

### The other pairs of the top 100: picked one by one (`3ef4328`)

The 49 pairs no rule decided were picked on the review page:

- Manual, 5 pairs (and their sibling units on the same batch concept), 7 pairs changed (1,342,982 records), all stay
  `MAPPED`; logged in `TestCodeUnitChanges.tsv` with the source "Manual mapping differences":
  - `b-pvk[]` (1,119,310 records) -> 40761511 CBC panel - Blood by Automated count; the batch had RDW, copied from
    `b-pvk[%]`, which keeps RDW (its values are a percent);
  - `u-solu.[]` -> 40761535 Cells panel - Urine sediment;
  - `f-hhb-o` (`[]`, `[estimate]`) -> 3016251 Hemoglobin.gastrointestinal [Presence] in Stool;
  - `u-bupre-o` (`[]`, `[estimate]`) -> 1001926 Buprenorphine [Presence] in Urine by Screen method;
  - `ts-pad-4[]` -> 40768804 Tissue Pathology biopsy report.
- Batch, 42 pairs: nothing changes in `mapping.tsv`.
- Open, 2 pairs: `pt-glomerulussuodosnopeus,estimoitu[ml/min/173m2]` and `glomerulussuodosnopeus,estimo[ml/min/173m2]`
  were left on manual (eGFR by CKD-EPI) while `pt-gfre[ml/min/173m2]` and
  `glomerulussuodosnopeus,estimoitu[ml/min/173m2]` were picked batch (eGFR, no formula). Both concepts are in the same
  LOINC group, so the harmonised values are the same either way; to be made consistent.

## The rest of the differences: rules (`05bd082`)

The lessons of the top 100: when both options work the batch concept is usually right (42 of the 49 pairs picked one
by one); the hand concept wins when the batch one cannot be harmonised (no LOINC group or harmonised unit, a property
that does not fit the unit); a lab convention not in the name needs Finnish evidence; the sibling units of a
`TEST_NAME` change together, but not a sibling whose unit makes it a different measure (`b-pvk[%]`); and a decision is
made per pair of concepts, not per code.

They are applied to the pairs below the top 100 that still disagree and no earlier rule covered (1,014 pairs,
3,541,488 records), by the first rule that applies:

| Rule | Batch: pairs (records) | Manual: pairs (records) |
|---|---:|---:|
| Precedent: the same (hand concept, batch concept) was decided in the top 100 | 113 (505,888) | 8 (81,689) |
| Error: one option in ERROR, the other `MAPPED`, take the `MAPPED` one | 93 (242,732) | 19 applied of 30 |
| Same LOINC group, both `MAPPED`: batch | 140 (418,408) | – |
| Open: both `MAPPED` with a different concept, or both in ERROR | 630 (2,202,229) + 11 not applied | |

- Manual by precedent: `ts-pad-tk`, `ts-pad-y`, `ts-pad-5tu`, `ts-pad-ev` -> Tissue Pathology biopsy report; `u-partik`,
  `u-solutla`, `u-solu` -> Cells panel - Urine sediment; `ap-natrium` -> Sodium in Serum or Plasma.
- Manual by the error rule: `cd4/cd8`, `nu-alb`, `nu-alb-mi`, `p-hcvnh`, `s-hcvnh`, `p-tnl`, `u-tubulep`, `s-afos-is`,
  `p-aptt.`, `ap-kalium`, `s-tsh-abr` (TSH receptor Ab, the batch had TSH), `s-kopept`, `cb-tt-inr`, `cb-inr-hoi`,
  `pf-ld`, `ab-o2-sis`, `cb-o2-sis`, `zb-o2-vol`.
- Not applied, left open: the error rule would pick a wrong analyte where the batch concept is right and only lacks a
  conversion or a unit rule: `s-igf1sds[nmol/l]` (SDS is a Z-score), `kreatiniini[mmol/l]` (the hand concept is
  Creatine), `pt-krea-cl` (creatinine clearance; hand: eGFR), `-nt[mm]` and `-niskaturvotus[mm]` (nuchal
  translucency; hand: nuchal fold thickness), `b-temp[°c]` (blood or body temperature), `li-igg-ind[]` (decided
  earlier). Tried and kept batch: `du-prot` (its 24 h units are mass per time, the hand concept is mass) and
  `s-hepyabg` (stays in `SharedProperty` either way).
- Applied: 44 rows of 26 `TEST_NAME`s (the picks and their sibling units on the same batch concept); logged in
  `TestCodeUnitChanges.tsv` with the source "Manual mapping differences".
- Result: 25 pairs ERROR -> `MAPPED` (44,296 records: 10 `MissingConversion`, 5 `PropertyUnitMismatch`, 10
  `SharedProperty`), 20 `MAPPED` pairs change concept; `cb-o2-sis[ml/l]` and `ab-o2-sis[ml/l]` stay in
  `ERROR:PropertyUnitMismatch`; no pair gets worse.

# Batch error fixing

After the manual mapping differences, the errors left are fixed by looking for causes that many pairs share, so that one
decision fixes many pairs at once, instead of fixing each pair alone.

## Status before the batch error fixing

`mapping_status` of the evaluated table after the manual mapping differences (`72b856e`):

| mapping_status | n pairs | % pairs | n records | % records |
|---|---:|---:|---:|---:|
| MAPPED | 11,978 | 41.6% | 276,527,426 | 98.4% |
| NOT-MAPPED | 16,052 | 55.8% | 1,621,995 | 0.6% |
| ERROR:MissingConversion | 35 | 0.1% | 60,015 | 0.0% |
| ERROR:PropertyUnitMismatch | 282 | 1.0% | 287,697 | 0.1% |
| ERROR:SharedProperty | 30 | 0.1% | 151,778 | 0.1% |
| ERROR:SpecimenMismatch | 160 | 0.6% | 360,375 | 0.1% |
| IGNORE | 238 | 0.8% | 1,950,345 | 0.7% |
| **Total** | 28,775 | 100.0% | 280,959,631 | 100.0% |

507 pairs (859,865 records) are in ERROR.

## Common causes

### ERROR:SpecimenMismatch

Grouped by the prefix of the `TEST_NAME` and the `has_system` of the concept (the largest groups):

| Prefix | has_system of the concept | Pairs | Records | Example |
|---|---|---:|---:|---|
| `b-` | Serum or Plasma | 42 | 105,641 | `b-cardiac,ckmb[ng/ml]` |
| `cp-` | Blood capillary | 23 | 71,282 | `cp-c-reaktiivinenproteiini,ihopiston,hoitoyksikössä[mg/l]` |
| `ap-` | Plasma arterial | 5 | 56,210 | `ap-lakt[mmol/l]` |
| `ap-` | Blood arterial | 3 | 50,764 | `ap-k[mmol/l]` |
| `vp-` | Blood venous | 5 | 27,263 | `vp-cl[mmol/l]` |
| `vp-` | Plasma venous | 2 | 11,072 | `vp-laktaat[mmol/l]` |
| `u-` | Urine collection method | 2 | 6,286 | `u-ottotap[]` |
| `b-` | Serum | 6 | 6,151 | `b-hepartp[u/ml]` |
| `b-` | Positive blood culture | 16 | 5,891 | `b-acinetobactercalcoaceticus-baumannii[]` |
| `b-` | Plasma cell-free DNA | 5 | 5,120 | `b-niptdel[]` |
| `b-` | Isolate or Specimen | 8 | 2,977 | `b-ctx-m-geeni[]` |
| `ab-` | Arterial system | 2 | 2,823 | `ab-temp[]` |

- Gaps in `specimenSystems.tsv` rather than wrong concepts: `ap-` (arterial plasma) does not list `Plasma arterial`,
  `vp-` (venous plasma) does not list `Plasma venous`; `b-` does not list `Positive blood culture`, `DBS` or
  `Plasma cell-free DNA`; `ab-` does not list `Arterial system`.
- Plasma prefix on a whole blood concept: `cp-`, `ap-`, `vp-` mapped to `Blood capillary`, `Blood arterial`,
  `Blood venous` (point-of-care and blood gas analysers measure whole blood and report it as plasma).
- Blood prefix on a serum or plasma concept: `b-` mapped to `Serum or Plasma` or `Serum`.

### ERROR:PropertyUnitMismatch

Grouped by the `has_property` of the concept and the `UNIT` (the largest groups):

| has_property | UNIT | Pairs | Records |
|---|---|---:|---:|
| Specific gravity | `1` | 2 | 26,109 |
| Relative time | `1` | 3 | 23,171 |
| Arbitrary Concentration | `eiu` | 18 | 22,546 |
| Substance Concentration | `ml/l` | 1 | 15,632 |
| Mass Rate | `mg` | 4 | 12,258 |
| Substance Concentration | `1` | 11 | 8,901 |
| Log molar concentration | `1` | 8 | 8,748 |
| Substance Rate | `mmol` | 9 | 7,447 |
| Arbitrary Concentration | `index` | 7 | 7,052 |
| Presence or Threshold | `form` | 8 | 5,616 |
| Number Fraction | `osuus` | 8 | 4,339 |

- A unitless property with a unit that means "no unit" (`1`, `ratio`, `form`, `osuus`, `index`): rules missing from
  `unitHarmonisation.tsv` (Specific gravity, Relative time, pH as Log molar concentration, Number Fraction in `osuus`).
- An amount for a rate (`mg`, `mmol` for Mass Rate, Substance Rate): 24 h urine collections that give the amount
  per collection.
- Arbitrary units of a kit (`eiu`, `ru/ml`, `responseequivalent/ml`): rules missing for Arbitrary Concentration.
- A unit `1` on a concentration: the value was written without its unit; the concept may be right.

### ERROR:MissingConversion

Most have no target unit (empty `target_unit`): `mm`, `°c`, `ug/min`, `ratio`, `form`, `%`. The concept has no target
unit, so the fix is a `harmonisedUnitOverwrite.tsv` row per concept rather than a conversion.

### ERROR:SharedProperty

30 pairs of 17 `TEST_NAME`s; the largest: `kreatiniini`, `erytrosyytit`, `s-hepyabg`, `s-cmvabg`, `u-kemseul,ph`,
and the standard bicarbonate codes (`vp-shco3`, `cp-shco3`, `ap-hco3st`, `cp-hco3st`, `ap-shco3`). These are decided
per `TEST_NAME`, by making its units agree on one concept.

## Plan

The groups of errors, roughly from the easiest to fix:

1. [x] **SpecimenMismatch, gaps in `specimenSystems.tsv`.** Some prefixes are missing a specimen they plainly cover, so
   these are table gaps rather than wrong concepts (done, see [Fixes](#fixes)):
   - `ap-` is missing Plasma arterial (5 pairs, 56k records).
   - `vp-` is missing Plasma venous (2 pairs, 11k).
   - `b-` is missing Positive blood culture, DBS and Plasma cell-free DNA (24 pairs, about 9k).
   - `ab-` is missing Arterial system (2 pairs, 3k).
2. [x] **SpecimenMismatch, plasma code on a whole-blood concept.** Codes starting `cp-`, `ap-` or `vp-` are mapped to
   capillary, arterial or venous blood (31 pairs, 149k), e.g. point-of-care CRP and blood gas potassium. This needs a
   decision: either let the plasma prefixes cover those blood systems, or move the codes to plasma concepts (done: plasma
   concepts, see [Fixes](#fixes)).
3. [x] **SpecimenMismatch, blood code on a serum or plasma concept.** Codes starting `b-` are mapped to Serum or Plasma
   or Serum (48 pairs, 112k), e.g. `b-cardiac,ckmb`. The concepts are probably right and the prefix is loose, but this
   also needs a decision (done: per group, see [Fixes](#fixes)).
4. [~] **PropertyUnitMismatch, rules missing from `unitHarmonisation.tsv`:**
   - Properties that have no unit, given as `1`, `osuus`, `form` or `index`: specific gravity, relative time, pH,
     number fraction.
   - Kit arbitrary units: `eiu`, `ru/ml`.

   About 60 pairs could be fixed with a handful of rules.

   Done for the units given as no unit, per test in `unitFix.tsv`, and for the kit arbitrary units (`eiu`, `ru/ml`,
   `responseequivalent/ml`, `mpl`, `gpl`, `bu/ml`: 31 pairs, 35,774 records), relabelled to `10*3.[arb'U]/L` (see
   [Fixes](#fixes)); moved: index or
   ratio results on a Units/volume concept (`index`, `od`, `s/co`, `auc`, `pru`, `au`: about 20 pairs, a concept or
   UNDECIDED), the reticulocyte production index (an index, not a fraction), and the pairs with no target unit
   (item 6; `p-luakptt[ratio]` done there).

   Group A, a unit of another property: done for A1 (the source unit written wrongly, fixed per test in
   `unitFix.tsv`) and A2 (real units missing a rule), 50 pairs, 33,247 records (see [Fixes](#fixes)). Left in
   group A (A3): `vb-o2-sis[ml/l]`, `cb-o2-sis[ml/l]`, `ab-o2-sis[ml/l]` (oxygen content); ethanol in promille
   (`p-etoh[promille]`, `s-etoh[promille]`, `p-etanoli[promille]`, `p-etoh[promillea]`; the ‰ conversion needs a
   Finnish source); `ly-tbspota[spot/e6lymfos]`, `ly-tbspotb[spot/e6lymfos]`; the myelin and sulfatide antibodies
   in `e6/l`; `e-mchc[e9/l]`; and `b-pvk+t[%g]`, `b-pvk+t[%l]`, `b-pvk+t[%m]` (left out of A1, see Fixes).
5. [x] **PropertyUnitMismatch, an amount given for a rate.** `mg` and `mmol` on 24 h urine concepts (13 pairs, about
   20k). Each one needs a choice between a "per collection" concept and a conversion (done, see [Fixes](#fixes)).
6. [x] **MissingConversion.** Most of these concepts have no target unit, so each needs a row in
   `harmonisedUnitOverwrite.tsv` (done, see [Fixes](#fixes)).
7. [x] **SharedProperty.** 17 `TEST_NAME`s to decide one at a time, including the standard bicarbonate group (done,
   see [Fixes](#fixes)).
8. [x] **SpecimenMismatch, the rest** (47 pairs, 17k): gaps, wrong concepts and accepted warnings (done, see
   [Fixes](#fixes)).

## Fixes

### Gaps in `specimenSystems.tsv` (`d7f6895`)

Added the `has_system` values that a prefix covers but were missing:

| Prefix | Added has_system |
|---|---|
| `ap` (arterial plasma) | Plasma arterial |
| `vp` (venous plasma) | Plasma venous |
| `b` (blood) | Positive blood culture, DBS, Plasma cell-free DNA |
| `ab` (arterial blood) | Arterial system |

Result: 33 pairs `ERROR:SpecimenMismatch` -> `MAPPED` (81,674 records), e.g. `ap-lakt[mmol/l]`, `vp-laktaat[mmol/l]`,
`b-nipttri[]`, `ab-vktemp[]`; no other pair changes `mapping_status`.

### Plasma code on a whole-blood concept: plasma concepts (`1aff49f`)

The `cp-`, `ap-` and `vp-` codes (capillary, arterial, venous plasma) mapped to a capillary, arterial or venous blood
concept were moved to the plasma concept, instead of letting these prefixes cover the blood systems in
`specimenSystems.tsv`:

- The letter of the code is the specimen of the result (P plasma, B blood): Laboratoriotutkimusnimikkeistö
  (Kuntaliitto), Terveyskylä. Point-of-care devices measure whole blood but report the plasma concentration, e.g.
  QuikRead go CRP corrects for the haematocrit (Finnish instructions of the kit).
- Their siblings were already on the plasma concept: `ap-na`, `vp-na`, `vp-gluk` and the other `cp-crp` codes on
  Serum or Plasma, while `ap-k`, `vp-k`, `vp-cl` and `cp-crp-hy` were on blood.
- The blood and the plasma concepts are in the same LOINC group, so the harmonised values do not change; only INR
  changes from a concept with no LOINC group and no target unit to one with unit `1`.
- What is lost: arterial, venous or capillary; Serum or Plasma has no such variant (only lactate has one, already used).

| From (blood) | To (plasma) | Rows |
|---|---|---:|
| Potassium in Arterial, Capillary, Venous blood | 3023103 Potassium in Serum or Plasma | 6 |
| 3035285 Chloride in Venous blood | 3014576 Chloride in Serum or Plasma | 2 |
| 44786996 Sodium and Potassium panel - Blood | 3045783 Sodium and Potassium panel - Serum or Plasma | 1 |
| 3051387 C reactive protein in Capillary blood | 3020460 C reactive protein in Serum or Plasma | 4 |
| Glucose in Capillary blood (and by Glucometer) | 3013826 Glucose in Serum or Plasma | 13 |
| 3051593 INR in Capillary blood | 3022217 INR in Platelet poor plasma | 3 |
| pH of Arterial, Capillary, Venous blood | 3018418 pH of Serum or Plasma | 6 |

Result: 32 pairs `ERROR:SpecimenMismatch` -> `MAPPED` (149,464 records): 9 values AGREE, 19 with no value, 4 WARNING;
no other pair changes. The 4 WARNINGs are point-of-care glucose (`cp-gluk-hy`, `cp-gluk-lb`, `cp-gluk-po`,
`cp-glukoosi,ihopistosn,vieritestihoitoyksikössä`) in `range_test_warning.tsv`: their reference range is 4-11 mmol/l
(random glucose) against 4-6 (fasting) of the group, as `vp-gluk` already was; the values agree.

### Blood code on a serum or plasma concept: per group (`0228ce2`)

The `b-` codes mapped to a Serum or Plasma or Serum concept were decided per group, instead of letting `b` cover these
systems in `specimenSystems.tsv`: `b` is the largest prefix, and the check would stop catching a whole-blood test
(Hb, leukocytes, HbA1c) wrongly put on a serum concept.

| Group | Pairs | Records | Blood concept in LOINC | Decision |
|---|---:|---:|---|---|
| Point-of-care and cardiac | 10 | 308 | Yes, same LOINC group | Remapped to the blood concept |
| Blood bank: crossmatch, antibody screen and identification | 30 | 104,712 | No | Warning accepted |
| Serology: mitochondria Ab, HIT Ab, JC virus Ab, platelet Ab | 8 | 6,772 | No | Warning accepted |

Remapped:

| Code | From | To |
|---|---|---|
| `b-cardiac,ckmb` | 3005785 | 3033236 Creatine kinase.MB in Blood |
| `b-tni` | 3021337 | 3033745 Troponin I.cardiac in Blood |
| `b-k-v` | 3023103 | 3005456 Potassium in Blood |
| `b-crp-tth` | 3020460 | 1091617 C reactive protein in Serum, Plasma or Blood |
| `b-crppika` | 3020460 | 1469985 C reactive protein in Serum, Plasma or Blood by Rapid immunoassay ("pika", quick test) |
| `b-pbnp-pt`, `b-probnpo` | 3029187 | 42870364 NT-proBNP in Blood by Immunoassay (the only blood concepts name a method) |

Accepted: `ignore` = `TRUE` on the 38 rows of the blood bank and serology codes in
`testname_specimen_mismatch_warning.tsv`. The concept is right and LOINC has no blood variant; the `b` names the EDTA
blood tube. The national names use the tube or the plasma: crossmatch 2935 B-XKoe, antibody screen 4577 P-VRAb-O
"plasmasta", both taken in an EDTA tube (NordLab, Veripalvelu).

Result: 48 pairs `ERROR:SpecimenMismatch` -> `MAPPED` (111,792 records), all with no value to compare; no other pair
changes. With the two fixes before, `ERROR:SpecimenMismatch` goes from 160 to 47 pairs.

### The remaining SpecimenMismatch pairs (`a288265`)

The 47 pairs left after the three groups, 17,445 records, fixed in three ways:

A. Gaps in `specimenSystems.tsv` (21 pairs, 12,684 records): the concept is right and the prefix covers its system.

| Prefix | Added has_system | Pairs | Codes |
|---|---|---:|---|
| `u` (urine) | Urine collection method | 2 | `u-tutk/ottotapa`, `u-ottotap` |
| `u` | Isolate | 2 | `u-resist.`, `u-bakteerintunnistusjaherkkyys` (urine culture) |
| `b` (blood) | Isolate or Specimen | 8 | resistance genes of a blood culture: `b-ctx-m-geeni`, `b-kpc,karbapenemaasigeeni`, `b-vana/b-geeni` |
| `bm` (bone marrow) | Blood or Tissue | 5 | leukaemia panels: `bm-blapcr`, `bm-myelmut`, `bm-myd88-d` |
| `li` (CSF) | Spun Cerebral spinal fluid | 2 | `li-unäkö-s`, `li-värisup` |
| `li` | Serum and CSF | 2 | `li-iglck-i`, `li-igg-ind` (CSF/serum indexes) |
| `vb` (venous blood) | Extracellular fluid | 1 | `vb-he-tase,vb-beecf` (base excess, calculated for extracellular fluid) |

B. Wrong concept, remapped (16 pairs, 1,922 records; 20 rows of `mapping.tsv`):

| Code | From | To |
|---|---|---|
| `p-omagluk,,potilasmittaringlukoosi` | 3001501 Glucose in Capillary blood by Glucometer | 3013826 Glucose in Serum or Plasma (as the `cp-` codes) |
| `b-ketoaineet`, `b-keto/pi`, `b-keton-sn` | 3008116 Ketones in **Urine** by Test strip | 3041426 Ketones in Blood |
| `p-inrviitasaari`, `p-tromboplastiiniaika,nycotest,pt,inr-tuloste`, `p-ttinrspr` | 3032080 INR in Blood | 3022217 INR in Platelet poor plasma (as `cp-inr`) |
| `p-crp-v`, `s-crpsens` | 3035320 CRP in **Body fluid** | 3020460 CRP in Serum or Plasma |
| `s-lamotrig` | 40769427 **Triglyceride** in Peritoneal fluid | 3037826 lamoTRIgine in Serum or Plasma (as its sibling `s-lamotri`) |
| `pf-komplementtic3` | 3000620 Complement C3 in Serum or Plasma | 3043323 Complement C3 in Pleural fluid (`pf` is pleural fluid) |

C. Concept right, no concept of the specimen of the prefix: warning accepted, `ignore` = `TRUE` (10 pairs, 2,839
records):

| Code | Why |
|---|---|
| `s-ntmom`, `s-niskaturvotus,2.-sikiö` | fetal ultrasound nuchal measures; the prefix means nothing here |
| `s-leuxcdc` | B and T cell crossmatch, system Serum and Blood |
| `vb-he-tase,p-k`, `vb-he-tase,p-na` and their `-pika` versions | the name says `p-k`, `p-na`: plasma values of the venous blood gas panel |
| `e-allover` | blood bank antibody screen, as the `b-` blood bank codes |
| `s-sänka` | ESR ("sänka", Swedish), whose LOINC system is Red Blood Cells |
| `b-fidd-p`, `b-fidd-pika` | point-of-care D-dimer; LOINC has it only in Platelet poor plasma |

Result: 47 pairs `ERROR:SpecimenMismatch` -> `MAPPED` (17,445 records), all with no value to compare; no other pair
changes. `ERROR:SpecimenMismatch` is now 0 pairs.

Lesson: an accepted warning is kept only while its message stays the same; step 4 takes a changed message as a new
warning and resets `ignore` to FALSE. Adding `Isolate or Specimen` to `b` changed the list of systems in the message of
every `b-` warning, so the 38 rows accepted in `0228ce2` went back to `ERROR:SpecimenMismatch`; they were set to
`TRUE` again, the finding being the same. After a change to `specimenSystems.tsv`, check that the accepted warnings of
that prefix are still accepted.

### Units given as no unit: per test in `unitFix.tsv` (`cd53f13`)

`1` and `form` mean "no unit given", and `osuus`, `l/l`, `ml/min` have no rule for the property of the concept. Fixed per
test in `unitFix.tsv`, the convention of the table (`u-ph[form]` -> `ph`, `p-tt-inr[form]` -> `inr`, `osuus` ->
`ratio`), instead of property rules for `1` or `form` in `unitHarmonisation.tsv`: a property rule applies to every
concept of the property, where `1` can be ambiguous (haematocrit 0.4 or 40) or a missing unit of any size
(Substance Concentration in mmol/l or nmol/l). Each new `UNIT` was checked against the deciles of the code, and the
existing rules convert it (`ratio` -> % x 100, `inr` -> 1, `ph` -> [pH]).

| Property | MEASUREMENT_UNIT | UNIT | Pairs | Example (deciles) |
|---|---|---|---:|---|
| Specific gravity | `1` | `ratio` | 2 | `u-suhteellinentiheys` 1.01-1.02 |
| Relative time (INR) | `1`, `form` | `inr` | 4 | `p-tromboplastiiniaika,inr-tulos` 1.8-3.4 |
| Log molar concentration (pH) | `1`, `form` | `ph` | 10 | `vb-happamuusaste` 7.31-7.43, `u-ph` 5-7 |
| Volume Rate/Area (eGFR) | `form`, `ml/min`, `1` | `ml/min/173m2` | 4 | `pt-gfreepi` 34-93 |
| Volume Fraction (haematocrit) | `osuus`, `l/l`, `1` | `ratio`; `%` for `oma-hct(hematokriitti)epoc` (33-49) | 7 | `b-hkr` 0.36-0.44 |
| Mass Ratio | `1`, `osuus` | `ratio` | 2 | kappa/lambda 0.23-9, `li-igg/alb` 0.09-0.2 |
| Time Ratio | `form` | `ratio` | 1 | `p-apcres.` 2.5-3.2 |
| Number Areic | `form` | `u/field` | 1 | `u-eryt` 0-5 |
| Score | `1` | `ratio` | 1 | `pt-fibrosis-4indeksi` 0.65-2.5 |
| Mass fraction | `form` | `%` | 1 | `p-psa-suh` 10-35 |
| Number Fraction | `osuus` | `ratio` | 3 | `sy-mononuk` 0.06-0.9 |
| Substance, Mass Concentration, Partial pressure | `1` | `mmol/l`, `umol/l`, `mg/l`, `g/l`, `kpa` | 16 | `p-k-vt` 3.4-4.5, epoc point-of-care panel |

- `unitFix.tsv`: 52 rows; `unitHarmonisation.tsv`: `Score | ratio -> 1` and `Time Ratio | ratio -> 1`.
- `mapping.tsv`: the row of each pair moved to its new `UNIT` (33); 19 rows removed where a row of the new `UNIT`
  with the same concept already existed (step 4 does not allow a `TEST_NAME[MEASUREMENT_UNIT]` of `unitFix.tsv` in
  `mapping.tsv`).
- Left out: the reticulocyte production index in `osuus` (0.4-2.4 is an index, not a fraction).
- The commit message counts pH as 12 and haematocrit as 8 pairs; they are 10 and 7 (52 in all).

Result: 52 pairs `ERROR:PropertyUnitMismatch` -> `MAPPED` (108,036 records): 17 with values that AGREE, 4 not
compared, 31 with no value; `u-eryt[u/field]` and `u-sakka,eryt[u/field]`, already `MAPPED`, go to AGREE; no pair
gets worse.

### Kit arbitrary units and amounts given for a 24 h rate (`48bd32d`)

**Kit arbitrary units.** `eiu`, `ru/ml`, `responseequivalent/ml`, `mpl`, `gpl` and `bu/ml` on Arbitrary Concentration
concepts are units of one kit per volume, like the `u/ml`, `au/ml` and `eliau/ml` already relabelled to
`10*3.[arb'U]/L` (x1). The same rules are added for them. Only the unit is relabelled: values of different kits are
not comparable, so value warnings are expected and are left for review. Four concepts had the target unit `1` from
lab2clean (Units/volume with no volume, as for the EBV and Borrelia concepts already overwritten), and get
`10*3.[arb'U]/L` in `harmonisedUnitOverwrite.tsv`.

**An amount for a 24 h rate.** `mg`, `g`, `mmol`, `umol` and `nmol` on 24 h urine concepts (Mass Rate, Substance Rate)
are the amount of the 24 h collection. Fixed per test in `unitFix.tsv` to `<unit>/24h`, like `du-na[mmol]` ->
`mmol/24h`; the deciles of each code are per-24 h ranges and agree with the `<unit>/24h` pairs of the same code.

| Group | Table | Change |
|---|---|---|
| Kit arbitrary units | `unitHarmonisation.tsv` | Arbitrary Concentration: `bu/ml`, `eiu`, `gpl`, `mpl`, `responseequivalent/ml`, `ru/ml` -> `10*3.[arb'U]/L` x1 (6 rows) |
| Kit arbitrary units | `harmonisedUnitOverwrite.tsv` | adenovirus, influenza B, parainfluenza 1 and RSV IgG Ab [Units/volume] -> `10*3.[arb'U]/L` (4 rows) |
| 24 h amount | `unitFix.tsv` | 19 rows: `mg`, `g` for `du-prot`, `du-proteiini`, `du-iglck`, `du-iglcl` (e.g. `du-prot` 99-4350 mg/24h); `mmol` for `du-cl`, `du-k`, `du-kalsium`, `du-krea`, `du-mg`, `du-sitraat`, `du-uraat`, `du-urea` (e.g. `du-k` 39-133); `umol` for `du-5hiaa`, `du-metnef`, `du-normet`; `nmol` for `du-aldos` (10.3-75) |
| 24 h amount | `unitHarmonisation.tsv` | Mass Rate: `g/24h` -> `mg/(24.h)` x1000 (for `du-iglcl[g]`) |
| 24 h amount | `mapping.tsv` | the row of 5 pairs moved to the new `UNIT`; 14 rows removed where a row of the new `UNIT` with the same concept existed |

- Left out: `du-pi[mmol]` (629 records): `mapping.tsv` already has `du-pi[mmol/24h]` with another concept (3032333,
  Phosphate [Mass or Moles] in 24 hour Urine) than `du-pi[mmol]` (3010600, [Moles/time]); one of the two needs a
  decision.
- `s-cmvabg[eiu]` and `s-hepyabg[eiu]` (1,881 records) go to `ERROR:SharedProperty`, the conflict their `TEST_NAME`
  already had (item 7).

Result: 48 pairs `ERROR:PropertyUnitMismatch` -> `MAPPED` (56,898 records). Kit arbitrary units: 29 of 31 pairs
(33,893 records), 21 with no value, 4 not compared, 2 AGREE, 1 WARNING (`s-borrabm[responseequivalent/ml]`, range
test) and 1 DISAGREE (`s-vzvabg[eiu]`, KS test). 24 h amount: 19 pairs (23,005 records), 14 with no value, 4 not
compared, 1 AGREE. Pairs already `MAPPED` and now compared with the new ones: `du-prot[g]`, `du-prot.[mg]`,
`s-borrabg[au/ml]`, `s-borrabm[au/ml]` and `s-vlseabm[au/ml]` go to AGREE; `s-vlseabg[au/ml]` goes to WARNING and
`s-vzvabg[miu/ml]`, `s-vzvabg[iu/l]` go to DISAGREE (KS test; kits in IU and in EIU are not comparable). No `ignore`
flag set. `ERROR:PropertyUnitMismatch` 230 -> 180, `ERROR:SharedProperty` 30 -> 32.

### A unit of another property: source units written wrongly and missing rules (`3006e50`)

**A1, the source unit written wrongly.** The `MEASUREMENT_UNIT` of these pairs is not a unit of the property of the
concept (HbA1c in `mmol`, creatinine in `umol`, haemoglobin in `e9/l`, MCV in `pg`, ESR in `mmol`), and the deciles
show the unit the values are in, the unit of the other pairs of the same code. Fixed per test in `unitFix.tsv`;
the existing rules convert the new `UNIT` (HbA1c `mmol/mol` -> % with `(X+23.50)/10.93`).

| Pairs | MEASUREMENT_UNIT | UNIT | Example (deciles) |
|---|---|---|---|
| `b-hba1c`, `oma-hba1c` | `mmol`, `mmol/ml`, `mmol/l` | `mmol/mol` | `b-hba1c[mmol]` 34-61 |
| `p-krea` | `umol` | `umol/l` | 57-120 |
| `p-gluk`; `p-kalium`, `p-k` | `mmol`; `mmol/mol` | `mmol/l` | `p-kalium` 3.3-4.5 |
| `b-hb` | `e9/l` | `g/l` | 106-152 |
| `b-leuk`, `b-leuk-vt` | `g/l`, `ng/l` | `e9/l` | `b-leuk` 4.7-9.7 |
| `e-mcv`; `e-mch` | `pg`; `fl`, `g/l` | `fl`; `pg` | `e-mcv` 87-97, `e-mch[fl]` 29-32 |
| `p-asat` | `umol/l` | `u/l` | 18-51 |
| `b-la` (ESR) | `mmol` | `mm/h` | 3-40 |
| `u-osmoest` | `e6/l` | `mosm/kgh2o` | 330-920 |
| `kol-hdl/kol`, `s-cer1/3`, `s-cer2/3`, `s-igf1sds` | `mmol/l`, `umol/l`, `nmol/l` | `ratio` | `kol-hdl/kol` 0.2-0.44, `s-igf1sds` -2.3 to 2.3 |
| `p-inr` | `ng` | `inr` | no deciles (382 records) |

- `unitHarmonisation.tsv`: `Z-score | ratio -> 1` and `Substance Ratio | ratio -> 1` (the ceramide ratios have the
  target unit `1`; the only Substance Ratio rule for `ratio` went to `/10*3`).
- Left out: `b-pvk+t[%g]`, `b-pvk+t[%l]`, `b-pvk+t[%m]` (687 records): the values are in %, but `mapping.tsv`
  already has `b-pvk+t[%]` with another concept (3002385) than each of them (granulocytes, lymphocytes, monocytes
  per leukocytes), so a unit fix to `%` would merge three components into one pair; they need a decision.

**A2, real units missing a rule.** The unit is right but had no rule for the property of the concept. Each rule is
x1 to the target unit of the concepts. Two user decisions: the nucleated red cell variants `u/100leuk`, `/100leuk`
and `u/100le` are fixed to `u/100l` in `unitFix.tsv` and covered by one rule, instead of a rule per spelling; and
`afer-mnst[e9/tuote]` (count per product unit) is fixed to `e9`.

| Property | UNIT | Target | Pairs |
|---|---|---|---|
| Number Concentration | `e6/ml` | `10*9/L` | sperm counts `-siitt.`, `-pyör.s.`, `-pes.jäl` |
| Number Concentration | `e3/ul` | `10*9/L` | `b-mon,tmd` |
| Number Concentration | `gekv/ml` (genome equivalents) | `10*3/L` | `p-ebvnh` |
| Number (count) | `e6`; `e9` | `10*6`; `10*9` | `-s.yht.`; `afer-mnst` (after the unit fix) |
| Number Content | `e6/kg` | `10*6/kg` | `afer-cd34`, `la-cd34` |
| Ratio | `u/100l` | `%` | `b-erytbl`, `b-erytrosyytit,normoblastit,mikroskopointi`; after the unit fix `l-erblast`, `l-erytroblastit` (2), `b-nrbc` |
| Number Fraction | `%/lymf` | `%` | `cd4` |
| Substance Ratio | `nmol/mmol` | `/10*6` | `u-intp` |
| Mass Ratio | `ug/g` | `/10*6` | `u-i/u-kreaosatutkimus` |
| Viscosity | `mpas` | `cP` | `p-viskos` |
| Mass Concentration | `ug/mlgmc`; `ugeq/ml` | `mg/L` | 8 pneumococcal serotype IgG `s-stpn*`; `s-cic` |

- `unitFix.tsv`: 27 rows (22 A1, 5 A2); `unitHarmonisation.tsv`: 15 rows (2 A1, 13 A2); no
  `harmonisedUnitOverwrite.tsv` row (every target unit matches its rule).
- `mapping.tsv`: the row of 8 pairs moved to the new `UNIT`; 19 rows removed where a row of the new `UNIT` with the
  same concept already existed.

Result: 50 pairs `ERROR:PropertyUnitMismatch` -> `MAPPED` (33,247 records). A1: 22 pairs (13,250 records), 17 with no
value, 3 AGREE, 1 not compared, 1 WARNING (`u-osmoest[e6/l]`, range test: the reference range [500,] against the
group range [50,1200]). A2: 28 pairs (19,997 records), 19 with no value, 6 not compared, 2 AGREE, 1 WARNING
(`b-nrbc[/100leuk]`, KS test 0.6: values mostly 0, against 1-9 for the other nucleated red cell codes). No other pair
changes status; no `ignore` flag set. `ERROR:PropertyUnitMismatch` 180 -> 130.

### Missing conversions: target units for concepts with none and missing rules (`0755520`)

Most of the 35 `ERROR:MissingConversion` pairs are on a concept with no target unit (not in lab2clean), so the unit
cannot be converted to anything: each concept gets a row in `harmonisedUnitOverwrite.tsv`, and the rule that already
exists for its property converts the unit. A few have a target unit with no rule, and a few are on concepts that are
not lab tests with a unit (reports, a count, a score). `p-luakptt[ratio]` (`ERROR:PropertyUnitMismatch`, item 4) has
the same cause and is fixed here.

**Group 1, LOINC concept with no target unit.** 13 rows in `harmonisedUnitOverwrite.tsv`; the rules exist.

| Concept | Target | Pairs |
|---|---|---|
| 3030960 Fetal nuchal translucency | `mm` | `-nt`, `s-nt`, `-niskaturvotus` [`mm`] |
| 21490586 Blood temperature | `°c` | `b-temp[°c]` |
| 21490587 Arterial blood temperature | `°c` | `ab-t`, `ab-temp`, `ab-lämpö`, `ab-lämpöti`, `ab-lämpötila(he-tase)` [`°c`] |
| 3050449 Albumin [Mass/time] in Urine | `mg/(24.h)` | `cu-alb`, `cu-alb-mi` [`ug/min`] (x1.44) |
| 3052944 Aripiprazole | `nmol/L` | `s-aripi`, `s-aripipr` [`nmol/l`] |
| 3020716 Inhaled oxygen concentration | `%` | `happi[%]` |
| 3035651 RSV Ab titre | `1` | `s-rsvcf[titre]` |
| 3052202 Cholesterol non HDL/total [Mass Ratio] | `1` | `fs-non-hdl[%]` (x0.01, like the other cholesterol mass ratios) |
| 3027627 Lupus anticoagulant high phospholipid time | `s` | `p-la2[s]` |
| 3037637 Reticulocytes by calculation | `10*9/L` | `retikulosyytit(lask.)[e9/l]` |
| 3008581 LD in Peritoneal fluid | `U/L` | `as-ld[u/l]` |
| 3032768 Factor VIII activity actual/normal | `%` | `p-fviiikr[%]` |
| 3003722 Amyloid associated protein | `mg/L` | `s-aa[mg/l]` |

**Group 2, a target unit with no rule.** User decision: the SARS-CoV-2 Ab concept 586522 gets `10*3.[arb'U]/L`
instead of `10*3.[iU]/L`: AU/ml is a kit unit, not convertible to WHO BAU/IU without knowing the kit, so it is
relabelled like the other kit units.

| Pairs | Fix |
|---|---|
| `s-leveti[umol/l]` | overwrite 3048822 `mol/L` -> `umol/L` |
| `f-hhb[ug/g]` | overwrite 3024966 `/10*9` -> `/10*6` |
| `u-hyalier[u/field]` | rule Number Areic (per area) `u/field` -> `/[LPF]` x1 (casts are counted per low-power field) |
| `s-cv19sab[au/ml]`, `s-covid-19-koronavirustauti,piikkiproteiinivasta-aineet[au/ml]` | overwrite 586522 `10*3.[iU]/L` -> `10*3.[arb'U]/L` |

**Group 3, concepts that are not LOINC tests with a unit.**

| Pairs | Fix |
|---|---|
| `bm-mggfe`, `b-dnamut`, `ts-dnamut`, `ts-tupa15` [`form`] | `unitFix.tsv` `form` -> no unit (a report) |
| `askivuosia[u/24h]` (pack-years, 0-30), `astmatesti[u]` (asthma control test score, 14-24) | `unitFix.tsv` -> no unit |
| `p-luakrvv[ratio]` | remapped from 4306273 (non-LOINC dRVVT ratio) to 3033295 Lupus anticoagulant neutralization dilute phospholipid actual/normal; overwrite 3033295 -> `1`; rule Relative time `ratio` -> `1` x1 |
| `p-luakptt[ratio]` | overwrite 3048518 -> `1`; the same rule |
| `u-rakkoai[h]` | overwrite 4088671 -> `h`; concept rule 4088671 `h` -> `h` x1 |
| `fe-b2-vit[ug/l]` | overwrite 4308989 -> `ug/L`; concept rule 4308989 `ug/l` -> `ug/L` x1 |

- `harmonisedUnitOverwrite.tsv`: 20 rows (13, 3, 4); `unitHarmonisation.tsv`: 4 rows; `unitFix.tsv`: 6 rows.
- `mapping.tsv`: 5 `[form]`/`[u]` rows removed where a row of the empty `UNIT` with the same concept existed;
  `askivuosia[u/24h]` moved to the empty `UNIT`, replacing its unmapped row (concept 0); `p-luakrvv[ratio]` and
  `p-luakrvv[]` remapped to 3033295.
- Not `MAPPED`: `s-nt[mm]` (987 records) goes to `ERROR:SpecimenMismatch` (prefix `s-` on a fetal concept; its warning
  was already there, hidden by the missing conversion, and needs an `ignore` by a person); `ts-tupa15[form]` (238
  records) goes to `IGNORE`, the flag a person already set on `ts-tupa15[]`.

Result: 34 of the 36 pairs -> `MAPPED` (62,005 records). Group 1: 20 of 21 pairs (52,144 records), 13 with no value,
4 AGREE (the temperatures), 1 not compared, 2 WARNING (`cu-alb[ug/min]` and `cu-alb-mi[ug/min]`, KS test 0.2: the two
codes against each other, medians 40 and 17 mg/24 h). Group 2: 5 pairs (1,282 records), all with no value. Group 3: 9
of 10 pairs (8,579 records), 7 with no value, 2 not compared. Side effects: `askivuosia[]` `NOT-MAPPED` -> `MAPPED`
(24 records); `du-alb[mg]` not compared -> AGREE; the other pairs on the overwritten concepts get the new target unit
with no status change. No `ignore` flag set. `ERROR:MissingConversion` 35 -> 0, `ERROR:PropertyUnitMismatch` 130 ->
129, `ERROR:SpecimenMismatch` 0 -> 1.

### SharedProperty: three generic names accepted, one concept per `TEST_NAME` for the rest (`81a409f`)

The 32 `ERROR:SharedProperty` pairs (153,659 records) are 17 `TEST_NAME`s whose rows in `mapping.tsv` (rows of units
with no Kanta data included) put the same `has_property` on different concepts.

**Group 1-2, a generic name for two specimens or two components.** `kreatiniini` (Substance Concentration: serum or
plasma in `umol/l`, urine in `mmol/l`), `erytrosyytit` (Number Concentration: blood in `e12/l`, urine in `e6/l`) and
`b-pvk` (Number Concentration: erythrocytes in `e12/l`, leukocytes in `e9/l`, of the blood count panel) are told apart
by the unit, so both concepts are right. User decision: the warning is accepted (`ignore` = `TRUE` in
`testname_property_shared_warning.tsv`), as for `albumiini` and `leukosyytit`. `b-pvk+t` is not accepted: its pairs
are `ERROR:PropertyUnitMismatch` and need their own decision.

**Group 3, standard bicarbonate.** The `mmol/l` rows of the `ap-`, `cp-` and `vp-` codes are on 42868453 Bicarbonate
[Moles/volume] standard in Plasma; their no-unit rows were on the arterial, capillary or venous blood concept. The
prefix says plasma, so they move to the plasma concept, as in the fix of plasma codes on whole-blood concepts
(`1aff49f`).

**Group 4, method named or not.** A method only when the code states it: `s-cmvabg[eiu]` and `s-hepyabg[index]` lose
"by Immunoassay", like their other units; the urine pH codes of a chemical screening (`kemiallinen seulonta`, a test
strip) get "by Test strip" for `[ph]`, like their no-unit rows; `p-inr(pikamittari)[]` (`pikamittari`, a
point-of-care meter on capillary blood) gets "in Platelet poor plasma or blood", like its `[inr]` row.

**Group 5, `pt-krea-cl`.** The name does not state 24 h, so the rows on the 24 hour concept move to the unspecified
duration. 3035532 has no target unit (not in lab2clean): it gets `mL/min` in `harmonisedUnitOverwrite.tsv`, as
3027108, so the rule Volume Rate/Area `ml/s/173m2` -> `mL/min` x60 applies (not in the plan; added so that the remap
does not leave the pairs in `ERROR:MissingConversion`).

| Group | Pairs | Change |
|---|---|---|
| 1-2 | `kreatiniini`, `erytrosyytit`, `b-pvk` | warning accepted (`ignore` = `TRUE`) |
| 3 | `ap-hco3st`, `ap-shco3` [] | 3014218 (Arterial blood) -> 42868453 (standard in Plasma) |
| 3 | `cp-hco3st`, `cp-shco3` [] | 3004490 (Capillary blood) -> 42868453 |
| 3 | `vp-hco3st`, `vp-shco3` [] | 3007628 (Venous blood) -> 42868453 |
| 4 | `s-cmvabg[eiu]` | 3005356 (by Immunoassay) -> 3010130 (no method) |
| 4 | `s-hepyabg[index]` | 3027491 (by Immunoassay) -> 3004806 (no method) |
| 4 | `u-kemseul,ph`, `u-kemseul,u-ph`, `u-tutk-1,ph` [`ph`] | 3015736 (pH of Urine) -> 3022621 (by Test strip) |
| 4 | `p-inr(pikamittari)[]` | 3022217 (INR in Platelet poor plasma) -> 3042605 (in Platelet poor plasma or blood) |
| 5 | `pt-krea-cl` [`ml/s/173m2`], [`ml/min/173m2`], [] | 3027108 (24 hour Urine) -> 3035532 (unspecified duration) |
| 5 | `pt-krea-cl[ml/s/173]` | `unitFix.tsv` `ml/s/173` -> `ml/s/173m2`; its `mapping.tsv` row removed (same concept on `[ml/s/173m2]`) |
| 5 | 3035532 | `harmonisedUnitOverwrite.tsv` -> `mL/min` |

- `mapping.tsv`: 15 rows remapped, 1 removed; `unitFix.tsv`: 1 row; `harmonisedUnitOverwrite.tsv`: 1 row; 3 `ignore`
  flags set (user decision).
- Not `MAPPED`: `p-inr(pikamittari)[]` (481 records) goes to `ERROR:SpecimenMismatch` (the prefix `p-` is not a
  specimen of 'Platelet poor plasma or blood'; the warning was already there on its `[inr]` row and needs a decision
  by a person); `s-hepyabg[index]` (1,202 records) stays `ERROR:PropertyUnitMismatch` (no rule from `index` to
  `10*3.[arb'U]/L`), as expected.
- An accepted SharedProperty warning is reset to `ignore` = `FALSE` when its message changes (a new concept on any row
  of the `TEST_NAME`): the three flags must then be set again.

Result: 31 of the 32 pairs -> `MAPPED` (153,178 records), plus `pt-krea-cl[ml/s/173]` `ERROR:PropertyUnitMismatch` ->
`MAPPED` (185 records): 32 pairs, 153,363 records. Group 1-2: 8 pairs (90,350 records), 3 AGREE, 5 with no value.
Group 3: 11 pairs (10,696 records), 2 AGREE, 9 with no value. Group 4: 10 pairs (51,653 records), 5 AGREE, 3 with no
value, 1 not compared (`s-hepyabg[u/ml]`), 1 WARNING (`s-cmvabg[eiu]`, KS test 0.7, log10 D5 -0.495: `eiu` values
21-103 against the `au/ml` and `u/ml` pairs, a new row in `ks_test_warning.tsv`). Group 5: 3 pairs (664 records), all
with no value. No other pair changes status. `ERROR:SharedProperty` 32 -> 0, `ERROR:PropertyUnitMismatch` 129 -> 128,
`ERROR:SpecimenMismatch` 1 -> 2.

# Fixing the errors one by one

The remaining errors are fixed case by case, in order of records, with the `fix-errors` and `accept-fix` skills (correction source "Fix errors one by one").

## Oxygen content (`6a3695f`)

Pairs: `vb-o2-sis[ml/l]`, `happisisältö,laskimoveri[%]`, `cb-o2-sis[ml/l]`, `ab-o2-sis[ml/l]` (all
`ERROR:PropertyUnitMismatch`).

The batch put the venous pairs on 3011648 Oxygen content in Venous blood (mol/L), but Finnish labs report oxygen
content in vol% or ml/l. `happisisältö,laskimoveri[%]` (deciles 4.2-15.8) has the same values as `vb-o2-sis[%]` and
moves to its concept 40763791 Oxygen content in Venous blood by calculation (Volume Fraction), with the empty-unit
rows `happisisältö,laskimoveri[]` and `vb-o2-sis[]`. A new rule Volume Fraction `ml/l` -> `%` x0.1 converts
`cb-o2-sis[ml/l]` and `ab-o2-sis[ml/l]` (119-203 ml/l = 12-20 vol%, as their `[%]` siblings); no other pair uses
`ml/l` on a Volume Fraction concept. `vb-o2-sis[ml/l]` holds two scales (D1-D3 8.1-18.5 vol%, D4-D9 56-152 ml/l): one
conversion leaves a third of the records 10x too low, so it is left `UNDECIDED` (map with x0.1, or IGNORE as
`b-neutrofiilit[%]`).

Result: 3 case pairs MAPPED (8,495 records; `happisisältö,laskimoveri[%]` AGREE), 1 UNDECIDED (`vb-o2-sis[ml/l]`,
15,632 records), none still in ERROR; the two empty-unit rows stay MAPPED on the new concept.
`ERROR:PropertyUnitMismatch` -4.

## Ethanol in promille (`2435887`)

Pairs: `p-etoh[promille]`, `s-etoh[promille]`, `p-etanoli[promille]`, `p-etoh[promillea]` (all
`ERROR:PropertyUnitMismatch`, on 3012920 Ethanol [Mass/volume] in Serum or Plasma, target `mg/L`).

No Finnish source was found on how Finnish labs derive the promille, so the decision rests on the repo data: the
promille values have the scale of plasma g/L (`p-etanoli[promille]` D5 2.3, against 2.31 for `s-etoh[g/l]` and
2.40 g/L for `p-etoh[mmol/l]` x0.04607), not of a whole-blood estimate (about 15% lower). A rule on concept 3012920
only, `promille` -> `mg/L` x1000, keeps the concept (the Blood "estimated from serum or plasma" concept 44816751 was
not taken); `promillea` is promille in the Finnish partitive, fixed in `unitFix.tsv` for `p-etoh`, its mapping row
removed. Confidence medium for the rule.

Result: 4 pairs MAPPED (6,678 records), none UNDECIDED or still in ERROR; values not compared (no other pair of
Group 40652963 with enough values). `ERROR:PropertyUnitMismatch` -4. The other promille pairs
(`etanoli,plasma[promille]`, `b-etoh[promille]`, `p-etanoli[promillea]`, ...) stay NOT-MAPPED.

## Serology index, S/CO and OD (`4cde30d`)

Pairs: `s-mypnabm[index]`, `s-mypnabm[s/co]`, `s-hepyabg[index]`, `s-chpnabm[index]`, `s-vzvabg[index]`,
`s-parvabg[index]`, `s-hsv1abg[index]`, `s-bopeabm[index]`, `s-cmvavi[index]`, `s-schimab[od]`, `s-fascab[od]`,
`s-schiaab[od]`, `s-stroab[od]`, `s-filaab.[od]`, `s-tocaab.[od]`, `s-trspab.[od]` (all `ERROR:PropertyUnitMismatch`,
on antibody [Units/volume] concepts, `s-cmvavi` on 3041375 CMV IgG Ab avidity [Ratio], target `%`).

An index or S/CO is a ratio to the kit cutoff and an OD a raw ELISA absorbance: neither is a U/mL, and the target has
no single-specimen index concept for these organisms (only 1st/2nd specimen [Ratio] concepts). Relabelling them to
`10*3.[arb'U]/L` x1 like the kit units (tested, S2) maps all 16 but gives them a wrong harmonised unit, as the plan of
"Batch error fixing" (item 4) had already decided, so the 15 pairs are left `UNDECIDED` with the options (relabel, a
[Presence] concept, a new concept; Suggest IGNORE for the OD pairs; `s-parvabg[index]` deciles 10-43 do not fit its
index range [0,0.9]). `s-cmvavi[index]` (avidity as a fraction, deciles 0.07-0.73) takes a new rule Ratio `index` ->
`%` x100. No Finnish source was found; the decision rests on the repo data.

Result: 1 pair MAPPED (120 records), 15 UNDECIDED (9,539 records), none still in ERROR. `ERROR:PropertyUnitMismatch`
-16.

## Urine strip presence (`47c88f3`)

Pairs: `u-keto-o[form]`, `u-prot-o[form]`, `u-leuk-o[form]`, `u-gluk-o[form]`, `u-nitr-o[form]`, `u-eryt-o[form]`,
`u-alb-o[form]`, and `virtsanliuskakoe(labmuu),osavastausu-{eryt,gluk,keto,prot,nitr,leuk}-o[1]` (all
`ERROR:PropertyUnitMismatch`, on urine [Presence] concepts, which have no target unit).

`form` and `1` are placeholders: the results are ordinal strip readings (0-3) of a qualitative concept, whose only
unit rule is Presence or Threshold `estimate` x1. The same tests are already mapped as `[]` and `[estimate]` on the
same concepts, and `u-hb-o[form]`, `u-veri-o[form]` were already fixed to `estimate`, so the 13 pairs get a
`unitFix.tsv` row to `estimate`; the 7 `[form]` rows of `mapping.tsv` were removed (their `[estimate]` rows map to
the same concept) and the 6 `virtsanliuskakoe` rows moved from UNIT `1` to `estimate`, concepts kept. The empty
UNIT of the hint is equivalent; `estimate` follows the precedents of the family. No outside source was needed.

Result: 13 pairs MAPPED (6,137 records), none UNDECIDED or still in ERROR; values not compared (qualitative).
`ERROR:PropertyUnitMismatch` -13.

## Reports and findings (`66c8627`)

Pairs: `bm-hemafc[form]`, `ts-hemafc[form]`, `s-immfix[form]`, `b-dpyd-d[form]`, `b-jak2-d[form]`, `b-fv-d[form]`,
`b-fii-d[form]`, `b-morfo[form]`, `tu-fish[form]`, `vi[form]`, `b-bcr-qr[form]`, `u-muuta[u/field]`,
`u-annat[u/field]`, `ts-padendo[form]`, `ts-padkolp[form]` (all `ERROR:PropertyUnitMismatch`, on report, finding or
genotype concepts with no target unit).

Each test already has a `[]` row MAPPED on the same concept with no values, so, as in `0755520`, the placeholder unit
is removed (`unitFix.tsv` `form` or `u/field` -> no unit) and the 13 `[form]`/`[u/field]` rows of `mapping.tsv` are
removed. `b-bcr-qr` carries no value in either unit, so the ratio concept is kept; `u-muuta`/`u-annat` (other elements
of the urine sediment) have only 10-12 records each, all 0, and the target has no count concept for them.
`ts-padendo[form]` and `ts-padkolp[form]` are left `UNDECIDED` with "Suggest IGNORE (Histology/pathology procedure)":
their `[]` rows are IGNORE, set by a person. No outside source was needed.

Result: 13 pairs MAPPED (2,249 records), 2 UNDECIDED (2,089 records), none still in ERROR. `ERROR:PropertyUnitMismatch`
-15.

## Vital signs (`e97fdba`)

Pairs: `pt-paino[kg]`, `painom[kg]`, `bmind[kg/m2]`, `pt-bmi[kg/m2]`, `pt-pituus[cm]`, `vymp[cm]`, `pulssi[form]`,
`pt-syke[times/min]`, `pt-pulssi[times/min]`, `happi[l]`, `no-ex[ppb]` (all `ERROR:PropertyUnitMismatch`, on
clinical-measurement concepts with no target unit).

The concepts were right and the deciles fit the units, but none had a target unit (not in lab2clean). Eight rows of
`harmonisedUnitOverwrite.tsv` give them one (body weight `kg`, BMI `kg/m2`, height and waist `cm`, heart rate `/min`,
inhaled oxygen flow `L/min`, FeNO `[ppb]`), with seven x1 property rules in `unitHarmonisation.tsv`. `pulssi[form]`
is fixed to `times/min` (deciles 56-88, as `pt-pulssi`/`pt-syke`) and `happi[l]` to `l/min` (deciles 1-6, oxygen
flow); their mapping rows move to the fixed unit, keeping the batch reason, and the empty `happi[l/min]` row is
dropped, so `happi[l/min]` (6 records) is mapped too. No outside source was needed.

Result: 12 pairs MAPPED (8,003 records: the 11 case pairs, 7,997, and `happi[l/min]`), none UNDECIDED or still in
ERROR. `ERROR:PropertyUnitMismatch` -11.

## Reticulocyte production index (`90fe5bd`)

Pairs: `retikulosyytit,tuotantoindeksi[osuus]`, `retikulosyytit,indeksi[osuus]`, `b-retikulosyytit,tuotantoindeksi[osuus]`,
`b-retikulosyyttientuotantoindeksi[osuus]`, `b-retlnd[osuus]` (all `ERROR:PropertyUnitMismatch` on 3000012
Reticulocyte production index, Number Fraction, target `%`).

The concept is right, but `osuus` has no rule for Number Fraction. The deciles (0.4-2.4) are the index on the `%` scale,
the same as `b-retind[osuus->%]` (11,249 records, already MAPPED with `osuus` -> `%` x1), so the ratio -> `%` x100 rule
would be wrong. One concept rule `3000012 osuus -> % x1` in `unitHarmonisation.tsv` maps them, with no side effect. The
alternative of a unitless target (`1`) also fixed them, but moved the target unit of every 3000012 pair away from
lab2clean and the accepted `b-retind`. No outside source was needed.

Result: 5 pairs MAPPED (3,610 records), none UNDECIDED or still in ERROR. `ERROR:PropertyUnitMismatch` -5.

## CSF IgG index (`0e9d6ba`)

Pairs: `li-igg-ind[osuus->ratio]`, `li-igg-ind[index->ratio]`, `li-igg-ind[ratio]` (all `ERROR:PropertyUnitMismatch` on
3020222 IgG clearance/Albumin clearance [Ratio] in Serum and CSF).

The concept is right (the batch chose it with high confidence) and `osuus` and `index` were already fixed to `ratio`,
but 3020222 had no target unit (not in lab2clean) and property Ratio had no rule from `ratio`. The deciles (0.4-0.9,
around the lab upper limit 0.6) are a unitless ratio, so a row of `harmonisedUnitOverwrite.tsv` gives 3020222 the
target `1`, as the other unitless ratios (3033295, 3052202), with the property rule `Ratio ratio -> 1 x1`;
`li-igg-ind` is the only Ratio pair in `ratio`, so nothing else moves. No outside source was needed.

Result: 3 pairs MAPPED (3,911 records), none UNDECIDED or still in ERROR. `ERROR:PropertyUnitMismatch` -3.
`li-igg-ind[g/l]` (39 records) stays NOT-MAPPED, outside the case.

## Platelet aggregation (`d18d8a1`)

Pairs: `b-mpadp[u]`, `b-adp[auc]`, `b-aspi[auc]`, `b-trap[auc]` (Multiplate) and `b-trveadp[pru]`, `b-trveasa[au]`
(VerifyNow), all `ERROR:PropertyUnitMismatch` on the [Units/volume] platelet aggregation concepts 3042234 (ADP), 3039998
(arachidonate) and 21491243 (TRAP-6).

The Multiplate pairs are on the right concepts (whole-blood impedance aggregation in U; `b-multiplateadp[]` is already
MAPPED to 3042234 with the same deciles, 16-74), only the rule from `u` / `auc` was missing. Four concept rules
`u` / `auc` -> `10*3.[arb'U]/L` x1 map them, as other kit units of Arbitrary Concentration (eiu, gpl, mpl), with no
side effect. The VerifyNow pairs report reaction units (PRU 20-216, ARU 374-567), another instrument and scale than
the Multiplate U, and the target has no VerifyNow concept: they are left UNDECIDED with the options (x1 on the
Multiplate concept, the SNOMED platelet aggregation tests with a target unit, or a new concept). No Finnish source was
found; the decision rests on the repo data.

Result: 4 pairs MAPPED (2,050 records), 2 UNDECIDED (1,107 records), none still in ERROR.
`ERROR:PropertyUnitMismatch` -6.

## specimen-two (`279f676`)

Pairs: `s-nt[mm]` (on 3030960 Fetal nuchal translucency measured by US) and `p-inr(pikamittari)[]` (on 3042605 INR in
Platelet poor plasma or blood), both `ERROR:SpecimenMismatch`.

`s-nt` is the fetal nuchal translucency (ultrasound, 1-1.9 mm) filed under the `s-` prenatal screening bundle: the
concept is right and no serum concept exists, so its warning is accepted (ignore = TRUE), as for `s-ntmom` and
`s-niskaturvotus,2.-sikiö` (a288265). `p-inr(pikamittari)` had been moved to 3042605 in 81a409f to match its `[inr]`
row (no records); every other `p-` INR code, the point-of-care ones included (`p-inr-pik`, `p-inr-pika`, `p-inr-poc`),
is on 3022217 INR in Platelet poor plasma, so both rows were remapped there. The alternative of allowing
'Platelet poor plasma or blood' for the `p-` prefix also worked with no side effect, but widens the prefix rule for one
code. No outside source was needed.

Result: 2 pairs MAPPED (1,468 records), none UNDECIDED or still in ERROR. `ERROR:SpecimenMismatch` -2.

## panels-paketti (`d53ec3c`)

Pairs: `b-pvk[paketti]`, `b-pvk+t[paketti]`, `b-pvk+t[form]`, `fs-lipidit[paketti]`, `rasvahappoprofiili[paketti]` (panel
concepts) and `b-pvk+t[%g]`, `b-pvk+t[%l]`, `b-pvk+t[%m]` (granulocyte, lymphocyte, monocyte fractions), all
`ERROR:PropertyUnitMismatch`.

`paketti` and `form` here mark panel orders (values are order flags), not units: as for the `form` reports, they are
fixed to an empty UNIT and their mapping rows removed, so they join the `[]` rows already MAPPED on the same panel
concepts. `rasvahappoprofiili[]`, the target of its fix, was NOT-MAPPED and takes 3045669 (fatty acid panel in Serum or
Plasma, the batch choice; the RBC panel is the alternative). `%g`/`%l`/`%m` get concept rules -> `%` x1 on their own
concepts (a unitFix to `%` would collide with `b-pvk+t[%]` on RDW), and the SharedProperty warning of `b-pvk+t` Number
Fraction is accepted as for `b-pvk` Number Concentration. The decision rests on the repo data.

Result: 9 pairs MAPPED (2,183 records, 8 case pairs plus `rasvahappoprofiili[]`), none UNDECIDED or still in ERROR.
`ERROR:PropertyUnitMismatch` -8.

## arbitrary-misc (`81146ba`)

Pairs: `s-pujoe[ucor]`, `s-päivke[ucarr]`, `s-gadab[ru]`, `li-borrabg[wme]`, `li-borrabg[u]`, `li-borrabm[wme]`,
`s-dgpabg[au]`, `s-dgpaba[au]`, `s-glpepabg[au]`, `myeliiniinassosioituvaglykoproteiini,vasta-aineet[e6/l]`,
`sulfatidi,igmvasta-aineet[e6/l]`, `s-ccpab[form]`, `s-ttgaba[form]`, `s-pappa[form]`, all `ERROR:PropertyUnitMismatch`.

The deciles of each pair were checked against the other units of the same `TEST_NAME`. The `form` pairs match their
siblings exactly and are fixed in `unitFix.tsv` to `u/ml` (`s-ccpab`, `s-ttgaba`) and `mu/l` (`s-pappa`); the `e6/l`
pairs (a cell-count unit) match the no-unit pairs of the same test and are fixed to an empty UNIT. The kit units `au`,
`ru` and `wme` get Arbitrary Concentration rules -> `10*3.[arb'U]/L` x1, as the kit units of `48bd32d`, and `u` a
concept rule on 3010380 (CSF Borrelia IgG). `s-pujoe[ucor]` and `s-päivke[ucarr]` (values 2090-2960 and 310-537, not
kU/l, no factor) are left UNDECIDED, with IGNORE as an option. The decision rests on the repo data.

Result: 12 pairs MAPPED (3,305 records), 2 UNDECIDED (1,014 records), none still in ERROR. `b-trveasa[au]`
(UNDECIDED) gets a conversion from the `au` rule. `li-borrabm[u]` (71 records, NOT-MAPPED) is left for a later case.

## drugs-nonloinc (`6c08596`)

Pairs: `p-kopept[pmol/l]`, `fs-bkarot[umol/l]`, `b-6-tgn[pmol/02ml]`, `b-6-tgn[umol/l]`, `b-tioguaniini[pmol/02ml]`,
`b-6-metyyli-merkaptopuriini[pmol/02ml]`, `afer-mns[e8/kg]` (all `ERROR:PropertyUnitMismatch`, on concepts with no
target unit).

The target has no LOINC copeptin or beta-carotene concept, so the SNOMED concepts are kept and given a target unit
(`pmol/L`, `umol/L`) with x1 concept rules, as 4308989; the mononuclear cell dose concept gets `10*8/kg` with a Number
Content rule `e8/kg` x1. `pmol/02ml` is the usual pmol per 8x10^8 red cells (about 0.2 ml of blood): the values (6-TGN
77-386, 6-MMP 85-6140) are on that scale, about 60 times the `b-6-tgn[umol/l]` values. It is not a molar
concentration, so the `pmol/02ml` 6-TGN rows and `b-6-tgn[]` move to LOINC 3030951 6-Thioguanine [Entitic substance]
in RBC, as 6-MMP on 3029161; both get the target `pmol`, as the other Entitic substance concepts, with a rule
`pmol/02ml` -> `pmol` x1. `b-6-tgn[umol/l]` stays on the SNOMED molar concept with target `umol/L`. No Finnish source
was found for the unit; the decision rests on the repo data.

Result: 7 pairs MAPPED (2,330 records), none UNDECIDED or still in ERROR; values not compared (fewer than 1000 values).
`ERROR:PropertyUnitMismatch` -7. The other units of these tests (`b-tioguaniini[umol/l]`, `fs-bkarot[nmol/l]`,
`6-metyylimerkaptopuriini[pmol/02ml]`, ...) stay NOT-MAPPED.

## fractions-scores-misc (`8455fb3`)

Pairs: `eikosapentaeenihappo[%]`, `dokosaheksaeenihappo[%]`, `arakidonihappo[%]`,
`s-dokosaheksaeenihaponsuhdekokonaisrasvahappoih[%]`, `transferiininrautakyllästeisyys,seerumista,paastotilassa[osuus]`,
`s-sydäntautiriski[%]`, `s-tyypin2diabetesriski[%]`, `diabetes[form]`, `-gluk-tir[%]`, `-gluk-tbr[%]`,
`s-leuabpr[form]`, `s-crp-o[form]`, `b-la[form]` (all `ERROR:PropertyUnitMismatch`).

The concepts of the fatty acids and of the CGM time below range were right: only the property rules % -> % x1 were
missing (Substance Fraction, Time Fraction). The risk concepts 1988260 and 36031264 (Likelihood) and the SNOMED time in
range 37174353 get the target `%` and the rules Likelihood / Time ratio % -> % x1 (no LOINC time-in-range concept is in
the target; 36031264, 8Y, is the only diabetes Likelihood concept). `diabetes[form]` (points 3-17) is the Finnish
FINDRISC questionnaire (0-26), the batch alternative: remapped from 36659912 to 1617190 Total risk score FINDRISC, `form`
fixed to `ratio` and target `1`. The `form` and `osuus` units are fixed as their siblings: `b-la` -> `mm/h`, `s-crp-o` ->
`mg/l`, `s-leuabpr` (no values) -> empty, transferrin saturation `osuus` -> `ratio` (x100 to %), as `fs-trfesat`. No
Finnish source opened confirmed the risk tests; the decision rests on the repo data.

Result: 13 pairs MAPPED (3,396 records), none UNDECIDED or still in ERROR; values not compared (fewer than 1000 values).
`ERROR` 22 -> 9. `36659912` still holds `s-tyypin2diabetesriskinpisteytys[]` (60-93, another scale) and `-t2drc[]`.

## wrong-unit-misc (`983e1e9`)

Pairs: `b-trom[%]`, `b-pvk+tmd[%]`, `b-retik[%]`, `eosinofiilit,absoluuttiset/tvk[%]`, `s-valpr[%]`, `e-mchc[e9/l]`,
`du-pi[mmol]`, `ly-tbspota[spot/e6lymfos]`, `ly-tbspotb[spot/e6lymfos]` (all `ERROR:PropertyUnitMismatch`).

`du-pi[mmol]` (14-51.8, range 20-50) is the amount of a 24 h collection: it stays on 3010600 with a concept rule `mmol`
-> `mmol/(24.h)` x1 (`du-pi[mmol/24h]` on 3032333 has no records). The T-SPOT.TB pairs keep their spot-count concepts
with a rule Number (count) `spot/e6lymfos` -> `1` x1. The `%` pairs on count or molar concepts have values (0% missing)
whose deciles are not published (fewer than 60 subjects), so no unit fix can be checked, and `e-mchc[e9/l]` (186-340)
looks like platelet counts rather than MCHC: these 6 are left UNDECIDED with their options. No Finnish source was found
for T-SPOT; the decision rests on the repo data.

Result: 3 pairs MAPPED (2,031 records), 6 UNDECIDED (439 records), none still in ERROR. `ERROR` 9 -> 0.

# Mapping the NOT-MAPPED pairs by records

The largest NOT-MAPPED pairs are mapped case by case with fix-errors and accept-fix, source "Map NOT-MAPPED by records".

## peth (`0a2b9ae`)

Pairs: the 28 NOT-MAPPED phosphatidylethanol codes, `[]` and `[umol/l]`: `b-fosfatidyylietanoli`,
`fosfatidyylietanoli,verestä`, `fosfatidyylietanoli`, `b-fosfatidyylietanoli,verestä`, `fosfatidyylietanoli,veri` and
the smaller spellings (`b-fosfatidyylietanolivita`, `fosfatidyylietanoli(12510b-peth)`, `b-peth,fosfatidyylietanoli`,
the sensitive-method research codes, ...).

The batch left them at 0 because the values are umol/l and the target has only 44816559 Phosphatidylethanol
[Mass/volume] in Blood (ug/L). `b-peth` is already on 44816559, its umol/l values converted by x703 (the molar mass of
PEth 16:0/18:1, #85), and the deciles (0.05-1.5) and the 0.3 umol/l limit of every code match it. The 28 pairs are
mapped to 44816559 with a concept rule 44816559 `umol/l` -> `ug/L` 703*X+0 (the alternative, 13 unitFix rows `umol/l` ->
`mg/l` as `b-peth`, gives the same values). The 4 large umol/l pairs AGREE with `b-peth` (KS 0.1). The occupational
screen bundles `tth-screenpethnextgen[]` and `tth-screenlaajapethnextgen[]` stay NOT-MAPPED.

Result: 28 pairs MAPPED (38,712 records), none UNDECIDED. NOT-MAPPED 16,049 -> 16,021.

## cbc-panel-orders (`8a9105a`)

Pairs: 14 blood count panel orders with no unit and no values: CBC + platelets + neutrophils
(`b-perusverenkuva,trombosyytitjaneutrofiilit` and its `,pvk+neut`, `verestä`, `tromb+neutr`,
`perusverenkuvajaneutrofiilit,paikallisanalytiikka` spellings), CBC + eosinophils
(`b-perusverenkuva,trombosyytitjaeosinofiilit`), CBC + reticulocytes (`b-pvkt+re`, `b-pvk+t+r`, `b-pvk+ner`,
`b-retikulosyytit,perusverenkuvajatrombosyytit`, `b-perusverenkuva,trombosyytitjaretikulosyytit`), CBC + automated
differential + reticulocytes (`b-perusverenkuva,leukos.kon.eritt.,trombos.jaretikulos.`, `...,tromb.jaretik.`) and
`b-tvk+r`.

The batch left them at 0 because the target has no CBC + neutrophils, eosinophils or reticulocytes panel. As for
`b-pvk+ne[]` (`d30854f`, ISLAB: a blood count, not a differential), each order is mapped to the blood count panel it
contains and the extra analytes come as their own rows: 11 to 40761511 CBC panel, the two automated differential orders
to 40760140 CBC W Auto Differential panel, `b-tvk+r` to 42870592 CBC W Differential panel as `b-tvk`. No side effects.
Left as they are: `b-pvk+neut[]` and `b-pvk+t+e[]` on 42870592 and `b-pvktkdr[]` on the Short blood count panel, unlike
their siblings.

Result: 14 pairs MAPPED (62,060 records), none UNDECIDED. NOT-MAPPED 16,021 -> 16,007.

## health-check-risks (`bcf6a10`)

Pairs: the risk groups of the Nightingale blood-test lifestyle disease risk report of Terveystalo health checks:
`sydäninfarktiriski`, `keuhkoahtaumatautiriski(tupakoivilla)`, `keuhkosyöpäriski(tupakoivilla)`,
`krooninenmunuaistenvajaatoimintariski`, `tyypin2diabetesriski`, `alkoholimaksasairausriski`,
`sydän-javerisuonitautiriski`, the 8 `,vertailu` versions (also `rasvamaksatautiriski,vertailu`; no
`rasvamaksatautiriski` without it) and `metabolinenikä`, all with no unit.

The risks have no value in Kanta, only abnormality flags; the report gives risk groups compared with people of the
same age and sex, and the metabolic age is calculated from the disease risks (Terveystalo). `tyypin2diabetesriski` and
`sydän-javerisuonitautiriski` are mapped to the concepts of their % siblings, 36031264 Diabetes 8Y risk [Likelihood]
and 1988260 Cardiovascular disease 10Y risk [Likelihood] (the horizon is not stated: medium). The other 5 risks have no
concept in the target (MI, COPD, alcoholic liver disease; only other named calculators for lung cancer and CKD) and are
left UNDECIDED with their options. The 8 comparisons and `metabolinenikä` are left UNDECIDED with "Suggest IGNORE
(Calculated risk index, not measured)", the reason of `down-riski` and `t18-riski`. No side effects.

Result: 2 pairs MAPPED (38,195 records), 14 UNDECIDED (131,625 records; 9 of them Suggest IGNORE). NOT-MAPPED
16,007 -> 15,991. The commit message of `bcf6a10` says "9 ,vertailu" and "12 Suggest IGNORE": the right counts are 8
and 9.

## numeric-codes (`772b156`)

Pairs: the purely numeric TEST_NAMEs among the largest NOT-MAPPED pairs: `21622[ug/l]`, `11616[ug/l]`, `8836[]`,
`22083[]`, `21795[]`, `21550[]`, `21773[]`, `21586[]`, `8826[]`, `8656[]`-`8659[]`, `8633[]`-`8641[]`, `8819[]`,
`8824[]`.

None of the codes is in the national lab code list (THL code server, Kuntaliitto Laboratoriotutkimusnimikkeistö: active
codes 1001-7933): they are local codes of a sending lab, with no name in Kanta. `21622[ug/l]` and `11616[ug/l]` have the
trough values of tacrolimus (medians 8.1 and 8.0 ug/l, about 20 results per patient, KS AGREE with `b-tacro`), and the
neighbour `11615[ug/l]` has those of ciclosporin (median 118); ferritin (hint) is ruled out by the values and sirolimus
by the patient count. Both are mapped to 3026250 Tacrolimus [Mass/volume] in Blood (medium: the code itself is not
decoded). The 17 qualitative codes (POS/NEG series sharing their patients, like an antibody panel) and the 5 codes with
no result at all are left UNDECIDED: the analyte cannot be identified. No side effects.

Result: 2 pairs MAPPED (19,447 records), 22 UNDECIDED (49,693 records). NOT-MAPPED 15,991 -> 15,967. Still NOT-MAPPED
and next to the tacrolimus codes: `21622[]`, `11616[]` (BELOW only), `11615[ug/l]`, `21623[ug/l]`, `21624[ug/l]`.

## lab-tests-with-values (`93cd6d8`)

Pairs: `gt-cdt-ind[]`, `troponiini[ng/l]`, `iga/prealb[]`, `p-fs-mix[]`, `p-la2-mix[]`, `p-lam/m[]`,
`virtsansolujenhl7-siirtoon[e6/l]`, `otettujenpurkkien/putkienlkm[u]`.

`troponiini[ng/l]` names no troponin, but its reference range 0-15 ng/l and deciles 7-46 match the troponin T siblings
(`p-tnt[ng/l]`, `troponiinit[ng/l]`), not troponin I (ref <45): mapped to 3019800 Troponin T.cardiac (medium, KS AGREE).
`p-fs-mix[]` is the factor-sensitive aPTT 1:1 mix of the lupus anticoagulant panel whose other tests are mapped
(`p-fs`, `p-fsl-mix`, `p-la1-mix`): mapped to 1175700 aPTT.factor sensitive with 1:1 Pooled Normal Plasma (medium). The
target has no concept for the GGT-CDT index (`gt-cdt-ind`), the IgA/prealbumin ratio, the dRVVT confirm 1:1 mix
(`p-la2-mix`) or the LA mix ratio (`p-lam/m`): left UNDECIDED. `virtsansolujenhl7-siirtoon[e6/l]` does not say which
urine cell it counts; its values agree with epithelial cells (3000850, KS AGREE in the alternative scenario), but it is
left UNDECIDED with that option. `otettujenpurkkien/putkienlkm[u]` (number of tubes taken) is left UNDECIDED with
"Suggest IGNORE (Sample collection/processing code)", the reason of its unitless row. No side effects. Found on the
way: `s-gt-cdt[]` is mapped to 3003031 (CDT disialo %) but its values are the GGT-CDT index; `troponiini[]` is still
NOT-MAPPED.

Result: 2 pairs MAPPED (4,838 records), 6 UNDECIDED (54,533 records; 1 of them Suggest IGNORE). NOT-MAPPED
15,967 -> 15,959.

## lab-tests-no-values (`1e21d96`)

Pairs: 22 unitless codes with no values: `s-ige-pse`, `s-ige-sse`, `s-myosab`, `s-pdhab-o`, `s-puumavi`, `p-hbcfdn`,
`-rbaktnho`, `-borrnho`, `-aspeag`, `-hcgbsuh`, `-papilloomavirus(hpv),suurenriskin,dna-osoitus`, `s-lipalat`,
`fs-lipalat`, `p-ig`, `s-kilpirauhashormonit`, `s-ngmuut`, `-dnaex`, `li-vara`, `p-talt.kn`, `s-talt.kn`, `fs-ttpaka`,
`fs-tp-1`, all `[]`.

Panel orders and qualitative tests are mapped following the repo precedents (all medium): the allergen IgE screening
orders to 4018041 Allergen specific IgE (as `allergeeni,igevasta-aineet[]`), the lipids + ALAT orders to 1761868 Lipid
panel (the panel they contain, as in cbc-panel-orders), `s-kilpirauhashormonit` to 4261836 Thyroid panel, `p-ig` to
3044917 Immunoglobulin panel, `-rbaktnho` to 1176256 Atypical pneumonia pathogens NAA panel, `-borrnho` to 1091135
Borreliella sp DNA [Presence] in Specimen, `-aspeag` to 3036424 Galactomannan Ag in Specimen and the high-risk HPV DNA
code to 3032431 HPV 16+18+...+68 DNA [Presence] in Specimen. The target has no concept for the myositis Ab panel, PDH Ab
[Presence] (options 42868723 or 3016156 M2 Ab), Puumala IgG avidity or the free beta-hCG/hCG ratio, and `s-ngmuut` cannot
be decoded: left UNDECIDED. Seven codes are not results and are left UNDECIDED with "Suggest IGNORE": the biobank cfDNA
sample `p-hbcfdn` and the saved samples `p-talt.kn`, `s-talt.kn` and `li-vara` (spare CSF tube, national code 15001,
Pirha) as Sample collection/processing code, `-dnaex` (DNA isolation) as Procedure concept, not a measurement (as
`dna-uutos`), and the packages `fs-ttpaka` and `fs-tp-1` as Bundled test package. No side effects. Found on the way:
`s-aspeag[]` is on 3008536 Aspergillus sp Ab [Presence], but it is the antigen.

Result: 10 pairs MAPPED (28,037 records), 12 UNDECIDED (53,810 records; 7 of them Suggest IGNORE, 20,162 records).
NOT-MAPPED 15,959 -> 15,937.

## screens-packages (`141db0b`)

Pairs: `s-äitseul`, `s-äit-seul`, `tth-screennextgen`, `tth-scrcdt`, `tth-scrsup`, `tth-screenpethnextgen`, `tth-scrlaa`,
`tth-pakettia`, `laajatutkimuspaketti,mies`, `laajatutkimuspaketti,nainen`, `mbopak-7`, `b-crco`, `pt-utp-1`, all `[]`.

All are orders with no value. The maternity infection screen (`s-äit-seul`, whose component rows name HBsAg, HIV Ab and
Treponema pallidum Ab) is mapped to 1761394 Routine prenatal assessment panel as `s-äit-seula[]` and `äit-seula[]`
(medium), and `pt-utp-1` to 1002224 Polysomnography panel as `pt-utp-2[]` and `pt-utp-3[]` (low, the code is not
decoded). The target has no Chromium and cobalt panel in Blood (only Synovial fluid): `b-crco` is left UNDECIDED. The
occupational health screening and package orders, the comprehensive check-up packages and the metabolic syndrome
package `mbopak-7` have no stated content and are left UNDECIDED with "Suggest IGNORE (Bundled test package)", as
tark1/tark2; 4101715 General health panel (11 batch-mapped packages, `tth-pakettia(ilmanpaastoa)[]` among them) and
3661627 Serum metabolic panel are named as the options. No side effects. Found on the way: `tth-screen[]` (64,145
records) is on 21494755 Public health laboratory ask at order entry panel, which does not fit; `neuvola1[]` is IGNORE
while `-neuvola1[]` is MAPPED to 1761394.

Result: 3 pairs MAPPED (37,037 records), 10 UNDECIDED (51,725 records; 9 of them Suggest IGNORE, 48,012 records).
NOT-MAPPED 15,937 -> 15,924.

## samples-admin (`8d96b3e`)

Pairs: `b-bio-0`, `s-bio`, `b-bio`, `u-bio`, `bioneuvola`, `bio-nla-b`, `bio-nla-p`, `bio-nla-s`, `biopdna`, `b-edtanäy`,
`b-edta-näy`, `b-edta10ml`, `b-nil`, `b-auria10`, `-kskäynt`, `lisäpyyntö`, `pt-vainaja`,
`täydellinennimi:pt-näytteenotto0maksu,kierronulkopuolisetnäytteet`, `pt-konsulp`, `pt-vartig`, all `[]`.

All have no unit and no value. `b-nil` is the Nil (background) tube of the QuantiFERON IGRA: its flags N[2355] match the
TB antigen tubes `b-tb1[]` and `b-tb2[]` (N[2356]), and `b-nil,osatutkimus[]` is already on 1092385 Gamma interferon
background [Units/volume] in Blood, so it is mapped there (high). The other codes are not results and are left UNDECIDED
with "Suggest IGNORE": the biobank samples (including Auria Biobank `b-auria10`), the EDTA tubes and the zero sampling
fee as Sample collection/processing code (as `biopankkinäyte,veri,helsinginbiobankki[]`, `näyte[]`,
`pt-näytteenottomaksu(oletus)[]`), the visit, extra request and deceased codes as Non-test metadata/admin field (as
`lisävast[]`, `pt-lisälau[]`), and the pathology consultation `pt-konsulp` as Histology/pathology procedure.
`pt-vartig` could not be identified (no LongName, flag or Finnish source) and is left UNDECIDED. No side effects.

Result: 1 pair MAPPED (5,239 records), 19 UNDECIDED (155,168 records; 18 of them Suggest IGNORE, 152,353 records).
NOT-MAPPED 15,924 -> 15,904.

## pathology-procedures (`2881467`)

Pairs: `ts-padcolo`, `pt-eeg-tav`, `pt-eeg-3`, `pt-fdg-pet`, all `[]`.

None has a unit or a value. `ts-padcolo` is the histology of colonoscopy samples; the target has no Colon Pathology
biopsy report, so it is mapped to 40768804 Tissue Pathology biopsy report, as `ts-pad[]`, `ts-pad-1[]` and
`kolonoskopiakoepalat[]` (medium; the batch's in-target alternative). Its organ sister codes (`ts-padgast`, `ts-padbrea`,
`ts-padpros`) are MAPPED, and the code was mapped in INIT (to 3022145 Colonoscopy Study observation, the endoscopic
finding, not set back), while the free-text colonoscopy histology names are IGNORE. The EEG recordings and the FDG PET
are not lab results and are left UNDECIDED with "Suggest IGNORE (Diagnostic procedure, not lab test)", as `pt-enmg-2[]`
and `pt-psmapet[]`. No side effects.

Result: 1 pair MAPPED (77,083 records), 3 UNDECIDED (7,205 records; all Suggest IGNORE). NOT-MAPPED 15,904 -> 15,900.

## myositis-antibodies (`8361b9e`)

Pairs: `tif1y`, `-tif1y`, `s-tif1g-o`, `tif1y,vasta-aine`, `s-tif1y`, `sae1`, `-sae1`, `s-sae1-o`, `sae1,vasta-aine`,
`s-sae1`, `nxp2`, `-nxp2`, `s-nxp2-o`, `nxp2,vasta-aine`, `s-nxp2`, `mda5,vasta-aine`, `s-mda5`, `s-mi-2a`, `s-mi-2b`,
`s-ku72/86`, `s-kudosab`, `s-kudos,vasta-aineet`, `s-kudosvasta-aineet`, `s-leu-es`, `s-myosiittitutkimus,vasta-aineet`,
`myosiittitutkimus,vasta-aineet`, all `[]`.

The antibody codes are the results of one myositis line-blot panel (NEG/POS flags, no unit), with the same record counts
as `mda5`, `mi-2a`, `mi-2b`, already MAPPED to the Presence by Line blot concepts. TIF1-gamma is mapped to 42528593 and
SAE1 to 42529598 (Presence in Serum by Line blot; the methodless concepts are not in the target), and the extra orders of
MDA5, Mi-2 alpha/beta and Ku to the concepts of their siblings (high). NXP2 is left UNDECIDED: its only concept, 648947
NXP-2 Ab [Presence] in Serum or Plasma, is not in the target. The tissue autoantibody screen orders and the two myositis
panel orders have no result of their own and no panel in the target (UNDECIDED, as `s-myosab`). `s-leu-es` is likely a
leukocyte antibody order like `s-leu-eo` (3042733), but the abbreviation is not found in a Finnish catalogue (UNDECIDED).
No side effects.

Result: 15 pairs MAPPED (7,291 records), 11 UNDECIDED (7,411 records; none Suggest IGNORE). NOT-MAPPED 15,900 -> 15,874.

## microbiology-nat (`b53329e`)

Pairs: `-povnh`, `u-povnh`, `-zoonnho`, `infrsvnho`, `enrirsvnho`, `-infrpak`, `-ebvnh`, `yersinia`, `-agglut`, `s-virab`,
`f-cldivit`, `f-viruspatogeenit,nukleiinihappo(kval)`, `s-hephiv`, `li-mypnabm`, `li-tbeab`, `s-spnabvt`,
`s-transglutaminaasivasta-aineet`, `satks,haj`, all `[]`.

None has a value, only flags. Seven are mapped to the concepts of their siblings already MAPPED: the polyomavirus codes
to 1176173 BK virus + JC virus DNA [Presence] (as `povnh[]`; `u-povnh` medium, a kvant urine test), the influenza and RSV
panels `infrsvnho` and `-infrpak` (medium, NAA assumed) to 36203320 (as `-inabrsv[]`, `-infrsv[]`), the stool viral panel to
37021229 (as `f-virnho[]`), `f-cldivit` to 3032068 C. difficile toxin A+B (as `f-cldivtx[]`, medium) and `li-mypnabm` to
3016955 Units/volume in CSF (as its IgG sibling, medium). The other eleven are left UNDECIDED with their options: the zoonosis
order `-ZoonNhO` (HUS 20857, the agent named on the request), the rhino-entero-RSV panel (no 3-virus panel), `-ebvnh` (U/ml;
the Units/volume in Specimen concept is not in the target), bare `yersinia` (culture, PCR or antibody), `-agglut` (analyte
unknown), the virus, hepatitis+HIV, CSF TBE and 10-serotype pneumococcal orders (no panel in the target), tTG Ab with no Ig
class (IgA or IgG), and `satks,haj` (not identified). None is Suggest IGNORE. Source: the HUS virology request form. No side
effects.

Result: 7 pairs MAPPED (8,669 records), 11 UNDECIDED (12,832 records; none Suggest IGNORE). NOT-MAPPED 15,874 -> 15,856.

## values-and-genetics (`24e2f6a`)

Pairs: `b-gal[mmol/l]`, `-glutamyylitransferaasi-desialotransferriini-indeksi[]`, `b-cd8-positiivisett-lymfosyytit[e6/l]`,
`audit[]`, `saline[]`, `b-fibtem[]`, `c-solubl[]`, `s-hladsa[]`, `cyp4f2-`, `cyp3a5-`, `abcg2-geeninnukleotidivariaatiot,dna-tutkimus[]`,
`-genpyy[]`, `-genläh[]`, `botnia[]`.

The three long pharmacogenetic names are mapped to the concepts of their short codes `-cyp4f2`, `-cyp3a5`, `-abcg2` (same
genotype values and flags; high), the CD8-positive T cell count to 3001405 as `b-t-cd8[e6/l]` (same deciles; high), the FIBTEM
order to 40770392 Thromboelastography panel as `b-tem[]` and `b-rotem[]` (no FIBTEM panel in the target; medium), and blood
galactose in mmol/l to 3007783 Galactose [Mass/volume] in Blood with a new concept rule mmol/l -> mg/L x 180.16 (the target has
no Moles/volume in Blood concept; medium). The GGT-CDT index long name is left UNDECIDED as `gt-cdt-ind[]` (no index concept),
`s-hladsa` with its options (the combined donor-specific concept is not in the target), and `botnia` as not identified. Five are
UNDECIDED with Suggest IGNORE: `audit` (questionnaire score, as `mmse`), `saline` (negative control), `-genpyy` and `-genläh`
(ordering fields) and `c-solubl` (cytology cell block). No Finnish source was found for B -Galaktoosi or botnia. No side effects.

Result: 6 pairs MAPPED (5,665 records), 8 UNDECIDED (7,355 records; 5 Suggest IGNORE). NOT-MAPPED 15,856 -> 15,842.

## packages-2 (`1a69947`)

Pairs: `fs-pak-1`, `fs-pak-4`, `fs-mbopak9`, `tarkastuspaketti1`, `b-panel-s`, `-pakfin1`, `fs-tp-3`, `fs-tp-4`,
`s-äitiysneuvoloideninfektioseulontapaketti`, `vitascreen`, `väsymyslaaja`, `b-crcoti`, `s-liv2x10`,
`ultramaxtutkimusvastaanotolla`, all `[]`.

None has a unit or a value. The long name of the maternity clinic infection screen is mapped to 1761394 Routine prenatal
assessment panel, as its abbreviations `s-äitseul[]`, `s-äit-seul[]` and `s-äit-seula[]` (medium). The numbered
fasting-serum packages (`fs-pak-1`, `fs-pak-4`, `fs-tp-3`, `fs-tp-4`), the metabolic syndrome package `fs-mbopak9`, the
check-up package `tarkastuspaketti1` (the long form of `tark1`, which is IGNORE) and the fatigue work-up package
`väsymyslaaja` are left UNDECIDED with "Suggest IGNORE (Bundled test package)", as `fs-tp-1[]` and `mbopak-7[]`; 4101715
General health panel and 3661627 are named as options where they apply. `b-crcoti` is left UNDECIDED as `b-crco[]` (no
Cr+Co+Ti panel in Blood; components mapped on `b-cr`, `b-co`, `b-ti`), `s-liv2x10` with its options (36659620 Liver
diseases autoimmune Ab panel or 3009731 LKM Ab; code not decoded), and `b-panel-s`, `-pakfin1`, `vitascreen` and
`ultramaxtutkimusvastaanotolla` as not identified (no Finnish source found). No side effects.

Result: 1 pair MAPPED (973 records), 13 UNDECIDED (13,944 records; 7 of them Suggest IGNORE, 7,421 records). NOT-MAPPED
15,842 -> 15,828.

## samples-admin-2 (`1a35f53`)

Pairs: `b-biodna`, `s-biomam`, `b-biomam`, `b-biomamd`, `pt-biomam`, `s-biofmc`, `s-extra`, `s-pakkas`, `s-pakkask`,
`s-pakkasl`, `s-pakast5`, `b-edta`, `b-edta20ml`, `s-talt.kt`, `b-talt.kn`, `b-talt.kt`, `p-talt.kt`, `p-sitr3.8`,
`p-sit3.1`, `s-seerumn`, `s-seerumi`, `s-veriläh`, `s-verikoh`, `s-vet-koh`, `p-nkäs10`, `s-pisto2`, `u-käsma`,
`sp-pesu`, `pt-näytteensaapuminenjakäsittely`, `s-näytteenotto,veriviljely`, `pt-nottopä`, `huumn.otto`, `pt-erist`,
`sprkiirlis`, `-lisämaksukiireellisenäpyydetyllenäytteelle`, `pvlisäm`, `pt-lisäla2`, `-askirje`, `jäku`, `u-valvott`,
`pt-v`, `pt-miesl`, `yliannos`, `sms-1mak`, `-diagn.`, all `[]`.

None has a unit or a value. The biobank samples, stored and frozen samples, tubes, sampling, handling and fee codes are
left UNDECIDED with "Suggest IGNORE (Sample collection/processing code)" (30 pairs), as `b-bio[]`, `s-talt.kn[]`,
`b-edtanäy[]` and the IGNORE rows `näyte[]`, `näytteenotto[]`, `lisämaksukiireellisenäpyydetyllenäytteelle[]`; the
surcharge, statement, letter, isolation and diagnosis codes with "Suggest IGNORE (Non-test metadata/admin field)" (6),
as `kiirelisä[]`, `pt-lisälau[]`, `lisävast[]`; the blood exposure and needlestick panels (HIV/HBV/HCV, no such panel
in the target) with "Suggest IGNORE (Bundled test package)" (4). `jäku`, `pt-v`, `pt-miesl`, `yliannos` and
`sms-1mak` could not be identified (no LongName, value or Finnish source) and are left UNDECIDED. No side effects.

Result: 0 pairs MAPPED, 45 UNDECIDED (50,911 records; 40 of them Suggest IGNORE, 46,011 records). NOT-MAPPED
15,828 -> 15,783.

## procedures-2 (`968d3a2`)

Pairs: `ts-colseul`, `pt-luustog`, `pt-pol-eil`, `pt-syn`, `pt-eeg-ud2`, `pt-obd-his`, `pt-uvb`, `bl-bal`, all `[]`.

None has a unit or a value. `ts-colseul` is 6606 Ts-ColSeul, the histology of colonoscopy samples of colorectal cancer
screening (Keski-Suomi pathology instruction); it follows `ts-padcolo[]` (4764, non-screening) to 40768804 Tissue
Pathology biopsy report (medium). The bone scintigraphy `pt-luustog` and the sleep-deprivation EEG `pt-eeg-ud2` (KNF
6276) are left UNDECIDED with "Suggest IGNORE (Diagnostic procedure, not lab test)", as `pt-psmapet[]` and `pt-eeg-tav[]`;
the autopsy histology `pt-obd-his` and the UVB phototherapy `pt-uvb` with "Suggest IGNORE (Procedure concept, not a
measurement)", as `pt-obd-1[]`. `bl-bal`, a hospital-specific BAL group order of varying content, is left UNDECIDED with
its options (3044045 as `bl-bal-1[]`, or Bundled test package), `pt-pol-eil` with its options (1002224 Polysomnography
panel as `pt-pol[]`, or IGNORE as `pt-pol-as[]`; not in the national KNF list), and `pt-syn` as not identified. No side
effects.

Result: 1 pair MAPPED (1,635 records), 7 UNDECIDED (7,165 records; 4 of them Suggest IGNORE, 3,987 records). NOT-MAPPED
15,783 -> 15,775.

## microbiology-nat-2 (`44e4186`)

Pairs: `resbaktnho`, `respiratorisetbakteerit,nukleiinihaponosoitus(pcr)`, `respiratorisetbakteerit,nukleiinihappo(kval)`,
`respiratoristenbakteereidennukleiinihaponosoitus`, `-respiratoristenbakteeriennukleiinihaponosoitus`, `-inabrsnho`,
`-influenssaa,bjarsv-virus,nukleiinihappo`, `-influenssavirus,nukleiinihaponosoitus`, `influenssavirus,nukleiinihaponosoitus`,
`np-rino-entero-rs-virus,nukleiinihaponosoitus(kval)`, `-microsporumcanis/ferrugineumnho`,
`-microsporumcanis/ferrugineum,nukleiinihappo`, `-trichophytoninterdigitale/mentagrophytesnho`,
`-trichophytonschoenleinii/quinckeanumnho`, `-trichophytonschoenleinii/quinckeanum,nukleiinihappo`, `-tschnho`,
`microsporumspp.,nho`, `microsporumspp.,nukleiinihappo(kval)`, `trichophytonmentagrophytescomplex,nho`,
`mentagrophytescomplex,nukleiinihappo(kval)`, `trichophytonrubrumcomplex,nho`, `trichophytontonsurans,nho`, `pp-baktnh`,
`pp-bakteeri,nukleiinihappo(kvant),ientasku`, `cv-trinho`, all `[]`.

None has values. The respiratory bacteria nucleic acid panels follow `-rbaktnho[]` to 1176256 Atypical pneumonia pathogens
panel (medium); the influenza A, B and RSV tests go to the in-target panel 36203320 of `-inabrsv[]` (the batch had chosen an
out-of-target concept; high), and the influenza tests with no subtype to 40765199 as `-influenssavirus,nukleiinihaponosoitus.[]`.
The dermatophyte complex targets take the concepts of their siblings (high); the two-species targets take one species
concept, as there is no combined concept: canis/ferrugineum 3964758 M. canis (as `-mcannho[]`), interdigitale/mentagrophytes
3965321 T. mentagrophytes (as `trichophytonmentagrophytescomplex[]`; Käypä hoito counts the two as one finding), and
schoenleinii/quinckeanum 3964624 T. schoenleinii (medium). `cv-trinho` goes to 40760148 Fetal chromosome 13+18+21+X+Y
aneuploidy in Tissue, as `ts-trinho[]` (medium). Left UNDECIDED: the long name of EnRiRSVNhO (as `enrirsvnho[]`, no 3-virus
panel), the Microsporum spp. targets (no genus DNA concept) and the periodontal pocket bacteria PCR (no periodontal panel).
None is Suggest IGNORE. Reported: `respiratorisetbakteerit,nukl[]` stays on 1092116 Bacteria DNA, and `microsporumspp.[]` is
on a culture concept though it is likely a PCR target. No side effects.

Result: 20 pairs MAPPED (5,074 records), 5 UNDECIDED (936 records; none Suggest IGNORE). NOT-MAPPED 15,775 -> 15,750.

## pathology-codes (`564daf9`)

Pairs: `ts-colonoskopianäytteidenhistologinentutkimus`, `kolonoskopianäytteenhistologinentutkimus`,
`ts-kolonoskopianäyte,suolisto-syöpäseulonta`, `ts-kolonoskopianäyte,suolistosyöpäseulonta`,
`kolonoskopianäyte,suolistosyöpäseulonta`, `ts-fnab-p`, `3990ts-fnab`, `ts-ngssca1`, `9944ts-ngssca1`, `ts-ngsshs1`,
`sk-padnerv`, `lisävastaus,patologia`, `lisävastaus2,patologia`, `patologianlisävastaus1`, `ts-näytker`, `ts-patlask`,
`ts-abortti`, `4034ts-abortti`, `ts-rintasyövänennustekijätutkimus`, `ts-rintasyövänennustetekijätutkimus`, `ts-egfrish`,
`ts-vgh-ml`, `bm-vgh-ml`, all `[]`.

None has a unit or a value. The two colonoscopy histology free-text names are spellings of names that are IGNORE
(Histology/pathology procedure) and are left UNDECIDED with that Suggest IGNORE; the screening colonoscopy names are the
long name of Ts-ColSeul and follow `ts-colseul[]` to 40768804 Tissue Pathology biopsy report (medium). The FNAB codes
follow `ts-fnab[]` to 3043109 (3990 Ts-FNAB in the Kuntaliitto pathology list), the tissue NGS panels (9944 Ts-NGSsCa1,
Keski-Suomi instruction) go to 3049172 Sequence variation panel, `sk-padnerv` (6413 Sk-Ihohermotutkimus) to 40768443
Skin Pathology biopsy report as `sk-padihot[]`, and the pathology addenda to 3027805 as `patologianlisävastaus[]`.
`ts-näytker` (Sample collection/processing code) and `ts-patlask` (Non-test metadata/admin field) are Suggest IGNORE.
Left UNDECIDED with options: the abortion specimen dissection `ts-abortti` (tissue pathology concept or IGNORE as the
autopsy codes), the breast cancer prognostic factor study (40768793 or 4035726), `ts-egfrish` (no EGFR amplification
concept); `ts-vgh-ml` and `bm-vgh-ml` are not identified. Reported: `-lisävastauslaskutuskuitatullenäytteelle[]`
(an addendum billing code) is MAPPED to 3019284 Hepatitis B virus surface Ag. No side effects.

Result: 12 pairs MAPPED (2,787 records), 11 UNDECIDED (3,465 records; 4 of them Suggest IGNORE, 2,249 records).
NOT-MAPPED 15,750 -> 15,727.

## samples-admin-3 (`5a66ade`)

Pairs: `b-dnaex[]`, `b-dnaex[form]`, `b-edta-blo`, `p-edtapak`, `b-finngen`, `b-edtatutk`, `s-seer.tip`, `s-kemkäs`,
`ab-bio-0`, `sitrver3.8`, `s-talteen`, `pt-biopankkinäyte`, `näytteenot`, `b-edtaproj`, `b-edta5/4`, `s-pakkasn`,
`näytteenottoislab`, `s-10mlgeel`, `-lisävastaus2laskutuskuitatullenäytteelle`, `lisävastauslaskutuskuitatullenäytteelle`,
`-kiire`, `sjukhus`, `p-laboratorio`, `s-biol`, `biopctdna`, `paxgene`, all `[]` unless stated.

None has a value, only N flags or none. The DNA extraction, EDTA, citrate and gel tubes, frozen and saved samples, biobank
samples (bio series, FinnGen, PAXgene, ctDNA), sample handling and sampling codes are left UNDECIDED with "Suggest IGNORE
(Sample collection/processing code)" (20 pairs), as `b-edta[]`, `s-pakkas[]`, `s-talt.kn[]`, `b-bio[]`, `biopdna[]` and
the IGNORE rows `näyte[]`, `näytteenotto[]`, `s-prkäsit[]`; the urgency, location (`sjukhus`, Swedish for hospital) and
report billing codes with "Suggest IGNORE (Non-test metadata/admin field)" (4), as `kiire[]`, `pt-kiire[]`, `lisävast[]`.
`s-biol` rests on its batch group and name only (medium). `s-seer.tip` (702 records from 40 subjects) and
`p-laboratorio` could not be identified (no Finnish source found) and are left UNDECIDED. No side effects. Still
NOT-MAPPED, same kind: `verinäyte[]`, `b-edta2[]`, `p-edta2[]`, `s-extra2[]`, `s-vara[]`, `p-pbmcbio[]`, `li-bio[]`.

Result: 0 pairs MAPPED, 26 UNDECIDED (16,218 records; 24 of them Suggest IGNORE, 14,915 records). NOT-MAPPED
15,727 -> 15,701.

## lab-tests-with-values-2 (`85e88f1`)

Pairs: `s-glutamyylitransferaasi-desialotransferriini[]` and its GGT-CDT spellings (`:glutamyylitransferaasi-desialotransferriini-indeksi[]`,
`glutamyylitransferaasi-desialotransferriini-indeksi[]` and `[1]`, `glutamyylitransferaasi-desialotransferriini-indeks[]`,
`glutamyylitransferaasi-desialotransferriini,seerumista[]` and `[u/l]`, `glutamyylitransferaasi-desialortrasferriini[paketti]`,
`glutamyylitransferaasi-desialotransf.indeksi[]`), `s-ige-sse[u/ml]`, `s-ige-pse[u/ml]`, `wbc-largecellcount[e9/l]`,
`wbc-middlecellratio[%]`, `l-monosyytit+muut[%]`, `b-lymfosyytit,t-cd8-solut[e6/l]`, `p-proaika[s]`, `pt-gfre-cg[ml/min]`,
`s-tati[nmol/l]`, `[ug/l]`, `[]`, `b-mxa[ug/l]`, `[]`, `ly-tbspppd[]`, `[spot/e6lymfos]`, `[sp/e6lym]`, `[spot/e6ly]`, and the siblings
`troponiini[]`, `21622[]`, `11616[]`.

The rows with no value follow their unit rows (`troponiini[]` to 3019800 Troponin T, `21622[]` and `11616[]` to 3026250
Tacrolimus). The CD8 count follows `b-t-cd8[e6/l]` to 3001405, the prothrombin time in seconds `p-pt[s]` to 3034426, the
3-part differential mid cells (`l-monosyytit+muut`, `wbc-middlecellratio`) `l-mid[%]` to 3013727 Leukocytes other/Leukocytes,
and the large cell count (granulocytes) goes to 3035715. The allergen IgE results in u/ml go to 21492784 Miscellaneous
allergen IgE Ab [Units/volume] as `s-allige[u/ml]` (round 2: 4018041 of their `[]` rows has no unit and gave
MissingConversion). Left UNDECIDED, no concept in the target: the GGT-CDT index (as `gt-cdt-ind[]`), TATI (SPINK1), MxA protein,
the PPD-stimulated gamma interferon spot count, and the unindexed Cockcroft-Gault clearance `pt-gfre-cg[ml/min]` (option:
40771922 with a unit fix). None of the mapped pairs has enough values for the KS test; their deciles agree with the
siblings. No side effects. Reported: `s-gt-cdt[]` (the same GGT-CDT index) is MAPPED to 3003031 CDT disialo %.

Result: 10 pairs MAPPED (3,858 records), 19 UNDECIDED (5,504 records; none Suggest IGNORE). NOT-MAPPED 15,701 -> 15,672.

## packages-procedures-admin (`6a4662f`)

Pairs: `fs-pak-3`, `tarkastuspaketti3`, `fs-mbopak7`, `s-neulanpisto,altistunut`, `s-pisto1`, `tth-scrpet`,
`tth-screenlaajapethnextgen`, `pt-vitascr`, `fras,oksidatiivinenstressi`, `pt-fdgvpet`, `pt-eeg-ud`, `pt-lausklf`,
`pt-enmgbo2`, `pt-konsul`, `lähetefysikaaliseenhoitoon`, `lisälausuntotutkimukselle`,
`pt-lisälausuntoilmanlaboratoriotyötä`, `pt-valvot`, `kroon.inf.`, `s-tk-äpkl`, `pt-nainenl`, `pt-ttlaite`, `pt-klr-tau`,
and the pregnancy infection screen `s-infektioseulonta,raskaudenaikainen` with its spellings
`raskaudenaikaineninfektioseula,seerumista`, `s-raskaudenaikaisetinfektioseulonnat`,
`äitiysneuvoloideninfektioseulontapaketti`, `äitiysneuvoloideninfektioseulontapaketti,seerumista`, `s-äitiseul`,
`s-äitiseu`, all `[]`.

None has a unit or a value. The 7 pregnancy infection screen orders follow `s-äitseul[]`, `s-äit-seul[]` and
`s-äitiysneuvoloideninfektioseulontapaketti[]` to 1761394 Routine prenatal assessment panel (medium). The packages, screens
and needlestick panels are left UNDECIDED with "Suggest IGNORE (Bundled test package)" (7), as `fs-pak-1[]`,
`tarkastuspaketti1[]`, `fs-mbopak9[]`, `tth-screenpethnextgen[]`, `s-pisto2[]`; the PET, EEG and clinical physiology
statement with "Diagnostic procedure, not lab test" (3), as `pt-fdg-pet[]`, `pt-eeg-ud2[]`, `pt-ekgkons[]`; the botulinum
toxin treatment `pt-enmgbo2` with "Procedure concept, not a measurement", as `pt-uvb[]`; the consultation, referral and
statement codes with "Non-test metadata/admin field" (4), as `pt-lisälau[]`; the supervised sampling `pt-valvot` with
"Sample collection/processing code". `kroon.inf.`, `s-tk-äpkl`, `pt-nainenl` (option 4075941 Well women screening, as
`pt-nainenp[]`), `pt-ttlaite`, `pt-klr-tau` and `pt-vitascr` could not be identified (no Finnish source found) and are left
UNDECIDED with their options; `fras,oksidatiivinenstressi` (FRAS d-ROMs) has no concept in the target. No side effects.
Still NOT-MAPPED, same kind: `pt-näesiv[]`, `perus-screen[]`, `kroonineninfektio/y[]`, `pt-ttlait2[]`, `pt-vitascreen[]`,
`pt-valvottunäytteenotto[]`, the maternity screen component rows (`s-äit-seu,s-hbsag-gr[]` ...).

Result: 7 pairs MAPPED (1,472 records), 23 UNDECIDED (13,525 records; 16 of them Suggest IGNORE, 9,276 records).
NOT-MAPPED 15,672 -> 15,642.

## serology-microbiology-orders (`e0c7dec`)

Pairs: `s-kid10[]`, `s-ige-ps[]`, `s-ige-ss[]` and `[u/ml]`, `s-ige2ruo[u/ml]` and `[]`, `s-parvavi[]` and `[%]`, `li-borrabl[]`,
`f-tricna[]`, `-myhecp[]`, `f-virag[]`, `s-hepatiittib-virustutkimus,hbsag,hbcab,hbcab[]`,
`s-hepatiittib-virustutkimus,hbsab+hbcabjatarv.hbca[]`, `s-hepbc[]`, `sienvi,viljely(pintasieniviljely,sisältäävärjäyksen)[]`,
`nielunag(strepa+adeno)[]`, `-papilloomavirus,muukorkeanriskintyyppi[]`, `s-spnabnv[]`, `b-pseudomonasaeruginosa[]`,
`b-stenotrophomonasmaltophilia[]`, `b-meca/c-geeni[]`, `influenssaajab,cv19jarsvantigeeni(kval)[]`,
`p-hepatiittic,iggvasta-aineetjanukleiinihappo,(kvant)[]`, `u-leloag[]`, `p-iga+g+m[]`, `bm-aso2-qd[]`, `b-pcr-kim[]`.

None has enough values for the values tests. Fifteen follow MAPPED siblings or the only in-target panel of their content:
the allergen IgE screens go to 4018041 (as `s-ige-pse[]`, `s-ige-sse[]`) and their u/ml rows, with the food allergen
`s-ige2ruo`, to 21492784 (as `s-ige-sse[u/ml]` and `s-ruokaer`, same deciles); the other high-risk HPV type to 46236080
(as `muuhpvtyyppikuin16/18[]`, high); the positive blood culture PCR targets P. aeruginosa and S. maltophilia to the
non-probe NAA concepts of their Serratia sibling (high) and mecA/mecC to 37021134; the stool virus antigen order to
42529121 Adenovirus+Norovirus+Rotavirus Ag panel; the hepatitis B studies to 46237023 (as `s-hbvtut[]`), `s-hepbc` to
37019734 Hepatitis B and C panel; the superficial fungal culture to 3000494 (as `sienvi[]`); `p-iga+g+m` to 3044917 (as
`p-ig[]`). Left UNDECIDED, no concept in the target: Parvovirus B19 avidity, CSF Borrelia immunoblot without Ig class,
Trichomonas in stool, Strep A + adenovirus Ag, the 9 non-vaccine pneumococcal serotypes (as `s-spnabvt[]`), the 4-virus Ag
test, HCV Ab + RNA, L. longbeachae urine Ag, ASO-PCR MRD in bone marrow and chimerism in blood; `s-kid10` follows
`s-liv2x10[]` (not decoded) and `-myhecp` is not identified (no Finnish source found). None is Suggest IGNORE. No side
effects.

Result: 15 pairs MAPPED (5,619 records), 13 UNDECIDED (5,869 records; none Suggest IGNORE). NOT-MAPPED 15,642 -> 15,614.

## blood-gas-oximetry (`fe497c5`)

Pairs: the spot oximetry orders `ab-het-oks[]` (the largest NOT-MAPPED pair, 583 records) and `vb-hetoksi[]`, `ab-o2sat1[%]`,
`ab-o2sat2[%]`, `ab-happikyllästeisyys(hemoglobiinin,osuustoimin[%]`; the point-of-care components `ab-po2-vt[kpa]`,
`ab-pco2-vt[kpa]`, `ab-be-vt[mmol/l]`, `ab-happiosapaine-vt[]`, `ab-hiilidioksidiosapaine-vt[]`, `ab-happamuusaste-vt[]`,
`ab-aktuaalibikarbonaatti-vt[]`; the unitless or respelled rows `ab-emäsylimäärä[]`, `vb-standardibikarbonaatti[]`,
`ab-standardibikarbonaatti[]` and the gas analyser total Hb (`b-`, `ab-` and `vb-kokonaishemoglobiini...`, 4 rows); the gas
panel orders `verikaasuanalyysi,laaja,valtimoverestä[]`, `ab-verikaasuanalyysi(po2,pco2,ph,laskenta)[]`, `ab-vekapoc[]`,
`vb-vekapoc[]`, `cb-pedveka[]`, `ab-hetasel[]`, `vb-hetasel[]`, `vb-hetapäi[]`, `cb-heta-mi[]`, `cb-het+nak[]`.

All follow MAPPED siblings of the same code, unit or system. `ab-het-oks[]` goes to 3016502 Oxygen saturation in Arterial
blood, the arterial analogue of `vb-het-oks[]` (3024928; no oximetry panel in the target), and `vb-hetoksi[]` to 3024928
(medium). The `-vt` (vieritesti) components take the concepts of `ab-po2-vt[]`, `ab-pco2-vt[]`, `ab-be-vt[]`, `ab-ph-vt[]`
and `ab-hco3` (the kPa deciles agree), the unitless rows the concept of their unit row, and the `b-` gas analyser Hb
3000963 as `b-hb-vt[g/l]`. The panels go to the gas panel of their system (3019060, 3000991, 3022313) or to 1988420 for
the extended arterial order; `ab-hetasel[]` and `vb-hetasel[]` are low confidence (suffix `sel` not decoded). No Finnish
source found for `het-oks`; the decision rests on the repo data. No side effects. Still NOT-MAPPED, same kind: the `pb-`
gas components, `vb-gluk-vt[]`, the umbilical standard bicarbonates, `troponiini,pikatesti,veri[]`, `b-nakkrea[]`.

Result: 29 pairs MAPPED (2,274 records), 0 UNDECIDED. NOT-MAPPED 15,614 -> 15,585.

## samples-admin-4 (`007eddf`)

Pairs: `s-kubico` (the largest non-numeric NOT-MAPPED pair, 571 records), `verinäyte`, `provtagnin`, `b-edta2`, `p-edta2`,
`s-extra2`, `s-vara`, `p-pbmcbio`, `f-projekti`, `notto/eris`, `polikliininennäytteenotto`, `notto,tyks`, `li-talt.kn`,
`näytekulje`, `pt-nenänielunäytteenotto`, `u-näytk10`, `s-pakkasv`, `näytteenottomaksuvalinnanvapauskokeilu65v.`,
`valvottuvirtsanäytteenotto`, `varanäytepyyntö,seerumi`, `s-pakaste`, `pt-notto2`, `edta-veril`, `b-varaspr`, `li-bio`,
`eitullut`, `kiirgenlab`, all `[]`.

None has a unit or a value, only N flags or none. The generic, EDTA, extra, spare, frozen, saved and biobank samples
(`p-pbmcbio` as a biobank plasma + PBMC sample), the sampling, transport and sampling fee codes are left UNDECIDED with
"Suggest IGNORE (Sample collection/processing code)" (23), as `näyte[]`, `näytteenotto[]`, `notto[]`, `valv.notto[]`,
`pt-näytteenottomaksu(oletus)[]` (IGNORE) and `b-edta[]`, `s-extra[]`, `li-vara[]`, `s-pakkas[]`, `s-talt.kn[]`, `b-bio[]`;
the project, did-not-arrive and urgent genetics lab codes `f-projekti`, `eitullut`, `kiirgenlab` with "Non-test
metadata/admin field" (3), as `lisävast[]`, `kiire[]`. Medium decodings: `p-pbmcbio`, `f-projekti`, `u-näytk10`,
`b-varaspr`, `kiirgenlab`. `s-kubico` (495 subjects) could not be identified (no Finnish source found; a daptomycin
(Cubicin) level has no concept in the target) and is left UNDECIDED. No side effects.

Result: 0 pairs MAPPED, 27 UNDECIDED (11,136 records; 26 of them Suggest IGNORE, 10,565 records). NOT-MAPPED
15,585 -> 15,558.

## blood-bank (`8739e0d`)

Pairs: `e-luov-vr` (the largest non-numeric NOT-MAPPED pair, 538 records), `p-aboabg`, `p-aboabm`,
`b-sopivuuskoelaskutustavarten`, `p-vrabos`, `s-veriryhmävasta-aineet,tunnistus`,
`b-veriryhmä,vasta-aineet,tunnistus(nla-näytteet)`, `s-vrabtu1`, `b-abo-spr`, `aborh+kort`, `abovrab`,
`p-punasoluvasta-aineet,seulonta(kval)`, `b-veriryhmävasta-aineet,raskaudenaikaiset(äidin`, `e-aborhs`, `e-vrabosp`,
`aborhkortt`, `e-coombs,suora(kval)(polyspesifinen)`, `p-veriryhmävasta-aineet,tunnistus`,
`veriryhmävasta-aineet,tunnistus,lisänäyte`, `e-aborhgr`, `b-abojarh-veriryhmämääritysjavasta-aineiden`, `aborh`,
`punasoluvasta-aineidentunnistus(spr3408)`, `b-sopivuuskoe`, `b-vrab,tunnistus,spr`, `b-punasoluvasta-aine,tunnistus`,
`b-aborhab`, `b-veriryhmävasta-aineet,seulonta`, all `[]`.

None has a unit or a value. The blood group, antibody screen, antibody identification, typing + screen panel, crossmatch
and direct Coombs codes follow their MAPPED siblings (3003694, 3001079, 3036472, 3044649, 3004592, 3022907 as `e-aborh`,
`p-vrab-o`, `s-vrabtu`, `b-vr+vrab`, `b-verensopivuuskoe`, `e-coombp`); `b-abo-spr` goes to ABO only 3002529 (medium).
The anti-A + anti-B IgG and IgM titre orders `p-aboabg` and `p-aboabm` (their single titres already MAPPED) go to the
SNOMED 4013273 A,B blood group antibody identification (medium, no ABO antibody panel in the target). Seven `b-`/`e-`
codes on Serum or Plasma concepts get Ignore warning SpecimenMismatch, as `b-vrab-gr`, `b-vrabtu1`, `b-verensopivuuskoe`
and `e-allover`. `e-luov-vr` is left UNDECIDED (donor or released-unit blood group, 3004607 or 3000437; no Finnish source
found) and the crossmatch billing code `b-sopivuuskoelaskutustavarten` with "Suggest IGNORE (Non-test metadata/admin
field)". No side effects. Still NOT-MAPPED, same kind: the `sikiönrhd-veriryhmäsuojaustavarten` rows, `luov.seul.`,
`s-hla-luovuttajaspesifisetvasta-aineet`.

Result: 26 pairs MAPPED (2,459 records), 2 UNDECIDED (960 records; 1 of them Suggest IGNORE, 422 records). NOT-MAPPED
15,558 -> 15,530.

## fatty-acids-lipids (`1d464e1`)

Pairs: `fs-lipidit[mmol/l]` (the largest non-numeric NOT-MAPPED pair, 512 records), `fs-lipidit[form]`, `fs-lipidit[tehty]`;
the serum fatty acid profile in % of total fatty acids `eikosadieenihappo`, `dihomo-gamma-linoleenihappo`, `eikoseenihappo`,
`alfalinoleenihappo`, `omega3-rasvahappojenkokonaismäärä`, `omega6-rasvahappojenkokonaismäärä`, `palmitiinihappo`,
`palmitoleiinihappo`, `steariinihappo`, `gamma-linoleenihappo`, `myristiinihappo`, `oleiinihappo`, `stearidonihappo`, all `[%]`,
and `stearidonihappo[]`; the `s-` fatty acid ratios `s-omega-3-...`, `s-omega-6-...`, `s-tyydyttyneiden...`,
`s-kertatyydyttymättömien...`, `s-monityydyttymättömien...suhdekokon` (all `[%]`), `s-monityydyttymättömienrasvahappojensuhdekerta[]`
and `s-rasvahappotasapaino[]`.

The lipid panel order flags `fs-lipidit[form]` and `[tehty]` (no values) get a unitFix to no unit and join `fs-lipidit[]` on
1761868 Lipid panel, as `fs-lipidit[paketti]`. The fatty acid fractions are left UNDECIDED: the target has only `[Moles/volume]`
concepts for them (fraction concepts exist only for EPA, DHA, DPA, arachidonate and linoleate, already MAPPED), and Hecate
returned no fraction concept; `s-rasvahappotasapaino[]` (index 52-89) could not be identified (no Finnish source found).
`fs-lipidit[mmol/l]` holds the panel components mixed in one pair (deciles 0.94-5.6, about 4 results per subject): mapped to
1761868 it gives PropertyUnitMismatch, with no precedent to ignore it, so it is left UNDECIDED between the panel and IGNORE
(mixed pairs). No side effects. Still NOT-MAPPED, same panel: the `fp-` fatty acid profile rows (11-13 records each).

Result: 2 pairs MAPPED (62 records), 22 UNDECIDED (6,466 records; none Suggest IGNORE). NOT-MAPPED 15,530 -> 15,506.
