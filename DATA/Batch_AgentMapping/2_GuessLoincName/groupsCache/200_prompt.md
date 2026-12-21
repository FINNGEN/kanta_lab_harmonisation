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
Here is group 200 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8795 | p-prostataspesifantigeeni,sms-viestillätulos | ug/l | ug/l | 490 | 122 | 61% | name+unit+values | 0 | [0.07, 0.11, 0.16, 0.21, 0.3, 0.41, 0.62, 1.32, 4.8] |  | A[48] |  |  |  | Plasma |  |
| 8796 | p-prostataspesifantigeeni,sms-viestillätulos |  |  | 316 | 78 | 39% | name | 100 |  |  |  | BELOW 100% |  |  | Plasma |  |
| 8797 | p-prostataspesifinenantigeeni | ug/l | ug/l | 10259 | 5634 | 90% | name+unit+values | 0.06 | [0.21, 0.43, 0.68, 0.98, 1.37, 1.92, 2.9, 4.48, 7.98] | AM[0,6.5] | N[804];A[1640] |  |  |  | Plasma |  |
| 8798 | p-prostataspesifinenantigeeni |  |  | 1137 | 486 | 10% | name | 99.03 |  | AM[0,6.5] | N[14] | BELOW 93% |  |  | Plasma |  |
| 8799 | p-prostataspesifinenantigeeni,kokonais | ug/l | ug/l | 726 | 569 | 100% | name+unit+values | 0 | [0, 0.3, 0.6, 0.9, 1.3, 1.9, 2.7, 4, 6.8] |  | N[66];A[8];H[89] |  |  |  | Plasma |  |
| 8800 | p-prostataspesifinenantigeeni,plasmasta | ug/l | ug/l | 126 | 124 | 95% | name+unit+values | 0 | [0.24, 0.46, 0.63, 0.84, 1.06, 1.24, 1.94, 2.41, 5.1] | AM[0,6.5] | N[117];H[9] |  |  |  | Plasma |  |
| 8801 | p-prostataspesifinenantigeeni,suh.sis.paketin |  |  | 152 | 90 | 88% | name | 100 |  |  | N[152] |  |  |  | Plasma |  |
| 8802 | p-prostataspesifinenantigeeni,suhde | % | % | 1671 | 1074 | 51% | name+unit+values | 0 | [10.1, 13, 16, 18.6, 21.2, 24.3, 27.5, 31.4, 38.3] | AM[26,100] | N[180];A[129];L[70] |  |  |  | Plasma |  |
| 8803 | p-prostataspesifinenantigeeni,suhde |  |  | 1621 | 1103 | 49% | name | 100 |  | AM[26,100] | N[435] |  |  |  | Plasma |  |
| 8804 | p-prostataspesifinenantigeeni,suhde,plasmasta | % | % | 520 | 390 | 28% | name+unit+values | 0 | [12, 16, 20, 23, 26, 29, 33, 37, 44] |  | A[87] |  |  |  | Plasma |  |
| 8805 | p-prostataspesifinenantigeeni,suhde,plasmasta |  |  | 1307 | 1058 | 72% | name | 100 |  |  |  |  |  |  | Plasma |  |
| 8806 | p-prostataspesifinenantigeeni,vapaa | ug/l | ug/l | 1819 | 1224 | 41% | name+unit+values | 0 | [0.4, 0.5, 0.6, 0.7, 0.8, 1, 1.1, 1.35, 1.7] |  | N[118] |  |  |  | Plasma |  |
| 8807 | p-prostataspesifinenantigeeni,vapaa |  |  | 2659 | 2268 | 59% | name+values | 77.62 | [0.38, 0.52, 0.62, 0.7, 0.8, 0.93, 1.1, 1.3, 1.6] |  | N[286] |  |  |  | Plasma |  |
| 8808 | p-prostataspesifinenantigeeni,vapaa,osuus | % | % | 319 | 242 | 33% | name+unit+values | 0 | [13, 17, 19, 22, 25, 28, 32, 36, 42] |  | A[50] |  |  |  | Plasma |  |
| 8809 | p-prostataspesifinenantigeeni,vapaa,osuus |  |  | 657 | 549 | 67% | name | 100 |  |  | N[19] |  |  |  | Plasma |  |
| 8810 | p-prostataspesifinenantigeeni,vapaajakokonais |  |  | 1563 | 1496 | 99% | name+values | 2.56 | [0.3, 0.59, 0.84, 1.1, 1.5, 2, 2.8, 4.1, 6.4] | AM[,6.5] | N[1370];A[187] | BELOW 3% |  |  | Plasma |  |
| 8811 | p-prostataspesifinenantigeenivapaa/kokonais-suh |  |  | 653 | 517 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |
| 8812 | p-prostataspesifinenantigeenivapaanjakok.psa: | % | % | 185 | 146 | 100% | name+unit+values | 0 | [9, 11, 14, 16, 19, 22, 25, 28, 34] |  | A[7];L[62] |  |  |  | Plasma |  |
| 8813 | p-psa | ug/l | ug/l | 469764 | 94516 | 88% | name+unit+values | 0.19 | [0.26, 0.53, 0.82, 1.2, 1.7, 2.47, 3.6, 5.6, 9.64] | AM[0,6.5] | N[101761];A[59291];H[27798];HH[27] |  | P -Prostataspesifinen antigeeni |  | Plasma |  |
| 8814 | p-psa |  |  | 66771 | 18537 | 12% | name | 100 |  | AM[0,6.5] | N[18461];A[68] | ABOVE <1%, BELOW 68% | P -Prostataspesifinen antigeeni |  | Plasma |  |
| 8815 | p-psa-suh | % | % | 122704 | 34466 | 49% | name+unit+values | 0.01 | [8, 11, 14, 16.1, 19, 21.9, 25, 29, 35] | AM[15,] | N[14696];A[10711];L[2526];H[1787] |  | P -Prostataspesifinen antigeeni, suhde |  | Plasma |  |
| 8816 | p-psa-suh | form | form | 1066 | 375 | 0% | name+unit+values | 0 | [10, 13, 15, 17, 20, 22, 25, 29, 35] | AM[18,] | N[666];A[387] |  | P -Prostataspesifinen antigeeni, suhde |  | Plasma |  |
| 8817 | p-psa-suh | ug/l | ug/l | 253 | 133 | 0% | name+unit+values | 0 | [0.19, 0.3, 0.39, 0.51, 0.69, 1.03, 1.33, 1.81, 2.72] |  | H[11] |  | P -Prostataspesifinen antigeeni, suhde |  | Plasma |  |
| 8818 | p-psa-suh |  |  | 126447 | 39655 | 50% | name | 100 |  | AM[15,] | N[14278];A[12];L[135] | BELOW <1% | P -Prostataspesifinen antigeeni, suhde |  | Plasma |  |
| 8819 | p-psa-v | ug/l | ug/l | 158627 | 49035 | 87% | name+unit+values | 0.01 | [0.23, 0.34, 0.45, 0.56, 0.69, 0.8, 1, 1.2, 1.7] | AM[0,4.5] | N[26029];A[16] |  | P -Prostataspesifinen antigeeni, vapaa |  | Plasma | Free or unconjugated |
| 8820 | p-psa-v |  |  | 24278 | 12360 | 13% | name | 100 |  |  | N[2833] | ABOVE <1%, BELOW 34% | P -Prostataspesifinen antigeeni, vapaa |  | Plasma | Free or unconjugated |
| 8821 | prostataspesifinenantigeeni | ug/l | ug/l | 5107 | 3703 | 95% | name+unit+values | 0 | [0.33, 0.57, 0.81, 1.1, 1.5, 1.9, 2.5, 3.5, 5.4] | AM[,6.5] | N[4627];H[403] |  |  |  |  |  |
| 8822 | prostataspesifinenantigeeni |  |  | 284 | 188 | 5% | name | 100 |  | AM[0,6.5] | N[214] | BELOW 68% |  |  |  |  |
| 8823 | prostataspesifinenantigeeni,kokonais | ug/l | ug/l | 178 | 122 | 100% | name+unit+values | 0 | [0.5, 0.6, 0.8, 0.9, 1.2, 1.4, 1.9, 2.9, 4.5] |  | N[149] |  |  |  |  |  |
| 8824 | prostataspesifinenantigeeni,osatutkimus | ug/l | ug/l | 363 | 271 | 88% | name+unit+values | 0 | [0.2, 0.5, 0.7, 1, 1.3, 1.7, 2.4, 3.9, 6] |  | A[41] |  |  |  |  |  |
| 8825 | prostataspesifinenantigeeni,osuus | % | % | 111 | 59 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  |
| 8826 | prostataspesifinenantigeeni,suhde | % | % | 2853 | 2026 | 60% | name+unit+values | 0 | [11.3, 15, 17.5, 20, 22.5, 25.2, 28.1, 32.3, 37.8] | AM[26,100] |  |  |  |  |  |  |
| 8827 | prostataspesifinenantigeeni,suhde |  |  | 1871 | 1454 | 40% | name | 100 |  |  |  |  |  |  |  |  |
| 8828 | prostataspesifinenantigeeni,totaali | ug/l | ug/l | 109 | 72 | 100% | name+unit+values | 0 | [0.5, 0.7, 0.8, 0.8, 1, 1.1, 1.4, 2, 3.3] |  | N[100];A[9] |  |  |  |  |  |
| 8829 | prostataspesifinenantigeeni,vapaa | ug/l | ug/l | 303 | 238 | 75% | name+unit+values | 0 | [0.23, 0.3, 0.4, 0.5, 0.56, 0.7, 0.8, 0.9, 1.2] |  | N[281] |  |  |  |  |  |
| 8830 | prostataspesifinenantigeeni,vapaa(4900p-psa-v) | ug/l | ug/l | 113 | 62 | 100% | name+unit+values | 0 | [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.2, 1.3] |  | N[113] |  |  |  |  |  |
| 8831 | prostataspesifinenantigeeni,vapaa(p-psa-v) | ug/l | ug/l | 113 | 65 | 100% | name+unit+values | 0 | [0.4, 0.5, 0.5, 0.6, 0.6, 0.7, 0.8, 0.9, 1.3] |  | N[113] |  |  |  |  |  |
| 8832 | prostataspesifinenantigeeni,vapaa,osuus,seerumista |  |  | 2087 | 850 | 100% | name | 100 |  |  | N[140] |  |  |  |  |  |
| 8833 | prostataspesifinenantigeeni,vapaa/kokonais-suhde,osatutk.4637eikiinnit. | % | % | 242 | 118 | 100% | name+unit+values | 0 | [9, 13, 16, 18, 20, 23, 27, 31, 38] |  | A[17];L[40] |  |  |  |  |  |
| 8834 | prostataspesifinenantigeeni,vapaanosuus(vainlaboratorionkäytössä) | % | % | 1664 | 712 | 100% | name+unit+values | 0 | [10, 13, 16, 19, 21, 24, 26, 29, 35] |  |  |  |  |  |  |  |
| 8835 | prostataspesifinenantigeenivapaa/kokonaispitois | % | % | 144 | 97 | 100% | name+unit+values | 0 | [10.6, 13.6, 16.4, 20.3, 22.2, 23.8, 26.9, 32.6, 37.9] |  |  |  |  |  |  |  |
| 8836 | s-prostataspesifinenantigeeni | ug/l | ug/l | 101 | 84 | 20% | name+unit+values | 0 | [0.5, 0.7, 0.83, 0.98, 1.1, 1.3, 1.7, 2.5, 3.3] | AM[0,3.8] | N[91];A[10] |  |  |  | Serum |  |
| 8837 | s-prostataspesifinenantigeeni |  |  | 414 | 311 | 80% | name+values | 12.32 | [0.3, 0.5, 0.7, 1, 1.3, 1.7, 2, 3.1, 5.3] | AM[,6.5] | N[367];A[33] | BELOW 9% |  |  | Serum |  |
| 8838 | s-prostataspesifinenantigeeni,kokonais | ug/l | ug/l | 8455 | 4334 | 86% | name+unit+values | 0.05 | [0.3, 0.5, 0.8, 1.1, 1.6, 2.2, 3.2, 4.9, 8] | AM[,6.5] | N[1720];A[1075];H[427] |  |  |  | Serum |  |
| 8839 | s-prostataspesifinenantigeeni,kokonais |  |  | 1402 | 569 | 14% | name+values | 95.15 | [0.3, 0.6, 0.7, 0.9, 1.2, 1.7, 2.3, 3.4, 5.3] | AM[,6.5] | N[387] | BELOW 94% |  |  | Serum |  |
| 8840 | s-prostataspesifinenantigeeni,vapaa | ug/l | ug/l | 1262 | 816 | 94% | name+unit+values | 0 | [0.39, 0.49, 0.6, 0.69, 0.8, 0.97, 1.1, 1.3, 1.8] |  | N[704] |  |  |  | Serum |  |
| 8841 | s-prostataspesifinenantigeeni,vapaa,osuus |  |  | 4299 | 2945 | 100% | name | 100 |  |  | N[112] |  |  |  | Serum |  |
| 8842 | s-prostataspesifinenantigeeni,vapaa,osuus(ko) |  |  | 306 | 153 | 100% | name | 100 |  |  | N[306] |  |  |  | Serum |  |
| 8843 | s-prostataspesifinenantigeeni,vapaa/kokonais-su | % | % | 832 | 603 | 100% | name+unit+values | 0 | [13, 16, 18, 21, 24, 28, 31, 35, 42] |  | A[131] |  |  |  | Serum |  |
| 8844 | s-prostataspesifinenantigeeni,vapaa/kokonais-suhde | % | % | 1719 | 913 | 95% | name+unit+values | 0.06 | [10, 13, 15, 18, 20, 23, 26, 31, 37] | AM[15,] | N[528];A[274];L[155] |  |  |  | Serum |  |
| 8845 | s-prostataspesifinenantigeeni,vapaa/totaali | % | % | 5329 | 2539 | 89% | name+unit+values | 0 | [7.9, 10.4, 12.9, 15, 17.6, 20.3, 23.6, 27.7, 34] |  | N[1564] |  |  |  | Serum |  |
| 8846 | s-prostataspesifinenantigeeni,vapaa/totaali |  |  | 640 | 586 | 11% | name+values | 7.19 | [10.8, 13.2, 16.3, 19.4, 21.6, 23.7, 26.2, 29, 32.6] |  |  |  |  |  | Serum |  |
| 8847 | s-prostataspesifinenantigeeni,vapaansuhde |  |  | 126 | 112 | 81% | name | 100 |  |  |  |  |  |  | Serum |  |
| 8848 | s-prostataspesifinenantigeenivap/tot-suhde | % | % | 522 | 304 | 100% | name+unit+values | 0 | [10, 13, 15, 17, 20, 22, 25, 30, 36] |  | N[7];A[176] |  |  |  | Serum |  |
| 8849 | s-psa | ug/l | ug/l | 103374 | 44515 | 95% | name+unit+values | 0 | [0.39, 0.57, 0.75, 0.96, 1.24, 1.63, 2.26, 3.3, 5.4] | AM[,4.5] | N[30083];A[3829];AA[13];H[7924];HH[24] |  | S -Prostataspesifinen antigeeni |  | Serum |  |
| 8850 | s-psa |  |  | 5115 | 2118 | 5% | name | 100 |  | AM[,6.5] | N[752];A[17];AA[16];L[6] | ABOVE <1%, BELOW 51% | S -Prostataspesifinen antigeeni |  | Serum |  |
| 8851 | s-psa-suh | % | % | 16800 | 8352 | 15% | name+unit+values | 0.01 | [11.19, 14.35, 17, 19, 21.02, 24, 27, 30.93, 37] | AM[15,] | N[3616];A[397];L[3343];H[173] |  | S -Prostataspesifinen antigeeni, vapaa, osuus; S -Prostataspesifinen antigeeni, suhde |  | Serum |  |
| 8852 | s-psa-suh | ug/l | ug/l | 137 | 95 | 0% | name+unit+values | 0 | [0.39, 0.57, 0.75, 0.99, 1.1, 1.39, 1.7, 2.1, 2.9] |  | N[64] |  | S -Prostataspesifinen antigeeni, vapaa, osuus; S -Prostataspesifinen antigeeni, suhde |  | Serum |  |
| 8853 | s-psa-suh |  |  | 97294 | 32235 | 85% | name+values | 99.28 | [0.33, 8, 10, 11, 13, 14, 15, 20, 28] | AM[15,] | N[10263];A[385];L[1516] |  | S -Prostataspesifinen antigeeni, vapaa, osuus; S -Prostataspesifinen antigeeni, suhde |  | Serum |  |
| 8854 | s-psa-v | ug/l | ug/l | 24580 | 11128 | 36% | name+unit+values | 0 | [0.4, 0.5, 0.588, 0.67, 0.767, 0.88, 1, 1.2, 1.59] |  | N[2409] |  | S -Prostataspesifinen antigeeni, vapaa |  | Serum | Free or unconjugated |
| 8855 | s-psa-v |  |  | 43048 | 23686 | 64% | name+values | 99.69 | [0.2, 0.26, 0.35, 0.45, 0.55, 0.65, 0.81, 1.09, 1.67] |  | N[6361] | BELOW <1% | S -Prostataspesifinen antigeeni, vapaa |  | Serum | Free or unconjugated |

