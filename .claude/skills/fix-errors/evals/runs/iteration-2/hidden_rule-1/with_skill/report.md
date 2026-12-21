## e-mch[pg/cell] on MCHC instead of MCH — PropertyUnitMismatch — 1 pair, 21,295 records

**Input:** e-mch[pg/cell] ERROR:PropertyUnitMismatch (and MissingConversion) · **Source:** user · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| e-mch[pg/cell] | ERROR:PropertyUnitMismatch | MAPPED / AGREE | 3035941 MCH [Entitic mass] | Remap + Add conversion (Entitic mass pg/cell -> pg x 1) | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Remap to 3035941 + property rule `Entitic mass pg/cell -> pg x 1` | Recommended · high | yes | none | 2 |
| S2 | 1 | Delete the mapping row + unitFix `e-mch[pg/cell->pg]` (goes through the existing e-mch[pg] row on 3035941) | Alternative | yes | none | 1 |

### Rounds
- **Round 1:** local pull (showPairs, showWarnings, showHistory), showGroup, findConcepts `--property "Entitic mass"`, showUnitRules 3035941 `--unit pg/cell`, one web search -> S1, S2 -> both MAPPED / AGREE (KS 0.1, log10_D5 0.003, range_match 1), no side effects.

### Evidence
| pair | n | concept_id | property | target unit | reference range | raw deciles |
|---|---|---|---|---|---|---|
| e-mch[pg/cell] | 21,295 | **3003338 MCHC** | **Entitic Mass/volume** | **g/L** | AF[27,33] | 27.4 ... 32.4 |
| e-mch[pg] | 11,775,191 | 3035941 MCH | Entitic mass | pg | AF[27,33] | 28 ... 33 |
| e-mchc[g/l] | 7,596,794 | 3003338 MCHC | Entitic Mass/volume | g/L | AF[320,355] | (320-355) |

- The row has no batch reason or confidence (`reason: -`); it sits in batch group 256, where every other e-mch unit (pg, empty, fl, g/l) and every MCH synonym (e-hemoglobiini,keskimassa, e-hemoglobiini(massa), ...) is on 3035941 MCH [Entitic mass].
- pg/cell is a mass per cell (Entitic mass), the MCH unit; the values (27-32) and the reference range (27-33) are those of e-mch[pg], not of MCHC (320-355 g/l). 3003338 is MCHC, a different test.
- No unit rule for pg/cell exists in any context (`showUnitRules.py 3035941 --unit pg/cell`: only `Entitic mass pg -> pg x 1`), so a Remap alone would still end PropertyUnitMismatch: a rule or a unit fix is needed.
- No history: the row has only the base commit (no CIRCLE).
- **Decided by:** the batch group (all e-mch / MCH pairs on 3035941) and the deciles and reference range against e-mch[pg]; the test confirmed it (KS 0.1, log10_D5 0.003 against the MCH reference).
- Sources: Terveyskirjasto E-MCH, adult range about 27-32 pg (https://www.terveyskirjasto.fi/ltt00673, from the search result, page not opened; not needed for the decision, the repo evidence is strong).

### S1 — Remap to MCH and add the pg/cell rule (recommended) — .worktrees/S1
**Changes:**
- mapping.tsv: `e-mch[pg/cell]` concept_id 3003338 -> 3035941, confidence `high`, reason `fix-errors: MCH bcs e-mch and UNIT pg/cell is a mass per cell (Entitic mass), value_deciles 27-32 and reference range AF[27,33] as e-mch[pg] on 3035941; MCHC is g/l with values 320-355`, alternative_mapping `3003338 MCHC [Entitic Mass/volume] in Red Blood Cells: wrong, MCHC is g/l with values 320-355`.
- unitHarmonisation.tsv: add `Entitic mass	pg/cell	pg	1` (property context).
**Why:** pg/cell is a valid unit of the property (UCUM pg/{cell}); the property rule is the general form and keeps the pair's own row and batch columns. No other mapped pair of Entitic mass uses pg/cell, so the rule changes nothing else.
**Expected -> Result:** e-mch[pg/cell] ERROR:PropertyUnitMismatch -> MAPPED / AGREE (KS 0.1, log10_D5 0.003, range_match 1); matches.
**Side effects:** none (reference changes only: e-mch[pg] KS 0 -> 0.1, still AGREE).
**Dashboard counts:** ERROR 622 -> 621, MAPPED 11,580 -> 11,581; AGREE 1,122 -> 1,123.
**Decisions for you:** concept_id 3035941 for e-mch[pg/cell]; the new property rule `Entitic mass pg/cell -> pg x 1` (vs. the unitFix of S2).

### S2 — Fix unit pg/cell -> pg (alternative) — .worktrees/S2
**Changes:**
- unitFix.tsv: add `e-mch	pg/cell	pg	pg/cell is the mass per red cell, the same unit as pg for MCH (values 27-32, reference range 27-33 pg)`.
- mapping.tsv: delete the row `e-mch[pg/cell]` (a unitFix source must not be in mapping.tsv).
**Why:** same evidence; the pair then reads as e-mch[pg] and takes its existing mapping.
**Expected -> Result:** e-mch[pg/cell->pg] ERROR:PropertyUnitMismatch -> MAPPED / AGREE; matches.
**Side effects:** none (reference changes only: e-mch[pg] KS 0 -> 0.1).
**Dashboard counts:** same as S1.
**Decisions for you:** pair mapped through the existing row e-mch[pg] -> 3035941.

### Ruled out
- Remap alone to 3035941: no rule for pg/cell, it would stay PropertyUnitMismatch / MissingConversion.
- Add conversion for MCHC (Entitic Mass/volume pg/cell -> g/L): pg/cell is not a mass concentration; the values are MCH values.
- Ignore warning PropertyUnitMismatch: the mismatch is a real mapping error.
- Other MCH concepts (3012030 by Automated count, cord blood, fetus): no pair of the group uses them; the group's MCH pairs are on 3035941.
- Leave undecided: not needed, the evidence is conclusive.

### Left out / reported
- e-mch[fl] and e-mch[g/l] (on 3035941) also end ERROR:PropertyUnitMismatch: other cases, not touched.
- The concept rule `44816559 mg/l -> ug/L 703*X+0` in unitHarmonisation.tsv looks wrong for a mg/l -> ug/L conversion (expected x 1000); not part of this case, worth a review.
- DATA was clean at HEAD; the scenarios ran on the committed code.
- Run as an unattended eval: the choice between S1 and S2 was made as an expert would (S1, the property rule); the user could not be asked.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
