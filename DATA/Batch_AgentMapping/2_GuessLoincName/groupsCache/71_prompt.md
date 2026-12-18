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
Here is group 71 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3334 | li-mypnab |  |  | 663 | 594 | 100% | name | 100 |  |  | N[16] |  | Li-Mycoplasma pneumoniae, vasta-aineet |  | Cerebrospinal fluid |  |
| 3335 | li-mypnabg |  |  | 1340 | 1208 | 98% | name | 100 |  |  | N[29] | NEG 21%, BELOW 76% | Li-Mycoplasma pneumoniae, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 3336 | li-mypnabm |  |  | 1363 | 1230 | 100% | name | 100 |  |  | N[28] | NEG 98% | Li-Mycoplasma pneumoniae, IgM-vasta-aineet |  | Cerebrospinal fluid |  |
| 3337 | s-allige | u/ml | u/ml | 1771 | 666 | 38% | name+unit+values | 0 | [0.12, 0.18, 0.31, 0.5, 0.83, 1.38, 2.4, 4.5, 12] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[33];A[12];H[1055] |  | S -Allergeeni, IgE-vasta-aineet |  | Serum |  |
| 3338 | s-allige |  |  | 2885 | 2256 | 62% | name | 100 |  | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[152] | NEG 2%, ABOVE <1%, BELOW 66% | S -Allergeeni, IgE-vasta-aineet |  | Serum |  |
| 3339 | s-chpnab |  |  | 8967 | 7412 | 100% | name | 100 |  |  | N[1212];A[37] | NEG <1% | S -Chlamydia pneumoniae, vasta-aineet |  | Serum |  |
| 3340 | s-chpnaba | u/ml | u/ml | 1789 | 1562 | 40% | name+unit+values | 0 | [0.1, 5.9, 7.8, 10.1, 13, 16.3, 20.3, 29.2, 45] | AF[,18] AM[,18] | N[368];A[80];H[589] |  | S -Chlamydia pneumoniae, IgA-vasta-aineet |  | Serum |  |
| 3341 | s-chpnaba |  |  | 2375 | 2210 | 53% | name+values | 71.79 | [2.2, 2.6, 3.1, 3.5, 4, 4.7, 5.4, 6.4, 8.4] |  | N[344];A[6];H[60] | POS 2%, NEG 11%, ABOVE <1%, BELOW 55% | S -Chlamydia pneumoniae, IgA-vasta-aineet |  | Serum |  |
| 3342 | s-chpnabg | eiu | eiu | 2033 | 1866 | 23% | name+unit+values | 0 | [44, 51, 59, 70, 81, 95, 112, 140, 182] |  | N[286];A[26];H[222] |  | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  |
| 3343 | s-chpnabg | u/ml | u/ml | 2940 | 2590 | 33% | name+unit+values | 0 | [6.4, 9.7, 12.9, 18.2, 32, 48, 64, 88, 160.9] | AF[,18] AM[,18] | N[213];A[99];H[1524] |  | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  |
| 3344 | s-chpnabg |  |  | 2860 | 2698 | 33% | name | 100 |  | AF[0,10] | N[388];A[31];H[20] | NEG 11%, ABOVE 8%, BELOW 77% | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  |
| 3345 | s-chpnabm | index | index | 953 | 845 | 11% | name+unit+values | 0 | [0.05, 0.06, 0.08, 0.09, 0.11, 0.13, 0.16, 0.2, 0.28] | AF[,0.9] AM[,0.9] MM[,0.9] | N[543];H[9] |  | S -Chlamydia pneumoniae, IgM-vasta-aineet |  | Serum |  |
| 3346 | s-chpnabm |  |  | 7775 | 6997 | 89% | name+values | 82.59 | [0.1, 0.14, 0.2, 0.29, 0.64, 2.9, 3.9, 5.2, 7.5] | AF[,0.9] AM[,0.9] | N[954];A[23];H[95] | POS <1%, NEG 62%, BELOW 18% | S -Chlamydia pneumoniae, IgM-vasta-aineet |  | Serum |  |
| 3347 | s-haspähe | u/ml | u/ml | 789 | 751 | 82% | name+unit+values | 0.13 | [0, 0.01, 0.01, 0.06, 0.3, 1.21, 2.95, 7.16, 18] | AF[,0.35] | N[360];A[95];H[290] |  | S -Hasselpähkinä (f17), IgE-vasta-aineet |  | Serum |  |
| 3348 | s-hevohie | u/ml | u/ml | 3754 | 3462 | 44% | name+unit+values | 2.85 | [0, 0.01, 0.02, 0.05, 0.12, 0.24, 0.54, 1.3, 4.32] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1641];A[409];H[806] |  | S -Hevosen hilse (e3), IgE-vasta-aineet |  | Serum |  |
| 3349 | s-hevohie |  |  | 4753 | 4556 | 56% | name+values | 95.41 | [0, 0.1, 0.18, 0.36, 0.61, 0.95, 1.49, 3.04, 9.53] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1022];A[60];H[61] | NEG <1%, ABOVE <1%, BELOW 89% | S -Hevosen hilse (e3), IgE-vasta-aineet |  | Serum |  |
| 3350 | s-kisshie | u/ml | u/ml | 4568 | 4215 | 51% | name+unit+values | 1.6 | [0, 0.02, 0.1, 0.24, 0.55, 1.19, 2.39, 5, 13.3] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1305];A[779];H[1534] |  | S -Kissan hilse (e1), IgE-vasta-aineet |  | Serum |  |
| 3351 | s-kisshie |  |  | 4310 | 4149 | 48% | name+values | 91.9 | [0, 0.09, 0.24, 0.48, 0.87, 1.75, 3.72, 6.87, 16.9] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[869];A[147];H[89] | NEG 6%, ABOVE 1%, BELOW 78% | S -Kissan hilse (e1), IgE-vasta-aineet |  | Serum |  |
| 3352 | s-koirhie | u/ml | u/ml | 4550 | 4202 | 52% | name+unit+values | 1.56 | [0.02, 0.06, 0.12, 0.21, 0.37, 0.75, 1.54, 3.45, 8.9] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1345];A[680];H[1452] |  | S- Koiran hilse (e5), IgE-vasta-aineet |  | Serum |  |
| 3353 | s-koirhie |  |  | 4176 | 4026 | 48% | name+values | 91.38 | [0.02, 0.11, 0.21, 0.35, 0.57, 1.09, 1.95, 3.7, 8.42] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[791];A[143];H[75] | NEG 7%, ABOVE 1%, BELOW 77% | S- Koiran hilse (e5), IgE-vasta-aineet |  | Serum |  |
| 3354 | s-koivue | u/ml | u/ml | 7385 | 6356 | 59% | name+unit+values | 0.01 | [0.01, 0.04, 0.15, 0.51, 1.35, 3.1, 6.79, 14.4, 33.8] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1423];A[1769];H[2840] |  | S -Koivun siitepöly (t3), IgE-vasta-aineet |  | Serum |  |
| 3355 | s-koivue |  |  | 5118 | 4895 | 41% | name+values | 86.58 | [0.01, 0.1, 0.36, 0.97, 2.07, 4.17, 8.29, 16.2, 34.3] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[874];A[434];H[328] | NEG <1%, ABOVE 6%, BELOW 67% | S -Koivun siitepöly (t3), IgE-vasta-aineet |  | Serum |  |
| 3356 | s-maapähe | u/ml | u/ml | 2112 | 1781 | 44% | name+unit+values | 0.76 | [0.01, 0.02, 0.04, 0.09, 0.17, 0.33, 0.62, 1.45, 4.6] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[682];A[349];H[435] |  | S -Maapähkinä (f13), IgE-vasta-aineet |  | Serum |  |
| 3357 | s-maapähe |  |  | 2673 | 2584 | 56% | name+values | 94.01 | [0.03, 0.09, 0.13, 0.22, 0.3, 0.48, 0.8, 1.59, 3.53] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[548];A[49];H[45] | NEG 10%, ABOVE <1%, BELOW 72% | S -Maapähkinä (f13), IgE-vasta-aineet |  | Serum |  |
| 3358 | s-maitoe | u/ml | u/ml | 1378 | 1163 | 35% | name+unit+values | 0.73 | [0.02, 0.08, 0.14, 0.24, 0.35, 0.49, 0.77, 1.37, 5.65] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[232];A[316];H[338] |  | S -Maito (f2), IgE-vasta-aineet |  | Serum |  |
| 3359 | s-maitoe |  |  | 2515 | 2455 | 65% | name+values | 95.11 | [0.02, 0.06, 0.12, 0.21, 0.35, 0.49, 0.6, 0.93, 1.63] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[545];A[29];H[38] | NEG 11%, ABOVE <1%, BELOW 73% | S -Maito (f2), IgE-vasta-aineet |  | Serum |  |
| 3360 | s-munavae | u/ml | u/ml | 1217 | 985 | 32% | name+unit+values | 0.49 | [0.04, 0.12, 0.19, 0.29, 0.39, 0.57, 0.95, 2.19, 12.5] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[206];A[281];H[328] |  | S -Munanvalkuainen (f1), IgE-vasta-aineet |  | Serum |  |
| 3361 | s-munavae |  |  | 2620 | 2551 | 68% | name+values | 96.34 | [0.09, 0.15, 0.25, 0.35, 0.42, 0.51, 0.7, 1.55, 3.14] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[510];A[28];H[26] | NEG 10%, BELOW 76% | S -Munanvalkuainen (f1), IgE-vasta-aineet |  | Serum |  |
| 3362 | s-mypnab |  |  | 20250 | 15326 | 100% | name | 99.94 |  |  | N[3020];A[33] | POS <1%, NEG <1% | S -Mycoplasma pneumoniae, vasta-aineet |  | Serum |  |
| 3363 | s-mypnabg | au/ml | au/ml | 2413 | 2230 | 14% | name+unit+values | 0 | [0.5, 1, 1.6, 2.3, 3.1, 4.6, 6.7, 11, 21] | AF[,10] AM[,10] MF[,10] | N[687];A[36];H[466] |  | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  |
| 3364 | s-mypnabg | eiu | eiu | 9833 | 8233 | 55% | name+unit+values | 0 | [51, 65, 78, 94, 111, 133, 160, 198, 257] | AF[0,45] AM[0,45] MM[,45] | N[1170];A[1580];H[717] |  | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  |
| 3365 | s-mypnabg |  |  | 5173 | 4756 | 29% | name | 100 |  | AF[0,10] AM[0,10] MF[,10] | N[685];A[43] | POS <1%, NEG 6%, ABOVE 10%, BELOW 80% | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  |
| 3366 | s-mypnabm | index | index | 3773 | 3450 | 21% | name+unit+values | 0 | [1.2, 1.8, 2.3, 2.8, 3.4, 4.2, 5.2, 6.9, 9.7] | AF[,10] AM[,10] MF[,10] MM[,10] | N[1221];A[39];H[262] |  | S -Mycoplasma pneumoniae, IgM-vasta-aineet |  | Serum |  |
| 3367 | s-mypnabm | s/co | s/co | 1177 | 1031 | 7% | name+unit+values | 0 | [0.1, 0.1, 0.2, 0.2, 0.3, 0.3, 0.5, 0.6, 1.1] | AF[0,1.1] AM[0,1.1] MM[,1.1] | N[635];A[51];H[49] |  | S -Mycoplasma pneumoniae, IgM-vasta-aineet |  | Serum |  |
| 3368 | s-mypnabm |  |  | 13088 | 11118 | 72% | name | 100 |  | AF[0,1.04] AM[0,1.04] | N[1995];A[212];H[6] | POS 3%, NEG 88%, ABOVE <1%, BELOW 5% | S -Mycoplasma pneumoniae, IgM-vasta-aineet |  | Serum |  |
| 3369 | s-om5glie | u/ml | u/ml | 929 | 874 | 61% | name+unit+values | 6.03 | [0, 0, 0, 0, 0, 0.01, 0.01, 0.02, 0.11] |  | N[392];A[32];H[22] |  | S -Vehnä, rekombinantti (rTri a 19, Omega-5 Gliadin, f416), IgE vasta-aineet |  | Serum |  |
| 3370 | s-om5glie |  |  | 599 | 562 | 39% | name+values | 64.61 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[150] | BELOW 52% | S -Vehnä, rekombinantti (rTri a 19, Omega-5 Gliadin, f416), IgE vasta-aineet |  | Serum |  |
| 3371 | s-pujoe | u/ml | u/ml | 5346 | 4852 | 47% | name+unit+values | 0.02 | [0.01, 0.02, 0.03, 0.06, 0.12, 0.21, 0.37, 0.76, 1.91] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1925];A[582];H[1024] |  | S -Pujon siitepöly (w6), IgE-vasta-aineet |  | Serum |  |
| 3372 | s-pujoe | ucor | ucor | 507 | 407 | 4% | name+unit+values | 0 | [2094, 2252, 2332, 2396, 2482, 2554, 2628, 2743, 2963] |  |  |  | S -Pujon siitepöly (w6), IgE-vasta-aineet |  | Serum |  |
| 3373 | s-pujoe |  |  | 5505 | 5285 | 48% | name+values | 91.28 | [0, 0.02, 0.06, 0.13, 0.25, 0.39, 0.65, 1.1, 2.87] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1142];A[118];H[94] | NEG <1%, BELOW 79% | S -Pujon siitepöly (w6), IgE-vasta-aineet |  | Serum |  |
| 3374 | s-päivke | ucarr | ucarr | 507 | 407 | 100% | name+unit+values | 0 | [310, 348, 365, 381, 405, 425, 453, 482, 537] |  |  |  | S -Päivänkakkaran siitepöly (w7), IgE-vasta-aineet |  | Serum |  |
| 3375 | s-pölyer | u/ml | u/ml | 18126 | 16174 | 76% | name+unit+values | 1.56 | [0.03, 0.04, 0.06, 0.12, 0.29, 0.79, 2.21, 5.9, 15.9] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[4535];A[2581];H[4286] |  | S- Pölyerittely, IgE-vasta-aineet |  | Serum |  |
| 3376 | s-pölyer |  |  | 5792 | 5432 | 24% | name | 100 |  | AF[0,0.35] AM[0,0.35] MF[0,0.35] MM[,0.35] | N[770];A[45];H[28] | NEG 8%, ABOVE 1%, BELOW 80% | S- Pölyerittely, IgE-vasta-aineet |  | Serum |  |
| 3377 | s-pölyerittely,igevasta-aineet | u/ml | u/ml | 789 | 773 | 76% | name+unit+values | 0 | [0.02, 0.03, 0.04, 0.07, 0.13, 0.3, 0.88, 2.66, 8.84] | AF[,0.35] | N[62];A[164] |  |  |  | Serum |  |
| 3378 | s-ranao3e | u/ml | u/ml | 549 | 495 | 81% | name+unit+values | 2.19 | [0, 0, 0, 0.01, 0.02, 0.05, 0.21, 1.21, 9.48] |  | N[91];A[74];H[72] |  | S -Cashewpähkinä, rekombinantti (rAna o 3, f443), IgE vasta-aineet |  | Serum |  |
| 3379 | s-rarah2e | u/ml | u/ml | 928 | 767 | 69% | name+unit+values | 2.37 | [0, 0, 0, 0.01, 0.02, 0.03, 0.16, 1.34, 16.9] |  | N[198];A[115];H[119] |  | S -Maapähkinä, rekombinantti (rAra h 2, f423), IgE vasta-aineet |  | Serum |  |
| 3380 | s-rjugr1e | u/ml | u/ml | 555 | 503 | 83% | name+unit+values | 2.7 | [0, 0, 0, 0.01, 0.01, 0.02, 0.08, 0.56, 8.26] |  | N[116];A[55];H[57] |  | S -Saksanpähkinä, rekombinantti (rJug r 1, f441), IgE vasta-aineet |  | Serum |  |
| 3381 | s-ruok5er | u/ml | u/ml | 1894 | 1826 | 41% | name+unit+values | 1.85 | [0.03, 0.06, 0.1, 0.12, 0.15, 0.19, 0.27, 0.39, 0.77] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[534];A[73];H[240] |  | S- Ruoka-aine-erittely (fx5), IgE-vasta-aineet |  | Serum |  |
| 3382 | s-ruok5er |  |  | 2703 | 2624 | 59% | name+values | 94.89 | [0.07, 0.11, 0.12, 0.16, 0.21, 0.32, 0.37, 0.5, 0.79] | AF[,0.35] AM[,0.35] MM[,0.35] | N[540];A[7];H[10] | NEG 1%, BELOW 70% | S- Ruoka-aine-erittely (fx5), IgE-vasta-aineet |  | Serum |  |
| 3383 | s-soijape | u/ml | u/ml | 596 | 555 | 20% | name+unit+values | 2.52 | [0.01, 0.04, 0.08, 0.12, 0.17, 0.26, 0.37, 0.65, 1.39] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[209];A[42];H[126] |  | S -Soijapapu (f14), IgE-vasta-aineet |  | Serum |  |
| 3384 | s-soijape |  |  | 2459 | 2386 | 80% | name | 98.33 |  | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[491] | NEG 11%, BELOW 83% | S -Soijapapu (f14), IgE-vasta-aineet |  | Serum |  |
| 3385 | s-timotee | u/ml | u/ml | 6591 | 5968 | 58% | name+unit+values | 0.03 | [0.01, 0.04, 0.16, 0.38, 0.73, 1.5, 3.02, 6.02, 15] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1257];A[1506];H[2442] |  | S -Timotein siitepöly (g6), IgE-vasta-aineet |  | Serum |  |
| 3386 | s-timotee |  |  | 4815 | 4624 | 42% | name+values | 86.79 | [0.02, 0.13, 0.38, 0.74, 1.15, 1.95, 3.47, 6.65, 16.5] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[896];A[286];H[233] | NEG <1%, ABOVE 1%, BELOW 71% | S -Timotein siitepöly (g6), IgE-vasta-aineet |  | Serum |  |
| 3387 | s-turskae | u/ml | u/ml | 773 | 693 | 23% | name+unit+values | 1.55 | [0, 0, 0, 0.01, 0.01, 0.02, 0.06, 0.18, 1.43] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[256];A[64];H[60] |  | S -Turska (f3), IgE-vasta-aineet |  | Serum |  |
| 3388 | s-turskae |  |  | 2632 | 2552 | 77% | name | 97.83 |  | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[661];A[10];H[8] | NEG 11%, BELOW 75% | S -Turska (f3), IgE-vasta-aineet |  | Serum |  |
| 3389 | s-vehnäe | u/ml | u/ml | 889 | 836 | 28% | name+unit+values | 2.47 | [0.02, 0.06, 0.11, 0.15, 0.21, 0.3, 0.48, 0.83, 1.8] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[249];A[97];H[191] |  | S -Vehnäjauho (f4), IgE-vasta-aineet |  | Serum |  |
| 3390 | s-vehnäe |  |  | 2324 | 2251 | 72% | name+values | 97.2 | [0.04, 0.11, 0.14, 0.18, 0.21, 0.32, 0.47, 0.73, 2.25] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[507];A[12];H[9] | NEG 12%, BELOW 81% | S -Vehnäjauho (f4), IgE-vasta-aineet |  | Serum |  |

