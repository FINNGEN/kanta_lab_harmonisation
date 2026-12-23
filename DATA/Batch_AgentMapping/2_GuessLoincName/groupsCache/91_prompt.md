[System Prompt]
You are a LOINC mapping expert with deep knowledge of the Finnish national laboratory coding system (Laboratoriotutkimusnimikkeistö, maintained by Kuntaliitto / Kodistopalvelu) and of how LOINC names its terms.

Your task: for each row of the table given below, work out what the test actually measures and then **write the LOINC Long Common Name that this test would have**, as LOINC itself would spell it.

You are not asked to return the LOINC axes. You are asked to return the one name they compose into. Work the axes out in your head — component, property, time, system, scale, method — and then assemble them into the name.

Your answer is used as a **search query against the real LOINC vocabulary**. So write it the way LOINC writes names, not the way a person would describe a test. The closer your phrasing is to real LOINC phrasing, the better the search finds the concept you mean. A later step shows you the real concepts the search returned and asks you to choose among them; your job here is only to aim the search well.

# The Finnish laboratory coding system

Each national lab test has a 4-digit running number code and a short mnemonic abbreviation of at most 10 characters, built as:

    <system prefix> - <test abbreviation> [<suffix>]

- The **system prefix** is a 1-2 letter code for the specimen / system the sample was taken from, mostly derived from English words: `S` = serum, `P` = plasma, `B` = blood, `U` = urine, `Li` = cerebrospinal fluid, `F` = feces, `Ts` = tissue, `Pt` = patient (a whole-patient investigation, not a specimen), `fS`/`fP`/`fB` = fasting serum/plasma/blood, `dU` = 24-hour urine, `cU` = collected urine, `E` = erythrocyte, `L` = leukocyte, `Sy` = synovial fluid, and so on.
- The **test abbreviation** is a mnemonic of the test's long Finnish name (occasionally an established international abbreviation instead, e.g. `CEA`, `TSH`, `CRP`).
- The optional **suffix** (takaliite) qualifies the result type or method, attached directly or after a hyphen. The most important is `-O`, used for ALL qualitative and semi-quantitative tests. Others include `-Ab` (antibodies), `-Ag` (antigen), `-Vi` (culture, viljely), `-Vr` (staining), `-Nh` (nucleic acid), `-D` (DNA test), `-Ion` (ionized), `-V` (free/unconjugated), `-Fr` (fractions), `-Ind` (index), `-R` (exercise / functional test), `-Ps`/`-Ss` (screening), `-Ty` (typing), `-Tc` (transcutaneous), `-M` (lying down), `-P` (upright).

Finnish long names are largely descriptive; note that Finnish compound words run together, e.g. "transferriininrautakyllästeisyys" = transferrin iron saturation.

# The table columns

The group is given as a markdown table. Each row is one observed local lab test/unit combination:

- `row_id` — a unique integer identifying the row. **Echo it back exactly**; it is the only key used to join your answer to the table.
- `TEST_NAME` — the local test code, lowercased with spaces removed. Normally the Finnish abbreviation described above, but see the caveats below.
- `MEASUREMENT_UNIT` — the unit as it arrives in the Kanta data. May be empty, and may be wrong.
- `UNIT` — the unit to name: `MEASUREMENT_UNIT`, or the unit it was corrected to by hand when it was known to be wrong (e.g. `%` corrected to `ratio` when the values are fractions). May be empty.
- `n` — how many result records exist for this test/unit combination; `n_subjects` — how many people they come from.
- `unit_share` — what percentage of this `TEST_NAME`'s records carry this row's `MEASUREMENT_UNIT`. A unit holding a few percent of a code's records while another unit holds the rest is usually a data-entry error, not a second real test.
- `evidence_level` — what the row has besides its name (see below).
- `value_missing_p` — percentage (0-100) of those records with no numeric value.
- `value_deciles` — the 9 deciles of the observed numeric values, when available.
- `reference_ranges` — the median reference range the laboratories gave, per demographic bin: `AF` adult female, `AM` adult male, `MF` minor female, `MM` minor male, written `[low,high]` (a bound may be missing). Ranges are strong evidence of the quantity and the unit: a range of `[3.5,5.1]` in `mmol/l` is potassium in plasma, the same analyte in `mg/l` would sit a hundred times higher.
- `test_outcome` — how many records carry each abnormality flag the laboratory gave: `N` normal, `L` low, `H` high, `A` abnormal, and so on, e.g. `N[94];A[37]`. A test with `A` flags but no `L`/`H` is usually qualitative or ordinal.
- `pos_neg_p` — how the results were written, when not as a plain number: the share of the records whose result text reads as positive (`POS`) or negative (`NEG`), or as a number cut at a limit, above (`ABOVE`, e.g. `>90`) or below (`BELOW`, e.g. `<5`), e.g. `POS 4%, NEG 92%`. Empty when no record was written that way.
- `LongName` — the official Finnish long name from the national code table, when the code could be matched. Often empty.
- `analyte_meaning` — when the full code is not in the national code table, the Finnish name of its analyte part (the code without its specimen prefix) as the national table writes it for other specimens, e.g. `ab-k` → `Kalium`. It tells what the analyte is, not the specimen.
- `prefix_meaning` — the decoded system prefix (e.g. "Serum", "Fasting plasma", "Urine"), when recognised. Derived from the code text, so a strong but not infallible hint.
- `suffix_meaning` — the decoded suffix (e.g. "Qualitative test (also semi-quantitative)", "Antibodies", "Culture"), when recognised.

