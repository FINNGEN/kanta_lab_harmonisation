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

   If the evidence does not clearly say the code orders a bundle, write an ordinary single-test name. A panel name on a single reported result is as wrong as the reverse.
8. **Name the plainest test the code supports.** Do not add a qualifier the code does not state: no method, no `--trough` / `--post dose` challenge (the `f` prefix and a time point in the code do state one, rule 4), no narrowing of `Serum or Plasma` to `Capillary blood` or `Platelet poor plasma` unless the code says so. LOINC has both a plain and a qualified concept for most tests, and a qualifier you invented aims the search at the wrong one.

There are exceptions to the template — some names put a body site first (`Left ventricular Ejection fraction by US.2D`), some append a challenge after a double dash (`Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose`) — but if you follow the template above you will be right for the overwhelming majority of laboratory tests, which is what this data is.

# Output

Return one entry per input row, with `row_id` echoed exactly, and:

- `loinc_name_guess` — the Long Common Name you believe this code maps to, spelled as LOINC would, **including a panel name when the code orders a bundle**. Empty **only** when the code text carries no usable hint at all. A row with no unit and no values still gets a name: the missing quantity is the next step's problem, not a reason to stay silent.

Return an entry for EVERY row of the table, including rows you can say almost nothing about.

Additionally, return a short `reflection` (a few sentences to a short paragraph, markdown) covering: ideas to improve this process, gotchas and ambiguities you hit in THIS group, systematic problems in the data, and anything that would have helped you decide. Be concrete and specific to the rows you just saw; do not repeat these instructions back.

