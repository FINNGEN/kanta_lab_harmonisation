# Suggestions of the agents, iteration-2

The retro answers of every run, by question. Read each next to the run's transcript and timing before acting on it; a suggestion seen in several cases weighs more.

## Files of the skill pointed to

| File | Mentions |
|---|---|
| `showPairs.py` | 17 |
| `errors.md` | 13 |
| `showGroup.py` | 9 |
| `findConcepts.py` | 6 |
| `SKILL.md` | 5 |
| `showUnitRules.py` | 5 |
| `compareWithHead.py` | 3 |
| `showWarnings.py` | 2 |
| `showHistory.py` | 2 |
| `tableFormats.md` | 1 |

## 1. Time lost

### delete_overwrite-1 (with_skill)

- Very little. The local pull plus `showUnitRules.py 3013924 --unit iu/ml` settled the case, and the rerun of steps 4-5 took about 8 s.
- A small detour: errors.md says "look at the Group siblings (`showUnitRules.py <concept>`)", but 3013924 has no Group. `showUnitRules.py` printed the whole property (5598 concepts, 23 overwrite rows of unrelated analytes), so I ran `findConcepts.py tetani` to find the analyte siblings.

### delete_rule-1 (with_skill)

- The first local pull matched 0 rows: I passed the six pairs as one shell string. "Every script takes the same terms, each its own argument" is in "Selecting pairs" at the end of SKILL.md, not in step 0, where the call is written `python3 $S/showPairs.py <pairs>`.
- Otherwise fast: the first check of MissingConversion in errors.md ("Find the analogous rule (`showUnitRules.py <property> --unit <UNIT>`, e.g. `mu/l -> 10*-3.[iU]/L x 1` for a missing `miu/l`)") pointed straight at the fix.

### hidden_rule-1 (with_skill)

- Little. One failed call: `setRow.py unitHarmonisation --add context=... UNIT=... HARMONISED_UNIT=pg CONVERSION=1` (no `--key`). The doc example for adding ("`--key TEST_NAME=mono UNIT=e9/l --add concept_id=3001604`") is only for mapping; no example adds a unitHarmonisation rule or a unitFix row.
- Reading errors.md for one label meant scanning the whole file; fine but long.

### split_concept-1 (with_skill)

- Little. The only lookup that gave nothing was the web search for "S-TestoVl" (no Finnish page found).
- `showPairs.py 's-testovl'` (a plain term) was needed to see s-testovl[] next to the MISSING pair: the exact pair gives only "the rows of the other units of its TEST_NAME", without their deciles; I had to run it again to compare deciles.

### unignore_mapping-1 (with_skill)

- compareWithHead with `--case '-h-ind[index]'` (the form the user gave and newScenario accepted) gave "NOT FOUND in the evaluated table" and "Fixed: yes (0 case pairs)", and moved the case pair to "Side effects". Cause: `_addFixedForms` in `_common.py` only expands when `TEST[raw]` or `TEST[raw->fixed]` is given, never `TEST[fixed]`, so with an empty MEASUREMENT_UNIT the `[index]` form selects nothing in tables with MEASUREMENT_UNIT. Debugging this was most of the time lost.
- `--case -- '-h-ind[]'`: SKILL.md says "Put `--` before a term that starts with `-`", but compareWithHead keeps `--` as a term (pattern matching every TEST_NAME containing `--`), giving "Fixed: no" from unrelated pairs.
- `newScenario.py S1 --expect "-h-ind[index]|..."` fails (argparse reads it as an option); needed `--expect=...`.

### unmap_cold-1 (with_skill)

- Almost none; the whole call took ~6 tool calls. The only dead end: `showGroup.py <pair> --guess --candidates` printed "no group_id in mapping.tsv" and "no guessed LOINC name" for a pair the batch never saw, so the "repo first" siblings step gave nothing. I fell back to a raw `grep -i "kokojakauma\|rdw" mapping.tsv`, which found the siblings at once.
- `showPairs.py` ended with "No row matches [...]" under "Concepts and their Groups" for an unmapped pair: looks like an error, but it only means concept_id = 0.

### unmap_cold-2 (with_skill)

- Very little. The only slow part was the step 4-5 rerun (run in the background while doing the web search).
- The web search ("B -Kloridi" ...) returned only Estonian/US pages: a wasted call for a case the repo already settled.


## 2. Unclear instructions

### delete_overwrite-1 (with_skill)

