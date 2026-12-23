# Suggestions of the agents, iteration-1

The retro answers of every run, by question. Read each next to the run's transcript and timing before acting on it; a suggestion seen in several cases weighs more.

## Files of the skill pointed to

| File | Mentions |
|---|---|
| `showPairs.py` | 26 |
| `showGroup.py` | 14 |
| `showUnitRules.py` | 10 |
| `showHistory.py` | 9 |
| `findConcepts.py` | 9 |
| `errors.md` | 8 |
| `tableFormats.md` | 8 |
| `SKILL.md` | 7 |
| `showWarnings.py` | 6 |
| `showReference.py` | 5 |
| `outsideEvidence.md` | 1 |
| `compareWithHead.py` | 1 |

## 1. Time lost

### delete_mapping-1 (with_skill)

- Very little. The whole case took about 6 tool calls, and the rerun of steps 4–5 took about 7 s.
- I lost a moment reading the `showPairs.py` "Batch mapping" block. For a MISSING pair it printed `vb-hb-co[%]	group 257	high	3010517` with the reason "same concept as vb-hb-co[%], the TEST_NAME with a unit". That row is really the `vb-hb-co[]` row, matched by TEST_NAME, so it looked as if the pair itself had a batch row. I had to grep mapping.tsv to check.
- `showPairs.py` printed "No row matches ['vb-hb-co[%]']" under "Concepts and their Groups" for a MISSING pair. The message is correct but it looks like an error.

### delete_unitfix-1 (with_skill)

- Very little; one round. The only detour was checking whether a direct **Map** would work: I had to run `showPairs.py 3018418` to find that other `[1]` pH pairs are `ERROR:PropertyUnitMismatch`. Nothing in the skill points from a MISSING pair with a non-standard unit to "check how this unit fares on the concept".
- The `showPairs.py` "Batch mapping" block was confusing: it printed `s-ph[1]	group 251	high	3018418` with reason "same concept as s-ph[ph], the TEST_NAME with a unit", although `s-ph[1]` has no row in mapping.tsv (that reason is the `s-ph[]` row). I had to grep mapping.tsv to confirm the pair is really absent.

### fragile_reference-1 (with_skill)

- Almost none. The one avoidable cost: `showGroup.py 'b-tacro[ug/l]'` without `--brief` printed all 61 pairs of batch group 81 (platelets, trimethoprim, troponin...), ~30 KB, of which only the 6 tacrolimus rows mattered. `showPairs.py 40653800` already gave the siblings.
- The rerun was fast (~8 s for steps 4-5).

### multi_cause-1 (with_skill)

- `showGroup.py <pairs>` without `--brief` printed 39.5 KB (all 50+52 pairs plus every reason); the output was truncated and I reran with `--brief` and a grep. For a two-pair call the brief view should be the default.
- `newScenario.py S1 --expect A --expect B` silently kept only B (`nargs="+"`, so the second flag overrides). Lost a step noticing it and rewriting `expected.tsv` by hand.

### property_remap-1 (with_skill)

- Almost none. The whole case took the local pull, two repo lookups and one round.
- `findConcepts.py cholesterol ldl --property "Moles/volume"` returned 0 concepts: the property column holds "Substance Concentration", not the LOINC name "Moles/volume". I lost one call. The table in SKILL.md gives the flag as `--property P` with no example of a valid value.

### real_difference-1 (with_skill)

- `setRow.py ks_test_warning ...` failed: the table key is the label (`ValuesMismatch`), not the file name. SKILL.md step 4 only shows `setRow.py mapping`; tableFormats.md says "a `_warning.tsv` (Ignore warning)" without naming the keys. One wasted call.
- Checking why the pair stayed WARNING after the ignore: had to read `SCRIPTS/5_EvaluateHarmonisedData/README.md` to learn a KS ignore does not change `harmonisation_values_status`.
- Two web searches with no Finnish result (expected for an aB- blood-gas code).

