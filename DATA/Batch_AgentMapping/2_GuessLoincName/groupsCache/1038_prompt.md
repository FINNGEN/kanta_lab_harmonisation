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
Here is group 1038 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1696 | b-krea-pt | umol/l | umol/l | 568 | 460 | 82% | name+unit+values | 0 | [60, 69, 76, 84, 91, 98, 112, 129, 167] | AF[50,90] AM[60,100] | N[275];A[270] |  |  |  | Blood |  |
| 1697 | b-krea-pt |  |  | 124 | 102 | 18% | name+values | 0.81 | [60, 69, 73, 80, 85, 92, 104, 121, 155] | AF[50,90] | N[78];A[46] |  |  |  | Blood |  |
| 1698 | b-kreases | umol/l | umol/l | 446 | 142 | 97% | name+unit+values | 0 | [54, 64, 71, 78, 90, 101, 117, 139, 198] |  | A[241] |  |  |  | Blood |  |
| 1699 | b-ntprobnp | ng/l | ng/l | 898 | 449 | 67% | name+unit+values | 0 | [116, 197, 288, 454, 651, 980, 1592, 2401, 4419] | AF[,125] AM[,125] | A[798] |  |  |  | Blood |  |
| 1700 | b-ntprobnp |  |  | 434 | 258 | 33% | name+values | 30.18 | [127, 184, 281, 410, 592, 865, 1467, 2558, 4192] | AF[,125] | A[314] | ABOVE 9%, BELOW 21% |  |  | Blood |  |
| 1701 | b-proteussp. |  |  | 373 | 313 | 100% | name | 100 |  |  | N[7] |  |  |  | Blood |  |
| 1702 | di-urea | mmol/l | mmol/l | 443 | 62 | 100% | name+unit+values | 0 | [8.7, 11.5, 13, 14.5, 16, 17, 18, 19.5, 22.4] |  |  |  | Di-Urea |  | Dialysis fluid |  |
| 1703 | du-prot. | mg | mg/24h | 1702 | 1075 | 83% | name+unit+values | 0 | [130, 172, 216, 289, 419, 600, 954, 1630, 3350] | AF[0,150] AM[0,150] | N[199];A[111];H[1366] |  |  |  | 24-hour urine |  |
| 1704 | du-prot. |  |  | 339 | 241 | 17% | name | 100 |  |  | N[216] |  |  |  | 24-hour urine |  |
| 1705 | fp-ureaed | mmol/l | mmol/l | 161 | 11 | 100% | name+unit | 0 |  |  |  |  |  |  | Fasting plasma |  |
| 1706 | fp-ureajd | mmol/l | mmol/l | 153 | 8 | 100% | name+unit | 0 |  |  |  |  |  |  | Fasting plasma |  |
| 1707 | li-eryt-1 |  |  | 221 | 207 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |
| 1708 | li-eryt-3 | e6/l | e6/l | 240 | 224 | 96% | name+unit+values | 0 | [0, 0, 0, 1, 1, 3, 8, 24, 131] |  | A[148] |  |  |  | Cerebrospinal fluid |  |
| 1709 | p-krea+gfr |  |  | 164 | 143 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |
| 1710 | p-krea-pa | umol/l | umol/l | 349 | 263 | 100% | name+unit+values | 0 | [47, 54, 62, 67, 75, 85, 93, 112, 152] | AF[60,100] AM[60,100] | L[84];H[95] |  |  |  | Plasma | Long-term / prolonged |
| 1711 | p-kreaed | umol/l | umol/l | 227 | 11 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  |
| 1712 | p-kreahoi | umol/l | umol/l | 282 | 229 | 100% | name+unit+values | 0 | [51, 60, 68, 73, 82, 93, 102, 121, 170] |  | A[125] |  |  |  | Plasma |  |
| 1713 | p-kreajd | umol/l | umol/l | 153 | 8 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  |
| 1714 | p-kreap | umol/l | umol/l | 344 | 109 | 100% | name+unit+values | 0 | [49, 58, 64, 72, 78, 84, 98, 112, 151] | AF[50,90] AM[60,100] | N[193];L[46];H[105] |  |  |  | Plasma |  |
| 1715 | p-kreapik | umol/l | umol/l | 311 | 238 | 100% | name+unit+values | 0 | [56, 64, 71, 75, 80, 90, 95, 108, 128] |  | A[91] |  |  |  | Plasma |  |
| 1716 | p-ntprobnp | ng/l | ng/l | 1429 | 409 | 88% | name+unit+values | 0 | [162, 293, 451, 669, 946, 1310, 1878, 2747, 5293] | AF[0,300] AM[0,300] | N[295];A[1134] |  |  |  | Plasma |  |
| 1717 | p-ntprobnp |  |  | 204 | 104 | 12% | name | 100 |  | AF[0,300] | N[85];A[119] | BELOW 40% |  |  | Plasma |  |
| 1718 | p-prbnpvt | ng/l | ng/l | 110 | 94 | 66% | name+unit+values | 0 | [89, 156, 240, 391, 557, 1343, 2173, 2986, 5537] | AF[,125] AM[,125] | A[83] |  |  |  | Plasma |  |
| 1719 | p-probnp(k | ng/l | ng/l | 199 | 145 | 96% | name+unit+values | 0 | [48, 110, 184, 299, 434, 592, 818, 1650, 2800] | AF[,285] AM[,486] | A[105] |  |  |  | Plasma |  |
| 1720 | p-probnp(pika) | ng/l | ng/l | 103 | 61 | 87% | name+unit+values | 0 | [143, 302, 503, 748, 1080, 1523, 2349, 2912, 4372] | AF[0,352] AM[0,229] | N[18];H[85] |  |  |  | Plasma |  |
| 1721 | p-probnpvt | ng/l | ng/l | 198 | 87 | 85% | name+unit+values | 0 | [110, 201, 320, 458, 733, 1106, 1750, 2468, 3728] | AF[0,125] AM[0,] | N[22];A[176] |  |  |  | Plasma |  |
| 1722 | p-prop | % | % | 139 | 135 | 93% | name+unit+values | 0 | [85, 93, 98, 103, 111, 118, 125, 138, 151] |  | A[6] |  |  |  | Plasma |  |
| 1723 | p-protc | % | % | 163 | 161 | 68% | name+unit+values | 0 | [88, 96, 104, 109, 114, 124, 128, 136, 153] | AF[73,126] AM[73,126] | A[30];H[23] |  |  |  | Plasma |  |
| 1724 | p-urea-dj | mmol/l | mmol/l | 7790 | 711 | 97% | name+unit+values | 0.01 | [2.8, 3.4, 3.8, 4.3, 4.8, 5.3, 5.8, 6.6, 8.2] |  | N[1932] |  |  |  | Plasma |  |
| 1725 | p-urea-dj |  |  | 245 | 143 | 3% | name | 66.53 |  |  | N[57] | BELOW 38% |  |  | Plasma |  |
| 1726 | p-ureaed | mmol/l | mmol/l | 233 | 35 | 90% | name+unit | 0 |  |  |  |  |  |  | Plasma |  |
| 1727 | p-ureajd | mmol/l | mmol/l | 213 | 34 | 89% | name+unit | 0 |  |  |  |  |  |  | Plasma |  |
| 1728 | p-vprobnp | ng/l | ng/l | 109 | 46 | 100% | name+unit | 0 |  |  | A[96] |  |  |  | Plasma |  |
| 1729 | s-prltot | mu/l | mu/l | 252 | 228 | 93% | name+unit+values | 0 | [208, 263, 326, 385, 436, 512, 642, 795, 1273] | AF[102,496] AM[86,324] | A[123] |  |  |  | Serum |  |
| 1730 | s-propgly |  |  | 376 | 248 | 100% | name | 100 |  |  | N[151] |  |  |  | Serum |  |
| 1731 | s-prot+fr |  |  | 239 | 178 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 1732 | s-protks | g/l | g/l | 215 | 158 | 100% | name+unit+values | 0 | [57, 61, 64, 65, 67, 68, 70, 72.7, 75.6] |  | A[53] |  |  |  | Serum |  |
| 1733 | u-eryt,tk |  |  | 127 | 117 | 100% | name+values | 37.01 | [0, 0, 1, 1, 2, 3, 3, 4, 4] | AF[,0] AM[,0] |  | POS 36%, NEG 11% |  |  | Urine |  |
| 1734 | u-eryt-fk |  |  | 123 | 111 | 100% | name | 100 |  |  |  |  |  |  | Urine |  |
| 1735 | u-eryt-pi |  |  | 421 | 272 | 100% | name+values | 66.98 | [1, 1, 2, 2, 2, 2, 3, 3, 3] |  |  | POS 38%, NEG 48% |  |  | Urine |  |
| 1736 | u-eryt-pika |  |  | 247 | 185 | 100% | name | 74.49 |  |  |  | POS 32%, NEG 51% |  |  | Urine |  |
| 1737 | u-eryt. |  |  | 320 | 290 | 97% | name+values | 1.25 | [2.6, 3.8, 4.4, 5.7, 7.3, 10.2, 13.2, 22.4, 76.8] |  |  |  |  |  | Urine |  |
| 1738 | u-kreahu |  |  | 197 | 131 | 91% | name | 100 |  |  | N[15] |  |  |  | Urine |  |
| 1739 | u-kreahuu | mmol/l | mmol/l | 213 | 84 | 88% | name+unit+values | 0 | [2, 3, 4.2, 7.2, 8.9, 10.7, 13.5, 16, 19.8] | AF[2,] | N[47];A[21] |  |  |  | Urine |  |
| 1740 | u-prot,tk |  |  | 128 | 118 | 100% | name+values | 39.84 | [0, 0, 0, 1, 1, 1, 1, 1, 2] | AF[,0] AM[,0] |  | POS 34%, NEG 12% |  |  | Urine |  |
| 1741 | u-prot,u-gluk |  |  | 134 | 23 | 100% | name | 100 |  |  |  | NEG 90% |  |  | Urine |  |
| 1742 | u-prot-0 |  |  | 182 | 130 | 100% | name | 71.98 |  |  | N[167] | POS 10% |  |  | Urine |  |
| 1743 | u-prot-de |  |  | 155 | 152 | 100% | name+values | 0 | [1101, 1185, 1256, 1322, 1375, 1443, 1551, 1652, 1812] |  |  |  |  |  | Urine |  |
| 1744 | u-prot-pi |  |  | 420 | 272 | 100% | name+values | 75.71 | [1, 1, 1, 1, 2, 2, 2, 2, 3] |  |  | POS 29%, NEG 64% |  |  | Urine |  |
| 1745 | u-prot-pika |  |  | 247 | 185 | 100% | name | 77.33 |  |  |  | POS 28%, NEG 60% |  |  | Urine |  |
| 1746 | u-protkre | mg/mmol | mg/mmol | 121 | 20 | 100% | name+unit | 0 |  |  |  |  |  |  | Urine |  |
| 1747 | vb-urea-vt |  |  | 172 | 142 | 100% | name+values | 0 | [3.7, 4.4, 5.3, 5.9, 6.7, 7.4, 8.8, 9.8, 13.9] |  |  |  |  |  | Venous blood |  |