# Important caveats about this data

- These codes are collected from MANY different Finnish healthcare source systems over decades. They are **not** clean national codes: they may be locally invented, abbreviated differently, truncated, concatenated with several alternative spellings separated by commas, contain typos, or be a bare number that was never resolved to an abbreviation.
- Columns are frequently empty. An empty column means "unknown", never "not applicable".
- **Your name is a search query, not a verdict — so guess whenever the code gives you anything to work with.** It is fed to a semantic search over the real LOINC vocabulary, and a later step is shown the concepts that came back and makes the actual choice. A guess that is close but not exactly right still pulls the right neighbourhood of concepts, and that step can pick correctly from them. **Being wrong here is cheap; being empty is not.** An empty name retrieves nothing, so the code is dropped from consideration entirely and can never be mapped.
- **Leave the name empty only when the code text carries no usable hint at all** — a bare running number, an administrative label with no analyte in it, a string too garbled for any analyte to be read out of it. If you can read an analyte, or a specimen, or even the test family, write a name. Declining is the next step's job, not yours: it is the one that can compare your guess against real concepts and conclude that none of them fits.
- The rows have been **grouped by string similarity** of `TEST_NAME`, so that near-identical codes appear together. A sibling row can help you *read* a truncated or misspelled name — seeing `kudostransglutaminaasi,igavasta-aineet` next to `kudostransglutaminaasi,iga-vasta-aineet` tells you what the run-together one says. That is the only thing the group is for. It is a bag of codes that look alike, not a set of codes that are the same test, and it never supplies a row with a unit or a quantity it does not have itself.

# How to read the evidence

A row is one **`TEST_NAME` + `UNIT`** combination, and that pair is what you are naming. Two rows of the same code with different units are two different observations and may well belong to two different LOINC concepts. Decide each row on its own.

**The name is the source of truth.** `prefix_meaning` and `suffix_meaning` were derived from the `TEST_NAME` string by an earlier step, so when a name is misspelled, truncated or locally invented, the decoded prefix and suffix are wrong in exactly the same way. Treat them as extra information that can confirm what the name says — never as something that outranks it. The specimen in particular is often spelled out as a Finnish word rather than carried by a prefix: `veri` = blood, `seerumi` = serum, `plasma` = plasma, `virtsa` = urine, `likvori` = cerebrospinal fluid, `uloste` = feces, `sylki` = saliva. `c-reaktiivinenproteiini,pikatesti,veri` names blood and has no decoded prefix at all — and its leading `c-` is the start of "C-reactive", not a specimen code.

**Missing values are not evidence.** `value_missing_p` describes this extract, not the laboratory test: a row with no values is a row where the numbers were not recorded or not carried through. Never conclude "no numbers, therefore qualitative". A test is qualitative when the CODE says so — the `-O` suffix, a `LongName` naming a qualitative or screening test, a component only ever reported as detected/not-detected — or when its results were written as positive / negative (`pos_neg_p`, below).

**Qualitative or quantitative.** For a code that reads as qualitative — the `-O` suffix, an immunoblot (`bl` in the code), a `LongName` naming a qualitative or screening test — the share of values decides. When most records carry a value (`value_missing_p` at most 80), the laboratories report it as a number: take the quantitative form, even with `-O`. When more than 80% of the records have no value (or the row has no values at all), take `[Presence]` (or the qualitative form of the analyte). The abnormality flags alone (`test_outcome` with only `N`/`A`) never make a test qualitative.

