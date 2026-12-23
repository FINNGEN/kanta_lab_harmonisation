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
Here is group 90 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4084 | -bil | umol/l | umol/l | 453 | 284 | 82% | name+unit+values | 0 | [8, 11, 18, 25, 36, 52, 90, 156, 425] |  | N[149] |  | -Bilirubiini |  |  |  |
| 4085 | bilirubiini | umol/l | umol/l | 3763 | 2568 | 95% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 12, 16, 24] | AF[5,25] | N[3126];A[15];L[302];H[320] |  |  |  |  |  |
| 4086 | bilirubiini |  |  | 213 | 150 | 5% | name | 100 |  | AF[5,25] | N[28];L[12] | BELOW 6% |  |  |  |  |
| 4087 | cb-bil | umol/l | umol/l | 331 | 151 | 7% | name+unit+values | 0 | [11, 20, 22, 26, 33, 45, 104, 156, 214] |  |  |  | cB-Bilirubiini |  | Capillary blood |  |
| 4088 | cb-bil |  |  | 4257 | 1921 | 93% | name | 100 |  |  | N[6] | BELOW 20% | cB-Bilirubiini |  | Capillary blood |  |
| 4089 | ferritiini | ug/l | ug/l | 434 | 364 | 82% | name+unit+values | 0 | [20, 31, 42, 53, 65, 81, 99, 145, 235] | AF[13,150] AM[30,400] | N[349];A[85] |  |  |  |  |  |
| 4090 | fp-bil | umol/l | umol/l | 111 | 83 | 100% | name+unit+values | 0 | [5, 6.4, 7.1, 8.7, 9.4, 10.2, 12, 14.8, 27.4] |  | A[25] |  |  | Bilirubiini; -Bilirubiini | Fasting plasma |  |
| 4091 | fp-insu | mu/l | mu/l | 1965 | 1261 | 93% | name+unit+values | 0.46 | [4, 5, 7, 9, 12, 14.4, 19, 24, 36] | AF[2.6,25] AM[3,25] | N[247];A[362];H[11] |  | fP-Insuliini |  | Fasting plasma |  |
| 4092 | fp-insu |  |  | 157 | 118 | 7% | name+values | 37.58 | [7, 8, 12, 14, 17, 20, 23, 27, 34] | AF[2.6,25] AM[2.6,25] | A[35] | BELOW 15% | fP-Insuliini |  | Fasting plasma |  |
| 4093 | fs-gastr | pmol/l | pmol/l | 1226 | 667 | 84% | name+unit+values | 0.08 | [7, 9, 11, 13, 17, 25, 39, 70.5, 144.4] | AF[6.2,54.8] | N[199];A[270];H[40] |  | fS-Gastriini |  | Fasting serum |  |
| 4094 | fs-gastr |  |  | 235 | 169 | 16% | name | 86.38 |  |  | N[30];A[100];H[9] | ABOVE 19%, BELOW 50% | fS-Gastriini |  | Fasting serum |  |
| 4095 | fs-insu | mu/l | mu/l | 611 | 338 | 93% | name+unit+values | 0 | [4.8, 6.2, 7.7, 9.3, 10.9, 12.9, 15.5, 18.1, 22.9] | AF[2,20] AM[2,20] | N[56];A[147] |  | fS-Insuliini |  | Fasting serum |  |
| 4096 | p-bil | umol/l | umol/l | 1529325 | 232829 | 97% | name+unit+values | 0.08 | [5, 6, 7, 8, 9, 11, 13, 17, 25] | AF[4,21] AM[4,21] MF[0,20] MM[0,20] | N[365773];A[158974];L[7781];H[69073];HH[556] |  | P -Bilirubiini |  | Plasma |  |
| 4097 | p-bil |  |  | 52876 | 22435 | 3% | name | 100 |  | AF[5,21] AM[5,21] MF[4,20] MM[0,20] | N[10122];A[4713];L[328] | BELOW 69% | P -Bilirubiini |  | Plasma |  |
| 4098 | p-bil-kj | umol/l | umol/l | 137438 | 48001 | 91% | name+unit+values | 0.13 | [3, 3, 4, 4, 5, 6, 8, 11, 25] | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[25541];A[38675];H[25057] |  | P -Bilirubiinikonjugaatit |  | Plasma | Conjugated |
| 4099 | p-bil-kj |  |  | 13749 | 7950 | 9% | name | 100 |  | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[4772];A[468];H[65] | ABOVE <1%, BELOW 86% | P -Bilirubiinikonjugaatit |  | Plasma | Conjugated |
| 4100 | p-bilirubiini | umol/l | umol/l | 25741 | 7795 | 99% | name+unit+values | 0 | [5, 7, 8, 9, 10, 12, 14, 17, 26] | AF[0,20] AM[0,20] MF[,20] MM[,20] | N[344];A[3708];H[32] |  |  |  | Plasma |  |
| 4101 | p-bilirubiini |  |  | 317 | 236 | 1% | name | 100 |  | AF[0,21] AM[0,21] |  | BELOW 58% |  |  | Plasma |  |
| 4102 | p-bilirubiinikonjugaatit | umol/l | umol/l | 2738 | 1360 | 90% | name+unit+values | 0 | [3, 3, 4, 4, 5, 6, 8, 11, 28] | AF[0,5] AM[0,5] | N[45];A[1304];H[13] |  |  |  | Plasma |  |
| 4103 | p-bilirubiinikonjugaatit |  |  | 308 | 228 | 10% | name | 100 |  | AF[0,5] AM[0,5] | N[8] | BELOW 90% |  |  | Plasma |  |
| 4104 | p-ferrit | ug/l | ug/l | 540652 | 166097 | 99% | name+unit+values | 0.01 | [14, 23, 33, 47, 65, 92, 134, 210, 389] | AF[13,150] AM[30,400] MF[6,70] MM[6,320] | N[150042];A[101851];L[29528];H[46406] |  | P -Ferritiini |  | Plasma |  |
| 4105 | p-ferrit |  |  | 6599 | 5533 | 1% | name | 100 |  | AF[15,125] AM[30,400] MF[6,70] MM[6,320] | N[158];A[470];L[857];H[54] | ABOVE <1%, BELOW 19% | P -Ferritiini |  | Plasma |  |
| 4106 | p-ferritiini | ug/l | ug/l | 18667 | 10201 | 100% | name+unit+values | 0 | [15, 23, 33, 45, 61, 84, 122, 185, 327] | AF[13,150] AM[30,400] | N[4857];A[4482];L[590];H[818] |  |  |  | Plasma |  |
| 4107 | p-insu | mu/l | mu/l | 574 | 175 | 88% | name+unit+values | 1.39 | [4, 6, 8.7, 12, 17, 26, 41, 73, 153] |  | N[68];A[18] |  | P -Insuliini |  | Plasma |  |
| 4108 | s-bil | umol/l | umol/l | 17836 | 13504 | 99% | name+unit+values | 0 | [5.6, 7, 8, 9, 10, 11.5, 13.1, 16, 22.3] | AF[5,25] AM[5,25] MF[5,25] | N[6198];A[354];L[822];H[1077] |  | S -Bilirubiini |  | Serum |  |
| 4109 | s-bil |  |  | 195 | 179 | 1% | name | 83.59 |  | AF[5,25] AM[5,25] | A[12];L[89] | BELOW 64% | S -Bilirubiini |  | Serum |  |
| 4110 | s-bil-kj | umol/l | umol/l | 4825 | 3815 | 93% | name+unit+values | 0 | [2.2, 3, 3, 3.7, 4, 4.8, 5.4, 6.8, 9] | AF[,5] AM[,5] MF[,5] | N[1074];A[139];H[1390] |  | S -Bilirubiinikonjugaatit |  | Serum | Conjugated |
| 4111 | s-bil-kj |  |  | 340 | 325 | 7% | name | 100 |  | AF[,5] AM[,5] | N[46] | BELOW 95% | S -Bilirubiinikonjugaatit |  | Serum | Conjugated |
| 4112 | s-ferrit | ug/l | ug/l | 256560 | 105831 | 98% | name+unit+values | 0 | [14, 22, 30.9, 40, 51, 65, 85.3, 120, 194] | AF[13,150] AM[28,370] MF[10,150] MM[22,322] | N[81784];A[18883];AA[8];L[10953];H[14089] |  | S -Ferritiini |  | Serum |  |
| 4113 | s-ferrit |  |  | 4646 | 3564 | 2% | name+values | 83.21 | [6, 8, 10, 15, 27.7, 70.7, 145, 224, 371] | AF[15,125] AM[20,195] | N[87];A[954];L[1764] | ABOVE <1%, BELOW 55% | S -Ferritiini |  | Serum |  |
| 4114 | s-ferritiini | ug/l | ug/l | 751 | 465 | 98% | name+unit+values | 0.8 | [9, 14, 20, 30, 40, 55, 71, 100, 167] | AF[10,291] | N[603];A[134] |  |  |  | Serum |  |
| 4115 | s-ferritiini(pi) | ug/l | ug/l | 267 | 147 | 100% | name+unit+values | 0 | [20, 32, 39, 47, 63, 79, 108, 144, 207] | AF[13,150] AM[30,400] | N[215];A[52] |  |  |  | Serum |  |
| 4116 | s-hepsid | nmol/l | nmol/l | 946 | 562 | 83% | name+unit+values | 0.42 | [1, 2, 3.1, 4.2, 5.3, 6.8, 8.4, 11.2, 15.9] | AF[0.4,9.2] AM[1.1,15.6] | N[278];A[89];L[17];H[117] |  | S -Hepsidiini |  | Serum |  |
| 4117 | s-hepsid |  |  | 172 | 154 | 15% | name | 73.26 |  | AF[0.4,9.2] | A[68];L[46] | BELOW 63% | S -Hepsidiini |  | Serum |  |
| 4118 | s-histidiini | mmol/l | mmol/l | 265 | 243 | 100% | name+unit+values | 0 | [0.074, 0.077, 0.079, 0.081, 0.083, 0.085, 0.087, 0.089, 0.093] | AF[0.06,0.11] AM[0.06,0.11] | N[265] |  |  |  | Serum |  |
| 4119 | s-inhibb | ng/l | ng/l | 1710 | 716 | 53% | name+unit+values | 4.74 | [18, 26.5, 39, 54, 72, 94, 123, 168, 237] |  | N[377];A[67];L[44];H[102] |  | S -Inhibiini B |  | Serum |  |
| 4120 | s-inhibb |  |  | 1528 | 592 | 47% | name | 100 |  |  | N[441];A[31] | ABOVE 1%, BELOW 93% | S -Inhibiini B |  | Serum |  |
| 4121 | s-insu | mu/l | mu/l | 8592 | 2370 | 97% | name+unit+values | 0 | [4, 7, 10.1, 14.2, 20.6, 31, 52, 79, 131] | AF[2,20] AM[2,20] MF[2,20] MM[2,20] | N[977];A[1418];L[112];H[471] |  | S -Insuliini |  | Serum |  |
| 4122 | s-insu |  |  | 240 | 176 | 3% | name+values | 53.75 | [3.6, 4.9, 7.1, 10.7, 14.5, 17.7, 26, 33.9, 44.8] | AF[2,20] AM[2,20] MF[2,20] MM[2,20] | A[45];L[20];H[21] | BELOW 15% | S -Insuliini |  | Serum |  |
| 4123 | s-karni | umol/l | umol/l | 350 | 114 | 96% | name+unit+values | 0 | [18, 26, 30, 34, 37, 40, 45, 50, 56] |  | N[127];A[50];L[7] |  | S -Karnitiini |  | Serum |  |
| 4124 | s-karni-v | umol/l | umol/l | 364 | 119 | 98% | name+unit+values | 0 | [12, 17, 20, 22.33, 25, 28, 31, 35, 43] |  | N[107];A[66];L[22];H[12] |  | S -Karnitiini, vapaa |  | Serum | Free or unconjugated |
| 4125 | s-lamotri | umol/l | umol/l | 2753 | 1293 | 87% | name+unit+values | 0.07 | [5.1, 7.8, 10, 12.8, 15.2, 18, 22, 26.8, 34] | AF[12,59] AM[12,59] | N[560];A[323];L[22] |  | S -Lamotrigiini |  | Serum |  |
| 4126 | s-lamotri |  |  | 425 | 267 | 13% | name+values | 32.71 | [5.1, 7.8, 9.4, 12, 15, 17.6, 21.5, 25, 30.9] | AF[10,60] AM[10,60] | N[19];A[89] | BELOW 16% | S -Lamotrigiini |  | Serum |  |
| 4127 | s-lamotrigiini | umol/l | umol/l | 161 | 88 | 87% | name+unit+values | 0 | [5, 8, 10, 12, 14.8, 17, 23, 25, 31] |  | A[26] |  |  |  | Serum |  |
| 4128 | se-bil | umol/l | umol/l | 526 | 266 | 84% | name+unit+values | 1.33 | [9, 13, 16, 20, 26, 36, 57, 118, 329] |  |  |  |  | Bilirubiini; -Bilirubiini | Secretion |  |
| 4129 | se-bil |  |  | 102 | 68 | 16% | name | 100 |  |  |  | BELOW 53% |  | Bilirubiini; -Bilirubiini | Secretion |  |
| 4130 | u-bil |  |  | 441 | 198 | 100% | name | 100 |  |  |  |  |  | Bilirubiini; -Bilirubiini | Urine |  |
| 4131 | u-bil-o | estimate | estimate | 230 | 30 | 21% | name+unit | 3.04 |  |  |  |  | U -Bilirubiini (kval) |  | Urine | Qualitative test (also semi-quantitative) |
| 4132 | u-bil-o |  |  | 842 | 262 | 79% | name | 100 |  |  | N[126] | POS 2%, NEG 93% | U -Bilirubiini (kval) |  | Urine | Qualitative test (also semi-quantitative) |

