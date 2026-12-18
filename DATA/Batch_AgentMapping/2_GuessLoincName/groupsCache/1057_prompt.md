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

   If the evidence does not clearly say the code orders a bundle, write an ordinary single-test name. A panel name on a single reported result is as wrong as the reverse.
8. **Name the plainest test the code supports.** Do not add a qualifier the code does not state: no method, no `--trough` / `--post dose` challenge (the `f` prefix and a time point in the code do state one, rule 4), no narrowing of `Serum or Plasma` to `Capillary blood` or `Platelet poor plasma` unless the code says so. LOINC has both a plain and a qualified concept for most tests, and a qualifier you invented aims the search at the wrong one.

There are exceptions to the template — some names put a body site first (`Left ventricular Ejection fraction by US.2D`), some append a challenge after a double dash (`Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose`) — but if you follow the template above you will be right for the overwhelming majority of laboratory tests, which is what this data is.

# Output

Return one entry per input row, with `row_id` echoed exactly, and:

- `loinc_name_guess` — the Long Common Name you believe this code maps to, spelled as LOINC would, **including a panel name when the code orders a bundle**. Empty **only** when the code text carries no usable hint at all. A row with no unit and no values still gets a name: the missing quantity is the next step's problem, not a reason to stay silent.

Return an entry for EVERY row of the table, including rows you can say almost nothing about.

Additionally, return a short `reflection` (a few sentences to a short paragraph, markdown) covering: ideas to improve this process, gotchas and ambiguities you hit in THIS group, systematic problems in the data, and anything that would have helped you decide. Be concrete and specific to the rows you just saw; do not repeat these instructions back.

