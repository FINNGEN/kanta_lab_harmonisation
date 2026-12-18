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
Here is group 1102 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4538 | -calpro | mg/l | mg/l | 368 | 226 | 86% | name+unit+values | 0 | [0.1, 0.28, 0.83, 2.6, 7.09, 15.39, 36.48, 72.7, 215.8] |  | N[39] |  |  |  |  |  |
| 4539 | as-prot | g/l | g/l | 1040 | 799 | 72% | name+unit+values | 0.1 | [7.1, 11.9, 16.6, 23.6, 28, 32.6, 36.5, 39.3, 44] | AF[0,30] AM[0,30] | N[262];A[179] |  | As-Proteiini |  | Ascitic fluid |  |
| 4540 | as-prot |  |  | 409 | 302 | 28% | name | 83.62 |  | AF[,30] AM[,30] | N[148];A[9] | BELOW 73% | As-Proteiini |  | Ascitic fluid |  |
| 4541 | b-mxa | ug/l | ug/l | 440 | 336 | 55% | name+unit+values | 0.91 | [40, 100, 210, 300, 420, 500, 580, 650, 730] |  | N[20] |  | B -MxA -proteiini |  | Blood |  |
| 4542 | b-mxa |  |  | 358 | 310 | 45% | name | 97.77 |  |  | N[11] | ABOVE 79%, BELOW 15% | B -MxA -proteiini |  | Blood |  |
| 4543 | du-prot | g | g/24h | 6031 | 2567 | 27% | name+unit+values | 0.96 | [0.12, 0.2, 0.34, 0.5, 0.8, 1.19, 1.7, 2.52, 4.11] | AF[,0.1] AM[,0.1] | N[55];A[5251];H[131] |  | dU-Proteiini |  | 24-hour urine |  |
| 4544 | du-prot | g/24h | g/24h | 147 | 98 | 1% | name+unit+values | 0 | [0.09, 0.14, 0.19, 0.25, 0.47, 0.78, 1.02, 1.66, 2.9] |  | A[48];H[63] |  | dU-Proteiini |  | 24-hour urine |  |
| 4545 | du-prot | mg | mg | 11113 | 4279 | 49% | name+unit+values | 0 | [99, 153, 252, 412, 652, 1007, 1580, 2523, 4354] | AF[0,140] AM[0,140] | N[217];A[7283];H[2015];HH[29] |  | dU-Proteiini |  | 24-hour urine |  |
| 4546 | du-prot | mg/24h | mg/24h | 204 | 97 | 1% | name+unit+values | 0 | [78, 113, 237, 384, 598, 968, 1308, 1719, 3427] | AF[,100] AM[,100] | N[13];A[132];H[22] |  | dU-Proteiini |  | 24-hour urine |  |
| 4547 | du-prot |  |  | 4980 | 2574 | 22% | name | 100 |  | AF[0,100] AM[0,100] | N[314];A[735];H[53] | ABOVE <1%, BELOW 31% | dU-Proteiini |  | 24-hour urine |  |
| 4548 | du-proteiini | g | g | 277 | 137 | 41% | name+unit+values | 0 | [0.12, 0.23, 0.41, 0.72, 0.98, 1.46, 2.18, 3.32, 4.48] |  | A[243] |  |  |  | 24-hour urine |  |
| 4549 | du-proteiini | mg | mg | 270 | 174 | 40% | name+unit+values | 0 | [109, 176, 285, 424, 673, 1170, 1593, 2900, 4700] | AF[0,140] AM[0,140] | N[32];A[175];H[54] |  |  |  | 24-hour urine |  |
| 4550 | du-proteiini |  |  | 131 | 102 | 19% | name | 100 |  |  | A[8] | BELOW 14% |  |  | 24-hour urine |  |
| 4551 | f-kalprotektiini | ug/g | ug/g | 1704 | 1246 | 91% | name+unit+values | 0 | [18, 27, 39, 56, 75, 104, 157, 249, 503] | AF[0,100] AM[0,100] | N[457];A[457];H[240] |  |  |  | Feces |  |
| 4552 | f-kalprotektiini |  |  | 161 | 152 | 9% | name | 100 |  | AF[0,100] AM[0,100] | N[129];H[6] | ABOVE 6%, BELOW 88% |  |  | Feces |  |
| 4553 | f-projekti |  |  | 476 | 149 | 100% | name | 100 |  |  | N[47] |  |  |  | Feces |  |
| 4554 | fs-lipo(a) | mg/l | mg/l | 1013 | 906 | 85% | name+unit+values | 0.3 | [30, 50, 70, 92, 131, 193, 320, 516, 790] | AF[,300] AM[,300] | N[421];A[35];H[173] |  | fS-Lipoproteiini (a) |  | Fasting serum |  |
| 4555 | fs-lipo(a) |  |  | 176 | 166 | 15% | name | 96.02 |  |  | N[45] | BELOW 81% | fS-Lipoproteiini (a) |  | Fasting serum |  |
| 4556 | li-prot | g/l | g/l | 233 | 206 | 1% | name+unit+values | 0 | [0.25, 0.29, 0.33, 0.36, 0.4, 0.48, 0.54, 0.64, 1.03] |  | A[100] |  | Li-Proteiini |  | Cerebrospinal fluid |  |
| 4557 | li-prot | mg/l | mg/l | 16561 | 12108 | 94% | name+unit+values | 0.1 | [215, 270, 315, 357, 400, 453, 526, 637, 920] | AF[250,450] AM[250,620] MF[150,450] MM[150,450] | N[2823];A[4241];L[272];H[991] |  | Li-Proteiini |  | Cerebrospinal fluid |  |
| 4558 | li-prot |  |  | 769 | 675 | 4% | name+values | 56.44 | [242, 288, 330, 371, 408, 435, 507, 593, 790] | AF[150,450] AM[200,600] | N[9];A[136];L[9];H[23] | ABOVE 2%, BELOW 1% | Li-Proteiini |  | Cerebrospinal fluid |  |
| 4559 | li-proteiini | mg/l | mg/l | 171 | 162 | 96% | name+unit+values | 0 | [289, 322, 355, 388, 432, 478, 549, 666, 827] |  | A[37] |  |  |  | Cerebrospinal fluid |  |
| 4560 | p-lipoa1 | g/l | g/l | 446 | 439 | 100% | name+unit+values | 0.22 | [1.23, 1.34, 1.44, 1.52, 1.6, 1.68, 1.76, 1.87, 2.05] | AF[1.4,] AM[1.2,] | N[301];A[32];L[27] |  | P -Lipoproteiini, apo A1 |  | Plasma |  |
| 4561 | p-lipoproteiinienbjaa1-suhde |  |  | 252 | 251 | 100% | name+values | 1.98 | [0.32, 0.38, 0.42, 0.46, 0.5, 0.55, 0.61, 0.66, 0.76] |  | N[191] |  |  |  | Plasma |  |
| 4562 | p-prl | mu/l | mu/l | 10969 | 6514 | 98% | name+unit+values | 0 | [139, 185, 223, 260, 305, 361, 435, 568, 902] | AF[102,496] AM[86,324] MF[102,496] | N[872];A[3035];L[63];H[441];HH[29] |  | P -Prolaktiini |  | Plasma |  |
| 4563 | p-prl |  |  | 173 | 132 | 2% | name | 100 |  | AF[102,496] | A[52] | BELOW 39% | P -Prolaktiini |  | Plasma |  |
| 4564 | p-prolaktiini | mu/l | mu/l | 462 | 377 | 100% | name+unit+values | 0 | [130, 166, 214, 245, 281, 326, 399, 519, 826] | AF[102,496] AM[86,324] | N[150];A[104];L[8];H[39] |  |  |  | Plasma |  |
| 4565 | p-prot | g/l | g/l | 378 | 191 | 98% | name+unit+values | 0 | [55, 60, 63, 66, 67, 69, 70, 73, 78] | AF[62,78] AM[62,78] | N[81];A[139] |  |  | Proteiini | Plasma |  |
| 4566 | p-proteiinic | % | % | 217 | 208 | 96% | name+unit+values | 0 | [86, 96, 103, 108, 113, 117, 124, 138, 146] |  | N[9];A[44] |  |  |  | Plasma |  |
| 4567 | p-ps | % | % | 1650 | 1581 | 79% | name+unit+values | 0.06 | [65, 77, 83, 90, 96, 101, 109, 116, 130] | AF[57,103] AM[72,139] MF[57,103] | N[20];A[468];L[9];H[18] |  | P -Proteiini S |  | Plasma | Basic screening |
| 4568 | p-ps |  |  | 443 | 425 | 21% | name+values | 28.67 | [68, 79, 88, 94, 100, 107, 113, 121, 132] | AF[57,103] AM[72,139] | A[119];L[30];H[16] |  | P -Proteiini S |  | Plasma | Basic screening |
| 4569 | pd-prot | g/l | g/l | 718 | 137 | 87% | name+unit+values | 0.56 | [0.38, 0.5, 0.65, 0.82, 1.12, 1.57, 2.5, 2.9, 3.8] |  | A[198] |  | Pd-Proteiini |  | Peritoneal dialysis fluid |  |
| 4570 | pd-prot |  |  | 103 | 42 | 13% | name | 100 |  |  | N[16] | BELOW 77% | Pd-Proteiini |  | Peritoneal dialysis fluid |  |
| 4571 | pf-proteiini | g/l | g/l | 114 | 87 | 75% | name+unit+values | 0 | [21.8, 25.9, 28, 31.8, 35, 38, 40.5, 45.7, 49] |  | A[35] |  |  |  | Pleural fluid |  |
| 4572 | projekti1 |  |  | 160 | 30 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 4573 | prolaktiini | mu/l | mu/l | 158 | 129 | 100% | name+unit+values | 0 | [155, 210, 241, 276, 315, 380, 521, 725, 1235] | AF[102,496] AM[86,324] | N[35];A[47];H[12] |  |  |  |  |  |
| 4574 | s-apolipoproteiinia1 | g/l | g/l | 267 | 245 | 100% | name+unit+values | 0 | [1.3, 1.4, 1.4, 1.5, 1.6, 1.6, 1.7, 1.8, 2] | AF[1.3,2.1] AM[1.1,2.1] | N[248];L[11];H[8] |  |  |  | Serum |  |
| 4575 | s-apolipoproteiinib | g/l | g/l | 267 | 245 | 100% | name+unit+values | 0 | [0.6, 0.7, 0.7, 0.8, 0.8, 0.9, 0.9, 1, 1.1] | AF[0.6,1.3] AM[0.6,1.4] | N[250] |  |  |  | Serum |  |
| 4576 | s-glykoproteiininasetylaatio | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.75, 0.79, 0.81, 0.83, 0.85, 0.88, 0.9, 0.93, 1.01] | AF[0.5,1.1] AM[0.5,1.1] | N[261];H[6] |  |  |  | Serum |  |
| 4577 | s-he4proteiini | pmol/l | pmol/l | 424 | 352 | 100% | name+unit+values | 0 | [41, 48, 54, 61, 67, 77, 95, 122, 286] |  | N[104] |  |  |  | Serum |  |
| 4578 | s-lipoa1 | g/l | g/l | 23142 | 20971 | 99% | name+unit+values | 0 | [1.2, 1.3, 1.4, 1.4, 1.5, 1.5, 1.6, 1.7, 1.8] | AF[1.3,2.1] AM[1.1,2.1] | N[21576];L[1060];H[360] |  | S -Lipoproteiini, apo A1 |  | Serum |  |
| 4579 | s-lipoa1 |  |  | 137 | 128 | 1% | name | 100 |  |  |  |  | S -Lipoproteiini, apo A1 |  | Serum |  |
| 4580 | s-lipob | g/l | g/l | 23143 | 20972 | 99% | name+unit+values | 0 | [0.6, 0.7, 0.7, 0.8, 0.8, 0.9, 1, 1, 1.2] | AF[0.6,1.3] AM[0.6,1.4] | N[21552];L[1065];H[380] |  | S -Lipoproteiini, apo B |  | Serum |  |
| 4581 | s-lipob |  |  | 137 | 128 | 1% | name | 100 |  |  |  |  | S -Lipoproteiini, apo B |  | Serum |  |
| 4582 | s-lipoprota1,b,b/a1 |  |  | 192 | 176 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 4583 | s-plasmaproteiinia | mu/l | mu/l | 368 | 346 | 100% | name+unit+values | 0 | [226, 383, 525, 634, 761, 910, 1121, 1432, 2177] |  |  |  |  |  | Serum |  |
| 4584 | s-proteiini | g/l | g/l | 2108 | 1125 | 95% | name+unit+values | 0 | [57, 60.4, 63.5, 66, 67.5, 69, 71, 73, 77] | AF[62,78] AM[62,78] | N[291];A[600];L[53];H[17] |  |  |  | Serum |  |
| 4585 | s-proteiini |  |  | 105 | 101 | 5% | name+values | 2.86 | [62, 64, 66, 68, 68, 70, 72, 73, 74] | AF[62,78] | N[87] |  |  |  | Serum |  |
| 4586 | s-s100 | ug/l | ug/l | 277 | 118 | 94% | name+unit+values | 0.72 | [0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.11, 0.16, 0.26] |  | N[28];A[67];H[11] |  | S -Proteiini S100 |  | Serum |  |
| 4587 | se-prot | g/l | g/l | 196 | 149 | 78% | name+unit+values | 0 | [19.1, 23.2, 25.5, 27.2, 29.3, 33.1, 36.7, 42.1, 46.7] |  | N[47] |  | Se-Proteiini |  | Secretion |  |
| 4588 | u-proteiini | mg/l | mg/l | 525 | 140 | 63% | name+unit+values | 0 | [76, 92, 112, 133, 157, 194, 237, 312, 512] | AF[0,200] | N[19];A[199] |  |  |  | Urine |  |
| 4589 | u-proteiini |  |  | 247 | 97 | 30% | name | 100 |  | AF[,0.1] | N[41] | NEG 11%, BELOW 24% |  |  | Urine |  |