[Prompt]
Here is group 1036 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1574 | -ctgcnho(nro:1738) |  |  | 159 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1575 | -siitt. | e6/ml | e6/ml | 3162 | 1458 | 95% | name+unit+values | 0 | [1.8, 6.2, 15, 23, 31, 40, 51, 68, 96] | AM[15,] MM[15,] | N[1331];A[330];L[610] |  |  |  |  |  |
| 1576 | -siitt. |  |  | 184 | 115 | 5% | name | 100 |  | AM[15,] | N[21];A[115];L[24] | BELOW 76% |  |  |  |  |
| 1577 | -tbpvr |  |  | 395 | 161 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1578 | -tbvivr |  |  | 131 | 86 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1579 | -th/to(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] | NEG 94% |  |  |  |  |
| 1580 | -trfe-sa | % | % | 262 | 147 | 100% | name+unit+values | 0 | [7, 11, 14, 17, 19, 22, 27, 32, 41] | AF[15,50] AM[15,50] | N[32];A[93] |  |  |  |  |  |
| 1581 | b-trom-s | e9/l | e9/l | 587 | 233 | 83% | name+unit+values | 0 | [23, 47, 63, 77, 96, 123, 153, 204, 256] |  | A[29] |  |  |  | Blood | Stimulation, stimulated |
| 1582 | b-trom-s |  |  | 121 | 61 | 17% | name | 92.56 |  |  | N[10] |  |  |  | Blood | Stimulation, stimulated |
| 1583 | b-tromto |  |  | 140 | 125 | 96% | name | 100 |  |  |  |  |  |  | Blood |  |
| 1584 | b-trveasa | au | au | 340 | 277 | 98% | name+unit+values | 0 | [374, 383, 394, 419, 452, 477, 500, 526, 567] |  | N[130];A[36];H[17] |  |  |  | Blood |  |
| 1585 | cb-ttinrvt |  |  | 105 | 39 | 100% | name | 1.9 |  |  | A[59] |  |  |  | Capillary blood |  |
| 1586 | fl-tric |  |  | 329 | 105 | 100% | name | 100 |  |  |  | NEG 8% |  |  | Vaginal discharge |  |
| 1587 | fl-tric-na |  |  | 273 | 197 | 100% | name | 100 |  |  | A[22] | NEG 90% |  |  | Vaginal discharge | Native preparation |
| 1588 | fp-trfe-sa | % | % | 1262 | 658 | 84% | name+unit+values | 0 | [11, 14, 17, 20, 22, 25, 28, 32, 38] | AF[17,50] AM[17,50] | A[396] |  |  |  | Fasting plasma |  |
| 1589 | fp-trfe-sa |  |  | 234 | 97 | 16% | name+values | 51.28 | [5, 8, 11, 12, 13, 15, 17, 21, 40] |  | A[88] |  |  |  | Fasting plasma |  |
| 1590 | fp-tth |  |  | 164 | 124 | 100% | name | 100 |  |  |  |  |  |  | Fasting plasma |  |
| 1591 | l-promye | % | % | 331 | 147 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Leukocyte |  |
| 1592 | ly-tbspota | spot/e6lymfos | spot/e6lymfos | 701 | 660 | 58% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 3, 10] |  | N[260];A[17];H[18] |  |  |  | Lymphocyte |  |
| 1593 | ly-tbspota |  |  | 401 | 363 | 33% | name | 95.51 |  | AF[,25] AM[,25] | N[221] | BELOW 2% |  |  | Lymphocyte |  |
| 1594 | ly-tbspotb | spot/e6lymfos | spot/e6lymfos | 701 | 660 | 60% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 2, 3, 16] |  | N[252];A[28];H[26] |  |  |  | Lymphocyte |  |
| 1595 | ly-tbspotb |  |  | 361 | 325 | 31% | name | 95.01 |  | AF[,25] AM[,25] | N[219];H[8] | BELOW 2% |  |  | Lymphocyte |  |
| 1596 | ly-tbspppd | spot/e6lymfos | spot/e6lymfos | 453 | 427 | 39% | name+unit+values | 0 | [0, 9, 23, 36, 66, 107, 161, 270, 531] |  | N[273] |  |  |  | Lymphocyte |  |
| 1597 | ly-tbspppd |  |  | 607 | 558 | 52% | name+values | 57 | [0, 9, 19, 32, 59, 96, 132, 198, 330] |  | N[145];H[83] |  |  |  | Lymphocyte |  |
| 1598 | p-tffesat | % | % | 2969 | 1611 | 94% | name+unit+values | 0 | [9, 13, 16, 19, 22, 25, 29, 33, 40] | AF[12,61] AM[14,59] | A[216];L[395];H[41] |  |  |  | Plasma |  |
| 1599 | p-tffesat |  |  | 176 | 113 | 6% | name | 75 |  |  |  |  |  |  | Plasma |  |
| 1600 | p-tni. | ug/l | ug/l | 155 | 125 | 82% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.01, 0.02, 0.06] |  | A[12] |  |  |  | Plasma |  |
| 1601 | p-tnih | ng/l | ng/l | 1972 | 1012 | 82% | name+unit+values | 0 | [4, 6, 8, 11, 16, 28, 54, 162, 1644] | AM[,57] | A[621] |  |  |  | Plasma |  |
| 1602 | p-tnih |  |  | 440 | 344 | 18% | name | 100 |  | AM[,57] |  | BELOW 98% |  |  | Plasma |  |
| 1603 | p-tnl | ng/l | ng/l | 124 | 100 | 37% | name+unit+values | 0 | [3, 4, 5, 7, 10, 13, 29, 80, 247] |  | A[34] |  |  |  | Plasma |  |
| 1604 | p-tnl | ug/l | ug/l | 179 | 105 | 53% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.01, 0.01, 0.02, 0.05] | AF[,0.04] AM[,0.04] | N[158];H[21] |  |  |  | Plasma |  |
| 1605 | p-troptkon |  |  | 282 | 172 | 95% | name | 100 |  |  | A[206] | BELOW 26% |  |  | Plasma |  |
| 1606 | p-tt-inrp |  |  | 182 | 33 | 92% | name | 0.55 |  |  | N[158] |  |  |  | Plasma |  |
| 1607 | p-tt-inrqc | inr | inr | 767 | 157 | 71% | name+unit+values | 0 | [1.9, 2, 2.2, 2.4, 2.5, 2.6, 2.8, 3.1, 3.5] | AF[0.9,1.2] AM[0.9,1.2] | A[759] |  |  |  | Plasma |  |
| 1608 | p-tt-inrqc |  |  | 311 | 103 | 29% | name+values | 18.01 | [1.9, 2.1, 2.3, 2.4, 2.5, 2.7, 2.8, 3, 3.4] | AF[0.9,1.2] AM[0.9,1.2] | A[176];H[80] |  |  |  | Plasma |  |
| 1609 | p-tt. | % | % | 5633 | 4961 | 94% | name+unit+values | 0 | [64, 79, 87, 93, 100, 106, 112, 120, 131] | AF[70,130] AM[70,130] MF[70,130] MM[70,130] | N[1700];A[700];L[315];H[287] |  |  |  | Plasma |  |
| 1610 | p-tt. |  |  | 332 | 317 | 6% | name+values | 31.93 | [52, 80, 90, 99, 106, 114, 121, 130, 140] | AF[70,130] AM[70,130] | N[22];A[56];L[27];H[38] | ABOVE 11% |  |  | Plasma |  |
| 1611 | p-ttinrsp | inr | inr | 478 | 443 | 83% | name+unit+values | 0.21 | [0.9, 0.9, 0.9, 1, 1, 1, 1, 1.1, 1.1] |  |  |  |  |  | Plasma |  |
| 1612 | p.-trombai | s | s | 5497 | 4867 | 95% | name+unit+values | 0 | [17, 18, 19, 19, 20, 20, 21, 22, 23] | AF[17,25] AM[17,25] MF[17,25] MM[17,25] | N[1893];A[472];L[136];H[175] |  |  |  |  |  |
| 1613 | p.-trombai |  |  | 302 | 284 | 5% | name+values | 34.44 | [16, 17, 17, 18, 18, 19, 20, 20, 21] | AF[17,25] AM[17,25] | N[16];A[30];L[27];H[19] | ABOVE 10% |  |  |  |  |
| 1614 | pt-imutieg |  |  | 198 | 133 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 1615 | pt-ttr |  |  | 114 | 49 | 100% | name | 14.04 |  |  |  |  |  |  | Patient |  |
| 1616 | s-timospe | u/ml | u/ml | 739 | 706 | 73% | name+unit+values | 6.36 | [0.02, 0.1, 0.27, 0.6, 1.32, 2.72, 5.11, 9.11, 21.8] |  | A[349] |  |  |  | Serum |  |
| 1617 | s-timospe |  |  | 273 | 250 | 27% | name+values | 73.99 | [0.12, 0.25, 0.4, 0.89, 1.97, 3.68, 5.18, 8.76, 18.5] |  | A[17] | BELOW 67% |  |  | Serum |  |
| 1618 | s-trypt | ug/l | ug/l | 3752 | 2416 | 91% | name+unit+values | 0.08 | [2.7, 3.5, 4.2, 4.9, 5.9, 7.6, 12, 18.5, 44.4] | AF[,13.5] AM[,13.5] MF[,13.5] MM[,13.5] | N[675];A[718];H[328] |  |  |  | Serum |  |
| 1619 | s-trypt |  |  | 369 | 327 | 9% | name+values | 18.7 | [2.9, 3.4, 4, 4.6, 5.2, 6.1, 7.2, 9.7, 16.4] | AF[,13.5] AM[,13.5] | A[48] | BELOW 7% |  |  | Serum |  |
| 1620 | tb1 | iu/ml | iu/ml | 124 | 109 | 2% | name+unit+values | 0 | [0.42, 0.5, 0.59, 0.7, 0.89, 1.31, 2.15, 3.21, 5.09] | AF[,0.35] AM[,0.35] | A[124] |  |  |  |  |  |
| 1621 | tb1 |  |  | 5855 | 5165 | 98% | name+values | 98.26 | [0.43, 0.61, 0.77, 0.84, 1.37, 1.93, 2.81, 3.85, 6.35] | AF[,0.35] AM[,0.35] | A[104] | BELOW 80% |  |  |  |  |
| 1622 | tb2 | iu/ml | iu/ml | 136 | 118 | 2% | name+unit+values | 2.21 | [0.43, 0.49, 0.58, 0.68, 0.83, 1.16, 2.01, 3.36, 5.4] | AF[,0.35] AM[,0.35] |  |  |  |  |  |  |
| 1623 | tb2 |  |  | 5800 | 5126 | 98% | name+values | 98.09 | [0.4, 0.47, 0.59, 0.84, 1.11, 1.74, 2.68, 3.62, 5.12] | AF[,0.35] AM[,0.35] | A[113] | BELOW 81% |  |  |  |  |
| 1624 | tbvrvi |  |  | 174 | 135 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1625 | th/to |  |  | 466 | 436 | 100% | name | 100 |  |  |  | POS 3%, NEG 93% |  |  |  |  |
| 1626 | timotei | u/ml | u/ml | 221 | 213 | 28% | name+unit+values | 0 | [0.46, 0.78, 1.2, 2.2, 3.3, 4.7, 7.5, 12, 30] |  | A[212] |  |  |  |  |  |
| 1627 | timotei |  |  | 541 | 521 | 67% | name+values | 61.74 | [0.46, 0.72, 1.1, 1.8, 3.2, 5.3, 8, 15, 30] | AF[,0.35] AM[,0.35] | N[12];A[204] | ABOVE 2%, BELOW 60% |  |  |  |  |
| 1628 | tir |  |  | 168 | 50 | 100% | name | 0.6 |  |  |  |  |  |  |  |  |
| 1629 | tml |  |  | 325 | 71 | 100% | name | 100 |  |  |  | POS 22%, NEG 78% |  |  |  |  |
| 1630 | toimitusdg |  |  | 194 | 185 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1631 | trhicl-na |  |  | 202 | 147 | 100% | name | 100 |  |  |  |  |  |  |  | Native preparation |
| 1632 | trich.nat. |  |  | 286 | 139 | 100% | name | 100 |  |  | N[286] |  |  |  |  |  |
| 1633 | trik-od |  |  | 384 | 178 | 100% | name | 79.17 |  |  | N[384] | NEG 76% |  |  |  |  |
| 1634 | trim |  |  | 179 | 104 | 100% | name | 100 |  |  | A[17] |  |  |  |  |  |
| 1635 | trimetop |  |  | 109 | 66 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1636 | trop-t |  |  | 393 | 264 | 88% | name | 100 |  | AF[0,40] AM[0,40] | N[372] | NEG 5%, BELOW 93% |  |  |  |  |
| 1637 | tropo |  |  | 243 | 210 | 100% | name | 100 |  |  |  | POS 3%, NEG 93% |  |  |  |  |
| 1638 | tu-kromos |  |  | 126 | 115 | 100% | name | 100 |  |  |  |  |  | Kromosomitutkimus |  |  |
| 1639 | työteli1 |  |  | 126 | 126 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1640 | työteli5 |  |  | 119 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1641 | työtepe |  |  | 428 | 421 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1642 | u-tml |  |  | 145 | 12 | 100% | name | 100 |  |  |  |  |  |  | Urine |  |
| 1643 | u-tryp2-o |  |  | 148 | 88 | 100% | name | 100 |  |  | N[12] | NEG 76% |  |  | Urine | Qualitative test (also semi-quantitative) |

