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
Here is group 108.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3036428 | Adenosine deaminase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 1.000 | 19,740 |
| 3052649 | Adenosine deaminase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 9,710 |
| 3006923 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 246,945,240 |
| 3013721 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 244,847,400 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 233,686,740 |
| 3009991 | Angiotensin converting enzyme [Enzymatic activity/volume] in Cerebral spinal fluid | LOINC | TRUE | U/L | 1.000 | 12,630 |
| 3034780 | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 208,090 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 6,720,790 |
| 3026910 | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 38,093,470 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 2,402,890 |
| 3015054 | Lactate dehydrogenase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE |  | 1.000 | 31,940 |
| 3016436 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 11,396,950 |
| 3010600 | Phosphate [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 9,370 |
| 3022229 | Phosphate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 16,340 |
| 3003458 | Phosphate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 2,606,590 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3011985 | Renin [Units/volume] in Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 12,690 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3028564 | Alkaline phosphatase isoenz panel - Serum or Plasma | LOINC | TRUE |  | 0.978 | 1,180 |
| 46236949 | Alanine aminotransferase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.975 | 12,980 |
| 3045066 | Thymidine kinase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.970 | 0 |
| 3005783 | Lactate dehydrogenase 1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.964 | 1,060 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.960 | 64,100 |
| 3017861 | Lactate dehydrogenase 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.959 | 21,760 |
| 3021916 | Phosphate [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.955 | 1,320 |
| 3006769 | Lactate dehydrogenase 3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.949 | 0 |
| 3025124 | Lactate dehydrogenase 4 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.945 | 0 |
| 3022250 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma by Lactate to pyruvate reaction | LOINC | TRUE | U/L | 0.944 | 16,976,410 |
| 3027010 | Lactate dehydrogenase 5 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.942 | 0 |
| 3041509 | Phosphate [Moles/time] in 12 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.940 | 0 |
| 40763082 | Lactate dehydrogenase [Enzymatic activity/volume] in Pleural fluid by Lactate to pyruvate reaction | LOINC | TRUE | U/L | 0.934 | 41,890 |
| 46235106 | Alanine aminotransferase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.933 | 3,050,320 |
| 3037310 | Renin [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.932 | 36,120 |
| 3032333 | Phosphate [Mass or Moles] in 24 hour Urine | LOINC | TRUE |  | 0.931 | 0 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.931 | 1,125,480 |
| 44816559 | Phosphatidylethanol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.930 | 15,780 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.930 | 16,160 |
| 3005225 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma by Pyruvate to lactate reaction | LOINC | TRUE | U/L | 0.929 | 404,010 |
| 3009960 | Adenosine deaminase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.928 | 1,650 |
| 37021550 | Renin [Units/volume] in Plasma --upright | LOINC | TRUE | 10*-3.[iU]/L | 0.926 | 0 |
| 3012636 | Phosphate [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.926 | 142,950 |
| 37019676 | Renin [Units/volume] in Plasma --supine | LOINC | TRUE | [iU]/L | 0.923 | 0 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.920 | 35,200 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.919 | 3,040,140 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.918 | 11,270 |
| 3001110 | Alkaline phosphatase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.918 | 1,880,530 |
| 3007869 | Lactate dehydrogenase [Enzymatic activity/volume] in Specimen | LOINC | TRUE | U/L | 0.917 | 150,490 |
| 3036335 | Angiotensin converting enzyme [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.916 | 8,170 |
| 3007808 | Renin [Enzymatic activity/volume] in Plasma | LOINC | TRUE | ng/mL/h | 0.915 | 267,720 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 0 |
| 3020233 | Acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 8,620 |
| 3052577 | Aspartate aminotransferase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.912 | 0 |
| 40763081 | Lactate dehydrogenase [Enzymatic activity/volume] in Pleural fluid by Pyruvate to lactate reaction | LOINC | TRUE | U/L | 0.911 | 105,650 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.911 | 17,390 |
| 3011904 | Phosphate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.909 | 54,640,470 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3052018 | Alanine aminotransferase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.908 | 0 |
| 3029213 | Adenosine deaminase [Enzymatic activity/volume] in Pericardial fluid | LOINC | TRUE | U/L | 0.908 | 22,240 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.907 | 102,780 |
| 3005755 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by With P-5'-P | LOINC | TRUE | U/L | 0.907 | 5,494,120 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.905 | 534,400 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.905 | 0 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.903 | 0 |
| 646689 | Lactate dehydrogenase [Measurement] in Pleural fluid | LOINC | FALSE |  | 0.903 | 0 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 4,788,950 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 836,870 |
| 3026729 | Phosphate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.903 | 36,670 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.902 | 4,651,140 |
| 3016213 | Lactate dehydrogenase 2 [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.902 | 0 |
| 3043712 | Lactate dehydrogenase [Enzymatic activity/volume] in Pericardial fluid | LOINC | TRUE |  | 0.901 | 1,980 |
| 3033252 | Adenosine deaminase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.899 | 7,600 |
| 3037081 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma by With P-5'-P | LOINC | TRUE | U/L | 0.896 | 5,489,070 |
| 40762260 | Phosphate [Moles/time] in 24 hour Stool | LOINC | TRUE | mmol/(24.h) | 0.896 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.894 | 7,220 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 40762125 | Lactate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.893 | 489,350 |
| 3025776 | Phosphate [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.892 | 23,340 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.891 | 78,560 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.890 | 28,332,170 |
| 3019056 | Alanine aminotransferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.890 | 20,710 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.889 | 350,670 |
| 3003792 | Aspartate aminotransferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.888 | 38,093,470 |
| 3041244 | Adenosine deaminase [Enzymatic activity/volume] in Synovial fluid | LOINC | TRUE | U/L | 0.888 | 0 |
| 3028465 | Gamma glutamyl transferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.888 | 12,653,490 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.888 | 394,272,380 |
| 3018913 | Phosphate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.887 | 0 |
| 3036505 | Phosphoethanolamine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.886 | 0 |
| 649315 | Aspartate aminotransferase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.886 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.885 | 421,865,550 |
| 3042781 | Aspartate aminotransferase [Enzymatic activity/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | U/L | 0.885 | 0 |
| 3000784 | Alanine aminotransferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.884 | 6,111,260 |
| 645672 | Alanine aminotransferase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.883 | 0 |
| 3037437 | Adenosine deaminase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.883 | 4,130 |
| 21493398 | Phosphate [Moles/volume] in Urine collected for unspecified duration | LOINC | TRUE | mmol/L | 0.882 | 0 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3008581 | Lactate dehydrogenase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE |  | 0.879 | 14,500 |
| 3028515 | Gamma glutamyl transferase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.879 | 0 |
| 3027388 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by No addition of P-5'-P | LOINC | TRUE | U/L | 0.878 | 3,425,910 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.878 | 410,617,930 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 0.877 | 197,850 |
| 3008080 | Adenosine monophosphate deaminase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.877 | 0 |
| 3049149 | Renin [Mass/volume] in Plasma --upright | LOINC | TRUE | ng/L | 0.874 | 0 |
| 3002733 | Renin [Enzymatic activity/volume] in Plasma --baseline | LOINC | TRUE | ng/mL/h | 0.874 | 7,830 |
| 40759053 | Lactate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 648850 | Renin [Measurement] in Plasma | LOINC | FALSE |  | 0.874 | 0 |
| 3001620 | Renin [Enzymatic activity/volume] in Plasma --supine | LOINC | TRUE | ng/mL/h | 0.872 | 2,660 |
| 3025262 | Renin [Mass/volume] in Plasma --supine | LOINC | TRUE | ng/L | 0.872 | 0 |
| 3013294 | Phosphate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.871 | 3,840 |
| 3046505 | Aldolase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.870 | 0 |
| 36305398 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma by No addition of P-5'-P | LOINC | TRUE | U/L | 0.869 | 750,960 |
| 3022893 | Aspartate aminotransferase/Alanine aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.868 | 4,675,240 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.868 | 144,830 |
| 37172549 | Phosphate molar concentration in 24h urine | SNOMED | TRUE |  | 0.866 | 0 |
| 3016675 | Lactate dehydrogenase [Enzymatic activity/volume] in Synovial fluid | LOINC | TRUE |  | 0.866 | 0 |
| 3018086 | Chloride [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.865 | 28,740 |
| 3010307 | Gamma glutamyl transferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE |  | 0.864 | 0 |
| 3024848 | Renin [Enzymatic activity/volume] in Plasma --upright | LOINC | TRUE | ng/mL/h | 0.862 | 5,450 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3037908 | Alkaline phosphatase isoenzymes [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.858 | 3,590 |
| 40759093 | Phosphate [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.856 | 0 |
| 3008338 | Lactate dehydrogenase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE |  | 0.855 | 166,890 |
| 649431 | Phosphate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.855 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 3034552 | Adenosine deaminase [Enzymatic activity/volume] in Cerebral spinal fluid | LOINC | TRUE | U/L | 0.852 | 12,680 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3048752 | Lipase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.849 | 1,500 |
| 3011732 | Aspartate aminotransferase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.848 | 0 |
| 40762116 | Adenosine deaminase [Enzymatic activity/volume] in Peritoneal dialysis fluid | LOINC | TRUE | U/L | 0.848 | 0 |
| 40771878 | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting | LOINC | TRUE | U/L | 0.847 | 0 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.845 | 34,820 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 1,267,800 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.843 | 34,440 |
| 40762254 | Phosphate [Moles/volume] in Stool | LOINC | TRUE | mmol/L | 0.840 | 0 |
| 3000235 | Alkaline phosphatase.placental [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.839 | 11,240 |
| 37151711 | ACE (angiotensin converting enzyme) enzyme activity in CSF | SNOMED | TRUE |  | 0.839 | 0 |
| 44816943 | Adenosine deaminase [Enzymatic activity/volume] in DBS | LOINC | TRUE | umol/h/L | 0.835 | 0 |
| 37208636 | Gamma-glutamyl transferase enzyme activity in plasma | SNOMED | TRUE |  | 0.834 | 0 |
| 3022979 | Gamma glutamyl cysteine synthetase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.833 | 0 |
| 3001740 | Acetylcholinesterase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.833 | 0 |
| 3026160 | Phosphate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.832 | 0 |
| 3040491 | Angiotensin converting enzyme [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.831 | 0 |
| 3011562 | Phosphoethanolamine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.830 | 6,980 |
| 37208490 | Alanine aminotransferase enzyme activity in plasma | SNOMED | TRUE |  | 0.830 | 0 |
| 37208637 | Gamma-glutamyl transferase enzyme activity in serum | SNOMED | TRUE |  | 0.828 | 0 |
| 3004706 | Phosphoserine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 4,340 |
| 3028089 | Alkaline phosphatase isoenzyme [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.826 | 1,647,520 |
| 3026365 | Gamma glutamyl transferase [Enzymatic activity/volume] in Semen | LOINC | TRUE | U/L | 0.821 | 0 |
| 36032012 | Gamma glutamyl transferase [Enzymatic activity/volume] in DBS | LOINC | TRUE | U/L | 0.821 | 0 |
| 3037140 | Angiotensin II [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.821 | 0 |
| 3049552 | Phosphate [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.818 | 0 |
| 3010866 | Cholinesterase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.817 | 33,080 |
| 37165351 | ACE (angiotensin converting enzyme) enzyme activity in serum | SNOMED | TRUE |  | 0.817 | 0 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.814 | 6,801,420 |
| 3039179 | Angiotensin converting enzyme [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.813 | 0 |
| 3049181 | Alkaline phosphatase isoenzymes [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.807 | 0 |
| 46235199 | Phosphatidylethanol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.806 | 1,050 |
| 3964626 | Phosphatidylethanol panel - Blood | LOINC | TRUE |  | 0.806 | 0 |
| 3027241 | Phosphoethanolamine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.795 | 0 |
| 3000477 | Aspartate aminotransferase [Enzymatic activity/volume] in Cerebral spinal fluid | LOINC | TRUE | U/L | 0.792 | 0 |
| 4220699 | Alkaline phosphatase isoenzymes measurement | SNOMED | TRUE |  | 0.791 | 287,460 |
| 40761862 | Gamma glutamyl transferase [Enzymatic activity/time] in 24 hour Urine | LOINC | TRUE | U/(24.h) | 0.788 | 0 |
| 4307042 | CSF: angiotensin-converting enzyme level | SNOMED | TRUE |  | 0.784 | 0 |
| 3031441 | Tripeptide aminopeptidase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.781 | 0 |
| 3021077 | Phosphoethanolamine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.781 | 1,540 |
| 40757457 | Phosphoethanolamine [Moles/volume] in DBS | LOINC | TRUE | umol/L | 0.781 | 0 |
| 3050450 | Phosphate [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.780 | 0 |
| 3018180 | Pyruvate kinase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.780 | 0 |
| 3006729 | Transketolase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.777 | 0 |
| 3043435 | Alkaline phosphatase isoenzymes [Enzymatic activity/volume] in Serum or Plasma by Levamisole inhibition | LOINC | TRUE | U/L | 0.775 | 0 |
| 3001574 | Phosphoethanolamine [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.774 | 0 |
| 3013614 | 5'-Nucleotidase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.774 | 13,820 |
| 3020990 | Alkaline phosphatase.intestinal/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.773 | 103,530 |
| 3007220 | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.772 | 25,107,120 |
| 3002069 | Alkaline phosphatase.bone/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.772 | 107,140 |
| 3044584 | Phosphoethanolamine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.770 | 0 |
| 3008966 | Adenylate kinase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.769 | 0 |
| 3021952 | Alkaline phosphatase isoenzymes [Enzymatic activity/volume] in Serum or Plasma by Heat stability | LOINC | TRUE | U/L | 0.769 | 6,650 |
| 3052601 | Thymidine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.761 | 0 |
| 44816949 | Thymidine phosphorylase [Enzymatic activity/volume] in DBS | LOINC | TRUE | umol/h/L | 0.755 | 0 |
| 3015624 | Triokinase [Enzymatic activity/volume] in Plasma | LOINC | TRUE | U/L | 0.752 | 0 |
| 4004235 | Carbohydrate deficient transferrin measurement | SNOMED | TRUE |  | 0.747 | 16,300 |
| 3040026 | Transferrin.carbohydrate deficient panel - Serum or Plasma | LOINC | TRUE |  | 0.744 | 0 |
| 1175924 | Transferrin.carbohydrate deficient and Apolipoprotein C-III panel - Serum or Plasma | LOINC | TRUE |  | 0.736 | 0 |
| 37020917 | Transferrin.carbohydrate deficient.disialo/Transferrin.total standardized per IFCC-RMP for CDT in Serum or Plasma | LOINC | TRUE | % | 0.736 | 0 |
| 3052708 | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.729 | 5,860 |
| 3003031 | Transferrin.carbohydrate deficient.disialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.727 | 10,830 |
| 40762528 | Pathologist review of results | LOINC | TRUE |  | 0.725 | 430,610 |
| 3034154 | Transferrin.carbohydrate deficient.trisialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.721 | 0 |
| 3034238 | Transferrin.carbohydrate deficient.disialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.721 | 5,460 |
| 3005268 | Transferrin.carbohydrate deficient [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.715 | 17,440 |
| 3038215 | Transferrin.carbohydrate deficient.tetrasialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.714 | 0 |
| 3022227 | Pathologist review of Blood tests | LOINC | TRUE |  | 0.674 | 292,950 |
| 4239190 | Autopsy review, consultation and report | SNOMED | TRUE |  | 0.656 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.653 | 0 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.651 | 0 |
| 40763621 | Comprehensive pathology report panel | LOINC | TRUE |  | 0.649 | 7,380 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.645 | 247,690 |
| 3005941 | Pathology report relevant history Narrative | LOINC | TRUE |  | 0.639 | 11,390,660 |
| 3027805 | Pathology report supplemental reports Narrative | LOINC | TRUE |  | 0.635 | 8,910,280 |
| 3027275 | Pathology report comments [Interpretation] Narrative | LOINC | TRUE |  | 0.633 | 10,175,810 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4838 | -glutamyylitransferaasi-desialotransferriini-indeksi |  |  | 1029 | 732 | 100% | name+values | 1.07 | [2.5, 2.7, 2.9, 3.1, 3.3, 3.6, 3.8, 4.2, 4.6] |  | N[685] |  |  |  |  |  | Gamma glutamyl transferase and Carbohydrate deficient transferrin index in Serum or Plasma |
| 4839 | alaniiniaminotransferaasi | u/l | u/l | 31547 | 15318 | 94% | name+unit+values | 0 | [13, 16, 18, 21, 23, 26, 30, 36, 48] | AF[,35] AM[,50] | N[26954];A[93];H[4500] |  |  |  |  |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4840 | alaniiniaminotransferaasi |  |  | 2016 | 827 | 6% | name | 100 |  | AF[,35] AM[,50] | N[600] | BELOW 3% |  |  |  |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4841 | alkalinenfosfataasi | u/l | u/l | 7240 | 4832 | 94% | name+unit+values | 0 | [52, 59, 66, 72, 79, 86, 96, 111, 143] | AF[35,105] AM[35,105] | N[5495];A[29];L[62];H[1593] |  |  |  |  |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 4842 | angiotensiini-1-konvertaasi | u/l | u/l | 604 | 460 | 94% | name+unit+values | 0 | [21, 27, 34, 40, 46, 53, 61, 70, 81] | AF[0,70] AM[0,70] | N[307];A[55];H[64] |  |  |  |  |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma |
| 4843 | aspartaattiaminotransferaasi | u/l | u/l | 620 | 442 | 85% | name+unit+values | 0 | [20, 22, 25, 27, 29, 32, 37, 42, 65] | AF[15,35] AM[15,45] | N[466];H[142] |  |  |  |  |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4844 | b-fosfatidyylietanoli | umol/l | umol/l | 7580 | 4210 | 48% | name+unit+values | 0.07 | [0.06, 0.1, 0.15, 0.21, 0.29, 0.41, 0.6, 0.89, 1.48] | AF[0,0.3] AM[0,0.3] | N[2460];A[1749];H[1910] |  |  |  | Blood |  | Phosphatidylethanol [Moles/volume] in Blood |
| 4845 | b-fosfatidyylietanoli |  |  | 8332 | 6260 | 52% | name+values | 90.59 | [0.08, 0.12, 0.19, 0.28, 0.39, 0.57, 0.79, 1.13, 1.86] | AF[0,0.3] AM[0,0.3] | N[4361];A[510];H[24] | ABOVE <1%, BELOW 84% |  |  | Blood |  | Phosphatidylethanol [Moles/volume] in Blood |
| 4846 | b-fosfatidyylietanoli,verestä | umol/l | umol/l | 2216 | 1304 | 43% | name+unit+values | 0 | [0.07, 0.1, 0.14, 0.2, 0.28, 0.41, 0.57, 0.86, 1.42] | AF[,0.3] AM[0,0.3] | N[527];A[988];H[81] |  |  |  | Blood |  | Phosphatidylethanol [Moles/volume] in Blood |
| 4847 | b-fosfatidyylietanoli,verestä |  |  | 2918 | 1979 | 57% | name | 98.25 |  | AF[0,0.3] AM[0,0.3] | N[801];A[55] | ABOVE <1%, BELOW 48% |  |  | Blood |  | Phosphatidylethanol [Moles/volume] in Blood |
| 4848 | b-laktaatti,päivystystutkimus | mmol/l | mmol/l | 13581 | 3850 | 99% | name+unit+values | 0 | [0.6, 0.7, 0.9, 1, 1.1, 1.3, 1.6, 2, 2.8] | AF[0.5,1.7] AM[0.5,1.7] | N[2891];A[2449];L[83];H[1116] |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 4849 | du-pi | mmol | mmol | 629 | 488 | 84% | name+unit+values | 0.16 | [14, 19.6, 22.8, 26.8, 30, 33.3, 37.9, 43.4, 51.8] | AF[20,50] AM[20,50] | N[100];A[147];L[43];H[13] |  | dU-Fosfaatti, epäorgaaninen |  | 24-hour urine |  | Phosphate [Moles/time] in 24 hour Urine |
| 4850 | fosfaatti,epäorgaaninen | mmol/l | mmol/l | 546 | 379 | 97% | name+unit+values | 0 | [0.82, 0.91, 0.98, 1.04, 1.09, 1.14, 1.19, 1.29, 1.45] | AF[0.76,1.41] | N[437];H[78] |  |  |  |  |  | Phosphate [Moles/volume] in Serum or Plasma |
| 4851 | fosfatidyylietanoli | umol/l | umol/l | 2589 | 1587 | 47% | name+unit+values | 0 | [0.05, 0.08, 0.13, 0.19, 0.26, 0.39, 0.56, 0.89, 1.53] | AF[0,0.3] AM[0,0.3] | N[1001];A[707];H[476] |  |  |  |  |  | Phosphatidylethanol [Moles/volume] in Blood |
| 4852 | fosfatidyylietanoli |  |  | 2973 | 2191 | 53% | name+values | 95.9 | [0.07, 0.18, 0.3, 0.41, 0.59, 0.87, 1.13, 1.38, 1.76] | AF[0,0.3] AM[0,0.3] | N[1396];A[93];H[7] | ABOVE <1%, BELOW 85% |  |  |  |  | Phosphatidylethanol [Moles/volume] in Blood |
| 4853 | fosfatidyylietanoli,verestä | umol/l | umol/l | 4935 | 3369 | 48% | name+unit+values | 0 | [0.06, 0.08, 0.11, 0.15, 0.21, 0.29, 0.42, 0.64, 1.13] | AF[,0.3] AM[,0.3] | N[2442];A[641];H[1240] |  |  |  |  |  | Phosphatidylethanol [Moles/volume] in Blood |
| 4854 | fosfatidyylietanoli,verestä |  |  | 5412 | 4636 | 52% | name | 99.21 |  | AF[0,0.3] AM[,0.3] | N[2545];A[30] | ABOVE <1%, BELOW 23% |  |  |  |  | Phosphatidylethanol [Moles/volume] in Blood |
| 4855 | fp-afos | u/l | u/l | 595 | 339 | 100% | name+unit+values | 0 | [48, 55, 60, 64, 68, 74, 82, 90, 106] |  | A[71] |  |  | Alkalinen fosfataasi | Fasting plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 4856 | fp-alat | u/l | u/l | 1830 | 732 | 100% | name+unit+values | 0 | [15, 17, 20, 22, 25, 29, 35, 42, 58] |  | A[363] |  |  | Alaniiniaminotransferaasi | Fasting plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 4857 | fp-fosfaatti,epäorgaaninen | mmol/l | mmol/l | 2289 | 561 | 99% | name+unit+values | 0 | [0.83, 0.94, 1.03, 1.12, 1.2, 1.3, 1.42, 1.61, 1.95] | AF[0.76,1.41] AM[0.71,1.23] | N[12];A[990] |  |  |  | Fasting plasma |  | Phosphate [Moles/volume] in Serum or Plasma --fasting |
| 4858 | fp-gt | u/l | u/l | 772 | 452 | 99% | name+unit+values | 0 | [16, 20, 24, 28, 33, 40, 50, 67, 104] |  | A[218] |  |  | Glutamyylitransferaasi | Fasting plasma |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 4859 | fp-pi | mmol/l | mmol/l | 197986 | 35518 | 99% | name+unit+values | 0.09 | [0.78, 0.9, 0.99, 1.07, 1.15, 1.24, 1.37, 1.54, 1.84] | AF[0.76,1.41] AM[0.71,1.23] MF[0.9,1.5] MM[1.1,1.8] | N[20309];A[67993];L[2280];H[6880] |  | fP-Fosfaatti, epäorgaaninen |  | Fasting plasma |  | Phosphate [Moles/volume] in Serum or Plasma --fasting |
| 4860 | fp-pi |  |  | 1610 | 1089 | 1% | name | 100 |  | AF[0.76,1.41] AM[0.71,1.23] | N[20];A[36] | BELOW <1% | fP-Fosfaatti, epäorgaaninen |  | Fasting plasma |  | Phosphate [Moles/volume] in Serum or Plasma --fasting |
| 4861 | fp-reninm | mu/l | mu/l | 1660 | 1119 | 91% | name+unit+values | 0.54 | [3, 5, 8.8, 12.3, 17.5, 25.9, 39.3, 68.7, 151.3] | AF[4.4,46] AM[4.4,46] | N[23];A[498];L[53];H[59] |  | fP-Reniini, konsentraatio |  | Fasting plasma |  | Renin [Units/volume] in Plasma --fasting |
| 4862 | fs-ace | u/l | u/l | 35702 | 17530 | 91% | name+unit+values | 0.04 | [20, 27, 32, 37, 42, 47, 54, 63, 77] | AF[9,65] AM[9,65] MF[9,70] MM[,65] | N[8078];A[5704];L[53];H[1602] |  | fS-Angiotensiini-1-konvertaasi |  | Fasting serum |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 4863 | fs-ace |  |  | 3563 | 2171 | 9% | name+values | 90.18 | [12, 22, 29, 34, 39, 45, 50, 61, 75] | AF[9,65] AM[9,65] | N[1136];A[705];L[39];H[31] | ABOVE <1%, BELOW 79% | fS-Angiotensiini-1-konvertaasi |  | Fasting serum |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 4864 | fs-pi | mmol/l | mmol/l | 3171 | 2458 | 100% | name+unit+values | 0 | [0.91, 0.99, 1.04, 1.09, 1.14, 1.18, 1.23, 1.29, 1.38] | AF[0.85,1.5] AM[0.75,1.35] | N[1643];A[46];L[101];H[84] |  | fS-Fosfaatti, epäorgaaninen |  | Fasting serum |  | Phosphate [Moles/volume] in Serum or Plasma --fasting |
| 4865 | glutamyylitransferaasi | u/l | u/l | 2092 | 1405 | 93% | name+unit+values | 0 | [15, 19, 23, 30, 38, 49, 66, 101, 188] | AF[0,40] | N[1258];A[59];H[775] |  |  |  |  |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 4866 | kalium,koneveri | mmol/l | mmol/l | 505 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 4867 | kloridi,koneveri | mmol/l | mmol/l | 505 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Chloride [Moles/volume] in Blood |
| 4868 | laktaatti,koneveri | mmol/l | mmol/l | 505 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Lactate [Moles/volume] in Blood |
| 4869 | laktaatti,päivystystutkimus,verestä | mmol/l | mmol/l | 575 | 153 | 100% | name+unit+values | 0 | [0.7, 0.8, 1, 1.1, 1.4, 1.7, 2, 2.4, 3.2] |  | A[231] |  |  |  |  |  | Lactate [Moles/volume] in Blood |
| 4870 | laktaatti,verestä,pikatesti | mmol/l | mmol/l | 975 | 665 | 99% | name+unit+values | 0 | [0.7, 0.9, 1, 1.2, 1.4, 1.6, 1.8, 2.2, 3] |  | A[202] |  |  |  |  |  | Lactate [Moles/volume] in Blood |
| 4871 | li-ace | u/l | u/l | 1244 | 1149 | 40% | name+unit+values | 2.73 | [0.8, 0.8, 0.9, 0.9, 1, 1, 1.1, 1.2, 1.6] | AF[,1.2] AM[,1.2] | N[194];A[157];H[72] |  | Li-Angiotensiini-1-konvertaasi |  | Cerebrospinal fluid |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Cerebral spinal fluid |
| 4872 | li-ace |  |  | 1848 | 1758 | 60% | name | 97.4 |  | AF[,1.2] AM[,1.2] | N[264];A[11] | BELOW 94% | Li-Angiotensiini-1-konvertaasi |  | Cerebrospinal fluid |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Cerebral spinal fluid |
| 4873 | natrium,koneveri | mmol/l | mmol/l | 505 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Sodium [Moles/volume] in Blood |
| 4874 | p-afos | u/l | u/l | 2824237 | 327096 | 99% | name+unit+values | 0.01 | [49, 57, 64, 70, 77, 85, 95, 111, 150] | AF[35,105] AM[35,105] MF[35,125] MM[55,330] | N[587189];A[455675];L[10753];H[205274] |  | P -Alkalinen fosfataasi |  | Plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 4875 | p-afos |  |  | 30127 | 16070 | 1% | name | 100 |  | AF[35,105] AM[35,105] | N[374];A[3636];L[16];H[29] | ABOVE <1%, BELOW <1% | P -Alkalinen fosfataasi |  | Plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 4876 | p-alaniiniaminotransferaasi | u/l | u/l | 95658 | 29710 | 97% | name+unit+values | 0 | [13, 16, 18, 21, 23, 27, 31, 39, 55] | AF[0,35] AM[0,50] MF[,35] | N[4375];A[16679];H[314] |  |  |  | Plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4877 | p-alaniiniaminotransferaasi |  |  | 3230 | 1827 | 3% | name+values | 82.94 | [37, 41, 46, 52, 56, 62, 69, 81, 117] | AF[,35] AM[,50] | N[92];A[533] | BELOW 60% |  |  | Plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4878 | p-alat | u/l | u/l | 5213295 | 428778 | 97% | name+unit+values | 0.01 | [13, 16, 19, 21, 24, 28, 33, 41, 60] | AF[0,35] AM[0,50] MF[0,40] MM[,40] | N[1194494];A[658430];AA[345];L[1125];H[368870];HH[192] |  | P -Alaniiniaminotransferaasi |  | Plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4879 | p-alat |  |  | 149071 | 64729 | 3% | name | 100 |  | AF[,35] AM[,50] MF[,40] MM[,40] | N[31679];A[5797];H[46] | ABOVE <1%, BELOW 42% | P -Alaniiniaminotransferaasi |  | Plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4880 | p-alkalinenfosfataasi | u/l | u/l | 44236 | 12931 | 99% | name+unit+values | 0 | [52, 61, 67, 74, 81, 89, 99, 114, 154] | AF[35,105] AM[35,105] | N[1111];A[11557] |  |  |  | Plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 4881 | p-alkalinenfosfataasi |  |  | 564 | 459 | 1% | name+values | 35.11 | [54, 60, 67, 74, 81, 92, 104, 118, 169] | AF[35,105] AM[35,105] | N[250];L[6];H[105] |  |  |  | Plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 4882 | p-asat | u/l | u/l | 493773 | 147005 | 97% | name+unit+values | 0.01 | [17, 20, 22, 24, 27, 30, 35, 45, 70] | AF[15,35] AM[15,45] MF[15,50] MM[,50] | N[98292];A[95902];L[8753];H[32318] |  | P -Aspartaattiaminotransferaasi |  | Plasma |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4883 | p-asat |  |  | 15407 | 7872 | 3% | name | 100 |  | AF[15,35] AM[15,45] MF[,35] MM[,50] | N[477];A[1963];L[603];H[55] | ABOVE <1%, BELOW 7% | P -Aspartaattiaminotransferaasi |  | Plasma |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4884 | p-aspartaattiaminotransferaasi | u/l | u/l | 13617 | 8088 | 98% | name+unit+values | 0 | [15, 18, 20, 22, 25, 27, 31, 37, 54] | AF[15,35] AM[15,45] | N[828];A[3522];H[26] |  |  |  | Plasma |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4885 | p-fosfaatti,epäorgaaninen | mmol/l | mmol/l | 630 | 162 | 100% | name+unit+values | 0 | [0.88, 0.98, 1.05, 1.12, 1.19, 1.27, 1.37, 1.49, 1.68] |  | A[242] |  |  |  | Plasma |  | Phosphate [Moles/volume] in Serum or Plasma |
| 4886 | p-glutamyylitransferaasi | u/l | u/l | 9755 | 6046 | 99% | name+unit+values | 0 | [15, 19, 23, 28, 35, 47, 65, 99, 199] | AF[0,40] AM[0,60] | N[1204];A[3746];H[60] |  |  |  | Plasma |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 4887 | p-gt | u/l | u/l | 868237 | 255488 | 98% | name+unit+values | 0.02 | [15, 19, 23, 29, 37, 48, 67, 102, 195] | AF[0,40] AM[0,60] MF[,50] MM[,50] | N[161449];A[240265];AA[113];L[158];H[95421];HH[55] |  | P -Glutamyylitransferaasi |  | Plasma |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 4888 | p-gt |  |  | 17251 | 11371 | 2% | name | 100 |  | AF[,40] AM[0,60] MF[,50] MM[,50] | N[1119];A[2795];H[31] | ABOVE <1%, BELOW 11% | P -Glutamyylitransferaasi |  | Plasma |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 4889 | p-laktaattidehydrogenaasi | u/l | u/l | 5474 | 1534 | 96% | name+unit+values | 0 | [164, 179, 191, 204, 218, 233, 255, 287, 373] | AF[115,255] AM[115,255] | N[16];A[1905] |  |  |  | Plasma |  | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma |
| 4890 | p-ld | u/l | u/l | 239597 | 53783 | 99% | name+unit+values | 0.04 | [166, 183, 197, 211, 226, 243, 267, 308, 410] | AF[115,235] AM[115,235] | N[47600];A[77170];L[287];H[31227] |  | P -Laktaattidehydrogenaasi |  | Plasma |  | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma |
| 4891 | p-ld |  |  | 3166 | 1810 | 1% | name | 100 |  | AF[115,255] AM[115,255] | N[120];A[727];H[30] | ABOVE 7% | P -Laktaattidehydrogenaasi |  | Plasma |  | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma |
| 4892 | p-pi | mmol/l | mmol/l | 199521 | 29258 | 99% | name+unit+values | 0 | [0.74, 0.87, 0.96, 1.05, 1.13, 1.22, 1.34, 1.5, 1.78] | AF[0.76,1.41] AM[0.71,1.23] MF[1.2,1.8] MM[1.2,1.8] | N[53414];A[39531];L[10522];H[25642];HH[7] |  | P -Fosfaatti, epäorgaaninen |  | Plasma |  | Phosphate [Moles/volume] in Serum or Plasma |
| 4893 | p-pi |  |  | 2778 | 968 | 1% | name | 100 |  | AF[0.76,1.41] AM[0.71,1.23] MF[0.76,1.41] | N[19];A[1107];L[23] | BELOW 3% | P -Fosfaatti, epäorgaaninen |  | Plasma |  | Phosphate [Moles/volume] in Serum or Plasma |
| 4894 | p-reninm | mu/l | mu/l | 8339 | 5310 | 91% | name+unit+values | 0.32 | [3.1, 5.9, 9.8, 14.8, 21, 31.5, 48.7, 84, 184.3] | AF[4.4,46.1] AM[4.4,46.1] | N[1269];A[1261];L[213];H[464] |  | P -Reniini, konsentraatio |  | Plasma |  | Renin [Units/volume] in Plasma |
| 4895 | p-reninm |  |  | 838 | 700 | 9% | name+values | 49.05 | [3.3, 5.5, 8.4, 13.2, 19, 26.7, 39, 65, 150] | AF[4.4,46] AM[4.4,46] | N[35];A[267];H[9] | ABOVE 12%, BELOW 13% | P -Reniini, konsentraatio |  | Plasma |  | Renin [Units/volume] in Plasma |
| 4896 | pf-ada | u/l | u/l | 3896 | 3102 | 90% | name+unit+values | 0.13 | [4, 5, 7, 8, 9, 11, 14, 17, 25] |  | N[904] |  | Pf-Adenosiinideaminaasi |  | Pleural fluid |  | Adenosine deaminase [Enzymatic activity/volume] in Pleural fluid |
| 4897 | pf-ld | u/l | u/l | 5239 | 4019 | 93% | name+unit+values | 0.15 | [73, 95, 121, 153, 194, 250, 337, 496, 885.5] |  | N[880];A[21] |  | Pf-Laktaattidehydrogenaasi |  | Pleural fluid |  | Lactate dehydrogenase [Enzymatic activity/volume] in Pleural fluid |
| 4898 | pt-konsulp |  |  | 3588 | 3317 | 100% | name | 100 |  |  | N[45];A[27];AA[22] |  | Pt-Patologian konsultaatio |  | Patient |  | Pathology consultation |
| 4899 | s-ace | u/l | u/l | 2203 | 1402 | 74% | name+unit+values | 0.18 | [20, 28, 34, 38, 43, 48, 54, 61, 75] | AF[20,60] AM[20,60] | N[27];A[721] |  |  | Angiotensiini-1-konvertaasi | Serum |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma |
| 4900 | s-ace |  |  | 782 | 684 | 26% | name+values | 20.46 | [22, 31, 35, 39, 43, 47, 52, 58, 66] | AF[20,60] AM[20,60] | N[9];A[287] | BELOW 18% |  | Angiotensiini-1-konvertaasi | Serum |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma |
| 4901 | s-ada | u/l | u/l | 4425 | 3204 | 94% | name+unit+values | 1.24 | [7, 8, 9, 10, 12, 13, 15, 17, 21] | AF[,15] AM[,15] | N[564];A[1019];H[171] |  | S -Adenosiinideaminaasi |  | Serum |  | Adenosine deaminase [Enzymatic activity/volume] in Serum or Plasma |
| 4902 | s-afos | u/l | u/l | 72425 | 47232 | 98% | name+unit+values | 0 | [49, 57, 63, 69, 75, 81, 90, 103, 128] | AF[35,105] AM[35,105] MF[80,210] | N[26003];A[3763];L[664];H[9192] |  | S -Alkalinen fosfataasi |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 4903 | s-afos |  |  | 1161 | 1028 | 2% | name+values | 43.41 | [69, 105, 115, 124, 134, 142, 154, 180, 245] | AF[35,105] AM[35,105] | N[70];A[244];L[104];H[150] |  | S -Alkalinen fosfataasi |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 4904 | s-afos-is |  |  | 9621 | 7565 | 99% | name | 100 |  |  | N[1525] |  | S -Alkalinen fosfataasi, isoentsyymit |  | Serum | Isoenzymes | Alkaline phosphatase isoenzymes panel - Serum or Plasma |
| 4905 | s-alaniiniaminotransferaasi | u/l | u/l | 1879 | 1427 | 97% | name+unit+values | 0 | [14, 17, 20, 23, 26, 30, 35, 42, 55] | AF[0,35] AM[0,50] | N[1583];A[296] |  |  |  | Serum |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4906 | s-alat | u/l | u/l | 367414 | 137876 | 99% | name+unit+values | 0 | [14, 17, 20, 23, 26, 30, 35, 43, 57] | AF[,35] AM[,50] MF[,35] MM[,50] | N[114134];A[3924];L[211];H[69154] |  | S -Alaniiniaminotransferaasi |  | Serum |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4907 | s-alat |  |  | 4778 | 3825 | 1% | name+values | 83.76 | [14, 17, 21, 24, 27, 33, 40, 48, 67] | AF[,35] AM[,50] MF[,35] | N[590];A[125];L[40];H[34] | BELOW 61% | S -Alaniiniaminotransferaasi |  | Serum |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4908 | s-alkalinenfosfataasi,isoentsyymit |  |  | 528 | 440 | 100% | name | 100 |  |  | N[24] |  |  |  | Serum |  | Alkaline phosphatase isoenzymes panel - Serum or Plasma |
| 4909 | s-asat | u/l | u/l | 24809 | 16379 | 98% | name+unit+values | 0 | [18, 21, 23, 25, 27, 29, 33, 38, 50] | AF[15,35] AM[15,45] MF[15,35] | N[5802];A[573];L[358];H[3771] |  | S -Aspartaattiaminotransferaasi |  | Serum |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4910 | s-aspartaattiaminotransferaasi | u/l | u/l | 557 | 478 | 99% | name+unit+values | 0 | [18, 20, 22, 23, 25, 27, 30, 33, 40] | AF[15,35] AM[15,45] | N[500];A[57] |  |  |  | Serum |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4911 | s-glutamyylitransferaasi | u/l | u/l | 866 | 742 | 100% | name+unit+values | 0 | [12, 15, 17, 20, 24, 29, 38, 51, 84] | AF[0,40] AM[0,60] | N[690];A[167] |  |  |  | Serum |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 4912 | s-glutamyylitransferaasi-desialotransferriini |  |  | 755 | 482 | 100% | name+values | 34.04 | [2.7, 3, 3.2, 3.4, 3.5, 3.7, 3.9, 4.1, 4.5] |  | N[151];A[89];H[40] |  |  |  | Serum |  | Gamma glutamyl transferase and Carbohydrate deficient transferrin index in Serum or Plasma |
| 4913 | s-gt | u/l | u/l | 195067 | 100360 | 99% | name+unit+values | 0 | [13, 16, 19, 22, 27, 33, 41, 55, 85] | AF[,40] AM[,60] MF[,40] | N[48116];A[2967];L[36];H[40514] |  | S -Glutamyylitransferaasi |  | Serum |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 4914 | s-gt |  |  | 1284 | 1104 | 1% | name+values | 44.55 | [12, 16, 19, 22, 27, 32, 43, 58, 98] | AF[,40] AM[10,60] | N[348];A[97];L[9];H[29] | BELOW 15% | S -Glutamyylitransferaasi |  | Serum |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 4915 | s-ld | u/l | u/l | 5496 | 2515 | 99% | name+unit+values | 0 | [144, 159, 170, 181, 193, 206, 223, 247, 307] | AF[105,205] AM[105,205] | N[527];A[1257];H[446] |  | S -Laktaattidehydrogenaasi |  | Serum |  | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma |
| 4916 | s-tymidk | u/l | u/l | 1895 | 1027 | 90% | name+unit+values | 0.11 | [4, 5.6, 6.7, 7.9, 9.2, 11, 14.3, 21.2, 43.7] | AF[,8] AM[,8] | N[102];A[928];H[165] |  | S -Tymidiinikinaasi |  | Serum |  | Thymidine kinase [Enzymatic activity/volume] in Serum or Plasma |
| 4917 | u-pi | mmol/l | mmol/l | 828 | 356 | 90% | name+unit+values | 0.12 | [5.1, 7.8, 10.8, 13.4, 16.6, 20.4, 24.9, 31.4, 40] |  | N[198] |  | U -Fosfaatti, epäorgaaninen |  | Urine |  | Phosphate [Moles/volume] in Urine |

