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
Here is group 58 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2654 | ab-aktuaalibikarbonaatti | mmol/l | mmol/l | 18272 | 5665 | 100% | name+unit+values | 0 | [19, 21, 22.7, 24, 24.9, 25.9, 27, 28.2, 31] | AF[21,28] AM[21,28] | N[4488];A[4675];L[808];H[878] |  |  |  | Arterial blood |  |
| 2655 | ab-bikarbonaatti | mmol/l | mmol/l | 848 | 480 | 99% | name+unit+values | 0 | [18.9, 21, 22, 23.5, 24.3, 25, 27, 28, 31] |  | A[113];L[177];H[236] |  |  |  | Arterial blood |  |
| 2656 | ab-hco3 | mmol/l | mmol/l | 5989 | 2456 | 97% | name+unit+values | 0 | [20.6, 22.3, 23.5, 24.5, 25.2, 26, 27.1, 28.9, 31.8] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | A[3195] |  |  | Bikarbonaatti | Arterial blood |  |
| 2657 | ab-laktaat | mmol/l | mmol/l | 5664 | 2554 | 94% | name+unit+values | 0.9 | [0.6, 0.7, 0.9, 1, 1.1, 1.3, 1.6, 1.9, 2.7] | AM[0.5,1.6] | A[1688] |  |  | Laktaatti; -Laktaatti | Arterial blood |  |
| 2658 | ab-laktaatti | mmol/l | mmol/l | 653 | 403 | 98% | name+unit+values | 0 | [0.6, 0.7, 0.8, 1, 1.1, 1.3, 1.6, 2, 3] |  | L[90];H[154] |  |  |  | Arterial blood |  |
| 2659 | ab-standardibikarbonaatti | mmol/l | mmol/l | 5929 | 2824 | 99% | name+unit+values | 0 | [19.8, 21.8, 23, 23.8, 24.5, 25.3, 26, 27.1, 28.9] | AF[22,26] AM[22,26] | N[1839];A[2198];L[401];H[452] |  |  |  | Arterial blood |  |
| 2660 | ap-lakt | mmol/l | mmol/l | 1456 | 704 | 99% | name+unit+values | 0 | [0.7, 0.8, 0.97, 1.1, 1.3, 1.5, 1.8, 2.3, 3.2] | AF[0.5,1.6] AM[0.5,1.6] | A[539] |  |  |  |  |  |
| 2661 | ap-laktaat | mmol/l | mmol/l | 49219 | 10416 | 99% | name+unit+values | 0.02 | [0.7, 0.8, 0.9, 1, 1.2, 1.3, 1.6, 1.9, 2.6] | AF[0.5,1.6] AM[0.5,1.6] MF[0.5,1.6] MM[0.5,1.6] | A[10523];L[126];H[2759] |  |  | Laktaatti; -Laktaatti |  |  |
| 2662 | ap-laktaatti | mmol/l | mmol/l | 5262 | 2303 | 99% | name+unit+values | 0 | [0.6, 0.7, 0.8, 1, 1.1, 1.3, 1.5, 1.9, 2.9] | AF[0.5,1.6] AM[0.5,1.6] | N[2519];A[954];L[31];H[561] |  |  |  |  |  |
| 2663 | b-co | ug/l | ug/l | 4409 | 2035 | 89% | name+unit+values | 0.02 | [0.6, 0.8, 1.1, 1.4, 1.9, 2.8, 4.2, 6.6, 11] | AF[0.5,3.9] AM[0.5,3.9] | N[300];A[2032];H[312] |  | B -Koboltti |  | Blood |  |
| 2664 | b-co |  |  | 540 | 439 | 11% | name+values | 83.7 | [0.9, 1, 1, 1.1, 1.6, 2, 3.1, 4.1, 6] | AF[0.5,3.9] AM[0.5,3.9] | N[120];A[142];H[21] | BELOW 68% | B -Koboltti |  | Blood |  |
| 2665 | b-hco3 | mmol/l | mmol/l | 3017 | 650 | 96% | name+unit+values | 0 | [18.9, 20.7, 22, 23, 23.9, 25, 26.1, 27.5, 30.2] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | A[1583] |  |  | Bikarbonaatti | Blood |  |
| 2666 | cb-bikarbonaatti | mmol/l | mmol/l | 754 | 304 | 98% | name+unit+values | 0 | [19, 21, 23, 23.5, 24.3, 25.1, 27, 29, 33] |  | A[196];L[67];H[139] |  |  |  | Capillary blood |  |
| 2667 | cb-hco3 | mmol/l | mmol/l | 6213 | 2023 | 99% | name+unit+values | 0 | [18.4, 20.3, 21.9, 23, 24, 25, 26.5, 28, 32] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | A[3953] |  |  | Bikarbonaatti | Capillary blood |  |
| 2668 | cb-laktaat | mmol/l | mmol/l | 12061 | 6482 | 98% | name+unit+values | 1.64 | [0.9, 1.1, 1.2, 1.4, 1.5, 1.7, 2, 2.3, 2.9] | AF[0.5,1.6] AM[0.5,1.6] MF[0.5,1.6] MM[0.5,1.6] | A[4919];H[252] |  |  | Laktaatti; -Laktaatti | Capillary blood |  |
| 2669 | cb-standardibikarbonaatti | mmol/l | mmol/l | 15822 | 6592 | 99% | name+unit+values | 0 | [20, 22.1, 23.3, 24.1, 24.9, 25.6, 26.5, 27.8, 30.1] | AF[22,26] AM[22,26] MF[22,26] | N[7019];A[8208];L[56];H[148] |  |  |  | Capillary blood |  |
| 2670 | du-oksal | umol/24h | umol/24h | 794 | 535 | 78% | name+unit+values | 0 | [157, 212, 253, 290, 330, 371, 429, 504, 636] | AF[46,353] AM[80,502] | N[252];A[177];H[78] |  | dU-Oksalaatti |  | 24-hour urine |  |
| 2671 | fb-folaat | nmol/l | nmol/l | 2987 | 2572 | 84% | name+unit+values | 0.03 | [138, 182, 234, 297, 359, 419, 481, 547, 647] | AF[150,] AM[280,] | N[156];A[10];L[13] |  | fB-Folaatti |  | Fasting blood; Foreign body / implant |  |
| 2672 | fb-folaat |  |  | 581 | 533 | 16% | name+values | 54.04 | [233, 280, 323, 359, 386, 419, 470, 544, 641] |  | N[255];A[9] | ABOVE 2%, BELOW 5% | fB-Folaatti |  | Fasting blood; Foreign body / implant |  |
| 2673 | fe-folaat | nmol/l | nmol/l | 103929 | 69609 | 83% | name+unit+values | 0.17 | [342, 435, 540, 687.5, 910, 1220, 1518, 1799, 2234] | AF[285,1475] AM[285,1475] MF[285,1475] MM[640,2854] | N[4382];A[11569];AA[48];L[352];H[2593];HH[166] |  | fE-Folaatti |  | Fasting erythrocyte |  |
| 2674 | fe-folaat |  |  | 21403 | 15148 | 17% | name | 100 |  | AF[285,1475] AM[285,1475] | N[572];A[1646];L[43];H[121];HH[26] | ABOVE 8%, BELOW <1% | fE-Folaatti |  | Fasting erythrocyte |  |
| 2675 | fp-folaat | nmol/l | nmol/l | 855 | 701 | 97% | name+unit+values | 0 | [7.5, 10.4, 12.6, 14.9, 18.1, 22, 28.5, 36, 45.4] | AF[7,40] AM[7,40] | N[39];A[270] |  | fP-Folaatti |  | Fasting plasma |  |
| 2676 | fp-fosfaatti | mmol/l | mmol/l | 1954 | 515 | 91% | name+unit+values | 0 | [0.81, 0.93, 1.02, 1.1, 1.18, 1.28, 1.4, 1.53, 1.74] | AM[0.71,1.23] | A[816] |  |  |  | Fasting plasma |  |
| 2677 | fp-kol-paketti |  |  | 1281 | 1078 | 100% | name | 100 |  |  | N[1281] |  |  |  | Fasting plasma |  |
| 2678 | fp-laktaat | mmol/l | mmol/l | 308301 | 33918 | 99% | name+unit+values | 0.01 | [0.5, 0.7, 0.8, 0.9, 1, 1.2, 1.4, 1.7, 2.3] | AF[0.5,2.2] AM[0.5,2.2] MF[0.5,2.2] MM[0.5,2.2] | N[241598];A[4579];L[13925];H[30092];HH[11] |  | fP-Laktaatti |  | Fasting plasma |  |
| 2679 | fp-laktaat |  |  | 1661 | 854 | 1% | name | 100 |  | AF[0.5,2.2] AM[0.5,2.2] | N[1248];A[20] | BELOW <1% | fP-Laktaatti |  | Fasting plasma |  |
| 2680 | fp-laktaatti | mmol/l | mmol/l | 2461 | 1401 | 100% | name+unit+values | 0 | [0.8, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2.1, 2.7] | AF[0.5,2.2] AM[0.5,2.2] MM[0.5,2.2] | A[449] |  |  |  | Fasting plasma |  |
| 2681 | fs-folaat | nmol/l | nmol/l | 222038 | 131118 | 93% | name+unit+values | 0.05 | [7.4, 9.6, 11.7, 14, 16.9, 20.8, 26.1, 33.5, 43.6] | AF[7,46] AM[7,42.4] MF[8,40] MM[8,40] | N[82438];A[13733];L[8108];H[777];HH[10] |  | fS-Folaatti |  | Fasting serum |  |
| 2682 | fs-folaat |  |  | 16017 | 12769 | 7% | name | 100 |  | AF[8,] AM[8,42.4] MF[8,] MM[8,] | N[5944];A[1519];L[981];H[171] | ABOVE 64%, BELOW 12% | fS-Folaatti |  | Fasting serum |  |
| 2683 | fs-folaatti | nmol/l | nmol/l | 12083 | 10199 | 91% | name+unit+values | 0 | [6.9, 8.9, 11, 13.4, 16.6, 21, 27.7, 36.8, 48.5] | AF[7,] AM[7,] | N[5521];A[911];L[426] |  |  |  | Fasting serum |  |
| 2684 | fs-folaatti |  |  | 1244 | 1084 | 9% | name | 100 |  | AF[7,] AM[7,] | N[256];A[252] | ABOVE 60%, BELOW 20% |  |  | Fasting serum |  |
| 2685 | li-laktaat | mmol/l | mmol/l | 4275 | 3525 | 92% | name+unit+values | 0.26 | [1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.2, 2.5, 3.3] | AF[0.6,2.7] AM[0.6,2.7] | N[295];A[503];H[16] |  | Li-Laktaatti |  | Cerebrospinal fluid |  |
| 2686 | lipidipaketti |  |  | 672 | 574 | 100% | name | 100 |  |  | N[631] |  |  |  |  |  |
| 2687 | mb-laktaat | mmol/l | mmol/l | 2454 | 51 | 94% | name+unit | 0 |  |  |  |  |  | Laktaatti; -Laktaatti |  |  |
| 2688 | metaboliapaketti |  |  | 2990 | 2400 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 2689 | p-aktuaalinenbikarbonaatti | mmol/l | mmol/l | 1912 | 905 | 100% | name+unit+values | 0 | [21, 23, 25, 26, 27, 28, 29, 30, 33] |  |  |  |  |  | Plasma |  |
| 2690 | p-hco3 | mmol/l | mmol/l | 303605 | 33439 | 100% | name+unit+values | 0.22 | [20, 22, 23, 24, 25, 26, 27, 28, 30] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | N[154018];A[16929] |  |  | Bikarbonaatti | Plasma |  |
| 2691 | p-hco3 |  |  | 1402 | 949 | 0% | name+values | 57.7 | [20.2, 21.9, 23.4, 25, 25.8, 27, 28.4, 30.7, 34.2] | AF[22,27] AM[22,27] | N[38];A[355] |  |  | Bikarbonaatti | Plasma |  |
| 2692 | p-laktaat | mmol/l | mmol/l | 21538 | 7392 | 99% | name+unit+values | 0 | [0.7, 0.9, 1, 1.1, 1.3, 1.5, 1.7, 2.1, 2.7] | AF[0.6,2.4] AM[0.6,2.4] MF[0.6,2.4] MM[0.6,2.4] | A[2165];L[120];H[1017] |  |  | Laktaatti; -Laktaatti | Plasma |  |
| 2693 | p-laktaatti | mmol/l | mmol/l | 18054 | 6560 | 100% | name+unit+values | 0 | [0.7, 0.9, 1, 1.1, 1.3, 1.5, 1.7, 2.1, 2.7] | AF[0.6,2.4] AM[0.6,2.4] MF[0.6,2.4] MM[0.6,2.4] | N[9440];A[1906];L[154];H[849] |  |  |  | Plasma |  |
| 2694 | p-uraat | mmol/l | mmol/l | 2952 | 1329 | 1% | name+unit+values | 0 | [244, 281, 311, 339, 363, 389, 418, 451, 503] | AF[155,400] AM[230,480] | N[1312];A[468];L[31];H[195] |  | P -Uraatti |  | Plasma |  |
| 2695 | p-uraat | umol/l | umol/l | 277115 | 96885 | 97% | name+unit+values | 0.01 | [227, 268, 300, 329, 358, 389, 423, 466, 529] | AF[155,400] AM[230,480] MF[120,330] MM[120,330] | N[51270];A[54357];L[3937];H[24435] |  | P -Uraatti |  | Plasma |  |
| 2696 | p-uraat |  |  | 4785 | 3083 | 2% | name | 100 |  | AF[155,400] AM[230,480] MF[120,330] MM[120,330] | N[101];A[860];L[134] | BELOW 10% | P -Uraatti |  | Plasma |  |
| 2697 | p-uraatti | umol/l | umol/l | 9913 | 6108 | 88% | name+unit+values | 0.03 | [232, 269, 298, 324, 351, 380, 411, 453, 512] | AF[155,400] AM[230,480] | N[881];A[2340];L[23];H[242] |  |  |  | Plasma |  |
| 2698 | p-uraatti |  |  | 1325 | 1139 | 12% | name+values | 49.43 | [229, 259, 288, 318, 343, 368, 398, 430, 495] | AF[155,400] AM[230,480] | N[522];A[143];H[16] |  |  |  | Plasma |  |
| 2699 | pf-laktaat | mmol/l | mmol/l | 996 | 774 | 92% | name+unit+values | 0.8 | [1.22, 1.5, 1.8, 2.2, 2.7, 3.3, 4.16, 5.5, 8.14] |  | N[25];A[332];H[33] |  |  | Laktaatti; -Laktaatti | Pleural fluid |  |
| 2700 | s-b12-akt | pmol/l | pmol/l | 3424 | 1989 | 91% | name+unit+values | 0 | [63, 78, 92, 104, 118, 133, 148, 171, 210] | AF[50,] AM[50,] | A[129] |  |  |  | Serum |  |
| 2701 | s-ca(akt) | mmol/l | mmol/l | 98737 | 23109 | 99% | name+unit+values | 0.52 | [1.11, 1.16, 1.18, 1.2, 1.22, 1.24, 1.25, 1.27, 1.31] | AF[1.2,1.35] AM[1.2,1.35] MF[1.2,1.35] MM[1.2,1.35] | N[621];A[37144] |  |  |  | Serum |  |
| 2702 | s-ca(akt) |  |  | 1035 | 762 | 1% | name | 100 |  | AF[1.2,1.35] AM[1.2,1.35] | A[22] |  |  |  | Serum |  |
| 2703 | s-ca-akt | mmol/l | mmol/l | 5289 | 2755 | 100% | name+unit+values | 0 | [1.17, 1.2, 1.21, 1.23, 1.24, 1.25, 1.26, 1.28, 1.32] | AF[1,1.5] AM[1,1.5] | A[54] |  |  |  | Serum |  |
| 2704 | s-uraat | umol/l | umol/l | 39564 | 25316 | 99% | name+unit+values | 0 | [237, 269, 293, 316, 340, 363, 390, 425, 474] | AF[155,400] AM[230,480] | N[9160];A[261];L[470];H[5551] |  | S -Uraatti |  | Serum |  |
| 2705 | s-uraatti | umol/l | umol/l | 625 | 547 | 94% | name+unit+values | 0 | [233, 258, 279, 298, 318, 345, 368, 403, 449] | AF[155,400] AM[230,480] | N[536];A[89] |  |  |  | Serum |  |
| 2706 | s-valpr | umol/l | umol/l | 38022 | 6715 | 96% | name+unit+values | 0.07 | [217, 280, 328, 368, 405, 443, 484, 530, 598] | AF[340,700] AM[350,700] MF[300,600] MM[300,600] | N[5830];A[8111];L[4056];H[894] |  | S -Valproaatti |  | Serum |  |
| 2707 | s-valpr |  |  | 1685 | 1223 | 4% | name | 100 |  | AF[300,700] AM[300,700] MM[300,600] | N[10];A[562];L[320] | BELOW 50% | S -Valproaatti |  | Serum |  |
| 2708 | s-valpr-v | umol/l | umol/l | 887 | 510 | 78% | name+unit+values | 0 | [26, 30, 35, 40, 45, 50, 57, 68, 86] | AF[30,60] AM[30,60] | N[294];A[135];L[149];H[121] |  | S -Valproaatti, vapaa |  | Serum | Free or unconjugated |
| 2709 | s-valproaatti | umol/l | umol/l | 758 | 316 | 97% | name+unit+values | 0 | [215, 292, 347, 390, 418, 456, 494, 543, 622] | AF[350,700] AM[350,700] | N[138];A[202];L[52];H[8] |  |  |  | Serum |  |
| 2710 | tarkastuspaketti1 |  |  | 1122 | 971 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 2711 | tarkastuspaketti3 |  |  | 559 | 464 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 2712 | tth-pakettia |  |  | 2221 | 2070 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 2713 | uraatti | umol/l | umol/l | 5308 | 3142 | 100% | name+unit+values | 0 | [230, 266, 295, 322, 349, 379, 410, 452, 512] | AF[155,400] AM[230,480] | N[1488];A[954];L[71];H[340] |  |  |  |  |  |
| 2714 | vb-aktuaalibikarbonaatti | mmol/l | mmol/l | 2275 | 849 | 89% | name+unit+values | 0 | [17, 20, 22, 24, 25, 26, 27, 29, 31] | AF[22,29] AM[22,29] MF[22,29] MM[22,29] | N[598];A[559];L[222];H[189] |  |  |  | Venous blood |  |
| 2715 | vb-hco3 | mmol/l | mmol/l | 1209 | 334 | 89% | name+unit+values | 0 | [20.5, 22, 23, 24, 24.9, 25.6, 26.8, 28, 30] | AF[24,28] AM[23,28] | N[56];A[223];L[16];H[7] |  |  | Bikarbonaatti | Venous blood |  |
| 2716 | vb-laktaat | mmol/l | mmol/l | 17600 | 6205 | 96% | name+unit+values | 0.07 | [0.8, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2.1, 2.8] | AF[0.5,2.2] AM[0.5,2.2] MF[0.5,2.2] MM[0.5,2.2] | A[3058] |  |  | Laktaatti; -Laktaatti | Venous blood |  |
| 2717 | vb-laktaat |  |  | 703 | 598 | 4% | name+values | 83.21 | [0.8, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2, 2.4] | AF[0.5,2.2] AM[0.5,2.2] | A[17] |  |  | Laktaatti; -Laktaatti | Venous blood |  |
| 2718 | vb-standardibikarbonaatti | mmol/l | mmol/l | 21042 | 7694 | 100% | name+unit+values | 0 | [20.1, 22, 23.1, 24, 24.8, 25.4, 26.1, 27.1, 28.9] | AF[24,28] AM[24,28] MF[24,28] MM[24,28] | N[5516];A[7630];L[2045];H[916];HH[10] |  |  |  | Venous blood |  |
| 2719 | vb-verikaasupaketti |  |  | 1512 | 776 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  |
| 2720 | vp-laktaat | mmol/l | mmol/l | 10893 | 4607 | 98% | name+unit+values | 0 | [0.9, 1.1, 1.2, 1.3, 1.5, 1.7, 1.9, 2.3, 2.9] | AF[0.5,2.2] AM[0.5,2.2] MF[0.5,2.2] MM[0.5,2.2] | A[2203] |  |  | Laktaatti; -Laktaatti |  |  |

