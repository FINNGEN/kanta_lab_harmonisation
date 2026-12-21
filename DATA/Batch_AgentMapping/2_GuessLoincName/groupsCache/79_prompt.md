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
Here is group 79 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3497 | -pr+np | % | % | 1415 | 1060 | 100% | name+unit+values | 0 | [21, 31, 39, 44, 50, 56, 61, 67, 74] | AM[40,] | N[520];A[191];L[239] |  |  |  |  |  |
| 3498 | b-erybla | e9/l | e9/l | 1256425 | 99802 | 99% | name+unit+values | 0.31 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] MF[,0.02] MM[,0.02] | N[228338];A[31312];H[8345] |  |  |  | Blood |  |
| 3499 | b-erybla |  |  | 16161 | 9888 | 1% | name | 100 |  | AF[,0.02] AM[,0.02] MF[,0.02] | N[1220];A[21] |  |  |  | Blood |  |
| 3500 | b-erytbl | e9/l | e9/l | 1110 | 613 | 34% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] | N[1110] |  |  |  | Blood |  |
| 3501 | b-erytbl | u/100l | u/100l | 1457 | 563 | 45% | name+unit+values | 0 | [0, 0, 1, 1, 1, 1, 2, 3, 6] | AF[,0] AM[,0] MF[,0] | A[1067] |  |  |  | Blood |  |
| 3502 | b-erytbl |  |  | 619 | 275 | 19% | name+values | 56.06 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | A[87] |  |  |  | Blood |  |
| 3503 | b-erytp | e12/l | e12/l | 7635 | 4767 | 100% | name+unit+values | 0 | [4.07, 4.3, 4.4, 4.5, 4.67, 4.8, 4.9, 5, 5.29] | AF[3.85,5.2] AM[4.2,5.7] MF[3.85,5.2] MM[4.2,5.7] | N[1167];L[576];H[241] |  |  |  | Blood |  |
| 3504 | b-ntprobnp | ng/l | ng/l | 898 | 449 | 67% | name+unit+values | 0 | [116, 197, 288, 454, 651, 980, 1592, 2401, 4419] | AF[,125] AM[,125] | A[798] |  |  |  | Blood |  |
| 3505 | b-ntprobnp |  |  | 434 | 258 | 33% | name+values | 30.18 | [127, 184, 281, 410, 592, 865, 1467, 2558, 4192] | AF[,125] | A[314] | ABOVE 9%, BELOW 21% |  |  | Blood |  |
| 3506 | du-prot. | mg | mg/24h | 1702 | 1075 | 83% | name+unit+values | 0 | [130, 172, 216, 289, 419, 600, 954, 1630, 3350] | AF[0,150] AM[0,150] | N[199];A[111];H[1366] |  |  |  | 24-hour urine |  |
| 3507 | du-prot. |  |  | 339 | 241 | 17% | name | 100 |  |  | N[216] |  |  |  | 24-hour urine |  |
| 3508 | e-erybla | e9/l | e9/l | 380 | 143 | 89% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Erythrocyte |  |
| 3509 | e-erytbla | e9/l | e9/l | 20587 | 2926 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0.01] | AF[,0.02] AM[,0.02] | A[397] |  |  |  | Erythrocyte |  |
| 3510 | e-erytbla |  |  | 730 | 492 | 3% | name | 100 |  | AF[,0.02] AM[,0.02] |  |  |  |  | Erythrocyte |  |
| 3511 | li-eryt-1 |  |  | 221 | 207 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |
| 3512 | li-eryt-3 | e6/l | e6/l | 240 | 224 | 96% | name+unit+values | 0 | [0, 0, 0, 1, 1, 3, 8, 24, 131] |  | A[148] |  |  |  | Cerebrospinal fluid |  |
| 3513 | p-ntprobnp | ng/l | ng/l | 1429 | 409 | 88% | name+unit+values | 0 | [162, 293, 451, 669, 946, 1310, 1878, 2747, 5293] | AF[0,300] AM[0,300] | N[295];A[1134] |  |  |  | Plasma |  |
| 3514 | p-ntprobnp |  |  | 204 | 104 | 12% | name | 100 |  | AF[0,300] | N[85];A[119] | BELOW 40% |  |  | Plasma |  |
| 3515 | p-pbnp-o | ng/l | ng/l | 223 | 165 | 86% | name+unit+values | 0 | [128, 233, 362, 716, 1077, 1724, 2546, 4639, 5969] |  | A[16];H[78] |  |  |  | Plasma | Qualitative test (also semi-quantitative) |
| 3516 | p-prbnpvt | ng/l | ng/l | 110 | 94 | 66% | name+unit+values | 0 | [89, 156, 240, 391, 557, 1343, 2173, 2986, 5537] | AF[,125] AM[,125] | A[83] |  |  |  | Plasma |  |
| 3517 | p-pro-bnp | ng/l | ng/l | 715 | 262 | 96% | name+unit+values | 0 | [75, 158, 322, 557, 868, 1328, 1866, 2519, 4730] | AF[0,738] AM[0,486] | N[283];A[432] |  |  |  | Plasma |  |
| 3518 | p-probnp(k | ng/l | ng/l | 199 | 145 | 96% | name+unit+values | 0 | [48, 110, 184, 299, 434, 592, 818, 1650, 2800] | AF[,285] AM[,486] | A[105] |  |  |  | Plasma |  |
| 3519 | p-probnp(ksks) | ng/l | ng/l | 594 | 298 | 89% | name+unit+values | 0 | [97, 155, 233, 362, 540, 832, 1340, 2280, 3430] | AF[0,285] AM[0,486] | A[349] |  |  |  | Plasma |  |
| 3520 | p-probnp(pika) | ng/l | ng/l | 103 | 61 | 87% | name+unit+values | 0 | [143, 302, 503, 748, 1080, 1523, 2349, 2912, 4372] | AF[0,352] AM[0,229] | N[18];H[85] |  |  |  | Plasma |  |
| 3521 | p-probnpvt | ng/l | ng/l | 198 | 87 | 85% | name+unit+values | 0 | [110, 201, 320, 458, 733, 1106, 1750, 2468, 3728] | AF[0,125] AM[0,] | N[22];A[176] |  |  |  | Plasma |  |
| 3522 | p-protc | % | % | 163 | 161 | 68% | name+unit+values | 0 | [88, 96, 104, 109, 114, 124, 128, 136, 153] | AF[73,126] AM[73,126] | A[30];H[23] |  |  |  | Plasma |  |
| 3523 | p-vprobnp | ng/l | ng/l | 109 | 46 | 100% | name+unit | 0 |  |  | A[96] |  |  |  | Plasma |  |
| 3524 | s-prltot | mu/l | mu/l | 252 | 228 | 93% | name+unit+values | 0 | [208, 263, 326, 385, 436, 512, 642, 795, 1273] | AF[102,496] AM[86,324] | A[123] |  |  |  | Serum |  |
| 3525 | s-propgly |  |  | 376 | 248 | 100% | name | 100 |  |  | N[151] |  |  |  | Serum |  |
| 3526 | s-prot+fr |  |  | 239 | 178 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 3527 | s-protks | g/l | g/l | 215 | 158 | 100% | name+unit+values | 0 | [57, 61, 64, 65, 67, 68, 70, 72.7, 75.6] |  | A[53] |  |  |  | Serum |  |
| 3528 | s-tr1tutk |  |  | 213 | 199 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 3529 | u-ery |  |  | 3782 | 2080 | 100% | name+values | 97.65 | [1, 2, 2, 2, 2, 3, 3, 3, 3] |  |  | POS 41%, NEG 31% |  |  | Urine |  |
| 3530 | u-eryt,tk |  |  | 127 | 117 | 100% | name+values | 37.01 | [0, 0, 1, 1, 2, 3, 3, 4, 4] | AF[,0] AM[,0] |  | POS 36%, NEG 11% |  |  | Urine |  |
| 3531 | u-eryt-0 |  |  | 1007 | 437 | 100% | name | 98.71 |  |  | A[140] | POS 14%, NEG 85% |  |  | Urine |  |
| 3532 | u-eryt-fk |  |  | 123 | 111 | 100% | name | 100 |  |  |  |  |  |  | Urine |  |
| 3533 | u-eryt-hy |  |  | 2694 | 1408 | 100% | name | 100 |  |  | A[1349] | POS 50%, NEG 48% |  |  | Urine |  |
| 3534 | u-eryt-ov |  |  | 813 | 548 | 100% | name | 97.54 |  |  |  | POS 43%, NEG 41% |  |  | Urine |  |
| 3535 | u-eryt-pi |  |  | 421 | 272 | 100% | name+values | 66.98 | [1, 1, 2, 2, 2, 2, 3, 3, 3] |  |  | POS 38%, NEG 48% |  |  | Urine |  |
| 3536 | u-eryt-pika |  |  | 247 | 185 | 100% | name | 74.49 |  |  |  | POS 32%, NEG 51% |  |  | Urine |  |
| 3537 | u-eryt. |  |  | 320 | 290 | 97% | name+values | 1.25 | [2.6, 3.8, 4.4, 5.7, 7.3, 10.2, 13.2, 22.4, 76.8] |  |  |  |  |  | Urine |  |
| 3538 | u-erytla | e6/l | e6/l | 2595 | 1462 | 97% | name+unit+values | 0.04 | [5, 6, 8, 9, 12, 15, 20, 31, 73] | AF[,20] AM[,20] | A[841] |  |  |  | Urine |  |
| 3539 | u-erytstix |  |  | 1439 | 1006 | 100% | name+values | 73.8 | [1, 2, 2, 2, 3, 3, 3, 4, 25] |  |  | POS 44%, NEG 31% |  |  | Urine |  |
| 3540 | u-prot,tk |  |  | 128 | 118 | 100% | name+values | 39.84 | [0, 0, 0, 1, 1, 1, 1, 1, 2] | AF[,0] AM[,0] |  | POS 34%, NEG 12% |  |  | Urine |  |
| 3541 | u-prot,u-gluk |  |  | 134 | 23 | 100% | name | 100 |  |  |  | NEG 90% |  |  | Urine |  |
| 3542 | u-prot-0 |  |  | 182 | 130 | 100% | name | 71.98 |  |  | N[167] | POS 10% |  |  | Urine |  |
| 3543 | u-prot-de |  |  | 155 | 152 | 100% | name+values | 0 | [1101, 1185, 1256, 1322, 1375, 1443, 1551, 1652, 1812] |  |  |  |  |  | Urine |  |
| 3544 | u-prot-hy |  |  | 2720 | 1412 | 100% | name | 100 |  |  | A[945] | POS 35%, NEG 65% |  |  | Urine |  |
| 3545 | u-prot-o. |  |  | 25728 | 11456 | 100% | name | 99.96 |  |  | N[6955] | POS 22%, NEG 77% |  |  | Urine |  |
| 3546 | u-prot-ou |  |  | 1081 | 562 | 100% | name | 100 |  |  | A[179] | NEG 83% |  |  | Urine |  |
| 3547 | u-prot-ov |  |  | 799 | 546 | 100% | name | 98 |  |  |  | POS 32%, NEG 60% |  |  | Urine |  |
| 3548 | u-prot-pi |  |  | 420 | 272 | 100% | name+values | 75.71 | [1, 1, 1, 1, 2, 2, 2, 2, 3] |  |  | POS 29%, NEG 64% |  |  | Urine |  |
| 3549 | u-prot-pika |  |  | 247 | 185 | 100% | name | 77.33 |  |  |  | POS 28%, NEG 60% |  |  | Urine |  |
| 3550 | u-protkre | mg/mmol | mg/mmol | 121 | 20 | 100% | name+unit | 0 |  |  |  |  |  |  | Urine |  |

