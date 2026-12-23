## 1. Time lost
- Very little; one round. The only detour was checking whether a direct **Map** would work: I had to run `showPairs.py 3018418` to find that other `[1]` pH pairs are `ERROR:PropertyUnitMismatch`. Nothing in the skill points from a MISSING pair with a non-standard unit to "check how this unit fares on the concept".
- The `showPairs.py` "Batch mapping" block was confusing: it printed `s-ph[1]	group 251	high	3018418` with reason "same concept as s-ph[ph], the TEST_NAME with a unit", although `s-ph[1]` has no row in mapping.tsv (that reason is the `s-ph[]` row). I had to grep mapping.tsv to confirm the pair is really absent.

## 2. Unclear instructions
- errors.md: "`MISSING` (step 5 only): the Kanta pair is not in `mapping.tsv`: **Map** (or **Fix unit** first)." It does not say when to prefer Fix unit. I used: Fix unit when the same TEST_NAME is already mapped with a valid unit and the reported unit has no conversion rule.
- SKILL.md "Decisions for you: ... each pair mapped through an existing row" vs errors.md "Decisions for you: every new concept_id (Map, Remap), every ignore_undecided set ... and every Ignore warning" — the errors.md list omits Fix unit; I followed SKILL.md and listed it as 1 decision.
- unitFix `INJECTION_NOTES`: tableFormats.md lists the column but not what to write in a real (non-eval) row; I left it empty.

## 3. Evidence
- showPairs (pair): decisive (deciles 7.34–7.45, ranges, MISSING, s-ph[ph] mapped).
- showPairs 3018418: decisive for ruling out a direct Map (PropertyUnitMismatch of the other `[1]` pairs).
- showUnitRules 3018418: confirmed no rule for `1`; useful.
- showWarnings / showHistory: empty, quick confirmation of no circle.
- Web / Hecate: not fetched, not needed (dimensionless pH).
- Batch mapping evidence: misleading here (the row it showed is not the pair's); showGroup not needed.

## 4. Loop
- 1 round. Nothing to save.

## 5. First change
- In errors.md, MISSING: "Fix unit when `TEST_NAME[<valid unit>]` is already mapped and the reported unit has no rule for the concept's property (check `showUnitRules.py <concept> --unit <unit>`); Map otherwise." And fix `showPairs.py` so the Batch mapping block of a MISSING pair says "no row" instead of showing a sibling's row.
