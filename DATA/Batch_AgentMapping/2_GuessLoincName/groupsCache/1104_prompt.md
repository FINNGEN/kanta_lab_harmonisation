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
Here is group 1104 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4641 | -influenssaavirusantigeeni,vieritutkimus |  |  | 118 | 108 | 100% | name | 100 |  |  |  | NEG 86% |  |  |  |  |
| 4642 | -kalium,vieritutkimus | mmol/l | mmol/l | 142 | 123 | 100% | name+unit+values | 0 | [3.5, 3.6, 3.8, 3.8, 4, 4.1, 4.1, 4.3, 4.6] |  | A[9] |  |  |  |  |  |
| 4643 | -kreatiniini,vieritutkimus | umol/l | umol/l | 142 | 123 | 100% | name+unit+values | 0 | [60, 67, 74, 81, 90, 100, 109, 119, 137] |  | A[65] |  |  |  |  |  |
| 4644 | -natrium,vieritutkimus | mmol/l | mmol/l | 142 | 123 | 100% | name+unit+values | 0 | [135, 136, 138, 139, 139, 140, 141, 142, 142] |  | A[30] |  |  |  |  |  |
| 4645 | ab-hb-vt | g/l | g/l | 225 | 144 | 100% | name+unit+values | 0 | [112, 121, 131, 136, 140, 145, 151, 157, 167] |  | A[80] |  |  | Hemoglobiini, vieritutkimus | Arterial blood |  |
| 4646 | b-eryt-vt | e12/l | e12/l | 264 | 239 | 100% | name+unit+values | 0.38 | [3.51, 3.86, 4.08, 4.26, 4.44, 4.6, 4.72, 4.86, 5.07] |  | N[187] |  | B -Erytrosyytit, vieritutkimus |  | Blood |  |
| 4647 | b-kalium,vieritutkimus | mmol/l | mmol/l | 445 | 266 | 100% | name+unit+values | 0 | [3.4, 3.7, 3.8, 3.9, 4.1, 4.2, 4.3, 4.5, 4.9] |  | A[59] |  |  |  | Blood |  |
| 4648 | b-krea-vt | mmol/l | mmol/l | 155 | 114 | 9% | name+unit+values | 0 | [56, 62, 71, 79, 85, 89, 96, 114, 144] | AF[50,90] AM[60,100] | N[93];L[13];H[49] |  | B -Kreatiniini, vieritutkimus |  | Blood |  |
| 4649 | b-krea-vt | umol/l | umol/l | 1513 | 1091 | 90% | name+unit+values | 0 | [56, 63, 69, 75, 82, 89, 100, 119, 162] |  | N[912];L[108];H[493] |  | B -Kreatiniini, vieritutkimus |  | Blood |  |
| 4650 | b-laktaatti,vieritutkimus | mmol/l | mmol/l | 474 | 278 | 100% | name+unit+values | 0 | [0.8, 0.9, 1, 1.2, 1.3, 1.5, 1.8, 2.2, 2.9] | AF[0.5,1.7] AM[0.5,1.7] | N[29];A[81];H[10] |  |  |  | Blood |  |
| 4651 | b-leuk-vt | e9/l | e9/l | 5662 | 3607 | 97% | name+unit+values | 0 | [4.9, 5.7, 6.4, 6.9, 7.6, 8.3, 9.1, 10.3, 12.1] | AF[3.4,8.2] AM[3.4,8.2] | N[1425];A[641];L[38];H[807] |  | B -Leukosyytit, vieritutkimus |  | Blood |  |
| 4652 | b-leuk-vt | ng/l | ng/l | 134 | 76 | 2% | name+unit+values | 0 | [4.8, 5.9, 6.6, 7.6, 8, 8.8, 9.7, 10.4, 12.3] |  |  |  | B -Leukosyytit, vieritutkimus |  | Blood |  |
| 4653 | b-leukosyytit,vieritutkimus |  |  | 378 | 287 | 100% | name+values | 0.53 | [4.8, 5.8, 6.5, 7.3, 8.1, 8.9, 10, 11.5, 13.3] | AF[3.2,8.2] AM[3.2,8.2] | N[26];A[25] |  |  |  | Blood |  |
| 4654 | b-natrium,vieritutkimus | mmol/l | mmol/l | 448 | 265 | 100% | name+unit+values | 0 | [132, 135, 137, 139, 140, 141, 142, 143, 145] |  | A[133] |  |  |  | Blood |  |
| 4655 | b-neut-vt | e9/l | e9/l | 247 | 222 | 94% | name+unit+values | 0.4 | [2.8, 3.3, 3.8, 4.5, 5.1, 5.7, 6.4, 7.7, 8.6] |  | N[178] |  | B -Neutrofiilit, vieritutkimus |  | Blood |  |
| 4656 | b-neutrofiili,erillistutkimuksena | e9/l | e9/l | 38236 | 5922 | 100% | name+unit+values | 0 | [1.17, 1.78, 2.31, 2.81, 3.36, 4.01, 4.82, 6, 8.33] | AF[1.5,6.7] AM[1.5,6.7] | N[26230];A[11741] |  |  |  | Blood |  |
| 4657 | b-neutrofiili,erillistutkimuksena |  |  | 140 | 94 | 0% | name | 100 |  | AF[1.5,6.7] |  |  |  |  | Blood |  |
| 4658 | b-neutrofiilit,vieritutkimus |  |  | 200 | 168 | 100% | name+values | 0.5 | [2.7, 3.3, 4, 4.9, 6.1, 7.1, 8.8, 10.2, 14.2] |  |  |  |  |  | Blood |  |
| 4659 | b-perusverenkuva,minidiff,vieritutkimus |  |  | 198 | 185 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 4660 | b-tni-vt |  |  | 278 | 203 | 76% | name | 100 |  |  |  | NEG 3%, BELOW 93% | B -Troponiini I, vieritutkimus |  | Blood |  |
| 4661 | b-tnt-vt | ng/l | ng/l | 256 | 171 | 4% | name+unit+values | 1.95 | [42, 44, 46, 51, 55, 62, 82, 127, 235] | AF[,50] AM[,50] | N[22];A[133];H[26] |  | B -Troponiini T, vieritutkimus |  | Blood |  |
| 4662 | b-tnt-vt |  |  | 6104 | 4888 | 96% | name+values | 97.84 | [41, 47, 51, 53, 60, 71, 86, 116, 172] |  | N[2282];A[36] | NEG <1%, BELOW 45% | B -Troponiini T, vieritutkimus |  | Blood |  |
| 4663 | b-trom-vt | e9/l | e9/l | 262 | 237 | 100% | name+unit+values | 0.38 | [148, 170, 185, 205, 224, 244, 261, 284, 336] |  | N[217];L[28];H[17] |  | B -Trombosyytit, vieritutkimus |  | Blood |  |
| 4664 | b-troponiinitosoitus |  |  | 106 | 91 | 100% | name | 100 |  |  |  | BELOW 100% |  |  | Blood |  |
| 4665 | fb-leukosyytitpvk:nosatutkimus | e9/l | e9/l | 336 | 236 | 100% | name+unit+values | 0 | [4.4, 4.9, 5.3, 5.7, 5.9, 6.2, 6.8, 7.4, 8.5] | AF[3.4,8.2] AM[3.4,8.2] | N[296];A[40] |  |  |  | Fasting blood; Foreign body / implant |  |
| 4666 | hemoglobiini,vieritutkimus | g/l | g/l | 176 | 122 | 79% | name+unit+values | 0 | [97, 108, 120, 127, 135, 140, 144, 149, 157] | AF[117,155] | N[112] |  |  |  |  |  |
| 4667 | kalium,pikatutkimus |  |  | 264 | 156 | 100% | name+values | 0.38 | [3.4, 3.7, 3.8, 3.8, 3.9, 4, 4.1, 4.2, 4.4] |  | L[27] |  |  |  |  |  |
| 4668 | kalsium,osatutkimus(p-ca) | mmol/l | mmol/l | 167 | 140 | 100% | name+unit+values | 0 | [2.26, 2.3, 2.32, 2.34, 2.37, 2.38, 2.41, 2.43, 2.47] | AF[2.15,2.51] AM[2.15,2.51] | N[156];A[11] |  |  |  |  |  |
| 4669 | kreatiniini,pikatutkimus |  |  | 313 | 155 | 100% | name+values | 16.93 | [56, 62, 66, 71, 76, 82, 91, 105, 123] |  | L[16];H[63] |  |  |  |  |  |
| 4670 | kreatiniiniverestä,vieritutkimuksena |  |  | 104 | 84 | 100% | name+values | 2.88 | [54, 67, 70, 77, 87, 96, 114, 138, 173] |  | N[13] |  |  |  |  |  |
| 4671 | l-lymfosyytit-osuus,vieritutkimus | % | % | 195 | 183 | 100% | name+unit+values | 0 | [12, 16, 20, 22, 24, 27, 31, 34, 38] | AF[20,45] | N[131];L[58];H[6] |  |  |  | Leukocyte |  |
| 4672 | l-mxd-osuus,vieritutkimus | % | % | 195 | 183 | 100% | name+unit+values | 0 | [5, 6.4, 8, 9, 9, 10, 11, 12, 14] | AF[2,12] | N[158];H[37] |  |  |  | Leukocyte |  |
| 4673 | l-neutrofiilit-osuus,vieritutkimus | % | % | 193 | 181 | 100% | name+unit+values | 0 | [51, 55, 60, 64, 67, 69, 71, 75, 79] | AF[40,75] | N[154] |  |  |  | Leukocyte |  |
| 4674 | li-laktaatti,päivystystutkimus | mmol/l | mmol/l | 113 | 84 | 100% | name+unit+values | 0 | [1.4, 1.5, 1.6, 1.8, 2, 2.2, 2.5, 2.9, 3.8] |  | N[36];A[11];H[14] |  |  |  | Cerebrospinal fluid |  |
| 4675 | natrium,pikatutkimus |  |  | 265 | 157 | 100% | name+values | 0 | [134, 136, 138, 139, 140, 140, 141, 142, 142] |  | L[54] |  |  |  |  |  |
| 4676 | nestearvot,pikatutkimus |  |  | 263 | 155 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 4677 | p-kalium,pikatutkimus | mmol/l | mmol/l | 192 | 158 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.5] |  | N[156];L[14] |  |  |  | Plasma |  |
| 4678 | p-kalium,vieritutkimus | mmol/l | mmol/l | 292 | 171 | 75% | name+unit+values | 0 | [3.5, 3.6, 3.8, 3.9, 4, 4.2, 4.3, 4.4, 4.8] | AF[3.5,4.8] AM[3.5,4.8] | N[169];A[41] |  |  |  | Plasma |  |
| 4679 | p-kreatiniini,pikatutkimus | umol/l | umol/l | 192 | 158 | 100% | name+unit+values | 0 | [62, 68, 75, 80, 86, 91, 95, 103, 121] |  | N[119];A[8];H[53] |  |  |  | Plasma |  |
| 4680 | p-kreatiniini,vieritutkimus | umol/l | umol/l | 253 | 150 | 77% | name+unit+values | 0 | [50, 59, 65, 70, 78, 86, 99, 124, 158] | AF[50,90] AM[60,100] | N[114];A[85];H[16] |  |  |  | Plasma |  |
| 4681 | p-natrium,pikatutkimus | mmol/l | mmol/l | 191 | 158 | 100% | name+unit+values | 0 | [137, 138, 139, 140, 140, 141, 142, 142, 143] |  | N[154];L[14] |  |  |  | Plasma |  |
| 4682 | p-natrium,vieritutkimus | mmol/l | mmol/l | 308 | 176 | 79% | name+unit+values | 0 | [131, 135, 138, 139, 140, 141, 142, 143, 144] | AF[137,144] AM[137,144] | N[131];A[82];L[18] |  |  |  | Plasma |  |
| 4683 | p-nestearvot,pikatutkimus |  |  | 192 | 159 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |
| 4684 | p-nestearvot,vieritutkimus |  |  | 452 | 316 | 100% | name | 95.35 |  |  | N[177] |  |  |  | Plasma |  |
| 4685 | p-troponiinit,pikatutkimus | ng/l | ng/l | 179 | 109 | 12% | name+unit+values | 0 | [43, 44, 46, 49, 55, 61, 78, 102, 236] | AF[,50] AM[,50] | N[70];H[76] |  |  |  | Plasma |  |
| 4686 | p-troponiinit,pikatutkimus |  |  | 1309 | 938 | 88% | name | 100 |  | AF[,50] AM[,50] | N[1086] | BELOW 99% |  |  | Plasma |  |
| 4687 | p-troponiinit,vieritesti | ng/l | ng/l | 117 | 76 | 13% | name+unit+values | 0 | [41, 43, 45, 47, 52, 64, 82, 101, 202] |  | A[8];H[54] |  |  |  | Plasma |  |
| 4688 | p-troponiinit,vieritesti |  |  | 753 | 539 | 87% | name | 100 |  |  |  | BELOW 100% |  |  | Plasma |  |
| 4689 | p-troponiinit,vieritutkimus |  |  | 405 | 318 | 92% | name | 96.79 |  | AF[0,50] AM[0,50] | N[161] | BELOW 94% |  |  | Plasma |  |
| 4690 | p-troponiinit,vieritutkimus,plasmasta |  |  | 309 | 245 | 100% | name | 89 |  |  |  | BELOW 88% |  |  | Plasma |  |
| 4691 | p-troponiinit:nosoituskoe |  |  | 469 | 394 | 90% | name | 100 |  | AF[0,40] AM[0,40] | N[434] | BELOW 98% |  |  | Plasma |  |
| 4692 | pf-laktaatti,päivystystutkimus | mmol/l | mmol/l | 179 | 142 | 100% | name+unit+values | 0 | [1.1, 1.2, 1.4, 1.7, 2.2, 2.9, 3.6, 4.7, 8] |  | N[26];A[30];H[55] |  |  |  | Pleural fluid |  |
| 4693 | rsvnhom10,vieritutkimus |  |  | 400 | 381 | 100% | name | 100 |  |  |  | NEG 96% |  |  |  |  |
| 4694 | s-akuutinhepatiittib-viruksentutkimuspaketti |  |  | 164 | 153 | 100% | name | 100 |  |  |  | NEG 52% |  |  | Serum |  |
| 4695 | s-hepatiittib-virustutkimus |  |  | 201 | 180 | 100% | name | 100 |  |  | N[37] |  |  |  | Serum |  |
| 4696 | troponiinimääritys,tk:ntekemä |  |  | 192 | 155 | 100% | name | 83.85 |  |  | N[35] | BELOW 84% |  |  |  |  |
| 4697 | troponiinit,pikatutkimus |  |  | 168 | 119 | 93% | name | 100 |  |  |  |  |  |  |  |  |
| 4698 | troponiinit,vieritutkimus |  |  | 178 | 144 | 92% | name | 96.63 |  |  |  | BELOW 93% |  |  |  |  |
| 4699 | u-erytrosyytit(kval),osatutkimus |  |  | 211 | 82 | 100% | name | 79.15 |  |  | N[154];A[57] | POS 27%, NEG 73% |  |  | Urine |  |
| 4700 | u-erytrosyytit,osatutkimus | e6/l | e6/l | 120 | 91 | 100% | name+unit+values | 0 | [3.7, 5.5, 7.8, 10.4, 13.5, 16.5, 21.2, 36.8, 82.5] |  | N[19];A[37] |  |  |  | Urine |  |
| 4701 | u-ketoaineet,vieritutkimus |  |  | 358 | 301 | 100% | name | 94.97 |  |  |  | POS 9%, NEG 66% |  |  | Urine |  |
| 4702 | vb-hb-vt | g/l | g/l | 789 | 483 | 62% | name+unit+values | 0 | [111, 125, 132, 138, 143, 147, 152, 159, 166] |  | A[289] |  |  | Hemoglobiini, vieritutkimus | Venous blood |  |
| 4703 | vb-hb-vt |  |  | 417 | 334 | 33% | name+values | 0.24 | [109, 122, 129, 133, 136, 139, 144, 150, 156] |  |  |  |  | Hemoglobiini, vieritutkimus | Venous blood |  |
| 4704 | vb-k-vt |  |  | 378 | 299 | 100% | name+values | 0 | [3.4, 3.6, 3.8, 3.9, 4, 4.1, 4.3, 4.4, 4.6] |  |  |  |  | Kalium, vieritutkimus | Venous blood |  |
| 4705 | vb-krea-vt |  |  | 123 | 105 | 100% | name+values | 0 | [60, 65, 71, 78, 81, 89, 99, 110, 131] |  |  |  |  | Kreatiniini, vieritutkimus | Venous blood |  |
| 4706 | vb-na-vt |  |  | 379 | 301 | 100% | name+values | 0 | [131, 135, 136, 138, 139, 139, 140, 141, 142] |  |  |  |  | Natrium, vieritutkimus | Venous blood |  |

