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
Here is group 116 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5232 | -aerobivi |  |  | 314 | 200 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5233 | -anaerobi |  |  | 320 | 204 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5234 | ammonium-ioni | umol/l | umol/l | 436 | 211 | 93% | name+unit+values | 0 | [15, 20, 24, 28, 33, 39, 51, 66, 83] | AF[0,50] AM[0,50] | N[294];A[37];H[95] |  |  |  |  |  |
| 5235 | amoxycilli |  |  | 180 | 177 | 97% | name | 100 |  |  |  | BELOW 100% |  |  |  |  |
| 5236 | angap |  |  | 178 | 85 | 100% | name+values | 0.56 | [14.8, 15.9, 16.9, 17.6, 18.5, 19.1, 19.8, 20.8, 22.5] |  |  |  |  | Anionivaje |  |  |
| 5237 | annosvoim |  |  | 182 | 78 | 100% | name | 65.93 |  |  |  |  |  |  |  |  |
| 5238 | b-aivoinr | inr | inr | 203 | 188 | 100% | name+unit+values | 0 | [0.9, 1, 1, 1, 1, 1, 1.1, 1.1, 1.6] |  |  |  |  |  | Blood |  |
| 5239 | b-angap | mmol/l | mmol/l | 51727 | 8124 | 86% | name+unit+values | 0 | [7, 8, 9, 10, 11, 12, 13, 14, 16] | AF[8,16] AM[8,16] MF[8,16] MM[8,16] | A[11853] |  |  | Anionivaje | Blood |  |
| 5240 | b-angap |  |  | 8184 | 1531 | 14% | name+values | 98.31 | [-4, -3, -3, -2, -2, -2, -1, -1, -1] | AF[8,16] AM[8,16] | A[122] |  |  | Anionivaje | Blood |  |
| 5241 | b-anionivaje | mmol/l | mmol/l | 11673 | 2774 | 99% | name+unit+values | 0 | [8, 9, 11, 12, 13, 13, 14, 16, 18] | AF[8,16] AM[8,16] | N[2698];A[2128];L[253];H[503] |  |  |  | Blood |  |
| 5242 | b-auria10 |  |  | 1807 | 1774 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 5243 | b-baktvi-aerobi |  |  | 15163 | 7043 | 100% | name | 100 |  |  | N[2945] | POS 7%, NEG 93% |  |  | Blood |  |
| 5244 | b-baktvi-anaerobi |  |  | 15319 | 7086 | 100% | name | 100 |  |  | N[2964] | POS 7%, NEG 92% |  |  | Blood |  |
| 5245 | du-aldos | nmol | nmol | 1171 | 1019 | 81% | name+unit+values | 1.2 | [10.3, 16, 20, 25, 31, 37, 43, 54, 75] | AF[2.1,40] AM[,40] | N[155];A[263];H[116] |  | dU-Aldosteroni |  | 24-hour urine |  |
| 5246 | du-aldos |  |  | 197 | 179 | 14% | name+values | 50.25 | [8, 16, 20, 25, 30, 35, 49, 71, 89] | AF[,40] AM[,40] | N[21];A[29];H[13] | BELOW 23% | dU-Aldosteroni |  | 24-hour urine |  |
| 5247 | eivoitu |  |  | 216 | 193 | 100% | name | 100 |  |  | N[36] |  |  |  |  |  |
| 5248 | f-aurvi |  |  | 120 | 117 | 100% | name | 100 |  |  |  |  |  |  | Feces |  |
| 5249 | fb-nh4-ion | umol/l | umol/l | 302 | 156 | 81% | name+unit+values | 0 | [11, 14, 17, 25, 32, 42, 55, 71, 101] | AF[20,65] AM[20,65] | N[14];A[87];L[11] |  | fB-Ammonium-ioni |  | Fasting blood; Foreign body / implant | Ionized |
| 5250 | follikkeliastimuloivahormoni | u/l | u/l | 167 | 155 | 100% | name+unit+values | 0 | [3, 4.7, 6.3, 8.2, 10.1, 17.2, 33.2, 54.5, 71.9] |  | N[41] |  |  |  |  |  |
| 5251 | fp-aldos | pmol/l | pmol/l | 829 | 686 | 91% | name+unit+values | 0.12 | [100, 179, 233, 290, 346, 411, 483, 599, 839] | AF[60,980] AM[60,980] | N[85];A[53];H[27] |  | fP-Aldosteroni |  | Fasting plasma |  |
| 5252 | fp-ammonium-ioni | umol/l | umol/l | 291 | 152 | 75% | name+unit+values | 0 | [16, 19, 23, 28, 32, 37, 49, 64, 85] | AM[0,50] | N[8];A[60];H[19] |  |  |  | Fasting plasma |  |
| 5253 | fp-nh4-ion | umol/l | umol/l | 24289 | 8931 | 90% | name+unit+values | 0.13 | [17, 22, 27, 32, 38, 45, 55, 69, 93] | AF[0,50] AM[0,50] MF[,50] MM[,50] | N[4036];A[5943];H[2323] |  | fP-Ammonium-ioni |  | Fasting plasma | Ionized |
| 5254 | fp-nh4-ion |  |  | 2639 | 1871 | 10% | name+values | 69.65 | [18, 24, 30, 37, 46, 56, 65, 79, 103] | AF[0,50] AM[0,50] MF[,50] MM[,50] | N[761];A[285];H[134] | BELOW 46% | fP-Ammonium-ioni |  | Fasting plasma | Ionized |
| 5255 | fp-parathormoni | ng/l | ng/l | 4358 | 2110 | 74% | name+unit+values | 0 | [40.1, 54, 66, 78, 94, 113, 140, 191, 314] | AF[18,80] AM[18,80] MM[18,80] | N[378];A[2468];H[307] |  |  |  | Fasting plasma |  |
| 5256 | fp-parathormoni | pmol/l | pmol/l | 1214 | 525 | 21% | name+unit+values | 0 | [4.1, 5.5, 7.2, 8.8, 11, 14.4, 18.4, 24.2, 42.2] | AF[1.6,6.9] AM[1.6,6.9] | N[8];A[878] |  |  |  | Fasting plasma |  |
| 5257 | fp-parathormoni |  |  | 313 | 282 | 5% | name+values | 28.12 | [32, 41, 47, 56, 61, 71, 85, 102, 129] | AF[15,65] AM[15,65] | N[122];A[132] | BELOW 10% |  |  | Fasting plasma |  |
| 5258 | fp-pth | ng/l | ng/l | 143203 | 34759 | 79% | name+unit+values | 0 | [32, 48, 64, 80, 100, 128, 169, 239, 390] | AF[15,70] AM[15,70] MF[18,80] MM[18,80] | N[17267];A[61404];L[1304];H[34211];HH[50] |  | fP-Parathormoni |  | Fasting plasma |  |
| 5259 | fp-pth | pmol/l | pmol/l | 33183 | 9376 | 18% | name+unit+values | 0.24 | [3.7, 5, 6.5, 8.2, 10.5, 13.6, 18.6, 27.1, 44] | AF[1.6,6.9] AM[1.6,6.9] MF[1.6,6.9] MM[1.6,6.9] | N[1714];A[16851];L[135];H[5364] |  | fP-Parathormoni |  | Fasting plasma |  |
| 5260 | fp-pth |  |  | 4086 | 2302 | 2% | name | 100 |  | AF[18,80] AM[18,80] MF[18,80] MM[18,80] | N[95];A[1316];L[469] | BELOW 28% | fP-Parathormoni |  | Fasting plasma |  |
| 5261 | fs-gh | mu/l | mu/l | 238 | 92 | 4% | name+unit+values | 0 | [0.43, 0.61, 0.84, 1.17, 1.61, 2.63, 3.61, 5.46, 19.3] | AF[0,14.3] |  |  | fS-Kasvuhormoni |  | Fasting serum |  |
| 5262 | fs-gh | ug/l | ug/l | 4555 | 1662 | 85% | name+unit+values | 1.45 | [0.1, 0.19, 0.32, 0.51, 0.76, 1.17, 1.75, 2.86, 5.01] | AF[0.13,9.9] AM[0.05,2.5] | N[721];A[235];L[12];H[46] |  | fS-Kasvuhormoni |  | Fasting serum |  |
| 5263 | fs-gh |  |  | 536 | 421 | 10% | name+values | 84.33 | [0.12, 0.19, 0.32, 0.48, 0.72, 1.06, 1.85, 3.1, 5.2] | AF[0,8] AM[0,3] | N[53];A[90];L[11] | BELOW 73% | fS-Kasvuhormoni |  | Fasting serum |  |
| 5264 | fs-pth | ng/l | ng/l | 1065 | 588 | 69% | name+unit+values | 0 | [30, 42, 54, 65, 88, 116, 157, 232, 408] | AF[15,65] AM[15,65] | N[13];A[595];H[43] |  | fS-Parathormoni |  | Fasting serum |  |
| 5265 | fs-pth |  |  | 475 | 277 | 31% | name+values | 5.26 | [35, 48, 61, 74, 86, 99, 118, 136, 183] |  | A[164];H[142] |  | fS-Parathormoni |  | Fasting serum |  |
| 5266 | histoni-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | POS 6%, NEG 88% |  |  |  |  |
| 5267 | p-aldos | pmol/l | pmol/l | 983 | 793 | 93% | name+unit+values | 0 | [87, 146, 189, 236, 289, 348, 418, 543, 781] | AF[60,980] AM[60,980] | N[90];A[98] |  | P -Aldosteroni |  | Plasma |  |
| 5268 | p-angap | mmol/l | mmol/l | 5888 | 3222 | 96% | name+unit+values | 0 | [6, 7, 8, 8, 9, 9, 10, 11, 13] | AF[8,16] AM[8,16] MM[8,16] | A[1802] |  | P -Anionivaje |  | Plasma |  |
| 5269 | p-angap |  |  | 270 | 223 | 4% | name | 100 |  | AF[8,16] AM[8,16] |  |  | P -Anionivaje |  | Plasma |  |
| 5270 | p-asetoni | mmol/l | mmol/l | 172 | 127 | 36% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1.1, 1.7, 3.4] |  | A[49] |  |  | Asetoni | Plasma |  |
| 5271 | p-asetoni |  |  | 308 | 255 | 64% | name | 100 |  |  |  | BELOW 10% |  | Asetoni | Plasma |  |
| 5272 | p-follikkeliastimuloivahormoni | u/l | u/l | 671 | 574 | 100% | name+unit+values | 0 | [2.9, 4.4, 5.5, 7, 9, 13.9, 29.2, 51.7, 70.9] |  | N[215] |  |  |  | Plasma |  |
| 5273 | p-fsh | u/l | u/l | 10687 | 7906 | 98% | name+unit+values | 0 | [3.4, 4.8, 5.9, 7.1, 9.1, 14.3, 28.7, 50, 73] | AF[26,135] AM[1.5,12.4] | N[912];A[878] |  | P -Follikkelia stimuloiva hormoni |  | Plasma |  |
| 5274 | p-fsh |  |  | 194 | 179 | 2% | name | 100 |  |  | N[6];A[37] | BELOW 29% | P -Follikkelia stimuloiva hormoni |  | Plasma |  |
| 5275 | p-hstni | ng/l | ng/l | 3259 | 1193 | 100% | name+unit+values | 0 | [1, 2, 3, 4, 6, 9, 14, 26, 62] | AF[0,16] AM[0,34] | A[709] |  |  |  | Plasma |  |
| 5276 | p-lh | u/l | u/l | 4926 | 3708 | 81% | name+unit+values | 0 | [2.7, 4, 5, 6, 7.2, 8.7, 11.1, 17, 31] | AF[7.7,59] AM[1.7,8.6] | N[418];A[734];L[15];H[54] |  | P -Luteinisoiva hormoni |  | Plasma |  |
| 5277 | p-lh |  |  | 1128 | 918 | 19% | name+values | 19.15 | [2.8, 4, 5, 6, 7.1, 8.8, 11, 16, 27] | AF[7.7,59] AM[1.7,8.6] | N[25];A[315];L[10];H[8] | BELOW 15% | P -Luteinisoiva hormoni |  | Plasma |  |
| 5278 | p-luteinisoivahormoni | u/l | u/l | 285 | 244 | 95% | name+unit+values | 0 | [2.8, 3.8, 4.8, 5.4, 6.4, 8.2, 10.5, 14.5, 27.6] |  | N[66];A[22];H[12] |  |  |  | Plasma |  |
| 5279 | p-nh4-ion | umol/l | umol/l | 1298 | 450 | 86% | name+unit+values | 0.62 | [24, 30, 35, 41, 47, 55, 66, 83, 111] | AF[0,50] AM[0,50] | A[581] |  |  | Ammonium-ioni | Plasma | Ionized |
| 5280 | p-nh4-ion |  |  | 208 | 91 | 14% | name+values | 33.65 | [23, 30, 34, 41, 50, 58, 72, 90, 125] | AF[0,50] AM[0,50] | A[68] |  |  | Ammonium-ioni | Plasma | Ionized |
| 5281 | pt-apri |  |  | 1030 | 809 | 100% | name+values | 5.05 | [0.2, 0.2, 0.3, 0.3, 0.4, 0.5, 0.7, 0.9, 1.5] | AF[,0.5] AM[,0.5] | N[173];A[187];H[173] |  |  |  | Patient |  |
| 5282 | s-adioni | nmol/l | nmol/l | 1321 | 857 | 93% | name+unit+values | 0.38 | [0.9, 1.9, 2.8, 3.7, 4.7, 5.7, 6.8, 8.3, 11] | AF[0.3,10.3] | N[240];A[138];L[9];H[91] |  | S -Androstendioni |  | Serum |  |
| 5283 | s-aldos | pmol/l | pmol/l | 5875 | 4547 | 81% | name+unit+values | 0.78 | [83, 118, 155, 198, 242, 298, 368, 467, 681] | AF[0,520] AM[0,520] MF[0,520] MM[0,520] | N[1512];A[325];H[385] |  | S -Aldosteroni |  | Serum |  |
| 5284 | s-aldos |  |  | 1378 | 1143 | 19% | name+values | 72.79 | [93, 129, 170, 215, 272, 341, 443, 556, 862] | AF[0,520] AM[0,520] MF[,520] | N[403];A[28];H[25] | BELOW 68% | S -Aldosteroni |  | Serum |  |
| 5285 | s-aldos-p | pmol/l | pmol/l | 824 | 707 | 71% | name+unit+values | 0 | [78, 113, 152, 192, 235, 291, 365, 472, 643] | AF[,520] AM[,520] | N[7];A[126];H[14] |  | S -Aldosteroni, pysty |  | Serum | Upright (standing) |
| 5286 | s-aldos-p |  |  | 329 | 271 | 29% | name+values | 21.88 | [81, 123, 173, 225, 283, 335, 403, 554, 806] | AF[,520] AM[,520] | A[30];H[23] | BELOW 21% | S -Aldosteroni, pysty |  | Serum | Upright (standing) |
| 5287 | s-aldosteroni | pmol/l | pmol/l | 153 | 137 | 69% | name+unit+values | 0 | [95, 134, 172, 208, 250, 288, 376, 464, 602] | AF[0,520] AM[,520] | N[30];A[12] |  |  |  | Serum |  |
| 5288 | s-amh | ug/l | ug/l | 10355 | 7851 | 87% | name+unit+values | 0.4 | [0.42, 0.86, 1.3, 1.75, 2.23, 2.86, 3.62, 4.73, 7.06] | AF[0.58,8.1] | N[3443];A[424];L[224];H[251] |  | S -Anti-Muller hormoni |  | Serum |  |
| 5289 | s-amh |  |  | 1490 | 893 | 13% | name+values | 93.56 | [0.71, 1.1, 1.6, 2.1, 2.7, 3.46, 4.28, 5.21, 6.65] | AF[0.1,7.5] | N[320];A[108];L[95] | BELOW 83% | S -Anti-Muller hormoni |  | Serum |  |
| 5290 | s-asetoni |  |  | 429 | 302 | 90% | name | 100 |  |  | N[138] | BELOW 98% | S -Asetoni |  | Serum |  |
| 5291 | s-e1 | pmol/l | pmol/l | 125 | 111 | 80% | name+unit+values | 0 | [70, 112, 137, 181, 225, 281, 351, 433, 625] |  | N[17];A[14] |  | S -Estroni |  | Serum |  |
| 5292 | s-follikkeliastimuloivahormoni | iu/l | iu/l | 659 | 573 | 81% | name+unit+values | 0 | [3.3, 4.7, 5.9, 7.5, 10.7, 18.7, 33.4, 54.3, 76] |  | N[8];A[23] |  |  |  | Serum |  |
| 5293 | s-follikkeliastimuloivahormoni | u/l | u/l | 138 | 125 | 17% | name+unit+values | 0 | [3.3, 4.8, 5.6, 6.6, 7.8, 11, 30.3, 50.4, 76] |  | N[30] |  |  |  | Serum |  |
| 5294 | s-fsh | iu/l | iu/l | 22329 | 16326 | 57% | name+unit+values | 0 | [3.2, 4.6, 5.9, 7.3, 9.5, 15, 29.1, 49, 71.2] | AF[0.2,8] AM[1,12] MF[0.2,8] | N[5419];A[513];L[54];H[608] |  | S -Follikkelia stimuloiva hormoni |  | Serum |  |
| 5295 | s-fsh | u/l | u/l | 15568 | 12032 | 40% | name+unit+values | 0.57 | [3.4, 4.9, 6.1, 7.3, 9.1, 13, 25, 46.9, 72.1] | AM[1.5,12.4] | N[1796];A[261];L[43];H[107] |  | S -Follikkelia stimuloiva hormoni |  | Serum |  |
| 5296 | s-fsh |  |  | 1279 | 1052 | 3% | name | 100 |  | AM[1,12] | N[84];A[53];L[201] | BELOW 53% | S -Follikkelia stimuloiva hormoni |  | Serum |  |
| 5297 | s-gh | ug/l | ug/l | 221 | 118 | 73% | name+unit+values | 1.36 | [0.12, 0.2, 0.4, 0.63, 0.96, 1.3, 1.9, 2.5, 3.3] |  |  |  |  | Kasvuhormoni | Serum |  |
| 5298 | s-kilpirauhashormonit |  |  | 1727 | 1255 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 5299 | s-lh | iu/l | iu/l | 9111 | 6481 | 47% | name+unit+values | 0 | [1.4, 2.23, 2.9, 3.65, 4.4, 5.4, 6.9, 10, 19.8] | AF[0.5,9] AM[0.6,12.1] | N[3103];A[388];L[295];H[341] |  | S -Luteinisoiva hormoni |  | Serum |  |
| 5300 | s-lh | u/l | u/l | 7843 | 5840 | 41% | name+unit+values | 1.71 | [2.1, 3.2, 4, 4.8, 5.7, 6.8, 8.3, 11.2, 20.4] | AM[1.5,9] | N[712];A[274];L[49];H[153] |  | S -Luteinisoiva hormoni |  | Serum |  |
| 5301 | s-lh |  |  | 2285 | 1717 | 12% | name+values | 68.49 | [1.9, 3, 3.9, 4.9, 6, 7.7, 9.8, 15.1, 24.1] | AM[0.6,12.1] | N[184];A[295];L[463];H[17] | BELOW 55% | S -Luteinisoiva hormoni |  | Serum |  |
| 5302 | s-luteinisoivahormoni | iu/l | iu/l | 280 | 235 | 76% | name+unit+values | 0 | [1.8, 2.5, 3.2, 3.7, 4.7, 6.3, 8.7, 13.1, 26.9] |  | A[21] |  |  |  | Serum |  |
| 5303 | s-prog | nmol/l | nmol/l | 4601 | 3131 | 91% | name+unit+values | 0 | [1.4, 8.1, 20.3, 27.7, 35, 41.3, 49.7, 61.4, 82.8] |  | N[861];A[35] |  | S -Progesteroni |  | Serum |  |
| 5304 | s-prog |  |  | 431 | 378 | 9% | name+values | 65.43 | [0.5, 1.6, 4.1, 12.9, 23.9, 29.6, 35.9, 45, 52.9] |  | N[18];A[7] | ABOVE 2%, BELOW 35% | S -Progesteroni |  | Serum |  |

