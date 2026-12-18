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
Here is group 1108.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3025159 | Blasts/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3023643 | Blasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 903,970 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 1.000 | 361,155,380 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 1.000 | 362,010,460 |
| 3010910 | Erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 1.000 | 11,519,080 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 2,559,630 |
| 3027475 | Erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 1.000 | 91,870 |
| 3010144 | Erythrocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 1.000 | 24,580 |
| 3009613 | Erythrocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 1.000 | 37,580 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 1.000 | 10,082,680 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 1.000 | 3,170,000 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 1.000 | 394,980,000 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 1.000 | 232,970 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 8,706,620 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3011587 | Promyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 888,630 |
| 3024731 | MCV [Entitic mean volume] in Red Blood Cells | LOINC | TRUE | fL | 1.000 | 360,858,490 |
| 3024172 | Erythropoietin (EPO) [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.980 | 359,580 |
| 3040897 | Promyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.966 | 62,580 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.960 | 0 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.956 | 0 |
| 3023581 | Promyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.951 | 11,410 |
| 42869584 | Hematocrit [Pure volume fraction] of Venous blood by calculation | LOINC | TRUE |  | 0.948 | 5,970 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.947 | 1,470 |
| 42869587 | Hematocrit [Pure volume fraction] of Arterial blood by calculation | LOINC | TRUE |  | 0.945 | 0 |
| 3024394 | Myelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 754,790 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.938 | 7,261,480 |
| 3007708 | Blasts/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.937 | 25,430 |
| 21493866 | Erythrocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*12/L | 0.935 | 0 |
| 3000666 | Metamyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.935 | 2,192,280 |
| 3040573 | Erythrocytes [#/volume] in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | 10*6/L | 0.930 | 22,960 |
| 3020762 | Erythrocytes [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.930 | 191,850 |
| 3018229 | Myelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.929 | 1,870,090 |
| 3005064 | Erythrocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*9/L | 0.928 | 14,430 |
| 3000078 | Erythrocytes [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.927 | 626,240 |
| 3012986 | Erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.927 | 21,630 |
| 40760952 | Erythrocytes [#/volume] in Peritoneal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.926 | 10,390 |
| 3003311 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Manual count | LOINC | TRUE | % | 0.923 | 16,986,780 |
| 3037945 | Nucleated erythrocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.922 | 2,100 |
| 3010409 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.920 | 14,509,840 |
| 3026596 | Blasts/Leukocytes in Body fluid | LOINC | TRUE | % | 0.919 | 1,060 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.915 | 9,094,230 |
| 3026237 | Erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.910 | 228,560 |
| 3023316 | Promyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.906 | 7,400 |
| 3042053 | Myelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.903 | 235,110 |
| 3034708 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood | LOINC | TRUE | % | 0.902 | 9,465,980 |
| 40761545 | Erythrocytes.dysmorphic [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.902 | 151,950 |
| 3015637 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 3003159 | Erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.901 | 80,110 |
| 3045129 | Metamyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.901 | 227,620 |
| 3002864 | Erythrocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.900 | 4,886,040 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.898 | 221,540 |
| 3038315 | Erythrocytes.dysmorphic/Erythrocytes in Urine sediment by Light microscopy | LOINC | TRUE | % | 0.896 | 94,110 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.896 | 1,963,280 |
| 3044637 | Erythrocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.893 | 2,430 |
| 3013267 | Promyelocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.892 | 0 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.892 | 3,715,640 |
| 3034037 | Hematocrit [Volume Fraction] of Mixed venous blood by calculation | LOINC | TRUE | % | 0.891 | 2,510 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.890 | 827,210 |
| 3028308 | Erythrocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.890 | 18,640 |
| 3039835 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid by Manual count | LOINC | TRUE | % | 0.889 | 64,540 |
| 3034840 | Erythrocytes [#/volume] in Pericardial fluid | LOINC | TRUE | 10*6/L | 0.889 | 1,480 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.888 | 12,080 |
| 3016834 | Myeloblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.888 | 64,240 |
| 3052191 | Erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*15/L | 0.886 | 0 |
| 3022545 | Myelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.886 | 12,600 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.883 | 21,201,480 |
| 36659848 | Nucleated erythrocytes/Leukocytes in Stem cell product by Manual count | LOINC | TRUE | % | 0.882 | 0 |
| 40761514 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Automated count | LOINC | TRUE | % | 0.882 | 71,043,200 |
| 3021345 | Myelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.881 | 0 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.879 | 220,404,730 |
| 43055362 | Blasts/Leukocytes [Pure number fraction] in Blood by Manual count | LOINC | TRUE |  | 0.879 | 0 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.877 | 0 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.876 | 211,150 |
| 3027017 | Erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*12/L | 0.875 | 83,150 |
| 3011454 | Metamyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.873 | 12,060 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.872 | 544,310 |
| 3048793 | Nucleated erythrocytes/Leukocytes [Ratio] in Synovial fluid by Manual count | LOINC | TRUE | % | 0.868 | 0 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.867 | 64,470 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.867 | 0 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.864 | 0 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.864 | 33,315,770 |
| 3043133 | Erythrocytes.dysmorphic [#/volume] in Urine by Light microscopy | LOINC | TRUE | 10*6/L | 0.863 | 63,330 |
| 647414 | Erythropoietin (EPO) [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.862 | 0 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.862 | 487,640 |
| 1988124 | Erythrocytes.dysmorphic [Presence] in Urine sediment by Computer assisted method | LOINC | TRUE |  | 0.862 | 0 |
| 3053291 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid | LOINC | TRUE | % | 0.862 | 2,380,050 |
| 3029409 | Erythrocytes [#/area] in Synovial fluid by Light microscopy | LOINC | TRUE | /[HPF] | 0.861 | 0 |
| 3014695 | Myeloblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.860 | 0 |
| 44787071 | Metamyelocytes.neutrophilic/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.860 | 0 |
| 42869585 | Hematocrit [Pure volume fraction] of Mixed venous blood by calculation | LOINC | TRUE |  | 0.860 | 0 |
| 3039174 | Erythrocytes.dysmorphic G1/Erythrocytes in Urine sediment by Light microscopy | LOINC | TRUE | % | 0.859 | 0 |
| 3047130 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --3rd tube | LOINC | TRUE | 10*6/L | 0.859 | 0 |
| 36659999 | Blasts/Leukocytes in Stem cell product by Manual count | LOINC | TRUE | % | 0.858 | 0 |
| 3008833 | Blasts/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.858 | 53,160 |
| 1092445 | Erythrocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.857 | 0 |
| 3040433 | Nucleated erythrocytes/Leukocytes [Ratio] in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.857 | 1,627,780 |
| 40769422 | Nucleated erythrocytes/Leukocytes [Ratio] in Cord blood | LOINC | TRUE | % | 0.856 | 0 |
| 1988449 | Erythrocytes.dysmorphic/Erythrocytes in Urine by Automated count | LOINC | TRUE | % | 0.856 | 0 |
| 44816743 | Blasts/cells in Lymph node by Manual count | LOINC | TRUE | % | 0.856 | 0 |
| 40760950 | Erythrocytes [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*12/L | 0.856 | 0 |
| 3009992 | Blasts/cells in Bone marrow | LOINC | TRUE | % | 0.855 | 79,400 |
| 3043031 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --4th tube | LOINC | TRUE | 10*6/L | 0.855 | 0 |
| 40765177 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid by Automated count | LOINC | TRUE | % | 0.854 | 0 |
| 46235775 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --1st tube | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 3038646 | Erythrocytes [#/volume] in Dialysis fluid by Manual count | LOINC | TRUE | 10*12/L | 0.851 | 1,640 |
| 40765174 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 3046467 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --2nd tube | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 42868644 | Nucleated erythrocytes/cells in Pleural fluid | LOINC | TRUE | % | 0.848 | 0 |
| 3009788 | Metamyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.847 | 0 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.847 | 0 |
| 3040005 | Erythroid cells [#/volume] in Blood or Marrow | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 3053315 | Nucleated erythrocytes/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.846 | 0 |
| 40765175 | Nucleated erythrocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*6/L | 0.845 | 0 |
| 40771454 | Erythrocytes [#/volume] by Light microscopy in Urine sediment collected for unspecified duration | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 44787098 | Blasts/Leukocytes in Cord blood | LOINC | TRUE | % | 0.842 | 0 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.841 | 15,200 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.839 | 11,134,140 |
| 44787103 | Blasts/Leukocytes in Blood from Fetus | LOINC | TRUE | % | 0.839 | 0 |
| 40770429 | Erythrocytes [#/volume] in Pleural fluid from Fetus | LOINC | TRUE | 10*6/L | 0.838 | 0 |
| 40771130 | Nucleated erythrocytes/Leukocytes [Ratio] in Synovial fluid | LOINC | TRUE | % | 0.836 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.834 | 0 |
| 3028880 | Blasts/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.827 | 0 |
| 3023599 | MCV [Entitic mean volume] in Red Blood Cells by Automated count | LOINC | TRUE | fL | 0.825 | 221,833,740 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.818 | 18,125,380 |
| 3051266 | Erythrocytes.non-dysmorphic [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.817 | 0 |
| 1988822 | Erythrocytes [Presence] in Body fluid by Automated | LOINC | TRUE |  | 0.817 | 0 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 0.812 | 0 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.810 | 39,847,170 |
| 37169081 | Erythropoietin mass concentration in plasma | SNOMED | TRUE |  | 0.806 | 0 |
| 3045640 | Choriogonadotropin [Units/volume] in Amniotic fluid | LOINC | TRUE | [iU]/L | 0.804 | 0 |
| 37168460 | Erythropoietin mass concentration in serum | SNOMED | TRUE |  | 0.797 | 0 |
| 3035485 | Oxytocin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.797 | 0 |
| 3051950 | MCV [Entitic mean volume] in Cord blood | LOINC | TRUE | fL | 0.796 | 5,060 |
| 3052654 | Erythrocytes [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.789 | 0 |
| 3015004 | Erythrocytes [Presence] in Amniotic fluid | LOINC | TRUE |  | 0.788 | 0 |
| 3045168 | Nucleated erythrocytes [Presence] in Blood | LOINC | TRUE |  | 0.780 | 2,797,060 |
| 3036969 | Erythropoietin (EPO) given [Units/volume] of Dose | LOINC | TRUE | [iU]/L | 0.779 | 0 |
| 3027505 | Alpha-1-Fetoprotein [Units/volume] in Amniotic fluid | LOINC | TRUE | 10*3.[iU]/L | 0.778 | 0 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.773 | 79,800 |
| 3018171 | Choriogonadotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.773 | 8,059,370 |
| 37174378 | Red blood cell count in fluid | SNOMED | TRUE |  | 0.768 | 0 |
| 40761066 | Erythrocytes [Morphology] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.766 | 8,040 |
| 3016244 | Insulin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.765 | 993,040 |
| 42529191 | Alpha-1-Fetoprotein [Units/volume] in Amniotic fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.765 | 0 |
| 3009947 | Choriogonadotropin.beta subunit [Units/volume] in Amniotic fluid | LOINC | TRUE | [iU]/L | 0.765 | 0 |
| 3005346 | Estradiol (E2) [Mass/volume] in Amniotic fluid | LOINC | TRUE | ng/L | 0.764 | 0 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.761 | 59,584,140 |
| 37393851 | MCV - Mean corpuscular volume | SNOMED | TRUE |  | 0.760 | 10,899,750 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.755 | 78,070,970 |
| 36032130 | Erythrocytes [#/area] in Body fluid by Light microscopy | LOINC | TRUE | 1 | 0.754 | 0 |
| 3044689 | Choriogonadotropin.intact [Units/volume] in Amniotic fluid | LOINC | TRUE | [iU]/L | 0.751 | 0 |
| 40771453 | Erythrocytes [Presence] in Dialysis fluid | LOINC | TRUE |  | 0.748 | 0 |
| 3009150 | Pregnanediol [Mass/volume] in Amniotic fluid | LOINC | TRUE | ug/L | 0.747 | 0 |
| 3049858 | Reticulocyte mean volume [Entitic volume] in Reticulocytes | LOINC | TRUE | fL | 0.733 | 17,080 |
| 3027056 | Estriol (E3) [Mass/volume] in Amniotic fluid | LOINC | TRUE | ug/L | 0.731 | 0 |
| 3022919 | MCV [Entitic mean volume] in Cord blood by Automated count | LOINC | TRUE | fL | 0.730 | 66,530 |
| 40758037 | Alkaline phosphatase [Enzymatic activity/volume] in Amniotic fluid | LOINC | TRUE | U/L | 0.728 | 0 |
| 40765003 | MCV [Entitic mean volume] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | fL | 0.723 | 4,570 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.721 | 2,795,540 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4845 | -eryt | e6/l | e6/l | 676 | 587 | 86% | name+unit+values | 0 | [500, 1890, 4900, 13500, 27200, 51600, 96600, 198600, 619200] |  | N[308] |  |  |  |  |  | Erythrocytes [#/volume] in Body fluid |
| 4846 | -eryt |  |  | 112 | 107 | 14% | name | 100 |  |  | N[57] | BELOW 5% |  |  |  |  | Erythrocytes [#/volume] in Body fluid |
| 4847 | ab-hkr | osuus | osuus | 864 | 535 | 77% | name+unit+values | 0 | [0.3, 0.32, 0.35, 0.37, 0.39, 0.41, 0.42, 0.45, 0.47] |  | A[338] |  |  | Erytrosyytit, tilavuusosuus | Arterial blood |  | Hematocrit [Volume Fraction] of Arterial blood |
| 4848 | ab-hkr |  |  | 263 | 179 | 23% | name+values | 13.31 | [0.31, 0.34, 0.36, 0.38, 0.4, 0.41, 0.42, 0.45, 0.47] |  | A[70] |  |  | Erytrosyytit, tilavuusosuus | Arterial blood |  | Hematocrit [Volume Fraction] of Arterial blood |
| 4849 | am-epo | u/l | u/l | 274 | 204 | 71% | name+unit+values | 0.73 | [2.6, 3.4, 4.2, 4.9, 5.8, 7.1, 8.1, 10.7, 21.1] |  | N[9];A[148];H[69] |  | Am-Erytropoietiini |  | Amniotic fluid |  | Erythropoietin [Units/volume] in Amniotic fluid |
| 4850 | as-eryt | e6/l | e6/l | 2136 | 1197 | 82% | name+unit+values | 0 | [67, 200, 380, 600, 1000, 1530, 2690, 5000, 14000] |  | N[632];A[381] |  | As-Erytrosyytit |  | Ascitic fluid |  | Erythrocytes [#/volume] in Peritoneal fluid |
| 4851 | as-eryt |  |  | 471 | 255 | 18% | name | 85.99 |  |  | N[13];H[7] | POS 4%, NEG 43%, BELOW 23% | As-Erytrosyytit |  | Ascitic fluid |  | Erythrocytes [#/volume] in Peritoneal fluid |
| 4852 | b-erytrosyytit,normoblastit,mikroskopointi | u/100l | u/100l | 468 | 194 | 93% | name+unit+values | 0 | [1, 1, 1, 1, 1, 2, 3, 5, 9] |  | N[12];A[302];H[136] |  |  |  | Blood |  | Nucleated erythrocytes/100 leukocytes in Blood by Manual count |
| 4853 | b-erytrosyytit,tilavuusosuus(hematokriitti) | % | % | 177 | 167 | 100% | name+unit+values | 0 | [40, 41, 42, 42, 43, 44, 45.7, 47, 49] | AF[35,46] AM[39,50] | N[159];A[18] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 4854 | b-erytrosyytit,tilavuusosuus,pikahoitoyksiköt |  |  | 258 | 184 | 82% | name+values | 0.39 | [0.29, 0.32, 0.35, 0.36, 0.38, 0.4, 0.41, 0.43, 0.46] |  | A[102] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 4855 | b-hkr-vt | % | % | 264 | 239 | 100% | name+unit+values | 0 | [33, 36, 37, 39, 40, 41, 43, 44, 45] |  | N[187];L[70] |  | B -Erytrosyytit, tilavuusosuus, vieritutkimus |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 4856 | blastit,osuusleukosyyteistä | % | % | 115 | 26 | 93% | name+unit | 0 |  |  | H[92];HH[23] |  |  |  |  |  | Blasts/100 leukocytes in Blood |
| 4857 | e-cdw | % | % | 255 | 200 | 100% | name+unit+values | 0 | [12, 13, 13, 13, 13, 14, 14, 14, 15] | AF[,15] | N[20];H[19] |  | E -Erytrosyytit, kokojakaumaindeksi |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 4858 | e-erytrosyytit,keskitilavuus | fl | fl | 171940 | 51123 | 100% | name+unit+values | 0 | [86, 88, 89.2, 91, 92, 93, 95, 96, 99] | AF[82,98] AM[82,98] MF[82,98] MM[82,98] | N[88246];A[15150];L[1669];H[7680] |  |  |  | Erythrocyte |  | MCV [Entitic volume] |
| 4859 | e-erytrosyytit,keskitilavuus |  |  | 274 | 236 | 0% | name | 100 |  | AF[82,98] AM[82,98] | N[116] |  |  |  | Erythrocyte |  | MCV [Entitic volume] |
| 4860 | e-mcv | % | % | 3171 | 1399 | 0% | name+unit+values | 0 | [12.2, 12.6, 12.8, 13, 13.2, 13.3, 13.6, 14, 14.6] | AF[0,15] AM[0,14] | N[3102];A[62] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 4861 | e-mcv | e12/l | e12/l | 189 | 85 | 0% | name+unit+values | 0 | [3.43, 3.64, 3.85, 3.98, 4.12, 4.25, 4.38, 4.53, 4.78] | AF[3.9,5.2] | N[105] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | Erythrocytes [#/volume] in Blood |
| 4862 | e-mcv | fl | fl | 11731011 | 477102 | 99% | name+unit+values | 0.02 | [85, 87, 89, 90, 91, 93, 94, 96, 99] | AF[82,98] AM[82,98] MF[78,92] MM[75,90] | N[2834921];A[1102854];L[150400];H[507067] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | MCV [Entitic volume] |
| 4863 | e-mcv | l/l | l/l | 172 | 70 | 0% | name+unit+values | 0 | [0.32, 0.35, 0.36, 0.37, 0.38, 0.4, 0.4, 0.41, 0.43] | AF[0.35,0.46] AM[0.39,0.5] | N[121];A[51] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | Hematocrit [Volume Fraction] of Blood |
| 4864 | e-mcv | pg | pg | 773 | 637 | 0% | name+unit+values | 0 | [87, 88, 89, 91, 91, 92, 93, 95, 97] |  | N[725] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | MCV [Entitic volume] |
| 4865 | e-mcv |  |  | 96667 | 43996 | 1% | name | 100 |  | AF[82,98] AM[82,98] MF[82,98] MM[76,98] | N[2783];A[7383];L[210];H[51] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | MCV [Entitic volume] |
| 4866 | e-mcv-vt | fl | fl | 264 | 239 | 100% | name+unit+values | 0 | [85, 87, 88, 89, 90, 92, 93, 95, 98] |  | N[229];H[27] |  | E -Erytrosyytit, keskitilavuus, vieritutkimus |  | Erythrocyte |  | MCV [Entitic volume] |
| 4867 | erytropoietiini | iu/l | iu/l | 186 | 173 | 85% | name+unit+values | 0 | [5.1, 7, 8, 9.2, 10.8, 12.9, 16.1, 18.8, 27.8] |  | A[25] |  |  |  |  |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 4868 | erytrosyytit(kval) | estimate | estimate | 2448 | 1638 | 84% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[1364] |  |  |  |  |  | Erythrocytes [Presence] |
| 4869 | erytrosyytit(kval) |  |  | 482 | 331 | 16% | name+values | 11.62 | [1, 1, 1, 1, 2, 2, 3, 3, 3] |  | N[149] | POS 88%, NEG 5% |  |  |  |  | Erythrocytes [Presence] |
| 4870 | erytrosyytit,kokojakauma | % | % | 235 | 173 | 100% | name+unit+values | 0 | [12.6, 12.8, 12.9, 13.2, 13.3, 13.5, 13.8, 14.1, 14.6] |  | N[235] |  |  |  |  |  | Erythrocyte distribution width [Ratio] |
| 4871 | erytrosyytit,kokojakaumaindeksi,osatutk.2474 | % | % | 18679 | 2997 | 99% | name+unit+values | 0 | [12.3, 12.8, 13, 13.2, 13.5, 14, 14.3, 15, 16.6] | AF[,15] AM[,14] | A[663] |  |  |  |  |  | Erythrocyte distribution width [Ratio] |
| 4872 | erytrosyytit,kokojakaumaindeksi,osatutk.2474 |  |  | 144 | 120 | 1% | name | 100 |  |  |  |  |  |  |  |  | Erythrocyte distribution width [Ratio] |
| 4873 | erytrosyytit,nivelnesteestä | e6/l | e6/l | 105 | 74 | 77% | name+unit+values | 0 | [600, 1000, 1000, 2050, 4000, 9000, 18250, 41000, 84000] |  |  |  |  |  |  |  | Erythrocytes [#/volume] in Synovial fluid |
| 4874 | erytrosyytit,virtsa | e6/l | e6/l | 9501 | 3275 | 97% | name+unit+values | 0 | [1.4, 2.2, 3.1, 4.3, 5.9, 8.3, 12.4, 23.2, 74.4] | AF[0,18] AM[0,18] MF[0,18] | N[27];A[2202] |  |  |  |  |  | Erythrocytes [#/volume] in Urine |
| 4875 | erytrosyytit,virtsa |  |  | 322 | 255 | 3% | name | 100 |  | AF[0,18] AM[0,18] |  |  |  |  |  |  | Erythrocytes [#/volume] in Urine |
| 4876 | l-blastit,mikroskopointi | % | % | 328 | 124 | 88% | name+unit+values | 0 | [0, 0, 1, 1, 1, 1, 2, 3, 17] |  | N[40];A[166];H[80] |  |  |  | Leukocyte |  | Blasts/100 leukocytes in Blood by Manual count |
| 4877 | l-erytroblastit | u/100le | u/100le | 102 | 38 | 28% | name+unit | 0 |  |  |  |  |  |  | Leukocyte |  | Nucleated erythrocytes/100 leukocytes in Blood |
| 4878 | l-erytroblastit | u/100leuk | u/100leuk | 199 | 64 | 55% | name+unit+values | 0 | [1, 1, 1, 1, 1, 2, 3, 3, 5] |  |  |  |  |  | Leukocyte |  | Nucleated erythrocytes/100 leukocytes in Blood |
| 4879 | l-promyelosyytit,mikroskopointi | % | % | 157 | 85 | 80% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 1, 2] |  | N[35];A[42];H[35] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood by Manual count |
| 4880 | li-erytrosyytit | e6/l | e6/l | 265 | 256 | 91% | name+unit+values | 0 | [0, 0, 1, 1, 3, 8, 25, 108, 666] |  | A[166] |  |  |  | Cerebrospinal fluid |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 4881 | li-erytrosyytit,likvor | e6/l | e6/l | 132 | 118 | 91% | name+unit+values | 0 | [0, 0, 1, 1, 3, 8, 14, 60, 302] |  | A[38];H[40] |  |  |  | Cerebrospinal fluid |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 4882 | metamyelosyytit,osuusleukosyyteistä | % | % | 213 | 82 | 96% | name+unit+values | 0 | [1, 1, 1, 1, 1, 2, 2, 3, 4] |  | H[213] |  |  |  |  |  | Metamyelocytes/100 leukocytes in Blood |
| 4883 | myelosyytit,osuusleukosyysteistä | % | % | 291 | 102 | 97% | name+unit+values | 0 | [1, 1, 1, 2, 2, 3, 3, 4, 6] |  |  |  |  |  |  |  | Myelocytes/100 leukocytes in Blood |
| 4884 | pd-eryt | e6/l | e6/l | 388 | 70 | 82% | name+unit+values | 0 | [1, 4, 9, 18, 35, 81, 109, 200, 500] |  | N[13] |  |  | Erytrosyytit | Peritoneal dialysis fluid |  | Erythrocytes [#/volume] in Peritoneal dialysis fluid |
| 4885 | s-epo | iu/l | iu/l | 2562 | 2029 | 26% | name+unit+values | 0.43 | [4.9, 6.9, 8.8, 10.7, 13, 15.4, 19.6, 28.8, 50.1] | AF[4.3,29] AM[4.3,29] | N[356];A[662];L[24];H[24] |  | S -Erytropoietiini |  | Serum |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 4886 | s-epo | u/l | u/l | 6837 | 5459 | 70% | name+unit+values | 0 | [4.4, 6.4, 8, 9.8, 11.8, 14.3, 18.3, 27.3, 55.9] | AF[5.4,21.8] AM[5.4,21.8] | N[1292];A[1398];L[427];H[604] |  | S -Erytropoietiini |  | Serum |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 4887 | s-epo |  |  | 271 | 250 | 3% | name | 100 |  | AF[5.4,21.8] AM[4.3,29] | A[145];L[58] | ABOVE 8%, BELOW 61% | S -Erytropoietiini |  | Serum |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 4888 | s-erytropoietiini | iu/l | iu/l | 168 | 153 | 28% | name+unit+values | 0 | [3.1, 5.4, 6.8, 8.1, 9.4, 11, 12.6, 16.6, 30] |  | N[30];A[26];L[10] |  |  |  | Serum |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 4889 | s-erytropoietiini | u/l | u/l | 408 | 388 | 69% | name+unit+values | 0.25 | [3.8, 5.6, 6.8, 8.2, 9.3, 11.2, 12.6, 15.4, 23.3] | AF[5.4,21.8] AM[5.4,21.8] | N[69];A[96];L[9];H[6] |  |  |  | Serum |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 4890 | se-erytrosyytit |  |  | 216 | 30 | 93% | name | 100 |  |  | N[21] |  |  |  | Secretion |  | Erythrocytes in Body fluid |
| 4891 | u-erytdys |  |  | 362 | 323 | 100% | name | 100 |  |  | N[23];A[16] |  | U -Erytrosyytit, dysmorfiset |  | Urine |  | Erythrocytes.dysmorphic in Urine |
| 4892 | u-erytrosyytitkval |  |  | 365 | 274 | 100% | name | 95.89 |  |  | N[277];A[71] | POS 24%, NEG 72% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 4893 | vb-hkr-vt |  |  | 160 | 107 | 72% | name+values | 5 | [0.32, 0.36, 0.4, 0.45, 0.53, 35, 39, 42, 44] |  | N[27] |  |  | Erytrosyytit, tilavuusosuus, vieritutkimus | Venous blood |  | Hematocrit [Volume Fraction] of Venous blood |