- "When they all have the same `harmonisedUnitOverwrite.tsv` row and only this concept lacks it, copy the row with the same note." This does not say what to do when the concept has no LOINC Group. I used the other concepts of the same analyte (from `findConcepts.py`) and the sibling TEST_NAME (s-clteab) as the precedent instead.
- "A concept with no unit from anywhere (SNOMED, not in lab2clean) also needs a concept rule `<concept_id> <UNIT> <unit> 1`". This is ambiguous for a LOINC concept that is not in lab2clean when a property rule to the chosen unit already exists. I added no concept rule, because the property rule `iu/ml -> 10*3.[iU]/L x 1` applied, and the test confirmed it.
- The note convention of `harmonisedUnitOverwrite.tsv` is not given: rows say "lab2clean gives no unit; ..." or "... not in lab2clean". I wrote "not in lab2clean; ...".
- compareWithHead.py lists s-clteabg[] under "Other pairs changed: side effects" with no visible column change (only its target unit moved). It should say which column changed.

### delete_rule-1 (with_skill)

- These two contradict each other. compareWithHead says "Fixed: no (s-prl[miu/l] still WARNING)", using the README rule "no pair of the call ... has a new problem". errors.md MissingConversion says "Once converted, the pair is compared: a values warning it brings out is reported, not fixed here." I followed errors.md: the pair is done and the warning is reported. The script could tell "values warning first seen after conversion" apart from a real failure.
- "Fixed" in the Summary table: unclear whether to copy the script's "no" or the judged "yes". I wrote both.
- "A row added to `unitHarmonisation.tsv` goes at the end, after the concept rules": clear. The diff puts a property rule after the concept rules, which looks odd but is accepted.

### hidden_rule-1 (with_skill)

- No guidance on choosing between **Add conversion** and **Fix unit** when the unit is a valid synonym of the target unit (pg/cell vs pg). errors.md says "**Add conversion** (the unit is right for the property)" and "**Fix unit**" without a tie-breaker; both gave identical results. I picked the property rule (keeps the row and its batch columns, general) and tested S2 as the alternative.
- "One scenario is enough at high confidence" vs. the two equivalent forms: unclear whether S2 counts as "equivalent by construction" (same result, different tables). I tested it anyway.
- Report template has "**Dashboard counts:**" but with step 7 skipped these are compareWithHead counts; I used those.

### split_concept-1 (with_skill)

- `showGroup.py <pairs>` on a MISSING pair: the pair has no group, so I ran it on `s-testovl[]`. The skill does not say "for a MISSING pair, use the group of the other units of its TEST_NAME" (showPairs hints at it: "their batch group in showGroup.py").
- tableFormats: "keep `group_id` (empty on a new row, or the group of the other units of its `TEST_NAME`)" — ambiguous "or"; I set 197 (the group of s-testovl[]).
- "Web: one or two targeted searches ... Not needed when the error is about a concept" — for a MISSING pair whose sibling unit has identical deciles the web is also not needed; I searched once anyway.

### unignore_mapping-1 (with_skill)

- SKILL.md: "Ignore mapping: ... A decision of a person: suggest it in the report, never set it." vs errors.md: "**Ignore mapping** with that reason is then the recommended scenario". Unclear whether "never set it" forbids testing it in a worktree. I tested it (S1, listed under Decisions for you) and tested Leave undecided (S2) as the agent's own fallback.
- "Lost ignore" is described only under NOT-MAPPED ("a NOT-MAPPED row with no flag ... `showPairs.py` notes it"). Here the lost ignore kept its `concept_id` and showed up as ERROR:PropertyUnitMismatch; the PropertyUnitMismatch section never mentions it, and showPairs did not note it. I found it through showGroup --full.
- "(any unitFix form: `p-tsh[mlu/l]`, `p-tsh[miu/l]`, `p-tsh[mlu/l->miu/l]`)": not true for the fixed form when MEASUREMENT_UNIT is empty.

### unmap_cold-1 (with_skill)

- "**Siblings come from the batch group** (`showGroup.py`), not from matching strings of `TEST_NAME`": for a pair with no group_id (MISSING / unmapped by the batch) there is no group, and the skill gives no fallback. I matched strings of TEST_NAME (the Finnish analyte word `kokojakauma` and `rdw`) and then used `showPairs.py 3002385` for the concept's pairs. Suggest: "When the pair has no group, find siblings by the analyte word of TEST_NAME, then read `showPairs.py <concept_id>`".
- tableFormats: `group_id` "keep (empty on a new row, or the group of the other units of its TEST_NAME)": the row exists but is not batch-mapped, and the other unit `[]` has no group either; I left it empty. The closest batch group (267, where the typo sibling sits) could arguably be used; unclear.
- "Web: ... Not needed when the error is about a concept ... or a pure 10^n factor" does not mention the case where 50 siblings of the same test are already mapped; I skipped the web on "No Finnish source found does not lower the confidence when the repo evidence is strong".

