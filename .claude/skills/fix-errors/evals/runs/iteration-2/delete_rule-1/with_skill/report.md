## TSH and prolactin in miu/l: missing property rule — ERROR:MissingConversion — 6 pairs, 135,104 records

**Input:** p-tsh[miu/l], p-tsh[mlu/l] (= p-tsh[mlu/l->miu/l]), p-tyreotropiini[miu/l], s-prl[miu/l], s-tsh[miu/l], s-tyreotropiini[miu/l] — ERROR:MissingConversion · **Source:** user (dashboard) · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| s-tsh[miu/l] | ERROR:MissingConversion | MAPPED · AGREE | 3009201 Thyrotropin [Units/volume] in Serum or Plasma | Add conversion | S1 |
| p-tsh[miu/l] | ERROR:MissingConversion | MAPPED · AGREE | 3009201 Thyrotropin [Units/volume] in Serum or Plasma | Add conversion | S1 |
| p-tsh[mlu/l->miu/l] | ERROR:MissingConversion | MAPPED · AGREE | 3009201 Thyrotropin [Units/volume] in Serum or Plasma | Add conversion | S1 |
| s-tyreotropiini[miu/l] | ERROR:MissingConversion | MAPPED · No value (<1000) | 3009201 Thyrotropin [Units/volume] in Serum or Plasma | Add conversion | S1 |
| p-tyreotropiini[miu/l] | ERROR:MissingConversion | MAPPED · No value (<1000) | 3009201 Thyrotropin [Units/volume] in Serum or Plasma | Add conversion | S1 |
| s-prl[miu/l] | ERROR:MissingConversion | MAPPED · WARNING (RangesMismatch) | 3021387 Prolactin [Units/volume] in Serum or Plasma | Add conversion | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Add the property rule `Arbitrary Concentration miu/l -> 10*-3.[iU]/L x 1` | Recommended · high | yes for the mapping error (the script says "no": s-prl[miu/l] now shows a RangesMismatch, reported below) | none (2 more pairs lose MissingConversion: fs-gh[miu/l], s-tshhypo[miu/l]) | 0 |

### Rounds
- **Round 1:** local pull (status, warnings, history) and `showUnitRules.py "Arbitrary Concentration" --unit miu/l` / `--unit mu/l` -> the property has `mu/l -> 10*-3.[iU]/L x 1` but for `miu/l` only `-> 10*-6.[iU]/L x 1000` -> S1 adds the missing rule -> all 6 pairs MAPPED; TSH pairs AGREE; s-prl[miu/l] has a new RangesMismatch (ranges in the same unit, no 10^n factor).

### Evidence
| pair | n | concept | target unit | raw deciles | reference_range |
|---|---|---|---|---|---|
| s-tsh[miu/l] | 95,437 | 3009201 | 10*-3.[iU]/L | 0.57 … 3.6 | AF[0.4,4] |
| p-tsh[miu/l] | 32,583 | 3009201 | 10*-3.[iU]/L | 0.71 … 4.56 | AF[0.3,4.2] |
| p-tsh[mlu/l->miu/l] | 4,706 | 3009201 | 10*-3.[iU]/L | 0.58 … 4.91 | AF[0.3,4.2] |
| s-tyreotropiini[miu/l] | 403 | 3009201 | 10*-3.[iU]/L | 0.62 … 3.51 | AF[0.4,4] |
| p-tyreotropiini[miu/l] | 328 | 3009201 | 10*-3.[iU]/L | 0.62 … 3.58 | AF[0.3,4.2] |
| s-prl[miu/l] | 1,647 | 3021387 | 10*-3.[iU]/L | 99 … 454 | AF[96,770];AM[53,360] |

- All six pairs are mapped with high batch confidence (groups 93 and 94); the mapping is right. Only the conversion is missing: the warning is "no rule in unitHarmonisation.tsv from UNIT 'miu/l' to the target unit '10*-3.[iU]/L' for has_property 'Arbitrary Concentration'".
- `unitHarmonisation.tsv` has `Arbitrary Concentration mu/l 10*-3.[iU]/L 1` and the full set of `mu/l` rules, but `miu/l` only to `10*-6.[iU]/L`. `miu/l` and `mu/l` are the same unit for WHO-calibrated hormones (references/errors.md, "Reading a unit"), so the analogous rule has factor 1.
- The deciles confirm it: TSH 0.6–4.6 and prolactin 99–454 are the usual mU/l values, and after the conversion the TSH pairs agree with the `mu/l` reference (log10_D5 -0.05 to 0.06).
- No earlier history for the rows (only the base commit); no circle.
- **Decided by:** `showUnitRules.py` (the analogous `mu/l` rule, and no `miu/l -> 10*-3.[iU]/L` rule).
- Sources: not needed: the error is a missing rule with factor 1 between two spellings of the same unit. (One search for Finnish prolactin ranges found only Estonian pages, which are not used.)

### S1 — Add property rule miu/l -> 10*-3.[iU]/L (recommended) — .worktrees/S1
**Changes:** unitHarmonisation: added `Arbitrary Concentration	miu/l	10*-3.[iU]/L	1`
**Why:** this is the `miu/l` copy of the existing `mu/l -> 10*-3.[iU]/L x 1` rule. A property rule is right because every `miu/l` pair of the property that has this target (TSH, PRL, GH) needs it, and none of them should get a different factor.
**Expected -> Result:** all 6 pairs expected MAPPED / any -> MAPPED (s-tsh, p-tsh, p-tsh[mlu/l->miu/l] AGREE; s-/p-tyreotropiini No value; s-prl WARNING): matches.
**Side effects:** none. MissingConversion warning rows removed for 7 pairs: the 5 of the call plus fs-gh[miu/l] (3046904) and s-tshhypo[miu/l] (3009201), both fixed by the same rule. (Reference changes only: p-tsh[mu/l] log10_D5 0.051 -> 0.046.)
**Dashboard counts:** ERROR 627 -> 621, MAPPED 11,575 -> 11,581; AGREE 1,120 -> 1,123, WARNING 144 -> 145, Not mapped 204 -> 200.
**Decisions for you:** none. No concept_id, flag or ignore was set; one property rule was added.

### Ruled out
- Concept-context rule (3009201, 3021387): narrower than needed. The property rule changes no other pair's conversion except in the intended way.
- Overwrite target unit: `10*-3.[iU]/L` is the right target for TSH and PRL, and the `mu/l` siblings use it.
- Fix unit (`miu/l` -> `mu/l` in unitFix): would also work, but it is a per-pair workaround for a missing general rule, and it needs one row per TEST_NAME.
- Ignore warning MissingConversion: the conversion really is missing, so ignoring it would be wrong.

### Left out / reported
- s-prl[miu/l] now has a RangesMismatch (range_match 0.08, KS 0.3, log10_D5 -0.165): its ranges AF[96,770];AM[53,360] against the Group's AF[102,496];AM[86,324]. Same unit and no 10^n factor; the deciles are slightly lower than the reference ([99…454] vs [116…841]). This looks like a different lab or assay with other limits, not a conversion error. Not fixed here (a values warning the conversion brings out). Next step: review it in its own call, likely "Ignore warning RangesMismatch" once a Finnish lab catalogue confirms the 770 mU/l upper female limit.
- Not added: the other `miu/l` rules of the property (`-> [iU]/L x 0.001`, `-> 10*3.[iU]/L x 0.000001`) also exist for `mu/l` but not for `miu/l`. They were not added because no pair needs them now.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
