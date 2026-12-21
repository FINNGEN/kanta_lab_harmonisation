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
Here is group 115 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5164 | -h-ind |  | index | 41191 | 12426 | 100% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.03, 0.05, 0.09, 2, 6] |  | N[9267] |  |  |  |  | Index |
| 5165 | -i-ind |  | index | 9851 | 2548 | 100% | name+unit+values | 0.02 | [0, 0, 0, 1, 1, 1, 1, 1, 2] |  | N[58] |  |  |  |  | Index |
| 5166 | -ifkuvio |  |  | 330 | 261 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5167 | -l-ind |  | index | 15091 | 4295 | 100% | name+unit+values | 0.01 | [0.01, 0.09, 0.25, 7, 8, 10, 13, 16, 22] |  | N[4749] |  |  |  |  | Index |
| 5168 | ab-cl | mmol/l | mmol/l | 1123 | 636 | 100% | name+unit+values | 0 | [97, 100, 102, 104, 105, 106, 108, 109, 111] | AM[96,111] | A[193] |  |  | Kloridi | Arterial blood | Clearance |
| 5169 | ab-kloridi | mmol/l | mmol/l | 656 | 404 | 99% | name+unit+values | 0 | [95, 99, 101, 103, 105, 106, 107, 109, 111] |  | L[73];H[58] |  |  |  | Arterial blood |  |
| 5170 | afer-diffi |  |  | 204 | 151 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5171 | akustrhino |  |  | 256 | 254 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5172 | asat/trombosyytit-indeksi |  |  | 203 | 127 | 100% | name+values | 1.48 | [0.17, 0.2, 0.21, 0.25, 0.3, 0.32, 0.4, 0.5, 0.8] |  | N[15];A[12];H[22] |  |  |  |  |  |
| 5173 | b-cl | mmol/l | mmol/l | 51876 | 8127 | 87% | name+unit+values | 0 | [99, 102, 104, 105, 106, 107, 108, 110, 112] | AF[99,109] AM[99,109] MF[99,109] MM[99,109] | A[15283] |  |  | Kloridi | Blood | Clearance |
| 5174 | b-cl |  |  | 8069 | 1488 | 13% | name | 100 |  | AF[99,109] AM[99,109] | A[2840] |  |  | Kloridi | Blood | Clearance |
| 5175 | b-d-dimer | mg/l | mg/l | 538 | 423 | 92% | name+unit+values | 0 | [0.16, 0.2, 0.24, 0.3, 0.35, 0.48, 0.64, 0.89, 1.67] | AF[,0.5] AM[,0.5] | N[18];A[180];H[20] |  |  |  | Blood |  |
| 5176 | b-kloridi | mmol/l | mmol/l | 11703 | 2776 | 99% | name+unit+values | 0 | [97, 100, 102, 104, 105, 106, 107, 108, 110] | AF[99,109] AM[99,109] | N[2510];A[2206];L[604];H[354] |  |  |  | Blood |  |
| 5177 | b-mkimer |  |  | 948 | 97 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 5178 | bu-diffi |  |  | 117 | 105 | 100% | name | 100 |  |  |  |  |  | Solut, erittelylaskenta; Leukosyytit, erittelylaskenta |  |  |
| 5179 | c6-indeksi |  |  | 1795 | 1205 | 100% | name+values | 1.62 | [0.19, 0.33, 0.49, 0.82, 1.63, 3.4, 6.12, 7.96, 9.34] | AF[,1.09] AM[,1.09] | N[7];A[982] | ABOVE <1% |  |  |  |  |
| 5180 | cb-inr-o |  |  | 711 | 32 | 100% | name | 0 |  |  |  |  |  |  | Capillary blood | Qualitative test (also semi-quantitative) |
| 5181 | ckd-epi-yhtälö | ml/min/173m2 | ml/min/173m2 | 12952 | 2200 | 100% | name+unit+values | 0 | [38, 50, 59, 66, 72, 79, 85, 91, 99] | AF[59,] AM[59,] | N[134];A[4541] |  |  |  |  |  |
| 5182 | covid-19aghoi |  |  | 476 | 335 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  |
| 5183 | d-dimer | mg/l | mg/l | 466 | 294 | 74% | name+unit+values | 0.21 | [0.16, 0.21, 0.27, 0.34, 0.42, 0.51, 0.65, 0.97, 1.6] | AF[0,0.5] AM[0,0.5] | N[266];A[161] |  |  |  |  |  |
| 5184 | d-dimer |  |  | 165 | 140 | 26% | name | 100 |  | AF[0,0.5] AM[0,0.5] | N[27];A[6] | ABOVE 4%, BELOW 12% |  |  |  |  |
| 5185 | down-riskisuhde,2.-sikiö |  |  | 118 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5186 | du-cl | mmol | mmol | 423 | 369 | 81% | name+unit+values | 0 | [82, 103, 124, 139, 159, 174, 205, 248, 309] | AF[85,260] AM[85,260] | N[71];A[114];L[16];H[26] |  | dU-Kloridi |  | 24-hour urine | Clearance |
| 5187 | fibrosis-4-indeksi |  |  | 4511 | 3678 | 100% | name+values | 1.31 | [0.74, 0.93, 1.08, 1.23, 1.4, 1.57, 1.79, 2.07, 2.55] |  | N[225] |  |  |  |  |  |
| 5188 | fibrosis-4indeksi |  |  | 1024 | 896 | 100% | name+values | 22.56 | [0.54, 0.72, 0.85, 0.99, 1.17, 1.35, 1.6, 1.87, 2.53] |  | N[481];A[66] |  |  |  |  |  |
| 5189 | fibrosis-4indeksi,klooni |  |  | 258 | 258 | 100% | name+values | 0 | [0.73, 0.87, 1.01, 1.16, 1.32, 1.52, 1.77, 1.97, 2.47] | AF[,2.67] AM[,2.67] | N[237];A[21] |  |  |  |  |  |
| 5190 | fp-kol-ind |  | mmol/l | 5096 | 3107 | 100% | name+unit+values | 0.55 | [2.3, 2.6, 2.9, 3.1, 3.4, 3.6, 4, 4.4, 5.2] | AF[,4] AM[,4] MF[,4] MM[,4] | N[1887];A[1486] |  |  |  | Fasting plasma | Index |
| 5191 | fp-pthint | pmol/l | pmol/l | 1198 | 304 | 98% | name+unit+values | 0 | [4.2, 6, 8.2, 10.4, 13.6, 18.8, 25.6, 37.5, 60.4] | AF[1,6.8] AM[1,6.8] | A[819] |  |  |  | Fasting plasma |  |
| 5192 | hc-diffi |  |  | 158 | 98 | 100% | name | 100 |  |  | N[158] |  |  | Solut, erittelylaskenta; Leukosyytit, erittelylaskenta |  |  |
| 5193 | hemolyysi-indeksi |  |  | 1432 | 872 | 100% | name+values | 0.98 | [0, 0.02, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.1] |  | N[1432] |  |  |  |  |  |
| 5194 | igf1-pitoisuudensd-score |  |  | 130 | 109 | 100% | name+values | 0 | [-2, -0.9, -0.6, -0.3, 0.1, 0.6, 1, 1.5, 2.5] |  | N[27];A[30] |  |  |  |  |  |
| 5195 | ikäryhmä | mmol/l | mmol/l | 154 | 52 | 40% | name+unit | 0 |  |  | H[40] |  |  |  |  |  |
| 5196 | koira,hils | u/ml | u/ml | 165 | 163 | 22% | name+unit+values | 0 | [0.37, 0.48, 0.61, 0.88, 1.8, 2.4, 3.8, 9.5, 29] | AF[,0.35] | A[151] |  |  |  |  |  |
| 5197 | koira,hils |  |  | 596 | 565 | 78% | name+values | 78.86 | [0.39, 0.55, 0.82, 1.2, 2.2, 3, 4.5, 7.5, 16] | AF[,0.35] AM[,0.35] | A[120] | BELOW 79% |  |  |  |  |
| 5198 | lipemia-indeksi |  |  | 1100 | 797 | 100% | name+values | 1 | [-0.04, -0.02, 0, 0.02, 0.04, 0.06, 0.08, 0.12, 0.17] |  | N[1100] |  |  |  |  |  |
| 5199 | ntmomk2,2.-sikiö |  |  | 118 | 118 | 100% | name | 86.44 |  |  |  |  |  |  |  |  |
| 5200 | p-cl | mmol/l | mmol/l | 456928 | 58130 | 100% | name+unit+values | 0.01 | [98, 101, 103, 104, 105, 107, 108, 109, 111] | AF[99,111] AM[99,111] MF[93,113] MM[93,113] | N[228595];A[21642];L[31166];LL[402];H[31980];HH[16] |  | P -Kloridi |  | Plasma | Clearance |
| 5201 | p-cl |  |  | 2114 | 1693 | 0% | name+values | 75.21 | [97, 100, 102, 104, 105, 106, 107, 108, 110] | AF[96,111] AM[96,111] MF[96,111] MM[96,111] | N[179];A[153];L[21];H[6] | BELOW <1% | P -Kloridi |  | Plasma | Clearance |
| 5202 | p-einr | inr | inr | 2709 | 90 | 100% | name+unit+values | 0 | [1.8, 2, 2.2, 2.3, 2.4, 2.5, 2.7, 2.9, 3.2] |  | A[844] |  |  |  | Plasma |  |
| 5203 | p-inr | form | form | 229 | 25 | 0% | name+unit | 0 |  |  |  |  |  |  | Plasma |  |
| 5204 | p-inr | inr | inr | 1170946 | 50327 | 99% | name+unit+values | 0 | [1.5, 1.9, 2.1, 2.3, 2.4, 2.6, 2.7, 3, 3.3] | AF[2,3] AM[2,3] MF[2,3] MM[2,3.5] | N[39049];A[230470];AA[45];L[107874];H[77827];HH[968] |  |  |  | Plasma |  |
| 5205 | p-inr | ng | ng | 382 | 38 | 0% | name+unit | 0 |  |  | A[67] |  |  |  | Plasma |  |
| 5206 | p-inr |  |  | 10278 | 6206 | 1% | name | 100 |  | AF[2,3.5] AM[2,3] | N[126];A[1233];L[249];H[46];HH[185] | ABOVE 5%, BELOW 10% |  |  | Plasma |  |
| 5207 | p-inr-o |  |  | 1061 | 870 | 100% | name+values | 37.13 | [1, 1, 1.1, 1.1, 1.3, 1.6, 1.8, 2.2, 2.8] |  |  |  |  |  | Plasma | Qualitative test (also semi-quantitative) |
| 5208 | p-kloridi | mmol/l | mmol/l | 342 | 259 | 97% | name+unit+values | 0 | [94, 98, 100, 102, 103, 104, 106, 107, 108] | AF[96,111] AM[96,111] | N[217];A[10];L[38] |  |  |  | Plasma |  |
| 5209 | p-tkfiddo | mg/l | mg/l | 192 | 147 | 52% | name+unit+values | 0 | [0.14, 0.19, 0.22, 0.26, 0.33, 0.46, 0.54, 0.74, 1.27] | AF[,0.5] AM[,0.5] | N[108];A[65] |  |  |  | Plasma |  |
| 5210 | p-tkfiddo |  |  | 180 | 158 | 48% | name+values | 15.56 | [0.18, 0.24, 0.3, 0.34, 0.39, 0.49, 0.7, 1, 1.7] |  | N[100];A[62] | BELOW 4% |  |  | Plasma |  |
| 5211 | pika-covid-19ag |  |  | 294 | 178 | 100% | name | 100 |  |  |  | POS 2%, NEG 91% |  |  |  |  |
| 5212 | ps-inr |  |  | 319 | 14 | 100% | name | 5.02 |  |  |  |  |  |  | Pharyngeal secretion |  |
| 5213 | pt-ada-ind |  |  | 626 | 455 | 100% | name+values | 2.56 | [0.3, 0.5, 0.6, 0.7, 0.9, 1, 1.2, 1.5, 2.3] |  | A[226] |  |  |  | Patient | Index |
| 5214 | pt-fibrosis-4indeksi | 1 | 1 | 1084 | 941 | 90% | name+unit+values | 0 | [0.65, 0.8, 0.96, 1.1, 1.25, 1.41, 1.62, 1.94, 2.52] | AF[,2.67] AM[,2.67] | N[201];A[220];H[11] |  |  |  | Patient |  |
| 5215 | pt-obd-his |  |  | 877 | 877 | 100% | name | 100 |  |  | N[316];A[7];AA[60] |  |  |  | Patient |  |
| 5216 | pt-ureaindeksi |  |  | 208 | 35 | 100% | name | 52.4 |  |  |  |  |  |  | Patient |  |
| 5217 | s-albind | g/l | g/l | 815 | 754 | 84% | name+unit+values | 0.12 | [34.4, 37.6, 39.4, 40.8, 42.1, 43.1, 44.1, 45.2, 47.1] |  | A[186] |  |  |  | Serum |  |
| 5218 | s-albind |  |  | 156 | 141 | 16% | name+values | 25.64 | [33.3, 36.6, 39, 39.9, 41, 42, 42.9, 43.4, 46] | AF[34.8,46.1] AM[36.1,47.5] | A[23] |  |  |  | Serum |  |
| 5219 | s-br | mmol/l | mmol/l | 136 | 9 | 100% | name+unit | 2.21 |  |  | N[58] |  | S -Bromidi |  | Serum |  |
| 5220 | s-cl | mmol/l | mmol/l | 213 | 128 | 100% | name+unit+values | 0 | [98, 100, 101, 102, 103, 104, 105, 106, 108] | AF[99,111] AM[99,111] | N[68];A[6];L[13] |  | S -Kloridi |  | Serum | Clearance |
| 5221 | s-eläiner | u/ml | u/ml | 220 | 218 | 63% | name+unit+values | 0 | [0.01, 0.02, 0.02, 0.03, 0.04, 0.07, 0.11, 0.32, 1.97] | AF[,0.35] AM[,0.35] MF[,0.35] | N[25];A[30];H[14] |  |  |  | Serum |  |
| 5222 | s-eläiner |  |  | 129 | 113 | 37% | name+values | 52.71 | [0.01, 0.01, 0.02, 0.02, 0.02, 0.03, 0.03, 0.07, 0.23] | AF[0,0.35] | N[37] | BELOW 29% |  |  | Serum |  |
| 5223 | s-heinäer | u/ml | u/ml | 176 | 175 | 83% | name+unit+values | 0 | [0.01, 0.02, 0.02, 0.02, 0.03, 0.04, 0.1, 0.66, 5.15] | AF[,0.35] AM[,0.35] MF[,0.35] | N[34];A[26];H[14] |  |  |  | Serum |  |
| 5224 | s-kubico |  |  | 571 | 495 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 5225 | saline |  |  | 946 | 621 | 100% | name+values | 3.38 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  |  |  |
| 5226 | tr13riskisuhde,2.-sikiö |  |  | 118 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5227 | tr18riskisuhde,2.-sikiö |  |  | 118 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5228 | u-cl | mmol/l | mmol/l | 211 | 131 | 86% | name+unit+values | 1.42 | [30, 50, 63, 74, 86, 96, 113, 132, 174] |  | N[36] |  | U -Kloridi |  | Urine | Clearance |
| 5229 | u-i | ug/l | ug/l | 322 | 251 | 92% | name+unit+values | 0 | [45, 61, 77, 96, 115, 135, 161, 202, 307] | AF[100,199] | N[251];L[24];H[15] |  | U -Jodidi |  | Urine |  |
| 5230 | u-kreintp | mmol/l | mmol/l | 913 | 606 | 98% | name+unit+values | 0 | [2.4, 3.3, 4, 4.9, 5.9, 6.9, 8.3, 10.3, 13.5] | AF[2.7,19] | N[443];A[42];L[138];H[56] |  |  |  | Urine |  |
| 5231 | u-odling |  |  | 238 | 118 | 100% | name | 100 |  |  | N[238] | NEG 27% |  |  | Urine |  |

