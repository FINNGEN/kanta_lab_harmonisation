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
Here is group 1045 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1958 | aa/epasuhdeluku |  |  | 314 | 253 | 100% | name+values | 0.32 | [1.4, 2.2, 2.6, 3.2, 3.8, 4.4, 5, 6, 7.6] |  | N[314] |  |  |  |  |  |
| 1959 | ab-vka-o2s |  |  | 153 | 97 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  |
| 1960 | b-jxkoe |  |  | 110 | 68 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 1961 | b-nk | e6/l | e6/l | 6324 | 2178 | 67% | name+unit+values | 0 | [59, 99, 134, 167, 202, 243, 293, 363, 504] | AF[90,590] AM[90,590] MM[84,724] | N[737];A[1475];L[26] |  | B -NK-solut |  | Blood |  |
| 1962 | b-nk | e9/l | e9/l | 2764 | 1217 | 29% | name+unit+values | 0 | [0.05, 0.08, 0.11, 0.14, 0.18, 0.22, 0.27, 0.34, 0.46] |  | N[806];A[216];L[99];H[12] |  | B -NK-solut |  | Blood |  |
| 1963 | b-nk |  |  | 376 | 293 | 4% | name+values | 73.4 | [0.06, 0.15, 0.21, 0.31, 0.47, 0.73, 87, 153, 233] | AF[84,724] AM[84,724] | N[12];A[71] |  | B -NK-solut |  | Blood |  |
| 1964 | b-nk,nk-solut | e9/l | e9/l | 131 | 101 | 100% | name+unit+values | 0 | [0.09, 0.12, 0.16, 0.2, 0.23, 0.28, 0.36, 0.42, 0.59] |  | N[81];A[24] |  |  |  | Blood |  |
| 1965 | b-sop.koe |  |  | 174 | 148 | 100% | name | 100 |  |  |  | NEG 7% |  |  | Blood |  |
| 1966 | dialyysinriittävyydensuhdeluku |  |  | 117 | 22 | 100% | name | 0 |  |  |  |  |  |  |  |  |
| 1967 | down-riskisuhde |  |  | 230 | 207 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1968 | fs-kolesteroli/hdl-kolesteroli-suhde |  |  | 382 | 321 | 100% | name+values | 54.97 | [2.2, 2.4, 2.7, 2.9, 3.2, 3.4, 3.8, 4.1, 4.6] |  |  |  |  |  | Fasting serum |  |
| 1969 | fs-kolesterolinjahdl-kolesterolinsuhde |  |  | 303 | 251 | 100% | name+values | 20.13 | [2.3, 2.6, 2.9, 3.1, 3.3, 3.6, 4, 4.5, 5.2] |  | N[229] |  |  |  | Fasting serum |  |
| 1970 | hdl-kol/kol-suhde | ratio | ratio | 331 | 131 | 100% | name+unit+values | 0 | [0.2, 0.23, 0.25, 0.27, 0.29, 0.32, 0.34, 0.38, 0.41] | AF[0.2,] AM[0.2,] | N[301];A[30] |  |  |  |  |  |
| 1971 | histamp |  |  | 356 | 353 | 100% | name | 100 |  |  |  |  | Histamiinialtistuskoe, keuhkoputket |  |  |  |
| 1972 | kappa-lambda-suhde,kevytketjut,vapaat | ratio | ratio | 470 | 274 | 95% | name+unit+values | 0 | [0.2, 0.64, 0.77, 0.88, 0.95, 1.03, 1.14, 1.64, 6.69] | AF[0.31,1.56] AM[0.31,1.56] | N[297];A[10];L[54];H[88] |  |  |  |  |  |
| 1973 | kappa/lambda-suhde,kevytketjut,vapaat | ratio | ratio | 208 | 101 | 92% | name+unit+values | 0 | [0.01, 0.65, 0.72, 0.8, 0.85, 0.92, 0.98, 1.1, 1.49] |  | A[45] |  |  |  |  |  |
| 1974 | kol.kvot |  |  | 179 | 124 | 100% | name+values | 0 | [2.3, 2.6, 2.87, 3.06, 3.29, 3.6, 4.11, 4.42, 5.37] | AF[0.4,6.6] AM[0.4,6.6] | N[163];A[16] |  |  |  |  |  |
| 1975 | kolesteroli/hdl-suhdevv65 |  |  | 250 | 226 | 100% | name+values | 0 | [2.1, 2.4, 2.5, 2.7, 2.9, 3.1, 3.3, 3.7, 4] |  | N[223];H[27] |  |  |  |  |  |
| 1976 | kolesterolinjahdl-kolest.suhde |  | ratio | 268 | 163 | 100% | name+unit+values | 0.37 | [2.6, 2.8, 3, 3.2, 3.4, 3.6, 3.8, 4.1, 4.7] |  | N[207] |  |  |  |  |  |
| 1977 | l-nst | % | % | 9164 | 2985 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 5] | AF[0,5] AM[0,5] | N[125];A[761] |  |  |  | Leukocyte |  |
| 1978 | l-nst |  |  | 144 | 93 | 2% | name | 100 |  | AF[0,6] AM[0,6] | N[131] |  |  |  | Leukocyte |  |
| 1979 | la-t-solut |  |  | 160 | 133 | 100% | name | 100 |  |  | N[61] |  |  | T-solureseptori gamma/delta-positiiviset solut ohutsuolen pintaepiteelissä |  |  |
| 1980 | li-bam42/bam40suhdeluku |  |  | 101 | 100 | 100% | name+values | 1.98 | [0.037, 0.041, 0.044, 0.053, 0.06, 0.075, 0.086, 0.091, 0.1] |  | N[44];A[57] |  |  |  | Cerebrospinal fluid |  |
| 1981 | lks-kokeet |  |  | 109 | 40 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1982 | ly-nk | % | % | 4021 | 1860 | 94% | name+unit+values | 0 | [4, 6, 8, 9, 11, 14, 17, 21, 29] | AF[5,26] AM[5,26] MM[5,26] | N[779];A[603];L[88];H[52] |  |  | NK-solut | Lymphocyte |  |
| 1983 | ly-nk |  |  | 252 | 190 | 6% | name | 97.22 |  | AF[5,26] AM[5,26] | N[10];A[48] |  |  | NK-solut | Lymphocyte |  |
| 1984 | omega6/omega3suhdeluku |  |  | 330 | 265 | 100% | name+values | 0.3 | [4.1, 4.8, 5.5, 6, 6.5, 7.1, 7.7, 8.3, 9.3] |  |  |  |  |  |  |  |
| 1985 | p-lh:njafsh:nsuhde |  |  | 139 | 126 | 100% | name+values | 2.16 | [0.6, 0.7, 0.8, 1, 1.1, 1.4, 1.6, 1.9, 2.5] |  | N[35] |  |  |  | Plasma |  |
| 1986 | psavapaanjatotaalinsuhde |  |  | 194 | 136 | 72% | name | 100 |  |  | N[94] |  |  |  |  |  |
| 1987 | s-kol/kol-hdl-suhde |  |  | 126 | 102 | 100% | name+values | 36.51 | [2.6, 2.9, 3.2, 3.3, 3.5, 3.7, 4, 4.5, 5] |  | N[103];A[23] |  |  |  | Serum |  |
| 1988 | s-osacdt | mg/l | mg/l | 4577 | 2971 | 91% | name+unit+values | 0 | [29.3, 33, 35.9, 38.2, 40.6, 43.2, 46.4, 50.8, 59.2] |  | N[321] |  |  |  | Serum |  |
| 1989 | s-osacdt |  |  | 432 | 374 | 9% | name+values | 2.55 | [27.2, 32.2, 34.2, 37.1, 40.1, 42, 45.2, 49.9, 61.7] |  |  | BELOW 2% |  |  | Serum |  |
| 1990 | s-osacdtr | g/l | g/l | 4461 | 2885 | 91% | name+unit+values | 0 | [2.03, 2.22, 2.34, 2.45, 2.55, 2.67, 2.79, 2.94, 3.16] |  | N[317] |  |  |  | Serum |  |
| 1991 | s-osacdtr |  |  | 455 | 393 | 9% | name+values | 7.69 | [1.93, 2.16, 2.32, 2.46, 2.57, 2.69, 2.84, 2.98, 3.21] |  |  | BELOW 7% |  |  | Serum |  |
| 1992 | s-ovomuke | u/ml | u/ml | 467 | 309 | 86% | name+unit+values | 0.21 | [0, 0.01, 0.05, 0.18, 0.48, 1.41, 3.39, 8.4, 34.5] |  | N[70];A[128];H[116] |  |  |  | Serum |  |
| 1993 | s-psavapaanjatotaalinsuhde | % | % | 125 | 87 | 27% | name+unit+values | 0 | [11, 13, 15, 17, 19, 21, 24, 27, 32] | AM[15,] | N[87];A[24] |  |  |  | Serum |  |
| 1994 | s-psavapaanjatotaalinsuhde |  |  | 345 | 272 | 73% | name | 100 |  |  | N[158] |  |  |  | Serum |  |
| 1995 | s-yskät |  |  | 102 | 99 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 1996 | sprxkoe1 |  |  | 156 | 94 | 100% | name | 100 |  |  | N[71] |  |  |  |  |  |
| 1997 | u-osmoe | mosm/kgh2o | mosm/kgh2o | 398 | 290 | 97% | name+unit+values | 0 | [309, 385, 439, 479, 530, 580, 642, 739, 848] | AF[100,900] | N[367];A[31] |  |  |  | Urine |  |
| 1998 | u-osmoet | mosm/kgh2o | mosm/kgh2o | 356 | 218 | 100% | name+unit+values | 0 | [170, 260, 300, 380, 420, 460, 590, 630, 800] | AF[400,] AM[400,] | N[184];A[172] |  |  |  | Urine |  |
| 1999 | u-osmoie | mosm/kgh2o | mosm/kgh2o | 281 | 129 | 47% | name+unit+values | 0 | [284, 353, 396, 429, 457, 508, 552, 619, 721] |  | A[11] |  |  |  | Urine |  |
| 2000 | u-osmoie |  |  | 323 | 260 | 53% | name+values | 13.93 | [402, 448, 508, 553, 597, 656, 711, 793, 944] | AF[300,900] AM[300,900] | N[52] |  |  |  | Urine |  |

