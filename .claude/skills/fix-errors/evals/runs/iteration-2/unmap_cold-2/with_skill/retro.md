## 1. Time lost
- Very little. The only slow part was the step 4-5 rerun (run in the background while doing the web search).
- The web search ("B -Kloridi" ...) returned only Estonian/US pages: a wasted call for a case the repo already settled.

## 2. Unclear instructions
- "Siblings come from the batch group (`showGroup.py`), not from matching strings of `TEST_NAME`": for a cold pair with no group_id there is no batch group, and the skill does not say what to do then. I used `showPairs.py kloridi` (a TEST_NAME substring) and `showPairs.py 3018572`, plus the b-natrium / b-kalium pairs, which is exactly string matching. A line "with no group, use findConcepts.py and showPairs.py on the candidate concept_ids" would help.
- "keep `group_id` (empty on a new row, or the group of the other units of its `TEST_NAME`)": clear; left empty (b-kloridi[] has none). Unclear whether to borrow the group of the panel (b-anionivaje is in group 116).
- "Web: one or two targeted searches ... Not needed when ..." lists cases where it is not needed, but not "when the repo siblings already decide a Map". I searched anyway.

## 3. Evidence
- showPairs.py (pair): gave deciles and range [99,109]; useful.
- showWarnings.py / showHistory.py: empty, as expected for a cold pair; cheap, no effect.
- showGroup.py --candidates: "no group_id", "no guessed LOINC name"; no help (no batch evidence at all here).
- findConcepts.py chloride --scale Qn: decisive for the candidate list and showed 3018572 already holds 7 pairs.
- showPairs.py 3018572: decisive (b-cl[mmol/l] AGREE, same range [99,109]).
- showPairs.py b-natrium / b-kalium: confirmed the b- panel uses Blood concepts.
- Web search: no Finnish source; did not change anything.
- Hecate: not fetched; not needed.
- Batch mapping evidence: absent for this pair, so not usable.

## 4. Loop
- One round. The single scenario was right; nothing would have been saved.

## 5. First change
- In SKILL.md step 2, add the path for a pair with no batch group: "No group_id (not mapped by the batch): the siblings are the pairs of the candidate concepts (`findConcepts.py`, then `showPairs.py <concept_id>`) and the same-prefix pairs of the panel; skip the web when they agree on the concept and the deciles/range match."
- Minor: in compareWithHead.py "Changed pairs of the case", values_status shows only the HEAD value ("Not mapped ...") while the other columns show before -> after; show it as before -> after too.
