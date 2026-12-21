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
Here is group 52 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2387 | ab-k | mmol/l | mmol/l | 1089 | 614 | 97% | name+unit+values | 0 | [3.4, 3.6, 3.8, 3.9, 4, 4.1, 4.2, 4.5, 4.8] | AM[3.3,4.8] | A[159] |  |  | Kalium | Arterial blood |  |
| 2388 | ab-kalium | mmol/l | mmol/l | 656 | 403 | 99% | name+unit+values | 0 | [3.3, 3.5, 3.7, 3.8, 4, 4.1, 4.2, 4.4, 5] |  | L[61];H[80] |  |  |  | Arterial blood |  |
| 2389 | ab-na | mmol/l | mmol/l | 1125 | 635 | 100% | name+unit+values | 0 | [131, 135, 137, 138, 139, 140, 141, 143, 145] |  | A[439] |  |  | Natrium | Arterial blood | Native preparation |
| 2390 | ab-natrium | mmol/l | mmol/l | 659 | 404 | 100% | name+unit+values | 0 | [130, 134, 136, 138, 139, 140, 141, 142, 143] |  | L[218];H[45] |  |  |  | Arterial blood |  |
| 2391 | ap-kalium | mmol/l | mmol/l | 5236 | 2324 | 100% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.8, 4, 4.1, 4.2, 4.4, 4.8] | AF[3.4,4.7] AM[3.4,4.7] | N[2583];A[732];L[145];H[140] |  |  |  |  |  |
| 2392 | ap-natrium | mmol/l | mmol/l | 5198 | 2303 | 100% | name+unit+values | 0 | [132, 135, 136, 137, 138, 139, 140, 141, 143] | AF[137,144] AM[137,144] | N[2132];A[1280];L[524];H[82] |  |  |  |  |  |
| 2393 | b-k | mmol/l | mmol/l | 60110 | 9453 | 86% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.9, 4, 4.1, 4.2, 4.4, 4.8] | AF[3.5,4.8] AM[3.5,4.8] MF[3.5,4.8] MM[3.5,4.8] | A[11719] |  |  | Kalium | Blood |  |
| 2394 | b-k |  |  | 9830 | 2074 | 14% | name+values | 94.62 | [3.5, 3.7, 3.9, 4, 4, 4.1, 4.3, 4.4, 4.6] | AF[3.5,4.8] AM[3.5,4.8] MF[3.5,4.8] MM[3.5,4.8] | A[1896] |  |  | Kalium | Blood |  |
| 2395 | b-kalium | mmol/l | mmol/l | 13294 | 3300 | 99% | name+unit+values | 0 | [3.5, 3.7, 3.8, 4, 4.1, 4.2, 4.4, 4.6, 5.1] | AF[3.5,4.8] AM[3.5,4.8] MF[3.5,4.8] MM[3.5,4.8] | N[3062];A[1962];L[356];H[627] |  |  |  | Blood |  |
| 2396 | b-kalium |  |  | 192 | 166 | 1% | name+values | 33.33 | [3.6, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.4, 4.6] | AF[3.5,4.8] AM[3.5,4.8] | N[87];A[10] |  |  |  | Blood |  |
| 2397 | b-na | mmol/l | mmol/l | 60049 | 9401 | 86% | name+unit+values | 0 | [133, 135, 136, 138, 138, 139, 140, 142, 144] | AF[137,144] AM[137,144] MF[137,144] | A[23430] |  |  | Natrium | Blood | Native preparation |
| 2398 | b-na |  |  | 9831 | 2074 | 14% | name+values | 94.63 | [133, 136, 137, 139, 139, 140, 141, 141, 142] | AF[137,144] AM[137,144] MF[137,144] MM[137,144] | A[3113] |  |  | Natrium | Blood | Native preparation |
| 2399 | b-natrium | mmol/l | mmol/l | 13266 | 3295 | 99% | name+unit+values | 0 | [131, 134, 136, 137, 138, 139, 140, 141, 144] | AF[137,144] AM[137,144] MM[137,144] | N[2207];A[3718];L[1689];H[139] |  |  |  | Blood |  |
| 2400 | b-natrium |  |  | 195 | 173 | 1% | name+values | 34.36 | [134, 137, 138, 139, 140, 141, 141, 142, 143] | AF[137,144] AM[137,144] | N[78];A[19] |  |  |  | Blood |  |
| 2401 | di-na | mmol/l | mmol/l | 307 | 48 | 100% | name+unit | 0 |  |  | A[97] |  | Di-Natrium |  | Dialysis fluid | Native preparation |
| 2402 | du-ca | mmol | mmol/24h | 14429 | 8046 | 88% | name+unit+values | 0.08 | [1.77, 2.76, 3.64, 4.5, 5.4, 6.31, 7.4, 8.7, 10.71] | AF[1.3,6.5] AM[1.3,6.5] MF[1.3,6.5] | N[1703];A[4628];L[210];H[1334] |  | dU-Kalsium |  | 24-hour urine |  |
| 2403 | du-ca | mmol/24h | mmol/24h | 208 | 156 | 1% | name+unit+values | 0 | [1.72, 2.94, 3.61, 4.41, 5.44, 6.5, 7.7, 9.1, 10.8] | AF[2.5,7.5] | N[17];A[46];L[14];H[34] |  | dU-Kalsium |  | 24-hour urine |  |
| 2404 | du-ca |  |  | 1843 | 1309 | 11% | name | 100 |  | AF[1.2,5.5] AM[1.3,6.5] | N[24];A[184];L[25] | BELOW 8% | dU-Kalsium |  | 24-hour urine |  |
| 2405 | du-k | mmol | mmol | 2179 | 1788 | 72% | name+unit+values | 0.37 | [39, 50, 59, 68, 77, 86, 95, 108, 133] | AF[60,90] AM[60,90] | N[160];A[1059];L[157];H[205] |  | dU-Kalium |  | 24-hour urine |  |
| 2406 | du-k |  |  | 840 | 658 | 28% | name+values | 74.64 | [41, 50, 57, 67, 78, 89, 103, 114, 132] | AF[60,90] AM[60,90] | N[14];A[120];L[14];H[27] |  | dU-Kalium |  | 24-hour urine |  |
| 2407 | du-kalsium | mmol | mmol | 215 | 191 | 80% | name+unit+values | 0 | [1.67, 2.46, 3.27, 4.15, 4.68, 5.5, 6.2, 7.06, 9.2] | AF[1.25,7.5] AM[1.25,7.5] | N[42];A[52];H[10] |  |  |  | 24-hour urine |  |
| 2408 | du-na | mmol | mmol/24h | 2947 | 2295 | 73% | name+unit+values | 0.24 | [77, 98, 115, 133, 152, 170, 194, 225, 274] | AF[130,240] AM[130,240] | N[448];A[1095];L[167];H[116] |  | dU-Natrium |  | 24-hour urine | Native preparation |
| 2409 | du-na |  |  | 1051 | 856 | 26% | name+values | 70.69 | [65, 84, 104, 118, 139, 156, 171, 208, 275] | AF[130,240] AM[130,240] | N[40];A[155];L[34];H[20] | BELOW 4% | dU-Natrium |  | 24-hour urine | Native preparation |
| 2410 | fp-ca | mmol/l | mmol/l | 64672 | 31052 | 99% | name+unit+values | 0 | [2.2, 2.26, 2.29, 2.33, 2.35, 2.38, 2.42, 2.45, 2.51] | AF[2.15,2.51] AM[2.15,2.51] MF[2.15,2.51] MM[2.15,2.51] | N[5563];A[8916];L[298];H[712] |  | fP-Kalsium |  | Fasting plasma |  |
| 2411 | fp-ca |  |  | 417 | 397 | 1% | name | 100 |  | AF[2.15,2.51] AM[2.15,2.51] | N[22];A[7] |  | fP-Kalsium |  | Fasting plasma |  |
| 2412 | fp-k | mmol/l | mmol/l | 4399 | 1405 | 100% | name+unit+values | 0 | [3.6, 3.8, 3.9, 3.9, 4, 4.1, 4.2, 4.3, 4.5] | AF[3.5,4.8] AM[3.5,4.8] | A[279] |  |  | Kalium | Fasting plasma |  |
| 2413 | fp-na | mmol/l | mmol/l | 6047 | 1562 | 100% | name+unit+values | 0 | [136, 138, 139, 140, 140, 141, 141, 142, 143] | AF[137,144] AM[137,144] | A[920] |  |  | Natrium | Fasting plasma | Native preparation |
| 2414 | fs-ca | mmol/l | mmol/l | 1580 | 1112 | 99% | name+unit+values | 0 | [2.25, 2.3, 2.33, 2.36, 2.39, 2.41, 2.44, 2.47, 2.52] | AF[2.15,2.51] | N[8];A[157];H[37] |  |  | Kalsium | Fasting serum |  |
| 2415 | kalium | mmol/l | mmol/l | 629 | 515 | 36% | name+unit+values | 0 | [3.6, 3.7, 3.8, 3.9, 4, 4.1, 4.1, 4.2, 4.4] | AF[3.3,4.8] AM[3.3,4.8] | N[619];A[10] |  |  |  |  |  |
| 2416 | kalium |  |  | 1079 | 798 | 62% | name | 100 |  |  | N[193] |  |  |  |  |  |
| 2417 | kalsium | mmol/l | mmol/l | 2506 | 1923 | 94% | name+unit+values | 0.04 | [2.21, 2.26, 2.29, 2.32, 2.34, 2.37, 2.4, 2.43, 2.49] | AF[2.15,2.51] AM[2.15,2.51] | N[182];A[274] |  |  |  |  |  |
| 2418 | kalsium |  |  | 136 | 126 | 5% | name | 100 |  |  |  |  |  |  |  |  |
| 2419 | kalsium(7.4) | mmol/l | mmol/l | 142 | 76 | 100% | name+unit+values | 0 | [1.14, 1.17, 1.19, 1.2, 1.23, 1.24, 1.25, 1.27, 1.29] |  | A[26] |  |  |  |  |  |
| 2420 | natrium | mmol/l | mmol/l | 562 | 463 | 35% | name+unit+values | 0 | [136, 137, 138, 139, 139, 140, 140, 141, 142] | AF[137,144] AM[137,144] | N[481];A[81] |  |  |  |  |  |
| 2421 | natrium |  |  | 1045 | 790 | 65% | name | 100 |  |  | N[187] |  |  |  |  |  |
| 2422 | p-ca | mmol/l | mmol/l | 460902 | 120058 | 99% | name+unit+values | 0.01 | [2.21, 2.27, 2.31, 2.34, 2.37, 2.4, 2.43, 2.47, 2.53] | AF[2.15,2.51] AM[2.15,2.51] MF[2.15,2.51] MM[2.15,2.51] | N[133833];A[38470];L[7631];LL[44];H[33484];HH[188] |  | P -Kalsium |  | Plasma |  |
| 2423 | p-ca |  |  | 5915 | 3438 | 1% | name | 100 |  | AF[2.15,2.51] AM[2.15,2.51] | N[27];A[796] | BELOW <1% | P -Kalsium |  | Plasma |  |
| 2424 | p-k | mmol/l | mmol/l | 8010147 | 428004 | 99% | name+unit+values | 0.03 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.6] | AF[3.3,4.8] AM[3.3,4.8] MF[3.3,5.2] MM[3.3,5.2] | N[2311816];A[472058];AA[250];L[122630];LL[8884];H[111947];HH[4717] |  | P -Kalium |  | Plasma |  |
| 2425 | p-k | mmol/mol | mmol/mol | 148 | 130 | 0% | name+unit+values | 0 | [3.3, 3.6, 3.7, 3.8, 3.9, 4, 4.1, 4.3, 4.5] | AF[3.5,4.8] | A[24] |  | P -Kalium |  | Plasma |  |
| 2426 | p-k |  |  | 106074 | 54980 | 1% | name | 100 |  | AF[3.5,4.8] AM[3.5,4.8] MF[3.5,4.8] MM[3.3,4.8] | N[3388];A[3962];AA[18];L[33];H[86] | ABOVE <1% | P -Kalium |  | Plasma |  |
| 2427 | p-kalium | mmol/l | mmol/l | 203372 | 57776 | 99% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.4, 4.6] | AF[3.3,4.8] AM[3.3,4.8] MF[3.3,4.9] | N[62260];A[12630];L[1388];LL[229];H[2698];HH[47] |  |  |  | Plasma |  |
| 2428 | p-kalium | mmol/mol | mmol/mol | 162 | 132 | 0% | name+unit+values | 0 | [3.3, 3.6, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.5] | AF[3.3,4.8] AM[3.3,4.8] | N[63];A[25] |  |  |  | Plasma |  |
| 2429 | p-kalium |  |  | 1992 | 1443 | 1% | name | 100 |  | AF[3.3,4.8] AM[3.3,4.8] | N[70];A[7] |  |  |  | Plasma |  |
| 2430 | p-kalium+natrium |  |  | 489 | 329 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |
| 2431 | p-kalsium | mmol/l | mmol/l | 7850 | 5546 | 99% | name+unit+values | 0 | [2.25, 2.29, 2.33, 2.35, 2.38, 2.41, 2.44, 2.48, 2.55] | AF[2.15,2.51] AM[2.15,2.51] | N[5274];A[568];L[76];H[598] |  |  |  | Plasma |  |
| 2432 | p-na | mmol/l | mmol/l | 7876560 | 428034 | 99% | name+unit+values | 0.02 | [134, 136, 138, 139, 140, 140, 141, 142, 143] | AF[137,144] AM[137,144] MF[137,145] MM[137,145] | N[1836407];A[1192275];AA[19];L[634526];LL[8935];H[90631];HH[520] |  | P -Natrium |  | Plasma | Native preparation |
| 2433 | p-na |  |  | 89310 | 45771 | 1% | name | 100 |  | AF[137,144] AM[137,144] MF[137,144] MM[137,144] | N[1334];A[6987];AA[12];L[64];H[12] | ABOVE <1% | P -Natrium |  | Plasma | Native preparation |
| 2434 | p-natrium | mmol/l | mmol/l | 201650 | 57760 | 99% | name+unit+values | 0 | [135, 137, 138, 139, 140, 141, 141, 142, 143] | AF[137,144] AM[137,144] MF[137,145] MM[137,145] | N[55425];A[32740];L[8431];LL[289];H[1174] |  |  |  | Plasma |  |
| 2435 | p-natrium |  |  | 1014 | 827 | 1% | name | 100 |  | AF[137,144] AM[137,144] | N[30];A[7] |  |  |  | Plasma |  |
| 2436 | p-natrium,kalium |  |  | 210 | 140 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |
| 2437 | p-natriumjakalium |  |  | 79106 | 15822 | 100% | name | 100 |  |  | N[15129] |  |  |  | Plasma |  |
| 2438 | pika-kalium | mmol/l | mmol/l | 186 | 104 | 100% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.8, 3.9, 4, 4.2, 4.3, 4.5] |  |  |  |  |  |  |  |
| 2439 | pika-natrium | mmol/l | mmol/l | 184 | 102 | 100% | name+unit+values | 0 | [133, 136, 138, 140, 141, 142, 143, 144, 145] |  |  |  |  |  |  |  |
| 2440 | s-ca | mmol/l | mmol/l | 24988 | 19293 | 99% | name+unit+values | 0 | [2.22, 2.26, 2.3, 2.32, 2.35, 2.37, 2.4, 2.43, 2.48] | AF[2.15,2.51] AM[2.15,2.51] MF[2.15,2.51] MM[2.15,2.51] | N[11730];A[205];L[400];H[1172] |  | S -Kalsium |  | Serum |  |
| 2441 | s-ca |  |  | 295 | 290 | 1% | name+values | 75.25 | [2.11, 2.22, 2.24, 2.3, 2.33, 2.36, 2.4, 2.42, 2.5] | AF[2.15,2.51] | N[8];L[17] |  | S -Kalsium |  | Serum |  |
| 2442 | s-k | mmol/l | mmol/l | 158734 | 80052 | 99% | name+unit+values | 0 | [3.8, 4, 4.1, 4.2, 4.2, 4.3, 4.4, 4.5, 4.6] | AF[3.6,5] AM[3.6,5] MF[3.6,5] MM[3.6,5] | N[60650];A[255];L[2666];H[1676] |  | S -Kalium |  | Serum |  |
| 2443 | s-k |  |  | 1609 | 1325 | 1% | name+values | 78.31 | [3.6, 4, 4.1, 4.2, 4.2, 4.3, 4.4, 4.6, 4.8] | AF[3.6,5] AM[3.6,5] | N[176];L[364] |  | S -Kalium |  | Serum |  |
| 2444 | s-kalium | mmol/l | mmol/l | 936 | 727 | 95% | name+unit+values | 0.32 | [3.9, 4, 4.1, 4.1, 4.2, 4.3, 4.3, 4.4, 4.6] | AF[3.5,5.1] AM[3.5,5.1] | N[925];A[11] |  |  |  | Serum |  |
| 2445 | s-kalsium | mmol/l | mmol/l | 1466 | 922 | 100% | name+unit+values | 0.2 | [2.24, 2.29, 2.31, 2.35, 2.38, 2.4, 2.42, 2.46, 2.5] | AF[2.15,2.51] AM[2.15,2.51] | N[1311];A[155] |  |  |  | Serum |  |
| 2446 | s-li | mmol/l | mmol/l | 41410 | 3040 | 96% | name+unit+values | 0.03 | [0.4, 0.5, 0.55, 0.6, 0.69, 0.7, 0.8, 0.9, 1] | AF[0.5,1.2] AM[0.5,1.2] MF[0.5,1.2] | N[9477];A[7255];L[3374];H[624] |  | S -Litium |  | Serum |  |
| 2447 | s-li |  |  | 1773 | 1019 | 4% | name | 100 |  | AF[0.5,1.2] AM[0.4,1.2] | N[24];A[563];L[437] | BELOW 53% | S -Litium |  | Serum |  |
| 2448 | s-litium | mmol/l | mmol/l | 892 | 213 | 98% | name+unit+values | 0 | [0.4, 0.5, 0.5, 0.6, 0.67, 0.7, 0.8, 0.9, 1] | AF[0.6,1.2] AM[0.6,1.2] | N[244];A[204];L[84] |  |  |  | Serum |  |
| 2449 | s-na | mmol/l | mmol/l | 141108 | 75514 | 99% | name+unit+values | 0 | [137, 139, 139, 140, 140, 141, 141, 142, 143] | AF[137,145] AM[137,145] MF[137,145] MM[137,145] | N[53253];A[559];L[7513];H[525] |  | S -Natrium |  | Serum | Native preparation |
| 2450 | s-na |  |  | 1010 | 794 | 1% | name+values | 69.6 | [134, 137, 138, 139, 140, 140, 141, 141, 142] | AF[137,145] AM[137,145] | N[160];A[12];L[291] |  | S -Natrium |  | Serum | Native preparation |
| 2451 | s-natrium | mmol/l | mmol/l | 879 | 678 | 100% | name+unit+values | 0 | [137, 138, 138, 139, 140, 140, 141, 141, 142] | AF[137,145] AM[137,145] | N[816] |  |  |  | Serum |  |
| 2452 | u-ca | mmol/l | mmol/l | 2229 | 1048 | 92% | name+unit+values | 0 | [0.73, 1.19, 1.6, 2.01, 2.51, 3.08, 3.8, 4.68, 6.41] |  | N[312] |  | U -Kalsium |  | Urine |  |
| 2453 | u-ca |  |  | 188 | 154 | 8% | name+values | 66.49 | [1.03, 1.34, 1.77, 1.9, 2.02, 2.25, 2.9, 4.11, 5] |  | N[15] | BELOW 51% | U -Kalsium |  | Urine |  |
| 2454 | u-k | mmol/l | mmol/l | 3795 | 2826 | 89% | name+unit+values | 0.34 | [12, 17, 22, 27, 32, 38, 44, 53, 71] |  | N[546] |  | U -Kalium |  | Urine |  |
| 2455 | u-k |  |  | 489 | 440 | 11% | name+values | 24.54 | [13, 17, 21, 24, 28, 33, 39, 47, 59] |  | N[42] | ABOVE 5% | U -Kalium |  | Urine |  |
| 2456 | u-na | mmol/l | mmol/l | 9746 | 6910 | 77% | name+unit+values | 1.22 | [24, 32, 40, 48, 57, 68, 81, 98, 128] |  | N[1269] |  | U -Natrium |  | Urine | Native preparation |
| 2457 | u-na |  |  | 2974 | 2419 | 23% | name+values | 77.27 | [27, 36, 43, 52, 60, 68, 78, 92, 111] |  | N[189] | ABOVE <1%, BELOW 66% | U -Natrium |  | Urine | Native preparation |
| 2458 | u-natrium | mmol/l | mmol/l | 257 | 224 | 78% | name+unit+values | 0 | [25, 33, 41, 51, 59, 66, 77, 88, 101] |  |  |  |  |  | Urine |  |

