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
Here is group 94 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4279 | b-cya | ug/l | ug/l | 26833 | 1238 | 95% | name+unit+values | 0.15 | [61, 72, 82, 90, 99, 111, 129, 162, 223] |  | N[241] |  | B -Syklosporiini A |  | Blood |  |
| 4280 | b-cya |  |  | 1532 | 509 | 5% | name+values | 78.59 | [62, 73, 79, 87, 95, 105, 118, 152, 199] |  |  | BELOW 38% | B -Syklosporiini A |  | Blood |  |
| 4281 | b-syklosporiinia | ug/l | ug/l | 108 | 21 | 86% | name+unit | 0 |  |  |  |  |  |  | Blood |  |
| 4282 | b-tcr-d |  |  | 187 | 158 | 100% | name | 100 |  |  | N[26] |  | B -T-solureseptorigeenit |  | Blood | DNA test |
| 4283 | b-tnt |  |  | 2359 | 1306 | 96% | name+values | 94.4 | [42, 46, 49, 57, 66, 84, 144, 246, 439] | AF[0,50] AM[0,50] | N[407];A[81] | BELOW 91% |  | Troponiini T | Blood |  |
| 4284 | b-tnt-o | ng/l | ng/l | 1257 | 822 | 8% | name+unit+values | 0.4 | [0, 41, 45, 50, 56, 65, 85, 129, 225] | AF[0,50] AM[0,50] | N[75];A[313];H[11] |  |  | Troponiini T (kval) | Blood | Qualitative test (also semi-quantitative) |
| 4285 | b-tnt-o |  |  | 14295 | 8892 | 92% | name+values | 97.34 | [40, 40, 40, 42, 50, 56, 70, 106, 161] | AF[0,50] AM[0,50] | N[2468];A[172] | POS <1%, NEG 5%, ABOVE <1%, BELOW 86% |  | Troponiini T (kval) | Blood | Qualitative test (also semi-quantitative) |
| 4286 | fs-ct | pmol/l | pmol/l | 660 | 116 | 60% | name+unit+values | 2.42 | [1.5, 3.8, 8.6, 18.8, 38.9, 80, 173.1, 298, 1121] |  | N[16];A[409];H[112] |  | fS-Kalsitoniini |  | Fasting serum | Confirmation, confirmatory test |
| 4287 | fs-ct |  |  | 444 | 243 | 40% | name | 94.37 |  | AF[,1.5] | N[82];A[24] | BELOW 90% | fS-Kalsitoniini |  | Fasting serum | Confirmation, confirmatory test |
| 4288 | oma-troponiini |  |  | 213 | 163 | 100% | name | 87.32 |  |  |  | BELOW 86% |  |  |  |  |
| 4289 | omap-troponiinit |  |  | 866 | 642 | 100% | name+values | 86.03 | [41, 43, 44, 46, 49, 49, 54, 63, 91] |  |  | BELOW 86% |  |  |  |  |
| 4290 | p-acth | ng/l | ng/l | 10871 | 6800 | 87% | name+unit+values | 0.39 | [8, 11, 14, 17, 21, 25, 31, 40, 66] | AF[7,46] AM[7,46] MF[,46] MM[,46] | N[2706];A[1189];L[14];H[447] |  | P -Adrenokortikotropiini |  | Plasma |  |
| 4291 | p-acth |  |  | 1593 | 1219 | 13% | name+values | 78.84 | [9.5, 12.6, 16, 19, 24, 27, 32, 39, 59] | AF[7,46] AM[7,46] MF[,46] MM[,46] | N[292];A[194];L[25];H[21] | ABOVE 1%, BELOW 64% | P -Adrenokortikotropiini |  | Plasma |  |
| 4292 | p-adrenokortikotropiini | ng/l | ng/l | 575 | 452 | 87% | name+unit+values | 0 | [9, 12, 14, 18, 21, 25, 31, 40, 59] | AF[0,46] AM[0,46] | N[37];A[72];H[6] |  |  |  | Plasma |  |
| 4293 | p-pct | ng/ml | ng/ml | 1499 | 842 | 5% | name+unit+values | 0 | [0.1, 0.1, 0.2, 0.3, 0.4, 0.6, 1.2, 2.7, 9.2] | AF[0,0.5] AM[0,0.5] | A[563] |  | P -Prokalsitoniini |  | Plasma |  |
| 4294 | p-pct | ug/l | ug/l | 27026 | 14028 | 91% | name+unit+values | 0.87 | [0.07, 0.1, 0.13, 0.18, 0.26, 0.39, 0.66, 1.35, 4.91] | AF[0,0.05] AM[0,0.05] MF[0,0.05] MM[,0.05] | N[184];A[16846];H[5003] |  | P -Prokalsitoniini |  | Plasma |  |
| 4295 | p-pct |  |  | 1156 | 925 | 4% | name | 100 |  | AF[0,0.05] AM[0,0.05] | N[100];A[61];H[65] | ABOVE 2%, BELOW 76% | P -Prokalsitoniini |  | Plasma |  |
| 4296 | p-prokalsitoniini | ng/ml | ng/ml | 158 | 112 | 6% | name+unit+values | 0 | [0.09, 0.12, 0.2, 0.3, 0.6, 1.49, 2.93, 9.62, 25.07] |  | A[66];H[16] |  |  |  | Plasma |  |
| 4297 | p-prokalsitoniini | ug/l | ug/l | 2400 | 1480 | 93% | name+unit+values | 0 | [0.07, 0.1, 0.14, 0.19, 0.27, 0.42, 0.68, 1.38, 4.48] | AF[0,0.05] AM[0,0.05] | N[26];A[1470];H[812] |  |  |  | Plasma |  |
| 4298 | p-tni | ng/l | ng/l | 237473 | 59301 | 70% | name+unit+values | 0 | [4, 5, 7, 10, 15, 24, 45, 114, 706] | AF[,45] AM[,45] MF[,45] MM[,45] | N[76977];A[38699];H[37294] |  | P -Troponiini I |  | Plasma |  |
| 4299 | p-tni | ug/l | ug/l | 26726 | 8120 | 8% | name+unit+values | 0 | [0.01, 0.013, 0.02, 0.024, 0.031, 0.05, 0.077, 0.156, 0.68] | AF[,0.04] AM[,0.04] | N[239];A[13396] |  | P -Troponiini I |  | Plasma |  |
| 4300 | p-tni |  |  | 75603 | 35446 | 22% | name | 100 |  | AF[,25] AM[,0.04] MF[,25] MM[,45] | N[19176];A[2058];H[10] | NEG <1%, ABOVE <1%, BELOW 94% | P -Troponiini I |  | Plasma |  |
| 4301 | p-tnt | ng/l | ng/l | 462943 | 114713 | 85% | name+unit+values | 0.91 | [7, 9, 12, 15, 19, 25, 34, 50, 102] | AF[0,15] AM[0,15] MF[0,15] MM[0,15] | N[27048];A[228280];H[40907] |  | P -Troponiini T |  | Plasma |  |
| 4302 | p-tnt |  |  | 83057 | 50186 | 15% | name | 100 |  | AF[0,15] AM[0,15] MF[0,15] MM[0,15] | N[8716];A[153] | NEG <1%, ABOVE <1%, BELOW 93% | P -Troponiini T |  | Plasma |  |
| 4303 | p-troponiinii | ng/l | ng/l | 10955 | 4699 | 77% | name+unit+values | 0 | [4, 6, 8, 10, 14, 20, 33, 69, 234] | AF[,45] AM[,45] | A[2917] |  |  |  | Plasma |  |
| 4304 | p-troponiinii |  |  | 3236 | 2151 | 23% | name | 99.38 |  | AF[,45] AM[,34] | N[16];H[8] | BELOW 79% |  |  | Plasma |  |
| 4305 | p-troponiinit | ng/l | ng/l | 13376 | 5980 | 90% | name+unit+values | 0 | [8, 10, 13, 16, 21, 26, 35, 51, 95] | AF[0,14] AM[0,14] | N[568];A[8212];H[163] |  |  |  | Plasma |  |
| 4306 | p-troponiinit |  |  | 1544 | 1242 | 10% | name | 100 |  | AF[0,14] AM[0,15] | N[265];A[160] | BELOW 91% |  |  | Plasma |  |
| 4307 | p-tsh | miu/l | miu/l | 32583 | 9284 | 2% | name+unit+values | 0 | [0.71, 1.13, 1.46, 1.75, 2.07, 2.43, 2.87, 3.47, 4.56] | AF[0.3,4.2] AM[0.3,4.2] MM[0.5,3.6] | N[15259];A[5448] |  | P -Tyreotropiini |  | Plasma |  |
| 4308 | p-tsh | mlu/l | miu/l | 4706 | 1285 | 0% | name+unit+values | 0 | [0.58, 1.02, 1.39, 1.7, 2.08, 2.5, 3, 3.67, 4.91] | AF[0.3,4.2] | N[3762];A[944] |  | P -Tyreotropiini |  | Plasma |  |
| 4309 | p-tsh | mu/l | mu/l | 1802992 | 354755 | 95% | name+unit+values | 0.06 | [0.52, 0.92, 1.21, 1.5, 1.8, 2.11, 2.53, 3.11, 4.23] | AF[0.4,4.2] AM[0.4,4.2] MF[0.5,4.3] MM[0.5,5] | N[438341];A[199756];L[53017];LL[24];H[58583];HH[85] |  | P -Tyreotropiini |  | Plasma |  |
| 4310 | p-tsh |  |  | 59520 | 29725 | 3% | name | 100 |  | AF[0.4,4.2] AM[0.5,4.2] MF[0.5,4.2] MM[0.4,5] | N[918];A[18199];L[7341];LL[69];H[6] | ABOVE <1%, BELOW 40% | P -Tyreotropiini |  | Plasma |  |
| 4311 | p-tyreotropiini | miu/l | miu/l | 328 | 189 | 1% | name+unit+values | 0 | [0.62, 0.99, 1.21, 1.46, 1.72, 1.94, 2.33, 2.81, 3.58] | AF[0.3,4.2] AM[0.3,4.2] | N[298];A[30] |  |  |  | Plasma |  |
| 4312 | p-tyreotropiini | mu/l | mu/l | 52250 | 28486 | 98% | name+unit+values | 0 | [0.61, 0.98, 1.27, 1.53, 1.82, 2.16, 2.58, 3.16, 4.3] | AF[0.5,4.4] AM[0.5,4.5] MF[0.5,4] MM[0.5,4] | N[16278];A[5445];L[818];H[1397] |  |  |  | Plasma |  |
| 4313 | p-tyreotropiini |  |  | 940 | 520 | 2% | name+values | 62.98 | [0.069, 0.19, 0.37, 4.4, 4.9, 5.3, 5.9, 6.8, 9.6] | AF[0.4,4.2] AM[0.5,4.2] | A[674];L[99] | BELOW 45% |  |  | Plasma |  |
| 4314 | p-tyreotropiini(ko) | mu/l | mu/l | 236 | 172 | 100% | name+unit+values | 0 | [0.48, 0.92, 1.16, 1.41, 1.59, 1.9, 2.21, 2.67, 3.42] | AF[0.3,4.5] AM[0.3,4.5] | N[208];A[28] |  |  |  | Plasma |  |
| 4315 | p-tyreotropiini(pi) | mu/l | mu/l | 170 | 132 | 100% | name+unit+values | 0 | [0.64, 0.98, 1.21, 1.44, 1.73, 1.96, 2.44, 2.89, 3.64] | AF[0.4,4] AM[0.4,4] | N[143];A[27] |  |  |  | Plasma |  |
| 4316 | poliklinikkatroponiinit |  |  | 392 | 262 | 100% | name | 88.27 |  |  |  | BELOW 88% |  |  |  |  |
| 4317 | pt-acth-r1 |  |  | 741 | 387 | 100% | name | 100 |  |  | N[14] |  | Pt-Adrenokortikotropiini-koe, lyhyt |  | Patient |  |
| 4318 | s-pct | ug/l | ug/l | 4513 | 2740 | 77% | name+unit+values | 0 | [0.06, 0.09, 0.12, 0.17, 0.23, 0.34, 0.54, 1, 3.05] | AF[,0.05] AM[,0.05] MF[,0.05] | N[8];A[3267];H[655] |  | S -Prokalsitoniini |  | Serum |  |
| 4319 | s-pct |  |  | 1382 | 588 | 23% | name+values | 91.53 | [1.4, 2, 10.1, 11.9, 16, 23.7, 28.7, 42.9, 69.5] | AF[,0.05] AM[,0.05] | N[42];A[544] | ABOVE 1%, BELOW 25% | S -Prokalsitoniini |  | Serum |  |
| 4320 | s-tni |  |  | 171 | 164 | 70% | name | 100 |  |  | N[35] | NEG 15%, BELOW 82% | S -Troponiini I |  | Serum |  |
| 4321 | s-tnt | ng/l | ng/l | 164 | 150 | 2% | name+unit+values | 0 | [40, 42, 46, 52, 67, 91, 131, 206, 383] | AF[0,40] AM[0,40] | N[6];H[148] |  | S -Troponiini T |  | Serum |  |
| 4322 | s-tnt |  |  | 8477 | 6963 | 98% | name | 99.46 |  | AF[0,40] AM[0,40] MF[,40] | N[630];H[18] | NEG <1%, BELOW 98% | S -Troponiini T |  | Serum |  |
| 4323 | s-tsh | miu/l | miu/l | 95437 | 51397 | 23% | name+unit+values | 0 | [0.57, 0.91, 1.16, 1.38, 1.62, 1.89, 2.23, 2.71, 3.6] | AF[0.4,4] AM[0.4,4] | N[4431];A[1328];L[6343];H[6670] |  | S -Tyreotropiini |  | Serum |  |
| 4324 | s-tsh | mu/l | mu/l | 305661 | 151981 | 75% | name+unit+values | 0 | [0.61, 0.91, 1.13, 1.39, 1.6, 1.852, 2.2, 2.66, 3.5] | AF[0.4,4] AM[0.5,4] MF[0.4,4.5] MM[0.4,4.5] | N[114633];A[13834];L[15016];LL[36];H[12739];HH[22] |  | S -Tyreotropiini |  | Serum |  |
| 4325 | s-tsh | mlu/l | mu/l | 113 | 87 | 0% | name+unit+values | 0 | [0.33, 0.69, 1, 1.2, 1.4, 1.6, 2, 2.3, 2.9] | AF[0.4,4] AM[0.4,4] | N[51];A[14] |  | S -Tyreotropiini |  | Serum |  |
| 4326 | s-tsh | u/l | u/l | 142 | 86 | 0% | name+unit+values | 0 | [0.46, 0.88, 1.18, 1.48, 1.7, 2, 2.2, 2.58, 3.74] |  | N[57] |  | S -Tyreotropiini |  | Serum |  |
| 4327 | s-tsh |  |  | 5350 | 3571 | 1% | name | 100 |  | AF[0.4,4] AM[0.4,4] | N[122];A[842];L[2164];LL[85] | ABOVE <1%, BELOW 57% | S -Tyreotropiini |  | Serum |  |
| 4328 | s-tyreotropiini | miu/l | miu/l | 403 | 302 | 38% | name+unit+values | 0 | [0.62, 0.97, 1.18, 1.32, 1.59, 1.82, 2.09, 2.5, 3.51] | AF[0.4,4] | N[346] |  |  |  | Serum |  |
| 4329 | s-tyreotropiini | mu/l | mu/l | 643 | 471 | 61% | name+unit+values | 0.31 | [0.7, 0.97, 1.21, 1.46, 1.7, 2, 2.31, 2.98, 4] | AF[0.4,4] AM[0.4,4] | N[552];A[91] |  |  |  | Serum |  |
| 4330 | troponiini | ng/l | ng/l | 2933 | 1961 | 91% | name+unit+values | 0 | [7, 8, 10, 12, 14, 17, 22, 31, 46] | AF[0,15] AM[0,15] | N[1615];H[1318] |  |  |  |  |  |
| 4331 | troponiini |  |  | 273 | 228 | 9% | name | 100 |  | AF[0,15] AM[0,15] | N[266] |  |  |  |  |  |
| 4332 | troponiinit | ng/l | ng/l | 7766 | 3544 | 90% | name+unit+values | 0 | [7, 9, 12, 15, 18, 24, 32, 47, 88] | AF[0,14] AM[0,14] | N[33];A[4700] |  |  |  |  |  |
| 4333 | troponiinit |  |  | 904 | 667 | 10% | name | 100 |  | AF[0,14] AM[0,14] | N[10] | BELOW 80% |  |  |  |  |
| 4334 | ts-tcr-d |  |  | 276 | 223 | 95% | name | 100 |  |  | N[25] |  | Ts-T-solureseptorigeenit |  | Tissue | DNA test |
| 4335 | tyreotropiini | mu/l | mu/l | 852 | 751 | 54% | name+unit+values | 0 | [0.47, 0.84, 1.2, 1.4, 1.6, 1.9, 2.2, 2.7, 3.4] | AF[0.27,4.2] AM[0.27,4.2] | N[751];A[101] |  |  |  |  |  |
| 4336 | tyreotropiini |  |  | 721 | 277 | 46% | name | 100 |  | AF[0.27,4.2] | N[307];A[15] | BELOW 2% |  |  |  |  |
| 4337 | tyreotropiini(tsh) | mu/l | mu/l | 614 | 515 | 91% | name+unit+values | 0 | [0.56, 0.95, 1.2, 1.5, 1.7, 1.9, 2.2, 2.7, 3.6] | AF[0.27,4.2] AM[0.27,4.2] | N[536];A[78] |  |  |  |  |  |
| 4338 | us-tsh | mu/l | mu/l | 417 | 417 | 84% | name+unit+values | 0.72 | [3.6, 4.7, 5.5, 6.3, 7.09, 7.9, 9.5, 12, 17] |  | N[66] |  | uS-Tyreotropiini |  | Umbilical (blood) serum |  |

