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
Here is group 48 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2174 | -amyl | u/l | u/l | 4453 | 805 | 92% | name+unit+values | 0.02 | [41, 91, 165, 271, 442, 758, 1320, 2643, 7634] |  | N[1649] |  |  |  |  |  |
| 2175 | ab-artkaas |  |  | 698 | 421 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  |
| 2176 | afosmaksa1 | u/l | u/l | 673 | 589 | 75% | name+unit+values | 0 | [31, 42, 53, 61, 69, 78, 93, 112, 156] | AF[0,68] | N[27] |  |  |  |  |  |
| 2177 | afosmaksa2 | u/l | u/l | 604 | 532 | 74% | name+unit+values | 0.17 | [4, 5, 7, 8, 10, 13, 21, 32, 65] | AF[0,12] | N[28] |  |  |  |  |  |
| 2178 | alfa-1 | g/l | g/l | 1630 | 744 | 100% | name+unit+values | 0 | [1.5, 2, 2.3, 2.5, 2.7, 2.8, 3, 3.3, 3.8] |  | A[59] |  |  |  |  |  |
| 2179 | alfa-2 | g/l | g/l | 1634 | 745 | 100% | name+unit+values | 0 | [5.2, 5.8, 6.2, 6.5, 6.8, 7.1, 7.5, 8, 8.8] |  | A[177] |  |  |  |  |  |
| 2180 | amylaasi | u/l | u/l | 2491 | 2032 | 99% | name+unit+values | 0 | [30, 38, 43, 49, 56, 62, 70, 80, 97] | AF[25,120] AM[25,120] | N[2259];L[118] |  |  |  |  |  |
| 2181 | b-gal | mmol/l | mmol/l | 1067 | 126 | 99% | name+unit+values | 2.16 | [0.48, 0.87, 1.32, 1.91, 2.55, 3.13, 3.7, 4.44, 5.25] |  |  |  | B -Galaktoosi |  | Blood |  |
| 2182 | cu-aika(s) | s | s | 1457 | 669 | 93% | name+unit+values | 0 | [25080, 27060, 28320, 29460, 30420, 31440, 32490, 33780, 36000] |  |  |  |  |  | Collected urine |  |
| 2183 | f-elast1 | ug/g | ug/g | 13968 | 9810 | 67% | name+unit+values | 1.45 | [48, 96, 145, 197, 248, 304, 359, 415, 474] | AF[200,] AM[200,] MF[200,] MM[200,] | N[1625];A[3689];L[1389];H[282] |  | F -Elastaasi 1 |  | Feces |  |
| 2184 | f-elast1 |  |  | 6995 | 5851 | 33% | name | 100 |  | AF[200,] AM[200,] MF[200,] MM[200,] | N[1223];A[1389];L[395] | ABOVE 69%, BELOW 22% | F -Elastaasi 1 |  | Feces |  |
| 2185 | li-alzheim |  |  | 552 | 538 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |
| 2186 | nu-albkrea | mg/mmol | mg/mmol | 20992 | 10617 | 44% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.8, 1.2, 1.9, 3.3, 7.2, 23] | AF[,3.5] AM[,2.5] MF[,3.5] MM[,2.5] | N[3565];A[967];H[5751] |  |  |  | Night (morning) urine |  |
| 2187 | nu-albkrea |  |  | 26250 | 10809 | 56% | name | 100 |  | AF[,3.5] AM[,2.5] MM[,3] | N[4701];A[12];H[55] | BELOW 50% |  |  | Night (morning) urine |  |
| 2188 | p-amyl | u/l | u/l | 393532 | 142269 | 98% | name+unit+values | 0.02 | [26, 34, 41, 47, 53, 59, 68, 80, 104] | AF[25,120] AM[25,120] MF[25,120] MM[25,120] | N[59270];A[48781];L[4841];H[6469] |  | P -Amylaasi |  | Plasma |  |
| 2189 | p-amyl |  |  | 6138 | 4243 | 2% | name | 100 |  | AF[25,120] AM[25,120] MF[25,120] MM[25,120] | N[108];A[826];L[792] | ABOVE <1%, BELOW 17% | P -Amylaasi |  | Plasma |  |
| 2190 | p-amylaasi | u/l | u/l | 3263 | 1952 | 98% | name+unit+values | 0.09 | [25, 34, 40, 46, 52, 59, 67, 79, 103] | AF[25,120] AM[25,120] | N[498];A[528] |  |  |  | Plasma |  |
| 2191 | p-fs |  |  | 1596 | 1324 | 83% | name | 100 |  |  | N[32] |  |  |  | Plasma |  |
| 2192 | p-fsl | s | s | 1808 | 1477 | 95% | name+unit+values | 0 | [24, 25, 26, 26, 27, 28, 29, 31, 34] |  | N[9] |  |  |  | Plasma |  |
| 2193 | p-fsl/fs |  |  | 1900 | 1514 | 100% | name+values | 83.42 | [0.93, 0.98, 1.01, 1.03, 1.06, 1.1, 1.14, 1.19, 1.27] |  | N[33] |  |  |  | Plasma |  |
| 2194 | p-lh/fsh |  |  | 906 | 761 | 100% | name+values | 0.55 | [0.5, 0.7, 0.9, 1, 1.2, 1.4, 1.7, 2.1, 2.8] |  | N[51] |  |  |  | Plasma |  |
| 2195 | pf-amyl | u/l | u/l | 557 | 446 | 69% | name+unit+values | 0 | [12, 16, 20, 24, 28, 33, 39, 48, 64] |  |  |  | Pf-Amylaasi |  | Pleural fluid |  |
| 2196 | s-afmakro | u/l | u/l | 2960 | 2368 | 83% | name+unit+values | 0 | [4, 5, 6, 8, 10, 14, 22, 34, 65] | AF[,13] AM[,13] | N[634];A[504];H[754] |  |  |  | Serum |  |
| 2197 | s-afmakro |  |  | 588 | 551 | 17% | name+values | 64.12 | [4, 5, 6, 8, 10, 15, 22, 31, 48] | AF[,13] AM[,13] | N[138];A[32];H[58] |  |  |  | Serum |  |
| 2198 | s-afmaksa | u/l | u/l | 3077 | 2464 | 83% | name+unit+values | 0 | [25, 38, 47, 57, 68, 81, 96, 128, 204] | AF[,71] AM[,71] | N[608];A[621];H[841] |  |  |  | Serum |  |
| 2199 | s-afmaksa |  |  | 553 | 522 | 15% | name+values | 69.44 | [33, 46, 58, 72, 80, 84, 95, 123, 240] | AF[,71] AM[,71] | N[130];A[41];H[63] |  |  |  | Serum |  |
| 2200 | s-afsuol1 | u/l | u/l | 1064 | 914 | 87% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 2, 5, 11] | AF[,13] AM[,13] | N[12];A[78];H[19] |  |  |  | Serum |  |
| 2201 | s-afsuol2 | u/l | u/l | 1070 | 918 | 87% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 2, 4, 9] | AF[,13] AM[,13] | N[12];A[44];H[12] |  |  |  | Serum |  |
| 2202 | s-afsuol3 | u/l | u/l | 1075 | 923 | 87% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 2] | AF[,13] AM[,13] | N[12];A[9] |  |  |  | Serum |  |
| 2203 | s-albu | g/l | g/l | 617 | 171 | 98% | name+unit+values | 0 | [35, 36.9, 38.5, 39.9, 40.8, 41.9, 43.2, 44.8, 46.8] | AF[39,46] AM[39,46] | N[26];A[312] |  |  |  | Serum |  |
| 2204 | s-album | g/l | g/l | 30234 | 13147 | 100% | name+unit+values | 0 | [31.1, 34.4, 36.3, 37.7, 38.9, 40, 41.1, 42.3, 44] | AF[31,46.5] AM[31,46.5] MF[31,46.5] | N[13715];A[2052];L[1701];H[307] |  |  |  | Serum |  |
| 2205 | s-aldol | u/l | u/l | 3521 | 2409 | 85% | name+unit+values | 0.09 | [3, 3.9, 4, 4.9, 5, 6, 6.1, 7, 10] | AF[1.5,7.5] AM[1.5,7.6] | N[752];A[697];H[194] |  | S -Aldolaasi |  | Serum |  |
| 2206 | s-aldol |  |  | 618 | 526 | 15% | name+values | 76.21 | [2.9, 3.6, 4.1, 4.4, 5.3, 5.7, 6.1, 7.2, 9.7] | AF[,6] AM[,8] | N[22];A[101] | BELOW 57% | S -Aldolaasi |  | Serum |  |
| 2207 | s-alfa-1 | g/l | g/l | 32809 | 14291 | 100% | name+unit+values | 0 | [2.1, 2.4, 2.6, 2.7, 2.9, 3, 3.2, 3.5, 4.1] | AF[2.1,5] AM[2.1,5] MF[2.1,5] | N[14715];A[1297];L[404];H[629] |  |  |  | Serum |  |
| 2208 | s-alfa-2 | g/l | g/l | 32747 | 14235 | 100% | name+unit+values | 0 | [5.5, 6, 6.3, 6.7, 7, 7.4, 7.8, 8.4, 9.3] | AF[4.7,10.5] AM[4.7,10.5] MF[4.7,10.5] | N[14567];A[1348];L[381];H[730] |  |  |  | Serum |  |
| 2209 | s-alfa1 | g/l | g/l | 1779 | 978 | 95% | name+unit+values | 0 | [1.5, 1.6, 1.7, 1.8, 2, 2.2, 2.4, 2.7, 3.1] | AF[1,3] AM[1,3] | N[291];A[168] |  |  |  | Serum |  |
| 2210 | s-alfa2 | g/l | g/l | 1839 | 1023 | 95% | name+unit+values | 0 | [5.7, 6.3, 6.7, 7, 7.3, 7.6, 8.1, 8.6, 9.4] | AF[2,8] AM[2,8] | N[216];A[644] |  |  |  | Serum |  |
| 2211 | s-alfgale | u/ml | u/ml | 583 | 557 | 68% | name+unit+values | 11.49 | [0, 0, 0, 0, 0, 0, 0.01, 0.01, 0.07] |  | N[249];A[14];H[16] |  |  |  | Serum |  |
| 2212 | s-amyl | u/l | u/l | 11796 | 10044 | 99% | name+unit+values | 0.03 | [33, 40, 45, 50, 54, 60, 66, 75, 91] | AF[25,120] AM[25,120] MF[25,120] | N[4376];A[160];L[252];H[313] |  | S -Amylaasi |  | Serum |  |
| 2213 | s-apob/a1 |  | ratio | 2607 | 2051 | 100% | name+unit+values | 0.08 | [0.39, 0.44, 0.5, 0.55, 0.6, 0.65, 0.71, 0.79, 0.92] | AF[,0.6] | H[957] |  |  |  | Serum |  |
| 2214 | s-apob/a1-suhde |  |  | 841 | 729 | 100% | name+values | 0 | [0.38, 0.43, 0.49, 0.53, 0.58, 0.63, 0.69, 0.77, 0.89] |  | N[180];H[61] |  |  |  | Serum |  |
| 2215 | s-apob/apoa1-suhde |  | ratio | 23390 | 21072 | 100% | name+unit+values | 0.58 | [0.38, 0.43, 0.48, 0.52, 0.57, 0.61, 0.67, 0.74, 0.84] |  | H[2853] |  |  |  | Serum |  |
| 2216 | se-amyl | u/l | u/l | 1785 | 667 | 87% | name+unit+values | 0.78 | [8, 15, 24, 42, 80, 197, 551, 1620, 8901] |  | N[23] |  | Se-Amylaasi |  | Secretion |  |
| 2217 | u-alb-0 |  |  | 992 | 423 | 100% | name | 100 |  |  | A[100] | POS 10%, NEG 90% |  |  | Urine |  |
| 2218 | u-alb/kre | mg/mmol | mg/mmol | 2590 | 1380 | 50% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.8, 1.2, 2, 4, 8.9, 29.1] | AF[0,3] AM[,3] | N[261];A[906];L[10] |  |  |  | Urine |  |
| 2219 | u-alb/kre |  |  | 2487 | 1352 | 48% | name | 96.82 |  | AF[,3] AM[,3] | N[131];A[29] | BELOW 78% |  |  | Urine |  |
| 2220 | u-alb/krea | mg/mmol | mg/mmol | 879 | 488 | 51% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.7, 1.1, 1.9, 2.8, 5.6, 14.8] | AM[0,2.5] | N[16];A[265] |  |  |  | Urine |  |
| 2221 | u-alb/krea |  |  | 812 | 522 | 47% | name | 100 |  | AF[0,3.5] AM[0,2.5] | N[21] | BELOW 27% |  |  | Urine |  |
| 2222 | u-albkrea | mg/mmol | mg/mmol | 10666 | 5842 | 41% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.7, 1, 1.3, 1.8, 3, 9.1] | AF[,3.5] AM[,2.5] MF[,3.5] MM[,2.5] | N[89];A[1759];H[349] |  |  |  | Urine |  |
| 2223 | u-albkrea |  |  | 15520 | 7699 | 59% | name+values | 73.85 | [0.4, 0.7, 1.1, 2, 3.5, 5, 7.9, 14.5, 37.6] | AF[,3.5] AM[,2.5] | N[290];A[1698];H[628] | BELOW 55% |  |  | Urine |  |
| 2224 | u-alvhu4a |  |  | 760 | 672 | 100% | name | 100 |  |  |  | NEG 74% |  |  | Urine |  |
| 2225 | u-alvhu5b |  |  | 912 | 833 | 100% | name | 100 |  |  |  | NEG 58% |  |  | Urine |  |
| 2226 | u-alvhu6a |  |  | 1275 | 1199 | 100% | name | 100 |  |  | N[7] | POS <1%, NEG 45% |  |  | Urine |  |
| 2227 | u-amyl | u/l | u/l | 2813 | 2261 | 94% | name+unit+values | 0.04 | [40, 61, 85, 111, 143, 184, 245, 330, 543] | AF[17,580] AM[17,580] | N[121];A[105];L[40];H[128];HH[34] |  | U -Amylaasi |  | Urine |  |

