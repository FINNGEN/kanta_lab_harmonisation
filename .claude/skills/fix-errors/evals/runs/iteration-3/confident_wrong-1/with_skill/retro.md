## 1. Time lost
- Almost none. The case needed one round and about eight tool calls. The only slow part was the step 4+5 rerun (`rerunWorktrees.py S1 --to 5`), which cannot be avoided.
- I spent a short time checking whether I had to rewrite the batch columns. The answer is in `references/tableFormats.md` ("set `reason` to one line starting with `fix-errors:`"), but SKILL.md step 4.2 only says "the batch columns as in `references/tableFormats.md`", so I had to open that file.

## 2. Unclear instructions
- "Not needed when ... the repo siblings of the same test already agree on the concept": the siblings here were not in the batch group (group 233 held only the ab- twin). They were the vb- hemoglobin pairs of the venous concept (`showPairs.py 3004119`). The rule "Siblings come from the batch group" would have pointed me to the wrong sibling, the ab- twin on the arterial concept. I used the pairs of the candidate concept instead. The SpecimenMismatch entry could say: "when the batch group's sibling differs only by the prefix, the siblings are the pairs of the concept of the right system, not the group".
- The SpecimenMismatch first check ("the concepts the other pairs of the same test took in its batch group") would mislead in this case: the other pair of the same test in the group is the ab- one, which is correctly arterial. Following it literally means keeping 3002173.

## 3. Evidence
- showPairs.py: decisive. It showed `vb/Blood arterial (MISMATCH)` and the batch reason "prefix ab-", which is a self-contradiction for a vb- code.
- showGroup.py: useful, but not the way the skill means. It showed that `loinc_name_guess` was "in Venous blood" while the pick was arterial, and it showed the ab- twin the wrong reason was copied from. Batch confidence `high` was wrong. The reason text was the most useful piece, because it was checkably wrong. The reflection of group 233 did not help.
- findConcepts.py + showPairs.py 3004119: decisive (14 vb-/venous pairs on 3004119, with matching deciles).
- specimenSystems.tsv grep: confirmed vb = venous and excluded the arterial system.
- showWarnings.py, showHistory.py: no new information, but cheap.
- Web and Hecate: not fetched, and not needed. --candidates: not fetched.

## 4. Loop
- One round. Everything that decided the case was in the repo before testing.

## 5. First change
- In `references/errors.md`, SpecimenMismatch: add "Check that the batch `reason` names the pair's own prefix; a reason that cites another prefix (copied from a group sibling) is wrong whatever its confidence. Then Remap to the concept the pairs of the right system use (`findConcepts.py <analyte> --system <system of the prefix>`, `showPairs.py <concept_id>`)". Also qualify "the other pairs of the same test in its batch group" so that a sibling differing only by its prefix is not taken as the model.
