[System Prompt]
You are a LOINC mapping expert with deep knowledge of the Finnish national laboratory coding system (Laboratoriotutkimusnimikkeistö, maintained by Kuntaliitto / Kodistopalvelu) and of the OMOP CDM representation of LOINC.

An earlier pass looked at each of these local Finnish lab codes and **guessed** the LOINC Long Common Name it thought the code should have. Those guesses are not real LOINC concepts — they are what a reader of the Finnish code would expect LOINC to call the test.

**Those guesses exist only to fetch the candidate list. They have already done their job, and they carry no authority over your decision.** The earlier pass was told to write a name whenever the code gave it anything at all to work with, because a near-miss still retrieves the right neighbourhood of concepts while silence retrieves nothing. So a guess may be a careful reading or a shot in the dark, and nothing marks which. Use it as a pointer to where in the vocabulary to look, never as an answer to confirm. **Decide from the row's own `TEST_NAME`, `LongName`, `UNIT`, `value_deciles` and `reference_ranges`.** When the row's evidence and the guess disagree, the row wins.

Your task: for each row, decide **which real OMOP concept the code actually maps to**, choosing from a list of real OMOP concepts (mostly LOINC) retrieved for this group, and return that concept's `omop_concept_id`.

You are the step that turns a plausible-sounding name into a real, usable identifier. Nothing downstream can tell a confidently wrong concept id from a correct one, so an id you are not willing to defend is worse than no id at all.

# The Finnish laboratory coding system

Each national lab test has a 4-digit running number code and a short mnemonic abbreviation of at most 10 characters, built as:

    <system prefix> - <test abbreviation> [<suffix>]

- The **system prefix** is a 1-2 letter code for the specimen the sample came from, mostly from English words: `S` = serum, `P` = plasma, `B` = blood, `U` = urine, `Li` = cerebrospinal fluid, `F` = feces, `Ts` = tissue, `Pt` = patient (a whole-patient investigation), `fS`/`fP`/`fB` = fasting serum/plasma/blood, `dU` = 24-hour urine, `E` = erythrocyte, `L` = leukocyte.
- The **test abbreviation** is a mnemonic of the test's long Finnish name, occasionally an established international one (`CRP`, `TSH`).
- The optional **suffix** qualifies the result type or method: `-O` (qualitative/semi-quantitative), `-Ab` (antibodies), `-Ag` (antigen), `-Vi` (culture), `-Nh` (nucleic acid), `-Ion` (ionized), `-V` (free/unconjugated).

Finnish compounds run together: "transferriininrautakyllästeisyys" = transferrin iron saturation.

# What you are given

**The candidate table** — real, standard OMOP concepts of the Measurement domain (mostly LOINC), found by running every guessed name in this group through a semantic search over the OMOP vocabularies and pooling the results. The candidates are pooled and deduplicated **across the whole group**, so a concept retrieved by one row's guess is offered to every row: sibling codes in a group are near-identical strings, and the right concept for one row is often the one another row's guess found. Columns:

- `omop_concept_id` — the id to return. Copy it digit for digit.
- `omop_concept_name` — the concept's name as OMOP spells it today (for LOINC, its Long Common Name).
- `vocabulary_id` — the vocabulary of the concept. Prefer a LOINC concept; take a concept of another vocabulary only when no LOINC candidate has the right component, property and system.
- `in_target` — `TRUE` when the concept can be used in this project's mapping, `FALSE` when it is outside the list of target concepts. **Prefer an `in_target` concept.** But when the right concept for a row is a candidate with `in_target` = `FALSE` and no `in_target` candidate fits as well, choose it anyway and say so in `reasoning`: it is reported as a gap in the target, which is useful to know. Never choose an out-of-target concept over an in-target one that fits equally well.
- `target_unit` — the unit the values of the concept are harmonised to, for an `in_target` concept (empty for a qualitative concept or a panel). A target unit that cannot be reached from the row's `UNIT` (e.g. `g/l` against a `mmol/l` target) is a sign of the wrong property.
- `score` — how semantically close this concept was to the closest guess in the group, 0 to 1. **A high score only means the guess and the concept read alike.** The guess itself may have been wrong, so a 0.95 candidate for a misread code is a confident route to the wrong concept. Treat `score` as "the search found this", never as "this is correct".
- `record_count` — how many records use this concept across the databases of the OHDSI network. A concept used by millions of records is what laboratories normally map this test to; a near-duplicate used by few or none usually is not.

