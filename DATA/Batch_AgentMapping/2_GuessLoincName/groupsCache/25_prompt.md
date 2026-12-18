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
Here is group 25 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1066 | -amebvr |  |  | 731 | 357 | 100% | name | 100 |  |  | N[16];A[45] |  | -Ameeba, värjäys (trofozoiitit) |  |  |  |
| 1067 | as-prot | g/l | g/l | 1040 | 799 | 72% | name+unit+values | 0.1 | [7.1, 11.9, 16.6, 23.6, 28, 32.6, 36.5, 39.3, 44] | AF[0,30] AM[0,30] | N[262];A[179] |  | As-Proteiini |  | Ascitic fluid |  |
| 1068 | b-tnt |  |  | 2359 | 1306 | 96% | name+values | 94.4 | [42, 46, 49, 57, 66, 84, 144, 246, 439] | AF[0,50] AM[0,50] | N[407];A[81] | BELOW 91% |  | Troponiini T | Blood |  |
| 1069 | b-tnt-o | ng/l | ng/l | 1257 | 822 | 8% | name+unit+values | 0.4 | [0, 41, 45, 50, 56, 65, 85, 129, 225] | AF[0,50] AM[0,50] | N[75];A[313];H[11] |  |  | Troponiini T (kval) | Blood | Qualitative test (also semi-quantitative) |
| 1070 | b-tnt-o |  |  | 14295 | 8892 | 92% | name+values | 97.34 | [40, 40, 40, 42, 50, 56, 70, 106, 161] | AF[0,50] AM[0,50] | N[2468];A[172] | POS <1%, NEG 5%, ABOVE <1%, BELOW 86% |  | Troponiini T (kval) | Blood | Qualitative test (also semi-quantitative) |
| 1071 | di-prot | mg/l | mg/l | 603 | 101 | 82% | name+unit+values | 0 | [293, 363, 422, 495, 561, 657, 778, 1007, 1327] |  | N[85] |  | Di-Proteiini |  | Dialysis fluid |  |
| 1072 | du-prot | g | g/24h | 6031 | 2567 | 27% | name+unit+values | 0.96 | [0.12, 0.2, 0.34, 0.5, 0.8, 1.19, 1.7, 2.52, 4.11] | AF[,0.1] AM[,0.1] | N[55];A[5251];H[131] |  | dU-Proteiini |  | 24-hour urine |  |
| 1073 | du-prot | mg | mg | 11113 | 4279 | 49% | name+unit+values | 0 | [99, 153, 252, 412, 652, 1007, 1580, 2523, 4354] | AF[0,140] AM[0,140] | N[217];A[7283];H[2015];HH[29] |  | dU-Proteiini |  | 24-hour urine |  |
| 1074 | du-prot |  |  | 4980 | 2574 | 22% | name | 100 |  | AF[0,100] AM[0,100] | N[314];A[735];H[53] | ABOVE <1%, BELOW 31% | dU-Proteiini |  | 24-hour urine |  |
| 1075 | f-calpro | ug/g | ug/g | 160560 | 60844 | 89% | name+unit+values | 0.43 | [14, 24, 36, 55, 84, 130, 214, 391, 887] | AF[0,100] AM[0,100] MF[0,100] MM[,100] | N[27368];A[48060];H[26205] |  | F -Kalprotektiini; F -Calprotectin |  | Feces |  |
| 1076 | f-calpro |  |  | 19830 | 14572 | 11% | name | 100 |  | AF[0,100] AM[0,100] MF[0,100] MM[0,100] | N[3304];A[1322];H[405] | POS <1%, NEG 4%, ABOVE 8%, BELOW 71% | F -Kalprotektiini; F -Calprotectin |  | Feces |  |
| 1077 | f-kalprotektiini | ug/g | ug/g | 1704 | 1246 | 91% | name+unit+values | 0 | [18, 27, 39, 56, 75, 104, 157, 249, 503] | AF[0,100] AM[0,100] | N[457];A[457];H[240] |  |  |  | Feces |  |
| 1078 | f-kalprotektiini,feia | ug/g | ug/g | 1145 | 598 | 98% | name+unit+values | 0 | [20, 32, 46, 62, 90, 121, 163, 243, 462] | AF[,100] | A[527] |  |  |  | Feces |  |
| 1079 | f-kalprotektiini,ulosteesta | ug/g | ug/g | 1098 | 713 | 87% | name+unit+values | 0 | [38, 73, 120, 183, 270, 380, 517, 725, 1188] | AF[0,100] AM[0,100] | N[65];A[817] |  |  |  | Feces |  |
| 1080 | fp-cga | nmol/l | nmol/l | 10783 | 3352 | 95% | name+unit+values | 0.04 | [0.7, 1, 1.7, 2.2, 2.7, 3.4, 4.4, 7.5, 18.1] | AF[,3] AM[,3] MM[,3] | N[2820];A[4233];H[1292] |  | fP-Kromograniini A |  | Fasting plasma |  |
| 1081 | fp-cga |  |  | 621 | 405 | 5% | name+values | 76.97 | [1.9, 2.3, 2.5, 2.9, 3.1, 3.7, 4.5, 5.8, 8] | AF[,3] AM[,3] | N[82];A[133];H[19] | BELOW 39% | fP-Kromograniini A |  | Fasting plasma |  |
| 1082 | fs-cga | nmol/l | nmol/l | 6435 | 1973 | 95% | name+unit+values | 0.22 | [0.7, 0.9, 1.2, 1.4, 1.9, 2.5, 3.4, 5.3, 12.9] | AF[,2.1] AM[,2.1] | N[169];A[2483];H[159] |  | fS-Kromograniini A |  | Fasting serum |  |
| 1083 | fs-lipo(a) | mg/l | mg/l | 1013 | 906 | 85% | name+unit+values | 0.3 | [30, 50, 70, 92, 131, 193, 320, 516, 790] | AF[,300] AM[,300] | N[421];A[35];H[173] |  | fS-Lipoproteiini (a) |  | Fasting serum |  |
| 1084 | fs-lipoa1 | g/l | g/l | 4188 | 3136 | 99% | name+unit+values | 0 | [1.24, 1.32, 1.39, 1.45, 1.51, 1.58, 1.65, 1.75, 1.9] | AF[1.4,] AM[1.2,] | N[854];A[37];L[585];H[10] |  | fS-Lipoproteiini, apo A1 |  | Fasting serum |  |
| 1085 | fs-lipob | g/l | g/l | 5635 | 3738 | 98% | name+unit+values | 0 | [0.62, 0.71, 0.78, 0.85, 0.91, 0.98, 1.06, 1.16, 1.31] | AF[,0.9] AM[,0.9] | N[683];A[746];L[11];H[1969] |  | fS-Lipoproteiini, apo B |  | Fasting serum |  |
| 1086 | kroon.inf. |  |  | 730 | 629 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 1087 | li-prot | mg/l | mg/l | 16561 | 12108 | 94% | name+unit+values | 0.1 | [215, 270, 315, 357, 400, 453, 526, 637, 920] | AF[250,450] AM[250,620] MF[150,450] MM[150,450] | N[2823];A[4241];L[272];H[991] |  | Li-Proteiini |  | Cerebrospinal fluid |  |
| 1088 | li-prot |  |  | 769 | 675 | 4% | name+values | 56.44 | [242, 288, 330, 371, 408, 435, 507, 593, 790] | AF[150,450] AM[200,600] | N[9];A[136];L[9];H[23] | ABOVE 2%, BELOW 1% | Li-Proteiini |  | Cerebrospinal fluid |  |
| 1089 | omap-troponiinit |  |  | 866 | 642 | 100% | name+values | 86.03 | [41, 43, 44, 46, 49, 49, 54, 63, 91] |  |  | BELOW 86% |  |  |  |  |
| 1090 | p-acth | ng/l | ng/l | 10871 | 6800 | 87% | name+unit+values | 0.39 | [8, 11, 14, 17, 21, 25, 31, 40, 66] | AF[7,46] AM[7,46] MF[,46] MM[,46] | N[2706];A[1189];L[14];H[447] |  | P -Adrenokortikotropiini |  | Plasma |  |
| 1091 | p-acth |  |  | 1593 | 1219 | 13% | name+values | 78.84 | [9.5, 12.6, 16, 19, 24, 27, 32, 39, 59] | AF[7,46] AM[7,46] MF[,46] MM[,46] | N[292];A[194];L[25];H[21] | ABOVE 1%, BELOW 64% | P -Adrenokortikotropiini |  | Plasma |  |
| 1092 | p-adrenokortikotropiini | ng/l | ng/l | 575 | 452 | 87% | name+unit+values | 0 | [9, 12, 14, 18, 21, 25, 31, 40, 59] | AF[0,46] AM[0,46] | N[37];A[72];H[6] |  |  |  | Plasma |  |
| 1093 | p-at3 | % | % | 35169 | 12575 | 98% | name+unit+values | 0.01 | [55, 68, 78, 86, 92, 98, 104, 111, 121] | AF[85,125] AM[85,125] MF[85,125] MM[85,125] | N[9358];A[7803];L[6548];H[1392] |  | P -Antitrombiini III |  | Plasma |  |
| 1094 | p-at3 |  |  | 770 | 661 | 2% | name+values | 51.69 | [78, 89, 93, 98, 102, 107, 110, 115, 120] | AF[87,111] AM[87,111] | N[56];A[167];L[41];H[33] | ABOVE 3%, BELOW 3% | P -Antitrombiini III |  | Plasma |  |
| 1095 | p-fii | % | % | 888 | 794 | 47% | name+unit+values | 0.34 | [62, 77, 83, 88, 93, 98, 102, 107, 113] | AF[80,110] AM[80,110] | N[117];A[235];L[35] |  | P -Protrombiini |  | Plasma |  |
| 1096 | p-fii |  |  | 1014 | 945 | 53% | name+values | 88.46 | [77, 84, 88, 91, 93, 97, 101, 106, 112] | AF[80,110] AM[80,110] | N[232];A[28] |  | P -Protrombiini |  | Plasma |  |
| 1097 | p-lipob | g/l | g/l | 2556 | 2507 | 99% | name+unit+values | 0.04 | [0.6, 0.67, 0.73, 0.8, 0.85, 0.9, 0.96, 1.04, 1.16] | AF[,0.9] AM[,0.9] | N[1442];A[21];H[994] |  | P -Lipoproteiini, apo B |  | Plasma |  |
| 1098 | p-pc | % | % | 7499 | 6739 | 90% | name+unit+values | 0.01 | [82, 95, 103, 110, 116, 123, 130, 139, 152] | AF[74,141] AM[74,141] MF[74,141] MM[74,141] | N[1904];A[1343];L[179];H[545];HH[11] |  | P -Proteiini C |  | Plasma |  |
| 1099 | p-pc |  |  | 802 | 765 | 10% | name+values | 23.32 | [85, 97, 105, 109, 116, 123, 130, 138, 154] | AF[73,126] AM[73,126] | N[47];A[175];L[25];H[7];HH[15] |  | P -Proteiini C |  | Plasma |  |
| 1100 | p-prl | mu/l | mu/l | 10969 | 6514 | 98% | name+unit+values | 0 | [139, 185, 223, 260, 305, 361, 435, 568, 902] | AF[102,496] AM[86,324] MF[102,496] | N[872];A[3035];L[63];H[441];HH[29] |  | P -Prolaktiini |  | Plasma |  |
| 1101 | p-ps | % | % | 1650 | 1581 | 79% | name+unit+values | 0.06 | [65, 77, 83, 90, 96, 101, 109, 116, 130] | AF[57,103] AM[72,139] MF[57,103] | N[20];A[468];L[9];H[18] |  | P -Proteiini S |  | Plasma | Basic screening |
| 1102 | p-tni | ng/l | ng/l | 237473 | 59301 | 70% | name+unit+values | 0 | [4, 5, 7, 10, 15, 24, 45, 114, 706] | AF[,45] AM[,45] MF[,45] MM[,45] | N[76977];A[38699];H[37294] |  | P -Troponiini I |  | Plasma |  |
| 1103 | p-tni | ug/l | ug/l | 26726 | 8120 | 8% | name+unit+values | 0 | [0.01, 0.013, 0.02, 0.024, 0.031, 0.05, 0.077, 0.156, 0.68] | AF[,0.04] AM[,0.04] | N[239];A[13396] |  | P -Troponiini I |  | Plasma |  |
| 1104 | p-tni |  |  | 75603 | 35446 | 22% | name | 100 |  | AF[,25] AM[,0.04] MF[,25] MM[,45] | N[19176];A[2058];H[10] | NEG <1%, ABOVE <1%, BELOW 94% | P -Troponiini I |  | Plasma |  |
| 1105 | p-tnt | ng/l | ng/l | 462943 | 114713 | 85% | name+unit+values | 0.91 | [7, 9, 12, 15, 19, 25, 34, 50, 102] | AF[0,15] AM[0,15] MF[0,15] MM[0,15] | N[27048];A[228280];H[40907] |  | P -Troponiini T |  | Plasma |  |
| 1106 | p-tnt |  |  | 83057 | 50186 | 15% | name | 100 |  | AF[0,15] AM[0,15] MF[0,15] MM[0,15] | N[8716];A[153] | NEG <1%, ABOVE <1%, BELOW 93% | P -Troponiini T |  | Plasma |  |
| 1107 | p-tnt-o | ng/l | ng/l | 1418 | 862 | 7% | name+unit+values | 0 | [42, 45, 48, 52, 57, 65, 76, 106, 198] | AF[0,40] AM[0,40] | N[62];A[271];H[1017] |  | P -Troponiini T (kval) |  | Plasma | Qualitative test (also semi-quantitative) |
| 1108 | p-tnt-o |  |  | 18148 | 10892 | 93% | name+values | 98.68 | [43, 47, 52, 61, 70, 70, 83, 132, 221] | AF[0,40] AM[0,40] | N[2453];A[11];H[206] | NEG 2%, ABOVE <1%, BELOW 92% | P -Troponiini T (kval) |  | Plasma | Qualitative test (also semi-quantitative) |
| 1109 | p-troponiinii | ng/l | ng/l | 10955 | 4699 | 77% | name+unit+values | 0 | [4, 6, 8, 10, 14, 20, 33, 69, 234] | AF[,45] AM[,45] | A[2917] |  |  |  | Plasma |  |
| 1110 | p-troponiinii |  |  | 3236 | 2151 | 23% | name | 99.38 |  | AF[,45] AM[,34] | N[16];H[8] | BELOW 79% |  |  | Plasma |  |
| 1111 | p-troponiinit | ng/l | ng/l | 13376 | 5980 | 90% | name+unit+values | 0 | [8, 10, 13, 16, 21, 26, 35, 51, 95] | AF[0,14] AM[0,14] | N[568];A[8212];H[163] |  |  |  | Plasma |  |
| 1112 | p-troponiinit |  |  | 1544 | 1242 | 10% | name | 100 |  | AF[0,14] AM[0,15] | N[265];A[160] | BELOW 91% |  |  | Plasma |  |
| 1113 | p-tsh | miu/l | miu/l | 32583 | 9284 | 2% | name+unit+values | 0 | [0.71, 1.13, 1.46, 1.75, 2.07, 2.43, 2.87, 3.47, 4.56] | AF[0.3,4.2] AM[0.3,4.2] MM[0.5,3.6] | N[15259];A[5448] |  | P -Tyreotropiini |  | Plasma |  |
| 1114 | p-tsh | mlu/l | miu/l | 4706 | 1285 | 0% | name+unit+values | 0 | [0.58, 1.02, 1.39, 1.7, 2.08, 2.5, 3, 3.67, 4.91] | AF[0.3,4.2] | N[3762];A[944] |  | P -Tyreotropiini |  | Plasma |  |
| 1115 | p-tsh | mu/l | mu/l | 1802992 | 354755 | 95% | name+unit+values | 0.06 | [0.52, 0.92, 1.21, 1.5, 1.8, 2.11, 2.53, 3.11, 4.23] | AF[0.4,4.2] AM[0.4,4.2] MF[0.5,4.3] MM[0.5,5] | N[438341];A[199756];L[53017];LL[24];H[58583];HH[85] |  | P -Tyreotropiini |  | Plasma |  |
| 1116 | p-tsh |  |  | 59520 | 29725 | 3% | name | 100 |  | AF[0.4,4.2] AM[0.5,4.2] MF[0.5,4.2] MM[0.4,5] | N[918];A[18199];L[7341];LL[69];H[6] | ABOVE <1%, BELOW 40% | P -Tyreotropiini |  | Plasma |  |
| 1117 | p-tyreotropiini | mu/l | mu/l | 52250 | 28486 | 98% | name+unit+values | 0 | [0.61, 0.98, 1.27, 1.53, 1.82, 2.16, 2.58, 3.16, 4.3] | AF[0.5,4.4] AM[0.5,4.5] MF[0.5,4] MM[0.5,4] | N[16278];A[5445];L[818];H[1397] |  |  |  | Plasma |  |
| 1118 | p-tyreotropiini |  |  | 940 | 520 | 2% | name+values | 62.98 | [0.069, 0.19, 0.37, 4.4, 4.9, 5.3, 5.9, 6.8, 9.6] | AF[0.4,4.2] AM[0.5,4.2] | A[674];L[99] | BELOW 45% |  |  | Plasma |  |
| 1119 | p.-trombai | s | s | 5497 | 4867 | 95% | name+unit+values | 0 | [17, 18, 19, 19, 20, 20, 21, 22, 23] | AF[17,25] AM[17,25] MF[17,25] MM[17,25] | N[1893];A[472];L[136];H[175] |  |  |  |  |  |
| 1120 | pd-prot | g/l | g/l | 718 | 137 | 87% | name+unit+values | 0.56 | [0.38, 0.5, 0.65, 0.82, 1.12, 1.57, 2.5, 2.9, 3.8] |  | A[198] |  | Pd-Proteiini |  | Peritoneal dialysis fluid |  |
| 1121 | pf-prot | g/l | g/l | 7977 | 5585 | 89% | name+unit+values | 0.13 | [17, 22.3, 27, 31, 35, 38, 41, 44.3, 48] | AF[0,30] AM[0,30] | N[1531];A[2014];H[145] |  | Pf-Proteiini |  | Pleural fluid |  |
| 1122 | pf-prot |  |  | 988 | 843 | 11% | name+values | 79.66 | [15.9, 19, 22.9, 27.3, 32, 37, 40.7, 44, 47.7] | AF[0,30] AM[0,30] | N[309];A[15] | BELOW 54% | Pf-Proteiini |  | Pleural fluid |  |
| 1123 | pt-acth-r1 |  |  | 741 | 387 | 100% | name | 100 |  |  | N[14] |  | Pt-Adrenokortikotropiini-koe, lyhyt |  | Patient |  |
| 1124 | s-lipoa1 | g/l | g/l | 23142 | 20971 | 99% | name+unit+values | 0 | [1.2, 1.3, 1.4, 1.4, 1.5, 1.5, 1.6, 1.7, 1.8] | AF[1.3,2.1] AM[1.1,2.1] | N[21576];L[1060];H[360] |  | S -Lipoproteiini, apo A1 |  | Serum |  |
| 1125 | s-lipob | g/l | g/l | 23143 | 20972 | 99% | name+unit+values | 0 | [0.6, 0.7, 0.7, 0.8, 0.8, 0.9, 1, 1, 1.2] | AF[0.6,1.3] AM[0.6,1.4] | N[21552];L[1065];H[380] |  | S -Lipoproteiini, apo B |  | Serum |  |
| 1126 | s-prl | miu/l | miu/l | 1647 | 1529 | 5% | name+unit+values | 0 | [99, 123, 142, 161, 182, 206, 242, 295, 454] | AF[96,770] AM[53,360] | N[169];A[21];L[90];H[74] |  | S -Prolaktiini |  | Serum |  |
| 1127 | s-prl | mu/l | mu/l | 33340 | 19561 | 93% | name+unit+values | 0.12 | [116, 154, 188, 223, 266, 318, 394, 527, 841] | AF[102,496] AM[86,324] MF[50,496] MM[86,324] | N[7521];A[5394];L[647];H[3647] |  | S -Prolaktiini |  | Serum |  |
| 1128 | s-prl |  |  | 816 | 561 | 2% | name | 100 |  | AF[102,496] AM[86,324] | N[13];A[165];L[130] | BELOW 28% | S -Prolaktiini |  | Serum |  |
| 1129 | s-prlmakr |  |  | 2058 | 1497 | 100% | name | 100 |  |  | N[114] |  | S -Prolaktiini, makro |  | Serum |  |
| 1130 | s-prolaktiini | mu/l | mu/l | 1477 | 1189 | 95% | name+unit+values | 0 | [109, 142, 177, 210, 244, 289, 356, 433, 703] | AF[102,496] AM[,324] | N[46];A[330];H[22] |  |  |  | Serum |  |
| 1131 | s-prot | g/l | g/l | 100543 | 37983 | 99% | name+unit+values | 0.01 | [57, 61, 63, 65, 67, 69, 70.8, 73, 76.3] | AF[62,78] AM[62,78] MF[62,78] | N[19652];A[21929];L[6656];LL[9];H[1901] |  | S -Proteiini |  | Serum |  |
| 1132 | s-prot |  |  | 1113 | 681 | 1% | name | 100 |  | AF[62,78] AM[62,78] | N[14];A[174] |  | S -Proteiini |  | Serum |  |
| 1133 | s-proteiini | g/l | g/l | 2108 | 1125 | 95% | name+unit+values | 0 | [57, 60.4, 63.5, 66, 67.5, 69, 71, 73, 77] | AF[62,78] AM[62,78] | N[291];A[600];L[53];H[17] |  |  |  | Serum |  |
| 1134 | s-tnt |  |  | 8477 | 6963 | 98% | name | 99.46 |  | AF[0,40] AM[0,40] MF[,40] | N[630];H[18] | NEG <1%, BELOW 98% | S -Troponiini T |  | Serum |  |
| 1135 | s-tsh | miu/l | miu/l | 95437 | 51397 | 23% | name+unit+values | 0 | [0.57, 0.91, 1.16, 1.38, 1.62, 1.89, 2.23, 2.71, 3.6] | AF[0.4,4] AM[0.4,4] | N[4431];A[1328];L[6343];H[6670] |  | S -Tyreotropiini |  | Serum |  |
| 1136 | s-tsh | mu/l | mu/l | 305661 | 151981 | 75% | name+unit+values | 0 | [0.61, 0.91, 1.13, 1.39, 1.6, 1.852, 2.2, 2.66, 3.5] | AF[0.4,4] AM[0.5,4] MF[0.4,4.5] MM[0.4,4.5] | N[114633];A[13834];L[15016];LL[36];H[12739];HH[22] |  | S -Tyreotropiini |  | Serum |  |
| 1137 | s-tsh |  |  | 5350 | 3571 | 1% | name | 100 |  | AF[0.4,4] AM[0.4,4] | N[122];A[842];L[2164];LL[85] | ABOVE <1%, BELOW 57% | S -Tyreotropiini |  | Serum |  |
| 1138 | s-tyreotropiini | mu/l | mu/l | 643 | 471 | 61% | name+unit+values | 0.31 | [0.7, 0.97, 1.21, 1.46, 1.7, 2, 2.31, 2.98, 4] | AF[0.4,4] AM[0.4,4] | N[552];A[91] |  |  |  | Serum |  |
| 1139 | sy-prot | g/l | g/l | 809 | 687 | 49% | name+unit+values | 1.36 | [28, 33, 36, 39, 41, 44, 47, 50, 54] | AF[10,30] AM[11,25] | N[12];A[659];H[25] |  | Sy-Proteiini |  | Synovial fluid |  |
| 1140 | sy-prot |  |  | 830 | 700 | 51% | name+values | 87.95 | [26, 31, 32, 34.7, 36.5, 38.5, 41, 45, 47] | AF[11,25] AM[10,30] | N[156];A[77];H[11] |  | Sy-Proteiini |  | Synovial fluid |  |
| 1141 | troponiini | ng/l | ng/l | 2933 | 1961 | 91% | name+unit+values | 0 | [7, 8, 10, 12, 14, 17, 22, 31, 46] | AF[0,15] AM[0,15] | N[1615];H[1318] |  |  |  |  |  |
| 1142 | troponiinit | ng/l | ng/l | 7766 | 3544 | 90% | name+unit+values | 0 | [7, 9, 12, 15, 18, 24, 32, 47, 88] | AF[0,14] AM[0,14] | N[33];A[4700] |  |  |  |  |  |
| 1143 | troponiinit |  |  | 904 | 667 | 10% | name | 100 |  | AF[0,14] AM[0,14] | N[10] | BELOW 80% |  |  |  |  |
| 1144 | tyreotropiini | mu/l | mu/l | 852 | 751 | 54% | name+unit+values | 0 | [0.47, 0.84, 1.2, 1.4, 1.6, 1.9, 2.2, 2.7, 3.4] | AF[0.27,4.2] AM[0.27,4.2] | N[751];A[101] |  |  |  |  |  |
| 1145 | tyreotropiini |  |  | 721 | 277 | 46% | name | 100 |  | AF[0.27,4.2] | N[307];A[15] | BELOW 2% |  |  |  |  |
| 1146 | tyreotropiini(tsh) | mu/l | mu/l | 614 | 515 | 91% | name+unit+values | 0 | [0.56, 0.95, 1.2, 1.5, 1.7, 1.9, 2.2, 2.7, 3.6] | AF[0.27,4.2] AM[0.27,4.2] | N[536];A[78] |  |  |  |  |  |
| 1147 | u-prot | g/l | g/l | 13346 | 3457 | 24% | name+unit+values | 2.44 | [0.06, 0.09, 0.1, 0.12, 0.2, 0.23, 0.4, 0.6, 1.1] | AF[0,0.1] AM[0,0.1] MF[0,0.1] MM[0,0.1] | N[336];A[8488];H[154] |  | U -Proteiini |  | Urine |  |
| 1148 | u-prot | mg/l | mg/l | 18972 | 5770 | 34% | name+unit+values | 0 | [1, 57, 79, 99, 123, 155, 205, 310, 743] | AF[0,200] AM[0,200] MF[0,150] MM[0,200] | N[4583];A[3933];H[3093];HH[36] | POS 4% | U -Proteiini |  | Urine |  |
| 1149 | u-prot |  |  | 22982 | 9501 | 42% | name | 100 |  | AF[0,0.1] AM[0,0.1] MF[0,150] MM[0,150] | N[4245];A[85] | POS 7%, NEG 23%, ABOVE <1%, BELOW 60% | U -Proteiini |  | Urine |  |
| 1150 | u-proteiini | mg/l | mg/l | 525 | 140 | 63% | name+unit+values | 0 | [76, 92, 112, 133, 157, 194, 237, 312, 512] | AF[0,200] | N[19];A[199] |  |  |  | Urine |  |
| 1151 | u-proteiinitstix |  |  | 1521 | 1016 | 100% | name+values | 96.19 | [1, 1, 1, 2, 2, 2, 3, 3, 4] |  | N[1060] | POS 29%, NEG 34% |  |  | Urine |  |

