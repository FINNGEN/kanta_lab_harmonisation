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
Here is group 97 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4376 | b-baktvi-aerobi |  |  | 15163 | 7043 | 100% | name | 100 |  |  | N[2945] | POS 7%, NEG 93% |  |  | Blood |  |
| 4377 | b-baktvi-anaerobi |  |  | 15319 | 7086 | 100% | name | 100 |  |  | N[2964] | POS 7%, NEG 92% |  |  | Blood |  |
| 4378 | b-retikulos.hb-ekvivalentti | pg | pg | 1858 | 642 | 95% | name+unit+values | 0 | [27, 30, 31, 32, 33, 34, 35, 36, 37] | AM[28,35] | A[619] |  |  |  | Blood |  |
| 4379 | b-retikulosyytit,tuotantoindeksi | osuus | osuus | 617 | 393 | 78% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.8, 0.9, 1, 1.2, 1.4, 1.8] |  |  |  |  |  | Blood |  |
| 4380 | b-retikulosyyttientuotantoindeksi | osuus | osuus | 526 | 340 | 72% | name+unit+values | 0 | [0.4, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.4, 2.4] |  |  |  |  |  | Blood |  |
| 4381 | c6-indeksi |  |  | 1795 | 1205 | 100% | name+values | 1.62 | [0.19, 0.33, 0.49, 0.82, 1.63, 3.4, 6.12, 7.96, 9.34] | AF[,1.09] AM[,1.09] | N[7];A[982] | ABOVE <1% |  |  |  |  |
| 4382 | cefalexin |  |  | 931 | 326 | 100% | name | 100 |  |  | N[931] |  |  |  |  |  |
| 4383 | ckd-epi-yhtälö | ml/min/173m2 | ml/min/173m2 | 12952 | 2200 | 100% | name+unit+values | 0 | [38, 50, 59, 66, 72, 79, 85, 91, 99] | AF[59,] AM[59,] | N[134];A[4541] |  |  |  |  |  |
| 4384 | e-retikulosyyttienkeskimääräinenhemoglobiininmäärä | pg | pg | 756 | 507 | 98% | name+unit+values | 0 | [27, 30, 32, 33, 34, 34, 35, 36, 37] |  | A[243] |  |  |  | Erythrocyte |  |
| 4385 | fibrosis-4-indeksi |  |  | 4511 | 3678 | 100% | name+values | 1.31 | [0.74, 0.93, 1.08, 1.23, 1.4, 1.57, 1.79, 2.07, 2.55] |  | N[225] |  |  |  |  |  |
| 4386 | fibrosis-4indeksi |  |  | 1024 | 896 | 100% | name+values | 22.56 | [0.54, 0.72, 0.85, 0.99, 1.17, 1.35, 1.6, 1.87, 2.53] |  | N[481];A[66] |  |  |  |  |  |
| 4387 | fras,oksidatiivinenstressi |  |  | 508 | 407 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 4388 | fs-pp | pmol/l | pmol/l | 1224 | 500 | 77% | name+unit+values | 0.33 | [17.2, 24.5, 31.7, 40, 49.1, 64.8, 80.4, 112, 161] | AF[,100] AM[,100] | N[265];A[192];H[91] |  | fS-Haimaperäinen peptidi |  | Fasting serum |  |
| 4389 | hemolyysi-indeksi |  |  | 1432 | 872 | 100% | name+values | 0.98 | [0, 0.02, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.1] |  | N[1432] |  |  |  |  |  |
| 4390 | kefaleks |  |  | 601 | 291 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 4391 | kefuksoks |  |  | 600 | 290 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 4392 | kemiachem8 |  |  | 899 | 725 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 4393 | kiirelisä |  |  | 3981 | 3370 | 100% | name | 100 |  |  | N[28] |  |  |  |  |  |
| 4394 | koira,hils |  |  | 596 | 565 | 78% | name+values | 78.86 | [0.39, 0.55, 0.82, 1.2, 2.2, 3, 4.5, 7.5, 16] | AF[,0.35] AM[,0.35] | A[120] | BELOW 79% |  |  |  |  |
| 4395 | linkkiweblabiin |  |  | 35766 | 19363 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 4396 | lipemia-indeksi |  |  | 1100 | 797 | 100% | name+values | 1 | [-0.04, -0.02, 0, 0.02, 0.04, 0.06, 0.08, 0.12, 0.17] |  | N[1100] |  |  |  |  |  |
| 4397 | np-päivinf |  |  | 1290 | 1025 | 100% | name | 100 |  |  | A[207] |  |  |  |  |  |
| 4398 | p-c3 | g/l | g/l | 15252 | 8809 | 95% | name+unit+values | 0.05 | [0.75, 0.87, 0.95, 1.03, 1.1, 1.18, 1.26, 1.36, 1.5] | AF[0.71,1.41] AM[0.71,1.41] MF[0.71,1.41] MM[0.71,1.41] | N[1418];A[2814];L[327];H[357] |  | P -Komplementti C3 |  | Plasma |  |
| 4399 | p-c3 |  |  | 757 | 655 | 5% | name+values | 9.51 | [0.8, 0.89, 0.96, 1.02, 1.1, 1.15, 1.23, 1.33, 1.48] | AF[0.71,1.41] AM[0.71,1.41] | N[6];A[121];L[7];H[16] |  | P -Komplementti C3 |  | Plasma |  |
| 4400 | p-c4 | g/l | g/l | 14858 | 8584 | 94% | name+unit+values | 0.23 | [0.1, 0.13, 0.16, 0.18, 0.2, 0.22, 0.24, 0.27, 0.31] | AF[0.12,0.34] AM[0.12,0.34] MF[0.12,0.34] MM[0.12,0.34] | N[1626];A[2235];L[375];H[105] |  | P -Komplementti C4 |  | Plasma |  |
| 4401 | p-c4 |  |  | 983 | 726 | 6% | name+values | 33.57 | [0.1, 0.14, 0.17, 0.19, 0.2, 0.23, 0.25, 0.28, 0.32] | AF[0.12,0.34] AM[0.12,0.34] | N[9];A[291];L[76];H[12] | BELOW 26% | P -Komplementti C4 |  | Plasma |  |
| 4402 | p-kopept | pmol/l | pmol/l | 951 | 747 | 82% | name+unit+values | 0 | [1.99, 2.6, 3.2, 3.87, 4.9, 7.04, 10.5, 16, 33.2] | AF[0.8,28.2] AM[0.8,28.2] | N[148];A[32];H[29] |  | P -Kopeptiini |  | Plasma |  |
| 4403 | p-zn | umol/l | umol/l | 4140 | 2587 | 93% | name+unit+values | 0.19 | [8.6, 9.6, 10.3, 11, 11.7, 12.1, 13, 14, 15.8] | AF[9,22] AM[12,26] | N[1306];A[718];L[167];H[66] |  | P -Sinkki |  | Plasma |  |
| 4404 | pt-fibrosis-4indeksi | 1 | 1 | 1084 | 941 | 90% | name+unit+values | 0 | [0.65, 0.8, 0.96, 1.1, 1.25, 1.41, 1.62, 1.94, 2.52] | AF[,2.67] AM[,2.67] | N[201];A[220];H[11] |  |  |  | Patient |  |
| 4405 | pt-obd-his |  |  | 877 | 877 | 100% | name | 100 |  |  | N[316];A[7];AA[60] |  |  |  | Patient |  |
| 4406 | retikulosyytit,indeksi | osuus | osuus | 680 | 343 | 65% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.7, 0.9, 1, 1.1, 1.3, 1.7] |  | N[40] |  |  |  |  |  |
| 4407 | retikulosyytit,tuotantoindeksi | osuus | osuus | 1676 | 816 | 70% | name+unit+values | 0 | [0.4, 0.6, 0.7, 0.8, 1, 1.1, 1.3, 1.7, 2.4] |  | N[39] |  |  |  |  |  |
| 4408 | retikulosyytit,tuotantoindeksi |  |  | 735 | 435 | 30% | name | 100 |  |  | N[10] |  |  |  |  |  |
| 4409 | retikulosyyttienkeskimääräine | pg | pg | 1374 | 691 | 96% | name+unit+values | 0 | [28, 30, 32, 33, 34, 34, 35, 36, 38] | AM[32,39] | N[936];A[48];L[330] |  |  |  |  |  |
| 4410 | retikulosyyttienkeskimääräinenhemoglobiininmäärä | pg | pg | 1706 | 1050 | 97% | name+unit+values | 0 | [26, 29, 31, 32, 33, 34, 35, 36, 37] | AF[32,39] AM[32,39] | N[495];A[332];L[253];H[30] |  |  |  |  |  |
| 4411 | s-aripi | nmol/l | nmol/l | 778 | 381 | 69% | name+unit+values | 0.13 | [195, 272.1, 341, 403, 481, 562, 636, 771, 1010] | AF[340,1100] | N[70];A[158];L[26];H[47] |  | S -Aripipratsoli |  | Serum |  |
| 4412 | s-c-pept | nmol/l | nmol/l | 1585 | 1171 | 84% | name+unit+values | 0 | [0.25, 0.44, 0.63, 0.79, 0.94, 1.13, 1.38, 1.73, 2.34] | AF[0.25,0.7] AM[0.25,0.7] | N[34];A[62] |  | S -C-peptidi |  | Serum |  |
| 4413 | s-c3 | g/l | g/l | 11698 | 7171 | 97% | name+unit+values | 0 | [0.78, 0.91, 0.99, 1.06, 1.14, 1.22, 1.31, 1.41, 1.57] | AF[0.71,1.41] AM[0.71,1.41] MF[0.5,1.5] MM[0.5,1.5] | N[4199];A[1240];L[404];H[1252] |  | S -Komplementti C3 |  | Serum |  |
| 4414 | s-c4 | g/l | g/l | 11512 | 7027 | 96% | name+unit+values | 0 | [0.11, 0.14, 0.17, 0.2, 0.22, 0.25, 0.27, 0.3, 0.35] | AF[0.12,0.34] AM[0.12,0.34] MF[0.12,0.42] MM[0.12,0.42] | N[4404];A[994];L[737];H[687] |  | S -Komplementti C4 |  | Serum |  |
| 4415 | s-c4 |  |  | 527 | 369 | 4% | name+values | 58.44 | [0.11, 0.15, 0.18, 0.2, 0.22, 0.24, 0.26, 0.27, 0.31] | AF[0.12,0.34] AM[0.12,0.34] | N[16];A[117];L[67] | BELOW 25% | S -Komplementti C4 |  | Serum |  |
| 4416 | s-igakeli |  |  | 45286 | 37030 | 100% | name | 100 |  | AF[0.07,] AM[0.07,] MF[0.07,] MM[0.07,] | N[11440];A[49] | ABOVE 21%, BELOW <1% |  |  | Serum |  |
| 4417 | s-ipro |  |  | 686 | 530 | 93% | name | 100 |  |  | N[156] | NEG 21%, BELOW 77% | S -Isopropanoli |  | Serum |  |
| 4418 | s-kemkäs |  |  | 696 | 171 | 100% | name | 100 |  |  | N[87] |  |  |  | Serum |  |
| 4419 | s-m-komponentti-2 |  |  | 776 | 403 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 4420 | s-risper |  |  | 841 | 362 | 65% | name+values | 84.9 | [3.9, 5.4, 7.6, 10.2, 11.7, 16.3, 20.5, 30.7, 56.1] |  | N[83] | BELOW 50% | S -Risperidoni |  | Serum |  |
| 4421 | s-vorikon | mg/l | mg/l | 508 | 109 | 88% | name+unit+values | 0.59 | [0.6, 0.9, 1.3, 1.7, 2.1, 2.6, 3.3, 4.2, 5.5] |  | N[93];A[145];L[70];H[13] |  | S -Vorikonatsoli |  | Serum |  |
| 4422 | s-zn | umol/l | umol/l | 586 | 461 | 84% | name+unit+values | 0 | [10, 10.6, 11, 11.9, 12, 13, 13, 14, 15] | AF[9,18] AM[9,18] | N[29];A[43] |  |  | Sinkki | Serum |  |
| 4423 | sprkiirlis |  |  | 1318 | 714 | 100% | name | 100 |  |  | N[658] |  |  |  |  |  |
| 4424 | u-kivi |  |  | 1999 | 1739 | 97% | name | 100 |  |  | N[280];A[6] |  | U -Kivianalyysi |  | Urine |  |
| 4425 | u-ni | umol/l | umol/l | 785 | 359 | 60% | name+unit+values | 0.89 | [0.01, 0.01, 0.02, 0.02, 0.02, 0.03, 0.03, 0.04, 0.06] | AF[,0.05] AM[,0.05] | N[132];H[51] |  | U -Nikkeli |  | Urine |  |
| 4426 | u-trisy-o |  |  | 4459 | 2259 | 100% | name | 100 |  |  | N[1044];A[57] | POS 6%, NEG 89% |  | Trisykliset antidepressantit (kval) | Urine | Qualitative test (also semi-quantitative) |