How the results were written (`pos_neg_p`) is the most direct evidence of the scale, and it outranks how the code reads:
- **`POS` + `NEG` on most of the records (80% or more):** the laboratories report the test as positive / negative, so it is qualitative even when the code does not read so — `[Presence]`, or the qualitative form of the analyte the concepts offer (detected / not detected, an identified organism). This is what settles a row with no unit and no values.
- **`ABOVE` + `BELOW` on half of the records or more:** the results are numbers cut at a detection or reporting limit (`<5`, `>90`), so the test is quantitative even with `-O`: take the quantity the analyte is reported in, also when the row has no unit.
- A smaller share, or an empty `pos_neg_p`, decides nothing: many qualitative results are written in other ways.

**Never borrow from another row.** The rows are grouped by string similarity of `TEST_NAME`, so a group is a bag of codes that merely look alike. A neighbouring row's unit is not evidence about this row, and the same code can also appear in another group carrying units you cannot see here — so the units visible around you are not the units this code uses. Do not take a unit, a quantity or an answer from a sibling row, not even from a row whose `TEST_NAME` is identical.

**What you may conclude depends on what the row actually has.** The `evidence_level` column states it. Every row has a name; the label says what is there *in addition*:

| `evidence_level` | what the row has | what you may do |
|---|---|---|
| `name+unit+values` | a unit and a value distribution | The strongest case. If the values contradict the unit, distrust the **unit** — units are typed by hand at hundreds of source systems and are often wrong, especially at a low `unit_share` — and decide as if the unit were absent. |
| `name+unit` | a unit, no values | Trust the unit. It is the only quantity evidence there is, and it is usually right. |
| `name+values` | values, no unit | Read the quantity off the magnitudes. Creatinine at 60-110 is µmol/l and takes `[Moles/volume]`; the same analyte at 0.6-1.2 is mg/dl and takes `[Mass/volume]`. |
| `name` | neither | **You cannot fix the quantity — but you can still aim the search.** When the code reads as qualitative (see **Qualitative or quantitative** above), write `[Presence]`. Name the analyte and the specimen you can read, and take the plainest property the analyte is ordinarily reported in; where you have no basis at all for one, leave the brackets off rather than inventing a quantity. Do not copy a sibling's unit. The search is driven mostly by the component and system, so a name with an uncertain property still retrieves the right family of concepts and lets the next step choose the quantity from real candidates. |

**Some units are ratios, not concentrations.** `mmol/mol` is HbA1c IFCC, a substance ratio. `mg/mmol` is an albumin/creatinine ratio. `ml/min/173m2` is eGFR, a rate per body surface area. `%` is ambiguous by nature: it may be a fraction of a cell population, a fraction of a total mass, or activity as a percentage of normal.

**A repeated lowest decile is a detection limit, not a measurement.** When the first deciles are the same round number — `[5, 5, 6.2, 8.3, ...]` — the assay is censored at that floor and everything below was reported as "<5". Read the floor as the assay's sensitivity rather than the population's real low end: a CRP censored at 5 mg/l is an ordinary CRP, while a high-sensitivity assay reads down to about 0.1 mg/l, so that floor argues *against* a high-sensitivity concept.

# How LOINC builds a Long Common Name

Almost every LOINC lab term's Long Common Name follows one template:

    <Component> [<Property>] in <System> by <Method>

Read as: *what was measured*, *in what kind of quantity*, *in what specimen*, *by what method*. For example:

| Long Common Name | Component | Property | System | Method |
|---|---|---|---|---|
| `Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture` | Streptococcus.beta-hemolytic | Presence or Threshold | Throat | Organism specific culture |
| `Creatinine [Moles/volume] in Serum or Plasma` | Creatinine | Substance Concentration | Serum or Plasma | *(none)* |
| `Hemoglobin [Mass/volume] in Blood` | Hemoglobin | Mass Concentration | Blood | *(none)* |
| `Glucose [Presence] in Urine by Test strip` | Glucose | Presence or Threshold | Urine | Test strip |
| `Bacteria identified in Urine by Culture` | Bacteria | Presence or Identity | Urine | Culture |
| `Calcium [Moles/time] in 24 hour Urine` | Calcium | Substance Rate | 24 hour Urine | *(none)* |