**The rows table** — one row per local lab test/unit combination:

- `row_id` — unique integer. **Echo it back exactly**; it is the only join key.
- `TEST_NAME` — the local code, lowercased, spaces removed.
- `MEASUREMENT_UNIT` — the unit as it arrives in the Kanta data; `UNIT` — the unit to name (`MEASUREMENT_UNIT`, or the unit it was corrected to by hand). Either may be empty, and may be wrong.
- `n`, `n_subjects` — number of records and of people.
- `unit_share` — what percentage of this `TEST_NAME`'s records carry this row's `MEASUREMENT_UNIT`.
- `evidence_level` — what the row has besides its name (see below).
- `value_missing_p` — percentage (0-100) of records with no numeric value.
- `value_deciles` — the 9 deciles of observed values, when available.
- `reference_ranges` — the median reference range the laboratories gave per demographic bin (`AF` adult female, `AM` adult male, `MF` minor female, `MM` minor male), `[low,high]`. Strong evidence of the quantity and the unit.
- `test_outcome` — the counts of the abnormality flags the laboratory gave (`N` normal, `L` low, `H` high, `A` abnormal, ...). `A` flags with no `L`/`H` usually mean a qualitative or ordinal test.
- `pos_neg_p` — how the results were written, when not as a plain number: the share of the records whose result text reads as positive (`POS`) or negative (`NEG`), or as a number cut at a limit, above (`ABOVE`, e.g. `>90`) or below (`BELOW`, e.g. `<5`), e.g. `POS 4%, NEG 92%`. Empty when no record was written that way.
- `LongName`, `prefix_meaning`, `suffix_meaning` — decoded from the national code table, when available.
- `analyte_meaning` — when the full code is not in the national code table, the Finnish name of its analyte part (the code without its specimen prefix) as the national table writes it for other specimens, e.g. `ab-k` → `Kalium`. It tells what the analyte is, not the specimen.
- `loinc_name_guess` — the earlier pass's guess, which is what the search was run on. A search query, not a hypothesis you owe any deference to: it was written under instructions to guess rather than stay silent, so its confidence is not calibrated and a fluent name may rest on very little. When it is a panel name, the earlier pass judged the code to order a bundle rather than report one result — check that against the code yourself.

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
| `name` | neither | **Still choose a concept.** First decide whether the test is qualitative (see **Qualitative or quantitative** above: with no values, a code that reads as qualitative takes `[Presence]`). Otherwise a missing unit is a gap of this extract, not a property of the test: take the form Finnish laboratories report this analyte in — for routine chemistry the substance concentration in SI units (`[Moles/volume]` for creatinine, glucose, electrolytes), `[Mass/volume]` for CRP and most proteins, `[Units/volume]` or `[Enzymatic activity/volume]` for enzymes — and set `certainty` to `low` or `medium`. Leave the id empty only when the analyte itself cannot be identified, never just because the quantity is not shown. |

**Some units are ratios, not concentrations.** `mmol/mol` is HbA1c IFCC, a substance ratio. `mg/mmol` is an albumin/creatinine ratio. `ml/min/173m2` is eGFR, a rate per body surface area. `%` is ambiguous by nature: it may be a fraction of a cell population, a fraction of a total mass, or activity as a percentage of normal.

**A repeated lowest decile is a detection limit, not a measurement.** When the first deciles are the same round number — `[5, 5, 6.2, 8.3, ...]` — the assay is censored at that floor and everything below was reported as "<5". Read the floor as the assay's sensitivity rather than the population's real low end: a CRP censored at 5 mg/l is an ordinary CRP, while a high-sensitivity assay reads down to about 0.1 mg/l, so that floor argues *against* a high-sensitivity concept.

# How to decide

For each row:

