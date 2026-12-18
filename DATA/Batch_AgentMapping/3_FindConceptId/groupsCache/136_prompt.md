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
Here is group 136.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,139,390 |
| 40764999 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 12,293,620 |
| 40757494 | Bilirubin.total [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 494,300 |
| 3006140 | Bilirubin.total [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 4,943,730 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 1.000 | 5,911,060 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3049410 | CYP2D6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 2,060 |
| 1001873 | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 0 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 255,264,390 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 1.000 | 361,155,380 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 1.000 | 362,010,460 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 33,315,770 |
| 3044643 | HFE gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 54,790 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 375,926,800 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 67,064,170 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 1259576 | SLCO1B1 gene.c.521T>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.990 | 0 |
| 36660257 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.983 | 5,620,990 |
| 46235782 | Bilirubin.total [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.970 | 0 |
| 40769150 | CYP2C19 gene targeted mutation analysis in Blood by Molecular genetics method | LOINC | TRUE |  | 0.967 | 2,450 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3048870 | JAK2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.963 | 82,490 |
| 1619025 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.962 | 19,297,660 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 0.953 | 185,449,030 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.951 | 38,655,570 |
| 1619026 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.948 | 512,980 |
| 43055138 | CYP2B6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.947 | 0 |
| 36303797 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M among non black population | LOINC | TRUE | mL/min | 0.946 | 25,689,800 |
| 21494670 | JAK2 gene exon 14 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.942 | 0 |
| 40758430 | JAK2 gene exon 13 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.942 | 11,900 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 40758429 | JAK2 gene exon 12 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.941 | 21,690 |
| 40761064 | DPYD2A gene targeted mutation analysis [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.938 | 0 |
| 44786665 | CYP3A4 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.935 | 3,940 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 40771922 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by based on 1.73 sq M | LOINC | TRUE | mL/min | 0.932 | 407,178,970 |
| 43534060 | CYP2D6 gene and CYP2C19 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.932 | 0 |
| 3965919 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine, Cystatin C and Urea-based formula (CKiD)/1.73 sq M | LOINC | TRUE | mL/min | 0.931 | 0 |
| 21493567 | CYP2C9 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.931 | 0 |
| 21493661 | CYP1A2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.930 | 0 |
| 3030104 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (Schwartz)/1.73 sq M | LOINC | TRUE | mL/min | 0.929 | 300,519,620 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.925 | 55,200 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.923 | 12,080 |
| 21494702 | CYP3A4 and CYP3A5 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.922 | 0 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.922 | 0 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 43533706 | CYP2D6 gene allele 2 [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.919 | 0 |
| 1616424 | Nucleated erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.918 | 0 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.917 | 153,493,630 |
| 3027114 | Cholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 125,403,880 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.917 | 9,850 |
| 42870546 | LDLR gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.916 | 0 |
| 40760251 | CYP2C19 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.916 | 2,750 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 1,283,810 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 43533707 | CYP2D6 gene allele 1 [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.913 | 0 |
| 3007238 | Nucleated erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.913 | 20,005,040 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 1616780 | Bilirubin.total [Moles/volume] in Capillary blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3010910 | Erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.910 | 11,519,080 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.908 | 0 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.908 | 3,110,520 |
| 3006135 | Nucleated erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.908 | 9,040,580 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3004993 | Microscopic observation [Identifier] in Superficial tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.907 | 0 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.907 | 880,220 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.907 | 0 |
| 3051709 | JAK3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.906 | 0 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 143,776,910 |
| 1175191 | Bilirubin.total [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.906 | 0 |
| 1175183 | Bilirubin.total [Moles/volume] in Arterial blood | LOINC | TRUE | umol/L | 0.905 | 0 |
| 3041162 | CYP2D6 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.905 | 3,940 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 21,580 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.905 | 3,073,020 |
| 3024128 | Bilirubin.total [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 239,247,560 |
| 3036768 | Bilirubin.total [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.902 | 381,120 |
| 44787075 | Cholestanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.902 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.899 | 0 |
| 36659909 | DPYD gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.899 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 40757504 | Cholesterol.non-esterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 0 |
| 3007738 | Microscopic observation [Identifier] in Breast fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.897 | 0 |
| 40762018 | LCT gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.897 | 0 |
| 3029869 | HBB gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.896 | 3,560 |
| 42870366 | Fibrin D-dimer [Mass/volume] in Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.896 | 26,150 |
| 1176451 | LDLR gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.896 | 0 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.896 | 1,963,280 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 3037444 | Microscopic observation [Identifier] in Abdomen fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.895 | 0 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3028833 | Bilirubin.total [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.895 | 5,693,580 |
| 3047189 | Immunofixation for 24 hour Urine | LOINC | TRUE |  | 0.895 | 30,790 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.894 | 28,650 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 3031042 | Nucleated cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.893 | 43,730 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 1,900 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 44817191 | Cholesterol sulfate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.893 | 0 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 1,335,220 |
| 21493868 | CYP3A4 and CYP3A5 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.891 | 0 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.890 | 11,507,800 |
| 40762031 | LCT gene mutations found [Type] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.889 | 0 |
| 3015548 | Cholesterol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.888 | 17,040 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.887 | 0 |
| 3032917 | Immature eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3000481 | Estrogen+Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.887 | 0 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.887 | 213,920,280 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 3,885,950 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.886 | 220,887,590 |
| 3052191 | Erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*15/L | 0.886 | 0 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.885 | 5,093,210 |
| 37020147 | CYP3A7 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.885 | 0 |
| 37021210 | Fibrin D-dimer [Mass/volume] in Blood by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.885 | 0 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.883 | 0 |
| 3038346 | JAK2 gene.p.Val617Phe mutant/Normal in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.882 | 9,670 |
| 3008853 | Microscopic observation [Identifier] in Thyroid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.882 | 0 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.881 | 0 |
| 3012310 | Bilirubin.total [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.880 | 0 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.879 | 220,404,730 |
| 3017704 | Immunofixation for Urine | LOINC | TRUE |  | 0.879 | 214,990 |
| 3005772 | Bilirubin.conjugated [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.879 | 14,420 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 267,765,170 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 21494669 | JAK2 gene exon 12 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.878 | 18,000 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.878 | 0 |
| 40763594 | HBA2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.877 | 0 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 3037756 | Immunofixation for Serum or Plasma | LOINC | TRUE |  | 0.877 | 441,910 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3048530 | Fibrin D-dimer DDU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.876 | 228,960 |
| 40769162 | HBA1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.876 | 0 |
| 3036321 | Microscopic observation [Identifier] in Submandibular fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.876 | 0 |
| 21494671 | JAK2 gene exon 14 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.876 | 0 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 3037320 | Microscopic observation [Identifier] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.876 | 8,890 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3027017 | Erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*12/L | 0.875 | 83,150 |
| 3009522 | Microscopic observation [Identifier] in Parotid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.875 | 0 |
| 3049200 | Immunofixation for 24 hour Urine Narrative | LOINC | TRUE |  | 0.874 | 3,390 |
| 3966445 | Human papilloma virus cytology and high-risk genotypes panel - Cervix | LOINC | TRUE |  | 0.874 | 0 |
| 3010834 | Platelets [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.874 | 296,530 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.874 | 0 |
| 40763545 | LCA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.874 | 0 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.873 | 2,559,630 |
| 3001657 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood | LOINC | TRUE | 10*9/L | 0.873 | 1,860,570 |
| 3020768 | Bilirubin.delta [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.873 | 0 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3035975 | Microscopic observation [Identifier] in Neck mass fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.872 | 0 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 649466 | Bilirubin.total [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.872 | 0 |
| 40765176 | Nucleated erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.872 | 0 |
| 44787047 | Eosinophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.871 | 0 |
| 3032444 | FH gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.871 | 0 |
| 1988773 | JAK2 gene exon 14 full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.871 | 0 |
| 40766152 | JAK2 gene exon 12 mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.871 | 4,100 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 3019634 | Microscopic observation [Identifier] in Tissue by Wright stain | LOINC | TRUE |  | 0.870 | 0 |
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.870 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.870 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3027955 | HFE gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.869 | 77,230 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 3028638 | Bilirubin.direct [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.868 | 334,670 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.868 | 1,687,850 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.868 | 0 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.867 | 0 |
| 3038222 | Protein Fractions [Interpretation] in Serum or Plasma by Immunofixation | LOINC | TRUE |  | 0.867 | 300,300 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 40765009 | Nucleated erythrocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*9/L | 0.865 | 0 |
| 3016717 | Microscopic observation [Identifier] in Tissue by Steiner stain | LOINC | TRUE |  | 0.864 | 0 |
| 3006032 | Nucleated erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.864 | 49,780 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.864 | 49,040 |
| 3004053 | ERBB2 gene duplication [Presence] in Tissue by FISH | LOINC | TRUE |  | 0.864 | 7,920 |
| 1092160 | HBG2 gene mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.864 | 0 |
| 3031586 | Platelets [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.863 | 9,187,420 |
| 1259496 | DPYD gene.c.2846A>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.863 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.862 | 5,921,990 |
| 3034212 | Protein Fractions [Interpretation] in Urine by Immunofixation | LOINC | TRUE |  | 0.861 | 40,640 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 40769401 | CYP2C19 gene c.681G>A(*2) [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.860 | 0 |
| 43534056 | CYP2B6 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.860 | 0 |
| 40769403 | CYP2C19 gene c.IVS5+2T>A(*7) [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.860 | 0 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.860 | 0 |
| 40769400 | CYP2C19 gene c.636G>A(*3) [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.860 | 0 |
| 3052992 | Immunofixation for Serum or Plasma Narrative | LOINC | TRUE |  | 0.859 | 39,130 |
| 3026898 | HFE gene.p.Cys282Tyr [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.858 | 26,220 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.857 | 2,900 |
| 3044503 | IgG [Presence] in 24 hour Urine by Immunofixation | LOINC | TRUE |  | 0.857 | 0 |
| 1092152 | HBG1 gene mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.857 | 0 |
| 3053294 | Immunofixation for Urine Narrative | LOINC | TRUE |  | 0.856 | 10,520 |
| 1091265 | DPYD gene.c.1236G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.855 | 0 |
| 42868673 | Bilirubin.total [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.854 | 110,680 |
| 40769402 | CYP2C19 gene c.806C>T(*17) [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.853 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 1259714 | DPYD gene.c.1679T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.853 | 0 |
| 1259589 | DPYD gene.c.1905+1G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.853 | 0 |
| 21494696 | CYP3A4 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.853 | 0 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 40769397 | CYP2C19 gene c.1A>G(*4) [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.852 | 0 |
| 647499 | Fibrin D-dimer [Mass/volume] in Serum, Plasma or Blood by Immunoassay.FEU | LOINC | FALSE |  | 0.851 | 0 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3045239 | IgM [Presence] in 24 hour Urine by Immunofixation | LOINC | TRUE |  | 0.849 | 0 |
| 3042569 | HPS1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.849 | 0 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.849 | 4,080 |
| 40769399 | CYP2C19 gene c.395G>A(*6) [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.848 | 0 |
| 3035751 | CYP2D6 gene deletion [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.848 | 0 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.848 | 0 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 5,898,250 |
| 42870547 | LDLR gene deletion and duplication mutation analysis in Blood or Tissue by MLPA | LOINC | TRUE |  | 0.848 | 0 |
| 3051714 | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.847 | 1,760,430 |
| 1259562 | CYP3A4 gene c.6C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.847 | 0 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.847 | 25,700 |
| 3052716 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.847 | 3,550 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.847 | 0 |
| 3040005 | Erythroid cells [#/volume] in Blood or Marrow | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 1001710 | SLCO1B1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.846 | 0 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.846 | 252,239,060 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 3052994 | CLCN1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.841 | 0 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.840 | 368,958,620 |
| 3027475 | Erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.840 | 91,870 |
| 1616298 | Platelets [#/volume] in Blood by Automated count.optical | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 3964707 | CYP2C Cluster Allele [Genotype] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.840 | 0 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.839 | 11,134,140 |
| 3028494 | Microscopic observation [Identifier] in Tissue by Dry mount | LOINC | TRUE |  | 0.839 | 0 |
| 3051963 | DYS gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.839 | 0 |
| 43534058 | CYP1A2 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.838 | 0 |
| 42528661 | LAMC2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.838 | 3,440 |
| 3050912 | CILD2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.838 | 0 |
| 3050745 | Protein Fractions [Interpretation] in Serum or Plasma by Immunofixation Narrative | LOINC | TRUE |  | 0.838 | 47,310 |
| 3032072 | Eosinophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.836 | 1,110 |
| 3049082 | CYP2C9 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.836 | 5,770 |
| 645775 | Hypercholesterolemia multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.836 | 0 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 46235490 | CYP1A2 gene c.5090C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.835 | 0 |
| 3024587 | Microscopic observation [Identifier] in Tissue by Acridine orange stain | LOINC | TRUE |  | 0.835 | 0 |
| 3029661 | DMD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.834 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.834 | 0 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.834 | 6,710 |
| 21494418 | MLC1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.832 | 3,480 |
| 3041343 | Estrogen receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.831 | 11,420 |
| 3032740 | LMNA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.831 | 0 |
| 3040754 | LITAF gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.830 | 0 |
| 46235538 | CYP1A2 gene c.125C>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.830 | 0 |
| 3048933 | Protein Fractions [Interpretation] in Urine by Immunofixation Narrative | LOINC | TRUE |  | 0.829 | 29,760 |
| 3039940 | UGT1A1 gene allele 1 [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.828 | 0 |
| 43055133 | ABCB1 gene c.3435C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.827 | 0 |
| 3035453 | Microscopic observation [Identifier] in Kidney fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.827 | 0 |
| 36660327 | Microscopic observation [Identifier] in Skin by Acid fast stain | LOINC | TRUE |  | 0.827 | 0 |
| 646144 | Platelets [Measurement] in Blood | LOINC | FALSE |  | 0.826 | 0 |
| 3039827 | Platelets [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.826 | 11,552,610 |
| 3052648 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.FEU | LOINC | TRUE | mg/L | 0.826 | 176,770 |
| 3037202 | Fibrin+Fibrinogen fragments [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.826 | 66,690 |
| 42870297 | SLC26A5 gene c.-53-2A>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.826 | 0 |
| 3038263 | L1CAM gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.824 | 0 |
| 3045219 | Protein Fractions [Interpretation] in Specimen by Immunofixation | LOINC | TRUE |  | 0.824 | 36,160 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.823 | 0 |
| 21492308 | CES1 gene c.428G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.821 | 0 |
| 3044484 | IgA [Presence] in 24 hour Urine by Immunofixation | LOINC | TRUE |  | 0.821 | 0 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.820 | 1,440 |
| 46235495 | CYP1A2 gene c.-729C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.820 | 0 |
| 4310464 | Urine immunofixation | SNOMED | TRUE |  | 0.820 | 0 |
| 46234730 | CYP1A2 gene c.2499A>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.819 | 0 |
| 3050276 | COL5A1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.819 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.818 | 18,125,380 |
| 3012355 | IgG [Presence] in Urine by Immunofixation | LOINC | TRUE |  | 0.816 | 0 |
| 3028789 | VWF gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.813 | 0 |
| 3023318 | IgM [Presence] in Urine by Immunofixation | LOINC | TRUE |  | 0.813 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.813 | 0 |
| 3026719 | Microscopic observation [Identifier] in Skin by Tzanck smear | LOINC | TRUE |  | 0.813 | 1,020 |
| 1176003 | Microscopic observation [Identifier] in Skin by Gram stain | LOINC | TRUE |  | 0.812 | 0 |
| 3022156 | Cells.progesterone receptor/cells in Tissue by Immune stain | LOINC | TRUE | % | 0.811 | 7,340 |
| 21493621 | Subtelomere analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.811 | 0 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.810 | 39,847,170 |
| 3033110 | Human papilloma virus high and Low risk DNA panel - Cervix | LOINC | TRUE |  | 0.809 | 2,410 |
| 3016794 | Cells.estrogen receptor/cells in Tissue by Immune stain | LOINC | TRUE | % | 0.809 | 7,310 |
| 3041608 | Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.807 | 11,390 |
| 3026687 | IgG [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.807 | 9,580 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.806 | 8,070 |
| 3042387 | UGT1A1 gene allele 2 [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.806 | 0 |
| 21491545 | SLCO1B1 gene product functional interpretation in Blood or Tissue Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.805 | 0 |
| 37172928 | D-dimer mass concentration in plasma | SNOMED | TRUE |  | 0.803 | 0 |
| 1002437 | UGT1A1 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.803 | 0 |
| 37209010 | D-dimer FEU (fibrinogen equivalent units) mass concentration in whole blood | SNOMED | TRUE |  | 0.803 | 0 |
| 3022001 | Microscopic observation [Identifier] in Skin by KOH preparation | LOINC | TRUE |  | 0.802 | 3,220 |
| 3003289 | Progesterone receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.802 | 4,870 |
| 21491851 | CYP2C8 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.801 | 0 |
| 3050441 | Protein Fractions [Interpretation] in Specimen by Immunofixation Narrative | LOINC | TRUE |  | 0.801 | 9,000 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.801 | 613,875,770 |
| 44816752 | ERBB2 gene copy number/nucleus in Tissue by FISH | LOINC | TRUE | 1 | 0.800 | 2,080 |
| 43055139 | VKORC1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.799 | 0 |
| 21494413 | CTSK gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.797 | 3,440 |
| 3029047 | TTR gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.797 | 0 |
| 3049221 | Immunofixation for Body fluid Narrative | LOINC | TRUE |  | 0.796 | 0 |
| 3025343 | Gammopathy [Interpretation] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.795 | 6,570 |
| 40763868 | SLC25A13 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.794 | 0 |
| 3004390 | Estrogen receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.792 | 4,480 |
| 3029819 | COL5A1 gene+COL5A2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.790 | 0 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.790 | 0 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.789 | 0 |
| 3051217 | COL4A5 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.788 | 0 |
| 4035541 | Blood cell count, automated | SNOMED | TRUE |  | 0.788 | 79,057,890 |
| 3053279 | X and Y chromosome [Interpretation] in Blood or Marrow by FISH--post bone marrow transplant | LOINC | TRUE |  | 0.788 | 0 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.785 | 237,200 |
| 3014155 | Microscopic observation [Identifier] in Tissue by Quinacrine fluorescent stain | LOINC | TRUE |  | 0.784 | 0 |
| 3029275 | FBN1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.783 | 0 |
| 37160530 | Human epidermal growth factor receptor 2 gene amplification detected | SNOMED | TRUE |  | 0.782 | 0 |
| 42528663 | IVD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.781 | 3,480 |
| 35976975 | ERBB2 gene amplification measurement | OMOP Genomic | FALSE |  | 0.781 | 0 |
| 1617486 | ERBB2 gene duplication in Tumor by FISH | LOINC | TRUE |  | 0.781 | 0 |
| 36660034 | VEGFA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.780 | 0 |
| 3047756 | MTHFR gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.779 | 5,260 |
| 3966207 | GP1BA gene full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.778 | 0 |
| 40765108 | Chromosome analysis panel by FISH | LOINC | TRUE |  | 0.777 | 86,190 |
| 3043774 | FANCC gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.774 | 4,040 |
| 42870544 | F9 gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.771 | 0 |
| 44817193 | Complement activity panel - Serum or Plasma | LOINC | TRUE |  | 0.766 | 0 |
| 36203156 | Cells.progesterone receptor/cells in Breast cancer specimen by Immune stain | LOINC | TRUE | % | 0.765 | 0 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.764 | 0 |
| 3032386 | ERBB2 gene copy number/Chromosome 17 copy number in Tissue by FISH | LOINC | TRUE |  | 0.764 | 5,900 |
| 42528602 | Human papilloma virus 16 and 18+45 E6+E7 mRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.763 | 0 |
| 1469516 | Myelodysplastic neoplasm chromosome analysis in Blood or Marrow by FISH | LOINC | TRUE |  | 0.763 | 0 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.761 | 59,584,140 |
| 36031337 | Human papilloma virus high-risk genotypes panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.761 | 0 |
| 3005656 | Microscopic observation [Identifier] in Tissue by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.758 | 0 |
| 44816777 | ERBB2 gene (HER2) duplication associated observations panel - Tissue by FISH | LOINC | TRUE |  | 0.756 | 0 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.756 | 15,180,960 |
| 3038224 | Microscopic observation [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.755 | 15,257,480 |
| 43055014 | HER2 [Presence] in Tissue by Immunoassay | LOINC | TRUE |  | 0.751 | 0 |
| 3008996 | Microscopic observation [Identifier] in Tissue by Reticulin stain | LOINC | TRUE |  | 0.750 | 1,070 |
| 3036613 | Microscopic observation [Identifier] in Tissue by Calcofluor white | LOINC | TRUE |  | 0.749 | 0 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.749 | 1,890 |
| 3026450 | Microscopic observation [Identifier] in Tissue by Methenamine silver nitrate stain | LOINC | TRUE |  | 0.749 | 0 |
| 2212652 | Blood count; red blood cell (RBC), automated | CPT4 | TRUE |  | 0.745 | 3,202,710 |
| 3025027 | Microscopic observation [Identifier] in Tissue by Gimenez stain | LOINC | TRUE |  | 0.745 | 0 |
| 3965730 | MYC gene amplification in Tissue by FISH | LOINC | TRUE |  | 0.740 | 0 |
| 40765802 | TOP2A gene 17q21-22 deletion and duplication mutation analysis [Presence] in Tissue by FISH | LOINC | TRUE |  | 0.737 | 0 |
| 3038588 | Complement C2 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.736 | 0 |
| 3050583 | Platelets panel - Blood by Automated count | LOINC | TRUE |  | 0.732 | 0 |
| 40761563 | Complement functional activity [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.732 | 0 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.728 | 2,670 |
| 3049668 | Complement C3 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.726 | 10,100 |
| 3043090 | Cervical AndOr vaginal cytology study | LOINC | TRUE |  | 0.726 | 140,080 |
| 3000264 | Human papilloma virus Ag [Presence] in Cervix | LOINC | TRUE |  | 0.724 | 10,910 |
| 3045774 | Complement profile panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.723 | 0 |
| 3052973 | Complement C4 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.721 | 0 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.721 | 2,795,540 |
| 4105757 | Complement assay | SNOMED | TRUE |  | 0.720 | 9,300 |
| 40761783 | Complement C5 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.719 | 0 |
| 645411 | Complement C2 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.716 | 0 |
| 1259531 | Human papilloma virus 31+33+52+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.716 | 0 |
| 3015115 | Human papilloma virus identified in Cervix | LOINC | TRUE |  | 0.714 | 16,740 |
| 42870371 | Human papilloma virus 16 and 18 and 31+33+35+39+45+51+52+56+58+59+66+68 DNA - Cervix | LOINC | TRUE |  | 0.711 | 59,200 |
| 42870370 | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.710 | 412,320 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5869 | -cyp2c19 |  |  | 3138 | 3025 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | CYP2C19 gene allele [Identifier] in Blood or Tissue by Molecular genetics method |
| 5870 | -cyp2d6 |  |  | 3122 | 3017 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | CYP2D6 gene allele [Identifier] in Blood or Tissue by Molecular genetics method |
| 5871 | -slco1b1 |  |  | 3129 | 3024 | 100% | name+values | 70.5 | [11, 11, 11, 11, 114, 137, 515, 1420, 1520] |  | N[1450] |  |  |  |  |  | SLCO1B1 gene allele [Identifier] in Blood or Tissue by Molecular genetics method |
| 5872 | b-bil-vt |  |  | 652 | 39 | 93% | name | 100 |  |  |  |  | B -Bilirubiini, vieritutkimus |  | Blood |  | Bilirubin.total [Moles/volume] in Blood |
| 5873 | b-cyp2c19 |  |  | 860 | 815 | 100% | name | 100 |  |  | N[256] |  | B -Sytokromi P450 2C19, CYP2C19-geenin alleelit *2 ja *17, DNA-tutkimus verestä |  | Blood |  | CYP2C19 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 5874 | b-cyp2d6 |  |  | 967 | 918 | 100% | name | 100 |  |  | N[281] |  | B -Sytokromi P450 2D6, CYP2D6-geenin variaatiot, DNA-tutkimus verestä |  | Blood |  | CYP2D6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 5875 | b-eosinofiilit,b-diffiosatutkimus | e9/l | e9/l | 971 | 566 | 96% | name+unit+values | 0 | [0.05, 0.09, 0.12, 0.15, 0.18, 0.21, 0.25, 0.31, 0.41] | AF[0.01,0.4] AM[0.01,0.4] | N[397];A[101] |  |  |  | Blood |  | Eosinophils [#/volume] in Blood |
| 5876 | b-erybla(19978b-erybla),osatutkimus | e9/l | e9/l | 802 | 594 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 5877 | b-erytrosyytit,poc-tutkimus | e12/l | e12/l | 584 | 151 | 100% | name+unit+values | 0 | [3.84, 4.12, 4.3, 4.45, 4.55, 4.63, 4.72, 4.84, 5.08] | AF[3.9,5.2] AM[4.3,5.7] | N[453];L[114];H[17] |  |  |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 5878 | b-fidd-vt | mg/l | mg/l | 2438 | 2239 | 73% | name+unit+values | 0.12 | [0.13, 0.16, 0.2, 0.23, 0.28, 0.33, 0.4, 0.53, 0.89] | AF[,0.5] AM[,0.5] | N[1862];A[16];H[539] |  | B -Fibriinin D-dimeerit, vieritutkimus |  | Blood |  | Fibrin D-dimer [Mass/volume] in Blood |
| 5879 | b-fidd-vt |  |  | 922 | 852 | 27% | name+values | 63.99 | [0.18, 0.25, 0.31, 0.37, 0.45, 0.58, 0.77, 1.08, 1.82] | AF[,0.5] AM[,0.5] | N[407];A[66];H[34] | ABOVE 5%, BELOW 57% | B -Fibriinin D-dimeerit, vieritutkimus |  | Blood |  | Fibrin D-dimer [Mass/volume] in Blood |
| 5880 | b-fii-d |  |  | 8081 | 7264 | 98% | name | 100 |  |  | N[1797] | NEG <1% | B -Protrombiinigeeni, DNA-tutkimus |  | Blood | DNA test | Coagulation factor II gene mutation analysis in Blood or Tissue by Molecular genetics method |
| 5881 | b-fv-d |  |  | 8543 | 7685 | 98% | name | 100 |  |  | N[1925];A[13] | NEG <1% | B -Hyytymistekijä V geeni, DNA-tutkimus |  | Blood | DNA test | Coagulation factor V gene mutation analysis in Blood or Tissue by Molecular genetics method |
| 5882 | b-hemok-d |  |  | 684 | 658 | 91% | name | 100 |  |  | N[31] | POS 7%, NEG 10% | B -Hemokromatoosi, DNA-tutkimus |  | Blood | DNA test | HFE gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 5883 | b-jak2-d |  |  | 5978 | 5608 | 98% | name | 100 |  |  | N[809];A[7] | POS 2%, NEG 12% | B -JAK2-geenin mutaatio, DNA-tutkimus |  | Blood | DNA test | JAK2 gene mutation analysis in Blood or Tissue by Molecular genetics method |
| 5884 | b-k-vt | mmol/l | mmol/l | 26997 | 4008 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4.1, 4.2, 4.3, 4.5, 4.8] | AF[3.3,4.9] AM[3.3,4.9] MF[3.3,4.9] MM[3.3,4.9] | N[24050];H[2165] |  | B -Kalium, vieritutkimus |  | Blood |  | Potassium [Moles/volume] in Blood |
| 5885 | b-krea-vt | umol/l | umol/l | 1513 | 1091 | 90% | name+unit+values | 0 | [56, 63, 69, 75, 82, 89, 100, 119, 162] |  | N[912];L[108];H[493] |  | B -Kreatiniini, vieritutkimus |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 5886 | b-lakt-d |  |  | 29057 | 27273 | 100% | name | 100 |  |  | N[5072];A[106] |  | B -Laktoosi-intoleranssi, DNA-tutkimus |  | Blood | DNA test | LCT gene mutation analysis in Blood or Tissue by Molecular genetics method |
| 5887 | b-laktoosi-intoleranssi,dna-tutkimus |  |  | 646 | 565 | 100% | name | 100 |  |  | N[53] |  |  |  | Blood |  | LCT gene mutation analysis in Blood or Tissue by Molecular genetics method |
| 5888 | b-ldlre-d |  |  | 1183 | 1141 | 100% | name | 100 |  |  | N[209];A[27] | POS 2%, NEG 47% | B -LDL-reseptorigeenin mutaatio, DNA-tutkimus |  | Blood | DNA test | LDLR gene mutation analysis in Blood or Tissue by Molecular genetics method |
| 5889 | b-leuk-vt | e9/l | e9/l | 5662 | 3607 | 97% | name+unit+values | 0 | [4.9, 5.7, 6.4, 6.9, 7.6, 8.3, 9.1, 10.3, 12.1] | AF[3.4,8.2] AM[3.4,8.2] | N[1425];A[641];L[38];H[807] |  | B -Leukosyytit, vieritutkimus |  | Blood |  | Leukocytes [#/volume] in Blood |
| 5890 | b-leukosyytit,poc-tutkimus | e9/l | e9/l | 583 | 151 | 100% | name+unit+values | 0 | [4.7, 5.4, 6.1, 6.6, 7.1, 7.7, 8.2, 8.8, 10.2] | AF[3.4,8.2] AM[3.4,8.2] | N[405] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 5891 | b-na-vt | mmol/l | mmol/l | 27007 | 4011 | 100% | name+unit+values | 0 | [131, 135, 136, 137, 139, 139, 141, 142, 144] | AF[137,145] AM[137,145] MM[137,145] | N[16728];L[8760] |  | B -Natrium, vieritutkimus |  | Blood |  | Sodium [Moles/volume] in Blood |
| 5892 | b-neutrofiili,erillistutkimuksena | e9/l | e9/l | 38236 | 5922 | 100% | name+unit+values | 0 | [1.17, 1.78, 2.31, 2.81, 3.36, 4.01, 4.82, 6, 8.33] | AF[1.5,6.7] AM[1.5,6.7] | N[26230];A[11741] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 5893 | b-neutrofiilit,b-diffiosatutkimus | e9/l | e9/l | 1017 | 600 | 100% | name+unit+values | 0 | [1.9, 2.5, 2.9, 3.4, 3.7, 4.2, 4.8, 5.5, 6.7] | AF[1.6,6.3] AM[1.6,6.3] | N[406];A[176] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 5894 | b-neutrofiilit,erillistutkimuksena | e9/l | e9/l | 1651 | 589 | 95% | name+unit+values | 0 | [2.08, 2.62, 3.1, 3.44, 3.76, 4.26, 4.86, 5.56, 7.25] | AF[1.5,6.7] AM[1.5,6.7] | N[728];A[256] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 5895 | b-neutrofiiliterillistutkimuksena | e9/l | e9/l | 564 | 153 | 53% | name+unit+values | 0 | [1.83, 2.43, 2.88, 3.3, 3.64, 4.11, 4.71, 5.55, 7.08] |  | N[269];A[108] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 5896 | b-neutrofiiliterillistutkimuksena |  |  | 508 | 288 | 47% | name+values | 0.79 | [1.86, 2.49, 2.95, 3.33, 3.76, 4.26, 4.82, 5.59, 6.72] | AF[1.5,6.7] | N[425];A[83] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 5897 | b-pvk+t,osatutkimusb-morfonosatutkimukselle |  |  | 7455 | 6469 | 100% | name | 100 |  |  | A[129] |  |  |  | Blood |  | CBC panel - Blood by Automated count |
| 5898 | b-slco1b1 |  |  | 1016 | 966 | 100% | name | 100 |  |  | N[268] |  | B -SLCO1B1-geenin c.521T>C variaatio, DNA-tutkimus |  | Blood |  | SLCO1B1 gene c.521T>C [Presence] in Blood or Tissue by Molecular genetics method |
| 5899 | b-tnt-vt |  |  | 6104 | 4888 | 96% | name+values | 97.84 | [41, 47, 51, 53, 60, 71, 86, 116, 172] |  | N[2282];A[36] | NEG <1%, BELOW 45% | B -Troponiini T, vieritutkimus |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 5900 | b-trombosyytit,poc-tutkimus | e9/l | e9/l | 585 | 151 | 100% | name+unit+values | 0 | [162, 200, 223, 239, 252, 265, 278, 296, 342] | AF[150,360] AM[150,360] | N[505];L[38];H[42] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 5901 | bm-fish |  |  | 986 | 736 | 95% | name | 100 |  |  | N[241] |  |  | Fluoresenssi in situ hybridisaatiotutkimus, virtsan solut | Bone marrow |  | Chromosome analysis [Interpretation] in Bone marrow by FISH |
| 5902 | dpyd-geeninvarianttientutkimusverestä |  |  | 555 | 529 | 100% | name | 100 |  |  | N[60] |  |  |  |  |  | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 5903 | du-immfix |  |  | 3538 | 1963 | 100% | name | 100 |  |  | N[769];A[92] |  | dU-Immunofiksaatiotutkimus |  | 24-hour urine |  | Immunofixation [Interpretation] in 24 hour Urine |
| 5904 | e-rdw(19976e-rdw),osatutkimus | % | % | 801 | 594 | 100% | name+unit+values | 0 | [12, 12, 13, 13, 13, 13, 13, 14, 15] | AF[0,15] AM[0,14] | N[735];A[66] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 5905 | hpv+nestepapa,refleksitutkimus |  |  | 969 | 951 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papilloma virus and Cervical cytology panel - Cervix |
| 5906 | ki-pad-if |  |  | 877 | 777 | 100% | name | 100 |  |  | N[26] |  | Ki-Munuainen, immunofluorenssitutkimus |  | Kidney | Immunofluorescence | Microscopic observation [Identifier] in Kidney by Immunofluorescence |
| 5907 | kolesteroli/lipiditosatutkimus | mmol/l | mmol/l | 1181 | 890 | 100% | name+unit+values | 0 | [3.6, 4, 4.3, 4.6, 4.8, 5.1, 5.3, 5.7, 6.2] |  | N[651];A[530] |  |  |  |  |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 5908 | kudosnäyte,immunohistokemiallinentutkimus |  |  | 1436 | 1062 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Tissue by Immune stain |
| 5909 | p-bil-vt | umol/l | umol/l | 697 | 139 | 5% | name+unit+values | 0 | [21, 23, 26, 29, 34, 40, 50, 65, 103] | AM[,20] | N[41];H[656] |  |  | Bilirubiini, vieritutkimus | Plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 5910 | p-bil-vt |  |  | 12296 | 4791 | 95% | name | 100 |  | AF[,20] AM[,20] MF[,20] MM[,20] | N[7701] | BELOW 100% |  | Bilirubiini, vieritutkimus | Plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 5911 | p-fidd-vt | mg/l | mg/l | 624 | 504 | 71% | name+unit+values | 0.8 | [0.16, 0.2, 0.3, 0.35, 0.4, 0.5, 0.7, 1.1, 2] |  | N[57];A[246] |  |  | Fibriinin D-dimeerit, vieritutkimus | Plasma |  | Fibrin D-dimer [Mass/volume] in Serum or Plasma |
| 5912 | p-k-vt | 1 | 1 | 1467 | 762 | 40% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.8, 3.9, 4, 4.2, 4.3, 4.5] | AF[3.5,4.8] AM[3.5,4.8] | N[344];A[171] |  |  | Kalium, vieritutkimus | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 5913 | p-k-vt | mmol/l | mmol/l | 2213 | 1106 | 60% | name+unit+values | 0.05 | [3.4, 3.6, 3.8, 3.9, 4, 4, 4.2, 4.3, 4.5] | AF[3.5,4.8] AM[3.5,4.8] | N[157];A[256] |  |  | Kalium, vieritutkimus | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 5914 | p-krea-vt | umol/l | umol/l | 2816 | 1388 | 76% | name+unit+values | 0 | [50, 58, 64, 69, 75, 82, 91, 104, 137] |  | N[127];A[542] |  |  | Kreatiniini, vieritutkimus | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 5915 | p-krea-vt |  |  | 776 | 332 | 21% | name+values | 3.35 | [53, 61, 70, 77, 84, 93, 105, 122, 153] | AF[50,90] AM[60,100] | N[167];A[257] | BELOW 1% |  | Kreatiniini, vieritutkimus | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 5916 | p-na-vt | mmol/l | mmol/l | 2863 | 1393 | 78% | name+unit+values | 0.03 | [134, 137, 138, 139, 140, 141, 142, 143, 144] | AF[137,144] AM[137,144] | N[130];A[698] |  |  | Natrium, vieritutkimus | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 5917 | p-na-vt |  |  | 767 | 323 | 21% | name+values | 1.56 | [132, 135, 136, 138, 139, 140, 141, 142, 144] | AF[137,144] AM[137,144] | N[262];A[189] |  |  | Natrium, vieritutkimus | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 5918 | p-tnt-vt | ng/l | ng/l | 1259 | 601 | 13% | name+unit+values | 0.16 | [43, 46, 49, 54, 59, 69, 90, 124, 233] | AF[0,50] AM[0,50] | N[25];A[832] |  |  | Troponiini T, vieritutkimus | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 5919 | p-tnt-vt |  |  | 8733 | 4922 | 87% | name | 99.43 |  | AF[0,50] AM[0,50] | N[859];A[25] | NEG 1%, ABOVE <1%, BELOW 98% |  | Troponiini T, vieritutkimus | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 5920 | p-troponiinit,pikatutkimus |  |  | 1309 | 938 | 88% | name | 100 |  | AF[,50] AM[,50] | N[1086] | BELOW 99% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 5921 | p-troponiinit,vieritesti |  |  | 753 | 539 | 87% | name | 100 |  |  |  | BELOW 100% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 5922 | pt-gfreepinosatutkimus |  |  | 1055 | 589 | 100% | name+values | 0.09 | [67, 75, 81, 85, 90, 94, 97, 101, 109] |  | N[800] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 5923 | s-c-def |  |  | 1432 | 1041 | 100% | name | 100 |  |  | N[298] |  | S -Komplementti, puutostutkimus |  | Serum |  | Complement [Interpretation] in Serum |
| 5924 | s-immfix |  |  | 15667 | 9229 | 98% | name | 100 |  |  | N[1800];A[385] |  | S -Immunofiksaatiotutkimus |  | Serum |  | Immunofixation [Interpretation] in Serum or Plasma |
| 5925 | s-immunofiksaatiotutkimus |  |  | 730 | 545 | 100% | name | 100 |  |  | N[23];A[31] |  |  |  | Serum |  | Immunofixation [Interpretation] in Serum or Plasma |
| 5926 | sk-pad-if |  |  | 4781 | 4152 | 100% | name | 100 |  |  | N[627] |  | Sk-Iho, immunofluoresenssitutkimus |  | Skin | Immunofluorescence | Microscopic observation [Identifier] in Skin by Immunofluorescence |
| 5927 | troponiinit,pikatesti,veri |  |  | 722 | 583 | 93% | name | 100 |  |  | N[19] | BELOW 96% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Blood |
| 5928 | ts-fnab |  |  | 14331 | 11252 | 100% | name | 100 |  |  | N[1461];A[65];AA[461] |  | Ts-Ohutneulabiopsiatutkimus |  | Tissue |  | Microscopic observation [Identifier] in Fine needle aspirate |
| 5929 | ts-her2ish |  |  | 2114 | 1896 | 100% | name | 100 |  |  | N[419];A[34];AA[200] |  | Ts-HER-2, onkogeeni, ISH-tutkimus |  | Tissue |  | ERBB2 gene amplification [Presence] in Tissue by In situ hybridization |
| 5930 | ts-pad-ih |  |  | 55374 | 38080 | 100% | name | 100 |  |  | N[3111];A[672];AA[2933] |  | Ts-Kudosnäyte, immunohistokemiallinen tutkimus |  | Tissue | Immunohistochemical | Microscopic observation [Identifier] in Tissue by Immune stain |
| 5931 | ts-pad-ish |  |  | 3756 | 3047 | 100% | name | 100 |  |  | N[195];A[17];AA[258] |  | Ts-Kudosnäyte, in situ-hybridisaatiotutkimus |  | Tissue | In situ hybridization | Microscopic observation [Identifier] in Tissue by In situ hybridization |
| 5932 | ts-padpika |  |  | 8358 | 6912 | 100% | name | 100 |  |  | N[1354];A[24];AA[737] |  | Ts-Kudoksen pikaleiketutkimus |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Frozen section |
| 5933 | ts-res |  |  | 1362 | 1142 | 100% | name | 100 |  |  |  |  | Ts-Reseptoritutkimus |  | Tissue |  | Estrogen and Progesterone receptor [Interpretation] in Tissue by Immune stain |
| 5934 | tyreotropiinirefleksointitutkimus |  |  | 2354 | 2038 | 100% | name | 100 |  |  | N[2354] |  |  |  |  |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 5935 | u-immfix |  |  | 3801 | 2298 | 100% | name | 100 |  |  | N[147];A[16] |  | U -Immunofiksaatiotutkimus |  | Urine |  | Immunofixation [Interpretation] in Urine |

