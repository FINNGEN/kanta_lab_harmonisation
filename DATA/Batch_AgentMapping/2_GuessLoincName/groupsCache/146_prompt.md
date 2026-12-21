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
Here is group 146 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6592 | li-adenabg |  |  | 215 | 206 | 100% | name | 100 |  |  |  | BELOW 93% | Li-Adenovirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 6593 | li-cob5abg |  |  | 167 | 160 | 100% | name | 100 |  |  |  | BELOW 95% |  | Coxsackie B5 -virus, IgG-vasta-aineet | Cerebrospinal fluid |  |
| 6594 | li-evirabg |  |  | 494 | 451 | 99% | name | 100 |  |  | N[6] | NEG 3%, BELOW 95% | Li-Enterovirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 6595 | li-hhv6abg |  |  | 289 | 275 | 95% | name | 100 |  |  | N[6] | BELOW 96% | Li-Human herpesvirus-6, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 6596 | li-hhv6abm |  |  | 303 | 289 | 100% | name | 100 |  |  | N[7] | NEG 98% | Li-Human herpesvirus-6, IgM-vasta-aineet |  | Cerebrospinal fluid |  |
| 6597 | li-infaabg |  |  | 240 | 226 | 86% | name | 100 |  |  |  | BELOW 87% | Li-Influenssa A -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 6598 | li-infbabg |  |  | 258 | 245 | 93% | name | 100 |  |  |  | BELOW 90% | Li-Influenssa B -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 6599 | li-pin1abg |  |  | 161 | 154 | 96% | name | 100 |  |  |  | BELOW 85% | Li-Parainfluenssa 1 -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 6600 | li-rsvabg |  |  | 209 | 202 | 95% | name | 100 |  |  |  | BELOW 86% | Li-RS-virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 6601 | li-tbeab |  |  | 1090 | 1034 | 100% | name | 100 |  |  | N[182] |  | Li-Puutiaisaivokuumevirus, vasta-aineet |  | Cerebrospinal fluid |  |
| 6602 | li-tbeabg |  |  | 654 | 613 | 100% | name | 100 |  |  | N[52] | POS 8%, NEG 29%, BELOW 61% | Li-Puutiaisaivokuumevirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 6603 | li-tbeabm |  |  | 1361 | 1259 | 100% | name | 100 |  |  | N[162];A[53] | POS 5%, NEG 92% | Li-Puutiaisaivokuumevirus, IgM-vasta-aineet |  | Cerebrospinal fluid |  |
| 6604 | li-vzvab |  |  | 646 | 570 | 100% | name | 100 |  |  | N[7] |  | Li-Vesirokkovirus, vasta-aineet |  | Cerebrospinal fluid |  |
| 6605 | li-vzvabg |  |  | 1117 | 1017 | 92% | name | 100 |  |  | N[7] | NEG 22%, ABOVE <1%, BELOW 69% | Li-Vesirokkovirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 6606 | li-vzvabm |  |  | 1208 | 1094 | 100% | name | 100 |  |  | N[11] | NEG 95%, BELOW <1% | Li-Vesirokkovirus, IgM-vasta-aineet |  | Cerebrospinal fluid |  |
| 6607 | s-adenabg | eiu | eiu | 240 | 225 | 89% | name+unit+values | 1.25 | [29, 40, 47, 56, 67, 77, 88, 100, 123] |  |  |  | S -Adenovirus, IgG-vasta-aineet |  | Serum |  |
| 6608 | s-cob5abg | eiu | eiu | 177 | 165 | 79% | name+unit+values | 1.69 | [23, 26, 33, 38, 42, 50, 62, 72, 85] |  |  |  | S -Coxsackie B5 -virus, IgG-vasta-aineet |  | Serum |  |
| 6609 | s-dengab |  |  | 249 | 220 | 100% | name | 100 |  |  | N[10] |  | S -Denguevirus, vasta-aineet |  | Serum |  |
| 6610 | s-dengabg |  |  | 393 | 357 | 90% | name | 100 |  |  | N[26] | NEG 9%, ABOVE 3%, BELOW 84% | S -Denguevirus, IgG-vasta-aineet |  | Serum |  |
| 6611 | s-dengabm |  |  | 429 | 386 | 100% | name | 100 |  |  | N[30];A[13] | POS 7%, NEG 89% | S -Denguevirus, IgM-vasta-aineet |  | Serum |  |
| 6612 | s-evirabg | eiu | eiu | 280 | 261 | 56% | name+unit+values | 0.71 | [13, 20, 24, 30, 35, 43, 56, 71, 90] |  |  |  | S -Enterovirus, IgG-vasta-aineet |  | Serum |  |
| 6613 | s-evirabg |  |  | 220 | 208 | 44% | name | 89.55 |  |  |  | BELOW 82% | S -Enterovirus, IgG-vasta-aineet |  | Serum |  |
| 6614 | s-hhv6ab |  |  | 692 | 547 | 100% | name | 100 |  |  | N[84] |  | S -Human herpes -virus 6, vasta-aineet |  | Serum |  |
| 6615 | s-hhv6abg | eiu | eiu | 777 | 682 | 73% | name+unit+values | 0 | [26, 40, 52, 65, 79, 91, 103, 123, 149] |  | N[51] |  | S -Human herpesvirus-6, IgG-vasta-aineet |  | Serum |  |
| 6616 | s-hhv6abg |  |  | 287 | 245 | 27% | name | 97.56 |  |  | N[36] | POS 17%, NEG 3%, ABOVE 29%, BELOW 39% | S -Human herpesvirus-6, IgG-vasta-aineet |  | Serum |  |
| 6617 | s-hhv6abm |  |  | 1067 | 900 | 100% | name | 100 |  |  | N[90] | POS 6%, NEG 89% | S -Human herpesvirus-6, IgM-vasta-aineet |  | Serum |  |
| 6618 | s-htlvab |  |  | 1300 | 987 | 100% | name | 100 |  |  | N[245] | NEG 99% | S -Human T-cell leukemiavirus, vasta-aineet |  | Serum |  |
| 6619 | s-infaabg | eiu | eiu | 288 | 270 | 79% | name+unit+values | 0 | [44, 66, 80, 93, 100, 110, 120, 133, 151] |  | N[8] |  | S -Influenssa A -virus, IgG-vasta-aineet |  | Serum |  |
| 6620 | s-infbabg | eiu | eiu | 203 | 189 | 91% | name+unit+values | 0 | [28, 39, 49, 55, 69, 81, 94, 118, 146] |  |  |  | S-Influenssa B -virus, IgG-vasta-aineet |  | Serum |  |
| 6621 | s-morbab |  |  | 1165 | 1099 | 100% | name | 100 |  |  | N[357] |  | S -Tuhkarokkovirus, vasta-aineet |  | Serum |  |
| 6622 | s-morbabg | au/ml | au/ml | 102 | 101 | 5% | name+unit+values | 0 | [12.1, 29.1, 51.5, 62.8, 80.8, 113, 146, 172, 215] |  | N[38];A[16];H[8] |  | S -Tuhkarokkovirus, IgG-vasta-aineet |  | Serum |  |
| 6623 | s-morbabg | titre | titre | 300 | 299 | 14% | name+unit+values | 0 | [320, 640, 1280, 1280, 2560, 2560, 5120, 5120, 10240] |  | N[43] |  | S -Tuhkarokkovirus, IgG-vasta-aineet |  | Serum |  |
| 6624 | s-morbabg |  |  | 1695 | 1602 | 81% | name | 98.53 |  |  | N[662];A[63] | POS 63%, NEG 6%, ABOVE 19%, BELOW 2% | S -Tuhkarokkovirus, IgG-vasta-aineet |  | Serum |  |
| 6625 | s-morbabm |  |  | 1059 | 1022 | 100% | name | 100 |  |  | N[338] | NEG 92% | S -Tuhkarokkovirus, IgM-vasta-aineet |  | Serum |  |
| 6626 | s-myosab |  |  | 2991 | 2687 | 100% | name | 100 |  |  | N[386];A[19] | NEG <1% | S -Myosiittitutkimus, vasta-aineet |  | Serum |  |
| 6627 | s-myosiittitutkimus,vasta-aineet |  |  | 337 | 297 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 6628 | s-paroab |  |  | 226 | 207 | 100% | name | 100 |  |  | N[58] |  | S -Sikotautivirus, vasta-aineet |  | Serum |  |
| 6629 | s-paroabg |  |  | 197 | 187 | 61% | name | 92.39 |  |  | N[50];A[32] | POS 37%, NEG 16%, ABOVE 14%, BELOW 20% | S -Sikotautivirus, IgG-vasta-aineet |  | Serum |  |
| 6630 | s-paroabm |  |  | 212 | 203 | 100% | name | 100 |  |  | N[49] | POS 3%, NEG 85% | S -Sikotautivirus, IgM-vasta-aineet |  | Serum |  |
| 6631 | s-parvab |  |  | 3284 | 2545 | 100% | name | 100 |  |  | N[452];A[26] |  | S -Parvovirus, vasta-aineet |  | Serum |  |
| 6632 | s-parvabg | index | index | 250 | 234 | 8% | name+unit+values | 0.4 | [10, 16, 23, 26, 30, 33, 37, 40, 43] | AF[0,0.9] | N[6];A[79];H[19] |  | S -Parvovirus, IgG-vasta-aineet |  | Serum |  |
| 6633 | s-parvabg | titre | titre | 561 | 470 | 18% | name+unit+values | 0 | [200, 400, 800, 800, 800, 1600, 1600, 1600, 1600] |  | N[59];A[19] |  | S -Parvovirus, IgG-vasta-aineet |  | Serum |  |
| 6634 | s-parvabg |  |  | 2218 | 1740 | 70% | name+values | 92.11 | [4.6, 10, 27, 46.7, 200, 400, 800, 1600, 1600] | AF[0,0.9] | N[391];A[130];H[44] | POS 13%, NEG 16%, ABOVE 11%, BELOW 48% | S -Parvovirus, IgG-vasta-aineet |  | Serum |  |
| 6635 | s-parvabm |  |  | 3154 | 2543 | 100% | name | 99.49 |  |  | N[435];A[20] | POS 2%, NEG 92%, BELOW <1% | S -Parvovirus, IgM-vasta-aineet |  | Serum |  |
| 6636 | s-parvovirus,iggvasta-aineet |  |  | 189 | 142 | 83% | name | 100 |  | AF[,2] | N[10];A[31] | POS 25%, NEG 33%, ABOVE 4%, BELOW 21% |  |  | Serum |  |
| 6637 | s-parvovirus,igmvasta-aineet |  |  | 229 | 178 | 100% | name | 100 |  |  | N[10] | NEG 74% |  |  | Serum |  |
| 6638 | s-parvovirus,vasta-aineet |  |  | 222 | 167 | 100% | name | 100 |  |  | N[9] |  |  |  | Serum |  |
| 6639 | s-pin1abg | eiu | eiu | 209 | 195 | 96% | name+unit+values | 1.44 | [51, 66, 79, 88, 96, 107, 115, 128, 146] |  |  |  | S -Parainfluenssa 1 -virus, IgG-vasta-aineet |  | Serum |  |
| 6640 | s-puutiaisenkefaliittivirus,vasta-aineet |  |  | 116 | 109 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 6641 | s-rsvabg | eiu | eiu | 136 | 127 | 100% | name+unit+values | 0 | [37, 48, 50, 54, 59, 66, 73, 79, 89] |  |  |  |  | RS-virus, IgG-vasta-aineet; -RS virus, IgG-vasta-aineet | Serum |  |
| 6642 | s-rubeab |  |  | 400 | 367 | 100% | name | 100 |  |  | N[112] |  | S -Vihurirokkovirus, vasta-aineet |  | Serum |  |
| 6643 | s-rubeabg | iu/ml | iu/ml | 330 | 318 | 64% | name+unit+values | 0 | [16, 23, 29, 37, 49, 65, 82, 111, 180] |  | N[184] |  | S -Vihurirokkovirus, IgG-vasta-aineet |  | Serum |  |
| 6644 | s-rubeabg |  |  | 101 | 99 | 20% | name | 72.28 |  |  | N[33] | ABOVE 23%, BELOW 40% | S -Vihurirokkovirus, IgG-vasta-aineet |  | Serum |  |
| 6645 | s-rubeabm |  |  | 382 | 363 | 100% | name | 100 |  |  | N[107] | NEG 89% | S -Vihurirokkovirus, IgM-vasta-aineet |  | Serum |  |
| 6646 | s-sindab |  |  | 1126 | 913 | 100% | name | 100 |  |  | N[135] | POS 2% | S -Sindbis-virus, vasta-aineet |  | Serum |  |
| 6647 | s-sindabg |  |  | 998 | 860 | 96% | name | 99.2 |  |  | N[127];A[95] | POS 19%, NEG 54%, BELOW 19% | S -Sindbis-virus, IgG-vasta-aineet |  | Serum |  |
| 6648 | s-sindabm |  |  | 1043 | 892 | 100% | name | 100 |  |  | N[139];A[53] | POS 14%, NEG 75% | S -Sindbis-virus, IgM-vasta-aineet |  | Serum |  |
| 6649 | s-tbeab |  |  | 2586 | 2277 | 100% | name | 100 |  |  | N[461];A[9] |  | S -Puutiaisaivokuumevirus, vasta-aineet |  | Serum |  |
| 6650 | s-tbeabg | ru/ml | ru/ml | 105 | 92 | 5% | name+unit+values | 0 | [19, 27, 35, 42, 67, 89, 124, 142, 160] |  |  |  | S -Puutiaisaivokuumevirus, IgG-vasta-aineet |  | Serum |  |
| 6651 | s-tbeabg |  |  | 1722 | 1550 | 89% | name | 99.3 |  | AF[,16] AM[,16] | N[483];A[50] | POS 7%, NEG 20%, ABOVE 3%, BELOW 43% | S -Puutiaisaivokuumevirus, IgG-vasta-aineet |  | Serum |  |
| 6652 | s-tbeabm |  |  | 2649 | 2353 | 99% | name | 98.23 |  |  | N[414];A[114] | POS 7%, NEG 89% | S -Puutiaisaivokuumevirus, IgM-vasta-aineet |  | Serum |  |
| 6653 | s-vesirokkovirus,igmvasta-aineet |  |  | 113 | 110 | 100% | name | 100 |  |  |  | NEG 30% |  |  | Serum |  |
| 6654 | s-vesirokkovirus,vasta-aineet |  |  | 191 | 185 | 100% | name | 100 |  |  | N[16] |  |  |  | Serum |  |
| 6655 | s-vzvab |  |  | 8817 | 7533 | 100% | name | 100 |  |  | N[1956] |  | S -Vesirokkovirus, vasta-aineet |  | Serum |  |
| 6656 | s-vzvabg | eiu | eiu | 3821 | 3520 | 39% | name+unit+values | 0 | [26, 39, 50, 58, 66, 72, 78, 85, 95] |  | N[767] |  | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  |
| 6657 | s-vzvabg | index | index | 536 | 508 | 5% | name+unit+values | 0 | [22, 26, 28, 30, 31, 33, 34, 36, 37] |  | N[496] |  | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  |
| 6658 | s-vzvabg | iu/l | iu/l | 1514 | 1360 | 15% | name+unit+values | 0 | [334, 485, 787, 1089, 1454, 1885, 2354, 3025, 3811] |  | N[521] |  | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  |
| 6659 | s-vzvabg | miu/ml | miu/ml | 1567 | 1494 | 16% | name+unit+values | 0 | [366.5, 589, 803.2, 1006, 1290, 1500, 1756, 2018, 2480] | AF[0,150] AM[0,150] | N[123];A[71];H[144] |  | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  |
| 6660 | s-vzvabg |  |  | 2389 | 2249 | 24% | name+values | 79.2 | [16, 31, 48, 63, 78, 122.8, 469, 1231, 2003] | AF[100,150] | N[446];A[16];H[69] | POS 44%, NEG 4%, ABOVE 11%, BELOW 14% | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  |
| 6661 | s-vzvabm |  |  | 8800 | 7855 | 100% | name+values | 98.69 | [0.1, 0.2, 0.2, 0.2, 0.2, 0.3, 0.3, 0.4, 0.5] | AF[0,0.89] | N[1851];A[54] | POS 2%, NEG 93%, BELOW <1% | S -Vesirokkovirus, IgM-vasta-aineet |  | Serum |  |

