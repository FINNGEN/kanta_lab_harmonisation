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
Here is group 118 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5341 | -amebvr |  |  | 731 | 357 | 100% | name | 100 |  |  | N[16];A[45] |  | -Ameeba, värjäys (trofozoiitit) |  |  |  |
| 5342 | am-epo | u/l | u/l | 274 | 204 | 71% | name+unit+values | 0.73 | [2.6, 3.4, 4.2, 4.9, 5.8, 7.1, 8.1, 10.7, 21.1] |  | N[9];A[148];H[69] |  | Am-Erytropoietiini |  | Amniotic fluid |  |
| 5343 | antitrombiiniiii,hus | % | % | 107 | 102 | 100% | name+unit+values | 0 | [97, 103, 107, 110, 115, 118, 122, 127, 131] | AF[85,125] AM[85,125] | N[13];A[22];H[6] |  |  |  |  |  |
| 5344 | b-beeta-hydroksibutyraatti,pikatutkimus,verestä | mmol/l | mmol/l | 169 | 117 | 100% | name+unit+values | 0 | [0.1, 0.1, 0.2, 0.2, 0.3, 0.6, 0.7, 1.3, 3.4] |  | N[33];A[42];H[82] |  |  |  | Blood |  |
| 5345 | b-co | ug/l | ug/l | 4409 | 2035 | 89% | name+unit+values | 0.02 | [0.6, 0.8, 1.1, 1.4, 1.9, 2.8, 4.2, 6.6, 11] | AF[0.5,3.9] AM[0.5,3.9] | N[300];A[2032];H[312] |  | B -Koboltti |  | Blood |  |
| 5346 | b-co |  |  | 540 | 439 | 11% | name+values | 83.7 | [0.9, 1, 1, 1.1, 1.6, 2, 3.1, 4.1, 6] | AF[0.5,3.9] AM[0.5,3.9] | N[120];A[142];H[21] | BELOW 68% | B -Koboltti |  | Blood |  |
| 5347 | b-erytroblasti | e9/l | e9/l | 1459 | 814 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] |  |  |  |  | Blood |  |
| 5348 | b-erytroblastit | e9/l | e9/l | 230510 | 33938 | 99% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] MF[,0.02] MM[,0.02] | N[961];A[4580];H[1113] |  |  |  | Blood |  |
| 5349 | b-erytroblastit |  |  | 1776 | 1273 | 1% | name | 100 |  | AF[,0.02] AM[,0.02] | N[9] |  |  |  | Blood |  |
| 5350 | b-koboltti | ug/l | ug/l | 173 | 128 | 96% | name+unit+values | 0 | [0.5, 0.7, 0.9, 1.2, 1.7, 2.2, 3.9, 6.2, 10] |  | A[102] |  |  |  | Blood |  |
| 5351 | b-kromhem |  |  | 664 | 599 | 100% | name | 100 |  |  | N[35] |  | B -Kromosomitutkimus, hematologinen |  | Blood |  |
| 5352 | b-kromijakoboltti |  |  | 169 | 147 | 100% | name | 100 |  |  | N[14] |  |  |  | Blood |  |
| 5353 | b-kromikobolttititaani |  |  | 212 | 203 | 100% | name | 100 |  |  | N[89] |  |  |  | Blood |  |
| 5354 | b-ohbutyr | mmol/l | mmol/l | 148 | 113 | 73% | name+unit+values | 0 | [0.1, 0.2, 0.2, 0.3, 0.4, 0.9, 1.7, 2.5, 4.1] |  | N[6];A[71] |  | B -Beeta-hydroksibutyraatti |  | Blood |  |
| 5355 | b-ykrom-d |  |  | 148 | 146 | 95% | name | 100 |  |  | N[34] |  | B -Y-kromosomin poikkeavuuksia |  | Blood | DNA test |
| 5356 | bm-kromhem |  |  | 388 | 356 | 100% | name | 100 |  |  |  |  |  | Kromosomitutkimus, hematologinen | Bone marrow |  |
| 5357 | crp,herkkä | mg/l | mg/l | 227 | 185 | 73% | name+unit+values | 0 | [0.44, 0.68, 0.93, 1.19, 1.6, 2.33, 3.29, 5.8, 12.13] |  |  |  |  |  |  |  |
| 5358 | du-5hiaa | umol | umol | 335 | 285 | 49% | name+unit+values | 1.49 | [15, 18, 20, 22, 24, 27, 29, 35, 52] | AF[10,42] | N[15];A[49] |  | dU-Hydroksi-indolyyliasetaatti (5-) |  | 24-hour urine |  |
| 5359 | du-5hiaa | umol/24h | umol/24h | 179 | 150 | 26% | name+unit+values | 0 | [12.55, 16.21, 19.09, 23, 25.16, 29.92, 36.14, 46, 67.26] | AF[,47] | N[20];A[31];L[6];H[8] |  | dU-Hydroksi-indolyyliasetaatti (5-) |  | 24-hour urine |  |
| 5360 | du-5hiaa |  |  | 148 | 140 | 22% | name | 67.57 |  |  | A[13] |  | dU-Hydroksi-indolyyliasetaatti (5-) |  | 24-hour urine |  |
| 5361 | erikois-nä |  |  | 210 | 171 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5362 | erytroblastit | e9/l | e9/l | 256126 | 46318 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] MF[,0.02] MM[,0.02] | N[136684];A[3537];H[4751] |  |  |  |  |  |
| 5363 | erytroblastit |  |  | 5798 | 4004 | 2% | name | 100 |  | AF[,0.02] AM[,0.02] | N[461] | BELOW 7% |  |  |  |  |
| 5364 | erytropoietiini | iu/l | iu/l | 186 | 173 | 85% | name+unit+values | 0 | [5.1, 7, 8, 9.2, 10.8, 12.9, 16.1, 18.8, 27.8] |  | A[25] |  |  |  |  |  |
| 5365 | fp-parathormoni(intakti) | ng/l | ng/l | 268 | 125 | 100% | name+unit+values | 0 | [30.9, 42.3, 51.4, 64.1, 75.4, 91.4, 110, 132, 175] |  | A[161] |  |  |  | Fasting plasma |  |
| 5366 | fp-parathormoni,intakti | ng/l | ng/l | 718 | 529 | 65% | name+unit+values | 0 | [41, 53, 65, 77, 87, 101, 116, 138, 193] |  | A[418] |  |  |  | Fasting plasma |  |
| 5367 | fp-parathormoni,intakti | pmol/l | pmol/l | 366 | 136 | 33% | name+unit+values | 0 | [5.3, 7.2, 8.9, 11.9, 15.5, 21.2, 29.3, 41.8, 58.8] |  | A[240];H[50] |  |  |  | Fasting plasma |  |
| 5368 | kroon.inf. |  |  | 730 | 629 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5369 | kroonineninfektio/y |  |  | 146 | 134 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5370 | l-erytroblastit | u/100le | u/100le | 102 | 38 | 28% | name+unit | 0 |  |  |  |  |  |  | Leukocyte |  |
| 5371 | l-erytroblastit | u/100leuk | u/100leuk | 199 | 64 | 55% | name+unit+values | 0 | [1, 1, 1, 1, 1, 2, 3, 3, 5] |  |  |  |  |  | Leukocyte |  |
| 5372 | p-antitrombiiniiii | % | % | 315 | 251 | 95% | name+unit+values | 0 | [74, 88, 97, 103, 106, 110, 115, 120, 127] |  | N[71];A[79] |  |  |  | Plasma |  |
| 5373 | p-at3 | % | % | 35169 | 12575 | 98% | name+unit+values | 0.01 | [55, 68, 78, 86, 92, 98, 104, 111, 121] | AF[85,125] AM[85,125] MF[85,125] MM[85,125] | N[9358];A[7803];L[6548];H[1392] |  | P -Antitrombiini III |  | Plasma |  |
| 5374 | p-at3 |  |  | 770 | 661 | 2% | name+values | 51.69 | [78, 89, 93, 98, 102, 107, 110, 115, 120] | AF[87,111] AM[87,111] | N[56];A[167];L[41];H[33] | ABOVE 3%, BELOW 3% | P -Antitrombiini III |  | Plasma |  |
| 5375 | p-fii | % | % | 888 | 794 | 47% | name+unit+values | 0.34 | [62, 77, 83, 88, 93, 98, 102, 107, 113] | AF[80,110] AM[80,110] | N[117];A[235];L[35] |  | P -Protrombiini |  | Plasma |  |
| 5376 | p-fii |  |  | 1014 | 945 | 53% | name+values | 88.46 | [77, 84, 88, 91, 93, 97, 101, 106, 112] | AF[80,110] AM[80,110] | N[232];A[28] |  | P -Protrombiini |  | Plasma |  |
| 5377 | p-ohbutyr | mmol/l | mmol/l | 1116 | 413 | 74% | name+unit+values | 2.78 | [0.13, 0.2, 0.33, 0.5, 0.79, 1.15, 1.81, 2.6, 3.8] | AF[0,0.3] AM[0,0.3] | N[50];A[537];H[248];HH[21] |  | P -Beeta-hydroksibutyraatti |  | Plasma |  |
| 5378 | p-ohbutyr |  |  | 384 | 256 | 26% | name | 94.79 |  | AF[0,0.3] AM[0,0.3] | N[103];A[11] | BELOW 87% | P -Beeta-hydroksibutyraatti |  | Plasma |  |
| 5379 | p-trombai | s | s | 32404 | 13827 | 90% | name+unit+values | 0.01 | [17, 18, 19, 20, 21, 22, 23, 25, 28] | AF[17,25] AM[17,25] MF[17,25] MM[17,25] | N[12128];A[4232];L[471];H[3651] |  | P -Trombiiniaika |  | Plasma |  |
| 5380 | p-trombai |  |  | 3542 | 2175 | 10% | name+values | 94.44 | [16, 17, 18, 18, 19, 20, 21, 21, 24] | AF[17,25] AM[17,25] MF[17,25] MM[17,25] | N[250];A[747];L[20];H[686] | ABOVE 40%, BELOW 1% | P -Trombiiniaika |  | Plasma |  |
| 5381 | p-trombiiniaika | s | s | 166 | 136 | 90% | name+unit+values | 0 | [16, 17, 17, 17, 18, 18, 18, 19, 22] | AF[16,19] AM[16,19] | N[20];A[33] |  |  |  | Plasma |  |
| 5382 | p-troponiinii,herkkä | ng/l | ng/l | 455 | 304 | 100% | name+unit+values | 0 | [1, 2, 3, 4, 6, 8, 12, 22, 48] |  | A[88] |  |  |  | Plasma |  |
| 5383 | p.-trombai | s | s | 5497 | 4867 | 95% | name+unit+values | 0 | [17, 18, 19, 19, 20, 20, 21, 22, 23] | AF[17,25] AM[17,25] MF[17,25] MM[17,25] | N[1893];A[472];L[136];H[175] |  |  |  |  |  |
| 5384 | p.-trombai |  |  | 302 | 284 | 5% | name+values | 34.44 | [16, 17, 17, 18, 18, 19, 20, 20, 21] | AF[17,25] AM[17,25] | N[16];A[30];L[27];H[19] | ABOVE 10% |  |  |  |  |
| 5385 | s-17hprog | nmol/l | nmol/l | 681 | 344 | 92% | name+unit+values | 0 | [0.6, 1, 1.4, 1.9, 2.6, 3.8, 5.4, 13.3, 81] |  | N[87];A[148];H[71] |  | S -Hydroksiprogesteroni (17-) |  | Serum |  |
| 5386 | s-5-ht | nmol/l | nmol/l | 231 | 172 | 87% | name+unit+values | 0 | [98, 210, 392, 489, 647, 823, 919, 1107, 1583] | AF[227,1135] AM[230,1135] | N[68];A[99];L[14];H[10] |  | S -Hydroksitryptamiini (5-) |  | Serum |  |
| 5387 | s-5hiaa | nmol/l | nmol/l | 11195 | 3181 | 99% | name+unit+values | 0.06 | [45, 54, 62, 72, 83, 99, 127, 204, 554] | AF[0,123] AM[0,123] | N[2085];A[2559];H[915] |  | S-Hydroksi-indolyyliasetaatti (5-) |  | Serum |  |
| 5388 | s-5hiaa |  |  | 154 | 119 | 1% | name | 81.17 |  | AF[,123] AM[,123] | N[14];A[35] | BELOW 19% | S-Hydroksi-indolyyliasetaatti (5-) |  | Serum |  |
| 5389 | s-9-hydroksirisperidoni | nmol/l | nmol/l | 119 | 80 | 100% | name+unit+values | 0 | [24, 31, 44.5, 56, 63, 68, 82, 98, 118] |  | N[20] |  |  |  | Serum |  |
| 5390 | s-crp,herkkä | mg/l | mg/l | 12275 | 9217 | 71% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.95, 1.2, 1.6, 2.2, 3.1, 5.6] | AF[0,3] AM[0,5] MF[,5] | N[10151] |  |  |  | Serum |  |
| 5391 | s-crp,herkkä |  |  | 4899 | 4050 | 29% | name | 100 |  | AF[,5] | N[837] | ABOVE <1%, BELOW 83% |  |  | Serum |  |
| 5392 | s-dhea | nmol/l | nmol/l | 437 | 314 | 86% | name+unit+values | 0 | [2.7, 4, 5.4, 7.6, 10.4, 13.9, 18.3, 23.6, 35.6] | AF[9,29.5] | N[87];A[81];L[41];H[32] |  | S -Dehydroepiandrosteroni |  | Serum |  |
| 5393 | s-dheas | umol/l | umol/l | 4087 | 3163 | 92% | name+unit+values | 0.02 | [1.1, 1.9, 2.8, 3.7, 4.5, 5.4, 6.6, 7.9, 10] | AF[1.7,9.2] AM[3.5,11.6] | N[1066];A[385];L[125];H[125] |  | S -Dehydroepiandrosteroni, sulfaatti |  | Serum |  |
| 5394 | s-dheas |  |  | 371 | 286 | 8% | name+values | 57.95 | [1.3, 2, 3, 3.9, 5, 5.7, 7, 7.8, 9.5] | AF[1.7,11] | N[23];A[97];L[27] | BELOW 38% | S -Dehydroepiandrosteroni, sulfaatti |  | Serum |  |
| 5395 | s-epo | iu/l | iu/l | 2562 | 2029 | 26% | name+unit+values | 0.43 | [4.9, 6.9, 8.8, 10.7, 13, 15.4, 19.6, 28.8, 50.1] | AF[4.3,29] AM[4.3,29] | N[356];A[662];L[24];H[24] |  | S -Erytropoietiini |  | Serum |  |
| 5396 | s-epo | u/l | u/l | 6837 | 5459 | 70% | name+unit+values | 0 | [4.4, 6.4, 8, 9.8, 11.8, 14.3, 18.3, 27.3, 55.9] | AF[5.4,21.8] AM[5.4,21.8] | N[1292];A[1398];L[427];H[604] |  | S -Erytropoietiini |  | Serum |  |
| 5397 | s-epo |  |  | 271 | 250 | 3% | name | 100 |  | AF[5.4,21.8] AM[4.3,29] | A[145];L[58] | ABOVE 8%, BELOW 61% | S -Erytropoietiini |  | Serum |  |
| 5398 | s-erytropoietiini | iu/l | iu/l | 168 | 153 | 28% | name+unit+values | 0 | [3.1, 5.4, 6.8, 8.1, 9.4, 11, 12.6, 16.6, 30] |  | N[30];A[26];L[10] |  |  |  | Serum |  |
| 5399 | s-erytropoietiini | u/l | u/l | 408 | 388 | 69% | name+unit+values | 0.25 | [3.8, 5.6, 6.8, 8.2, 9.3, 11.2, 12.6, 15.4, 23.3] | AF[5.4,21.8] AM[5.4,21.8] | N[69];A[96];L[9];H[6] |  |  |  | Serum |  |
| 5400 | s-hydroksi-indolyyliasetaatti(5-) | nmol/l | nmol/l | 102 | 45 | 100% | name+unit | 0 |  |  | A[23] |  |  |  | Serum |  |
| 5401 | s-ohkloro | umol/l | umol/l | 136 | 83 | 91% | name+unit+values | 0 | [0.32, 0.4, 0.53, 0.64, 0.79, 0.89, 1.01, 1.21, 1.42] |  | N[30];A[13] |  | S -Hydroksiklorokiini |  | Serum |  |
| 5402 | s-risper | nmol/l | nmol/l | 436 | 281 | 34% | name+unit+values | 3.67 | [2.9, 4.1, 5.9, 8, 11, 14.6, 22.2, 36, 68.3] |  | N[78] |  | S -Risperidoni |  | Serum |  |
| 5403 | s-risper |  |  | 841 | 362 | 65% | name+values | 84.9 | [3.9, 5.4, 7.6, 10.2, 11.7, 16.3, 20.5, 30.7, 56.1] |  | N[83] | BELOW 50% | S -Risperidoni |  | Serum |  |
| 5404 | trombiiniaika,hus | s | s | 149 | 141 | 100% | name+unit+values | 0 | [16, 17, 17, 17, 17, 18, 18, 18, 19] | AF[16,19] AM[16,19] | N[33];A[14] |  |  |  |  |  |
| 5405 | ts-kromhem |  |  | 895 | 734 | 100% | name | 100 |  |  | N[17] |  | Ts-Kromosomitutkimus, hematologinen |  | Tissue |  |
| 5406 | u-co | nmol/l | nmol/l | 205 | 79 | 66% | name+unit+values | 2.44 | [4, 6, 9, 16, 24, 37, 57, 91, 164] | AM[,25] | N[21];H[58] |  | U -Koboltti |  | Urine |  |
| 5407 | u-proj.nä |  |  | 121 | 24 | 100% | name | 100 |  |  | N[34] |  |  |  | Urine |  |

