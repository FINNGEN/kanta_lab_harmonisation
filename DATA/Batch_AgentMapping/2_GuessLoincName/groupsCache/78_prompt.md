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
Here is group 78 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3436 | -ervr |  |  | 185 | 157 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 3437 | afer-cd34 | e6/kg | e6/kg | 186 | 140 | 90% | name+unit+values | 0.54 | [1.71, 2.45, 3.09, 3.87, 4.72, 5.98, 7.15, 8.54, 10.96] |  |  |  |  |  |  |  |
| 3438 | afer-hkr | osuus | osuus | 203 | 151 | 100% | name+unit+values | 0 | [0.01, 0.02, 0.04, 0.05, 0.06, 0.08, 0.1, 0.11, 0.13] |  |  |  |  |  |  |  |
| 3439 | afer-leuk | e9/l | e9/l | 182 | 141 | 72% | name+unit+values | 0 | [157.8, 184.2, 203.2, 229.1, 253.3, 282.4, 318.4, 338.8, 388.5] |  |  |  |  |  |  |  |
| 3440 | afer-leukt | e9/tuote | e9/tuote | 191 | 143 | 94% | name+unit+values | 0 | [33.71, 46.74, 58.97, 65.29, 76.32, 84.79, 93.57, 111.5, 130.7] |  |  |  |  |  |  |  |
| 3441 | afer-mns | e8/kg | e8/kg | 185 | 142 | 91% | name+unit+values | 0 | [2.25, 3.02, 3.38, 4.06, 4.41, 5.01, 5.46, 5.88, 6.94] |  |  |  |  |  |  |  |
| 3442 | afer-mnst | e9/tuote | e9/tuote | 189 | 143 | 93% | name+unit+values | 0 | [18.17, 23.42, 27.46, 30.98, 35.26, 40.14, 42.75, 47.72, 55.92] |  |  |  |  |  |  |  |
| 3443 | afer-trom | e9/l | e9/l | 204 | 152 | 100% | name+unit+values | 0 | [480, 597, 875, 1070, 1218, 1579, 2086, 2500, 3135] |  |  |  |  |  |  |  |
| 3444 | b-egfr-pt |  |  | 117 | 96 | 100% | name+values | 0.85 | [33, 48, 54, 60, 64, 69, 77, 83, 89] |  | N[117] |  |  |  | Blood |  |
| 3445 | b-verab-o |  |  | 303 | 82 | 100% | name | 100 |  |  |  | POS 21%, NEG 79% |  |  | Blood | Qualitative test (also semi-quantitative) |
| 3446 | cerad |  |  | 268 | 182 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 3447 | p-gfr-kre |  |  | 132 | 62 | 85% | name+values | 1.52 | [46, 55, 67, 74, 82, 89, 94, 101, 109] |  | A[15] |  |  |  | Plasma |  |
| 3448 | p-gfreepi | ml/min/173m2 | ml/min/173m2 | 7585 | 1211 | 25% | name+unit+values | 0.03 | [22.7, 36.9, 43.6, 49, 53.4, 56.8, 60.6, 66.5, 74] | AF[69,] AM[59,] | A[7387] |  |  |  | Plasma |  |
| 3449 | p-gfreepi |  |  | 22586 | 3417 | 75% | name | 100 |  | AF[69,] AM[69,] | N[13] | ABOVE 98% |  |  | Plasma |  |
| 3450 | p-gfrtest |  |  | 1166 | 584 | 100% | name+values | 0.09 | [70.8, 78.4, 82.9, 87.4, 93, 96.4, 99.9, 103.6, 110.5] |  | N[1166] |  |  |  | Plasma |  |
| 3451 | pt-ar-r |  |  | 167 | 112 | 100% | name | 100 |  |  |  |  |  |  | Patient | Exercise / functional test |
| 3452 | pt-cert |  |  | 315 | 302 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 3453 | pt-gfr-arv | ml/min | ml/min | 1247 | 681 | 97% | name+unit+values | 0 | [46.2, 57, 65, 71.3, 76.7, 81.3, 87.4, 94.3, 104.7] |  | L[51] |  |  |  | Patient |  |
| 3454 | pt-gfr-las |  |  | 765 | 230 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 3455 | pt-gfre-3 | ml/min/173m2 | ml/min/173m2 | 1588 | 433 | 71% | name+unit+values | 0 | [11, 13, 18, 23, 29, 37, 49, 62, 77] |  | A[181] |  |  |  | Patient |  |
| 3456 | pt-gfre-3 |  |  | 661 | 436 | 29% | name+values | 37.52 | [33, 46, 55, 60, 66, 72, 79, 87, 96] | AF[60,] AM[60,] | N[156];A[50];L[156] |  |  |  | Patient |  |
| 3457 | pt-gfreep | ml/min/173m2 | ml/min/173m2 | 12678 | 2687 | 94% | name+unit+values | 0 | [43, 54, 62, 68, 74, 80, 85, 90, 96] | AF[60,] AM[60,] | N[1506];A[4292] |  |  |  | Patient |  |
| 3458 | pt-gfreep |  |  | 798 | 589 | 6% | name+values | 3.38 | [48, 58, 66, 72, 78, 82, 87, 92, 100] | AF[69,] AM[59,] | N[18];H[214] |  |  |  | Patient |  |
| 3459 | pt-gfreepi | ml/min | ml/min | 5569 | 1047 | 0% | name+unit+values | 0.02 | [34, 45, 54, 61, 68, 74, 81, 86, 93] | AF[60,] AM[60,] | N[4547];A[909] |  |  |  | Patient |  |
| 3460 | pt-gfreepi | ml/min/173m2 | ml/min/173m2 | 2790519 | 286078 | 95% | name+unit+values | 0 | [39, 53, 63, 71, 79, 85, 90, 96, 105] | AF[69,] AM[60,] | N[191547];A[617282];L[160281];H[44330] |  |  |  | Patient |  |
| 3461 | pt-gfreepi | form | ml/min/173m2 | 17022 | 3023 | 1% | name+unit+values | 0 | [41.4, 52.9, 61.2, 68, 74.2, 80.3, 85.6, 90.5, 97.1] | AF[60,] AM[60,] | N[782];A[409] |  |  |  | Patient |  |
| 3462 | pt-gfreepi |  |  | 131365 | 40533 | 4% | name | 100 |  | AF[77,] AM[69,] | N[20019];A[138];L[25884] | ABOVE 87%, BELOW <1% |  |  | Patient |  |
| 3463 | pt-gfreepio1 | ml/min/173m2 | ml/min/173m2 | 680 | 237 | 47% | name+unit+values | 0 | [63, 68, 75, 79, 82, 85, 87, 92, 99] |  | N[27];L[22] |  |  |  | Patient |  |
| 3464 | pt-gfreepio1 |  |  | 768 | 218 | 53% | name+values | 43.49 | [21, 27, 36, 42, 48, 52, 54, 58, 64] |  | A[437] | ABOVE 43% |  |  | Patient |  |
| 3465 | pt-gfrekce | ml/min/173m2 | ml/min/173m2 | 9922 | 3634 | 98% | name+unit+values | 0 | [19, 25, 31, 37, 43, 50, 58, 68, 84] | AF[77,] AM[77,] | N[1228];A[570];L[7972] |  |  |  | Patient |  |
| 3466 | pt-gfrekce |  |  | 220 | 192 | 2% | name+values | 5.45 | [22, 27, 31, 38, 43, 51, 58, 71, 87] | AF[59,] AM[59,] | N[11];A[59];L[113] |  |  |  | Patient |  |
| 3467 | pt-gfrekre |  |  | 5274 | 4884 | 100% | name+values | 2.03 | [46, 56, 63, 69, 75, 80, 84, 89, 95] | AF[59,] | A[1384] |  |  |  | Patient |  |
| 3468 | pt-gfrekys | ml/min/173m2 | ml/min/173m2 | 6944 | 2636 | 85% | name+unit+values | 0 | [12, 16, 21, 26, 32, 39, 48, 60, 79] | AF[60,] AM[60,] | N[20];A[1453];L[3488] |  |  |  | Patient |  |
| 3469 | pt-gfrekys |  |  | 1250 | 798 | 15% | name+values | 26.32 | [22, 30, 38, 46, 52, 60, 68, 77, 94] | AF[60,] AM[60,] | N[247];A[77];L[549] |  |  |  | Patient |  |
| 3470 | pt-gfreyhd | ml/min/173m2 | ml/min/173m2 | 283 | 253 | 100% | name+unit+values | 0 | [22, 30, 39, 44, 53, 59, 66, 75, 92] |  | N[61];L[222] |  |  |  | Patient |  |
| 3471 | pt-pef-ras |  |  | 105 | 103 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 3472 | pt-pef-vrk |  |  | 1075 | 865 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 3473 | s-cer1 | umol/l | umol/l | 109 | 108 | 100% | name+unit+values | 0 | [0.196, 0.22, 0.235, 0.247, 0.27, 0.293, 0.306, 0.324, 0.345] |  |  |  |  |  | Serum |  |
| 3474 | s-cer1/3 | umol/l | umol/l | 111 | 110 | 100% | name+unit+values | 0 | [0.072, 0.082, 0.087, 0.092, 0.1, 0.106, 0.111, 0.116, 0.127] |  |  |  |  |  | Serum |  |
| 3475 | s-cer2 | umol/l | umol/l | 110 | 109 | 100% | name+unit+values | 0 | [0.064, 0.072, 0.082, 0.089, 0.1, 0.104, 0.116, 0.13, 0.148] |  |  |  |  |  | Serum |  |
| 3476 | s-cer2/3 | umol/l | umol/l | 111 | 110 | 100% | name+unit+values | 0 | [0.022, 0.029, 0.032, 0.035, 0.037, 0.039, 0.042, 0.048, 0.053] |  |  |  |  |  | Serum |  |
| 3477 | s-cer3 | umol/l | umol/l | 111 | 110 | 100% | name+unit+values | 0 | [1.873, 2.154, 2.296, 2.518, 2.73, 2.947, 3.098, 3.405, 3.794] |  |  |  |  |  | Serum |  |
| 3478 | s-cer4 | umol/l | umol/l | 111 | 110 | 100% | name+unit+values | 0 | [0.977, 1.126, 1.168, 1.295, 1.392, 1.482, 1.585, 1.781, 1.933] |  |  |  |  |  | Serum |  |
| 3479 | s-cer4/3 | umol/l | umol/l | 117 | 116 | 100% | name+unit+values | 0 | [0.374, 0.417, 0.443, 0.476, 0.5, 0.546, 0.602, 0.635, 0.702] |  |  |  |  |  | Serum |  |
| 3480 | s-seer.tip |  |  | 702 | 40 | 100% | name | 100 |  |  | N[139] |  |  |  | Serum |  |
| 3481 | s-seerumi |  |  | 867 | 597 | 100% | name | 100 |  |  | N[166] |  |  |  | Serum |  |
| 3482 | s-seerumn |  |  | 947 | 564 | 100% | name | 100 |  |  | N[200] |  |  |  | Serum |  |
| 3483 | s-seerutip |  |  | 251 | 16 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 3484 | s-yer3ab | titre | titre | 385 | 352 | 24% | name+unit+values | 0 | [40, 40, 40, 80, 80, 80, 160, 160, 640] | AF[,320] AM[,320] | N[110];A[34] |  |  |  | Serum |  |
| 3485 | s-yer3ab |  |  | 1224 | 1173 | 76% | name | 98.45 |  | AF[,320] AM[,320] | N[355] | BELOW 98% |  |  | Serum |  |
| 3486 | s-yer9ab | titre | titre | 159 | 142 | 10% | name+unit+values | 0 | [40, 40, 80, 80, 160, 160, 320, 320, 1280] | AF[,160] | N[26];A[40];H[20] |  |  |  | Serum |  |
| 3487 | s-yer9ab |  |  | 1451 | 1381 | 90% | name | 98.97 |  | AF[,160] AM[,160] | N[435] | BELOW 99% |  |  | Serum |  |
| 3488 | s-yerp1ab | titre | titre | 174 | 172 | 11% | name+unit+values | 0 | [40, 40, 40, 40, 40, 40, 40, 40, 80] | AF[,160] AM[,160] | N[27] |  |  |  | Serum |  |
| 3489 | s-yerp1ab |  |  | 1435 | 1359 | 89% | name | 99.23 |  | AF[,160] AM[,160] | N[454] | BELOW 99% |  |  | Serum |  |
| 3490 | s-yerp3ab |  |  | 1524 | 1440 | 95% | name | 99.54 |  | AF[,160] AM[,160] | N[441] | BELOW 99% |  |  | Serum |  |
| 3491 | s-yersabl |  |  | 385 | 320 | 100% | name | 100 |  |  | N[28] |  |  |  | Serum |  |
| 3492 | seerumi |  |  | 109 | 104 | 100% | name | 100 |  |  | N[19] |  |  |  |  |  |
| 3493 | seerumi10 |  |  | 116 | 51 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 3494 | seeruminph | 1 | 1 | 1027 | 687 | 82% | name+unit+values | 0 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.43, 7.45] |  |  |  |  |  |  |  |
| 3495 | seeruminph |  |  | 223 | 168 | 18% | name+values | 5.38 | [7.34, 7.36, 7.38, 7.39, 7.4, 7.41, 7.43, 7.44, 7.46] |  |  |  |  |  |  |  |
| 3496 | ts-egfrish |  |  | 178 | 163 | 100% | name | 100 |  |  | N[13] |  |  |  | Tissue |  |

