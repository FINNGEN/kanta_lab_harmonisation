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
Here is group 70 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3251 | -frtuab |  |  | 1237 | 1101 | 94% | name | 99.51 |  |  | N[257];A[7] | POS <1%, NEG 11%, BELOW 70% | -Francisella tularensis, vasta-aineet |  |  |  |
| 3252 | p-b2gpabg | u/ml | u/ml | 3972 | 3168 | 37% | name+unit+values | 3.37 | [1, 1, 1, 1, 1, 2, 2, 3, 11] | AF[,10] AM[,10] MF[,10] MM[,10] | N[1528];A[222];H[182] |  | P -Beeta-2-glykoproteiini, IgG-vasta-aineet |  | Plasma |  |
| 3253 | p-b2gpabg |  |  | 6623 | 5528 | 62% | name+values | 98.85 | [1, 1, 1, 2, 2, 2, 3, 4, 22] | AF[,10] AM[,10] MF[,10] MM[,10] | N[2286];A[43];H[42] | ABOVE 1%, BELOW 94% | P -Beeta-2-glykoproteiini, IgG-vasta-aineet |  | Plasma |  |
| 3254 | p-b2gpabm |  |  | 1009 | 873 | 69% | name | 98.32 |  | AF[,7] AM[,7] | N[113] | BELOW 96% | P -Beeta-2-glykoproteiini, IgM-vasta-aineet |  | Plasma |  |
| 3255 | p-tpoab | u/ml | u/ml | 3226 | 2734 | 42% | name+unit+values | 15.16 | [11, 16, 20, 31, 57, 98, 152, 232, 340] | AF[0,34] AM[0,34] MF[0,34] | N[203];A[1209];H[392] |  | P -Tyreoideaperoksidaasi, vasta-aineet |  | Plasma |  |
| 3256 | p-tpoab |  |  | 4413 | 3875 | 57% | name+values | 82.08 | [7, 8, 10, 11, 13, 16, 36, 91, 229] | AF[0,34] AM[0,34] MF[0,34] MM[0,34] | N[909];A[353];H[29] | ABOVE 3%, BELOW 72% | P -Tyreoideaperoksidaasi, vasta-aineet |  | Plasma |  |
| 3257 | s-achr-ab | nmol/l | nmol/l | 633 | 561 | 20% | name+unit+values | 4.9 | [0.07, 0.08, 0.09, 0.1, 0.12, 0.25, 1.09, 5.8, 13.84] | AF[,0.25] AM[,0.25] | N[56];A[176];H[58] |  | S -Asetyylikoliinireseptori, vasta-aineet |  | Serum | Antibodies |
| 3258 | s-achr-ab |  |  | 2551 | 2410 | 80% | name+values | 94.59 | [0.07, 0.08, 0.08, 0.09, 0.09, 0.1, 0.14, 2.17, 14.2] | AF[,0.25] AM[,0.25] | N[835];A[47] | ABOVE <1%, BELOW 93% | S -Asetyylikoliinireseptori, vasta-aineet |  | Serum | Antibodies |
| 3259 | s-adrab |  |  | 538 | 480 | 87% | name | 100 |  |  | N[137] | NEG 17%, BELOW 78% | S -Lisämunuainen, vasta-aineet |  | Serum |  |
| 3260 | s-aspfume | u/ml | u/ml | 2990 | 2107 | 66% | name+unit+values | 13.11 | [0, 0.01, 0.02, 0.03, 0.05, 0.16, 0.53, 1.69, 7.03] | AF[,0.35] AM[,0.35] | N[552];A[630];H[204] |  | S -Aspergillus fumigatus (m3), IgE-vasta-aineet |  | Serum |  |
| 3261 | s-aspfume |  |  | 1514 | 1380 | 34% | name+values | 89.83 | [0, 0, 0, 0.02, 0.04, 0.18, 0.54, 1.46, 13.9] | AF[,0.35] AM[,0.35] | N[258];A[56];H[17] | BELOW 80% | S -Aspergillus fumigatus (m3), IgE-vasta-aineet |  | Serum |  |
| 3262 | s-b2gpabg |  |  | 2112 | 1894 | 83% | name | 97.16 |  | AF[0,7] AM[0,7] | N[21];A[13] | BELOW 85% | S -Beeta-2-glykoproteiini, IgG-vasta-aineet |  | Serum |  |
| 3263 | s-b2gpabm |  |  | 1017 | 893 | 90% | name | 98.92 |  | AF[0,7] AM[0,7] | N[18];A[11] | BELOW 78% | S -Beeta-2-glykoproteiini, IgM-vasta-aineet |  | Serum |  |
| 3264 | s-ccpab | eliau/ml | eliau/ml | 5660 | 5286 | 5% | name+unit+values | 0 | [0.6, 0.7, 0.9, 1, 1.1, 1.2, 1.4, 1.7, 2.3] | AF[,7] AM[,7] | N[31];H[200] |  | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  |
| 3265 | s-ccpab | u/ml | u/ml | 40167 | 31859 | 38% | name+unit+values | 0.05 | [0.6, 0.8, 0.9, 1, 1.2, 1.3, 1.6, 2.1, 16] | AF[0.4,7] AM[0.4,7] MF[0.4,7] MM[0.4,7] | N[9999];A[3366];H[1535] |  | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  |
| 3266 | s-ccpab |  |  | 58708 | 47264 | 56% | name | 100 |  | AF[,7] AM[,7] MF[,7] MM[,7] | N[19815];A[3708];H[522] | ABOVE 4%, BELOW 92% | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  |
| 3267 | s-clahere | u/ml | u/ml | 2501 | 2337 | 33% | name+unit+values | 0.16 | [0, 0, 0.01, 0.01, 0.01, 0.02, 0.04, 0.12, 0.42] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1828];A[57];H[202] |  | S -Cladosporium herbarum (m2), IgE-vasta-aineet |  | Serum |  |
| 3268 | s-clahere |  |  | 5022 | 4841 | 67% | name+values | 97.11 | [0, 0.01, 0.01, 0.02, 0.03, 0.08, 0.14, 0.31, 0.92] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1172];A[16];H[12] | NEG <1%, BELOW 92% | S -Cladosporium herbarum (m2), IgE-vasta-aineet |  | Serum |  |
| 3269 | s-clteab | iu/ml | iu/ml | 520 | 443 | 69% | name+unit+values | 0 | [0.28, 0.6, 0.8, 0.98, 1.3, 1.6, 2, 2.7, 3.7] | AF[0.1,] | N[205];A[12];L[11] |  | S -Clostridium tetani, vasta-aineet |  | Serum |  |
| 3270 | s-cnab |  |  | 872 | 800 | 100% | name | 100 |  |  | N[20] | NEG 4% | S -Neuronaaliset vasta-aineet |  | Serum |  |
| 3271 | s-dgpab |  |  | 1995 | 1779 | 99% | name | 100 |  |  | N[235];A[6] | BELOW <1% | S -Gliadiinipeptidit, deamidoidut, vasta-aineet |  | Serum |  |
| 3272 | s-dgpaba | eliau/ml | eliau/ml | 2482 | 2405 | 32% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.8, 1, 1.2, 1.5, 2, 3.2] | AF[,7] AM[,7] MF[,7] MM[,7] | H[87] |  | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  |
| 3273 | s-dgpaba | u/ml | u/ml | 1026 | 962 | 13% | name+unit+values | 0.1 | [0.4, 0.7, 0.8, 1.1, 1.3, 1.9, 3.7, 8, 15] | AF[0,7] AM[0,7] MF[,7] MM[,7] | N[347];A[140];H[77] |  | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  |
| 3274 | s-dgpaba |  |  | 4046 | 3796 | 52% | name+values | 96.17 | [0.8, 1.5, 7, 9, 14, 22, 32, 61, 157] | AF[,7] AM[,7] MF[,7] MM[,7] | N[664];A[61];H[15] | ABOVE <1%, BELOW 93% | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  |
| 3275 | s-dgpabg | au | au | 593 | 569 | 4% | name+unit+values | 0 | [2, 3, 6, 8, 12, 15, 20, 26, 50] | AF[,150] AM[,150] | A[14] |  | S -Gliadiinipeptidit, deamidoidut, IgG-vasta-aineet |  | Serum |  |
| 3276 | s-dgpabg | eliau/ml | eliau/ml | 1023 | 976 | 7% | name+unit+values | 0 | [0.4, 0.4, 0.5, 0.6, 0.7, 0.9, 1.3, 1.8, 4.4] | AF[,7] AM[,7] MF[,7] | H[67] |  | S -Gliadiinipeptidit, deamidoidut, IgG-vasta-aineet |  | Serum |  |
| 3277 | s-dgpabg | u/ml | u/ml | 513 | 443 | 4% | name+unit+values | 0.19 | [0.6, 0.9, 1.6, 6, 9, 11, 15, 27, 47] | AF[0,7] AM[,7] MF[,7] | N[82];A[222];H[58] |  | S -Gliadiinipeptidit, deamidoidut, IgG-vasta-aineet |  | Serum |  |
| 3278 | s-dgpabg |  |  | 12350 | 11461 | 85% | name+values | 95.94 | [2, 3, 6, 9, 12, 17, 23, 33, 75] | AF[,7] AM[,7] MF[,7] MM[,7] | N[1371];A[94];H[7] | ABOVE <1%, BELOW 94% | S -Gliadiinipeptidit, deamidoidut, IgG-vasta-aineet |  | Serum |  |
| 3279 | s-frtuab |  |  | 1104 | 942 | 89% | name | 98.1 |  | AF[0,40] AM[0,20] | N[63];A[8] | NEG 3%, BELOW 80% |  | -Francisella tularensis, vasta-aineet | Serum |  |
| 3280 | s-gadab | iu/ml | iu/ml | 1838 | 1679 | 20% | name+unit+values | 0.44 | [1, 1, 1, 1, 1, 3, 22.8, 71.4, 233] | AF[0,10] AM[,10] MF[,10] MM[,10] | N[79];A[408];H[218] |  | S -Glutamaattidekarboksylaasi (GAD), vasta-aineet |  | Serum |  |
| 3281 | s-gadab |  |  | 7001 | 6361 | 75% | name+values | 86.83 | [0.1, 0.1, 0.23, 1, 1, 1, 1, 5, 55] | AF[0,10] AM[0,10] MF[,10] MM[,10] | N[2625];A[326];H[99] | NEG <1%, ABOVE 5%, BELOW 78% | S -Glutamaattidekarboksylaasi (GAD), vasta-aineet |  | Serum |  |
| 3282 | s-gbmab |  |  | 5647 | 4534 | 97% | name | 100 |  | AF[,7] AM[,7] | N[1634] | NEG <1%, BELOW 93% | S -Glomerulustyvikalvo, vasta-aineet |  | Serum |  |
| 3283 | s-histidyyli-trna-syntetaasi,vasta-aineet |  |  | 703 | 623 | 100% | name | 100 |  |  | N[18] | BELOW 11% |  |  | Serum |  |
| 3284 | s-htlvab |  |  | 1300 | 987 | 100% | name | 100 |  |  | N[245] | NEG 99% | S -Human T-cell leukemiavirus, vasta-aineet |  | Serum |  |
| 3285 | s-ihotab |  |  | 3383 | 2776 | 89% | name | 99.02 |  | AF[,10] AM[,10] | N[989];A[36];H[26] | NEG 38%, ABOVE <1%, BELOW 58% | S -Ihon epiteelin tyvikalvon vasta-aineet |  | Serum |  |
| 3286 | s-ihovab |  |  | 3380 | 2701 | 91% | name | 99.32 |  | AF[,10] AM[,10] | N[1053];A[15] | NEG 37%, BELOW 61% | S -Ihon epiteelin väliaineen vasta-aineet |  | Serum |  |
| 3287 | s-jo1ab |  |  | 12731 | 10562 | 99% | name+values | 99.35 | [0.3, 0.3, 0.4, 0.4, 0.5, 0.5, 0.6, 0.8, 8.7] | AF[,7] AM[,7] MF[,7] MM[,7] | N[3624];A[12] | NEG <1%, BELOW 39% | S -Histidyyli-tRNA -syntetaasi, vasta-aineet |  | Serum |  |
| 3288 | s-jo1ab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | POS 2%, NEG 98% |  |  | Serum | Qualitative test (also semi-quantitative) |
| 3289 | s-langab |  |  | 661 | 539 | 89% | name | 100 |  |  | N[237] | ABOVE <1%, BELOW 98% | S -Langerhansin saareke, vasta-aineet |  | Serum |  |
| 3290 | s-lkmab |  |  | 6436 | 4911 | 100% | name | 100 |  | AF[,10] AM[,10] MF[,10] MM[,10] | N[2468] | NEG 35%, BELOW 62% | S -Maksa- ja munuaismikrosomi, vasta-aineet |  | Serum |  |
| 3291 | s-lkmab-o |  |  | 3147 | 2270 | 100% | name | 100 |  |  | N[1094] |  |  |  | Serum | Qualitative test (also semi-quantitative) |
| 3292 | s-mogab |  |  | 591 | 518 | 97% | name | 100 |  |  | N[290] | NEG 23%, BELOW 74% | S -Myeliinioligodendrosyyttiglykoproteiini, vasta-aineet |  | Serum |  |
| 3293 | s-mpoab | u/ml | u/ml | 585 | 113 | 5% | name+unit+values | 11.28 | [5, 6.8, 8.9, 11, 15, 21, 29, 40, 60] | AF[0,3.5] AM[0,3.5] | A[495];H[20] |  | S -Myeloperoksidaasi, vasta-aineet |  | Serum |  |
| 3294 | s-mpoab |  |  | 10154 | 7435 | 91% | name+values | 98.76 | [3.1, 3.9, 4.5, 5.4, 6.8, 8, 9.9, 14, 28] | AF[0,3.5] AM[0,3.5] MF[,3.5] MM[,3.5] | N[949];A[132] | ABOVE <1%, BELOW 92% | S -Myeloperoksidaasi, vasta-aineet |  | Serum |  |
| 3295 | s-mpoabg | iu/ml | iu/ml | 2211 | 372 | 11% | name+unit+values | 0 | [3.9, 5.1, 6.4, 8.1, 10, 14, 21, 33, 53] | AF[,3.5] AM[,3.5] | N[36];A[1311];H[754] |  | S -Myeloperoksidaasi, IgG-vasta-aineet |  | Serum |  |
| 3296 | s-mpoabg |  |  | 18247 | 13480 | 89% | name+values | 97.65 | [4.2, 5.7, 7.8, 10, 12, 15, 22, 32, 58] | AF[,3.5] AM[,3.5] MF[,3.5] MM[,3.5] | N[6886];A[467];H[47] | ABOVE <1%, BELOW 97% | S -Myeloperoksidaasi, IgG-vasta-aineet |  | Serum |  |
| 3297 | s-muskab |  |  | 874 | 840 | 92% | name | 96.45 |  |  | N[316] | BELOW 96% | S -Lihasspesifinen tyrosiinikinaasi, vasta-aineet |  | Serum |  |
| 3298 | s-myeloperoksidaasi,vasta-aineet |  |  | 548 | 472 | 85% | name | 100 |  | AF[,3.5] AM[,3.5] | N[31] | BELOW 50% |  |  | Serum |  |
| 3299 | s-myosab |  |  | 2991 | 2687 | 100% | name | 100 |  |  | N[386];A[19] | NEG <1% | S -Myosiittitutkimus, vasta-aineet |  | Serum |  |
| 3300 | s-pdhab-o |  |  | 3148 | 2271 | 100% | name | 100 |  |  | N[1094];A[17] | POS 5%, NEG 94% |  |  | Serum | Qualitative test (also semi-quantitative) |
| 3301 | s-pla2rab |  |  | 1852 | 1250 | 79% | name | 100 |  | AF[,10] AM[,10] | N[767];A[7] | BELOW 99% | S -Fosfolipaasi-A2-reseptori, vasta-aineet |  | Serum |  |
| 3302 | s-pr3ab | iu/ml | iu/ml | 3550 | 490 | 11% | name+unit+values | 0 | [2.5, 3.9, 5.8, 8.1, 12, 18, 27, 41, 71] | AF[,2] AM[,2] MF[,2] MM[,2] | N[36];A[2261];H[1119] |  | S -Proteinaasi 3, vasta-aineet |  | Serum |  |
| 3303 | s-pr3ab | u/ml | u/ml | 809 | 147 | 3% | name+unit+values | 11.37 | [2.5, 3.9, 6, 8, 11, 17, 23, 33, 57] | AF[0,2] AM[0,2] | A[670];H[19] |  | S -Proteinaasi 3, vasta-aineet |  | Serum |  |
| 3304 | s-pr3ab |  |  | 27909 | 20180 | 86% | name+values | 96.66 | [2.6, 3.6, 5.2, 7.1, 10, 16, 27, 44, 67] | AF[,2] AM[,2] MF[,2] MM[,2] | N[7964];A[1033];H[61] | ABOVE <1%, BELOW 93% | S -Proteinaasi 3, vasta-aineet |  | Serum |  |
| 3305 | s-proteinaasi3,vasta-aineet |  |  | 1019 | 852 | 88% | name | 100 |  | AF[,2] AM[,2] | N[51] | BELOW 40% |  |  | Serum |  |
| 3306 | s-ribonukeliiniproteiini70,vasta-aineet |  |  | 1235 | 1155 | 85% | name | 100 |  |  | N[400] | BELOW 11% |  |  | Serum |  |
| 3307 | s-ribonukleoproteiini,nukleaarinen,vasta-aineet |  |  | 630 | 563 | 89% | name | 100 |  | AF[,5] | N[101] | BELOW 16% |  |  | Serum |  |
| 3308 | s-rnp70ab |  |  | 5107 | 4444 | 98% | name | 100 |  | AF[,7] AM[,7] | N[2516] | BELOW 30% | S -Ribonukleoproteiini, 70 kDa -antigeeni, vasta-aineet |  | Serum |  |
| 3309 | s-rnpab | u/ml | u/ml | 3029 | 1975 | 17% | name+unit+values | 0.07 | [1, 1.3, 1.9, 2, 2, 3, 4, 7, 22] | AF[,5] AM[,5] | N[492];A[524];H[191] |  | S -Ribonukleoproteiini, nukleaarinen, vasta-aineet |  | Serum |  |
| 3310 | s-rnpab |  |  | 15002 | 12399 | 83% | name+values | 94 | [1, 1.2, 1.4, 1.6, 1.9, 2, 2.6, 3.2, 6] | AF[,5] AM[,5] MF[,5] MM[,5] | N[3652];A[192];H[20] | NEG <1%, ABOVE <1%, BELOW 35% | S -Ribonukleoproteiini, nukleaarinen, vasta-aineet |  | Serum |  |
| 3311 | s-scl70ab | u/ml | u/ml | 874 | 630 | 6% | name+unit+values | 0.23 | [1, 1, 1, 1, 1.1, 1.3, 2, 2, 7] | AF[,7] AM[,7] | N[91];A[76];H[11] |  | S -Skleroderma 70, vasta-aineet |  | Serum |  |
| 3312 | s-scl70ab |  |  | 13397 | 10977 | 94% | name+values | 96.69 | [0.8, 1, 1, 1.1, 1.2, 1.3, 1.4, 1.7, 2.4] | AF[,7] AM[,7] MF[,7] MM[,7] | N[3624];A[26] | NEG <1%, ABOVE <1%, BELOW 37% | S -Skleroderma 70, vasta-aineet |  | Serum |  |
| 3313 | s-sentab |  |  | 2691 | 1899 | 86% | name+values | 91.97 | [0.4, 0.5, 0.6, 0.8, 1, 1.2, 1.6, 3.9, 33] | AF[0,7] AM[0,7] | N[196];A[158];H[18] | NEG <1%, ABOVE 7%, BELOW 59% | S -Sentromeeri, vasta-aineet |  | Serum |  |
| 3314 | s-sentbab |  |  | 5643 | 4988 | 98% | name | 100 |  | AF[0,7] AM[,7] | N[2686];A[50];H[55] | ABOVE 2%, BELOW 34% | S -Sentromeeri (CENP-B), vasta-aineet |  | Serum |  |
| 3315 | s-sentromeerip,vasta-aineet |  |  | 1478 | 1351 | 96% | name | 100 |  |  | N[620];A[15] | ABOVE 1%, BELOW 20% |  |  | Serum |  |
| 3316 | s-sitrulliinipeptidi,vasta-aineet | u/ml | u/ml | 2385 | 2215 | 51% | name+unit+values | 0.04 | [0.7, 0.8, 1, 1.1, 1.2, 1.3, 1.5, 2, 19] | AF[0,7] AM[0,7] | N[161];A[295];H[13] | POS <1%, NEG 9% |  |  | Serum |  |
| 3317 | s-sitrulliinipeptidi,vasta-aineet |  |  | 2289 | 2149 | 49% | name | 100 |  | AF[,7] AM[0,7] | N[169];A[51] | POS <1%, NEG <1%, ABOVE 5%, BELOW 57% |  |  | Serum |  |
| 3318 | s-skleroderma70,vasta-aineet |  |  | 986 | 846 | 96% | name | 100 |  | AF[,7] | N[63] | BELOW 17% |  |  | Serum |  |
| 3319 | s-syklinensitrullinoitupeptidi,vasta-aineet |  |  | 599 | 585 | 96% | name | 100 |  | AF[,7] AM[,7] | N[158] | BELOW 99% |  |  | Serum |  |
| 3320 | s-tpoab | iu/ml | iu/ml | 10905 | 9081 | 30% | name+unit+values | 0 | [4, 8.7, 17.6, 35, 52, 100, 190, 350, 630] | AF[,25] AM[,25] MF[,25] MM[,25] | N[809];A[3876];H[2314] |  | S -Tyreoideaperoksidaasi, vasta-aineet |  | Serum |  |
| 3321 | s-tpoab | u/ml | u/ml | 5290 | 4660 | 15% | name+unit+values | 0 | [2, 7.6, 20.4, 32, 37, 47, 90, 214, 478.2] | AF[,60] AM[,60] MF[,60] | N[831];A[626];H[1603] |  | S -Tyreoideaperoksidaasi, vasta-aineet |  | Serum |  |
| 3322 | s-tpoab |  |  | 19569 | 16959 | 55% | name | 100 |  | AF[,25] AM[,25] MF[,25] MM[,25] | N[6258];A[737];H[99] | ABOVE 8%, BELOW 86% | S -Tyreoideaperoksidaasi, vasta-aineet |  | Serum |  |
| 3323 | s-tsh-reseptori,vasta-aineet | iu/l | iu/l | 681 | 437 | 48% | name+unit+values | 0 | [1.8, 2, 2.3, 2.6, 3.1, 3.4, 4.1, 5.9, 11] | AF[,2.9] | A[320];H[31] |  |  |  | Serum |  |
| 3324 | s-tsh-reseptori,vasta-aineet |  |  | 744 | 640 | 52% | name | 100 |  | AF[,2.9] AM[,2.9] | N[75] | BELOW 66% |  |  | Serum |  |
| 3325 | s-tshrab | iu/l | iu/l | 10816 | 5490 | 45% | name+unit+values | 0.31 | [1.7, 2.1, 2.6, 3.1, 3.5, 4.3, 5.4, 8, 14] | AF[0,2.9] AM[0,2.9] MF[,2.9] MM[,2.9] | N[779];A[4235];H[2761] |  | S -TSH-reseptori, vasta-aineet |  | Serum |  |
| 3326 | s-tshrab | u/l | u/l | 1279 | 745 | 5% | name+unit+values | 0 | [0.5, 0.6, 0.9, 1.3, 1.8, 2.5, 3.7, 5.5, 10] | AF[,0.4] AM[,0.4] MF[,0.4] MM[,0.4] | N[26];A[1043];H[123] |  | S -TSH-reseptori, vasta-aineet |  | Serum |  |
| 3327 | s-tshrab |  |  | 12010 | 8768 | 50% | name | 100 |  | AF[0,2.9] AM[,2.9] MF[,2.9] MM[,2.9] | N[4148];A[173];H[47] | ABOVE 2%, BELOW 95% | S -TSH-reseptori, vasta-aineet |  | Serum |  |
| 3328 | s-yersab |  |  | 1892 | 1769 | 100% | name | 100 |  |  | N[376];A[9] | NEG <1% | S -Yersinia, vasta-aineet |  | Serum |  |
| 3329 | s-yersaba |  |  | 619 | 588 | 90% | name | 96.12 |  | AF[0,0.9] AM[0,0.9] | N[66];A[14] | POS 2%, NEG 21%, BELOW 67% | S -Yersinia, IgA-vasta-aineet |  | Serum |  |
| 3330 | s-yersabg |  |  | 554 | 529 | 80% | name | 93.68 |  | AF[0,9] AM[0,9] | N[56];A[21];H[8] | POS 5%, NEG 21%, BELOW 61% | S -Yersinia, IgG-vasta-aineet |  | Serum |  |
| 3331 | sitruliinipeptidi,vasta-aineet | u/ml | u/ml | 613 | 589 | 95% | name+unit+values | 0 | [0.6, 0.7, 0.9, 1, 1.1, 1.2, 1.3, 1.5, 1.7] | AF[,7] AM[,7] | N[599];H[14] |  |  |  |  |  |
| 3332 | sitrulliinipeptidi,vasta-aineet | u/ml | u/ml | 593 | 557 | 71% | name+unit+values | 0 | [0.7, 0.8, 0.9, 1, 1.1, 1.3, 1.4, 1.6, 2.1] | AF[0.4,] AM[0.4,] | N[69];A[31] |  |  |  |  |  |
| 3333 | sitrulliinipeptidi,vasta-aineet,seerumista | u/ml | u/ml | 800 | 713 | 97% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1, 1.2, 1.3, 1.4, 1.7, 2.3] |  | A[36] |  |  |  |  |  |

