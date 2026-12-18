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
Here is group 1068 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3078 | -inabnhoho |  |  | 387 | 351 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 3079 | -inabrsnho |  |  | 432 | 348 | 100% | name | 100 |  |  | A[7] |  |  |  |  |  |
| 3080 | -inanhoho |  |  | 409 | 369 | 100% | name | 100 |  |  | A[70] | NEG 82% |  |  |  |  |
| 3081 | -inbnhoho |  |  | 411 | 370 | 100% | name | 100 |  |  | A[30] | NEG 92% |  |  |  |  |
| 3082 | -infah03 |  |  | 279 | 203 | 100% | name | 100 |  |  | N[6] |  |  |  |  |  |
| 3083 | -infah3 |  |  | 315 | 248 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  |
| 3084 | -infl.a |  |  | 220 | 211 | 100% | name | 100 |  |  |  | POS 20%, NEG 80% |  |  |  |  |
| 3085 | -infl.b |  |  | 220 | 211 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 3086 | -infrsv |  |  | 162 | 154 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 3087 | -infrsvnho |  |  | 173 | 159 | 100% | name | 100 |  |  | N[7];A[47] |  |  |  |  |  |
| 3088 | -ivf-bl |  |  | 195 | 177 | 100% | name | 100 |  |  | N[40] |  |  |  |  |  |
| 3089 | -ivf-et |  |  | 308 | 263 | 100% | name | 100 |  |  | N[136] |  |  |  |  | Special technique |
| 3090 | -pinf1ag |  |  | 235 | 185 | 100% | name | 100 |  |  | N[53] | NEG 94% |  |  |  |  |
| 3091 | -pinf2ag |  |  | 235 | 185 | 100% | name | 100 |  |  | N[53] | NEG 93% |  |  |  |  |
| 3092 | -pinf3ag |  |  | 235 | 185 | 100% | name | 100 |  |  | N[53] | NEG 94% |  |  |  |  |
| 3093 | b-igshm |  |  | 166 | 149 | 100% | name | 100 |  |  | N[65] |  |  |  | Blood |  |
| 3094 | b-inr-oma |  |  | 312 | 13 | 100% | name | 2.24 |  |  |  |  |  |  | Blood |  |
| 3095 | b-inr-pt | inr | inr | 390 | 375 | 89% | name+unit+values | 0 | [1, 1, 1, 1, 1.1, 1.1, 1.1, 1.2, 1.3] |  | A[26] |  |  |  | Blood |  |
| 3096 | bi-inflamm |  |  | 384 | 226 | 100% | name | 100 |  |  | N[233] |  |  |  | Bile |  |
| 3097 | cb-inr-hoi | inr | inr | 799 | 96 | 73% | name+unit+values | 0 | [1.9, 2.1, 2.2, 2.3, 2.5, 2.6, 2.8, 3, 3.4] |  |  |  |  |  | Capillary blood |  |
| 3098 | cb-inr-hoi |  |  | 292 | 94 | 27% | name+values | 1.37 | [1.9, 2.1, 2.2, 2.4, 2.5, 2.7, 2.9, 3.1, 3.5] |  |  |  |  |  | Capillary blood |  |
| 3099 | cb-inrati |  |  | 310 | 19 | 100% | name | 4.52 |  | AM[2,3] | N[204];H[56] |  |  |  | Capillary blood |  |
| 3100 | cb-inratio |  |  | 111 | 9 | 100% | name | 0 |  |  | H[22] |  |  |  | Capillary blood |  |
| 3101 | gds-15 |  |  | 136 | 98 | 100% | name | 83.09 |  |  |  |  |  | EKG, 15 kytkentää |  |  |
| 3102 | iga+g+m |  |  | 132 | 130 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 3103 | igehevonen | u/ml | u/ml | 129 | 122 | 20% | name+unit+values | 0 | [0.14, 0.18, 0.3, 0.42, 0.57, 0.95, 1.8, 2.7, 6.7] |  | H[72] |  |  |  |  |  |
| 3104 | igehevonen |  |  | 514 | 511 | 80% | name | 100 |  |  |  |  |  |  |  |  |
| 3105 | igekoira | u/ml | u/ml | 238 | 224 | 88% | name+unit+values | 0 | [0.16, 0.23, 0.34, 0.56, 0.8, 1.3, 2.2, 4.24, 8.59] |  | H[136] |  |  |  |  |  |
| 3106 | igekoivu | u/ml | u/ml | 241 | 236 | 84% | name+unit+values | 0 | [0.28, 0.74, 1.97, 3.4, 5.67, 7.2, 12, 20, 43.9] |  | H[169] |  |  |  |  |  |
| 3107 | igg-summa | g/l | g/l | 202 | 171 | 100% | name+unit+values | 0 | [7.03, 8.25, 9.41, 10.12, 10.91, 11.86, 12.9, 13.76, 16.25] |  | N[7] |  |  |  |  |  |
| 3108 | infliksimabi | mg/l | mg/l | 235 | 151 | 68% | name+unit+values | 0 | [3.12, 5.33, 6.93, 8.52, 10.1, 11.3, 13.2, 14.2, 17.3] |  |  |  |  |  |  |  |
| 3109 | infliksimabi |  |  | 112 | 94 | 32% | name | 100 |  |  |  |  |  |  |  |  |
| 3110 | no/an |  |  | 164 | 52 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 3111 | ns-infab/r |  |  | 181 | 174 | 100% | name | 100 |  |  |  |  |  |  | Nasal secretion |  |
| 3112 | ns-infab/rsv/maripoc |  |  | 106 | 106 | 100% | name | 100 |  |  |  |  |  |  | Nasal secretion |  |
| 3113 | p-iga+g+m |  |  | 376 | 318 | 100% | name | 100 |  |  | N[21] |  |  |  | Plasma |  |
| 3114 | p-inr | form | form | 229 | 25 | 0% | name+unit | 0 |  |  |  |  |  |  | Plasma |  |
| 3115 | p-inr | inr | inr | 1170946 | 50327 | 99% | name+unit+values | 0 | [1.5, 1.9, 2.1, 2.3, 2.4, 2.6, 2.7, 3, 3.3] | AF[2,3] AM[2,3] MF[2,3] MM[2,3.5] | N[39049];A[230470];AA[45];L[107874];H[77827];HH[968] |  |  |  | Plasma |  |
| 3116 | p-inr | ng | ng | 382 | 38 | 0% | name+unit | 0 |  |  | A[67] |  |  |  | Plasma |  |
| 3117 | p-inr |  |  | 10278 | 6206 | 1% | name | 100 |  | AF[2,3.5] AM[2,3] | N[126];A[1233];L[249];H[46];HH[185] | ABOVE 5%, BELOW 10% |  |  | Plasma |  |
| 3118 | p-inr-avh |  |  | 257 | 156 | 100% | name+values | 5.06 | [1, 1, 1, 1, 1.1, 2, 2.4, 2.8, 3.2] |  |  |  |  |  | Plasma |  |
| 3119 | p-inr-oma |  |  | 354 | 53 | 100% | name | 2.26 |  |  |  |  |  |  | Plasma |  |
| 3120 | p-inr-poc |  |  | 401 | 53 | 97% | name | 29.93 |  |  | A[31] |  |  |  | Plasma |  |
| 3121 | p-inr-pt | inr | inr | 333 | 61 | 76% | name+unit+values | 0 | [1.3, 1.8, 2, 2.2, 2.4, 2.5, 2.7, 2.9, 3.4] |  | A[129] |  |  |  | Plasma |  |
| 3122 | p-inr-pt |  |  | 108 | 28 | 24% | name | 25 |  |  | A[45] |  |  |  | Plasma |  |
| 3123 | p-inr-ttr |  |  | 279 | 146 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |
| 3124 | p-inrhoit |  |  | 383 | 30 | 100% | name | 0 |  |  | A[100] |  |  |  | Plasma |  |
| 3125 | p-nfl | ng/l | ng/l | 114 | 103 | 91% | name+unit+values | 0 | [7, 8.7, 11, 13.9, 16.8, 20.7, 24.5, 37.8, 61.9] |  | N[23];H[13] |  |  |  | Plasma |  |
| 3126 | ps-inr |  |  | 319 | 14 | 100% | name | 5.02 |  |  |  |  |  |  | Pharyngeal secretion |  |
| 3127 | pt-ivfal |  |  | 165 | 107 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 3128 | pt-rinoman |  |  | 283 | 281 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 3129 | s-iga+g+m |  |  | 173 | 171 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 3130 | s-ige2pöl | u/ml | u/ml | 504 | 460 | 77% | name+unit+values | 0 | [0.01, 0.02, 0.03, 0.04, 0.07, 0.16, 0.77, 3.6, 10] |  | N[18];A[170] |  |  |  | Serum |  |
| 3131 | s-ige2pöl |  |  | 152 | 144 | 23% | name+values | 36.84 | [0.01, 0.05, 0.16, 0.35, 0.57, 1.31, 4.83, 16.2, 25.2] | AF[,0.35] AM[,0.35] | A[62] | BELOW 34% |  |  | Serum |  |
| 3132 | s-ige2ruo | u/ml | u/ml | 405 | 385 | 77% | name+unit+values | 0 | [0.01, 0.02, 0.03, 0.05, 0.08, 0.09, 0.13, 0.19, 0.4] |  | N[21];A[47] |  |  |  | Serum |  |
| 3133 | s-ige2ruo |  |  | 120 | 116 | 23% | name+values | 48.33 | [0.02, 0.04, 0.05, 0.06, 0.11, 0.21, 0.47, 0.52, 1.15] | AF[,0.35] AM[,0.35] | A[22] | BELOW 47% |  |  | Serum |  |
| 3134 | s-ige3pöl |  |  | 198 | 182 | 100% | name | 100 |  |  | N[10] |  |  |  | Serum |  |
| 3135 | s-igesiru |  |  | 179 | 174 | 100% | name | 100 |  |  | N[26] |  |  |  | Serum |  |
| 3136 | s-igf-1 | nmol/l | nmol/l | 135 | 93 | 85% | name+unit+values | 0 | [8, 10, 12, 14, 17, 19, 22, 25, 33] | AF[6,23] AM[6,23] | A[22] |  |  |  | Serum |  |
| 3137 | s-iglcvex |  |  | 189 | 137 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 3138 | s-infacf | titre | titre | 321 | 281 | 30% | name+unit+values | 0 | [8, 8, 8, 8, 8, 8, 16, 16, 32] |  | N[7] |  |  |  | Serum |  |
| 3139 | s-infacf |  |  | 743 | 648 | 70% | name | 96.1 |  |  | N[32] | BELOW 91% |  |  | Serum |  |
| 3140 | s-infbcf | titre | titre | 595 | 518 | 57% | name+unit+values | 0 | [8, 8, 8, 8, 8, 16, 16, 16, 32] |  | N[12] |  |  |  | Serum |  |
| 3141 | s-infbcf |  |  | 455 | 396 | 43% | name | 89.89 |  |  | N[26] | BELOW 84% |  |  | Serum |  |
| 3142 | s-infliks | mg/l | mg/l | 951 | 352 | 75% | name+unit+values | 0 | [1.8, 2.9, 4.4, 5.5, 6.6, 8, 10, 13, 19] |  |  |  |  |  | Serum |  |
| 3143 | s-infliks |  |  | 310 | 178 | 25% | name+values | 30.97 | [1.3, 2.3, 3.1, 4.3, 5.2, 6.3, 7.1, 7.9, 9.1] |  |  | BELOW 13% |  |  | Serum |  |
| 3144 | s-ivfseul |  |  | 168 | 117 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 3145 | s-nfl | ng/l | ng/l | 120 | 113 | 100% | name+unit+values | 0 | [8.75, 12.4, 13.5, 16.6, 21.2, 24.6, 28.4, 40.2, 64.2] |  | N[85];H[22] |  |  |  | Serum |  |

