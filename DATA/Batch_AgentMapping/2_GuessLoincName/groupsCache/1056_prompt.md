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
Here is group 1056 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2494 | b-fv-d | form | form | 139 | 136 | 2% | name+unit | 100 |  |  |  |  | B -Hyytymistekijä V geeni, DNA-tutkimus |  | Blood | DNA test |
| 2495 | b-fv-d |  |  | 8543 | 7685 | 98% | name | 100 |  |  | N[1925];A[13] | NEG <1% | B -Hyytymistekijä V geeni, DNA-tutkimus |  | Blood | DNA test |
| 2496 | b-hyytymistekijävgeeni,dna-tutkimus |  |  | 227 | 199 | 100% | name | 100 |  |  | N[12] |  |  |  | Blood |  |
| 2497 | d-dimer | mg/l | mg/l | 466 | 294 | 74% | name+unit+values | 0.21 | [0.16, 0.21, 0.27, 0.34, 0.42, 0.51, 0.65, 0.97, 1.6] | AF[0,0.5] AM[0,0.5] | N[266];A[161] |  |  |  |  |  |
| 2498 | d-dimer |  |  | 165 | 140 | 26% | name | 100 |  | AF[0,0.5] AM[0,0.5] | N[27];A[6] | ABOVE 4%, BELOW 12% |  |  |  |  |
| 2499 | ekgvieri |  |  | 429 | 346 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 2500 | gluk-vieri |  |  | 310 | 195 | 100% | name+values | 0 | [5.1, 5.4, 5.8, 6.2, 6.7, 7.1, 8, 9, 11.3] | AF[3.5,5.5] | N[72];H[238] |  |  |  |  |  |
| 2501 | glukvieri | mmol/l | mmol/l | 823 | 431 | 77% | name+unit+values | 0 | [5.3, 5.7, 6.1, 6.4, 6.9, 7.6, 8.6, 10.2, 12.3] |  |  |  |  |  |  |  |
| 2502 | glukvieri |  |  | 251 | 224 | 23% | name+values | 1.59 | [5.2, 5.5, 5.8, 6, 6.3, 6.8, 7.3, 8.6, 10.5] | AF[4,6] AM[4,6] | N[19];H[25] |  |  |  |  |  |
| 2503 | hba1c-vieri | mmol/mol | mmol/mol | 111 | 65 | 100% | name+unit+values | 0 | [38, 41, 43, 48, 51, 54, 59, 64, 77] | AF[20,42] AM[20,42] | N[31];H[80] |  |  |  |  |  |
| 2504 | hba1cvieri | % | % | 243 | 126 | 19% | name+unit+values | 0 | [5.6, 5.8, 6.1, 6.3, 6.6, 6.9, 7.4, 7.8, 8.3] |  |  |  |  |  |  |  |
| 2505 | hba1cvieri | mmol/mol | mmol/mol | 593 | 293 | 46% | name+unit+values | 0 | [38, 42, 44, 47, 50, 54, 59, 64, 72] |  |  |  |  |  |  |  |
| 2506 | hba1cvieri |  |  | 467 | 213 | 36% | name | 96.79 |  |  |  |  |  |  |  |  |
| 2507 | hoitajiencrp | mg/l | mg/l | 394 | 318 | 49% | name+unit+values | 0.76 | [5, 6, 8, 12, 17, 27, 43, 69, 103] |  | A[258] |  |  |  |  |  |
| 2508 | hoitajiencrp |  |  | 410 | 347 | 51% | name+values | 67.32 | [1.3, 2.5, 3.6, 5.2, 7, 12, 25, 55, 92] |  |  | ABOVE 3%, BELOW 63% |  |  |  |  |
| 2509 | hoitajienglukoosi |  |  | 173 | 153 | 100% | name+values | 0.58 | [5.3, 5.8, 6.2, 6.4, 6.9, 7.7, 8.6, 9.9, 12.8] |  |  |  |  |  |  |  |
| 2510 | hoitajienhemoglobiini-a1c | mmol/mol | mmol/mol | 124 | 116 | 17% | name+unit+values | 0.81 | [47, 51, 53, 56, 62, 66, 69, 77, 87] |  |  |  |  |  |  |  |
| 2511 | hoitajienhemoglobiini-a1c |  |  | 605 | 320 | 83% | name+values | 0 | [46, 50, 53, 56, 58, 61, 65, 70, 78] |  |  |  |  |  |  |  |
| 2512 | hoitajienhemoglobiinitutkimus |  |  | 137 | 117 | 100% | name+values | 0 | [93, 108, 118, 124, 130, 136, 140, 146, 154] |  |  |  |  |  |  |  |
| 2513 | hoitajienu-eryt-o,kemseul |  |  | 230 | 195 | 100% | name | 100 |  |  | A[103] | POS 45%, NEG 55% |  |  |  |  |
| 2514 | hoitajienu-gluk-o,kemseul |  |  | 234 | 197 | 100% | name | 100 |  |  | A[21] | POS 9%, NEG 91% |  |  |  |  |
| 2515 | hoitajienu-kemseul |  |  | 188 | 161 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 2516 | hoitajienu-keto-o,kemseul |  |  | 232 | 195 | 100% | name | 100 |  |  | A[25] | POS 11%, NEG 89% |  |  |  |  |
| 2517 | hoitajienu-leuk-o,kemseul |  |  | 232 | 196 | 100% | name | 100 |  |  | A[95] | POS 41%, NEG 59% |  |  |  |  |
| 2518 | hoitajienu-nitr-o,kemseul |  |  | 234 | 197 | 100% | name | 100 |  |  | A[24] | POS 10%, NEG 90% |  |  |  |  |
| 2519 | hoitajienu-ph,kemseul |  |  | 220 | 187 | 100% | name+values | 0 | [5.5, 5.5, 5.5, 6, 6, 6, 6.5, 7, 7] |  |  |  |  |  |  |  |
| 2520 | hoitajienu-prot(kval) |  |  | 229 | 193 | 100% | name | 100 |  |  | A[89] | POS 39%, NEG 61% |  |  |  |  |
| 2521 | hoitajienu-suhti,kemseul |  |  | 219 | 185 | 100% | name+values | 3.65 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.025, 1.025] |  |  |  |  |  |  |  |
| 2522 | hyytymistekijävgeeni,dna-tutkimus |  |  | 183 | 146 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 2523 | multistix-vieri,alb |  |  | 136 | 98 | 100% | name | 100 |  |  |  | POS 37%, NEG 63% |  |  |  |  |
| 2524 | multistix-vieri,eryt |  |  | 137 | 98 | 100% | name | 100 |  |  |  | POS 48%, NEG 52% |  |  |  |  |
| 2525 | multistix-vieri,gluk |  |  | 136 | 98 | 100% | name | 100 |  |  |  | POS 15%, NEG 85% |  |  |  |  |
| 2526 | multistix-vieri,keto |  |  | 136 | 98 | 100% | name | 100 |  |  |  | POS 10%, NEG 90% |  |  |  |  |
| 2527 | multistix-vieri,leuk |  |  | 137 | 98 | 100% | name | 100 |  |  |  | POS 39%, NEG 61% |  |  |  |  |
| 2528 | multistix-vieri,nitr |  |  | 137 | 98 | 100% | name | 100 |  |  |  | POS 13%, NEG 87% |  |  |  |  |
| 2529 | multistix-vieri,ph |  |  | 134 | 97 | 100% | name+values | 1.49 | [5, 5, 5, 6, 6, 6, 6, 6.5, 7] |  |  |  |  |  |  |  |
| 2530 | p-fv | % | % | 7244 | 3039 | 96% | name+unit+values | 0.04 | [44, 59, 70, 80, 90, 100, 111, 123, 140] | AF[65,140] AM[65,140] MF[65,140] MM[65,140] | N[1716];A[1556];L[886];H[275] |  | P -Hyytymistekijä V |  | Plasma |  |
| 2531 | p-fv |  |  | 266 | 235 | 4% | name+values | 40.98 | [69, 81, 89, 96, 101, 105, 112, 120, 134] | AF[79,139] AM[70,140] | N[14];A[46];L[7] | BELOW 5% | P -Hyytymistekijä V |  | Plasma |  |
| 2532 | p-fvii | % | % | 1891 | 1605 | 90% | name+unit+values | 0.16 | [48, 69, 86, 96, 104, 113, 123, 135, 151] | AF[76,170] AM[76,170] | N[379];A[300];L[157];H[29] |  | P -Hyytymistekijä VII |  | Plasma |  |
| 2533 | p-fvii |  |  | 200 | 182 | 10% | name+values | 26.5 | [67, 82, 91, 98, 107, 114, 125, 138, 162] | AF[78,155] | N[8];A[21] |  | P -Hyytymistekijä VII |  | Plasma |  |
| 2534 | p-fviiire | % | % | 267 | 41 | 75% | name+unit | 0.75 |  |  |  |  | P-Hyytymistekijä VIII, rekombinantti |  | Plasma |  |
| 2535 | p-fxi | % | % | 403 | 298 | 30% | name+unit+values | 0 | [49, 64, 75, 82, 90, 97, 105, 116, 141] | AF[60,120] | N[84];A[84];L[23];H[32] |  | P -Hyytymistekijä XI |  | Plasma |  |
| 2536 | p-fxi |  |  | 923 | 855 | 70% | name | 98.92 |  |  | N[255];H[11] | ABOVE 1% | P -Hyytymistekijä XI |  | Plasma |  |
| 2537 | p-fxii | % | % | 374 | 286 | 29% | name+unit+values | 0.27 | [39, 49, 59, 67, 76, 86, 95, 104, 120] | AF[52,142] | N[82];A[78];L[24];H[12] |  | P -Hyytymistekijä XII |  | Plasma |  |
| 2538 | p-fxii |  |  | 930 | 862 | 71% | name | 98.82 |  | AF[60,150] | N[257];A[10] | BELOW 1% | P -Hyytymistekijä XII |  | Plasma |  |
| 2539 | p-fxiii | % | % | 2289 | 1288 | 93% | name+unit+values | 0.13 | [47, 57, 68, 78, 90, 100, 114, 127, 142] | AF[76,156] AM[76,156] | N[516];A[418];L[449];H[24] |  | P -Hyytymistekijä XIII |  | Plasma |  |
| 2540 | p-fxiii |  |  | 178 | 163 | 7% | name+values | 24.16 | [92, 100, 108, 115, 122, 128, 133, 137, 152] | AF[64,154] | N[15];A[15] |  | P -Hyytymistekijä XIII |  | Plasma |  |
| 2541 | p-hae |  |  | 465 | 326 | 100% | name | 100 |  |  | N[24] |  |  |  | Plasma |  |
| 2542 | p-hyyerik |  |  | 156 | 118 | 92% | name | 100 |  |  |  |  |  |  | Plasma |  |
| 2543 | p-hyytymistekijäviii | % | % | 280 | 232 | 96% | name+unit+values | 0 | [101, 124, 141, 161, 183, 205, 234, 274, 328] | AF[70,160] | N[28];A[160];H[17] |  |  |  | Plasma |  |
| 2544 | p-hyytymistekijäviii(t) | % | % | 125 | 46 | 93% | name+unit | 0 |  |  | N[47];A[78] |  |  |  | Plasma |  |
| 2545 | p-hyytymistekijäviii. | % | % | 131 | 93 | 100% | name+unit+values | 0 | [107, 123, 148, 163, 186, 204, 217, 269, 367] |  | N[9];A[82] |  |  |  | Plasma |  |
| 2546 | pt-hyytek |  |  | 106 | 83 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 2547 | s-ca153ver | u/ml | u/ml | 231 | 222 | 97% | name+unit+values | 0 | [8, 11, 13, 15, 18, 23, 29, 55, 146] |  | A[66] |  |  |  | Serum |  |
| 2548 | s-ca199ver | u/ml | u/ml | 427 | 408 | 88% | name+unit+values | 0 | [3, 4, 5, 6, 9, 14, 21, 42, 194] | AF[,37] | N[15];A[86] |  |  |  | Serum |  |
| 2549 | s-eläiner | u/ml | u/ml | 220 | 218 | 63% | name+unit+values | 0 | [0.01, 0.02, 0.02, 0.03, 0.04, 0.07, 0.11, 0.32, 1.97] | AF[,0.35] AM[,0.35] MF[,0.35] | N[25];A[30];H[14] |  |  |  | Serum |  |
| 2550 | s-eläiner |  |  | 129 | 113 | 37% | name+values | 52.71 | [0.01, 0.01, 0.02, 0.02, 0.02, 0.03, 0.03, 0.07, 0.23] | AF[0,0.35] | N[37] | BELOW 29% |  |  | Serum |  |
| 2551 | s-hbe |  |  | 371 | 197 | 100% | name | 100 |  |  | N[80] |  |  |  | Serum |  |
| 2552 | tntvieri |  |  | 185 | 146 | 89% | name | 100 |  |  |  | BELOW 86% |  |  |  |  |
| 2553 | u-hyalie | e6/l | e6/l | 15275 | 4893 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,1] AM[,1] MF[,1] | N[828];A[1403] |  |  |  | Urine |  |
| 2554 | u-hyalie |  |  | 467 | 333 | 3% | name | 98.07 |  | AF[,1] AM[,1] | N[20];A[54] | ABOVE 10% |  |  | Urine |  |
| 2555 | u-hyalier | e6/l | e6/l | 11470 | 4233 | 93% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.1, 0.1, 0.3, 0.6] | AF[,1] AM[,1] | N[1124];A[1014] |  |  |  | Urine |  |
| 2556 | u-hyalier | u/field | u/field | 109 | 104 | 1% | name+unit+values | 8.26 | [0, 1, 1, 1, 1, 1, 1, 1, 2] |  |  |  |  |  | Urine |  |
| 2557 | u-hyalier |  |  | 816 | 595 | 7% | name+values | 30.88 | [0, 0, 0, 0, 0, 0, 0, 0, 0.3] | AF[,1] AM[,1] | N[487];A[65] |  |  |  | Urine |  |
| 2558 | u-hyallie | e6/l | e6/l | 146 | 99 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0.1, 0.1, 0.4, 0.6, 1] | AF[0,1] AM[0,1] | N[127];A[19] |  |  |  | Urine |  |

