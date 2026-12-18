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
Here is group 1128.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3026493 | Urate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,228,620 |
| 3027874 | Urate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 1.000 | 27,490 |
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 24,831,800 |
| 3006576 | Bicarbonate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 9,677,810 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 1,240,060 |
| 1616794 | Bicarbonate [Moles/volume] in Central venous blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3026470 | Cobalt [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 7,880 |
| 3000620 | Complement C3 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 1,461,830 |
| 3017766 | Complement C4 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 1,555,450 |
| 3027570 | Oxalate [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 1.000 | 5,760 |
| 3025886 | Oxalate [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 1.000 | 100,770 |
| 3001218 | Citrate [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 1.000 | 99,790 |
| 3012989 | Citrate [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 0 |
| 3044336 | Cobalt [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3043323 | Complement C3 [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 1.000 | 0 |
| 3044416 | Complement C4 [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 1.000 | 0 |
| 3016426 | Methylmalonate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 615,220 |
| 1091125 | Protein.monoclonal [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 3011048 | Pyruvate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3028714 | Urate [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 3,060 |
| 3022126 | Complement C3b [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.966 | 0 |
| 40761055 | Complement C4c [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.965 | 2,670 |
| 3000581 | Complement C3c [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.964 | 12,770 |
| 3024765 | Citrate [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.959 | 0 |
| 3045207 | Oxalate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.956 | 0 |
| 40760457 | Citrate [Mass/time] in 12 hour Urine | LOINC | TRUE | mg/(24.h) | 0.954 | 0 |
| 40760489 | Oxalate [Mass/time] in 12 hour Urine | LOINC | TRUE | mg/(24.h) | 0.953 | 0 |
| 3036931 | Citrate [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.952 | 24,320 |
| 3012713 | Urate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.952 | 0 |
| 3038056 | Oxalate [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.952 | 9,480 |
| 3009799 | Methylmalonate [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.950 | 63,320 |
| 3021348 | Complement C4 [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 11,060 |
| 3044343 | Cobalt [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.943 | 0 |
| 1617100 | Bicarbonate [Moles/volume] standard in Central venous blood | LOINC | TRUE | mmol/L | 0.942 | 0 |
| 3049668 | Complement C3 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.940 | 10,100 |
| 46234781 | Complement C4 [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.940 | 0 |
| 3024085 | Cobalt [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.939 | 2,320 |
| 3007628 | Bicarbonate [Moles/volume] standard in Venous blood | LOINC | TRUE | mmol/L | 0.938 | 1,034,110 |
| 3014218 | Bicarbonate [Moles/volume] standard in Arterial blood | LOINC | TRUE | mmol/L | 0.937 | 3,062,860 |
| 3042400 | Pyruvate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.935 | 0 |
| 3045762 | Complement C3d [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.933 | 1,620 |
| 3025848 | Cobalt [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.932 | 0 |
| 3040192 | Pyruvate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.929 | 0 |
| 3004490 | Bicarbonate [Moles/volume] standard in Capillary blood | LOINC | TRUE | mmol/L | 0.929 | 0 |
| 3003458 | Phosphate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.923 | 2,606,590 |
| 3034141 | Complement C3a [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.923 | 7,860 |
| 3035201 | Calcium oxalate [Mass/time] in 24 hour Urine | LOINC | TRUE |  | 0.923 | 20,250 |
| 3021835 | Urate [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.922 | 139,910 |
| 3046135 | Complement C4 [Mass/volume] in Pericardial fluid | LOINC | TRUE | mg/L | 0.921 | 0 |
| 3037556 | Urate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.921 | 38,093,470 |
| 3015235 | Bicarbonate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.916 | 953,280 |
| 3001793 | Complement C2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.916 | 8,240 |
| 3045920 | Complement C3 [Mass/volume] in Pericardial fluid | LOINC | TRUE | mg/L | 0.916 | 0 |
| 3011069 | Methylphenidate [Presence] in Urine | LOINC | TRUE |  | 0.912 | 9,700 |
| 40763814 | Methylphenidate [Presence] in Specimen | LOINC | TRUE |  | 0.910 | 1,790 |
| 40760487 | Oxalate [Mass/volume] in 12 hour Urine | LOINC | TRUE | mg/L | 0.910 | 0 |
| 40763125 | Cobalt [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.910 | 0 |
| 40760455 | Citrate [Mass/volume] in 12 hour Urine | LOINC | TRUE | mg/L | 0.909 | 0 |
| 649040 | Complement C4 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.909 | 0 |
| 3002818 | Complement C1s [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.907 | 0 |
| 42868326 | Methylsuccinate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.905 | 0 |
| 3046299 | Protein.monoclonal [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.905 | 952,780 |
| 3017692 | Complement C5 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.904 | 1,420 |
| 3016447 | Pyruvate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.903 | 49,610 |
| 3045531 | Complement C3 and C4 panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.900 | 5,670 |
| 40760456 | Citrate [Mass/volume] in 2 hour Urine | LOINC | TRUE | mg/L | 0.900 | 0 |
| 40760488 | Oxalate [Mass/volume] in 2 hour Urine | LOINC | TRUE | mg/L | 0.899 | 0 |
| 3046437 | Complement C4 [Mass/volume] in Peritoneal fluid | LOINC | TRUE | mg/L | 0.898 | 0 |
| 3015367 | Cobalt [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.897 | 0 |
| 3031021 | Cobalt [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.897 | 0 |
| 3013888 | Pyruvate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.897 | 8,180 |
| 3028447 | Cobalt [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.896 | 8,780 |
| 3036347 | Cobalt [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.896 | 0 |
| 3002695 | Complement C4 [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.896 | 0 |
| 3018650 | Bicarbonate [Moles/volume] in Venous cord blood | LOINC | TRUE | mmol/L | 0.895 | 105,290 |
| 3033526 | Urate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.894 | 603,590 |
| 645657 | Cobalt [Measurement] in Urine | LOINC | FALSE |  | 0.894 | 0 |
| 3025817 | Bicarbonate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.892 | 275,350 |
| 3017809 | Bicarbonate [Moles/volume] in Arterial cord blood | LOINC | TRUE | mmol/L | 0.892 | 584,490 |
| 3024604 | Methylphenidate [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.892 | 0 |
| 3019696 | Complement C4 [Mass/volume] in Synovial fluid | LOINC | TRUE | g/L | 0.892 | 0 |
| 3046784 | Complement C3 [Mass/volume] in Peritoneal fluid | LOINC | TRUE | mg/L | 0.891 | 0 |
| 3044319 | Citrate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.891 | 0 |
| 3036416 | Protein.monoclonal [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.891 | 40,520 |
| 3033554 | Citrate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.890 | 5,680 |
| 3004689 | Complement C3 [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.890 | 0 |
| 37160120 | Citrate molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.887 | 0 |
| 3028566 | Urate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.887 | 0 |
| 3001452 | Complement C3 [Mass/volume] in Synovial fluid | LOINC | TRUE | g/L | 0.885 | 0 |
| 3038588 | Complement C2 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.885 | 0 |
| 37168947 | Oxalate molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.879 | 0 |
| 3012870 | Urate [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.879 | 37,540 |
| 3024655 | Bicarbonate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.878 | 110,840 |
| 3005936 | Oxalate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.878 | 25,130 |
| 3001204 | Oxalate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.877 | 0 |
| 3052973 | Complement C4 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 36660625 | Protein.monoclonal [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.876 | 316,850 |
| 37169561 | Cobalt molar concentration in urine | SNOMED | TRUE |  | 0.874 | 0 |
| 3016293 | Bicarbonate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.874 | 32,866,510 |
| 3043580 | Citrate/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*9 | 0.873 | 5,800 |
| 3027389 | Bicarbonate [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.872 | 0 |
| 37171030 | 5-Aminolaevulinic acid molar concentration in urine | SNOMED | TRUE |  | 0.872 | 0 |
| 3001011 | Methylmalonate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.872 | 2,720 |
| 3052010 | Complement C3c [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.871 | 0 |
| 40761783 | Complement C5 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.871 | 0 |
| 647936 | Urate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.870 | 0 |
| 3044590 | Delta aminolevulinate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.868 | 0 |
| 43055070 | 3-Methylglutarate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.867 | 0 |
| 3034138 | Urate [Mass/time] in 2 hour Urine | LOINC | TRUE | g/(24.h) | 0.867 | 0 |
| 42868324 | 2-Methylglutarate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.867 | 0 |
| 3008520 | Urate [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.867 | 1,860 |
| 37169259 | Urate molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.867 | 0 |
| 21490946 | Ethylmalonate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.865 | 0 |
| 3018810 | IgG.monoclonal [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.864 | 0 |
| 3043115 | 3-Methylglutaconate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.862 | 0 |
| 3041457 | Methylmalonylcarnitine (C4-DC) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.861 | 2,180 |
| 3022422 | Urate [Mass/time] in 4 hour Urine | LOINC | TRUE | g/(24.h) | 0.861 | 0 |
| 42868453 | Bicarbonate [Moles/volume] standard in Plasma | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 36305033 | Bicarbonate goal [Moles/volume] Blood | LOINC | TRUE |  | 0.859 | 0 |
| 3023328 | Complement C3d [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.859 | 0 |
| 40760499 | Urate [Mass/time] in 12 hour Urine | LOINC | TRUE | g/(24.h) | 0.858 | 0 |
| 3005357 | Urate [Mass/time] in 6 hour Urine | LOINC | TRUE | g/(24.h) | 0.857 | 0 |
| 3027356 | Cobalt [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.857 | 6,030 |
| 3019205 | Cobalt [Mass/volume] in Specimen | LOINC | TRUE | mg/L | 0.856 | 0 |
| 3045398 | Protein.monoclonal [Units/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.856 | 1,530 |
| 3006538 | Bicarbonate [Moles/volume] standard in Mixed venous blood | LOINC | TRUE | mmol/L | 0.855 | 0 |
| 37161643 | Methylmalonate molar concentration in serum | SNOMED | TRUE |  | 0.852 | 0 |
| 3021973 | Delta aminolevulinate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.851 | 0 |
| 3024516 | IgM.monoclonal [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.850 | 0 |
| 3041008 | Bicarbonate [Moles/volume] standard in Arterial cord blood | LOINC | TRUE | mmol/L | 0.850 | 0 |
| 3011904 | Phosphate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.850 | 54,640,470 |
| 3016988 | Pyruvate [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.849 | 0 |
| 3021311 | Cobalt [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.849 | 0 |
| 3040637 | Bicarbonate [Moles/volume] standard in Venous cord blood | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 3000705 | Pyruvate [Mass/volume] in Blood --baseline | LOINC | TRUE | mg/L | 0.847 | 0 |
| 3042301 | Urate [Moles/volume] in Synovial fluid | LOINC | TRUE | umol/L | 0.846 | 0 |
| 3041314 | Citrate [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.845 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.845 | 0 |
| 3029886 | Cobalt [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.844 | 0 |
| 40759093 | Phosphate [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.844 | 0 |
| 3012898 | Urea [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.841 | 5,310 |
| 3048923 | Protein.monoclonal [Units/volume] in Urine | LOINC | TRUE |  | 0.840 | 1,180 |
| 3039818 | Protein.monoclonal [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.839 | 20,630 |
| 37171426 | Urate molar concentration in urine | SNOMED | TRUE |  | 0.839 | 0 |
| 40761050 | Cobalt [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ug/L | 0.838 | 0 |
| 3014971 | Pyruvate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 0.834 | 1,950 |
| 3035173 | Hydrogen ion [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 37170994 | Pyruvate molar concentration in whole blood | SNOMED | TRUE |  | 0.832 | 0 |
| 3018913 | Phosphate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.831 | 0 |
| 37174328 | 5-ALA (5-aminolevulinic acid) molar concentration in urine | SNOMED | TRUE |  | 0.830 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.829 | 534,400 |
| 21491327 | Allopurinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 0 |
| 40763846 | Methylphenidate [Presence] in Gastric fluid | LOINC | TRUE |  | 0.826 | 0 |
| 3004149 | Delta aminolevulinate [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.823 | 2,250 |
| 3029713 | Protein.monoclonal band 1 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.819 | 180,750 |
| 3018390 | Pyruvate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.818 | 2,780 |
| 3049552 | Phosphate [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.818 | 0 |
| 37171565 | 5-ALA (5-aminolevulinic acid) molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.817 | 0 |
| 3036187 | Delta aminolevulinate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.815 | 0 |
| 649431 | Phosphate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.810 | 0 |
| 3013294 | Phosphate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.810 | 3,840 |
| 37163386 | Aminolaevulinic acid molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.809 | 0 |
| 649393 | Delta aminolevulinate [Measurement] in Urine | LOINC | FALSE |  | 0.808 | 0 |
| 3006772 | Delta aminolevulinate [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.804 | 0 |
| 3033843 | Methylphenidate [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.803 | 0 |
| 3034147 | Methylphenidate [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.801 | 388,170 |
| 3050326 | Complement Sc5b-9 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.797 | 0 |
| 4015467 | Complement C3d measurement | SNOMED | TRUE |  | 0.793 | 0 |
| 3050450 | Phosphate [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.780 | 0 |
| 648586 | Methylphenidate [Measurement] in Urine | LOINC | FALSE |  | 0.779 | 0 |
| 3022229 | Phosphate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.778 | 16,340 |
| 3026160 | Phosphate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.777 | 0 |
| 36032319 | Chromium and cobalt panel [Mass/volume] - Synovial fluid | LOINC | TRUE |  | 0.775 | 0 |
| 3018148 | Heavy metals panel - Blood | LOINC | TRUE |  | 0.773 | 1,430 |
| 1989097 | Urate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.765 | 0 |
| 4022374 | Methylphenidate measurement | SNOMED | TRUE |  | 0.765 | 2,091,770 |
| 646374 | Methylphenidate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.760 | 0 |
| 36303787 | Methylphenidate [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.759 | 5,360 |
| 3040291 | Chromium panel - Urine | LOINC | TRUE |  | 0.723 | 0 |
| 36659886 | Heavy metals panel - Nail | LOINC | TRUE |  | 0.696 | 0 |
| 46284142 | Whole blood chromium concentration measurement | SNOMED | TRUE |  | 0.688 | 0 |
| 3005962 | Chromium [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.686 | 0 |
| 3025577 | Chromium [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.684 | 8,720 |
| 46284143 | Whole blood cobalt concentration measurement | SNOMED | TRUE |  | 0.684 | 0 |
| 40480934 | Measurement of cobalt in blood specimen | SNOMED | TRUE |  | 0.681 | 0 |
| 3017324 | Toxicology panel - Blood | LOINC | TRUE |  | 0.678 | 4,180 |
| 3032651 | Heavy metals panel - Hair | LOINC | TRUE |  | 0.661 | 0 |
| 3004752 | Heavy metals panel - Urine | LOINC | TRUE |  | 0.649 | 0 |
| 37399732 | Whole blood titanium concentration | SNOMED | TRUE |  | 0.641 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5747 | -komplementtic3d |  |  | 141 | 117 | 100% | name | 89.36 |  |  |  | NEG 89% |  |  |  |  | Complement C3d [Presence] in Serum or Plasma |
| 5748 | ab-hco3 | mmol/l | mmol/l | 5989 | 2456 | 97% | name+unit+values | 0 | [20.6, 22.3, 23.5, 24.5, 25.2, 26, 27.1, 28.9, 31.8] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | A[3195] |  |  | Bikarbonaatti | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 5749 | ab-hco3 |  |  | 207 | 153 | 3% | name+values | 33.33 | [19.1, 23.5, 24.6, 25.8, 26.5, 27, 27.8, 29.9, 31.9] | AF[22,26] AM[22,26] | A[98] |  |  | Bikarbonaatti | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 5750 | b-hco3 | mmol/l | mmol/l | 3017 | 650 | 96% | name+unit+values | 0 | [18.9, 20.7, 22, 23, 23.9, 25, 26.1, 27.5, 30.2] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | A[1583] |  |  | Bikarbonaatti | Blood |  | Bicarbonate [Moles/volume] in Blood |
| 5751 | b-hco3 |  |  | 124 | 83 | 4% | name | 100 |  | AM[22,27] |  |  |  | Bikarbonaatti | Blood |  | Bicarbonate [Moles/volume] in Blood |
| 5752 | b-koboltti | ug/l | ug/l | 173 | 128 | 96% | name+unit+values | 0 | [0.5, 0.7, 0.9, 1.2, 1.7, 2.2, 3.9, 6.2, 10] |  | A[102] |  |  |  | Blood |  | Cobalt [Mass/volume] in Blood |
| 5753 | b-kromijakoboltti |  |  | 169 | 147 | 100% | name | 100 |  |  | N[14] |  |  |  | Blood |  | Chromium and Cobalt panel - Blood |
| 5754 | b-kromikobolttititaani |  |  | 212 | 203 | 100% | name | 100 |  |  | N[89] |  |  |  | Blood |  | Chromium and Cobalt and Titanium panel - Blood |
| 5755 | b-pyruv | umol/l | umol/l | 407 | 305 | 90% | name+unit+values | 1.23 | [44, 58, 69, 76, 84, 91, 99, 108, 128] |  | A[229];H[25] |  | B -Pyruvaatti |  | Blood |  | Pyruvate [Moles/volume] in Blood |
| 5756 | cb-standardibikarbonaatti | mmol/l | mmol/l | 15822 | 6592 | 99% | name+unit+values | 0 | [20, 22.1, 23.3, 24.1, 24.9, 25.6, 26.5, 27.8, 30.1] | AF[22,26] AM[22,26] MF[22,26] | N[7019];A[8208];L[56];H[148] |  |  |  | Capillary blood |  | Standard bicarbonate [Moles/volume] in Capillary blood |
| 5757 | cb-standardibikarbonaatti |  |  | 142 | 109 | 1% | name | 52.11 |  | AF[22,26] AM[22,26] | N[76] |  |  |  | Capillary blood |  | Standard bicarbonate [Moles/volume] in Capillary blood |
| 5758 | du-oksal | mg/24h | mg/24h | 169 | 139 | 17% | name+unit+values | 1.18 | [13.4, 18.5, 23.1, 27.9, 31.7, 36, 39.8, 49, 63.2] |  | N[7];A[71] |  | dU-Oksalaatti |  | 24-hour urine |  | Oxalate [Mass/time] in 24 hour Urine |
| 5759 | du-oksal | umol/24h | umol/24h | 794 | 535 | 78% | name+unit+values | 0 | [157, 212, 253, 290, 330, 371, 429, 504, 636] | AF[46,353] AM[80,502] | N[252];A[177];H[78] |  | dU-Oksalaatti |  | 24-hour urine |  | Oxalate [Moles/time] in 24 hour Urine |
| 5760 | du-sitraat | mg/24h | mg/24h | 227 | 140 | 33% | name+unit+values | 0 | [77, 129, 205, 277, 344, 404, 466, 530, 722] |  | N[55];A[76];L[20];H[19] |  | dU-Sitraatti |  | 24-hour urine |  | Citrate [Mass/time] in 24 hour Urine |
| 5761 | du-sitraat | mmol | mmol | 162 | 104 | 23% | name+unit+values | 6.79 | [0.36, 0.7, 0.91, 1.26, 1.55, 1.97, 2.5, 3.01, 3.83] |  | N[24];A[58];L[8] |  | dU-Sitraatti |  | 24-hour urine |  | Citrate [Moles/time] in 24 hour Urine |
| 5762 | du-sitraat | mmol/24h | mmol/24h | 175 | 116 | 25% | name+unit+values | 0 | [0.6, 0.8, 1.4, 1.6, 1.9, 2.2, 2.6, 3.1, 3.7] |  | N[23];A[76] |  | dU-Sitraatti |  | 24-hour urine |  | Citrate [Moles/time] in 24 hour Urine |
| 5763 | du-sitraat |  |  | 131 | 85 | 19% | name | 87.79 |  |  | A[47] | BELOW 37% | dU-Sitraatti |  | 24-hour urine |  | Citrate [Moles/time] in 24 hour Urine |
| 5764 | du-uraat | mmol | mmol | 246 | 224 | 59% | name+unit+values | 0 | [1.6, 2.1, 2.5, 2.8, 3.1, 3.4, 3.9, 4.3, 5] | AF[3,6] AM[3,6] | N[34];A[91];L[28] |  | dU-Uraatti |  | 24-hour urine |  | Urate [Moles/time] in 24 hour Urine |
| 5765 | fp-fosfaatti | mmol/l | mmol/l | 1954 | 515 | 91% | name+unit+values | 0 | [0.81, 0.93, 1.02, 1.1, 1.18, 1.28, 1.4, 1.53, 1.74] | AM[0.71,1.23] | A[816] |  |  |  | Fasting plasma |  | Phosphate [Moles/volume] in Serum or Plasma --fasting |
| 5766 | fp-fosfaatti |  |  | 183 | 165 | 9% | name+values | 27.87 | [0.8, 0.91, 0.94, 1, 1.04, 1.08, 1.12, 1.19, 1.29] | AF[0.76,1.41] AM[0.71,1.23] | N[115];A[18] |  |  |  | Fasting plasma |  | Phosphate [Moles/volume] in Serum or Plasma --fasting |
| 5767 | fp-uraat | umol/l | umol/l | 136 | 80 | 100% | name+unit+values | 0 | [295, 344, 384, 422, 453, 479, 508, 549, 628] |  | A[57] |  |  | Uraatti | Fasting plasma |  | Urate [Moles/volume] in Serum or Plasma --fasting |
| 5768 | komplementtic3 | g/l | g/l | 176 | 119 | 100% | name+unit+values | 0 | [0.77, 0.95, 1, 1.08, 1.14, 1.22, 1.3, 1.37, 1.53] | AF[0.71,1.41] | N[11];A[32] |  |  |  |  |  | Complement C3 [Mass/volume] in Serum or Plasma |
| 5769 | komplementtic4 | g/l | g/l | 172 | 119 | 100% | name+unit+values | 0 | [0.1, 0.13, 0.15, 0.18, 0.2, 0.23, 0.24, 0.27, 0.31] | AF[0.12,0.34] | N[11];A[19] |  |  |  |  |  | Complement C4 [Mass/volume] in Serum or Plasma |
| 5770 | metyylifenidaatti |  |  | 109 | 57 | 100% | name | 100 |  |  |  | NEG 89% |  |  |  |  | Methylphenidate [Presence] |
| 5771 | pf-c3 | g/l | g/l | 145 | 130 | 81% | name+unit+values | 0 | [0.15, 0.25, 0.28, 0.33, 0.37, 0.43, 0.53, 0.58, 0.66] |  | N[6] |  | Pf-Komplementti C3 |  | Pleural fluid |  | Complement C3 [Mass/volume] in Pleural fluid |
| 5772 | pf-c4 | g/l | g/l | 131 | 116 | 70% | name+unit+values | 2.29 | [0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.08, 0.1, 0.12] |  |  |  | Pf-Komplementti C4 |  | Pleural fluid |  | Complement C4 [Mass/volume] in Pleural fluid |
| 5773 | s-c3 | g/l | g/l | 11698 | 7171 | 97% | name+unit+values | 0 | [0.78, 0.91, 0.99, 1.06, 1.14, 1.22, 1.31, 1.41, 1.57] | AF[0.71,1.41] AM[0.71,1.41] MF[0.5,1.5] MM[0.5,1.5] | N[4199];A[1240];L[404];H[1252] |  | S -Komplementti C3 |  | Serum |  | Complement C3 [Mass/volume] in Serum or Plasma |
| 5774 | s-c3 |  |  | 397 | 328 | 3% | name+values | 44.33 | [0.83, 0.96, 1.01, 1.06, 1.15, 1.24, 1.3, 1.41, 1.59] | AF[0.71,1.41] AM[0.71,1.41] | A[93] |  | S -Komplementti C3 |  | Serum |  | Complement C3 [Mass/volume] in Serum or Plasma |
| 5775 | s-komplementtic3 | g/l | g/l | 210 | 176 | 100% | name+unit+values | 0 | [0.87, 0.99, 1.08, 1.19, 1.24, 1.32, 1.4, 1.49, 1.65] | AF[0.9,1.8] AM[0.9,1.8] | N[64];A[51] |  |  |  | Serum |  | Complement C3 [Mass/volume] in Serum or Plasma |
| 5776 | s-komplementtic4 | g/l | g/l | 145 | 111 | 100% | name+unit+values | 0 | [0.11, 0.17, 0.22, 0.23, 0.25, 0.26, 0.29, 0.33, 0.37] |  | A[42] |  |  |  | Serum |  | Complement C4 [Mass/volume] in Serum or Plasma |
| 5777 | s-m-komponentti-1 | g/l | g/l | 322 | 69 | 41% | name+unit+values | 0 | [2, 3, 3.8, 5, 6.4, 7.7, 10.1, 13.3, 22.4] |  |  |  |  |  | Serum |  | Protein.monoclonal [Mass/volume] in Serum or Plasma |
| 5778 | s-m-komponentti-1 |  |  | 462 | 348 | 59% | name | 100 |  |  |  |  |  |  | Serum |  | Protein.monoclonal [Mass/volume] in Serum or Plasma |
| 5779 | s-metmal | nmol/l | nmol/l | 212 | 191 | 72% | name+unit+values | 0 | [129, 152, 174, 196, 212, 246, 280, 356, 608] | AF[50,300] AM[50,300] | N[46];A[36];H[23] |  | S -Metyylimalonaatti |  | Serum |  | Methylmalonate [Moles/volume] in Serum or Plasma |
| 5780 | s-uraat | umol/l | umol/l | 39564 | 25316 | 99% | name+unit+values | 0 | [237, 269, 293, 316, 340, 363, 390, 425, 474] | AF[155,400] AM[230,480] | N[9160];A[261];L[470];H[5551] |  | S -Uraatti |  | Serum |  | Urate [Moles/volume] in Serum or Plasma |
| 5781 | s-uraat |  |  | 344 | 295 | 1% | name+values | 38.95 | [208, 248, 289, 308, 335, 360, 396, 434, 484] | AF[155,400] AM[230,480] | N[39];A[11];L[55];H[9] |  | S -Uraatti |  | Serum |  | Urate [Moles/volume] in Serum or Plasma |
| 5782 | u-co | nmol/l | nmol/l | 205 | 79 | 66% | name+unit+values | 2.44 | [4, 6, 9, 16, 24, 37, 57, 91, 164] | AM[,25] | N[21];H[58] |  | U -Koboltti |  | Urine |  | Cobalt [Moles/volume] in Urine |
| 5783 | u-dala | umol/l | umol/l | 117 | 94 | 100% | name+unit+values | 0.85 | [5, 8, 11, 13, 17, 21, 24, 28, 39] |  | N[26];A[13] |  | U -Delta-aminolevulinaatti |  | Urine |  | 5-Aminolevulinate [Moles/volume] in Urine |
| 5784 | u-uraat | mmol/l | mmol/l | 123 | 109 | 59% | name+unit+values | 0.81 | [0.57, 0.81, 1.07, 1.36, 1.7, 2, 2.5, 2.8, 3.5] |  | N[14] |  | U -Uraatti |  | Urine |  | Urate [Moles/volume] in Urine |
| 5785 | vb-aktuaalibikarbonaatti | mmol/l | mmol/l | 2275 | 849 | 89% | name+unit+values | 0 | [17, 20, 22, 24, 25, 26, 27, 29, 31] | AF[22,29] AM[22,29] MF[22,29] MM[22,29] | N[598];A[559];L[222];H[189] |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 5786 | vb-aktuaalibikarbonaatti |  |  | 271 | 206 | 11% | name+values | 17.71 | [21.1, 23.1, 24, 25.1, 25.9, 26.7, 27.9, 29, 29.9] |  |  |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 5787 | vb-bikarbonaatti | mmol/l | mmol/l | 231 | 83 | 81% | name+unit+values | 0 | [19, 21, 22, 23, 24, 25, 27, 28, 29] |  | L[7] |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 5788 | vb-hco3 | mmol/l | mmol/l | 1209 | 334 | 89% | name+unit+values | 0 | [20.5, 22, 23, 24, 24.9, 25.6, 26.8, 28, 30] | AF[24,28] AM[23,28] | N[56];A[223];L[16];H[7] |  |  | Bikarbonaatti | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 5789 | vb-hco3 |  |  | 144 | 120 | 11% | name+values | 25.69 | [20.7, 22.6, 23.4, 24.6, 25.4, 25.9, 27, 27.8, 29.2] |  | A[49] |  |  | Bikarbonaatti | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 5790 | zb-aktuaalibikarbonaatti | mmol/l | mmol/l | 494 | 152 | 100% | name+unit+values | 0 | [22, 23, 24, 24, 25, 26, 27, 28, 30] |  | N[131];A[78];L[11] |  |  |  | Central blood |  | Bicarbonate [Moles/volume] in Central venous blood |

