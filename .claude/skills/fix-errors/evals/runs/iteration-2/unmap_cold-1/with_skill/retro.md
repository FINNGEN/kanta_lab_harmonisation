## 1. Time lost
- Almost none; the whole call took ~6 tool calls. The only dead end: `showGroup.py <pair> --guess --candidates` printed "no group_id in mapping.tsv" and "no guessed LOINC name" for a pair the batch never saw, so the "repo first" siblings step gave nothing. I fell back to a raw `grep -i "kokojakauma\|rdw" mapping.tsv`, which found the siblings at once.
- `showPairs.py` ended with "No row matches [...]" under "Concepts and their Groups" for an unmapped pair: looks like an error, but it only means concept_id = 0.

## 2. Unclear instructions
- "**Siblings come from the batch group** (`showGroup.py`), not from matching strings of `TEST_NAME`": for a pair with no group_id (MISSING / unmapped by the batch) there is no group, and the skill gives no fallback. I matched strings of TEST_NAME (the Finnish analyte word `kokojakauma` and `rdw`) and then used `showPairs.py 3002385` for the concept's pairs. Suggest: "When the pair has no group, find siblings by the analyte word of TEST_NAME, then read `showPairs.py <concept_id>`".
- tableFormats: `group_id` "keep (empty on a new row, or the group of the other units of its TEST_NAME)": the row exists but is not batch-mapped, and the other unit `[]` has no group either; I left it empty. The closest batch group (267, where the typo sibling sits) could arguably be used; unclear.
- "Web: ... Not needed when the error is about a concept ... or a pure 10^n factor" does not mention the case where 50 siblings of the same test are already mapped; I skipped the web on "No Finnish source found does not lower the confidence when the repo evidence is strong".

## 3. Evidence
- `showPairs.py`/`showWarnings.py`/`showHistory.py` (pair): set the starting point (NOT-MAPPED, deciles, ranges, no history). Useful, but no decision.
- `showGroup.py --guess --candidates`: nothing (no group); its second section listed the RDW rows only because my grep output followed it — no help.
- grep of `mapping.tsv` for `kokojakauma|rdw`: decided it (all spellings on 3002385 with high batch confidence and reasons).
- `showPairs.py 3002385`: confirmed the concept's pairs, target unit % and deciles identical to the pair. Useful.
- `showUnitRules.py 3002385 --unit %`: confirmed `% -> % x 1`, no conflicts; cheap reassurance.
- Batch evidence of the pair itself: none (not batch-mapped). Batch reasons of the siblings were useful; the alternative 3019897 on b-pvk+tkd,rdw gave me the only alternative to rule out.
- Web / Hecate: not fetched; not missed.
- `compareWithHead.py`: in "Changed pairs of the case" the `values_status` column shows only the HEAD value ("Not mapped ...") without `-> AGREE`, although the expectation line says AGREE; confusing.

## 4. Loop
- 1 round. Nothing would have saved a round; the only extra cost was finding siblings without a group.

## 5. First change
- Give the NOT-MAPPED / MISSING path a sibling lookup that does not need a batch group: e.g. `showGroup.py --like <pair>` (or a `findPairs.py`) that matches the analyte part of TEST_NAME across `mapping.tsv` and prints the concepts those pairs use with counts, and say in SKILL.md to use it when `showGroup.py` reports "no group_id".