[Prompt]
Here is group 1057 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2559 | b-hkrhoi |  |  | 155 | 130 | 90% | name+values | 0 | [0.3, 0.32, 0.36, 0.38, 0.4, 0.42, 0.44, 0.46, 0.49] |  | A[65] |  |  |  | Blood |  |
| 2560 | b-kromi | ug/l | ug/l | 323 | 270 | 78% | name+unit+values | 0 | [0.7, 1, 1.3, 1.4, 1.7, 2.1, 2.6, 3.6, 5.3] |  | N[36];A[251] |  |  |  | Blood |  |
| 2561 | d.pteronys | u/ml | u/ml | 111 | 108 | 15% | name+unit+values | 0 | [0.39, 0.47, 0.56, 0.66, 0.91, 1.2, 1.7, 2.64, 5.69] |  | A[101] |  |  |  |  |  |
| 2562 | d.pteronys |  |  | 603 | 574 | 82% | name+values | 80.43 | [0.35, 0.48, 0.54, 0.82, 1.2, 1.79, 2.77, 4.21, 11.1] | AF[,0.35] AM[,0.35] | N[10];A[104] | BELOW 80% |  |  |  |  |
| 2563 | du-aldos | nmol | nmol | 1171 | 1019 | 81% | name+unit+values | 1.2 | [10.3, 16, 20, 25, 31, 37, 43, 54, 75] | AF[2.1,40] AM[,40] | N[155];A[263];H[116] |  | dU-Aldosteroni |  | 24-hour urine |  |
| 2564 | du-aldos |  |  | 197 | 179 | 14% | name+values | 50.25 | [8, 16, 20, 25, 30, 35, 49, 71, 89] | AF[,40] AM[,40] | N[21];A[29];H[13] | BELOW 23% | dU-Aldosteroni |  | 24-hour urine |  |
| 2565 | fp-kolesteroli | mmol/l | mmol/l | 22402 | 14626 | 99% | name+unit+values | 0 | [2.9, 3.3, 3.6, 3.9, 4.2, 4.5, 4.9, 5.3, 5.9] | AF[,5] AM[,5] MF[,5] MM[,5] | N[1814];A[6122];H[46] |  |  |  | Fasting plasma |  |
| 2566 | fp-kolesteroli |  |  | 324 | 222 | 1% | name | 94.14 |  | AF[,5] AM[,5] |  |  |  |  | Fasting plasma |  |
| 2567 | fp-non-hdl | mmol/l | mmol/l | 7128 | 6499 | 94% | name+unit+values | 0.01 | [1.6, 1.9, 2.1, 2.4, 2.6, 2.9, 3.2, 3.6, 4.1] | AF[,3.8] AM[,3.8] MF[,3.8] MM[,3.8] | N[5382];A[555];H[598] |  | fP-non-HDL-kolesteroli |  | Fasting plasma |  |
| 2568 | fp-non-hdl |  |  | 438 | 428 | 6% | name+values | 3.42 | [1.8, 2.1, 2.4, 2.7, 2.9, 3.1, 3.5, 3.8, 4.3] | AF[,3.8] AM[,3.8] | N[333];H[89] |  | fP-non-HDL-kolesteroli |  | Fasting plasma |  |
| 2569 | fs-non-hdl | % | % | 563 | 547 | 28% | name+unit+values | 0 | [22, 26, 28, 30, 33, 35, 38, 41, 46] |  | N[563] |  | fS-non-HDL-kolesteroli |  | Fasting serum |  |
| 2570 | fs-non-hdl | mmol/l | mmol/l | 1032 | 975 | 50% | name+unit+values | 0 | [2, 2.4, 2.7, 3, 3.2, 3.5, 3.8, 4.1, 4.6] | AF[,3.8] AM[,3.8] | N[579];A[40];H[97] |  | fS-non-HDL-kolesteroli |  | Fasting serum |  |
| 2571 | fs-non-hdl |  |  | 450 | 444 | 22% | name | 96.22 |  |  | N[14] |  | fS-non-HDL-kolesteroli |  | Fasting serum |  |
| 2572 | fs-non-hdl-kolesteroli | mmol/l | mmol/l | 432 | 383 | 77% | name+unit+values | 0 | [2.3, 2.6, 2.9, 3.1, 3.4, 3.7, 3.9, 4.4, 4.9] |  |  |  |  |  | Fasting serum |  |
| 2573 | fs-non-hdl-kolesteroli |  |  | 132 | 125 | 23% | name | 100 |  |  |  |  |  |  | Fasting serum |  |
| 2574 | ikäryhmä | mmol/l | mmol/l | 154 | 52 | 40% | name+unit | 0 |  |  | H[40] |  |  |  |  |  |
| 2575 | kolesteroli | mmol/l | mmol/l | 28078 | 21007 | 99% | name+unit+values | 0 | [3, 3.4, 3.7, 4, 4.3, 4.6, 5, 5.4, 5.9] | AF[,5] AM[,5] | N[8695];A[2564];H[3591] |  |  |  |  |  |
| 2576 | kolesteroli |  |  | 205 | 199 | 1% | name | 96.59 |  |  |  |  |  |  |  |  |
| 2577 | metadoni |  |  | 104 | 53 | 100% | name | 100 |  |  |  | NEG 73% |  |  |  |  |
| 2578 | non-hdl-kolesteroli | mmol/l | mmol/l | 4043 | 3496 | 91% | name+unit+values | 0 | [2, 2.3, 2.6, 2.9, 3.2, 3.5, 3.7, 4.1, 4.6] |  | N[49];A[8] |  |  |  |  |  |
| 2579 | non-hdl-kolesteroli |  |  | 402 | 378 | 9% | name | 100 |  |  |  |  |  |  |  |  |
| 2580 | p-asetoni | mmol/l | mmol/l | 172 | 127 | 36% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1.1, 1.7, 3.4] |  | A[49] |  |  | Asetoni | Plasma |  |
| 2581 | p-asetoni |  |  | 308 | 255 | 64% | name | 100 |  |  |  | BELOW 10% |  | Asetoni | Plasma |  |
| 2582 | p-clhoi | mmol/l | mmol/l | 161 | 125 | 100% | name+unit+values | 0 | [97, 99, 101, 102, 103, 105, 106, 107, 108] |  | A[17] |  |  |  | Plasma |  |
| 2583 | p-etanoli | promille | promille | 213 | 158 | 49% | name+unit+values | 0 | [0.23, 0.91, 1.6, 2, 2.3, 2.7, 2.9, 3.4, 3.8] |  | A[37] |  |  |  | Plasma |  |
| 2584 | p-etanoli |  |  | 209 | 186 | 48% | name | 100 |  |  | A[17] | BELOW 78% |  |  | Plasma |  |
| 2585 | p-etoh | mmol/l | mmol/l | 1073 | 821 | 10% | name+unit+values | 25.82 | [18.8, 31, 39.7, 47.3, 52, 58.4, 65, 74.8, 88.7] |  | A[153] |  | P -Etanoli |  | Plasma |  |
| 2586 | p-etoh | promille | promille | 4635 | 2768 | 45% | name+unit+values | 0.45 | [0, 0, 0, 0.63, 1.57, 2.1, 2.6, 3, 3.7] |  | N[559];A[651];H[105] |  | P -Etanoli |  | Plasma |  |
| 2587 | p-etoh | promillea | promillea | 196 | 152 | 2% | name+unit+values | 0 | [1, 1.4, 1.8, 2.1, 2.4, 2.6, 3, 3.5, 4] |  |  |  | P -Etanoli |  | Plasma |  |
| 2588 | p-etoh |  |  | 4309 | 3508 | 42% | name | 99.61 |  | AM[,0.11] | N[477];A[97];H[97] | BELOW 87% | P -Etanoli |  | Plasma |  |
| 2589 | p-ipro | mmol/l | mmol/l | 297 | 228 | 49% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | A[22] |  |  | Isopropanoli | Plasma |  |
| 2590 | p-ipro |  |  | 309 | 250 | 51% | name | 100 |  |  |  | BELOW 2% |  | Isopropanoli | Plasma |  |
| 2591 | p-khoi |  |  | 242 | 195 | 84% | name+values | 0 | [3.4, 3.6, 3.7, 3.9, 4, 4.1, 4.3, 4.5, 4.7] |  | A[28] |  |  |  | Plasma |  |
| 2592 | p-kolesteroli-ldl | mmol/l | mmol/l | 136 | 102 | 100% | name+unit+values | 0 | [1.3, 1.6, 1.7, 2, 2.2, 2.4, 2.8, 3.2, 3.8] | AF[,3] AM[,3] | N[99];A[37] |  |  |  | Plasma |  |
| 2593 | p-meoh | mmol/l | mmol/l | 332 | 256 | 49% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[20] |  | P -Metanoli |  | Plasma |  |
| 2594 | p-meoh |  |  | 347 | 281 | 51% | name | 100 |  |  |  | BELOW 12% | P -Metanoli |  | Plasma |  |
| 2595 | p-nahoi | mmol/l | mmol/l | 289 | 235 | 100% | name+unit+values | 0 | [132, 134, 135, 137, 139, 140, 141, 142, 144] |  | A[121] |  |  |  | Plasma |  |
| 2596 | p-non-hdl | mmol/l | mmol/l | 24011 | 21442 | 98% | name+unit+values | 0 | [1.7, 1.9, 2.2, 2.5, 2.7, 3, 3.3, 3.7, 4.2] | AF[,3.8] AM[,3.8] MF[,3.8] MM[,3.8] | N[18442];A[703];H[3602] |  | P -non-HDL-kolesteroli |  | Plasma |  |
| 2597 | p-non-hdl |  |  | 393 | 380 | 2% | name | 100 |  |  |  |  | P -non-HDL-kolesteroli |  | Plasma |  |
| 2598 | p-proh |  |  | 243 | 186 | 100% | name | 100 |  |  |  |  |  | Propanoli | Plasma |  |
| 2599 | p-tnt-hoi |  |  | 157 | 93 | 89% | name | 94.27 |  |  |  | BELOW 92% |  |  | Plasma |  |
| 2600 | p-tnthoi |  |  | 202 | 174 | 95% | name | 100 |  |  |  | NEG 50%, BELOW 45% |  |  | Plasma |  |
| 2601 | pf-kol | mmol/l | mmol/l | 674 | 545 | 63% | name+unit+values | 0 | [0.67, 0.95, 1.1, 1.3, 1.5, 1.8, 2, 2.3, 2.8] |  | H[22] |  | Pf-Kolesteroli |  | Pleural fluid |  |
| 2602 | pf-kol |  |  | 390 | 349 | 37% | name | 98.46 |  |  |  | BELOW 2% | Pf-Kolesteroli |  | Pleural fluid |  |
| 2603 | s-aldos-p | pmol/l | pmol/l | 824 | 707 | 71% | name+unit+values | 0 | [78, 113, 152, 192, 235, 291, 365, 472, 643] | AF[,520] AM[,520] | N[7];A[126];H[14] |  | S -Aldosteroni, pysty |  | Serum | Upright (standing) |
| 2604 | s-aldos-p |  |  | 329 | 271 | 29% | name+values | 21.88 | [81, 123, 173, 225, 283, 335, 403, 554, 806] | AF[,520] AM[,520] | A[30];H[23] | BELOW 21% | S -Aldosteroni, pysty |  | Serum | Upright (standing) |
| 2605 | s-aldosteroni | pmol/l | pmol/l | 153 | 137 | 69% | name+unit+values | 0 | [95, 134, 172, 208, 250, 288, 376, 464, 602] | AF[0,520] AM[,520] | N[30];A[12] |  |  |  | Serum |  |
| 2606 | s-asetoni |  |  | 429 | 302 | 90% | name | 100 |  |  | N[138] | BELOW 98% | S -Asetoni |  | Serum |  |
| 2607 | s-e1 | pmol/l | pmol/l | 125 | 111 | 80% | name+unit+values | 0 | [70, 112, 137, 181, 225, 281, 351, 433, 625] |  | N[17];A[14] |  | S -Estroni |  | Serum |  |
| 2608 | s-hdl-kolesteroli | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.9, 2.1] | AF[1.2,] AM[1,] | N[225];L[42] |  |  |  | Serum |  |
| 2609 | s-kol | mmol/l | mmol/l | 54860 | 42194 | 99% | name+unit+values | 0 | [3.5, 3.9, 4.2, 4.5, 4.8, 5, 5.3, 5.7, 6.1] | AF[,5] AM[,5] | N[31049];A[341];H[22247] |  | S -Kolesteroli |  | Serum |  |
| 2610 | s-kol |  |  | 460 | 400 | 1% | name | 91.52 |  | AF[0,5] AM[0,5] | H[40] |  | S -Kolesteroli |  | Serum |  |
| 2611 | s-kolesterolitasapaino |  |  | 267 | 245 | 100% | name+values | 0 | [50, 60, 65, 70, 76, 80, 83, 87, 92] |  |  |  |  |  | Serum |  |
| 2612 | s-ldl-kolesteroli | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [1.9, 2.1, 2.4, 2.6, 2.8, 3, 3.2, 3.5, 3.8] | AF[,3] AM[,3] | N[159];H[108] |  |  |  | Serum |  |
| 2613 | s-metad | mg/l | mg/l | 215 | 82 | 69% | name+unit+values | 0 | [0.13, 0.16, 0.18, 0.21, 0.25, 0.28, 0.32, 0.37, 0.46] |  | N[29] |  | S -Metadoni |  | Serum |  |
| 2614 | s-ngkokonaiskolesteroli | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [3.8, 4.1, 4.5, 4.7, 4.9, 5.2, 5.4, 5.7, 6.3] | AF[,5] AM[,5] | N[147];H[120] |  |  |  | Serum |  |
| 2615 | s-nproh |  |  | 420 | 281 | 100% | name | 100 |  |  | N[152] |  |  | Propanoli-N | Serum |  |
| 2616 | s-prog | nmol/l | nmol/l | 4601 | 3131 | 91% | name+unit+values | 0 | [1.4, 8.1, 20.3, 27.7, 35, 41.3, 49.7, 61.4, 82.8] |  | N[861];A[35] |  | S -Progesteroni |  | Serum |  |
| 2617 | s-prog |  |  | 431 | 378 | 9% | name+values | 65.43 | [0.5, 1.6, 4.1, 12.9, 23.9, 29.6, 35.9, 45, 52.9] |  | N[18];A[7] | ABOVE 2%, BELOW 35% | S -Progesteroni |  | Serum |  |
| 2618 | s-rnapol3 |  |  | 261 | 248 | 91% | name | 100 |  | AF[,7] |  |  |  |  | Serum |  |
| 2619 | s-testo-v | pmol/l | pmol/l | 1396 | 1083 | 75% | name+unit+values | 0 | [12, 20.1, 25.3, 29.5, 34.3, 41.8, 56.2, 121, 214] | AF[2.9,11.8] AM[24.3,104] | N[93];A[253];L[91];H[74] |  | S -Testosteroni, vapaa |  | Serum | Free or unconjugated |
| 2620 | s-testo-v |  |  | 449 | 253 | 24% | name+values | 62.81 | [15.3, 20.8, 27, 41.6, 82, 104, 145, 175, 244] | AM[135,360] | N[42];A[86] | BELOW 2% | S -Testosteroni, vapaa |  | Serum | Free or unconjugated |
| 2621 | s-testosteroni,herkkä | nmol/l | nmol/l | 166 | 158 | 90% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.8, 1, 1.1, 1.3, 1.6, 10.8] | AM[10,38] | N[153] |  |  |  | Serum |  |
| 2622 | s-testosteroni,vapaa,laskettu | pmol/l | pmol/l | 3508 | 2575 | 97% | name+unit+values | 0 | [127, 162, 184, 205, 225, 245, 271, 300, 361] | AF[9,30] AM[220,800] | N[1931];A[165];L[1265];H[19] |  |  |  | Serum |  |
| 2623 | s-testosteroni,vapaa,laskettu |  |  | 119 | 99 | 3% | name | 74.79 |  |  | N[43];A[7] | ABOVE 31%, BELOW 10% |  |  | Serum |  |
| 2624 | s-testosteronivapaalaskettu | pmol/l | pmol/l | 102 | 77 | 100% | name+unit+values | 0 | [45, 132, 155, 185, 208, 231, 255, 284, 340] | AF[9,30] AM[155,800] | N[81];A[21] |  |  |  | Serum |  |
| 2625 | s-testosterooni,vapaa,lask. | pmol/l | pmol/l | 209 | 143 | 100% | name+unit+values | 0 | [107, 141, 162, 181, 195, 215, 234, 276, 330] |  | N[153] |  |  |  | Serum |  |
| 2626 | s-testostervapaalaske | pmol/l | pmol/l | 208 | 138 | 100% | name+unit+values | 0 | [128, 155, 182, 203, 226, 254, 281, 329, 431] | AF[9,30] AM[220,800] | N[112] |  |  |  | Serum |  |
| 2627 | s-vldl-kolesteroli | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.32, 0.39, 0.46, 0.52, 0.56, 0.62, 0.68, 0.76, 0.93] | AF[0.1,1.7] AM[0.1,1.7] | N[267] |  |  |  | Serum |  |
| 2628 | testosteroni | nmol/l | nmol/l | 249 | 156 | 86% | name+unit+values | 0 | [7.9, 10.2, 12, 13.5, 15.2, 17.2, 19.4, 22.5, 29.1] | AF[0.4,2] AM[10,38] | N[200];A[49] |  |  |  |  |  |
| 2629 | testosteroni,herkkä | nmol/l | nmol/l | 128 | 99 | 100% | name+unit+values | 0 | [2.7, 7.6, 9.5, 10.8, 12.2, 14, 17.2, 21.9, 24.9] | AM[10,38] | N[88];L[32] |  |  |  |  |  |
| 2630 | testosteroni,vapaalaskettu | pmol/l | pmol/l | 586 | 339 | 85% | name+unit+values | 0 | [112, 153, 180, 205, 229, 259, 292, 351, 449] | AF[9,30] AM[155,800] | N[387];A[175] |  |  |  |  |  |
| 2631 | testosteroni,vapaalaskettu |  |  | 103 | 69 | 15% | name | 100 |  |  | N[90] |  |  |  |  |  |
| 2632 | tramadoli |  |  | 191 | 66 | 100% | name | 100 |  |  |  | NEG 91% |  |  |  |  |
| 2633 | u-cr | umol/l | umol/l | 221 | 137 | 39% | name+unit+values | 1.36 | [0.01, 0.01, 0.01, 0.02, 0.02, 0.03, 0.05, 0.06, 0.1] | AM[0,0.01] | N[42];A[15];H[39] |  | U -Kromi |  | Urine |  |
| 2634 | u-cr |  |  | 304 | 224 | 53% | name | 95.72 |  |  | N[51] | BELOW 36% | U -Kromi |  | Urine |  |
| 2635 | u-pyr |  |  | 110 | 65 | 91% | name | 100 |  |  | N[18] | BELOW 55% | U -Pyrenoli (1) |  | Urine |  |

