## 1. Time lost
- Little. The only lookup that gave nothing was the web search for "S-TestoVl" (no Finnish page found).
- `showPairs.py 's-testovl'` (a plain term) was needed to see s-testovl[] next to the MISSING pair: the exact pair gives only "the rows of the other units of its TEST_NAME", without their deciles; I had to run it again to compare deciles.

## 2. Unclear instructions
- `showGroup.py <pairs>` on a MISSING pair: the pair has no group, so I ran it on `s-testovl[]`. The skill does not say "for a MISSING pair, use the group of the other units of its TEST_NAME" (showPairs hints at it: "their batch group in showGroup.py").
- tableFormats: "keep `group_id` (empty on a new row, or the group of the other units of its `TEST_NAME`)" — ambiguous "or"; I set 197 (the group of s-testovl[]).
- "Web: one or two targeted searches ... Not needed when the error is about a concept" — for a MISSING pair whose sibling unit has identical deciles the web is also not needed; I searched once anyway.

## 3. Evidence
- showPairs on the TEST_NAME (deciles + ranges of s-testovl[] identical): decided it.
- showPairs on 36032269 and 3018301: confirmed the split (calculated vs direct, ~10x lower values on 3018301); useful to rule out the alternative.
- showGroup --candidates: Hecate already returned 36032269 at 0.98; saved a Hecate call. Batch reason of s-testovl[] was "-" (empty), so the reasons of s-testo-vl / s-tes-vlik ("vl" = vapaa laskettu) were what explained the code.
- showUnitRules: confirmed pmol/L target, conversion 1; low value but cheap.
- Web search: did not help.
- Nothing missed.

## 4. Loop
- One round: the repo evidence was conclusive before testing.

## 5. First change
- In "MISSING / First check" of errors.md, add: "When the same TEST_NAME has another unit mapped with the same deciles and ranges (`showPairs.py <TEST_NAME>`), Map to its concept; no web needed", and make `showPairs.py` print the deciles of the other units of the TEST_NAME for a MISSING pair.
