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
Here is group 127.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 2,559,630 |
| 3035583 | Leukocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 76,162,200 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 375,926,800 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 1.000 | 11,507,800 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 1,687,850 |
| 3023199 | Leukocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 1.000 | 73,380 |
| 3000475 | Leukocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*6/L | 1.000 | 33,280 |
| 3016543 | Leukocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 1.000 | 149,180 |
| 3051232 | Leukocytes [#/volume] in Dialysis fluid | LOINC | TRUE | 10*9/L | 1.000 | 0 |
| 3029856 | Leukocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 1.000 | 6,270 |
| 3023487 | Leukocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 1.000 | 32,990 |
| 3045414 | Leukocytes [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,498,510 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.960 | 0 |
| 1092245 | Leukocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.955 | 0 |
| 1988100 | Leukocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.946 | 0 |
| 40770957 | Leukocytes [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.943 | 0 |
| 3033206 | Leukocytes other [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.941 | 0 |
| 3040562 | Leukocytes [#/volume] in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | 10*9/L | 0.940 | 0 |
| 3033183 | Leukocytes other [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.936 | 0 |
| 3011710 | Leukocytes other [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.935 | 0 |
| 3002125 | Leukocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*6/L | 0.934 | 17,720 |
| 3002858 | Leukocytes [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.934 | 157,370 |
| 3033822 | Leukocytes [#/volume] in Peritoneal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.933 | 19,060 |
| 40760956 | Leukocytes [#/volume] in Dialysis fluid by Manual count | LOINC | TRUE | 10*9/L | 0.933 | 0 |
| 3033195 | Leukocytes other [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.931 | 0 |
| 3023694 | Leukocytes [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*6/L | 0.928 | 132,110 |
| 3033878 | Leukocytes [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*6/L | 0.924 | 137,020 |
| 3037822 | Leukocytes [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.924 | 106,750 |
| 3043507 | Leukocytes [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.923 | 29,270 |
| 3038189 | Leukocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*6/L | 0.923 | 13,300 |
| 3037296 | Leukocytes [#/volume] in Pleural fluid by Automated count | LOINC | TRUE | 10*9/L | 0.921 | 12,230 |
| 3026446 | Leukocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.919 | 267,510 |
| 3033169 | Leukocytes other [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.919 | 121,490 |
| 40760954 | Leukocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.917 | 57,400 |
| 3012720 | Neutrophils [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.914 | 0 |
| 3052389 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.911 | 0 |
| 3029315 | Leukocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.911 | 2,363,030 |
| 3005489 | Leukocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.908 | 1,484,820 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 21,580 |
| 3033463 | Neutrophils [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.905 | 59,040 |
| 3050658 | Leukocyte clumps [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.905 | 2,169,020 |
| 3030833 | Lymphocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.904 | 7,670 |
| 42868609 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Pleural fluid | LOINC | TRUE | 10*9/L | 0.902 | 0 |
| 3004560 | Lymphocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.902 | 108,590 |
| 3031154 | Granulocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.901 | 40,790 |
| 3002864 | Erythrocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.900 | 4,886,040 |
| 43055189 | Lymphocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.899 | 0 |
| 3022547 | Leukocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.898 | 407,940 |
| 44786797 | Granulocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.898 | 0 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.898 | 221,540 |
| 40771016 | Leukocytes other [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.896 | 0 |
| 3008359 | Neutrophils [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.896 | 9,840 |
| 1092217 | Leukocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.895 | 0 |
| 3009328 | Leukocytes [#/volume] in Pericardial fluid | LOINC | TRUE | 10*6/L | 0.894 | 1,480 |
| 3004472 | Leukocytes [#/area] in Sputum by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.893 | 0 |
| 3030845 | Lymphocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.890 | 3,820 |
| 3037442 | Leukocytes other [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,020 |
| 3014749 | Leukocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.889 | 4,275,810 |
| 3030862 | Granulocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.889 | 0 |
| 3040340 | Leukocytes [Presence] in Urine by Visual | LOINC | TRUE |  | 0.889 | 3,590 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 2,008,570 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.887 | 213,920,280 |
| 3029474 | Leukocytes [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.887 | 82,080 |
| 3031142 | Granulocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.886 | 6,450 |
| 3021538 | Neutrophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.886 | 4,140 |
| 40771017 | Leukocytes other [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 0 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.885 | 5,093,210 |
| 3040517 | Leukocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.885 | 379,610 |
| 3000348 | Leukocyte esterase [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.884 | 121,712,060 |
| 3048267 | Leukocytes [#/area] in Semen by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.884 | 38,800 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.883 | 21,201,480 |
| 40771018 | Leukocytes other [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.883 | 0 |
| 3046986 | Leukocytes [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.882 | 0 |
| 3044435 | Leukocytes [#/volume] in Cerebral spinal fluid --3rd tube | LOINC | TRUE | 10*6/L | 0.882 | 0 |
| 3032064 | Lymphocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.881 | 4,660 |
| 43054906 | Leukocytes [Presence] in Specimen by Gram stain | LOINC | TRUE |  | 0.880 | 2,294,240 |
| 40761899 | Leukocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.880 | 94,940 |
| 3039057 | Leukocytes [#/area] in Stool by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.879 | 21,750 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 267,765,170 |
| 44786796 | Mononuclear cells [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.877 | 0 |
| 4077498 | Leukocytes in urine | SNOMED | TRUE |  | 0.876 | 37,480 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.876 | 211,150 |
| 3053267 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Body fluid | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 0.873 | 362,010,460 |
| 3001657 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood | LOINC | TRUE | 10*9/L | 0.873 | 1,860,570 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.872 | 1,329,480 |
| 40766281 | Leukocytes [#/volume] by Microscopy high power field in Urine sediment collected for unspecified duration | LOINC | TRUE | 10*9/L | 0.870 | 0 |
| 3044629 | Leukocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.867 | 1,250 |
| 3051014 | Leukocytes [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.865 | 1,429,420 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.862 | 5,921,990 |
| 40762526 | Lymphocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.862 | 4,430 |
| 1092445 | Erythrocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.857 | 0 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.857 | 2,900 |
| 1091922 | Leukocytes [#/volume] in Urethra by Wet preparation | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3010910 | Erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.856 | 11,519,080 |
| 3042804 | Leukocyte esterase+Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.852 | 167,470 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 1091414 | Leukocyte esterase [Presence] in Urine | LOINC | TRUE |  | 0.846 | 0 |
| 40771454 | Erythrocytes [#/volume] by Light microscopy in Urine sediment collected for unspecified duration | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 646576 | Leukocytes [Presence] in Bronchial specimen by Light microscopy | LOINC | FALSE |  | 0.842 | 0 |
| 40763086 | Leukocyte esterase [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.842 | 754,820 |
| 3044864 | Leukocytes [Presence] in Semen | LOINC | TRUE |  | 0.837 | 2,760 |
| 3042503 | Neutrophils/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.837 | 4,430 |
| 3004879 | Leukocytes [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.836 | 12,120 |
| 3048433 | Leukocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.835 | 0 |
| 646190 | Leukocytes [Presence] in Aspirate by Light microscopy | LOINC | FALSE |  | 0.820 | 0 |
| 40769421 | Lymphocytes/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.820 | 0 |
| 3002766 | Leukocytes [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.810 | 7,890 |
| 3030232 | Leukocytes other [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.771 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5547 | -leuk | e6/l | e6/l | 712 | 619 | 88% | name+unit+values | 0 | [133, 335, 654, 1153, 2063, 4200, 11000, 30000, 79300] |  | N[320] |  |  |  |  |  | Leukocytes [#/volume] in Body fluid |
| 5548 | as-leuk | e6/l | e6/l | 3089 | 1580 | 94% | name+unit+values | 0 | [60, 102, 148, 200, 288, 394, 582, 986, 2312] |  | N[799];A[175];HH[9] |  | As-Leukosyytit |  | Ascitic fluid |  | Leukocytes [#/volume] in Peritoneal fluid |
| 5549 | b-leuk | e9/l | e9/l | 10999117 | 474065 | 99% | name+unit+values | 0.02 | [4.4, 5.1, 5.7, 6.3, 6.9, 7.6, 8.4, 9.5, 11.6] | AF[3.4,8.2] AM[3.4,8.2] MF[4.5,13.5] MM[4.5,13.5] | N[2174939];A[2496987];AA[373];L[121416];LL[5496];H[1205870];HH[1565] |  | B -Leukosyytit |  | Blood |  | Leukocytes [#/volume] in Blood |
| 5550 | b-leuk | g/l | g/l | 776 | 637 | 0% | name+unit+values | 0 | [4.7, 5.3, 5.7, 6.1, 6.5, 7, 7.6, 8.3, 9.7] |  | N[612] |  | B -Leukosyytit |  | Blood |  | Leukocytes [#/volume] in Blood |
| 5551 | b-leuk |  |  | 93207 | 41163 | 1% | name | 100 |  | AF[3.4,8.2] AM[3.4,8.2] MF[3.4,8.2] MM[4.5,13] | N[2295];A[22665];AA[16];L[238];H[72] | ABOVE <1%, BELOW 1% | B -Leukosyytit |  | Blood |  | Leukocytes [#/volume] in Blood |
| 5552 | b-leukosyytit | e9/l | e9/l | 557709 | 106803 | 99% | name+unit+values | 0 | [4.4, 5.2, 5.7, 6.3, 6.85, 7.5, 8.3, 9.3, 11.3] | AF[3.4,8.2] AM[3.4,8.2] MF[3.4,8.2] MM[3.4,8.2] | N[62247];A[165972];AA[68];L[2007];H[16885];HH[14] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 5553 | b-leukosyytit |  |  | 3062 | 2209 | 1% | name | 100 |  | AF[3.4,8.2] AM[3.4,8.2] | N[109];A[46] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 5554 | cb-leuk | e9/l | e9/l | 915 | 541 | 95% | name+unit+values | 0 | [4.8, 5.7, 6.4, 7, 7.7, 8.3, 9.3, 10.4, 12.3] | AF[4,10] AM[4,10] | N[668];A[247] |  |  | Leukosyytit | Capillary blood |  | Leukocytes [#/volume] in Capillary blood |
| 5555 | di-leuk | e6/l | e6/l | 534 | 62 | 75% | name+unit+values | 0.56 | [5, 9, 17, 33, 70, 135, 342, 747, 3298] |  | A[128] |  | Di-Leukosyytit |  | Dialysis fluid |  | Leukocytes [#/volume] in Dialysis fluid |
| 5556 | erytrosyytit,virtsa | e6/l | e6/l | 9501 | 3275 | 97% | name+unit+values | 0 | [1.4, 2.2, 3.1, 4.3, 5.9, 8.3, 12.4, 23.2, 74.4] | AF[0,18] AM[0,18] MF[0,18] | N[27];A[2202] |  |  |  |  |  | Erythrocytes [#/volume] in Urine |
| 5557 | fb-leuk | e9/l | e9/l | 405590 | 43721 | 99% | name+unit+values | 0 | [4.5, 5.1, 5.7, 6.1, 6.6, 7.2, 7.9, 8.8, 10.4] | AF[3.4,8.2] AM[3.4,8.2] MF[3.4,8.2] MM[3.4,8.2] | N[19007];A[17692];AA[46];L[5829];H[87024];HH[52] |  |  | Leukosyytit | Fasting blood; Foreign body / implant |  | Leukocytes [#/volume] in Blood --fasting |
| 5558 | fb-leuk |  |  | 2978 | 2508 | 1% | name | 100 |  | AF[3.4,8.2] AM[3.4,8.2] | N[10];A[17];H[29] |  |  | Leukosyytit | Fasting blood; Foreign body / implant |  | Leukocytes [#/volume] in Blood --fasting |
| 5559 | fb-leukosyytit | e9/l | e9/l | 82339 | 24920 | 100% | name+unit+values | 0 | [4.5, 5.2, 5.7, 6.2, 6.7, 7.2, 7.9, 8.8, 10.3] | AF[3.4,8.2] AM[3.4,8.2] MF[4.5,13] | N[54782];A[4379];L[979];H[16744];HH[21] |  |  |  | Fasting blood; Foreign body / implant |  | Leukocytes [#/volume] in Blood --fasting |
| 5560 | fl-leuk |  |  | 661 | 370 | 100% | name | 100 |  |  | A[121] | POS 38%, NEG 11%, ABOVE 4%, BELOW 36% | Fl-Leukosyytit |  | Vaginal discharge |  | Leukocytes [#/volume] in Vaginal fluid |
| 5561 | leuk | e6/l | e6/l | 7422 | 4494 | 77% | name+unit+values | 0 | [0.5, 0.9, 1.2, 2, 3.3, 5.8, 10.8, 24.4, 69.2] | AF[0,10] AM[0,10] | A[590];H[1623];HH[74] |  |  | Leukosyytit |  |  | Leukocytes [#/volume] in Urine |
| 5562 | leuk |  |  | 2176 | 1341 | 23% | name | 100 |  | AF[0,10] AM[0,10] | A[364];H[1437];HH[112] | NEG <1%, ABOVE 88% |  | Leukosyytit |  |  | Leukocytes [#/volume] in Urine |
| 5563 | leuk-o |  |  | 8377 | 2076 | 100% | name | 100 |  |  | A[1892] | POS 23%, NEG 77% |  | Leukosyytit (kval) |  | Qualitative test (also semi-quantitative) | Leukocytes [Presence] in Specimen |
| 5564 | leukosyytit | e6/l | e6/l | 561 | 462 | 2% | name+unit+values | 0 | [0.4, 0.7, 1.1, 1.6, 2.4, 4, 7.9, 19.1, 108.4] | AF[0,10] AM[0,10] | N[304];A[72] |  |  |  |  |  | Leukocytes [#/volume] in Urine |
| 5565 | leukosyytit | e9/l | e9/l | 31100 | 9546 | 96% | name+unit+values | 0 | [4.6, 5.2, 5.7, 6.2, 6.7, 7.3, 8, 8.9, 10.4] | AF[3.4,8.2] AM[3.4,8.2] | N[11700];A[4777];L[224];H[3826] |  |  |  |  |  | Leukocytes [#/volume] in Blood |
| 5566 | leukosyytit |  |  | 664 | 502 | 2% | name+values | 49.7 | [2, 4.3, 5.2, 5.9, 6.5, 7, 7.9, 9.2, 10.4] | AF[3.4,8.2] AM[3.4,8.2] | N[173];A[117] | POS 2%, NEG 17%, ABOVE 1% |  |  |  |  | Leukocytes [#/volume] in Blood |
| 5567 | leukosyytit(kval) | estimate | estimate | 2276 | 1605 | 71% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[1325] |  |  |  |  |  | Leukocytes [Presence] in Specimen |
| 5568 | leukosyytit(kval) |  |  | 910 | 534 | 29% | name+values | 28.02 | [1, 1, 2, 2, 2, 3, 3, 3, 3] |  | N[263] | POS 79%, NEG 13% |  |  |  |  | Leukocytes [Presence] in Specimen |
| 5569 | leukosyytit,pikatesti,verestä | e9/l | e9/l | 630 | 281 | 100% | name+unit+values | 0 | [4.9, 5.6, 6.1, 6.7, 7.3, 7.8, 8.5, 9.3, 10.9] |  | A[214] |  |  |  |  |  | Leukocytes [#/volume] in Blood |
| 5570 | leukosyytit,verestä,osatutk.2474 | e9/l | e9/l | 3673 | 1419 | 99% | name+unit+values | 0 | [4.5, 5.3, 5.9, 6.5, 7, 7.7, 8.6, 9.8, 12.1] | AF[3.4,8.2] AM[3.4,8.2] | L[69];H[1226] |  |  |  |  |  | Leukocytes [#/volume] in Blood |
| 5571 | leukosyytit,virtsa | e6/l | e6/l | 8314 | 2994 | 98% | name+unit+values | 0 | [0.6, 1.2, 1.9, 3.1, 5.5, 11.5, 28.4, 96.8, 589.4] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[13];A[3432] |  |  |  |  |  | Leukocytes [#/volume] in Urine |
| 5572 | leukosyytit,virtsasta | e6/l | e6/l | 2922 | 1308 | 99% | name+unit+values | 0 | [0.5, 1, 1.8, 3, 5.4, 10.7, 26.9, 87.4, 437.5] | AF[,10] AM[,10] | A[539] |  |  |  |  |  | Leukocytes [#/volume] in Urine |
| 5573 | li-leuk | e6/l | e6/l | 14895 | 10215 | 94% | name+unit+values | 1.39 | [0, 0, 1, 1, 2, 3, 5, 11, 60] | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[2911];A[3073];H[1136];HH[29] |  | Li-Leukosyytit |  | Cerebrospinal fluid |  | Leukocytes [#/volume] in Cerebral spinal fluid |
| 5574 | li-leuk |  |  | 1019 | 866 | 6% | name+values | 85.87 | [0, 0, 1, 1, 1, 2, 3, 6, 25] | AF[0,5] AM[0,5] | N[6];A[100];H[11] | BELOW 49% | Li-Leukosyytit |  | Cerebrospinal fluid |  | Leukocytes [#/volume] in Cerebral spinal fluid |
| 5575 | pd-leuk | e6/l | e6/l | 2579 | 240 | 99% | name+unit+values | 0 | [10, 22, 45, 80, 153, 307, 642, 1502, 4194] |  | N[579];A[259] |  | Pd-Leukosyytit |  | Peritoneal dialysis fluid |  | Leukocytes [#/volume] in Peritoneal dialysis fluid |
| 5576 | pf-leuk | e6/l | e6/l | 7574 | 5228 | 95% | name+unit+values | 0 | [133, 243, 386, 563, 800, 1160, 1695, 2601, 4999] | AF[,1000] AM[0,1000] | N[1941];A[1003];L[62];H[92];HH[11] |  | Pf-Leukosyytit |  | Pleural fluid |  | Leukocytes [#/volume] in Pleural fluid |
| 5577 | se-leuk | e6/l | e6/l | 739 | 149 | 99% | name+unit+values | 0.14 | [10, 20, 41, 70, 130, 286, 755, 2024, 5801] |  | N[23] |  | Se-Leukosyytit |  | Secretion |  | Leukocytes [#/volume] in Body fluid |
| 5578 | sy-leuk | e6/l | e6/l | 15655 | 10167 | 87% | name+unit+values | 0 | [109, 240, 509, 1314, 3164, 6300, 11080, 19300, 37560] | AF[10,200] AM[10,200] | N[2779];A[4987];H[353] |  | Sy-Leukosyytit |  | Synovial fluid |  | Leukocytes [#/volume] in Synovial fluid |
| 5579 | sy-leuk |  |  | 2292 | 2000 | 13% | name+values | 56.54 | [100, 240, 440, 1140, 2850, 4896, 8440, 14510, 27570] | AF[10,200] AM[10,200] | N[324];A[608] | ABOVE <1%, BELOW 6% | Sy-Leukosyytit |  | Synovial fluid |  | Leukocytes [#/volume] in Synovial fluid |
| 5580 | u-leuk | e6/l | e6/l | 487309 | 146668 | 93% | name+unit+values | 0.06 | [0.8, 1, 2, 3, 5, 9.1, 20.6, 59, 277.3] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[110916];A[85236];H[81022] | POS <1% | U -Leukosyytit |  | Urine |  | Leukocytes [#/volume] in Urine |
| 5581 | u-leuk | u/field | u/field | 2587 | 1406 | 0% | name+unit+values | 0.08 | [0, 0, 0, 0, 1, 2, 3, 5, 10] | AF[0,5] AM[0,5] | N[837];A[107];H[6] |  | U -Leukosyytit |  | Urine |  | Leukocytes [#/area] in Urine sediment by Microscopy high power field |
| 5582 | u-leuk |  |  | 33631 | 19773 | 6% | name | 100 |  | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[3137];A[6956];H[7433] | POS 9%, NEG 14%, ABOVE 46%, BELOW 2% | U -Leukosyytit |  | Urine |  | Leukocytes [#/volume] in Urine |
| 5583 | u-leuk-o | estimate | estimate | 110421 | 40092 | 15% | name+unit+values | 4.48 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[5718] |  | U -Leukosyytit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Leukocytes [Presence] in Urine |
| 5584 | u-leuk-o | form | form | 898 | 609 | 0% | name+unit+values | 0.11 | [0, 0, 0, 0, 0, 0, 0, 1, 2] | AM[0,0] | N[835];A[9] |  | U -Leukosyytit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Leukocytes [Presence] in Urine |
| 5585 | u-leuk-o |  |  | 627136 | 176970 | 85% | name+values | 81.67 | [0, 0, 0, 1, 1, 2, 2, 3, 3] | AF[0,0] AM[0,0] MM[0,0] | N[63015];A[100523] | POS 30%, NEG 61%, ABOVE <1% | U -Leukosyytit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Leukocytes [Presence] in Urine |
| 5586 | u-leukosyytit | e6/l | e6/l | 32822 | 15376 | 91% | name+unit+values | 0 | [0.5, 1, 1.7, 3, 5, 10.3, 26, 83, 379.8] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[4672];A[7925];H[3055] |  |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 5587 | u-leukosyytit |  |  | 3257 | 2158 | 9% | name+values | 89.68 | [0, 1, 1, 3, 5, 11.8, 36, 174, 567] | AF[0,10] AM[0,10] | N[336];A[945];H[1613] | POS 1%, NEG 5%, ABOVE 74% |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 5588 | u-leukosyytit(kval) | estimate | estimate | 19150 | 10761 | 21% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[272] |  |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 5589 | u-leukosyytit(kval) |  |  | 71168 | 30628 | 79% | name+values | 85.59 | [1, 1, 2, 2, 2, 3, 3, 3, 3] |  | N[10805];A[6906] | POS 44%, NEG 56% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 5590 | u-leukosyytit,kval |  |  | 1486 | 771 | 100% | name | 100 |  |  | A[408] | POS 28%, NEG 71% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 5591 | u-leukosyytit,laus |  |  | 1009 | 794 | 100% | name+values | 72.75 | [1, 1, 1, 2, 2, 2, 3, 3, 3] |  |  | POS 40%, NEG 44% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 5592 | u-leukosyytitstix |  |  | 1517 | 1012 | 100% | name+values | 93.14 | [1, 1, 2, 3, 3, 3, 3, 4, 4] |  | N[1057] | POS 49%, NEG 30% |  |  | Urine |  | Leukocytes [Presence] in Urine by Test strip |

