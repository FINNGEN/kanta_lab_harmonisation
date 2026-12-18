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
Here is group 59 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2721 | -hdl/kol | % | % | 5342 | 3622 | 100% | name+unit+values | 0 | [21, 25, 28, 31, 34, 37, 40, 44, 49] |  | N[912] |  |  |  |  |  |
| 2722 | -hdl/kol. | % | % | 6937 | 4436 | 100% | name+unit+values | 0 | [21, 25, 29, 32, 35, 38, 41, 46, 51] |  | N[1234] |  |  |  |  |  |
| 2723 | -inrscov |  |  | 3062 | 2109 | 100% | name | 100 |  |  | N[46];A[6] | POS <1%, NEG 3% |  |  |  |  |
| 2724 | -ku72/86 |  |  | 1000 | 857 | 100% | name | 100 |  |  | A[13] | POS 2%, NEG 98% |  |  |  |  |
| 2725 | -mda5 |  |  | 874 | 765 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 2726 | -neuvola1 |  |  | 593 | 420 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 2727 | -nudt15 |  |  | 3128 | 3023 | 100% | name+values | 97.63 | [16, 16, 16, 16, 16, 16, 16, 16, 16] |  | N[1450] |  |  |  |  |  |
| 2728 | ab-o2-vol | % | % | 266987 | 26383 | 96% | name+unit+values | 0 | [11.7, 12.6, 13.3, 14, 14.8, 15.6, 16.4, 17.4, 18.8] | AF[18,23] AM[18,23] MF[18,23] MM[18,23] | N[29317];A[38823];L[170923];H[499] |  |  |  | Arterial blood |  |
| 2729 | ab-o2-vol | vol% | vol% | 1492 | 427 | 1% | name+unit+values | 0 | [11.9, 13.1, 14.1, 15, 15.7, 16.5, 17.4, 18.4, 19.7] | AF[16,23] AM[16,23] | A[795] |  |  |  | Arterial blood |  |
| 2730 | ab-o2-vol |  |  | 9286 | 1920 | 3% | name | 99.5 |  | AF[15,23] AM[15,23] | N[28];A[4867] |  |  |  | Arterial blood |  |
| 2731 | audit |  |  | 826 | 730 | 67% | name+values | 4.12 | [0, 1, 1, 2, 3, 4, 4, 6, 8] |  | N[132] | BELOW <1% |  |  |  |  |
| 2732 | b-auria10 |  |  | 1807 | 1774 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 2733 | b-molbiol |  |  | 592 | 380 | 100% | name | 100 |  |  | N[30] |  |  |  | Blood |  |
| 2734 | b-myrkkyv |  |  | 653 | 478 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 2735 | b-nrbc | /100leuk | /100leuk | 1164 | 349 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  |  |  |  |  | Blood |  |
| 2736 | b-sopkoe |  |  | 707 | 293 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 2737 | bioneuvola |  |  | 2832 | 2695 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 2738 | bm-molbiol |  |  | 2435 | 1084 | 100% | name | 100 |  |  | N[151] |  |  |  | Bone marrow |  |
| 2739 | cu-vm | ml | ml | 2756 | 1051 | 77% | name+unit+values | 0.07 | [297, 375, 450, 524, 604, 682, 783, 909, 1100] |  | N[461] |  |  |  | Collected urine |  |
| 2740 | cu-vm |  |  | 828 | 599 | 23% | name+values | 11.47 | [282, 375, 448, 517, 596, 673, 789, 938, 1165] |  | N[710] |  |  |  | Collected urine |  |
| 2741 | du-vm | ml | ml | 866 | 478 | 92% | name+unit+values | 0 | [1036, 1280, 1530, 1739, 1930, 2161, 2399, 2690, 3031] |  | N[62] |  |  |  | 24-hour urine |  |
| 2742 | e-luov-vr |  |  | 538 | 416 | 100% | name | 100 |  |  | N[197] |  |  |  | Erythrocyte | Staining |
| 2743 | e-rdw(ko) | % | % | 509 | 414 | 100% | name+unit+values | 0 | [12, 12, 13, 13, 13, 13, 13, 14, 14] |  | N[488];A[21] |  |  |  | Erythrocyte |  |
| 2744 | fl-fluor |  |  | 2060 | 1445 | 100% | name | 100 |  |  |  |  |  |  | Vaginal discharge |  |
| 2745 | hdl/kol | % | % | 229219 | 49629 | 99% | name+unit+values | 0 | [21, 25, 28, 30, 33, 35, 38, 42, 47] |  | N[23298] |  |  |  |  |  |
| 2746 | hdl/kol |  |  | 2193 | 2047 | 1% | name | 100 |  |  | N[7] |  |  |  |  |  |
| 2747 | hdl/kol. | % | % | 20997 | 15359 | 99% | name+unit+values | 0 | [23, 27, 30, 33, 36, 39, 42, 45, 50] |  |  |  |  |  |  |  |
| 2748 | ku72/86 |  |  | 1514 | 1335 | 100% | name | 100 |  |  |  | POS <1%, NEG 90% |  |  |  |  |
| 2749 | li-muutsol |  |  | 944 | 819 | 70% | name | 100 |  | AF[0,1] AM[0,1] |  |  |  |  | Cerebrospinal fluid |  |
| 2750 | luusto-is | u/l | u/l | 1056 | 929 | 94% | name+unit+values | 0 | [25, 31, 37, 43, 49, 57, 66, 79, 105] | AF[,66] AM[,77] | A[294] |  |  |  |  | Isoenzymes |
| 2751 | mda5 |  |  | 1433 | 1286 | 100% | name | 100 |  |  | N[26] | NEG 91% |  |  |  |  |
| 2752 | mers-cov |  |  | 619 | 441 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  |
| 2753 | muut,3-osa | % | % | 3042 | 2440 | 100% | name+unit+values | 0 | [3.4, 3.8, 4.2, 4.5, 4.8, 5.2, 5.6, 6.1, 7.1] | AF[2,17] AM[2,17] MF[2,17] | N[2976];L[6];H[21] |  |  |  |  |  |
| 2754 | neuvola1 |  |  | 12334 | 7694 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 2755 | neuvolanäy |  |  | 1938 | 1258 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 2756 | p-lupusak. |  |  | 6637 | 5093 | 100% | name | 100 |  |  | N[2639];A[27] | POS 8%, NEG 75% |  |  | Plasma |  |
| 2757 | pt-audio |  |  | 661 | 601 | 100% | name | 100 |  |  | N[60] |  |  |  | Patient |  |
| 2758 | pt-audio-1 |  |  | 1337 | 1181 | 98% | name | 97.31 |  |  |  |  |  |  | Patient |  |
| 2759 | pt-kudsop |  |  | 614 | 604 | 100% | name | 100 |  |  | N[442] |  |  |  | Patient |  |
| 2760 | pt-luustog |  |  | 1368 | 902 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 2761 | pt-luutih2 |  |  | 1701 | 1419 | 100% | name | 100 |  |  | N[201] |  |  |  | Patient |  |
| 2762 | pt-luutil2 |  |  | 1790 | 1495 | 100% | name | 100 |  |  | N[97] |  |  |  | Patient |  |
| 2763 | pt-uvb |  |  | 831 | 43 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 2764 | pujo |  |  | 649 | 625 | 80% | name+values | 81.51 | [0, 0.4, 0.49, 0.63, 0.81, 1, 1.4, 2.3, 4] | AF[,0.35] AM[,0.35] | N[14];A[104] | BELOW 82% |  |  |  |  |
| 2765 | s-kuab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | POS 1%, NEG 98% |  |  | Serum | Qualitative test (also semi-quantitative) |
| 2766 | s-kubico |  |  | 571 | 495 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 2767 | s-kudosab |  |  | 1068 | 989 | 100% | name | 100 |  |  |  | NEG <1% |  |  | Serum |  |
| 2768 | s-mda5-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] | NEG 99% |  |  | Serum | Qualitative test (also semi-quantitative) |
| 2769 | s-prlbio | mu/l | mu/l | 2635 | 1850 | 94% | name+unit+values | 0 | [126, 173, 214, 264, 328, 422, 544, 727, 1284] |  | N[617] |  |  |  | Serum |  |
| 2770 | s-pujospe | u/ml | u/ml | 646 | 624 | 67% | name+unit+values | 12.85 | [0.01, 0.02, 0.04, 0.1, 0.16, 0.29, 0.52, 1.06, 2.28] |  | A[136] |  |  |  | Serum |  |
| 2771 | s-pähcome |  |  | 842 | 798 | 100% | name | 100 |  |  | N[455] |  |  |  | Serum |  |
| 2772 | s-ruocome | u/ml | u/ml | 803 | 764 | 71% | name+unit+values | 0 | [0.02, 0.03, 0.04, 0.05, 0.08, 0.12, 0.2, 0.36, 1.26] |  | N[548];A[13];H[150] |  |  |  | Serum |  |
| 2773 | s-ruokaer | u/ml | u/ml | 1309 | 1256 | 60% | name+unit+values | 0 | [0.03, 0.03, 0.04, 0.06, 0.08, 0.11, 0.17, 0.29, 0.69] | AF[,0.35] AM[0,0.35] MF[,0.35] MM[,0.35] | N[111];A[155];H[80] |  |  |  | Serum |  |
| 2774 | s-ruokaer |  |  | 870 | 825 | 40% | name+values | 72.87 | [0.02, 0.03, 0.04, 0.07, 0.09, 0.14, 0.2, 0.42, 1.26] | AF[0,0.35] AM[0,0.35] MF[0,0.35] | N[35];A[17];H[47] | ABOVE 1%, BELOW 64% |  |  | Serum |  |
| 2775 | sy-muutsol | % | % | 994 | 701 | 31% | name+unit+values | 33.4 | [0, 0, 0, 1, 2, 3, 4, 7, 12] |  |  |  |  |  | Synovial fluid |  |
| 2776 | sy-muutsol |  |  | 2247 | 1629 | 69% | name+values | 94.26 | [0, 0, 1, 1, 2, 3, 4, 7, 11] |  | N[10] |  |  |  | Synovial fluid |  |
| 2777 | ts-tupa15 |  |  | 583 | 526 | 71% | name | 100 |  |  |  |  |  |  | Tissue |  |
| 2778 | u-huum-ct |  |  | 1657 | 230 | 100% | name | 100 |  |  |  |  |  |  | Urine | Confirmation, confirmatory test |
| 2779 | u-huum-su |  |  | 1135 | 132 | 100% | name | 100 |  |  | N[381] |  |  |  | Urine |  |
| 2780 | u-huumoct |  |  | 1578 | 862 | 100% | name | 100 |  |  | N[761] |  |  |  | Urine |  |
| 2781 | u-huumtof |  |  | 2561 | 691 | 100% | name | 100 |  |  | N[232] | NEG 23% |  |  | Urine |  |
| 2782 | u-liuskakokeet |  |  | 11368 | 6654 | 100% | name | 100 |  |  | N[8] |  |  |  | Urine |  |
| 2783 | u-muulier | e6/l | e6/l | 11538 | 4271 | 93% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.13, 0.14, 0.41] | AF[,1] AM[,1] | N[1277];A[850] |  |  |  | Urine |  |
| 2784 | u-muulier |  |  | 846 | 607 | 7% | name+values | 36.52 | [0, 0, 0, 0, 0, 0, 0, 0, 0.13] | AF[,1] AM[,1] | N[477];A[78] |  |  |  | Urine |  |
| 2785 | u-seulonta(liuskakoe) |  |  | 10775 | 4775 | 100% | name | 100 |  |  |  |  |  |  | Urine |  |
| 2786 | vb-o2-vol | % | % | 17383 | 5626 | 100% | name+unit+values | 0.01 | [7, 8.4, 9.3, 10.1, 10.8, 11.5, 12.4, 13.6, 15.7] | AF[13,18] AM[13,18] MM[13,18] | N[3442];A[252];L[12847];H[636] |  |  |  | Venous blood |  |
| 2787 | zb-o2-vol | % | % | 4877 | 736 | 80% | name+unit+values | 0 | [7.3, 8.3, 9, 9.6, 10.2, 10.9, 11.5, 12.4, 13.5] | AF[13,18] AM[13,18] | N[73];A[3771];L[80] |  |  |  | Central blood |  |
| 2788 | zb-o2-vol |  |  | 1067 | 145 | 18% | name | 100 |  |  |  |  |  |  | Central blood |  |

