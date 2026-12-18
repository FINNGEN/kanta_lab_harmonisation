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
Here is group 1065 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2912 | -mar-iga |  |  | 128 | 113 | 100% | name | 100 |  |  |  | BELOW 9% |  |  |  |  |
| 2913 | -mar-igg |  |  | 129 | 114 | 100% | name | 100 |  |  |  | BELOW 9% |  |  |  |  |
| 2914 | ab-sbc | mmol/l | mmol/l | 138 | 73 | 100% | name+unit+values | 0 | [22.5, 23.5, 24.3, 24.8, 25.6, 26, 26.8, 28, 29.5] |  | A[63] |  |  |  | Arterial blood |  |
| 2915 | as-mononuk | % | % | 343 | 200 | 56% | name+unit+values | 11.66 | [21, 41, 57, 68, 75, 80, 84, 89, 93] |  |  |  |  |  | Ascitic fluid |  |
| 2916 | as-mononuk |  |  | 217 | 115 | 35% | name | 100 |  |  |  |  |  |  | Ascitic fluid |  |
| 2917 | b-mn | umol/l | umol/l | 329 | 262 | 84% | name+unit+values | 0 | [0.1, 0.12, 0.13, 0.14, 0.15, 0.17, 0.18, 0.2, 0.23] |  | N[329] |  | B -Mangaani |  | Blood |  |
| 2918 | b-mono | % | % | 4619 | 1317 | 6% | name+unit+values | 0 | [6, 7, 8, 9, 9.3, 10, 11, 12, 14] | AF[1,11] AM[1,11] MF[1,11] | A[625] |  |  |  | Blood |  |
| 2919 | b-mono | e9/l | e9/l | 69738 | 13435 | 94% | name+unit+values | 0 | [0.33, 0.4, 0.49, 0.5, 0.6, 0.62, 0.7, 0.8, 0.94] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] MM[0.2,0.8] | N[12097];A[10880];L[18];H[737] |  |  |  | Blood |  |
| 2920 | b-mono |  |  | 184 | 143 | 0% | name | 100 |  | AF[0.1,1] AM[0.16,1] | N[19] |  |  |  | Blood |  |
| 2921 | b-mxd | % | % | 479 | 189 | 12% | name+unit+values | 0 | [0.077, 0.091, 0.098, 0.106, 0.118, 0.133, 6, 9, 11] |  | N[411] |  |  |  | Blood |  |
| 2922 | b-mxd | e9/l | e9/l | 3612 | 938 | 88% | name+unit+values | 0 | [0.5, 0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.2] |  |  |  |  |  | Blood |  |
| 2923 | b-mxdp | % | % | 183 | 161 | 100% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 11, 12, 14] |  | H[45] |  |  |  | Blood |  |
| 2924 | b-myogl-v |  |  | 264 | 155 | 100% | name+values | 2.27 | [40.3, 49.3, 56.5, 65.8, 74.7, 86.2, 101, 118, 148] |  | A[71] |  |  |  | Blood | Free or unconjugated |
| 2925 | bm-mgg |  |  | 314 | 81 | 100% | name | 100 |  |  | N[21] |  |  |  | Bone marrow |  |
| 2926 | bm-mrd-all |  |  | 432 | 61 | 100% | name | 100 |  |  | N[119] |  |  |  | Bone marrow |  |
| 2927 | bm-myd88-d |  |  | 101 | 100 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow | DNA test |
| 2928 | cb-sbc | mmol/l | mmol/l | 461 | 211 | 100% | name+unit+values | 0 | [17.9, 19.1, 20, 21.1, 21.9, 22.9, 23.7, 24.8, 26.3] |  | A[286] |  |  |  | Capillary blood |  |
| 2929 | di-ly+mono |  |  | 315 | 16 | 77% | name | 100 |  |  |  |  |  |  | Dialysis fluid |  |
| 2930 | fp-aminohh |  |  | 127 | 26 | 100% | name | 100 |  |  | N[82] |  |  |  | Fasting plasma |  |
| 2931 | fs-mbopak6 |  |  | 372 | 309 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |
| 2932 | l-lmono | % | % | 124 | 94 | 57% | name+unit+values | 0 | [5.8, 6.5, 6.9, 7.3, 7.9, 8.3, 9.3, 9.7, 10.6] | AF[2,9] AM[2,9] | N[93];A[31] |  |  |  | Leukocyte |  |
| 2933 | l-mdx | % | % | 127 | 120 | 100% | name+unit+values | 0 | [4.3, 6, 7, 8, 9, 10, 11, 12, 15] |  | H[14] |  |  |  | Leukocyte |  |
| 2934 | l-mono | % | % | 65566 | 14530 | 97% | name+unit+values | 0 | [4, 6, 7, 8, 9, 9.2, 10, 11.6, 14] | AF[3,11] AM[3,11] MF[3,10] MM[3,10] | N[7418];A[19187];H[134] |  |  |  | Leukocyte |  |
| 2935 | l-mono | e9/l | e9/l | 1397 | 432 | 2% | name+unit+values | 0 | [0.38, 0.45, 0.5, 0.55, 0.6, 0.67, 0.76, 0.89, 1.07] | AF[0.2,0.8] AM[0.2,0.8] | A[378] |  |  |  | Leukocyte |  |
| 2936 | l-mono |  |  | 348 | 193 | 1% | name | 100 |  | AF[2,11] AM[2,11] | N[33] |  |  |  | Leukocyte |  |
| 2937 | l-mono-hy | % | % | 144 | 121 | 96% | name+unit+values | 1.39 | [3, 4, 5, 5, 5, 6, 7, 7, 8] |  | A[7] |  |  |  | Leukocyte |  |
| 2938 | l-mono-kd | % | % | 111 | 56 | 100% | name+unit | 0 |  | AM[1,8] | N[34];H[77] |  |  |  | Leukocyte |  |
| 2939 | l-mono-m | % | % | 297 | 92 | 100% | name+unit+values | 0 | [1, 2.5, 3, 4, 5, 6, 7.5, 9.5, 12] |  | A[130] |  |  |  | Leukocyte | Supine (lying down) |
| 2940 | l-myelo | % | % | 173 | 68 | 72% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0.5, 2.5] |  |  |  |  |  | Leukocyte |  |
| 2941 | li-limonho |  |  | 229 | 215 | 100% | name | 100 |  |  |  | NEG 94% |  |  | Cerebrospinal fluid |  |
| 2942 | mb-cl | mmol/l | mmol/l | 2506 | 51 | 96% | name+unit | 0 |  |  |  |  |  | Kloridi |  | Clearance |
| 2943 | mb-cl |  |  | 105 | 29 | 4% | name | 100 |  |  |  |  |  | Kloridi |  | Clearance |
| 2944 | mb-pco2 | kpa | kpa | 3447 | 316 | 96% | name+unit+values | 0 | [4.7, 5, 5.2, 5.4, 5.6, 5.88, 6.2, 6.5, 6.74] |  | N[268];A[63];L[12];H[310] |  |  | Hiilidioksidiosapaine |  |  |
| 2945 | mb-pco2 |  |  | 141 | 48 | 4% | name | 74.47 |  |  |  |  |  | Hiilidioksidiosapaine |  |  |
| 2946 | mb-ph | ph | ph | 3745 | 426 | 97% | name+unit+values | 0 | [7.29, 7.32, 7.34, 7.36, 7.375, 7.39, 7.402, 7.419, 7.437] |  | N[474] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  |
| 2947 | mb-ph |  |  | 124 | 46 | 3% | name | 100 |  |  |  |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  |
| 2948 | mb-po2 | kpa | kpa | 3444 | 314 | 96% | name+unit+values | 0 | [4.4, 4.8, 5.3, 6, 9.1, 10.5, 11.5, 12.5, 13.8] |  | A[237];L[591] |  |  | Happiosapaine |  |  |
| 2949 | mb-po2 |  |  | 142 | 49 | 4% | name | 74.65 |  |  | A[27] |  |  | Happiosapaine |  |  |
| 2950 | mbopak-9 |  |  | 259 | 209 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 2951 | mdma |  |  | 253 | 72 | 100% | name | 100 |  |  |  | NEG 93% |  |  |  |  |
| 2952 | mono | % | % | 55481 | 16824 | 69% | name+unit+values | 0 | [5.9, 7, 8, 8, 9, 10, 11, 12, 14] | AF[1,11] AM[1,11] MF[1,11] MM[1,11] | N[610];A[13832];L[11];H[43] |  |  |  |  |  |
| 2953 | mono | e9/l | e9/l | 24494 | 9206 | 31% | name+unit+values | 0 | [0.38, 0.44, 0.5, 0.55, 0.6, 0.67, 0.73, 0.82, 1] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] MM[0.2,0.8] | A[5586] |  |  |  |  |  |
| 2954 | mono |  |  | 189 | 122 | 0% | name | 100 |  |  |  |  |  |  |  |  |
| 2955 | mononuk | osuus | osuus | 181 | 148 | 73% | name+unit+values | 0 | [0.18, 0.37, 0.58, 0.75, 0.83, 0.87, 0.91, 0.95, 0.97] |  |  |  |  |  |  |  |
| 2956 | mpd |  |  | 386 | 78 | 100% | name | 100 |  |  |  | NEG 89% |  |  |  |  |
| 2957 | mtd |  |  | 218 | 70 | 100% | name | 100 |  |  |  | NEG 82% |  |  |  |  |
| 2958 | oma-inr-pika |  |  | 212 | 53 | 100% | name | 3.77 |  |  |  |  |  |  |  |  |
| 2959 | p-haglund |  |  | 220 | 214 | 100% | name | 100 |  |  | N[8] |  |  |  | Plasma |  |
| 2960 | p-mb/ck |  |  | 180 | 161 | 100% | name+values | 0.56 | [0.06, 0.08, 0.09, 0.12, 0.14, 0.17, 0.22, 0.28, 0.38] | AF[0,0.05] AM[0,0.05] | A[167] |  |  |  | Plasma |  |
| 2961 | pd-mononuk | % | % | 443 | 48 | 58% | name+unit | 19.86 |  |  |  |  |  |  | Peritoneal dialysis fluid |  |
| 2962 | pd-mononuk |  |  | 253 | 59 | 33% | name | 100 |  |  |  |  |  |  | Peritoneal dialysis fluid |  |
| 2963 | pf-ly+mono | % | % | 135 | 102 | 87% | name+unit+values | 0 | [27.7, 45.6, 67, 76.6, 85.1, 91, 93.9, 96.4, 97.7] |  |  |  |  |  | Pleural fluid |  |
| 2964 | pf-mononuk | % | % | 836 | 618 | 81% | name+unit+values | 5.14 | [23, 45, 63, 74, 82, 89, 93, 96, 98] |  |  |  |  |  | Pleural fluid |  |
| 2965 | pf-mononuk |  |  | 202 | 163 | 19% | name | 92.08 |  |  |  |  |  |  | Pleural fluid |  |
| 2966 | pt-munfung |  |  | 310 | 218 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 2967 | s-haglund |  |  | 223 | 217 | 100% | name | 100 |  |  | N[9] |  |  |  | Serum |  |
| 2968 | s-mi-2 |  |  | 207 | 202 | 72% | name | 100 |  | AF[,7] |  |  |  |  | Serum |  |
| 2969 | s-monabo |  |  | 173 | 161 | 100% | name | 100 |  |  | A[17] | NEG 87% |  |  | Serum |  |
| 2970 | s-mpnabcf |  |  | 110 | 95 | 89% | name | 100 |  |  |  |  |  |  | Serum |  |
| 2971 | s-myplcf | titre | titre | 111 | 99 | 10% | name+unit+values | 1.8 | [8, 8, 8, 8, 16, 16, 32, 32, 128] |  |  |  |  |  | Serum |  |
| 2972 | s-myplcf |  |  | 978 | 845 | 90% | name | 100 |  |  | N[36] | BELOW 98% |  |  | Serum |  |
| 2973 | sy-ly+mono | % | % | 338 | 206 | 74% | name+unit+values | 0 | [6.8, 11.4, 16.5, 24, 33, 42.6, 58.3, 80.4, 91.3] |  | N[7] |  |  |  | Synovial fluid |  |
| 2974 | sy-ly+mono |  |  | 118 | 86 | 26% | name | 60.17 |  |  |  |  |  |  | Synovial fluid |  |
| 2975 | sy-mn |  |  | 117 | 109 | 73% | name+values | 29.06 | [10, 15, 19, 21, 39, 50, 65, 81, 95] |  |  |  |  | Mangaani | Synovial fluid |  |
| 2976 | sy-monon | % | % | 165 | 128 | 96% | name+unit+values | 0 | [5, 8, 13, 18, 31, 43, 61, 79, 92] |  | A[129] |  |  |  | Synovial fluid |  |
| 2977 | sy-mononuk | % | % | 2080 | 1359 | 55% | name+unit+values | 15.34 | [6, 10, 14, 20, 28, 39, 53, 72, 89] |  | N[12] |  |  |  | Synovial fluid |  |
| 2978 | sy-mononuk | osuus | osuus | 274 | 188 | 7% | name+unit+values | 0 | [0.06, 0.09, 0.13, 0.2, 0.27, 0.38, 0.52, 0.65, 0.86] |  |  |  |  |  | Synovial fluid |  |
| 2979 | sy-mononuk |  |  | 1403 | 1113 | 37% | name+values | 85.82 | [0.18, 0.38, 0.75, 4, 11, 18, 27, 50, 66] |  | N[11] |  |  |  | Synovial fluid |  |
| 2980 | u-aminoh |  |  | 109 | 87 | 100% | name | 100 |  |  | N[14] |  | U -Aminohapot |  | Urine |  |
| 2981 | u-huum-10,ominaispaino |  |  | 392 | 13 | 100% | name | 21.68 |  |  |  | BELOW 11% |  |  | Urine |  |
| 2982 | u-huum-7,ominaispaino |  |  | 325 | 6 | 100% | name | 20.92 |  |  |  |  |  |  | Urine |  |
| 2983 | u-mtd |  |  | 144 | 11 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Urine |  |
| 2984 | u-omin.p- |  |  | 421 | 273 | 100% | name+values | 14.25 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  | ABOVE 2%, BELOW 1% |  |  | Urine |  |
| 2985 | u-omin.p-pika |  |  | 247 | 185 | 100% | name+values | 11.74 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  |  |  |  | Urine |  |
| 2986 | u-ominaisp |  |  | 325 | 234 | 100% | name+values | 8.31 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  |  |  |  | Urine |  |
| 2987 | u-ominaispainovv65 |  |  | 122 | 118 | 100% | name+values | 15.57 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  | ABOVE 12% |  |  | Urine |  |
| 2988 | xxmono | % | % | 199 | 161 | 100% | name+unit+values | 0 | [6, 6, 7, 7, 8, 8, 9, 10, 11] | AF[1,11] AM[1,11] | N[187];A[12] |  |  |  |  |  |

