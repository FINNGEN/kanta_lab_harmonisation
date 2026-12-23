## 1. Time lost
- Almost none: the case was settled by step 0 plus `showGroup.py --brief`. Rerun took ~7 s.
- Small detour: checking `references/tableFormats.md` for whether to fill `confidence` / `reason` of the batch columns on a mapped row; it does not say (see 2).

## 2. Unclear instructions
- `tableFormats.md` lists mapping.tsv columns as "`TEST_NAME`, `UNIT`, `concept_id`, `ignore_undecided`, `ignore_undecided_reason`", but the file also has `group_id`, `confidence`, `reason`, `alternative_mapping`. Nothing says whether a Map should fill them. I left them empty (the batch wrote them; the case report carries the reason).
- `showPairs.py` printed for the batch "reason: -" and "No row matches ['p-psa[ug/l]']" under "Concepts and their Groups" for an unmapped pair; the message suggests a wrong term rather than "not mapped, no concept". Ignored it.

## 3. Evidence
- `showPairs.py` (step 0): showed p-psa[] already on 3013603 — decisive by itself.
- `showGroup.py --brief`: confirmed total vs free vs ratio split in group 200 and gave `loinc_name_guess` = total PSA. Useful.
- `showPairs.py 3013603`: target unit ug/L and sibling deciles; confirmatory.
- `showWarnings.py`, `showHistory.py`: empty, no effect (but cheap, fine).
- Not fetched: web, Hecate, `--candidates`, `findConcepts.py` — not needed. Batch reason/alternatives were empty for this row; the group's `loinc_name_guess` was the useful part.

## 4. Loop
- 1 round. Nothing earlier would have saved anything.

## 5. First change
- In `references/tableFormats.md`, say what to do with `group_id` / `confidence` / `reason` / `alternative_mapping` when a scenario maps or remaps a row (leave, clear, or fill), and also: `compareWithHead.py` "Changed pairs of the case" shows values_status as the HEAD value only ("Not mapped ...") instead of "-> AGREE"; show the transition like the other columns.