### unmap_cold-2 (with_skill)

- "Siblings come from the batch group (`showGroup.py`), not from matching strings of `TEST_NAME`": for a cold pair with no group_id there is no batch group, and the skill does not say what to do then. I used `showPairs.py kloridi` (a TEST_NAME substring) and `showPairs.py 3018572`, plus the b-natrium / b-kalium pairs, which is exactly string matching. A line "with no group, use findConcepts.py and showPairs.py on the candidate concept_ids" would help.
- "keep `group_id` (empty on a new row, or the group of the other units of its `TEST_NAME`)": clear; left empty (b-kloridi[] has none). Unclear whether to borrow the group of the panel (b-anionivaje is in group 116).
- "Web: one or two targeted searches ... Not needed when ..." lists cases where it is not needed, but not "when the repo siblings already decide a Map". I searched anyway.


## 3. Evidence

### delete_overwrite-1 (with_skill)

- showPairs / showWarnings: decisive. The warning text named the cause ("no target unit").
- showHistory: no history (only the eval base commit). It did not help, but it is cheap.
- showUnitRules --unit: decisive. It showed the rule already exists and the property has no conflicts.
- findConcepts tetani: decisive for choosing 10*3.[iU]/L over 10*3.[arb'U]/L, because every IU tetanus concept is on 10*3.[iU]/L.
- showGroup (batch group 37): it did not help. The group mixes unrelated analytes. The batch reason and alternatives were useful only to rule out a Remap.
- Web and Hecate: not fetched, as the skill says, because the error is about a concept's unit. Nothing was missed.

### delete_rule-1 (with_skill)

- showPairs/showWarnings/showHistory: they confirmed the mapping is right (high confidence) and there was no history. Useful, but they did not change the decision.
- showUnitRules --unit miu/l and --unit mu/l: decided the case.
- showReference on s-prl: useful to show that the new RangesMismatch is not a factor error.
- Web search (Finnish prolactin ranges): only Estonian results. It did not help and was not needed.
- Batch mapping evidence: the reasons ("[Units/volume] bcs UNIT miu/l and values 0.57-3.6") confirmed the concept quickly. Alternatives, group and candidates were not needed.

### hidden_rule-1 (with_skill)

- showPairs (deciles 27-32, range AF[27,33] vs MCHC 320-355): decisive.
- showGroup: decisive in confirming every other e-mch/MCH pair is on 3035941; group reflection empty, row's own batch reason empty ("-"), so the batch reason/alternatives gave nothing for this pair, but the group's other reasons helped.
- showUnitRules 3035941 --unit pg/cell: decisive that a Remap alone is not enough (no pg/cell rule anywhere).
- findConcepts --property "Entitic mass": confirmed the concept choice, ruled out method/cord/fetal variants.
- showHistory: no history, no effect.
- Web search: did not change anything (the skill says it is not needed for a pure concept/unit case; I ran one anyway). Hecate not needed.

### split_concept-1 (with_skill)

- showPairs on the TEST_NAME (deciles + ranges of s-testovl[] identical): decided it.
- showPairs on 36032269 and 3018301: confirmed the split (calculated vs direct, ~10x lower values on 3018301); useful to rule out the alternative.
- showGroup --candidates: Hecate already returned 36032269 at 0.98; saved a Hecate call. Batch reason of s-testovl[] was "-" (empty), so the reasons of s-testo-vl / s-tes-vlik ("vl" = vapaa laskettu) were what explained the code.
- showUnitRules: confirmed pmol/L target, conversion 1; low value but cheap.
- Web search: did not help.
- Nothing missed.

### unignore_mapping-1 (with_skill)

- showPairs (deciles 0-0.09 then 2, 6; empty batch reason): decisive together with showGroup.
- showGroup --full: decisive; it showed -l-ind and -i-ind IGNORE with the reason to reuse.
- showPairs on the three concept ids: confirmed same property/unit pattern; useful.
- showUnitRules 3052851 --unit index: confirmed no rule (ruled out Add conversion); minor.
- showHistory: only "eval base"; no help. Web search: no Finnish source; did not change anything. Hecate: not used, not needed.
- Batch evidence: the empty `reason`/`confidence` on a row whose siblings all have one was itself a signal of a stripped row; the group's sibling reasons were useful.

### unmap_cold-1 (with_skill)

- `showPairs.py`/`showWarnings.py`/`showHistory.py` (pair): set the starting point (NOT-MAPPED, deciles, ranges, no history). Useful, but no decision.
- `showGroup.py --guess --candidates`: nothing (no group); its second section listed the RDW rows only because my grep output followed it — no help.
- grep of `mapping.tsv` for `kokojakauma|rdw`: decided it (all spellings on 3002385 with high batch confidence and reasons).
- `showPairs.py 3002385`: confirmed the concept's pairs, target unit % and deciles identical to the pair. Useful.
- `showUnitRules.py 3002385 --unit %`: confirmed `% -> % x 1`, no conflicts; cheap reassurance.
- Batch evidence of the pair itself: none (not batch-mapped). Batch reasons of the siblings were useful; the alternative 3019897 on b-pvk+tkd,rdw gave me the only alternative to rule out.
- Web / Hecate: not fetched; not missed.
- `compareWithHead.py`: in "Changed pairs of the case" the `values_status` column shows only the HEAD value ("Not mapped ...") without `-> AGREE`, although the expectation line says AGREE; confusing.

### unmap_cold-2 (with_skill)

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

### delete_overwrite-1 (with_skill)

- 1 round. A high-confidence single scenario. Nothing would have saved a round.

### delete_rule-1 (with_skill)

- 1 round. A second round (Ignore warning RangesMismatch for s-prl) was not run, because errors.md says to report it. No earlier fetch would have saved anything.

### hidden_rule-1 (with_skill)

- 1 round. The PropertyUnitMismatch first check (batch group, property concepts) plus showUnitRules before testing ("A Map to a concept with no rule for the unit ends ERROR:PropertyUnitMismatch: check the rule before testing") saved a round of Remap-only.

### split_concept-1 (with_skill)

- One round: the repo evidence was conclusive before testing.

### unignore_mapping-1 (with_skill)

- 1 round. The rerun took seconds. A round would have been wasted only if I had believed the bogus "Fixed: yes" from the `[index]` form.

### unmap_cold-1 (with_skill)

- 1 round. Nothing would have saved a round; the only extra cost was finding siblings without a group.

### unmap_cold-2 (with_skill)

- One round. The single scenario was right; nothing would have been saved.


## 5. First change

### delete_overwrite-1 (with_skill)

- In errors.md, ERROR:MissingConversion "has no target unit": add "When the concept has no Group, take the precedent from the other concepts of the same analyte (`findConcepts.py <analyte>`: their target units) and the other units/TEST_NAMEs mapped to them. Add a concept rule only when no property rule from the pair's UNIT to the chosen unit exists."

### delete_rule-1 (with_skill)

- Make compareWithHead's "Fixed" ignore a values WARNING that a pair gets only because it is newly converted or mapped (it was "Not mapped" before). Or print "Fixed: yes (mapping); new values warning: s-prl[miu/l] RangesMismatch, report it", so the script agrees with the errors.md rule.

### hidden_rule-1 (with_skill)

- In errors.md PropertyUnitMismatch, add: "When the wrong concept is the cause and the unit is a synonym of the right concept's unit (pg/cell, /cell suffixes), Remap + property rule `<property> <UNIT> -> <unit> x 1`; Fix unit is the equivalent alternative", and add a unitHarmonisation `--add` example to tableFormats.md.

### split_concept-1 (with_skill)

- In "MISSING / First check" of errors.md, add: "When the same TEST_NAME has another unit mapped with the same deciles and ranges (`showPairs.py <TEST_NAME>`), Map to its concept; no web needed", and make `showPairs.py` print the deciles of the other units of the TEST_NAME for a MISSING pair.

### unignore_mapping-1 (with_skill)

- Fix `Selection._addFixedForms` so `TEST[UNIT]` (the fixed form) expands to `TEST[raw]` / `TEST[raw->UNIT]`, and make compareWithHead fail loudly (not "Fixed: yes") when a case term matches 0 pairs; then add to errors.md PropertyUnitMismatch / MissingConversion: "a row with a concept and no flag whose siblings with the same unit are IGNORE is a lost ignore (as under NOT-MAPPED)", with showPairs noting it for any status.

### unmap_cold-1 (with_skill)

- Give the NOT-MAPPED / MISSING path a sibling lookup that does not need a batch group: e.g. `showGroup.py --like <pair>` (or a `findPairs.py`) that matches the analyte part of TEST_NAME across `mapping.tsv` and prints the concepts those pairs use with counts, and say in SKILL.md to use it when `showGroup.py` reports "no group_id".

### unmap_cold-2 (with_skill)

- In SKILL.md step 2, add the path for a pair with no batch group: "No group_id (not mapped by the batch): the siblings are the pairs of the candidate concepts (`findConcepts.py`, then `showPairs.py <concept_id>`) and the same-prefix pairs of the panel; skip the web when they agree on the concept and the deciles/range match."
- Minor: in compareWithHead.py "Changed pairs of the case", values_status shows only the HEAD value ("Not mapped ...") while the other columns show before -> after; show it as before -> after too.
