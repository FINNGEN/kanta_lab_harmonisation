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
Here is group 252 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10825 | ab-happikyllästeisyys(hemoglobiini) | % | % | 396 | 296 | 98% | name+unit+values | 0 | [85, 89, 91, 93, 95, 96, 97, 98, 99.8] | AF[97,100] AM[97,100] | N[32];A[261];L[13] |  |  |  | Arterial blood |  |
| 10826 | ab-happikyllästeisyys(hemoglobiini),eitilattava | % | % | 11655 | 2802 | 100% | name+unit+values | 0 | [94.1, 96.2, 97.1, 98, 98.7, 99, 99, 99.8, 100] | AF[94,98] AM[94,98] | N[1482];A[5159];L[325];H[1785] |  |  |  | Arterial blood |  |
| 10827 | ab-happiosapaine | kpa | kpa | 503 | 360 | 99% | name+unit+values | 0 | [6.5, 7.3, 8, 8.6, 9.2, 10.2, 11.1, 12.8, 18.1] | AF[10,13] AM[10,13] | N[27];A[336];L[19];H[6] |  |  |  | Arterial blood |  |
| 10828 | ab-hbo2sat | % | % | 126419 | 27477 | 92% | name+unit+values | 0 | [92, 94.7, 96, 97, 97.7, 98.2, 98.8, 99.2, 99.6] | AF[95,98.5] AM[95,98] MF[97,100] MM[94,98] | N[2188];A[60961];L[6117];H[81];HH[205] |  | aB-Happikyllästeisyys (hemoglobiini) |  | Arterial blood |  |
| 10829 | ab-hbo2sat |  |  | 10975 | 3238 | 8% | name+values | 98.03 | [79.8, 88, 91.4, 93.5, 94.4, 95.3, 96.6, 98, 99] | AF[91.9,98.5] AM[91.9,98.5] MM[91.9,98.5] | N[12];A[5507];L[66] | ABOVE 9% | aB-Happikyllästeisyys (hemoglobiini) |  | Arterial blood |  |
| 10830 | ab-hiilidioksidiosapaine | kpa | kpa | 503 | 360 | 99% | name+unit+values | 0 | [4.2, 4.6, 4.9, 5.1, 5.3, 5.6, 5.8, 6.3, 7] | AF[4.5,6] AM[4.5,6] | N[81];A[193];L[15];H[8] |  |  |  | Arterial blood |  |
| 10831 | ab-hiilimonoksidi-hb | % | % | 4809 | 2139 | 98% | name+unit+values | 0 | [0.4, 0.6, 0.7, 0.8, 0.9, 1.1, 1.2, 1.4, 1.8] | AF[0,3] AM[0,3] | N[3083];A[75] |  |  |  | Arterial blood |  |
| 10832 | ab-hiilimonoksidihemoglobiini | % | % | 301 | 151 | 96% | name+unit+values | 0 | [0.3, 0.6, 0.8, 1, 1.2, 1.4, 1.6, 1.9, 2.3] |  |  |  |  |  | Arterial blood |  |
| 10833 | ab-o2-sis | % | % | 5629 | 2464 | 84% | name+unit+values | 0 | [11.6, 12.6, 13.5, 14.4, 15.4, 16.3, 17.3, 18.5, 19.9] | AF[18,23] AM[18,23] | N[185];A[2560];L[419] |  | aB-Happisisältö |  | Arterial blood | Content |
| 10834 | ab-o2-sis | ml/l | ml/l | 413 | 284 | 6% | name+unit+values | 0 | [119, 136, 147, 156, 164, 170, 180, 188, 202] |  | A[204] |  | aB-Happisisältö |  | Arterial blood | Content |
| 10835 | ab-o2-sis |  |  | 697 | 584 | 10% | name | 100 |  | AF[18,23] AM[18,23] |  |  | aB-Happisisältö |  | Arterial blood | Content |
| 10836 | ab-pco2 | kpa | kpa | 429283 | 52761 | 98% | name+unit+values | 0 | [4.1, 4.5, 4.7, 5, 5.2, 5.4, 5.6, 5.9, 6.5] | AF[4.5,6] AM[4.5,6] MF[4.6,6] MM[4.6,6] | N[181931];A[51222];L[57712];LL[190];H[49515];HH[1490] |  | aB-Hiilidioksidiosapaine |  | Arterial blood |  |
| 10837 | ab-pco2 |  |  | 10305 | 2806 | 2% | name | 100 |  | AF[4.5,6] AM[4.5,6] MM[4.5,6] | N[50];A[3180] | ABOVE <1% | aB-Hiilidioksidiosapaine |  | Arterial blood |  |
| 10838 | ab-po2 | kpa | kpa | 428650 | 52730 | 98% | name+unit+values | 0 | [8.1, 9.1, 9.9, 10.6, 11.4, 12.5, 13.8, 16.2, 21.6] | AF[9.7,12.7] AM[9.7,12.7] MF[12,14] MM[12,14] | N[105565];A[91960];L[63015];LL[1531];H[121832];HH[387] |  | aB-Happiosapaine |  | Arterial blood |  |
| 10839 | ab-po2 |  |  | 10304 | 2816 | 2% | name | 100 |  | AF[11,13] AM[11,13] MM[11,13] | N[56];A[7019] | BELOW <1% | aB-Happiosapaine |  | Arterial blood |  |
| 10840 | b-happikyllästeisyys(hemoglobiini) | % | % | 107 | 22 | 100% | name+unit | 0 |  |  |  |  |  |  | Blood |  |
| 10841 | b-happiosapaine | kpa | kpa | 106 | 22 | 100% | name+unit | 0 |  |  |  |  |  |  | Blood |  |
| 10842 | b-hbo2sat | % | % | 382 | 62 | 100% | name+unit+values | 0 | [58.5, 61.7, 64.8, 68.4, 70.7, 73.7, 78.3, 84.6, 94.8] |  |  |  |  | Happikyllästeisyys (hemoglobiini) | Blood |  |
| 10843 | b-pco2 | kpa | kpa | 35552 | 9169 | 97% | name+unit+values | 1.79 | [4.2, 4.5, 4.7, 4.9, 5.1, 5.3, 5.6, 5.9, 6.6] | AF[4.5,6] AM[4.5,6] MF[4.5,6] | A[12569] |  |  | Hiilidioksidiosapaine | Blood |  |
| 10844 | b-pco2 |  |  | 1250 | 797 | 3% | name+values | 53.44 | [4.2, 4.5, 4.7, 4.9, 5.1, 5.4, 5.7, 6.2, 6.9] | AF[4.5,6] AM[4.5,6] MM[4.5,6] | A[251] |  |  | Hiilidioksidiosapaine | Blood |  |
| 10845 | b-po2 | kpa | kpa | 35845 | 9220 | 97% | name+unit+values | 1.78 | [6.2, 7, 7.6, 8, 8.5, 8.9, 9.5, 10.2, 11.3] | AF[10,14.7] AM[10,14.7] MF[10,14.7] MM[10,14.7] | A[27367] |  |  | Happiosapaine | Blood |  |
| 10846 | b-po2 |  |  | 1253 | 797 | 3% | name+values | 53.63 | [6.2, 6.8, 7.2, 7.6, 8, 8.4, 8.9, 9.5, 10.3] | AF[10,14.7] AM[10,14.7] MM[10,14.7] | A[526] |  |  | Happiosapaine | Blood |  |
| 10847 | cb-happikyllästeisyys(hemoglobiinin,osuustoiminnallisestahb:sta) | % | % | 190 | 136 | 100% | name+unit+values | 0 | [84, 88, 91, 93, 94, 94, 96, 96, 97] |  |  |  |  |  | Capillary blood |  |
| 10848 | cb-happiosapaine | kpa | kpa | 236 | 164 | 100% | name+unit+values | 0 | [6.6, 7.3, 8, 8.4, 8.8, 9.4, 10, 10.7, 11.5] |  | A[16] |  |  |  | Capillary blood |  |
| 10849 | cb-hbo2sat | % | % | 30431 | 9811 | 96% | name+unit+values | 0 | [81.5, 86, 88.7, 90.4, 92, 93, 94.2, 95.3, 96.6] | AF[95,100] AM[95,100] MF[95,98] MM[95,98] | N[1190];A[15044];L[7260] |  | cB-Happikyllästeisyys (hemoglobiini) |  | Capillary blood |  |
| 10850 | cb-hbo2sat |  |  | 1426 | 1072 | 4% | name+values | 80.08 | [81, 86, 88.6, 90.4, 91.9, 93, 94, 94.6, 95.7] | AF[95,100] AM[95,100] MF[95,100] MM[95,100] | N[20];A[155];L[102] |  | cB-Happikyllästeisyys (hemoglobiini) |  | Capillary blood |  |
| 10851 | cb-hiilidioksidiosapaine | kpa | kpa | 242 | 170 | 90% | name+unit+values | 0 | [4.2, 4.5, 4.6, 4.8, 5, 5.1, 5.3, 5.7, 6] |  | N[6];A[80] |  |  |  | Capillary blood |  |
| 10852 | cb-o2-sis | % | % | 7736 | 3214 | 90% | name+unit+values | 0 | [11.8, 13.2, 14.3, 15.2, 16, 16.9, 17.8, 18.8, 20.2] |  |  |  | cB-Happisisältö |  | Capillary blood | Content |
| 10853 | cb-o2-sis | ml/l | ml/l | 461 | 211 | 5% | name+unit+values | 0 | [136, 143, 149, 157, 164, 171, 179, 190, 203] |  |  |  | cB-Happisisältö |  | Capillary blood | Content |
| 10854 | cb-o2-sis |  |  | 416 | 342 | 5% | name | 100 |  |  |  |  | cB-Happisisältö |  | Capillary blood | Content |
| 10855 | cb-pco2 | kpa | kpa | 124716 | 31008 | 99% | name+unit+values | 0 | [4.2, 4.5, 4.8, 4.93, 5.1, 5.3, 5.6, 5.9, 6.6] | AF[4.5,6] AM[4.5,6] MF[4.6,6] MM[4.6,6] | N[16884];A[39372];L[3064];H[2640] |  | cB-Hiilidioksidiosapaine |  | Capillary blood |  |
| 10856 | cb-pco2 |  |  | 1672 | 1330 | 1% | name | 100 |  | AF[4.5,6] AM[4.5,6] MF[4.5,6] MM[4.5,6] | N[68];A[87] |  | cB-Hiilidioksidiosapaine |  | Capillary blood |  |
| 10857 | cb-po2 | kpa | kpa | 51879 | 12604 | 98% | name+unit+values | 0 | [6.3, 7, 7.6, 8.2, 8.7, 9.3, 9.9, 10.7, 11.9] | AF[9,14] AM[9,14] MF[11.3,13.3] MM[11.3,13.3] | N[5757];A[5097];L[89];LL[93];H[10] |  | cB-Happiosapaine |  | Capillary blood |  |
| 10858 | cb-po2 |  |  | 1063 | 892 | 2% | name | 100 |  | AF[9,14] AM[9,14] | N[12];A[57] | BELOW 5% | cB-Happiosapaine |  | Capillary blood |  |
| 10859 | happamuusaste,kapillaariveri | ph | ph | 2142 | 908 | 97% | name+unit+values | 0.05 | [7.34, 7.36, 7.38, 7.39, 7.41, 7.42, 7.43, 7.44, 7.46] | AF[7.35,7.45] AM[7.35,7.45] MF[7.35,7.45] MM[7.35,7.45] | N[16];A[470];L[66];H[35] |  |  |  |  |  |
| 10860 | happikyllästeisyys(hemoglobiini),kapillaariverestä,pikatesti | % | % | 1501 | 612 | 100% | name+unit+values | 0 | [76, 81, 85, 87, 89, 90, 91, 93, 95] |  |  |  |  |  |  |  |
| 10861 | happikyllästeisyys(hemoglobiini),kapillaariveri | % | % | 480 | 243 | 78% | name+unit+values | 0 | [80.1, 85.3, 87.5, 89.2, 90.9, 92.2, 93.5, 94.5, 95.8] |  | A[403] |  |  |  |  |  |
| 10862 | happikyllästeisyys(hemoglobiini),kapillaariveri |  |  | 136 | 92 | 22% | name | 100 |  |  |  |  |  |  |  |  |
| 10863 | happikyllästeisyys(hemoglobiini),koneveri | % | % | 499 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  |
| 10864 | happikyllästeisyys(hemoglobiini),laskimoveri | % | % | 3123 | 1590 | 93% | name+unit+values | 0 | [25.7, 34.3, 41.9, 49, 56.5, 63.2, 70.9, 78.8, 88.3] | AF[65,80] AM[65,80] | A[2532] |  |  |  |  |  |
| 10865 | happikyllästeisyys(hemoglobiini),laskimoveri |  |  | 225 | 183 | 7% | name | 100 |  | AF[65,80] AM[65,80] |  |  |  |  |  |  |
| 10866 | happikyllästeisyys(hemoglobiini),osatutk | % | % | 141 | 73 | 100% | name+unit+values | 0 | [87, 92, 93, 95, 96, 97, 97, 98, 99] |  | A[57] |  |  |  |  |  |
| 10867 | happikyllästeisyys(hemoglobiini),valtimoveri | % | % | 101 | 81 | 73% | name+unit+values | 0 | [81.9, 86.6, 89.1, 91.1, 92.3, 93.8, 95.5, 97.4, 98.4] |  | A[67] |  |  |  |  |  |
| 10868 | happiosapaine,kapillaariveri | kpa | kpa | 596 | 296 | 96% | name+unit+values | 0 | [6, 6.5, 7, 7.5, 7.9, 8.4, 8.8, 9.4, 10.5] |  | N[8] |  |  |  |  |  |
| 10869 | happiosapaine,koneveri | kpa | kpa | 501 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  |
| 10870 | happiosapaine,laskimoveri | kpa | kpa | 3165 | 1600 | 95% | name+unit+values | 0 | [2.7, 3.1, 3.5, 3.8, 4.2, 4.7, 5.2, 6, 7.4] | AF[4,6.7] AM[4,6.7] | A[1774] |  |  |  |  |  |
| 10871 | happiosapaine,laskimoveri |  |  | 182 | 166 | 5% | name | 100 |  | AF[4,6.7] |  |  |  |  |  |  |
| 10872 | happiosapaine,valtimoveri | kpa | kpa | 126 | 96 | 91% | name+unit+values | 0 | [5.9, 6.7, 7.3, 7.7, 8.2, 8.7, 9.6, 11.5, 13.5] |  | A[92] |  |  |  |  |  |
| 10873 | happisisältö,kapillaariveri | % | % | 7457 | 2836 | 94% | name+unit+values | 0 | [11.8, 13.1, 14.2, 15.1, 16, 16.9, 17.8, 18.9, 20.3] |  | N[21] |  |  |  |  |  |
| 10874 | happisisältö,kapillaariveri |  |  | 507 | 371 | 6% | name | 100 |  |  |  |  |  |  |  |  |
| 10875 | happisisältö,laskimoveri | % | % | 7621 | 3786 | 95% | name+unit+values | 0 | [4.2, 5.6, 6.9, 8.3, 9.5, 10.8, 12.2, 13.8, 15.8] | AF[13,18] AM[13,18] MM[13,18] | A[5880] |  |  |  |  |  |
| 10876 | happisisältö,laskimoveri |  |  | 376 | 302 | 5% | name | 100 |  | AF[13,18] AM[13,18] |  |  |  |  |  |  |
| 10877 | happisisältö,valtimoveri | % | % | 1009 | 556 | 92% | name+unit+values | 0 | [12.2, 13.5, 14.6, 15.5, 16.2, 17, 17.8, 18.7, 19.8] |  | A[592] |  |  |  |  |  |
| 10878 | hiilidioksidiosapaine,kapillaariveri | kpa | kpa | 596 | 296 | 96% | name+unit+values | 0 | [4.2, 4.5, 4.8, 4.9, 5.1, 5.3, 5.6, 5.9, 6.7] |  | A[207] |  |  |  |  |  |
| 10879 | hiilidioksidiosapaine,koneveri | kpa | kpa | 503 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  |
| 10880 | hiilidioksidiosapaine,laskimoveri | kpa | kpa | 3171 | 1602 | 95% | name+unit+values | 0 | [4.6, 5, 5.2, 5.5, 5.7, 5.9, 6.2, 6.4, 6.8] | AF[5.3,7.3] AM[5.3,7.3] | A[1103] |  |  |  |  |  |
| 10881 | hiilidioksidiosapaine,laskimoveri |  |  | 176 | 161 | 5% | name | 100 |  | AF[5.3,7.3] |  |  |  |  |  |  |
| 10882 | hiilidioksidiosapaine,valtimoveri | kpa | kpa | 127 | 96 | 91% | name+unit+values | 0 | [3.7, 4, 4.3, 4.6, 5, 5.3, 5.6, 6.1, 7] |  | A[72] |  |  |  |  |  |
| 10883 | ua-pco2 | kpa | kpa | 396 | 383 | 87% | name+unit+values | 0.25 | [5, 5.9, 6.4, 6.8, 7.1, 7.6, 8, 8.4, 9.5] |  | N[62] |  |  | Hiilidioksidiosapaine | Umbilical artery blood |  |
| 10884 | ua-po2 | kpa | kpa | 385 | 372 | 87% | name+unit+values | 0.26 | [1.9, 2.2, 2.5, 2.8, 3.1, 3.4, 3.7, 4.2, 5] |  | N[61] |  |  | Happiosapaine | Umbilical artery blood |  |
| 10885 | uv-pco2 | kpa | kpa | 142 | 134 | 87% | name+unit+values | 0 | [4.5, 4.9, 5.2, 5.4, 5.7, 5.9, 6.2, 6.7, 7.9] |  | N[21] |  |  | Hiilidioksidiosapaine | Umbilical venous blood |  |
| 10886 | uv-po2 | kpa | kpa | 140 | 132 | 86% | name+unit+values | 0 | [2.5, 2.9, 3.5, 3.7, 3.9, 4.2, 4.3, 4.7, 5.3] |  | N[21] |  |  | Happiosapaine | Umbilical venous blood |  |
| 10887 | vb-happikyllästeisyys(hemoglobiini) | % | % | 1633 | 875 | 100% | name+unit+values | 0 | [23, 32, 40, 48.3, 57, 65, 72, 80, 87] | AF[65,80] AM[65,80] | N[18];L[87];H[29] |  |  |  | Venous blood |  |
| 10888 | vb-happikyllästeisyys(hemoglobiinin,osuustoimin | % | % | 405 | 124 | 100% | name+unit+values | 0 | [32.2, 41.4, 50.9, 59.2, 68.6, 77.5, 83.7, 91.3, 96.9] |  | A[329] |  |  |  | Venous blood |  |
| 10889 | vb-happiosapaine | kpa | kpa | 2124 | 1064 | 100% | name+unit+values | 0 | [2.5, 3, 3.4, 3.8, 4.3, 4.8, 5.4, 6.2, 7.6] | AF[4,6.7] AM[4,6.7] MF[4,6.7] | N[75];A[1114];L[106];H[31] |  |  |  | Venous blood |  |
| 10890 | vb-hbo2sat | % | % | 80099 | 23883 | 98% | name+unit+values | 0 | [27.2, 36.6, 45, 53, 60.5, 67.6, 74.6, 81.9, 89.6] | AF[65,80] AM[65,80] MF[65,80] MM[65,80] | N[2450];A[48423];L[7561];H[2773] |  | vB-Happikyllästeisyys (hemoglobiini) |  | Venous blood |  |
| 10891 | vb-hbo2sat |  |  | 1578 | 1267 | 2% | name+values | 89.67 | [32.9, 45, 52.3, 64.1, 70, 74.9, 80.8, 87.3, 92.5] | AF[65,80] AM[65,80] MF[65,80] MM[65,80] | N[26];A[80];L[16];H[13] |  | vB-Happikyllästeisyys (hemoglobiini) |  | Venous blood |  |
| 10892 | vb-hiilidioksidiosapaine | kpa | kpa | 2384 | 1099 | 100% | name+unit+values | 0 | [4.8, 5.1, 5.4, 5.7, 5.9, 6.1, 6.4, 6.8, 7.4] | AF[5.3,7.3] AM[5.3,7.3] MF[5.3,7.3] | N[112];A[806];L[81];H[20] |  |  |  | Venous blood |  |
| 10893 | vb-hiilimonoksidi-hb | % | % | 16516 | 5878 | 99% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1, 1.1, 1.3, 1.4, 1.6, 2] | AF[0,3] AM[0,3] MF[0,3] MM[0,3] | N[10410];A[436] |  |  |  | Venous blood |  |
| 10894 | vb-hiilimonoksidi-hb |  |  | 106 | 80 | 1% | name | 77.36 |  | AF[0,3] AM[0,3] | N[27];A[31] | BELOW 39% |  |  | Venous blood |  |
| 10895 | vb-o2-sis | % | % | 15043 | 5549 | 47% | name+unit+values | 0 | [4.7, 6.3, 7.6, 8.8, 10, 11.2, 12.6, 14, 15.8] | AF[13,18] AM[13,18] MF[13,18] MM[13,18] | N[103];A[2458];L[119] |  | vB-Happisisältö |  | Venous blood | Content |
| 10896 | vb-o2-sis | ml/l | ml/l | 15632 | 5642 | 49% | name+unit+values | 0 | [8.1, 12, 18.5, 56, 77, 94, 111, 130, 152] |  |  |  | vB-Happisisältö |  | Venous blood | Content |
| 10897 | vb-o2-sis |  |  | 1037 | 857 | 3% | name | 98.46 |  | AF[13,18] AM[13,18] |  |  | vB-Happisisältö |  | Venous blood | Content |
| 10898 | vb-pco2 | kpa | kpa | 208104 | 49733 | 99% | name+unit+values | 0 | [4.7, 5.1, 5.3, 5.6, 5.8, 6, 6.3, 6.6, 7.1] | AF[5.3,7.3] AM[5.3,7.3] MF[5.3,7.3] MM[5.3,7.3] | N[53439];A[45267];L[24878];LL[10];H[6062];HH[312] |  | vB-Hiilidioksidiosapaine |  | Venous blood |  |
| 10899 | vb-pco2 |  |  | 2660 | 1801 | 1% | name | 100 |  | AF[5.3,7.3] AM[5.3,7.3] MF[5.3,7.3] MM[5.3,7.3] | N[148];A[26] | ABOVE <1% | vB-Hiilidioksidiosapaine |  | Venous blood |  |
| 10900 | vb-po2 | kpa | kpa | 151068 | 41887 | 99% | name+unit+values | 0 | [2.8, 3.4, 3.8, 4.3, 4.7, 5.1, 5.7, 6.5, 8.2] | AF[4,6.7] AM[4,6.7] MF[4,6.7] MM[4,6.7] | N[28928];A[45794];L[17651];LL[376];H[12199];HH[78] |  | vB-Happiosapaine |  | Venous blood |  |
| 10901 | vb-po2 |  |  | 1543 | 1290 | 1% | name | 100 |  | AF[4,6.7] AM[4,6.7] MF[4,6.7] MM[4,6.7] | N[67];A[41] | BELOW 2% | vB-Happiosapaine |  | Venous blood |  |
| 10902 | zb-happikyllästeisyys(hemoglobiini) | % | % | 500 | 152 | 100% | name+unit+values | 0 | [60.2, 66.9, 70.3, 73.4, 76.5, 79, 81.8, 84.7, 88.3] |  | N[71];A[232];L[27];H[65] |  |  |  | Central blood |  |
| 10903 | zb-hbo2sat | % | % | 4476 | 606 | 80% | name+unit+values | 0 | [58, 62.5, 65.8, 68.4, 71, 73.4, 76.1, 79.3, 84] | AF[70,80] AM[70,80] | A[2667] |  |  | Happikyllästeisyys (hemoglobiini) | Central blood |  |
| 10904 | zb-hbo2sat |  |  | 1107 | 148 | 20% | name | 100 |  |  | A[41] | ABOVE 4% |  | Happikyllästeisyys (hemoglobiini) | Central blood |  |
| 10905 | zb-pco2 | kpa | kpa | 4840 | 734 | 82% | name+unit+values | 0 | [5.1, 5.5, 5.7, 5.9, 6.1, 6.3, 6.5, 6.8, 7.1] | AF[5,6.7] AM[5,6.7] | N[125];A[1152];H[32] |  | zB-Hiilidioksidiosapaine |  | Central blood |  |
| 10906 | zb-pco2 |  |  | 1066 | 143 | 18% | name | 100 |  |  |  |  | zB-Hiilidioksidiosapaine |  | Central blood |  |
| 10907 | zb-po2 | kpa | kpa | 4857 | 734 | 82% | name+unit+values | 0 | [3.8, 4.2, 4.4, 4.7, 4.9, 5.2, 5.4, 5.8, 6.4] | AF[4,6.1] AM[4,6.1] | N[72];A[1147];H[87] |  | zB-Happiosapaine |  | Central blood |  |
| 10908 | zb-po2 |  |  | 1066 | 144 | 18% | name | 100 |  |  |  |  | zB-Happiosapaine |  | Central blood |  |

