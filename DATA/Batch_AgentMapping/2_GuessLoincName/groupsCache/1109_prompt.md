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
Here is group 1109 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4894 | as-leuk | e6/l | e6/l | 3089 | 1580 | 94% | name+unit+values | 0 | [60, 102, 148, 200, 288, 394, 582, 986, 2312] |  | N[799];A[175];HH[9] |  | As-Leukosyytit |  | Ascitic fluid |  |
| 4895 | as-leuk |  |  | 200 | 133 | 6% | name | 61 |  | AF[,1000] AM[,1000] |  |  | As-Leukosyytit |  | Ascitic fluid |  |
| 4896 | as-leukosyytit,liuskatumaiset | % | % | 111 | 41 | 82% | name+unit | 0 |  |  |  |  |  |  | Ascitic fluid |  |
| 4897 | as-leukosyytit,yksitumaiset | % | % | 111 | 41 | 82% | name+unit | 0 |  |  |  |  |  |  | Ascitic fluid |  |
| 4898 | b-diffi | % | % | 162 | 39 | 0% | name+unit | 0.62 |  | AF[18,52] | N[68];H[8] |  | B -Leukosyytit, erittelylaskenta |  | Blood |  |
| 4899 | b-diffi | e9/l | e9/l | 147 | 31 | 0% | name+unit | 0 |  |  | H[14] |  | B -Leukosyytit, erittelylaskenta |  | Blood |  |
| 4900 | b-diffi |  |  | 1074788 | 158295 | 100% | name | 100 |  | AF[0.01,0.06] AM[0.01,0.06] | N[258750];A[62];L[23] |  | B -Leukosyytit, erittelylaskenta |  | Blood |  |
| 4901 | b-diffi,erittelylaskenta,klooni |  |  | 160 | 38 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 4902 | b-diffi-o |  |  | 169 | 142 | 100% | name | 100 |  |  |  |  |  |  | Blood | Qualitative test (also semi-quantitative) |
| 4903 | b-lcd34 | e6/l | e6/l | 264 | 88 | 32% | name+unit+values | 0 | [3, 7, 11, 14, 18, 24, 31, 43, 64] |  |  |  | B -Leukosyytit, CD34 alaluokka |  | Blood |  |
| 4904 | b-lcd34 | e9/l | e9/l | 494 | 309 | 60% | name+unit+values | 0 | [0.006, 0.013, 0.02, 0.029, 0.036, 0.049, 0.07, 0.095, 0.131] |  | N[180] |  | B -Leukosyytit, CD34 alaluokka |  | Blood |  |
| 4905 | b-leukosyytit,erittelylaskenta,koneellinen |  |  | 257 | 189 | 100% | name | 100 |  |  | N[180] |  |  |  | Blood |  |
| 4906 | b-leukosyytit,erittelylaskentamikroskoopilla |  |  | 423 | 144 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 4907 | b-leukosyytit,erittelylaskentamikroskoopilla,verestä |  |  | 200 | 65 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 4908 | b-ly-s |  |  | 169 | 100 | 100% | name | 100 |  |  | N[44] |  | B -Lymfosyytit, stimulaatiokoe |  | Blood | Stimulation, stimulated |
| 4909 | b-lymfosyytit,b-cd19-solut | e6/l | e6/l | 235 | 171 | 60% | name+unit+values | 0 | [16, 29, 47, 71, 97, 156, 221, 286, 441] |  | N[41];A[83];L[17] |  |  |  | Blood |  |
| 4910 | b-lymfosyytit,b-cd19-solut |  |  | 155 | 83 | 40% | name | 100 |  |  | A[105];L[37] | BELOW 92% |  |  | Blood |  |
| 4911 | b-lymfosyytit,lukumäärä | e9/l | e9/l | 158 | 74 | 77% | name+unit+values | 0 | [0.7, 1, 1.2, 1.5, 1.9, 3, 4.2, 5.2, 7.6] |  | L[48];H[57] |  |  |  | Blood |  |
| 4912 | b-lymfosyytit,lukumäärä,mikroskoopissa |  |  | 147 | 61 | 100% | name+values | 0 | [0.8, 1, 1.5, 2.1, 3.8, 4.4, 5, 6.7, 8.4] |  | A[116] |  |  |  | Blood |  |
| 4913 | b-lymfosyytit,t-cd3-solut | e6/l | e6/l | 377 | 209 | 97% | name+unit+values | 0 | [460, 624, 841, 1030, 1196, 1366, 1607, 1778, 2352] |  | N[65];A[84];L[34] |  |  |  | Blood |  |
| 4914 | b-lymfosyytit,t-cd4-solut | e6/l | e6/l | 444 | 250 | 97% | name+unit+values | 0 | [195, 291, 376, 491, 611, 717, 839, 1071, 1354] |  | N[61];A[126];L[65] |  |  |  | Blood |  |
| 4915 | b-lymfosyytit,t-cd8-solut | e6/l | e6/l | 377 | 209 | 97% | name+unit+values | 0 | [169, 252, 307, 384, 475, 575, 664, 805, 1039] |  | N[87];A[71];L[7];H[6] |  |  |  | Blood |  |
| 4916 | b-lymfosyyttienerittely |  |  | 187 | 106 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 4917 | cb-leuk-o |  |  | 398 | 257 | 85% | name+values | 0 | [5, 5, 6, 6, 7, 8, 8, 10, 10] |  |  |  |  | Leukosyytit (kval) | Capillary blood | Qualitative test (also semi-quantitative) |
| 4918 | cb-leukosyytit(kval) |  |  | 209 | 161 | 100% | name+values | 0 | [4.8, 5, 5.9, 6.2, 6.8, 7.1, 7.7, 9, 10.5] |  |  |  |  |  | Capillary blood |  |
| 4919 | di-leuk | e6/l | e6/l | 534 | 62 | 75% | name+unit+values | 0.56 | [5, 9, 17, 33, 70, 135, 342, 747, 3298] |  | A[128] |  | Di-Leukosyytit |  | Dialysis fluid |  |
| 4920 | di-leuk |  |  | 182 | 29 | 25% | name | 7.69 |  |  |  |  | Di-Leukosyytit |  | Dialysis fluid |  |
| 4921 | fb-leukosyytit | e9/l | e9/l | 82339 | 24920 | 100% | name+unit+values | 0 | [4.5, 5.2, 5.7, 6.2, 6.7, 7.2, 7.9, 8.8, 10.3] | AF[3.4,8.2] AM[3.4,8.2] MF[4.5,13] | N[54782];A[4379];L[979];H[16744];HH[21] |  |  |  | Fasting blood; Foreign body / implant |  |
| 4922 | fb-leukosyytit |  |  | 109 | 103 | 0% | name | 86.24 |  | AF[3.4,8.2] AM[3.4,8.2] | N[61];A[10] |  |  |  | Fasting blood; Foreign body / implant |  |
| 4923 | fb-leukosyytit/ima | e9/l | e9/l | 104 | 92 | 100% | name+unit+values | 0 | [4.2, 4.6, 4.9, 5.4, 5.8, 6.2, 6.7, 7.7, 8.4] | AF[3.4,8.2] | N[84];A[20] |  |  |  | Fasting blood; Foreign body / implant |  |
| 4924 | l-lymfosyytit(l-ly) | % | % | 443 | 369 | 100% | name+unit+values | 0.23 | [19, 24, 27, 30, 32, 34, 38, 40, 45] | AF[20,45] | N[364];L[41] |  |  |  | Leukocyte |  |
| 4925 | l-monosyytit(l-mono) | % | % | 443 | 369 | 100% | name+unit+values | 0.23 | [6, 7, 7, 8, 9, 9, 10, 11, 12] | AF[2,12] | N[411] |  |  |  | Leukocyte |  |
| 4926 | l-neutrofiilit,liuskatumaiset | % | % | 5173 | 1725 | 98% | name+unit+values | 0 | [19, 36, 45, 52, 59, 65, 71, 77, 84] | AF[41,81] AM[41,81] | N[2887];A[1937];L[45];H[27] |  |  |  | Leukocyte |  |
| 4927 | l-neutrofiilit,liuskatumaiset |  |  | 113 | 81 | 2% | name | 44.25 |  | AF[41,81] AM[41,81] | N[43];A[29] |  |  |  | Leukocyte |  |
| 4928 | leukosyytit,erittelylaskenta |  |  | 255 | 207 | 100% | name | 100 |  |  | N[221] |  |  |  |  |  |
| 4929 | leukosyytit,erittelylaskenta,nivelneste |  |  | 109 | 83 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 4930 | leukosyytit,erittelylaskenta,verestä |  |  | 374 | 192 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 4931 | leukosyytit,erittelylaskentamanuaalisesti |  |  | 133 | 52 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 4932 | leukosyytit,pikatesti,veri | e9/l | e9/l | 148 | 134 | 72% | name+unit+values | 0 | [5.2, 5.9, 6.4, 7, 7.6, 8.9, 9.6, 10.6, 13.6] |  | A[18];H[46] |  |  |  |  |  |
| 4933 | leukosyytit,vieritesti | e9/l | e9/l | 381 | 219 | 80% | name+unit+values | 0 | [4.5, 5.3, 6, 6.6, 7.4, 8, 8.5, 9.6, 10.9] | AF[3.4,8.2] | N[242];L[8];H[131] |  |  |  |  |  |
| 4934 | leukosyytit,virtsa | e6/l | e6/l | 8314 | 2994 | 98% | name+unit+values | 0 | [0.6, 1.2, 1.9, 3.1, 5.5, 11.5, 28.4, 96.8, 589.4] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[13];A[3432] |  |  |  |  |  |
| 4935 | leukosyytit,virtsa |  |  | 155 | 131 | 2% | name | 100 |  | AF[0,10] |  |  |  |  |  |  |
| 4936 | leukosyytitpikatesti |  |  | 114 | 82 | 100% | name+values | 0 | [4.84, 5.4, 6.1, 6.5, 7.3, 8.71, 9.5, 10.9, 13.1] |  |  |  |  |  |  |  |
| 4937 | leukosyytti,pikatesti,veri | e9/l | e9/l | 162 | 146 | 100% | name+unit+values | 0 | [4.6, 5.9, 6.6, 7.2, 8.1, 8.7, 9.7, 10.6, 13.4] |  | A[82] |  |  |  |  |  |
| 4938 | leukosyyttienerittelylaskenta(diffi) |  |  | 279 | 222 | 100% | name | 100 |  |  | N[279] |  |  |  |  |  |
| 4939 | leukosyyttivasta-aineet,elinsiirtoaodottava |  |  | 117 | 45 | 100% | name | 100 |  |  | N[44] |  |  |  |  |  |
| 4940 | li-hemafc |  |  | 296 | 228 | 83% | name | 100 |  |  |  |  | Li-Leukosyyttien pintamarkkerit, likvor |  | Cerebrospinal fluid |  |
| 4941 | li-leukosyytit | e6/l | e6/l | 196 | 190 | 75% | name+unit+values | 0 | [0, 1, 1, 2, 3, 4, 5, 10, 79] |  | A[54] |  |  |  | Cerebrospinal fluid |  |
| 4942 | li-leukosyytit,erittelylaskenta |  |  | 164 | 147 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |
| 4943 | li-leukosyytit,liuskatumaiset |  |  | 283 | 237 | 85% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |
| 4944 | li-leukosyytit,yksitumaiset |  |  | 283 | 237 | 85% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |
| 4945 | ly-lymfosyytit,t-cd4/cd8-suhde |  |  | 390 | 211 | 100% | name+values | 74.36 | [0.5, 0.7, 1, 1.1, 1.2, 1.5, 1.7, 2.3, 2.8] |  | N[78];A[83];L[13];H[9] |  |  |  | Lymphocyte |  |
| 4946 | lymfosyytit,erittely |  |  | 202 | 85 | 100% | name | 100 |  |  | N[17] |  |  |  |  |  |
| 4947 | pf-leuk | e6/l | e6/l | 7574 | 5228 | 95% | name+unit+values | 0 | [133, 243, 386, 563, 800, 1160, 1695, 2601, 4999] | AF[,1000] AM[0,1000] | N[1941];A[1003];L[62];H[92];HH[11] |  | Pf-Leukosyytit |  | Pleural fluid |  |
| 4948 | pf-leuk |  |  | 362 | 314 | 5% | name+values | 70.44 | [113, 192, 320, 390, 595, 762, 960, 1379, 2490] | AF[,1000] AM[,1000] | N[20];A[13] | BELOW 11% | Pf-Leukosyytit |  | Pleural fluid |  |
| 4949 | pf-leukosyytit,liuskatumaiset | % | % | 163 | 130 | 84% | name+unit+values | 0 | [3, 5, 7, 12, 18, 26, 38, 63, 82] |  | A[30];H[75] |  |  |  | Pleural fluid |  |
| 4950 | pf-leukosyytit,yksitumaiset | % | % | 163 | 130 | 85% | name+unit+values | 0 | [18, 37, 62, 74, 82, 88, 93, 95, 97] |  | A[30];L[75] |  |  |  | Pleural fluid |  |
| 4951 | s-leuabco |  |  | 126 | 94 | 100% | name | 100 |  |  |  |  | S-Leukosyyttivasta-aineet, sytotoksiset, seulonta |  | Serum |  |
| 4952 | s-leuabpr | form | form | 378 | 96 | 4% | name+unit | 100 |  |  |  |  | S- Leukosyyttivasta-aineet, paneelireaktiiviset, IgG |  | Serum |  |
| 4953 | s-leuabpr |  |  | 9130 | 2095 | 96% | name | 100 |  |  | N[2635] |  | S- Leukosyyttivasta-aineet, paneelireaktiiviset, IgG |  | Serum |  |
| 4954 | s-leukosyyttivasta-aineet,elinsiirtoaodottava |  |  | 344 | 90 | 100% | name | 100 |  |  | N[91] |  |  |  | Serum |  |
| 4955 | s-leukosyyttivasta-aineet,paneelireaktiiviset,igg |  |  | 140 | 42 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |
| 4956 | s-leuxcdc |  |  | 412 | 269 | 99% | name | 100 |  |  | N[129] |  | S -Leukosyyttien sopivuuskoe, sytotoksiset vasta-aineet |  | Serum |  |
| 4957 | se-diffi |  |  | 217 | 86 | 100% | name | 100 |  |  |  |  |  | Solut, erittelylaskenta; Leukosyytit, erittelylaskenta | Secretion |  |
| 4958 | sy-diffi | % | % | 161 | 132 | 1% | name+unit | 100 |  |  |  |  | Sy-Leukosyytit, erittelylaskenta |  | Synovial fluid |  |
| 4959 | sy-diffi |  |  | 14003 | 8892 | 99% | name | 99.72 |  |  | N[2828] |  | Sy-Leukosyytit, erittelylaskenta |  | Synovial fluid |  |
| 4960 | sy-leukosyytit | e6/l | e6/l | 275 | 233 | 94% | name+unit+values | 0.36 | [130, 228, 360, 623, 1872, 3384, 9000, 13000, 33100] |  |  |  |  |  | Synovial fluid |  |
| 4961 | sy-leukosyytit,erittelylaskenta |  |  | 406 | 335 | 100% | name | 100 |  |  | N[12] |  |  |  | Synovial fluid |  |
| 4962 | sy-leukosyytit,erittelylaskenta,nivelneste |  |  | 117 | 83 | 100% | name | 100 |  |  |  |  |  |  | Synovial fluid |  |
| 4963 | sy-leukosyytit,liuskatumaiset | % | % | 270 | 225 | 76% | name+unit+values | 0 | [11, 28, 46, 67, 77, 84, 88, 91, 94] |  | N[17];A[73];H[71] |  |  |  | Synovial fluid |  |
| 4964 | sy-leukosyytit,yksitumaiset | % | % | 270 | 225 | 76% | name+unit+values | 0 | [6, 9, 12, 16, 23, 33, 53, 72, 89] |  | N[17];A[73];L[71] |  |  |  | Synovial fluid |  |
| 4965 | u-solut,partikkelienperuslaskenta=u-sakka |  |  | 128 | 90 | 100% | name | 100 |  |  | N[25] |  |  |  | Urine |  |

