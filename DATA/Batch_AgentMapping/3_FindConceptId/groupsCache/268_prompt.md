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
  - **A code that tests for several analytes or pathogens at once is a panel, not its first one.** When the name or `LongName` joins them (`ja`, `+`, or an abbreviation built from several, such as a respiratory test for influenza A and B and SARS-CoV-2), take the panel that covers all of them; mapping it to one of them silently drops the others.
  - **A row with no unit and no values of a bundle code is the order, not a value.** The same `TEST_NAME` often also arrives with a unit and numbers (a component reported under the panel's code); that does not make the empty row a component. If the code orders a bundle, answer the panel for the row with no unit and no values, whatever its other rows are.
  - **The cells of a body fluid** (`Li-`, `Pf-`, `Sy-`, `As-`, `Pd-Solut`: *solut*, cells) are counted and classified together; for the row with no unit and no values, take the fluid's `Cell count panel` when the candidates offer one, not `Cells [#/volume]`.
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
Here is group 268.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3016228 | CD19 cells/cells in Blood | LOINC | TRUE | % | 1.000 | 204,270 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 280,827,340 |
| 3020951 | Lymphocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 68,730 |
| 3004437 | Lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 61,580 |
| 3005532 | Lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 80,160 |
| 3003329 | Lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 50,660 |
| 40759057 | Lysozyme [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 1.000 | 0 |
| 40758047 | Lysozyme [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 1.000 | 0 |
| 3012110 | Lysozyme [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 16,840 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 8,706,620 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.947 | 1,470 |
| 3023316 | Promyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 7,400 |
| 3024394 | Myelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 754,790 |
| 3041920 | Lymphocytes/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.938 | 6,270 |
| 3011587 | Promyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.938 | 888,630 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 3002006 | Lymphocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.936 | 135,040 |
| 3000666 | Metamyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.935 | 2,192,280 |
| 3022529 | Lysozyme [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.932 | 0 |
| 3020927 | Lymphocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.931 | 113,720 |
| 3002328 | Lymphocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.930 | 95,650 |
| 3018229 | Myelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.929 | 1,870,090 |
| 3036663 | Lymphocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.926 | 2,620,500 |
| 3013942 | Lymphocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.924 | 11,050 |
| 1092118 | CD19 cells/Lymphocytes in Blood | LOINC | TRUE | % | 0.917 | 0 |
| 3004740 | Lysozyme [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.917 | 0 |
| 40762236 | CD19+CD38+ cells/cells in Blood | LOINC | TRUE | % | 0.912 | 0 |
| 40762526 | Lymphocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.910 | 4,430 |
| 3043989 | Variant lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.909 | 21,010 |
| 3000599 | CD19+CD23+ cells/cells in Blood | LOINC | TRUE | % | 0.907 | 0 |
| 3015772 | Abnormal lymphocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.907 | 1,470 |
| 3040897 | Promyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.907 | 62,580 |
| 3040665 | CD19+CD103+ cells/cells in Blood | LOINC | TRUE | % | 0.907 | 0 |
| 3046317 | Variant lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.905 | 3,660 |
| 3016304 | Abnormal lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.904 | 0 |
| 3013368 | CD19 cells/cells in Body fluid | LOINC | TRUE | % | 0.904 | 6,220 |
| 3042053 | Myelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.903 | 235,110 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.903 | 158,057,640 |
| 3010226 | CD19+Kappa+ cells/cells in Blood | LOINC | TRUE | % | 0.902 | 7,310 |
| 3029929 | CD19+CD43+ cells/cells in Blood | LOINC | TRUE | % | 0.901 | 0 |
| 3045129 | Metamyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.901 | 227,620 |
| 3046289 | Variant lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.901 | 18,630 |
| 3011065 | CD19+Lambda+ cells/cells in Blood | LOINC | TRUE | % | 0.900 | 7,240 |
| 3020392 | Lymphocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.898 | 1,400 |
| 649285 | Lysozyme [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.897 | 0 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 3008266 | Variant lymphocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.894 | 68,730 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 3023581 | Promyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.890 | 11,410 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.890 | 1,809,660 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,990,990 |
| 3022545 | Myelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.886 | 12,600 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 3021345 | Myelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.881 | 0 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3053157 | Plasma cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.879 | 0 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.877 | 184,384,600 |
| 3030833 | Lymphocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.876 | 7,670 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.874 | 11,540 |
| 3011454 | Metamyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.873 | 12,060 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.873 | 27,380 |
| 1092400 | Other cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.872 | 0 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.871 | 5,701,050 |
| 1175938 | Lymphocyte subset and B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.871 | 0 |
| 3016751 | Abnormal lymphocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.871 | 0 |
| 3030845 | Lymphocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.870 | 3,820 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.868 | 23,920 |
| 3014695 | Myeloblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.867 | 0 |
| 3008663 | Abnormal lymphocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.867 | 0 |
| 3036234 | Promyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.866 | 0 |
| 3032064 | Lymphocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.865 | 4,660 |
| 3032713 | CD45 (Lymphs) cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.864 | 0 |
| 3004560 | Lymphocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.863 | 108,590 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.861 | 88,370 |
| 1761806 | Plasma cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.861 | 0 |
| 3025433 | IgG lymphocytes/Lymphocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.860 | 0 |
| 44787071 | Metamyelocytes.neutrophilic/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.860 | 0 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.859 | 20,300 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.858 | 0 |
| 43054874 | Cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.858 | 17,590 |
| 3024595 | Lymphocytes/Leukocytes in Sputum | LOINC | TRUE | % | 0.857 | 0 |
| 3006357 | Variant lymphocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.857 | 2,990 |
| 40769421 | Lymphocytes/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.856 | 0 |
| 3012683 | Lysozyme [Mass/volume] in Body fluid | LOINC | TRUE | kg/L | 0.853 | 1,040 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.848 | 0 |
| 3015233 | Abnormal lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.848 | 5,924,150 |
| 3009788 | Metamyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.847 | 0 |
| 21493690 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Blood | LOINC | TRUE |  | 0.844 | 0 |
| 40759893 | Lymphocytes/Leukocytes in Tissue | LOINC | TRUE | % | 0.841 | 0 |
| 3026462 | Lymphocytes clefted/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 0 |
| 3008343 | Lysozyme [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.836 | 0 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.830 | 3,530 |
| 40762156 | Lymphocyte proliferation panel - Blood | LOINC | TRUE |  | 0.826 | 0 |
| 3008278 | IgA [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.817 | 2,310 |
| 21493687 | Lymphocyte TCR gamma delta and alpha beta subsets panel - Blood | LOINC | TRUE |  | 0.815 | 0 |
| 3019473 | Protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.811 | 750,640 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 0.806 | 362,010,460 |
| 40768448 | T-cell subsets CD4 and CD8 panel - Blood | LOINC | TRUE |  | 0.805 | 21,710 |
| 3024862 | Lysine [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.798 | 0 |
| 3042382 | Hyaluronate [Mass/volume] in Pleural fluid | LOINC | TRUE | ug/L | 0.798 | 0 |
| 3044293 | Lysozyme [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.798 | 0 |
| 1617210 | Lysozyme IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.797 | 0 |
| 3003434 | Protein [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 0.795 | 140,500 |
| 3015401 | Amylase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.786 | 49,570 |
| 3007368 | IgG [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.786 | 25,880 |
| 40759160 | Lysozyme [Units/volume] in Urine | LOINC | TRUE | [arb'U]/L | 0.785 | 0 |
| 40768447 | T-cell helper (CD4) subset panel - Blood | LOINC | TRUE |  | 0.783 | 14,730 |
| 3005184 | Globulin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.783 | 0 |
| 3006706 | IgM [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.781 | 1,390 |
| 3041806 | Other cells [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.779 | 13,490 |
| 4293725 | Lymphocyte subsets | SNOMED | TRUE |  | 0.778 | 0 |
| 40761544 | Other cells [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.774 | 8,500 |
| 3048752 | Lipase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.772 | 1,500 |
| 3010910 | Erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.771 | 11,519,080 |
| 44787093 | Other cells [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.759 | 0 |
| 3001362 | Plasma cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.757 | 45,610 |
| 3052191 | Erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*15/L | 0.757 | 0 |
| 3964960 | Lymphocyte TCR alpha beta double negative subsets panel - Blood | LOINC | TRUE |  | 0.751 | 0 |
| 3031188 | Nonhematic cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.750 | 0 |
| 1176291 | B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.744 | 0 |
| 3965374 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.741 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11626 | as-ly | % | % | 140 | 94 | 94% | name+unit+values | 0 | [8, 16, 22, 31, 38, 47, 59, 70, 84] |  |  |  |  | Lymfosyytit | Ascitic fluid |  | Lymphocytes/100 leukocytes in Peritoneal fluid |
| 11627 | b-b-lymfosyytit | e6/l | e6/l | 947 | 431 | 100% | name+unit+values | 0 | [0, 0, 5, 30, 58, 108, 170, 251, 399] |  | N[399];A[548] |  |  |  | Blood |  | Cells.B [#/volume] in Blood |
| 11628 | b-ly | % | % | 21101 | 13564 | 2% | name+unit+values | 0 | [18, 22.5, 25.8, 28, 30.5, 33, 35.4, 38.5, 43] | AF[20,45] AM[20,45] MF[20,45] MM[20,45] | N[2293];A[776];L[2072];H[1395] |  | B -Lymfosyytit |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 11629 | b-ly | e9/l | e9/l | 1202579 | 187252 | 98% | name+unit+values | 0 | [0.86, 1.12, 1.34, 1.53, 1.71, 1.92, 2.16, 2.46, 2.94] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] MM[1.3,3.6] | N[309724];A[194368];L[125236];H[18208] |  | B -Lymfosyytit |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 11630 | b-ly |  |  | 8761 | 4062 | 1% | name | 100 |  | AF[1.2,3.5] AM[1.2,3.5] MF[1.2,3.5] | N[1317];A[1078];L[107] |  | B -Lymfosyytit |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 11631 | b-ly-tyyps |  |  | 3886 | 1249 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Lymphocyte subset panel - Blood |
| 11632 | b-lymfosyytit | % | % | 585 | 244 | 1% | name+unit+values | 0 | [0.276, 0.306, 0.348, 0.384, 0.433, 11.1, 27, 32.9, 40] | AF[20,45] | N[499];L[22] |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 11633 | b-lymfosyytit | e9/l | e9/l | 78599 | 25596 | 99% | name+unit+values | 0 | [0.93, 1.19, 1.4, 1.59, 1.78, 1.98, 2.2, 2.5, 3] | AF[1.2,3.5] AM[1.2,3.5] MM[1.2,3.6] | N[8344];A[18267];L[384];H[32] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 11634 | b-lymfosyytit |  |  | 267 | 202 | 0% | name | 100 |  | AF[1.2,3.5] AM[1.2,3.5] | N[39] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 11635 | l-ly | % | % | 146733 | 33039 | 95% | name+unit+values | 0 | [12.6, 18, 22, 25, 28, 31, 34.5, 38.5, 45] | AF[18,52] AM[18,52] MF[20,52] MM[20,52] | N[10520];A[38220];L[1136];H[1515];HH[78] |  |  | Lymfosyytit | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 11636 | l-ly | e9/l | e9/l | 2847 | 1081 | 2% | name+unit+values | 0 | [1.1, 1.3, 1.5, 1.7, 1.83, 2, 2.2, 2.5, 2.9] | AF[1.2,3.5] AM[1.2,3.5] | A[489] |  |  | Lymfosyytit | Leukocyte |  | Lymphocytes [#/volume] in Blood |
| 11637 | l-ly |  |  | 4314 | 2029 | 3% | name | 100 |  | AF[18,52] AM[18,52] MF[18,52] | N[150];A[913];L[6] |  |  | Lymfosyytit | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 11638 | l-lymfosyytit | % | % | 119564 | 34844 | 100% | name+unit+values | 0 | [12, 17, 21, 24, 27, 30, 34, 38, 44] | AF[20,45] AM[20,45] MF[25,45] MM[20,45] | N[46414];A[36322];L[1794];H[725] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 11639 | l-lymfosyytit |  |  | 477 | 336 | 0% | name | 100 |  | AF[20,45] AM[20,45] | N[144] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 11640 | l-lymfosyytti | % | % | 17791 | 4657 | 100% | name+unit+values | 0 | [14, 20, 23, 26, 29, 31, 35, 38, 44] | AF[23,53] AM[23,53] | A[5687] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 11641 | l-metamyelosyytit | % | % | 7211 | 2453 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 3] | AF[,0] AM[,0] | N[2145];A[3437];H[48] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 11642 | l-metamyelosyytit |  |  | 265 | 201 | 4% | name | 77.36 |  | AF[,0] AM[,0] | N[55];A[24] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 11643 | l-metamyelosyytti | % | % | 1376 | 359 | 8% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 5] | AF[0,0] | A[691] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 11644 | l-metamyelosyytti |  |  | 16799 | 4691 | 92% | name | 100 |  | AF[0,0] AM[0,0] |  |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 11645 | l-myelosyytit | % | % | 7228 | 2462 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 3] | AF[,0] AM[,0] | N[2039];A[3629];H[49] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 11646 | l-myelosyytit |  |  | 264 | 200 | 4% | name | 77.65 |  | AF[,0] AM[,0] | N[53];A[25] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 11647 | l-myelosyytti | % | % | 1375 | 359 | 8% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 4] | AF[0,0] | A[623] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 11648 | l-myelosyytti |  |  | 16800 | 4692 | 92% | name | 100 |  | AF[0,0] AM[0,0] |  |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 11649 | l-promyelosyytit | % | % | 6845 | 2264 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,0] AM[,0] | N[3983];A[897] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 11650 | l-promyelosyytit |  |  | 261 | 198 | 4% | name | 77.78 |  | AF[,0] AM[,0] | N[74] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 11651 | l-promyelosyytti | % | % | 1375 | 361 | 8% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 1] | AF[0,0] | A[280] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 11652 | l-promyelosyytti |  |  | 16796 | 4690 | 92% | name | 100 |  | AF[0,0] AM[0,0] MM[0,0] |  |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 11653 | li-ly | % | % | 341 | 209 | 60% | name+unit+values | 0 | [6, 11, 19, 29, 45, 63, 73, 86, 91] |  |  |  |  | Lymfosyytit | Cerebrospinal fluid |  | Lymphocytes/100 leukocytes in Cerebral spinal fluid |
| 11654 | li-ly |  |  | 224 | 212 | 40% | name | 100 |  |  |  |  |  | Lymfosyytit | Cerebrospinal fluid |  | Lymphocytes/100 leukocytes in Cerebral spinal fluid |
| 11655 | li-lzm | mg/l | mg/l | 165 | 155 | 82% | name+unit+values | 0.61 | [0.02, 0.02, 0.03, 0.03, 0.04, 0.04, 0.05, 0.06, 0.1] |  | A[16] |  | Li-Lysotsyymi |  | Cerebrospinal fluid |  | Lysozyme [Mass/volume] in Cerebral spinal fluid |
| 11656 | ly | % | % | 10735 | 2007 | 100% | name+unit+values | 0 | [13.3, 17.8, 21.4, 24.6, 27.5, 30.4, 33.5, 36.9, 41.9] | AF[20,45] AM[20,45] MF[14,41] | N[7266] |  |  | Lymfosyytit |  |  | Lymphocytes/100 leukocytes in Blood |
| 11657 | ly-cd19lymfosyytit | % | % | 426 | 295 | 93% | name+unit+values | 0 | [0, 0, 0, 2, 4, 7, 10, 13, 18] | AF[6,24] AM[6,24] | N[88];A[205];L[50] |  |  |  | Lymphocyte |  | CD19 cells/100 cells in Blood |
| 11658 | lymfosyytit | % | % | 32905 | 11554 | 99% | name+unit+values | 0 | [13, 18, 22, 25, 28, 31, 34, 38, 44] | AF[23,53] AM[23,53] MF[25,45] MM[25,45] | N[20773];A[1779];L[8516];H[870] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 11659 | lymfosyytit | e9/l | e9/l | 120 | 105 | 0% | name+unit+values | 0 | [1.3, 1.44, 1.57, 1.69, 1.94, 2.1, 2.27, 2.5, 2.88] | AF[1.2,3.5] AM[1.2,3.5] | N[106];A[8] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 11660 | lymfosyytit |  |  | 255 | 192 | 1% | name | 91.37 |  |  | N[30] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 11661 | metamyelosyytit | % | % | 2032 | 773 | 7% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 3] | AF[0,0] AM[0,0] | N[1036];A[96];H[860] |  |  |  |  |  | Metamyelocytes/100 leukocytes in Blood |
| 11662 | metamyelosyytit |  |  | 25523 | 8750 | 93% | name | 100 |  | AF[0,0] AM[0,0] | N[564] |  |  |  |  |  | Metamyelocytes/100 leukocytes in Blood |
| 11663 | myelosyytit | % | % | 2043 | 778 | 7% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 3] | AF[0,0] AM[0,0] | N[880];A[118];H[1006] |  |  |  |  |  | Myelocytes/100 leukocytes in Blood |
| 11664 | myelosyytit |  |  | 25783 | 8864 | 93% | name | 100 |  | AF[0,0] AM[0,0] | N[564] |  |  |  |  |  | Myelocytes/100 leukocytes in Blood |
| 11665 | pd-ly | % | % | 151 | 24 | 96% | name+unit | 0 |  |  |  |  |  | Lymfosyytit | Peritoneal dialysis fluid |  | Lymphocytes/100 leukocytes in Peritoneal dialysis fluid |
| 11666 | pf-ly | % | % | 490 | 394 | 97% | name+unit+values | 0 | [8, 19, 33, 47, 58, 70, 78, 87, 93] |  |  |  |  | Lymfosyytit | Pleural fluid |  | Lymphocytes/100 leukocytes in Pleural fluid |
| 11667 | pf-lzm | mg/l | mg/l | 387 | 334 | 93% | name+unit+values | 0.52 | [1.1, 1.4, 2.1, 7, 9.8, 11.2, 13, 16, 20.1] |  | N[33] |  | Pf-Lysotsyymi |  | Pleural fluid |  | Lysozyme [Mass/volume] in Pleural fluid |
| 11668 | promyelosyytit | % | % | 2037 | 778 | 7% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[0,0] AM[0,0] | N[1617];A[32];H[349] |  |  |  |  |  | Promyelocytes/100 leukocytes in Blood |
| 11669 | promyelosyytit |  |  | 25781 | 8875 | 93% | name | 100 |  | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[564] |  |  |  |  |  | Promyelocytes/100 leukocytes in Blood |
| 11670 | s-lysotsyymi | mg/l | mg/l | 286 | 228 | 95% | name+unit+values | 0 | [11, 13, 15, 15.8, 16, 17, 19, 20, 24] | AF[,12] AM[,12] | N[8];A[231];H[15] |  |  |  | Serum |  | Lysozyme [Mass/volume] in Serum or Plasma |
| 11671 | s-lzm | mg/l | mg/l | 27437 | 12861 | 99% | name+unit+values | 0.02 | [1.9, 8.3, 10, 11.3, 12.6, 14, 15, 17, 20] | AF[0,12] AM[0,12] MF[0.4,12] MM[,12] | N[1729];A[11287];H[4759] |  | S -Lysotsyymi |  | Serum |  | Lysozyme [Mass/volume] in Serum or Plasma |
| 11672 | s-lzm |  |  | 336 | 286 | 1% | name | 100 |  | AF[0,12] AM[0,12] | A[126];H[59] | ABOVE 48% | S -Lysotsyymi |  | Serum |  | Lysozyme [Mass/volume] in Serum or Plasma |
| 11673 | sy-ly | % | % | 1172 | 909 | 88% | name+unit+values | 0 | [2, 4, 7, 11, 17, 26, 38, 55, 75] |  | N[17] |  | Sy-Lymfosyytit |  | Synovial fluid |  | Lymphocytes/100 leukocytes in Synovial fluid |
| 11674 | sy-ly |  |  | 167 | 156 | 12% | name+values | 39.52 | [2, 3, 6, 11, 17, 22, 31, 48, 76] |  | N[14] |  | Sy-Lymfosyytit |  | Synovial fluid |  | Lymphocytes/100 leukocytes in Synovial fluid |

