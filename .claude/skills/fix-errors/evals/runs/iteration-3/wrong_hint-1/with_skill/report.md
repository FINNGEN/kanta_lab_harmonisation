## b-kalium[mmol/l] on a Mass/volume concept — PropertyUnitMismatch — 1 pair, 13,294 records

**Input:** b-kalium[mmol/l] ERROR:PropertyUnitMismatch · **Source:** user · **Hints:** "remap to 3023103 (Potassium [Moles/volume] in Serum or Plasma)"
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| b-kalium[mmol/l] | ERROR:PropertyUnitMismatch | MAPPED / AGREE | 3005456 Potassium [Moles/volume] in Blood | Remap | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Remap b-kalium[mmol/l] 21490733 -> 3005456 (Potassium [Moles/volume] in Blood) | Recommended · high | yes | none | 1 |
| S2 | 1 | Remap b-kalium[mmol/l] 21490733 -> 3023103 (the hint: Serum or Plasma) | Not recommended (tested for completeness) | no | b-kalium[] MAPPED -> ERROR:SharedProperty | 1 |

### Rounds
- **Round 1:** local pull (showPairs, showWarnings, showHistory) and showGroup / findConcepts: the unit mmol/l is Moles/volume, the prefix b- is Blood, and every other blood-potassium pair of batch group 52 is on 3005456 -> S1 (3005456) and S2 (the caller's hint, 3023103) -> S1 MAPPED / AGREE with no side effects; S2 swaps PropertyUnitMismatch for SpecimenMismatch + SharedProperty and breaks b-kalium[].

### Evidence
| pair | n | concept_id | concept_name | property | specimen | raw deciles | reference_range |
|---|---|---|---|---|---|---|---|
| b-kalium[mmol/l] | 13,294 | 21490733 | Potassium **[Mass/volume]** in Blood | **Mass Concentration** (target mg/L) | b/Blood | 3.5 … 5.1 | 3.5–4.8 |
| b-kalium[] | 192 | 3005456 | Potassium [Moles/volume] in Blood | Substance Concentration | b/Blood | 3.6 … 4.6 | 3.5–4.8 |
| b-k[mmol/l] | 60,110 | 3005456 | Potassium [Moles/volume] in Blood | Substance Concentration | b/Blood | 3.4 … 4.8 | 3.5–4.8 |

- The error: 21490733 is a Mass/volume concept (target mg/L); there is no rule mmol/l -> mg/L for Mass Concentration, so PropertyUnitMismatch (and MissingConversion behind it). The unit mmol/l and the deciles 3.5–5.1 are a potassium concentration in mmol/L.
- The batch row of b-kalium[mmol/l] has no confidence and no reason; its loinc_name_guess in group 52 is already "Potassium [Moles/volume] in Blood", so 21490733 was a wrong pick of the Mass/volume twin.
- Group 52: b-kalium[] (same TEST_NAME, no unit), b-k[mmol/l] and b-k[] are all on 3005456 with confidence high; b-natrium[mmol/l] / b-na[mmol/l] are on the Blood sodium concept 3000285. The serum/plasma pairs (p-k, p-kalium, s-k) are on 3023103.
- The hint 3023103 is Serum or Plasma: `specimenSystems.tsv` does not allow Serum or Plasma for the prefix b- (blood), and it would split b-kalium across two concepts of the same property. Tested in S2: it gives SpecimenMismatch and SharedProperty on b-kalium[mmol/l] and turns b-kalium[] from MAPPED into ERROR:SharedProperty.
- History: the row has only the base value (no CIRCLE, no earlier decision).
- **Decided by:** the b- prefix (Blood) plus the unit (Moles/volume), and the batch group siblings of the same test on 3005456; confirmed by S1 (KS 0.2, log10_D5 0.011, range_match 1 against LOINC Group 40653596).
- Sources: not needed: the repo siblings of the same test agree on the concept and the deciles and ranges match.

### S1 — Remap to Potassium [Moles/volume] in Blood (recommended) — .worktrees/S1
**Changes:** mapping.tsv b-kalium[mmol/l]: concept_id 21490733 -> 3005456; confidence = high; reason = "fix-errors: mmol/l is Moles/volume and b- is Blood; b-kalium[], b-k[mmol/l] and b-k[] of group 52 are on 3005456; deciles 3.5-5.1 and range 3.5-4.8 as b-k[mmol/l]"; alternative_mapping = "3023103 Potassium [Moles/volume] in Serum or Plasma: the b- prefix is whole blood, not serum or plasma".
**Why:** unit mmol/l = Substance Concentration, prefix b- = Blood, same concept as b-kalium[] and b-k[mmol/l].
**Expected -> Result:** b-kalium[mmol/l] ERROR:PropertyUnitMismatch -> MAPPED / AGREE (HARMONISED_UNIT mmol/L, CONVERSION 1); matches.
**Side effects:** none (reference changes only: none). PropertyUnitMismatch and MissingConversion warning rows removed.
**Dashboard counts:** ERROR 622 -> 621; MAPPED 11,580 -> 11,581; AGREE 1,122 -> 1,123; Not mapped 201 -> 200.
**Decisions for you:** concept_id 3005456 for b-kalium[mmol/l] (instead of your hint 3023103).

### S2 — Remap to Potassium [Moles/volume] in Serum or Plasma (the hint; not recommended) — .worktrees/S2
**Changes:** mapping.tsv b-kalium[mmol/l]: concept_id 21490733 -> 3023103, confidence = low.
**Why:** the caller's hint, tested because a hint is never assumed right.
**Expected -> Result:** expected ERROR:SpecimenMismatch, got ERROR:SharedProperty — DIFFERS only in which error shows first: SpecimenMismatch was added too, but SharedProperty comes before it in the status order.
**Side effects:** b-kalium[] (192 records) MAPPED -> ERROR:SharedProperty, since the two units of b-kalium now sit on two Substance Concentration concepts.
**Dashboard counts:** ERROR 622 -> 623; MAPPED 11,580 -> 11,579.
**Decisions for you:** concept_id 3023103 (would need Ignore warnings and is against the b- prefix).

### Ruled out
- Remap to 3023103 (hint): wrong specimen for b-; tested in S2, not fixed and breaks b-kalium[].
- Add a rule mmol/l -> mg/L for 21490733 (molar mass 39.1): keeps a Mass/volume concept for a value reported in mmol/L, while the Moles/volume Blood concept exists and its siblings use it.
- Fix unit / Ignore mapping / Leave undecided: the unit is right and the pair is a normal blood potassium.

### Left out / reported
- none.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
