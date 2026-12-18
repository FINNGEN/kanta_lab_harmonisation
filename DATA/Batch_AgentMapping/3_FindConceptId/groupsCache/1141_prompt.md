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
Here is group 1141.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3016417 | Amylase.pancreatic [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 13,270 |
| 3005685 | Amylase.salivary [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 6,430 |
| 3007463 | Buprenorphine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 3,135,670 |
| 3028300 | Cannabinoids [Presence] in Urine | LOINC | TRUE |  | 1.000 | 647,870 |
| 3012413 | Glucose [Moles/volume] in Serum or Plasma --2 hours post meal | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,972,810 |
| 3010600 | Phosphate [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 9,370 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 1.000 | 0 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3046279 | Procalcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 3,378,780 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,018,420 |
| 3019396 | Amylase.pancreatic [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 1.000 | 0 |
| 3030458 | Arsenic.inorganic [Moles/volume] in Urine | LOINC | TRUE | umol/L | 1.000 | 0 |
| 40758926 | cycloSPORINE [Mass/volume] in Blood by LC/MS/MS | LOINC | TRUE | ug/L | 1.000 | 18,700 |
| 3033836 | Magnesium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 312,000 |
| 3018363 | Organic acids [Presence] in Urine | LOINC | TRUE |  | 1.000 | 13,740 |
| 21491252 | Selenium [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 0 |
| 44786754 | Tacrolimus [Mass/volume] in Blood by LC/MS/MS | LOINC | TRUE | ug/L | 1.000 | 328,140 |
| 46236367 | Glucose [Moles/volume] in Serum, Plasma or Blood --2 hours post meal | LOINC | TRUE | mmol/L | 0.987 | 0 |
| 3043849 | Epstein Barr virus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.977 | 6,480 |
| 1001833 | Epstein Barr virus DNA [Units/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.973 | 0 |
| 40759040 | C peptide [Moles/volume] in Serum or Plasma --post meal | LOINC | TRUE | nmol/L | 0.971 | 0 |
| 3032836 | C peptide [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | nmol/L | 0.964 | 0 |
| 648227 | cycloSPORINE [Moles/volume] in Blood by LC/MS/MS | LOINC | FALSE |  | 0.964 | 0 |
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 0.963 | 0 |
| 3027923 | C peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.961 | 25,620 |
| 3040659 | Glucose [Moles/volume] in Serum or Plasma --1 hour post meal | LOINC | TRUE | mmol/L | 0.960 | 0 |
| 649459 | Epstein Barr virus DNA [log units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | FALSE |  | 0.959 | 0 |
| 3021916 | Phosphate [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.955 | 1,320 |
| 3016701 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mmol/L | 0.955 | 13,640 |
| 3009154 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 100 g glucose PO | LOINC | TRUE | mmol/L | 0.955 | 0 |
| 1001594 | Epstein Barr virus DNA [log units/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.954 | 0 |
| 3042995 | Glucose [Moles/volume] in Serum or Plasma --1.5 hours post meal | LOINC | TRUE | mmol/L | 0.953 | 3,350 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.951 | 38,655,570 |
| 648911 | Epstein Barr virus DNA [Units/volume] (viral load) in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.950 | 0 |
| 3016771 | Amylase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.949 | 7,957,750 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.948 | 2,507,330 |
| 3017538 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 75 g glucose PO | LOINC | TRUE | mmol/L | 0.948 | 17,160 |
| 3021737 | Glucose [Mass/volume] in Serum or Plasma --2 hours post meal | LOINC | TRUE | mg/L | 0.948 | 527,660 |
| 3041930 | Glucose [Moles/volume] in Serum or Plasma --post meal | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 3013494 | Arsenic.inorganic [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.944 | 9,630 |
| 3026250 | Tacrolimus [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.943 | 1,049,950 |
| 3050079 | Epstein Barr virus DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.942 | 86,920 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 3041509 | Phosphate [Moles/time] in 12 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.940 | 0 |
| 3049479 | C peptide [Moles/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | nmol/L | 0.939 | 0 |
| 3037329 | Epstein Barr virus DNA [#/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.938 | 101,270 |
| 44786753 | Tacrolimus [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ug/L | 0.937 | 130,800 |
| 3052141 | Buprenorphine+Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.937 | 132,200 |
| 3018913 | Phosphate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.934 | 0 |
| 40758510 | Glucose [Moles/volume] in Serum or Plasma --2.5 hours post 75 g glucose PO | LOINC | TRUE | mmol/L | 0.933 | 0 |
| 3013480 | cycloSPORINE [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ug/L | 0.933 | 57,870 |
| 36659861 | C peptide [Mass/volume] in Serum or Plasma --1 hour post meal | LOINC | TRUE | ug/L | 0.932 | 0 |
| 649109 | Epstein Barr virus DNA [log units/volume] (viral load) in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.932 | 0 |
| 3048845 | C peptide [Moles/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | nmol/L | 0.932 | 0 |
| 1761893 | Epstein Barr virus DNA [Log #/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.931 | 0 |
| 3032333 | Phosphate [Mass or Moles] in 24 hour Urine | LOINC | TRUE |  | 0.931 | 0 |
| 3017315 | Amylase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.930 | 26,340 |
| 3007771 | Amphetamines [Presence] in Specimen | LOINC | TRUE |  | 0.930 | 51,190 |
| 3008724 | Arsenic [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.929 | 0 |
| 44817130 | Procalcitonin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.929 | 412,750 |
| 36660342 | C peptide [Mass/volume] in Serum or Plasma --2 hours post meal | LOINC | TRUE | ug/L | 0.928 | 0 |
| 1761344 | Epstein Barr virus DNA [Log #/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.928 | 0 |
| 1988947 | Procalcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.927 | 0 |
| 647628 | Cannabinoids synthetic [Presence] in Urine | LOINC | FALSE |  | 0.926 | 0 |
| 3012636 | Phosphate [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.926 | 142,950 |
| 3030540 | Arsenic organic [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.925 | 0 |
| 40759039 | C peptide [Mass/volume] in Serum or Plasma --post meal | LOINC | TRUE | ug/L | 0.925 | 0 |
| 3010375 | cycloSPORINE [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.923 | 293,940 |
| 46236951 | Amylase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.923 | 25,350 |
| 40761606 | C peptide [Moles/volume] in Serum or Plasma --2.5 hours post dose glucose | LOINC | TRUE | nmol/L | 0.922 | 0 |
| 648404 | Procalcitonin [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.922 | 0 |
| 3051746 | C peptide [Moles/volume] in Serum or Plasma --1.5 hours post dose glucose | LOINC | TRUE | nmol/L | 0.919 | 0 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.919 | 3,040,140 |
| 3040711 | Drugs identified in Urine | LOINC | TRUE |  | 0.916 | 700,180 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 59,780 |
| 3035364 | C peptide [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ug/L | 0.915 | 15,970 |
| 36660116 | C peptide [Mass/volume] in Serum or Plasma --2.5 hours post meal | LOINC | TRUE | ug/L | 0.914 | 0 |
| 3023022 | Amphetaminil [Presence] in Urine | LOINC | TRUE |  | 0.911 | 0 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.911 | 71,900 |
| 1001926 | Buprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.911 | 30,570 |
| 36660331 | C peptide [Mass/volume] in Serum or Plasma --1.5 hours post meal | LOINC | TRUE | ug/L | 0.910 | 0 |
| 3014729 | Amylase.P1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.909 | 0 |
| 3047586 | C peptide [Moles/volume] in Serum or Plasma --1 hour post XXX challenge | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3010015 | Selenium [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.909 | 0 |
| 3049810 | C peptide [Moles/volume] in Serum or Plasma --1 minute post dose glucose | LOINC | TRUE | nmol/L | 0.908 | 0 |
| 46236053 | Tacrolimus [Mass/volume] in Blood --trough | LOINC | TRUE | ug/L | 0.908 | 210,520 |
| 3051148 | C peptide [Moles/volume] in Serum or Plasma --2 hours post XXX challenge | LOINC | TRUE | nmol/L | 0.906 | 0 |
| 3030977 | Arsenic.inorganic [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.906 | 0 |
| 3011306 | Selenium [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.906 | 10,440 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 649327 | Procalcitonin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.905 | 0 |
| 3031400 | Arsenic.inorganic [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.905 | 1,320 |
| 3052723 | C peptide [Moles/volume] in Serum or Plasma --1.5 hours post XXX challenge | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3006932 | Cannabinoids [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.905 | 20,704,000 |
| 3014603 | Buprenorphine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.903 | 745,350 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.902 | 16,525,740 |
| 3020219 | cycloSPORINE+Metabolites [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.902 | 8,390 |
| 3046310 | Tacrolimus [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.901 | 245,740 |
| 3013120 | Amphetamines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.901 | 44,050 |
| 3048375 | C peptide [Moles/volume] in Serum or Plasma --2.5 hours post XXX challenge | LOINC | TRUE | nmol/L | 0.901 | 0 |
| 40761619 | C peptide [Moles/volume] in Serum or Plasma --5 hours post dose glucose | LOINC | TRUE | nmol/L | 0.900 | 0 |
| 40761617 | C peptide [Moles/volume] in Serum or Plasma --4 hours post dose glucose | LOINC | TRUE | nmol/L | 0.900 | 0 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.899 | 83,690 |
| 3048544 | cycloSPORINE [Mass/volume] in Blood by Immunoassay --trough | LOINC | TRUE | ug/L | 0.898 | 0 |
| 3016625 | Amylase S1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.898 | 0 |
| 3009039 | Amylase.P2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.897 | 0 |
| 3045767 | Arsenic [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.897 | 0 |
| 3050109 | C peptide [Moles/volume] in Serum or Plasma --5 minutes post dose glucose | LOINC | TRUE | nmol/L | 0.896 | 0 |
| 40762260 | Phosphate [Moles/time] in 24 hour Stool | LOINC | TRUE | mmol/(24.h) | 0.896 | 0 |
| 42529563 | Testosterone [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.896 | 0 |
| 37020504 | Tacrolimus [Mass/volume] in Blood --2 hours post dose | LOINC | TRUE | ug/L | 0.895 | 0 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.895 | 634,720 |
| 3053233 | C peptide [Moles/volume] in Serum or Plasma --10 minutes post dose glucose | LOINC | TRUE | nmol/L | 0.894 | 0 |
| 3006363 | Amphetamines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.894 | 633,900 |
| 3023596 | Amphetamines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.894 | 8,191,070 |
| 3014310 | Cannabinoids [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.894 | 576,000 |
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.893 | 67,010 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.893 | 0 |
| 1092223 | Testosterone [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ng/L | 0.893 | 0 |
| 36660548 | C peptide [Mass/volume] in Serum or Plasma --5 hours post meal | LOINC | TRUE | ug/L | 0.893 | 0 |
| 36032133 | Arsenic.inorganic+methylated [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.893 | 0 |
| 37020008 | Tacrolimus [Mass/volume] in Blood --4 hours post dose | LOINC | TRUE | ug/L | 0.893 | 0 |
| 3042505 | cycloSPORINE [Mass/volume] in Blood --trough | LOINC | TRUE | ug/L | 0.892 | 157,500 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.892 | 25,430,930 |
| 3025776 | Phosphate [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.892 | 23,340 |
| 21491675 | cycloSPORINE [Moles/volume] in Blood by Immunoassay | LOINC | TRUE | nmol/L | 0.891 | 0 |
| 37020499 | Tacrolimus [Mass/volume] in Blood --1 hour post dose | LOINC | TRUE | ug/L | 0.891 | 0 |
| 645171 | Arsenic.inorganic [Measurement] in Urine | LOINC | FALSE |  | 0.890 | 0 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.890 | 1,516,890 |
| 3035048 | Amphetamines [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.889 | 0 |
| 3006916 | Magnesium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.888 | 1,512,470 |
| 3004155 | Amylase S2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.888 | 0 |
| 3010084 | C peptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.888 | 510,920 |
| 40771878 | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting | LOINC | TRUE | U/L | 0.888 | 0 |
| 3039627 | Selenium [Moles/volume] in Red Blood Cells | LOINC | TRUE | umol/L | 0.888 | 0 |
| 3018950 | cycloSPORINE [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.888 | 31,440 |
| 3015877 | Amylase.P3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.888 | 0 |
| 3006459 | Amphetamines [Presence] in Stool | LOINC | TRUE |  | 0.887 | 3,250 |
| 647935 | Buprenorphine [Measurement] in Urine | LOINC | FALSE |  | 0.887 | 0 |
| 646979 | Cannabinoids [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 3010612 | cycloSPORINE [Mass/volume] in Serum | LOINC | TRUE |  | 0.886 | 7,920 |
| 3019121 | Opiates [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.885 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.885 | 421,865,550 |
| 3023562 | Opiates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.883 | 1,023,680 |
| 3012095 | Magnesium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.882 | 4,765,280 |
| 3028064 | Tetrahydrocannabinol [Presence] in Urine | LOINC | TRUE |  | 0.882 | 1,599,510 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 62,320 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3032482 | Selenium [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.881 | 0 |
| 648411 | Organic acids [Measurement] in Urine | LOINC | FALSE |  | 0.880 | 0 |
| 37209008 | Tacrolimus mass concentration in whole blood | SNOMED | TRUE |  | 0.879 | 0 |
| 3026895 | Opiates [Presence] in Stool | LOINC | TRUE |  | 0.879 | 0 |
| 3007236 | Organic acids [Mass/volume] in Urine | LOINC | TRUE |  | 0.879 | 2,850 |
| 3001415 | Amylase [Enzymatic activity/volume] in 24 hour Urine | LOINC | TRUE | U/L | 0.878 | 0 |
| 36031403 | Arsenic.inorganic+methylated [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.877 | 0 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.877 | 0 |
| 645222 | Tacrolimus [Measurement] in Blood | LOINC | FALSE |  | 0.877 | 0 |
| 3030808 | C peptide [Moles/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | nmol/L | 0.876 | 0 |
| 3029605 | C peptide [Moles/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | nmol/L | 0.875 | 0 |
| 3037955 | Cannabinoids [Presence] in Blood | LOINC | TRUE |  | 0.875 | 4,140 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.875 | 13,290 |
| 37161966 | Procalcitonin mass concentration in serum | SNOMED | TRUE |  | 0.874 | 0 |
| 3014977 | Organic acids [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.873 | 5,780 |
| 3050769 | C peptide [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | nmol/L | 0.873 | 0 |
| 3030298 | C peptide [Moles/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | nmol/L | 0.873 | 0 |
| 40761460 | Buprenorphine+Norbuprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.872 | 19,000 |
| 3048601 | Amylase.pancreatic [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.872 | 6,020 |
| 1092378 | Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.869 | 0 |
| 3022229 | Phosphate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.869 | 16,340 |
| 3029593 | C peptide [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | nmol/L | 0.869 | 0 |
| 647067 | Opiates [Measurement] in Urine | LOINC | FALSE |  | 0.869 | 0 |
| 3027772 | Cannabinoids [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 55,780 |
| 42529510 | Buprenorphine [Presence] in Specimen by Screen method | LOINC | TRUE |  | 0.869 | 39,530 |
| 43533388 | Cannabinoids [Presence] in Urine by Screen method >50 ng/mL | LOINC | TRUE |  | 0.867 | 371,900 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.867 | 0 |
| 37168951 | Procalcitonin mass concentration in plasma | SNOMED | TRUE |  | 0.866 | 0 |
| 37172549 | Phosphate molar concentration in 24h urine | SNOMED | TRUE |  | 0.866 | 0 |
| 42868626 | Cannabinoids [Presence] in Urine by Screen method >20 ng/mL | LOINC | TRUE |  | 0.865 | 35,110 |
| 21493398 | Phosphate [Moles/volume] in Urine collected for unspecified duration | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 3015711 | Magnesium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.865 | 18,910 |
| 3030780 | C peptide [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | nmol/L | 0.864 | 0 |
| 1469855 | Buprenorphine [Presence] in Hair | LOINC | TRUE |  | 0.863 | 0 |
| 3040995 | Amylase [Enzymatic activity/volume] in 12 hour Urine | LOINC | TRUE | U/L | 0.863 | 0 |
| 3011639 | Organic acids [Units/volume] in Urine | LOINC | TRUE |  | 0.860 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3049056 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.859 | 12,020 |
| 3001858 | Opiates [Presence] in Meconium | LOINC | TRUE |  | 0.859 | 5,960 |
| 3036705 | Amylase [Enzymatic activity/volume] in 2 hour Urine | LOINC | TRUE | U/L | 0.855 | 0 |
| 40771901 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript/control transcript (International Scale) [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.855 | 41,100 |
| 3052060 | C peptide [Moles/volume] in Serum or Plasma --5 minutes pre dose glucose | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.853 | 295,160 |
| 3039381 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.852 | 25,960 |
| 3001272 | Opiates [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.852 | 0 |
| 3042391 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.852 | 28,840 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.852 | 1,614,860 |
| 1175818 | Buprenorphine-3-glucuronide [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.851 | 3,480 |
| 3041559 | t(9;22)(q34.1;q11)(ABL1,BCR) b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.851 | 25,960 |
| 3008455 | Magnesium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.850 | 24,230 |
| 37160873 | Selenium molar concentration in whole blood | SNOMED | TRUE |  | 0.847 | 0 |
| 3003458 | Phosphate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.846 | 2,606,590 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 40758277 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.842 | 11,600 |
| 3024232 | Phosphate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.842 | 357,330 |
| 3029271 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.840 | 3,090 |
| 42529564 | Testosterone [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.840 | 16,310 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.838 | 0 |
| 1450376 | Amylase enzyme activity in urine | SNOMED | TRUE |  | 0.837 | 0 |
| 3011288 | Drugs identified in Urine by Screen method Nominal | LOINC | TRUE |  | 0.836 | 817,190 |
| 40758648 | Testosterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.835 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.835 | 0 |
| 3025665 | Magnesium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.833 | 7,170 |
| 37473899 | Testosterone molar concentration in serum by mass spectrometry | SNOMED | FALSE |  | 0.833 | 0 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.833 | 0 |
| 3040652 | Amylase [Units/volume] in 24 hour Urine | LOINC | TRUE | [dye'U] | 0.832 | 0 |
| 3020579 | Amylase [Enzymatic activity/time] in 24 hour Urine | LOINC | TRUE | U/(24.h) | 0.830 | 66,140 |
| 3010989 | Calcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.830 | 111,180 |
| 3018301 | Testosterone Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.829 | 32,580 |
| 3017400 | Magnesium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.825 | 5,780 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.824 | 0 |
| 3030613 | Organic acids pattern [Interpretation] in Urine | LOINC | TRUE |  | 0.822 | 5,220 |
| 3019652 | Selenium [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.822 | 47,590 |
| 3008893 | Testosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.822 | 6,572,560 |
| 4232336 | Drug of abuse screen | SNOMED | TRUE |  | 0.822 | 0 |
| 3026160 | Phosphate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.821 | 0 |
| 42868713 | Testosterone [Moles/volume] in Serum or Plasma by Detection limit <= 3.47 pmol/L | LOINC | TRUE | pmol/L | 0.819 | 0 |
| 3042009 | Drugs identified in Urine by Confirmatory method | LOINC | TRUE |  | 0.819 | 340,180 |
| 37393836 | Urine organic acids | SNOMED | TRUE |  | 0.817 | 0 |
| 3036664 | Testosterone Free [Moles/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | pmol/L | 0.816 | 7,350 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.815 | 0 |
| 37172764 | Magnesium molar concentration in blood | SNOMED | TRUE |  | 0.815 | 0 |
| 3039866 | Selenium [Moles/mass] in Tissue | LOINC | TRUE | umol/kg | 0.813 | 0 |
| 42868452 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.811 | 0 |
| 3035960 | Phosphate [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.811 | 0 |
| 3013590 | Selenium [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.810 | 0 |
| 40771902 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript/control transcript (International Scale) in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.810 | 6,700 |
| 37155453 | Selenium molar concentration in serum | SNOMED | TRUE |  | 0.808 | 0 |
| 3031434 | Drugs identified in Body fluid | LOINC | TRUE |  | 0.806 | 0 |
| 646099 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Specimen by Molecular genetics method | LOINC | FALSE |  | 0.805 | 0 |
| 3021197 | Magnesium Ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.805 | 249,540 |
| 3013294 | Phosphate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.804 | 3,840 |
| 43533595 | Magnesium Ionized [Moles/volume] in Blood by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.802 | 91,290 |
| 3965143 | Calprotectin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.795 | 0 |
| 3049233 | Organic acids panel - Urine | LOINC | TRUE |  | 0.793 | 0 |
| 3050721 | Organic acids pattern [Interpretation] in Urine Narrative | LOINC | TRUE |  | 0.788 | 2,620 |
| 3005162 | Calcium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.784 | 5,232,020 |
| 1469857 | Drugs identified in Urine by Screen method Narrative | LOINC | TRUE |  | 0.781 | 0 |
| 3036505 | Phosphoethanolamine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.781 | 0 |
| 4153273 | Urine organic acid level | SNOMED | TRUE |  | 0.776 | 0 |
| 3018840 | Calcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.774 | 0 |
| 3012534 | Drugs identified in Specimen by Screen method | LOINC | TRUE |  | 0.764 | 80,280 |
| 3043937 | Drugs identified in Specimen by Confirmatory method | LOINC | TRUE |  | 0.756 | 1,700 |
| 3013957 | Drugs identified in Tissue by Screen method | LOINC | TRUE |  | 0.755 | 0 |
| 3035709 | Drugs identified in Stool by Screen method | LOINC | TRUE |  | 0.752 | 0 |
| 3034157 | Drugs identified in Blood by Screen method Nominal | LOINC | TRUE |  | 0.737 | 306,530 |
| 4239190 | Autopsy review, consultation and report | SNOMED | TRUE |  | 0.730 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.704 | 0 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 0.671 | 0 |
| 42868488 | Positive airway pressure panel | LOINC | TRUE |  | 0.670 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.660 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.660 | 0 |
| 4313003 | Autopsy review for teaching | SNOMED | TRUE |  | 0.656 | 0 |
| 4263852 | Autopsy review for conference | SNOMED | TRUE |  | 0.654 | 0 |
| 40758294 | Paroxysmal nocturnal panel - Blood | LOINC | TRUE |  | 0.650 | 2,160 |
| 21494982 | Neurological assessment panel | LOINC | TRUE |  | 0.642 | 0 |
| 21491758 | Electroretinography (ERG) panel | LOINC | TRUE |  | 0.641 | 0 |
| 36031935 | Sedation panel NPASS | LOINC | TRUE |  | 0.638 | 0 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.638 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 43055249 | Skin assessment panel | LOINC | TRUE |  | 0.627 | 0 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.615 | 247,690 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.595 | 57,870 |
| 3007597 | Pathology report gross observation Narrative | LOINC | TRUE |  | 0.586 | 2,926,940 |
| 3025891 | Pathology report final diagnosis Narrative | LOINC | TRUE |  | 0.581 | 16,562,420 |
| 40768792 | Brain Pathology biopsy report | LOINC | TRUE |  | 0.580 | 0 |
| 40762528 | Pathologist review of results | LOINC | TRUE |  | 0.570 | 430,610 |
| 647602 | Craniocaudal length by Autopsy | LOINC | FALSE |  | 0.567 | 0 |
| 4091748 | PUVA test | SNOMED | TRUE |  | 0.511 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6345 | b-kroonisenmyeloisenleukemiankvantitatiivinenjäännöstautianalyysi |  |  | 103 | 22 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | BCR-ABL1 fusion transcript/control transcript [Ratio] in Blood by NAA with probe detection |
| 6346 | b-takrolimuusi,massaspektrometrinen | ug/l | ug/l | 3457 | 192 | 96% | name+unit+values | 0 | [4.5, 5.2, 5.7, 6.2, 6.6, 7.2, 8, 8.9, 10.4] |  |  |  |  |  | Blood |  | Tacrolimus [Mass/volume] in Blood by LC/MS/MS |
| 6347 | b-takrolimuusi,massaspektrometrinen |  |  | 148 | 64 | 4% | name | 37.84 |  |  |  | BELOW 14% |  |  | Blood |  | Tacrolimus [Mass/volume] in Blood by LC/MS/MS |
| 6348 | c-peptidi,proinsuliinin,paastonaikainen | nmol/l | nmol/l | 149 | 116 | 94% | name+unit+values | 0 | [0.38, 0.57, 0.66, 0.8, 0.97, 1.06, 1.18, 1.28, 1.76] |  | A[32] |  |  |  |  |  | C-peptide [Moles/volume] in Serum or Plasma --fasting |
| 6349 | du-pi | mmol | mmol | 629 | 488 | 84% | name+unit+values | 0.16 | [14, 19.6, 22.8, 26.8, 30, 33.3, 37.9, 43.4, 51.8] | AF[20,50] AM[20,50] | N[100];A[147];L[43];H[13] |  | dU-Fosfaatti, epäorgaaninen |  | 24-hour urine |  | Phosphate [Moles/time] in 24 hour Urine |
| 6350 | du-pi |  |  | 122 | 108 | 16% | name | 75.41 |  |  | A[11] |  | dU-Fosfaatti, epäorgaaninen |  | 24-hour urine |  | Phosphate [Moles/time] in 24 hour Urine |
| 6351 | epstein-barrvirus(ebv),nhkvantitatiivinen,plasmasta |  |  | 318 | 93 | 91% | name | 100 |  |  |  |  |  |  |  |  | Epstein Barr virus DNA [Units/volume] (Viral load) in Plasma by NAA with probe detection |
| 6352 | fosfori,kokoveren | mmol/l | mmol/l | 308 | 248 | 100% | name+unit+values | 0 | [10.8, 11.1, 11.4, 11.7, 12, 12.2, 12.5, 12.8, 13.2] |  | N[308] |  |  |  |  |  | Phosphorus [Moles/volume] in Blood |
| 6353 | huumeseulonta,kvalitatiivinen,virtsasta |  |  | 216 | 100 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drugs of abuse screen panel - Urine |
| 6354 | kalium,kokoveren | mmol/l | mmol/l | 310 | 251 | 100% | name+unit+values | 0 | [39.2, 41.3, 42.4, 43.9, 45, 45.8, 46.8, 48.1, 49.8] |  | N[310] |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 6355 | magnesium,kokoveren | mmol/l | mmol/l | 317 | 257 | 100% | name+unit+values | 0 | [1.33, 1.39, 1.44, 1.48, 1.5, 1.53, 1.57, 1.62, 1.69] |  | N[317] |  |  |  |  |  | Magnesium [Moles/volume] in Blood |
| 6356 | p-c-pept | nmol/l | nmol/l | 1625 | 793 | 77% | name+unit+values | 0 | [0.39, 0.63, 0.83, 1.1, 1.4, 1.7, 2.25, 2.8, 3.8] | AF[0.3,0.8] AM[0.3,0.8] | N[12];A[12] |  |  | C-peptidi, proinsuliinin; C-peptidi | Plasma |  | C-peptide [Moles/volume] in Serum or Plasma |
| 6357 | p-c-pept |  |  | 485 | 369 | 23% | name+values | 20.21 | [0.39, 0.59, 0.76, 0.95, 1.2, 1.5, 1.8, 2.2, 3] |  |  | BELOW 3% |  | C-peptidi, proinsuliinin; C-peptidi | Plasma |  | C-peptide [Moles/volume] in Serum or Plasma |
| 6358 | p-c-pepta | nmol/l | nmol/l | 2173 | 1610 | 93% | name+unit+values | 0.83 | [0.58, 0.8, 1.02, 1.23, 1.43, 1.7, 1.99, 2.4, 3.11] | AF[0.7,1.6] AM[0.7,1.6] | N[144];A[975];L[26];H[102] |  | P -C-peptidi, proinsuliinin, aterianjälkeinen |  | Plasma |  | C-peptide [Moles/volume] in Serum or Plasma --post meal |
| 6359 | p-c-pepta |  |  | 172 | 151 | 7% | name+values | 56.4 | [0.38, 0.65, 0.95, 1.6, 1.73, 1.91, 2.21, 2.66, 3.74] | AF[0.7,1.6] AM[0.7,1.6] | A[104] | BELOW 24% | P -C-peptidi, proinsuliinin, aterianjälkeinen |  | Plasma |  | C-peptide [Moles/volume] in Serum or Plasma --post meal |
| 6360 | p-glukoosi,2tuntiaaterianjälkeen | mmol/l | mmol/l | 229 | 210 | 100% | name+unit+values | 0 | [5.9, 7.2, 9, 10.1, 11.2, 12.4, 14.5, 15.7, 19.1] |  |  |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post meal |
| 6361 | p-prokalsitoniini,kvantitatiivinen | ug/l | ug/l | 245 | 183 | 93% | name+unit+values | 0 | [0.09, 0.13, 0.18, 0.27, 0.4, 0.61, 0.99, 2, 8.7] |  |  |  |  |  | Plasma |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 6362 | pt-obduktio,aikuinen |  |  | 116 | 88 | 100% | name | 100 |  |  | N[12];A[8] |  |  |  | Patient |  | Autopsy report |
| 6363 | pt-poamlm1 |  |  | 236 | 233 | 100% | name | 100 |  |  |  |  | Pt-Yöpolygrafia, ambulatorinen, jalkaliikerekisteröinnein |  | Patient |  | Polysomnography panel |
| 6364 | pt-pol |  |  | 125 | 118 | 100% | name | 100 |  |  |  |  | Pt-Yöpolygrafia unilaboratoriossa |  | Patient |  | Polysomnography panel |
| 6365 | pt-psg |  |  | 462 | 432 | 100% | name | 100 |  |  |  |  | Pt-Unipolygrafia unilaboratoriossa |  | Patient |  | Polysomnography panel |
| 6366 | pt-psg-amb |  |  | 335 | 319 | 100% | name | 100 |  |  | N[6] |  | Pt-Unipolygrafia, ambulatorinen |  | Patient |  | Polysomnography panel |
| 6367 | pt-yöpolygrafia |  |  | 390 | 380 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Polysomnography panel |
| 6368 | pt-yöpolygrafia,ambulatorinen |  |  | 163 | 160 | 100% | name | 100 |  |  | N[36] |  |  |  | Patient |  | Polysomnography panel |
| 6369 | pt-yöpolygrafia,ambulatorinen,jalkaliikerekisteröinnein |  |  | 159 | 124 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Polysomnography panel |
| 6370 | pt-yöpolygrafia,suppea,ambulatorinen |  |  | 215 | 205 | 100% | name | 100 |  |  | N[40] |  |  |  | Patient |  | Sleep study panel |
| 6371 | s-amylp | u/l | u/l | 303 | 271 | 82% | name+unit+values | 0 | [15, 20, 26, 30, 36, 43, 54, 69, 142] | AF[13,53] AM[13,53] | N[73];A[84];H[15] |  | S -Amylaasi, haimaperäinen |  | Serum |  | Amylase.pancreatic [Enzymatic activity/volume] in Serum or Plasma |
| 6372 | s-amyls | u/l | u/l | 278 | 250 | 82% | name+unit+values | 0 | [13, 19, 24, 29, 35, 45, 68, 82, 121] | AF[18,65] AM[18,65] | N[61];A[92];L[8];H[14] |  | S -Amylaasi, sylkiperäinen |  | Serum |  | Amylase.salivary [Enzymatic activity/volume] in Serum or Plasma |
| 6373 | s-c-peptidi,proinsuliinin,aterianjälkeen | nmol/l | nmol/l | 106 | 95 | 95% | name+unit+values | 0 | [0.32, 0.57, 0.73, 0.88, 1.07, 1.25, 1.52, 1.78, 2.44] |  | A[51] |  |  |  | Serum |  | C-peptide [Moles/volume] in Serum or Plasma --post meal |
| 6374 | s-c-peptidi1haterianjälkeen | nmol/l | nmol/l | 274 | 245 | 96% | name+unit+values | 0 | [0.5, 0.7, 1, 1.2, 1.4, 1.6, 1.9, 2.3, 3.1] | AF[0.7,1.6] AM[0.7,1.6] | N[22];A[23];L[35];H[98] |  |  |  | Serum |  | C-peptide [Moles/volume] in Serum or Plasma --1 hour post meal |
| 6375 | s-c-peptidiaterianjälkeen | nmol/l | nmol/l | 334 | 300 | 100% | name+unit+values | 0 | [0.4, 0.7, 0.9, 1, 1.2, 1.5, 1.8, 2.3, 2.7] | AF[0.7,1.6] AM[0.7,1.6] | N[86];A[38];L[48];H[90] |  |  |  | Serum |  | C-peptide [Moles/volume] in Serum or Plasma --post meal |
| 6376 | s-c-peptidikaksituntiaaterianjälkeen | nmol/l | nmol/l | 131 | 117 | 90% | name+unit+values | 0 | [0.26, 0.52, 0.72, 0.95, 1.14, 1.26, 1.4, 1.74, 2.17] |  | N[11];A[60];L[6] |  |  |  | Serum |  | C-peptide [Moles/volume] in Serum or Plasma --2 hours post meal |
| 6377 | s-testosteroni,massaspektrometrinen | nmol/l | nmol/l | 112 | 97 | 94% | name+unit+values | 0 | [0.62, 0.76, 0.94, 1.1, 1.2, 1.5, 1.7, 2.3, 6.9] |  | N[82] |  |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma by Tandem mass spectrometry |
| 6378 | s-testosteroni,massaspektrometrinen,seerumista | nmol/l | nmol/l | 193 | 167 | 85% | name+unit+values | 0 | [0.2, 0.3, 0.3, 0.4, 0.5, 0.6, 0.9, 1.3, 8.8] |  | N[17];A[62];L[45] |  |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma by Tandem mass spectrometry |
| 6379 | seleenikokoveren | umol/l | umol/l | 350 | 281 | 100% | name+unit+values | 0 | [1.7, 1.8, 1.9, 2.1, 2.2, 2.3, 2.6, 3, 3.6] |  | N[350] |  |  |  |  |  | Selenium [Moles/volume] in Blood |
| 6380 | siklosporiinia,massaspektrometrinen,veri | ug/l | ug/l | 436 | 27 | 95% | name+unit | 0 |  |  |  |  |  |  |  |  | Cyclosporine [Mass/volume] in Blood by LC/MS/MS |
| 6381 | takrolimuusi,massaspektrometrinen | ug/l | ug/l | 308 | 24 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Tacrolimus [Mass/volume] in Blood by LC/MS/MS |
| 6382 | troponiinit,kvalitatiivinen,verestä |  |  | 327 | 176 | 91% | name | 100 |  |  |  | BELOW 93% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Blood |
| 6383 | u-amfetamiini,kvalitatiivinen |  |  | 116 | 94 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Amphetamines [Presence] in Urine |
| 6384 | u-amylp | u/l | u/l | 115 | 110 | 88% | name+unit+values | 0 | [33, 46, 72, 92, 115, 174, 251, 349, 558] | AM[,380] | N[34];A[8];H[11] |  | U -Amylaasi, haimaperäinen |  | Urine |  | Amylase.pancreatic [Enzymatic activity/volume] in Urine |
| 6385 | u-as-i |  |  | 121 | 88 | 74% | name | 100 |  |  | N[8] | BELOW 50% | U -Arseeni, epäorgaaninen |  | Urine |  | Arsenic.inorganic [Moles/volume] in Urine |
| 6386 | u-buprenorfiini,kvalitatiivinen |  |  | 178 | 141 | 100% | name | 100 |  |  | N[25] | NEG 87% |  |  | Urine |  | Buprenorphine [Presence] in Urine |
| 6387 | u-huume-jalääkeainetutkimus,semikvantitatiivinen,virtsasta |  |  | 340 | 149 | 100% | name | 100 |  |  |  | NEG 18% |  |  | Urine |  | Drugs and metabolites identified in Urine |
| 6388 | u-huumeseulonta,kvalitatiivinen |  |  | 247 | 178 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Drugs of abuse screen panel - Urine |
| 6389 | u-huumeseulonta,laaja(kvalitatiivinenlc-tof-ms) |  |  | 214 | 76 | 100% | name | 100 |  |  |  | NEG 23% |  |  | Urine |  | Drugs identified in Urine by LC/MS |
| 6390 | u-kannabis,kvalitatiivinen |  |  | 124 | 100 | 100% | name | 100 |  |  |  | NEG 89% |  |  | Urine |  | Cannabinoids [Presence] in Urine |
| 6391 | u-opiaatit,kvalitatiivinen |  |  | 123 | 100 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Opiates [Presence] in Urine |
| 6392 | u-orgah |  |  | 128 | 111 | 94% | name | 100 |  |  | N[19] |  | U -Orgaaniset hapot, semikvantitatiivinen |  | Urine |  | Organic acids [Presence] in Urine |
| 6393 | unipolygrafia,suppea |  |  | 231 | 222 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sleep study panel |
| 6394 | uvb,kapeakaistainen |  |  | 172 | 10 | 100% | name | 100 |  |  |  |  |  |  |  |  | Narrowband ultraviolet B phototherapy |

