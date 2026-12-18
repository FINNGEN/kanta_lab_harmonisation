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
Here is group 37 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1672 | b-krea-pt | umol/l | umol/l | 568 | 460 | 82% | name+unit+values | 0 | [60, 69, 76, 84, 91, 98, 112, 129, 167] | AF[50,90] AM[60,100] | N[275];A[270] |  |  |  | Blood |  |
| 1673 | b-urea-vt | mmol/l | mmol/l | 1121 | 851 | 100% | name+unit+values | 0 | [3.6, 4.5, 5.3, 5.9, 6.6, 7.6, 8.8, 10.9, 15.1] |  | N[650];L[54];H[417] |  |  |  | Blood |  |
| 1674 | b-vrabtsp |  |  | 1139 | 567 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 1675 | b-vrabtu5 |  |  | 3163 | 1621 | 100% | name | 100 |  |  | N[656] |  |  |  | Blood |  |
| 1676 | b-vrabtua |  |  | 846 | 343 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 1677 | du-urea | mmol | mmol | 1272 | 516 | 59% | name+unit+values | 0.39 | [18, 32, 45, 59, 75, 95, 117, 147, 197] | AF[300,600] AM[300,600] | N[8];A[1010];L[47] |  | dU-Urea |  | 24-hour urine |  |
| 1678 | du-urea |  |  | 876 | 312 | 41% | name | 96.46 |  | AF[7.35,7.45] | N[21];A[9] |  | dU-Urea |  | 24-hour urine |  |
| 1679 | e-fragm | % | % | 1827 | 631 | 97% | name+unit+values | 0.05 | [0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.1, 1.5, 2.4] |  | N[719] |  |  |  | Erythrocyte |  |
| 1680 | fp-trigl | mmol/l | mmol/l | 8568 | 1590 | 99% | name+unit+values | 0 | [0.76, 0.92, 1.06, 1.21, 1.36, 1.53, 1.75, 2.06, 2.55] | AF[0,2] AM[0,2] | N[6594];A[1974] |  |  |  | Fasting plasma |  |
| 1681 | fp-urea | mmol/l | mmol/l | 140204 | 17885 | 98% | name+unit+values | 0.12 | [5, 6.9, 8.9, 11.3, 13.8, 16.3, 19, 22.3, 27.3] | AF[3.1,7.9] AM[3.5,8.1] MF[2.6,6.4] MM[3.2,8.1] | N[4005];A[95961];L[90];H[10596] |  | fP-Urea |  | Fasting plasma |  |
| 1682 | fp-urea |  |  | 3149 | 1149 | 2% | name | 100 |  | AF[3.1,7.9] AM[3.5,8.1] | N[6];A[1348] | BELOW <1% | fP-Urea |  | Fasting plasma |  |
| 1683 | fs-urea | mmol/l | mmol/l | 819 | 615 | 99% | name+unit+values | 0 | [3.8, 4.4, 4.8, 5.3, 5.7, 6.2, 6.9, 8.3, 12.7] | AF[3.1,7.9] AM[3.5,8.1] | N[246];A[30];L[18];H[163] |  | fS-Urea |  | Fasting serum |  |
| 1684 | gra | % | % | 687 | 115 | 50% | name+unit+values | 0 | [45.9, 50.4, 54.3, 58.1, 61.7, 64.7, 67.8, 72.9, 77] |  | A[160] |  |  |  |  |  |
| 1685 | gra | e9/l | e9/l | 685 | 113 | 50% | name+unit+values | 0 | [2.3, 2.9, 3.3, 3.7, 4.1, 4.5, 4.9, 5.5, 6.4] |  |  |  |  |  |  |  |
| 1686 | l-gran | % | % | 2190 | 1503 | 100% | name+unit+values | 0 | [49, 54, 57, 60, 62.8, 65, 68, 71, 76] | AF[40,75] AM[40,75] | N[24];A[31];L[32];H[89] |  |  |  | Leukocyte |  |
| 1687 | p-citratm |  |  | 1710 | 1119 | 100% | name | 100 |  |  | N[285] |  |  |  | Plasma |  |
| 1688 | p-gfreepi | ml/min/173m2 | ml/min/173m2 | 7585 | 1211 | 25% | name+unit+values | 0.03 | [22.7, 36.9, 43.6, 49, 53.4, 56.8, 60.6, 66.5, 74] | AF[69,] AM[59,] | A[7387] |  |  |  | Plasma |  |
| 1689 | p-gfreepi |  |  | 22586 | 3417 | 75% | name | 100 |  | AF[69,] AM[69,] | N[13] | ABOVE 98% |  |  | Plasma |  |
| 1690 | p-gfrtest |  |  | 1166 | 584 | 100% | name+values | 0.09 | [70.8, 78.4, 82.9, 87.4, 93, 96.4, 99.9, 103.6, 110.5] |  | N[1166] |  |  |  | Plasma |  |
| 1691 | p-krea-pt | umol/l | umol/l | 530 | 309 | 100% | name+unit+values | 0 | [58, 67, 72, 77, 82, 89, 94, 102, 115] |  | A[121] |  |  |  | Plasma |  |
| 1692 | p-krea. | umol/l | umol/l | 1719 | 861 | 100% | name+unit+values | 0 | [55, 62, 68, 72, 78, 85, 94, 107, 142] |  | A[525] |  |  |  | Plasma |  |
| 1693 | p-urea | mmol/l | mmol/l | 184105 | 25109 | 100% | name+unit+values | 0 | [4.2, 5.6, 7, 8.7, 10.9, 13.4, 16.4, 20, 25.3] | AF[3.1,7.9] AM[3.5,8.1] MF[2.6,5.9] MM[3,5.9] | N[23248];A[71032];L[2311];H[53503];HH[22] |  | P -Urea |  | Plasma |  |
| 1694 | p-urea |  |  | 821 | 611 | 0% | name | 100 |  | AF[2.6,6.4] AM[3.5,8.1] MF[3,5.9] MM[3,5.9] | N[240];A[84];L[199] | BELOW 39% | P -Urea |  | Plasma |  |
| 1695 | p-urea-de | mmol/l | mmol/l | 1912 | 94 | 98% | name+unit+values | 0 | [13.3, 15.3, 16.7, 18, 19.1, 20.3, 21.6, 23.3, 25.9] |  |  |  |  |  | Plasma |  |
| 1696 | p-urea-dj | mmol/l | mmol/l | 7790 | 711 | 97% | name+unit+values | 0.01 | [2.8, 3.4, 3.8, 4.3, 4.8, 5.3, 5.8, 6.6, 8.2] |  | N[1932] |  |  |  | Plasma |  |
| 1697 | p-urea-ed | mmol/l | mmol/l | 745 | 83 | 90% | name+unit+values | 0 | [12.7, 14.8, 16.1, 17.5, 18.7, 20.2, 21.7, 23.2, 25.1] |  | A[168] |  |  |  | Plasma |  |
| 1698 | p-urea-jd | mmol/l | mmol/l | 711 | 82 | 89% | name+unit+values | 0 | [3, 3.5, 4, 4.4, 4.7, 5.2, 5.9, 6.6, 8] |  | A[37] |  |  |  | Plasma |  |
| 1699 | p-vrab-0 |  |  | 892 | 453 | 100% | name | 100 |  |  | N[848];A[8] | POS 5%, NEG 91% |  |  | Plasma |  |
| 1700 | p-vrabo |  |  | 646 | 466 | 100% | name | 100 |  |  |  | NEG 92% |  |  | Plasma |  |
| 1701 | p-vrabosp |  |  | 14196 | 6479 | 100% | name | 100 |  |  | N[553] | POS 7%, NEG 93% |  |  | Plasma |  |
| 1702 | pd-urea | mmol/l | mmol/l | 969 | 166 | 93% | name+unit+values | 0.52 | [8.6, 12.3, 14.1, 15.8, 17.3, 19, 20.8, 22.5, 25.4] |  | N[96] |  | Pd-Urea |  | Peritoneal dialysis fluid |  |
| 1703 | ps-stra-ag |  |  | 621 | 413 | 100% | name | 100 |  |  | A[36] | POS 11%, NEG 88% |  |  | Pharyngeal secretion | Antigen |
| 1704 | ps-stragho |  |  | 583 | 477 | 100% | name | 100 |  |  | A[120] | NEG 79% |  |  | Pharyngeal secretion |  |
| 1705 | ps-straohy |  |  | 1140 | 866 | 100% | name | 100 |  |  | A[125] | POS 14%, NEG 85% |  |  | Pharyngeal secretion |  |
| 1706 | ps-straolb |  |  | 774 | 588 | 100% | name | 100 |  |  | A[91] | NEG 87% |  |  | Pharyngeal secretion |  |
| 1707 | ps-strcult |  |  | 3207 | 2416 | 100% | name | 100 |  |  |  | POS 26%, NEG 68% |  |  | Pharyngeal secretion |  |
| 1708 | pt-gfr-arv | ml/min | ml/min | 1247 | 681 | 97% | name+unit+values | 0 | [46.2, 57, 65, 71.3, 76.7, 81.3, 87.4, 94.3, 104.7] |  | L[51] |  |  |  | Patient |  |
| 1709 | pt-gfr-las |  |  | 765 | 230 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 1710 | pt-gfre-3 | ml/min/173m2 | ml/min/173m2 | 1588 | 433 | 71% | name+unit+values | 0 | [11, 13, 18, 23, 29, 37, 49, 62, 77] |  | A[181] |  |  |  | Patient |  |
| 1711 | pt-gfre-3 |  |  | 661 | 436 | 29% | name+values | 37.52 | [33, 46, 55, 60, 66, 72, 79, 87, 96] | AF[60,] AM[60,] | N[156];A[50];L[156] |  |  |  | Patient |  |
| 1712 | pt-gfreep | ml/min/173m2 | ml/min/173m2 | 12678 | 2687 | 94% | name+unit+values | 0 | [43, 54, 62, 68, 74, 80, 85, 90, 96] | AF[60,] AM[60,] | N[1506];A[4292] |  |  |  | Patient |  |
| 1713 | pt-gfreep |  |  | 798 | 589 | 6% | name+values | 3.38 | [48, 58, 66, 72, 78, 82, 87, 92, 100] | AF[69,] AM[59,] | N[18];H[214] |  |  |  | Patient |  |
| 1714 | pt-gfreepi | ml/min | ml/min | 5569 | 1047 | 0% | name+unit+values | 0.02 | [34, 45, 54, 61, 68, 74, 81, 86, 93] | AF[60,] AM[60,] | N[4547];A[909] |  |  |  | Patient |  |
| 1715 | pt-gfreepi | ml/min/173m2 | ml/min/173m2 | 2790519 | 286078 | 95% | name+unit+values | 0 | [39, 53, 63, 71, 79, 85, 90, 96, 105] | AF[69,] AM[60,] | N[191547];A[617282];L[160281];H[44330] |  |  |  | Patient |  |
| 1716 | pt-gfreepi | form | ml/min/173m2 | 17022 | 3023 | 1% | name+unit+values | 0 | [41.4, 52.9, 61.2, 68, 74.2, 80.3, 85.6, 90.5, 97.1] | AF[60,] AM[60,] | N[782];A[409] |  |  |  | Patient |  |
| 1717 | pt-gfreepi |  |  | 131365 | 40533 | 4% | name | 100 |  | AF[77,] AM[69,] | N[20019];A[138];L[25884] | ABOVE 87%, BELOW <1% |  |  | Patient |  |
| 1718 | pt-gfreepio1 | ml/min/173m2 | ml/min/173m2 | 680 | 237 | 47% | name+unit+values | 0 | [63, 68, 75, 79, 82, 85, 87, 92, 99] |  | N[27];L[22] |  |  |  | Patient |  |
| 1719 | pt-gfreepio1 |  |  | 768 | 218 | 53% | name+values | 43.49 | [21, 27, 36, 42, 48, 52, 54, 58, 64] |  | A[437] | ABOVE 43% |  |  | Patient |  |
| 1720 | pt-gfrekce | ml/min/173m2 | ml/min/173m2 | 9922 | 3634 | 98% | name+unit+values | 0 | [19, 25, 31, 37, 43, 50, 58, 68, 84] | AF[77,] AM[77,] | N[1228];A[570];L[7972] |  |  |  | Patient |  |
| 1721 | pt-gfrekre |  |  | 5274 | 4884 | 100% | name+values | 2.03 | [46, 56, 63, 69, 75, 80, 84, 89, 95] | AF[59,] | A[1384] |  |  |  | Patient |  |
| 1722 | pt-gfrekys | ml/min/173m2 | ml/min/173m2 | 6944 | 2636 | 85% | name+unit+values | 0 | [12, 16, 21, 26, 32, 39, 48, 60, 79] | AF[60,] AM[60,] | N[20];A[1453];L[3488] |  |  |  | Patient |  |
| 1723 | pt-gfrekys |  |  | 1250 | 798 | 15% | name+values | 26.32 | [22, 30, 38, 46, 52, 60, 68, 77, 94] | AF[60,] AM[60,] | N[247];A[77];L[549] |  |  |  | Patient |  |
| 1724 | s-borabgjt |  |  | 752 | 635 | 100% | name | 100 |  |  | N[7];A[10] | POS 32%, NEG 57% |  |  | Serum |  |
| 1725 | s-borabgv |  |  | 754 | 643 | 70% | name+values | 74.54 | [9, 15, 24, 35, 47, 60, 95, 133, 190] | AF[,10] AM[,10] | N[9];A[255] | ABOVE 13%, BELOW 59% |  |  | Serum |  |
| 1726 | s-borabjt |  |  | 2551 | 2269 | 100% | name | 100 |  |  | N[295];A[10] | POS 7%, NEG 12% |  |  | Serum |  |
| 1727 | s-borabmjt |  |  | 768 | 647 | 100% | name | 100 |  |  | N[7];A[8] | POS 20%, NEG 74% |  |  | Serum |  |
| 1728 | s-borabmv | au/ml | au/ml | 622 | 514 | 58% | name+unit+values | 0 | [3, 5, 7, 9, 12, 15, 18, 29, 50] |  | A[116];H[52] |  |  |  | Serum |  |
| 1729 | s-vrabtu |  |  | 571 | 318 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 1730 | se-urea | mmol/l | mmol/l | 511 | 113 | 93% | name+unit+values | 0 | [3.2, 7.5, 9.9, 11.7, 13.2, 14.9, 16.7, 19.3, 22.3] |  | N[17] |  | Se-Urea |  | Secretion |  |
| 1731 | sprv-laus |  |  | 5452 | 3421 | 100% | name | 100 |  |  | N[650] |  |  |  |  |  |
| 1732 | sprv-lelau |  |  | 7672 | 1743 | 100% | name | 100 |  |  | N[2496] |  |  |  |  |  |
| 1733 | sprv-neula |  |  | 794 | 492 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1734 | strep-a |  |  | 1498 | 1068 | 100% | name | 100 |  |  |  | POS 13%, NEG 84% |  |  |  |  |
| 1735 | sy-gran | % | % | 1467 | 1036 | 66% | name+unit+values | 0.89 | [6, 16, 35, 58, 71, 80, 86, 90, 94] |  | N[8];A[532];H[30] |  |  |  | Synovial fluid |  |
| 1736 | sy-gran |  |  | 760 | 661 | 34% | name+values | 67.5 | [7, 21, 40, 60, 71, 80, 85, 89, 93] | AF[,25] AM[,25] | N[14];A[82] |  |  |  | Synovial fluid |  |
| 1737 | ts-breast |  |  | 1475 | 1384 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  |
| 1738 | u-gran | u/field | u/field | 518 | 431 | 67% | name+unit+values | 5.21 | [0, 0, 0, 1, 1, 1, 1, 2, 6] |  |  |  |  |  | Urine |  |
| 1739 | u-kreat | mmol/l | mmol/l | 2905 | 1917 | 99% | name+unit+values | 0 | [3.6, 4.5, 5.4, 6.2, 7.1, 8.1, 9.4, 11.3, 14] |  | N[2905] |  |  |  | Urine |  |
| 1740 | u-urea | mmol/l | mmol/l | 768 | 476 | 91% | name+unit+values | 0.65 | [64, 79, 98, 117, 141, 175, 219, 280, 356] |  | N[35] |  | U -Urea |  | Urine |  |
| 1741 | u-uricult |  |  | 650 | 237 | 100% | name | 100 |  |  | N[650] |  |  |  | Urine |  |

