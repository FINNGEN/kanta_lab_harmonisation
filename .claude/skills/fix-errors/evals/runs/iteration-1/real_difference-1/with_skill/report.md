## Arterial ionized calcium lower than its Group — Values mismatch (KS WARNING) — 1 pair, 52852 records

**Input:** ab-ca-ion[mmol/l], ValuesMismatch (KS 0.6, log10_D5 -0.037) · **Source:** user · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| ab-ca-ion[mmol/l] | MAPPED / WARNING (KS, ignore FALSE) | MAPPED / WARNING (KS, ignore TRUE: reviewed) | 3044331 Calcium.ionized [Moles/volume] in Arterial blood | Ignore warning ValuesMismatch | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Ignore warning ValuesMismatch: `ignore` = TRUE on ab-ca-ion[mmol/l] in ks_test_warning.tsv | Recommended · high | yes | none | 1 |

### Rounds
- **Round 1:** local pull (status, warnings, history), `showReference.py` (deciles against LOINC Group 40652743, 38 pairs), `showPairs.py 3044331` (the other arterial pairs), `showPairs.py 3041706 3016431` (pH 7.4 adjusted concepts), `showUnitRules.py 3044331`, two web searches -> S1 (Ignore warning ValuesMismatch) -> Fixed: yes, no side effect, no warning row added or removed, no status count changed.

### Evidence
| pair | n | concept | CONVERSION | KS | log10_D5 | raw deciles (D1, D5, D9) |
|---|---|---|---|---|---|---|
| ab-ca-ion[mmol/l] | 52852 | 3044331 arterial blood | 1 | **0.6** | -0.037 | 1.00, 1.12, 1.22 |
| ab-kalsium,ionisoitunut,eitilattava[mmol/l] | 11752 | 3044331 | 1 | 0.4 | -0.029 | 1.02, 1.14, 1.24 |
| ab-ca++[mmol/l] | 1087 | 3044331 | 1 | 0.4 | -0.022 | 1.08, 1.16, 1.24 |
| p-kalsium,ionisoitunut[mmol/l] | 17656 | 3021347 serum/plasma | 1 | 0.5 (WARNING) | -0.029 | 1.04, 1.14, 1.23 |
| reference: Group 40652743 (38 pairs) | | | | | | 1.13, 1.22, 1.31 |

- The shift is small: log10_D5 -0.037 is a median 8 % lower (1.12 vs 1.22 mmol/L), far from a 10^n factor or a molar mass. Unit and conversion (mmol/l -> mmol/L, factor 1) are right; no conflicting unit rule for 3044331.
- The other arterial pairs of the same concept have the same low distribution (D5 1.14 and 1.16, KS 0.4, just under the 0.5 threshold), and several hospital plasma pairs (p-kalsium,ionisoitunut, p-kalsium-ioni,aktuaali, fp-ca-ion.) are WARNING with the same shift. ab-ca-ion is not an outlier of its own kind; it is the largest and most clearly hospital/ICU-sampled one.
- The reference Group mixes specimens (arterial, venous, capillary blood and serum/plasma) and is dominated by outpatient serum pairs. Arterial ionized calcium is measured on blood-gas analysers at the actual pH in acutely ill patients (ICU, theatre), where hypocalcaemia is common: a real difference of population and specimen, the case the README describes for Solution 4.
- Remap to pH 7.4 adjusted arterial (3041706) is ruled out: the pH-adjusted pairs sit at D5 about 1.23 (serum-like), while this pair sits at 1.12; and the lab writes the pH-adjusted arterial result as a separate code (ab-kalsium,ionisoitunut,ph7.4-korjattu, already mapped to 3041706). ab-ca-ion is the actual (non-adjusted) value.
- Batch mapping: group 186, confidence high, reason "Calcium.ionized bcs ab-ca-ion ... in Arterial blood bcs prefix ab-"; no alternative given. History: no earlier value, no CIRCLE.
- **Decided by:** the sibling arterial pairs of 3044331 having the same distribution, the specimen-mixed Group as reference, and the size of the shift (8 %, no factor).
- Sources: no Finnish source found (searched "aB-Ca-Ion" in Finnish lab catalogues; only Estonian/Swedish pages came up, not used); the decision rests on the repo data.

### S1 — Ignore warning ValuesMismatch (recommended) — .worktrees/S1
**Changes:** Ignore warning flags: `DATA/5_EvaluateHarmonisedData/ks_test_warning.tsv`, row `ab-ca-ion	mmol/l	WARNING	0.6	-0.037	40652743`: `ignore` FALSE -> TRUE.
**Why:** the mapping, unit and conversion are right; the lower values are a real difference (arterial blood, actual pH, acutely ill patients) shared by the other arterial pairs of the concept.
**Expected -> Result:** expected ab-ca-ion[mmol/l] MAPPED / AGREE, got MAPPED / WARNING — differs because the expectation was wrong: per `SCRIPTS/5_EvaluateHarmonisedData/README.md`, a KS `ignore` does not change `harmonisation_values_status` (only a range-test ignore counts as passing); the flag marks the warning reviewed and removes it from the dashboard Warnings(total). compareWithHead: Fixed: yes.
**Side effects:** none (reference changes only: none — a WARNING pair is already in the references, so the flag moves no other pair).
**Dashboard counts:** mapping_status and harmonisation_values_status counts unchanged; one KS warning now reviewed (ignore TRUE).
**Decisions for you:** 1 — Ignore warning ValuesMismatch on ab-ca-ion[mmol/l] (accept the 8 % lower arterial ionized calcium as a real difference).

### Ruled out
- Fix unit / Fix conversion: log10_D5 -0.037, no 10^n factor or molar mass; raw values already in mmol/L range of ionized calcium.
- Remap to 3041706 (pH 7.4 adjusted, arterial): values do not fit the pH-adjusted pairs (D5 ~1.23 vs 1.12), and the adjusted value has its own Kanta code.
- Remap to 3021119 (blood) / 3021347 (serum or plasma): prefix ab- is arterial blood; same Group and same reference, so it would not change the comparison.
- Overwrite target unit: most pairs agree in mmol/L.
- Leave undecided: not needed, the evidence is sufficient.

### Left out / reported
- Other KS WARNINGs with the same cause, not fixed (outside the call): ab-ca-i7.4[mmol/l] (KS 0.5), fp-ca-ion.[mmol/l], p-kalsium-ioni,aktuaali[mmol/l], p-kalsium,ionisoitunut[mmol/l] (KS 0.5, log10_D5 about -0.03). They look like the same real hospital-population difference and can be reviewed as one case.
- Group 40652743 mixes arterial, venous, capillary blood and serum/plasma, so blood-gas pairs are compared with mostly outpatient serum values; specimen-driven warnings are expected there.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
