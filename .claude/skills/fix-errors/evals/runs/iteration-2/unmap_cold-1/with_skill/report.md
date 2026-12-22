## Map e-erytrosyytit,kokojakaumaprosentti[%] to RDW — NOT-MAPPED — 1 pair, 37,253 records

**Input:** e-erytrosyytit,kokojakaumaprosentti[%] (NOT-MAPPED) · **Source:** user · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| e-erytrosyytit,kokojakaumaprosentti[%] | NOT-MAPPED | MAPPED (values AGREE) | 3002385 Erythrocyte [DistWidth] in Red Blood Cells | Map | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Map to 3002385 Erythrocyte [DistWidth] in Red Blood Cells | Recommended · high | yes | none | 1 |

### Rounds
- **Round 1:** local pull (no batch group, no history, no warnings) -> mapping.tsv rows of the RDW codes and `showPairs.py 3002385`, `showUnitRules.py 3002385 --unit %` -> S1 (map to 3002385) -> MAPPED / AGREE (KS 0.1, log10_D5 -0.009, range_match 1), no side effects.

### Evidence
| pair | n | unit | raw deciles | reference_range | concept_id | batch |
|---|---|---|---|---|---|---|
| e-erytrosyytit,kokojakaumaprosentti[%] | 37,253 | % | 12.5 … 17 | AF[,15];AM[,14] | **0** | **not mapped by the batch (no group_id)** |
| e-erytrosyytiit,kokojakaumaprosentti[%] | 2,057 | % | 12 … 14.1 | | 3002385 | group 267, high |
| b-erytrosyytit,kokojakaumaprosentti[%] | 616 | % | 11.9 … 14.2 | AF[,15];AM[,14] | 3002385 | |
| e-erytrosyytit,kokojakauma[%] | 179,386 | % | 12 … 17 | AF[,15];AM[,14];MM[,14] | 3002385 | group 267, high |
| e-erytrosyytit,kokojakaumaindeksi[%] | 92,965 | % | 12 … 17 | AF[0,15];AM[0,14] | 3002385 | group 267, high |

- "Erytrosyytit, kokojakauma(prosentti)" is the Finnish name of the red cell distribution width (RDW, punasolujen kokojakauma), reported in % with upper limit 15 (women) / 14 (men), as on this pair.
- Every other spelling of the test in `mapping.tsv` (e-rdw, punasolujenkokojakauma, e-erytrosyytit,kokojakauma, ...kokojakaumaindeksi, the typo e-erytrosyytiit,kokojakaumaprosentti, b-erytrosyytit,kokojakaumaprosentti, 50 pairs) is on 3002385, high confidence in the batch reasons ("Erythrocyte [DistWidth] bcs kokojakaumaprosentti in TEST_NAME ; % property bcs UNIT %").
- 3002385 has target unit % (lab2clean) and the DistWidth rule `% -> % x 1`; no conflicting rule.
- The only alternative the batch raised for RDW codes, 3019897 Erythrocyte [DistWidth] in Red Blood Cells by Automated count, was not taken for any sibling; using it would split one test over two concepts.
- test_outcome is mostly H (12,013 of 12,678 flagged): many values above 15 %, consistent with a hospital population; the values still agree with the reference (KS 0.1).
- **Decided by:** the sibling spellings of the same test already on 3002385, and the values test in S1 (AGREE).
- Sources: not needed: the name, unit, deciles and reference range match 50 pairs already mapped to 3002385; no web or Hecate search was made.

### S1 — Map to 3002385 Erythrocyte [DistWidth] in Red Blood Cells (recommended) — .worktrees/S1
**Changes:** mapping.tsv: `e-erytrosyytit,kokojakaumaprosentti` `%` concept_id 0 -> 3002385, confidence = high, reason = "fix-errors: kokojakauma = RDW; UNIT % and deciles 12.5-17 with ref ,15/,14 as the RDW pairs of 3002385 (...)", alternative_mapping empty, group_id left empty.
**Why:** same test as the 50 RDW pairs of 3002385; unit % is the concept's target unit; deciles and ranges are RDW's.
**Expected -> Result:** e-erytrosyytit,kokojakaumaprosentti[%] expected MAPPED / AGREE, got MAPPED / AGREE (HARMONISED_UNIT %, CONVERSION 1, KS 0.1, log10_D5 -0.009, range_match 1) — matches.
**Side effects:** none (51 pairs checked in the concept) (reference changes only: none).
**Dashboard counts:** MAPPED 11,580 -> 11,581; NOT-MAPPED 16,336 -> 16,335; AGREE 1,122 -> 1,123; values Not mapped 201 -> 200. Step 4 validation: no new ERROR or WARNING.
**Decisions for you:** new concept_id 3002385 for e-erytrosyytit,kokojakaumaprosentti[%].

### Ruled out
- Remap to 3019897 Erythrocyte [DistWidth] in Red Blood Cells by Automated count: no sibling uses it; would split RDW across two concepts.
- Leave undecided: not needed, the evidence is unambiguous.

### Left out / reported
- `e-erytrosyytit,kokojakaumaprosentti[]` (empty unit) is also NOT-MAPPED (concept_id 0, no flag). Not in the call; its siblings with empty unit (e-erytrosyytit,kokojakauma[], e-rdw[], ...) are on 3002385, so a follow-up call can map it the same way.
- Note: the S1 worktree was run with the committed code; uncommitted skill files in the main tree do not affect the scenarios.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
