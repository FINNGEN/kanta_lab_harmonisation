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
Here is group 6.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3035062 | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 2,690 |
| 3036185 | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 44,200 |
| 3014429 | Appearance of Body fluid | LOINC | TRUE |  | 1.000 | 2,701,720 |
| 3014891 | Appearance of Pleural fluid | LOINC | TRUE |  | 1.000 | 117,490 |
| 3015421 | Appearance of Peritoneal fluid | LOINC | TRUE |  | 1.000 | 128,660 |
| 3024263 | Appearance of Synovial fluid | LOINC | TRUE |  | 1.000 | 114,780 |
| 3023410 | Appearance of Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 117,320 |
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 71,435,870 |
| 3035124 | Erythrocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 72,649,860 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 2,402,890 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 28,332,170 |
| 3035583 | Leukocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 76,162,200 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3001008 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.950 | 11,910,750 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.946 | 16,160 |
| 3001494 | Erythrocytes [#/volume] in Urine sediment by Microscopy high power field | LOINC | TRUE | 10*3/L | 0.944 | 12,195,060 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.935 | 3,119,440 |
| 3043366 | Epithelial cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.928 | 463,900 |
| 3015023 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.925 | 3,211,370 |
| 3042062 | Epithelial cells.non-squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.924 | 4,094,730 |
| 3043507 | Leukocytes [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.923 | 29,270 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3020138 | Lactate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.913 | 1,082,580 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3013094 | Hepatic function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.909 | 275,740 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.907 | 102,780 |
| 21491077 | Lactyl lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.907 | 0 |
| 3011760 | Epithelial cells.extrarenal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.906 | 50,240 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 3050658 | Leukocyte clumps [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.905 | 2,169,020 |
| 4056982 | Synovial fluid appearance | SNOMED | TRUE |  | 0.903 | 0 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 836,870 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.902 | 4,651,140 |
| 40762097 | Lactate [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.900 | 0 |
| 3020156 | D-Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 43055189 | Lymphocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.899 | 0 |
| 40761550 | Erythrocyte clumps [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.898 | 84,430 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.897 | 0 |
| 42870305 | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.896 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 1092217 | Leukocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.895 | 0 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.894 | 7,220 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 40762125 | Lactate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.893 | 489,350 |
| 3004472 | Leukocytes [#/area] in Sputum by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.893 | 0 |
| 3020322 | Bladder cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.891 | 0 |
| 42870307 | Alkaline phosphatase.placental 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.890 | 0 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.890 | 233,686,740 |
| 4065661 | Cerebrospinal fluid appearance | SNOMED | TRUE |  | 0.888 | 0 |
| 4056999 | Pleural fluid appearance | SNOMED | TRUE |  | 0.888 | 0 |
| 1092445 | Erythrocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.884 | 0 |
| 3048267 | Leukocytes [#/area] in Semen by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.884 | 38,800 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.883 | 144,830 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 0.881 | 197,850 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3039057 | Leukocytes [#/area] in Stool by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.879 | 21,750 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.878 | 225,450 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3043863 | Epithelial casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.876 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 40759053 | Lactate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3038812 | Alkaline phosphatase.liver 1 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.872 | 0 |
| 40766281 | Leukocytes [#/volume] by Microscopy high power field in Urine sediment collected for unspecified duration | LOINC | TRUE | 10*9/L | 0.870 | 0 |
| 3039637 | Appearance of Spun Peritoneal fluid | LOINC | TRUE |  | 0.870 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3046731 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.869 | 154,750 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3026863 | Hepatic function 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.868 | 131,830 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.868 | 0 |
| 40762910 | Lactate [Moles/volume] in Serum or Plasma --post exercise | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.868 | 0 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 3042572 | Alkaline phosphatase.liver 2 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 0 |
| 3051014 | Leukocytes [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.865 | 1,429,420 |
| 3026942 | Alkaline phosphatase.liver 2/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.865 | 2,620 |
| 3021434 | Alkaline phosphatase.liver 1/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.864 | 2,710 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 40761861 | Erythrocytes [#/area] in Semen by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.861 | 4,230 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.859 | 64,100 |
| 3041209 | Appearance of Peritoneal dialysis fluid | LOINC | TRUE |  | 0.857 | 6,240 |
| 3033870 | Appearance of Spun Cerebral spinal fluid | LOINC | TRUE |  | 0.856 | 91,940 |
| 3038529 | Appearance of Spun Synovial fluid | LOINC | TRUE |  | 0.854 | 0 |
| 3004595 | Liver cytosol Ab [Presence] in Serum | LOINC | TRUE |  | 0.854 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 44817126 | Erythrocytes [#/area] in Synovial fluid by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.852 | 0 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 46235778 | Appearance of Cerebral spinal fluid--2nd tube | LOINC | TRUE |  | 0.851 | 0 |
| 3040784 | Appearance of Spun Pleural fluid | LOINC | TRUE |  | 0.849 | 0 |
| 3048402 | Erythrocytes [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.849 | 1,298,800 |
| 46235777 | Appearance of Cerebral spinal fluid--1st tube | LOINC | TRUE |  | 0.849 | 0 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 46235779 | Appearance of Cerebral spinal fluid--3rd tube | LOINC | TRUE |  | 0.846 | 0 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.842 | 11,270 |
| 3042421 | RBC casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.839 | 2,001,330 |
| 46235780 | Appearance of Cerebral spinal fluid--4th tube | LOINC | TRUE |  | 0.838 | 0 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 0.833 | 282,360 |
| 3007636 | Appearance of Pericardial fluid | LOINC | TRUE |  | 0.832 | 2,790 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.829 | 1,136,100 |
| 3028053 | Eosinophils [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.829 | 28,720 |
| 3001729 | Color of Synovial fluid | LOINC | TRUE |  | 0.826 | 149,080 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.824 | 267,200 |
| 3020458 | Soluble liver Ab [Presence] in Serum | LOINC | TRUE |  | 0.819 | 0 |
| 3010437 | Character of Cerebral spinal fluid | LOINC | TRUE |  | 0.817 | 6,990 |
| 40760858 | Liver cytosol Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.816 | 0 |
| 3029810 | Clarity of Cerebral spinal fluid | LOINC | TRUE |  | 0.816 | 84,710 |
| 3038077 | Color of Cerebral spinal fluid | LOINC | TRUE |  | 0.812 | 162,900 |
| 4057617 | Ascitic fluid appearance | SNOMED | TRUE |  | 0.808 | 0 |
| 3029287 | Urinalysis microscopic panel [#/volume] - Urine by Automated count | LOINC | TRUE |  | 0.803 | 131,020 |
| 3041668 | Urinalysis microscopic panel [#/area] - Urine sediment by Automated count | LOINC | TRUE |  | 0.802 | 69,690 |
| 36031200 | Hepatocellular carcinoma risk panel - Serum or Plasma | LOINC | TRUE |  | 0.802 | 0 |
| 3021660 | Color of Peritoneal fluid | LOINC | TRUE |  | 0.800 | 170,480 |
| 3002708 | Liver kidney microsomal 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.798 | 7,800 |
| 40759838 | Liver cytosol Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.797 | 0 |
| 3009731 | Liver kidney microsomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.797 | 190,160 |
| 3966204 | Leukemia and lymphoma immunophenotyping in Specimen Document by Flow cytometry (FC) | LOINC | TRUE |  | 0.796 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.794 | 989,750 |
| 3965374 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.791 | 0 |
| 40480857 | Evaluation of peritoneal fluid | SNOMED | TRUE |  | 0.783 | 0 |
| 40757360 | Lymphoma - T-cell screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.781 | 0 |
| 3044715 | Alkaline phosphatase.liver [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.781 | 0 |
| 3000809 | Color of Pleural fluid | LOINC | TRUE |  | 0.780 | 120,830 |
| 3041112 | Appearance of Spun Pericardial fluid | LOINC | TRUE |  | 0.779 | 0 |
| 4098135 | Hepatic function panel | SNOMED | TRUE |  | 0.777 | 7,504,200 |
| 3032249 | Soluble liver Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.777 | 0 |
| 645820 | Liver cytosol Ab [Measurement] in Serum | LOINC | FALSE |  | 0.777 | 0 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.777 | 0 |
| 3012027 | Character of Synovial fluid | LOINC | TRUE |  | 0.776 | 0 |
| 3045592 | Acute leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.775 | 1,250 |
| 36659896 | Hepatitis C virus Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.773 | 0 |
| 4091285 | Total exercise time | SNOMED | TRUE |  | 0.772 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 3047142 | Chronic leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.769 | 0 |
| 40757357 | Lymphoma panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.768 | 66,260 |
| 3031757 | Liver cytosol Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.768 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.768 | 0 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.765 | 655,680 |
| 3015579 | Color of Body fluid | LOINC | TRUE |  | 0.763 | 1,978,170 |
| 3048564 | Hepatitis C virus FibroSURE panel - Serum or Plasma | LOINC | TRUE |  | 0.761 | 7,290 |
| 40757359 | Lymphoma - CLL screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.760 | 2,190 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.760 | 0 |
| 42870522 | Lymphocyte proliferation antigen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.756 | 0 |
| 40757358 | Lymphoma - acute screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.755 | 0 |
| 3038183 | Appearance of Spun Body fluid | LOINC | TRUE |  | 0.754 | 25,780 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.744 | 0 |
| 44786996 | Sodium and Potassium panel [Moles/volume] - Blood | LOINC | TRUE |  | 0.743 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.739 | 2,250 |
| 3044298 | Cell count and Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.738 | 30,610 |
| 40760944 | Appearance of Dialysis fluid | LOINC | TRUE |  | 0.737 | 0 |
| 3044290 | Cell count panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.735 | 15,300 |
| 4057464 | Synovial fluid examination | SNOMED | TRUE |  | 0.730 | 0 |
| 40771023 | Appearance of Vitreous fluid | LOINC | TRUE |  | 0.729 | 0 |
| 3045783 | Sodium and Potassium panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.728 | 0 |
| 1001880 | Clarity of Body fluid | LOINC | TRUE |  | 0.725 | 0 |
| 42870519 | Lymphocyte proliferation mitogen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.721 | 0 |
| 3044481 | Immunodeficiency panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.719 | 0 |
| 3009663 | Fluid output [Appearance] | LOINC | TRUE |  | 0.718 | 0 |
| 3036663 | Lymphocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.717 | 2,620,500 |
| 1616714 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Lower respiratory specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.717 | 0 |
| 36304575 | Protein and creatinine panel - Urine | LOINC | TRUE |  | 0.709 | 280,910 |
| 648566 | Sodium/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.700 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 3964859 | Duration of physical activity | LOINC | TRUE |  | 0.693 | 0 |
| 40758541 | Exercise distance unspecified time | LOINC | TRUE |  | 0.687 | 0 |
| 21492525 | Creatine, guanidinoacetate and creatinine panel - Urine | LOINC | TRUE |  | 0.685 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 1092102 | Creatine, guanidinoacetate and creatinine panel - Serum or Plasma | LOINC | TRUE |  | 0.677 | 0 |
| 3047005 | Sodium/Creatinine [Ratio] in Urine | LOINC | TRUE | mol/kg | 0.674 | 45,960 |
| 40760099 | Sodium/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | mol/kg | 0.667 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.665 | 0 |
| 44806219 | Urinary flow time | SNOMED | TRUE |  | 0.656 | 0 |
| 1988480 | Duration of muscle exercise | LOINC | TRUE |  | 0.656 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.654 | 0 |
| 4088671 | Time since previous micturition | SNOMED | TRUE |  | 0.654 | 0 |
| 4092796 | Test duration | SNOMED | TRUE |  | 0.653 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 4090798 | Urinary voiding total flow time | SNOMED | TRUE |  | 0.645 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.638 | 19,566,170 |
| 3965425 | Duration of vigorous activity | LOINC | TRUE |  | 0.636 | 0 |
| 4090812 | Duration of micturition | SNOMED | TRUE |  | 0.633 | 0 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |
| 1002185 | Exercise distance in 24 hour | LOINC | TRUE |  | 0.623 | 0 |
| 21493222 | Voiding time by Uroflowmetry | LOINC | TRUE |  | 0.622 | 0 |
| 3965828 | Duration of intense heart rate zone | LOINC | TRUE |  | 0.619 | 0 |
| 4090343 | Urinary times | SNOMED | TRUE |  | 0.617 | 0 |
| 3965263 | Duration of light heart rate zone | LOINC | TRUE |  | 0.614 | 0 |
| 4227850 | Timed urine volume | SNOMED | TRUE |  | 0.612 | 0 |
| 21493224 | Time to max urine flow by Uroflowmetry | LOINC | TRUE |  | 0.611 | 0 |
| 3002473 | Heart rate measure duration | LOINC | TRUE |  | 0.609 | 0 |
| 4092644 | Rate of urinary bladder filling | SNOMED | TRUE |  | 0.605 | 0 |
| 21493218 | Flow time by Uroflowmetry | LOINC | TRUE |  | 0.595 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 179 | -unäkö-n |  |  | 789 | 675 | 100% | name | 100 |  |  | N[364] |  |  |  |  |  | Appearance of Body fluid |
| 180 | as-unäkö-o |  |  | 1894 | 1014 | 100% | name | 100 |  |  | N[626] |  | As-Ulkonäkö (kval) |  | Ascitic fluid | Qualitative test (also semi-quantitative) | Appearance of Peritoneal fluid |
| 181 | b-nakkrea |  |  | 501 | 341 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Sodium and Potassium and Creatinine panel - Blood |
| 182 | bm-lmark-h |  |  | 584 | 459 | 100% | name | 100 |  |  | N[256] |  |  |  | Bone marrow |  | Leukemia and lymphoma immunophenotyping panel - Bone marrow by Flow cytometry |
| 183 | digiekgmak |  |  | 1216 | 837 | 100% | name | 100 |  |  |  |  |  |  |  |  | 12 lead EKG panel |
| 184 | ekg |  |  | 2586 | 1456 | 100% | name+values | 94.74 | [4062000, 7092000, 9092000, 11110000, 14010000, 16090000, 20050000, 23120000, 27110000] |  | N[1140] |  |  |  |  |  | 12 lead EKG panel |
| 185 | hoiekg |  |  | 747 | 626 | 100% | name | 100 |  |  |  | POS 3% |  |  |  |  | 12 lead EKG panel |
| 186 | jäku |  |  | 849 | 836 | 100% | name | 100 |  |  | N[680] |  |  |  |  |  |  |
| 187 | laktpika | mmol/l | mmol/l | 1191 | 889 | 99% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1.1, 1.3, 1.5, 1.8, 2.2, 3] | AM[0.6,2.4] | A[280] |  |  |  |  |  | Lactate [Moles/volume] in Blood |
| 188 | li-lmark-h |  |  | 675 | 301 | 100% | name | 100 |  |  | N[268] |  |  |  | Cerebrospinal fluid |  | Leukemia and lymphoma immunophenotyping panel - Cerebral spinal fluid by Flow cytometry |
| 189 | li-unäkö-n |  |  | 7696 | 4807 | 100% | name | 100 |  |  | N[2436] |  |  |  | Cerebrospinal fluid |  | Appearance of Cerebral spinal fluid |
| 190 | li-unäkö-o |  |  | 9608 | 6075 | 100% | name | 100 |  |  | N[2294] |  | Li-Ulkonäkö (kval) |  | Cerebrospinal fluid | Qualitative test (also semi-quantitative) | Appearance of Cerebral spinal fluid |
| 191 | lääkmää |  |  | 1015 | 286 | 67% | name | 100 |  |  |  |  |  |  |  |  |  |
| 192 | maksa-1-is | u/l | u/l | 1048 | 923 | 94% | name+unit+values | 0 | [35, 46, 53, 61, 70, 78, 89, 109, 158] | AF[,68] AM[,67] | A[547] |  |  |  |  | Isoenzymes | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 193 | maksa-2-is | u/l | u/l | 1051 | 927 | 94% | name+unit+values | 0 | [4, 5, 6, 7, 9, 12, 18, 28, 56] | AF[,12] AM[,12] | A[432] |  |  |  |  | Isoenzymes | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 194 | mb-k-veka | mmol/l | mmol/l | 2503 | 51 | 96% | name+unit | 0 |  |  |  |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 195 | mb-na-veka | mmol/l | mmol/l | 2502 | 51 | 96% | name+unit | 0 |  |  |  |  |  |  |  |  | Sodium [Moles/volume] in Blood |
| 196 | p-k-veka | mmol/l | mmol/l | 22018 | 7621 | 96% | name+unit+values | 0 | [3.5, 3.7, 3.8, 4, 4.1, 4.2, 4.3, 4.5, 4.8] | AF[3.3,4.8] AM[3.3,4.8] MF[3.3,4.8] MM[3.3,4.8] | A[3153] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 197 | p-k-veka |  |  | 968 | 809 | 4% | name+values | 88.12 | [3.5, 3.8, 3.8, 3.9, 4, 4.1, 4.3, 4.5, 4.7] | AF[3.3,4.8] AM[3.3,4.8] | A[10] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 198 | p-k. | mmol/l | mmol/l | 1513 | 743 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.4, 4.6] | AF[3.3,4.9] | A[87] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 199 | p-k: | mmol/l | mmol/l | 625 | 280 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.9, 4, 4.1, 4.3, 4.5, 4.6, 4.9] |  | A[85] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 200 | p-lakveka | mmol/l | mmol/l | 1581 | 550 | 98% | name+unit+values | 0 | [0.9, 1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.1, 2.8] |  | A[290] |  |  |  | Plasma |  | Lactate [Moles/volume] in Serum or Plasma |
| 201 | p-na-veka | mmol/l | mmol/l | 22020 | 7618 | 96% | name+unit+values | 0 | [133, 136, 137, 138, 139, 140, 141, 142, 144] | AF[137,144] AM[137,144] MF[137,144] MM[137,144] | A[7174] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 202 | p-na-veka |  |  | 964 | 808 | 4% | name+values | 87.97 | [132, 136, 138, 139, 140, 141, 142, 142, 144] | AF[137,144] AM[137,144] MM[137,144] | A[35] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 203 | pf-unäkö-o |  |  | 5106 | 3352 | 100% | name | 100 |  |  | N[1675] |  | Pf-Ulkonäkö (kval) |  | Pleural fluid | Qualitative test (also semi-quantitative) | Appearance of Pleural fluid |
| 204 | pika-ekg |  |  | 954 | 652 | 100% | name | 100 |  |  |  |  |  |  |  |  | 12 lead EKG panel |
| 205 | pt-ekg |  |  | 14773 | 6114 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 12 lead EKG panel |
| 206 | pt-tk-ekg |  |  | 522 | 354 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 12 lead EKG panel |
| 207 | pt-tko-ekg |  |  | 1342 | 726 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 12 lead EKG panel |
| 208 | rakkoaika | h | h | 61377 | 21514 | 97% | name+unit+values | 0.55 | [2, 3, 4, 4, 4, 5, 6, 7, 8] |  | N[3627] |  |  |  |  |  | Time urine held in bladder [Time] |
| 209 | rakkoaika |  |  | 1603 | 1319 | 3% | name | 98.07 |  |  | N[8] | ABOVE <1% |  |  |  |  | Time urine held in bladder [Time] |
| 210 | ras.aika |  |  | 28318 | 7898 | 100% | name | 100 |  |  |  |  |  |  |  |  | Exercise duration [Time] |
| 211 | s-maksaab |  |  | 1129 | 712 | 100% | name | 100 |  |  | N[171] | NEG <1% |  |  | Serum |  | Liver Ab [Presence] in Serum |
| 212 | s-makspak |  |  | 778 | 587 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Hepatic function panel - Serum or Plasma |
| 213 | s-pakkas |  |  | 1479 | 749 | 100% | name | 100 |  |  | N[386] |  |  |  | Serum |  |  |
| 214 | s-pakkask |  |  | 1070 | 147 | 100% | name | 100 |  |  | N[113] |  |  |  | Serum |  |  |
| 215 | s-pakkasl |  |  | 927 | 241 | 100% | name | 100 |  |  | N[124] |  |  |  | Serum |  |  |
| 216 | s-pakkasn |  |  | 563 | 204 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 217 | s-tk-äpkl |  |  | 523 | 404 | 100% | name | 100 |  |  | N[100] |  |  |  | Serum |  |  |
| 218 | satks,haj |  |  | 1150 | 341 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 219 | sjukhus |  |  | 698 | 230 | 100% | name | 100 |  |  | N[698] |  |  |  |  |  |  |
| 220 | sy-unäkö-n |  |  | 923 | 762 | 100% | name | 100 |  |  | N[26] |  |  |  | Synovial fluid |  | Appearance of Synovial fluid |
| 221 | sy-unäkö-o |  |  | 9388 | 5793 | 100% | name | 100 |  |  | N[2719] |  | Sy-Ulkonäkö (kval) |  | Synovial fluid | Qualitative test (also semi-quantitative) | Appearance of Synovial fluid |
| 222 | tark1 |  |  | 1833 | 1538 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 223 | tark2 |  |  | 4298 | 3638 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 224 | tark2b |  |  | 16335 | 14114 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 225 | ts-lmarkfc |  |  | 980 | 776 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Leukemia and lymphoma immunophenotyping panel - Tissue by Flow cytometry |
| 226 | u-sakka |  |  | 2747 | 1892 | 100% | name | 100 |  |  | N[875] |  |  | Sakka | Urine |  | Urinalysis microscopic panel - Urine |
| 227 | u-sakka,epit |  |  | 1253 | 611 | 100% | name+values | 71.35 | [0, 0, 0, 0, 0, 0, 0, 1, 2] |  |  | NEG 1% |  |  | Urine |  | Epithelial cells [#/area] in Urine sediment by Microscopy high power field |
| 228 | u-sakka,eryt | u/field | u/field | 1249 | 652 | 91% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 3, 7] | AF[0,2] AM[0,2] | N[59];H[27] |  |  |  | Urine |  | Erythrocytes [#/area] in Urine sediment by Microscopy high power field |
| 229 | u-sakka,leuk | u/field | u/field | 1089 | 623 | 81% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 2, 5, 10] | AF[0,4] AM[0,4] | N[75];H[10] |  |  |  | Urine |  | Leukocytes [#/area] in Urine sediment by Microscopy high power field |

