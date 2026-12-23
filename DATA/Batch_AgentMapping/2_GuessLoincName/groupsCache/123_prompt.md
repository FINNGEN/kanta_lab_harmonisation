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
Here is group 123 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5598 | -matolm |  |  | 166 | 136 | 100% | name | 100 |  |  | N[28];A[8] | NEG 14% | -Mato, lajimääritys |  |  |  |
| 5599 | -sienlm |  |  | 200 | 162 | 100% | name | 100 |  |  | N[37] |  | -Sieni, lajimääritys |  |  |  |
| 5600 | ab-be | mmol/l | mmol/l | 412646 | 49343 | 98% | name+unit+values | 0 | [-5.1, -2.9, -1.6, -0.6, 0.4, 1.3, 2.4, 3.7, 5.8] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-3,2] MM[-3,2] | N[135778];A[76456];L[52005];LL[8];H[78847];HH[137] |  | aBE-emäsylimäärä |  | Arterial blood |  |
| 5601 | ab-be |  |  | 6985 | 2241 | 2% | name | 100 |  | AF[-2.5,2.5] AM[-2.5,2.5] | N[49];A[3389] |  | aBE-emäsylimäärä |  | Arterial blood |  |
| 5602 | ab-emäsylimäärä | mmol/l | mmol/l | 19174 | 6270 | 100% | name+unit+values | 0 | [-5.9, -3.3, -1.9, -0.8, 0.3, 1.3, 2.4, 4, 6.6] | AF[-2.5,2.5] AM[-2.5,2.5] | N[3429];A[7360];L[1462];H[1701] |  |  |  | Arterial blood |  |
| 5603 | baktlm |  |  | 897 | 357 | 100% | name | 100 |  |  |  |  |  | -Bakteeri, aerobinen lajimääritys |  |  |
| 5604 | basofiilienabs.määrä | e9/l | e9/l | 178 | 80 | 100% | name+unit+values | 0 | [0.02, 0.02, 0.03, 0.03, 0.04, 0.04, 0.05, 0.05, 0.06] |  | N[178] |  |  |  |  |  |
| 5605 | cb-be | mmol/l | mmol/l | 101016 | 25864 | 99% | name+unit+values | 0 | [-4.8, -2.7, -1.3, -0.3, 0.6, 1.5, 2.6, 4, 6.5] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-3,2] MM[-3,2] | N[3342];A[45865];L[1783];H[2997] |  | cBE-emäsylimäärä |  | Capillary blood |  |
| 5606 | cb-be |  |  | 1262 | 1032 | 1% | name | 100 |  | AF[-3,3] AM[-3,3] MF[-2.5,2.5] MM[-2.5,2.5] | N[12];A[74] |  | cBE-emäsylimäärä |  | Capillary blood |  |
| 5607 | cb-emäsylimäärä | mmol/l | mmol/l | 15666 | 6549 | 95% | name+unit+values | 0 | [-5, -2.4, -1, 0, 0.8, 1.6, 2.7, 4.2, 6.8] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-2.5,2.5] | N[7482];A[7760];H[152] |  |  |  | Capillary blood |  |
| 5608 | cb-emäsylimäärä |  |  | 749 | 436 | 5% | name+values | 12.82 | [-7.3, -5.4, -3.8, -3, -2.3, -1.7, -1.2, -0.7, -0.2] | AF[-2.5,2.5] AM[-2.5,2.5] | N[91];A[325] |  |  |  | Capillary blood |  |
| 5609 | cb-inr,pikamääritys |  |  | 201 | 198 | 100% | name+values | 0.5 | [1, 1, 1, 1, 1, 1.1, 1.1, 1.1, 1.2] |  | N[181];A[20] |  |  |  | Capillary blood |  |
| 5610 | crp-pikamääritys | mg/l | mg/l | 670 | 289 | 86% | name+unit+values | 0 | [2, 6, 10, 17, 27, 40, 54, 80, 107] | AF[0,8] AM[0,8] | N[185];H[485] |  |  |  |  |  |
| 5611 | crp-pikamääritys |  |  | 106 | 95 | 14% | name | 100 |  | AF[0,8] AM[0,8] | N[87];H[19] | ABOVE 16%, BELOW 84% |  |  |  |  |
| 5612 | e-abo-jarh-veriryhmämääritys |  |  | 294 | 253 | 100% | name | 100 |  |  | N[252] |  |  |  | Erythrocyte |  |
| 5613 | e-abo-jarh-veriryhmämääritys,neuvolanäyte |  |  | 273 | 219 | 100% | name | 100 |  |  |  |  |  |  | Erythrocyte |  |
| 5614 | emäsylimäärä,kapillaariveri | mmol/l | mmol/l | 7701 | 2922 | 97% | name+unit+values | 0 | [-6.4, -4, -2.2, -0.9, 0.2, 1.5, 2.9, 4.8, 7.8] | AF[3,3] AM[3,3] MF[-3,3] MM[-3,3] | N[2076];A[1660];L[1106];H[1684] |  |  |  |  |  |
| 5615 | emäsylimäärä,kapillaariveri |  |  | 263 | 235 | 3% | name | 100 |  | AF[-3,3] AM[-3,3] |  |  |  |  |  |  |
| 5616 | emäsylimäärä,koneveri | mmol/l | mmol/l | 221 | 31 | 44% | name+unit | 0 |  |  |  |  |  |  |  |  |
| 5617 | emäsylimäärä,koneveri |  |  | 285 | 26 | 56% | name | 1.05 |  |  |  |  |  |  |  |  |
| 5618 | emäsylimäärä,laskimoveri | mmol/l | mmol/l | 5321 | 3216 | 63% | name+unit+values | 0 | [0.5, 1.2, 1.7, 2.3, 2.9, 3.5, 4.2, 5.3, 6.9] | AF[-3,3] AM[-3,3] MM[3,3] | N[121];A[2600];L[21];H[45] |  |  |  |  |  |
| 5619 | emäsylimäärä,laskimoveri |  |  | 3118 | 1613 | 37% | name+values | 13.44 | [-8, -5.5, -4.1, -3.2, -2.5, -1.8, -1.2, -0.8, -0.4] | AF[-3,3] AM[-3,3] MF[-3,3] MM[-3,3] | A[1130] |  |  |  |  |  |
| 5620 | emäsylimäärä,valtimoveri | mmol/l | mmol/l | 1740 | 766 | 74% | name+unit+values | 0 | [-1.9, 0, 0.9, 1.7, 2.4, 3.4, 4.4, 6, 8.2] | AF[3,3] AM[3,3] | N[232];A[854];L[38];H[308] |  |  |  |  |  |
| 5621 | emäsylimäärä,valtimoveri |  |  | 606 | 408 | 26% | name+values | 29.54 | [-10.5, -6.5, -4.6, -3.6, -2.8, -2.2, -1.7, -1.1, -0.6] | AF[-3,3] AM[-3,3] | A[194] |  |  |  |  |  |
| 5622 | fp-rf |  |  | 130 | 119 | 79% | name | 95.38 |  |  | A[6] | BELOW 95% |  | Reumafaktori, määritys | Fasting plasma |  |
| 5623 | fs-reumafaktori |  |  | 228 | 215 | 83% | name | 100 |  |  |  |  |  |  | Fasting serum |  |
| 5624 | fs-rf | iu/ml | iu/ml | 1088 | 966 | 21% | name+unit+values | 0 | [7, 9, 10, 12, 15, 18, 25.2, 41, 107.9] | AF[0,14] AM[,14] | A[527];H[41] |  |  | Reumafaktori, määritys | Fasting serum |  |
| 5625 | fs-rf |  |  | 3875 | 3364 | 77% | name+values | 91.02 | [6, 7, 8, 9, 9, 10, 12, 17, 29] | AF[,14] AM[,14] MF[,14] MM[,14] | A[88] | BELOW 90% |  | Reumafaktori, määritys | Fasting serum |  |
| 5626 | lymfosyyttienabsol.määrä | e9/l | e9/l | 178 | 80 | 100% | name+unit+values | 0 | [0.86, 1.1, 1.33, 1.48, 1.73, 1.93, 2.11, 2.38, 2.93] |  | N[178] |  |  |  |  |  |
| 5627 | monosyyttienabs.määrä | e9/l | e9/l | 178 | 80 | 100% | name+unit+values | 0 | [0.42, 0.48, 0.53, 0.59, 0.64, 0.69, 0.78, 0.89, 1.02] |  | N[178] |  |  |  |  |  |
| 5628 | p-inr(pikamittari) |  |  | 481 | 69 | 100% | name+values | 0.42 | [1.7, 1.9, 2.1, 2.3, 2.4, 2.6, 2.7, 3, 3.3] |  |  |  |  |  | Plasma |  |
| 5629 | p-reumafaktori | iu/ml | iu/ml | 1616 | 1459 | 29% | name+unit+values | 0 | [5, 6, 8, 10, 10.8, 12.1, 15, 22, 47.4] | AF[0,14] AM[0,14] | N[853];A[385];H[128] |  |  |  | Plasma |  |
| 5630 | p-reumafaktori |  |  | 3823 | 3355 | 69% | name | 99.48 |  | AF[0,14] AM[0,14] | N[3206];H[7] | BELOW 76% |  |  | Plasma |  |
| 5631 | p-reumafaktori,määritys | iu/ml | iu/ml | 696 | 641 | 28% | name+unit+values | 0 | [6, 10, 11, 12, 13, 14, 16, 23, 50] | AF[0,15] AM[0,15] | N[307];A[228];H[7] |  |  |  | Plasma |  |
| 5632 | p-reumafaktori,määritys |  |  | 1763 | 1613 | 72% | name | 96.65 |  | AF[0,14] AM[0,14] | N[1397];A[33] | BELOW 85% |  |  | Plasma |  |
| 5633 | p-reumafaktori,rf | iu/ml | iu/ml | 441 | 367 | 42% | name+unit+values | 0 | [10.3, 10.9, 11.6, 12.6, 14.5, 17.3, 24.7, 38.7, 85.8] | AF[0,14] AM[0,14] | H[231] |  |  |  | Plasma |  |
| 5634 | p-reumafaktori,rf |  |  | 615 | 555 | 58% | name | 100 |  | AF[0,14] AM[0,14] |  |  |  |  | Plasma |  |
| 5635 | p-rf | iu/ml | iu/ml | 18603 | 15479 | 31% | name+unit+values | 4.26 | [6, 8, 10, 11.2, 13.4, 17, 24, 43, 99] | AF[0,14] AM[0,14] MF[0,14] MM[0,14] | N[3500];A[5095];H[3276] |  | P -Reumafaktori, määritys |  | Plasma |  |
| 5636 | p-rf | u/ml | u/ml | 823 | 727 | 1% | name+unit+values | 0 | [10, 11, 13, 15, 20, 27, 42, 75, 145] | AF[,14] AM[,14] | N[42];A[513] |  | P -Reumafaktori, määritys |  | Plasma |  |
| 5637 | p-rf |  |  | 40266 | 33643 | 67% | name | 100 |  | AF[0,14] AM[0,14] MF[0,14] MM[0,14] | N[9928];A[46];H[22] | ABOVE <1%, BELOW 99% | P -Reumafaktori, määritys |  | Plasma |  |
| 5638 | pf-rf | iu/ml | iu/ml | 127 | 117 | 37% | name+unit+values | 19.69 | [0, 0, 3, 5, 7, 9, 16, 27, 57] |  | A[18] |  |  | Reumafaktori, määritys | Pleural fluid |  |
| 5639 | pf-rf |  |  | 218 | 210 | 63% | name | 100 |  |  |  | BELOW 37% |  | Reumafaktori, määritys | Pleural fluid |  |
| 5640 | raskauksienmäärä,g |  |  | 8015 | 4395 | 100% | name+values | 0.05 | [1, 1, 1, 2, 2, 2, 3, 3, 4] |  |  |  |  |  |  |  |
| 5641 | reumafaktori | iu/ml | iu/ml | 126 | 113 | 22% | name+unit+values | 0 | [11, 13, 14, 17, 21, 27, 37, 57, 104] |  | A[87] |  |  |  |  |  |
| 5642 | reumafaktori |  |  | 451 | 433 | 78% | name | 100 |  | AF[0,] AM[0,] | N[34] | BELOW 97% |  |  |  |  |
| 5643 | reumafaktori,määritys,seerumista | kiu/l | kiu/l | 148 | 140 | 52% | name+unit+values | 0 | [4, 5, 5, 6, 7, 9, 13, 20, 42] |  | A[33];H[10] |  |  |  |  |  |
| 5644 | reumafaktori,määritys,seerumista |  |  | 134 | 127 | 48% | name | 100 |  |  |  |  |  |  |  |  |
| 5645 | s-adalimumabipitoisuusmääritys | mg/l | mg/l | 126 | 74 | 100% | name+unit+values | 0 | [5.3, 7.4, 8.9, 9.8, 11.2, 12.3, 13.5, 15.1, 17.3] |  |  |  |  |  | Serum |  |
| 5646 | s-adalimumabivasta-ainemääritys |  |  | 119 | 75 | 84% | name | 100 |  |  | N[38] |  |  |  | Serum |  |
| 5647 | s-reumafaktori,määritys | kiu/l | kiu/l | 249 | 236 | 39% | name+unit+values | 0 | [4, 5, 5, 6, 7, 8, 9, 16, 41] |  | N[10];A[56] |  |  |  | Serum |  |
| 5648 | s-reumafaktori,määritys |  |  | 352 | 343 | 56% | name | 100 |  | AF[0,14] AM[0,14] | N[104] | BELOW 82% |  |  | Serum |  |
| 5649 | s-rf | iu/ml | iu/ml | 12892 | 11581 | 28% | name+unit+values | 0 | [7, 8.8, 9.6, 10.3, 11, 12, 14, 21, 52.8] | AF[0,14] AM[0,14] MF[0,14] MM[,14] | N[2060];A[1259];H[2112] |  | S -Reumafaktori, määritys |  | Serum |  |
| 5650 | s-rf | kiu/l | kiu/l | 6015 | 5299 | 13% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 12, 16, 34] | AF[,14] AM[,14] MF[,14] | N[724];A[1076];H[243] |  | S -Reumafaktori, määritys |  | Serum |  |
| 5651 | s-rf | u/ml | u/ml | 275 | 261 | 1% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 11, 15.8, 36] | AF[0,14] | N[26];A[47] |  | S -Reumafaktori, määritys |  | Serum |  |
| 5652 | s-rf |  |  | 26737 | 23619 | 58% | name | 100 |  | AF[0,14] AM[0,14] MF[0,14] MM[0,14] | N[8175];A[61] | ABOVE <1%, BELOW 95% | S -Reumafaktori, määritys |  | Serum |  |
| 5653 | synnytystenmäärä,p |  |  | 6910 | 4104 | 100% | name+values | 0.06 | [0, 0, 0, 0, 1, 1, 1, 1, 2] |  |  |  |  |  |  |  |
| 5654 | u-baktlm |  |  | 1437 | 559 | 100% | name | 100 |  |  |  |  |  | -Bakteeri, aerobinen lajimääritys | Urine |  |
| 5655 | vb-be | mmol/l | mmol/l | 181353 | 41795 | 99% | name+unit+values | 0 | [-5.1, -2.9, -1.5, -0.4, 0.5, 1.4, 2.3, 3.4, 5.2] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-3,2] MM[-3,2] | N[33676];A[48058];L[16113];LL[58];H[24022];HH[153] |  | vBE-emäsylimäärä |  | Venous blood |  |
| 5656 | vb-be |  |  | 1969 | 1417 | 1% | name | 100 |  | AF[-3,3] AM[-3,3] MM[-3,3] | N[123];A[292] |  | vBE-emäsylimäärä |  | Venous blood |  |
| 5657 | vb-emäsylimäärä | mmol/l | mmol/l | 23825 | 8817 | 99% | name+unit+values | 0 | [-4.8, -2.3, -0.8, 0.3, 1.2, 2.1, 3, 4.1, 6] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-2.5,2.5] MM[-2.5,2.5] | N[5911];A[8611];L[1169];H[2404] |  |  |  | Venous blood |  |
| 5658 | vb-emäsylimäärä |  |  | 120 | 98 | 1% | name | 100 |  | AF[-2.5,2.5] AM[-2.5,2.5] | N[29] |  |  |  | Venous blood |  |
| 5659 | zb-emäsylimäärä | mmol/l | mmol/l | 230 | 90 | 46% | name+unit+values | 0 | [0.1, 0.5, 0.9, 1.2, 1.6, 2.3, 3.2, 4.3, 6.2] |  | N[40];A[68];H[27] |  |  |  | Central blood |  |
| 5660 | zb-emäsylimäärä |  |  | 270 | 120 | 54% | name+values | 0.37 | [-5.5, -4.4, -3.6, -3, -2.6, -2.2, -1.6, -1.2, -0.6] |  | N[46];A[88];L[49] |  |  |  | Central blood |  |

