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
Here is group 136 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5869 | -cyp2c19 |  |  | 3138 | 3025 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  |
| 5870 | -cyp2d6 |  |  | 3122 | 3017 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  |
| 5871 | -slco1b1 |  |  | 3129 | 3024 | 100% | name+values | 70.5 | [11, 11, 11, 11, 114, 137, 515, 1420, 1520] |  | N[1450] |  |  |  |  |  |
| 5872 | b-bil-vt |  |  | 652 | 39 | 93% | name | 100 |  |  |  |  | B -Bilirubiini, vieritutkimus |  | Blood |  |
| 5873 | b-cyp2c19 |  |  | 860 | 815 | 100% | name | 100 |  |  | N[256] |  | B -Sytokromi P450 2C19, CYP2C19-geenin alleelit *2 ja *17, DNA-tutkimus verestä |  | Blood |  |
| 5874 | b-cyp2d6 |  |  | 967 | 918 | 100% | name | 100 |  |  | N[281] |  | B -Sytokromi P450 2D6, CYP2D6-geenin variaatiot, DNA-tutkimus verestä |  | Blood |  |
| 5875 | b-eosinofiilit,b-diffiosatutkimus | e9/l | e9/l | 971 | 566 | 96% | name+unit+values | 0 | [0.05, 0.09, 0.12, 0.15, 0.18, 0.21, 0.25, 0.31, 0.41] | AF[0.01,0.4] AM[0.01,0.4] | N[397];A[101] |  |  |  | Blood |  |
| 5876 | b-erybla(19978b-erybla),osatutkimus | e9/l | e9/l | 802 | 594 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Blood |  |
| 5877 | b-erytrosyytit,poc-tutkimus | e12/l | e12/l | 584 | 151 | 100% | name+unit+values | 0 | [3.84, 4.12, 4.3, 4.45, 4.55, 4.63, 4.72, 4.84, 5.08] | AF[3.9,5.2] AM[4.3,5.7] | N[453];L[114];H[17] |  |  |  | Blood |  |
| 5878 | b-fidd-vt | mg/l | mg/l | 2438 | 2239 | 73% | name+unit+values | 0.12 | [0.13, 0.16, 0.2, 0.23, 0.28, 0.33, 0.4, 0.53, 0.89] | AF[,0.5] AM[,0.5] | N[1862];A[16];H[539] |  | B -Fibriinin D-dimeerit, vieritutkimus |  | Blood |  |
| 5879 | b-fidd-vt |  |  | 922 | 852 | 27% | name+values | 63.99 | [0.18, 0.25, 0.31, 0.37, 0.45, 0.58, 0.77, 1.08, 1.82] | AF[,0.5] AM[,0.5] | N[407];A[66];H[34] | ABOVE 5%, BELOW 57% | B -Fibriinin D-dimeerit, vieritutkimus |  | Blood |  |
| 5880 | b-fii-d |  |  | 8081 | 7264 | 98% | name | 100 |  |  | N[1797] | NEG <1% | B -Protrombiinigeeni, DNA-tutkimus |  | Blood | DNA test |
| 5881 | b-fv-d |  |  | 8543 | 7685 | 98% | name | 100 |  |  | N[1925];A[13] | NEG <1% | B -Hyytymistekijä V geeni, DNA-tutkimus |  | Blood | DNA test |
| 5882 | b-hemok-d |  |  | 684 | 658 | 91% | name | 100 |  |  | N[31] | POS 7%, NEG 10% | B -Hemokromatoosi, DNA-tutkimus |  | Blood | DNA test |
| 5883 | b-jak2-d |  |  | 5978 | 5608 | 98% | name | 100 |  |  | N[809];A[7] | POS 2%, NEG 12% | B -JAK2-geenin mutaatio, DNA-tutkimus |  | Blood | DNA test |
| 5884 | b-k-vt | mmol/l | mmol/l | 26997 | 4008 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4.1, 4.2, 4.3, 4.5, 4.8] | AF[3.3,4.9] AM[3.3,4.9] MF[3.3,4.9] MM[3.3,4.9] | N[24050];H[2165] |  | B -Kalium, vieritutkimus |  | Blood |  |
| 5885 | b-krea-vt | umol/l | umol/l | 1513 | 1091 | 90% | name+unit+values | 0 | [56, 63, 69, 75, 82, 89, 100, 119, 162] |  | N[912];L[108];H[493] |  | B -Kreatiniini, vieritutkimus |  | Blood |  |
| 5886 | b-lakt-d |  |  | 29057 | 27273 | 100% | name | 100 |  |  | N[5072];A[106] |  | B -Laktoosi-intoleranssi, DNA-tutkimus |  | Blood | DNA test |
| 5887 | b-laktoosi-intoleranssi,dna-tutkimus |  |  | 646 | 565 | 100% | name | 100 |  |  | N[53] |  |  |  | Blood |  |
| 5888 | b-ldlre-d |  |  | 1183 | 1141 | 100% | name | 100 |  |  | N[209];A[27] | POS 2%, NEG 47% | B -LDL-reseptorigeenin mutaatio, DNA-tutkimus |  | Blood | DNA test |
| 5889 | b-leuk-vt | e9/l | e9/l | 5662 | 3607 | 97% | name+unit+values | 0 | [4.9, 5.7, 6.4, 6.9, 7.6, 8.3, 9.1, 10.3, 12.1] | AF[3.4,8.2] AM[3.4,8.2] | N[1425];A[641];L[38];H[807] |  | B -Leukosyytit, vieritutkimus |  | Blood |  |
| 5890 | b-leukosyytit,poc-tutkimus | e9/l | e9/l | 583 | 151 | 100% | name+unit+values | 0 | [4.7, 5.4, 6.1, 6.6, 7.1, 7.7, 8.2, 8.8, 10.2] | AF[3.4,8.2] AM[3.4,8.2] | N[405] |  |  |  | Blood |  |
| 5891 | b-na-vt | mmol/l | mmol/l | 27007 | 4011 | 100% | name+unit+values | 0 | [131, 135, 136, 137, 139, 139, 141, 142, 144] | AF[137,145] AM[137,145] MM[137,145] | N[16728];L[8760] |  | B -Natrium, vieritutkimus |  | Blood |  |
| 5892 | b-neutrofiili,erillistutkimuksena | e9/l | e9/l | 38236 | 5922 | 100% | name+unit+values | 0 | [1.17, 1.78, 2.31, 2.81, 3.36, 4.01, 4.82, 6, 8.33] | AF[1.5,6.7] AM[1.5,6.7] | N[26230];A[11741] |  |  |  | Blood |  |
| 5893 | b-neutrofiilit,b-diffiosatutkimus | e9/l | e9/l | 1017 | 600 | 100% | name+unit+values | 0 | [1.9, 2.5, 2.9, 3.4, 3.7, 4.2, 4.8, 5.5, 6.7] | AF[1.6,6.3] AM[1.6,6.3] | N[406];A[176] |  |  |  | Blood |  |
| 5894 | b-neutrofiilit,erillistutkimuksena | e9/l | e9/l | 1651 | 589 | 95% | name+unit+values | 0 | [2.08, 2.62, 3.1, 3.44, 3.76, 4.26, 4.86, 5.56, 7.25] | AF[1.5,6.7] AM[1.5,6.7] | N[728];A[256] |  |  |  | Blood |  |
| 5895 | b-neutrofiiliterillistutkimuksena | e9/l | e9/l | 564 | 153 | 53% | name+unit+values | 0 | [1.83, 2.43, 2.88, 3.3, 3.64, 4.11, 4.71, 5.55, 7.08] |  | N[269];A[108] |  |  |  | Blood |  |
| 5896 | b-neutrofiiliterillistutkimuksena |  |  | 508 | 288 | 47% | name+values | 0.79 | [1.86, 2.49, 2.95, 3.33, 3.76, 4.26, 4.82, 5.59, 6.72] | AF[1.5,6.7] | N[425];A[83] |  |  |  | Blood |  |
| 5897 | b-pvk+t,osatutkimusb-morfonosatutkimukselle |  |  | 7455 | 6469 | 100% | name | 100 |  |  | A[129] |  |  |  | Blood |  |
| 5898 | b-slco1b1 |  |  | 1016 | 966 | 100% | name | 100 |  |  | N[268] |  | B -SLCO1B1-geenin c.521T>C variaatio, DNA-tutkimus |  | Blood |  |
| 5899 | b-tnt-vt |  |  | 6104 | 4888 | 96% | name+values | 97.84 | [41, 47, 51, 53, 60, 71, 86, 116, 172] |  | N[2282];A[36] | NEG <1%, BELOW 45% | B -Troponiini T, vieritutkimus |  | Blood |  |
| 5900 | b-trombosyytit,poc-tutkimus | e9/l | e9/l | 585 | 151 | 100% | name+unit+values | 0 | [162, 200, 223, 239, 252, 265, 278, 296, 342] | AF[150,360] AM[150,360] | N[505];L[38];H[42] |  |  |  | Blood |  |
| 5901 | bm-fish |  |  | 986 | 736 | 95% | name | 100 |  |  | N[241] |  |  | Fluoresenssi in situ hybridisaatiotutkimus, virtsan solut | Bone marrow |  |
| 5902 | dpyd-geeninvarianttientutkimusverestä |  |  | 555 | 529 | 100% | name | 100 |  |  | N[60] |  |  |  |  |  |
| 5903 | du-immfix |  |  | 3538 | 1963 | 100% | name | 100 |  |  | N[769];A[92] |  | dU-Immunofiksaatiotutkimus |  | 24-hour urine |  |
| 5904 | e-rdw(19976e-rdw),osatutkimus | % | % | 801 | 594 | 100% | name+unit+values | 0 | [12, 12, 13, 13, 13, 13, 13, 14, 15] | AF[0,15] AM[0,14] | N[735];A[66] |  |  |  | Erythrocyte |  |
| 5905 | hpv+nestepapa,refleksitutkimus |  |  | 969 | 951 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5906 | ki-pad-if |  |  | 877 | 777 | 100% | name | 100 |  |  | N[26] |  | Ki-Munuainen, immunofluorenssitutkimus |  | Kidney | Immunofluorescence |
| 5907 | kolesteroli/lipiditosatutkimus | mmol/l | mmol/l | 1181 | 890 | 100% | name+unit+values | 0 | [3.6, 4, 4.3, 4.6, 4.8, 5.1, 5.3, 5.7, 6.2] |  | N[651];A[530] |  |  |  |  |  |
| 5908 | kudosnäyte,immunohistokemiallinentutkimus |  |  | 1436 | 1062 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5909 | p-bil-vt | umol/l | umol/l | 697 | 139 | 5% | name+unit+values | 0 | [21, 23, 26, 29, 34, 40, 50, 65, 103] | AM[,20] | N[41];H[656] |  |  | Bilirubiini, vieritutkimus | Plasma |  |
| 5910 | p-bil-vt |  |  | 12296 | 4791 | 95% | name | 100 |  | AF[,20] AM[,20] MF[,20] MM[,20] | N[7701] | BELOW 100% |  | Bilirubiini, vieritutkimus | Plasma |  |
| 5911 | p-fidd-vt | mg/l | mg/l | 624 | 504 | 71% | name+unit+values | 0.8 | [0.16, 0.2, 0.3, 0.35, 0.4, 0.5, 0.7, 1.1, 2] |  | N[57];A[246] |  |  | Fibriinin D-dimeerit, vieritutkimus | Plasma |  |
| 5912 | p-k-vt | 1 | 1 | 1467 | 762 | 40% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.8, 3.9, 4, 4.2, 4.3, 4.5] | AF[3.5,4.8] AM[3.5,4.8] | N[344];A[171] |  |  | Kalium, vieritutkimus | Plasma |  |
| 5913 | p-k-vt | mmol/l | mmol/l | 2213 | 1106 | 60% | name+unit+values | 0.05 | [3.4, 3.6, 3.8, 3.9, 4, 4, 4.2, 4.3, 4.5] | AF[3.5,4.8] AM[3.5,4.8] | N[157];A[256] |  |  | Kalium, vieritutkimus | Plasma |  |
| 5914 | p-krea-vt | umol/l | umol/l | 2816 | 1388 | 76% | name+unit+values | 0 | [50, 58, 64, 69, 75, 82, 91, 104, 137] |  | N[127];A[542] |  |  | Kreatiniini, vieritutkimus | Plasma |  |
| 5915 | p-krea-vt |  |  | 776 | 332 | 21% | name+values | 3.35 | [53, 61, 70, 77, 84, 93, 105, 122, 153] | AF[50,90] AM[60,100] | N[167];A[257] | BELOW 1% |  | Kreatiniini, vieritutkimus | Plasma |  |
| 5916 | p-na-vt | mmol/l | mmol/l | 2863 | 1393 | 78% | name+unit+values | 0.03 | [134, 137, 138, 139, 140, 141, 142, 143, 144] | AF[137,144] AM[137,144] | N[130];A[698] |  |  | Natrium, vieritutkimus | Plasma |  |
| 5917 | p-na-vt |  |  | 767 | 323 | 21% | name+values | 1.56 | [132, 135, 136, 138, 139, 140, 141, 142, 144] | AF[137,144] AM[137,144] | N[262];A[189] |  |  | Natrium, vieritutkimus | Plasma |  |
| 5918 | p-tnt-vt | ng/l | ng/l | 1259 | 601 | 13% | name+unit+values | 0.16 | [43, 46, 49, 54, 59, 69, 90, 124, 233] | AF[0,50] AM[0,50] | N[25];A[832] |  |  | Troponiini T, vieritutkimus | Plasma |  |
| 5919 | p-tnt-vt |  |  | 8733 | 4922 | 87% | name | 99.43 |  | AF[0,50] AM[0,50] | N[859];A[25] | NEG 1%, ABOVE <1%, BELOW 98% |  | Troponiini T, vieritutkimus | Plasma |  |
| 5920 | p-troponiinit,pikatutkimus |  |  | 1309 | 938 | 88% | name | 100 |  | AF[,50] AM[,50] | N[1086] | BELOW 99% |  |  | Plasma |  |
| 5921 | p-troponiinit,vieritesti |  |  | 753 | 539 | 87% | name | 100 |  |  |  | BELOW 100% |  |  | Plasma |  |
| 5922 | pt-gfreepinosatutkimus |  |  | 1055 | 589 | 100% | name+values | 0.09 | [67, 75, 81, 85, 90, 94, 97, 101, 109] |  | N[800] |  |  |  | Patient |  |
| 5923 | s-c-def |  |  | 1432 | 1041 | 100% | name | 100 |  |  | N[298] |  | S -Komplementti, puutostutkimus |  | Serum |  |
| 5924 | s-immfix |  |  | 15667 | 9229 | 98% | name | 100 |  |  | N[1800];A[385] |  | S -Immunofiksaatiotutkimus |  | Serum |  |
| 5925 | s-immunofiksaatiotutkimus |  |  | 730 | 545 | 100% | name | 100 |  |  | N[23];A[31] |  |  |  | Serum |  |
| 5926 | sk-pad-if |  |  | 4781 | 4152 | 100% | name | 100 |  |  | N[627] |  | Sk-Iho, immunofluoresenssitutkimus |  | Skin | Immunofluorescence |
| 5927 | troponiinit,pikatesti,veri |  |  | 722 | 583 | 93% | name | 100 |  |  | N[19] | BELOW 96% |  |  |  |  |
| 5928 | ts-fnab |  |  | 14331 | 11252 | 100% | name | 100 |  |  | N[1461];A[65];AA[461] |  | Ts-Ohutneulabiopsiatutkimus |  | Tissue |  |
| 5929 | ts-her2ish |  |  | 2114 | 1896 | 100% | name | 100 |  |  | N[419];A[34];AA[200] |  | Ts-HER-2, onkogeeni, ISH-tutkimus |  | Tissue |  |
| 5930 | ts-pad-ih |  |  | 55374 | 38080 | 100% | name | 100 |  |  | N[3111];A[672];AA[2933] |  | Ts-Kudosnäyte, immunohistokemiallinen tutkimus |  | Tissue | Immunohistochemical |
| 5931 | ts-pad-ish |  |  | 3756 | 3047 | 100% | name | 100 |  |  | N[195];A[17];AA[258] |  | Ts-Kudosnäyte, in situ-hybridisaatiotutkimus |  | Tissue | In situ hybridization |
| 5932 | ts-padpika |  |  | 8358 | 6912 | 100% | name | 100 |  |  | N[1354];A[24];AA[737] |  | Ts-Kudoksen pikaleiketutkimus |  | Tissue |  |
| 5933 | ts-res |  |  | 1362 | 1142 | 100% | name | 100 |  |  |  |  | Ts-Reseptoritutkimus |  | Tissue |  |
| 5934 | tyreotropiinirefleksointitutkimus |  |  | 2354 | 2038 | 100% | name | 100 |  |  | N[2354] |  |  |  |  |  |
| 5935 | u-immfix |  |  | 3801 | 2298 | 100% | name | 100 |  |  | N[147];A[16] |  | U -Immunofiksaatiotutkimus |  | Urine |  |

