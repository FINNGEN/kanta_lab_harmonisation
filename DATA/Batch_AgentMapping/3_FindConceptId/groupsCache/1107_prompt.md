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
Here is group 1107.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3016228 | CD19 cells/cells in Blood | LOINC | TRUE | % | 1.000 | 204,270 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 280,827,340 |
| 3003329 | Lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 50,660 |
| 3005532 | Lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 80,160 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 8,706,620 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 263,055,230 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 276,690,310 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 67,064,170 |
| 3023520 | Reticulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 2,797,090 |
| 3027945 | Reticulocytes/Erythrocytes in Blood | LOINC | TRUE | % | 1.000 | 3,837,440 |
| 3020951 | Lymphocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 68,730 |
| 3004437 | Lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 61,580 |
| 3037577 | Monocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 68,730 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.947 | 1,470 |
| 3023316 | Promyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 7,400 |
| 3024394 | Myelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 754,790 |
| 3026397 | Monocytes+Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.942 | 40,970 |
| 3037194 | Monocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.941 | 2,971,760 |
| 3041920 | Lymphocytes/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.938 | 6,270 |
| 3011587 | Promyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.938 | 888,630 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 3002006 | Lymphocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.936 | 135,040 |
| 3000666 | Metamyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.935 | 2,192,280 |
| 3020927 | Lymphocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.931 | 113,720 |
| 3002328 | Lymphocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.930 | 95,650 |
| 3018229 | Myelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.929 | 1,870,090 |
| 3036663 | Lymphocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.926 | 2,620,500 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.925 | 55,200 |
| 3013942 | Lymphocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.924 | 11,050 |
| 40763528 | Reticulocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.920 | 300,590 |
| 1092118 | CD19 cells/Lymphocytes in Blood | LOINC | TRUE | % | 0.917 | 0 |
| 3038104 | Monocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.917 | 2,797,130 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.915 | 137,788,160 |
| 3039367 | Monocytes+Macrophages/Leukocytes in Blood | LOINC | TRUE | % | 0.914 | 0 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.913 | 162,710,420 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.913 | 9,813,340 |
| 40762236 | CD19+CD38+ cells/cells in Blood | LOINC | TRUE | % | 0.912 | 0 |
| 40762526 | Lymphocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.910 | 4,430 |
| 3043989 | Variant lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.909 | 21,010 |
| 3000599 | CD19+CD23+ cells/cells in Blood | LOINC | TRUE | % | 0.907 | 0 |
| 3015772 | Abnormal lymphocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.907 | 1,470 |
| 3040897 | Promyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.907 | 62,580 |
| 3040665 | CD19+CD103+ cells/cells in Blood | LOINC | TRUE | % | 0.907 | 0 |
| 3046317 | Variant lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.905 | 3,660 |
| 3016304 | Abnormal lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.904 | 0 |
| 3040249 | Reticulocytes.mature [#/volume] in Blood | LOINC | TRUE | 10*3/L | 0.904 | 0 |
| 3042375 | Immature reticulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.904 | 16,060 |
| 3013368 | CD19 cells/cells in Body fluid | LOINC | TRUE | % | 0.904 | 6,220 |
| 3042053 | Myelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.903 | 235,110 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.903 | 158,057,640 |
| 3010226 | CD19+Kappa+ cells/cells in Blood | LOINC | TRUE | % | 0.902 | 7,310 |
| 3029929 | CD19+CD43+ cells/cells in Blood | LOINC | TRUE | % | 0.901 | 0 |
| 3045129 | Metamyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.901 | 227,620 |
| 3013432 | Monocytes+Macrophages/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.901 | 36,710 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 2,504,440 |
| 3046289 | Variant lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.901 | 18,630 |
| 3011065 | CD19+Lambda+ cells/cells in Blood | LOINC | TRUE | % | 0.900 | 7,240 |
| 3020392 | Lymphocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.898 | 1,400 |
| 3041154 | Reticulocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.897 | 17,700 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 3037637 | Reticulocytes [#/volume] in Blood by calculation | LOINC | TRUE |  | 0.895 | 0 |
| 3008266 | Variant lymphocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.894 | 68,730 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.892 | 85,270 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 3007124 | Reticulocytes/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.891 | 2,886,790 |
| 3023581 | Promyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.890 | 11,410 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.890 | 1,809,660 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,990,990 |
| 3039119 | Reticulocytes.mid [#/volume] in Blood | LOINC | TRUE | 10*3/L | 0.889 | 0 |
| 3031141 | Monocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 1,329,820 |
| 3028502 | Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.887 | 8,950 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.886 | 220,887,590 |
| 3022545 | Myelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.886 | 12,600 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 3031781 | Immature monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 44787042 | Monocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3021345 | Myelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.881 | 0 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3053157 | Plasma cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.879 | 0 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.877 | 184,384,600 |
| 3030833 | Lymphocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.876 | 7,670 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.875 | 0 |
| 3012671 | Monocytes+Macrophages/Leukocytes in Body fluid | LOINC | TRUE | % | 0.874 | 34,270 |
| 3010834 | Platelets [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.874 | 296,530 |
| 3000012 | Reticulocyte production index | LOINC | TRUE | % | 0.874 | 202,730 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.874 | 11,540 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.873 | 11,070 |
| 3011454 | Metamyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.873 | 12,060 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.873 | 27,380 |
| 3013084 | Monocytes Abnormal/Leukocytes in Blood | LOINC | TRUE | % | 0.872 | 0 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.871 | 5,701,050 |
| 3016751 | Abnormal lymphocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.871 | 0 |
| 3030845 | Lymphocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.870 | 3,820 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.868 | 23,920 |
| 3031793 | Immature monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.868 | 0 |
| 3014695 | Myeloblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.867 | 0 |
| 3008663 | Abnormal lymphocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.867 | 0 |
| 3036234 | Promyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.866 | 0 |
| 3002809 | Reticulocytes/Erythrocytes in Blood by Manual | LOINC | TRUE | % | 0.866 | 210,660 |
| 3032064 | Lymphocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.865 | 4,660 |
| 3002500 | Reticulocytes.aggregate/Erythrocytes in Blood | LOINC | TRUE | % | 0.865 | 7,260 |
| 3026260 | Monocytes Abnormal [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.865 | 7,850 |
| 3032713 | CD45 (Lymphs) cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.864 | 0 |
| 3031586 | Platelets [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.863 | 9,187,420 |
| 3004560 | Lymphocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.863 | 108,590 |
| 3043387 | Monocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.862 | 78,870 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.861 | 88,370 |
| 1761806 | Plasma cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.861 | 0 |
| 3025433 | IgG lymphocytes/Lymphocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.860 | 0 |
| 44787071 | Metamyelocytes.neutrophilic/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.860 | 0 |
| 3042424 | Monocytoid cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.860 | 17,060 |
| 44787043 | Monocytes/Leukocytes in Cord blood | LOINC | TRUE | % | 0.860 | 0 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.859 | 20,300 |
| 647819 | Reticulocytes [Measurement] in Blood | LOINC | FALSE |  | 0.859 | 0 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.858 | 0 |
| 3031805 | Promonocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.858 | 66,730 |
| 3024595 | Lymphocytes/Leukocytes in Sputum | LOINC | TRUE | % | 0.857 | 0 |
| 3006357 | Variant lymphocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.857 | 2,990 |
| 40769421 | Lymphocytes/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.856 | 0 |
| 40765010 | Reticulocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*9/L | 0.852 | 0 |
| 3040525 | Monocytes+Macrophages/Leukocytes in Bone marrow | LOINC | TRUE | % | 0.850 | 0 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.848 | 0 |
| 3015233 | Abnormal lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.848 | 5,924,150 |
| 3009788 | Metamyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.847 | 0 |
| 3041073 | Monocytes+Macrophages/Leukocytes in Tissue | LOINC | TRUE | % | 0.846 | 0 |
| 40768829 | Reticulocytes [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.843 | 0 |
| 37208691 | Monocyte count in blood | SNOMED | TRUE |  | 0.842 | 0 |
| 40759893 | Lymphocytes/Leukocytes in Tissue | LOINC | TRUE | % | 0.841 | 0 |
| 3010636 | Monocytes+Macrophages/Leukocytes in Specimen | LOINC | TRUE | % | 0.840 | 0 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.840 | 368,958,620 |
| 1616298 | Platelets [#/volume] in Blood by Automated count.optical | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 3026462 | Lymphocytes clefted/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 0 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.838 | 3,530 |
| 3022893 | Aspartate aminotransferase/Alanine aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.834 | 4,675,240 |
| 3003594 | Reticulocytes.punctate/Erythrocytes in Blood | LOINC | TRUE | % | 0.829 | 0 |
| 37208689 | Lymphocyte count in blood | SNOMED | TRUE |  | 0.827 | 0 |
| 646144 | Platelets [Measurement] in Blood | LOINC | FALSE |  | 0.826 | 0 |
| 3039827 | Platelets [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.826 | 11,552,610 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.823 | 0 |
| 37174474 | Reticulocyte percent count in blood | SNOMED | TRUE |  | 0.815 | 0 |
| 37208697 | Reticulocyte count in blood | SNOMED | TRUE |  | 0.810 | 0 |
| 46235810 | Reticulocytes.hypochromic/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.803 | 0 |
| 3019056 | Alanine aminotransferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.797 | 20,710 |
| 4019456 | Aspartate amino transferase/alanine amino transferase ratio measurement | SNOMED | TRUE |  | 0.774 | 0 |
| 44806062 | Aspartate transaminase/alanine transaminase ratio measurement | SNOMED | TRUE |  | 0.769 | 0 |
| 3013498 | Variant lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.769 | 7,261,480 |
| 3020318 | Prolymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.766 | 246,230 |
| 3035768 | Promonocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.764 | 191,190 |
| 3001669 | CV lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.762 | 0 |
| 37174422 | Platelet/neutrophil count ratio in blood | SNOMED | TRUE |  | 0.760 | 0 |
| 1092269 | Platelets [Presence] in Blood | LOINC | TRUE |  | 0.760 | 0 |
| 3013721 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.757 | 244,847,400 |
| 3042863 | Giant platelets/Leukocytes [Ratio] in Blood by Manual count | LOINC | TRUE |  | 0.757 | 105,820 |
| 3010307 | Gamma glutamyl transferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE |  | 0.755 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.753 | 18,125,380 |
| 3005435 | Aspartate aminotransferase [Enzymatic activity/volume] in Red Blood Cells | LOINC | TRUE | U/L | 0.752 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.747 | 0 |
| 37208565 | Aspartate aminotransferase enzyme activity in plasma | SNOMED | TRUE |  | 0.746 | 0 |
| 37208512 | Aspartate aminotransferase enzyme activity in serum | SNOMED | TRUE |  | 0.738 | 0 |
| 3010587 | Aspartate aminotransferase [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.732 | 21,860 |
| 3044303 | Reticulocytes.mid/Reticulocytes.total in Blood | LOINC | TRUE | % | 0.693 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4794 | as-ly | % | % | 140 | 94 | 94% | name+unit+values | 0 | [8, 16, 22, 31, 38, 47, 59, 70, 84] |  |  |  |  | Lymfosyytit | Ascitic fluid |  | Lymphocytes/100 leukocytes in Peritoneal fluid |
| 4795 | asat/trombosyytit-indeksi |  |  | 203 | 127 | 100% | name+values | 1.48 | [0.17, 0.2, 0.21, 0.25, 0.3, 0.32, 0.4, 0.5, 0.8] |  | N[15];A[12];H[22] |  |  |  |  |  | Aspartate aminotransferase/Platelets [Ratio] in Blood |
| 4796 | b-lymfosyytit | % | % | 585 | 244 | 1% | name+unit+values | 0 | [0.276, 0.306, 0.348, 0.384, 0.433, 11.1, 27, 32.9, 40] | AF[20,45] | N[499];L[22] |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 4797 | b-lymfosyytit | e9/l | e9/l | 78599 | 25596 | 99% | name+unit+values | 0 | [0.93, 1.19, 1.4, 1.59, 1.78, 1.98, 2.2, 2.5, 3] | AF[1.2,3.5] AM[1.2,3.5] MM[1.2,3.6] | N[8344];A[18267];L[384];H[32] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 4798 | b-lymfosyytit |  |  | 267 | 202 | 0% | name | 100 |  | AF[1.2,3.5] AM[1.2,3.5] | N[39] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 4799 | b-retikulosyytit,tuotantoindeksi | osuus | osuus | 617 | 393 | 78% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.8, 0.9, 1, 1.2, 1.4, 1.8] |  |  |  |  |  | Blood |  | Reticulocyte production index [Ratio] in Blood |
| 4800 | b-retikulosyytit,tuotantoindeksi |  |  | 174 | 119 | 22% | name | 100 |  |  |  |  |  |  | Blood |  | Reticulocyte production index [Ratio] in Blood |
| 4801 | b-retikulosyyttientuotantoindeksi | osuus | osuus | 526 | 340 | 72% | name+unit+values | 0 | [0.4, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.4, 2.4] |  |  |  |  |  | Blood |  | Reticulocyte production index [Ratio] in Blood |
| 4802 | b-retikulosyyttientuotantoindeksi |  |  | 202 | 165 | 28% | name | 100 |  |  |  |  |  |  | Blood |  | Reticulocyte production index [Ratio] in Blood |
| 4803 | b-trom | % | % | 136 | 51 | 0% | name+unit | 0 |  |  | H[14] |  | B -Trombosyytit |  | Blood |  | Platelets [Ratio] in Blood |
| 4804 | b-trom | e9/l | e9/l | 11114776 | 474121 | 99% | name+unit+values | 0.03 | [153, 186, 209, 228, 247, 267, 291, 322, 375] | AF[150,360] AM[150,360] MF[200,450] MM[200,450] | N[2660250];A[1545739];AA[135];L[327017];LL[18226];H[464858];HH[546] |  | B -Trombosyytit |  | Blood |  | Platelets [#/volume] in Blood |
| 4805 | b-trom |  |  | 95455 | 41460 | 1% | name | 100 |  | AF[150,360] AM[150,360] MF[200,450] MM[200,450] | N[2777];A[12845];AA[19];L[240];LL[21];H[41] | BELOW <1% | B -Trombosyytit |  | Blood |  | Platelets [#/volume] in Blood |
| 4806 | b-trombosyytit,sitraattiveri | e9/l | e9/l | 177 | 101 | 88% | name+unit+values | 0 | [24, 43, 66, 79, 96, 113, 132, 165, 219] |  |  |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 4807 | b-trombosyytit-pvk:nosana | e9/l | e9/l | 337 | 236 | 100% | name+unit+values | 0 | [200, 224, 241, 254, 265, 283, 298, 322, 343] | AF[150,360] AM[150,360] | N[315];A[22] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 4808 | e-retikulosyytit | % | % | 4959 | 2485 | 91% | name+unit+values | 0 | [1, 1.2, 1.3, 1.5, 1.6, 1.8, 2, 2.4, 3.1] | AF[0.6,2] AM[0.6,2] MM[0.6,2] | N[458];A[675];L[42];H[723] |  |  |  | Erythrocyte |  | Reticulocytes/100 erythrocytes in Blood |
| 4809 | e-retikulosyytit |  |  | 470 | 446 | 9% | name+values | 2.98 | [1, 1.2, 1.3, 1.4, 1.5, 1.7, 1.9, 2.2, 2.7] | AF[0.6,2] AM[0.6,2] | N[343];A[114] |  |  |  | Erythrocyte |  | Reticulocytes/100 erythrocytes in Blood |
| 4810 | l-lymfosyytit | % | % | 119564 | 34844 | 100% | name+unit+values | 0 | [12, 17, 21, 24, 27, 30, 34, 38, 44] | AF[20,45] AM[20,45] MF[25,45] MM[20,45] | N[46414];A[36322];L[1794];H[725] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 4811 | l-lymfosyytit |  |  | 477 | 336 | 0% | name | 100 |  | AF[20,45] AM[20,45] | N[144] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 4812 | l-metamyelosyytit | % | % | 7211 | 2453 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 3] | AF[,0] AM[,0] | N[2145];A[3437];H[48] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 4813 | l-metamyelosyytit |  |  | 265 | 201 | 4% | name | 77.36 |  | AF[,0] AM[,0] | N[55];A[24] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 4814 | l-monosyytit | % | % | 103590 | 28378 | 100% | name+unit+values | 0 | [5, 7, 7.5, 8, 9, 10, 10.5, 12, 13.1] | AF[1,11] AM[1,11] MF[1,11] MM[1,11] | N[51550];A[23019];L[164];H[1222] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 4815 | l-monosyytit |  |  | 301 | 206 | 0% | name | 100 |  | AF[1,11] AM[1,11] | N[131] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 4816 | l-monosyytit+muut | % | % | 357 | 323 | 100% | name+unit+values | 0 | [5.2, 7, 8, 8, 9.8, 10.4, 11, 13, 15] | AF[1,18] | N[335] |  |  |  | Leukocyte |  | Monocytes+other cells/100 leukocytes in Blood |
| 4817 | l-monosyytti | % | % | 29910 | 9091 | 99% | name+unit+values | 0 | [6, 7, 7, 8, 9, 9, 10, 11, 13] | AF[3,11] AM[3,11] | A[6007] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 4818 | l-monosyytti |  |  | 197 | 149 | 1% | name | 70.56 |  | AF[3,11] AM[3,11] | A[58] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 4819 | l-myelosyytit | % | % | 7228 | 2462 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 3] | AF[,0] AM[,0] | N[2039];A[3629];H[49] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 4820 | l-myelosyytit |  |  | 264 | 200 | 4% | name | 77.65 |  | AF[,0] AM[,0] | N[53];A[25] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 4821 | l-promyelosyytit | % | % | 6845 | 2264 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,0] AM[,0] | N[3983];A[897] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 4822 | l-promyelosyytit |  |  | 261 | 198 | 4% | name | 77.78 |  | AF[,0] AM[,0] | N[74] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 4823 | li-ly | % | % | 341 | 209 | 60% | name+unit+values | 0 | [6, 11, 19, 29, 45, 63, 73, 86, 91] |  |  |  |  | Lymfosyytit | Cerebrospinal fluid |  | Lymphocytes/100 leukocytes in Cerebral spinal fluid |
| 4824 | li-ly |  |  | 224 | 212 | 40% | name | 100 |  |  |  |  |  | Lymfosyytit | Cerebrospinal fluid |  | Lymphocytes/100 leukocytes in Cerebral spinal fluid |
| 4825 | li-monos | % | % | 309 | 184 | 80% | name+unit+values | 0 | [1, 3, 5, 7, 9, 11, 14, 20, 30] |  |  |  |  | Monosyytit | Cerebrospinal fluid |  | Monocytes/100 leukocytes in Cerebral spinal fluid |
| 4826 | ly-cd19lymfosyytit | % | % | 426 | 295 | 93% | name+unit+values | 0 | [0, 0, 0, 2, 4, 7, 10, 13, 18] | AF[6,24] AM[6,24] | N[88];A[205];L[50] |  |  |  | Lymphocyte |  | CD19 cells/100 cells in Blood |
| 4827 | lymfosyytit | % | % | 32905 | 11554 | 99% | name+unit+values | 0 | [13, 18, 22, 25, 28, 31, 34, 38, 44] | AF[23,53] AM[23,53] MF[25,45] MM[25,45] | N[20773];A[1779];L[8516];H[870] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 4828 | lymfosyytit | e9/l | e9/l | 120 | 105 | 0% | name+unit+values | 0 | [1.3, 1.44, 1.57, 1.69, 1.94, 2.1, 2.27, 2.5, 2.88] | AF[1.2,3.5] AM[1.2,3.5] | N[106];A[8] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 4829 | lymfosyytit |  |  | 255 | 192 | 1% | name | 91.37 |  |  | N[30] |  |  |  |  |  | Lymphocytes in Blood |
| 4830 | monos | % | % | 27793 | 14668 | 99% | name+unit+values | 0 | [6, 6.9, 7.4, 8, 8.5, 9, 9.8, 10.6, 12] | AF[2,10] AM[2,10] MF[2,10] MM[2,10] | N[6320];L[50];H[6558] |  |  | Monosyytit |  |  | Monocytes/100 leukocytes in Blood |
| 4831 | monos |  |  | 335 | 198 | 1% | name+values | 33.43 | [10.2, 10.5, 11, 11, 11, 12, 12, 13, 15] | AF[2,10] AM[2,10] | A[113];L[18];H[124] |  |  | Monosyytit |  |  | Monocytes/100 leukocytes in Blood |
| 4832 | monosyytit | % | % | 32748 | 11453 | 99% | name+unit+values | 0 | [5, 7, 7, 8, 9, 9, 10, 11, 13] | AF[3,11] AM[3,11] MF[0,5] MM[0,5] | N[24939];A[981];L[598];H[5114] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 4833 | monosyytit | e9/l | e9/l | 104 | 89 | 0% | name+unit+values | 0 | [0.29, 0.32, 0.36, 0.38, 0.45, 0.5, 0.53, 0.59, 0.74] | AF[0.2,0.8] AM[0.2,0.8] | N[90];A[8] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 4834 | monosyytit |  |  | 247 | 184 | 1% | name | 91.09 |  |  | N[26] |  |  |  |  |  | Monocytes in Blood |
| 4835 | monosyytit/tvk | e9/l | e9/l | 221 | 139 | 92% | name+unit+values | 0 | [0.2, 0.3, 0.3, 0.3, 0.4, 0.4, 0.4, 0.5, 0.6] | AF[0.2,0.8] AM[0.2,0.8] |  |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 4836 | pd-ly | % | % | 151 | 24 | 96% | name+unit | 0 |  |  |  |  |  | Lymfosyytit | Peritoneal dialysis fluid |  | Lymphocytes/100 leukocytes in Peritoneal dialysis fluid |
| 4837 | pf-ly | % | % | 490 | 394 | 97% | name+unit+values | 0 | [8, 19, 33, 47, 58, 70, 78, 87, 93] |  |  |  |  | Lymfosyytit | Pleural fluid |  | Lymphocytes/100 leukocytes in Pleural fluid |
| 4838 | retikulosyytit(lask.) | e9/l | e9/l | 199 | 143 | 92% | name+unit+values | 0 | [45, 56, 68, 73, 82, 90, 98, 110, 143] | AF[30,108] AM[30,108] | N[146] |  |  |  |  |  | Reticulocytes [#/volume] in Blood |
| 4839 | retikulosyytit,indeksi | osuus | osuus | 680 | 343 | 65% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.7, 0.9, 1, 1.1, 1.3, 1.7] |  | N[40] |  |  |  |  |  | Reticulocyte production index [Ratio] in Blood |
| 4840 | retikulosyytit,indeksi |  |  | 372 | 221 | 35% | name | 100 |  |  | N[15] |  |  |  |  |  | Reticulocyte production index [Ratio] in Blood |
| 4841 | sy-ly | % | % | 1172 | 909 | 88% | name+unit+values | 0 | [2, 4, 7, 11, 17, 26, 38, 55, 75] |  | N[17] |  | Sy-Lymfosyytit |  | Synovial fluid |  | Lymphocytes/100 leukocytes in Synovial fluid |
| 4842 | sy-ly |  |  | 167 | 156 | 12% | name+values | 39.52 | [2, 3, 6, 11, 17, 22, 31, 48, 76] |  | N[14] |  | Sy-Lymfosyytit |  | Synovial fluid |  | Lymphocytes/100 leukocytes in Synovial fluid |
| 4843 | trombosyytit,sitraattiveri | e9/l | e9/l | 217 | 85 | 79% | name+unit+values | 0 | [48, 59, 78, 96, 123, 141, 160, 178, 227] | AF[150,360] AM[150,360] | N[25];A[106];L[35] |  |  |  |  |  | Platelets [#/volume] in Blood |
| 4844 | trombosyytit,verestä |  |  | 110 | 68 | 100% | name | 100 |  |  |  |  |  |  |  |  | Platelets [#/volume] in Blood |

