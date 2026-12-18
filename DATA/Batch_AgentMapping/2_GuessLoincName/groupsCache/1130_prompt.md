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
Here is group 1130 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5868 | 1.savuke(min) |  |  | 114 | 112 | 100% | name+values | 31.58 | [0, 0, 0, 0, 0, 0, 0, 0, 10] |  |  |  |  |  |  |  |
| 5869 | am-lamel | e9/l | e9/l | 333 | 233 | 97% | name+unit+values | 0 | [8, 13, 17, 21, 28, 34, 41, 50, 62] |  | N[51] |  | Am-Lamellaarikappaleet |  | Amniotic fluid |  |
| 5870 | b-multiplateadp |  |  | 152 | 137 | 100% | name+values | 1.97 | [16, 23, 27, 30, 34, 41, 50, 58, 74] |  | N[33];A[119] |  |  |  | Blood |  |
| 5871 | b-nakkrea(na,k,krea),vieritesti(klooni) |  |  | 128 | 110 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 5872 | b-stenotrophomonasmaltophilia |  |  | 370 | 311 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 5873 | bodypl |  |  | 326 | 153 | 100% | name | 100 |  |  |  |  | Bodyplethysmografia |  |  |  |
| 5874 | brdil |  |  | 428 | 374 | 100% | name | 100 |  |  | N[139] |  | Bronkodilaatiokoe, spirometria tai PEF |  |  |  |
| 5875 | c-reakt.prot,oma |  |  | 119 | 42 | 100% | name | 57.98 |  |  | N[9] | BELOW 58% |  |  |  |  |
| 5876 | crpvastaanotolla | mg/l | mg/l | 302 | 206 | 17% | name+unit+values | 0 | [5, 5, 5, 7, 9, 13, 19, 27, 45] |  |  |  |  |  |  |  |
| 5877 | crpvastaanotolla |  |  | 1455 | 545 | 83% | name+values | 46.94 | [6, 7, 9, 10, 14, 18, 25, 36, 56] |  |  | BELOW 40% |  |  |  |  |
| 5878 | du-kors-v | nmol | nmol/24h | 2523 | 1745 | 85% | name+unit+values | 0.2 | [26, 38, 50, 63, 76, 95, 121, 164, 256] | AF[30,144] AM[30,144] MF[30,144] | N[397];A[671];L[78];H[165] |  | dU-Kortisoli, vapaa |  | 24-hour urine | Free or unconjugated |
| 5879 | du-kors-v |  |  | 294 | 258 | 10% | name+values | 51.02 | [25, 36, 50, 64, 79, 100, 120, 159, 221] | AF[30,144] AM[30,144] | N[16];A[52];L[7];H[15] | BELOW 6% | dU-Kortisoli, vapaa |  | 24-hour urine | Free or unconjugated |
| 5880 | ekg,hoitoyksikönottama |  |  | 214 | 150 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5881 | ekgasiakkaanottama |  |  | 267 | 196 | 100% | name | 100 |  |  | N[10] |  |  |  |  |  |
| 5882 | folaatti(fe-folaat) | nmol/l | nmol/l | 320 | 288 | 96% | name+unit+values | 0 | [1455, 1637, 1740, 1864, 2017, 2153, 2306, 2524, 2767] | AF[1187,2854] AM[1187,2854] | N[292];A[28] |  |  |  |  |  |
| 5883 | fp-rauta(osat.) | umol/l | umol/l | 398 | 300 | 100% | name+unit+values | 0 | [9, 12, 14, 15, 17, 18, 19, 22, 25] | AF[9,34] AM[9,34] | N[348];A[50] |  |  |  | Fasting plasma |  |
| 5884 | fp-triglyseridit,plasmasta,paastotilassa | mmol/l | mmol/l | 217 | 154 | 100% | name+unit+values | 0 | [0.77, 0.9, 1, 1.08, 1.16, 1.27, 1.45, 1.67, 1.96] | AF[,1.7] AM[,1.7] | N[172];A[22] |  |  |  | Fasting plasma |  |
| 5885 | fs-lipidit,paketti(kol,hdl,trigly,ldl) |  |  | 436 | 169 | 100% | name | 100 |  |  | N[381] |  |  |  | Fasting serum |  |
| 5886 | gastroskopiakoepalat |  |  | 139 | 116 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5887 | happisaturaatiovastaanotolla |  |  | 231 | 163 | 100% | name | 94.81 |  |  |  |  |  |  |  |  |
| 5888 | hengalp |  |  | 300 | 281 | 100% | name | 100 |  |  |  |  | Hengityksen allergeenialtistus (spirometria tai PEF) |  |  |  |
| 5889 | kolonoskopiakoepalat |  |  | 134 | 92 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5890 | kromograniinia,plasmasta,paastotilassa | nmol/l | nmol/l | 102 | 39 | 60% | name+unit | 0 |  |  | A[68] |  |  |  |  |  |
| 5891 | lisävastaus,patologia |  |  | 216 | 142 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5892 | mycoplasmahominis |  |  | 167 | 142 | 100% | name | 100 |  |  | N[35] | POS 9%, NEG 91% |  |  |  |  |
| 5893 | neulanpistopaketti(kohde) |  |  | 180 | 79 | 100% | name | 100 |  |  | N[180] |  |  |  |  |  |
| 5894 | neulanpistopaketti(kohde)pyydäerikseenp-alat |  |  | 437 | 175 | 100% | name | 100 |  |  | N[437] |  |  |  |  |  |
| 5895 | nielunag(strepa+adeno) |  |  | 470 | 455 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5896 | näyteenlaatu,lipehemoikte,advia |  |  | 142 | 111 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5897 | opiaatit |  |  | 135 | 73 | 100% | name | 100 |  |  | N[20] | NEG 100% |  |  |  |  |
| 5898 | osastonottamaekg |  |  | 260 | 230 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5899 | p-uraatti,plasma(umol/l) | umol/l | umol/l | 226 | 119 | 100% | name+unit+values | 0 | [240, 277, 304, 328, 354, 383, 410, 443, 487] |  | A[50] |  |  |  | Plasma |  |
| 5900 | paastoplasmanph |  |  | 174 | 114 | 100% | name+values | 0 | [7.3, 7.33, 7.35, 7.37, 7.38, 7.39, 7.4, 7.42, 7.45] |  |  |  |  |  |  |  |
| 5901 | pef-seurantavastaanotolla |  |  | 182 | 133 | 100% | name | 60.99 |  |  |  |  |  |  |  |  |
| 5902 | plasmaninr(k) |  |  | 341 | 66 | 100% | name+values | 0.88 | [1.2, 1.5, 1.8, 2, 2.3, 2.5, 2.8, 3, 3.5] |  | N[138];L[132] |  |  |  |  |  |
| 5903 | plasmanph | 1 | 1 | 146 | 122 | 88% | name+unit+values | 0 | [7.33, 7.35, 7.36, 7.37, 7.38, 7.39, 7.41, 7.42, 7.44] |  |  |  |  |  |  |  |
| 5904 | plasmanrauta | umol/l | umol/l | 421 | 245 | 100% | name+unit+values | 0 | [5.2, 7.6, 8.7, 10.4, 11.7, 13, 14.5, 17.3, 21.2] |  | N[29];A[93];L[46] |  |  |  |  |  |
| 5905 | pot.syönyt(pvm,klo) |  |  | 183 | 59 | 100% | name | 79.23 |  |  |  |  |  |  |  |  |
| 5906 | pt-lisälausuntoilmanlaboratoriotyötä |  |  | 449 | 299 | 100% | name | 100 |  |  | A[211];AA[8] |  |  |  | Patient |  |
| 5907 | pt-magneettistimulaatiohoito |  |  | 156 | 61 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 5908 | pt-vaativainhalaatiohoito |  |  | 116 | 12 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 5909 | reumafaktori,seerumista,paastotilassa␤ | iu/ml | iu/ml | 113 | 101 | 16% | name+unit+values | 0 | [13, 15, 18, 21, 28, 34, 51, 72, 186] |  | A[81] |  |  |  |  |  |
| 5910 | reumafaktori,seerumista,paastotilassa␤ |  |  | 579 | 529 | 84% | name | 100 |  |  |  |  |  |  |  |  |
| 5911 | s-fenob | umol/l | umol/l | 232 | 27 | 90% | name+unit | 0 |  |  | A[29] |  | S -Fenobarbitaali |  | Serum |  |
| 5912 | s-hcgb-alayksikkö,vapaa | ug/l | ug/l | 349 | 324 | 100% | name+unit+values | 0 | [18.94, 26.38, 33.98, 41.09, 47.23, 56.19, 65.72, 83.01, 111.1] |  |  |  |  |  | Serum |  |
| 5913 | s-salis |  |  | 131 | 113 | 45% | name | 100 |  |  | A[40];L[26] |  | S -Salisylaatit |  | Serum |  |
| 5914 | s-testo,vap,laskmassasp | pmol/l | pmol/l | 292 | 244 | 100% | name+unit+values | 0 | [11, 17, 35, 140, 177, 203, 234, 267, 329] | AM[220,800] | N[160];L[114] |  |  |  | Serum |  |
| 5915 | s-valpr-v | umol/l | umol/l | 887 | 510 | 78% | name+unit+values | 0 | [26, 30, 35, 40, 45, 50, 57, 68, 86] | AF[30,60] AM[30,60] | N[294];A[135];L[149];H[121] |  | S -Valproaatti, vapaa |  | Serum | Free or unconjugated |
| 5916 | s-valpr-v |  |  | 243 | 188 | 22% | name | 83.54 |  | AF[30,60] | A[70];L[141] | BELOW 77% | S -Valproaatti, vapaa |  | Serum | Free or unconjugated |
| 5917 | toinenlisälausuntoilmanlaboratoriotyötä |  |  | 139 | 107 | 100% | name | 100 |  |  | A[83] |  |  |  |  |  |
| 5918 | triglyseriditplasmasta,paastotila(ko) | mmol/l | mmol/l | 103 | 100 | 100% | name+unit+values | 0 | [0.66, 0.74, 0.84, 0.97, 1.03, 1.17, 1.31, 1.65, 1.95] |  | N[94];A[9] |  |  |  |  |  |
| 5919 | ts-dnafc |  |  | 468 | 255 | 93% | name | 100 |  |  |  |  | Ts-DNA, virtaussytometria |  | Tissue |  |
| 5920 | tth:ssavirtsanprotjagluk |  |  | 294 | 238 | 100% | name | 100 |  |  |  | NEG 5% |  |  |  |  |
| 5921 | ulosteenripulivirukset,nukle |  |  | 142 | 121 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5922 | ulosteenveri(kvant) |  |  | 198 | 93 | 87% | name | 100 |  |  | A[8] | ABOVE 4%, BELOW 59% |  |  |  |  |
| 5923 | uniapneatutkimus(yöpolygrafia) |  |  | 465 | 358 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5924 | ureaplasmaparvum |  |  | 167 | 142 | 100% | name | 100 |  |  | N[24];A[14] | POS 27%, NEG 73% |  |  |  |  |
| 5925 | ureaplasmaurealyticum |  |  | 167 | 142 | 100% | name | 100 |  |  | N[33] | POS 11%, NEG 89% |  |  |  |  |
| 5926 | verensopivuuskoe(vainlaboratorionkäyttöön) |  |  | 268 | 188 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5927 | äänesaudiometria |  |  | 266 | 255 | 100% | name | 100 |  |  |  |  |  |  |  |  |

