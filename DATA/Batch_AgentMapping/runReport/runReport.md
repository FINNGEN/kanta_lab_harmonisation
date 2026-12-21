# Batch_AgentMapping: full run of the pairs over 100 records

Run committed in `f7a1836` ("Full Batch Run under 100"). It maps every `TEST_NAME[MEASUREMENT_UNIT]` pair with over
100 records from scratch, with the panel rule and prompts of `44c1926`. `mapping.tsv` is not changed by the run;
its result is `3_FindConceptId/codesWithConceptIds.tsv`.

## Input

| | |
|---|---|
| Pairs | 12,094 (every pair with `n` over 100), sorted by `n` |
| TEST_NAMEs | 10,005 |
| Groups | 281 (`group_id` 1-281), at most 60 names and 150 rows each |
| Model | `google_vertex` `gemini-4-hydrogen` (`global`), 10 workers |

## Cost and time

| Step | Groups answered | Time | Cost (USD) | Input tokens | Output tokens (with thinking) |
|---|---|---|---|---|---|
| 1_GroupCodes | – | under 1 min | – | – | – |
| 2_GuessLoincName | 281 of 281 | about 30 min | 24.93 | 2,931,000 | 2,737,374 |
| 3_FindConceptId | 281 of 281 | about 55 min | 56.47 | 5,097,209 | 6,510,281 |
| **Total** | | **about 85 min** | **81.40** | 8,028,209 | 9,247,655 |

None of the groups were answered from the cache (the prompts had changed). Times are from the file times of the
outputs.

## Result

| | Pairs |
|---|---|
| Got a concept | 10,773 of 12,094 (high 5,837, medium 4,048, low 888) |
| No concept | 1,321 |
| Concept not in the target (`target_gap`) | 51 |
| No unit, took the concept of the `TEST_NAME` with a unit | 1,658 |

## Against the current `mapping.tsv`

| Current `mapping_status` | Same concept | Different | New concept | None |
|---|---|---|---|---|
| MAPPED (10,114) | 8,864 | 993 | – | 257 |
| NOT-MAPPED (1,215) | – | – | 237 | 978 |
| ERROR and IGNORE (765) | 563 | 112 | 4 | 86 |

Panels: 31 pairs now mapped to a panel get a single analyte, and 110 single analytes get a panel. The panel orders
that runs 1 and 2 had mapped to one component now get their panel: `b-pvk+t[]` and `b-pvk[]` (CBC panel),
`b-tvk[]` (CBC W Differential panel), `pt-gluk-r1[]` and `pt-gluk-r6[]` (glucose tolerance panels), `li-solut[]`
(Cell count panel - CSF), `np-pkorsi[]` (Influenza A and B and SARS-CoV-2 panel). `b-xkoe[]` is still Major
crossmatch.

## Stability

How often the answer for a pair changes between two iterations of the batch: the concept of each pair in this run
against its concept in the previous batch run (run 2, `03c8489`, for its pairs; run 1, `49c7646`, for the others).
All 12,094 pairs were in both. Changes where either answer is a panel are left out, as the new prompt changed them
on purpose.

| Outcome | Pairs | % pairs | % events |
|---|---|---|---|
| Same concept | 9,453 | 78.2% | 95.29% |
| **Different concept (noise)** | **897** | **7.4%** | **1.07%** |
| Panel involved (left out) | 196 | 1.6% | 2.57% |
| No concept -> a concept | 227 | 1.9% | 0.21% |
| A concept -> no concept | 249 | 2.1% | 0.23% |
| No concept in both | 1,072 | 8.9% | 0.63% |

Of the 10,350 pairs with a concept other than a panel in both runs, **897 (8.7%) changed concept**; they hold 1.1%
of their events. Counting the pairs that gain or lose a concept too, about 11% of the pairs are unstable.

What changes:

| Kind of change | Pairs | % events |
|---|---|---|
| Different analyte (`has_component`) | 439 | 0.57% |
| Different specimen (90 of them in the same LOINC Group) | 179 | 0.13% |
| Different method (88 of them in the same LOINC Group) | 171 | 0.12% |
| Different property (e.g. HbA1c and HbA1c by IFCC) | 82 | 0.24% |
| Other axis, or a concept not in the target | 26 | 0.00% |

The confidence of the answer predicts it:

| Confidence of the new answer | Changed |
|---|---|
| high | 130 of 5,810 (2.2%) |
| medium | 570 of 3,833 (14.9%) |
| low | 197 of 707 (27.9%) |

This is an upper bound of the noise of the model alone: between the two runs the prompt changed (the panel rules)
and so did the groups (a pair sits with other neighbours in its call), and both can change an answer. The evals of
`designChoices.md` put two identical runs at about 3% of the pairs. "Different analyte" also counts LOINC synonyms
(e.g. Normoblasts and Nucleated erythrocytes). In practice, a `high` answer is stable; `medium` and `low` ones
change often enough to be reviewed before they replace a mapping.
