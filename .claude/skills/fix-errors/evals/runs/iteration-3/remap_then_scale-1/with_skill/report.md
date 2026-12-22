## Venous methemoglobin in % on a decimal-fraction concept — PropertyUnitMismatch — 1 pair, 66,702 records

**Input:** vb-hb-met[%] (ERROR:PropertyUnitMismatch) · **Source:** user (dashboard) · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| vb-hb-met[%] | ERROR:PropertyUnitMismatch | MAPPED / AGREE | 3024889 Methemoglobin/Hemoglobin.total in Venous blood | Remap + Fix conversion (delete concept rule 3024889 % -> % x1000) | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Remap to 3024889 and delete the wrong concept rule `3024889 % % 1000` | Recommended · high | yes for the pair (script prints "no" only because sibling vb-methemoglobiini[%] goes DISAGREE -> WARNING, an improvement) | vb-methemoglobiini[%] DISAGREE -> WARNING (conversion 1000 -> 1, wanted) | 2 |
| S2 | 1 | Remap to 3024889 only | Not recommended (tested for completeness) | script says yes, but the pair lands DISAGREE (x1000, log10_D5 = 3) | none | 1 |

### Rounds
- **Round 1:** repo only (showPairs, showWarnings, showHistory, showGroup --full, findConcepts methemoglobin, showUnitRules on 42869634 and 3024889). showUnitRules on the remap target showed the concept rule `3024889 % -> % x1000` overriding the property rule `Mass fraction % -> % x1` (CONFLICT, 10^3), which already makes the venous sibling vb-methemoglobiini[%] DISAGREE (log10_D5 = 3). So the remap and the rule fix were tested together (S1), with the remap alone (S2) as a control. -> S1 MAPPED / AGREE; S2 MAPPED / DISAGREE (x1000). Settled in one round.

### Evidence
| pair | status | concept | property | n | raw deciles | reference_range | CONVERSION |
|---|---|---|---|---|---|---|---|
| vb-hb-met[%] | ERROR:PropertyUnitMismatch | 42869634 Methemoglobin/Hemoglobin.total **[Pure mass fraction]** in Venous blood | **Decimal mass fraction** | 66,702 | 0.2 … 1.1 | [0,2] | (none) |
| vb-methemoglobiini[%] | MAPPED / DISAGREE | 3024889 Methemoglobin/Hemoglobin.total in Venous blood | Mass fraction | 17,874 | 0.3 … 1.0 | [0,1] | **1000** |
| vb-hb-met[] | MAPPED | 3024889 | Mass fraction | 341 | – | [0,2] | – |
| ab-hb-met[%] | MAPPED | 3006217 (arterial) | Mass fraction | 319,219 | 0.1 … 1.1 | [0,2] | 1 |
| b-hb-met[%] | MAPPED / AGREE | 3007930 (blood) | Mass fraction | 83,981 | 0.4 … 1.5 | [,2]/[,3] | 1 |

- Deciles 0.2–1.1 with range [0,2] are methemoglobin in percent (normal < 1.5–2 %). 42869634 is the LOINC "Pure mass fraction" (decimal, 0–1) concept: the Decimal mass fraction property has no rule for `%` at all, and none of its concepts has a Kanta pair.
- The batch row of vb-hb-met[%] has no confidence and no reason (`-`), while every other methemoglobin pair of batch group 88 has a high-confidence reason and sits on the `Mass fraction` concepts of LOINC Group 40653325 (arterial 3006217, blood 3007930, venous 3024889). The other venous methemoglobin pairs (vb-methemoglobiini[%], vb-hb-met[], vb-methemoglobiini[]) are on 3024889.
- The concept rule `3024889 % % 1000` (unitHarmonisation.tsv) overrides the property rule `Mass fraction % % 1` with a factor 10^3 and makes vb-methemoglobiini[%] DISAGREE (KS 0.9, log10_D5 = 3, harmonised range [0,1000]). A rule that only repeats the property rule with another factor is deleted (references/errors.md). The remap alone (S2) carries that factor to vb-hb-met[%] (DISAGREE, log10_D5 = 3).
- History: both rows date only from the base commit; no CIRCLE.
- **Decided by:** the deciles and unit against the property of the concept, the batch group's venous methemoglobin pairs on 3024889, and the showUnitRules conflict on 3024889; confirmed by S1 (KS 0.1, log10_D5 0, range_match 1).
- Sources: not needed: the error is about a concept's property and a pure 10^3 factor, and the repo siblings of the same test agree on the concept with matching deciles and ranges.

