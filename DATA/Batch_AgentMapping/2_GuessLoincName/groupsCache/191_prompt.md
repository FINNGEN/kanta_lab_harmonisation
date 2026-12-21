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
Here is group 191 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8332 | b-inr-vt |  |  | 689 | 119 | 100% | name+values | 2.76 | [1.6, 2, 2.1, 2.3, 2.4, 2.6, 2.7, 2.9, 3.4] |  | A[575];H[14] |  | B -Tromboplastiiniaika, vieritutkimus |  | Blood |  |
| 8333 | b-tromboplastiiniaika,pikamittaus,inr |  |  | 166 | 161 | 100% | name+values | 5.42 | [1, 1, 1, 1, 1, 1.1, 1.1, 1.1, 1.3] |  | A[30] |  |  |  | Blood |  |
| 8334 | cb-inr-vt |  |  | 164 | 19 | 100% | name | 0 |  |  |  |  |  | Tromboplastiiniaika, vieritutkimus | Capillary blood |  |
| 8335 | cb-tt-inr | inr | inr | 1073 | 55 | 89% | name+unit | 0.28 |  |  | A[429] |  | cB-Tromboplastiiniaika ihopistosnäytteestä |  | Capillary blood |  |
| 8336 | cb-tt-inr |  |  | 133 | 39 | 11% | name | 3.01 |  |  | A[47] |  | cB-Tromboplastiiniaika ihopistosnäytteestä |  | Capillary blood |  |
| 8337 | cp-tromboplastiiniaika,ihopistosnäyte,vieritesti |  |  | 424 | 67 | 100% | name+values | 0.24 | [1.5, 2, 2.2, 2.4, 2.5, 2.6, 2.9, 3.2, 3.6] |  |  |  |  |  |  |  |
| 8338 | p-aptt | s | s | 152220 | 69071 | 98% | name+unit+values | 0.05 | [24.6, 26, 27, 28, 30, 31, 33, 36, 45] | AF[25,37] AM[25,37] MF[28,37] MM[28,37] | N[29753];A[35081];L[7881];H[10291] |  | P -Tromboplastiiniaika, aktivoitu, partiaalinen |  | Plasma |  |
| 8339 | p-aptt |  |  | 3262 | 2381 | 2% | name | 100 |  | AF[25,31] AM[25,31] MF[28,37] MM[28,37] | N[155];A[1251];L[24];H[169] | ABOVE 15%, BELOW 10% | P -Tromboplastiiniaika, aktivoitu, partiaalinen |  | Plasma |  |
| 8340 | p-inr-vt | inr | inr | 1439 | 970 | 14% | name+unit+values | 0 | [1, 1, 1, 1, 1.1, 1.3, 1.9, 2.4, 2.9] | AF[2,3] AM[2,3] | N[42];A[953] |  |  | Tromboplastiiniaika, vieritutkimus | Plasma |  |
| 8341 | p-inr-vt |  |  | 8921 | 1688 | 86% | name+values | 4.63 | [1.3, 1.7, 2, 2.1, 2.3, 2.4, 2.6, 2.9, 3.3] | AF[2,3] AM[2,3] | N[2384];A[1627] | ABOVE <1% |  | Tromboplastiiniaika, vieritutkimus | Plasma |  |
| 8342 | p-tromboblastiiniaika | % | % | 1006 | 656 | 99% | name+unit+values | 0 | [49, 63, 70, 77, 85, 93, 101, 110, 122] | AF[70,130] | A[362] |  |  |  | Plasma |  |
| 8343 | p-tromboplastiiniaika | % | % | 3875 | 2411 | 85% | name+unit+values | 0 | [55, 67, 75, 82, 88, 94, 101, 108, 119] | AF[70,130] AM[70,130] | N[133];A[991];L[17] |  |  |  | Plasma |  |
| 8344 | p-tromboplastiiniaika |  |  | 685 | 286 | 15% | name+values | 46.86 | [1.2, 1.8, 2, 2.2, 2.3, 2.5, 2.7, 2.9, 3.3] | AF[70,130] AM[70,130] | N[232];A[47] | ABOVE 6% |  |  | Plasma |  |
| 8345 | p-tromboplastiiniaika,aktivoitu,partiaalinen | s | s | 2586 | 1910 | 95% | name+unit+values | 0 | [24, 25, 26, 26, 27, 29, 30, 32, 36] | AF[23,33] AM[23,33] | N[52];A[395] |  |  |  | Plasma |  |
| 8346 | p-tromboplastiiniaika,aktivoitu,partiaalinen |  |  | 137 | 112 | 5% | name | 100 |  |  | A[11] | BELOW 6% |  |  | Plasma |  |
| 8347 | p-tromboplastiiniaika,inr |  |  | 429 | 90 | 91% | name+values | 1.17 | [1.2, 1.8, 2.1, 2.3, 2.5, 2.6, 2.9, 3.1, 3.6] |  | N[18];A[199] |  |  |  | Plasma |  |
| 8348 | p-tromboplastiiniaika,inr,tt |  |  | 12438 | 1450 | 100% | name+values | 0.88 | [1.1, 1.5, 2, 2.2, 2.4, 2.5, 2.7, 2.9, 3.3] | AF[2,3.5] AM[2,3.5] | L[3642];H[781];HH[16] | BELOW <1% |  |  | Plasma |  |
| 8349 | p-tromboplastiiniaika,inr-tulos | 1 | 1 | 21875 | 1245 | 63% | name+unit+values | 0.01 | [1.8, 2, 2.2, 2.3, 2.5, 2.6, 2.8, 3, 3.4] | AF[2,3.5] AM[2,3.5] | N[14280];A[919];L[2752];H[1344];HH[29] |  |  |  | Plasma |  |
| 8350 | p-tromboplastiiniaika,inr-tulos | inr | inr | 11781 | 2987 | 34% | name+unit+values | 0 | [1, 1.1, 1.1, 1.4, 1.9, 2.2, 2.4, 2.7, 3] | AF[0.9,1.2] AM[0.9,1.2] | A[7127] |  |  |  | Plasma |  |
| 8351 | p-tromboplastiiniaika,inr-tulos |  |  | 826 | 404 | 2% | name | 100 |  | AF[0.9,1.2] AM[0.9,1.2] | A[28];L[26];HH[6] | ABOVE 3%, BELOW 7% |  |  | Plasma |  |
| 8352 | p-tromboplastiiniaika,inr-tulostus | inr | inr | 52589 | 7834 | 98% | name+unit+values | 0 | [1.1, 1.3, 1.9, 2.1, 2.3, 2.5, 2.7, 2.9, 3.3] | AF[2,3] AM[2,3] | N[6601];A[20849];L[209];H[158] |  |  |  | Plasma |  |
| 8353 | p-tromboplastiiniaika,inr-tulostus |  |  | 1134 | 612 | 2% | name | 100 |  | AF[2,3.5] AM[2,3.5] | N[20];A[117] | ABOVE 1%, BELOW 9% |  |  | Plasma |  |
| 8354 | p-tromboplastiiniaika,inr-tulostus,pikatutkimus | inr | inr | 242 | 124 | 94% | name+unit+values | 0 | [1, 1.1, 1.4, 1.9, 2.2, 2.5, 2.7, 3.1, 3.5] |  | N[80];A[8];L[71];H[48] |  |  |  | Plasma |  |
| 8355 | p-tromboplastiiniaika,inr-tulostus,vieritutkimus | inr | inr | 124 | 113 | 35% | name+unit+values | 0 | [1, 1, 1, 1, 1.1, 1.1, 1.2, 1.3, 2.1] |  | N[11];A[101] |  |  |  | Plasma |  |
| 8356 | p-tromboplastiiniaika,inr-tulostus,vieritutkimus |  |  | 231 | 49 | 65% | name | 5.19 |  |  | N[37];A[66] |  |  |  | Plasma |  |
| 8357 | p-tromboplastiiniaika,inrtulostus |  |  | 201 | 25 | 100% | name | 0 |  |  | N[201] |  |  |  | Plasma |  |
| 8358 | p-tromboplastiiniaika,normotest | % | % | 130 | 116 | 92% | name+unit+values | 0 | [46, 66, 74, 79, 83, 93, 100, 105, 117] |  | A[28] |  |  |  | Plasma |  |
| 8359 | p-tromboplastiiniaika-pika,inrpika-tulos |  |  | 491 | 460 | 100% | name+values | 2.44 | [1, 1, 1, 1, 1.1, 1.1, 1.2, 1.4, 2] |  | N[33];A[299] | BELOW 2% |  |  | Plasma |  |
| 8360 | p-tt | % | % | 505490 | 115981 | 99% | name+unit+values | 0.01 | [51, 65, 74, 82, 88, 95, 102, 110, 122] | AF[70,130] AM[70,130] MF[70,130] MM[70,130] | N[188017];A[65803];L[71086];H[13937] |  | P -Tromboplastiiniaika |  | Plasma |  |
| 8361 | p-tt |  |  | 4857 | 3727 | 1% | name | 100 |  | AF[70,130] AM[70,130] MF[70,130] MM[70,130] | N[263];A[1250];L[162];H[735] | ABOVE 62%, BELOW 5% | P -Tromboplastiiniaika |  | Plasma |  |
| 8362 | p-tt-inr | inr | inr | 1436496 | 169184 | 95% | name+unit+values | 0.05 | [1, 1.1, 1.2, 1.5, 1.9, 2.2, 2.4, 2.7, 3.1] | AF[0.9,1.2] AM[0.9,1.2] MF[2,3] MM[2,3] | N[180131];A[640849];AA[29];L[105212];H[103117];HH[360] |  | P -Tromboplastiiniaika, INR-tulostus |  | Plasma |  |
| 8363 | p-tt-inr | form | inr | 24200 | 752 | 2% | name+unit+values | 0.01 | [1.8, 2, 2.1, 2.3, 2.4, 2.5, 2.7, 2.9, 3.2] | AF[2,3] AM[2,3] | N[21822];A[1734];L[214];H[84] |  | P -Tromboplastiiniaika, INR-tulostus |  | Plasma |  |
| 8364 | p-tt-inr |  |  | 52410 | 19762 | 3% | name | 100 |  | AF[2,3] AM[0.9,1.2] MF[2,3] | N[2721];A[26105];AA[6];L[123];H[179];HH[158] | ABOVE 2%, BELOW 6% | P -Tromboplastiiniaika, INR-tulostus |  | Plasma |  |
| 8365 | p-tt-inr-o |  |  | 199 | 87 | 100% | name+values | 0 | [1.2, 1.6, 1.8, 2.1, 2.3, 2.5, 2.8, 3.1, 3.6] |  |  |  |  |  | Plasma | Qualitative test (also semi-quantitative) |
| 8366 | tromboplastiiniaika | % | % | 201 | 180 | 95% | name+unit+values | 0 | [64, 79, 86, 92, 96, 101, 108, 116, 126] | AF[75,123] | N[7];A[45] |  |  |  |  |  |
| 8367 | tromboplastiiniaika,aktivoitu,partiaalinen,plasma | s | s | 635 | 478 | 87% | name+unit+values | 0 | [28, 30, 31, 32, 33, 35, 36, 39, 44] |  | A[125] |  |  |  |  |  |
| 8368 | tromboplastiiniaika,aktivoitu,partiaalinen.plasma | s | s | 887 | 612 | 98% | name+unit+values | 0 | [27, 28, 29, 30, 31, 32, 33, 35, 39] |  | N[13];A[66];H[57] |  |  |  |  |  |
| 8369 | tromboplastiiniaika,hus | % | % | 146 | 139 | 100% | name+unit+values | 0 | [69, 82, 90, 94, 99, 106, 114, 128, 139] | AF[70,130] AM[70,130] | N[29];A[36] |  |  |  |  |  |
| 8370 | tromboplastiiniaika,inr-tulos | inr | inr | 2730 | 383 | 94% | name+unit+values | 0 | [1.1, 1.7, 2, 2.2, 2.4, 2.5, 2.7, 3, 3.3] | AM[0.9,1.2] | N[61];A[2368] |  |  |  |  |  |
| 8371 | tromboplastiiniaika,inr-tulos |  |  | 186 | 59 | 6% | name | 100 |  | AF[0.9,1.2] AM[0.9,1.2] | N[94] |  |  |  |  |  |
| 8372 | tromboplastiiniaika,inr-tulostu | inr | inr | 509 | 42 | 100% | name+unit | 0 |  | AF[0.9,1.2] AM[0.9,1.2] | N[9];A[500] |  |  |  |  |  |
| 8373 | tromboplastiiniaika,inr-tulostus | 1 | 1 | 723 | 128 | 4% | name+unit+values | 0 | [1.8, 2, 2.2, 2.4, 2.5, 2.7, 2.8, 3.1, 3.4] | AF[2,3] AM[2,3] | N[431];L[132] |  |  |  |  |  |
| 8374 | tromboplastiiniaika,inr-tulostus | inr | inr | 14781 | 3196 | 84% | name+unit+values | 0 | [1, 1.1, 1.2, 1.7, 2.1, 2.3, 2.5, 2.8, 3.2] | AF[0.9,1.2] AM[0.9,1.2] | N[24];A[8952] |  |  |  |  |  |
| 8375 | tromboplastiiniaika,inr-tulostus |  |  | 2187 | 787 | 12% | name | 100 |  | AF[0.9,1.2] AM[0.9,1.2] | A[14] | ABOVE <1%, BELOW 3% |  |  |  |  |
| 8376 | tromboplastiiniaika,inr-tulostus,kapillaariverestä |  |  | 877 | 100 | 100% | name+values | 0.68 | [1.8, 2, 2.2, 2.3, 2.5, 2.7, 2.9, 3.1, 3.5] |  |  |  |  |  |  |  |
| 8377 | tromboplastiiniaika,inr-tulostus,laaduntarkkailu | inr | inr | 129 | 32 | 100% | name+unit | 0 |  |  | A[129] |  |  |  |  |  |
| 8378 | tromboplastiiniaika,inr-tulostus,plasma | inr | inr | 14065 | 3217 | 98% | name+unit+values | 0 | [1, 1, 1.1, 1.1, 1.3, 1.7, 2.2, 2.6, 3] | AF[0.9,1.2] AM[0.9,1.2] MF[0.9,1.2] | N[49];A[4167];L[31];H[3069] |  |  |  |  |  |
| 8379 | tromboplastiiniaika,inr-tulostus,plasma |  |  | 276 | 200 | 2% | name | 91.3 |  | AF[0.9,1.2] AM[0.9,1.2] | A[20] | ABOVE 6% |  |  |  |  |
| 8380 | tromboplastiiniaika,inr-tulostus,plasmasta | inr | inr | 22193 | 4580 | 91% | name+unit+values | 0 | [1, 1, 1.1, 1.5, 2, 2.2, 2.5, 2.7, 3.2] | AF[2,3] AM[2,3] | A[13488];L[239];H[78] |  |  |  |  |  |
| 8381 | tromboplastiiniaika,inr-tulostus,plasmasta |  |  | 2323 | 765 | 9% | name | 100 |  | AF[2,3] AM[2,3] | A[39] | ABOVE 2% |  |  |  |  |
| 8382 | tromboplastiiniaika,inr-tulostusjahoitotasapaino |  |  | 141 | 102 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 8383 | tromboplastiiniaika,pikamääritys,plasmasta | inr | inr | 169 | 163 | 87% | name+unit+values | 0 | [1, 1, 1, 1, 1.1, 1.1, 1.1, 1.2, 1.4] |  | A[17] |  |  |  |  |  |
| 8384 | tromboplastiiniaika,pikatesti,veri | inr | inr | 395 | 381 | 74% | name+unit+values | 0 | [1, 1, 1, 1, 1.1, 1.1, 1.1, 1.1, 1.2] | AF[0.9,1.2] AM[0.9,1.2] | N[46];A[30] |  |  |  |  |  |
| 8385 | tromboplastiiniaika,pikatesti,veri |  |  | 137 | 115 | 26% | name | 75.18 |  |  |  |  |  |  |  |  |
| 8386 | tromboplastiiniaika,plasma | % | % | 881 | 613 | 92% | name+unit+values | 0 | [59, 72, 81, 88, 94, 102, 108, 115, 127] | AF[75,123] AM[75,123] | N[19];A[205];L[13];H[17] |  |  |  |  |  |

