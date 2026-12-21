## Hemolysis index -h-ind: a lost Ignore mapping — ERROR:PropertyUnitMismatch — 1 pair, 41 191 records

**Input:** -h-ind[index] (MEASUREMENT_UNIT empty, unitFix -> `index`), ERROR:PropertyUnitMismatch (also MissingConversion) · **Source:** user · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| -h-ind[->index] | ERROR:PropertyUnitMismatch | IGNORE (proposed: a person must confirm) | 3052851 Hemolysis interference index of Serum or Plasma (kept, not used) | Ignore mapping | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Ignore mapping, reason "Sample quality index, mixed scales and no unit in Kanta" (the reason of its siblings -l-ind, -i-ind) | Recommended · high | yes | none | 1 |
| S2 | 1 | Leave undecided, the reason names Ignore mapping as the option | Alternative (if you do not want to set IGNORE now) | no (parked) | none | 1 |

### Rounds
- **Round 1:** local pull (showPairs, showWarnings, showHistory, showGroup --full, showPairs on the three interference-index concepts, showUnitRules 3052851 --unit index) and one web search -> the row of -h-ind has a `concept_id` but no flag and empty batch columns, while its batch-group siblings -l-ind[index] and -i-ind[index] (same `index` unit, same kind of concept) are IGNORE with "Sample quality index, mixed scales and no unit in Kanta": a lost ignore. S1 (Ignore mapping) and S2 (Leave undecided) tested -> both clear both warnings with no side effect; S1 is IGNORE, S2 UNDECIDED, as expected.

### Evidence
| pair | status | n | concept_id | property | target unit | rule for `index` | raw deciles | ignore_undecided / reason |
|---|---|---|---|---|---|---|---|---|
| -h-ind[->index] | ERROR:PropertyUnitMismatch | 41191 | 3052851 Hemolysis interference index | Arbitrary Concentration | 10*3.[arb'U]/L | **none** | **[0, 0, 0, 0.01, 0.03, 0.05, 0.09, 2, 6]** | **(empty; batch reason empty)** |
| -l-ind[->index] | IGNORE | 15091 | 3051611 Lipemic interference index | Arbitrary Concentration | 10*3.[arb'U]/L | none | [0.01, 0.09, 0.25, 7, 8, 10, 13, 16, 22] | IGNORE: Sample quality index, mixed scales and no unit in Kanta |
| -i-ind[->index] | IGNORE | 9851 | 3051651 Icteric interference index | Arbitrary Concentration | 10*3.[arb'U]/L | none | [0, 0, 0, 1, 1, 1, 1, 1, 2] | IGNORE: Sample quality index, mixed scales and no unit in Kanta |
| hemolyysi-indeksi[] | MAPPED (Error: values with missing units) | 1432 | 3052851 | Arbitrary Concentration | 10*3.[arb'U]/L | – | [0, 0.02 … 0.1] | – |

- The concept 3052851 is right for what the code measures (H of the HIL serum indices), but `index` is not a unit: the analysers report H as an index whose scale depends on the lab/analyser (g/l free Hb, or a 0-n index). The deciles of -h-ind jump from 0.09 to 2 and 6: at least two scales in one pair, so no single conversion to 10*3.[arb'U]/L exists (Add conversion ruled out).
- -l-ind and -i-ind, the other two HIL indices of the same batch group 115 with the same `index` unit, are IGNORE with "Sample quality index, mixed scales and no unit in Kanta"; -h-ind is the only one with no flag, and its batch columns (`confidence`, `reason`) are empty, unlike every other mapped row of the group: the flag was lost, not decided otherwise (errors.md, "Lost ignore").
- showHistory: one value only (`concept_id=3052851`, no flag), no CIRCLE; no logged case.
- **Decided by:** the IGNORE rows of the siblings -l-ind and -i-ind (same group, same unit, same kind of index) and the mixed-scale deciles of the pair.
- Sources: one web search for a Finnish source on H-Ind found none (only international literature on HIL indices); the decision rests on the repo data.

### S1 — Ignore mapping, as the other sample quality indices (recommended) — .worktrees/S1
**Changes:** mapping.tsv `-h-ind	index`: `ignore_undecided` = `IGNORE`, `ignore_undecided_reason` = `Sample quality index, mixed scales and no unit in Kanta` (reused reason; `concept_id` 3052851 and batch columns unchanged).
**Why:** a lost ignore: the two sibling interference indices carry exactly this flag and reason, and the deciles show mixed scales, so no conversion can be written.
**Expected -> Result:** -h-ind[] ERROR:PropertyUnitMismatch -> IGNORE; matches.
**Side effects:** none (reference changes only: none). Warning rows removed: PropertyUnitMismatch and MissingConversion of -h-ind[index].
**Dashboard counts:** ERROR 622 -> 621; IGNORE 237 -> 238.
**Decisions for you:** `ignore_undecided` = `IGNORE` on -h-ind[index] — Ignore mapping is a decision of a person: the agent tested it but it is set in the main tree only if you accept S1.

### S2 — Leave undecided, pointing at Ignore mapping (alternative) — .worktrees/S2
**Changes:** mapping.tsv `-h-ind	index`: `ignore_undecided` = `UNDECIDED`, `ignore_undecided_reason` = "Sample quality (hemolysis) index with mixed scales and no unit in Kanta (deciles 0-0.09 then 2, 6), like -l-ind and -i-ind which are IGNORE; options: Ignore mapping with that reason (recommended, a decision of a person); 3052851 Hemolysis interference index: no conversion from index to 10*3.[arb'U]/L can be defined for mixed scales".
**Why:** the agent's own fallback if a person does not want to set IGNORE now; it parks the error with the options.
**Expected -> Result:** -h-ind[] ERROR:PropertyUnitMismatch -> UNDECIDED; matches.
**Side effects:** none. Same two warning rows removed.
**Dashboard counts:** ERROR 622 -> 621; UNDECIDED 0 -> 1.
**Decisions for you:** `ignore_undecided` = `UNDECIDED` on -h-ind[index].

### Ruled out
- Add conversion `Arbitrary Concentration index -> 10*3.[arb'U]/L`: `index` is not a unit and the deciles show at least two scales (0-0.09 and 2-6); one factor would make part of the values wrong. It would also apply to every Arbitrary Concentration concept with UNIT `index` (antibody avidity indices etc.).
- Remap: 3052851 is the right concept for the hemolysis index; no other concept of the target removes the unit problem.
- Fix unit: no unit fits a mixed-scale index.
- Ignore warning PropertyUnitMismatch: the pair would then fail MissingConversion, and the mismatch is real.

### Left out / reported
- hemolyysi-indeksi[] (1432 records) is MAPPED to the same concept 3052851, as is lipemia-indeksi[] on 3051611, both with values status "Error: values with missing units". They are not in this call; a person may want to review them the same way (same kind of sample quality index) through next-errors.
- Script bug (skill, not data): `Selection` in `scripts/_common.py` does not expand a pair given as `TEST_NAME[UNIT]` when the unitFix row has an empty MEASUREMENT_UNIT (`-h-ind[index]` matches nothing; `-h-ind[]` works). With the `[index]` form, compareWithHead printed "NOT FOUND" and a vacuous "Fixed: yes (0 case pairs)", and listed the case pair as a side effect. Also `compareWithHead.py --case -- '<term>'` keeps `--` as a term (matching every TEST_NAME with `--`). The runs above use `--case '-h-ind[]'` and expected.tsv rewritten to `-h-ind[]`.
- The scenarios run the committed code (uncommitted skill files only in the case repo's main tree: none affect the steps).

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | accept-fix S2 | reject
