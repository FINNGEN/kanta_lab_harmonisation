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
Here is group 195 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8561 | koriongonadotropiini | u/l | u/l | 593 | 300 | 45% | name+unit+values | 0 | [1.5, 3.4, 16, 65, 183, 391, 1070, 3381, 19820] | AF[0,1] | N[67];A[462] |  |  |  |  |  |
| 8562 | koriongonadotropiini |  |  | 732 | 483 | 55% | name | 100 |  | AF[0,1] | N[82] | BELOW 96% |  |  |  |  |
| 8563 | koriongonadotropiini,b-alayksikkö,vapaa | ug/l | ug/l | 248 | 217 | 100% | name+unit+values | 0 | [21, 29, 37, 45, 53, 61, 76, 93, 130] |  | N[61] |  |  |  |  |  |
| 8564 | koriongonadotropiini,ihmisen,plasma | u/l | u/l | 296 | 138 | 43% | name+unit+values | 0 | [3, 15, 51, 178, 423, 1336, 5020, 12210, 26520] |  | A[152];H[129] |  |  |  |  |  |
| 8565 | koriongonadotropiini,ihmisen,plasma |  |  | 394 | 242 | 57% | name | 100 |  |  |  | BELOW 98% |  |  |  |  |
| 8566 | koriongonadotropiini,totaali,plasmasta |  |  | 115 | 76 | 60% | name | 100 |  |  |  | BELOW 100% |  |  |  |  |
| 8567 | koriongonadotropiinib-alayks.vapaa | ug/l | ug/l | 269 | 236 | 100% | name+unit+values | 0 | [18, 28, 34, 44, 50, 59, 69, 89, 119] |  |  |  |  |  |  |  |
| 8568 | korionkonadotropiini-beta-alayksikkö,vapaa,(alkuraskaudennäyte) | ug/l | ug/l | 112 | 107 | 85% | name+unit+values | 0 | [20, 27.5, 35.5, 39.6, 45.5, 52.6, 61, 78.1, 105.4] |  |  |  |  |  |  |  |
| 8569 | p-hcg | iu/l | iu/l | 932 | 406 | 3% | name+unit+values | 0 | [3.6, 10.3, 26.6, 65.5, 184.8, 467.6, 1384, 5083, 14820] | AF[,5] | N[21];A[652] |  | P -Koriongonadotropiini |  | Plasma |  |
| 8570 | p-hcg | u/l | u/l | 13836 | 6252 | 44% | name+unit+values | 11.13 | [0, 1.8, 5.4, 25, 103, 348, 1115, 3737, 18600] | AF[0,5] AM[0,5] MF[,1] | N[374];A[3640];H[2020] |  | P -Koriongonadotropiini |  | Plasma |  |
| 8571 | p-hcg |  |  | 16479 | 8931 | 53% | name+values | 94.95 | [2, 12, 34, 96, 269, 806, 2791, 7190, 31360] | AF[0,5] AM[0,5] MF[0,5] | N[2063];A[96];H[264] | BELOW 91% | P -Koriongonadotropiini |  | Plasma |  |
| 8572 | p-hcg-tot | iu/l | iu/l | 9807 | 4263 | 42% | name+unit+values | 0 | [4.1, 10.3, 31.1, 84.5, 207.8, 494.4, 1176, 3478, 15170] | AF[,5] MF[,5] | N[624];A[3177];H[5333] |  | P -Koriongonadotropiini, totaali |  | Plasma |  |
| 8573 | p-hcg-tot |  |  | 13512 | 8283 | 58% | name | 100 |  | AF[,5] MF[,5] | N[8289];H[12] | ABOVE <1%, BELOW 98% | P -Koriongonadotropiini, totaali |  | Plasma |  |
| 8574 | p-koriongonadotropiini | u/l | u/l | 374 | 200 | 24% | name+unit+values | 0 | [2, 3, 13, 53, 190, 455, 1652, 6447, 29870] | AF[0,5] | N[73];A[116];H[142] |  |  |  | Plasma |  |
| 8575 | p-koriongonadotropiini |  |  | 1169 | 729 | 76% | name | 96.75 |  | AF[0,5] | N[924] | BELOW 96% |  |  | Plasma |  |
| 8576 | p-koriongonadotropiini,ihmisen | u/l | u/l | 355 | 210 | 38% | name+unit+values | 0 | [0, 1, 5, 32, 237, 763, 2720, 10100, 35310] | AF[0,1] | N[18];A[164];H[37] |  |  |  | Plasma |  |
| 8577 | p-koriongonadotropiini,ihmisen |  |  | 568 | 415 | 62% | name | 100 |  | AF[0,1] | N[165] |  |  |  | Plasma |  |
| 8578 | p-koriongonadotropiini,totaali | iu/l | iu/l | 183 | 91 | 31% | name+unit+values | 0 | [3.3, 5.9, 16, 62.2, 233.7, 633.9, 1649, 6150, 31050] |  | A[153] |  |  |  | Plasma |  |
| 8579 | p-koriongonadotropiini,totaali |  |  | 408 | 263 | 69% | name | 100 |  |  |  | BELOW 65% |  |  | Plasma |  |
| 8580 | s-hcg | iu/l | iu/l | 2282 | 1179 | 9% | name+unit+values | 0 | [2, 4, 11.1, 40.8, 137, 385, 942, 3009, 13610] | AF[0,5] AM[0,1] | N[168];A[733];H[485] |  | S -Koriongonadotropiini |  | Serum |  |
| 8581 | s-hcg | u/l | u/l | 6048 | 2835 | 24% | name+unit+values | 0.08 | [6, 20.6, 67, 173, 360, 659, 1450, 4172, 16210] | AF[,5] | N[72];A[305];H[967] |  | S -Koriongonadotropiini |  | Serum |  |
| 8582 | s-hcg |  |  | 17084 | 9468 | 67% | name+values | 96.34 | [8.2, 18.4, 41, 113, 308.3, 899, 3196, 10000, 38880] | AF[0,5] AM[0,1] MF[,5] MM[0,1] | N[2809];A[204];H[11] | ABOVE <1%, BELOW 89% | S -Koriongonadotropiini |  | Serum |  |
| 8583 | s-hcg-b |  |  | 134 | 99 | 70% | name | 85.82 |  | AF[,5] | N[26];A[19] | BELOW 82% | S -Koriongonadotropiini-B-alayksikkö |  | Serum |  |
| 8584 | s-hcg-b-v | pmol/l | pmol/l | 1175 | 464 | 5% | name+unit+values | 1.45 | [1.1, 1.4, 1.9, 3, 5.5, 18, 51.6, 138, 1485] | AF[,2] AM[,2] | N[245];A[392];H[273] |  | S -Koriongonadotropiini-B-alayksikkö, vapaa |  | Serum | Free or unconjugated |
| 8585 | s-hcg-b-v | ug/l | ug/l | 18797 | 11787 | 84% | name+unit+values | 0 | [22, 30.4, 38, 45, 53.82, 63.4, 75.84, 93, 123.8] | AF[0,2] AM[0,2] | N[443];A[10] |  | S -Koriongonadotropiini-B-alayksikkö, vapaa |  | Serum | Free or unconjugated |
| 8586 | s-hcg-b-v |  |  | 2338 | 655 | 10% | name | 100 |  | AF[,2] AM[,2] | N[674] | BELOW 92% | S -Koriongonadotropiini-B-alayksikkö, vapaa |  | Serum | Free or unconjugated |
| 8587 | s-hcg-o |  |  | 11307 | 7397 | 100% | name | 100 |  |  | N[1243];A[173] | POS 5%, NEG 72%, BELOW <1% | S -Koriongonadotropiini (kval) |  | Serum | Qualitative test (also semi-quantitative) |
| 8588 | s-hcg-tot | u/l | u/l | 131 | 79 | 30% | name+unit+values | 0 | [2.3, 3.2, 4.6, 13.9, 41.9, 333, 851, 3970, 7550] |  | A[90] |  | S -Koriongonadotropiini, totaali |  | Serum |  |
| 8589 | s-hcg-tot |  |  | 235 | 171 | 55% | name | 100 |  |  |  | BELOW 91% | S -Koriongonadotropiini, totaali |  | Serum |  |
| 8590 | s-koriongonadotropiini,vapaa-b-ketju | ug/l | ug/l | 183 | 168 | 100% | name+unit+values | 0 | [25.04, 30.97, 37.29, 46.79, 58.45, 68.74, 84.87, 102.6, 134.4] |  |  |  |  |  | Serum |  |
| 8591 | s-koriongonadotropiini-b-alayksikkö,ihm.vap | ug/l | ug/l | 457 | 449 | 90% | name+unit+values | 0 | [22.2, 29.9, 35.7, 43.2, 51.2, 60.7, 68.7, 84.8, 113.8] |  |  |  |  |  | Serum |  |
| 8592 | s-koriongonadotropiini-b-alayksikkö,ihm.vap. | ug/l | ug/l | 194 | 186 | 97% | name+unit+values | 0 | [20, 28.8, 37.1, 46.2, 52.6, 59.2, 69.5, 85.3, 115.8] |  |  |  |  |  | Serum |  |
| 8593 | s-koriongonadotropiini-b-alayksikkö,ihmisen,vapaa | ug/l | ug/l | 630 | 565 | 96% | name+unit+values | 0 | [21, 28, 35, 42, 51, 62, 73, 92, 121] |  |  |  |  |  | Serum |  |
| 8594 | s-koriongonadotropiini-b-alayksikkö,ihmisen,vapaa(kasvainmerkkiaine) | ug/l | ug/l | 172 | 161 | 100% | name+unit+values | 0 | [24, 30, 41, 46, 54, 62, 76, 103, 129] |  |  |  |  |  | Serum |  |
| 8595 | s-koriongonadotropiini-b-alayksikkö,vapaa | ug/l | ug/l | 170 | 162 | 100% | name+unit+values | 0 | [22.1, 34.4, 41, 48.17, 55.6, 66.19, 82.2, 95.3, 123.5] |  | N[85] |  |  |  | Serum |  |
| 8596 | s-koriongonadotropiini-b-alayksikkö,vapaa,1.trimesterinseula | ug/l | ug/l | 122 | 114 | 100% | name+unit+values | 0 | [25.7, 31, 35.2, 41.7, 50.8, 63, 74.9, 96.6, 126.3] |  | N[9] |  |  |  | Serum |  |
| 8597 | s-koriongonadotropiini-b-alayksikkö,vapaa1.trimesterinseula | ug/l | ug/l | 593 | 563 | 100% | name+unit+values | 0 | [21.6, 29.7, 36.8, 43.6, 51.3, 59, 69.8, 89.8, 119.5] |  |  |  |  |  | Serum |  |
| 8598 | s-koriongonadotropiini-b-alayksikkö,vapaaxmom,down-seulassa | mom | mom | 526 | 503 | 100% | name+unit+values | 0 | [0.45, 0.56, 0.69, 0.81, 0.97, 1.11, 1.3, 1.53, 2.03] |  |  |  |  |  | Serum |  |
| 8599 | u-hcg |  |  | 246 | 217 | 68% | name | 100 |  |  | N[42] | NEG 31%, BELOW 54% | U -Koriongonadotropiini |  | Urine |  |
| 8600 | u-hcg-o |  |  | 15372 | 11258 | 100% | name | 99.95 |  |  | N[2127];A[447] | POS 8%, NEG 83% | U -Koriongonadotropiini (kval) |  | Urine | Qualitative test (also semi-quantitative) |
| 8601 | u-koriongonadotropiini,ihmisen(kval) |  |  | 172 | 163 | 100% | name | 100 |  |  | N[8] | POS 6%, NEG 90% |  |  | Urine |  |

