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
Here is group 186 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8098 | ab-ca-ion | mmol/l | mmol/l | 52852 | 8408 | 87% | name+unit+values | 0 | [1, 1.04, 1.07, 1.1, 1.12, 1.14, 1.16, 1.18, 1.22] |  |  |  |  | Kalsium, ionisoitunut | Arterial blood | Ionized |
| 8099 | ab-ca-ion |  |  | 8108 | 1516 | 13% | name | 100 |  |  |  |  |  | Kalsium, ionisoitunut | Arterial blood | Ionized |
| 8100 | ab-kalsium,ionisoitunut,aktuaalinen | mmol/l | mmol/l | 656 | 404 | 99% | name+unit+values | 0 | [1.07, 1.1, 1.12, 1.14, 1.15, 1.17, 1.19, 1.21, 1.23] |  |  |  |  |  | Arterial blood |  |
| 8101 | ab-kalsium,ionisoitunut,eitilattava | mmol/l | mmol/l | 11752 | 2781 | 100% | name+unit+values | 0 | [1.02, 1.07, 1.1, 1.12, 1.14, 1.16, 1.18, 1.2, 1.24] |  |  |  |  |  | Arterial blood |  |
| 8102 | ab-kalsium,ionisoitunut,ph7.4-korjattu | mmol/l | mmol/l | 11750 | 2780 | 100% | name+unit+values | 0 | [1.01, 1.07, 1.1, 1.13, 1.15, 1.17, 1.19, 1.22, 1.26] | AF[1.15,1.27] AM[1.15,1.27] | N[1697];A[4517];L[1538];H[255] |  |  |  | Arterial blood |  |
| 8103 | ab-kalsium,ionisoitunut,ph7.4:ssa | mmol/l | mmol/l | 630 | 399 | 100% | name+unit+values | 0 | [1.07, 1.11, 1.14, 1.16, 1.17, 1.19, 1.21, 1.23, 1.25] |  | L[316];H[16] |  |  |  | Arterial blood |  |
| 8104 | ca-ion | mmol/l | mmol/l | 126947 | 31397 | 100% | name+unit+values | 0 | [1.15, 1.19, 1.21, 1.23, 1.24, 1.26, 1.27, 1.29, 1.33] |  | N[2976] |  |  |  |  | Ionized |
| 8105 | ca-ion |  |  | 550 | 506 | 0% | name | 100 |  |  | N[6] |  |  |  |  | Ionized |
| 8106 | cb-ca-ion | mmol/l | mmol/l | 1892 | 749 | 88% | name+unit+values | 0 | [1.11, 1.15, 1.17, 1.19, 1.2, 1.22, 1.24, 1.26, 1.3] |  | A[38] |  |  | Kalsium, ionisoitunut | Capillary blood | Ionized |
| 8107 | cb-ca-ion |  |  | 252 | 124 | 12% | name | 100 |  |  | N[6] |  |  | Kalsium, ionisoitunut | Capillary blood | Ionized |
| 8108 | cb-kalsium,ionisoitunut | mmol/l | mmol/l | 234 | 122 | 91% | name+unit+values | 0 | [1.13, 1.15, 1.18, 1.19, 1.22, 1.24, 1.26, 1.27, 1.32] |  |  |  |  |  | Capillary blood |  |
| 8109 | cb-kalsium,ionisoitunut,ph7.4-korjattu | mmol/l | mmol/l | 302 | 157 | 93% | name+unit+values | 0 | [1.12, 1.16, 1.19, 1.2, 1.22, 1.24, 1.27, 1.3, 1.32] |  | N[11];A[120] |  |  |  | Capillary blood |  |
| 8110 | di-ca-ion | mmol/l | mmol/l | 450 | 34 | 98% | name+unit | 0 |  |  |  |  |  | Kalsium, ionisoitunut | Dialysis fluid | Ionized |
| 8111 | fp-ca-ion | mmol/l | mmol/l | 1040 | 557 | 99% | name+unit+values | 0 | [1.12, 1.15, 1.17, 1.19, 1.2, 1.21, 1.23, 1.25, 1.28] |  | A[257] |  |  | Kalsium, ionisoitunut | Fasting plasma | Ionized |
| 8112 | fp-kalsium,ionisoitunut | mmol/l | mmol/l | 172 | 113 | 86% | name+unit+values | 0 | [1.15, 1.18, 1.19, 1.21, 1.22, 1.23, 1.25, 1.27, 1.32] |  | A[38] |  |  |  | Fasting plasma |  |
| 8113 | fs-ca-ion | mmol/l | mmol/l | 21962 | 10714 | 39% | name+unit+values | 0 | [1.18, 1.2, 1.22, 1.24, 1.25, 1.26, 1.28, 1.3, 1.34] | AF[1.16,1.3] AM[1.16,1.3] | N[138];A[341];L[11];H[37] |  |  | Kalsium, ionisoitunut | Fasting serum | Ionized |
| 8114 | fs-ca-ion |  |  | 33897 | 16425 | 61% | name | 100 |  | AF[1.16,1.3] AM[1.16,1.3] | N[278] |  |  | Kalsium, ionisoitunut | Fasting serum | Ionized |
| 8115 | fs-kalsium,ionisoitunut |  | mmol/l | 7101 | 4272 | 100% | name+unit | 100 |  |  | N[2606] |  |  |  | Fasting serum |  |
| 8116 | fs-kalsium,ionisoitunut,aktuaal. | mmol/l | mmol/l | 2661 | 1019 | 99% | name+unit+values | 0 | [1.16, 1.19, 1.21, 1.23, 1.24, 1.26, 1.27, 1.3, 1.35] |  | N[39] |  |  |  | Fasting serum |  |
| 8117 | fs-kalsium,ionisoitunut,ph7.4:ssa | mmol/l | mmol/l | 2653 | 1018 | 99% | name+unit+values | 0 | [1.16, 1.19, 1.21, 1.22, 1.23, 1.25, 1.26, 1.29, 1.34] | AF[1.18,1.3] AM[1.18,1.3] MM[1.18,1.3] | N[50];L[402];H[428] |  |  |  | Fasting serum |  |
| 8118 | kalsium,ionisoitunut |  |  | 129 | 90 | 73% | name | 100 |  |  | N[90] |  |  |  |  |  |
| 8119 | kalsium,ionisoitunut(7.4) | mmol/l | mmol/l | 16091 | 6593 | 98% | name+unit+values | 0 | [1.11, 1.16, 1.19, 1.21, 1.22, 1.24, 1.25, 1.28, 1.32] | AF[1.15,1.3] AM[1.15,1.3] MF[1.15,1.3] MM[1.15,1.3] | N[6443];A[2937];L[1022];H[675] |  |  |  |  |  |
| 8120 | kalsium,ionisoitunut(7.4) |  |  | 412 | 280 | 2% | name | 95.87 |  | AF[1.15,1.3] AM[1.15,1.3] |  |  |  |  |  |  |
| 8121 | kalsium,ionisoitunut(7.4),pl | mmol/l | mmol/l | 1264 | 707 | 90% | name+unit+values | 0 | [1.07, 1.1, 1.12, 1.14, 1.15, 1.17, 1.19, 1.2, 1.23] | AM[1.15,1.3] | N[676];A[341];L[229];H[18] |  |  |  |  |  |
| 8122 | kalsium,ionisoitunut(7.4),pl |  |  | 145 | 121 | 10% | name | 100 |  |  |  |  |  |  |  |  |
| 8123 | kalsium,ionisoitunut(7.4),plasma | mmol/l | mmol/l | 8505 | 4327 | 94% | name+unit+values | 0 | [1.1, 1.13, 1.15, 1.17, 1.19, 1.2, 1.22, 1.23, 1.26] | AF[1.15,1.3] AM[1.15,1.3] MF[1.15,1.3] MM[1.15,1.3] | N[321];A[2139];L[282];H[22] |  |  |  |  |  |
| 8124 | kalsium,ionisoitunut(7.4),plasma |  |  | 501 | 410 | 6% | name | 100 |  | AF[1.15,1.3] AM[1.15,1.3] |  |  |  |  |  |  |
| 8125 | kalsium,ionisoitunut(7.4),seerumi | mmol/l | mmol/l | 13402 | 4903 | 98% | name+unit+values | 0 | [1.15, 1.18, 1.2, 1.21, 1.23, 1.24, 1.26, 1.28, 1.32] | AF[1.15,1.3] AM[1.15,1.3] | N[99];A[2669];L[193];H[182] |  |  |  |  |  |
| 8126 | kalsium,ionisoitunut(7.4),seerumi |  |  | 245 | 186 | 2% | name | 81.63 |  | AF[1.15,1.3] AM[1.15,1.3] | A[45] |  |  |  |  |  |
| 8127 | kalsium,ionisoitunut(akt) | mmol/l | mmol/l | 3798 | 1874 | 97% | name+unit+values | 0 | [1.07, 1.12, 1.16, 1.19, 1.21, 1.23, 1.24, 1.27, 1.31] | AF[1.15,1.3] AM[1.15,1.3] | N[2227];A[1416] |  |  |  |  |  |
| 8128 | kalsium,ionisoitunut(akt) |  |  | 137 | 98 | 3% | name | 87.59 |  |  |  |  |  |  |  |  |
| 8129 | kalsium,ionisoitunut(akt),plasma | mmol/l | mmol/l | 2981 | 1556 | 94% | name+unit+values | 0 | [1.13, 1.16, 1.17, 1.19, 1.2, 1.22, 1.23, 1.25, 1.28] | AF[1.15,1.3] AM[1.15,1.3] | A[597] |  |  |  |  |  |
| 8130 | kalsium,ionisoitunut(akt),plasma |  |  | 180 | 166 | 6% | name | 100 |  | AF[1.15,1.3] |  |  |  |  |  |  |
| 8131 | kalsium,ionisoitunut(s-) | mmol/l | mmol/l | 1739 | 1290 | 100% | name+unit+values | 0 | [1.18, 1.2, 1.21, 1.22, 1.23, 1.24, 1.25, 1.27, 1.29] | AF[1.16,1.3] AM[1.16,1.3] | N[1600];A[139] |  |  |  |  |  |
| 8132 | kalsium,ionisoitunut,aktuaali | mmol/l | mmol/l | 282 | 214 | 100% | name+unit+values | 0 | [1.2, 1.22, 1.24, 1.25, 1.26, 1.27, 1.28, 1.3, 1.33] |  | N[282] |  |  |  |  |  |
| 8133 | kalsium,ionisoitunut,aktuaaliosatutk. | mmol/l | mmol/l | 1749 | 599 | 99% | name+unit+values | 0 | [1.13, 1.17, 1.18, 1.2, 1.21, 1.23, 1.24, 1.27, 1.31] |  |  |  |  |  |  |  |
| 8134 | kalsium,ionisoitunut,koneveri | mmol/l | mmol/l | 503 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  |
| 8135 | kalsium,ionisoitunut,ph7.4-korjattu | mmol/l | mmol/l | 545 | 403 | 100% | name+unit+values | 0 | [1.2, 1.23, 1.24, 1.25, 1.26, 1.27, 1.29, 1.3, 1.34] | AF[1.2,1.33] AM[1.2,1.33] | N[440];A[105] |  |  |  |  |  |
| 8136 | kalsium,ionisoitunut,ph7.4-korjattu,seerumista | mmol/l | mmol/l | 107 | 93 | 100% | name+unit+values | 0 | [1.23, 1.24, 1.25, 1.26, 1.27, 1.28, 1.28, 1.3, 1.32] | AF[1.2,1.33] AM[1.2,1.33] | N[98];A[9] |  |  |  |  |  |
| 8137 | kalsium,ionisoitunut,ph7.4-korjattu,seerumista,osatutk | mmol/l | mmol/l | 1747 | 598 | 99% | name+unit+values | 0 | [1.15, 1.18, 1.19, 1.21, 1.22, 1.24, 1.25, 1.27, 1.31] | AF[1.2,1.33] AM[1.2,1.33] | A[551];L[82];H[14] |  |  |  |  |  |
| 8138 | kalsium,ionisoitunut,ph7.4-korjattu,venaverestä,osatutk | mmol/l | mmol/l | 115 | 49 | 100% | name+unit | 0 |  |  | A[38];L[8] |  |  |  |  |  |
| 8139 | kalsium,ionisoitunut,plasmasta | mmol/l | mmol/l | 162 | 121 | 100% | name+unit+values | 0 | [1.1, 1.12, 1.14, 1.16, 1.18, 1.19, 1.22, 1.25, 1.28] | AF[1.16,1.3] AM[1.16,1.3] | N[93];L[59];H[10] |  |  |  |  |  |
| 8140 | kalsium,ionisoitunut,venaverestä,osatutk | mmol/l | mmol/l | 115 | 49 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  |
| 8141 | kalsium,ionisoitunutph | ph | ph | 5806 | 1862 | 98% | name+unit+values | 0 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.42, 7.44] |  | N[77] |  |  |  |  |  |
| 8142 | kalsium,ionsoitunut(7.4),koneveri | mmol/l | mmol/l | 502 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  |
| 8143 | p-ca-ion | mmol/l | mmol/l | 40367 | 17244 | 30% | name+unit+values | 0.13 | [1.09, 1.13, 1.15, 1.17, 1.18, 1.2, 1.21, 1.23, 1.27] | AF[1.15,1.3] AM[1.15,1.3] MF[1.15,1.3] MM[1.15,1.3] | N[2637];A[11600];L[1413];LL[8];H[233];HH[20] |  | P -Kalsium, ionisoitunut |  | Plasma | Ionized |
| 8144 | p-ca-ion |  |  | 93498 | 24402 | 70% | name+values | 99.74 | [1.1, 1.13, 1.16, 1.18, 1.2, 1.21, 1.25, 1.29, 1.33] | AF[1.15,1.3] AM[1.15,1.3] MF[1.15,1.3] | N[588];A[57];L[14];H[15] |  | P -Kalsium, ionisoitunut |  | Plasma | Ionized |
| 8145 | p-kalsium,ionisoitunut | mmol/l | mmol/l | 17656 | 6173 | 96% | name+unit+values | 0 | [1.04, 1.08, 1.1, 1.12, 1.14, 1.16, 1.17, 1.2, 1.23] | AF[1.16,1.32] AM[1.16,1.32] MF[1.16,1.32] MM[1.16,1.3] | N[5049];A[10614];L[37];H[20] |  |  |  | Plasma |  |
| 8146 | p-kalsium,ionisoitunut |  |  | 655 | 518 | 4% | name | 100 |  | AF[1.16,1.32] AM[1.16,1.3] | N[33] |  |  |  | Plasma |  |
| 8147 | p-kalsium,ionisoitunut,aktuaalinen | mmol/l | mmol/l | 1881 | 942 | 100% | name+unit+values | 0 | [1.09, 1.13, 1.15, 1.17, 1.19, 1.2, 1.22, 1.23, 1.26] |  |  |  |  |  | Plasma |  |
| 8148 | p-kalsium,ionisoitunutpika,hoitoyksiköt |  |  | 278 | 188 | 83% | name+values | 0 | [1.11, 1.14, 1.16, 1.18, 1.2, 1.22, 1.24, 1.26, 1.31] |  | A[91] |  |  |  | Plasma |  |
| 8149 | pt-kalsium,ionisoitunut | mmol/l | mmol/l | 978 | 590 | 100% | name+unit+values | 0 | [1.15, 1.19, 1.21, 1.23, 1.24, 1.25, 1.27, 1.28, 1.33] |  | N[39];L[87];H[140] |  |  |  | Patient |  |
| 8150 | pt-kalsiumionisoitunutph7.4 | mmol/l | mmol/l | 976 | 589 | 99% | name+unit+values | 0 | [1.14, 1.18, 1.2, 1.22, 1.23, 1.24, 1.26, 1.28, 1.31] |  | N[39];L[99];H[103] |  |  |  | Patient |  |
| 8151 | s-ca-ion | mmol/l | mmol/l | 548003 | 136849 | 73% | name+unit+values | 4.03 | [1.14, 1.18, 1.2, 1.21, 1.23, 1.24, 1.26, 1.28, 1.32] | AF[1.16,1.3] AM[1.16,1.3] MF[1.16,1.3] MM[1.16,1.3] | N[157144];A[71283];L[26449];LL[117];H[27856];HH[734] |  | S -Kalsium, ionisoitunut |  | Serum | Ionized |
| 8152 | s-ca-ion |  |  | 204269 | 57359 | 27% | name | 100 |  | AF[1.15,1.3] AM[1.15,1.3] | N[5521];A[20];L[59] |  | S -Kalsium, ionisoitunut |  | Serum | Ionized |
| 8153 | s-kalsium,ionisoitunut | mmol/l | mmol/l | 52615 | 19297 | 91% | name+unit+values | 0.01 | [1.14, 1.18, 1.21, 1.22, 1.24, 1.25, 1.27, 1.29, 1.33] | AF[1.16,1.3] AM[1.16,1.3] | N[8988];A[2840] |  |  |  | Serum |  |
| 8154 | s-kalsium,ionisoitunut |  |  | 5004 | 3526 | 9% | name | 100 |  | AF[1.15,1.3] AM[1.15,1.3] | N[2236] |  |  |  | Serum |  |
| 8155 | s-kalsium,ionisoitunut(osatutkimus) | mmol/l | mmol/l | 224 | 220 | 100% | name+unit+values | 0 | [1.2, 1.21, 1.23, 1.25, 1.25, 1.26, 1.28, 1.3, 1.32] | AF[1.16,1.3] | N[182] |  |  |  | Serum |  |
| 8156 | s-kalsium,ionisoitunut,aktuaali | mmol/l | mmol/l | 22839 | 8197 | 97% | name+unit+values | 0 | [1.13, 1.17, 1.19, 1.2, 1.22, 1.23, 1.25, 1.27, 1.31] |  | N[376] |  |  |  | Serum |  |
| 8157 | s-kalsium,ionisoitunut,aktuaali |  |  | 728 | 493 | 3% | name+values | 28.98 | [1.1, 1.15, 1.17, 1.18, 1.2, 1.21, 1.23, 1.25, 1.28] |  | N[530] |  |  |  | Serum |  |
| 8158 | s-kalsium,ionisoitunut,aktuaalinen | mmol/l | mmol/l | 18492 | 8127 | 100% | name+unit+values | 0 | [1.18, 1.2, 1.22, 1.23, 1.25, 1.26, 1.27, 1.29, 1.33] |  | N[2115] |  |  |  | Serum |  |
| 8159 | s-kalsium,ionisoitunut,ph7,4 |  |  | 158 | 127 | 100% | name | 100 |  |  | N[105] |  |  |  | Serum |  |
| 8160 | s-kalsium,ionisoitunut,ph7.4-korjattu | mmol/l | mmol/l | 22806 | 7944 | 99% | name+unit+values | 0.01 | [1.14, 1.17, 1.19, 1.21, 1.22, 1.24, 1.25, 1.27, 1.31] | AF[1.2,1.33] AM[1.2,1.33] | N[3767];A[5995];L[2365];H[373] |  |  |  | Serum |  |
| 8161 | s-kalsium,ionisoitunut,ph7.4-korjattu |  |  | 199 | 174 | 1% | name | 100 |  |  | N[6] |  |  |  | Serum |  |
| 8162 | s-kalsium,ionisoitunut,ph7.4korjattu | mmol/l | mmol/l | 9007 | 3036 | 99% | name+unit+values | 0 | [1.16, 1.2, 1.21, 1.22, 1.24, 1.25, 1.26, 1.28, 1.31] | AF[1.16,1.3] AM[1.16,1.3] | N[447];A[1617];L[40];H[52] |  |  |  | Serum |  |
| 8163 | s-kalsium,ionisoitunutph7.4korjattu |  |  | 529 | 320 | 100% | name+values | 1.7 | [1.12, 1.16, 1.18, 1.19, 1.2, 1.22, 1.24, 1.26, 1.28] | AF[1.2,1.33] | N[302] |  |  |  | Serum |  |
| 8164 | s-mg-ion | mmol/l | mmol/l | 4664 | 1644 | 95% | name+unit+values | 0 | [0.5, 0.54, 0.56, 0.58, 0.6, 0.62, 0.64, 0.67, 0.71] | AF[0.57,0.7] AM[0.57,0.7] | N[247];A[1747];L[103];H[57] |  |  | Magnesium, ionisoitunut | Serum | Ionized |
| 8165 | s-mg-ion |  |  | 253 | 192 | 5% | name+values | 20.55 | [0.55, 0.58, 0.6, 0.62, 0.63, 0.65, 0.67, 0.69, 0.74] | AF[0.57,0.7] AM[0.57,0.7] | A[60];H[7] |  |  | Magnesium, ionisoitunut | Serum | Ionized |
| 8166 | vb-ca-ion | mmol/l | mmol/l | 2474 | 949 | 81% | name+unit+values | 0 | [1.02, 1.08, 1.12, 1.14, 1.16, 1.18, 1.2, 1.23, 1.27] |  |  |  |  | Kalsium, ionisoitunut | Venous blood | Ionized |
| 8167 | vb-ca-ion |  |  | 567 | 172 | 19% | name | 100 |  |  |  |  |  | Kalsium, ionisoitunut | Venous blood | Ionized |
| 8168 | vb-kalsium,ionisoitunut,eitilattava | mmol/l | mmol/l | 804 | 490 | 99% | name+unit+values | 0 | [1.07, 1.13, 1.16, 1.18, 1.2, 1.22, 1.23, 1.25, 1.28] |  |  |  |  |  | Venous blood |  |
| 8169 | vb-kalsium,ionisoitunut,ph7.4-korjattu | mmol/l | mmol/l | 818 | 493 | 98% | name+unit+values | 0 | [1.04, 1.11, 1.15, 1.17, 1.19, 1.2, 1.22, 1.24, 1.27] |  | N[270];A[160];L[109];H[50] |  |  |  | Venous blood |  |