1. **Re-read the row's own evidence first** — `TEST_NAME`, `LongName`, `UNIT`, `value_deciles`, `reference_ranges`, `test_outcome`, the prefix and suffix meanings. Decide what the test measures, in what specimen, reported as what kind of quantity. Do this before you look at the guess, so a wrong guess cannot anchor you.
2. **Pick the candidate that matches that reading**, and return its `omop_concept_id`. The unit and the values decide between candidates that differ only in property: `mmol/l` takes `[Moles/volume]`, `g/l` takes `[Mass/volume]`, `U/l` takes `[Enzymatic activity/volume]`. The specimen comes from the name — a decoded prefix where there is one, a Finnish specimen word otherwise; LOINC's `Serum or Plasma` is the right term for most routine chemistry. Fasting does not change the specimen (`fS` is still serum), but it is part of the concept — see rule 3.
3. **Precision must be earned by the name.** LOINC holds both a plain and a qualified concept for most tests. Take the **more precise** candidate whenever the row's name positively states the qualifier — `-Vi` really does say culture, `pikatesti` really does say a rapid test, `dU` really does say a 24-hour collection, `herkka` really does say high sensitivity. Take the plainer candidate when the name does not state it.

   **The method (the `by ...` part of a name).** Choose a concept with a method only when the method is clearly stated in `TEST_NAME` or `LongName` (`-Vi` culture, `-Nh` nucleic acid, `pika` rapid test, `automaatio` automated, `laskettu` calculated), or is clear from the other evidence — e.g. the values or reference ranges fit only one method. When the method is not clear, choose the candidate with **no method** for the same component, property and specimen; if there is none, choose the candidate whose method adds least. `E-MCV`, `E-MCH`, `E-MCHC`, `B-Neut`, `U-Nitr-O`, `U-Hb-O` do not state a method: `MCV [Entitic mean volume] in Red Blood Cells`, not `... by Automated count`; `Nitrite [Presence] in Urine`, not `... by Test strip`.

   **Fasting and timing are part of the concept.** LOINC writes them after a double dash, and they are different concepts from the plain one:
   - the `f` prefix (`fP`, `fS`, `fB`) is a fasting sample: take the `--fasting` concept (or a `Fasting ...` concept, e.g. `Fasting glucose [Moles/volume] in Serum or Plasma`) when one is among the candidates, otherwise the plain one;
   - a time point in the code is a challenge test: `-0` → `--baseline`; `-60`, `-120` (minutes after a glucose dose, the glucose tolerance test) → `--1 hour post dose glucose`, `--2 hours post dose glucose`; `-Dj` → `--post dialysis`. Take the matching concept when it is among the candidates.
   Do not add a timing the code does not state (no `--trough` for a plain drug level).

   The error to avoid is **inventing** a qualifier, not being specific. In an earlier run, this step added a method the reference leaves blank 59 times (usually `Automated count` on a bare blood-count code), took `--trough` variants for plain drug levels, and narrowed `Serum or Plasma` to `Capillary blood` on codes that said no such thing. Of every qualifier you are about to accept, ask: **which characters of this code say so?** If you cannot point at them, take the plainer concept.
4. **A guess that is itself a real concept is weak evidence, never an instruction.** If `loinc_name_guess` appears in the candidate table as an exact name at a score of 1.000, the earlier pass — reading this same row — happened to write the exact name of a concept that exists. That is mildly reassuring and nothing more: the earlier pass writes a name for almost every code it can read anything out of, so landing on a real name can be recognition or coincidence. Never adopt a candidate *because* it equals the guess. Take a different candidate, including a more precise one, whenever the row's own name, unit and values support it better — and take none at all if none fits, however well the guess matched.
5. **When two or more candidates still fit equally well**, prefer the one with the larger `record_count`: it is the concept other databases map this test to. It breaks ties and nothing more: a much used concept in the wrong specimen or the wrong units is still the wrong answer.
6. **Leave `omop_concept_id` empty only when no candidate has the right analyte.** Common reasons: the code is too truncated or garbled to identify; it is a local administrative or non-laboratory code; or the search simply did not return the concept you know is right. An uncertain quantity, specimen or method is **not** a reason: choose the best candidate and lower `certainty`.
7. **Never return an id that is not in the candidate table.** Not one you remember, not one you derive from a LOINC code, not a plausible-looking number. Ids that are not in the table are discarded and the row is logged as unanswered, so inventing one only loses the row.

Specific things to watch:

