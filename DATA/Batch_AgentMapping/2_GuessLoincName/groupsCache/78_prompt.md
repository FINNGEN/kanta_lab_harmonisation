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
Here is group 78 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3594 | -adenag |  |  | 1990 | 1678 | 100% | name | 100 |  |  | N[66] | POS 1%, NEG 93% | -Adenovirus, antigeeni |  |  |  |
| 3595 | -aspeag |  |  | 2490 | 1519 | 98% | name | 100 |  |  | N[555];A[18] | POS 2%, NEG 35%, BELOW 48% | -Aspergillus, antigeenin osoitus |  |  |  |
| 3596 | -infaag |  |  | 12118 | 10799 | 100% | name | 100 |  |  | N[58];A[219] | POS 16%, NEG 82% | -Influenssa A -virus, antigeeni |  |  |  |
| 3597 | -infabag |  |  | 16150 | 14119 | 100% | name | 100 |  |  | N[200];A[14] | POS <1%, NEG 3% | -Influenssa A ja B -virus, antigeeni |  |  |  |
| 3598 | -infbag |  |  | 12106 | 10792 | 100% | name | 100 |  |  | N[64];A[14] | POS 5%, NEG 93% | -Influenssa B -virus, antigeeni |  |  |  |
| 3599 | -pin1ag |  |  | 1185 | 1031 | 100% | name | 100 |  |  |  | NEG 92% | -Parainfluenssa 1 -virus, antigeeni |  |  |  |
| 3600 | -pin2ag |  |  | 1186 | 1033 | 100% | name | 100 |  |  |  | NEG 92% | -Parainfluenssa 2 -virus, antigeeni |  |  |  |
| 3601 | -pin3ag |  |  | 1186 | 1032 | 100% | name | 100 |  |  | A[6] | POS <1%, NEG 92% | -Parainfluenssa 3 -virus, antigeeni |  |  |  |
| 3602 | -rsvag |  |  | 2706 | 2373 | 100% | name | 100 |  |  | N[56];A[10] | POS 2%, NEG 93% | -RS virus, antigeeni |  |  |  |
| 3603 | -vzvag |  |  | 1423 | 947 | 100% | name | 100 |  |  | N[11];A[50] | POS 8%, NEG 84% | -Vesirokkovirus, antigeeni |  |  |  |
| 3604 | b-finngen |  |  | 736 | 733 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 3605 | ca12-5antigeeni | u/ml | u/ml | 560 | 296 | 98% | name+unit+values | 0 | [6.5, 9, 11, 12.2, 15.2, 19.9, 26, 36.9, 118.2] | AF[0,35] | N[26];A[56];H[61] |  |  |  |  |  |
| 3606 | ca19-9antigeeni | u/ml | u/ml | 509 | 298 | 88% | name+unit+values | 0 | [6, 8, 11, 15.7, 24, 39, 84, 216, 1140] |  | A[139];H[94] |  |  |  |  |  |
| 3607 | f-adenag |  |  | 894 | 643 | 100% | name | 100 |  |  | N[161];A[9] | POS 2%, NEG 85% | F -Adenovirus, antigeeni |  | Feces |  |
| 3608 | f-rotaag |  |  | 915 | 669 | 100% | name | 100 |  |  | N[170];A[11] | POS 3%, NEG 83% | F -Rotavirus, antigeeni |  | Feces |  |
| 3609 | f-virag |  |  | 517 | 322 | 100% | name | 100 |  |  | N[144] |  |  | -Virus, antigeeni | Feces |  |
| 3610 | fs-pepsin1 | ug/l | ug/l | 628 | 609 | 86% | name+unit+values | 0 | [43.1, 52.2, 60, 67.3, 75.5, 84.9, 95.4, 112, 134.7] | AF[30,160] AM[30,160] | N[191];A[19];L[19];H[20] |  | fS-Pepsinogeeni I |  | Fasting serum |  |
| 3611 | karsinoembryonaalinenantigeeni | ug/l | ug/l | 730 | 385 | 70% | name+unit+values | 0 | [2, 2.3, 2.6, 3, 3.4, 4.2, 5.4, 8.7, 34.7] |  | N[7];A[258] |  |  |  |  |  |
| 3612 | ly-hlab27 |  |  | 19452 | 18139 | 100% | name | 100 |  |  | N[3770];A[660] | POS 21%, NEG 76% | Ly-Kudosantigeeni B27 |  | Lymphocyte |  |
| 3613 | ly-kudosantigeenib27 |  |  | 528 | 520 | 100% | name | 100 |  |  | N[88];A[19] | NEG 77% |  |  | Lymphocyte |  |
| 3614 | p-ca12-5 | u/ml | u/ml | 30971 | 10013 | 98% | name+unit+values | 0.02 | [8, 11, 13, 17, 22, 31, 52, 110, 319] | AF[0,35] AM[0,35] MF[0,35] | N[1619];A[9982];H[1376];HH[186] |  | P -CA 12-5 antigeeni |  | Plasma |  |
| 3615 | p-ca12-5 |  |  | 614 | 429 | 2% | name+values | 40.72 | [7, 9, 10, 12, 13, 16, 20, 30, 52] | AF[,35] | N[33];A[60] | ABOVE 1%, BELOW 27% | P -CA 12-5 antigeeni |  | Plasma |  |
| 3616 | p-ca12-5antigeeni | u/ml | u/ml | 953 | 403 | 99% | name+unit+values | 0 | [7.7, 9.2, 10.7, 13.1, 16, 21.3, 33, 54, 109] | AF[0,35] | N[562];A[266] |  |  |  | Plasma |  |
| 3617 | p-ca15-3 | u/ml | u/ml | 17779 | 4082 | 99% | name+unit+values | 0.01 | [10, 13, 17, 20, 24.7, 30, 39, 63, 168] | AF[0,26] AM[0,25] | N[824];A[7756];H[546] |  | P -CA 15-3 antigeeni |  | Plasma |  |
| 3618 | p-ca15-3antigeeni | u/ml | u/ml | 648 | 194 | 100% | name+unit+values | 0 | [10.6, 14.7, 19.1, 22.4, 27.1, 34.5, 48.6, 99.6, 297] |  | N[265];A[348] |  |  |  | Plasma |  |
| 3619 | p-ca19-9 | u/ml | u/ml | 29661 | 8435 | 92% | name+unit+values | 1.17 | [5, 7, 9, 12, 18, 27, 46, 109, 488] | AF[0,27] AM[0,27] | N[2429];A[9353];H[2126];HH[27] |  | P -CA 19-9 antigeeni |  | Plasma |  |
| 3620 | p-ca19-9 |  |  | 2472 | 1132 | 8% | name+values | 94.13 | [4, 7, 9, 11, 15, 20, 27, 39, 108] | AF[0,27] AM[0,27] | N[328];A[244] | ABOVE 8%, BELOW 82% | P -CA 19-9 antigeeni |  | Plasma |  |
| 3621 | p-ca19-9antigeeni | u/ml | u/ml | 958 | 435 | 89% | name+unit+values | 0 | [5.5, 7.4, 10.4, 14.5, 22.5, 46.1, 112, 313, 1148] |  | N[458];A[444] |  |  |  | Plasma |  |
| 3622 | p-cea | ug/l | ug/l | 57328 | 13972 | 84% | name+unit+values | 2.65 | [1.6, 2, 2.4, 2.8, 3.4, 4.2, 5.7, 9.3, 30.7] | AF[0,4.7] AM[0,4.7] | N[5605];A[18357];H[2288] |  | P -Karsinoembryonaalinen antigeeni |  | Plasma |  |
| 3623 | p-cea |  |  | 10954 | 4044 | 16% | name | 100 |  | AF[0,4.7] AM[0,4.7] | N[1403] | BELOW 97% | P -Karsinoembryonaalinen antigeeni |  | Plasma |  |
| 3624 | p-fibr | g/l | g/l | 42173 | 15172 | 98% | name+unit+values | 0.04 | [1.7, 2.2, 2.5, 2.8, 3.2, 3.5, 4, 4.5, 5.5] | AF[2,4] AM[2,4] MF[2,4] MM[2,4] | N[10707];A[9880];L[2659];LL[171];H[6023] |  | P -Fibrinogeeni |  | Plasma |  |
| 3625 | p-fibr |  |  | 747 | 398 | 2% | name | 100 |  | AF[2,4] AM[2,4] MF[2,4] MM[1.7,4] | N[59];A[337];L[14];LL[9];H[32] | ABOVE 7%, BELOW 25% | P -Fibrinogeeni |  | Plasma |  |
| 3626 | p-he4 | pmol/l | pmol/l | 2658 | 1988 | 100% | name+unit+values | 0.11 | [39, 43, 47, 51, 56, 63, 73, 93, 146] | AF[0,90] | N[184];A[201];H[94] |  | P -Epididymaalinen antigeeni 4 (HE4) |  | Plasma |  |
| 3627 | p-ps-agv | % | % | 6028 | 5354 | 93% | name+unit+values | 0 | [65, 77, 84, 90, 96, 102, 109, 118, 131] | AF[56,130] AM[66,150] MF[50,137] MM[66,150] | N[2265];A[374];L[161];H[176] |  | P -Proteiini S, antigeeni, vapaa |  | Plasma |  |
| 3628 | p-vwf-ag | % | % | 3542 | 1785 | 95% | name+unit+values | 0.03 | [48, 69, 91, 108, 131, 155, 190, 221, 249] | AF[50,190] AM[50,190] | N[913];A[712];L[168];H[553] |  | P -von Willebrand-tekijä, antigeeni |  | Plasma | Antigen |
| 3629 | p-vwf-akt | % | % | 4679 | 2463 | 93% | name+unit+values | 0.06 | [39, 62, 79.1, 94, 110, 127, 153, 186, 244] | AF[50,190] AM[50,190] | N[1118];A[773];L[238];H[434] |  | P -von Willebrand -tekijä, aktiivisuus (GPIb sitoutuminen) |  | Plasma |  |
| 3630 | pf-cea | ug/l | ug/l | 816 | 682 | 52% | name+unit+values | 4.66 | [0.7, 1.1, 1.3, 1.5, 2, 2.5, 4.5, 25, 280] |  | N[43] |  | Pf-Karsinoembryonaalinen antigeeni |  | Pleural fluid |  |
| 3631 | pf-cea |  |  | 749 | 594 | 48% | name | 97.06 |  |  | N[43] | BELOW 88% | Pf-Karsinoembryonaalinen antigeeni |  | Pleural fluid |  |
| 3632 | ps-adenag |  |  | 2111 | 1943 | 100% | name | 100 |  |  |  | POS 1%, NEG 99% | Ps-Adenovirus, antigeeni (NPS-näyte) |  | Pharyngeal secretion |  |
| 3633 | ps-infaag |  |  | 11884 | 9057 | 100% | name | 100 |  |  | N[1067];A[255] | POS 6%, NEG 89% |  | -Influenssa A -virus, antigeeni | Pharyngeal secretion |  |
| 3634 | ps-infbag |  |  | 11880 | 9055 | 100% | name | 100 |  |  | N[1080];A[115] | POS 3%, NEG 93% |  | -Influenssa B -virus, antigeeni | Pharyngeal secretion |  |
| 3635 | pt-iho-r3 |  |  | 1245 | 1145 | 100% | name | 100 |  |  | N[245] |  | Pt-Ihokoe 3, laaja, 6-20 antigeenia |  | Patient |  |
| 3636 | s-aspeag |  |  | 1992 | 955 | 97% | name | 100 |  |  | N[414] | POS 1%, NEG 50%, BELOW 46% | S -Aspergillus, antigeeni |  | Serum |  |
| 3637 | s-ca12-5 | u/ml | u/ml | 45637 | 13527 | 95% | name+unit+values | 0 | [7, 9.8, 12, 15, 19, 26, 41, 83, 238] | AF[,35] AM[,35] MF[,35] MM[,35] | N[13344];A[7853];H[7244] |  | S -CA 12-5 antigeeni |  | Serum |  |
| 3638 | s-ca12-5 |  |  | 2289 | 1070 | 5% | name+values | 83.36 | [8, 10, 12, 14, 17, 21, 30, 61, 100] | AF[,35] | N[1066];A[262];H[35] | ABOVE 1%, BELOW 55% | S -CA 12-5 antigeeni |  | Serum |  |
| 3639 | s-ca12-5antigeeni | u/ml | u/ml | 570 | 224 | 96% | name+unit+values | 0 | [7, 9, 11, 14, 19, 27, 52, 95, 281] |  | A[205] |  |  |  | Serum |  |
| 3640 | s-ca15-3 | u/ml | u/ml | 24432 | 6347 | 97% | name+unit+values | 0 | [8, 11, 13, 16, 19, 23, 31, 51, 132] | AF[,35] AM[,35] | N[6885];A[4259];H[2441] |  | S -CA 15-3 antigeeni |  | Serum |  |
| 3641 | s-ca15-3 |  |  | 850 | 507 | 3% | name | 92.47 |  | AF[,35] | N[269];A[82];H[34] | ABOVE 7%, BELOW 67% | S -CA 15-3 antigeeni |  | Serum |  |
| 3642 | s-ca15-3antigeeni | u/ml | u/ml | 998 | 419 | 96% | name+unit+values | 0 | [7, 8, 10, 12, 14, 16, 20, 25, 45] |  | A[135] |  |  |  | Serum |  |
| 3643 | s-ca19-9 | u/ml | u/ml | 47105 | 13156 | 85% | name+unit+values | 0 | [4, 6, 8, 10, 14, 20, 30, 60, 335] | AF[,26] AM[,26] MF[,26] MM[,26] | N[14723];A[7842];H[5991] |  | S -CA 19-9 antigeeni |  | Serum |  |
| 3644 | s-ca19-9 |  |  | 8440 | 3819 | 15% | name+values | 96.03 | [3, 4, 5, 7, 9, 13, 18, 27, 53] | AF[,26] AM[,26] MF[,26] MM[,26] | N[3076];A[242];H[74] | ABOVE 2%, BELOW 89% | S -CA 19-9 antigeeni |  | Serum |  |
| 3645 | s-ca19-9antigeeni | u/ml | u/ml | 853 | 324 | 86% | name+unit+values | 0 | [5, 8, 11, 15, 21, 31, 50, 121, 571] |  | A[302] |  |  |  | Serum |  |
| 3646 | s-cea | ug/l | ug/l | 95573 | 24900 | 79% | name+unit+values | 0 | [1.1, 1.4, 1.7, 2, 2.4, 3, 4, 6.2, 16.7] | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[24265];A[18305];H[8101];HH[21] |  | S -Karsinoembryonaalinen antigeeni |  | Serum |  |
| 3647 | s-cea |  |  | 25748 | 9456 | 21% | name | 100 |  | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[13499];A[200] | ABOVE <1%, BELOW 96% | S -Karsinoembryonaalinen antigeeni |  | Serum |  |
| 3648 | s-he4 | pmol/l | pmol/l | 11330 | 8065 | 96% | name+unit+values | 0 | [32, 37, 42, 47, 53, 61, 73, 98, 180] | AF[,90] | N[1349];A[1193];H[586] |  | S -Epididymaalinen antigeeni 4 (HE4) |  | Serum |  |
| 3649 | s-humanimmunodeficiencyvirus,antigeenijavast |  |  | 1823 | 1396 | 100% | name | 100 |  |  |  | NEG 87% |  |  | Serum |  |
| 3650 | s-karsinoembryonaalinenantigeeni | ug/l | ug/l | 1634 | 647 | 72% | name+unit+values | 0 | [1.2, 1.4, 1.7, 2, 2.4, 2.9, 3.7, 6.3, 15.9] | AF[0,5] AM[0,5] | N[88];A[377];H[12] |  |  |  | Serum |  |
| 3651 | s-karsinoembryonaalinenantigeeni |  |  | 624 | 335 | 28% | name | 100 |  | AF[0,5] AM[0,5] | N[16] | BELOW 18% |  |  | Serum |  |
| 3652 | s-scc-ag | ug/l | ug/l | 1002 | 514 | 67% | name+unit+values | 0 | [0.9, 1, 1.2, 1.4, 1.6, 2, 2.5, 3.6, 6.4] |  | N[242];A[239];H[36] |  | S -Squamous cell carsinoma, antigeeni |  | Serum | Antigen |
| 3653 | u-lepnag |  |  | 4403 | 3877 | 100% | name | 100 |  |  | N[754];A[21] | POS <1%, NEG 91% | U -Legionella pneumophila, antigeeni |  | Urine |  |
| 3654 | u-pneumokokki,antigeeninosoitus |  |  | 755 | 609 | 100% | name | 100 |  |  | A[48] | POS 6%, NEG 92% |  |  | Urine |  |
| 3655 | u-ubg-o |  |  | 716 | 234 | 100% | name | 100 |  |  | N[110] | POS 4%, NEG 56% | U -Urobilinogeeni (kval) |  | Urine | Qualitative test (also semi-quantitative) |

