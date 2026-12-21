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
Here is group 207 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9165 | b-glukoosi,vieritutkimus | mmol/l | mmol/l | 437 | 259 | 100% | name+unit+values | 0 | [4.9, 5.3, 5.7, 6, 6.4, 6.8, 7.5, 8.6, 10.3] |  | A[269] |  |  |  | Blood |  |
| 9166 | cb-glukoosi,pikatesti | mmol/l | mmol/l | 198 | 110 | 100% | name+unit+values | 0 | [4.8, 5.5, 5.8, 6.3, 6.7, 7.1, 7.8, 8.4, 9.5] |  |  |  |  |  | Capillary blood |  |
| 9167 | fp-glukoosi(gluk.ras0) | mmol/l | mmol/l | 226 | 215 | 100% | name+unit+values | 0 | [5.6, 5.8, 6, 6.2, 6.3, 6.4, 6.6, 6.8, 7.1] | AF[4,6.1] AM[4,6.1] | N[89];A[137] |  |  |  | Fasting plasma |  |
| 9168 | fp-glukoosi(gluk.ras2h) | mmol/l | mmol/l | 225 | 214 | 100% | name+unit+values | 0 | [4.9, 5.4, 5.9, 6.3, 6.6, 7.2, 7.9, 8.8, 10.4] | AF[4,7.8] AM[4,7.8] | N[152];A[73] |  |  |  | Fasting plasma |  |
| 9169 | fp-glukoosi,paastonäyte | mmol/l | mmol/l | 17656 | 11988 | 100% | name+unit+values | 0 | [5.1, 5.4, 5.5, 5.7, 5.9, 6.1, 6.4, 6.8, 7.6] | AF[4,6] | N[10133];L[15];H[7508] |  |  |  | Fasting plasma |  |
| 9170 | fp-glukoosi,pikatutkimus | mmol/l | mmol/l | 148 | 135 | 89% | name+unit+values | 0 | [4.2, 4.4, 4.6, 4.7, 4.8, 4.9, 5, 5.3, 5.8] |  |  |  |  |  | Fasting plasma |  |
| 9171 | glukoosi(kval) | estimate | estimate | 2638 | 1690 | 83% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[1411] |  |  |  |  |  |
| 9172 | glukoosi(kval) |  |  | 531 | 383 | 17% | name+values | 51.6 | [1, 1, 3, 3, 3, 3, 3, 3, 3] |  | N[167] | POS 48%, NEG 32% |  |  |  |  |
| 9173 | glukoosi,pikatesti,veri |  |  | 422 | 184 | 100% | name+values | 4.03 | [5.9, 6.6, 7.3, 7.8, 8.7, 9.5, 10.4, 11.5, 13.5] |  | N[114] |  |  |  |  |  |
| 9174 | glukoosi,pikatutkimus | mmol/l | mmol/l | 113 | 88 | 100% | name+unit+values | 0 | [4.2, 4.4, 4.5, 4.6, 4.8, 4.9, 4.9, 5.2, 5.5] |  |  |  |  |  |  |  |
| 9175 | glukoosi,vieritesti | mmol/l | mmol/l | 194 | 169 | 63% | name+unit+values | 0 | [5.4, 5.8, 6.1, 6.4, 6.9, 7.7, 8.7, 10.2, 13.3] |  |  |  |  |  |  |  |
| 9176 | glukoosi,vieritesti |  |  | 113 | 99 | 37% | name+values | 0.88 | [5.4, 5.9, 6.4, 6.8, 7.4, 7.9, 10.3, 14.6, 17.9] |  |  |  |  |  |  |  |
| 9177 | glukoosi,vieritutkimus |  |  | 509 | 378 | 100% | name+values | 0.39 | [5.2, 5.7, 6.1, 6.5, 7.3, 8.1, 8.9, 10.6, 13.3] |  |  |  |  |  |  |  |
| 9178 | glukoosi-koe,oraal.,lyhyt(0,2h) |  |  | 364 | 293 | 100% | name | 100 |  |  | N[333] |  |  |  |  |  |
| 9179 | glukoosi-koe,oraalinen |  |  | 133 | 110 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 9180 | glukoosi-koe,oraalinen,raskaudenaikainen |  |  | 695 | 414 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 9181 | glukoosi-koe,oraalinenlyhyt |  |  | 652 | 492 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 9182 | glukoosikoe,oraalinen,lyhyt |  |  | 316 | 272 | 100% | name | 100 |  |  | N[38] |  |  |  |  |  |
| 9183 | glukoosikoe,oraalinen,lyhyt(0,1,2h) |  |  | 128 | 72 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 9184 | glukoosikoe,oraalinen,lyhyt(0,2h) |  |  | 136 | 110 | 100% | name | 100 |  |  | N[66] |  |  |  |  |  |
| 9185 | glukoosikoe,oraalinen,raskaudenaikainen |  |  | 252 | 184 | 100% | name | 100 |  |  | N[33] |  |  |  |  |  |
| 9186 | glukoosikoe,oraalinenraskaudenaikainen |  |  | 597 | 413 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 9187 | glukoosinpikamittaus | 1 | 1 | 987 | 427 | 69% | name+unit+values | 0 | [5.4, 5.8, 6.2, 6.7, 7.3, 8.1, 8.9, 10.1, 11.4] |  |  |  |  |  |  |  |
| 9188 | glukoosinpikamittaus |  |  | 446 | 124 | 31% | name+values | 0 | [5.3, 5.9, 6.7, 7.4, 8.2, 9.2, 10.7, 12.3, 15.2] |  |  |  |  |  |  |  |
| 9189 | p-glukoosi,toimintakokeissa,1h | mmol/l | mmol/l | 202 | 143 | 100% | name+unit+values | 0 | [5.5, 6, 6.5, 6.9, 7.4, 7.8, 8.3, 8.8, 9.9] |  |  |  |  |  | Plasma |  |
| 9190 | p-glukoosi,toimintakokeissa,2h | mmol/l | mmol/l | 374 | 290 | 100% | name+unit+values | 0 | [4.5, 5.1, 5.4, 5.9, 6.3, 6.9, 7.6, 8.4, 10.5] |  |  |  |  |  | Plasma |  |
| 9191 | p-glukoosi,toimntakokeissa0m | mmol/l | mmol/l | 382 | 296 | 100% | name+unit+values | 0 | [4.3, 4.6, 4.8, 5, 5.2, 5.4, 5.8, 6.3, 6.9] |  |  |  |  |  | Plasma |  |
| 9192 | p-glukoosi,vieritutkimus | mmol/l | mmol/l | 258 | 189 | 68% | name+unit+values | 0 | [4.4, 4.6, 4.7, 4.8, 4.9, 5, 5.1, 5.3, 5.7] | AF[4.2,6] | N[30];A[14] |  |  |  | Plasma |  |
| 9193 | pt-gal-r3 |  |  | 150 | 134 | 81% | name | 100 |  |  |  |  | Pt-Galaktoosi-koe, puoliintumisaika |  | Patient |  |
| 9194 | pt-gluk-r |  |  | 15093 | 8338 | 100% | name | 100 |  |  | N[357] |  |  | Glukoosi (rasitus) | Patient | Exercise / functional test |
| 9195 | pt-gluk-r1 | mmol/l | mmol/l | 380 | 176 | 1% | name+unit+values | 0 | [5, 5.3, 5.7, 6, 6.4, 6.8, 7.3, 8.2, 9.6] | AF[,6.1] | N[262];A[12];H[22] |  | Pt-Glukoosi-koe, oraalinen, lyhyt |  | Patient |  |
| 9196 | pt-gluk-r1 |  |  | 74325 | 44050 | 99% | name | 99.94 |  | AF[0,6.4] | N[5154];A[66] |  | Pt-Glukoosi-koe, oraalinen, lyhyt |  | Patient |  |
| 9197 | pt-gluk-r2 |  |  | 304 | 254 | 94% | name | 100 |  |  |  |  | Pt-Glukoosi-koe, oraalinen, pitkä |  | Patient |  |
| 9198 | pt-gluk-r4 |  |  | 143 | 119 | 100% | name | 100 |  |  |  |  | Pt-Glukoosi-koe, hypoglykemia |  | Patient |  |
| 9199 | pt-gluk-r5 |  |  | 116 | 53 | 100% | name | 100 |  |  |  |  | Pt-Glukoosi-koe, kasvuhormoni |  | Patient |  |
| 9200 | pt-gluk-r6 | mmol/l | mmol/l | 370 | 98 | 2% | name+unit+values | 0 | [4.7, 4.9, 5.2, 5.4, 5.8, 6.4, 7, 7.9, 8.8] |  | N[86] |  | Pt-Glukoosi-koe, oraalinen, raskaudenaikainen |  | Patient |  |
| 9201 | pt-gluk-r6 |  |  | 23944 | 12807 | 98% | name | 100 |  |  | N[871] |  | Pt-Glukoosi-koe, oraalinen, raskaudenaikainen |  | Patient |  |
| 9202 | pt-glukoosi-koe(glukoosirasitus),oraalinen,lyhyt |  |  | 138 | 125 | 100% | name | 100 |  |  | N[25] |  |  |  | Patient |  |
| 9203 | pt-glukoosi-koe,oraalinen,lyhyt |  |  | 1626 | 1310 | 100% | name | 100 |  |  | N[112] |  |  |  | Patient |  |
| 9204 | pt-glukoosi-koe,oraalinen,lyhyt,(0h,2h) |  |  | 857 | 682 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 9205 | pt-glukoosi-koe,oraalinen,lyhyt,0ja2h-näyte |  |  | 545 | 422 | 100% | name | 100 |  |  | N[48] |  |  |  | Patient |  |
| 9206 | pt-glukoosi-koe,oraalinen,lyhyt,laskimoplasma |  |  | 171 | 161 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 9207 | pt-glukoosi-koe,oraalinen,lyhyt,raskaudenaikainen |  |  | 656 | 360 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 9208 | pt-glukoosi-koe,oraalinen,raskaudenaikainen |  |  | 175 | 127 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 9209 | pt-glukoosi-koe,oraalinen,raskausajandiabetes |  |  | 196 | 140 | 100% | name | 100 |  |  | N[18] |  |  |  | Patient |  |
| 9210 | pt-glukoosi-koe,raskaudenaikainen |  |  | 294 | 185 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 9211 | pt-glukoosikoe |  |  | 664 | 404 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 9212 | pt-glukoosikoe,oraalinen,lyhyt(0,1,2h) |  |  | 1213 | 712 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 9213 | pt-glukoosikoe,oraalinen,lyhyt(0,2h) |  |  | 1304 | 1007 | 100% | name | 100 |  |  | N[355] |  |  |  | Patient |  |
| 9214 | pt-glukoosikoe,oraalinen,raskaudenaikainen |  |  | 407 | 295 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 9215 | pt-lakt-r1 |  |  | 216 | 170 | 94% | name | 100 |  |  | N[22] |  | Pt-Laktoosi-koe |  | Patient |  |
| 9216 | s-infektioseulonta,raskaudenaikainen |  |  | 663 | 590 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 9217 | u-gluk-o | estimate | estimate | 207251 | 58411 | 23% | name+unit+values | 1.09 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  | N[14378];A[9978] | POS 12% | U -Glukoosi (kval) |  | Urine | Qualitative test (also semi-quantitative) |
| 9218 | u-gluk-o | form | form | 842 | 483 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AM[0,0] | N[783] |  | U -Glukoosi (kval) |  | Urine | Qualitative test (also semi-quantitative) |
| 9219 | u-gluk-o |  |  | 694624 | 197427 | 77% | name | 100 |  | AF[0,0] AM[0,0] MM[0,0] | N[159570];A[21860] | POS 7%, NEG 90% | U -Glukoosi (kval) |  | Urine | Qualitative test (also semi-quantitative) |
| 9220 | u-glukoosi(kval) | estimate | estimate | 23839 | 11828 | 24% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[200] |  |  |  | Urine |  |
| 9221 | u-glukoosi(kval) |  |  | 74992 | 33383 | 76% | name+values | 92.18 | [1, 2, 3, 3, 3, 3, 3, 3, 3] |  | N[11099];A[3656] | POS 20%, NEG 79% |  |  | Urine |  |
| 9222 | u-glukoosi,kval |  |  | 1712 | 932 | 100% | name | 100 |  |  | N[181];A[221] | POS 13%, NEG 86% |  |  | Urine |  |
| 9223 | u-glukoosiosoitus |  |  | 626 | 338 | 100% | name | 100 |  |  | N[340] | NEG 79% |  |  | Urine |  |