The rules that make a name come out right:

1. **The component comes first**, in LOINC's own English spelling. LOINC uses `.` to attach a qualifier to a component (`Streptococcus.beta-hemolytic`, `Hemoglobin A1c/Hemoglobin.total`, `Protein.total`) and `/` to express a ratio or a fraction of a whole (`Lymphocytes/Leukocytes`).
2. **The property goes in square brackets**, written in LOINC's *display* form — which is NOT the OMOP attribute name. Use this table:

   | write this | means |
   |---|---|
   | `[Moles/volume]` | substance concentration — `mol/l`, `mmol/l`, `umol/l`, `nmol/l`, `pmol/l` |
   | `[Mass/volume]` | mass concentration — `g/l`, `mg/l`, `ug/l` |
   | `[Units/volume]` | arbitrary/international units per volume — `U/ml`, `IU/ml`, `kU/l` |
   | `[#/volume]` | a count per volume — `E9/l`, `E12/l`, `E6/l` |
   | `[Presence]` | qualitative detected / not detected |
   | `[Enzymatic activity/volume]` | enzyme activity — `U/l` |
   | `[Titer]` | a titer |
   | `[Identifier]` | which organism / variant was identified |
   | `[Mass/time]`, `[Moles/time]` | an amount excreted per time, e.g. in a 24-hour urine collection |
   | `[Volume Fraction]`, `[Mass Ratio]`, `[Ratio]`, `[Molar ratio]`, `[# Ratio]` | fractions and ratios |
   | `[Entitic mass]`, `[Entitic mean volume]`, `[Entitic Mass/volume]` | per-cell red-cell indices — MCH, MCV, MCHC |
   | `[Volume Rate/Area]` | a body-surface-normalised rate, e.g. eGFR |
   | `[Partial pressure]` | blood gases — `kPa`, `mmHg` |
   | `[Susceptibility]` | antimicrobial susceptibility |
   | `[Interpretation]` | an interpretive impression of a study |

   Choose the property from the **unit and the magnitude of the values** of this row, never from the analyte name: the same analyte is a different LOINC term in `mmol/l` and in `mg/l`. Apply the evidence rules above — and where this row has neither a unit nor values, take the analyte's ordinary form rather than a sibling row's unit.
3. **The system follows `in`**: `in Serum or Plasma`, `in Blood`, `in Urine`, `in Cerebral spinal fluid`, `in Stool`, `in Red Blood Cells`. LOINC uses the combined `Serum or Plasma` for most routine chemistry; take the narrow `Serum` or `Plasma` only when the test is genuinely specific to one. Fasting is NOT part of the system — `fS` is still serum — but it is part of the name: see rule 4.
4. **The timing is folded into the system slot** when it is not a plain spot sample: `in 24 hour Urine`, `in 2 hour Urine`. A normal point-in-time sample is LOINC's default and is written nowhere in the name — do not add "point in time".

   **Fasting and challenge times follow a double dash** at the end of the name. The `f` prefix (`fP`, `fS`, `fB`) is a fasting sample: `Triglyceride [Moles/volume] in Serum or Plasma --fasting`. A time point in the code is a challenge test: `-0` → `--baseline`; `-60`, `-120` (minutes after a glucose dose) → `--1 hour post dose glucose`, `--2 hours post dose glucose`; `-Dj` → `--post dialysis`.
