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
Here is group 126 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5487 | -eryt | e6/l | e6/l | 676 | 587 | 86% | name+unit+values | 0 | [500, 1890, 4900, 13500, 27200, 51600, 96600, 198600, 619200] |  | N[308] |  |  |  |  |  |
| 5488 | as-eryt | e6/l | e6/l | 2136 | 1197 | 82% | name+unit+values | 0 | [67, 200, 380, 600, 1000, 1530, 2690, 5000, 14000] |  | N[632];A[381] |  | As-Erytrosyytit |  | Ascitic fluid |  |
| 5489 | b-eryt | % | % | 866 | 404 | 0% | name+unit+values | 0 | [12, 13, 13, 13, 13, 13, 14, 14, 14] | AF[0,15] AM[0,14] | N[740];A[64];H[6] |  | B -Erytrosyytit |  | Blood |  |
| 5490 | b-eryt | e12/l | e12/l | 11537204 | 476727 | 99% | name+unit+values | 0.02 | [3.3, 3.7, 3.96, 4.17, 4.33, 4.5, 4.65, 4.82, 5.08] | AF[3.9,5.2] AM[4.25,5.7] MF[4,5.2] MM[4,5.3] | N[2135867];A[2720489];L[1341883];H[106809];HH[150] |  | B -Erytrosyytit |  | Blood |  |
| 5491 | b-eryt | e9/l | e9/l | 777 | 638 | 0% | name+unit+values | 0 | [3.9, 4.18, 4.34, 4.46, 4.57, 4.68, 4.82, 4.96, 5.17] |  | N[646] |  | B -Erytrosyytit |  | Blood |  |
| 5492 | b-eryt |  |  | 94422 | 42583 | 1% | name | 100 |  | AF[3.9,5.2] AM[4.25,5.7] MF[3.9,5.2] MM[4.25,5.3] | N[2646];A[21476];L[252];H[14] |  | B -Erytrosyytit |  | Blood |  |
| 5493 | b-erytrosyytit | e12/l | e12/l | 513240 | 101457 | 99% | name+unit+values | 0 | [3.31, 3.7, 4, 4.2, 4.34, 4.5, 4.66, 4.82, 5.1] | AF[3.9,5.2] AM[4.3,5.7] MF[3.9,5.2] MM[4.3,5.7] | N[91155];A[138422];L[34031];H[3421] |  |  |  | Blood |  |
| 5494 | b-erytrosyytit |  |  | 2615 | 1958 | 1% | name | 100 |  | AF[3.9,5.2] AM[4.3,5.7] | N[104] |  |  |  | Blood |  |
| 5495 | b-retik | e9/l | e9/l | 104946 | 41861 | 92% | name+unit+values | 3.02 | [37, 46.8, 54, 61, 68, 76, 86.1, 101.7, 131.4] | AF[30,108] AM[30,108] MF[28,91] MM[30,108] | N[25791];A[14877];L[1501];H[7055] |  | B -Retikulosyytit |  | Blood |  |
| 5496 | b-retik |  |  | 8888 | 4453 | 8% | name | 100 |  | AF[30,108] AM[30,108] | N[316];A[97] |  | B -Retikulosyytit |  | Blood |  |
| 5497 | b-retikulosyytit | e9/l | e9/l | 4382 | 3039 | 99% | name+unit+values | 0 | [39.5, 48, 54, 60.6, 67, 74, 83.5, 97, 126.4] | AF[30,108] AM[30,108] | N[1007];A[793];H[101] |  |  |  | Blood |  |
| 5498 | b-trom | e9/l | e9/l | 11114776 | 474121 | 99% | name+unit+values | 0.03 | [153, 186, 209, 228, 247, 267, 291, 322, 375] | AF[150,360] AM[150,360] MF[200,450] MM[200,450] | N[2660250];A[1545739];AA[135];L[327017];LL[18226];H[464858];HH[546] |  | B -Trombosyytit |  | Blood |  |
| 5499 | b-trom |  |  | 95455 | 41460 | 1% | name | 100 |  | AF[150,360] AM[150,360] MF[200,450] MM[200,450] | N[2777];A[12845];AA[19];L[240];LL[21];H[41] | BELOW <1% | B -Trombosyytit |  | Blood |  |
| 5500 | b-trombosyytit | e9/l | e9/l | 521205 | 104359 | 99% | name+unit+values | 0 | [156, 186, 208, 227, 246, 265, 288, 318, 367] | AF[150,360] AM[150,360] MF[150,360] MM[150,360] | N[107027];A[79724];L[9727];LL[191];H[12317] |  |  |  | Blood |  |
| 5501 | b-trombosyytit |  |  | 3995 | 2443 | 1% | name | 100 |  | AF[150,360] AM[150,360] | N[159];A[74] |  |  |  | Blood |  |
| 5502 | e-retik | % | % | 146132 | 54575 | 99% | name+unit+values | 0.05 | [0.9, 1.1, 1.3, 1.5, 1.7, 1.9, 2.2, 2.6, 3.6] | AF[0.7,2.3] AM[0.7,2.3] MF[0.7,2.2] MM[0.7,2.2] | N[23731];A[31441];L[1282];LL[17];H[13613];HH[17] |  | E -Retikulosyytit |  | Erythrocyte |  |
| 5503 | e-retik |  |  | 1757 | 1111 | 1% | name | 100 |  | AF[0.6,2] AM[0.6,2] MF[0.7,2.2] MM[0.7,2.8] | N[196];A[266] | BELOW 8% | E -Retikulosyytit |  | Erythrocyte |  |
| 5504 | e-retikulosyytit | % | % | 4959 | 2485 | 91% | name+unit+values | 0 | [1, 1.2, 1.3, 1.5, 1.6, 1.8, 2, 2.4, 3.1] | AF[0.6,2] AM[0.6,2] MM[0.6,2] | N[458];A[675];L[42];H[723] |  |  |  | Erythrocyte |  |
| 5505 | eryt | e6/l | e6/l | 10128 | 5945 | 91% | name+unit+values | 0 | [3.7, 6, 7.8, 9.7, 11.7, 13.8, 17, 23.5, 43.4] | AF[0,20] AM[0,20] | A[339];H[2089];HH[41] |  |  | Erytrosyytit |  |  |
| 5506 | eryt |  |  | 1025 | 807 | 9% | name | 99.32 |  | AF[0,20] AM[0,20] | A[90];H[610];HH[38] | POS <1%, NEG 1%, ABOVE 72% |  | Erytrosyytit |  |  |
| 5507 | erytrosyytit | e12/l | e12/l | 16915 | 4702 | 65% | name+unit+values | 0 | [3.5, 3.9, 4.1, 4.3, 4.4, 4.6, 4.7, 4.9, 5.1] | AF[3.9,5.2] | N[3286];A[4695] |  |  |  |  |  |
| 5508 | erytrosyytit | e6/l | e6/l | 8641 | 4955 | 33% | name+unit+values | 0.06 | [1.6, 2.4, 3.5, 4.8, 6.6, 9.8, 15.5, 30.4, 111.1] | AF[0,18] AM[0,18] MF[0,18] MM[0,18] | N[6288];A[1207];H[941] |  |  |  |  |  |
| 5509 | erytrosyytit |  |  | 568 | 493 | 2% | name | 89.61 |  | AF[3.9,5.2] AM[4.3,5.7] | N[95] | POS 19%, NEG 14%, ABOVE 7% |  |  |  |  |
| 5510 | erytrosyytit(kval) | estimate | estimate | 2448 | 1638 | 84% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[1364] |  |  |  |  |  |
| 5511 | l-metamyelosyytit | % | % | 7211 | 2453 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 3] | AF[,0] AM[,0] | N[2145];A[3437];H[48] |  |  |  | Leukocyte |  |
| 5512 | l-metamyelosyytti | % | % | 1376 | 359 | 8% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 5] | AF[0,0] | A[691] |  |  |  | Leukocyte |  |
| 5513 | l-metamyelosyytti |  |  | 16799 | 4691 | 92% | name | 100 |  | AF[0,0] AM[0,0] |  |  |  |  | Leukocyte |  |
| 5514 | l-myelosyytit | % | % | 7228 | 2462 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 3] | AF[,0] AM[,0] | N[2039];A[3629];H[49] |  |  |  | Leukocyte |  |
| 5515 | l-myelosyytti | % | % | 1375 | 359 | 8% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 4] | AF[0,0] | A[623] |  |  |  | Leukocyte |  |
| 5516 | l-myelosyytti |  |  | 16800 | 4692 | 92% | name | 100 |  | AF[0,0] AM[0,0] |  |  |  |  | Leukocyte |  |
| 5517 | l-promyelosyytit | % | % | 6845 | 2264 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,0] AM[,0] | N[3983];A[897] |  |  |  | Leukocyte |  |
| 5518 | l-promyelosyytti | % | % | 1375 | 361 | 8% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 1] | AF[0,0] | A[280] |  |  |  | Leukocyte |  |
| 5519 | l-promyelosyytti |  |  | 16796 | 4690 | 92% | name | 100 |  | AF[0,0] AM[0,0] MM[0,0] |  |  |  |  | Leukocyte |  |
| 5520 | li-eryt | e6/l | e6/l | 15593 | 10512 | 97% | name+unit+values | 0.12 | [0, 0, 1, 2, 4, 12, 47, 230, 2145] | AF[0,0] AM[0,0] MF[0,1] MM[0,0] | N[1460];A[7387];H[2924] |  | Li-Erytrosyytit |  | Cerebrospinal fluid |  |
| 5521 | li-eryt |  |  | 549 | 477 | 3% | name+values | 73.04 | [0, 0, 0, 0, 2, 6, 15, 74, 530] | AF[0,1] AM[0,1] | A[156];H[46] | BELOW 5% | Li-Erytrosyytit |  | Cerebrospinal fluid |  |
| 5522 | metamyelosyytit | % | % | 2032 | 773 | 7% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 3] | AF[0,0] AM[0,0] | N[1036];A[96];H[860] |  |  |  |  |  |
| 5523 | metamyelosyytit |  |  | 25523 | 8750 | 93% | name | 100 |  | AF[0,0] AM[0,0] | N[564] |  |  |  |  |  |
| 5524 | myelosyytit | % | % | 2043 | 778 | 7% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 3] | AF[0,0] AM[0,0] | N[880];A[118];H[1006] |  |  |  |  |  |
| 5525 | myelosyytit |  |  | 25783 | 8864 | 93% | name | 100 |  | AF[0,0] AM[0,0] | N[564] |  |  |  |  |  |
| 5526 | pf-eryt | e6/l | e6/l | 5833 | 4050 | 85% | name+unit+values | 0 | [300, 750, 1470, 2700, 5000, 8970, 16200, 36800, 109000] |  | N[2314];A[121] |  | Pf-Erytrosyytit |  | Pleural fluid |  |
| 5527 | pf-eryt |  |  | 1029 | 855 | 15% | name+values | 87.17 | [400, 700, 1188, 2000, 2800, 4600, 11700, 20600, 53300] |  | N[44] | POS 9%, NEG 12%, BELOW 49% | Pf-Erytrosyytit |  | Pleural fluid |  |
| 5528 | promyelosyytit | % | % | 2037 | 778 | 7% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[0,0] AM[0,0] | N[1617];A[32];H[349] |  |  |  |  |  |
| 5529 | promyelosyytit |  |  | 25781 | 8875 | 93% | name | 100 |  | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[564] |  |  |  |  |  |
| 5530 | retikulosyytit | e9/l | e9/l | 1191 | 639 | 94% | name+unit+values | 0 | [39, 47, 55, 61, 68, 75, 84, 98, 120] | AF[30,108] AM[30,108] | N[80];A[126];L[18];H[79] |  |  |  |  |  |
| 5531 | sy-eryt | e6/l | e6/l | 3691 | 2729 | 60% | name+unit+values | 0 | [37, 106, 340, 814, 2100, 5600, 12000, 30000, 86500] | AF[0,2] AM[0,2] | N[71];A[1056];H[396];HH[228] |  | Sy-Erytrosyytit |  | Synovial fluid |  |
| 5532 | sy-eryt |  |  | 2452 | 1848 | 40% | name+values | 87.81 | [55, 180, 490, 1310, 2090, 4000, 8620, 20400, 66000] | AF[0,0] | N[153];A[37];H[58];HH[70] | POS 6%, NEG 17%, ABOVE <1%, BELOW 48% | Sy-Erytrosyytit |  | Synovial fluid |  |
| 5533 | trombosyytit | e9/l | e9/l | 16886 | 4694 | 99% | name+unit+values | 0 | [167, 194, 215, 234, 252, 270, 292, 320, 364] | AF[150,360] | N[3687];A[2795] |  |  |  |  |  |
| 5534 | trombosyytit/pvk | e9/l | e9/l | 7289 | 3096 | 100% | name+unit+values | 0 | [195, 218, 235, 249, 264, 279, 295, 317, 350] | AF[150,360] AM[150,360] | N[6570];A[719] |  |  |  |  |  |
| 5535 | u-eryt | e6/l | e6/l | 457553 | 135616 | 95% | name+unit+values | 0.07 | [1.3, 3, 5, 7, 9.5, 13, 20, 36, 120] | AF[0,15] AM[0,15] MF[0,18] MM[0,10] | N[100205];A[74783];H[73843] | POS <1% | U -Erytrosyytit |  | Urine |  |
| 5536 | u-eryt | form | form | 1195 | 543 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 5] | AF[0,2] AM[0,2] | N[998] |  | U -Erytrosyytit |  | Urine |  |
| 5537 | u-eryt | u/field | u/field | 3775 | 2014 | 1% | name+unit+values | 0.74 | [0, 0, 0, 0, 1, 1, 2, 3, 5] | AF[0,2] AM[0,2] | N[1291];A[102];H[19] |  | U -Erytrosyytit |  | Urine |  |
| 5538 | u-eryt |  |  | 19189 | 12395 | 4% | name | 100 |  | AF[0,10] AM[0,10] MF[0,18] MM[0,10] | N[2528];A[4108];H[3595] | POS 4%, NEG 11%, ABOVE 42%, BELOW <1% | U -Erytrosyytit |  | Urine |  |
| 5539 | u-eryt-o | estimate | estimate | 112171 | 40237 | 24% | name+unit+values | 5.39 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[5959] |  | U -Erytrosyytit (kval) |  | Urine | Qualitative test (also semi-quantitative) |
| 5540 | u-eryt-o | form | form | 706 | 477 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 2] | AM[0,0] | N[647] |  | U -Erytrosyytit (kval) |  | Urine | Qualitative test (also semi-quantitative) |
| 5541 | u-eryt-o |  |  | 352839 | 123314 | 76% | name+values | 69.24 | [0, 0, 0, 1, 1, 1, 2, 2, 3] |  | N[36461];A[47727] | POS 33%, NEG 52% | U -Erytrosyytit (kval) |  | Urine | Qualitative test (also semi-quantitative) |
| 5542 | u-erytrosyytit | e6/l | e6/l | 47284 | 21865 | 94% | name+unit+values | 0.01 | [1.6, 3, 4.3, 6.2, 8.6, 11.5, 16.2, 27.8, 77.7] | AF[0,20] AM[0,18] MF[0,18] MM[0,18] | N[6057];A[7759];H[4351] |  |  |  | Urine |  |
| 5543 | u-erytrosyytit |  |  | 2881 | 1947 | 6% | name+values | 86.19 | [0, 0, 0, 1, 3, 5, 11, 27, 79] | AF[0,20] AM[0,20] | N[257];A[470];H[1426] | POS <1%, NEG 1%, ABOVE 62% |  |  | Urine |  |
| 5544 | u-erytrosyytit(kval) | estimate | estimate | 13311 | 7239 | 21% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[125] |  |  |  | Urine |  |
| 5545 | u-erytrosyytit(kval) |  |  | 48718 | 19336 | 79% | name+values | 89.86 | [1, 1, 1, 1, 1, 2, 2, 3, 3] |  | N[9275];A[947] | POS 38%, NEG 61% |  |  | Urine |  |
| 5546 | u-erytrosyytit,kval |  |  | 1479 | 771 | 100% | name | 100 |  |  | A[579] | POS 40%, NEG 60% |  |  | Urine |  |

