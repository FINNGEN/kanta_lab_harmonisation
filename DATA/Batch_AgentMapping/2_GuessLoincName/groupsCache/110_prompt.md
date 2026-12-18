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
Here is group 110 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4963 | -albumiini,seerumi,elektroforeesifraktio(g/l) | g/l | g/l | 1065 | 282 | 99% | name+unit+values | 0 | [31.9, 34.3, 36, 37.2, 38.2, 39.4, 40.8, 42.1, 44.4] |  | N[132];A[427];L[267] |  |  |  |  |  |
| 4964 | -alfa-1-globuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1067 | 282 | 100% | name+unit+values | 0 | [1.6, 1.9, 2.4, 2.6, 2.8, 3, 3.2, 3.4, 3.9] |  | N[309];A[142];H[93] |  |  |  |  |  |
| 4965 | -alfa-2-globuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1068 | 282 | 100% | name+unit+values | 0 | [5.3, 5.9, 6.2, 6.6, 6.9, 7.3, 7.6, 8.3, 9.3] |  | N[316];A[251];L[29];H[63] |  |  |  |  |  |
| 4966 | -beta-1-globuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1069 | 282 | 100% | name+unit+values | 0 | [3.2, 3.5, 3.7, 3.8, 4, 4.1, 4.3, 4.5, 4.8] |  | N[330];A[189];L[69];H[9] |  |  |  |  |  |
| 4967 | -beta-2-globuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1069 | 282 | 100% | name+unit+values | 0 | [1.9, 2.1, 2.3, 2.5, 2.7, 2.9, 3.1, 3.6, 4.1] |  | N[321];A[97];L[53];H[34] |  |  |  |  |  |
| 4968 | -gammaglobuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1065 | 282 | 99% | name+unit+values | 0 | [3.1, 3.9, 4.9, 6.2, 7.7, 9, 10.6, 13, 17.9] |  | N[144];A[422];L[194];H[69] |  |  |  |  |  |
| 4969 | -trfesat | % | % | 63344 | 27750 | 99% | name+unit+values | 0.04 | [9, 13.1, 17, 20, 23, 26, 30, 34, 42] | AF[15,50] AM[15,50] MF[15,50] MM[15,50] | N[12109];A[5306];L[4069];H[1099] |  | -Transferriinin rautakyllästeisyys |  |  |  |
| 4970 | -trfesat |  |  | 728 | 625 | 1% | name | 100 |  | AF[15,50] AM[15,50] | N[71];A[41] |  | -Transferriinin rautakyllästeisyys |  |  |  |
| 4971 | b-fidd | mg/l | mg/l | 1820 | 1414 | 82% | name+unit+values | 0.16 | [0.16, 0.2, 0.25, 0.3, 0.37, 0.47, 0.59, 0.8, 1.4] | AF[0,0.5] AM[0,0.49] | N[898];A[525];H[133] |  | B -Fibriinin D-dimeerit |  | Blood |  |
| 4972 | b-fidd-o | mg/l | mg/l | 814 | 627 | 67% | name+unit+values | 0 | [0.16, 0.21, 0.27, 0.32, 0.4, 0.5, 0.62, 0.9, 1.51] | AF[0.1,0.5] AM[0.1,0.5] | N[342];A[64];H[208] |  |  | Fibriinin D-dimeerit (kval) | Blood | Qualitative test (also semi-quantitative) |
| 4973 | b-siklosporiinia,massaspektrometrinen | ug/l | ug/l | 1083 | 83 | 96% | name+unit+values | 0 | [49.4, 59, 67, 75.9, 83, 93.3, 104.9, 124.2, 163.4] |  |  |  |  |  | Blood |  |
| 4974 | b-takrolimuusi,massaspekrometrinen | ug/l | ug/l | 563 | 35 | 100% | name+unit | 0 |  |  |  |  |  |  | Blood |  |
| 4975 | b-takrolimuusi,massaspektrometrinen | ug/l | ug/l | 3457 | 192 | 96% | name+unit+values | 0 | [4.5, 5.2, 5.7, 6.2, 6.6, 7.2, 8, 8.9, 10.4] |  |  |  |  |  | Blood |  |
| 4976 | e-coomb-o | estimate | estimate | 577 | 502 | 3% | name+unit | 100 |  |  |  |  | E -Coombs, suora (mono- tai polyspesifinen antiseerumi) (kval) |  | Erythrocyte | Qualitative test (also semi-quantitative) |
| 4977 | e-coomb-o |  |  | 16741 | 10384 | 97% | name | 99.53 |  |  | N[1612];A[855] | POS 22%, NEG 74% | E -Coombs, suora (mono- tai polyspesifinen antiseerumi) (kval) |  | Erythrocyte | Qualitative test (also semi-quantitative) |
| 4978 | e-coombm |  |  | 684 | 560 | 100% | name | 100 |  |  | N[21] | POS <1%, NEG 18% | E -Coombs, suora (monospesifinen antiseerumi) |  | Erythrocyte |  |
| 4979 | e-coombp |  |  | 1439 | 1205 | 100% | name+values | 92.84 | [1, 1, 1, 1, 1, 1, 1, 2, 3] |  | N[254];A[34] | POS 18%, NEG 77% | E -Coombs, suora (polyspesifinen antiseerumi) |  | Erythrocyte |  |
| 4980 | fp-transferriininrautakyllästeisyys | % | % | 5447 | 3140 | 99% | name+unit+values | 0 | [9, 13, 17, 20, 23, 26, 29, 34, 41] | AF[17,52] AM[17,52] | N[941];A[1442];L[235];H[15] |  |  |  | Fasting plasma |  |
| 4981 | fp-transferriininrautasaturaatio | % | % | 730 | 600 | 98% | name+unit+values | 0.14 | [7, 11, 15, 17, 20, 23, 27, 31, 38] |  | A[306] |  |  |  | Fasting plasma |  |
| 4982 | fp-trfesat | % | % | 98266 | 35128 | 98% | name+unit+values | 0.03 | [9, 13, 16, 19, 22, 25, 28, 33, 40] | AF[17,52] AM[17,52] MF[17,52] MM[17,52] | N[31921];A[12114];L[17265];H[2123] |  |  | -Transferriinin rautakyllästeisyys | Fasting plasma |  |
| 4983 | fp-trfesat |  |  | 2401 | 1942 | 2% | name | 100 |  | AF[17,52] AM[17,52] | N[23] |  |  | -Transferriinin rautakyllästeisyys | Fasting plasma |  |
| 4984 | fs-transferiininrautakyllästeisyys |  |  | 3833 | 2212 | 100% | name+values | 41.04 | [0.08, 0.12, 0.15, 0.19, 0.22, 0.25, 0.28, 0.32, 0.4] | AF[0.15,0.45] AM[0.15,0.45] | N[818];A[812];L[359];H[69] |  |  |  | Fasting serum |  |
| 4985 | fs-trfesat | % | % | 1915 | 1017 | 14% | name+unit+values | 0 | [7, 11, 14, 17, 20, 23, 27, 32, 39] | AF[17,52] AM[17,52] | A[7];L[67];H[11] |  |  | -Transferriinin rautakyllästeisyys | Fasting serum |  |
| 4986 | fs-trfesat | osuus | ratio | 11503 | 5198 | 81% | name+unit+values | 0 | [0.09, 0.13, 0.16, 0.19, 0.22, 0.25, 0.29, 0.34, 0.42] | AF[0.15,0.45] AM[0.15,0.45] MF[0.15,0.45] MM[0.15,0.45] | N[202];A[3842];L[46] |  |  | -Transferriinin rautakyllästeisyys | Fasting serum |  |
| 4987 | fs-trfesat |  |  | 692 | 439 | 5% | name | 100 |  | AF[0.15,0.45] AM[0.15,0.45] | A[143] |  |  | -Transferriinin rautakyllästeisyys | Fasting serum |  |
| 4988 | gamma-fraktio,seerumista | g/l | g/l | 980 | 345 | 100% | name+unit+values | 0 | [3.7, 5.2, 6.4, 7.5, 8.3, 9.4, 10.5, 12.9, 19.7] |  | A[378] |  |  |  |  |  |
| 4989 | klotsapiini,seerumi | nmol/l | nmol/l | 1414 | 76 | 96% | name+unit+values | 0 | [627, 1061, 1280, 1444, 1599, 1758, 1946, 2144, 2626] | AF[1100,1800] AM[1100,1800] | A[526];L[120];H[202] |  |  |  |  |  |
| 4990 | m-komponentti-1,seerumista | g/l | g/l | 927 | 318 | 90% | name+unit+values | 0 | [0, 0, 0, 0, 0, 2, 4.5, 7.9, 17.4] |  | A[412] |  |  |  | Muscle |  |
| 4991 | p-amylaasi,haimaperäinen | u/l | u/l | 4257 | 2223 | 73% | name+unit+values | 0 | [23, 25, 28, 31, 34, 38, 43, 52, 76] | AF[0,65] AM[0,65] | N[15];A[554] |  |  |  | Plasma |  |
| 4992 | p-amylaasi,haimaperäinen |  |  | 1551 | 925 | 27% | name | 100 |  | AF[0,65] AM[0,65] |  | BELOW 31% |  |  | Plasma |  |
| 4993 | p-amylp | u/l | u/l | 102430 | 41180 | 85% | name+unit+values | 0 | [15, 20, 23, 27, 30, 34, 40, 51, 83] | AF[10,65] AM[10,65] MF[14,54] MM[14,54] | N[40641];A[8617];L[1081];H[6516];HH[2312] |  | P -Amylaasi, haimaperäinen |  | Plasma |  |
| 4994 | p-amylp |  |  | 18231 | 9379 | 15% | name | 100 |  | AF[0,65] AM[0,65] | N[15078];A[414];L[286] | BELOW 98% | P -Amylaasi, haimaperäinen |  | Plasma |  |
| 4995 | p-c1inhbk | % | % | 1496 | 1236 | 87% | name+unit+values | 0.07 | [78, 91, 99, 105, 111, 118, 125, 131, 144] | AF[70,130] AM[70,] | N[123];A[85];H[23] |  | P -C1-Esteraasin inhibiittori, aktiivisuus |  | Plasma |  |
| 4996 | p-fibriinidimeerit | mg/l | mg/l | 591 | 536 | 91% | name+unit+values | 0 | [0.2, 0.3, 0.4, 0.4, 0.5, 0.7, 0.9, 1.4, 2.3] | AF[0,0.5] AM[0,0.5] | N[317];H[274] |  |  |  | Plasma |  |
| 4997 | p-fibriinind-dimeerit | mg/l | mg/l | 1586 | 1358 | 86% | name+unit+values | 0.19 | [0.3, 0.3, 0.4, 0.6, 0.7, 0.9, 1.3, 1.9, 3.8] | AF[,0.5] AM[,0.5] | N[22];A[1021];H[16] |  |  |  | Plasma |  |
| 4998 | p-fidd | mg/l | mg/l | 135920 | 75985 | 81% | name+unit+values | 0.52 | [0.22, 0.3, 0.4, 0.53, 0.7, 1, 1.4, 2.1, 4.3] | AF[0,0.5] AM[0,0.5] MF[,0.5] MM[,0.5] | N[14555];A[48914];AA[14];H[35105];HH[242] |  | P -Fibriinin D-dimeerit |  | Plasma |  |
| 4999 | p-fidd |  |  | 30907 | 23342 | 19% | name | 100 |  | AF[0,0.5] AM[0,0.5] MF[,0.5] MM[,0.5] | N[7782];A[903];AA[18];L[8];H[118];HH[9] | POS <1%, NEG 2%, ABOVE 2%, BELOW 90% | P -Fibriinin D-dimeerit |  | Plasma |  |
| 5000 | p-fidd-o | mg/l | mg/l | 13715 | 11102 | 82% | name+unit+values | 0 | [0.1, 0.2, 0.2, 0.2, 0.3, 0.3, 0.4, 0.6, 1] | AF[0,0.5] AM[0,0.5] | N[1006];A[291];H[2580] |  | P -Fibriinin D-dimeerit (kval) |  | Plasma | Qualitative test (also semi-quantitative) |
| 5001 | p-fidd-o |  |  | 2981 | 2625 | 18% | name+values | 77.52 | [0.2, 0.2, 0.3, 0.3, 0.4, 0.5, 0.7, 0.9, 1.6] | AF[,0.5] AM[,0.5] | N[59];A[48];H[265] | POS 1%, NEG 4%, ABOVE 4%, BELOW 61% | P -Fibriinin D-dimeerit (kval) |  | Plasma | Qualitative test (also semi-quantitative) |
| 5002 | p-il2r | u/ml | u/ml | 8100 | 3122 | 99% | name+unit+values | 0.04 | [233, 280, 328, 383, 452, 545, 692, 965, 1808] | AF[160,620] AM[160,620] MF[160,620] MM[160,620] | N[2967];A[1531];L[52];H[1329] |  | P -Interleukiini-2:n reseptori, liukoinen |  | Plasma |  |
| 5003 | p-tfr | mg/l | mg/l | 204689 | 84473 | 92% | name+unit+values | 0.01 | [0.9, 1.5, 2.2, 2.6, 3, 3.4, 4, 4.8, 6.4] | AF[1.8,4.4] AM[1.8,4.7] MF[0,1.8] MM[0,1.8] | N[46683];A[44009];L[800];H[20802] |  | P -Transferriinireseptori, liukoinen |  | Plasma |  |
| 5004 | p-tfr |  |  | 17356 | 12822 | 8% | name | 100 |  | AF[0,1.2] AM[0,1.4] MF[0,1.8] MM[0,1.8] | N[9800];A[32];H[29] | ABOVE <1%, BELOW 88% | P -Transferriinireseptori, liukoinen |  | Plasma |  |
| 5005 | p-transferriininrautakyllästeisyys,fp-fe/tr,fp-fe/tran,fp-fe/trans | % | % | 628 | 423 | 100% | name+unit+values | 0 | [9, 13, 15, 18, 21, 24, 27, 32, 38] |  | L[123];H[7] |  |  |  | Plasma |  |
| 5006 | p-transferriinireseptori | mg/l | mg/l | 2398 | 1454 | 52% | name+unit+values | 0 | [0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.3, 1.5, 2] | AF[0,1.2] AM[0,1.4] | N[148];A[669];H[58] |  |  |  | Plasma |  |
| 5007 | p-transferriinireseptori |  |  | 2179 | 1859 | 48% | name+values | 11.66 | [2.2, 2.5, 2.8, 3, 3.4, 3.8, 4.3, 5.1, 6.3] | AF[1.7,4.1] AM[1.7,4.1] | N[1347];A[628] | BELOW 11% |  |  | Plasma |  |
| 5008 | p-transferriinireseptori,liukoinen | mg/l | mg/l | 2963 | 2069 | 97% | name+unit+values | 0 | [0.9, 1.2, 1.9, 2.4, 2.8, 3.2, 3.8, 4.6, 6.2] | AF[1.8,4.6] | A[906] |  |  |  | Plasma |  |
| 5009 | p-troponiinit,kvantitatiivinen | ng/l | ng/l | 1302 | 573 | 97% | name+unit+values | 0 | [5, 8, 10, 13, 16, 21, 29, 45, 97] |  | A[724] |  |  |  | Plasma |  |
| 5010 | proteiini,fraktiot,seerumista |  |  | 1357 | 396 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5011 | proteiini,ty,seerumista | g/l | g/l | 910 | 309 | 100% | name+unit+values | 0 | [57, 60, 63, 65, 67, 68, 70, 73, 78] |  | A[308] |  |  |  |  |  |
| 5012 | pt-polamb |  |  | 28576 | 25770 | 100% | name | 100 |  |  | N[1468];A[9];IND[15] |  | Pt-Yöpolygrafia, ambulatorinen |  | Patient |  |
| 5013 | pt-polamb1 |  |  | 670 | 625 | 100% | name | 100 |  |  | N[86];A[77] |  | Pt-Yöpolygrafia, suppea, ambulatorinen |  | Patient |  |
| 5014 | pt-yöpolygrafia,ambulatorinen,hyvinsuppeaunirekisteröintikotona |  |  | 807 | 644 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 5015 | s-b12-tc2 | pmol/l | pmol/l | 246844 | 133495 | 54% | name+unit+values | 0.22 | [52.2, 66, 77, 86.8, 96, 105, 115, 125, 141] | AF[35,] AM[35,] MF[35,] MM[35,] | N[75383];A[5027];L[1929];H[769] |  | S -B12-vitamiini, transkobalamiini II:een sitoutunut |  | Serum |  |
| 5016 | s-b12-tc2 |  |  | 206153 | 117024 | 46% | name | 100 |  | AF[35,] AM[35,] MF[35,] MM[35,] | N[74617];A[176];L[8239];H[21] | ABOVE 96%, BELOW <1% | S -B12-vitamiini, transkobalamiini II:een sitoutunut |  | Serum |  |
| 5017 | s-b12-vitamiini,aktiivinen | pmol/l | pmol/l | 1762 | 1272 | 71% | name+unit+values | 0 | [58, 75, 89, 101, 115, 128, 153, 178, 211] | AF[50,] | N[27];A[88];L[26] |  |  |  | Serum |  |
| 5018 | s-b12-vitamiini,aktiivinen |  |  | 713 | 645 | 29% | name+values | 89.2 | [64, 71, 87, 95, 102, 116, 128, 135, 140] | AF[50,] AM[50,] | N[297] | ABOVE 88% |  |  | Serum |  |
| 5019 | s-b12-vitamiini,transkobalamiiniii:eensitoutun | pmol/l | pmol/l | 2545 | 1885 | 36% | name+unit+values | 0 | [53, 67, 79, 89, 100, 109, 118, 126, 136] | AM[35,] | A[75] |  |  |  | Serum |  |
| 5020 | s-b12-vitamiini,transkobalamiiniii:eensitoutun |  |  | 4430 | 3302 | 64% | name | 100 |  | AF[35,] AM[35,] |  | ABOVE 99% |  |  | Serum |  |
| 5021 | s-b12-vitamiini,transkobalamiiniii:eensitoutunut |  |  | 3039 | 2944 | 100% | name+values | 8.95 | [58, 72, 84, 96, 108, 122, 139, 156, 203] | AF[38,] AM[38,] | N[2990] | ABOVE 9% |  |  | Serum |  |
| 5022 | s-b12-vitamiini,transkobalamiiniii:nsitoutunut | pmol/l | pmol/l | 2019 | 1803 | 63% | name+unit+values | 0 | [50.4, 63.8, 74.6, 83.7, 92.7, 102, 111, 122, 135] | AF[35,] | N[1965];L[54] |  |  |  | Serum |  |
| 5023 | s-b12-vitamiini,transkobalamiiniii:nsitoutunut |  |  | 1162 | 1070 | 37% | name | 100 |  | AF[35,] |  |  |  |  | Serum |  |
| 5024 | s-b12-vitamiini.aktiivinen | pmol/l | pmol/l | 3362 | 2793 | 61% | name+unit+values | 0 | [54, 66, 77, 87, 97, 105, 115, 125, 137] | AF[35,] AM[35,] | A[55] |  |  |  | Serum |  |
| 5025 | s-b12-vitamiini.aktiivinen |  |  | 2155 | 1780 | 39% | name | 100 |  | AF[35,] AM[35,] |  | ABOVE 99% |  |  | Serum |  |
| 5026 | s-c1inh | g/l | g/l | 1672 | 1394 | 79% | name+unit+values | 0.12 | [0.23, 0.25, 0.27, 0.28, 0.3, 0.31, 0.33, 0.35, 0.4] | AF[0.21,0.39] AM[0.2,0.45] | N[449];A[90];L[26];H[27] |  | S -C1-Esteraasin inhibiittori |  | Serum |  |
| 5027 | s-mta | nmol/l | nmol/l | 1086 | 796 | 12% | name+unit+values | 41.71 | [0.1, 0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.3, 0.7] | AF[0,0.1] AM[0,0.1] | N[15];A[344];H[138] |  | S -Metoksityramiini (3-) seerumista |  | Serum |  |
| 5028 | s-mta |  |  | 8252 | 6440 | 88% | name | 99.75 |  | AF[0,0.1] AM[0,0.1] MF[,0.1] MM[,0.1] | N[2093];A[32] | BELOW 99% | S -Metoksityramiini (3-) seerumista |  | Serum |  |
| 5029 | s-testosteroni,seerumista | nmol/l | nmol/l | 596 | 357 | 79% | name+unit+values | 0 | [1.9, 5.5, 8.3, 10.1, 12, 14.3, 16.9, 19.8, 25.4] | AM[10,38] | N[12];A[217] |  |  |  | Serum |  |
| 5030 | s-tfr | mg/l | mg/l | 84856 | 40329 | 98% | name+unit+values | 0 | [1, 1.2, 1.5, 1.9, 2.31, 2.8, 3.3, 4.1, 5.6] | AF[0.8,1.8] AM[0.8,1.8] MF[0.8,2.7] MM[0.8,1.8] | N[8563];A[17812];L[701];H[8443];HH[79] |  | S -Transferriinireseptori, liukoinen |  | Serum |  |
| 5031 | s-tfr |  |  | 1564 | 1309 | 2% | name | 100 |  | AF[0.8,1.8] AM[0.8,1.8] | N[11];A[376] | ABOVE 12%, BELOW <1% | S -Transferriinireseptori, liukoinen |  | Serum |  |
| 5032 | s-transferriinireseptori | mg/l | mg/l | 3526 | 2314 | 100% | name+unit+values | 0 | [2.3, 2.6, 2.9, 3.3, 3.6, 4, 4.5, 5.3, 7] | AF[1.7,4.1] | N[2214];L[19];H[1293] |  |  |  | Serum |  |
| 5033 | siklosporiinia,massaspektrometrinen,verestä | ug/l | ug/l | 645 | 66 | 95% | name+unit+values | 0 | [53, 65, 72, 79, 86, 93, 101, 113, 144] |  |  |  |  |  |  |  |
| 5034 | takrolimuusi,massaspektrometrinen,verestä | ug/l | ug/l | 602 | 66 | 98% | name+unit+values | 0 | [4.1, 4.6, 5.3, 5.8, 6.4, 6.9, 7.5, 8.1, 9.1] |  |  |  |  |  |  |  |
| 5035 | transferriininrautakyllästeisyys | % | % | 4448 | 2485 | 90% | name+unit+values | 0 | [8, 11, 15, 18, 21, 24, 27, 32, 39] | AF[15,50] AM[15,50] | N[124];A[1332] |  |  |  |  |  |
| 5036 | transferriininrautakyllästeisyys |  |  | 511 | 445 | 10% | name+values | 11.55 | [8.1, 11.4, 14.6, 17.7, 20.1, 23.1, 26.9, 30.6, 36.6] |  |  |  |  |  |  |  |
| 5037 | transferriininrautakyllästeisyys(fp-) | % | % | 612 | 459 | 97% | name+unit+values | 0 | [11, 15, 18, 21, 25, 28, 32, 37, 43] | AF[17,52] AM[17,52] | N[451];A[161] |  |  |  |  |  |
| 5038 | u-pregabaliini,kvalitatiivinen |  |  | 527 | 32 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Urine |  |

