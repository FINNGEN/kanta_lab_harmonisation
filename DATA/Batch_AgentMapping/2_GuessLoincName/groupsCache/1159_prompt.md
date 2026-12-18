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
Here is group 1159 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6939 | -mrsrivi |  |  | 262 | 98 | 100% | name | 100 |  |  |  | NEG 54% |  |  |  |  |
| 6940 | -sulfa-trimetopriimi |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 6941 | -trimethopriimi |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 6942 | ab-hbo2 | % | % | 323634 | 30441 | 100% | name+unit+values | 0 | [90.7, 93, 94, 95, 95.5, 96, 97, 97, 98] | AF[94,98] AM[94,98] MF[94,98] MM[94,98] | N[163379];A[6366];L[78133];H[25017] |  | aB-Oksihemoglobiini |  | Arterial blood |  |
| 6943 | ab-hbo2 |  |  | 331 | 276 | 0% | name | 94.56 |  | AF[94,98] | N[83] |  | aB-Oksihemoglobiini |  | Arterial blood |  |
| 6944 | ab-hiilimonoksidihemoglobiini | % | % | 301 | 151 | 96% | name+unit+values | 0 | [0.3, 0.6, 0.8, 1, 1.2, 1.4, 1.6, 1.9, 2.3] |  |  |  |  |  | Arterial blood |  |
| 6945 | ab-methemoglobiini | % | % | 5709 | 2666 | 97% | name+unit+values | 0 | [0.2, 0.4, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1] | AF[0,1] AM[0,1] | N[2886];A[250];H[14] |  |  |  | Arterial blood |  |
| 6946 | ab-methemoglobiini |  |  | 177 | 139 | 3% | name | 62.15 |  | AF[0,1] AM[0,1] | N[6];A[93] | BELOW 47% |  |  | Arterial blood |  |
| 6947 | alfa-1-fetoproteiini | u/ml | u/ml | 111 | 41 | 83% | name+unit | 0 |  |  | A[43] |  |  |  |  |  |
| 6948 | alfa-1-fetoproteiini,seerumista | u/ml | u/ml | 126 | 65 | 73% | name+unit+values | 0 | [2.2, 2.6, 3, 3.4, 4.4, 5.4, 14, 63.3, 2074] |  | A[46] |  |  |  |  |  |
| 6949 | b-6-metyyli-merkaptopuriini | pmol/02ml | pmol/02ml | 202 | 131 | 72% | name+unit+values | 0 | [85, 173, 268, 482, 941, 1240, 2010, 3750, 6140] |  |  |  |  |  | Blood |  |
| 6950 | b-asyykar |  |  | 103 | 69 | 100% | name | 100 |  |  | N[16] |  | B -Asyylikarnitiini |  | Blood |  |
| 6951 | b-atrytyd |  |  | 299 | 292 | 98% | name | 100 |  |  | N[48] |  | B -Alfa-1-antitrypsiinin genotyypitys, DNA-tutkimus |  | Blood |  |
| 6952 | b-hb-o |  |  | 230 | 159 | 86% | name+values | 2.17 | [95, 106, 114, 121, 127, 131, 137, 143, 149] |  |  |  |  | Hemoglobiini (kval); Veri mahanesteestä (kval) | Blood | Qualitative test (also semi-quantitative) |
| 6953 | b-hemoglopiini | g/l | g/l | 466 | 131 | 100% | name+unit+values | 0 | [108, 118, 128, 134, 138, 142, 145, 149, 153] |  | N[103];A[96] |  |  |  | Blood |  |
| 6954 | b-trmulti |  |  | 396 | 104 | 100% | name | 100 |  |  | N[301] |  |  |  | Blood |  |
| 6955 | b3-vitamiini(niasiini) | umol/l | umol/l | 103 | 87 | 100% | name+unit+values | 0 | [0.06, 0.07, 0.08, 0.1, 0.1, 0.12, 0.14, 0.17, 0.21] |  | N[92];A[11] |  |  |  |  |  |
| 6956 | cb-hemoglobiini | g/l | g/l | 191 | 150 | 74% | name+unit+values | 0 | [117, 122, 130, 134, 137, 141, 143, 150, 156] |  |  |  |  |  | Capillary blood |  |
| 6957 | docratessytostaattirutiinit1 |  |  | 231 | 61 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 6958 | du-metnef | umol | umol | 933 | 844 | 50% | name+unit+values | 0.43 | [0.3, 0.4, 0.4, 0.5, 0.6, 0.6, 0.7, 0.8, 1] | AF[0.1,1.4] AM[0.1,1.4] | N[120];A[28] |  | dU-Metanefriini |  | 24-hour urine |  |
| 6959 | du-metnef | umol/24h | umol/24h | 463 | 427 | 25% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.58, 0.6, 0.7, 0.8, 0.9, 1.2] |  | N[25] |  | dU-Metanefriini |  | 24-hour urine |  |
| 6960 | du-metnef |  |  | 486 | 445 | 26% | name+values | 30.86 | [0.3, 0.3, 0.4, 0.42, 0.5, 0.6, 0.6, 0.7, 0.9] | AF[0,1.4] AM[0,1.7] | N[30] | BELOW 5% | dU-Metanefriini |  | 24-hour urine |  |
| 6961 | du-normet | umol | umol | 948 | 841 | 50% | name+unit+values | 0.21 | [0.9, 1.1, 1.3, 1.5, 1.7, 1.9, 2.2, 2.6, 3.3] | AF[0.5,4.2] AM[0.5,4.2] | N[102];A[55] |  | dU-Normetanefriini |  | 24-hour urine |  |
| 6962 | du-normet | umol/24h | umol/24h | 466 | 427 | 24% | name+unit+values | 0 | [0.9, 1.1, 1.2, 1.4, 1.5, 1.7, 2, 2.3, 2.8] |  | N[24];A[57] |  | dU-Normetanefriini |  | 24-hour urine |  |
| 6963 | du-normet |  |  | 470 | 433 | 25% | name+values | 25.96 | [0.8, 1, 1.2, 1.3, 1.5, 1.7, 1.8, 2.1, 2.6] | AF[0,4] AM[0,4] | N[26];A[10] |  | dU-Normetanefriini |  | 24-hour urine |  |
| 6964 | f-antitry | ug/g | ug/g | 568 | 309 | 80% | name+unit+values | 0.88 | [43, 70, 100, 120, 150, 180, 220, 290, 440] | AF[,268] | N[226];A[95];H[27] |  | F -Alfa-1-antitrypsiini |  | Feces |  |
| 6965 | f-antitry |  |  | 142 | 86 | 20% | name | 100 |  |  | N[26];A[54];H[17] | ABOVE 50%, BELOW 36% | F -Alfa-1-antitrypsiini |  | Feces |  |
| 6966 | fl-trhi-vi |  |  | 264 | 150 | 100% | name | 100 |  |  |  | NEG 59% |  |  | Vaginal discharge | Culture |
| 6967 | fs-bkarot | umol/l | umol/l | 318 | 259 | 94% | name+unit+values | 0 | [0.24, 0.45, 0.59, 0.76, 0.87, 1.06, 1.29, 1.6, 2.2] |  | N[318] |  | fS-Beetakaroteeni |  | Fasting serum |  |
| 6968 | li-beeta-amyloidi40proteiini |  |  | 111 | 110 | 86% | name+values | 2.7 | [3600, 4960, 5980, 6830, 7930, 8430, 9620, 11700, 13100] |  | N[25] |  |  |  | Cerebrospinal fluid |  |
| 6969 | metanefriini | nmol/l | nmol/l | 295 | 261 | 71% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[0,0.5] AM[0,0.5] | N[234] |  |  |  |  |  |
| 6970 | metanefriini |  |  | 119 | 105 | 29% | name | 100 |  |  | N[48] |  |  |  |  |  |
| 6971 | metanefriinijanormetanefriini,seerumi |  |  | 198 | 176 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 6972 | methemoglobiini,veri | % | % | 8243 | 4095 | 95% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.2] | AF[,2] AM[,2] MF[,2] MM[,2] | N[298];A[89] |  |  |  |  |  |
| 6973 | methemoglobiini,veri |  |  | 444 | 373 | 5% | name | 92.12 |  | AF[,2] AM[,2] |  |  |  |  |  |  |
| 6974 | p-haptoglobiini | g/l | g/l | 3202 | 2485 | 87% | name+unit+values | 0 | [0.5, 0.8, 1, 1.2, 1.4, 1.65, 1.9, 2.3, 2.9] | AF[0.3,2] AM[0.3,2] | N[1449];A[893];L[7];H[91] |  |  |  | Plasma |  |
| 6975 | p-haptoglobiini |  |  | 480 | 295 | 13% | name+values | 79.58 | [0.47, 0.8, 1.05, 1.3, 1.5, 1.7, 1.9, 2.2, 2.5] | AF[0.3,2] AM[0.3,2] | N[72];A[378] | BELOW 72% |  |  | Plasma |  |
| 6976 | poliklinikkatroponiinit |  |  | 392 | 262 | 100% | name | 88.27 |  |  |  | BELOW 88% |  |  |  |  |
| 6977 | s-alfa-1-fetoproteiini | u/ml | u/ml | 718 | 370 | 76% | name+unit+values | 0 | [1.8, 2.3, 2.7, 3, 3.7, 4.6, 5.7, 7.7, 29.7] | AM[0,7] | N[19];A[164];H[15] |  |  |  | Serum |  |
| 6978 | s-alfa-1-fetoproteiini |  |  | 231 | 128 | 24% | name | 100 |  |  | N[8] | BELOW 74% |  |  | Serum |  |
| 6979 | s-amitrip | nmol/l | nmol/l | 133 | 95 | 60% | name+unit+values | 0 | [47, 65, 76, 108, 133, 173, 220, 292, 497] |  | N[21] |  | S -Amitriptyliini |  | Serum |  |
| 6980 | s-ast | iu/ml | iu/ml | 2545 | 2308 | 45% | name+unit+values | 0 | [53, 67.2, 79, 94, 113, 141, 179, 244, 415] | AF[,200] AM[,300] | N[576];A[239];H[252];HH[11] |  | S -Antistreptolysiini |  | Serum |  |
| 6981 | s-ast | u/ml | u/ml | 438 | 394 | 8% | name+unit+values | 3.88 | [31, 41, 53, 71, 94, 136, 200, 409, 904] | AF[0,199] AM[0,199] | N[40];A[76];H[50] |  | S -Antistreptolysiini |  | Serum |  |
| 6982 | s-ast |  |  | 2725 | 2536 | 48% | name+values | 94.09 | [62, 73, 91, 106, 143, 200, 237, 400, 721] | AF[,300] AM[,300] MF[,200] MM[,300] | N[645];A[29];H[19] | BELOW 91% | S -Antistreptolysiini |  | Serum |  |
| 6983 | s-asta | iu/ml | iu/ml | 256 | 227 | 10% | name+unit+values | 16.41 | [2, 2, 2, 2, 3, 4, 4, 6, 8] | AF[,2] AM[,2] | N[18];A[94];H[24] |  | S -Antistafylolysiini |  | Serum |  |
| 6984 | s-asta |  |  | 2348 | 2117 | 90% | name | 99.36 |  | AF[,2] AM[,2] | N[642];A[18];H[11] | POS <1%, NEG 11%, ABOVE <1%, BELOW 83% | S -Antistafylolysiini |  | Serum |  |
| 6985 | s-b12-vitamiini,transkobalamiiniii:eensit. |  |  | 194 | 175 | 67% | name | 100 |  | AF[50,] AM[50,] | N[184] | ABOVE 95% |  |  | Serum |  |
| 6986 | s-b2miglo | mg/l | mg/l | 6171 | 3523 | 94% | name+unit+values | 0.02 | [1.6, 1.8, 2.1, 2.3, 2.6, 3, 3.5, 4.4, 6.5] | AF[0.8,2.2] AM[0.8,2.2] | N[528];A[2617];H[1005] |  | S -Beeta-2-mikroglobuliini |  | Serum |  |
| 6987 | s-b2miglo |  |  | 425 | 264 | 6% | name+values | 48 | [1.5, 1.8, 2, 2.1, 2.3, 2.8, 3.1, 4.1, 6] | AF[0.8,2.2] AM[0.8,2.2] | A[165];H[17] |  | S -Beeta-2-mikroglobuliini |  | Serum |  |
| 6988 | s-beeta-2-mikroglobuliini | mg/l | mg/l | 132 | 120 | 100% | name+unit+values | 0 | [1.7, 2, 2.2, 2.4, 2.6, 3, 3.5, 4.2, 6.7] |  | A[71] |  |  |  | Serum |  |
| 6989 | s-etane | mg/l | mg/l | 274 | 210 | 84% | name+unit+values | 2.55 | [0.6, 1, 1.2, 1.4, 1.6, 1.9, 2.1, 2.4, 3.2] |  | N[30];A[46] |  | S -Etanersepti |  | Serum |  |
| 6990 | s-haptoglobiini | g/l | g/l | 232 | 193 | 90% | name+unit+values | 0 | [0.72, 0.95, 1.23, 1.5, 1.75, 1.98, 2.29, 2.57, 3.12] | AM[0.29,2] | N[6];A[96] |  |  |  | Serum |  |
| 6991 | s-metanefriini | nmol/l | nmol/l | 469 | 402 | 79% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[,0.5] | N[239];A[11] |  |  |  | Serum |  |
| 6992 | s-metanefriini |  |  | 126 | 117 | 21% | name | 100 |  |  | N[77] | BELOW 90% |  |  | Serum |  |
| 6993 | s-metanefriinijanormetanefriini |  |  | 140 | 127 | 100% | name | 100 |  |  | N[9] |  |  |  | Serum |  |
| 6994 | s-metnefriini | nmol/l | nmol/l | 185 | 157 | 73% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[,0.5] AM[,0.5] | N[124] |  |  |  | Serum |  |
| 6995 | s-normet | nmol/l | nmol/l | 8836 | 6658 | 96% | name+unit+values | 0.06 | [0.3, 0.4, 0.4, 0.5, 0.6, 0.6, 0.7, 0.9, 1.1] | AF[0,0.9] AM[0,0.9] MF[,0.9] MM[,0.9] | N[1994];A[1120];H[433] |  | S -Normetanefriini |  | Serum |  |
| 6996 | s-normet |  |  | 321 | 298 | 4% | name+values | 19.94 | [0.3, 0.4, 0.5, 0.5, 0.6, 0.7, 0.8, 1, 1.2] | AF[0,0.9] AM[0,0.9] | N[33];A[45];H[20] | BELOW 4% | S -Normetanefriini |  | Serum |  |
| 6997 | s-normetanefriini | nmol/l | nmol/l | 275 | 251 | 100% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.5, 0.6, 0.6, 0.7, 0.8, 1] | AF[,0.9] AM[,0.9] | N[50];A[37] |  |  |  | Serum |  |
| 6998 | s-nortrip | nmol/l | nmol/l | 176 | 115 | 68% | name+unit+values | 0.57 | [49, 72, 91, 114, 143, 171, 213, 338, 444] | AF[270,650] | A[75];L[38] |  | S -Nortriptyliini |  | Serum |  |
| 6999 | s-sital | nmol/l | nmol/l | 117 | 94 | 68% | name+unit+values | 0 | [34, 54, 68, 78, 103, 131, 169, 225, 370] |  | N[17];A[11] |  | S -Sitalopraami |  | Serum |  |
| 7000 | u-amfetamiini,enantiomeerit |  |  | 400 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine |  |
| 7001 | u-amfetamiinijametamfetamiini,enantiomeerienerittely |  |  | 190 | 15 | 100% | name | 100 |  |  |  | NEG 6% |  |  | Urine |  |
| 7002 | u-b2miglo | mg/l | mg/l | 158 | 105 | 90% | name+unit+values | 0 | [0.04, 0.08, 0.13, 0.27, 0.49, 1.46, 6.9, 26.36, 53.72] |  | N[13];A[89] |  | U -Beeta-2-mikroglobuliini |  | Urine |  |
| 7003 | u-hb |  |  | 104 | 89 | 100% | name | 92.31 |  |  | N[14] | NEG 46%, BELOW 38% | U -Hemoglobiini |  | Urine |  |
| 7004 | ua-hb | g/l | g/l | 181 | 180 | 100% | name+unit+values | 0 | [140, 147, 154, 161, 165, 169, 175, 180, 187] |  | N[51] |  |  | Hemoglobiini; Hemoglobiini, kokonais | Umbilical artery blood |  |
| 7005 | vb-hb-met | % | % | 66702 | 21355 | 99% | name+unit+values | 0 | [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.1] | AF[0,2] AM[0,2] MF[0,2] MM[0,2] | N[35134];A[36];L[357];H[91] |  |  | Methemoglobiini | Venous blood |  |
| 7006 | vb-hb-met |  |  | 341 | 318 | 1% | name | 78.59 |  | AM[0,2] | N[15] | BELOW 3% |  | Methemoglobiini | Venous blood |  |
| 7007 | vb-methemoglobiini | % | % | 17874 | 6409 | 99% | name+unit+values | 0.01 | [0.3, 0.4, 0.5, 0.6, 0.6, 0.7, 0.8, 0.9, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[9942];A[877] |  |  |  | Venous blood |  |
| 7008 | vb-methemoglobiini |  |  | 135 | 118 | 1% | name | 91.11 |  | AF[0,1] AM[0,1] | N[27];A[63] | BELOW 53% |  |  | Venous blood |  |

