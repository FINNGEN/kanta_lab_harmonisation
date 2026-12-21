## 1. Time lost
- The first local pull matched 0 rows: I passed the six pairs as one shell string. "Every script takes the same terms, each its own argument" is in "Selecting pairs" at the end of SKILL.md, not in step 0, where the call is written `python3 $S/showPairs.py <pairs>`.
- Otherwise fast: the first check of MissingConversion in errors.md ("Find the analogous rule (`showUnitRules.py <property> --unit <UNIT>`, e.g. `mu/l -> 10*-3.[iU]/L x 1` for a missing `miu/l`)") pointed straight at the fix.

## 2. Unclear instructions
- These two contradict each other. compareWithHead says "Fixed: no (s-prl[miu/l] still WARNING)", using the README rule "no pair of the call ... has a new problem". errors.md MissingConversion says "Once converted, the pair is compared: a values warning it brings out is reported, not fixed here." I followed errors.md: the pair is done and the warning is reported. The script could tell "values warning first seen after conversion" apart from a real failure.
- "Fixed" in the Summary table: unclear whether to copy the script's "no" or the judged "yes". I wrote both.
- "A row added to `unitHarmonisation.tsv` goes at the end, after the concept rules": clear. The diff puts a property rule after the concept rules, which looks odd but is accepted.

## 3. Evidence
- showPairs/showWarnings/showHistory: they confirmed the mapping is right (high confidence) and there was no history. Useful, but they did not change the decision.
- showUnitRules --unit miu/l and --unit mu/l: decided the case.
- showReference on s-prl: useful to show that the new RangesMismatch is not a factor error.
- Web search (Finnish prolactin ranges): only Estonian results. It did not help and was not needed.
- Batch mapping evidence: the reasons ("[Units/volume] bcs UNIT miu/l and values 0.57-3.6") confirmed the concept quickly. Alternatives, group and candidates were not needed.

## 4. Loop
- 1 round. A second round (Ignore warning RangesMismatch for s-prl) was not run, because errors.md says to report it. No earlier fetch would have saved anything.

## 5. First change
- Make compareWithHead's "Fixed" ignore a values WARNING that a pair gets only because it is newly converted or mapped (it was "Not mapped" before). Or print "Fixed: yes (mapping); new values warning: s-prl[miu/l] RangesMismatch, report it", so the script agrees with the errors.md rule.
