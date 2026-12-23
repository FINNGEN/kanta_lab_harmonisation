## 1. Time lost
- Little. One failed call: `setRow.py unitHarmonisation --add context=... UNIT=... HARMONISED_UNIT=pg CONVERSION=1` (no `--key`). The doc example for adding ("`--key TEST_NAME=mono UNIT=e9/l --add concept_id=3001604`") is only for mapping; no example adds a unitHarmonisation rule or a unitFix row.
- Reading errors.md for one label meant scanning the whole file; fine but long.

## 2. Unclear instructions
- No guidance on choosing between **Add conversion** and **Fix unit** when the unit is a valid synonym of the target unit (pg/cell vs pg). errors.md says "**Add conversion** (the unit is right for the property)" and "**Fix unit**" without a tie-breaker; both gave identical results. I picked the property rule (keeps the row and its batch columns, general) and tested S2 as the alternative.
- "One scenario is enough at high confidence" vs. the two equivalent forms: unclear whether S2 counts as "equivalent by construction" (same result, different tables). I tested it anyway.
- Report template has "**Dashboard counts:**" but with step 7 skipped these are compareWithHead counts; I used those.

## 3. Evidence
- showPairs (deciles 27-32, range AF[27,33] vs MCHC 320-355): decisive.
- showGroup: decisive in confirming every other e-mch/MCH pair is on 3035941; group reflection empty, row's own batch reason empty ("-"), so the batch reason/alternatives gave nothing for this pair, but the group's other reasons helped.
- showUnitRules 3035941 --unit pg/cell: decisive that a Remap alone is not enough (no pg/cell rule anywhere).
- findConcepts --property "Entitic mass": confirmed the concept choice, ruled out method/cord/fetal variants.
- showHistory: no history, no effect.
- Web search: did not change anything (the skill says it is not needed for a pure concept/unit case; I ran one anyway). Hecate not needed.

## 4. Loop
- 1 round. The PropertyUnitMismatch first check (batch group, property concepts) plus showUnitRules before testing ("A Map to a concept with no rule for the unit ends ERROR:PropertyUnitMismatch: check the rule before testing") saved a round of Remap-only.

## 5. First change
- In errors.md PropertyUnitMismatch, add: "When the wrong concept is the cause and the unit is a synonym of the right concept's unit (pg/cell, /cell suffixes), Remap + property rule `<property> <UNIT> -> <unit> x 1`; Fix unit is the equivalent alternative", and add a unitHarmonisation `--add` example to tableFormats.md.
