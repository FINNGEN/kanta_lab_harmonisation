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
Here is group 1073 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3288 | li-adenabg |  |  | 215 | 206 | 100% | name | 100 |  |  |  | BELOW 93% | Li-Adenovirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 3289 | li-cob5abg |  |  | 167 | 160 | 100% | name | 100 |  |  |  | BELOW 95% |  | Coxsackie B5 -virus, IgG-vasta-aineet | Cerebrospinal fluid |  |
| 3290 | li-evirabg |  |  | 494 | 451 | 99% | name | 100 |  |  | N[6] | NEG 3%, BELOW 95% | Li-Enterovirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 3291 | li-hhv6abg |  |  | 289 | 275 | 95% | name | 100 |  |  | N[6] | BELOW 96% | Li-Human herpesvirus-6, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 3292 | li-hhv6abm |  |  | 303 | 289 | 100% | name | 100 |  |  | N[7] | NEG 98% | Li-Human herpesvirus-6, IgM-vasta-aineet |  | Cerebrospinal fluid |  |
| 3293 | li-hsvabg | eiu | eiu | 185 | 161 | 24% | name+unit+values | 0 | [1, 1, 1, 1, 2, 2, 2, 3, 5] |  |  |  | Li-Herpes simplex -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 3294 | li-hsvabg |  |  | 573 | 514 | 76% | name | 100 |  |  | N[9] | NEG 7%, BELOW 88% | Li-Herpes simplex -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 3295 | li-infaabg |  |  | 240 | 226 | 86% | name | 100 |  |  |  | BELOW 87% | Li-Influenssa A -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 3296 | li-infbabg |  |  | 258 | 245 | 93% | name | 100 |  |  |  | BELOW 90% | Li-Influenssa B -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 3297 | li-pin1abg |  |  | 161 | 154 | 96% | name | 100 |  |  |  | BELOW 85% | Li-Parainfluenssa 1 -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 3298 | li-rsvabg |  |  | 209 | 202 | 95% | name | 100 |  |  |  | BELOW 86% | Li-RS-virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  |
| 3299 | s-adenabg | eiu | eiu | 240 | 225 | 89% | name+unit+values | 1.25 | [29, 40, 47, 56, 67, 77, 88, 100, 123] |  |  |  | S -Adenovirus, IgG-vasta-aineet |  | Serum |  |
| 3300 | s-chikvab |  |  | 114 | 101 | 100% | name | 100 |  |  | N[7] |  | S -Chikungunya-virus, vasta-aineet |  | Serum |  |
| 3301 | s-cmvabm | u/ml | u/ml | 237 | 192 | 1% | name+unit+values | 0 | [6.02, 7.72, 8.49, 10.4, 13.8, 19, 22, 28, 53] |  | N[6];A[89];H[12] |  | S -Cytomegalovirus, IgM-vasta-aineet |  | Serum |  |
| 3302 | s-cmvabm |  |  | 15679 | 10703 | 99% | name+values | 99.04 | [5.28, 6.22, 7.2, 8.45, 9.58, 11.6, 14.4, 20.1, 29.5] | AF[,18] | N[2826];A[532] | POS 7%, NEG 81%, BELOW 5% | S -Cytomegalovirus, IgM-vasta-aineet |  | Serum |  |
| 3303 | s-cob5abg | eiu | eiu | 177 | 165 | 79% | name+unit+values | 1.69 | [23, 26, 33, 38, 42, 50, 62, 72, 85] |  |  |  | S -Coxsackie B5 -virus, IgG-vasta-aineet |  | Serum |  |
| 3304 | s-cytomegalovirus,iggvasta-aineet |  |  | 172 | 142 | 45% | name | 100 |  |  | A[12] | POS 8%, NEG 7%, ABOVE 6%, BELOW 20% |  |  | Serum |  |
| 3305 | s-cytomegalovirus,igmvasta-aineet |  |  | 374 | 308 | 100% | name | 100 |  |  | N[9];A[15] | POS 4%, NEG 71%, BELOW 2% |  |  | Serum |  |
| 3306 | s-cytomegalovirus,vasta-aineet |  |  | 291 | 258 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 3307 | s-dengab |  |  | 249 | 220 | 100% | name | 100 |  |  | N[10] |  | S -Denguevirus, vasta-aineet |  | Serum |  |
| 3308 | s-dengabg |  |  | 393 | 357 | 90% | name | 100 |  |  | N[26] | NEG 9%, ABOVE 3%, BELOW 84% | S -Denguevirus, IgG-vasta-aineet |  | Serum |  |
| 3309 | s-dengabm |  |  | 429 | 386 | 100% | name | 100 |  |  | N[30];A[13] | POS 7%, NEG 89% | S -Denguevirus, IgM-vasta-aineet |  | Serum |  |
| 3310 | s-ebnaab | u/ml | u/ml | 141 | 124 | 18% | name+unit+values | 0 | [53, 110, 163, 210, 268, 308, 364, 438, 514] |  | A[56];H[41] |  | S -Epstein-Barrin virus, tuma-antigeeni, vasta-aineet |  | Serum |  |
| 3311 | s-ebnaab |  |  | 641 | 565 | 82% | name | 97.66 |  |  | A[95] | POS 14%, NEG 6%, ABOVE 7%, BELOW 3% | S -Epstein-Barrin virus, tuma-antigeeni, vasta-aineet |  | Serum |  |
| 3312 | s-ebvabm | u/ml | u/ml | 201 | 184 | 1% | name+unit+values | 0.5 | [13.4, 16, 19.5, 23, 26, 31.6, 40, 55, 114] | AF[,20] AM[,20] | N[23];A[74];H[54] |  | S -Epstein-Barrin virus, IgM-vasta-aineet |  | Serum |  |
| 3313 | s-ebvabm |  |  | 14577 | 11232 | 99% | name | 99.65 |  | AF[,20] | N[3007];A[177] | POS 4%, NEG 83%, ABOVE <1%, BELOW 6% | S -Epstein-Barrin virus, IgM-vasta-aineet |  | Serum |  |
| 3314 | s-ebvnabg | u/ml | u/ml | 291 | 263 | 63% | name+unit+values | 2.06 | [24.7, 58, 107, 150, 189, 254, 340, 397, 490] | AF[,5] AM[,5] | A[11];H[75] |  | S -Eppstein-Barrin virus, tuma-antigeeni, IgG-vasta-aineet |  | Serum |  |
| 3315 | s-ebvnabg |  |  | 170 | 164 | 37% | name | 100 |  |  | N[15];H[8] | ABOVE 54%, BELOW 36% | S -Eppstein-Barrin virus, tuma-antigeeni, IgG-vasta-aineet |  | Serum |  |
| 3316 | s-epstein-barrinvirus,vasta-aineet |  |  | 156 | 149 | 100% | name | 100 |  |  | N[39] |  |  |  | Serum |  |
| 3317 | s-epstein-barrvirus,iggvasta-aineet | u/ml | u/ml | 114 | 107 | 58% | name+unit+values | 0 | [53, 98, 120, 150, 180, 211, 320, 517, 661] |  | A[51] |  |  |  | Serum |  |
| 3318 | s-epstein-barrvirus,igmvasta-aineet |  |  | 200 | 183 | 100% | name | 100 |  |  |  | NEG 50%, BELOW 4% |  |  | Serum |  |
| 3319 | s-epstein-barrvirus,vasta-aineet |  |  | 248 | 227 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 3320 | s-evirabg | eiu | eiu | 280 | 261 | 56% | name+unit+values | 0.71 | [13, 20, 24, 30, 35, 43, 56, 71, 90] |  |  |  | S -Enterovirus, IgG-vasta-aineet |  | Serum |  |
| 3321 | s-evirabg |  |  | 220 | 208 | 44% | name | 89.55 |  |  |  | BELOW 82% | S -Enterovirus, IgG-vasta-aineet |  | Serum |  |
| 3322 | s-hhv6abg | eiu | eiu | 777 | 682 | 73% | name+unit+values | 0 | [26, 40, 52, 65, 79, 91, 103, 123, 149] |  | N[51] |  | S -Human herpesvirus-6, IgG-vasta-aineet |  | Serum |  |
| 3323 | s-hhv6abg |  |  | 287 | 245 | 27% | name | 97.56 |  |  | N[36] | POS 17%, NEG 3%, ABOVE 29%, BELOW 39% | S -Human herpesvirus-6, IgG-vasta-aineet |  | Serum |  |
| 3324 | s-hsv1abg | eiu | eiu | 599 | 529 | 20% | name+unit+values | 0 | [38, 65, 89, 108, 120, 130, 135, 142, 154] |  | N[114] |  | S -Herpes simplex -virus tyyppi 1, IgG-vasta-aineet |  | Serum |  |
| 3325 | s-hsv1abg | index | index | 202 | 184 | 7% | name+unit+values | 0 | [0.09, 0.12, 0.17, 0.39, 1.01, 4.12, 20, 33.7, 45.4] | AF[,0.9] AM[,0.9] | N[69];H[101] |  | S -Herpes simplex -virus tyyppi 1, IgG-vasta-aineet |  | Serum |  |
| 3326 | s-hsv1abg |  |  | 2069 | 1779 | 69% | name+values | 86.56 | [0.1, 0.12, 0.18, 0.29, 0.86, 6.79, 24.1, 35.4, 54] |  | N[305];A[15];H[120] | POS 12%, NEG 29%, ABOVE 8%, BELOW 36% | S -Herpes simplex -virus tyyppi 1, IgG-vasta-aineet |  | Serum |  |
| 3327 | s-hsv2abg | eiu | eiu | 296 | 267 | 10% | name+unit+values | 0 | [34, 52, 67, 86, 102, 117, 126, 139, 152] |  | N[52] |  | S -Herpes simplex -virus tyyppi 2, IgG-vasta-aineet |  | Serum |  |
| 3328 | s-hsv2abg |  |  | 2574 | 2206 | 86% | name+values | 97.2 | [0.84, 1.15, 1.67, 2.35, 3.03, 5.07, 6.91, 11.3, 84] |  | N[437];A[8];H[51] | POS 4%, NEG 36%, ABOVE 2%, BELOW 54% | S -Herpes simplex -virus tyyppi 2, IgG-vasta-aineet |  | Serum |  |
| 3329 | s-infaabg | eiu | eiu | 288 | 270 | 79% | name+unit+values | 0 | [44, 66, 80, 93, 100, 110, 120, 133, 151] |  | N[8] |  | S -Influenssa A -virus, IgG-vasta-aineet |  | Serum |  |
| 3330 | s-infbabg | eiu | eiu | 203 | 189 | 91% | name+unit+values | 0 | [28, 39, 49, 55, 69, 81, 94, 118, 146] |  |  |  | S-Influenssa B -virus, IgG-vasta-aineet |  | Serum |  |
| 3331 | s-morbabg | au/ml | au/ml | 102 | 101 | 5% | name+unit+values | 0 | [12.1, 29.1, 51.5, 62.8, 80.8, 113, 146, 172, 215] |  | N[38];A[16];H[8] |  | S -Tuhkarokkovirus, IgG-vasta-aineet |  | Serum |  |
| 3332 | s-morbabg | titre | titre | 300 | 299 | 14% | name+unit+values | 0 | [320, 640, 1280, 1280, 2560, 2560, 5120, 5120, 10240] |  | N[43] |  | S -Tuhkarokkovirus, IgG-vasta-aineet |  | Serum |  |
| 3333 | s-morbabg |  |  | 1695 | 1602 | 81% | name | 98.53 |  |  | N[662];A[63] | POS 63%, NEG 6%, ABOVE 19%, BELOW 2% | S -Tuhkarokkovirus, IgG-vasta-aineet |  | Serum |  |
| 3334 | s-paroab |  |  | 226 | 207 | 100% | name | 100 |  |  | N[58] |  | S -Sikotautivirus, vasta-aineet |  | Serum |  |
| 3335 | s-paroabg |  |  | 197 | 187 | 61% | name | 92.39 |  |  | N[50];A[32] | POS 37%, NEG 16%, ABOVE 14%, BELOW 20% | S -Sikotautivirus, IgG-vasta-aineet |  | Serum |  |
| 3336 | s-paroabm |  |  | 212 | 203 | 100% | name | 100 |  |  | N[49] | POS 3%, NEG 85% | S -Sikotautivirus, IgM-vasta-aineet |  | Serum |  |
| 3337 | s-parvabg | index | index | 250 | 234 | 8% | name+unit+values | 0.4 | [10, 16, 23, 26, 30, 33, 37, 40, 43] | AF[0,0.9] | N[6];A[79];H[19] |  | S -Parvovirus, IgG-vasta-aineet |  | Serum |  |
| 3338 | s-parvabg | titre | titre | 561 | 470 | 18% | name+unit+values | 0 | [200, 400, 800, 800, 800, 1600, 1600, 1600, 1600] |  | N[59];A[19] |  | S -Parvovirus, IgG-vasta-aineet |  | Serum |  |
| 3339 | s-parvabg |  |  | 2218 | 1740 | 70% | name+values | 92.11 | [4.6, 10, 27, 46.7, 200, 400, 800, 1600, 1600] | AF[0,0.9] | N[391];A[130];H[44] | POS 13%, NEG 16%, ABOVE 11%, BELOW 48% | S -Parvovirus, IgG-vasta-aineet |  | Serum |  |
| 3340 | s-parvovirus,iggvasta-aineet |  |  | 189 | 142 | 83% | name | 100 |  | AF[,2] | N[10];A[31] | POS 25%, NEG 33%, ABOVE 4%, BELOW 21% |  |  | Serum |  |
| 3341 | s-parvovirus,igmvasta-aineet |  |  | 229 | 178 | 100% | name | 100 |  |  | N[10] | NEG 74% |  |  | Serum |  |
| 3342 | s-parvovirus,vasta-aineet |  |  | 222 | 167 | 100% | name | 100 |  |  | N[9] |  |  |  | Serum |  |
| 3343 | s-pin1abg | eiu | eiu | 209 | 195 | 96% | name+unit+values | 1.44 | [51, 66, 79, 88, 96, 107, 115, 128, 146] |  |  |  | S -Parainfluenssa 1 -virus, IgG-vasta-aineet |  | Serum |  |
| 3344 | s-puumalavirus,iggvasta-aineet |  |  | 233 | 216 | 100% | name | 100 |  |  | N[6];A[13] | POS 16%, NEG 55%, BELOW 9% |  |  | Serum |  |
| 3345 | s-puumalavirus,igmvasta-aineet |  |  | 198 | 170 | 100% | name | 100 |  |  | N[12];A[25] | POS 12%, NEG 79% |  |  | Serum |  |
| 3346 | s-puumalavirus,vasta-aineet |  |  | 228 | 205 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 3347 | s-puutiaisenkefaliittivirus,vasta-aineet |  |  | 116 | 109 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 3348 | s-rsvabg | eiu | eiu | 136 | 127 | 100% | name+unit+values | 0 | [37, 48, 50, 54, 59, 66, 73, 79, 89] |  |  |  |  | RS-virus, IgG-vasta-aineet; -RS virus, IgG-vasta-aineet | Serum |  |
| 3349 | s-rubeab |  |  | 400 | 367 | 100% | name | 100 |  |  | N[112] |  | S -Vihurirokkovirus, vasta-aineet |  | Serum |  |
| 3350 | s-rubeabg | iu/ml | iu/ml | 330 | 318 | 64% | name+unit+values | 0 | [16, 23, 29, 37, 49, 65, 82, 111, 180] |  | N[184] |  | S -Vihurirokkovirus, IgG-vasta-aineet |  | Serum |  |
| 3351 | s-rubeabg |  |  | 101 | 99 | 20% | name | 72.28 |  |  | N[33] | ABOVE 23%, BELOW 40% | S -Vihurirokkovirus, IgG-vasta-aineet |  | Serum |  |
| 3352 | s-rubeabm |  |  | 382 | 363 | 100% | name | 100 |  |  | N[107] | NEG 89% | S -Vihurirokkovirus, IgM-vasta-aineet |  | Serum |  |
| 3353 | s-tbeabg | ru/ml | ru/ml | 105 | 92 | 5% | name+unit+values | 0 | [19, 27, 35, 42, 67, 89, 124, 142, 160] |  |  |  | S -Puutiaisaivokuumevirus, IgG-vasta-aineet |  | Serum |  |
| 3354 | s-tbeabg |  |  | 1722 | 1550 | 89% | name | 99.3 |  | AF[,16] AM[,16] | N[483];A[50] | POS 7%, NEG 20%, ABOVE 3%, BELOW 43% | S -Puutiaisaivokuumevirus, IgG-vasta-aineet |  | Serum |  |
| 3355 | s-vesirokkovirus,igmvasta-aineet |  |  | 113 | 110 | 100% | name | 100 |  |  |  | NEG 30% |  |  | Serum |  |
| 3356 | s-vesirokkovirus,vasta-aineet |  |  | 191 | 185 | 100% | name | 100 |  |  | N[16] |  |  |  | Serum |  |

