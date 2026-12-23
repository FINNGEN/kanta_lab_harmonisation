## Tetanus IgG antibody has no target unit — ERROR:MissingConversion — 1 pair, 128 records

**Input:** s-clteabg[iu/ml] (ERROR:MissingConversion) · **Source:** user · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| s-clteabg[iu/ml] | ERROR:MissingConversion | MAPPED | 3013924 Clostridium tetani IgG Ab [Units/volume] in Serum | Overwrite target unit (10*3.[iU]/L) | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | harmonisedUnitOverwrite 3013924 -> 10*3.[iU]/L (existing rule iu/ml -> 10*3.[iU]/L x 1) | Recommended · high | yes | none (s-clteabg[] gets the target unit, no values) | 1 |

### Rounds
- **Round 1:** local pull showed the concept has no target unit (not in lab2clean, no overwrite row); `showUnitRules.py 3013924 --unit iu/ml` showed the property rule `iu/ml -> 10*3.[iU]/L x 1` already exists, and `findConcepts.py tetani` showed every other quantitative tetanus antibody concept with an IU unit is on 10*3.[iU]/L in lab2clean -> S1 (Overwrite target unit) -> MAPPED, conversion 1, no new warning, no side effect.

### Evidence
| pair | n | concept | target unit | HARMONISED_UNIT | raw deciles |
|---|---|---|---|---|---|
| s-clteabg[iu/ml] | 128 | 3013924 Clostridium tetani IgG Ab [Units/volume] in Serum | **(none)** | **(none)** | 0.2 … 5.3 |
| s-clteabg[] | 45 | 3013924 | **(none)** | | |
| s-clteab[iu/ml] | 520 | 3045439 Clostridium tetani toxoid Ab [Units/volume] in Serum | 10*3.[iU]/L (lab2clean) | 10*3.[iU]/L x 1 | 0.28 … 3.7 |

- Warning: "concept_id 3013924 has no target unit (not in lab2clean, no row in harmonisedUnitOverwrite.tsv), so UNIT 'iu/ml' cannot be converted". The concept has no LOINC Group, so there are no Group siblings to copy an overwrite row from.
- The concept is right: the code says IgG (`-abg`), the property (Arbitrary Concentration) fits iu/ml, and the batch reason is consistent. The batch alternatives (3039183 toxoid IgG, Serum or Plasma, by Immunoassay, whose unit is arb'U; 3045439 toxoid Ab, which leaves out IgG) are no better fits. The error is about the concept's unit, not the choice of concept.
- Tetanus antitoxin IgG is reported in IU/mL against the WHO standard. The lab2clean tetanus concepts with IU (3045439, 3049855, 3048221, 40761864, IgE 3018786) are all on 10*3.[iU]/L. The deciles of s-clteabg[iu/ml] (0.2–5.3) have the same scale as the sibling s-clteab[iu/ml] (0.28–3.7, already on 10*3.[iU]/L).
- **Decided by:** `showUnitRules.py` (the rule iu/ml -> 10*3.[iU]/L x 1 exists, no conflicts) and `findConcepts.py tetani` (the target unit of the other tetanus IU concepts).
- Sources: not needed. The error is about a concept's target unit, and the unit of the pair (iu/ml) is explicit.

### S1 — Overwrite target unit of 3013924 to 10*3.[iU]/L (recommended) — .worktrees/S1
**Changes:**
- harmonisedUnitOverwrite.tsv: add `3013924	10*3.[iU]/L	not in lab2clean; tetanus IgG Ab is reported in IU/mL (WHO standard), like Clostridium tetani toxoid Ab 3045439`
- No new conversion: the property rule `Arbitrary Concentration	iu/ml	10*3.[iU]/L	1` already exists.

**Why:** IU/mL = 10*3.[iU]/L exactly. It is the same target unit as the other tetanus antibody concepts and the sibling s-clteab[iu/ml], so it needs no new rule.
**Expected -> Result:** s-clteabg[iu/ml] MAPPED / any -> MAPPED / "No value: fewer than 1000 values or 60 subjects". Matches. HARMONISED_UNIT (none) -> 10*3.[iU]/L, CONVERSION 1.
**Side effects:** s-clteabg[] (45 records, no unit, no values) is listed because its concept now has a target unit. Its status is unchanged (MAPPED), so this is expected and harmless. (Reference changes only: none.) Warning rows: MissingConversion removed for s-clteabg[iu/ml]. Step 4 validation: no new ERROR or WARNING.
**Dashboard counts:** ERROR 622 -> 621; MAPPED 11,580 -> 11,581 (newly MAPPED: 1 pair, 128 records).
**Decisions for you:** 1. The new target unit 10*3.[iU]/L for concept 3013924, with a new harmonisedUnitOverwrite row. The pair keeps its existing concept_id 3013924, which the batch chose at medium confidence.

### Ruled out
- Add conversion: not possible on its own, because the concept has no target unit to convert to.
- Remap to 3045439 (toxoid Ab, the sibling's concept): it would fix the unit, but it drops the IgG that the code states, and it would split s-clteabg[iu/ml] from s-clteabg[] (on 3013924).
- Remap to 3039183 (toxoid IgG, Serum or Plasma, by Immunoassay): its unit is 10*3.[arb'U]/L, not IU, and the code states neither the method nor plasma.
- Fix unit: iu/ml is right for this test.
- Ignore warning MissingConversion: the values would stay unconverted, and a fix exists.

### Left out / reported
- Not tested: s-clteabg[iu/ml] has fewer than 1000 values, so its values are not compared even once it is MAPPED.
- s-clteab[spu/ml] (same analyte) is NOT-MAPPED. It is outside this call and was not touched.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