### scale_conversion-1 (with_skill)

- Almost none. The only slip: I passed both pairs as one quoted string (`'a[mmol/l] p-hco3[mmol/l]'`) and every script printed "No row matches"; one wasted call. The user request lists the pairs comma-separated, and the skill does not say each pair must be its own argument.
- `showUnitRules.py 'Substance Concentration'` repeated the same output as `showUnitRules.py 3016293` — a redundant call on my side.

### specimen_remap-1 (with_skill)

- `newScenario.py S1 --expect "a" --expect "b"`: the second `--expect` silently replaced the first (`nargs="+"` without `action="append"`); `expected.tsv` had only `l-metamye[]`. Noticed from the output, rewrote `expected.tsv` by hand. The SKILL example (`--expect "p-inr[inr]|MAPPED|AGREE"`) shows a single pair, nothing on several.
- One web search returned only risteys (forbidden) and foreign pages: no Finnish source. Low cost, no value.

### unmap-1 (with_skill)

- Almost none: the case was settled by step 0 plus `showGroup.py --brief`. Rerun took ~7 s.
- Small detour: checking `references/tableFormats.md` for whether to fill `confidence` / `reason` of the batch columns on a mapped row; it does not say (see 2).


## 2. Unclear instructions

### delete_mapping-1 (with_skill)

- `tableFormats.md` gives `setRow.py mapping ... --add concept_id=...` but does not say whether to fill the batch columns (`group_id`, `confidence`, `reason`, `alternative_mapping`) on a re-added or new row. I left them empty. Restoring the batch reason, or writing a short manual reason, would keep the Mapping Notes of the dashboard.
- "Not needed when the error is about a concept (a target unit, a Group's units) or a pure 10^n factor" (web) does not cover the MISSING case where a sibling of the same code is already mapped. I skipped the web based on "No Finnish source found does not lower the confidence when the repo evidence is strong".
- `showHistory.py` says "A deleted row has no entry here: check the table history, e.g. git log -S ...". In this repo `git log -S` found nothing (single base commit). That was fine, but the skill does not say what to conclude when the history is empty.

### delete_unitfix-1 (with_skill)

- errors.md: "`MISSING` (step 5 only): the Kanta pair is not in `mapping.tsv`: **Map** (or **Fix unit** first)." It does not say when to prefer Fix unit. I used: Fix unit when the same TEST_NAME is already mapped with a valid unit and the reported unit has no conversion rule.
- SKILL.md "Decisions for you: ... each pair mapped through an existing row" vs errors.md "Decisions for you: every new concept_id (Map, Remap), every ignore_undecided set ... and every Ignore warning" — the errors.md list omits Fix unit; I followed SKILL.md and listed it as 1 decision.
- unitFix `INJECTION_NOTES`: tableFormats.md lists the column but not what to write in a real (non-eval) row; I left it empty.

### fragile_reference-1 (with_skill)

- "Siblings come from the batch group (`showGroup.py`), not from matching strings of `TEST_NAME`": here the batch group is alphabetical-ish (group 81 = "tr*/ta*" codes) and mostly unrelated; the LOINC Group (`showPairs.py <group_id>`) was the useful sibling set for a values case. I used the LOINC Group instead.
- "Web: ... Not needed when the error is about a concept (a target unit, a Group's units) or a pure 10^n factor." A factor 2 in a concept rule is not 10^n, so it was not literally covered; I skipped the web because the raw deciles were identical across the pairs. A line like "or a conversion rule whose factor contradicts the identical raw values" would cover it.
- `--expect` uses `|` as separator: fine, but undocumented whether pair names with commas (b-takrolimuusi,massaspektrometrinen) are safe. They were.

### multi_cause-1 (with_skill)

