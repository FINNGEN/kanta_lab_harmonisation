## 1. Time lost
- Very little. The local pull plus `showUnitRules.py 3013924 --unit iu/ml` settled the case, and the rerun of steps 4-5 took about 8 s.
- A small detour: errors.md says "look at the Group siblings (`showUnitRules.py <concept>`)", but 3013924 has no Group. `showUnitRules.py` printed the whole property (5598 concepts, 23 overwrite rows of unrelated analytes), so I ran `findConcepts.py tetani` to find the analyte siblings.

## 2. Unclear instructions
- "When they all have the same `harmonisedUnitOverwrite.tsv` row and only this concept lacks it, copy the row with the same note." This does not say what to do when the concept has no LOINC Group. I used the other concepts of the same analyte (from `findConcepts.py`) and the sibling TEST_NAME (s-clteab) as the precedent instead.
- "A concept with no unit from anywhere (SNOMED, not in lab2clean) also needs a concept rule `<concept_id> <UNIT> <unit> 1`". This is ambiguous for a LOINC concept that is not in lab2clean when a property rule to the chosen unit already exists. I added no concept rule, because the property rule `iu/ml -> 10*3.[iU]/L x 1` applied, and the test confirmed it.
- The note convention of `harmonisedUnitOverwrite.tsv` is not given: rows say "lab2clean gives no unit; ..." or "... not in lab2clean". I wrote "not in lab2clean; ...".
- compareWithHead.py lists s-clteabg[] under "Other pairs changed: side effects" with no visible column change (only its target unit moved). It should say which column changed.

## 3. Evidence
- showPairs / showWarnings: decisive. The warning text named the cause ("no target unit").
- showHistory: no history (only the eval base commit). It did not help, but it is cheap.
- showUnitRules --unit: decisive. It showed the rule already exists and the property has no conflicts.
- findConcepts tetani: decisive for choosing 10*3.[iU]/L over 10*3.[arb'U]/L, because every IU tetanus concept is on 10*3.[iU]/L.
- showGroup (batch group 37): it did not help. The group mixes unrelated analytes. The batch reason and alternatives were useful only to rule out a Remap.
- Web and Hecate: not fetched, as the skill says, because the error is about a concept's unit. Nothing was missed.

## 4. Loop
- 1 round. A high-confidence single scenario. Nothing would have saved a round.

## 5. First change
- In errors.md, ERROR:MissingConversion "has no target unit": add "When the concept has no Group, take the precedent from the other concepts of the same analyte (`findConcepts.py <analyte>`: their target units) and the other units/TEST_NAMEs mapped to them. Add a concept rule only when no property rule from the pair's UNIT to the chosen unit exists."
