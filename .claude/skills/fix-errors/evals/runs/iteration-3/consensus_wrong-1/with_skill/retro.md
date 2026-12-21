## 1. Time lost
- Little. The only waste was S1: "Fix the pairs you were given" made me test the given pair alone first, though both units of l-eos(a) had the same wrong concept and the SharedProperty outcome was predictable.
- `showGroup.py --full` prints all 54 pairs of a mixed batch group (cat IgE, drug panels...) with their reasons; only 4 rows were relevant.

## 2. Unclear instructions
- "Fix the pairs you were given. Errors a fix brings out in other pairs ... are reported ..., not fixed." conflicts with "Group the pairs that share a cause" when a sibling unit of the same TEST_NAME already has the same error (not one the fix brings out). I tested both (S1 alone, S2 with l-eos(a)[%]) and recommended S2, listing [%] under Decisions for you.
- errors.md SpecimenMismatch does not mention that remapping one unit of a TEST_NAME creates SharedProperty if the other units stay; S1 found it the hard way.

## 3. Evidence
- `showPairs.py` (prefix/has_system MISMATCH, ranges) + `specimenSystems.tsv`: decisive for the cause.
- `showGroup.py --full`: decisive (l-mono(a)/l-baso(a) on methodless Blood concepts; the l-eos(a) rows the only ones with an empty reason). Batch reason/alternatives of the siblings were useful (gave 3010457 as the alternative); the reflection was not relevant.
- `findConcepts.py eosinophils leukocytes --property "Number Fraction"`: gave 3006504 with 34 mapped pairs; decisive.
- `showHistory.py`: empty, confirmed no circle. `showWarnings.py`: confirmed the single warning.
- Web and Hecate: not fetched; the skill's rule "Not needed when ... the repo siblings of the same test already agree" applied. Nothing missed.

## 4. Loop
- 1 round, 2 scenarios. S1 would have been unnecessary if the skill said to move all units of a TEST_NAME that share the wrong concept together.

## 5. First change
- In errors.md (SpecimenMismatch and any Remap): "Remap every unit of the TEST_NAME that is on the same wrong concept in one scenario (a remap of one unit alone gives SharedProperty); list the other units under Decisions for you."
