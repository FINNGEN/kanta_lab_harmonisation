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
Here is group 119 of the table. Write the LOINC Long Common Name for every row.

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5154 | -eos | % | ratio | 1176 | 341 | 100% | name+unit+values | 0 | [0.006, 0.013, 0.019, 0.023, 0.027, 0.033, 0.04, 0.051, 0.067] |  | A[309] |  |  |  |  |  |
| 5155 | ..-gonokokki/neisserea,nukl.haponos.(kval),pcr |  |  | 606 | 321 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  |
| 5156 | ab-lämpötila(he-tase) | °c | °c | 660 | 404 | 100% | name+unit+values | 0 | [36.3, 36.8, 37, 37, 37, 37, 37, 37.5, 38.1] |  |  |  |  |  | Arterial blood |  |
| 5157 | b-bcr-qr |  |  | 1649 | 298 | 91% | name | 100 |  |  | N[30];A[31] |  | B -BCR-ABL1 -geenien fuusio-RNA: t(9:22), (kvant) |  | Blood |  |
| 5158 | b-hfe-d |  |  | 789 | 768 | 100% | name | 100 |  |  | N[155] | NEG 1% | B -Periytyvään hemokromatoosiin liittyvien HFE-geenin valtamutaatioiden tutkimus |  | Blood | DNA test |
| 5159 | b-lap | mm/h | mm/h | 2727 | 2271 | 100% | name+unit+values | 0 | [2, 3, 5, 5, 7, 8, 10, 15, 23] | AF[,20] AM[,20] MF[,20] | H[234] |  |  | Leusiiniaminopeptidaasi | Blood |  |
| 5160 | b-mksyn |  |  | 614 | 605 | 99% | name | 100 |  |  | N[92];A[9] |  | B -Molekyylikaryotyypitys, synnynnäiset poikkeavuudet (array) |  | Blood |  |
| 5161 | b-sikiönrhd-veriryhmäsuojaustavarten |  |  | 717 | 585 | 100% | name | 100 |  |  | N[48];A[57] | POS 51%, NEG 26% |  |  | Blood |  |
| 5162 | b-varfa-d |  |  | 884 | 837 | 100% | name | 100 |  |  | N[261] |  | B -Varfariinin yksilölliseen annostukseen liittyvät VKORC1- ja CYP2C9-geenivariaatiot, DNA-tutkimus verestä |  | Blood | DNA test |
| 5163 | dcos-b1 |  |  | 5320 | 3403 | 100% | name | 100 |  |  | N[7] |  | Diffuusiokapasiteetti, single-breath-menetelmä, tavallinen perusmittaus |  |  |  |
| 5164 | eos | % | % | 64284 | 17994 | 93% | name+unit+values | 0 | [0, 1, 2, 2, 3, 3, 4, 5, 7] | AF[1,5] AM[1,5] MF[1,5] MM[1,5] | N[8873];A[20038];L[54];H[958] |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös |  |  |
| 5165 | eos | e9/l | e9/l | 4351 | 591 | 6% | name+unit+values | 0 | [0, 0, 0.01, 0.07, 0.11, 0.16, 0.21, 0.28, 0.41] | AF[0.01,0.4] AM[0.01,0.4] | A[1558] |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös |  |  |
| 5166 | eso-pai |  |  | 1065 | 953 | 100% | name | 100 |  |  |  |  | Esofaguksen ja kardian painemittaus |  |  |  |
| 5167 | f-yersiniaenterocoliticanukl.haponos. |  |  | 607 | 473 | 100% | name | 100 |  |  |  | NEG 96% |  |  | Feces |  |
| 5168 | huumeseulonta(amfet.,bents.,opiaatit,kannabis,kokaiini,buprenorfiini) |  |  | 544 | 486 | 100% | name | 100 |  |  | N[510];A[34] |  |  |  |  |  |
| 5169 | kreatiniini,virtsasta(huumeseulonnanyhteydessä) | mmol/l | mmol/l | 874 | 756 | 99% | name+unit+values | 0 | [2.2, 3.1, 4.2, 5.5, 6.8, 8.5, 10.5, 13.2, 17.6] | AF[2.1,99999] AM[2.1,99999] | N[798];A[76] |  |  |  |  |  |
| 5170 | laajahuumeseulonta,varmistustasoinen,virtsasta |  |  | 1455 | 290 | 100% | name | 100 |  |  | N[265] | NEG 9% |  |  |  |  |
| 5171 | li-cxcl13 | ng/l | ng/l | 642 | 594 | 28% | name+unit+values | 4.05 | [0, 0, 8, 16, 25, 41, 72, 143, 470] |  | N[106];A[242];H[13] |  | Li-CXCL13 -kemokiinipitoisuus |  | Cerebrospinal fluid |  |
| 5172 | li-cxcl13 |  |  | 1632 | 1524 | 72% | name | 98.59 |  | AF[,7.8] AM[,7.8] | N[215];A[34] | NEG <1%, ABOVE 3%, BELOW 88% | Li-CXCL13 -kemokiinipitoisuus |  | Cerebrospinal fluid |  |
| 5173 | metak-p |  |  | 1734 | 1612 | 100% | name | 100 |  |  |  |  | Metakoliinialtistuskoe, keuhkoputket |  |  | Upright (standing) |
| 5174 | n-terminaalinenpro-bnp(nt-probnp) | ng/l | ng/l | 3619 | 2432 | 99% | name+unit+values | 0 | [68, 125, 212, 345, 634, 1133, 1858, 2879, 5490] | AF[0,1800] | N[2397] |  |  |  |  |  |
| 5175 | neutrofiilit+eosinofiilit,nivelneste | % | % | 694 | 466 | 57% | name+unit+values | 0 | [10, 22, 43, 60, 71, 79, 86, 90, 94] | AF[0,25] AM[0,25] | N[38];A[317];H[109] |  |  |  |  |  |
| 5176 | neutrofiilit+eosinofiilit,nivelneste |  |  | 534 | 398 | 43% | name | 100 |  |  |  |  |  |  |  |  |
| 5177 | normaaliekgrekisteröinti,osastollaotettava |  |  | 778 | 586 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5178 | ns-eos |  |  | 1464 | 1156 | 100% | name+values | 92.01 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  | N[247];A[63] | POS 10%, NEG 47% | Ns-Eosinofiilit nenän limakalvolta |  | Nasal secretion |  |
| 5179 | osmolaliteetinestimaatti | mosm/kgh2o | mosm/kgh2o | 8791 | 5090 | 95% | name+unit+values | 0 | [197, 251, 295, 335, 378, 421, 476, 548, 656] | AF[50,1200] AM[50,1200] MF[50,1200] MM[50,1200] | N[8401] |  |  |  |  |  |
| 5180 | otettujenpurkkien/putkienlkm | u | u | 34426 | 23998 | 100% | name+unit+values | 0 | [1, 1, 1, 1, 1, 2, 3, 3, 4] |  |  |  |  |  |  |  |
| 5181 | p-afxaapi | ug/l | ug/l | 1052 | 644 | 83% | name+unit+values | 0.19 | [28, 41, 54, 69, 88, 114, 138, 177, 252] |  | N[780] |  | P -Apiksabaani, estovaikutus hyytymistekijä Xa:han |  | Plasma |  |
| 5182 | p-antifxa | iu/ml | iu/ml | 25470 | 7465 | 52% | name+unit+values | 0 | [0.13, 0.17, 0.21, 0.25, 0.3, 0.36, 0.43, 0.52, 0.69] |  | N[9364];A[10];HH[68] |  | P -Antifactori X-aktiivisuus (hepariinin estovaikutus aktivoituneeseen hyytymistekijä X) |  | Plasma |  |
| 5183 | p-antifxa | u/ml | u/ml | 11380 | 3835 | 23% | name+unit+values | 1.7 | [0.14, 0.2, 0.27, 0.31, 0.4, 0.5, 0.59, 0.7, 0.9] |  | N[87];A[23] |  | P -Antifactori X-aktiivisuus (hepariinin estovaikutus aktivoituneeseen hyytymistekijä X) |  | Plasma |  |
| 5184 | p-antifxa |  |  | 12120 | 6784 | 25% | name | 100 |  |  | N[5337];HH[8] | ABOVE 2%, BELOW 93% | P -Antifactori X-aktiivisuus (hepariinin estovaikutus aktivoituneeseen hyytymistekijä X) |  | Plasma |  |
| 5185 | p-osmol | mosm/kgh2o | mosm/kgh2o | 1028 | 700 | 89% | name+unit+values | 0 | [255, 266, 276, 283, 289, 294, 298, 305, 321] |  | N[173];A[342];L[255];H[111] |  | P -Osmolaliteetti |  | Plasma |  |
| 5186 | pf-eos | % | % | 1318 | 992 | 82% | name+unit+values | 3.57 | [0, 0, 0, 0, 1, 1, 2, 3, 7] |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Pleural fluid |  |
| 5187 | pt-diffuusiokapasiteetti,single-breath-menetelmä,tavallinenperusmittaus |  |  | 4781 | 2437 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 5188 | pt-down,trisomianmääritettyriskisuhde |  |  | 526 | 503 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 5189 | pt-down,äidiniänmukainenriskisuhde |  |  | 526 | 503 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |
| 5190 | pt-enmgbo2 |  |  | 523 | 88 | 100% | name | 100 |  |  |  |  | Pt-Botuliinihoito elektromyografia (EMG) ohjauksessa, vaativa |  | Patient |  |
| 5191 | pt-spirom |  |  | 821 | 673 | 100% | name | 100 |  |  | N[159] |  |  | Spirometria, tavallinen dynaaminen aikatilavuusmittaus | Patient |  |
| 5192 | s-allige,dermatophagoidespteronyssinus,pölypun |  |  | 515 | 511 | 85% | name | 100 |  |  | N[431] | NEG 4%, BELOW 78% |  |  | Serum |  |
| 5193 | s-aqp4ab |  |  | 999 | 867 | 97% | name | 100 |  |  | N[337] | NEG 26%, BELOW 69% | S -Akvaporiini 4, vasta-aineet (Neuromyelitis optica’n diagnostiikka) |  | Serum |  |
| 5194 | s-dpteroe | u/ml | u/ml | 5946 | 5387 | 50% | name+unit+values | 1.65 | [0.03, 0.04, 0.05, 0.09, 0.13, 0.22, 0.41, 0.79, 2.36] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1954];A[807];H[981] |  | S -Dermatophagoides pteronyssinus (d1), IgE-vasta-aineet |  | Serum |  |
| 5195 | s-dpteroe |  |  | 5888 | 5622 | 50% | name+values | 91.78 | [0.03, 0.06, 0.11, 0.16, 0.29, 0.44, 0.74, 1.18, 2.89] | AF[,0.35] AM[,0.35] MF[0,0.35] MM[,0.35] | N[1162];A[112];H[105] | NEG <1%, ABOVE <1%, BELOW 79% | S -Dermatophagoides pteronyssinus (d1), IgE-vasta-aineet |  | Serum |  |
| 5196 | s-ecp | ug/l | ug/l | 5078 | 1992 | 96% | name+unit+values | 0.02 | [6.8, 9.5, 12, 14.8, 17.5, 20.6, 24.7, 31, 43.2] | AF[,16] AM[,16] MF[,16] MM[,16] | N[931];A[1108];H[1743] |  | S -Eosinofiilisten granulosyyttien kationinen proteiini |  | Serum |  |
| 5197 | s-igf1 | nmol/l | nmol/l | 10402 | 4140 | 97% | name+unit+values | 0.03 | [9, 12, 15, 17, 20, 22.1, 26, 31, 41] | AF[6,30] AM[7,33] | N[2359];A[914];L[158];H[326] |  | S -Insuliinin kaltainen kasvutekijä 1 |  | Serum |  |
| 5198 | s-leveti | umol/l | umol/l | 510 | 221 | 83% | name+unit+values | 0.39 | [22.05, 32, 42, 53.92, 70, 93, 123, 157, 220] |  | N[108];A[132];L[77];H[9] |  | S -Levetirasetaami |  | Serum |  |
| 5199 | s-nse | ug/l | ug/l | 10781 | 5433 | 98% | name+unit+values | 0.04 | [9.3, 11, 12, 13, 14.34, 16, 19, 24, 44.4] | AF[0,17] AM[0,17] MF[,18] MM[,18] | N[1667];A[2848];H[994];HH[9] |  | S -Neuronispesifinen enolaasi |  | Serum |  |
| 5200 | s-osmol | mosm/kgh2o | mosm/kgh2o | 5706 | 3865 | 87% | name+unit+values | 0.12 | [254, 264, 272, 279, 285, 289, 292, 296, 302] | AF[285,300] AM[285,300] MF[285,300] MM[285,300] | N[437];A[2770];L[333];H[94] |  | S -Osmolaliteetti |  | Serum |  |
| 5201 | s-osmol |  |  | 815 | 675 | 12% | name+values | 19.39 | [255, 263, 267, 272, 277, 283, 288, 292, 297] | AF[280,300] AM[280,300] | N[30];A[321];L[108];H[27] |  | S -Osmolaliteetti |  | Serum |  |
| 5202 | s-tati | nmol/l | nmol/l | 551 | 482 | 51% | name+unit+values | 0 | [1.3, 1.5, 1.6, 1.8, 2.1, 2.4, 2.7, 3.4, 6.1] | AF[,2.9] | N[68];A[133];H[36] |  | S -Tuumoriin liittyvä trypsiini-inhibiittori |  | Serum |  |
| 5203 | s-vapaanjakokonais-psa:nsuhde | % | % | 816 | 543 | 25% | name+unit+values | 0 | [12, 15, 17, 19, 22, 24, 28, 31, 37] | AM[15,] | N[646];L[43];H[127] |  |  |  | Serum |  |
| 5204 | s-vapaanjakokonais-psa:nsuhde |  |  | 2478 | 1465 | 75% | name | 100 |  |  | N[1808] |  |  |  | Serum |  |
| 5205 | seeruminkokonais-iga-pitoisuusphadiaprimella |  |  | 3030 | 2847 | 100% | name | 100 |  |  | N[1087] |  |  |  |  |  |
| 5206 | spirom |  |  | 645 | 575 | 100% | name | 98.6 |  |  | N[105];L[18] |  | Spirometria, tavallinen dynaaminen aikatilavuusmittaus |  |  |  |
| 5207 | timeintherapeuticrange(sis.inr:n) | % | % | 1524 | 92 | 73% | name+unit+values | 0 | [47, 57, 65, 71, 76, 81, 85, 89, 95] |  | N[1032] |  |  |  |  |  |
| 5208 | timeintherapeuticrange(sis.inr:n) |  |  | 555 | 161 | 27% | name | 100 |  |  | N[371] |  |  |  |  |  |
| 5209 | tth-pakettia(ilmanpaastoa) |  |  | 1845 | 1753 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5210 | täydellinennimi:pt-näytteenotto0maksu,kierronulkopuolisetnäytteet |  |  | 1688 | 890 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5211 | täydellinenverenkuva,sis.perusverenkuvanjaleukosyyttienerittelylaskennan |  |  | 13262 | 3064 | 100% | name | 100 |  |  |  |  |  |  |  |  |
| 5212 | u-amfetct |  |  | 598 | 269 | 100% | name | 100 |  |  | N[59];A[30] | POS 14%, NEG 14% | U -Amfetamiini ja sen johdannaiset, varmistus |  | Urine |  |
| 5213 | u-huumeseulonta(amfet.,bents.,opiaatit,kannabis,kokaiini,buprenorfiini) |  |  | 732 | 631 | 100% | name | 100 |  |  | N[732] |  |  |  | Urine |  |
| 5214 | u-osmol | mosm/kgh2o | mosm/kgh2o | 11357 | 8195 | 97% | name+unit+values | 0.09 | [172, 230, 278, 321, 367, 415, 471, 543, 642] | AF[50,1200] AM[50,1200] MF[50,1200] MM[50,1200] | N[2580];A[1086];L[45];LL[11] |  | U -Osmolaliteetti |  | Urine |  |
| 5215 | u-osmolaliteetti | mosm/kgh2o | mosm/kgh2o | 5218 | 2852 | 94% | name+unit+values | 0 | [226, 280, 324, 366, 407, 447, 496, 562, 653] | AF[50,1200] AM[50,1200] | N[39];A[22] |  |  |  | Urine |  |
| 5216 | vp-ple |  |  | 839 | 588 | 100% | name | 100 |  |  | N[9] |  | Valtimopaine ja verenvirtaus, pletysmografi |  |  |  |
| 5217 | yersinia(lajitenterocolitica,pseudotuberculosis,pestis)nho,ulosteesta |  |  | 607 | 495 | 100% | name | 100 |  |  | A[12] | NEG 98% |  |  |  |  |

