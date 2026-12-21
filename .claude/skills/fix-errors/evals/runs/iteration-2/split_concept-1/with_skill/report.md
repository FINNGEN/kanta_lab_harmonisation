## Map s-testovl[pmol/l] (calculated free testosterone) — MISSING — 1 pair, 16,124 records

**Input:** s-testovl[pmol/l] (MISSING) · **Source:** user ("map s-testovl[pmol/l]") · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| s-testovl[pmol/l] | MISSING | MAPPED / AGREE | 36032269 Testosterone Free [Moles/volume] in Serum or Plasma by calculation | Map | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Map s-testovl[pmol/l] to 36032269, as s-testovl[] | Recommended · high | yes | none (5 reference-only shifts, all still AGREE) | 1 |

### Rounds
- **Round 1:** local pull (showPairs, showWarnings, showHistory), showGroup --candidates on s-testovl[], showPairs on 36032269 and 3018301, showUnitRules 36032269 --unit pmol/l, one web search -> S1 (Map to 36032269) -> MAPPED / AGREE (KS 0.2, log10_D5 -0.048, range_match 1), no warnings, no side effects.

### Evidence
| pair | status | n | concept | reference_range | raw deciles |
|---|---|---|---|---|---|
| s-testovl[pmol/l] | MISSING | 16124 | — | AF[9,30];AM[155,800] | 81, 128, 153, 174, 196, 219, 246, 284, 364 |
| s-testovl[] | MAPPED | 2320 | 36032269 (group 197, high) | AF[9,30];AM[155,800] | 80, 126, 152, 175, 193, 215, 239, 278, 354 |
| s-testosteroni,vapaa,laskettu[pmol/l] | MAPPED / AGREE | 3508 | 36032269 | AF[9,30];AM[220,800] | 127 ... 361 |
| s-testo-v[pmol/l] | MAPPED | 1396 | 3018301 (Group 40653809) | AF[2.9,11.8];AM[24.3,104] | 12 ... 214 |

- The same TEST_NAME with no unit, s-testovl[], is on 36032269 (batch group 197, high, Hecate top candidate 0.98 for "Testosterone.free [Moles/volume] in Serum or Plasma by calculation"). It has the same deciles and the same reference ranges as the pmol/l pair: it is the same test from the same lab.
- `vl` = vapaa, laskettu (free, calculated), read the same way by the batch for s-testo-vl and s-tes-vlik (group 129, high, 36032269). All the "laskettu" pairs (22) are on 36032269.
- 3018301 (free testosterone, no method) holds the directly measured codes (s-testo-v, ranges ~10x lower, AM[24.3,104]), so it is not the concept of this pair.
- pmol/l is the target unit of 36032269 (pmol/L, lab2clean): conversion 1, no rule needed.
- No earlier row for s-testovl[pmol/l] in the history (git log -S): no circle, no lost ignore.
- **Decided by:** s-testovl[] on 36032269 with identical deciles and ranges, and the batch group 197 mapping of the calculated free testosterone pairs.
- Sources: no Finnish source found (one search for S-TestoVl gave only Estonian, Swedish and US pages); the decision rests on the repo data.

### S1 — Map to 36032269 (recommended) — .worktrees/S1
**Changes:** mapping.tsv: new row `s-testovl	pmol/l	36032269` (group_id 197, confidence high, reason "fix-errors: s-testovl[] (same TEST_NAME, group 197) is on 36032269 with the same deciles (80-354 vs 81-364) and the same ranges AF[9,30];AM[155,800]; pmol/l is the target unit", alternative_mapping "3018301 Testosterone Free [Moles/volume] in Serum or Plasma: free testosterone without the method; vl = vapaa, laskettu (calculated), as the other calculated pairs of group 197").
**Why:** same test as s-testovl[] (same deciles and ranges), calculated free testosterone, unit equal to the target unit.
**Expected -> Result:** s-testovl[pmol/l] MISSING -> MAPPED / AGREE; expected MAPPED / AGREE — matches. KS 0.2, log10_D5 -0.048, range_match 1.
**Side effects:** none (reference changes only: the 5 compared pairs of 36032269 now include the new pair, the largest one; KS 0.1-0.3 -> 0.2, all still AGREE).
**Dashboard counts:** MAPPED 11,580 -> 11,581; MISSING 1 -> 0; AGREE 1,122 -> 1,123; Not mapped 201 -> 200. No warning rows added or removed; validation of step 4 no new ERROR or WARNING.
**Decisions for you:** new concept_id 36032269 for s-testovl[pmol/l] (choice between 36032269 "by calculation" and 3018301 "Testosterone Free" with no method: 36032269, as s-testovl[] and the other calculated pairs).

### Ruled out
- Map to 3018301 (Testosterone Free, no method): it holds the directly measured codes (s-testo-v, values ~10x lower); s-testovl[] and every "laskettu" pair are on 36032269, so this would split one test over two concepts.
- Fix unit: pmol/l is the target unit of the concept; no other unit of the TEST_NAME to fix to.
- Leave undecided / Ignore mapping: the evidence is strong and it is a lab test.

### Left out / reported
- testosteroni,vapaalaskettu(s-testovl)[], (2736s-testovl)[], (6451s-testovl)[] are NOT-MAPPED (concept_id 0, 100/17/13 records, no values): likely the same test, not in this call; a candidate for next-errors.
- 36032269 has no LOINC Group while 3018301 is in Group 40653809: calculated and direct free testosterone are compared separately (not a problem of this pair).
- The scenario ran the committed code (the main tree has uncommitted skill files only; DATA clean).

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
