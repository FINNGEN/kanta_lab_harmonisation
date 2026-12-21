## Bicarbonate.standard and blood hemoglobin restored to their group concepts — MISSING, ERROR:PropertyUnitMismatch — 2 pairs, 349,383 records

**Input:** ab-shco3[mmol/l] (MISSING), b-hemoglobiini[g/l] (ERROR:PropertyUnitMismatch) · **Source:** user · **Hints:** none
**Rounds:** 1 of 3

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| ab-shco3[mmol/l] | MISSING | MAPPED (AGREE) | 3014218 Bicarbonate.standard [Moles/volume] in Arterial blood | Map | S1 |
| b-hemoglobiini[g/l] | ERROR:PropertyUnitMismatch | MAPPED (AGREE) | 3000963 Hemoglobin [Mass/volume] in Blood | Remap (from 40762351) | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | Map ab-shco3[mmol/l] -> 3014218; remap b-hemoglobiini[g/l] 40762351 -> 3000963 | Recommended · high | yes | none | 2 |

### Rounds
- **Round 1:** local pull (showPairs, showWarnings, showHistory), then showGroup (batch groups 18 and 88) and showPairs of the two target concepts to compare deciles. Two independent causes, fixed by two rows of one scenario -> S1 -> both pairs MAPPED / AGREE, no side effects. No further round needed.

### Evidence
| pair | n | concept_id (HEAD) | property | UNIT | raw deciles | ranges | batch guess |
|---|---|---|---|---|---|---|---|
| ab-shco3[mmol/l] | 51,290 | **(no row)** | – | mmol/l | 21.5 … 29.6 | [22,26] | Bicarbonate.standard [Moles/volume] in Arterial blood (via ab-shco3[]) |
| b-hemoglobiini[g/l] | 298,093 | **40762351 Hemoglobin [Moles/volume] in Blood** | **Substance Concentration** | **g/l** | 103 … 153 | F[117,155] M[134,167] | Hemoglobin [Mass/volume] in Blood |

- ab-shco3[mmol/l]: `mapping.tsv` has only `ab-shco3[]` (260 records) -> 3014218, whose batch reason reads "same concept as ab-shco3[mmol/l], the TEST_NAME with a unit": the row of the unit pair is missing, and the reason of its sibling names its concept. In batch group 18, the arterial standard bicarbonate pairs ab-hco3-st[mmol/l] (287,123), ab-standardibikarbonaatti[mmol/l] and ab-sbc[mmol/l] are all on 3014218, with deciles 20.6–29 and ranges [22,26] matching the pair; the venous/capillary shco3 pairs sit on the venous/capillary standard concepts (3007628, 3004490). No earlier row in the history (`git log -S` only finds the base commit), so no Ignore mapping is reversed.
- b-hemoglobiini[g/l]: the unit g/l is Mass Concentration but 40762351 is [Moles/volume]; the batch guess for this very row was "Hemoglobin [Mass/volume] in Blood", and its confidence and reason are empty (the concept does not follow from the batch). Group 88: b-hb[g/l] (11.8 M), b-hemoglobiini[], hemoglobiini[g/l], b-hemoglopiini[g/l] are all on 3000963; deciles 99–152 of b-hb[g/l] match 103–153 of the pair. The g/l -> g/L rule exists for the property, so the remap also clears MissingConversion.
- **Decided by:** the batch group (showGroup.py): the sibling reason naming ab-shco3[mmol/l] -> 3014218 and the hemoglobin guess [Mass/volume], confirmed by matching deciles and ranges against the concepts' mapped pairs.
- Sources: not needed: both are unambiguous within the repo (an existing concept with tens of mapped pairs of the same test, matching deciles); no web or Hecate lookup.

### S1 — Map standard bicarbonate and remap blood hemoglobin to mass (recommended) — .worktrees/S1
**Changes:** mapping.tsv: added `ab-shco3	mmol/l	3014218`; `b-hemoglobiini	g/l` concept_id 40762351 -> 3000963.
**Why:** each pair now sits on the concept the other pairs of the same test in its batch group use, with matching unit property, deciles and reference ranges.
**Expected -> Result:** ab-shco3[mmol/l] MISSING -> MAPPED / AGREE (KS 0.2, log10_D5 0.007, range 1), matches; b-hemoglobiini[g/l] ERROR:PropertyUnitMismatch -> MAPPED / AGREE (KS 0.1, log10_D5 0.003, range 1), matches. Warnings PropertyUnitMismatch and MissingConversion of b-hemoglobiini[g/l] removed.
**Side effects:** none (reference changes only: b-hb[g/l] log10_D5 0.003 -> -0.003, cb-shco3[mmol/l] 0.002 -> 0, both still AGREE).
**Dashboard counts:** ERROR 622 -> 621, MAPPED 11,579 -> 11,581, MISSING 1 -> 0; AGREE 1,121 -> 1,123.
**Decisions for you:** new concept_id 3014218 for ab-shco3[mmol/l]; new concept_id 3000963 for b-hemoglobiini[g/l].

### Ruled out
- ab-shco3[mmol/l] Fix unit: mmol/l is the right unit (Substance Concentration, deciles in mmol/l range); there is no other mapped unit of ab-shco3 to fix to except `[]`, which is the unit-less sibling.
- ab-shco3[mmol/l] to 3008152 (actual Bicarbonate, arterial): "s" in shco3 is standard bicarbonate, as the group maps vb-shco3/cb-shco3 to the standard concepts.
- b-hemoglobiini[g/l] Add conversion g/l -> mmol/L on 40762351: the concept is wrong for the unit (the batch guessed [Mass/volume]); a molar conversion would move the pair off the Hb reference.
- b-hemoglobiini[g/l] Ignore warning PropertyUnitMismatch: the mismatch is real.

### Left out / reported
- b-hemoglobiini[g/l] keeps empty `confidence` / `reason` batch fields in mapping.tsv (not edited; informative only).
- Batch group 18 holds other open errors (vp-shco3, cp-shco3, ap-shco3 ERROR:SharedProperty on 42868453), not part of this call.
- The skill script newScenario.py keeps only the last of repeated `--expect` flags; expected.tsv was written with both pairs before the rerun.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped by the output instructions)
**Next:** accept-fix S1 | reject