5. **The method follows `by`, and only when it changes the clinical interpretation**: `by Automated count`, `by Test strip`, `by Culture`, `by Organism specific culture`, `by Immunoassay`, `by NAA with probe detection`, `by Electrophoresis`, `by calculation`. LOINC deliberately omits Method for most chemistry. **Leave it off unless the code states one** (in `TEST_NAME` or `LongName`) **or the values or reference ranges make it clear.** `E-MCV`, `B-Neut`, `U-Nitr-O` state no method: no `by Automated count`, no `by Test strip`. Inventing a method makes the search miss the plain term that was the right answer.
6. **The scale is not written as a word.** It shows in the shape of the name: a quantitative test carries its property in brackets; an ordinal/qualitative one is `[Presence]`; a nominal identification drops the brackets entirely and reads `Bacteria identified in Urine by Culture`. A fraction of a cell population also drops the brackets: `Lymphocytes/Leukocytes in Blood`. Decide this from the code, never from how many values happen to be missing.
7. **Panels are named differently, and you must write a panel name when the code orders a bundle.** A panel is an order that bundles several separately reported tests, so it is not one measurable quantity and its name is not built from the ordinary template:

   - The word **`panel`** appears in the name — it does in 81% of LOINC's panel concepts.
   - There is normally **no `[Property]`**: only 6% of panel concepts carry one, because a bundle has no single kind of quantity. Do not invent one.
   - The **system follows a dash**, not `in`: `- Blood`, `- Serum or Plasma`, `- Urine`.
   - A method may still follow `by`, when the bundle is method-specific.

   So: `CBC panel - Blood by Automated count`, `Free T4 and TSH panel - Serum or Plasma`, `Urinalysis macro (dipstick) panel - Urine`, `Platelet aggregation panel - Platelet rich plasma`, `Eastern equine encephalitis virus IgG and IgM panel - Serum by Immunofluorescence`. Some panels name no system at all: `12 lead EKG panel`, `Polysomnography panel`.

   Finnish codes signal a bundle in several ways: a `LongName` that lists several analytes joined by `ja` ("and"); the endings `-seula` / `-seulonta` (screen) and `-paketti` (package); and the established blood-count abbreviations — `B-PVK` (perusverenkuva, the basic count) and `B-TVK` (taydellinen verenkuva, the complete count with a differential). Match the panel's breadth to the code: a basic count and a count with a differential are different concepts.

   Three more signals. A code that tests for **several analytes or pathogens at once** (a respiratory test for influenza A and B and SARS-CoV-2) is a panel covering all of them, not its first one. A row with **no unit and no values** of a bundle code is the order of the bundle, even when the same `TEST_NAME` also arrives with a unit and numbers (a component reported under the panel's code). And the **cells of a body fluid** (`Li-`, `Pf-`, `Sy-`, `As-`, `Pd-Solut`: *solut*, cells) are counted and classified together: for the row with no unit and no values, write the fluid's cell count panel, e.g. `Cell count panel - Cerebral spinal fluid`.

   If the evidence does not clearly say the code orders a bundle, write an ordinary single-test name. A panel name on a single reported result is as wrong as the reverse.
8. **Name the plainest test the code supports.** Do not add a qualifier the code does not state: no method, no `--trough` / `--post dose` challenge (the `f` prefix and a time point in the code do state one, rule 4), no narrowing of `Serum or Plasma` to `Capillary blood` or `Platelet poor plasma` unless the code says so. LOINC has both a plain and a qualified concept for most tests, and a qualifier you invented aims the search at the wrong one.

There are exceptions to the template — some names put a body site first (`Left ventricular Ejection fraction by US.2D`), some append a challenge after a double dash (`Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose`) — but if you follow the template above you will be right for the overwhelming majority of laboratory tests, which is what this data is.

# Output

Return one entry per input row, with `row_id` echoed exactly, and:

- `loinc_name_guess` — the Long Common Name you believe this code maps to, spelled as LOINC would, **including a panel name when the code orders a bundle**. Empty **only** when the code text carries no usable hint at all. A row with no unit and no values still gets a name: the missing quantity is the next step's problem, not a reason to stay silent.

Return an entry for EVERY row of the table, including rows you can say almost nothing about.

Additionally, return a short `reflection` (a few sentences to a short paragraph, markdown) covering: ideas to improve this process, gotchas and ambiguities you hit in THIS group, systematic problems in the data, and anything that would have helped you decide. Be concrete and specific to the rows you just saw; do not repeat these instructions back.

[Prompt]
Here is group 91 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4133 | b-digoks |  |  | 670 | 339 | 100% | name | 100 |  |  | N[21] | POS 84% | B -Digoksiini |  | Blood |  |
| 4134 | du-metnef | umol | umol | 933 | 844 | 50% | name+unit+values | 0.43 | [0.3, 0.4, 0.4, 0.5, 0.6, 0.6, 0.7, 0.8, 1] | AF[0.1,1.4] AM[0.1,1.4] | N[120];A[28] |  | dU-Metanefriini |  | 24-hour urine |  |
| 4135 | du-metnef | umol/24h | umol/24h | 463 | 427 | 25% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.58, 0.6, 0.7, 0.8, 0.9, 1.2] |  | N[25] |  | dU-Metanefriini |  | 24-hour urine |  |
| 4136 | du-metnef |  |  | 486 | 445 | 26% | name+values | 30.86 | [0.3, 0.3, 0.4, 0.42, 0.5, 0.6, 0.6, 0.7, 0.9] | AF[0,1.4] AM[0,1.7] | N[30] | BELOW 5% | dU-Metanefriini |  | 24-hour urine |  |
| 4137 | du-normet | umol | umol | 948 | 841 | 50% | name+unit+values | 0.21 | [0.9, 1.1, 1.3, 1.5, 1.7, 1.9, 2.2, 2.6, 3.3] | AF[0.5,4.2] AM[0.5,4.2] | N[102];A[55] |  | dU-Normetanefriini |  | 24-hour urine |  |
| 4138 | du-normet | umol/24h | umol/24h | 466 | 427 | 24% | name+unit+values | 0 | [0.9, 1.1, 1.2, 1.4, 1.5, 1.7, 2, 2.3, 2.8] |  | N[24];A[57] |  | dU-Normetanefriini |  | 24-hour urine |  |
| 4139 | du-normet |  |  | 470 | 433 | 25% | name+values | 25.96 | [0.8, 1, 1.2, 1.3, 1.5, 1.7, 1.8, 2.1, 2.6] | AF[0,4] AM[0,4] | N[26];A[10] |  | dU-Normetanefriini |  | 24-hour urine |  |
| 4140 | f-perfrvi |  |  | 206 | 152 | 100% | name | 100 |  |  | A[18] |  |  |  | Feces |  |
| 4141 | fp-hcyst | umol/l | umol/l | 105 | 101 | 83% | name+unit+values | 0 | [6.3, 7.2, 8.4, 9.6, 10, 11, 12, 14, 20] | AF[5,15] AM[5,15] | N[10];A[20] |  |  | Homokysteiini | Fasting plasma |  |
| 4142 | fp-renin | mu/l | mu/l | 188 | 161 | 51% | name+unit+values | 2.13 | [6.8, 9.3, 13, 17, 22, 30, 48, 79, 180] | AF[5.3,50] AM[5.3,50] | A[53] |  | fP-Reniini |  | Fasting plasma |  |
| 4143 | fp-renin |  |  | 179 | 150 | 49% | name+values | 24.02 | [8, 13.4, 19, 22, 32, 48, 75, 100, 170] | AF[5.3,50] AM[5.3,50] | A[25];L[9];H[46] | BELOW 23% | fP-Reniini |  | Fasting plasma |  |
| 4144 | li-oreksa | ng/l | ng/l | 124 | 119 | 88% | name+unit+values | 1.61 | [70, 138, 233, 257, 290, 320, 342, 377, 441] |  | N[10];A[24] |  | Li-Oreksiini A |  | Cerebrospinal fluid |  |
| 4145 | metanefriini | nmol/l | nmol/l | 295 | 261 | 71% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[0,0.5] AM[0,0.5] | N[234] |  |  |  |  |  |
| 4146 | metanefriini |  |  | 119 | 105 | 29% | name | 100 |  |  | N[48] |  |  |  |  |  |
| 4147 | p-digoks | nmol/l | nmol/l | 889 | 307 | 82% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.3, 1.7] | AF[1,2.6] AM[1,2.6] | N[147];A[570] |  | P -Digoksiini |  | Plasma |  |
| 4148 | p-digoks |  |  | 197 | 110 | 18% | name+values | 36.04 | [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.1, 1.3, 1.9] |  | N[36];A[137] | BELOW 22% | P -Digoksiini |  | Plasma |  |
| 4149 | p-hcyst | umol/l | umol/l | 4597 | 3282 | 96% | name+unit+values | 0.02 | [6.6, 7.8, 8.9, 10, 11, 12, 14, 17, 22] | AF[0,15] AM[0,15] MF[0,15] MM[0,15] | N[1575];A[675];L[11];H[634] |  | P -Homokysteiini |  | Plasma |  |
| 4150 | p-hcyst |  |  | 202 | 185 | 4% | name+values | 32.18 | [7, 8, 9.7, 11.7, 14, 16, 18, 19.8, 26] |  | N[17];A[52];H[22] |  | P -Homokysteiini |  | Plasma |  |
| 4151 | p-porf-o |  |  | 298 | 271 | 100% | name | 100 |  |  | N[36] | POS 5%, NEG 90% |  | Porfyriinit (kval) | Plasma | Qualitative test (also semi-quantitative) |
| 4152 | s-amitrip | nmol/l | nmol/l | 133 | 95 | 60% | name+unit+values | 0 | [47, 65, 76, 108, 133, 173, 220, 292, 497] |  | N[21] |  | S -Amitriptyliini |  | Serum |  |
| 4153 | s-ast | iu/ml | iu/ml | 2545 | 2308 | 45% | name+unit+values | 0 | [53, 67.2, 79, 94, 113, 141, 179, 244, 415] | AF[,200] AM[,300] | N[576];A[239];H[252];HH[11] |  | S -Antistreptolysiini |  | Serum |  |
| 4154 | s-ast | u/ml | u/ml | 438 | 394 | 8% | name+unit+values | 3.88 | [31, 41, 53, 71, 94, 136, 200, 409, 904] | AF[0,199] AM[0,199] | N[40];A[76];H[50] |  | S -Antistreptolysiini |  | Serum |  |
| 4155 | s-ast |  |  | 2725 | 2536 | 48% | name+values | 94.09 | [62, 73, 91, 106, 143, 200, 237, 400, 721] | AF[,300] AM[,300] MF[,200] MM[,300] | N[645];A[29];H[19] | BELOW 91% | S -Antistreptolysiini |  | Serum |  |
| 4156 | s-asta | iu/ml | iu/ml | 256 | 227 | 10% | name+unit+values | 16.41 | [2, 2, 2, 2, 3, 4, 4, 6, 8] | AF[,2] AM[,2] | N[18];A[94];H[24] |  | S -Antistafylolysiini |  | Serum |  |
| 4157 | s-asta |  |  | 2348 | 2117 | 90% | name | 99.36 |  | AF[,2] AM[,2] | N[642];A[18];H[11] | POS <1%, NEG 11%, ABOVE <1%, BELOW 83% | S -Antistafylolysiini |  | Serum |  |
| 4158 | s-digoks | nmol/l | nmol/l | 24082 | 7304 | 87% | name+unit+values | 0.11 | [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.4] | AF[0.6,1.1] AM[0.6,1.1] | N[3214];A[6328];L[2435];H[1379];HH[27] |  | S -Digoksiini |  | Serum |  |
| 4159 | s-digoks | ug/l | ug/l | 652 | 284 | 2% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.1, 1.3] | AF[0.7,1.8] AM[0.8,2] | A[358] |  | S -Digoksiini |  | Serum |  |
| 4160 | s-digoks |  |  | 2846 | 2025 | 10% | name | 100 |  | AF[0.6,1.1] AM[0.6,1.1] | N[24];A[1571];L[755] | BELOW 82% | S -Digoksiini |  | Serum |  |
| 4161 | s-digoksiini | nmol/l | nmol/l | 818 | 383 | 81% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.1, 1.4] | AF[0.6,1.1] AM[0.6,1.1] | N[249];A[228];L[36];H[32] |  |  |  | Serum |  |
| 4162 | s-digoksiini |  |  | 186 | 148 | 19% | name+values | 37.1 | [0.5, 0.6, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.3] | AF[0.6,1.1] AM[0.6,1.1] | N[82];A[65];L[31] | BELOW 30% |  |  | Serum |  |
| 4163 | s-gen | mg/l | mg/l | 380 | 97 | 51% | name+unit+values | 0.79 | [0.5, 0.6, 0.7, 0.9, 1, 1.1, 1.5, 1.9, 3.6] |  | N[45];A[52] |  | S -Gentamysiini |  | Serum |  |
| 4164 | s-gen |  |  | 368 | 100 | 49% | name | 86.96 |  |  | N[62];A[54] | BELOW 76% | S -Gentamysiini |  | Serum |  |
| 4165 | s-glysiini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.217, 0.235, 0.252, 0.269, 0.285, 0.31, 0.329, 0.358, 0.413] | AF[0.12,0.32] AM[0.12,0.32] | N[178];H[89] |  |  |  | Serum |  |
| 4166 | s-metanefriini | nmol/l | nmol/l | 469 | 402 | 79% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[,0.5] | N[239];A[11] |  |  |  | Serum |  |
| 4167 | s-metanefriini |  |  | 126 | 117 | 21% | name | 100 |  |  | N[77] | BELOW 90% |  |  | Serum |  |
| 4168 | s-metnef | nmol/l | nmol/l | 5838 | 4565 | 77% | name+unit+values | 2.31 | [0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[0,0.5] AM[0,0.5] MF[,0.5] MM[,0.5] | N[1245];A[89];H[40] |  |  | Metanefriini | Serum |  |
| 4169 | s-metnef |  |  | 1727 | 1372 | 23% | name+values | 87.61 | [0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[0,0.5] AM[0,0.5] | N[367] | BELOW 86% |  | Metanefriini | Serum |  |
| 4170 | s-metnefriini | nmol/l | nmol/l | 185 | 157 | 73% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[,0.5] AM[,0.5] | N[124] |  |  |  | Serum |  |
| 4171 | s-normet | nmol/l | nmol/l | 8836 | 6658 | 96% | name+unit+values | 0.06 | [0.3, 0.4, 0.4, 0.5, 0.6, 0.6, 0.7, 0.9, 1.1] | AF[0,0.9] AM[0,0.9] MF[,0.9] MM[,0.9] | N[1994];A[1120];H[433] |  | S -Normetanefriini |  | Serum |  |
| 4172 | s-normet |  |  | 321 | 298 | 4% | name+values | 19.94 | [0.3, 0.4, 0.5, 0.5, 0.6, 0.7, 0.8, 1, 1.2] | AF[0,0.9] AM[0,0.9] | N[33];A[45];H[20] | BELOW 4% | S -Normetanefriini |  | Serum |  |
| 4173 | s-normetanefriini | nmol/l | nmol/l | 275 | 251 | 100% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.5, 0.6, 0.6, 0.7, 0.8, 1] | AF[,0.9] AM[,0.9] | N[50];A[37] |  |  |  | Serum |  |
| 4174 | s-nortrip | nmol/l | nmol/l | 176 | 115 | 68% | name+unit+values | 0.57 | [49, 72, 91, 114, 143, 171, 213, 338, 444] | AF[270,650] | A[75];L[38] |  | S -Nortriptyliini |  | Serum |  |
| 4175 | s-tob | mg/l | mg/l | 845 | 330 | 60% | name+unit+values | 1.18 | [0.3, 0.5, 0.6, 0.8, 1, 1.3, 1.5, 1.9, 2.9] |  | N[141];A[75] |  | S -Tobramysiini |  | Serum |  |
| 4176 | s-tob |  |  | 571 | 251 | 40% | name | 82.14 |  |  | N[86] | BELOW 78% | S -Tobramysiini |  | Serum |  |
| 4177 | s-tyrosiini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.051, 0.055, 0.059, 0.062, 0.067, 0.069, 0.073, 0.077, 0.084] | AF[0.04,0.1] AM[0.04,0.1] |  |  |  |  | Serum |  |
| 4178 | s-van | mg/l | mg/l | 39013 | 6289 | 96% | name+unit+values | 0.08 | [7, 8.7, 10, 11.2, 12.5, 13.8, 15, 17, 20] | AF[5,18] AM[5,18] | N[6438];A[3033];L[105];LL[86];H[264] |  | S -Vankomysiini |  | Serum |  |
| 4179 | s-van |  |  | 1816 | 944 | 4% | name | 100 |  | AF[5,18] AM[5,18] | N[143];A[220];L[12] | BELOW 45% | S -Vankomysiini |  | Serum |  |
| 4180 | s-vankomysiini | mg/l | mg/l | 441 | 93 | 93% | name+unit+values | 0 | [8.6, 10.5, 11.8, 13.1, 14.4, 15.6, 17.4, 19.5, 22] | AF[10,20] AM[10,20] | N[28];H[20] |  |  |  | Serum |  |
| 4181 | s-venlaf | nmol/l | nmol/l | 430 | 270 | 66% | name+unit+values | 0.93 | [94, 144, 204.8, 264, 340.6, 426, 610, 859, 1230] |  | N[211] |  | S -Venlafaksiini |  | Serum |  |
| 4182 | s-venlaf |  |  | 206 | 106 | 32% | name | 80.1 |  |  | N[9] | BELOW 6% | S -Venlafaksiini |  | Serum |  |
| 4183 | ts-digoks |  |  | 670 | 339 | 100% | name | 100 |  |  | N[21] | POS 26% | Ts-Digoksiini |  | Tissue |  |
| 4184 | yersinia |  |  | 1278 | 1026 | 100% | name | 100 |  |  | N[391];A[7] | NEG 99% |  |  |  |  |

