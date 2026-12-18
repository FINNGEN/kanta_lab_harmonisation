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
Here is group 12 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 430 | -mi-2a |  |  | 874 | 765 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 431 | -mi-2b |  |  | 874 | 765 | 100% | name | 100 |  |  | A[12] | NEG 98% |  |  |  |  |
| 432 | -omactgc |  |  | 606 | 360 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 433 | ab-hb02sat | % | % | 749 | 283 | 99% | name+unit+values | 0 | [90, 93, 95, 96.2, 97.3, 98, 98.9, 99, 99.7] |  | A[424] |  |  |  | Arterial blood |  |
| 434 | ab-o2sat | % | % | 270140 | 19523 | 100% | name+unit+values | 0 | [92.2, 94.3, 95.5, 96.4, 97.2, 97.8, 98.5, 99, 99.7] | AF[95,98.5] AM[95,98.5] MF[95,98.5] MM[95,98.5] | N[126066];A[835];L[66530];H[76190] |  |  |  | Arterial blood |  |
| 435 | b-hb-co. | % | % | 1009 | 238 | 99% | name+unit+values | 0 | [1, 1.4, 1.6, 1.8, 1.9, 2.1, 2.3, 2.5, 2.9] |  | A[74] |  |  |  | Blood |  |
| 436 | b-hb-met. | % | % | 1016 | 242 | 99% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1.1, 1.1, 1.2, 1.3, 1.4, 1.6] |  | A[111] |  |  |  | Blood |  |
| 437 | b-hb-pt | g/l | g/l | 651 | 540 | 80% | name+unit+values | 0 | [100, 115, 122, 129, 134, 139, 144, 149, 155] | AF[117,155] AM[134,167] | N[274];A[228] |  |  |  | Blood |  |
| 438 | b-hb: | g/l | g/l | 625 | 280 | 100% | name+unit+values | 0 | [92, 100, 109, 115, 120, 125, 132, 139, 148] |  | A[385] |  |  |  | Blood |  |
| 439 | b-hbp | g/l | g/l | 6698 | 4247 | 100% | name+unit+values | 0 | [122, 129, 133, 136, 140, 143, 147, 151, 158] | AF[117,155] AM[134,167] MF[117,155] | N[928];L[703];H[277] |  |  |  | Blood |  |
| 440 | b-hbpoc | g/l | g/l | 639 | 342 | 100% | name+unit+values | 0 | [98, 107, 113, 118, 123, 127, 132, 139, 147] |  |  |  |  |  | Blood |  |
| 441 | b-kim-fd |  |  | 1600 | 179 | 100% | name | 100 |  |  | N[767] |  |  |  | Blood |  |
| 442 | b-kml-qr |  |  | 1947 | 206 | 100% | name | 100 |  |  | N[550] |  |  |  | Blood |  |
| 443 | bm-mm-ift |  |  | 703 | 572 | 100% | name | 100 |  |  | N[247] |  |  |  | Bone marrow |  |
| 444 | cb-hb-hy | g/l | g/l | 1578 | 939 | 100% | name+unit+values | 0.19 | [99, 112, 119, 124, 129, 133, 138, 144, 153] |  | A[649] |  |  |  | Capillary blood |  |
| 445 | cb-o2sat | % | % | 655 | 336 | 98% | name+unit+values | 0 | [85, 90, 92, 93, 94, 95, 96, 96, 97] |  |  |  |  |  | Capillary blood |  |
| 446 | cbhbo2satp | % | % | 1695 | 710 | 100% | name+unit+values | 0 | [78, 83, 86, 88, 90, 91, 93, 94, 95] | AF[95,98] AM[95,98] | A[1359] |  |  |  |  |  |
| 447 | f-mm-touk |  |  | 6835 | 3676 | 100% | name | 100 |  |  | N[373] | NEG <1% |  |  | Feces |  |
| 448 | mb-be | mmol/l | mmol/l | 2349 | 150 | 75% | name+unit+values | 0 | [-4.6, -3.1, -1.9, -0.8, 0.2, 0.7, 1.3, 2.2, 3.6] |  | N[153] |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä |  |  |
| 449 | mb-be |  |  | 794 | 78 | 25% | name+values | 12.97 | [-5.1, -3.5, -2.7, -2.2, -1.7, -1.3, -1, -0.7, -0.4] |  |  |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä |  |  |
| 450 | mb-cl | mmol/l | mmol/l | 2506 | 51 | 96% | name+unit | 0 |  |  |  |  |  | Kloridi |  | Clearance |
| 451 | mb-hb | g/l | g/l | 3102 | 268 | 97% | name+unit+values | 0 | [90, 95, 100, 104, 107, 110, 114, 119, 127] |  | N[82];L[510] |  |  | Hemoglobiini; Hemoglobiini, kokonais |  |  |
| 452 | mb-hb-co | % | % | 594 | 218 | 100% | name+unit+values | 0 | [0.8, 0.9, 1.1, 1.1, 1.2, 1.3, 1.4, 1.6, 1.8] |  | N[551] |  |  | Hemoglobiini, hiilimonoksidi |  |  |
| 453 | mb-hb-met | % | % | 594 | 218 | 100% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.1, 1.3] |  | N[576] |  |  | Methemoglobiini |  |  |
| 454 | mb-hbo2 | % | % | 594 | 218 | 100% | name+unit+values | 0 | [52.5, 58.1, 61.5, 63.4, 65.6, 68, 69.6, 72.2, 75.6] |  | N[472] |  |  | Oksihemoglobiini |  |  |
| 455 | mb-hbo2sat | % | % | 2509 | 51 | 96% | name+unit | 0 |  |  |  |  |  | Happikyllästeisyys (hemoglobiini) |  |  |
| 456 | mb-o2sat | % | % | 620 | 226 | 100% | name+unit+values | 0 | [54, 59.7, 63.1, 65.3, 67.6, 69.8, 71.9, 74.7, 78.1] |  | N[498] |  |  |  |  |  |
| 457 | mb-pco2 | kpa | kpa | 3447 | 316 | 96% | name+unit+values | 0 | [4.7, 5, 5.2, 5.4, 5.6, 5.88, 6.2, 6.5, 6.74] |  | N[268];A[63];L[12];H[310] |  |  | Hiilidioksidiosapaine |  |  |
| 458 | mb-ph | ph | ph | 3745 | 426 | 97% | name+unit+values | 0 | [7.29, 7.32, 7.34, 7.36, 7.375, 7.39, 7.402, 7.419, 7.437] |  | N[474] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  |
| 459 | mb-po2 | kpa | kpa | 3444 | 314 | 96% | name+unit+values | 0 | [4.4, 4.8, 5.3, 6, 9.1, 10.5, 11.5, 12.5, 13.8] |  | A[237];L[591] |  |  | Happiosapaine |  |  |
| 460 | mi-2a |  |  | 1482 | 1327 | 100% | name | 100 |  |  | N[26] | POS <1%, NEG 91% |  |  |  |  |
| 461 | mi-2b |  |  | 1433 | 1286 | 100% | name | 100 |  |  | N[26] | POS 1%, NEG 89% |  |  |  |  |
| 462 | oma-b-hb | g/l | g/l | 614 | 435 | 68% | name+unit+values | 0 | [91, 102, 112, 117, 123, 128, 133, 139, 147] |  |  |  |  |  |  |  |
| 463 | oma-crp | mg/l | mg/l | 23782 | 11341 | 63% | name+unit+values | 0 | [6, 8, 11, 16, 22, 30, 42, 61, 96] | AF[8,10] AM[8,10] | N[274];L[380];H[1565] |  |  | C-reaktiivinen proteiini |  |  |
| 464 | oma-crp |  |  | 13954 | 8690 | 37% | name | 100 |  | AF[8,10] AM[8,10] | N[151];L[1219];H[24] | ABOVE 2%, BELOW 93% |  | C-reaktiivinen proteiini |  |  |
| 465 | oma-ekg |  |  | 833 | 560 | 100% | name | 98.8 |  |  |  |  |  |  |  |  |
| 466 | oma-ghb-a1 | mmol/mol | mmol/mol | 787 | 373 | 42% | name+unit+values | 0 | [50, 55, 59, 63, 66, 69, 74, 79, 87] |  |  |  |  |  |  |  |
| 467 | oma-ghb-a1 |  |  | 1087 | 477 | 58% | name+values | 2.85 | [40, 43, 49, 53, 57, 62, 66, 73, 79] |  |  |  |  |  |  |  |
| 468 | oma-ghb-a1c | mmol/mol | mmol/mol | 3249 | 1035 | 71% | name+unit+values | 0 | [46, 51, 55, 58, 62, 65, 69, 75, 82] |  |  |  |  |  |  |  |
| 469 | oma-ghb-a1c |  |  | 1331 | 516 | 29% | name+values | 1.35 | [39, 43, 46, 50, 53, 56, 60, 65, 71] |  |  |  |  |  |  |  |
| 470 | oma-ghba1c | % | % | 1078 | 465 | 40% | name+unit+values | 0 | [6.3, 6.8, 7.2, 7.5, 7.8, 8.1, 8.5, 9, 9.8] |  |  |  |  |  |  |  |
| 471 | oma-ghba1c | mmol/mol | mmol/mol | 1077 | 413 | 40% | name+unit+values | 0 | [48, 54, 57, 61, 64, 67, 72, 77, 87] |  |  |  |  |  |  |  |
| 472 | oma-ghba1c |  |  | 546 | 257 | 20% | name | 83.7 |  |  |  |  |  |  |  |  |
| 473 | oma-hb |  |  | 6322 | 2617 | 100% | name+values | 0.27 | [104, 115, 122, 127, 131, 136, 141, 146, 154] | AF[120,160] AM[130,180] MF[120,160] | N[362];L[193] |  |  | Hemoglobiini; Hemoglobiini, kokonais |  |  |
| 474 | oma-hba1c | mmol/mol | mmol/mol | 922 | 353 | 23% | name+unit+values | 0 | [43, 47, 50, 53, 56, 60, 63, 68, 76] |  |  |  |  | Hemoglobiini-A1c |  |  |
| 475 | oma-hba1c |  |  | 2563 | 904 | 65% | name+values | 8.58 | [43, 49, 53, 57, 61, 65, 68, 75, 83] |  |  | ABOVE <1% |  | Hemoglobiini-A1c |  |  |
| 476 | oma-inr |  |  | 6426 | 361 | 100% | name+values | 2.75 | [1.8, 2, 2.2, 2.3, 2.5, 2.6, 2.7, 2.9, 3.3] |  |  |  |  |  |  |  |
| 477 | oma-inr-pi |  |  | 966 | 86 | 100% | name+values | 2.69 | [1.8, 2, 2.2, 2.3, 2.4, 2.5, 2.7, 2.9, 3.2] |  |  |  |  |  |  |  |
| 478 | oma-p-crp |  | mg/l | 14773 | 6234 | 100% | name+unit+values | 38.72 | [6, 8, 11, 15, 21, 30, 43, 63, 96] |  |  | ABOVE 1%, BELOW 35% |  |  |  |  |
| 479 | oma-p-tnt |  |  | 2260 | 1438 | 100% | name+values | 90.27 | [41, 44, 49, 58, 65, 70, 95, 138, 272] |  |  | ABOVE <1%, BELOW 77% |  |  |  |  |
| 480 | oma-pt-ekg |  |  | 14257 | 5122 | 100% | name+values | 97.36 | [1, 1, 1, 1, 1, 1, 1, 1, 1] |  |  |  |  |  |  |  |
| 481 | oma-strag |  |  | 636 | 532 | 100% | name | 100 |  |  |  | POS 9%, NEG 82% |  | -Streptococcus, antigeeni |  |  |
| 482 | oma-tnt |  |  | 584 | 434 | 100% | name+values | 83.22 | [42, 45, 49, 51, 55, 62, 85, 137, 235] |  |  | NEG 9%, BELOW 72% |  | Troponiini T |  |  |
| 483 | oma-trop-2 |  |  | 1066 | 670 | 99% | name+values | 87.62 | [0.05, 41, 45, 48, 52, 58, 66, 113, 209] |  |  | NEG 2%, BELOW 79% |  |  |  |  |
| 484 | oma-u-kems |  |  | 761 | 529 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 485 | oma-u-tutk |  |  | 2419 | 1415 | 100% | name | 100 |  |  |  | POS 3%, NEG 18% |  |  |  |  |
| 486 | pt-omaekg |  |  | 522 | 375 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 487 | s-hbs-ag |  |  | 1216 | 859 | 100% | name | 100 |  |  | N[20] | NEG 96% |  |  | Serum | Antigen |
| 488 | s-mi-2a-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] |  |  |  | Serum | Qualitative test (also semi-quantitative) |
| 489 | s-mi-2b-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] | NEG 98% |  |  | Serum | Qualitative test (also semi-quantitative) |
| 490 | sms-1mak |  |  | 1192 | 288 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 491 | u-hb-o. |  |  | 24394 | 10983 | 100% | name | 99.96 |  |  | N[6982] | POS 32%, NEG 67% |  |  | Urine |  |
| 492 | vb-o2sat | % | % | 40241 | 11951 | 98% | name+unit+values | 0 | [39.5, 52.9, 60.5, 65.9, 70.3, 74.8, 80, 87.4, 94.5] | AF[65,80] AM[65,80] MF[65,80] MM[65,80] | N[12067];A[1488];L[14571];H[11301] |  |  |  | Venous blood |  |
| 493 | vb-o2sat |  |  | 908 | 653 | 2% | name+values | 7.93 | [35.7, 44.1, 51.1, 58.5, 64.9, 71.8, 77.7, 84.1, 91] | AF[65,80] AM[65,80] | N[27];A[61];L[376];H[213] |  |  |  | Venous blood |  |

