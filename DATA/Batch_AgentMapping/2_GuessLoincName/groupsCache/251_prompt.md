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

   Three more signals. A code that tests for **several analytes or pathogens at once** (a respiratory test for influenza A and B and SARS-CoV-2) is a panel covering all of them, not its first one. A row with **no unit and no values** of a bundle code is the order of the bundle, even when the same `TEST_NAME` also arrives with a unit and numbers (a component reported under the panel's code). And the **cells of a body fluid** (`Li-`, `Pf-`, `Sy-`, `As-`, `Pd-Solut`: *solut*, cells) are counted and classified together: for the row with no unit and no values, write the fluid's cell count panel, e.g. `Cell count panel - Cerebral spinal fluid`.

   If the evidence does not clearly say the code orders a bundle, write an ordinary single-test name. A panel name on a single reported result is as wrong as the reverse.
8. **Name the plainest test the code supports.** Do not add a qualifier the code does not state: no method, no `--trough` / `--post dose` challenge (the `f` prefix and a time point in the code do state one, rule 4), no narrowing of `Serum or Plasma` to `Capillary blood` or `Platelet poor plasma` unless the code says so. LOINC has both a plain and a qualified concept for most tests, and a qualifier you invented aims the search at the wrong one.

There are exceptions to the template — some names put a body site first (`Left ventricular Ejection fraction by US.2D`), some append a challenge after a double dash (`Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose`) — but if you follow the template above you will be right for the overwhelming majority of laboratory tests, which is what this data is.

# Output

Return one entry per input row, with `row_id` echoed exactly, and:

- `loinc_name_guess` — the Long Common Name you believe this code maps to, spelled as LOINC would, **including a panel name when the code orders a bundle**. Empty **only** when the code text carries no usable hint at all. A row with no unit and no values still gets a name: the missing quantity is the next step's problem, not a reason to stay silent.

Return an entry for EVERY row of the table, including rows you can say almost nothing about.

Additionally, return a short `reflection` (a few sentences to a short paragraph, markdown) covering: ideas to improve this process, gotchas and ambiguities you hit in THIS group, systematic problems in the data, and anything that would have helped you decide. Be concrete and specific to the rows you just saw; do not repeat these instructions back.

[Prompt]
Here is group 251 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10769 | -ph |  |  | 2721 | 1970 | 100% | name+values | 0.81 | [7.2, 7.37, 7.39, 7.42, 7.5, 7.5, 7.5, 7.5, 7.7] | AM[7.2,] MM[7.2,] | N[963];A[17];L[13] | ABOVE <1% |  |  |  |  |
| 10770 | ab-happamuusaste |  |  | 1589 | 810 | 98% | name+values | 1.07 | [7.32, 7.37, 7.4, 7.41, 7.43, 7.44, 7.45, 7.47, 7.49] | AF[7.35,7.45] AM[7.35,7.45] | N[82];A[698] |  |  |  | Arterial blood |  |
| 10771 | ab-ph | form | form | 1072 | 421 | 0% | name+unit+values | 0 | [7.37, 7.4, 7.41, 7.42, 7.43, 7.44, 7.46, 7.47, 7.49] | AM[7.35,7.45] | A[454] |  | aB-Happamuusaste |  | Arterial blood |  |
| 10772 | ab-ph | ph | ph | 416966 | 50709 | 96% | name+unit+values | 0 | [7.33, 7.36, 7.39, 7.4, 7.42, 7.43, 7.45, 7.46, 7.49] | AF[7.35,7.45] AM[7.35,7.45] MF[7.35,7.43] MM[7.35,7.43] | N[163740];A[53250];L[47033];H[77470] |  | aB-Happamuusaste |  | Arterial blood |  |
| 10773 | ab-ph |  |  | 18457 | 4496 | 4% | name | 100 |  | AF[7.35,7.45] AM[7.35,7.42] MM[7.35,7.42] | N[52];A[9442] | BELOW <1% | aB-Happamuusaste |  | Arterial blood |  |
| 10774 | b-happamuusaste |  |  | 1462 | 600 | 100% | name+values | 0.07 | [7.32, 7.35, 7.37, 7.38, 7.39, 7.41, 7.42, 7.44, 7.46] | AF[7.32,7.42] AM[7.32,7.42] | A[534] |  |  |  | Blood |  |
| 10775 | b-ph | ph | ph | 39803 | 10091 | 98% | name+unit+values | 1.65 | [7.34, 7.37, 7.39, 7.41, 7.42, 7.43, 7.44, 7.46, 7.47] | AF[7.35,7.44] AM[7.35,7.44] MF[7.35,7.44] MM[7.35,7.44] | A[14542] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Blood |  |
| 10776 | b-ph |  |  | 699 | 547 | 2% | name | 100 |  | AF[7.35,7.44] AM[7.35,7.44] MM[7.35,7.44] |  |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Blood |  |
| 10777 | cb-happamuusaste |  |  | 1181 | 731 | 100% | name+values | 2.88 | [7.35, 7.38, 7.39, 7.41, 7.42, 7.43, 7.44, 7.46, 7.48] | AF[7.35,7.45] AM[7.35,7.45] | N[64];A[403] |  |  |  | Capillary blood |  |
| 10778 | cb-ph | ph | ph | 122099 | 30244 | 99% | name+unit+values | 0 | [7.35, 7.38, 7.39, 7.41, 7.42, 7.43, 7.44, 7.45, 7.47] | AF[7.35,7.43] AM[7.35,7.43] MF[7.35,7.43] MM[7.35,7.43] | N[16538];A[42200];L[1353];H[4055] |  | cB-Happamuusaste |  | Capillary blood |  |
| 10779 | cb-ph |  |  | 1706 | 1340 | 1% | name | 100 |  | AF[7.35,7.45] AM[7.35,7.45] MF[7.35,7.45] MM[7.35,7.45] | N[66];A[128] |  | cB-Happamuusaste |  | Capillary blood |  |
| 10780 | di-ph |  |  | 458 | 36 | 100% | name | 8.52 |  |  |  |  | Di-Happamuusaste |  | Dialysis fluid |  |
| 10781 | fl-ph |  |  | 126 | 114 | 100% | name+values | 3.97 | [4, 4, 4.4, 4.4, 4.7, 4.7, 5, 5.1, 5.8] |  |  |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Vaginal discharge |  |
| 10782 | fp-ph |  |  | 1029 | 558 | 100% | name+values | 0.39 | [7.33, 7.35, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.43] |  | N[22] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Fasting plasma |  |
| 10783 | fs-ph | ph | ph | 33046 | 9444 | 100% | name+unit+values | 0 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.42, 7.44] | AF[7.32,7.42] AM[7.32,7.42] MM[7.32,7.42] | N[241];A[814] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Fasting serum |  |
| 10784 | happamuusaste |  |  | 630 | 516 | 100% | name+values | 1.43 | [5, 5.5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7] |  | N[452] |  |  |  |  |  |
| 10785 | happamuusaste,arteriaverestä,osatutk |  |  | 138 | 70 | 100% | name+values | 1.45 | [7.34, 7.39, 7.4, 7.41, 7.42, 7.43, 7.44, 7.45, 7.47] |  | A[34] |  |  |  |  |  |
| 10786 | happamuusaste,koneveri |  |  | 563 | 81 | 90% | name+values | 1.95 | [7.3, 7.33, 7.35, 7.36, 7.37, 7.39, 7.4, 7.41, 7.43] |  |  |  |  |  |  |  |
| 10787 | happamuusaste,laskimoveri | ph | ph | 7649 | 3799 | 96% | name+unit+values | 0 | [7.32, 7.35, 7.37, 7.38, 7.39, 7.4, 7.41, 7.43, 7.45] | AF[7.32,7.42] AM[7.32,7.42] MF[7.32,7.42] MM[7.32,7.42] | A[2390] |  |  |  |  |  |
| 10788 | happamuusaste,laskimoveri |  |  | 307 | 267 | 4% | name | 100 |  | AF[7.32,7.42] AM[7.32,7.42] |  |  |  |  |  |  |
| 10789 | happamuusaste,pleuraneste |  |  | 231 | 155 | 90% | name+values | 16.02 | [7.11, 7.27, 7.32, 7.36, 7.39, 7.42, 7.44, 7.47, 7.5] |  |  |  |  |  |  |  |
| 10790 | happamuusaste,seerumi | ph | ph | 7706 | 3117 | 99% | name+unit+values | 0 | [7.33, 7.35, 7.37, 7.38, 7.39, 7.4, 7.41, 7.42, 7.44] |  | N[78] |  |  |  |  |  |
| 10791 | happamuusaste,valtimoveri |  |  | 966 | 544 | 93% | name+values | 4.97 | [7.32, 7.36, 7.38, 7.4, 7.41, 7.42, 7.44, 7.45, 7.47] | AM[7.35,7.45] | A[270];L[14];H[22] |  |  |  |  |  |
| 10792 | happamuusaste,venaverestä,osatutk |  |  | 110 | 48 | 100% | name | 2.73 |  |  | A[32] |  |  |  |  |  |
| 10793 | happamuusaste,virtsasta |  |  | 1714 | 300 | 100% | name+values | 0.29 | [5, 5.5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7] |  |  |  |  |  |  |  |
| 10794 | happamuusaste,virtsasta,osatutk. |  |  | 1832 | 931 | 100% | name+values | 2.29 | [5.5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7, 7] | AF[5,9] AM[5,9] |  |  |  |  |  |  |
| 10795 | happamuusaste,virtsasta,vieritesti |  |  | 709 | 531 | 100% | name+values | 0.42 | [5.5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7, 7.5] |  |  |  |  |  |  |  |
| 10796 | p-happamuusaste(ionis.ca) |  |  | 40366 | 13656 | 100% | name+values | 0.34 | [7.33, 7.35, 7.36, 7.37, 7.38, 7.39, 7.4, 7.42, 7.44] |  | N[8689] |  |  |  | Plasma |  |
| 10797 | p-ph |  |  | 8494 | 5051 | 100% | name+values | 5.14 | [7.33, 7.35, 7.37, 7.38, 7.39, 7.4, 7.41, 7.43, 7.45] |  | N[1532];A[33] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Plasma |  |
| 10798 | pf-happamuusaste |  |  | 400 | 320 | 100% | name+values | 26.5 | [7.23, 7.31, 7.38, 7.41, 7.43, 7.46, 7.48, 7.5, 7.53] |  | N[26];A[103];L[36] |  |  |  | Pleural fluid |  |
| 10799 | pf-ph |  |  | 2812 | 2212 | 99% | name+values | 9.07 | [7.2, 7.31, 7.39, 7.4, 7.44, 7.48, 7.5, 7.51, 7.57] |  | N[349];A[171];L[46];LL[6] | BELOW <1% |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Pleural fluid |  |
| 10800 | ph |  |  | 169399 | 40650 | 100% | name+values | 0.64 | [7.33, 7.35, 7.36, 7.38, 7.39, 7.4, 7.41, 7.42, 7.44] | AF[5,7] AM[5,7] MF[5,7] | N[3159];A[1315] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  |
| 10801 | s-happamuusaste |  |  | 4345 | 1471 | 100% | name+values | 0.35 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.42, 7.44] |  |  |  |  |  | Serum |  |
| 10802 | s-ph | 1 | ph | 429834 | 96040 | 98% | name+unit+values | 0 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.4, 7.42, 7.43, 7.45] | AF[7.35,7.45] AM[7.35,7.45] MF[7.32,7.42] MM[7.35,7.45] | N[121775];A[3975];L[419];H[996] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Serum |  |
| 10803 | s-ph |  |  | 10713 | 4544 | 2% | name | 100 |  | AF[7.35,7.45] AM[7.35,7.45] | N[187];A[1044] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Serum |  |
| 10804 | s-seeruminhappamuusaste | 1 | 1 | 2968 | 2057 | 99% | name+unit+values | 0 | [7.34, 7.36, 7.37, 7.38, 7.38, 7.39, 7.4, 7.41, 7.43] |  |  |  |  |  | Serum |  |
| 10805 | seeruminhappamuusaste |  |  | 11199 | 4628 | 100% | name+values | 0.2 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.39, 7.4, 7.41, 7.43] |  | N[2117] |  |  |  |  |  |
| 10806 | u-hapaamuusaste(kval) |  |  | 812 | 554 | 100% | name+values | 0.99 | [6.5, 6.5, 7, 7, 7, 7.5, 7.5, 7.5, 8] |  | A[365] |  |  |  | Urine |  |
| 10807 | u-happamuus |  |  | 205 | 138 | 100% | name+values | 0.49 | [6.5, 6.5, 7, 7, 7, 7, 7.5, 7.5, 8] |  | A[77] |  |  |  | Urine |  |
| 10808 | u-happamuusaste | 1 | 1 | 273 | 176 | 2% | name+unit+values | 0 | [5.5, 6, 6, 6, 6, 6, 6.5, 6.5, 7] | AF[5,9] | N[273] |  |  |  | Urine |  |
| 10809 | u-happamuusaste |  |  | 12184 | 6964 | 98% | name+values | 1.01 | [5.5, 6, 6, 6.5, 6.5, 7, 7, 7.5, 7.5] | AF[5,7] AM[5,7] | N[3857];A[1512];H[1073] | ABOVE <1% |  |  | Urine |  |
| 10810 | u-happamuusaste(kval) | form | form | 3612 | 1712 | 100% | name+unit+values | 0 | [5, 5.5, 5.5, 5.5, 6, 6, 6, 6.5, 7] | AF[5,7] AM[5,7] MM[5,7] | N[112];H[86] |  |  |  | Urine |  |
| 10811 | u-ph | 1 | 1 | 663 | 536 | 0% | name+unit+values | 0 | [5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7, 7] |  |  |  | U -Happamuusaste |  | Urine |  |
| 10812 | u-ph | form | ph | 688672 | 200736 | 97% | name+unit+values | 0 | [5, 5.5, 6, 6, 6.5, 6.5, 7, 7, 7.5] | AF[5,7] AM[5,7] MF[5,7] MM[5,7] | N[158652];A[46636];L[28];H[44888] |  | U -Happamuusaste |  | Urine |  |
| 10813 | u-ph | ph | ph | 229 | 128 | 0% | name+unit+values | 0 | [5, 5.5, 5.5, 5.5, 5.5, 6, 6, 6.5, 7] | AF[5,9] AM[5,9] |  |  | U -Happamuusaste |  | Urine |  |
| 10814 | u-ph |  |  | 21310 | 13674 | 3% | name | 100 |  | AF[5,9] AM[5,9] MF[5,9] | N[1538];A[177];L[70];H[98] | POS <1%, NEG <1%, ABOVE 4%, BELOW <1% | U -Happamuusaste |  | Urine |  |
| 10815 | u-ph-o | N | ph | 55589 | 24346 | 96% | name+unit+values | 0 | [5.5, 5.5, 6, 6, 6, 6.5, 7, 7, 7.5] | AF[5,7] AM[5,7] MF[5,9] | N[14284];A[822];H[80] |  | U -Happamuusaste (kval) |  | Urine | Qualitative test (also semi-quantitative) |
| 10816 | u-ph-o | form | ph | 1990 | 1493 | 3% | name+unit+values | 0.1 | [5, 5.5, 5.5, 6, 6, 6, 6.5, 7, 7] | AF[5,7] AM[5,7] MF[5,7] MM[5,7] | N[870];A[47];H[40] |  | U -Happamuusaste (kval) |  | Urine | Qualitative test (also semi-quantitative) |
| 10817 | u-ph-o |  |  | 614 | 526 | 1% | name | 100 |  | AF[5,7] AM[5,7] | N[200];L[11] | NEG 1%, ABOVE 6% | U -Happamuusaste (kval) |  | Urine | Qualitative test (also semi-quantitative) |
| 10818 | ua-ph |  |  | 454 | 440 | 100% | name+values | 2.42 | [7.14, 7.19, 7.22, 7.25, 7.27, 7.29, 7.31, 7.33, 7.37] |  | N[62] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Umbilical artery blood |  |
| 10819 | uv-ph |  |  | 165 | 157 | 100% | name+values | 3.64 | [7.17, 7.26, 7.3, 7.32, 7.34, 7.36, 7.37, 7.38, 7.41] |  | N[21] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Umbilical venous blood |  |
| 10820 | vb-happamuusaste | 1 | 1 | 3158 | 1573 | 100% | name+unit+values | 0 | [7.31, 7.34, 7.36, 7.37, 7.39, 7.4, 7.41, 7.43, 7.45] | AF[7.32,7.42] AM[7.32,7.42] MF[7.32,7.42] | N[151];A[966];L[22];H[52] |  |  |  | Venous blood |  |
| 10821 | vb-ph | ph | ph | 189845 | 45113 | 98% | name+unit+values | 0 | [7.3, 7.33, 7.35, 7.37, 7.38, 7.39, 7.41, 7.42, 7.45] | AF[7.32,7.42] AM[7.32,7.42] MF[7.32,7.42] MM[7.32,7.42] | N[51798];A[35813];L[13713];LL[558];H[17840];HH[29] |  | vB-Happamuusaste |  | Venous blood |  |
| 10822 | vb-ph |  |  | 3758 | 2070 | 2% | name | 100 |  | AF[7.32,7.43] AM[7.32,7.43] MF[7.32,7.42] MM[7.32,7.42] | N[145];A[751] |  | vB-Happamuusaste |  | Venous blood |  |
| 10823 | vp-happamuusaste |  |  | 2401 | 575 | 100% | name+values | 0.37 | [7.25, 7.29, 7.31, 7.32, 7.34, 7.35, 7.37, 7.39, 7.41] | AF[7.32,7.42] AM[7.32,7.42] | A[1009] |  |  |  |  |  |
| 10824 | zb-ph |  |  | 5880 | 850 | 100% | name+values | 23.72 | [7.29, 7.32, 7.34, 7.35, 7.37, 7.38, 7.39, 7.41, 7.44] | AF[7.32,7.42] AM[7.32,7.42] | N[115];A[1412];L[37];H[9] |  | zB-Happamuusaste |  | Central blood |  |