- SKILL.md shows `newScenario.py S1 --expect "p-inr[inr]|MAPPED|AGREE"` with one pair only; nothing says several pairs go after one `--expect`. I rewrote `expected.tsv` with both pairs before the rerun.
- `showPairs.py` "Batch mapping" for a MISSING pair printed `ab-shco3[mmol/l] group 18 high 3014218 reason: same concept as ab-shco3[mmol/l]...` — this is the row of `ab-shco3[]`, shown under the MISSING pair's name. It looks as if the pair has a batch row. I read it as the sibling's row (confirmed in the "mapping.tsv rows of these TEST_NAMEs" table).
- Same for `showHistory.py`: "ab-shco3[mmol/l] (MISSING) mapping.tsv: concept_id=3014218" is the history of `ab-shco3[]`.

### property_remap-1 (with_skill)

- "`findConcepts.py <word> ... [--property P]`": it doesn't say that P is the `has_property` name (Substance Concentration), not the LOINC bracket text. I retried with "Substance Concentration".
- errors.md, PropertyUnitMismatch: "First check: how the other pairs of the same analyte and unit are mapped (`showPairs.py`, mapped pairs per concept)". `showPairs.py` of the pair shows only that pair. The siblings came from `showGroup.py --brief`, and `showPairs.py <concept>` confirmed them. I used both.
- The Preconditions say "say the scenarios run the committed code" when code or skills are uncommitted. In this repo `git status` showed nothing besides worktrees, so I noted it only briefly.

### real_difference-1 (with_skill)

- `newScenario.py S1 --expect "p-inr[inr]|MAPPED|AGREE"` plus "Ignore warning ... The mapping is right; the pair ends `MAPPED`" suggests the values status becomes AGREE. For a KS ignore it stays WARNING. I expected AGREE, got a DIFFERS, and explained it. The skill should say: for Ignore warning ValuesMismatch expect `MAPPED|WARNING` (or `|MAPPED|`).
- "Ignore warning `<label>`: ... Only ... with evidence that the difference is real" — no guidance on what counts as evidence when no Finnish page exists (blood-gas codes rarely have catalogue pages). I used sibling pairs of the same concept + specimen-mixed Group, per outsideEvidence.md "No Finnish source found does not lower the confidence".
- compareWithHead "Dashboard counts" in the template: nothing shows the warning count change (reviewed warnings) when step 7 is skipped; I wrote it by hand.

### scale_conversion-1 (with_skill)

- "Selecting pairs: Every script takes the same terms: an exact pair `TEST_NAME[UNIT]` ..." — does not say terms are separate arguments, nor that a comma-separated list from the user must be split. I split them.
- `setRow.py --delete` on `unitHarmonisation`: the key needed `HARMONISED_UNIT` too; only the example in `tableFormats.md` showed it ("--key context=3023024 UNIT=kpa "HARMONISED_UNIT=mm[Hg]" --delete"). Worked first time thanks to that example, but `setRow.py --help` does not say which columns form the key.
- "Don't test scenarios equivalent by construction: list them as equivalent." — clear; I listed "CONVERSION=1" as equivalent to deleting the row.

### specimen_remap-1 (with_skill)

- "Test two or more only when the evidence leaves a real choice" vs. 3000666 (same component, Blood, "by Manual count"): unclear whether a method-variant of the right system is a "real choice". I did not test it, listed it under Ruled out with the reason.
- "Decisions for you: ... each new concept_id": does a remap of two pairs to the same concept count as 1 or 2 decisions? I counted 1.

### unmap-1 (with_skill)

- `tableFormats.md` lists mapping.tsv columns as "`TEST_NAME`, `UNIT`, `concept_id`, `ignore_undecided`, `ignore_undecided_reason`", but the file also has `group_id`, `confidence`, `reason`, `alternative_mapping`. Nothing says whether a Map should fill them. I left them empty (the batch wrote them; the case report carries the reason).
- `showPairs.py` printed for the batch "reason: -" and "No row matches ['p-psa[ug/l]']" under "Concepts and their Groups" for an unmapped pair; the message suggests a wrong term rather than "not mapped, no concept". Ignored it.