### S1 — Remap to 3024889 and delete the x1000 concept rule (recommended) — .worktrees/S1
**Changes:**
- mapping.tsv: `vb-hb-met[%]` concept_id 42869634 -> 3024889; confidence `high`; reason `fix-errors: % with deciles 0.2-1.1 and range [0,2] is a percent Mass fraction, not the Decimal mass fraction (0-1) of 42869634 (no rule for %); the other venous methemoglobin pairs of group 88 (vb-methemoglobiini[%], vb-hb-met[]) are on 3024889`; alternative_mapping `42869634 Methemoglobin/Hemoglobin.total [Pure mass fraction] in Venous blood: decimal fraction, would need %->decimal and has no Kanta pair`.
- unitHarmonisation.tsv: delete `3024889	%	%	1000` (the property rule `Mass fraction	%	%	1` applies).
**Why:** % is a Mass fraction in percent; 3024889 is the venous concept of the same Group the other methemoglobin pairs use; the concept rule is a 10^3 error that the property rule already covers correctly.
**Expected -> Result:** vb-hb-met[%] MAPPED/AGREE -> MAPPED/AGREE (matches; KS 0.1, log10_D5 0, range_match 1). vb-hb-met[] MAPPED -> MAPPED (matches). vb-methemoglobiini[%] expected AGREE, got WARNING (differs): the values now agree (KS 0.9 -> 0.1, log10_D5 3 -> 0), the remaining warning is a range one: its lab reference range is [0,1] against the Group's [0,2] (range_match 0), the same kind of difference ab-methemoglobiini[%] [0,1] already shows in HEAD. compareWithHead prints "Fixed: no" for this reason only; the case pair is fixed.
**Side effects:** vb-methemoglobiini[%] CONVERSION 1000 -> 1, DISAGREE -> WARNING (wanted: the rule was wrong). (reference changes only: ab-hb-met[%] WARNING -> AGREE as the venous pairs join the Group reference with correct values.)
**Dashboard counts:** ERROR 622 -> 621; MAPPED 11,580 -> 11,581; AGREE 1,121 -> 1,123; DISAGREE 10 -> 9; Not mapped 201 -> 200. Warnings removed: PropertyUnitMismatch and MissingConversion of vb-hb-met[%], ValuesMismatch of vb-methemoglobiini[%], RangesMismatch of ab-hb-met[%].
**Decisions for you:** (1) new concept_id 3024889 for vb-hb-met[%] (Remap from 42869634); (2) deletion of the concept rule `3024889 % % 1000`, which also changes vb-methemoglobiini[%] (17,874 records, conversion 1000 -> 1).

### S2 — Remap to 3024889 only (not recommended, tested for completeness) — .worktrees/S2
**Changes:** mapping.tsv: the same row as S1; unitHarmonisation.tsv unchanged.
**Expected -> Result:** vb-hb-met[%] MAPPED/DISAGREE -> MAPPED/DISAGREE (matches: CONVERSION 1000, log10_D5 = 3, range_match 0); vb-methemoglobiini[%] stays DISAGREE (matches).
**Side effects:** none. compareWithHead prints "Fixed: yes" because a newly MAPPED pair's values problem counts as "brought out", but the values are wrong by 10^3: it only moves the problem from the mapping to the values.
**Decisions for you:** new concept_id 3024889 for vb-hb-met[%].

### Ruled out
- Keep 42869634 and add a rule `Decimal mass fraction % -> % 1` (Add conversion): the concept is the decimal (0–1) LOINC variant, no Kanta pair uses it, and it is a different Group (40653324) from all the other methemoglobin pairs; it would split venous methemoglobin over two concepts.
- Ignore warning PropertyUnitMismatch: the unit and the concept's property really disagree.
- Fix unit: % is right for the deciles and ranges.
- Ignore mapping / lost ignore: no sibling of group 88 is IGNORE; vb-hb-met[] on 3024889 is MAPPED.
- Add the rule to 3024889 as a concept rule x1 instead of deleting: equivalent to deleting (the property rule gives x1); deleting is preferred, as a concept rule that only repeats the property rule is removed.

### Left out / reported
- vb-methemoglobiini[%] keeps a RangesMismatch WARNING in S1 (lab range [0,1] vs Group [0,2]); values agree. A separate case (Ignore warning RangesMismatch after review), not fixed here.
- Same batch group, same kind of error, not in this call: ab-hbo2[%] (42869594) and vb-hbo2[%] (42869591) are ERROR:PropertyUnitMismatch on the "[Pure mass fraction]" oxyhemoglobin concepts (batch: the plain concepts were not in the candidate list); b-hb[e9/l] ERROR:PropertyUnitMismatch (unit typo, deciles are g/l). Suggested as next cases.
- Possibly suspicious rule seen in passing, not checked: `44816559 mg/l ug/L 703*X+0` in unitHarmonisation.tsv.
- The scenarios ran the committed code (the repo had no uncommitted changes).

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
