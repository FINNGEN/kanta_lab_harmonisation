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
Here is group 269 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11675 | b-lcd34 | e6/l | e6/l | 264 | 88 | 32% | name+unit+values | 0 | [3, 7, 11, 14, 18, 24, 31, 43, 64] |  |  |  | B -Leukosyytit, CD34 alaluokka |  | Blood |  |
| 11676 | b-lcd34 | e9/l | e9/l | 494 | 309 | 60% | name+unit+values | 0 | [0.006, 0.013, 0.02, 0.029, 0.036, 0.049, 0.07, 0.095, 0.131] |  | N[180] |  | B -Leukosyytit, CD34 alaluokka |  | Blood |  |
| 11677 | b-ly-s |  |  | 169 | 100 | 100% | name | 100 |  |  | N[44] |  | B -Lymfosyytit, stimulaatiokoe |  | Blood | Stimulation, stimulated |
| 11678 | b-lycd4 |  |  | 530 | 240 | 100% | name | 100 |  |  |  |  | B -Lymfosyytti CD4-alaluokka |  | Blood |  |
| 11679 | b-lydiff |  |  | 5829 | 2579 | 100% | name | 100 |  |  | N[14] |  | B -Lymfosyytit, erittely |  | Blood |  |
| 11680 | b-lymfosyytit,3-osa | e9/l | e9/l | 3038 | 2437 | 100% | name+unit+values | 0 | [1.1, 1.3, 1.5, 1.7, 1.8, 2, 2.2, 2.4, 2.8] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] | N[2477];L[472];H[50] |  |  |  | Blood |  |
| 11681 | b-lymfosyytit,abs | e9/l | e9/l | 4366 | 3484 | 100% | name+unit+values | 0 | [1.13, 1.37, 1.56, 1.73, 1.9, 2.08, 2.29, 2.57, 3.08] | AF[1.3,3.6] AM[1.3,3.6] | N[3435];L[696];H[217] |  |  |  | Blood |  |
| 11682 | b-lymfosyytit,b-cd19-solut | e6/l | e6/l | 235 | 171 | 60% | name+unit+values | 0 | [16, 29, 47, 71, 97, 156, 221, 286, 441] |  | N[41];A[83];L[17] |  |  |  | Blood |  |
| 11683 | b-lymfosyytit,b-cd19-solut |  |  | 155 | 83 | 40% | name | 100 |  |  | A[105];L[37] | BELOW 92% |  |  | Blood |  |
| 11684 | b-lymfosyytit,t-cd3-solut | e6/l | e6/l | 377 | 209 | 97% | name+unit+values | 0 | [460, 624, 841, 1030, 1196, 1366, 1607, 1778, 2352] |  | N[65];A[84];L[34] |  |  |  | Blood |  |
| 11685 | b-lymfosyytit,t-cd4-solut | e6/l | e6/l | 444 | 250 | 97% | name+unit+values | 0 | [195, 291, 376, 491, 611, 717, 839, 1071, 1354] |  | N[61];A[126];L[65] |  |  |  | Blood |  |
| 11686 | b-lymfosyytit,t-cd8-solut | e6/l | e6/l | 377 | 209 | 97% | name+unit+values | 0 | [169, 252, 307, 384, 475, 575, 664, 805, 1039] |  | N[87];A[71];L[7];H[6] |  |  |  | Blood |  |
| 11687 | b-lymfosyytitsuhde | % | % | 576 | 487 | 100% | name+unit+values | 0 | [18, 23, 25, 28, 30, 33, 36, 39, 44] | AF[20,45] AM[20,45] MF[17,51] MM[17,57] | N[469];L[71];H[36] |  |  |  | Blood |  |
| 11688 | b-lymfosyyttienerittely |  |  | 187 | 106 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 11689 | b-monos | % | % | 21583 | 13919 | 1% | name+unit+values | 0 | [5.9, 7, 7.6, 8.1, 9, 9.7, 10.4, 11.4, 13] | AF[1,11] AM[1,11] MF[1,11] MM[2,12] | N[1142];A[127];L[14];H[3958] |  | B -Monosyytit |  | Blood |  |
| 11690 | b-monos | e9/l | e9/l | 1432238 | 222713 | 97% | name+unit+values | 0.02 | [0.33, 0.4, 0.47, 0.51, 0.57, 0.62, 0.7, 0.8, 0.94] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] MM[0.2,0.8] | N[360186];A[169170];L[8891];H[100118] |  | B -Monosyytit |  | Blood |  |
| 11691 | b-monos |  |  | 21037 | 8023 | 1% | name | 100 |  | AF[0.2,0.8] AM[0.2,0.8] MF[0,0.5] MM[0,0.5] | N[1446];A[1019];L[121];H[6] |  | B -Monosyytit |  | Blood |  |
| 11692 | b-monosyytit | e9/l | e9/l | 70566 | 22372 | 97% | name+unit+values | 0 | [0.35, 0.41, 0.47, 0.51, 0.57, 0.62, 0.69, 0.77, 0.9] | AF[0.2,0.8] AM[0.2,0.8] MM[0.2,0.8] | N[4998];A[12493];H[147] |  |  |  | Blood |  |
| 11693 | b-monosyytit |  |  | 2274 | 789 | 3% | name | 100 |  | AF[0.2,0.8] AM[0.2,0.8] | N[33] |  |  |  | Blood |  |
| 11694 | b-monosyytitsuhde | % | % | 576 | 487 | 100% | name+unit+values | 0 | [6, 7, 7, 8, 8, 9, 10, 10, 12] | AF[1,11] AM[1,11] MF[4,12] MM[4,12] | N[500];H[65] |  |  |  | Blood |  |
| 11695 | b-trom | % | % | 136 | 51 | 0% | name+unit | 0 |  |  | H[14] |  | B -Trombosyytit |  | Blood |  |
| 11696 | b-trom | e9/l | e9/l | 11114776 | 474121 | 99% | name+unit+values | 0.03 | [153, 186, 209, 228, 247, 267, 291, 322, 375] | AF[150,360] AM[150,360] MF[200,450] MM[200,450] | N[2660250];A[1545739];AA[135];L[327017];LL[18226];H[464858];HH[546] |  | B -Trombosyytit |  | Blood |  |
| 11697 | b-trom |  |  | 95455 | 41460 | 1% | name | 100 |  | AF[150,360] AM[150,360] MF[200,450] MM[200,450] | N[2777];A[12845];AA[19];L[240];LL[21];H[41] | BELOW <1% | B -Trombosyytit |  | Blood |  |
| 11698 | b-trombosyytit | e9/l | e9/l | 521205 | 104359 | 99% | name+unit+values | 0 | [156, 186, 208, 227, 246, 265, 288, 318, 367] | AF[150,360] AM[150,360] MF[150,360] MM[150,360] | N[107027];A[79724];L[9727];LL[191];H[12317] |  |  |  | Blood |  |
| 11699 | b-trombosyytit |  |  | 3995 | 2443 | 1% | name | 100 |  | AF[150,360] AM[150,360] | N[159];A[74] |  |  |  | Blood |  |
| 11700 | b-trombosyytit,sitraattiveri | e9/l | e9/l | 177 | 101 | 88% | name+unit+values | 0 | [24, 43, 66, 79, 96, 113, 132, 165, 219] |  |  |  |  |  | Blood |  |
| 11701 | b-trombosyytit-pvk:nosana | e9/l | e9/l | 337 | 236 | 100% | name+unit+values | 0 | [200, 224, 241, 254, 265, 283, 298, 322, 343] | AF[150,360] AM[150,360] | N[315];A[22] |  |  |  | Blood |  |
| 11702 | l-lymfosyytit(l-ly) | % | % | 443 | 369 | 100% | name+unit+values | 0.23 | [19, 24, 27, 30, 32, 34, 38, 40, 45] | AF[20,45] | N[364];L[41] |  |  |  | Leukocyte |  |
| 11703 | l-monos | % | % | 476373 | 89779 | 98% | name+unit+values | 0.06 | [5.2, 7, 7.5, 8, 9, 10, 10.2, 11.8, 13] | AF[3,11] AM[3,11] MF[0,5] MM[0,5] | N[23508];A[90768];L[1503];H[13803];HH[43] |  |  | Monosyytit | Leukocyte |  |
| 11704 | l-monos | e9/l | e9/l | 2593 | 806 | 1% | name+unit+values | 0 | [0.33, 0.39, 0.45, 0.5, 0.54, 0.59, 0.65, 0.73, 0.87] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] | N[70];A[337] |  |  | Monosyytit | Leukocyte |  |
| 11705 | l-monos |  |  | 6246 | 3467 | 1% | name | 100 |  | AF[4,12] AM[4,12] MF[4,12] MM[0,5] | N[175];A[957] |  |  | Monosyytit | Leukocyte |  |
| 11706 | l-monosyytit | % | % | 103590 | 28378 | 100% | name+unit+values | 0 | [5, 7, 7.5, 8, 9, 10, 10.5, 12, 13.1] | AF[1,11] AM[1,11] MF[1,11] MM[1,11] | N[51550];A[23019];L[164];H[1222] |  |  |  | Leukocyte |  |
| 11707 | l-monosyytit |  |  | 301 | 206 | 0% | name | 100 |  | AF[1,11] AM[1,11] | N[131] |  |  |  | Leukocyte |  |
| 11708 | l-monosyytit(l-mono) | % | % | 443 | 369 | 100% | name+unit+values | 0.23 | [6, 7, 7, 8, 9, 9, 10, 11, 12] | AF[2,12] | N[411] |  |  |  | Leukocyte |  |
| 11709 | l-monosyytit+muut | % | % | 357 | 323 | 100% | name+unit+values | 0 | [5.2, 7, 8, 8, 9.8, 10.4, 11, 13, 15] | AF[1,18] | N[335] |  |  |  | Leukocyte |  |
| 11710 | l-monosyytti | % | % | 29910 | 9091 | 99% | name+unit+values | 0 | [6, 7, 7, 8, 9, 9, 10, 11, 13] | AF[3,11] AM[3,11] | A[6007] |  |  |  | Leukocyte |  |
| 11711 | l-monosyytti |  |  | 197 | 149 | 1% | name | 70.56 |  | AF[3,11] AM[3,11] | A[58] |  |  |  | Leukocyte |  |
| 11712 | li-monos | % | % | 309 | 184 | 80% | name+unit+values | 0 | [1, 3, 5, 7, 9, 11, 14, 20, 30] |  |  |  |  | Monosyytit | Cerebrospinal fluid |  |
| 11713 | ly-lymfosyytit,t-cd4/cd8-suhde |  |  | 390 | 211 | 100% | name+values | 74.36 | [0.5, 0.7, 1, 1.1, 1.2, 1.5, 1.7, 2.3, 2.8] |  | N[78];A[83];L[13];H[9] |  |  |  | Lymphocyte |  |
| 11714 | lymfosyytit,3-osa | % | % | 3040 | 2438 | 100% | name+unit+values | 0 | [16.5, 20.8, 24.4, 27, 29.7, 32.1, 34.7, 37.5, 41.8] | AF[20,45] AM[20,45] MF[13,45] MM[13,48] | N[2338];L[529];H[173] |  |  |  |  |  |
| 11715 | lymfosyytit,5-osa | % | % | 6309 | 5173 | 100% | name+unit+values | 0 | [20.1, 24.3, 27, 29.5, 31.8, 33.8, 36.4, 39.5, 43.9] | AF[20,45] AM[20,45] | N[5192];L[612];H[505] |  |  |  |  |  |
| 11716 | lymfosyytit,erittely |  |  | 202 | 85 | 100% | name | 100 |  |  | N[17] |  |  |  |  |  |
| 11717 | lymfosyytit-osuus | % | % | 3051 | 2581 | 99% | name+unit+values | 0 | [21, 25, 28, 30, 32, 35, 37, 40, 45] | AF[20,45] AM[20,45] | N[2531];A[203];L[180] |  |  |  |  |  |
| 11718 | lymfosyytitosuus | % | % | 6381 | 4898 | 100% | name+unit+values | 0 | [20, 24, 26, 28, 31, 33, 36, 38, 43] | AF[20,45] AM[20,45] | N[5360];L[636] |  |  |  |  |  |
| 11719 | monos | % | % | 27793 | 14668 | 99% | name+unit+values | 0 | [6, 6.9, 7.4, 8, 8.5, 9, 9.8, 10.6, 12] | AF[2,10] AM[2,10] MF[2,10] MM[2,10] | N[6320];L[50];H[6558] |  |  | Monosyytit |  |  |
| 11720 | monos |  |  | 335 | 198 | 1% | name+values | 33.43 | [10.2, 10.5, 11, 11, 11, 12, 12, 13, 15] | AF[2,10] AM[2,10] | A[113];L[18];H[124] |  |  | Monosyytit |  |  |
| 11721 | monosyytit | % | % | 32748 | 11453 | 99% | name+unit+values | 0 | [5, 7, 7, 8, 9, 9, 10, 11, 13] | AF[3,11] AM[3,11] MF[0,5] MM[0,5] | N[24939];A[981];L[598];H[5114] |  |  |  |  |  |
| 11722 | monosyytit | e9/l | e9/l | 104 | 89 | 0% | name+unit+values | 0 | [0.29, 0.32, 0.36, 0.38, 0.45, 0.5, 0.53, 0.59, 0.74] | AF[0.2,0.8] AM[0.2,0.8] | N[90];A[8] |  |  |  |  |  |
| 11723 | monosyytit |  |  | 247 | 184 | 1% | name | 91.09 |  |  | N[26] |  |  |  |  |  |
| 11724 | monosyytit,5-osa | % | % | 6309 | 5174 | 100% | name+unit+values | 0 | [5.8, 6.5, 7.1, 7.6, 8.1, 8.7, 9.3, 10.1, 11.4] | AF[2,10] AM[2,10] | N[5023] |  |  |  |  |  |
| 11725 | monosyytit-osuus | % | % | 2965 | 2517 | 99% | name+unit+values | 0 | [6, 7, 7, 8, 8, 9, 9.7, 10, 12] | AF[1,11] AM[1,11] | N[2676];H[167] |  |  |  |  |  |
| 11726 | monosyytit/tvk | e9/l | e9/l | 221 | 139 | 92% | name+unit+values | 0 | [0.2, 0.3, 0.3, 0.3, 0.4, 0.4, 0.4, 0.5, 0.6] | AF[0.2,0.8] AM[0.2,0.8] |  |  |  |  |  |  |
| 11727 | monosyytitosuus | % | % | 6381 | 4898 | 100% | name+unit+values | 0 | [6, 7, 7, 8, 8, 9, 9, 10, 12] | AF[2,12] AM[2,12] | N[5944];H[426] |  |  |  |  |  |
| 11728 | trombosyytit | e9/l | e9/l | 16886 | 4694 | 99% | name+unit+values | 0 | [167, 194, 215, 234, 252, 270, 292, 320, 364] | AF[150,360] | N[3687];A[2795] |  |  |  |  |  |
| 11729 | trombosyytit,sitraattiveri | e9/l | e9/l | 217 | 85 | 79% | name+unit+values | 0 | [48, 59, 78, 96, 123, 141, 160, 178, 227] | AF[150,360] AM[150,360] | N[25];A[106];L[35] |  |  |  |  |  |
| 11730 | trombosyytit,verestä |  |  | 110 | 68 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 11731 | trombosyytit/pvk | e9/l | e9/l | 7289 | 3096 | 100% | name+unit+values | 0 | [195, 218, 235, 249, 264, 279, 295, 317, 350] | AF[150,360] AM[150,360] | N[6570];A[719] |  |  |  |  |  |

