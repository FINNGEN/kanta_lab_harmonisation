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
Here is group 24 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 977 | ab-cl | mmol/l | mmol/l | 1123 | 636 | 100% | name+unit+values | 0 | [97, 100, 102, 104, 105, 106, 108, 109, 111] | AM[96,111] | A[193] |  |  | Kloridi | Arterial blood | Clearance |
| 978 | ab-kloridi | mmol/l | mmol/l | 656 | 404 | 99% | name+unit+values | 0 | [95, 99, 101, 103, 105, 106, 107, 109, 111] |  | L[73];H[58] |  |  |  | Arterial blood |  |
| 979 | b-cl | mmol/l | mmol/l | 51876 | 8127 | 87% | name+unit+values | 0 | [99, 102, 104, 105, 106, 107, 108, 110, 112] | AF[99,109] AM[99,109] MF[99,109] MM[99,109] | A[15283] |  |  | Kloridi | Blood | Clearance |
| 980 | b-cl |  |  | 8069 | 1488 | 13% | name | 100 |  | AF[99,109] AM[99,109] | A[2840] |  |  | Kloridi | Blood | Clearance |
| 981 | b-cya | ug/l | ug/l | 26833 | 1238 | 95% | name+unit+values | 0.15 | [61, 72, 82, 90, 99, 111, 129, 162, 223] |  | N[241] |  | B -Syklosporiini A |  | Blood |  |
| 982 | b-cya |  |  | 1532 | 509 | 5% | name+values | 78.59 | [62, 73, 79, 87, 95, 105, 118, 152, 199] |  |  | BELOW 38% | B -Syklosporiini A |  | Blood |  |
| 983 | b-digoks |  |  | 670 | 339 | 100% | name | 100 |  |  | N[21] | POS 84% | B -Digoksiini |  | Blood |  |
| 984 | b-kloridi | mmol/l | mmol/l | 11703 | 2776 | 99% | name+unit+values | 0 | [97, 100, 102, 104, 105, 106, 107, 108, 110] | AF[99,109] AM[99,109] | N[2510];A[2206];L[604];H[354] |  |  |  | Blood |  |
| 985 | desmetyyliklotsapiini | nmol/l | nmol/l | 1484 | 101 | 97% | name+unit+values | 0 | [350, 513, 643, 756, 879, 1030, 1168, 1368, 1692] |  | N[20] |  |  |  |  |  |
| 986 | du-metnef | umol | umol | 933 | 844 | 50% | name+unit+values | 0.43 | [0.3, 0.4, 0.4, 0.5, 0.6, 0.6, 0.7, 0.8, 1] | AF[0.1,1.4] AM[0.1,1.4] | N[120];A[28] |  | dU-Metanefriini |  | 24-hour urine |  |
| 987 | du-metnor |  |  | 1475 | 1306 | 100% | name | 100 |  |  | N[120] |  | dU-Metanefriini ja normetanefriini |  | 24-hour urine |  |
| 988 | du-normet | umol | umol | 948 | 841 | 50% | name+unit+values | 0.21 | [0.9, 1.1, 1.3, 1.5, 1.7, 1.9, 2.2, 2.6, 3.3] | AF[0.5,4.2] AM[0.5,4.2] | N[102];A[55] |  | dU-Normetanefriini |  | 24-hour urine |  |
| 989 | f-antitry | ug/g | ug/g | 568 | 309 | 80% | name+unit+values | 0.88 | [43, 70, 100, 120, 150, 180, 220, 290, 440] | AF[,268] | N[226];A[95];H[27] |  | F -Alfa-1-antitrypsiini |  | Feces |  |
| 990 | fp-transf | g/l | g/l | 175849 | 64067 | 99% | name+unit+values | 0.02 | [1.55, 1.77, 1.9, 2.07, 2.2, 2.35, 2.5, 2.7, 3] | AF[1.9,3.3] AM[1.9,3.3] MF[1.75,3.13] MM[1.9,3.3] | N[54646];A[30506];L[16595];LL[12];H[3276] |  | fP-Transferriini |  | Fasting plasma |  |
| 991 | fp-transf |  |  | 1254 | 1047 | 1% | name | 100 |  | AF[1.9,3.5] AM[1.9,3.5] | N[27];A[12] | BELOW <1% | fP-Transferriini |  | Fasting plasma |  |
| 992 | fp-transferriini | g/l | g/l | 6103 | 3403 | 92% | name+unit+values | 0 | [1.6, 1.8, 1.98, 2.1, 2.25, 2.4, 2.55, 2.75, 3] | AF[1.75,3.13] AM[1.75,3.13] | N[204];A[1526];H[7] |  |  |  | Fasting plasma |  |
| 993 | fp-transferriini |  |  | 528 | 462 | 8% | name+values | 11.55 | [1.8, 2.1, 2.2, 2.4, 2.5, 2.6, 2.8, 2.9, 3.1] | AF[2,3.6] AM[2,3.6] | N[385];A[82] |  |  |  | Fasting plasma |  |
| 994 | fs-ct | pmol/l | pmol/l | 660 | 116 | 60% | name+unit+values | 2.42 | [1.5, 3.8, 8.6, 18.8, 38.9, 80, 173.1, 298, 1121] |  | N[16];A[409];H[112] |  | fS-Kalsitoniini |  | Fasting serum | Confirmation, confirmatory test |
| 995 | fs-gastr | pmol/l | pmol/l | 1226 | 667 | 84% | name+unit+values | 0.08 | [7, 9, 11, 13, 17, 25, 39, 70.5, 144.4] | AF[6.2,54.8] | N[199];A[270];H[40] |  | fS-Gastriini |  | Fasting serum |  |
| 996 | fs-transf | % | % | 518 | 427 | 2% | name+unit+values | 0 | [13, 18, 21, 24, 27, 30, 33, 38, 45] | AF[15,50] AM[15,50] | N[449] |  | fS-Transferriini |  | Fasting serum |  |
| 997 | fs-transf | g/l | g/l | 31803 | 15728 | 96% | name+unit+values | 0 | [1.7, 1.9, 2.1, 2.2, 2.4, 2.5, 2.7, 2.83, 3.11] | AF[1.8,3.2] AM[1.8,3.2] MF[2,3.6] MM[2,3.6] | N[4729];A[5619];L[571];H[541] |  | fS-Transferriini |  | Fasting serum |  |
| 998 | fs-transf |  |  | 769 | 507 | 2% | name+values | 77.37 | [1.9, 2.16, 2.35, 2.49, 2.67, 2.79, 2.98, 3.3, 3.6] | AF[1.8,3.2] AM[1.8,3.2] | N[9];A[160];L[14];H[17] |  | fS-Transferriini |  | Fasting serum |  |
| 999 | klotsapiini | nmol/l | nmol/l | 899 | 190 | 92% | name+unit+values | 0 | [659, 877, 1078, 1293, 1446, 1615, 1817, 2072, 2466] | AF[1100,1800] | N[19];A[552] |  |  |  |  |  |
| 1000 | li-bam42 | ng/l | ng/l | 2111 | 2062 | 71% | name+unit+values | 0.38 | [342, 426, 497, 593, 671, 778, 887, 1057, 1331] | AF[598,] AM[598,] | N[317];A[554];L[272];H[6] |  | Li-Beeta-amyloidi 42 proteiini |  | Cerebrospinal fluid |  |
| 1001 | li-bam42 |  |  | 852 | 834 | 29% | name+values | 77.11 | [302, 375, 447, 506, 570, 617, 710, 811, 1095] | AF[598,] AM[598,] | N[48];A[96];H[12] | ABOVE 6%, BELOW 1% | Li-Beeta-amyloidi 42 proteiini |  | Cerebrospinal fluid |  |
| 1002 | li-fostau | ng/l | ng/l | 2142 | 2093 | 73% | name+unit+values | 0.33 | [12, 16, 20, 24, 30, 36, 45, 57, 79.8] | AF[,56.6] AM[,63] | N[435];A[369];H[221] |  | Li-Fosfo-tau proteiini |  | Cerebrospinal fluid |  |
| 1003 | li-fostau |  |  | 802 | 786 | 27% | name+values | 75.69 | [30, 38.5, 46.4, 54, 62, 78.8, 88.2, 98, 124] | AF[,56.6] AM[,61] | N[20];A[95];H[10] | BELOW 6% | Li-Fosfo-tau proteiini |  | Cerebrospinal fluid |  |
| 1004 | li-tau | ng/l | ng/l | 2177 | 2127 | 74% | name+unit+values | 0.28 | [130, 162, 189, 216, 246, 288, 347, 424, 550] | AF[,400] AM[,400] | N[409];A[443];H[242] |  | Li-Tau proteiini |  | Cerebrospinal fluid |  |
| 1005 | li-tau |  |  | 775 | 758 | 26% | name+values | 74.45 | [204, 247, 301, 362, 421, 505, 566, 641, 763] | AF[,405] AM[,405] | N[17];A[105];H[14] | ABOVE 1%, BELOW 2% | Li-Tau proteiini |  | Cerebrospinal fluid |  |
| 1006 | p-cl | mmol/l | mmol/l | 456928 | 58130 | 100% | name+unit+values | 0.01 | [98, 101, 103, 104, 105, 107, 108, 109, 111] | AF[99,111] AM[99,111] MF[93,113] MM[93,113] | N[228595];A[21642];L[31166];LL[402];H[31980];HH[16] |  | P -Kloridi |  | Plasma | Clearance |
| 1007 | p-cl |  |  | 2114 | 1693 | 0% | name+values | 75.21 | [97, 100, 102, 104, 105, 106, 107, 108, 110] | AF[96,111] AM[96,111] MF[96,111] MM[96,111] | N[179];A[153];L[21];H[6] | BELOW <1% | P -Kloridi |  | Plasma | Clearance |
| 1008 | p-digoks | nmol/l | nmol/l | 889 | 307 | 82% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.3, 1.7] | AF[1,2.6] AM[1,2.6] | N[147];A[570] |  | P -Digoksiini |  | Plasma |  |
| 1009 | p-ferrit | ug/l | ug/l | 540652 | 166097 | 99% | name+unit+values | 0.01 | [14, 23, 33, 47, 65, 92, 134, 210, 389] | AF[13,150] AM[30,400] MF[6,70] MM[6,320] | N[150042];A[101851];L[29528];H[46406] |  | P -Ferritiini |  | Plasma |  |
| 1010 | p-ferrit |  |  | 6599 | 5533 | 1% | name | 100 |  | AF[15,125] AM[30,400] MF[6,70] MM[6,320] | N[158];A[470];L[857];H[54] | ABOVE <1%, BELOW 19% | P -Ferritiini |  | Plasma |  |
| 1011 | p-ferritiini | ug/l | ug/l | 18667 | 10201 | 100% | name+unit+values | 0 | [15, 23, 33, 45, 61, 84, 122, 185, 327] | AF[13,150] AM[30,400] | N[4857];A[4482];L[590];H[818] |  |  |  | Plasma |  |
| 1012 | p-hcyst | umol/l | umol/l | 4597 | 3282 | 96% | name+unit+values | 0.02 | [6.6, 7.8, 8.9, 10, 11, 12, 14, 17, 22] | AF[0,15] AM[0,15] MF[0,15] MM[0,15] | N[1575];A[675];L[11];H[634] |  | P -Homokysteiini |  | Plasma |  |
| 1013 | p-pct | ng/ml | ng/ml | 1499 | 842 | 5% | name+unit+values | 0 | [0.1, 0.1, 0.2, 0.3, 0.4, 0.6, 1.2, 2.7, 9.2] | AF[0,0.5] AM[0,0.5] | A[563] |  | P -Prokalsitoniini |  | Plasma |  |
| 1014 | p-pct | ug/l | ug/l | 27026 | 14028 | 91% | name+unit+values | 0.87 | [0.07, 0.1, 0.13, 0.18, 0.26, 0.39, 0.66, 1.35, 4.91] | AF[0,0.05] AM[0,0.05] MF[0,0.05] MM[,0.05] | N[184];A[16846];H[5003] |  | P -Prokalsitoniini |  | Plasma |  |
| 1015 | p-pct |  |  | 1156 | 925 | 4% | name | 100 |  | AF[0,0.05] AM[0,0.05] | N[100];A[61];H[65] | ABOVE 2%, BELOW 76% | P -Prokalsitoniini |  | Plasma |  |
| 1016 | p-prokalsitoniini | ug/l | ug/l | 2400 | 1480 | 93% | name+unit+values | 0 | [0.07, 0.1, 0.14, 0.19, 0.27, 0.42, 0.68, 1.38, 4.48] | AF[0,0.05] AM[0,0.05] | N[26];A[1470];H[812] |  |  |  | Plasma |  |
| 1017 | pt-v |  |  | 910 | 909 | 100% | name | 100 |  |  |  |  |  | Vanadiini | Patient | Free or unconjugated |
| 1018 | s-afp | u/ml | u/ml | 19371 | 6352 | 74% | name+unit+values | 1.2 | [1.8, 2.1, 2.6, 3, 3.6, 4.3, 5.6, 7.8, 22.2] | AF[0,7] AM[0,7] MF[0,9] MM[0,9] | N[5339];A[2053];H[1600] |  | S -Alfa-1-fetoproteiini |  | Serum |  |
| 1019 | s-afp | ug/l | ug/l | 2638 | 984 | 10% | name+unit+values | 0.19 | [2, 2, 3, 4, 4, 5, 7, 10, 20] | AF[,8] AM[,8] | N[92];A[617];H[32] |  | S -Alfa-1-fetoproteiini |  | Serum |  |
| 1020 | s-afp |  |  | 4293 | 2218 | 16% | name+values | 81.16 | [2, 2, 3, 3, 4, 4, 5, 6.3, 9.9] | AF[0,7] AM[0,7] MF[0,9] MM[0,5.8] | N[1174];A[84];H[28] | ABOVE <1%, BELOW 74% | S -Alfa-1-fetoproteiini |  | Serum |  |
| 1021 | s-alfa-1-fetoproteiini | u/ml | u/ml | 718 | 370 | 76% | name+unit+values | 0 | [1.8, 2.3, 2.7, 3, 3.7, 4.6, 5.7, 7.7, 29.7] | AM[0,7] | N[19];A[164];H[15] |  |  |  | Serum |  |
| 1022 | s-antitry | g/l | g/l | 7081 | 6538 | 92% | name+unit+values | 0.11 | [1.11, 1.23, 1.3, 1.4, 1.45, 1.51, 1.6, 1.73, 1.96] | AF[0.96,1.78] AM[0.96,1.78] MF[0.96,1.78] MM[0.96,1.78] | N[1448];A[1122];L[101];H[261] |  | S -Alfa-1-antitrypsiini |  | Serum |  |
| 1023 | s-antitry |  |  | 645 | 614 | 8% | name+values | 14.88 | [1, 1.18, 1.3, 1.3, 1.4, 1.5, 1.6, 1.8, 2] | AF[0.96,1.78] AM[0.96,1.78] | N[10];A[156];L[6];H[16] | BELOW 1% | S -Alfa-1-antitrypsiini |  | Serum |  |
| 1024 | s-ast | iu/ml | iu/ml | 2545 | 2308 | 45% | name+unit+values | 0 | [53, 67.2, 79, 94, 113, 141, 179, 244, 415] | AF[,200] AM[,300] | N[576];A[239];H[252];HH[11] |  | S -Antistreptolysiini |  | Serum |  |
| 1025 | s-ast |  |  | 2725 | 2536 | 48% | name+values | 94.09 | [62, 73, 91, 106, 143, 200, 237, 400, 721] | AF[,300] AM[,300] MF[,200] MM[,300] | N[645];A[29];H[19] | BELOW 91% | S -Antistreptolysiini |  | Serum |  |
| 1026 | s-asta |  |  | 2348 | 2117 | 90% | name | 99.36 |  | AF[,2] AM[,2] | N[642];A[18];H[11] | POS <1%, NEG 11%, ABOVE <1%, BELOW 83% | S -Antistafylolysiini |  | Serum |  |
| 1027 | s-cdt | % | % | 104813 | 59642 | 97% | name+unit+values | 0.03 | [0.8, 1.1, 1.3, 1.4, 1.5, 1.6, 1.7, 1.9, 2.3] | AF[0,2.5] AM[0,2.5] MF[0,2.5] MM[,2.5] | N[21738];A[6025];H[4601];HH[10] |  | S -Desialotransferriini |  | Serum |  |
| 1028 | s-cdt |  |  | 3140 | 2549 | 3% | name | 100 |  | AF[0,2.5] AM[0,2.5] | N[332];A[16] | BELOW 7% | S -Desialotransferriini |  | Serum |  |
| 1029 | s-desialotransferriini | % | % | 1109 | 849 | 93% | name+unit+values | 0.09 | [0.6, 0.7, 0.9, 1.1, 1.3, 1.5, 1.6, 1.8, 2.1] | AF[0,1.29] AM[0,2.5] | N[818];A[67];H[17] |  |  |  | Serum |  |
| 1030 | s-desmetyyliklotsapiini | nmol/l | nmol/l | 2873 | 507 | 96% | name+unit+values | 0 | [262, 462, 582, 705, 837, 964, 1123, 1306, 1594] |  | N[12] |  |  |  | Serum |  |
| 1031 | s-digoks | nmol/l | nmol/l | 24082 | 7304 | 87% | name+unit+values | 0.11 | [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.4] | AF[0.6,1.1] AM[0.6,1.1] | N[3214];A[6328];L[2435];H[1379];HH[27] |  | S -Digoksiini |  | Serum |  |
| 1032 | s-digoks | ug/l | ug/l | 652 | 284 | 2% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.1, 1.3] | AF[0.7,1.8] AM[0.8,2] | A[358] |  | S -Digoksiini |  | Serum |  |
| 1033 | s-digoks |  |  | 2846 | 2025 | 10% | name | 100 |  | AF[0.6,1.1] AM[0.6,1.1] | N[24];A[1571];L[755] | BELOW 82% | S -Digoksiini |  | Serum |  |
| 1034 | s-digoksiini | nmol/l | nmol/l | 818 | 383 | 81% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.1, 1.4] | AF[0.6,1.1] AM[0.6,1.1] | N[249];A[228];L[36];H[32] |  |  |  | Serum |  |
| 1035 | s-dmklots | nmol/l | nmol/l | 15797 | 1572 | 59% | name+unit+values | 0.18 | [356, 495, 612, 727, 850, 986, 1141, 1337, 1634] |  | N[661] |  | S -Desmetyyliklotsapiini |  | Serum |  |
| 1036 | s-dmklots | umol/l | umol/l | 9715 | 1092 | 36% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1, 1.2, 1.5] |  | N[704] |  | S -Desmetyyliklotsapiini |  | Serum |  |
| 1037 | s-dmklots |  |  | 1173 | 543 | 4% | name | 100 |  |  | N[27] | BELOW 33% | S -Desmetyyliklotsapiini |  | Serum |  |
| 1038 | s-fenyt | umol/l | umol/l | 1456 | 452 | 82% | name+unit+values | 0.07 | [16, 26, 34, 39, 45, 50, 57, 65, 78] | AF[40,80] AM[40,80] | N[104];A[589];L[108];H[26] |  | S -Fenytoiini |  | Serum |  |
| 1039 | s-ferrit | ug/l | ug/l | 256560 | 105831 | 98% | name+unit+values | 0 | [14, 22, 30.9, 40, 51, 65, 85.3, 120, 194] | AF[13,150] AM[28,370] MF[10,150] MM[22,322] | N[81784];A[18883];AA[8];L[10953];H[14089] |  | S -Ferritiini |  | Serum |  |
| 1040 | s-ferrit |  |  | 4646 | 3564 | 2% | name+values | 83.21 | [6, 8, 10, 15, 27.7, 70.7, 145, 224, 371] | AF[15,125] AM[20,195] | N[87];A[954];L[1764] | ABOVE <1%, BELOW 55% | S -Ferritiini |  | Serum |  |
| 1041 | s-ferritiini | ug/l | ug/l | 751 | 465 | 98% | name+unit+values | 0.8 | [9, 14, 20, 30, 40, 55, 71, 100, 167] | AF[10,291] | N[603];A[134] |  |  |  | Serum |  |
| 1042 | s-hepsid | nmol/l | nmol/l | 946 | 562 | 83% | name+unit+values | 0.42 | [1, 2, 3.1, 4.2, 5.3, 6.8, 8.4, 11.2, 15.9] | AF[0.4,9.2] AM[1.1,15.6] | N[278];A[89];L[17];H[117] |  | S -Hepsidiini |  | Serum |  |
| 1043 | s-karba | umol/l | umol/l | 3581 | 1194 | 76% | name+unit+values | 0.06 | [18, 22, 25, 28, 30, 33, 35, 39, 44] | AF[20,50] AM[20,50] | N[524];A[620];L[113];H[114] |  | S -Karbamatsepiini |  | Serum |  |
| 1044 | s-karba |  |  | 1125 | 643 | 24% | name+values | 59.64 | [18, 22, 26, 28, 30, 32, 34, 38, 42] | AF[20,40] AM[20,40] | N[27];A[343];L[136];H[12] | BELOW 33% | S -Karbamatsepiini |  | Serum |  |
| 1045 | s-ketiap | nmol/l | nmol/l | 721 | 439 | 74% | name+unit+values | 0 | [92, 168, 246, 330, 416, 519, 660, 889, 1343] | AF[260,1300] AM[260,1300] | N[95];A[167];L[73];H[27] |  | S -Ketiapiini |  | Serum |  |
| 1046 | s-klotsa | nmol/l | nmol/l | 44279 | 2760 | 66% | name+unit+values | 0.07 | [582, 865, 1092, 1310, 1517, 1734, 1981, 2300, 2780] | AF[1100,1800] AM[1100,1800] | N[9759];A[5066];L[1480];H[1742] |  | S -Klotsapiini |  | Serum |  |
| 1047 | s-klotsa | umol/l | umol/l | 10936 | 1193 | 16% | name+unit+values | 0 | [0.5, 0.7, 0.9, 1.1, 1.3, 1.5, 1.8, 2, 2.5] | AF[1.1,1.8] AM[1.1,1.8] | N[587];A[5554];L[186];H[81];HH[6] |  | S -Klotsapiini |  | Serum |  |
| 1048 | s-klotsa |  |  | 11944 | 1582 | 18% | name | 100 |  | AF[1.1,1.8] AM[1.1,1.8] | N[140];A[292];L[28] | BELOW 5% | S -Klotsapiini |  | Serum |  |
| 1049 | s-klotsapiini | nmol/l | nmol/l | 2618 | 476 | 85% | name+unit+values | 0 | [643, 919, 1160, 1366, 1555, 1771, 2020, 2340, 2890] | AF[1100,1800] AM[1100,1800] | N[198];A[1093];L[109];H[166] |  |  |  | Serum |  |
| 1050 | s-lamotri | umol/l | umol/l | 2753 | 1293 | 87% | name+unit+values | 0.07 | [5.1, 7.8, 10, 12.8, 15.2, 18, 22, 26.8, 34] | AF[12,59] AM[12,59] | N[560];A[323];L[22] |  | S -Lamotrigiini |  | Serum |  |
| 1051 | s-metnef | nmol/l | nmol/l | 5838 | 4565 | 77% | name+unit+values | 2.31 | [0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[0,0.5] AM[0,0.5] MF[,0.5] MM[,0.5] | N[1245];A[89];H[40] |  |  | Metanefriini | Serum |  |
| 1052 | s-metnef |  |  | 1727 | 1372 | 23% | name+values | 87.61 | [0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[0,0.5] AM[0,0.5] | N[367] | BELOW 86% |  | Metanefriini | Serum |  |
| 1053 | s-metnor | nmol/l | nmol/l | 999 | 772 | 13% | name+unit | 100 |  |  |  |  | S -Metanefriini ja normetanefriini |  | Serum |  |
| 1054 | s-metnor |  |  | 6622 | 5036 | 87% | name | 100 |  |  | N[124] |  | S -Metanefriini ja normetanefriini |  | Serum |  |
| 1055 | s-normet | nmol/l | nmol/l | 8836 | 6658 | 96% | name+unit+values | 0.06 | [0.3, 0.4, 0.4, 0.5, 0.6, 0.6, 0.7, 0.9, 1.1] | AF[0,0.9] AM[0,0.9] MF[,0.9] MM[,0.9] | N[1994];A[1120];H[433] |  | S -Normetanefriini |  | Serum |  |
| 1056 | s-olants | nmol/l | nmol/l | 4375 | 1714 | 87% | name+unit+values | 0.07 | [53, 75, 97, 119, 142, 166, 195, 235, 289] | AF[64,256] AM[64,256] | N[815];A[776];L[206];H[239] |  | S -Olantsapiini |  | Serum |  |
| 1057 | s-olants |  |  | 647 | 391 | 13% | name+values | 34.47 | [61, 87, 114, 135, 159, 188, 219, 262, 324] | AF[65,260] AM[65,260] | N[27];A[184];L[21];H[40] | BELOW 15% | S -Olantsapiini |  | Serum |  |
| 1058 | s-pct | ug/l | ug/l | 4513 | 2740 | 77% | name+unit+values | 0 | [0.06, 0.09, 0.12, 0.17, 0.23, 0.34, 0.54, 1, 3.05] | AF[,0.05] AM[,0.05] MF[,0.05] | N[8];A[3267];H[655] |  | S -Prokalsitoniini |  | Serum |  |
| 1059 | s-pct |  |  | 1382 | 588 | 23% | name+values | 91.53 | [1.4, 2, 10.1, 11.9, 16, 23.7, 28.7, 42.9, 69.5] | AF[,0.05] AM[,0.05] | N[42];A[544] | ABOVE 1%, BELOW 25% | S -Prokalsitoniini |  | Serum |  |
| 1060 | s-tob | mg/l | mg/l | 845 | 330 | 60% | name+unit+values | 1.18 | [0.3, 0.5, 0.6, 0.8, 1, 1.3, 1.5, 1.9, 2.9] |  | N[141];A[75] |  | S -Tobramysiini |  | Serum |  |
| 1061 | s-tob |  |  | 571 | 251 | 40% | name | 82.14 |  |  | N[86] | BELOW 78% | S -Tobramysiini |  | Serum |  |
| 1062 | s-van | mg/l | mg/l | 39013 | 6289 | 96% | name+unit+values | 0.08 | [7, 8.7, 10, 11.2, 12.5, 13.8, 15, 17, 20] | AF[5,18] AM[5,18] | N[6438];A[3033];L[105];LL[86];H[264] |  | S -Vankomysiini |  | Serum |  |
| 1063 | s-van |  |  | 1816 | 944 | 4% | name | 100 |  | AF[5,18] AM[5,18] | N[143];A[220];L[12] | BELOW 45% | S -Vankomysiini |  | Serum |  |
| 1064 | ts-digoks |  |  | 670 | 339 | 100% | name | 100 |  |  | N[21] | POS 26% | Ts-Digoksiini |  | Tissue |  |
| 1065 | u-mdma-o |  |  | 8103 | 3696 | 100% | name | 100 |  |  | N[4347];A[44] | POS 3%, NEG 94% | U -Metyleenidioksimetamfetamiini (kval) |  | Urine | Qualitative test (also semi-quantitative) |

