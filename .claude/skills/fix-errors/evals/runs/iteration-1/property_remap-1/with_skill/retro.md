## 1. Time lost
- Almost none. The whole case took the local pull, two repo lookups and one round.
- `findConcepts.py cholesterol ldl --property "Moles/volume"` returned 0 concepts: the property column holds "Substance Concentration", not the LOINC name "Moles/volume". I lost one call. The table in SKILL.md gives the flag as `--property P` with no example of a valid value.

## 2. Unclear instructions
- "`findConcepts.py <word> ... [--property P]`": it doesn't say that P is the `has_property` name (Substance Concentration), not the LOINC bracket text. I retried with "Substance Concentration".
- errors.md, PropertyUnitMismatch: "First check: how the other pairs of the same analyte and unit are mapped (`showPairs.py`, mapped pairs per concept)". `showPairs.py` of the pair shows only that pair. The siblings came from `showGroup.py --brief`, and `showPairs.py <concept>` confirmed them. I used both.
- The Preconditions say "say the scenarios run the committed code" when code or skills are uncommitted. In this repo `git status` showed nothing besides worktrees, so I noted it only briefly.

## 3. Evidence
- showPairs/showWarnings/showHistory: needed. They showed the Mass concept against mmol/l and that there was no earlier value (no circle).
- showGroup.py --brief: decisive. All the LDL mmol/l pairs of group 206 were on 3001308, and the batch `loinc_name_guess` of the pair itself was the Moles/volume LDL.
- showPairs.py 3001308: confirmed the deciles and the scale (2.6 M records, same range).
- findConcepts.py --property: listed the method variants (Direct, calculated) to rule out. It was useful but not decisive.
- showUnitRules.py: confirmed the x 1 rule and no conflicts. It was a formality here.
- Web and Hecate were not fetched and not needed.
- Batch evidence: this row's confidence, reason and alternatives were empty. Only `loinc_name_guess` (via showGroup) and the group's other pairs helped. The reasons of the siblings were not needed.

## 4. Loop
- 1 round. All the evidence needed was in the repo before the first test.

## 5. First change
- In errors.md, PropertyUnitMismatch "First check", name the commands directly: "`showGroup.py <pair> --brief` (siblings of the batch group with the same unit) and `findConcepts.py <analyte> --property <property the unit implies>`". Also give, in "Reading a unit", the exact `has_property` strings the scripts expect (e.g. mmol/l -> `Substance Concentration`).
