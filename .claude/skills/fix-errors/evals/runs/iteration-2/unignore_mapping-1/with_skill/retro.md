## 1. Time lost
- compareWithHead with `--case '-h-ind[index]'` (the form the user gave and newScenario accepted) gave "NOT FOUND in the evaluated table" and "Fixed: yes (0 case pairs)", and moved the case pair to "Side effects". Cause: `_addFixedForms` in `_common.py` only expands when `TEST[raw]` or `TEST[raw->fixed]` is given, never `TEST[fixed]`, so with an empty MEASUREMENT_UNIT the `[index]` form selects nothing in tables with MEASUREMENT_UNIT. Debugging this was most of the time lost.
- `--case -- '-h-ind[]'`: SKILL.md says "Put `--` before a term that starts with `-`", but compareWithHead keeps `--` as a term (pattern matching every TEST_NAME containing `--`), giving "Fixed: no" from unrelated pairs.
- `newScenario.py S1 --expect "-h-ind[index]|..."` fails (argparse reads it as an option); needed `--expect=...`.

## 2. Unclear instructions
- SKILL.md: "Ignore mapping: ... A decision of a person: suggest it in the report, never set it." vs errors.md: "**Ignore mapping** with that reason is then the recommended scenario". Unclear whether "never set it" forbids testing it in a worktree. I tested it (S1, listed under Decisions for you) and tested Leave undecided (S2) as the agent's own fallback.
- "Lost ignore" is described only under NOT-MAPPED ("a NOT-MAPPED row with no flag ... `showPairs.py` notes it"). Here the lost ignore kept its `concept_id` and showed up as ERROR:PropertyUnitMismatch; the PropertyUnitMismatch section never mentions it, and showPairs did not note it. I found it through showGroup --full.
- "(any unitFix form: `p-tsh[mlu/l]`, `p-tsh[miu/l]`, `p-tsh[mlu/l->miu/l]`)": not true for the fixed form when MEASUREMENT_UNIT is empty.

## 3. Evidence
- showPairs (deciles 0-0.09 then 2, 6; empty batch reason): decisive together with showGroup.
- showGroup --full: decisive; it showed -l-ind and -i-ind IGNORE with the reason to reuse.
- showPairs on the three concept ids: confirmed same property/unit pattern; useful.
- showUnitRules 3052851 --unit index: confirmed no rule (ruled out Add conversion); minor.
- showHistory: only "eval base"; no help. Web search: no Finnish source; did not change anything. Hecate: not used, not needed.
- Batch evidence: the empty `reason`/`confidence` on a row whose siblings all have one was itself a signal of a stripped row; the group's sibling reasons were useful.

## 4. Loop
- 1 round. The rerun took seconds. A round would have been wasted only if I had believed the bogus "Fixed: yes" from the `[index]` form.

## 5. First change
- Fix `Selection._addFixedForms` so `TEST[UNIT]` (the fixed form) expands to `TEST[raw]` / `TEST[raw->UNIT]`, and make compareWithHead fail loudly (not "Fixed: yes") when a case term matches 0 pairs; then add to errors.md PropertyUnitMismatch / MissingConversion: "a row with a concept and no flag whose siblings with the same unit are IGNORE is a lost ignore (as under NOT-MAPPED)", with showPairs noting it for any status.
