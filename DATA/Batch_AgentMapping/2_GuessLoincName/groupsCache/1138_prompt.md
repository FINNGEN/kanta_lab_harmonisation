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
Here is group 1138 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6196 | c-peptidi,plasmasta | nmol/l | nmol/l | 342 | 222 | 98% | name+unit+values | 0 | [0.48, 0.61, 0.75, 0.95, 1.26, 1.59, 1.79, 2.2, 2.87] |  |  |  |  |  |  |  |
| 6197 | du-proteiini,fraktiot |  |  | 253 | 189 | 100% | name | 100 |  |  |  |  |  |  | 24-hour urine |  |
| 6198 | f-kalprotektiini,ulosteesta | ug/g | ug/g | 1098 | 713 | 87% | name+unit+values | 0 | [38, 73, 120, 183, 270, 380, 517, 725, 1188] | AF[0,100] AM[0,100] | N[65];A[817] |  |  |  | Feces |  |
| 6199 | f-kalprotektiini,ulosteesta |  |  | 171 | 143 | 13% | name | 100 |  | AF[0,100] AM[0,100] | N[19];A[52] | ABOVE 30%, BELOW 51% |  |  | Feces |  |
| 6200 | humanimmunodeficiencyvirus,antigeenijavasta- |  |  | 193 | 135 | 100% | name | 100 |  |  | N[29] | NEG 76% |  |  |  |  |
| 6201 | humanimmunodeficiencyvirus,antigeenijavasta-aineet,yhd |  |  | 263 | 228 | 100% | name | 100 |  |  | N[61] | NEG 100% |  |  |  |  |
| 6202 | kalium,plasma |  |  | 203 | 178 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 6203 | kalprotektiini,uloste |  |  | 142 | 41 | 91% | name | 100 |  |  | N[37] | BELOW 6% |  |  |  |  |
| 6204 | kalsium,plasma |  |  | 267 | 63 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 6205 | kloridi,plasma | mmol/l | mmol/l | 8344 | 4131 | 95% | name+unit+values | 0 | [95, 99, 101, 103, 104, 106, 107, 108, 110] | AF[96,111] AM[96,111] MF[96,111] MM[96,111] | N[544];A[1297];L[31];H[47] |  |  |  |  |  |
| 6206 | kloridi,plasma |  |  | 407 | 342 | 5% | name | 100 |  | AF[96,111] AM[96,111] |  |  |  |  |  |  |
| 6207 | kolesteroli,plasmasta | mmol/l | mmol/l | 431 | 418 | 96% | name+unit+values | 0 | [3.3, 3.7, 4, 4.2, 4.5, 4.8, 5.1, 5.5, 6] | AF[,5] AM[,5] | N[276];A[13];H[130] |  |  |  |  |  |
| 6208 | kreatiniini(u-maniposat.) | mmol/l | mmol/l | 394 | 150 | 97% | name+unit+values | 0 | [1.6, 2.7, 3.9, 5.5, 7.3, 9.7, 11.7, 14.3, 17.1] |  |  |  |  |  |  |  |
| 6209 | kreatiniini,pika | umol/l | umol/l | 140 | 101 | 100% | name+unit+values | 0 | [35, 47, 53, 60, 65, 69, 77, 89, 110] | AF[50,90] AM[60,100] | N[77];L[41];H[22] |  |  |  |  |  |
| 6210 | kreatiniini,plasmasta | umol/l | umol/l | 108 | 105 | 40% | name+unit+values | 0 | [54, 59, 64, 68, 71, 77, 83, 102, 231] | AF[50,90] AM[60,100] | N[80] |  |  |  |  |  |
| 6211 | kreatiniini,virtsasta | mmol/l | mmol/l | 114 | 82 | 86% | name+unit+values | 0 | [3.8, 4.3, 5, 5.5, 6.2, 7.1, 8.1, 10.7, 13.6] |  | N[40] |  |  |  |  |  |
| 6212 | kroonineninfektio/y |  |  | 146 | 134 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 6213 | natrium,plasma |  |  | 199 | 174 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 6214 | natrium,plasmasta | mmol/l | mmol/l | 166 | 78 | 83% | name+unit+values | 0 | [135, 137, 138, 139, 140, 141, 141, 142, 143] | AF[137,144] AM[137,144] | N[133];A[33] |  |  |  |  |  |
| 6215 | p-ck-mb | u/l | u/l | 109 | 100 | 41% | name+unit+values | 0 | [8, 10, 11, 12, 13, 14, 16, 18, 28] | AF[0,25] AM[0,15] | N[38];A[11] |  | P -Kreatiinikinaasi, MB-alayksikkö |  | Plasma |  |
| 6216 | p-ck-mb |  |  | 128 | 113 | 48% | name+values | 7.03 | [10, 11, 11, 12, 13, 15, 16, 18, 20] | AF[0,25] AM[0,25] | A[6] |  | P -Kreatiinikinaasi, MB-alayksikkö |  | Plasma |  |
| 6217 | p-kreatiniinitykslab(osat.) | umol/l | umol/l | 112 | 111 | 100% | name+unit+values | 0 | [55, 59, 62, 65, 68, 71, 74, 79, 83] |  | N[104];A[8] |  |  |  | Plasma |  |
| 6218 | p-proteiinis,antigeeni,vapaa | % | % | 167 | 158 | 100% | name+unit+values | 0 | [82, 87, 95, 102, 107, 112, 118, 126, 136] | AF[56,130] | N[14];A[20] |  |  |  | Plasma |  |
| 6219 | p-ps-agv | % | % | 6028 | 5354 | 93% | name+unit+values | 0 | [65, 77, 84, 90, 96, 102, 109, 118, 131] | AF[56,130] AM[66,150] MF[50,137] MM[66,150] | N[2265];A[374];L[161];H[176] |  | P -Proteiini S, antigeeni, vapaa |  | Plasma |  |
| 6220 | p-ps-agv |  |  | 478 | 449 | 7% | name+values | 22.59 | [56, 72, 79, 85, 90, 98, 105, 114, 125] | AF[56,130] AM[70,145] | N[51];A[43];L[22] | ABOVE 3% | P -Proteiini S, antigeeni, vapaa |  | Plasma |  |
| 6221 | p-tau-proteiini,217-fosforyloitu | ng/l | ng/l | 427 | 420 | 78% | name+unit+values | 0 | [0.094, 0.129, 0.172, 0.226, 0.271, 0.359, 0.439, 0.582, 0.821] |  | N[24];A[120];H[10] |  |  |  | Plasma |  |
| 6222 | p-tau-proteiini,217-fosforyloitu |  |  | 121 | 116 | 22% | name | 100 |  |  |  |  |  |  | Plasma |  |
| 6223 | p-tyroksiini,vapaa | pmol/l | pmol/l | 43759 | 25054 | 100% | name+unit+values | 0 | [12.8, 14, 14.6, 15.1, 16, 16.7, 17.4, 18.3, 20] | AF[11,22] AM[11,22] MF[11,23] | N[20876];A[1664];L[230];H[393] |  |  |  | Plasma |  |
| 6224 | p-tyroksiini,vapaa |  |  | 120 | 98 | 0% | name | 100 |  | AF[11,23] AM[11,23] | A[20] | BELOW 16% |  |  | Plasma |  |
| 6225 | p-tyroksiini,vapaa(ko) | pmol/l | pmol/l | 214 | 153 | 100% | name+unit+values | 0 | [13, 13, 14, 14, 15, 16, 16, 17, 18] | AF[10.2,21] AM[10.2,21] |  |  |  |  | Plasma |  |
| 6226 | p-tyroksiini,vapaa(pi) | pmol/l | pmol/l | 114 | 88 | 100% | name+unit+values | 0 | [8.9, 9.2, 9.8, 10.2, 10.6, 11.1, 11.5, 12.1, 13.3] | AF[7,16] AM[7,16] |  |  |  |  | Plasma |  |
| 6227 | plasmaproteiinia,raskauteenliittyvä | mu/l | mu/l | 352 | 316 | 100% | name+unit+values | 0 | [224, 344.8, 460, 605.9, 722, 893, 1113, 1465, 1931] |  | N[61] |  |  |  |  |  |
| 6228 | prealbumiini,plasma | g/l | g/l | 134 | 88 | 100% | name+unit+values | 0 | [0.08, 0.12, 0.15, 0.17, 0.19, 0.21, 0.23, 0.25, 0.27] |  | A[68];L[22] |  |  |  |  |  |
| 6229 | prolaktiini,plasmasta | mu/l | mu/l | 263 | 209 | 100% | name+unit+values | 0 | [117, 150, 199, 238, 285, 338, 400, 517, 910] |  | A[37] |  |  |  |  |  |
| 6230 | proteiini,fraktiot,seerumi |  |  | 448 | 209 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 6231 | proteiinic,plasma | % | % | 127 | 123 | 100% | name+unit+values | 0 | [80, 91, 100, 106, 115, 121, 125, 134, 146] |  | A[32] |  |  |  |  |  |
| 6232 | pt-krea-cl | ml/s/173 | ml/s/173 | 185 | 142 | 25% | name+unit+values | 0 | [0.27, 0.4, 0.6, 0.7, 0.9, 1.03, 1.4, 1.68, 1.9] |  | A[126] |  | Pt-Kreatiniinin poistuma |  | Patient | Clearance |
| 6233 | pt-krea-cl | ml/s/173m2 | ml/s/173m2 | 288 | 229 | 38% | name+unit+values | 0 | [0.13, 0.19, 0.3, 0.45, 0.92, 1.27, 1.58, 1.89, 2.42] |  | N[7];A[184] |  | Pt-Kreatiniinin poistuma |  | Patient | Clearance |
| 6234 | pt-krea-cl |  |  | 191 | 140 | 25% | name | 71.2 |  | AF[1.2,2.1] | N[13];A[19];L[16] |  | Pt-Kreatiniinin poistuma |  | Patient | Clearance |
| 6235 | s-ck-mb | % | % | 101 | 93 | 25% | name+unit+values | 0 | [1, 1, 1, 2, 2, 2, 3, 4, 6] |  | N[31] |  | S -Kreatiinikinaasi, MB-alayksikkö |  | Serum |  |
| 6236 | s-ck-mb | u/l | u/l | 232 | 218 | 58% | name+unit+values | 0 | [0, 0, 2, 3, 4, 5, 6, 8, 12] | AF[,13] | N[47] |  | S -Kreatiinikinaasi, MB-alayksikkö |  | Serum |  |
| 6237 | s-pappa | form | form | 136 | 95 | 0% | name+unit+values | 0 | [311, 447, 563, 657, 728, 893, 1239, 1650, 2116] |  | N[136] |  | S -Plasmaproteiini A, raskauteen liittyvä |  | Serum |  |
| 6238 | s-pappa | mu/l | mu/l | 42828 | 27473 | 99% | name+unit+values | 0 | [269.5, 420, 555.7, 698.4, 853, 1035, 1270, 1608, 2215] |  | N[4984] |  | S -Plasmaproteiini A, raskauteen liittyvä |  | Serum |  |
| 6239 | s-pappa |  |  | 367 | 353 | 1% | name | 100 |  |  | N[26] | BELOW 20% | S -Plasmaproteiini A, raskauteen liittyvä |  | Serum |  |
| 6240 | s-plasmaproteiinia,raskauteenliittyvä(sikiöseula) | mu/l | mu/l | 269 | 236 | 100% | name+unit+values | 0 | [316, 409, 501, 649, 775, 976, 1262, 1595, 2193] |  |  |  |  |  | Serum |  |
| 6241 | s-proteiini,fraktiot,seerumi |  |  | 395 | 82 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 6242 | s-proteiinifraktioidenalbumiinifraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [31.5, 34.1, 35.8, 37.3, 38.7, 39.8, 40.9, 42.6, 44] |  | A[218] |  |  |  | Serum |  |
| 6243 | s-proteiinifraktioidenalfa-1-fraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [1.6, 2.1, 2.3, 2.4, 2.6, 2.8, 3, 3.2, 3.5] |  | A[57] |  |  |  | Serum |  |
| 6244 | s-proteiinifraktioidenalfa-2-fraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [4.8, 5.4, 5.9, 6.2, 6.5, 6.8, 7, 7.4, 8.1] |  | A[82] |  |  |  | Serum |  |
| 6245 | s-proteiinifraktioidenbeeta-1-fraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [3.2, 3.4, 3.6, 3.8, 4, 4.1, 4.3, 4.5, 4.9] |  | A[78] |  |  |  | Serum |  |
| 6246 | s-proteiinifraktioidenbeeta-2-fraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [1.8, 2.1, 2.3, 2.6, 2.9, 3.1, 3.4, 3.7, 4.2] |  | A[77] |  |  |  | Serum |  |
| 6247 | s-proteiinifraktioidengammafraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [5.9, 7, 8, 9.1, 10.3, 11.5, 13.4, 17.6, 25] |  | A[195] |  |  |  | Serum |  |
| 6248 | s-proteiinifraktioidenm-komponentti1 | g/l | g/l | 150 | 9 | 100% | name+unit | 0 |  |  | A[150] |  |  |  | Serum |  |
| 6249 | s-t3-vdi | pmol/l | pmol/l | 576 | 492 | 80% | name+unit+values | 0 | [4.1, 4.5, 4.8, 5, 5.3, 5.5, 5.8, 6.2, 6.9] | AF[3.5,7.5] AM[3.5,7.5] | N[162];A[37];L[7];H[19] |  | S -Trijodityroniini, vapaa, dialyysimenetelmä |  | Serum |  |
| 6250 | s-t3-vdi |  |  | 143 | 109 | 20% | name+values | 15.38 | [4, 4.5, 4.8, 5, 5.2, 5.3, 5.6, 6, 6.4] | AF[3.5,7.5] AM[3.5,7.5] | N[11];A[12] | BELOW 4% | S -Trijodityroniini, vapaa, dialyysimenetelmä |  | Serum |  |
| 6251 | s-t4-vdi | pmol/l | pmol/l | 1969 | 1406 | 82% | name+unit+values | 0.2 | [9.7, 11, 12, 14, 15, 16, 17, 18, 21] | AF[8,21] AM[8,21] | N[231];A[134];L[8];H[38] |  | S -Tyroksiini, vapaa, dialyysimenetelmä |  | Serum |  |
| 6252 | s-t4-vdi |  |  | 421 | 316 | 18% | name+values | 19.71 | [9.5, 11, 12, 14, 15, 16, 17, 18, 21] | AF[8,21] AM[8,21] | N[10];A[56] | BELOW 7% | S -Tyroksiini, vapaa, dialyysimenetelmä |  | Serum |  |
| 6253 | tau-proteiini,217-fosforyloitu | ng/l | ng/l | 263 | 259 | 69% | name+unit+values | 0 | [0.106, 0.148, 0.207, 0.258, 0.316, 0.369, 0.478, 0.624, 0.752] | AF[,0.19] AM[,0.19] | N[16];A[137];H[53] |  |  |  |  |  |
| 6254 | tau-proteiini,217-fosforyloitu |  |  | 118 | 115 | 31% | name | 100 |  |  |  |  |  |  |  |  |
| 6255 | tau-proteiini,217-fosforyloitu,plasmasta | ng/l | ng/l | 127 | 124 | 66% | name+unit+values | 0 | [0.108, 0.147, 0.168, 0.208, 0.258, 0.317, 0.385, 0.493, 0.735] |  | H[9] |  |  |  |  |  |
| 6256 | troponiinii,plasmasta | ng/l | ng/l | 1051 | 593 | 79% | name+unit+values | 0 | [3, 4, 6, 8, 11, 16, 25, 57, 201] |  | A[219] |  |  |  |  |  |
| 6257 | troponiinii,plasmasta |  |  | 284 | 207 | 21% | name | 100 |  |  | N[6] | BELOW 92% |  |  |  |  |
| 6258 | troponiinit,plasmasta | ng/l | ng/l | 1601 | 748 | 85% | name+unit+values | 0 | [5, 6, 8, 10, 13, 17, 23, 33, 58] | AF[,15] AM[,15] | N[16];A[27];H[681] |  |  |  |  |  |
| 6259 | troponiinit,plasmasta |  |  | 274 | 182 | 15% | name | 100 |  | AF[,15] AM[,15] | N[14] | BELOW 97% |  |  |  |  |
| 6260 | tyreotropiini,plasmasta,erimenetelmällä | mu/l | mu/l | 120 | 88 | 70% | name+unit+values | 0 | [1.1, 1.7, 2.5, 3, 3.9, 5.4, 6.7, 8.5, 11.1] |  | A[56] |  |  |  |  |  |
| 6261 | tyroksiini,vapaa,plasmasta | pmol/l | pmol/l | 180 | 107 | 100% | name+unit+values | 0 | [12.5, 13.6, 14, 14.6, 15.3, 15.9, 16.8, 17.8, 19] | AF[11.5,22.7] AM[11.5,22.7] | N[169] |  |  |  |  |  |
| 6262 | tyroksiini,vapaaseerumista | pmol/l | pmol/l | 136 | 87 | 100% | name+unit+values | 0 | [12.8, 14.6, 15.1, 15.8, 16.3, 16.9, 17.8, 18.6, 20.1] | AF[11.5,22.7] AM[11.5,22.7] | N[125];A[11] |  |  |  |  |  |
| 6263 | u-kreatiini,virtsasta(u-intp) | mmol/l | mmol/l | 117 | 52 | 100% | name+unit | 0 |  |  | L[38] |  |  |  | Urine |  |
| 6264 | u-kreatiniini,virtsasta |  |  | 500 | 476 | 100% | name+values | 9.2 | [3.2, 3.9, 5, 5.8, 7, 8.4, 10.1, 11.9, 15] | AF[1.7,19.4] AM[2.3,23.5] | N[438];L[9];H[7] |  |  |  | Urine |  |
| 6265 | u-kreatiniini,virtsasta(huumeseulonnanyhteydessä) | mmol/l | mmol/l | 399 | 355 | 100% | name+unit+values | 0 | [2.1, 2.8, 3.7, 4.7, 6, 7.6, 9.6, 12.6, 16.6] | AF[2.1,99999] | N[365];A[34] |  |  |  | Urine |  |
| 6266 | u-proteiini,fraktiot |  |  | 116 | 98 | 100% | name | 100 |  |  | N[13] |  |  |  | Urine |  |

