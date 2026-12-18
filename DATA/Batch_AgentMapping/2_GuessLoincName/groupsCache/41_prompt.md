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
Here is group 41 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1861 | -liik.im | % | % | 4159 | 1283 | 100% | name+unit+values | 0.05 | [2, 7, 18, 29, 38, 46, 54, 62, 74] |  | N[2232] |  |  |  |  |  |
| 1862 | -liik.np | % | % | 4158 | 1282 | 100% | name+unit+values | 0 | [1, 2, 4, 5, 6, 8, 9, 12, 15] |  | N[2231] |  |  |  |  |  |
| 1863 | -liik.pr | % | % | 4165 | 1283 | 98% | name+unit+values | 0 | [16, 27, 36, 44, 53, 62, 74, 88, 96] | AM[32,] MM[32,] | N[1793];A[360];L[605] |  |  |  |  |  |
| 1864 | b-la | mm/h | mm/h | 1479880 | 333692 | 98% | name+unit+values | 0.01 | [2, 4, 5, 7, 9, 12, 17, 25, 38] | AF[0,30] AM[0,20] MF[1,15] MM[1,15] | N[323495];A[205793];AA[63];H[83286];HH[7] |  | B -Lasko |  | Blood |  |
| 1865 | b-la |  |  | 24062 | 17356 | 2% | name | 100 |  | AF[0,25] AM[1,16] MF[0,20] MM[1,15] | N[1296];A[1640];L[56];H[83] | ABOVE <1%, BELOW 3% | B -Lasko |  | Blood |  |
| 1866 | b-lasko | mm/h | mm/h | 26117 | 14381 | 93% | name+unit+values | 0 | [2, 5, 5, 8, 10, 14, 20, 27, 41] | AF[0,30] AM[0,25] | N[6449];A[3037];H[1760] |  |  |  | Blood |  |
| 1867 | b-lasko |  |  | 2076 | 1636 | 7% | name | 100 |  | AF[0,30] AM[0,20] | N[19];A[19] | ABOVE <1%, BELOW <1% |  |  | Blood |  |
| 1868 | b-leuc | e9/l | e9/l | 4051 | 1240 | 100% | name+unit+values | 0 | [4.6, 5.3, 5.9, 6.4, 7, 7.6, 8.3, 9.3, 11.2] | AF[3.4,8.2] AM[3.4,8.2] MF[3.4,8.2] | A[1248];H[101] |  |  |  | Blood |  |
| 1869 | b-leuc-v |  |  | 1002 | 614 | 100% | name+values | 0.5 | [4.4, 5.6, 6.5, 7.3, 8.4, 9.2, 10.5, 12, 14.6] |  | A[524] |  |  |  | Blood | Free or unconjugated |
| 1870 | b-leuk-pt | e9/l | e9/l | 678 | 563 | 71% | name+unit+values | 0 | [4.8, 5.4, 6.2, 6.9, 7.5, 8.2, 9.2, 10.4, 11.9] | AF[3.4,8.2] AM[3.4,8.2] | N[319];A[280] |  |  |  | Blood |  |
| 1871 | b-leukp | e9/l | e9/l | 7467 | 4618 | 99% | name+unit+values | 0 | [4.7, 5.5, 6, 6.6, 7.2, 7.8, 8.5, 9.5, 11.1] | AF[3.3,8.2] AM[3.3,8.2] MF[3.3,8.2] MM[3.3,8.2] | N[893];L[99];H[2476] |  |  |  | Blood |  |
| 1872 | b-leukvt | e9/l | e9/l | 600 | 428 | 100% | name+unit+values | 0 | [4.6, 5.6, 6.4, 7.1, 7.9, 8.6, 9.4, 10.5, 12.7] | AF[3.4,8.2] AM[3.4,8.2] | N[351];L[29];H[220] |  |  |  | Blood |  |
| 1873 | b-liuskat | e9/l | e9/l | 28127 | 8520 | 99% | name+unit+values | 0 | [1.93, 2.47, 2.91, 3.34, 3.79, 4.31, 4.97, 5.87, 7.59] | AF[1.6,6.2] AM[1.6,6.2] MF[1.6,6.2] MM[1.6,6.2] | A[6390] |  |  |  | Blood |  |
| 1874 | fp-lipider |  |  | 1068 | 760 | 100% | name | 100 |  |  | N[1068] |  |  |  | Fasting plasma |  |
| 1875 | fp-lipidi |  |  | 1818 | 941 | 100% | name | 100 |  |  |  |  |  |  | Fasting plasma |  |
| 1876 | fp-lipidit |  |  | 364650 | 127247 | 100% | name | 100 |  |  | N[65522] |  | fP-Lipidit |  | Fasting plasma |  |
| 1877 | fp-lipidit(pi) |  |  | 1068 | 628 | 100% | name | 100 |  |  | N[1068] |  |  |  | Fasting plasma |  |
| 1878 | fs-lipidit | mmol/l | mmol/l | 512 | 127 | 0% | name+unit+values | 0 | [0.94, 1.23, 1.5, 1.79, 2.44, 3.4, 4, 5, 5.6] | AF[0,5] | N[8];A[20];L[12];H[162] |  | fS-Lipidit |  | Fasting serum |  |
| 1879 | fs-lipidit |  |  | 147640 | 72060 | 99% | name | 99.95 |  |  | N[28807];A[70] | POS <1% | fS-Lipidit |  | Fasting serum |  |
| 1880 | l-liusk | % | % | 2756 | 855 | 95% | name+unit+values | 0 | [13, 27, 36, 44, 50, 56, 62, 69, 77] | AF[40,75] AM[40,75] | A[1272] |  |  |  | Leukocyte |  |
| 1881 | l-liuska | % | % | 4519 | 1275 | 98% | name+unit+values | 0 | [10, 22.5, 35, 44, 51, 58, 64, 71, 79] | AF[40,75] AM[40,75] | N[63];A[2126] |  |  |  | Leukocyte |  |
| 1882 | l-liuskat | % | % | 31510 | 8828 | 99% | name+unit+values | 0 | [40, 47, 52, 55, 59, 62, 66, 71, 78] | AF[37,75] AM[37,75] MF[37,75] MM[37,75] | A[5983] |  |  |  | Leukocyte |  |
| 1883 | laushetr |  |  | 866 | 734 | 100% | name | 100 |  |  | N[50] |  |  |  |  |  |
| 1884 | li-l/liusk |  |  | 1177 | 936 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |
| 1885 | lieriöt | e6/l | e6/l | 32470 | 15827 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.1, 0.28, 0.42, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[12895];A[1004];H[1826] |  |  |  |  |  |
| 1886 | lieriöt |  |  | 1087 | 982 | 3% | name | 100 |  |  | N[516] | BELOW 45% |  |  |  |  |
| 1887 | lipidit |  |  | 12272 | 8353 | 99% | name | 100 |  |  | N[1068] |  |  | Lipidit |  |  |
| 1888 | lisäpyyntö |  |  | 1898 | 1615 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1889 | lisävast |  |  | 15264 | 11276 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1890 | lisävast2 |  |  | 542 | 517 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1891 | p-lipidit |  |  | 77378 | 33956 | 100% | name | 100 |  |  | N[6370] |  | P -Lipidit |  | Plasma |  |
| 1892 | pt-lausklf |  |  | 697 | 617 | 100% | name | 100 |  |  | N[42] |  |  |  | Patient |  |
| 1893 | pt-lisäla2 |  |  | 1136 | 1062 | 100% | name | 100 |  |  | N[194];A[37];AA[719] |  |  |  | Patient |  |
| 1894 | pt-lisälau |  |  | 13570 | 10648 | 100% | name | 100 |  |  | N[2565];A[245];AA[5071] |  |  |  | Patient |  |
| 1895 | pt-lisäsyt |  |  | 2729 | 2228 | 100% | name | 100 |  |  | N[105];AA[30] |  |  |  | Patient |  |
| 1896 | s-leu-eo |  |  | 8411 | 1691 | 100% | name | 100 |  |  | N[2035] |  |  |  | Serum |  |
| 1897 | s-leu-es |  |  | 1575 | 733 | 100% | name | 100 |  |  | N[460] |  |  |  | Serum |  |
| 1898 | s-leuk-abo |  |  | 836 | 165 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 1899 | s-leukab |  |  | 671 | 122 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 1900 | s-lipidit |  |  | 8341 | 6704 | 100% | name | 100 |  |  | N[2232] |  | S -Lipidit |  | Serum |  |
| 1901 | sy-l/liusk | % | % | 683 | 518 | 65% | name+unit+values | 0 | [10, 23, 45, 62, 74, 81, 87, 91, 95] |  | A[59] |  |  |  | Synovial fluid |  |
| 1902 | sy-leukmuu | % | % | 986 | 762 | 87% | name+unit+values | 0 | [2, 3, 5, 7, 9, 12, 19, 29, 47] |  |  |  |  |  | Synovial fluid |  |
| 1903 | ts-lisähis |  |  | 608 | 589 | 100% | name | 100 |  |  | N[134];AA[195] |  |  |  | Tissue |  |
| 1904 | u-leuk-0 |  |  | 2964 | 987 | 100% | name+values | 90.49 | [0, 1, 1, 2, 2, 2, 3, 4, 4] |  | N[1829];A[276] | POS 19%, NEG 32% |  |  | Urine |  |
| 1905 | u-leuk-bv | e6/l | e6/l | 19306 | 5846 | 97% | name+unit+values | 0 | [0.9, 1.7, 2.7, 4.2, 7.2, 13.9, 34.2, 117.3, 598.2] | AF[,10] AM[,10] MF[,10] MM[,10] | N[1101];A[8519] |  |  |  | Urine |  |
| 1906 | u-leuk-bv |  |  | 640 | 441 | 3% | name | 100 |  | AF[,10] AM[,10] MF[,10] | N[55] |  |  |  | Urine |  |
| 1907 | u-leuk-hy |  |  | 2751 | 1425 | 100% | name | 100 |  |  | A[1201] | NEG 56% |  |  | Urine |  |
| 1908 | u-leuk-o. |  |  | 25779 | 11481 | 100% | name | 99.96 |  |  | N[6982] | POS 36%, NEG 62% |  |  | Urine |  |
| 1909 | u-leuk-ov |  |  | 818 | 553 | 100% | name | 97.56 |  |  |  | POS 48%, NEG 52% |  |  | Urine |  |
| 1910 | u-leuk. |  |  | 150054 | 51126 | 100% | name+values | 99.79 | [0.4, 0.9, 1.2, 1.7, 2.5, 4.5, 10, 30.9, 464.3] |  | N[100358] | POS 29%, NEG 69% |  |  | Urine |  |
| 1911 | u-leukbv | e6/l | e6/l | 3982 | 1601 | 98% | name+unit+values | 0 | [1, 1, 2, 4, 8, 17, 52, 173, 958] |  |  |  |  |  | Urine |  |
| 1912 | u-leukla | e6/l | e6/l | 2575 | 1462 | 96% | name+unit+values | 0.04 | [1, 2, 3, 4, 7, 13, 29, 110, 550] | AF[,10] AM[,10] | A[1113] |  |  |  | Urine |  |
| 1913 | u-lier | e6/l | e6/l | 370269 | 108127 | 98% | name+unit+values | 0.06 | [0, 0, 0, 0, 0, 0, 0.13, 1, 2] | AF[0,10] AM[0,10] MF[,10] MM[,10] | N[151019];A[8860];H[6158] |  |  |  | Urine |  |
| 1914 | u-lier |  |  | 5661 | 4569 | 2% | name | 100 |  | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[1783];A[163];H[107] | NEG <1%, ABOVE 5%, BELOW <1% |  |  | Urine |  |
| 1915 | u-lieriö | e6/l | e6/l | 5122 | 1640 | 68% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0.1, 1] | AF[,1] AM[,1] MF[,1] | N[17];A[733] |  |  |  | Urine |  |
| 1916 | u-lieriö |  | e6/l | 2459 | 1022 | 32% | name+unit+values | 14.4 | [0, 0, 0, 0, 0.11, 0.11, 0.23, 0.34, 0.81] | AF[,1] AM[,1] | N[25];A[395] | POS <1% |  |  | Urine |  |
| 1917 | u-lieriöt | e6/l | e6/l | 83480 | 34112 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.14, 0.42, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[15783];A[5341];H[1040] |  |  |  | Urine |  |
| 1918 | u-lieriöt |  |  | 1415 | 1171 | 2% | name | 100 |  | AF[0,1] AM[0,1] | N[388];A[45] | ABOVE 2%, BELOW 7% |  |  | Urine |  |
| 1919 | u-lierla | e6/l | e6/l | 2609 | 1465 | 97% | name+unit+values | 0.04 | [0, 0, 0, 0, 0, 0, 0, 1, 1] | AF[,10] AM[,10] | A[15] |  |  |  | Urine |  |
| 1920 | u-liuska |  |  | 1678 | 1203 | 100% | name | 100 |  |  |  | NEG <1% |  |  | Urine |  |

