## 1. Time lost
- Almost none. The only slip: I passed both pairs as one quoted string (`'a[mmol/l] p-hco3[mmol/l]'`) and every script printed "No row matches"; one wasted call. The user request lists the pairs comma-separated, and the skill does not say each pair must be its own argument.
- `showUnitRules.py 'Substance Concentration'` repeated the same output as `showUnitRules.py 3016293` — a redundant call on my side.

## 2. Unclear instructions
- "Selecting pairs: Every script takes the same terms: an exact pair `TEST_NAME[UNIT]` ..." — does not say terms are separate arguments, nor that a comma-separated list from the user must be split. I split them.
- `setRow.py --delete` on `unitHarmonisation`: the key needed `HARMONISED_UNIT` too; only the example in `tableFormats.md` showed it ("--key context=3023024 UNIT=kpa "HARMONISED_UNIT=mm[Hg]" --delete"). Worked first time thanks to that example, but `setRow.py --help` does not say which columns form the key.
- "Don't test scenarios equivalent by construction: list them as equivalent." — clear; I listed "CONVERSION=1" as equivalent to deleting the row.

## 3. Evidence
- `showPairs.py`: decisive at once (CONVERSION 1000 for mmol/l -> mmol/L, log10_D5 = 3).
- `showUnitRules.py 3016293 --unit mmol/l`: decisive, the CONFLICT line named the exact row and the 10^3 ratio.
- `showReference.py`: confirmed (raw deciles = reference deciles); not strictly needed after the CONFLICT line, but cheap.
- `showWarnings.py`, `showHistory.py`: confirmed both warnings and no circle; did not change the decision.
- Web, Hecate, `showGroup.py`, `findConcepts.py`: not fetched, correctly ("Not needed when the error is about ... a pure 10^n factor").
- Batch mapping (reason, group, confidence high): useful only to rule out a remap quickly; alternatives/reflection/candidates irrelevant here.

## 4. Loop
- 1 round. The local pull plus `showUnitRules.py` settled it before any worktree; nothing to fetch earlier.

## 5. First change
- In "Selecting pairs", add: "Give each term as its own argument (split a comma-separated list from the user); quote each one for the shell." And/or make the scripts split a single argument on spaces/commas.
