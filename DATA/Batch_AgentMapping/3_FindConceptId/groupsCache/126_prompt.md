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
Here is group 126.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 1.000 | 362,010,460 |
| 3010910 | Erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 1.000 | 11,519,080 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 2,559,630 |
| 3027475 | Erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 1.000 | 91,870 |
| 3028308 | Erythrocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 1.000 | 18,640 |
| 3010144 | Erythrocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 1.000 | 24,580 |
| 3009613 | Erythrocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 1.000 | 37,580 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 1.000 | 10,082,680 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 8,706,620 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 67,064,170 |
| 3023520 | Reticulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 2,797,090 |
| 3027945 | Reticulocytes/Erythrocytes in Blood | LOINC | TRUE | % | 1.000 | 3,837,440 |
| 3035124 | Erythrocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.986 | 72,649,860 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.960 | 0 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.956 | 0 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.947 | 1,470 |
| 3023316 | Promyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 7,400 |
| 3024394 | Myelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 754,790 |
| 3011587 | Promyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.938 | 888,630 |
| 3000666 | Metamyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.935 | 2,192,280 |
| 3020762 | Erythrocytes [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.930 | 191,850 |
| 3018229 | Myelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.929 | 1,870,090 |
| 3005064 | Erythrocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*9/L | 0.928 | 14,430 |
| 3000078 | Erythrocytes [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.927 | 626,240 |
| 3014341 | Erythrocytes [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.927 | 131,280 |
| 3012986 | Erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.927 | 21,630 |
| 3001494 | Erythrocytes [#/volume] in Urine sediment by Microscopy high power field | LOINC | TRUE | 10*3/L | 0.927 | 12,195,060 |
| 40760952 | Erythrocytes [#/volume] in Peritoneal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.926 | 10,390 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.925 | 55,200 |
| 3020775 | Erythrocytes [#/volume] in Pleural fluid by Automated count | LOINC | TRUE | 10*9/L | 0.922 | 17,540 |
| 3010409 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.920 | 14,509,840 |
| 40763528 | Reticulocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.920 | 300,590 |
| 3034840 | Erythrocytes [#/volume] in Pericardial fluid | LOINC | TRUE | 10*6/L | 0.912 | 1,480 |
| 3026237 | Erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.910 | 228,560 |
| 40770429 | Erythrocytes [#/volume] in Pleural fluid from Fetus | LOINC | TRUE | 10*6/L | 0.910 | 0 |
| 3040897 | Promyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.907 | 62,580 |
| 3040249 | Reticulocytes.mature [#/volume] in Blood | LOINC | TRUE | 10*3/L | 0.904 | 0 |
| 3042375 | Immature reticulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.904 | 16,060 |
| 3042053 | Myelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.903 | 235,110 |
| 3015637 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 3003159 | Erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.901 | 80,110 |
| 3045129 | Metamyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.901 | 227,620 |
| 3002864 | Erythrocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.900 | 4,886,040 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.898 | 221,540 |
| 3041154 | Reticulocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.897 | 17,700 |
| 3037637 | Reticulocytes [#/volume] in Blood by calculation | LOINC | TRUE |  | 0.895 | 0 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.892 | 3,715,640 |
| 3007124 | Reticulocytes/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.891 | 2,886,790 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.890 | 827,210 |
| 3023581 | Promyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.890 | 11,410 |
| 3039119 | Reticulocytes.mid [#/volume] in Blood | LOINC | TRUE | 10*3/L | 0.889 | 0 |
| 40761550 | Erythrocyte clumps [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.889 | 84,430 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.888 | 12,080 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.886 | 220,887,590 |
| 3052191 | Erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*15/L | 0.886 | 0 |
| 3022545 | Myelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.886 | 12,600 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.883 | 21,201,480 |
| 3021345 | Myelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.881 | 0 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.879 | 220,404,730 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.877 | 0 |
| 3044637 | Erythrocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.877 | 2,430 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.876 | 211,150 |
| 3027017 | Erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*12/L | 0.875 | 83,150 |
| 3010834 | Platelets [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.874 | 296,530 |
| 3011454 | Metamyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.873 | 12,060 |
| 3040573 | Erythrocytes [#/volume] in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | 10*6/L | 0.870 | 22,960 |
| 3014695 | Myeloblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.867 | 0 |
| 3036234 | Promyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.866 | 0 |
| 21493866 | Erythrocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*12/L | 0.866 | 0 |
| 3002809 | Reticulocytes/Erythrocytes in Blood by Manual | LOINC | TRUE | % | 0.866 | 210,660 |
| 3002500 | Reticulocytes.aggregate/Erythrocytes in Blood | LOINC | TRUE | % | 0.865 | 7,260 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.864 | 33,315,770 |
| 3031586 | Platelets [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.863 | 9,187,420 |
| 3029409 | Erythrocytes [#/area] in Synovial fluid by Light microscopy | LOINC | TRUE | /[HPF] | 0.861 | 0 |
| 44787071 | Metamyelocytes.neutrophilic/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.860 | 0 |
| 40761861 | Erythrocytes [#/area] in Semen by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.859 | 4,230 |
| 3047130 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --3rd tube | LOINC | TRUE | 10*6/L | 0.859 | 0 |
| 647819 | Reticulocytes [Measurement] in Blood | LOINC | FALSE |  | 0.859 | 0 |
| 1092445 | Erythrocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.857 | 0 |
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.856 | 71,435,870 |
| 3043031 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --4th tube | LOINC | TRUE | 10*6/L | 0.855 | 0 |
| 46235775 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --1st tube | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 40765010 | Reticulocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*9/L | 0.852 | 0 |
| 44817126 | Erythrocytes [#/area] in Synovial fluid by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.851 | 0 |
| 40765174 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 3046467 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --2nd tube | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 3009788 | Metamyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.847 | 0 |
| 3040005 | Erythroid cells [#/volume] in Blood or Marrow | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 3025298 | Erythrocytes [#/volume] in Pericardial fluid by Manual count | LOINC | TRUE | 10*6/L | 0.847 | 3,210 |
| 40765175 | Nucleated erythrocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*6/L | 0.845 | 0 |
| 40768829 | Reticulocytes [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.843 | 0 |
| 40771454 | Erythrocytes [#/volume] by Light microscopy in Urine sediment collected for unspecified duration | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.841 | 15,200 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.840 | 368,958,620 |
| 1616298 | Platelets [#/volume] in Blood by Automated count.optical | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 3028053 | Eosinophils [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.829 | 28,720 |
| 3003594 | Reticulocytes.punctate/Erythrocytes in Blood | LOINC | TRUE | % | 0.829 | 0 |
| 3042421 | RBC casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.829 | 2,001,330 |
| 646144 | Platelets [Measurement] in Blood | LOINC | FALSE |  | 0.826 | 0 |
| 3039827 | Platelets [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.826 | 11,552,610 |
| 3048402 | Erythrocytes [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.824 | 1,298,800 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.823 | 0 |
| 3051266 | Erythrocytes.non-dysmorphic [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.815 | 0 |
| 37174474 | Reticulocyte percent count in blood | SNOMED | TRUE |  | 0.815 | 0 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 0.812 | 0 |
| 37208697 | Reticulocyte count in blood | SNOMED | TRUE |  | 0.810 | 0 |
| 46235810 | Reticulocytes.hypochromic/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.803 | 0 |
| 1988822 | Erythrocytes [Presence] in Body fluid by Automated | LOINC | TRUE |  | 0.798 | 0 |
| 3034708 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood | LOINC | TRUE | % | 0.791 | 9,465,980 |
| 3052654 | Erythrocytes [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.789 | 0 |
| 3015004 | Erythrocytes [Presence] in Amniotic fluid | LOINC | TRUE |  | 0.788 | 0 |
| 3045168 | Nucleated erythrocytes [Presence] in Blood | LOINC | TRUE |  | 0.780 | 2,797,060 |
| 40758858 | Erythrocytes.fetal/Erythrocytes [Ratio] in Blood by Flow cytometry (FC) | LOINC | TRUE | % | 0.747 | 0 |
| 3053291 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid | LOINC | TRUE | % | 0.731 | 2,380,050 |
| 3043139 | Polymorphonuclear cells/Monocytes [Ratio] in Blood | LOINC | TRUE |  | 0.729 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5487 | -eryt | e6/l | e6/l | 676 | 587 | 86% | name+unit+values | 0 | [500, 1890, 4900, 13500, 27200, 51600, 96600, 198600, 619200] |  | N[308] |  |  |  |  |  | Erythrocytes [#/volume] in Body fluid |
| 5488 | as-eryt | e6/l | e6/l | 2136 | 1197 | 82% | name+unit+values | 0 | [67, 200, 380, 600, 1000, 1530, 2690, 5000, 14000] |  | N[632];A[381] |  | As-Erytrosyytit |  | Ascitic fluid |  | Erythrocytes [#/volume] in Peritoneal fluid |
| 5489 | b-eryt | % | % | 866 | 404 | 0% | name+unit+values | 0 | [12, 13, 13, 13, 13, 13, 14, 14, 14] | AF[0,15] AM[0,14] | N[740];A[64];H[6] |  | B -Erytrosyytit |  | Blood |  | Erythrocytes [Ratio] in Blood |
| 5490 | b-eryt | e12/l | e12/l | 11537204 | 476727 | 99% | name+unit+values | 0.02 | [3.3, 3.7, 3.96, 4.17, 4.33, 4.5, 4.65, 4.82, 5.08] | AF[3.9,5.2] AM[4.25,5.7] MF[4,5.2] MM[4,5.3] | N[2135867];A[2720489];L[1341883];H[106809];HH[150] |  | B -Erytrosyytit |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 5491 | b-eryt | e9/l | e9/l | 777 | 638 | 0% | name+unit+values | 0 | [3.9, 4.18, 4.34, 4.46, 4.57, 4.68, 4.82, 4.96, 5.17] |  | N[646] |  | B -Erytrosyytit |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 5492 | b-eryt |  |  | 94422 | 42583 | 1% | name | 100 |  | AF[3.9,5.2] AM[4.25,5.7] MF[3.9,5.2] MM[4.25,5.3] | N[2646];A[21476];L[252];H[14] |  | B -Erytrosyytit |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 5493 | b-erytrosyytit | e12/l | e12/l | 513240 | 101457 | 99% | name+unit+values | 0 | [3.31, 3.7, 4, 4.2, 4.34, 4.5, 4.66, 4.82, 5.1] | AF[3.9,5.2] AM[4.3,5.7] MF[3.9,5.2] MM[4.3,5.7] | N[91155];A[138422];L[34031];H[3421] |  |  |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 5494 | b-erytrosyytit |  |  | 2615 | 1958 | 1% | name | 100 |  | AF[3.9,5.2] AM[4.3,5.7] | N[104] |  |  |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 5495 | b-retik | e9/l | e9/l | 104946 | 41861 | 92% | name+unit+values | 3.02 | [37, 46.8, 54, 61, 68, 76, 86.1, 101.7, 131.4] | AF[30,108] AM[30,108] MF[28,91] MM[30,108] | N[25791];A[14877];L[1501];H[7055] |  | B -Retikulosyytit |  | Blood |  | Reticulocytes [#/volume] in Blood |
| 5496 | b-retik |  |  | 8888 | 4453 | 8% | name | 100 |  | AF[30,108] AM[30,108] | N[316];A[97] |  | B -Retikulosyytit |  | Blood |  | Reticulocytes [#/volume] in Blood |
| 5497 | b-retikulosyytit | e9/l | e9/l | 4382 | 3039 | 99% | name+unit+values | 0 | [39.5, 48, 54, 60.6, 67, 74, 83.5, 97, 126.4] | AF[30,108] AM[30,108] | N[1007];A[793];H[101] |  |  |  | Blood |  | Reticulocytes [#/volume] in Blood |
| 5498 | b-trom | e9/l | e9/l | 11114776 | 474121 | 99% | name+unit+values | 0.03 | [153, 186, 209, 228, 247, 267, 291, 322, 375] | AF[150,360] AM[150,360] MF[200,450] MM[200,450] | N[2660250];A[1545739];AA[135];L[327017];LL[18226];H[464858];HH[546] |  | B -Trombosyytit |  | Blood |  | Platelets [#/volume] in Blood |
| 5499 | b-trom |  |  | 95455 | 41460 | 1% | name | 100 |  | AF[150,360] AM[150,360] MF[200,450] MM[200,450] | N[2777];A[12845];AA[19];L[240];LL[21];H[41] | BELOW <1% | B -Trombosyytit |  | Blood |  | Platelets [#/volume] in Blood |
| 5500 | b-trombosyytit | e9/l | e9/l | 521205 | 104359 | 99% | name+unit+values | 0 | [156, 186, 208, 227, 246, 265, 288, 318, 367] | AF[150,360] AM[150,360] MF[150,360] MM[150,360] | N[107027];A[79724];L[9727];LL[191];H[12317] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 5501 | b-trombosyytit |  |  | 3995 | 2443 | 1% | name | 100 |  | AF[150,360] AM[150,360] | N[159];A[74] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 5502 | e-retik | % | % | 146132 | 54575 | 99% | name+unit+values | 0.05 | [0.9, 1.1, 1.3, 1.5, 1.7, 1.9, 2.2, 2.6, 3.6] | AF[0.7,2.3] AM[0.7,2.3] MF[0.7,2.2] MM[0.7,2.2] | N[23731];A[31441];L[1282];LL[17];H[13613];HH[17] |  | E -Retikulosyytit |  | Erythrocyte |  | Reticulocytes/100 erythrocytes in Blood |
| 5503 | e-retik |  |  | 1757 | 1111 | 1% | name | 100 |  | AF[0.6,2] AM[0.6,2] MF[0.7,2.2] MM[0.7,2.8] | N[196];A[266] | BELOW 8% | E -Retikulosyytit |  | Erythrocyte |  | Reticulocytes/100 erythrocytes in Blood |
| 5504 | e-retikulosyytit | % | % | 4959 | 2485 | 91% | name+unit+values | 0 | [1, 1.2, 1.3, 1.5, 1.6, 1.8, 2, 2.4, 3.1] | AF[0.6,2] AM[0.6,2] MM[0.6,2] | N[458];A[675];L[42];H[723] |  |  |  | Erythrocyte |  | Reticulocytes/100 erythrocytes in Blood |
| 5505 | eryt | e6/l | e6/l | 10128 | 5945 | 91% | name+unit+values | 0 | [3.7, 6, 7.8, 9.7, 11.7, 13.8, 17, 23.5, 43.4] | AF[0,20] AM[0,20] | A[339];H[2089];HH[41] |  |  | Erytrosyytit |  |  | Erythrocytes [#/volume] in Urine |
| 5506 | eryt |  |  | 1025 | 807 | 9% | name | 99.32 |  | AF[0,20] AM[0,20] | A[90];H[610];HH[38] | POS <1%, NEG 1%, ABOVE 72% |  | Erytrosyytit |  |  | Erythrocytes [#/volume] in Urine |
| 5507 | erytrosyytit | e12/l | e12/l | 16915 | 4702 | 65% | name+unit+values | 0 | [3.5, 3.9, 4.1, 4.3, 4.4, 4.6, 4.7, 4.9, 5.1] | AF[3.9,5.2] | N[3286];A[4695] |  |  |  |  |  | Erythrocytes [#/volume] in Blood |
| 5508 | erytrosyytit | e6/l | e6/l | 8641 | 4955 | 33% | name+unit+values | 0.06 | [1.6, 2.4, 3.5, 4.8, 6.6, 9.8, 15.5, 30.4, 111.1] | AF[0,18] AM[0,18] MF[0,18] MM[0,18] | N[6288];A[1207];H[941] |  |  |  |  |  | Erythrocytes [#/volume] in Urine |
| 5509 | erytrosyytit |  |  | 568 | 493 | 2% | name | 89.61 |  | AF[3.9,5.2] AM[4.3,5.7] | N[95] | POS 19%, NEG 14%, ABOVE 7% |  |  |  |  | Erythrocytes [#/volume] in Blood |
| 5510 | erytrosyytit(kval) | estimate | estimate | 2448 | 1638 | 84% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[1364] |  |  |  |  |  | Erythrocytes [Presence] |
| 5511 | l-metamyelosyytit | % | % | 7211 | 2453 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 3] | AF[,0] AM[,0] | N[2145];A[3437];H[48] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 5512 | l-metamyelosyytti | % | % | 1376 | 359 | 8% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 5] | AF[0,0] | A[691] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 5513 | l-metamyelosyytti |  |  | 16799 | 4691 | 92% | name | 100 |  | AF[0,0] AM[0,0] |  |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 5514 | l-myelosyytit | % | % | 7228 | 2462 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 3] | AF[,0] AM[,0] | N[2039];A[3629];H[49] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 5515 | l-myelosyytti | % | % | 1375 | 359 | 8% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 4] | AF[0,0] | A[623] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 5516 | l-myelosyytti |  |  | 16800 | 4692 | 92% | name | 100 |  | AF[0,0] AM[0,0] |  |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 5517 | l-promyelosyytit | % | % | 6845 | 2264 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,0] AM[,0] | N[3983];A[897] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 5518 | l-promyelosyytti | % | % | 1375 | 361 | 8% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 1] | AF[0,0] | A[280] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 5519 | l-promyelosyytti |  |  | 16796 | 4690 | 92% | name | 100 |  | AF[0,0] AM[0,0] MM[0,0] |  |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 5520 | li-eryt | e6/l | e6/l | 15593 | 10512 | 97% | name+unit+values | 0.12 | [0, 0, 1, 2, 4, 12, 47, 230, 2145] | AF[0,0] AM[0,0] MF[0,1] MM[0,0] | N[1460];A[7387];H[2924] |  | Li-Erytrosyytit |  | Cerebrospinal fluid |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 5521 | li-eryt |  |  | 549 | 477 | 3% | name+values | 73.04 | [0, 0, 0, 0, 2, 6, 15, 74, 530] | AF[0,1] AM[0,1] | A[156];H[46] | BELOW 5% | Li-Erytrosyytit |  | Cerebrospinal fluid |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 5522 | metamyelosyytit | % | % | 2032 | 773 | 7% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 3] | AF[0,0] AM[0,0] | N[1036];A[96];H[860] |  |  |  |  |  | Metamyelocytes/100 leukocytes in Blood |
| 5523 | metamyelosyytit |  |  | 25523 | 8750 | 93% | name | 100 |  | AF[0,0] AM[0,0] | N[564] |  |  |  |  |  | Metamyelocytes/100 leukocytes in Blood |
| 5524 | myelosyytit | % | % | 2043 | 778 | 7% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 3] | AF[0,0] AM[0,0] | N[880];A[118];H[1006] |  |  |  |  |  | Myelocytes/100 leukocytes in Blood |
| 5525 | myelosyytit |  |  | 25783 | 8864 | 93% | name | 100 |  | AF[0,0] AM[0,0] | N[564] |  |  |  |  |  | Myelocytes/100 leukocytes in Blood |
| 5526 | pf-eryt | e6/l | e6/l | 5833 | 4050 | 85% | name+unit+values | 0 | [300, 750, 1470, 2700, 5000, 8970, 16200, 36800, 109000] |  | N[2314];A[121] |  | Pf-Erytrosyytit |  | Pleural fluid |  | Erythrocytes [#/volume] in Pleural fluid |
| 5527 | pf-eryt |  |  | 1029 | 855 | 15% | name+values | 87.17 | [400, 700, 1188, 2000, 2800, 4600, 11700, 20600, 53300] |  | N[44] | POS 9%, NEG 12%, BELOW 49% | Pf-Erytrosyytit |  | Pleural fluid |  | Erythrocytes [#/volume] in Pleural fluid |
| 5528 | promyelosyytit | % | % | 2037 | 778 | 7% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[0,0] AM[0,0] | N[1617];A[32];H[349] |  |  |  |  |  | Promyelocytes/100 leukocytes in Blood |
| 5529 | promyelosyytit |  |  | 25781 | 8875 | 93% | name | 100 |  | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[564] |  |  |  |  |  | Promyelocytes/100 leukocytes in Blood |
| 5530 | retikulosyytit | e9/l | e9/l | 1191 | 639 | 94% | name+unit+values | 0 | [39, 47, 55, 61, 68, 75, 84, 98, 120] | AF[30,108] AM[30,108] | N[80];A[126];L[18];H[79] |  |  |  |  |  | Reticulocytes [#/volume] in Blood |
| 5531 | sy-eryt | e6/l | e6/l | 3691 | 2729 | 60% | name+unit+values | 0 | [37, 106, 340, 814, 2100, 5600, 12000, 30000, 86500] | AF[0,2] AM[0,2] | N[71];A[1056];H[396];HH[228] |  | Sy-Erytrosyytit |  | Synovial fluid |  | Erythrocytes [#/volume] in Synovial fluid |
| 5532 | sy-eryt |  |  | 2452 | 1848 | 40% | name+values | 87.81 | [55, 180, 490, 1310, 2090, 4000, 8620, 20400, 66000] | AF[0,0] | N[153];A[37];H[58];HH[70] | POS 6%, NEG 17%, ABOVE <1%, BELOW 48% | Sy-Erytrosyytit |  | Synovial fluid |  | Erythrocytes [#/volume] in Synovial fluid |
| 5533 | trombosyytit | e9/l | e9/l | 16886 | 4694 | 99% | name+unit+values | 0 | [167, 194, 215, 234, 252, 270, 292, 320, 364] | AF[150,360] | N[3687];A[2795] |  |  |  |  |  | Platelets [#/volume] in Blood |
| 5534 | trombosyytit/pvk | e9/l | e9/l | 7289 | 3096 | 100% | name+unit+values | 0 | [195, 218, 235, 249, 264, 279, 295, 317, 350] | AF[150,360] AM[150,360] | N[6570];A[719] |  |  |  |  |  | Platelets [#/volume] in Blood |
| 5535 | u-eryt | e6/l | e6/l | 457553 | 135616 | 95% | name+unit+values | 0.07 | [1.3, 3, 5, 7, 9.5, 13, 20, 36, 120] | AF[0,15] AM[0,15] MF[0,18] MM[0,10] | N[100205];A[74783];H[73843] | POS <1% | U -Erytrosyytit |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 5536 | u-eryt | form | form | 1195 | 543 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 5] | AF[0,2] AM[0,2] | N[998] |  | U -Erytrosyytit |  | Urine |  | Erythrocytes [#/area] in Urine by Microscopy high power field |
| 5537 | u-eryt | u/field | u/field | 3775 | 2014 | 1% | name+unit+values | 0.74 | [0, 0, 0, 0, 1, 1, 2, 3, 5] | AF[0,2] AM[0,2] | N[1291];A[102];H[19] |  | U -Erytrosyytit |  | Urine |  | Erythrocytes [#/area] in Urine by Microscopy high power field |
| 5538 | u-eryt |  |  | 19189 | 12395 | 4% | name | 100 |  | AF[0,10] AM[0,10] MF[0,18] MM[0,10] | N[2528];A[4108];H[3595] | POS 4%, NEG 11%, ABOVE 42%, BELOW <1% | U -Erytrosyytit |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 5539 | u-eryt-o | estimate | estimate | 112171 | 40237 | 24% | name+unit+values | 5.39 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[5959] |  | U -Erytrosyytit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Erythrocytes [Presence] in Urine |
| 5540 | u-eryt-o | form | form | 706 | 477 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 2] | AM[0,0] | N[647] |  | U -Erytrosyytit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Erythrocytes [#/area] in Urine by Microscopy high power field |
| 5541 | u-eryt-o |  |  | 352839 | 123314 | 76% | name+values | 69.24 | [0, 0, 0, 1, 1, 1, 2, 2, 3] |  | N[36461];A[47727] | POS 33%, NEG 52% | U -Erytrosyytit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Erythrocytes [Presence] in Urine |
| 5542 | u-erytrosyytit | e6/l | e6/l | 47284 | 21865 | 94% | name+unit+values | 0.01 | [1.6, 3, 4.3, 6.2, 8.6, 11.5, 16.2, 27.8, 77.7] | AF[0,20] AM[0,18] MF[0,18] MM[0,18] | N[6057];A[7759];H[4351] |  |  |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 5543 | u-erytrosyytit |  |  | 2881 | 1947 | 6% | name+values | 86.19 | [0, 0, 0, 1, 3, 5, 11, 27, 79] | AF[0,20] AM[0,20] | N[257];A[470];H[1426] | POS <1%, NEG 1%, ABOVE 62% |  |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 5544 | u-erytrosyytit(kval) | estimate | estimate | 13311 | 7239 | 21% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[125] |  |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 5545 | u-erytrosyytit(kval) |  |  | 48718 | 19336 | 79% | name+values | 89.86 | [1, 1, 1, 1, 1, 2, 2, 3, 3] |  | N[9275];A[947] | POS 38%, NEG 61% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 5546 | u-erytrosyytit,kval |  |  | 1479 | 771 | 100% | name | 100 |  |  | A[579] | POS 40%, NEG 60% |  |  | Urine |  | Erythrocytes [Presence] in Urine |