## 3. Evidence

### delete_mapping-1 (with_skill)

- `showPairs.py` (pair): decisive. It showed MISSING, `vb` prefix, deciles and reference range, and the batch reason pointing to 3010517.
- `showGroup.py`: confirmed the specimen pattern (ab -> arterial, b -> blood, vb -> venous) and the venous siblings. Useful but redundant once the batch reason was seen.
- `showGroup.py --candidates`: printed the same table again, and the candidates section was cut off by my `head`. It did not help here.
- `showPairs.py 3010517`, `findConcepts.py`, `showUnitRules.py`: confirmed the concept is in the target with unit % and that `Mass fraction % -> % x1` applies. This was cheap reassurance and not decisive.
- `showWarnings.py`, `showHistory.py`: empty. They did not change anything.
- Web / Hecate: not fetched, and not missed.
- Batch evidence: the reason of the unit-less sibling ("same concept as vb-hb-co[%]") was the single most useful line. The group was useful. The reflection section was empty.

### delete_unitfix-1 (with_skill)

- showPairs (pair): decisive (deciles 7.34–7.45, ranges, MISSING, s-ph[ph] mapped).
- showPairs 3018418: decisive for ruling out a direct Map (PropertyUnitMismatch of the other `[1]` pairs).
- showUnitRules 3018418: confirmed no rule for `1`; useful.
- showWarnings / showHistory: empty, quick confirmation of no circle.
- Web / Hecate: not fetched, not needed (dimensionless pH).
- Batch mapping evidence: misleading here (the row it showed is not the pair's); showGroup not needed.

### fragile_reference-1 (with_skill)

- `showPairs.py`: gave the FRAGILE reference (2 pairs) and the raw deciles; decisive with `showReference.py`.
- `showReference.py`: decisive. Raw deciles of the pair vs "deciles harmonised" of the reference showed the doubling in one glance. (Its reference table has no CONVERSION or raw-deciles column, so I needed `showPairs.py 40653800` to confirm the raw values; adding both columns would make it self-sufficient.)
- `showUnitRules.py 44786754 --unit ug/l`: decisive, its CONFLICT line named the fix.
- `showWarnings.py`, `showHistory.py`: confirmed only one warning and no history; did not change the decision.
- `showGroup.py`: the batch reasons confirmed the tacrolimus mappings are high confidence (rules out Remap), but the reflection and the other 55 rows did not help.
- Web, Hecate, `--candidates`, `findConcepts.py`: not fetched, not needed.

### multi_cause-1 (with_skill)

- showPairs/showWarnings: set the labels; necessary.
- showHistory: confirmed no earlier row (no circle, no lost ignore); did not change the decision.
- showGroup (batch group, loinc_name_guess, sibling reasons): decisive for both. The sibling reason "same concept as ab-shco3[mmol/l]" and the guess "Hemoglobin [Mass/volume] in Blood" for b-hemoglobiini[g/l] decided the case. The group reflection was not needed.
- showPairs <concept_id>: confirmed with deciles/ranges; useful as a check.
- Web, Hecate, --candidates, findConcepts, showUnitRules: not fetched, not needed.

### property_remap-1 (with_skill)

- showPairs/showWarnings/showHistory: needed. They showed the Mass concept against mmol/l and that there was no earlier value (no circle).
- showGroup.py --brief: decisive. All the LDL mmol/l pairs of group 206 were on 3001308, and the batch `loinc_name_guess` of the pair itself was the Moles/volume LDL.
- showPairs.py 3001308: confirmed the deciles and the scale (2.6 M records, same range).
- findConcepts.py --property: listed the method variants (Direct, calculated) to rule out. It was useful but not decisive.
- showUnitRules.py: confirmed the x 1 rule and no conflicts. It was a formality here.
- Web and Hecate were not fetched and not needed.
- Batch evidence: this row's confidence, reason and alternatives were empty. Only `loinc_name_guess` (via showGroup) and the group's other pairs helped. The reasons of the siblings were not needed.

### real_difference-1 (with_skill)

- `showPairs.py` / `showWarnings.py` / `showHistory.py`: framed the case (KS 0.6, D5 -0.037, high confidence, no history). Useful.
- `showReference.py`: decisive — showed the Group mixes specimens and that plasma hospital pairs share the same shift.
- `showPairs.py 3044331`: decisive — the other arterial pairs have the same distribution.
- `showPairs.py 3041706 3016431`: ruled out the pH-adjusted remap. Useful.
- `showUnitRules.py 3044331 --unit mmol/l`: confirmed no conflict; did not change the decision.
- `showGroup.py --brief`: confirmed the ph7.4-korjattu arterial sibling exists separately. Mildly useful.
- Web searches: no Finnish source; did not change the decision. Hecate: not needed.
- Batch evidence (reason, high confidence, no alternatives): useful only to confirm there was no doubt about the concept.

### scale_conversion-1 (with_skill)

- `showPairs.py`: decisive at once (CONVERSION 1000 for mmol/l -> mmol/L, log10_D5 = 3).
- `showUnitRules.py 3016293 --unit mmol/l`: decisive, the CONFLICT line named the exact row and the 10^3 ratio.
- `showReference.py`: confirmed (raw deciles = reference deciles); not strictly needed after the CONFLICT line, but cheap.
- `showWarnings.py`, `showHistory.py`: confirmed both warnings and no circle; did not change the decision.
- Web, Hecate, `showGroup.py`, `findConcepts.py`: not fetched, correctly ("Not needed when the error is about ... a pure 10^n factor").
- Batch mapping (reason, group, confidence high): useful only to rule out a remap quickly; alternatives/reflection/candidates irrelevant here.

### specimen_remap-1 (with_skill)

- `showPairs.py`: decisive (concept system `^Stem cell product` vs prefix `l`; empty batch reason while `loinc_name_guess` says Blood).
- `showGroup.py --brief`: decisive — 9+ metamyelocyte siblings on 3002179, the `-m` ones on 3000666. The loinc_name_guess column and the reflection (the `-m` suffix note) were useful.
- `findConcepts.py metamyelocytes`: confirmed 3002179 is in the target, with its mapped-pair count; useful.
- `showWarnings.py`, `showHistory.py`: confirmed nothing else / no circle; did not change the decision.
- Web search: did not help (no Finnish page). Not needed given the repo evidence; the skill allows skipping it, I would skip it next time.
- Hecate / `--candidates`: not fetched, not needed.

### unmap-1 (with_skill)

- `showPairs.py` (step 0): showed p-psa[] already on 3013603 — decisive by itself.
- `showGroup.py --brief`: confirmed total vs free vs ratio split in group 200 and gave `loinc_name_guess` = total PSA. Useful.
- `showPairs.py 3013603`: target unit ug/L and sibling deciles; confirmatory.
- `showWarnings.py`, `showHistory.py`: empty, no effect (but cheap, fine).
- Not fetched: web, Hecate, `--candidates`, `findConcepts.py` — not needed. Batch reason/alternatives were empty for this row; the group's `loinc_name_guess` was the useful part.


## 4. Loop

### delete_mapping-1 (with_skill)

- One round. The local pull settled the concept, and S1 came back MAPPED / AGREE with no side effects. Nothing fetched earlier would have saved a round.

### delete_unitfix-1 (with_skill)

- 1 round. Nothing to save.

### fragile_reference-1 (with_skill)

- One round. The errors.md first check for values mismatch ("the reference ... When the pair is right and another pair of its reference is off, fix that pair instead"; "a concept rule that overrides the property rule ... CONFLICT") led straight to the fix.

### multi_cause-1 (with_skill)

- 1 round. The two pairs had independent causes, fixed by two rows of one scenario, as the skill says ("Pairs with different causes can be fixed by different rows of the same scenario").

### property_remap-1 (with_skill)

- 1 round. All the evidence needed was in the repo before the first test.

### real_difference-1 (with_skill)

- One round. Nothing would have saved a round; the only surprise (status stays WARNING) was a wrong expectation, not a wrong fix.

### scale_conversion-1 (with_skill)

- 1 round. The local pull plus `showUnitRules.py` settled it before any worktree; nothing to fetch earlier.

### specimen_remap-1 (with_skill)

- 1 round: the group evidence was unambiguous and S1 fixed both pairs with no side effects.

### unmap-1 (with_skill)

- 1 round. Nothing earlier would have saved anything.


## 5. First change

### delete_mapping-1 (with_skill)

- For a MISSING pair, have `showPairs.py` say explicitly that it has no mapping.tsv row, and print the batch rows that refer to it as "referenced by `vb-hb-co[]`: same concept as vb-hb-co[%] -> 3010517", instead of labelling them with the pair's own name. Also state in `tableFormats.md` whether a re-added row should carry batch columns or a manual `reason`.

### delete_unitfix-1 (with_skill)

- In errors.md, MISSING: "Fix unit when `TEST_NAME[<valid unit>]` is already mapped and the reported unit has no rule for the concept's property (check `showUnitRules.py <concept> --unit <unit>`); Map otherwise." And fix `showPairs.py` so the Batch mapping block of a MISSING pair says "no row" instead of showing a sibling's row.

### fragile_reference-1 (with_skill)

- In SKILL.md step 2 table, for "Values mismatch", put `showUnitRules.py <concept of each reference pair>` explicitly, and make `showReference.py` print each reference pair's CONVERSION and raw deciles plus any CONFLICT rule of its concept: then a doubled-reference case is diagnosed by one script.

### multi_cause-1 (with_skill)

- Make `newScenario.py` accept repeated `--expect` (`action="extend"`), and have `showPairs.py`/`showHistory.py` label rows taken from a different UNIT of the same TEST_NAME (e.g. "from ab-shco3[]") for MISSING pairs.

### property_remap-1 (with_skill)

- In errors.md, PropertyUnitMismatch "First check", name the commands directly: "`showGroup.py <pair> --brief` (siblings of the batch group with the same unit) and `findConcepts.py <analyte> --property <property the unit implies>`". Also give, in "Reading a unit", the exact `has_property` strings the scripts expect (e.g. mmol/l -> `Substance Concentration`).

### real_difference-1 (with_skill)

- In errors.md, Values mismatch, add: "Ignore warning ValuesMismatch leaves `harmonisation_values_status` = WARNING/DISAGREE (only a RangesMismatch ignore counts as passing); expect `<pair>|MAPPED|` and check the `ignore` column. setRow table name: `ValuesMismatch`."

### scale_conversion-1 (with_skill)

- In "Selecting pairs", add: "Give each term as its own argument (split a comma-separated list from the user); quote each one for the shell." And/or make the scripts split a single argument on spaces/commas.

### specimen_remap-1 (with_skill)

- Make `newScenario.py --expect` accept repeated flags (`action="extend"`), or document in SKILL.md step 4 that several pairs go after one `--expect` ("--expect "a|MAPPED|" "b|MAPPED|""), and print every pair written so a lost one is visible.

### unmap-1 (with_skill)

- In `references/tableFormats.md`, say what to do with `group_id` / `confidence` / `reason` / `alternative_mapping` when a scenario maps or remaps a row (leave, clear, or fill), and also: `compareWithHead.py` "Changed pairs of the case" shows values_status as the HEAD value only ("Not mapped ...") instead of "-> AGREE"; show the transition like the other columns.
