## LDL cholesterol in mmol/l on a mass concept — PropertyUnitMismatch — 1 pair, 20,920 records

**Input:** ldl-kolesteroli[mmol/l] (ERROR:PropertyUnitMismatch) · **Source:** user (dashboard) · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| ldl-kolesteroli[mmol/l] | ERROR:PropertyUnitMismatch | MAPPED (AGREE) | 3001308 Cholesterol in LDL [Moles/volume] in Serum or Plasma | Remap | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Remap ldl-kolesteroli[mmol/l] 40758569 -> 3001308 | Recommended · high | yes | none | 1 |

### Rounds
- **Round 1:** local pull (status, warnings, history) showed a mmol/l pair on a Mass/volume concept (VAP method); `showGroup.py` and `showPairs.py 3001308` showed every other LDL pair in mmol/l of batch group 206 on 3001308; `findConcepts.py --property "Substance Concentration"` and `showUnitRules.py 3001308 --unit mmol/l` confirmed the target and the rule (x 1) -> S1 Remap -> MAPPED / AGREE, no side effects.

### Evidence
| pair | n | concept_id | concept_name | property | target unit | UNIT | raw deciles |
|---|---|---|---|---|---|---|---|
| ldl-kolesteroli[mmol/l] (HEAD) | 20,920 | 40758569 | **Cholesterol.in LDL (real) [Mass/volume] in Serum or Plasma by VAP** | **Mass Concentration** | **mg/L** | mmol/l | 1.1 … 3.5 |
| kolesteroli,lowdensity[mmol/l] | 5,977 | 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | Substance Concentration | mmol/L | mmol/l | 1.7 … 4.2 |
| p-kol-ldl[mmol/l] | 534,892 | 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | Substance Concentration | mmol/L | mmol/l | 1.3 … 3.8 |

- `mmol/l` is a Substance Concentration unit; the current concept is Mass/volume (mg/L) and also names a specific method (VAP, Vertical Auto Profile) that Finnish labs do not report under this name. Both warnings of the pair (PropertyUnitMismatch, MissingConversion) come from that mismatch.
- The row has no batch confidence, reason or alternative; the batch's `loinc_name_guess` for it is "Cholesterol in LDL [Moles/volume] in Serum or Plasma", i.e. 3001308.
- In batch group 206, all LDL pairs in mmol/l (kolesteroli,lowdensity, p-kolesteroli,ldl, s-ldl-kolesteroli) are on 3001308, which holds 38 pairs and 2.59 M records (LOINC Group 40652806).
- Deciles 1.1–3.5 mmol/l and reference range [,3] match the LDL siblings in mmol/l (same scale, no 10^n factor).
- The row was never changed before (history: only the eval base commit): no circle.
- **Decided by:** the unit against the concept's property, and the mapping of the other LDL mmol/l pairs of the batch group (repo evidence).
- Sources: not needed: the error is about the concept's property against a standard SI unit, and the repo evidence is strong.

### S1 — Remap to 3001308 (recommended) — .worktrees/S1
**Changes:** mapping.tsv: `ldl-kolesteroli	mmol/l` concept_id 40758569 -> 3001308 (no flag).
**Why:** mmol/l is Moles/volume; 3001308 is the generic LDL cholesterol [Moles/volume] in Serum or Plasma used by every other LDL mmol/l pair of the batch group, with rule Substance Concentration mmol/l -> mmol/L x 1.
**Expected -> Result:** ldl-kolesteroli[mmol/l] ERROR:PropertyUnitMismatch -> MAPPED / AGREE (KS 0.3, log10_D5 -0.114, range_match 1; reference LOINC Group 40652806, 17 pairs); matches.
**Side effects:** none (reference changes only: none). Warning rows removed: PropertyUnitMismatch and MissingConversion of ldl-kolesteroli[mmol/l]. Step 4 validation: no new ERROR or WARNING.
**Dashboard counts:** ERROR 622 -> 621; MAPPED 11,580 -> 11,581 (+20,920 records); AGREE 1,122 -> 1,123.
**Decisions for you:** new concept_id 3001308 for ldl-kolesteroli[mmol/l] (instead of 40758569).

### Ruled out
- Fix unit (to mg/l): the deciles 1.1–3.5 are LDL in mmol/l; in mg/l they would be ~1000x too small.
- Add conversion (mmol/l -> mg/L for 40758569): would keep a method-specific (VAP) mass concept and need a molar-mass factor for a pair whose siblings are all in mmol/L on 3001308.
- Remap to 42870529 (Direct assay) or 3038988 (by calculation): TEST_NAME names no method; the generic concept is what the group uses.
- Ignore warning PropertyUnitMismatch: the difference is a wrong concept, not a real exception.

### Left out / reported
- The specimen column shows prefix `ldl` / "not checked" for this TEST_NAME (no specimen prefix in the code); nothing to fix, has_system Serum or Plasma is the expected one.
- Worktree S1 ran the committed code; there are uncommitted changes outside DATA (skill files) in the main repo, not used by the run.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
