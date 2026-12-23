## Review of pt-ekg,tavallinen12kytkentää[]: a resting 12-lead ECG, not a lab test — review (lost ignore) — 1 pair, 1,847 records

**Input:** pt-ekg,tavallinen12kytkentää[] (MAPPED, values "No value") · **Source:** user ("is it right?") · **Hints:** none
**Rounds:** 1 of max_rounds

### Outcome
| pair | before | after | concept | how | worktree |
|---|---|---|---|---|---|
| pt-ekg,tavallinen12kytkentää[] | MAPPED | IGNORE (proposed, needs a person) | 3044889 12 lead EKG panel (kept) | Ignore mapping, "Diagnostic procedure, not lab test" | S1 |

### Summary of the scenarios
| | Round | Solution | Recommendation | Fixed | Side effects | Decisions for you |
|---|---|---|---|---|---|---|
| S1 | 1 | mapping.tsv: ignore_undecided = IGNORE, reason "Diagnostic procedure, not lab test" (concept kept) | Recommended · medium | yes | none | 1 |
| — | — | Keep as is (MAPPED to 3044889) | Alternative (no change, nothing to test) | — | — | 0 |

### Rounds
- **Round 1:** local pull (showPairs, showWarnings, showHistory, showGroup --full), the EKG rows of mapping.tsv and the precedent reasons, one web search -> S1 Ignore mapping -> IGNORE as expected, no side effect, no warning added or removed.

### Evidence
| pair | n | concept_id | ignore_undecided | group | confidence | batch reason |
|---|---|---|---|---|---|---|
| pt-ekg,tavallinen12kytkentää[] | 1,847 | 3044889 12 lead EKG panel | | 209 | **(empty)** | **(empty)** |
| ekg-12[] | 745,615 | 3044889 | IGNORE "Diagnostic procedure, not lab test" | 209 | high | 12-lead resting ECG ; panel |
| ekg,12kytkentäälevossa[] (+ 4 more of group 209) | 7,968 | 3044889 | IGNORE "Diagnostic procedure, not lab test" | 209 | high | as above |
| pt-ekg,12kytkentäälevossa[] (+ 9 more of group 209) | 91,606 | 3044889 | | 209 | high | as above |

- The concept itself is right for what the code names: "Pt-EKG, tavallinen 12 kytkentää" = ordinary 12-lead (resting) ECG, and 3044889 (LOINC 34534-8 "12 lead EKG panel", system Heart, no property) is the concept every 12-lead code of group 209 got. Nothing to remap.
- But it is not a lab test: an ECG is a clinical-physiology recording read as a statement. The pair has no numeric values (values status "No value", test_outcome only N[39]), no property, no target unit and no Group, so it can never be harmonised or compared; mapping it adds nothing to the lab data.
- **This row is the only one of the 19 in group 209 with an empty batch `reason` and `confidence`**: the other rows were mapped by the batch with a reason; this one has none, and its history starts at the base commit. Per `references/errors.md` ("Lost ignore, any status … an empty batch `reason` on a row whose siblings all have one is a hint") it looks like a lost ignore.
- Precedent: "Diagnostic procedure, not lab test" is the reason of 54 rows, among them 5 rows of group 209 on this same concept 3044889 (ekg-12, ekg,12kytkentäälevossa, ekg-12kytkentäälevossa, ekg,12kytkentäälevossa(asiakkaanottama), pt-ekg,12kytkentäälevossa,omarekisteröintimuseen) and about 25 other EKG codes.
- Against: the repo is not consistent: 10 other 12-lead codes of group 209 (e.g. pt-ekg,12kytkentäälevossa[], 91,606 records) and many EKG codes of other groups stay MAPPED to 3044889 / 3013512 EKG study. So "keep as is" is also coherent with part of the repo; the choice is a policy decision of a person.
- **Decided by:** the repo: the pair is not a measurement (no values, no property, no Group), the empty batch reason (lost-ignore hint), and the precedent reason on the same concept and group.
- Sources: web search for the Finnish name found lab catalogue pages (NordLab, Fimlab) listing the resting 12-lead ECG as Pt-EKG-12 under clinical physiology; the Fimlab page I tried to open returned its homepage, so no page is cited. The decision rests on the repo data.

### S1 — Ignore mapping: diagnostic procedure, not lab test (recommended) — .worktrees/S1
**Changes:** mapping.tsv: `pt-ekg,tavallinen12kytkentää[]` ignore_undecided `` -> `IGNORE`, ignore_undecided_reason -> `Diagnostic procedure, not lab test` (the existing reason); concept_id 3044889 and batch columns kept.
**Why:** an ECG recording is not a lab test and has no values to harmonise; the same reason is already set on 5 pairs of its batch group on the same concept; the empty batch reason marks it as a likely lost ignore.
**Expected -> Result:** pt-ekg,tavallinen12kytkentää[] MAPPED -> IGNORE (expected IGNORE / any): matches. Fixed: yes (17 pairs checked in its concept).
**Side effects:** none (reference changes only: none). No warning row added or removed; step 4 validation: no new ERROR or WARNING.
**Dashboard counts:** IGNORE 237 -> 238; MAPPED 11,582 -> 11,581; values status counts unchanged.
**Decisions for you:**
- Ignore mapping (`IGNORE`) of pt-ekg,tavallinen12kytkentää[]: a decision of a person. Accept S1 only if you agree that ECG codes are left out; otherwise reject and keep the pair MAPPED.

### Ruled out
- Remap: the concept matches the code (12-lead ECG); 3013512 EKG study would be less specific, 3013512 is used for unspecified EKG codes.
- Leave undecided: there is no error to fix and the options are clear (keep or ignore); UNDECIDED would wrongly mark it as work left.

### Left out / reported
- Inconsistent policy for ECG codes: of group 209, 5 pairs on 3044889 are IGNORE "Diagnostic procedure, not lab test" while 10 are MAPPED (pt-ekg,12kytkentäälevossa[] 91,606 records, ekg,12kytkentäälevossa(asi[] 11,280, pt-ekg,12kytkentää6tk[], pt-ekg,12kytkentäälevossa(ot.tk:ssa)[], pt-ekg,12kytkentääep-terveyskeskus[], pt-ekg,12kytkentäälevossa(k-pks:n)(ko)[], pt-ekg,12kytkentäälevossaosastolla[], pt-ekg,12kytkentälevossa[], and the 15-lead ones on 3013512); the same split exists across the other EKG groups (70, 211, 244, ...) and ~100 EKG rows are still NOT-MAPPED. A person should set one rule for ECG codes (all IGNORE, or all mapped) and apply it as a separate case.
- pl-12[] (group 209, NOT-MAPPED) is not an ECG (false string match per the batch); not touched.

**Dashboard (HEAD):** not built (step 7 skipped by the output instructions)
**Side by side:** not built (step 7 skipped)
**Next:** accept-fix S1 (if a person confirms the IGNORE) | reject (keep MAPPED)
