## 1. Time lost
- Little. The only reading that was not needed was the long `showGroup.py --full` output (52 pairs, reasons and the whole group reflection) when the answer was in the 4 methemoglobin rows of it.
- Interpreting `compareWithHead.py` took a moment: S1 (the right fix) printed "Fixed: no", S2 (wrong by 10^3) printed "Fixed: yes".

## 2. Unclear instructions
- "Fixed: yes / no (the README rule: ... no pair of the call or of their concepts and Groups has a new problem)": a sibling going DISAGREE -> WARNING is counted as a "new WARNING ... (was DISAGREE)", i.e. an improvement is reported as a failure. I judged S1 fixed and explained it in the report.
- Conversely "Brought out by the fix (report it, not a failure): vb-hb-met[%] is now MAPPED and shows DISAGREE" makes S2 "Fixed: yes" although the pair's own values are off by 10^3 because of the rule the remap picks up. errors.md says "A remap can need a rule too: check showUnitRules.py <new concept> --unit <UNIT> before testing" but nothing says a CONFLICT found there belongs in the same scenario, nor that a remap landing on a 10^n DISAGREE is not fixed. I put the rule deletion in S1 and kept S2 as a control.
- Guardrail "Fix the pairs you were given. Errors a fix brings out in other pairs ... are reported, not fixed" vs. deleting a concept rule that also changes a sibling (vb-methemoglobiini[%], wanted). Not clear whether a wanted side effect on a sibling is allowed; I allowed it because the rule is the cause of the case pair's problem, and listed it under Decisions for you.

## 3. Evidence
- showPairs / showWarnings: set the problem (Decimal mass fraction vs %; deciles 0.2-1.1). Decisive.
- showHistory: no history; did not change anything (confirmed no CIRCLE).
- showGroup --full: decisive (venous methemoglobin siblings on 3024889; empty batch reason on the case row was a hint). The batch reason/alternatives/reflection of the other rows were useful context (the reflection explained why the oxyhemoglobin rows took "[Pure mass fraction]" concepts, which pointed to the same failure mode); candidates not needed.
- findConcepts methemoglobin: confirmed the two families (Mass fraction Group 40653325 vs Decimal mass fraction Group 40653324, the latter with 0 pairs). Useful.
- showUnitRules 3024889 --unit %: decisive for the "then scale" part (CONFLICT x1000). Fetching it before testing saved a round.
- Web, Hecate: not fetched, not needed (concept property and 10^3 factor).

## 4. Loop
- 1 round (S1 + S2 in parallel). A remap-only round would have shown DISAGREE log10_D5 = 3 and needed a second round; it was saved by running showUnitRules on the remap target first, as errors.md suggests.

## 5. First change
- Make `compareWithHead.py` judge Fixed by severity (DISAGREE -> WARNING is not a new problem) and treat a case pair that becomes MAPPED with a 10^n log10_D5 as not fixed (or flag it "factor error, likely a rule"); and add to errors.md, PropertyUnitMismatch: "If showUnitRules on the remap target shows a CONFLICT for the UNIT, delete/fix that rule in the same scenario."
