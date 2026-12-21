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
Here is group 202 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8899 | -adenag |  |  | 1990 | 1678 | 100% | name | 100 |  |  | N[66] | POS 1%, NEG 93% | -Adenovirus, antigeeni |  |  |  |
| 8900 | -infaag |  |  | 12118 | 10799 | 100% | name | 100 |  |  | N[58];A[219] | POS 16%, NEG 82% | -Influenssa A -virus, antigeeni |  |  |  |
| 8901 | -infabag |  |  | 16150 | 14119 | 100% | name | 100 |  |  | N[200];A[14] | POS <1%, NEG 3% | -Influenssa A ja B -virus, antigeeni |  |  |  |
| 8902 | -infbag |  |  | 12106 | 10792 | 100% | name | 100 |  |  | N[64];A[14] | POS 5%, NEG 93% | -Influenssa B -virus, antigeeni |  |  |  |
| 8903 | -pin1ag |  |  | 1185 | 1031 | 100% | name | 100 |  |  |  | NEG 92% | -Parainfluenssa 1 -virus, antigeeni |  |  |  |
| 8904 | -pin2ag |  |  | 1186 | 1033 | 100% | name | 100 |  |  |  | NEG 92% | -Parainfluenssa 2 -virus, antigeeni |  |  |  |
| 8905 | -pin3ag |  |  | 1186 | 1032 | 100% | name | 100 |  |  | A[6] | POS <1%, NEG 92% | -Parainfluenssa 3 -virus, antigeeni |  |  |  |
| 8906 | -rsvag |  |  | 2706 | 2373 | 100% | name | 100 |  |  | N[56];A[10] | POS 2%, NEG 93% | -RS virus, antigeeni |  |  |  |
| 8907 | -vzvag |  |  | 1423 | 947 | 100% | name | 100 |  |  | N[11];A[50] | POS 8%, NEG 84% | -Vesirokkovirus, antigeeni |  |  |  |
| 8908 | adenovirus,antigeeni |  |  | 265 | 229 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  |
| 8909 | b-imp,karbapenemaasigeeni |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  |
| 8910 | b-kpc,karbapenemaasigeeni |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  |
| 8911 | b-ndm,karbapenemaasigeeni |  |  | 370 | 310 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 8912 | b-oxa-48,karbapenemaasigeeni |  |  | 370 | 311 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 8913 | b-vim,karbapenemaasigeeni |  |  | 370 | 311 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |
| 8914 | f-adenag |  |  | 894 | 643 | 100% | name | 100 |  |  | N[161];A[9] | POS 2%, NEG 85% | F -Adenovirus, antigeeni |  | Feces |  |
| 8915 | f-rotaag |  |  | 915 | 669 | 100% | name | 100 |  |  | N[170];A[11] | POS 3%, NEG 83% | F -Rotavirus, antigeeni |  | Feces |  |
| 8916 | f-virag |  |  | 517 | 322 | 100% | name | 100 |  |  | N[144] |  |  | -Virus, antigeeni | Feces |  |
| 8917 | humaanimetapneumovirus,antigeeni |  |  | 262 | 225 | 100% | name | 100 |  |  |  | NEG 94% |  |  |  |  |
| 8918 | humaanimetapneumovirus,nukle |  |  | 139 | 127 | 100% | name | 100 |  |  |  | NEG 87% |  |  |  |  |
| 8919 | humanimmunodeficiencyvirus,antigeenijavasta- |  |  | 193 | 135 | 100% | name | 100 |  |  | N[29] | NEG 76% |  |  |  |  |
| 8920 | humanimmunodeficiencyvirus,antigeenijavasta-aineet,yhd |  |  | 263 | 228 | 100% | name | 100 |  |  | N[61] | NEG 100% |  |  |  |  |
| 8921 | humanmetapneumovirus,ag |  |  | 121 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 8922 | influenssaavirus,antigeeni |  |  | 292 | 254 | 100% | name | 100 |  |  | N[30];A[6] | POS 3%, NEG 92% |  |  |  |  |
| 8923 | influenssabvirus,antigeeni |  |  | 282 | 244 | 100% | name | 100 |  |  | N[20] | NEG 95% |  |  |  |  |
| 8924 | karsinoembryonaalinenantigeeni | ug/l | ug/l | 730 | 385 | 70% | name+unit+values | 0 | [2, 2.3, 2.6, 3, 3.4, 4.2, 5.4, 8.7, 34.7] |  | N[7];A[258] |  |  |  |  |  |
| 8925 | karsinoembryonaalinenantigeeni |  |  | 312 | 196 | 30% | name | 100 |  |  | N[28] | BELOW 86% |  |  |  |  |
| 8926 | koronavirus,antigeenioc43(eicovid) |  |  | 121 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 8927 | koronavirusoc43,antigeeni |  |  | 261 | 225 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  |
| 8928 | p-cea | ug/l | ug/l | 57328 | 13972 | 84% | name+unit+values | 2.65 | [1.6, 2, 2.4, 2.8, 3.4, 4.2, 5.7, 9.3, 30.7] | AF[0,4.7] AM[0,4.7] | N[5605];A[18357];H[2288] |  | P -Karsinoembryonaalinen antigeeni |  | Plasma |  |
| 8929 | p-cea |  |  | 10954 | 4044 | 16% | name | 100 |  | AF[0,4.7] AM[0,4.7] | N[1403] | BELOW 97% | P -Karsinoembryonaalinen antigeeni |  | Plasma |  |
| 8930 | p-he4 | pmol/l | pmol/l | 2658 | 1988 | 100% | name+unit+values | 0.11 | [39, 43, 47, 51, 56, 63, 73, 93, 146] | AF[0,90] | N[184];A[201];H[94] |  | P -Epididymaalinen antigeeni 4 (HE4) |  | Plasma |  |
| 8931 | parainfluenssavirus1,antigeeni |  |  | 262 | 225 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  |
| 8932 | parainfluenssavirus2,antigeeni |  |  | 261 | 225 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  |
| 8933 | parainfluenssavirus3,antigeeni |  |  | 261 | 225 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  |
| 8934 | pf-cea | ug/l | ug/l | 816 | 682 | 52% | name+unit+values | 4.66 | [0.7, 1.1, 1.3, 1.5, 2, 2.5, 4.5, 25, 280] |  | N[43] |  | Pf-Karsinoembryonaalinen antigeeni |  | Pleural fluid |  |
| 8935 | pf-cea |  |  | 749 | 594 | 48% | name | 97.06 |  |  | N[43] | BELOW 88% | Pf-Karsinoembryonaalinen antigeeni |  | Pleural fluid |  |
| 8936 | ps-adenag |  |  | 2111 | 1943 | 100% | name | 100 |  |  |  | POS 1%, NEG 99% | Ps-Adenovirus, antigeeni (NPS-näyte) |  | Pharyngeal secretion |  |
| 8937 | ps-infaag |  |  | 11884 | 9057 | 100% | name | 100 |  |  | N[1067];A[255] | POS 6%, NEG 89% |  | -Influenssa A -virus, antigeeni | Pharyngeal secretion |  |
| 8938 | ps-infbag |  |  | 11880 | 9055 | 100% | name | 100 |  |  | N[1080];A[115] | POS 3%, NEG 93% |  | -Influenssa B -virus, antigeeni | Pharyngeal secretion |  |
| 8939 | ps-rsvag |  |  | 270 | 186 | 100% | name | 100 |  |  | N[13] | POS 14%, NEG 83% |  | -RS virus, antigeeni | Pharyngeal secretion |  |
| 8940 | pt-iho-r1 | mm | mm | 115 | 38 | 40% | name+unit | 0 |  |  |  |  | Pt-Ihokoe 1, suppea, 1-5 antigeenia |  | Patient |  |
| 8941 | pt-iho-r1 |  |  | 173 | 164 | 60% | name | 100 |  |  | N[92] |  | Pt-Ihokoe 1, suppea, 1-5 antigeenia |  | Patient |  |
| 8942 | pt-iho-r3 |  |  | 1245 | 1145 | 100% | name | 100 |  |  | N[245] |  | Pt-Ihokoe 3, laaja, 6-20 antigeenia |  | Patient |  |
| 8943 | s-cea | ug/l | ug/l | 95573 | 24900 | 79% | name+unit+values | 0 | [1.1, 1.4, 1.7, 2, 2.4, 3, 4, 6.2, 16.7] | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[24265];A[18305];H[8101];HH[21] |  | S -Karsinoembryonaalinen antigeeni |  | Serum |  |
| 8944 | s-cea |  |  | 25748 | 9456 | 21% | name | 100 |  | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[13499];A[200] | ABOVE <1%, BELOW 96% | S -Karsinoembryonaalinen antigeeni |  | Serum |  |
| 8945 | s-dengag |  |  | 246 | 232 | 100% | name | 100 |  |  | N[22] | NEG 92% | S -Denguevirus, antigeeni |  | Serum |  |
| 8946 | s-he4 | pmol/l | pmol/l | 11330 | 8065 | 96% | name+unit+values | 0 | [32, 37, 42, 47, 53, 61, 73, 98, 180] | AF[,90] | N[1349];A[1193];H[586] |  | S -Epididymaalinen antigeeni 4 (HE4) |  | Serum |  |
| 8947 | s-he4 |  |  | 430 | 387 | 4% | name+values | 44.42 | [29, 32, 35, 40, 43, 46, 51, 61, 81] | AF[0,70] | N[6];A[21] | ABOVE 11%, BELOW 8% | S -Epididymaalinen antigeeni 4 (HE4) |  | Serum |  |
| 8948 | s-he4,ihmisenepididymaalinenantigeeni4 | pmol/l | pmol/l | 265 | 165 | 100% | name+unit+values | 0 | [42, 48, 55, 61, 71, 81, 104, 133, 291] |  | A[100] |  |  |  | Serum |  |
| 8949 | s-hivag |  |  | 188 | 183 | 100% | name+values | 12.23 | [0.174, 0.182, 0.188, 0.193, 0.197, 0.201, 0.207, 0.21, 0.221] |  |  |  | S -HI-virus, antigeeni |  | Serum |  |
| 8950 | s-humanimmunodeficiencyvirus,antigeenijavast |  |  | 1823 | 1396 | 100% | name | 100 |  |  |  | NEG 87% |  |  | Serum |  |
| 8951 | s-ihmisenepididymaalinenantigeeni4 | pmol/l | pmol/l | 340 | 220 | 100% | name+unit+values | 0 | [41, 46, 50, 54, 58, 66, 83, 116, 205] |  | N[146];A[65];H[21] |  |  |  | Serum |  |
| 8952 | s-karsinoembryonaalinenantigeeni | ug/l | ug/l | 1634 | 647 | 72% | name+unit+values | 0 | [1.2, 1.4, 1.7, 2, 2.4, 2.9, 3.7, 6.3, 15.9] | AF[0,5] AM[0,5] | N[88];A[377];H[12] |  |  |  | Serum |  |
| 8953 | s-karsinoembryonaalinenantigeeni |  |  | 624 | 335 | 28% | name | 100 |  | AF[0,5] AM[0,5] | N[16] | BELOW 18% |  |  | Serum |  |
| 8954 | s-pcnaab |  |  | 305 | 292 | 78% | name | 97.38 |  | AF[0,7] AM[,7] | N[48] | BELOW 97% | S -Jakautuvien solujen tuma-antigeeni, |  | Serum |  |
| 8955 | s-scc-ag | ug/l | ug/l | 1002 | 514 | 67% | name+unit+values | 0 | [0.9, 1, 1.2, 1.4, 1.6, 2, 2.5, 3.6, 6.4] |  | N[242];A[239];H[36] |  | S -Squamous cell carsinoma, antigeeni |  | Serum | Antigen |
| 8956 | s-scc-ag |  |  | 497 | 350 | 33% | name | 95.98 |  |  | N[51];A[14] | BELOW 90% | S -Squamous cell carsinoma, antigeeni |  | Serum | Antigen |
| 8957 | somaattistenmutaatioidenngs-tuumoripaneeli(32geeniä) |  |  | 146 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 8958 | u-legiag |  |  | 311 | 292 | 100% | name | 100 |  |  |  | NEG 10% | U -Legionella, antigeeni |  | Urine |  |
| 8959 | u-legionella,antigeeni |  |  | 143 | 105 | 100% | name | 100 |  |  |  | NEG 70% |  |  | Urine |  |
| 8960 | u-leloag |  |  | 354 | 337 | 100% | name | 100 |  |  |  | NEG 98% | U -Legionella longbeachae, antigeeni |  | Urine |  |
| 8961 | u-lepnag |  |  | 4403 | 3877 | 100% | name | 100 |  |  | N[754];A[21] | POS <1%, NEG 91% | U -Legionella pneumophila, antigeeni |  | Urine |  |

