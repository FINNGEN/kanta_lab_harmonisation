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
Here is group 129 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5883 | -neuvola1 |  |  | 593 | 420 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5884 | -respcv19 |  |  | 197 | 193 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5885 | -respvt |  |  | 3458 | 2723 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5886 | -rsv |  |  | 220 | 211 | 100% | name | 100 |  |  |  | POS 4%, NEG 96% |  |  |  |  |
| 5887 | -rsvagvt |  |  | 297 | 213 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5888 | -rsvvt |  |  | 3458 | 2723 | 100% | name | 100 |  |  | A[92] | POS 3%, NEG 96% |  |  |  |  |
| 5889 | b-eosin | e9/l | e9/l | 33276 | 12749 | 100% | name+unit+values | 0 | [0.04, 0.08, 0.11, 0.14, 0.17, 0.21, 0.25, 0.32, 0.44] | AF[0.03,0.44] AM[0.03,0.44] MF[0.03,0.44] MM[0.03,0.44] | N[8];A[5579] |  |  |  | Blood |  |
| 5890 | b-retind | osuus | % | 11249 | 5142 | 82% | name+unit+values | 0.61 | [0.4, 0.5, 0.7, 0.8, 0.9, 1, 1.2, 1.4, 1.9] |  | N[165] |  |  |  | Blood |  |
| 5891 | b-retind |  |  | 2429 | 1626 | 18% | name | 100 |  |  | N[18] |  |  |  | Blood |  |
| 5892 | b-retlnd | osuus | osuus | 111 | 96 | 77% | name+unit+values | 0 | [0.5, 0.5, 0.7, 0.7, 0.8, 0.9, 1, 1.1, 1.4] |  | N[75] |  |  |  | Blood |  |
| 5893 | b-ristaus |  |  | 4487 | 2025 | 100% | name | 100 |  |  | N[2801] | POS 3%, NEG 94% |  |  | Blood |  |
| 5894 | bentsod |  |  | 170 | 29 | 100% | name | 100 |  |  |  | POS 59%, NEG 31% |  |  |  |  |
| 5895 | bioneuvola |  |  | 2832 | 2695 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5896 | bm-resid |  |  | 474 | 137 | 100% | name | 100 |  |  | N[118] |  |  |  | Bone marrow |  |
| 5897 | e-rdv | % | % | 3960 | 1415 | 99% | name+unit+values | 0 | [12.7, 13, 13, 13.8, 14, 14, 15, 15, 17] | AF[0,15] AM[0,14] | N[960];A[1012];H[30] |  |  |  | Erythrocyte |  |
| 5898 | e-reti-ma | % | % | 227 | 56 | 100% | name+unit | 0 |  |  | N[119] |  |  |  | Erythrocyte | Macro |
| 5899 | eosin | % | % | 18343 | 13259 | 97% | name+unit+values | 0 | [1, 1.5, 1.9, 2.3, 2.7, 3.2, 3.8, 4.5, 5.9] | AF[1,6] AM[1,6] MF[1,6] | L[1633];H[1698] |  |  |  |  |  |
| 5900 | eosin |  |  | 495 | 60 | 3% | name | 9.7 |  | AF[1,6] AM[1,6] | A[462];L[17] |  |  |  |  |  |
| 5901 | fd-syto |  |  | 340 | 328 | 100% | name | 100 |  |  |  |  |  | -Irtosolututkimus, muu; Peritoneaalinesteen irtosolututkimus; Bronkuseritteen irtosolututkimus; Likvorin irtosolututkimus; Mahalaukun irtosolututkimus; Nenän irtosolututkimus; Pleuranesteen irtosolututkimus; Rintarauhaseritteen irtosolututkimus; Virtsan irtosolututkimus; Ysköksen irtosolututkimus; Kohdun irtosolututkimus; Irtosolututkimus, nivelneste; Irtosolututkimus, poskiontelo; Irtosolututkimus, silmän sidekalvo |  |  |
| 5902 | fp-fe | umol/l | umol/l | 170684 | 63198 | 99% | name+unit+values | 0.03 | [5, 7, 8.7, 10.3, 11.9, 13.6, 15.5, 18, 22] | AF[9,34] AM[9,34] MF[9,34] MM[9,34] | N[49631];A[32146];L[22762];H[1108] |  | fP-Rauta |  | Fasting plasma |  |
| 5903 | fp-fe |  |  | 1548 | 1267 | 1% | name | 100 |  | AF[9,34] AM[9,34] | N[38];A[19];L[13] | BELOW 2% | fP-Rauta |  | Fasting plasma |  |
| 5904 | fp-rauta | umol/l | umol/l | 6749 | 3757 | 93% | name+unit+values | 0.03 | [5, 7.1, 9, 10.6, 12.3, 14.2, 16, 18.6, 22.5] | AF[9,34] AM[9,34] | N[404];A[2057];L[84] |  |  |  | Fasting plasma |  |
| 5905 | fp-rauta |  |  | 543 | 470 | 7% | name+values | 11.05 | [5, 7, 8, 10, 12, 14, 16, 18, 22] | AF[9,34] AM[9,34] | N[328];A[155] |  |  |  | Fasting plasma |  |
| 5906 | fs-fe | umol/l | umol/l | 44959 | 21495 | 97% | name+unit+values | 0 | [5, 7.5, 9, 11, 13, 15, 17, 20, 24] | AF[9,34] AM[9,34] MF[9,34] MM[9,34] | N[4910];A[11156];L[1320];H[209] |  | fS-Rauta |  | Fasting serum |  |
| 5907 | fs-fe |  |  | 1241 | 816 | 3% | name+values | 52.86 | [5, 7, 9, 10, 12, 13.4, 15, 18, 23] | AF[9,34] AM[9,34] | N[293];A[344];AA[22];L[32] | BELOW <1% | fS-Rauta |  | Fasting serum |  |
| 5908 | fs-rauta | umol/l | umol/l | 156 | 123 | 90% | name+unit+values | 0 | [6, 8, 10, 12, 14, 16, 18, 21, 26] | AF[9,34] AM[9,34] | N[113] |  |  |  | Fasting serum |  |
| 5909 | l-eos-hy | % | % | 144 | 121 | 96% | name+unit+values | 1.39 | [0, 0, 1, 1, 1, 2, 2, 3, 3] |  | A[39] |  |  |  | Leukocyte |  |
| 5910 | l-eos-kd | % | % | 111 | 56 | 100% | name+unit | 0 |  | AM[1,6] | N[63];L[35];H[13] |  |  |  | Leukocyte |  |
| 5911 | l-eos-m | % | % | 7452 | 2232 | 91% | name+unit+values | 0.01 | [0, 0, 1, 1, 1, 2, 3, 3.5, 5] | AF[1,6] AM[1,6] | N[17];A[2746] |  |  |  | Leukocyte | Supine (lying down) |
| 5912 | l-eos-m |  |  | 775 | 356 | 9% | name+values | 47.23 | [0, 0, 1, 1, 1, 2, 3, 3, 5] | AF[1,6] AM[1,6] | N[38];A[286] |  |  |  | Leukocyte | Supine (lying down) |
| 5913 | l-eosin | % | % | 103921 | 22348 | 100% | name+unit+values | 0 | [1, 1, 2, 2, 3, 3, 4, 5, 6] | AF[1,5] AM[1,5] MF[1,5] MM[1,5] | A[24712] |  |  |  | Leukocyte |  |
| 5914 | l-eosin |  |  | 303 | 216 | 0% | name | 100 |  | AF[1,5] AM[1,5] | A[9] |  |  |  | Leukocyte |  |
| 5915 | l-segm | % | % | 135 | 83 | 39% | name+unit+values | 0 | [8, 17, 28, 36, 43, 48, 57, 65, 74] | AF[40,75] AM[40,75] | N[14];A[71] |  |  |  | Leukocyte |  |
| 5916 | l-segm |  |  | 207 | 122 | 61% | name+values | 46.86 | [11, 20, 31, 40, 47, 53, 58, 65, 75] | AF[40,75] AM[40,75] | N[149] |  |  |  | Leukocyte |  |
| 5917 | neuvola1 |  |  | 12334 | 7694 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5918 | neuvolanäy |  |  | 1938 | 1258 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5919 | p-fe | umol/l | umol/l | 2840 | 1754 | 79% | name+unit+values | 0 | [5.5, 7.7, 9.5, 11.2, 13.2, 14.9, 16.9, 19.4, 23.3] | AF[9,34] AM[9,34] MF[9,34] | A[211];L[584];H[45] |  |  | Rauta | Plasma |  |
| 5920 | p-fe |  |  | 760 | 564 | 21% | name+values | 35.66 | [5.1, 6.8, 8.6, 10, 12.2, 14, 16.4, 19.5, 23.5] |  | L[162];H[13] |  |  | Rauta | Plasma |  |
| 5921 | p-rasuraat | umol/l | umol/l | 153 | 51 | 62% | name+unit | 0 |  |  | A[129] |  |  |  | Plasma |  |
| 5922 | p-rauta | umol/l | umol/l | 140 | 91 | 100% | name+unit+values | 0 | [4.8, 6.5, 7.4, 10.3, 12.5, 14.8, 16.7, 21.9, 28.4] |  | A[55] |  |  |  | Plasma |  |
| 5923 | p-reumafa |  |  | 198 | 171 | 75% | name | 100 |  |  |  | BELOW 100% |  |  | Plasma |  |
| 5924 | p-rvvt-l |  |  | 1905 | 1521 | 100% | name | 100 |  |  | N[34] | POS 6%, NEG 76% |  |  | Plasma |  |
| 5925 | pt-notsd |  |  | 226 | 211 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 5926 | pt-rasukg |  |  | 109 | 104 | 100% | name | 100 |  |  | N[6] |  |  |  | Patient |  |
| 5927 | pt-rr-pa |  |  | 378 | 323 | 100% | name | 100 |  |  |  |  |  |  | Patient | Long-term / prolonged |
| 5928 | pt-sprneuvolanäytteet |  |  | 315 | 228 | 100% | name | 100 |  |  | N[82] |  |  |  | Patient |  |
| 5929 | pt-syke | times/min | times/min | 159 | 146 | 100% | name+unit+values | 0 | [55, 60, 63, 67, 71, 74, 78, 83, 89] |  |  |  |  |  | Patient |  |
| 5930 | pt-syn |  |  | 947 | 594 | 100% | name | 100 |  |  | N[947] |  |  |  | Patient |  |
| 5931 | rasvat |  |  | 811 | 461 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5932 | rauta | umol/l | umol/l | 4737 | 2896 | 97% | name+unit+values | 0 | [5.2, 7.4, 9.2, 10.9, 12.5, 14.2, 16.1, 18.6, 22.9] | AF[9,34] AM[9,34] MM[5,25] | N[3068];A[127];L[1227];H[91] |  |  |  |  |  |
| 5933 | rauta |  |  | 170 | 124 | 3% | name+values | 44.71 | [3, 4.2, 4.9, 5.5, 6, 7.3, 7.9, 8.6, 8.9] |  | A[94] |  |  |  |  |  |
| 5934 | resgnsvi |  |  | 2111 | 966 | 100% | name | 100 |  |  |  | NEG 11% |  |  |  |  |
| 5935 | reuma |  |  | 264 | 255 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5936 | rsv |  |  | 1507 | 946 | 100% | name | 100 |  |  |  | POS 2%, NEG 98% |  |  |  |  |
| 5937 | s-leusyto |  |  | 276 | 37 | 100% | name | 100 |  |  | A[12] |  |  |  | Serum |  |
| 5938 | s-reumapa |  |  | 172 | 167 | 100% | name | 100 |  |  | N[7] |  |  |  | Serum |  |
| 5939 | s-reumpak |  |  | 583 | 570 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 5940 | s-rsvcf | titre | titre | 605 | 521 | 58% | name+unit+values | 0 | [8, 8, 8, 8, 8, 16, 16, 32, 32] |  | N[11];H[6] |  |  |  | Serum |  |
| 5941 | s-rsvcf |  |  | 447 | 395 | 42% | name | 91.05 |  |  | N[27] | BELOW 84% |  |  | Serum |  |
| 5942 | s-tes-vlik | pmol/l | pmol/l | 3054 | 2284 | 98% | name+unit+values | 0 | [132, 163, 184, 200, 217, 234, 255, 280, 327] | AM[220,800] | L[1402];H[13] |  |  |  | Serum |  |
| 5943 | s-tesmsvl | pmol/l | pmol/l | 151 | 137 | 100% | name+unit+values | 0.66 | [8, 9, 12, 14, 16, 22, 28, 47, 140] |  | N[77];A[8];L[39];H[17] |  |  |  | Serum |  |
| 5944 | s-testo-vl | pmol/l | pmol/l | 1580 | 911 | 81% | name+unit+values | 0 | [89, 124, 145, 163, 183, 203, 230, 266, 334] | AM[190,560] | N[12];A[815] |  |  |  | Serum |  |
| 5945 | s-testo-vl |  |  | 381 | 223 | 19% | name+values | 49.08 | [69, 109, 118, 129, 142, 148, 157, 174, 243] |  | A[172] |  |  |  | Serum |  |
| 5946 | s-testoms | nmol/l | nmol/l | 869 | 572 | 90% | name+unit+values | 0 | [0.4, 0.6, 0.9, 1.2, 1.8, 3.5, 7.3, 11.3, 15.5] | AF[0.4,2] | N[409];A[84];L[118];H[101] |  |  |  | Serum |  |
| 5947 | s-testov | % | % | 149 | 118 | 69% | name+unit+values | 0 | [1, 1.2, 1.3, 1.4, 1.5, 1.5, 1.6, 1.7, 1.8] | AM[0.9,2.1] |  |  |  |  | Serum |  |
| 5948 | testo/shbg |  |  | 667 | 523 | 100% | name+values | 0 | [9.3, 15.3, 23.3, 36.8, 69, 220.6, 343.8, 438, 592.6] | AM[410,1400] | A[244] |  |  |  |  |  |
| 5949 | ts-resepto |  |  | 1079 | 933 | 100% | name | 100 |  |  | A[74] |  |  |  | Tissue |  |
| 5950 | u-kems-hy |  |  | 1450 | 960 | 100% | name | 100 |  |  |  | POS 21%, NEG 13% |  |  | Urine |  |
| 5951 | u-raskaus |  |  | 157 | 130 | 100% | name | 100 |  |  |  | NEG 89% |  |  | Urine |  |
| 5952 | u-resist. |  |  | 931 | 326 | 100% | name | 100 |  |  | N[931] |  |  |  | Urine |  |
| 5953 | u-sed |  |  | 2162 | 622 | 100% | name | 100 |  |  | N[2162] |  |  |  | Urine |  |
| 5954 | u-sg | kg/l | kg/l | 3821 | 2147 | 98% | name+unit+values | 0 | [1.005, 1.01, 1.01, 1.01, 1.015, 1.015, 1.02, 1.02, 1.025] |  | N[130] |  |  |  | Urine |  |

