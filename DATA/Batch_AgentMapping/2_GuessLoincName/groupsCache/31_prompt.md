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
Here is group 31 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1390 | -niskaturvotus | mm | mm | 824 | 801 | 89% | name+unit+values | 0 | [0.9, 1.04, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.9] |  | N[9] |  |  |  |  |  |
| 1391 | b-neutr | % | % | 2372 | 414 | 8% | name+unit+values | 0 | [43.1, 47.6, 51.8, 55, 57.9, 61, 64.4, 68.4, 74.4] | AF[40,75] AM[40,75] | N[59];A[308] |  |  |  | Blood |  |
| 1392 | b-neutr | e9/l | e9/l | 28857 | 11196 | 92% | name+unit+values | 0 | [2.01, 2.51, 2.94, 3.35, 3.76, 4.23, 4.81, 5.62, 7.11] | AF[1.5,6.7] AM[1.5,6.7] MF[1.5,6.7] | N[107];A[4654] |  |  |  | Blood |  |
| 1393 | b-neutrof | e9/l | e9/l | 11558 | 6969 | 100% | name+unit+values | 0 | [2.2, 2.7, 3.1, 3.5, 3.9, 4.4, 4.97, 5.8, 7.3] | AF[1.5,6.7] AM[1.5,6.7] MF[1.5,6.7] MM[1.5,6.7] | A[440];L[92];H[1101] |  |  |  | Blood |  |
| 1394 | l-neut(a) | % | % | 681298 | 85656 | 99% | name+unit+values | 0 | [41, 48, 52, 55, 59, 62, 66, 70, 77] | AF[41,81] AM[41,81] MF[36,76] MM[36,76] | N[274824];A[42948];L[35780];H[22861] |  |  |  | Leukocyte |  |
| 1395 | l-neut(a) |  |  | 3467 | 1313 | 1% | name | 100 |  | AF[41,81] AM[41,81] MM[36,77] | N[1054];A[19] |  |  |  | Leukocyte |  |
| 1396 | l-neut-m | % | % | 7328 | 2222 | 91% | name+unit+values | 0 | [20, 31, 39, 46, 52, 58, 65, 73, 82] | AF[35,72] AM[35,72] | N[17];A[3217] |  |  |  | Leukocyte | Supine (lying down) |
| 1397 | l-neut-m |  |  | 764 | 339 | 9% | name+values | 48.17 | [10, 17, 21.5, 26, 35, 43, 52, 62, 78] | AF[35,72] AM[35,72] | N[31];A[413] |  |  |  | Leukocyte | Supine (lying down) |
| 1398 | l-neutr | % | % | 109397 | 23559 | 99% | name+unit+values | 0 | [44, 49, 53, 56, 59, 62, 66, 70, 76] | AF[41,81] AM[41,81] MF[41,81] MM[41,81] | N[5230];A[12601] |  |  |  | Leukocyte |  |
| 1399 | l-neutrof | % | % | 1733 | 461 | 100% | name+unit+values | 0 | [41, 47, 51, 53, 56, 59, 62, 66, 71] | AF[40,76] AM[40,76] | A[246] |  |  |  | Leukocyte |  |
| 1400 | li-neut+eo | % | % | 622 | 479 | 37% | name+unit+values | 64.15 | [0, 1, 3, 9, 26, 38, 58, 65, 80] | AF[0,6] AM[0,6] | A[137] |  |  |  | Cerebrospinal fluid |  |
| 1401 | li-neut+eo |  |  | 975 | 841 | 58% | name | 100 |  | AF[0,6] AM[0,6] |  |  |  |  | Cerebrospinal fluid |  |
| 1402 | neutro | % | % | 7687 | 5978 | 100% | name+unit+values | 0 | [49, 54, 58, 60.2, 64, 66, 69, 73, 78] | AF[40,75] AM[40,75] MF[40,75] MM[40,75] | L[181];H[1135] |  |  |  |  |  |
| 1403 | neutros | % | % | 18074 | 13208 | 100% | name+unit+values | 0 | [42.9, 47.4, 50.4, 53.1, 55.5, 57.9, 60.6, 63.7, 68.1] | AF[40,75] AM[40,75] MF[40,75] | L[1072];H[493] |  |  |  |  |  |
| 1404 | nitr-o |  |  | 8367 | 2075 | 100% | name | 100 |  |  | A[758] | POS 9%, NEG 91% |  | Nitriitti (kval) |  | Qualitative test (also semi-quantitative) |
| 1405 | nitrofur |  |  | 710 | 357 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1406 | nitrofuran |  |  | 931 | 326 | 100% | name | 100 |  |  | N[931] |  |  |  |  |  |
| 1407 | notto |  |  | 4008 | 1107 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1408 | notto,neuv |  |  | 634 | 353 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1409 | nottopkl |  |  | 3516 | 1203 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1410 | nottoverikoe |  |  | 2399 | 919 | 100% | name | 100 |  |  | N[2106] |  |  |  |  |  |
| 1411 | ntkmom |  | ratio | 22336 | 14900 | 100% | name+unit+values | 5.3 | [0.67, 0.75, 0.83, 0.89, 0.95, 1.02, 1.09, 1.19, 1.35] |  | N[4346] |  |  |  |  |  |
| 1412 | näyt.ot. |  |  | 10009 | 1303 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1413 | näyt.otto |  |  | 5063 | 1490 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1414 | näytt.otto |  |  | 7190 | 2560 | 100% | name | 100 |  |  | N[6543] |  |  |  |  |  |
| 1415 | näytteenot |  |  | 601 | 273 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1416 | näytteenotto |  |  | 1478 | 401 | 100% | name | 100 |  |  | N[204] |  |  |  |  |  |
| 1417 | näytteenotto(nordlab) |  |  | 604 | 477 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1418 | näytteenottoislab |  |  | 549 | 400 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1419 | pd-neut+eo | % | % | 588 | 67 | 61% | name+unit+values | 16.67 | [14, 23, 32, 44, 53, 65, 75, 84, 89] |  |  |  |  |  | Peritoneal dialysis fluid |  |
| 1420 | pt-notto |  |  | 2853 | 832 | 100% | name | 100 |  |  | N[34] |  |  |  | Patient |  |
| 1421 | pt-notto1 |  |  | 126737 | 12262 | 100% | name | 100 |  |  | N[128] |  |  |  | Patient |  |
| 1422 | pt-notto3 |  |  | 8766 | 4039 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 1423 | pt-notto4 |  |  | 5585 | 2779 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 1424 | pt-nottono |  |  | 15734 | 1797 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 1425 | pt-nottopä |  |  | 1201 | 663 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 1426 | pt-näytott |  |  | 669 | 101 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 1427 | pt-näytteenotto,normaali |  |  | 4951 | 1344 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 1428 | pt-näytteenottomaksu(oletus) |  |  | 40311 | 8480 | 100% | name | 100 |  |  | N[38546] |  |  |  | Patient |  |
| 1429 | s-ntmom | mom | mom | 987 | 857 | 100% | name+unit+values | 0 | [0.8, 0.89, 0.96, 1.02, 1.08, 1.16, 1.21, 1.3, 1.45] |  |  |  |  |  | Serum |  |
| 1430 | s-näytteenotto,veriviljely |  |  | 1279 | 759 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 1431 | sy-neut+eo | % | % | 2019 | 1307 | 62% | name+unit+values | 15.8 | [10, 27, 46, 60, 71, 79, 86, 90, 94] | AF[0,25] AM[0,25] | N[13];A[625] |  |  |  | Synovial fluid |  |
| 1432 | sy-neut+eo |  |  | 1246 | 980 | 38% | name+values | 90.85 | [18, 39, 50, 62, 73, 77, 84, 89, 92] | AF[0,25] AM[0,25] | N[6];A[64];H[24] |  |  |  | Synovial fluid |  |
| 1433 | u-nitr |  |  | 3972 | 1796 | 100% | name+values | 94.81 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0] AM[,0] |  | POS 12%, NEG 80% |  |  | Urine |  |
| 1434 | u-nitr-0 |  |  | 2005 | 580 | 100% | name+values | 92.17 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[1963] | POS 7%, NEG 7% |  |  | Urine |  |
| 1435 | u-nitr-hy |  |  | 2684 | 1390 | 100% | name | 100 |  |  | A[361] | NEG 86% |  |  | Urine |  |
| 1436 | u-nitr-o. |  |  | 25293 | 11288 | 100% | name | 99.96 |  |  | N[6513] | POS 12%, NEG 87% |  |  | Urine |  |
| 1437 | u-nitr-ov |  |  | 814 | 551 | 100% | name | 100 |  |  |  | POS 19%, NEG 81% |  |  | Urine |  |
| 1438 | u-nitri-o |  |  | 3787 | 1286 | 100% | name | 100 |  |  | A[292] | NEG 91% |  |  | Urine | Qualitative test (also semi-quantitative) |
| 1439 | u-nitro-0 |  |  | 992 | 423 | 100% | name | 100 |  |  | A[72] | POS 7%, NEG 93% |  |  | Urine |  |
| 1440 | u-nitur |  |  | 3781 | 2081 | 100% | name | 100 |  |  |  | POS 12%, NEG 61% |  |  | Urine |  |

