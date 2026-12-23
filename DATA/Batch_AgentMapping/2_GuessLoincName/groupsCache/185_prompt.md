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
Here is group 185 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7998 | -crp-o |  |  | 284 | 182 | 100% | name+values | 9.86 | [1.8, 4.7, 8.6, 13, 23, 31, 47, 74, 111] |  |  | BELOW 8% |  |  |  | Qualitative test (also semi-quantitative) |
| 7999 | b-c-reaktiivinenproteiini |  |  | 303 | 205 | 89% | name+values | 42.24 | [5, 6, 9, 13, 17, 25, 35, 53, 82] | AF[,10] AM[,10] | N[32];A[14] | BELOW 6% |  |  | Blood |  |
| 8000 | b-c-reaktiivinenproteiini,vieritesti |  |  | 156 | 92 | 100% | name+values | 37.18 | [5, 6.4, 9, 12, 20, 25, 37, 50, 86] | AF[0,10] AM[0,10] | N[134];A[22] | BELOW 36% |  |  | Blood |  |
| 8001 | b-c-reaktiivinenproteiinipika |  |  | 300 | 186 | 100% | name+values | 37 | [7, 10, 15, 21, 29, 36, 53, 77, 99] |  | N[74];A[149] | BELOW 36% |  |  | Blood |  |
| 8002 | b-c-resktiivinenproteiini | mg/l | mg/l | 1201 | 715 | 60% | name+unit+values | 0 | [6, 8, 11, 15, 20, 26, 39, 58, 91] |  | N[787] |  |  |  | Blood |  |
| 8003 | b-c-resktiivinenproteiini |  |  | 802 | 548 | 40% | name | 92.39 |  |  | N[498] | ABOVE 2%, BELOW 90% |  |  | Blood |  |
| 8004 | b-crp | mg/l | mg/l | 5771 | 2963 | 54% | name+unit+values | 0 | [5, 7, 9, 13, 17, 24, 35, 54, 89] | AF[0,10] AM[0,10] | N[705];A[2020] |  |  | C-reaktiivinen proteiini | Blood |  |
| 8005 | b-crp |  |  | 4882 | 3242 | 46% | name | 100 |  | AF[0,10] AM[0,10] | N[1071];A[50] | ABOVE 2%, BELOW 96% |  | C-reaktiivinen proteiini | Blood |  |
| 8006 | b-crp-o | mg/l | mg/l | 4645 | 1856 | 63% | name+unit+values | 0 | [7, 10, 13, 18, 24, 33, 45, 64, 96] | AF[0,10] AM[0,10] MF[0,10] | A[1043] |  |  | C-reaktiivinen proteiini (kval) | Blood | Qualitative test (also semi-quantitative) |
| 8007 | b-crp-o |  |  | 2696 | 1482 | 37% | name | 100 |  | AF[0,10] AM[0,10] |  | ABOVE 2%, BELOW 96% |  | C-reaktiivinen proteiini (kval) | Blood | Qualitative test (also semi-quantitative) |
| 8008 | b-crp-vt | mg/l | mg/l | 33067 | 20283 | 57% | name+unit+values | 0 | [6, 8, 10, 13, 18, 26, 36, 53, 88] | AF[0,5] AM[0,5] MF[0,10] MM[0,5] | N[1094];A[4938];H[19782] |  | B -C-reaktiivinen proteiini, vieritutkimus |  | Blood |  |
| 8009 | b-crp-vt |  |  | 25174 | 18076 | 43% | name | 100 |  | AF[,10] AM[,10] MF[,10] | N[2671];A[35];H[68] | ABOVE 1%, BELOW 98% | B -C-reaktiivinen proteiini, vieritutkimus |  | Blood |  |
| 8010 | c-reaktiivinenproteiini | 1 | 1 | 2440 | 1496 | 8% | name+unit+values | 0 | [6, 9, 12, 17, 24, 35, 50, 71, 109] |  |  |  |  |  |  |  |
| 8011 | c-reaktiivinenproteiini | mg/l | mg/l | 14056 | 5355 | 49% | name+unit+values | 0 | [4, 6, 9, 15, 23, 35, 51, 77, 125] | AF[0,3] AM[0,3] | N[868];A[34];H[13154] |  |  |  |  |  |
| 8012 | c-reaktiivinenproteiini |  |  | 12438 | 7414 | 43% | name+values | 94.44 | [6, 9, 11, 17, 24, 37, 52, 72, 106] | AF[0,3] AM[0,3] | N[8698];H[52] | ABOVE <1%, BELOW 86% |  |  |  |  |
| 8013 | c-reaktiivinenproteiini(4594p-crp) | mg/l | mg/l | 143 | 117 | 66% | name+unit+values | 0 | [1, 2, 2, 2, 3, 4, 5, 6, 13] | AF[0,4] AM[0,10] | N[102];A[41] |  |  |  |  |  |
| 8014 | c-reaktiivinenproteiini(crp) | mg/l | mg/l | 381 | 308 | 60% | name+unit+values | 0 | [1.2, 1.5, 1.9, 2.6, 3.4, 4.7, 6.2, 9.6, 21.2] | AF[0,10] AM[0,10] | N[305];A[76] |  |  |  |  |  |
| 8015 | c-reaktiivinenproteiini(crp) |  |  | 250 | 215 | 40% | name | 100 |  | AF[0,10] AM[0,10] | N[250] | BELOW 79% |  |  |  |  |
| 8016 | c-reaktiivinenproteiini(p-crp) | mg/l | mg/l | 500 | 369 | 66% | name+unit+values | 0 | [1, 2, 2, 3, 3, 4, 6, 9, 18.8] | AF[0,10] AM[0,10] | N[410];A[90] |  |  |  |  |  |
| 8017 | c-reaktiivinenproteiini(p-crp) |  |  | 261 | 211 | 34% | name | 100 |  | AF[0,10] | N[261] |  |  |  |  |  |
| 8018 | c-reaktiivinenproteiini,herkkä | mg/l | mg/l | 273 | 193 | 93% | name+unit+values | 0 | [0.25, 0.4, 0.6, 0.89, 1.2, 1.68, 2.4, 3.9, 6.3] | AF[0,3] AM[0,5] | N[259];A[7] |  |  |  |  |  |
| 8019 | c-reaktiivinenproteiini,herkkä,seerumista | mg/l | mg/l | 11085 | 8342 | 97% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.8, 1, 1.3, 1.8, 2.7, 4.5] | AF[,5] AM[,5] | N[10084];A[9];H[943] |  |  |  |  |  |
| 8020 | c-reaktiivinenproteiini,herkkä,seerumista |  |  | 380 | 370 | 3% | name | 100 |  |  | N[350] |  |  |  |  |  |
| 8021 | c-reaktiivinenproteiini,pika | mg/l | mg/l | 111 | 71 | 69% | name+unit+values | 0 | [5, 5, 6, 7, 11, 13, 21, 33, 56] |  |  |  |  |  |  |  |
| 8022 | c-reaktiivinenproteiini,pika,tehdäänitse | mg/l | mg/l | 997 | 633 | 55% | name+unit+values | 0 | [5, 5, 6, 8, 11, 15, 21, 34, 52] |  | N[26] |  |  |  |  |  |
| 8023 | c-reaktiivinenproteiini,pika,tehdäänitse |  |  | 820 | 558 | 45% | name | 99.27 |  |  | N[26] | BELOW 97% |  |  |  |  |
| 8024 | c-reaktiivinenproteiini,pikatesti,veri | mg/l | mg/l | 173 | 159 | 9% | name+unit+values | 0.58 | [6, 7, 9, 11, 17, 22, 36, 53, 94] |  | A[50];H[62] |  |  |  |  |  |
| 8025 | c-reaktiivinenproteiini,pikatesti,veri |  |  | 1673 | 845 | 91% | name+values | 42.74 | [6.4, 9, 13, 19, 28, 38, 52, 73, 108] |  | N[301] | ABOVE 1%, BELOW 41% |  |  |  |  |
| 8026 | c-reaktiivinenproteiini,pikatesti,veri(23318b-crp-pt) | mg/l | mg/l | 944 | 551 | 77% | name+unit+values | 0.11 | [5, 5, 7, 9, 14, 19, 29, 45, 75] | AF[0,10] AM[0,10] | N[513];A[397] |  |  |  |  |  |
| 8027 | c-reaktiivinenproteiini,pikatesti,veri(23318b-crp-pt) |  |  | 289 | 219 | 23% | name | 100 |  | AF[0,10] AM[0,10] |  | BELOW 97% |  |  |  |  |
| 8028 | c-reaktiivinenproteiini,pikatutkimus | mg/l | mg/l | 150 | 95 | 57% | name+unit+values | 0 | [7, 11, 14, 20, 29, 40, 54, 78, 110] |  | H[120] |  |  |  |  |  |
| 8029 | c-reaktiivinenproteiini,pikatutkimus |  |  | 112 | 83 | 43% | name | 100 |  |  |  |  |  |  |  |  |
| 8030 | c-reaktiivinenproteiini,plasmasta,vieritesti | mg/l | mg/l | 978 | 605 | 70% | name+unit+values | 0.41 | [5, 8, 10, 15, 22, 30, 43, 62, 100] | AF[0,10] | A[674] |  |  |  |  |  |
| 8031 | c-reaktiivinenproteiini,plasmasta,vieritesti |  |  | 426 | 337 | 30% | name | 95.31 |  | AF[0,10] |  | ABOVE 4%, BELOW 90% |  |  |  |  |
| 8032 | c-reaktiivinenproteiini,tk:ntekemä |  |  | 1606 | 886 | 100% | name+values | 13.45 | [1.8, 3.1, 5, 8.1, 14, 22, 37, 58, 92] |  | N[364] | ABOVE 1%, BELOW 12% |  |  |  |  |
| 8033 | c-reaktiivinenproteiini,vieritesti |  |  | 1249 | 656 | 96% | name+values | 25.06 | [2.1, 5, 7, 9, 13, 18, 28, 45, 78] |  |  | ABOVE <1%, BELOW 24% |  |  |  |  |
| 8034 | c-reaktiivinenproteiini,vieritutkimus | mg/l | mg/l | 528 | 311 | 46% | name+unit+values | 0 | [5, 6, 8, 12, 15, 21, 33, 57, 85] | AF[0,10] AM[0,10] | N[137];H[281] |  |  |  |  |  |
| 8035 | c-reaktiivinenproteiini,vieritutkimus |  |  | 631 | 406 | 54% | name+values | 58.8 | [6, 9, 15, 21, 32, 47, 62, 78, 112] | AF[0,10] AM[0,10] | N[286];A[13] | ABOVE 2%, BELOW 56% |  |  |  |  |
| 8036 | c-reaktiivinenproteiini,vieritutkimus,plasmasta | mg/l | mg/l | 1778 | 1267 | 81% | name+unit+values | 0 | [3.1, 6, 9, 14, 20, 29, 42, 63, 97] |  | A[25] |  |  |  |  |  |
| 8037 | c-reaktiivinenproteiini,vieritutkimus,plasmasta |  |  | 426 | 367 | 19% | name | 100 |  |  | N[10] | ABOVE 9%, BELOW 84% |  |  |  |  |
| 8038 | c-reaktiivinenproteiini-pika(4594crp-pika) | mg/l | mg/l | 136 | 110 | 74% | name+unit+values | 0 | [5, 5, 7, 9, 11, 15, 19, 32, 49] | AF[0,10] AM[0,10] | N[67] |  |  |  |  |  |
| 8039 | c-reaktiivinenproteiini-pika(crp-pika) | mg/l | mg/l | 1488 | 865 | 75% | name+unit+values | 0 | [5, 7, 7, 7, 10, 14, 21, 32, 53] | AF[0,10] AM[0,10] | N[775];A[696] |  |  |  |  |  |
| 8040 | c-reaktiivinenproteiini-pika(crp-pika) |  |  | 505 | 365 | 25% | name | 100 |  | AF[0,10] AM[0,10] |  | BELOW 96% |  |  |  |  |
| 8041 | cb-crp |  | mg/l | 5408 | 1445 | 100% | name+unit+values | 37.59 | [6, 9, 12, 16, 23, 32, 44, 65, 95] |  |  | ABOVE <1%, BELOW 37% |  | C-reaktiivinen proteiini | Capillary blood |  |
| 8042 | cp-c-reaktiivinenproteiini,ihopiston,hoitoyksikössä | mg/l | mg/l | 2552 | 1390 | 78% | name+unit+values | 0 | [1.7, 3.1, 5.7, 9.6, 14, 23, 34, 57, 89] | AF[,5] AM[,5] MF[,5] MM[,5] | A[1516];H[317] |  |  |  |  |  |
| 8043 | cp-c-reaktiivinenproteiini,ihopiston,hoitoyksikössä |  |  | 699 | 559 | 22% | name+values | 44.78 | [1.2, 1.6, 2.2, 2.8, 3.9, 4.7, 5.8, 7.3, 9] | AF[,5] AM[,5] | A[140] | ABOVE 6%, BELOW 38% |  |  |  |  |
| 8044 | crp | mg/l | mg/l | 7275 | 3247 | 62% | name+unit+values | 0 | [6, 9, 12, 16, 22, 30, 42, 58, 90] | AF[0,10] AM[0,10] | N[18];A[53] |  |  | C-reaktiivinen proteiini |  |  |
| 8045 | crp |  |  | 4451 | 2523 | 38% | name | 100 |  | AF[0,10] AM[0,10] | N[34] | NEG <1%, ABOVE 2%, BELOW 96% |  | C-reaktiivinen proteiini |  |  |
| 8046 | crp-vt |  |  | 273 | 172 | 100% | name+values | 25.64 | [8, 12, 17, 24, 33, 46, 61, 92, 118] |  | A[25] | BELOW 23% |  |  |  |  |
| 8047 | fp-crp | mg/l | mg/l | 518 | 173 | 29% | name+unit+values | 0 | [14, 18, 26, 35, 46, 56, 74, 109, 154] | AF[,10] AM[,10] | A[431] |  |  | C-reaktiivinen proteiini | Fasting plasma |  |
| 8048 | fp-crp |  |  | 1249 | 571 | 71% | name | 100 |  | AF[,10] AM[,10] |  | BELOW 100% |  | C-reaktiivinen proteiini | Fasting plasma |  |
| 8049 | fs-c-reaktiivinenproteiini | mg/l | mg/l | 241 | 58 | 57% | name+unit | 0 |  |  | N[34];H[207] |  |  |  | Fasting serum |  |
| 8050 | fs-c-reaktiivinenproteiini |  |  | 184 | 119 | 43% | name | 100 |  |  |  | BELOW 100% |  |  | Fasting serum |  |
| 8051 | p-c-reaktiininenproteiini,vieritutkimus | mg/l | mg/l | 375 | 249 | 52% | name+unit+values | 0 | [6, 8, 11, 17, 25, 34, 49, 67, 102] |  | A[256] |  |  |  | Plasma |  |
| 8052 | p-c-reaktiininenproteiini,vieritutkimus |  |  | 353 | 253 | 48% | name | 100 |  |  | A[9] | ABOVE 3%, BELOW 95% |  |  | Plasma |  |
| 8053 | p-c-reaktiivinenproteiini | mg/l | mg/l | 71911 | 13056 | 65% | name+unit+values | 0 | [3, 6, 10, 16, 25, 38, 56, 85, 138] | AF[,4] AM[,4] MF[,4] MM[,4] | N[387];A[63383];H[482];HH[81] |  |  |  | Plasma |  |
| 8054 | p-c-reaktiivinenproteiini |  |  | 39160 | 13289 | 35% | name | 99.82 |  | AF[,4] AM[,4] MF[,4] MM[,4] | N[1811];A[16911] | BELOW 98% |  |  | Plasma |  |
| 8055 | p-c-reaktiivinenproteiini(kval) | mg/l | mg/l | 484 | 414 | 50% | name+unit+values | 0 | [6, 8, 11, 16, 21, 30, 43, 64, 100] | AF[10,120] AM[10,120] | N[76];A[182];L[23];H[97] |  |  |  | Plasma |  |
| 8056 | p-c-reaktiivinenproteiini(kval) |  |  | 481 | 425 | 50% | name | 100 |  | AF[10,120] AM[10,120] | N[7];L[97];H[7] | ABOVE 2%, BELOW 59% |  |  | Plasma |  |
| 8057 | p-c-reaktiivinenproteiini(pikanäyte) |  |  | 353 | 284 | 98% | name+values | 17.28 | [1.5, 2.5, 4.2, 6.7, 11, 19, 28, 54, 80] |  | N[223] | ABOVE 3%, BELOW 14% |  |  | Plasma |  |
| 8058 | p-c-reaktiivinenproteiini,crp | mg/l | mg/l | 166 | 22 | 92% | name+unit | 0 |  |  | A[137] |  |  |  | Plasma |  |
| 8059 | p-c-reaktiivinenproteiini,hoitoyksikkö | 1 | 1 | 115 | 80 | 23% | name+unit+values | 0 | [7, 9, 12, 16, 23, 33, 49, 64, 110] |  |  |  |  |  | Plasma |  |
| 8060 | p-c-reaktiivinenproteiini,hoitoyksikkö | mg/l | mg/l | 111 | 100 | 23% | name+unit+values | 0 | [7, 10, 12, 15, 19, 25, 40, 64, 115] | AF[0,10] AM[0,10] | H[66] |  |  |  | Plasma |  |
| 8061 | p-c-reaktiivinenproteiini,hoitoyksikkö |  |  | 265 | 241 | 54% | name+values | 65.66 | [5, 7, 9, 12, 16, 26, 36, 48, 107] | AF[0,10] AM[0,10] | N[92];H[8] | ABOVE 3%, BELOW 60% |  |  | Plasma |  |
| 8062 | p-c-reaktiivinenproteiini,pikatesti | mg/l | mg/l | 190 | 158 | 6% | name+unit+values | 0 | [6, 7, 9, 14, 18, 24, 31, 48, 86] |  | N[130] |  |  |  | Plasma |  |
| 8063 | p-c-reaktiivinenproteiini,pikatesti |  |  | 3090 | 1783 | 94% | name+values | 41.23 | [6, 9, 12, 16, 21, 29, 42, 63, 97] |  | N[1958] | ABOVE 1%, BELOW 36% |  |  | Plasma |  |
| 8064 | p-c-reaktiivinenproteiini,pikatutkimus | mg/l | mg/l | 151 | 124 | 49% | name+unit+values | 0 | [6, 7, 10, 15, 21, 30, 44, 62, 94] |  | N[48];A[8];H[95] |  |  |  | Plasma |  |
| 8065 | p-c-reaktiivinenproteiini,pikatutkimus |  |  | 157 | 141 | 51% | name | 100 |  |  | N[146] | BELOW 96% |  |  | Plasma |  |
| 8066 | p-c-reaktiivinenproteiini,vieritutkimus |  |  | 126 | 86 | 68% | name | 52.38 |  |  | N[20] | BELOW 49% |  |  | Plasma |  |
| 8067 | p-c-reaktiivinenproteiini,vieritutkimus,plasmasta | mg/l | mg/l | 289 | 172 | 64% | name+unit+values | 0 | [3, 6, 10, 16, 21, 27, 46, 68, 98] | AF[,10] | N[38];A[204] |  |  |  | Plasma |  |
| 8068 | p-c-reaktiivinenproteiini,vieritutkimus,plasmasta |  |  | 163 | 126 | 36% | name | 66.87 |  |  | N[63] | ABOVE 6%, BELOW 57% |  |  | Plasma |  |
| 8069 | p-c-reaktiivinenproteiini.pika |  |  | 529 | 349 | 98% | name+values | 17.01 | [2.1, 4.6, 7.9, 13, 19, 28, 48, 72, 105] |  | A[271] | BELOW 16% |  |  | Plasma |  |
| 8070 | p-c-reaktiivinenproteiinipikahoitoyksiköt | mg/l | mg/l | 5707 | 2709 | 71% | name+unit+values | 0 | [5, 8, 12, 17, 25, 37, 54, 77, 114] | AF[,8] AM[,8] MF[,8] MM[,8] | A[80];H[4370] |  |  |  | Plasma |  |
| 8071 | p-c-reaktiivinenproteiinipikahoitoyksiköt |  |  | 2314 | 1649 | 29% | name+values | 77.01 | [1.2, 1.4, 1.8, 2.3, 2.9, 3.9, 5.2, 6.5, 8.3] | AF[,8] AM[,8] MM[,8] | A[55] | ABOVE 4%, BELOW 72% |  |  | Plasma |  |
| 8072 | p-c-reaktiivinenproteiinipikamittari |  |  | 399 | 240 | 100% | name+values | 36.09 | [7, 9, 13, 21, 28, 42, 60, 80, 121] |  | A[193] | ABOVE 2%, BELOW 34% |  |  | Plasma |  |
| 8073 | p-crp | mg/l | mg/l | 4564989 | 340924 | 70% | name+unit+values | 0.62 | [3, 5, 8, 13, 21, 33, 51, 79, 131] | AF[0,4] AM[0,4] MF[0,4] MM[,4] | N[181939];A[2208705];AA[94];H[1157718];HH[117780] |  | P -C-reaktiivinen proteiini |  | Plasma |  |
| 8074 | p-crp |  |  | 1964379 | 318518 | 30% | name | 100 |  | AF[0,4] AM[0,4] MF[0,4] MM[,4] | N[645362];A[21452];H[1684];HH[15] | NEG <1%, ABOVE <1%, BELOW 97% | P -C-reaktiivinen proteiini |  | Plasma |  |
| 8075 | p-crp-o | mg/l | mg/l | 42193 | 22443 | 54% | name+unit+values | 0 | [6, 8, 11, 15, 21, 29, 41, 60, 93] | AF[0,10] AM[0,10] MF[,10] MM[,10] | N[4802];A[3353];L[457];H[24215] |  |  | C-reaktiivinen proteiini (kval) | Plasma | Qualitative test (also semi-quantitative) |
| 8076 | p-crp-o |  |  | 35794 | 21484 | 46% | name | 100 |  | AF[0,10] AM[0,10] MF[,10] MM[,10] | N[8647];A[169];L[1182];H[475] | ABOVE 2%, BELOW 94% |  | C-reaktiivinen proteiini (kval) | Plasma | Qualitative test (also semi-quantitative) |
| 8077 | p-crp-vt | mg/l | mg/l | 10035 | 5126 | 67% | name+unit+values | 0.01 | [5, 7, 10, 14, 20, 28, 40, 60, 93] | AF[0,10] AM[0,10] MF[0,10] | N[143];A[4207] |  |  | C-reaktiivinen proteiini, vieritutkimus | Plasma |  |
| 8078 | p-crp-vt |  |  | 5023 | 3375 | 33% | name | 100 |  | AF[0,10] AM[0,10] MF[0,10] | N[265];A[75] | ABOVE 3%, BELOW 94% |  | C-reaktiivinen proteiini, vieritutkimus | Plasma |  |
| 8079 | p-hscrp | mg/l | mg/l | 3290 | 2997 | 78% | name+unit+values | 0 | [0.5, 0.6, 0.8, 1, 1.2, 1.6, 2.1, 3, 4.9] | AF[,3] AM[,3] | N[2490] |  | P -C-reaktiivinen proteiini, herkkä menetelmä |  | Plasma |  |
| 8080 | p-hscrp |  |  | 914 | 856 | 22% | name | 100 |  |  | N[906] | BELOW 99% | P -C-reaktiivinen proteiini, herkkä menetelmä |  | Plasma |  |
| 8081 | pikatesti,c-reaktiivinenproteiini | mg/l | mg/l | 363 | 214 | 45% | name+unit+values | 0 | [6, 8, 10, 14, 20, 32, 48, 64, 94] |  | A[253] |  |  |  |  |  |
| 8082 | pikatesti,c-reaktiivinenproteiini |  |  | 442 | 233 | 55% | name | 100 |  |  |  |  |  |  |  |  |
| 8083 | plasmanc-reaktiivinenproteiiniosoitus | mg/l | mg/l | 3282 | 2035 | 55% | name+unit+values | 0 | [6, 9, 13, 18, 26, 36, 51, 70, 106] | AF[0,10] AM[0,10] | N[593];A[251];H[2206] |  |  |  |  |  |
| 8084 | plasmanc-reaktiivinenproteiiniosoitus |  |  | 2620 | 2094 | 44% | name | 98.44 |  | AF[0,10] AM[0,10] | N[1864];A[6];H[65] | ABOVE 3%, BELOW 92% |  |  |  |  |
| 8085 | ps-crp |  |  | 674 | 124 | 100% | name+values | 27.45 | [2.8, 5.3, 7, 10, 14, 20, 31, 45, 71] |  |  | BELOW 26% |  | C-reaktiivinen proteiini | Pharyngeal secretion |  |
| 8086 | s-c-reaktiivinenproteiini | mg/l | mg/l | 806 | 628 | 86% | name+unit+values | 0.12 | [0.4, 0.8, 1.1, 1.4, 2, 2.9, 4.9, 7.2, 17.1] | AF[0,3] AM[0,3] | N[598] |  |  |  | Serum |  |
| 8087 | s-c-reaktiivinenproteiini |  |  | 134 | 87 | 14% | name | 100 |  | AF[0,10] AM[0,10] |  | BELOW 93% |  |  | Serum |  |
| 8088 | s-c-reaktiivinenproteiini,herkkä | mg/l | mg/l | 1389 | 1169 | 95% | name+unit+values | 0 | [0.4, 0.6, 0.8, 1.1, 1.6, 2.2, 3.2, 4.9, 8.3] | AF[0,3] AM[0,5] | N[947];A[365];H[59] |  |  |  | Serum |  |
| 8089 | s-c-reaktiivinenproteiini,pika |  |  | 199 | 157 | 72% | name | 75.88 |  |  | N[187];A[12] | BELOW 63% |  |  | Serum |  |
| 8090 | s-c-reaktiivinenproteiini/ | mg/l | mg/l | 191 | 168 | 100% | name+unit+values | 0 | [0.3, 0.5, 0.7, 1, 1.5, 2.3, 3, 4.6, 9.7] | AF[0,3] AM[0,3] | N[143];A[48] |  |  |  | Serum |  |
| 8091 | s-crp | mg/l | mg/l | 165840 | 81134 | 54% | name+unit+values | 0 | [1, 2, 4.42, 7, 10, 14, 20, 32, 57] | AF[0,10] AM[0,10] MF[0,10] MM[,10] | N[22169];A[2832];H[88820];HH[7] |  | S -C-reaktiivinen proteiini |  | Serum |  |
| 8092 | s-crp |  |  | 138902 | 72551 | 46% | name | 100 |  | AF[0,10] AM[0,10] MF[,10] MM[,10] | N[24228];A[13];L[42];H[61] | NEG <1%, ABOVE <1%, BELOW 99% | S -C-reaktiivinen proteiini |  | Serum |  |
| 8093 | s-crp-o | form | form | 340 | 226 | 4% | name+unit+values | 0 | [5, 7, 10, 16, 20, 28, 37, 56, 80] | AF[0,10] | N[41];H[184] |  | S -C-reaktiivinen proteiini (kval) |  | Serum | Qualitative test (also semi-quantitative) |
| 8094 | s-crp-o | mg/l | mg/l | 4416 | 2387 | 55% | name+unit+values | 0 | [5, 5, 7, 10, 13, 19, 28, 44, 76] | AF[0,10] AM[0,10] | N[1006];A[696];H[804] |  | S -C-reaktiivinen proteiini (kval) |  | Serum | Qualitative test (also semi-quantitative) |
| 8095 | s-crp-o |  |  | 3326 | 2207 | 41% | name | 100 |  | AF[0,10] AM[0,10] MF[,10] | N[700];A[6];L[266] | ABOVE 1%, BELOW 91% | S -C-reaktiivinen proteiini (kval) |  | Serum | Qualitative test (also semi-quantitative) |
| 8096 | s-hs-c-reaktiivinenproteiini | mg/l | mg/l | 320 | 292 | 94% | name+unit+values | 0 | [0.25, 0.34, 0.57, 0.7, 0.87, 1.27, 1.7, 2.68, 4.17] | AF[0,3] AM[0,2.5] | N[264];A[8];H[48] |  |  |  | Serum |  |
| 8097 | s-hscrp | mg/l | mg/l | 1048 | 892 | 95% | name+unit+values | 0 | [0.3, 0.5, 0.7, 0.9, 1.2, 1.58, 2.2, 3.34, 5.9] | AF[0,3] AM[0,2.5] | N[562];A[16];H[148] |  | S -C-reaktiivinen proteiini, herkkä menetelmä |  | Serum |  |

