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