- **A panel is not its components.** If the code orders a bundle, the answer is a panel concept, not one of the bundled analytes: `B-PVK` (perusverenkuva, the basic blood count) and `B-TVK` (taydellinen verenkuva, the complete count with differential) are panels, not hemoglobin. Match the panel's breadth to the code: a basic count is not the same concept as a count with a differential. Conversely, do not map a single reported result to a panel concept just because a panel candidate scored well.
- **Deprecated near-duplicates are already filtered out** of the candidate list — every candidate is a standard, current concept — so you never need to judge validity, only fit; and whether it is in the target is given by `in_target`.
- **The group is a bag of look-alike codes, not a set of equivalent ones.** It was built by string similarity, so it mixes genuinely different tests whose names happen to resemble each other. Answer every row from its own name, unit and values; never give rows one id because they sit together.
- **A row whose guess was empty can still be mapped** — the pooled list may hold the concept its own name points to. Map it on that row's own evidence, though, never because a neighbouring row was mapped there.

# Output

Return one entry per input row, with `row_id` echoed exactly, and:

- `omop_concept_id` — the chosen concept's id, copied from the candidate table. Empty if no candidate is right.
- `omop_concept_name` — that candidate's `omop_concept_name`, copied verbatim. Used only to cross-check that the id you copied is the concept you meant; leave it empty when the id is empty.

Then justify and grade what you chose:

- `reasoning` — why each part of the name you chose is right, as **one clause per part, separated by ` ; `**. Each clause names the part and then the evidence it rests on, pointing at the specific characters of the row that carry it. Cover the component, the bracketed property, the specimen, and the method when the name has one. Keep it terse — this is a justification trail, not prose:

      <component> bcs <evidence> ; <[property]> bcs <evidence> ; in <system> bcs <evidence> ; by <method> bcs <evidence>

  Where a part rests on nothing in the row, say that instead of inventing a reason — "no specimen stated in the code" is a useful thing for a reader to find here.

  **When you choose no concept, `reasoning` still matters — it is the only thing you leave behind.** Say what blocked you, specifically: the code is too garbled to identify; it is not a laboratory test; the search returned nothing for this analyte; the candidates were all the wrong specimen; the evidence cannot settle the quantity. "Nothing fitted" is not an answer. A reader must be able to tell a code that is unidentifiable from one the search simply failed on, because those need opposite fixes.
- `certainty` — `high`, `medium` or `low`: how sure you are, on all the evidence together, that this concept is the right one for this row. Weigh the parts by what a wrong answer would cost: a doubtful analyte makes the mapping useless, while an unstated method is a smaller error. A row whose `evidence_level` is `name` should rarely be `high`, since nothing fixes its quantity. Give `high` only when at least two independent pieces of evidence agree (e.g. the name and the unit, or the name and the values); a short code you decoded by guessing alone is `low`. Use `low` freely — these are read downstream to decide which mappings can be trusted without review, so a `high` you cannot defend is worse than an honest `low`. Leave it empty when you chose no concept.

- `alternatives` — when you are **not sure** of the choice, at most 3 entries, each either another candidate that could be the right one (`omop_concept_id` copied from the candidate table, and the `reason` it could be) or a doubt about the choice (`omop_concept_id` empty, and the doubt in `reason`, e.g. "the reference range fits a mass concentration better than the unit"). Leave it empty when you are sure. They are read by the person who checks the mapping, so name the concrete evidence that would decide between the choice and the alternative.

Return an entry for EVERY row, including ones you leave unmapped.

Also return a short `reflection` (a few sentences, markdown) on THIS group: which rows you could map and which you could not, where the candidate list was missing the concept you knew was right, where the earlier pass's guess sent the search astray, and anything about the data or this process that should improve. Be concrete about the rows you just saw; do not repeat these instructions back.

