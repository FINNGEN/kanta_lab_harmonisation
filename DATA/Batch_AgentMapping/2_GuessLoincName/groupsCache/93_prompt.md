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
Here is group 93 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4222 | -krea | umol/l | umol/l | 810 | 558 | 98% | name+unit+values | 0 | [48, 57, 65, 75, 86, 102, 126, 175, 440] |  | N[270] |  |  |  |  |  |
| 4223 | as-krea | umol/l | umol/l | 167 | 112 | 86% | name+unit+values | 0.6 | [53, 62, 76, 86, 116, 256, 431, 493, 621] |  | N[12] |  | As-Kreatiniini |  | Ascitic fluid |  |
| 4224 | b-krea |  |  | 529 | 369 | 100% | name+values | 0.38 | [57, 64, 71, 77, 83, 91, 99, 115, 160] | AF[50,90] AM[60,100] | A[195] |  |  | Kreatiniini | Blood |  |
| 4225 | b-kreatiniini |  |  | 128 | 110 | 72% | name+values | 0 | [66, 72, 76, 83, 89, 97, 104, 125, 162] | AF[50,90] AM[60,100] | N[75];A[53] |  |  |  | Blood |  |
| 4226 | di-krea | umol/l | umol/l | 448 | 61 | 100% | name+unit+values | 0 | [144, 232, 292, 348, 413, 476, 558, 658, 800] |  |  |  | Di-Kreatiniini |  | Dialysis fluid |  |
| 4227 | du-krea | mmol | mmol | 1712 | 1226 | 77% | name+unit+values | 0.18 | [3, 5, 6.8, 8, 9, 10, 11.5, 13.3, 16] | AF[6,13] AM[9,19] | N[241];A[736];L[31];H[38] |  | dU-Kreatiniini |  | 24-hour urine |  |
| 4228 | du-krea |  |  | 493 | 350 | 22% | name+values | 44.02 | [5.7, 7.2, 8, 8.7, 9.1, 9.8, 10.7, 11.9, 14.5] | AF[10,18] AM[10,18] | A[174] |  | dU-Kreatiniini |  | 24-hour urine |  |
| 4229 | fp-krea | umol/l | umol/l | 784895 | 115485 | 100% | name+unit+values | 0 | [56, 62, 68, 73, 78, 84, 92, 105, 139] | AF[50,90] AM[60,100] MF[50,90] MM[,95] | N[60868];A[230259];L[927];H[11137] |  | fP-Kreatiniini |  | Fasting plasma |  |
| 4230 | fp-krea |  |  | 2724 | 1508 | 0% | name | 100 |  | AF[50,90] AM[60,100] | N[419];A[91] |  | fP-Kreatiniini |  | Fasting plasma |  |
| 4231 | fp-kreatiniini | umol/l | umol/l | 977 | 521 | 100% | name+unit+values | 0 | [55, 62, 67, 71, 76, 82, 88, 98, 113] | AF[50,90] AM[60,100] | N[702];A[59];L[60];H[156] |  |  |  | Fasting plasma |  |
| 4232 | fs-krea | umol/l | umol/l | 310896 | 130801 | 99% | name+unit+values | 0 | [58, 62, 66, 70, 73, 77, 81, 87, 95] | AF[50,90] AM[60,100] MF[50,90] MM[60,100] | N[100268];A[1553];L[8383];H[22197] |  | fS-Kreatiniini |  | Fasting serum |  |
| 4233 | fs-krea |  |  | 1807 | 1469 | 1% | name+values | 71.78 | [63, 66, 70, 73, 76, 80, 84, 90, 98] | AF[50,90] AM[60,100] | N[259];A[23];L[428] |  | fS-Kreatiniini |  | Fasting serum |  |
| 4234 | fs-kreatiniini | umol/l | umol/l | 1124 | 823 | 99% | name+unit+values | 0 | [59, 63, 67, 71, 74, 78, 83, 89, 98] | AF[50,90] AM[60,100] | N[978];A[130] |  |  |  | Fasting serum |  |
| 4235 | fs-pt |  |  | 238 | 201 | 100% | name | 100 |  |  |  |  |  | Platina | Fasting serum |  |
| 4236 | kreatiniini | mmol/l | mmol/l | 501 | 368 | 1% | name+unit+values | 0 | [3.8, 5.3, 6.24, 7.2, 8.3, 9.6, 11.2, 13.4, 18.1] |  | N[407] |  |  |  |  |  |
| 4237 | kreatiniini | umol/l | umol/l | 60566 | 14450 | 95% | name+unit+values | 0 | [56, 63, 69, 75, 81, 90, 100, 117, 154] | AF[50,90] AM[60,100] | N[652];A[23793] |  |  |  |  |  |
| 4238 | kreatiniini |  |  | 2799 | 1837 | 4% | name | 100 |  | AF[50,90] AM[60,100] | N[392] |  |  |  |  |  |
| 4239 | p-krea | ml/min/173m2 | ml/min/173m2 | 185 | 124 | 0% | name+unit+values | 0 | [61.1, 63.5, 65.5, 68.6, 72, 74.1, 76.4, 79.7, 83.7] |  | N[14];A[171] |  | P -Kreatiniini |  | Plasma |  |
| 4240 | p-krea | umol | umol | 1295 | 373 | 0% | name+unit+values | 0 | [57, 63, 67, 71, 76, 82, 88, 98, 120] | AF[50,90] AM[60,105] | A[314] |  | P -Kreatiniini |  | Plasma |  |
| 4241 | p-krea | umol/l | umol/l | 8353154 | 426647 | 98% | name+unit+values | 0.02 | [54, 60, 66, 71, 76, 83, 91, 104, 135] | AF[50,90] AM[60,100] MF[10,76] MM[10,76] | N[1667513];A[1724765];AA[35];L[281417];H[746279];HH[13970] |  | P -Kreatiniini |  | Plasma |  |
| 4242 | p-krea |  |  | 132904 | 61330 | 2% | name | 100 |  | AF[50,90] AM[60,100] MF[50,90] MM[35,95] | N[2226];A[14674];AA[8];L[415];H[57] | ABOVE <1%, BELOW <1% | P -Kreatiniini |  | Plasma |  |
| 4243 | p-kreatiniini | umol/l | umol/l | 173230 | 44585 | 100% | name+unit+values | 0 | [55, 61, 67, 72, 77, 83, 91, 104, 131] | AF[50,90] AM[60,100] | N[46206];A[39547];L[2783];H[13365] |  |  |  | Plasma |  |
| 4244 | p-kreatiniini |  |  | 471 | 410 | 0% | name | 100 |  | AF[50,90] AM[60,100] | N[8] |  |  |  | Plasma |  |
| 4245 | p-kreatiniini-vt |  |  | 292 | 202 | 98% | name+values | 0 | [54, 62, 67, 72, 80, 89, 105, 129, 188] |  |  |  |  |  | Plasma |  |
| 4246 | p-prl | mu/l | mu/l | 10969 | 6514 | 98% | name+unit+values | 0 | [139, 185, 223, 260, 305, 361, 435, 568, 902] | AF[102,496] AM[86,324] MF[102,496] | N[872];A[3035];L[63];H[441];HH[29] |  | P -Prolaktiini |  | Plasma |  |
| 4247 | p-prl |  |  | 173 | 132 | 2% | name | 100 |  | AF[102,496] | A[52] | BELOW 39% | P -Prolaktiini |  | Plasma |  |
| 4248 | p-prolaktiini | mu/l | mu/l | 462 | 377 | 100% | name+unit+values | 0 | [130, 166, 214, 245, 281, 326, 399, 519, 826] | AF[102,496] AM[86,324] | N[150];A[104];L[8];H[39] |  |  |  | Plasma |  |
| 4249 | p-pt | s | s | 184 | 25 | 100% | name+unit | 0 |  |  | A[32] |  |  | Platina | Plasma |  |
| 4250 | pd-krea | umol/l | umol/l | 1008 | 168 | 97% | name+unit+values | 0.4 | [184, 257, 317, 370, 416, 474, 550, 651, 796] |  | N[96] |  | Pd-Kreatiniini |  | Peritoneal dialysis fluid |  |
| 4251 | pika-kreatiniini | umol/l | umol/l | 183 | 103 | 100% | name+unit+values | 0 | [52, 58, 64, 70, 76, 84, 91, 103, 130] |  |  |  |  |  |  |  |
| 4252 | plasmankreatiniini(k) | umol/l | umol/l | 3139 | 848 | 100% | name+unit+values | 0 | [47, 55, 61, 68, 76, 85, 97, 116, 152] | AF[50,90] AM[60,100] | N[1602];H[980] |  |  |  |  |  |
| 4253 | pregabaliini |  |  | 127 | 72 | 100% | name | 100 |  |  |  | NEG 84% |  |  |  |  |
| 4254 | prolaktiini | mu/l | mu/l | 158 | 129 | 100% | name+unit+values | 0 | [155, 210, 241, 276, 315, 380, 521, 725, 1235] | AF[102,496] AM[86,324] | N[35];A[47];H[12] |  |  |  |  |  |
| 4255 | provtagnin |  |  | 476 | 225 | 100% | name | 100 |  |  | N[476] |  |  |  |  |  |
| 4256 | s-karba | umol/l | umol/l | 3581 | 1194 | 76% | name+unit+values | 0.06 | [18, 22, 25, 28, 30, 33, 35, 39, 44] | AF[20,50] AM[20,50] | N[524];A[620];L[113];H[114] |  | S -Karbamatsepiini |  | Serum |  |
| 4257 | s-karba |  |  | 1125 | 643 | 24% | name+values | 59.64 | [18, 22, 26, 28, 30, 32, 34, 38, 42] | AF[20,40] AM[20,40] | N[27];A[343];L[136];H[12] | BELOW 33% | S -Karbamatsepiini |  | Serum |  |
| 4258 | s-krea | umol/l | umol/l | 17889 | 11078 | 95% | name+unit+values | 0 | [58, 64, 68, 72, 76, 81, 86, 93, 107] | AF[50,90] AM[60,100] MF[15,90] | N[12939];A[75];L[337];H[2797] |  | S -Kreatiniini |  | Serum |  |
| 4259 | s-krea |  |  | 973 | 830 | 5% | name | 95.27 |  | AF[40,90] AM[60,100] | L[10];H[43] |  | S -Kreatiniini |  | Serum |  |
| 4260 | s-kreatiniini | umol/l | umol/l | 927 | 830 | 98% | name+unit+values | 0 | [57, 63, 67, 71, 75, 79, 84, 90, 99] | AF[50,90] AM[60,100] | N[804];H[78] |  |  |  | Serum |  |
| 4261 | s-krtiin | umol/l | umol/l | 337 | 253 | 100% | name+unit+values | 0.59 | [53, 58, 63, 66, 70, 74, 79, 86, 91] | AF[50,90] | N[18];A[15];L[9];H[11] |  | S -Kreatiini |  | Serum |  |
| 4262 | s-ohkarba | umol/l | umol/l | 4339 | 1740 | 84% | name+unit+values | 0.02 | [27, 36, 42, 48, 55, 62, 69, 81, 100] | AF[30,160] AM[30,160] | N[1045];A[453];L[231];H[19] |  | S -Hydroksikarbatsepiini (10-) |  | Serum |  |
| 4263 | s-ohkarba |  |  | 823 | 460 | 16% | name+values | 53.95 | [25, 34, 41, 48, 54, 60, 70, 85, 105] | AF[30,120] AM[30,120] | N[7];A[226];L[39] | BELOW 25% | S -Hydroksikarbatsepiini (10-) |  | Serum |  |
| 4264 | s-okarba | umol/l | umol/l | 190 | 98 | 52% | name+unit+values | 8.95 | [0.4, 0.4, 0.8, 0.8, 0.8, 1, 1.2, 2, 2] |  | N[11] |  | S -Okskarbatsepiini |  | Serum |  |
| 4265 | s-okarba |  |  | 174 | 101 | 48% | name | 91.38 |  |  |  | BELOW 91% | S -Okskarbatsepiini |  | Serum |  |
| 4266 | s-perfen | nmol/l | nmol/l | 321 | 161 | 77% | name+unit+values | 0.31 | [0.5, 0.8, 1.1, 1.5, 2, 2.6, 3.6, 4.9, 6.9] | AF[1.5,6] AM[1.5,6] | N[68];A[91];L[60];H[9] |  | S -Perfenatsiini |  | Serum |  |
| 4267 | s-prl | miu/l | miu/l | 1647 | 1529 | 5% | name+unit+values | 0 | [99, 123, 142, 161, 182, 206, 242, 295, 454] | AF[96,770] AM[53,360] | N[169];A[21];L[90];H[74] |  | S -Prolaktiini |  | Serum |  |
| 4268 | s-prl | mu/l | mu/l | 33340 | 19561 | 93% | name+unit+values | 0.12 | [116, 154, 188, 223, 266, 318, 394, 527, 841] | AF[102,496] AM[86,324] MF[50,496] MM[86,324] | N[7521];A[5394];L[647];H[3647] |  | S -Prolaktiini |  | Serum |  |
| 4269 | s-prl |  |  | 816 | 561 | 2% | name | 100 |  | AF[102,496] AM[86,324] | N[13];A[165];L[130] | BELOW 28% | S -Prolaktiini |  | Serum |  |
| 4270 | s-prlmakr |  |  | 2058 | 1497 | 100% | name | 100 |  |  | N[114] |  | S -Prolaktiini, makro |  | Serum |  |
| 4271 | s-prolaktiini | mu/l | mu/l | 1477 | 1189 | 95% | name+unit+values | 0 | [109, 142, 177, 210, 244, 289, 356, 433, 703] | AF[102,496] AM[,324] | N[46];A[330];H[22] |  |  |  | Serum |  |
| 4272 | se-krea | umol/l | umol/l | 827 | 352 | 97% | name+unit+values | 0.36 | [49, 68, 90, 140, 255, 331, 414, 523, 775] |  | N[7] |  | Se-Kreatiniini |  | Secretion |  |
| 4273 | se-kreatiniini | umol/l | umol/l | 112 | 54 | 100% | name+unit | 0 |  |  | N[19] |  |  |  | Secretion |  |
| 4274 | u-krea | mmol/l | mmol/l | 548673 | 155475 | 98% | name+unit+values | 0.02 | [3.1, 4.1, 5, 5.9, 6.9, 8, 9.4, 11.4, 14.7] | AF[1.7,19.4] AM[2.3,23.5] | N[94459];A[3250];L[3168];H[2208] |  | U -Kreatiniini |  | Urine |  |
| 4275 | u-krea | umol/l | umol/l | 4279 | 2778 | 1% | name+unit+values | 0 | [3114, 4108, 4962, 5881, 6826, 7935, 9290, 11120, 14040] |  | N[325] |  | U -Kreatiniini |  | Urine |  |
| 4276 | u-krea |  |  | 5815 | 4800 | 1% | name | 100 |  | AF[1.7,19.4] AM[2.3,23.5] | N[287];A[18];L[14] | BELOW 1% | U -Kreatiniini |  | Urine |  |
| 4277 | u-kreatiniini | mmol/l | mmol/l | 44285 | 26174 | 98% | name+unit+values | 0 | [3.3, 4.2, 5, 5.9, 6.7, 7.7, 9, 10.7, 13.4] | AF[1.7,19.4] AM[2.3,23.5] | N[4559];A[163] |  |  |  | Urine |  |
| 4278 | u-kreatiniini |  |  | 691 | 183 | 2% | name | 100 |  |  | N[7] |  |  |  | Urine |  |

