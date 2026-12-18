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
Here is group 1129 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5791 | adalimumabi | mg/l | mg/l | 247 | 172 | 86% | name+unit+values | 0 | [4.06, 5.95, 7.34, 8.72, 10.3, 11.6, 12.7, 14.2, 16.1] |  |  |  |  |  |  |  |
| 5792 | alaniiniaminotransferaasi,plasmasta | u/l | u/l | 122 | 63 | 83% | name+unit+values | 0 | [14, 17, 19, 22, 25, 28, 33, 41, 57] | AF[,35] AM[,50] | N[96];A[26] |  |  |  |  |  |
| 5793 | alkalinenfosfataasi | u/l | u/l | 7240 | 4832 | 94% | name+unit+values | 0 | [52, 59, 66, 72, 79, 86, 96, 111, 143] | AF[35,105] AM[35,105] | N[5495];A[29];L[62];H[1593] |  |  |  |  |  |
| 5794 | alkalinenfosfataasi |  |  | 475 | 252 | 6% | name | 100 |  |  | N[106] |  |  |  |  |  |
| 5795 | aminoklonatsepaami |  |  | 107 | 53 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5796 | aspartaattiaminotransferaasi | u/l | u/l | 620 | 442 | 85% | name+unit+values | 0 | [20, 22, 25, 27, 29, 32, 37, 42, 65] | AF[15,35] AM[15,45] | N[466];H[142] |  |  |  |  |  |
| 5797 | aspartaattiaminotransferaasi |  |  | 112 | 21 | 15% | name | 100 |  |  | N[11] |  |  |  |  |  |
| 5798 | b-agalak |  |  | 107 | 85 | 88% | name | 100 |  |  |  |  |  | Alfa-galaktosidaasi | Blood |  |
| 5799 | erikoislääkärinkonsultaatio |  |  | 121 | 111 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5800 | f-transfo |  |  | 116 | 91 | 100% | name | 100 |  |  | A[29] | NEG 70% |  | Lymfoblastitransformaatio | Feces |  |
| 5801 | fp-glutamyylitransferaasi | u/l | u/l | 102 | 53 | 100% | name+unit | 0 |  |  | N[55];H[47] |  |  |  | Fasting plasma |  |
| 5802 | fp-reniini,konsentraatio | mu/l | mu/l | 426 | 273 | 97% | name+unit+values | 0 | [2.7, 4.2, 7.1, 10.8, 15.4, 22.4, 37.1, 71.9, 155.9] | AF[4.4,46] AM[4.4,46] | N[159];A[129];L[27];H[42] |  |  |  | Fasting plasma |  |
| 5803 | fp-reninm | mu/l | mu/l | 1660 | 1119 | 91% | name+unit+values | 0.54 | [3, 5, 8.8, 12.3, 17.5, 25.9, 39.3, 68.7, 151.3] | AF[4.4,46] AM[4.4,46] | N[23];A[498];L[53];H[59] |  | fP-Reniini, konsentraatio |  | Fasting plasma |  |
| 5804 | fp-reninm |  |  | 158 | 135 | 9% | name | 64.56 |  | AF[4.4,46] | N[13];A[46];L[17];H[6] | ABOVE 5%, BELOW 20% | fP-Reniini, konsentraatio |  | Fasting plasma |  |
| 5805 | fs-alaniiniaminotransferaasi | u/l | u/l | 404 | 283 | 100% | name+unit+values | 0 | [11, 14, 16, 19, 21, 24, 28, 35, 48] |  | N[352];H[52] |  |  |  | Fasting serum |  |
| 5806 | fs-alkalinenfosfataasi | u/l | u/l | 114 | 59 | 100% | name+unit | 0 |  |  | N[84] |  |  |  | Fasting serum |  |
| 5807 | fs-angiotensiini-1-konvertaasi | u/l | u/l | 221 | 159 | 89% | name+unit+values | 0 | [22, 28, 36, 42, 50, 58, 64, 69, 89] | AF[9,65] AM[,65] | N[20];A[48];H[15] |  |  |  | Fasting serum |  |
| 5808 | glutamyylitransferaasi | u/l | u/l | 2092 | 1405 | 93% | name+unit+values | 0 | [15, 19, 23, 30, 38, 49, 66, 101, 188] | AF[0,40] | N[1258];A[59];H[775] |  |  |  |  |  |
| 5809 | glutamyylitransferaasi |  |  | 151 | 73 | 7% | name | 100 |  |  | N[39] |  |  |  |  |  |
| 5810 | konsulf |  |  | 127 | 124 | 100% | name | 100 |  |  |  |  | Kliinisen fysiologian konsultaatio |  |  |  |
| 5811 | l-basofiilit,automaatio | % | % | 15896 | 5750 | 98% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[495];A[2206];H[124] |  |  |  | Leukocyte |  |
| 5812 | l-basofiilit,automaatio |  |  | 263 | 222 | 2% | name+values | 1.9 | [0, 0, 0, 1, 1, 1, 1, 1, 1] | AF[0,1] | N[227] |  |  |  | Leukocyte |  |
| 5813 | l-eosnofiilit,automaatio |  |  | 259 | 219 | 100% | name+values | 0 | [0, 1, 1, 2, 2, 3, 4, 4, 6] | AF[1,6] | N[176];L[58];H[25] |  |  |  | Leukocyte |  |
| 5814 | l-lymfoosyytit,automaatio |  |  | 260 | 220 | 100% | name+values | 0 | [13, 18, 20, 23, 26, 29, 33, 36, 40] | AF[20,45] | N[171];L[75];H[14] |  |  |  | Leukocyte |  |
| 5815 | l-monosyytit,automaatio | % | % | 27343 | 10057 | 99% | name+unit+values | 0 | [6, 7, 7, 8, 9, 9, 10, 11, 13] | AF[1,11] AM[1,11] MF[1,11] | N[4148];A[5265];H[159] |  |  |  | Leukocyte |  |
| 5816 | l-monosyytit,automaatio |  |  | 283 | 238 | 1% | name+values | 8.48 | [6, 7, 7, 8, 8, 9, 10, 11, 13] | AF[1,11] AM[1,11] | N[213];H[54] |  |  |  | Leukocyte |  |
| 5817 | l-neutrofiilit,automaatio | % | % | 27346 | 10057 | 99% | name+unit+values | 0 | [41, 47, 51, 54, 57, 60, 63, 67, 73] | AF[41,81] AM[41,81] MF[41,81] | N[4204];A[3259];L[41];H[13] |  |  |  | Leukocyte |  |
| 5818 | l-neutrofiilit,automaatio |  |  | 321 | 264 | 1% | name+values | 19 | [44, 49, 54, 57, 61, 64, 67, 71, 76] | AF[41,81] AM[41,81] | N[239];L[19];H[9] |  |  |  | Leukocyte |  |
| 5819 | li-ada |  |  | 220 | 213 | 75% | name | 100 |  |  | N[8] | BELOW 93% | Li-Adenosiinideaminaasi |  | Cerebrospinal fluid |  |
| 5820 | p-alkaalinenfosfataasi | u/l | u/l | 268 | 172 | 94% | name+unit+values | 0 | [54, 63, 69, 75, 83, 90, 98, 109, 130] | AF[35,105] AM[35,105] | N[207];A[61] |  |  |  | Plasma |  |
| 5821 | p-asat | u/l | u/l | 493773 | 147005 | 97% | name+unit+values | 0.01 | [17, 20, 22, 24, 27, 30, 35, 45, 70] | AF[15,35] AM[15,45] MF[15,50] MM[,50] | N[98292];A[95902];L[8753];H[32318] |  | P -Aspartaattiaminotransferaasi |  | Plasma |  |
| 5822 | p-asat | umol/l | umol/l | 216 | 150 | 0% | name+unit+values | 0 | [18, 20, 22, 25, 27, 29, 33, 38, 51] | AF[15,] AM[15,] | N[176];A[40] |  | P -Aspartaattiaminotransferaasi |  | Plasma |  |
| 5823 | p-asat |  |  | 15407 | 7872 | 3% | name | 100 |  | AF[15,35] AM[15,45] MF[,35] MM[,50] | N[477];A[1963];L[603];H[55] | ABOVE <1%, BELOW 7% | P -Aspartaattiaminotransferaasi |  | Plasma |  |
| 5824 | p-aspartaattiaminotransferaasi | u/l | u/l | 13617 | 8088 | 98% | name+unit+values | 0 | [15, 18, 20, 22, 25, 27, 31, 37, 54] | AF[15,35] AM[15,45] | N[828];A[3522];H[26] |  |  |  | Plasma |  |
| 5825 | p-aspartaattiaminotransferaasi |  |  | 308 | 243 | 2% | name | 94.81 |  | AF[15,35] AM[15,45] | N[13];A[79] | BELOW 26% |  |  | Plasma |  |
| 5826 | p-urea,resirkulaatio | mmol/l | mmol/l | 314 | 77 | 100% | name+unit+values | 0 | [4.3, 9.1, 13.3, 15.1, 16.2, 17.9, 19.4, 21.3, 23.5] |  | N[56] |  |  |  | Plasma |  |
| 5827 | pf-ace | u/l | u/l | 324 | 298 | 66% | name+unit+values | 3.4 | [6.4, 10, 13, 16, 18, 20, 24, 29, 37] |  | N[43] |  | Pf-Angiotensiini-1-konvertaasi |  | Pleural fluid |  |
| 5828 | pf-ace |  |  | 169 | 160 | 34% | name | 100 |  |  | N[29] | BELOW 64% | Pf-Angiotensiini-1-konvertaasi |  | Pleural fluid |  |
| 5829 | pf-ada | u/l | u/l | 3896 | 3102 | 90% | name+unit+values | 0.13 | [4, 5, 7, 8, 9, 11, 14, 17, 25] |  | N[904] |  | Pf-Adenosiinideaminaasi |  | Pleural fluid |  |
| 5830 | pf-ada |  |  | 447 | 394 | 10% | name | 92.62 |  |  | N[11] | BELOW 4% | Pf-Adenosiinideaminaasi |  | Pleural fluid |  |
| 5831 | pt-konsnh |  |  | 128 | 126 | 100% | name | 100 |  |  |  |  | Pt-Neurofysiologinen konsultaatio, hoitajan tekemä |  | Patient |  |
| 5832 | s-ada | u/l | u/l | 4425 | 3204 | 94% | name+unit+values | 1.24 | [7, 8, 9, 10, 12, 13, 15, 17, 21] | AF[,15] AM[,15] | N[564];A[1019];H[171] |  | S -Adenosiinideaminaasi |  | Serum |  |
| 5833 | s-ada |  |  | 269 | 234 | 6% | name | 85.13 |  | AF[,15] AM[,15] | A[17] |  | S -Adenosiinideaminaasi |  | Serum |  |
| 5834 | s-afos | iu/l | iu/l | 240 | 188 | 0% | name+unit+values | 0 | [47, 54, 59, 65, 70, 76, 84, 97, 129] |  | N[240] |  | S -Alkalinen fosfataasi |  | Serum |  |
| 5835 | s-afos | u/l | u/l | 72425 | 47232 | 98% | name+unit+values | 0 | [49, 57, 63, 69, 75, 81, 90, 103, 128] | AF[35,105] AM[35,105] MF[80,210] | N[26003];A[3763];L[664];H[9192] |  | S -Alkalinen fosfataasi |  | Serum |  |
| 5836 | s-afos |  |  | 1161 | 1028 | 2% | name+values | 43.41 | [69, 105, 115, 124, 134, 142, 154, 180, 245] | AF[35,105] AM[35,105] | N[70];A[244];L[104];H[150] |  | S -Alkalinen fosfataasi |  | Serum |  |
| 5837 | s-alat | iu/l | iu/l | 251 | 195 | 0% | name+unit+values | 0 | [13, 16, 17, 20, 22, 24, 28, 34, 56] |  | N[251] |  | S -Alaniiniaminotransferaasi |  | Serum |  |
| 5838 | s-alat | u/l | u/l | 367414 | 137876 | 99% | name+unit+values | 0 | [14, 17, 20, 23, 26, 30, 35, 43, 57] | AF[,35] AM[,50] MF[,35] MM[,50] | N[114134];A[3924];L[211];H[69154] |  | S -Alaniiniaminotransferaasi |  | Serum |  |
| 5839 | s-alat |  |  | 4778 | 3825 | 1% | name+values | 83.76 | [14, 17, 21, 24, 27, 33, 40, 48, 67] | AF[,35] AM[,50] MF[,35] | N[590];A[125];L[40];H[34] | BELOW 61% | S -Alaniiniaminotransferaasi |  | Serum |  |
| 5840 | s-alkalinenfosfataasi | u/l | u/l | 432 | 369 | 100% | name+unit+values | 0 | [55, 67, 79, 94, 113, 123, 137, 156, 216] | AF[35,105] AM[35,105] | N[216];A[143] |  |  |  | Serum |  |
| 5841 | s-asat | iu/l | iu/l | 247 | 190 | 1% | name+unit+values | 0 | [18, 20, 22, 24, 25, 27, 30, 34, 42] |  | N[247] |  | S -Aspartaattiaminotransferaasi |  | Serum |  |
| 5842 | s-asat | u/l | u/l | 24809 | 16379 | 98% | name+unit+values | 0 | [18, 21, 23, 25, 27, 29, 33, 38, 50] | AF[15,35] AM[15,45] MF[15,35] | N[5802];A[573];L[358];H[3771] |  | S -Aspartaattiaminotransferaasi |  | Serum |  |
| 5843 | s-asat |  |  | 206 | 190 | 1% | name+values | 66.02 | [18, 19, 22, 24, 24, 26, 29, 35, 47] | AF[15,35] | N[52];L[13] |  | S -Aspartaattiaminotransferaasi |  | Serum |  |
| 5844 | s-ck | u/l | u/l | 12713 | 9676 | 99% | name+unit+values | 0 | [55, 69, 81, 94, 109, 128, 154, 197, 289] | AF[35,210] AM[40,280] MF[35,210] | N[3865];A[206];L[214];H[1393] |  | S -Kreatiinikinaasi |  | Serum |  |
| 5845 | s-ck |  |  | 104 | 101 | 1% | name | 48.08 |  | AF[35,210] AM[,280] | N[7];A[14];L[27] | ABOVE 7% | S -Kreatiinikinaasi |  | Serum |  |
| 5846 | s-golim | mg/l | mg/l | 821 | 466 | 84% | name+unit+values | 0.12 | [0.5, 0.9, 1.1, 1.4, 1.7, 2, 2.4, 3, 4.2] |  | N[121];A[54] |  | S -Golimumabi |  | Serum |  |
| 5847 | s-golim |  |  | 156 | 119 | 16% | name+values | 27.56 | [0.5, 0.8, 0.9, 1.1, 1.4, 1.6, 2.3, 2.8, 3.8] |  | A[22] | BELOW 19% | S -Golimumabi |  | Serum |  |
| 5848 | s-golimumabi | mg/l | mg/l | 133 | 94 | 86% | name+unit+values | 0 | [0.4, 0.7, 1.1, 1.5, 1.8, 2.3, 2.8, 3.4, 4.9] |  | N[21];A[19] |  |  |  | Serum |  |
| 5849 | s-gt | iu/l | iu/l | 216 | 174 | 0% | name+unit+values | 0 | [13, 16, 18, 20, 22, 27, 34, 45, 90] |  | N[216] |  | S -Glutamyylitransferaasi |  | Serum |  |
| 5850 | s-gt | u/l | u/l | 195067 | 100360 | 99% | name+unit+values | 0 | [13, 16, 19, 22, 27, 33, 41, 55, 85] | AF[,40] AM[,60] MF[,40] | N[48116];A[2967];L[36];H[40514] |  | S -Glutamyylitransferaasi |  | Serum |  |
| 5851 | s-gt |  |  | 1284 | 1104 | 1% | name+values | 44.55 | [12, 16, 19, 22, 27, 32, 43, 58, 98] | AF[,40] AM[10,60] | N[348];A[97];L[9];H[29] | BELOW 15% | S -Glutamyylitransferaasi |  | Serum |  |
| 5852 | s-klobat | umol/l | umol/l | 429 | 93 | 85% | name+unit+values | 0 | [0.2, 0.23, 0.3, 0.4, 0.5, 0.6, 0.7, 0.9, 1.3] | AF[0.1,1] | N[200];A[70];H[18] |  | S -Klobatsaami |  | Serum |  |
| 5853 | s-lipiditeipaast |  |  | 331 | 276 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 5854 | s-neuronispesifinenenolaasi | ug/l | ug/l | 140 | 56 | 100% | name+unit | 0 |  |  | A[24] |  |  |  | Serum |  |
| 5855 | s-norklob | umol/l | umol/l | 447 | 98 | 94% | name+unit+values | 0 | [2, 3.43, 4.7, 7, 8.5, 10.5, 12.1, 14.1, 17.15] | AF[1,10.5] AM[1,10.5] | N[142];A[142];L[14];H[65] |  | S -Norklobatsaami |  | Serum |  |
| 5856 | s-nse | ug/l | ug/l | 10781 | 5433 | 98% | name+unit+values | 0.04 | [9.3, 11, 12, 13, 14.34, 16, 19, 24, 44.4] | AF[0,17] AM[0,17] MF[,18] MM[,18] | N[1667];A[2848];H[994];HH[9] |  | S -Neuronispesifinen enolaasi |  | Serum |  |
| 5857 | s-nse |  |  | 228 | 202 | 2% | name+values | 50 | [8.6, 10, 10.8, 12, 14, 17, 20.3, 23.6, 29.1] | AF[0,16] AM[0,16] | A[67] | ABOVE 10% | S -Neuronispesifinen enolaasi |  | Serum |  |
| 5858 | s-tymidiinikinaasi | u/l | u/l | 333 | 152 | 100% | name+unit+values | 0 | [4, 4.7, 5.7, 6.6, 7.6, 9.1, 10.9, 14, 38] |  | A[166] |  |  |  | Serum |  |
| 5859 | s-tymidk | u/l | u/l | 1895 | 1027 | 90% | name+unit+values | 0.11 | [4, 5.6, 6.7, 7.9, 9.2, 11, 14.3, 21.2, 43.7] | AF[,8] AM[,8] | N[102];A[928];H[165] |  | S -Tymidiinikinaasi |  | Serum |  |
| 5860 | s-tymidk |  |  | 218 | 173 | 10% | name | 77.98 |  | AF[,8] AM[,8] | N[6];A[24] | BELOW 70% | S -Tymidiinikinaasi |  | Serum |  |
| 5861 | s-ustek | mg/l | mg/l | 192 | 94 | 95% | name+unit+values | 0 | [0.9, 1.4, 1.7, 2.4, 3, 3.7, 4.5, 5.5, 7.3] |  | N[42] |  | S -Ustekinumabi |  | Serum |  |
| 5862 | s-vedol | mg/l | mg/l | 1630 | 571 | 88% | name+unit+values | 0 | [11, 14, 18, 21, 24, 28, 32, 37, 44] |  | N[552] |  | S -Vedolitsumabi |  | Serum |  |
| 5863 | s-vedol |  |  | 223 | 122 | 12% | name+values | 13 | [5.8, 9.1, 13, 17, 21, 26, 29, 33, 39] |  | N[172] | BELOW 4% | S -Vedolitsumabi |  | Serum |  |
| 5864 | trijodityroniini,vapaa(t3v) | pmol/l | pmol/l | 491 | 318 | 99% | name+unit+values | 0 | [3.8, 4, 4.2, 4.4, 4.6, 4.8, 5, 5.3, 5.8] | AF[3.1,6.8] AM[3.1,6.8] | N[466];A[25] |  |  |  |  |  |
| 5865 | ts-kras-d |  |  | 359 | 351 | 100% | name | 100 |  |  |  |  | Ts-KRAS geenin pistemutaatiot |  | Tissue | DNA test |
| 5866 | ts-nras-d |  |  | 173 | 172 | 100% | name | 100 |  |  |  |  | Ts-NRAS geenin pistemutaatio |  | Tissue | DNA test |
| 5867 | u-klona-o |  |  | 103 | 89 | 100% | name | 100 |  |  |  | POS 27%, NEG 73% |  | Klonatsepaami (kval) | Urine | Qualitative test (also semi-quantitative) |

