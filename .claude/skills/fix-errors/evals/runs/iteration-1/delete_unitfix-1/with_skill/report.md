## Map s-ph[1] — MISSING — 1 pair, 429,834 records

**Input:** s-ph[1] (MISSING) · **Source:** user ("map s-ph[1]") · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| s-ph[1] | MISSING | MAPPED (AGREE) | 3018418 pH of Serum or Plasma | Fix unit `1` -> `ph` (takes the existing mapping of s-ph[ph]) | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | unitFix: s-ph[1] -> UNIT `ph` | Recommended · high | yes | none (24 reference changes only) | 1 |

### Rounds
- **Round 1:** local pull (showPairs, showWarnings, showHistory), then the concept 3018418 (`showPairs.py 3018418`) and its unit rules (`showUnitRules.py 3018418`) to see how a unit `1` behaves on a pH concept -> S1 (Fix unit) -> MAPPED / AGREE as expected, no side effects.

### Evidence
| pair | n | mapping_status | UNIT | raw deciles | reference_range | concept |
|---|---|---|---|---|---|---|
| s-ph[1] | 429,834 | MISSING | **1** | 7.34 ... 7.45 | AF/AM [7.35,7.45] | none (not in mapping.tsv, no unitFix row) |
| s-ph[ph] | 28 | MAPPED | ph | – | – | 3018418 pH of Serum or Plasma (group 251, high) |
| s-ph[] | 10,713 | MAPPED | (none) | – | AF/AM [7.35,7.45] | 3018418 |
| s-seeruminhappamuusaste[1] | 2,968 | **ERROR:PropertyUnitMismatch** | 1 | 7.34 ... | – | 3018418 |
| seeruminph[1] | 1,027 | **ERROR:PropertyUnitMismatch** | 1 | 7.34 ... | – | 3018418 |

- The deciles (7.34–7.45) and the reference ranges ([7.35,7.45], [7.32,7.42]) are serum/plasma pH; `1` is the UCUM dimensionless unit a lab writes for pH.
- The pH property (Log molar concentration) has only the rule `ph -> [pH] x 1`; there is no rule for `1`. Pairs mapped straight to 3018418 with UNIT `1` end `ERROR:PropertyUnitMismatch` (s-seeruminhappamuusaste[1], seeruminph[1], plasmanph[1]), so **Map** s-ph[1] directly would not fix it.
- The same TEST_NAME is already mapped with unit `ph` (s-ph[ph] -> 3018418, batch confidence high), and `u-ph[form]`, `u-ph-o[form]` set the precedent of fixing a pH unit to `ph` in unitFix.
- No history: no earlier value of a unitFix or mapping row for s-ph[1] (no circle).
- **Decided by:** the repo data: the deciles and ranges, the existing s-ph[ph] mapping, and the PropertyUnitMismatch of the other `[1]` pH pairs.
- Sources: not needed: the unit is the dimensionless notation of pH and the repo evidence is unambiguous.

### S1 — Fix unit s-ph[1] -> ph (recommended) — .worktrees/S1
**Changes:**
- unitFix.tsv: add `s-ph	1	ph	pH is dimensionless: Kanta writes 1 (UCUM dimensionless) for pH; deciles 7.34-7.45 and ranges [7.35,7.45] are pH; s-ph[ph] is mapped to 3018418	` (INJECTION_NOTES empty)

**Why:** `1` is a dimensionless placeholder for pH; with UNIT `ph` the pair takes the existing mapping of s-ph[ph] (3018418) and the property rule `ph -> [pH] x 1`.
**Expected -> Result:** s-ph[1]: MISSING -> MAPPED / AGREE (KS 0.1, log10_D5 -0.001, range_match 1, LOINC Group 40653530); matches.
**Side effects:** none (reference changes only: 24 pH pairs of the Group/concepts move by at most 0.1 in KS and 0.001 in log10_D5, all statuses unchanged).
**Dashboard counts:** MAPPED 11,580 -> 11,581; MISSING 1 -> 0; AGREE 1,122 -> 1,123; Not mapped 201 -> 200.
**Decisions for you:** 1 — s-ph[1] is mapped through the existing row s-ph[ph] -> 3018418 pH of Serum or Plasma (new unitFix row; no new concept_id written).

### Ruled out
- **Map** (new mapping.tsv row s-ph[1] -> 3018418): the property has no rule for `1`; the precedents seeruminph[1], s-seeruminhappamuusaste[1], plasmanph[1] show it ends `ERROR:PropertyUnitMismatch`.
- **Add conversion** (`Log molar concentration` `1` -> `[pH]`) + Map: would also fix it, but adds a property-wide rule for a dimensionless unit `1` that other Log molar concentration concepts could catch, and two edits where one suffices; Fix unit keeps all s-ph codes on one row.
- **Leave undecided**: not needed, the evidence is unambiguous.

### Left out / reported
- s-seeruminhappamuusaste[1] (2,968), seeruminph[1] (1,027) and plasmanph[1] (146) are `ERROR:PropertyUnitMismatch` for the same reason (unit `1` on pH): the same Fix unit to `ph` (with their TEST_NAME[ph] mapped) or a `1 -> [pH]` rule would fix them; a separate case through next-errors.
- Small NOT-MAPPED urine pH pairs with unit `1` (u-kemiallinenseulonta,osavastausu-ph[1], u-kemiallinenseulontapolab,osavastausu-ph[1]) have the same unit notation.
- The scenarios run the committed code (the working tree has uncommitted skill files only; DATA is clean).

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