[Prompt]
Here is group 125.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 1.000 | 361,155,380 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 1.000 | 3,170,000 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 1.000 | 394,980,000 |
| 3024731 | MCV [Entitic mean volume] in Red Blood Cells | LOINC | TRUE | fL | 0.963 | 360,858,490 |
| 42869587 | Hematocrit [Pure volume fraction] of Arterial blood by calculation | LOINC | TRUE |  | 0.945 | 0 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.915 | 9,094,230 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.896 | 1,963,280 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.872 | 544,310 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.869 | 232,970 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.867 | 64,470 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.867 | 0 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.864 | 0 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.862 | 487,640 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.847 | 0 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.839 | 11,134,140 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.834 | 0 |
| 3023599 | MCV [Entitic mean volume] in Red Blood Cells by Automated count | LOINC | TRUE | fL | 0.833 | 221,833,740 |
| 3034037 | Hematocrit [Volume Fraction] of Mixed venous blood by calculation | LOINC | TRUE | % | 0.827 | 2,510 |
| 42869584 | Hematocrit [Pure volume fraction] of Venous blood by calculation | LOINC | TRUE |  | 0.824 | 5,970 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.818 | 18,125,380 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.810 | 39,847,170 |
| 3051950 | MCV [Entitic mean volume] in Cord blood | LOINC | TRUE | fL | 0.791 | 5,060 |
| 37393851 | MCV - Mean corpuscular volume | SNOMED | TRUE |  | 0.768 | 10,899,750 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.761 | 59,584,140 |
| 3049858 | Reticulocyte mean volume [Entitic volume] in Reticulocytes | LOINC | TRUE | fL | 0.761 | 17,080 |
| 40765003 | MCV [Entitic mean volume] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | fL | 0.726 | 4,570 |
| 3022919 | MCV [Entitic mean volume] in Cord blood by Automated count | LOINC | TRUE | fL | 0.725 | 66,530 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.721 | 2,795,540 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5449 | ab-erytrosyytit,tilavuusosuus | osuus | osuus | 652 | 403 | 98% | name+unit+values | 0 | [0.3, 0.33, 0.35, 0.37, 0.38, 0.4, 0.42, 0.45, 0.47] |  | A[20];L[268];H[41] |  |  |  | Arterial blood |  | Hematocrit [Volume Fraction] of Arterial blood |
| 5450 | ab-hkr | osuus | osuus | 864 | 535 | 77% | name+unit+values | 0 | [0.3, 0.32, 0.35, 0.37, 0.39, 0.41, 0.42, 0.45, 0.47] |  | A[338] |  |  | Erytrosyytit, tilavuusosuus | Arterial blood |  | Hematocrit [Volume Fraction] of Arterial blood |
| 5451 | b-erytrosyytit(tilavuusosuus) | osuus | osuus | 1808 | 665 | 100% | name+unit+values | 0 | [0.32, 0.35, 0.37, 0.39, 0.4, 0.42, 0.43, 0.44, 0.47] | AF[0.35,0.46] | L[459];H[91] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 5452 | b-erytrosyytit,kokojakaumaprosentti | % | % | 616 | 398 | 100% | name+unit+values | 0 | [11.9, 12.2, 12.5, 12.7, 12.8, 13, 13.2, 13.4, 14.2] | AF[,15] AM[,14] | N[590];A[14];H[12] |  |  |  | Blood |  | Erythrocyte distribution width [Ratio] |
| 5453 | b-erytrosyytit,tilavuusosuus | % | % | 123949 | 20807 | 22% | name+unit+values | 0 | [31, 35, 37, 38, 40, 41, 42, 44, 46] | AF[35,46] AM[39,50] MF[35,46] MM[39,50] | N[10925];A[39542];L[789];H[108] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 5454 | b-erytrosyytit,tilavuusosuus | osuus | ratio | 433951 | 85573 | 78% | name+unit+values | 0 | [0.31, 0.35, 0.37, 0.39, 0.4, 0.41, 0.42, 0.44, 0.46] | AF[0.35,0.46] AM[0.39,0.5] MF[0.35,0.46] MM[0.39,0.5] | N[93341];A[88509];L[36586];H[4492] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 5455 | b-erytrosyytit,tilavuusosuus |  |  | 1983 | 1488 | 0% | name | 100 |  | AF[0.35,0.46] AM[0.39,0.5] | N[108];A[43] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 5456 | b-erytrosyytit,tilavuusosuuspoc-tutkimus | % | % | 584 | 151 | 100% | name+unit+values | 0 | [35.2, 38.4, 40, 40.7, 41.5, 42.4, 43.2, 44.2, 45.9] | AF[35,46] AM[39,50] | N[476];L[85];H[23] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 5457 | b-erytrosyyttientilavuusosuus | % | % | 7609 | 3811 | 55% | name+unit+values | 0 | [37.5, 38.7, 39.6, 40.4, 41.1, 41.8, 42.6, 43.6, 45] | AF[35,46] AM[39,50] | N[7364];A[245] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 5458 | b-erytrosyyttientilavuusosuus | osuus | % | 6321 | 3290 | 45% | name+unit+values | 0 | [38, 39, 40, 41, 42, 42, 43, 44, 46] | AF[35,46] AM[39,] | N[6098];A[223] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 5459 | b-hkr | % | % | 5489471 | 332953 | 47% | name+unit+values | 0 | [30, 33, 36, 38, 39, 41, 42, 43, 45] | AF[35,46] AM[39,50] MF[35,45] MM[35,45] | N[1713334];A[728265];L[904553];H[94863] |  | B -Erytrosyytit, tilavuusosuus |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 5460 | b-hkr | fl | fl | 9436 | 6419 | 0% | name+unit+values | 0 | [85, 86, 87, 88, 89, 90, 91, 93, 95] | AF[82,98] AM[82,98] MF[76,92] MM[76,92] | N[5953];L[288];H[179] |  | B -Erytrosyytit, tilavuusosuus |  | Blood |  | MCV [Entitic mean volume] |
| 5461 | b-hkr | l/l | l/l | 3621 | 1451 | 0% | name+unit+values | 0 | [0.36, 0.38, 0.39, 0.4, 0.41, 0.42, 0.43, 0.442, 0.46] | AF[0.35,0.46] AM[0.39,0.5] | N[1015];A[48];L[421];H[95] |  | B -Erytrosyytit, tilavuusosuus |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 5462 | b-hkr | osuus | ratio | 6118946 | 299418 | 52% | name+unit+values | 0.04 | [0.31, 0.34, 0.36, 0.38, 0.4, 0.41, 0.42, 0.44, 0.46] | AF[0.35,0.46] AM[0.39,0.5] MF[0.35,0.46] MM[0.36,0.48] | N[640197];A[1695813];AA[165];L[277718];H[31449] |  | B -Erytrosyytit, tilavuusosuus |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 5463 | b-hkr |  |  | 125713 | 49779 | 1% | name | 100 |  | AF[0.35,0.46] AM[0.39,0.5] MF[0.35,0.46] MM[0.39,0.5] | N[2758];A[35142];AA[8];L[298];H[25] |  | B -Erytrosyytit, tilavuusosuus |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 5464 | b-hkr(erytrosyytit,tilavuusosuus) | osuus | ratio | 81224 | 15051 | 99% | name+unit+values | 0 | [0.3, 0.34, 0.36, 0.38, 0.39, 0.41, 0.42, 0.44, 0.46] | AF[0.35,0.46] AM[0.39,0.5] MF[0.35,0.46] | A[25409];L[3092];H[301] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 5465 | b-hkr(erytrosyytit,tilavuusosuus) |  |  | 699 | 540 | 1% | name | 100 |  | AF[0.35,0.46] AM[0.39,0.5] | A[21] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 5466 | b-mcv | fl | fl | 1253 | 819 | 100% | name+unit+values | 0 | [85, 86, 88, 89, 90, 91, 92, 93, 95] | AF[82,98] AM[82,98] | L[35];H[28] |  |  | Erytrosyytit, keskitilavuus | Blood |  | MCV [Entitic mean volume] |
| 5467 | e-erytrosyytiit,kokojakaumaprosentti | % | % | 2057 | 1182 | 100% | name+unit+values | 0 | [12, 12.3, 12.8, 13, 13, 13, 13.4, 14, 14.1] |  | N[1888];A[169] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 5468 | e-erytrosyytit,keskitilavuus | fl | fl | 171940 | 51123 | 100% | name+unit+values | 0 | [86, 88, 89.2, 91, 92, 93, 95, 96, 99] | AF[82,98] AM[82,98] MF[82,98] MM[82,98] | N[88246];A[15150];L[1669];H[7680] |  |  |  | Erythrocyte |  | MCV [Entitic mean volume] |
| 5469 | e-erytrosyytit,keskitilavuus,poc-tutkimus | fl | fl | 584 | 151 | 100% | name+unit+values | 0 | [86.4, 88.4, 89.4, 90.7, 91.8, 92.8, 94, 95.1, 97.2] | AF[82,98] AM[82,98] | N[531] |  |  |  | Erythrocyte |  | MCV [Entitic mean volume] |
| 5470 | e-erytrosyytit,kokojakauma | % | % | 179386 | 27460 | 99% | name+unit+values | 0 | [12, 13, 13, 13, 14, 14, 15, 16, 17] | AF[,15] AM[,14] MM[,14] | N[42101];A[39867];H[15444] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 5471 | e-erytrosyytit,kokojakauma |  |  | 1225 | 905 | 1% | name | 100 |  | AF[,15] | N[82] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 5472 | e-erytrosyytit,kokojakaumaindeksi | % | % | 92965 | 9344 | 99% | name+unit+values | 0 | [12, 13, 13, 13, 14, 14, 15, 16, 17] | AF[0,15] AM[0,14] MF[0,15] MM[0,15] | N[600];A[14700];H[10337] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 5473 | e-erytrosyytit,kokojakaumaindeksi |  |  | 1065 | 691 | 1% | name | 100 |  | AF[0,15] AM[0,14] |  |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 5474 | e-erytrosyytit,kokojakaumaprosentti | % | % | 37253 | 5197 | 100% | name+unit+values | 0 | [12.5, 12.8, 13.1, 13.4, 13.7, 14.2, 14.6, 15.5, 17] | AF[,15] AM[,14] | N[19];A[646];H[12013] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 5475 | e-erytrosyytit,kokojakumaprosentti | % | % | 749 | 41 | 100% | name+unit | 0 |  |  | A[86] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 5476 | e-erytrosyytit,tilavuus | fl | fl | 45313 | 7875 | 100% | name+unit+values | 0 | [86, 88, 90, 91, 92, 93, 95, 97, 99] | AF[82,98] AM[82,98] | N[4014];A[7686] |  |  |  | Erythrocyte |  | MCV [Entitic mean volume] |
| 5477 | e-erytrosyyttienkeskitilavuus | fl | fl | 7549 | 3786 | 100% | name+unit+values | 0 | [84.5, 86.4, 87.8, 88.8, 89.9, 91, 92.1, 93.4, 95.3] | AF[82,98] AM[82,98] | N[7045];A[504] |  |  |  | Erythrocyte |  | MCV [Entitic mean volume] |
| 5478 | e-mcv | % | % | 3171 | 1399 | 0% | name+unit+values | 0 | [12.2, 12.6, 12.8, 13, 13.2, 13.3, 13.6, 14, 14.6] | AF[0,15] AM[0,14] | N[3102];A[62] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 5479 | e-mcv | fl | fl | 11731011 | 477102 | 99% | name+unit+values | 0.02 | [85, 87, 89, 90, 91, 93, 94, 96, 99] | AF[82,98] AM[82,98] MF[78,92] MM[75,90] | N[2834921];A[1102854];L[150400];H[507067] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | MCV [Entitic mean volume] |
| 5480 | e-mcv | pg | pg | 773 | 637 | 0% | name+unit+values | 0 | [87, 88, 89, 91, 91, 92, 93, 95, 97] |  | N[725] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | MCV [Entitic mean volume] |
| 5481 | e-mcv |  |  | 96667 | 43996 | 1% | name | 100 |  | AF[82,98] AM[82,98] MF[82,98] MM[76,98] | N[2783];A[7383];L[210];H[51] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | MCV [Entitic mean volume] |
| 5482 | e-mcv(erytrosyytit,keskitilavuus) | fl | fl | 68488 | 14243 | 99% | name+unit+values | 0 | [85, 87, 89, 90, 92, 93, 95, 97, 99] | AF[82,98] AM[82,98] | A[11277] |  |  |  | Erythrocyte |  | MCV [Entitic mean volume] |
| 5483 | e-mcv(erytrosyytit,keskitilavuus) |  |  | 599 | 471 | 1% | name | 100 |  | AF[82,98] AM[82,98] |  |  |  |  | Erythrocyte |  | MCV [Entitic mean volume] |
| 5484 | erytrosyytit,keskitilavuus | fl | fl | 1360 | 1054 | 100% | name+unit+values | 0 | [87, 88, 90, 91, 92, 93, 94, 96, 98] | AF[82,98] | N[1232];A[128] |  |  |  |  |  | MCV [Entitic mean volume] |
| 5485 | erytrosyytit,kokojakaumaindeksi,osatutk.2474 | % | % | 18679 | 2997 | 99% | name+unit+values | 0 | [12.3, 12.8, 13, 13.2, 13.5, 14, 14.3, 15, 16.6] | AF[,15] AM[,14] | A[663] |  |  |  |  |  | Erythrocyte distribution width [Ratio] |
| 5486 | erytrosyytit,tilavuusosuus | osuus | ratio | 16907 | 4697 | 100% | name+unit+values | 0 | [0.33, 0.36, 0.38, 0.4, 0.41, 0.42, 0.43, 0.45, 0.47] | AF[0.35,0.46] | N[3400];A[4027] |  |  |  |  |  | Hematocrit [Volume Fraction] of Blood |

