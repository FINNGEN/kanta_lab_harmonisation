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
Here is group 260 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11170 | -igg |  |  | 313 | 259 | 100% | name+values | 63.9 | [1, 1, 1, 1, 1, 1, 2, 3, 3] |  |  | NEG 60% |  |  |  |  |
| 11171 | -immunoglobuliini,alaluokkag1 | g/l | g/l | 111 | 62 | 100% | name+unit+values | 0 | [3.96, 4.52, 5.09, 5.71, 6.06, 6.34, 7.23, 8.19, 9.69] |  | A[41] |  |  |  |  |  |
| 11172 | -immunoglobuliini,alaluokkag2 | g/l | g/l | 112 | 62 | 100% | name+unit+values | 0 | [1.84, 2.21, 2.63, 2.76, 2.89, 3.16, 3.46, 3.91, 4.46] |  | A[6] |  |  |  |  |  |
| 11173 | -immunoglobuliinig |  |  | 141 | 117 | 100% | name | 54.61 |  |  |  | NEG 54% |  |  |  |  |
| 11174 | cu-igg |  |  | 137 | 99 | 66% | name | 100 |  |  | A[8] | BELOW 9% | cU-Immunoglobuliini G keräysvirtsasta |  | Collected urine |  |
| 11175 | iga | g/l | g/l | 156 | 140 | 100% | name+unit+values | 0 | [1.12, 1.42, 1.71, 1.94, 2.1, 2.33, 2.66, 3, 3.85] |  | A[10] |  |  | Immunoglobuliini A |  |  |
| 11176 | immunoglobuliinia | g/l | g/l | 358 | 354 | 98% | name+unit+values | 0 | [1.08, 1.36, 1.67, 1.87, 2.16, 2.4, 2.83, 3.26, 3.98] | AF[0.52,4.02] AM[0.88,4.84] | N[331] |  |  |  |  |  |
| 11177 | immunoglobuliinia,gjam,plasma |  |  | 217 | 192 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 11178 | immunoglobuliinia,plasma | g/l | g/l | 646 | 544 | 94% | name+unit+values | 0 | [1.05, 1.4, 1.62, 1.95, 2.19, 2.48, 2.94, 3.52, 4.88] |  | A[112] |  |  |  |  |  |
| 11179 | immunoglobuliinie,perusseulonta,seerumista |  |  | 170 | 168 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 11180 | immunoglobuliinie,plasma | u/ml | u/ml | 233 | 211 | 97% | name+unit+values | 0 | [6, 13, 20, 30, 48, 65, 103, 185, 385] |  | A[71] |  |  |  |  |  |
| 11181 | immunoglobuliinig | g/l | g/l | 244 | 211 | 97% | name+unit+values | 0 | [6.42, 7.93, 8.71, 9.44, 10.3, 11.1, 11.96, 13.1, 15.76] | AF[6.77,15] AM[6.77,15] | N[52];L[7];H[9] |  |  |  |  |  |
| 11182 | immunoglobuliinig,alaluokat |  |  | 116 | 65 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 11183 | immunoglobuliinig,plasma | g/l | g/l | 567 | 311 | 98% | name+unit+values | 0 | [5.6, 6.8, 8.1, 8.9, 9.8, 10.6, 11.8, 12.9, 15.3] |  | A[171] |  |  |  |  |  |
| 11184 | immunoglobuliinim,plasma | g/l | g/l | 251 | 215 | 96% | name+unit+values | 0 | [0.42, 0.57, 0.72, 0.87, 1, 1.17, 1.46, 2.01, 4.57] |  | A[64] |  |  |  |  |  |
| 11185 | li-igg | mg/l | mg/l | 4132 | 3561 | 84% | name+unit+values | 0 | [14, 18, 22, 26, 31, 36, 44, 55, 82] | AF[13,36] | N[400];A[1207];L[77];H[234];HH[6] |  | Li-Immunoglobuliini G |  | Cerebrospinal fluid |  |
| 11186 | li-igg |  |  | 737 | 679 | 15% | name+values | 30.66 | [0.02, 0.026, 0.035, 0.054, 0.134, 18, 26.9, 36, 51.4] | AF[0,40] AM[,40] | A[229];L[20] | BELOW 7% | Li-Immunoglobuliini G |  | Cerebrospinal fluid |  |
| 11187 | li-igg-ind | osuus | ratio | 3723 | 3481 | 77% | name+unit+values | 0 | [0.41, 0.45, 0.47, 0.49, 0.51, 0.54, 0.58, 0.67, 0.96] | AF[0.2,0.6] AM[,0.6] | N[439];A[708];L[29];H[199] |  | Li-Immunoglobuliini G, indeksi |  | Cerebrospinal fluid | Index |
| 11188 | li-igg-ind | index | ratio | 111 | 108 | 2% | name+unit+values | 0 | [0.4, 0.43, 0.45, 0.47, 0.48, 0.5, 0.54, 0.64, 0.93] |  | N[10];A[14];H[6] |  | Li-Immunoglobuliini G, indeksi |  | Cerebrospinal fluid | Index |
| 11189 | li-igg-ind |  |  | 866 | 759 | 18% | name | 100 |  |  | N[15];A[18] |  | Li-Immunoglobuliini G, indeksi |  | Cerebrospinal fluid | Index |
| 11190 | li-igg-oc |  |  | 4077 | 3757 | 100% | name | 100 |  |  | N[463] |  | Li-Immunoglobuliini G, oligoklonaalinen |  | Cerebrospinal fluid | Oligoclonal |
| 11191 | li-igg/alb | osuus | osuus | 2136 | 1992 | 98% | name+unit+values | 0 | [0.09, 0.1, 0.11, 0.12, 0.13, 0.15, 0.16, 0.19, 0.26] | AF[,0.21] AM[,0.21] | N[489];A[277];L[43];H[114] |  | Li-Immunoglobuliini G:n ja albumiinin suhde |  | Cerebrospinal fluid |  |
| 11192 | p-iga | g/l | g/l | 66484 | 43229 | 97% | name+unit+values | 0.09 | [0.8, 1.2, 1.5, 1.76, 2.04, 2.37, 2.77, 3.33, 4.48] | AF[0.52,4.02] AM[0.88,4.84] MF[0.52,4.02] MM[0.88,4.84] | N[13055];A[7438];L[2212];H[2437] |  | P -Immunoglobuliini A |  | Plasma |  |
| 11193 | p-iga |  |  | 1973 | 897 | 3% | name | 100 |  | AF[0.52,4.02] AM[0.88,4.84] MM[0.88,4.84] | N[18];A[758];L[818] | BELOW 81% | P -Immunoglobuliini A |  | Plasma |  |
| 11194 | p-ige | u/ml | u/ml | 6133 | 4642 | 94% | name+unit+values | 0.34 | [6.2, 12.1, 21, 34, 51, 82, 136, 241, 618] | AF[0,100] AM[0,100] MF[0,100] MM[0,100] | N[740];A[1337];H[838] |  | P -Immunoglobuliini E |  | Plasma |  |
| 11195 | p-ige |  |  | 404 | 367 | 6% | name+values | 34.65 | [6, 12.8, 23, 31, 40.3, 70, 112, 182, 303] | AF[0,100] AM[0,100] | N[185];A[32];H[57] | BELOW 25% | P -Immunoglobuliini E |  | Plasma |  |
| 11196 | p-igg | g/l | g/l | 84759 | 28258 | 100% | name+unit+values | 0 | [5.1, 6.6, 7.8, 8.8, 9.7, 10.7, 11.8, 13.4, 16.6] | AF[6.8,15] AM[6.8,15] MF[6.8,15] MM[6.8,15] | N[17307];A[18306];L[6657];H[4000] |  | P -Immunoglobuliini G |  | Plasma |  |
| 11197 | p-igg |  |  | 396 | 298 | 0% | name | 100 |  | AF[6.8,15] AM[6.8,15] | A[97];L[28] | BELOW 30% | P -Immunoglobuliini G |  | Plasma |  |
| 11198 | p-igm | g/l | g/l | 44276 | 23073 | 97% | name+unit+values | 0.01 | [0.27, 0.41, 0.57, 0.71, 0.9, 1.1, 1.38, 1.86, 3.62] | AF[0.47,2.84] AM[0.36,2.59] MF[0.47,2.84] MM[0.36,2.59] | N[9143];A[8082];L[4067];H[2242] |  | P -Immunoglobuliini M |  | Plasma |  |
| 11199 | p-igm |  |  | 1396 | 592 | 3% | name | 100 |  | AF[0.47,2.84] AM[0.36,2.59] | A[878];L[396] | ABOVE 1%, BELOW 90% | P -Immunoglobuliini M |  | Plasma |  |
| 11200 | p-immunoglobuliinia | g/l | g/l | 313 | 269 | 90% | name+unit+values | 0 | [1.1, 1.39, 1.67, 1.92, 2.2, 2.49, 2.88, 3.22, 3.85] | AF[0.52,4.02] | N[8];A[38] |  |  |  | Plasma |  |
| 11201 | p-immunoglobuliinig | g/l | g/l | 892 | 472 | 100% | name+unit+values | 0 | [5.3, 6.9, 8.1, 9.1, 10, 11.1, 12.2, 13.6, 15.8] |  | A[281] |  |  |  | Plasma |  |
| 11202 | p-immunoglobuliinim | g/l | g/l | 378 | 285 | 96% | name+unit+values | 0 | [0.29, 0.5, 0.69, 0.83, 0.97, 1.11, 1.4, 1.84, 3.22] |  | A[100] |  |  |  | Plasma |  |
| 11203 | s-iga | g/l | g/l | 40973 | 33665 | 98% | name+unit+values | 0.05 | [1.05, 1.35, 1.56, 1.77, 1.99, 2.23, 2.53, 2.94, 3.68] | AF[0.52,4] AM[0.88,4.8] MF[0.5,4.02] MM[0.5,4.1] | N[11510];A[2514];L[257];H[1011] |  | S -Immunoglobuliini A |  | Serum |  |
| 11204 | s-iga |  |  | 860 | 655 | 2% | name | 100 |  | AF[0.52,4.02] AM[0.88,4.84] | N[32];A[243];L[115] | BELOW 36% | S -Immunoglobuliini A |  | Serum |  |
| 11205 | s-igd | mg/l | mg/l | 197 | 111 | 33% | name+unit+values | 3.05 | [13, 17.9, 21, 27, 38, 54, 79, 164, 391] |  | N[22];A[31] |  | S -Immunoglobuliini D |  | Serum |  |
| 11206 | s-igd |  |  | 372 | 285 | 62% | name | 91.13 |  |  | N[88];A[10] | BELOW 79% | S -Immunoglobuliini D |  | Serum |  |
| 11207 | s-ige | u/ml | u/ml | 38087 | 28989 | 96% | name+unit+values | 0.01 | [8, 15, 23.2, 36, 54, 84, 137, 247, 599] | AF[0,110] AM[0,110] MF[0,110] MM[0,110] | N[8047];A[9136];H[3935];HH[33] |  | S -Immunoglobuliini E |  | Serum |  |
| 11208 | s-ige |  |  | 1461 | 1186 | 4% | name | 100 |  | AF[0,110] AM[0,110] | N[319];A[141] | ABOVE 3%, BELOW 61% | S -Immunoglobuliini E |  | Serum |  |
| 11209 | s-ige-ps |  |  | 656 | 628 | 100% | name | 100 |  |  | N[89] |  | S -Immunoglobuliini E, perusseulonta |  | Serum | Basic screening |
| 11210 | s-ige-pse |  |  | 5344 | 5134 | 100% | name | 100 |  |  | N[778];A[95] | BELOW <1% | S -Immunoglobuliini E, perusseulonta ja erittely |  | Serum | Basic screening with specified follow-up |
| 11211 | s-ige-ss |  |  | 120 | 118 | 56% | name | 100 |  |  | N[6] | BELOW 85% | S -Immunoglobuliini E, suunnattu seulonta |  | Serum | Targeted screening |
| 11212 | s-ige-sse | u/ml | u/ml | 735 | 558 | 27% | name+unit+values | 0 | [0.12, 0.17, 0.26, 0.44, 0.91, 2.08, 4.1, 8.3, 19.8] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | H[294] |  | S -Immunoglobuliini E, suunnattu seulonta ja erittely |  | Serum | Targeted screening with specified follow-up |
| 11213 | s-ige-sse |  |  | 1991 | 1939 | 73% | name | 100 |  | AF[,0.35] AM[,0.35] MF[,0.35] | N[21] | BELOW 36% | S -Immunoglobuliini E, suunnattu seulonta ja erittely |  | Serum | Targeted screening with specified follow-up |
| 11214 | s-igg | g/l | g/l | 23733 | 12806 | 96% | name+unit+values | 0.01 | [5.6, 7.2, 8.22, 9.1, 9.96, 10.8, 11.8, 13.2, 16] | AF[6.77,15] AM[6.77,15] MF[6.77,15] MM[6.77,15] | N[2777];A[5930];L[494];H[340] |  | S -Immunoglobuliini G |  | Serum |  |
| 11215 | s-igg |  |  | 887 | 588 | 4% | name | 100 |  | AF[6.77,15] AM[6.77,15] | N[6];A[237] | BELOW 2% | S -Immunoglobuliini G |  | Serum |  |
| 11216 | s-igg-oc | g/l | g/l | 999 | 936 | 82% | name+unit+values | 0 | [6.9, 7.8, 8.5, 9.2, 9.8, 10.3, 11, 11.8, 13.3] |  |  |  |  | Immunoglobuliini G, oligoklonaalinen | Serum | Oligoclonal |
| 11217 | s-igg-oc |  |  | 220 | 212 | 18% | name | 75 |  |  |  |  |  | Immunoglobuliini G, oligoklonaalinen | Serum | Oligoclonal |
| 11218 | s-igg-sc |  |  | 7377 | 5248 | 100% | name | 100 |  |  | N[540];A[18] |  | S -Immunoglobuliini G, alaluokat |  | Serum | Classification, subclasses |
| 11219 | s-igg1 | g/l | g/l | 7183 | 5173 | 99% | name+unit+values | 0 | [3.84, 4.65, 5.2, 5.72, 6.26, 6.81, 7.45, 8.33, 9.88] | AF[4.9,11.4] AM[4.9,11.4] | N[1011];A[1466];L[265];H[116] |  | S -Immunoglobuliini G, alaluokka 1 |  | Serum |  |
| 11220 | s-igg2 | g/l | g/l | 7169 | 5167 | 99% | name+unit+values | 0 | [1.3, 1.77, 2.1, 2.39, 2.69, 3.05, 3.41, 3.97, 4.8] | AF[1.5,6.4] AM[1.5,6.4] | N[1123];A[868];L[234];H[41] |  | S -Immunoglobuliini G, alaluokka 2 |  | Serum |  |
| 11221 | s-igg3 | g/l | g/l | 7138 | 5141 | 99% | name+unit+values | 0 | [0.13, 0.17, 0.21, 0.25, 0.29, 0.34, 0.42, 0.52, 0.69] | AF[0.2,1.1] AM[0.2,1.1] | N[968];A[1054];L[410];H[33] |  | S -Immunoglobuliini G, alaluokka 3 |  | Serum |  |
| 11222 | s-igg4 | g/l | g/l | 13137 | 8248 | 98% | name+unit+values | 0 | [0.11, 0.21, 0.317, 0.44, 0.583, 0.786, 1.07, 1.58, 2.72] | AF[0.08,1.4] AM[0.08,1.4] | N[3168];A[2248];L[277];H[966] |  | S -Immunoglobuliini G, alaluokka 4 |  | Serum |  |
| 11223 | s-igg4 |  |  | 319 | 256 | 2% | name | 100 |  | AF[0.08,1.4] AM[0.08,1.4] | A[153];L[77] | ABOVE 3%, BELOW 82% | S -Immunoglobuliini G, alaluokka 4 |  | Serum |  |
| 11224 | s-igm | g/l | g/l | 11497 | 7764 | 89% | name+unit+values | 0.03 | [0.31, 0.48, 0.63, 0.78, 0.94, 1.12, 1.36, 1.72, 2.54] | AF[0.47,2.84] AM[0.36,2.59] MF[0.47,2.84] MM[0.6,2.7] | N[1648];A[2492];L[397];H[186] |  | S -Immunoglobuliini M |  | Serum |  |
| 11225 | s-igm |  |  | 1415 | 923 | 11% | name+values | 45.51 | [0.31, 0.48, 0.65, 0.82, 0.99, 1.2, 1.51, 2.33, 5.5] | AF[0.47,2.84] AM[0.36,2.59] | A[624];L[10] | ABOVE 5%, BELOW 16% | S -Immunoglobuliini M |  | Serum |  |
| 11226 | s-immunoglobuliini,alaluokkag3 | g/l | g/l | 111 | 62 | 100% | name+unit+values | 0 | [0.13, 0.15, 0.18, 0.22, 0.25, 0.3, 0.33, 0.38, 0.43] |  | A[6] |  |  |  | Serum |  |
| 11227 | s-immunoglobuliini-g,summa | g/l | g/l | 112 | 62 | 100% | name+unit+values | 0 | [6.49, 8.15, 9.38, 9.87, 10.36, 11.09, 12.48, 13.47, 19.71] |  |  |  |  |  | Serum |  |
| 11228 | s-immunoglobuliinia | g/l | g/l | 454 | 444 | 100% | name+unit+values | 0 | [1.14, 1.36, 1.6, 1.79, 1.96, 2.19, 2.42, 2.7, 3.33] | AF[0.52,4.02] AM[0.88,4.84] | N[414];A[16] |  |  |  | Serum |  |
| 11229 | s-immunoglobuliinia/osatutkimusaitkeli |  |  | 1207 | 1165 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 11230 | s-immunoglobuliinie | u/ml | u/ml | 504 | 463 | 94% | name+unit+values | 0 | [7, 13.1, 20, 29, 41, 60, 102, 198, 429] | AF[0,100] AM[0,100] | N[133];A[123];H[17] |  |  |  | Serum |  |
| 11231 | s-immunoglobuliinig,alaluokat |  |  | 174 | 148 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 11232 | s-immunoglobuliinig,alaluokka1 | g/l | g/l | 255 | 196 | 100% | name+unit+values | 0 | [4.02, 4.6, 5.4, 5.98, 6.5, 7.14, 7.6, 8.64, 10.1] |  | A[70] |  |  |  | Serum |  |
| 11233 | s-immunoglobuliinig,alaluokka2 | g/l | g/l | 253 | 194 | 100% | name+unit+values | 0 | [1.46, 1.86, 2.2, 2.5, 2.74, 2.99, 3.48, 4.21, 5.17] |  | A[43] |  |  |  | Serum |  |
| 11234 | s-immunoglobuliinig,alaluokka3 | g/l | g/l | 252 | 195 | 100% | name+unit+values | 0 | [0.16, 0.19, 0.23, 0.27, 0.33, 0.38, 0.46, 0.57, 0.79] |  | A[40] |  |  |  | Serum |  |
| 11235 | s-immunoglobuliinig,alaluokka4 | g/l | g/l | 380 | 301 | 98% | name+unit+values | 0 | [0.1, 0.216, 0.34, 0.46, 0.61, 0.79, 1.1, 1.73, 2.71] |  | A[98] |  |  |  | Serum |  |
| 11236 | s-immunoglobuliinig4 | g/l | g/l | 112 | 62 | 100% | name+unit+values | 0 | [0.127, 0.206, 0.352, 0.451, 0.547, 1.12, 1.37, 1.79, 3.83] |  | A[21] |  |  |  | Serum |  |
| 11237 | ts-igh-d |  |  | 238 | 214 | 100% | name | 100 |  |  | N[43] |  | Ts-Immunoglobuliinigeenit; Ts -Immunoglobuliinin raskaan ketjun geenin uudelleenjärjestymä |  | Tissue | DNA test |

