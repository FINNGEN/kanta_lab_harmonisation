## 1. Time lost
- Very little. The whole case took about 6 tool calls, and the rerun of steps 4–5 took about 7 s.
- I lost a moment reading the `showPairs.py` "Batch mapping" block. For a MISSING pair it printed `vb-hb-co[%]	group 257	high	3010517` with the reason "same concept as vb-hb-co[%], the TEST_NAME with a unit". That row is really the `vb-hb-co[]` row, matched by TEST_NAME, so it looked as if the pair itself had a batch row. I had to grep mapping.tsv to check.
- `showPairs.py` printed "No row matches ['vb-hb-co[%]']" under "Concepts and their Groups" for a MISSING pair. The message is correct but it looks like an error.

## 2. Unclear instructions
- `tableFormats.md` gives `setRow.py mapping ... --add concept_id=...` but does not say whether to fill the batch columns (`group_id`, `confidence`, `reason`, `alternative_mapping`) on a re-added or new row. I left them empty. Restoring the batch reason, or writing a short manual reason, would keep the Mapping Notes of the dashboard.
- "Not needed when the error is about a concept (a target unit, a Group's units) or a pure 10^n factor" (web) does not cover the MISSING case where a sibling of the same code is already mapped. I skipped the web based on "No Finnish source found does not lower the confidence when the repo evidence is strong".
- `showHistory.py` says "A deleted row has no entry here: check the table history, e.g. git log -S ...". In this repo `git log -S` found nothing (single base commit). That was fine, but the skill does not say what to conclude when the history is empty.

## 3. Evidence
- `showPairs.py` (pair): decisive. It showed MISSING, `vb` prefix, deciles and reference range, and the batch reason pointing to 3010517.
- `showGroup.py`: confirmed the specimen pattern (ab -> arterial, b -> blood, vb -> venous) and the venous siblings. Useful but redundant once the batch reason was seen.
- `showGroup.py --candidates`: printed the same table again, and the candidates section was cut off by my `head`. It did not help here.
- `showPairs.py 3010517`, `findConcepts.py`, `showUnitRules.py`: confirmed the concept is in the target with unit % and that `Mass fraction % -> % x1` applies. This was cheap reassurance and not decisive.
- `showWarnings.py`, `showHistory.py`: empty. They did not change anything.
- Web / Hecate: not fetched, and not missed.
- Batch evidence: the reason of the unit-less sibling ("same concept as vb-hb-co[%]") was the single most useful line. The group was useful. The reflection section was empty.

## 4. Loop
- One round. The local pull settled the concept, and S1 came back MAPPED / AGREE with no side effects. Nothing fetched earlier would have saved a round.

## 5. First change
- For a MISSING pair, have `showPairs.py` say explicitly that it has no mapping.tsv row, and print the batch rows that refer to it as "referenced by `vb-hb-co[]`: same concept as vb-hb-co[%] -> 3010517", instead of labelling them with the pair's own name. Also state in `tableFormats.md` whether a re-added row should carry batch columns or a manual `reason`.
