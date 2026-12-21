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
Here is group 254.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006923 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 246,945,240 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 233,686,740 |
| 3016771 | Amylase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 7,957,750 |
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 24,831,800 |
| 3006576 | Bicarbonate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 9,677,810 |
| 3015235 | Bicarbonate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 953,280 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 1,240,060 |
| 3016293 | Bicarbonate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 32,866,510 |
| 1616794 | Bicarbonate [Moles/volume] in Central venous blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3026910 | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 38,093,470 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,504,690 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 46236949 | Alanine aminotransferase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.975 | 12,980 |
| 3007628 | Bicarbonate [Moles/volume] standard in Venous blood | LOINC | TRUE | mmol/L | 0.973 | 1,034,110 |
| 3014218 | Bicarbonate [Moles/volume] standard in Arterial blood | LOINC | TRUE | mmol/L | 0.969 | 3,062,860 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 3004490 | Bicarbonate [Moles/volume] standard in Capillary blood | LOINC | TRUE | mmol/L | 0.966 | 0 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46236951 | Amylase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.965 | 25,350 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.960 | 64,100 |
| 3005685 | Amylase.salivary [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.949 | 6,430 |
| 1617100 | Bicarbonate [Moles/volume] standard in Central venous blood | LOINC | TRUE | mmol/L | 0.942 | 0 |
| 3016417 | Amylase.pancreatic [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.939 | 13,270 |
| 3014729 | Amylase.P1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.935 | 0 |
| 46235106 | Alanine aminotransferase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.933 | 3,050,320 |
| 3016625 | Amylase S1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.933 | 0 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.930 | 16,160 |
| 3004155 | Amylase S2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.924 | 0 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.918 | 11,270 |
| 3001110 | Alkaline phosphatase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.918 | 1,880,530 |
| 3009039 | Amylase.P2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.916 | 0 |
| 40771878 | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting | LOINC | TRUE | U/L | 0.915 | 0 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 0 |
| 3020233 | Acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 8,620 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.911 | 17,390 |
| 3037597 | Macroamylase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.910 | 1,180 |
| 3052018 | Alanine aminotransferase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.908 | 0 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3005755 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by With P-5'-P | LOINC | TRUE | U/L | 0.907 | 5,494,120 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3004501 | Glucose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 740,310,710 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.905 | 0 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.903 | 0 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.903 | 30,130 |
| 3013721 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.903 | 244,847,400 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3006538 | Bicarbonate [Moles/volume] standard in Mixed venous blood | LOINC | TRUE | mmol/L | 0.898 | 0 |
| 42868453 | Bicarbonate [Moles/volume] standard in Plasma | LOINC | TRUE | mmol/L | 0.895 | 0 |
| 3018650 | Bicarbonate [Moles/volume] in Venous cord blood | LOINC | TRUE | mmol/L | 0.895 | 105,290 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.894 | 192,550 |
| 3025817 | Bicarbonate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.892 | 275,350 |
| 3017809 | Bicarbonate [Moles/volume] in Arterial cord blood | LOINC | TRUE | mmol/L | 0.892 | 584,490 |
| 3019056 | Alanine aminotransferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.890 | 20,710 |
| 3028465 | Gamma glutamyl transferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.888 | 12,653,490 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 3000784 | Alanine aminotransferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.884 | 6,111,260 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 3040637 | Bicarbonate [Moles/volume] standard in Venous cord blood | LOINC | TRUE | mmol/L | 0.883 | 0 |
| 645672 | Alanine aminotransferase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.883 | 0 |
| 3041008 | Bicarbonate [Moles/volume] standard in Arterial cord blood | LOINC | TRUE | mmol/L | 0.882 | 0 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.880 | 0 |
| 3028515 | Gamma glutamyl transferase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.879 | 0 |
| 3024655 | Bicarbonate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.878 | 110,840 |
| 3027388 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by No addition of P-5'-P | LOINC | TRUE | U/L | 0.878 | 3,425,910 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.878 | 15,852,820 |
| 40762876 | Glucose [Moles/volume] in Serum or Plasma --3 PM specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.876 | 880,220 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3045291 | Glucose [Moles/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.874 | 622,780 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.873 | 3,902,940 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3027389 | Bicarbonate [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.872 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 3010307 | Gamma glutamyl transferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE |  | 0.864 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3014637 | Bicarbonate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.859 | 2,843,630 |
| 36305033 | Bicarbonate goal [Moles/volume] Blood | LOINC | TRUE |  | 0.859 | 0 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.858 | 118,510 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3037749 | Bicarbonate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.849 | 41,200 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.847 | 544,340 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.844 | 2,453,870 |
| 37208636 | Gamma-glutamyl transferase enzyme activity in plasma | SNOMED | TRUE |  | 0.834 | 0 |
| 3022979 | Gamma glutamyl cysteine synthetase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.833 | 0 |
| 3035173 | Hydrogen ion [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.829 | 534,400 |
| 37208637 | Gamma-glutamyl transferase enzyme activity in serum | SNOMED | TRUE |  | 0.828 | 0 |
| 3026365 | Gamma glutamyl transferase [Enzymatic activity/volume] in Semen | LOINC | TRUE | U/L | 0.821 | 0 |
| 36032012 | Gamma glutamyl transferase [Enzymatic activity/volume] in DBS | LOINC | TRUE | U/L | 0.821 | 0 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.821 | 394,272,380 |
| 3030171 | Hydrogen ion [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.816 | 0 |
| 3040836 | Bicarbonate [Moles/volume] in Nonbiological fluid | LOINC | TRUE | mmol/L | 0.814 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10943 | ab-aktuaalibikarbonaatti | mmol/l | mmol/l | 18272 | 5665 | 100% | name+unit+values | 0 | [19, 21, 22.7, 24, 24.9, 25.9, 27, 28.2, 31] | AF[21,28] AM[21,28] | N[4488];A[4675];L[808];H[878] |  |  |  | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 10944 | ab-bikarbonaatti | mmol/l | mmol/l | 848 | 480 | 99% | name+unit+values | 0 | [18.9, 21, 22, 23.5, 24.3, 25, 27, 28, 31] |  | A[113];L[177];H[236] |  |  |  | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 10945 | ab-hco3 | mmol/l | mmol/l | 5989 | 2456 | 97% | name+unit+values | 0 | [20.6, 22.3, 23.5, 24.5, 25.2, 26, 27.1, 28.9, 31.8] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | A[3195] |  |  | Bikarbonaatti | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 10946 | ab-hco3 |  |  | 207 | 153 | 3% | name+values | 33.33 | [19.1, 23.5, 24.6, 25.8, 26.5, 27, 27.8, 29.9, 31.9] | AF[22,26] AM[22,26] | A[98] |  |  | Bikarbonaatti | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 10947 | ab-standardibikarbonaatti | mmol/l | mmol/l | 5929 | 2824 | 99% | name+unit+values | 0 | [19.8, 21.8, 23, 23.8, 24.5, 25.3, 26, 27.1, 28.9] | AF[22,26] AM[22,26] | N[1839];A[2198];L[401];H[452] |  |  |  | Arterial blood |  | Bicarbonate.standard [Moles/volume] in Arterial blood |
| 10948 | aktuaalibikarbonaatti,arteriaverestä,osatutk. | mmol/l | mmol/l | 142 | 74 | 100% | name+unit+values | 0 | [19, 23, 24, 25, 26, 27, 28, 30, 31] |  | A[53] |  |  |  |  |  | Bicarbonate [Moles/volume] in Arterial blood |
| 10949 | aktuaalibikarbonaatti,venaverestä,osatutk. | mmol/l | mmol/l | 115 | 49 | 100% | name+unit | 0 |  |  | A[45] |  |  |  |  |  | Bicarbonate [Moles/volume] in Venous blood |
| 10950 | aktuaalibikarbonaatti,venaverestä,pikatesti | mmol/l | mmol/l | 119 | 95 | 93% | name+unit+values | 0 | [19, 21, 23, 24, 25, 27, 28, 29, 35] |  | A[79] |  |  |  |  |  | Bicarbonate [Moles/volume] in Venous blood |
| 10951 | b-hco3 | mmol/l | mmol/l | 3017 | 650 | 96% | name+unit+values | 0 | [18.9, 20.7, 22, 23, 23.9, 25, 26.1, 27.5, 30.2] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | A[1583] |  |  | Bikarbonaatti | Blood |  | Bicarbonate [Moles/volume] in Blood |
| 10952 | b-hco3 |  |  | 124 | 83 | 4% | name | 100 |  | AM[22,27] |  |  |  | Bikarbonaatti | Blood |  | Bicarbonate [Moles/volume] in Blood |
| 10953 | bikarbonaatti(aktuaali),kapi | mmol/l | mmol/l | 3944 | 1562 | 96% | name+unit+values | 0 | [19.2, 21.3, 22.9, 24.1, 25.2, 26.4, 27.8, 29.9, 33.2] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | N[1600];A[296];L[842];H[1206] |  |  |  |  |  | Bicarbonate [Moles/volume] in Capillary blood |
| 10954 | bikarbonaatti(aktuaali),kapi |  |  | 146 | 126 | 4% | name | 100 |  |  |  |  |  |  |  |  | Bicarbonate [Moles/volume] in Capillary blood |
| 10955 | bikarbonaatti(aktuaali),kapillaariveri | mmol/l | mmol/l | 3757 | 1650 | 97% | name+unit+values | 0 | [18.5, 20.6, 22.1, 23.2, 24.2, 25.3, 26.5, 28.1, 30.9] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | N[622];A[952];L[531];H[559] |  |  |  |  |  | Bicarbonate [Moles/volume] in Capillary blood |
| 10956 | bikarbonaatti(aktuaali),kapillaariveri |  |  | 115 | 111 | 3% | name | 100 |  | AF[22,27] AM[22,27] |  |  |  |  |  |  | Bicarbonate [Moles/volume] in Capillary blood |
| 10957 | bikarbonaatti(aktuaali),koneveri | mmol/l | mmol/l | 558 | 80 | 98% | name+unit+values | 0 | [21.8, 23, 23.7, 24.3, 24.8, 25.3, 25.7, 26.4, 27.2] |  |  |  |  |  |  |  | Bicarbonate [Moles/volume] in Blood |
| 10958 | bikarbonaatti(aktuaali),lask | mmol/l | mmol/l | 195 | 146 | 73% | name+unit+values | 0 | [21.4, 23.6, 24.9, 25.6, 26.4, 27.2, 28.1, 29.2, 30.3] | AM[22,29] | N[133];A[49];L[7];H[6] |  |  |  |  |  | Bicarbonate [Moles/volume] in Venous blood |
| 10959 | bikarbonaatti(aktuaali),laskimoveri | mmol/l | mmol/l | 7825 | 3896 | 96% | name+unit+values | 0 | [21, 23, 24.3, 25.2, 26.2, 27.1, 27.9, 29, 30.7] | AF[22,29] AM[22,29] MF[22,29] MM[22,29] | N[105];A[2565];L[47];H[19] |  |  |  |  |  | Bicarbonate [Moles/volume] in Venous blood |
| 10960 | bikarbonaatti(aktuaali),laskimoveri |  |  | 346 | 307 | 4% | name | 100 |  | AF[22,29] AM[22,29] |  |  |  |  |  |  | Bicarbonate [Moles/volume] in Venous blood |
| 10961 | bikarbonaatti(aktuaali),valt | mmol/l | mmol/l | 750 | 303 | 88% | name+unit+values | 0 | [21.1, 23.1, 24.2, 25.2, 26.1, 27.1, 28.1, 29.4, 31.7] | AF[22,27] AM[22,27] | N[341];A[334];L[15];H[60] |  |  |  |  |  | Bicarbonate [Moles/volume] in Arterial blood |
| 10962 | bikarbonaatti(aktuaali),valt |  |  | 104 | 71 | 12% | name | 100 |  |  |  |  |  |  |  |  | Bicarbonate [Moles/volume] in Arterial blood |
| 10963 | bikarbonaatti(aktuaali),valtimoveri | mmol/l | mmol/l | 1419 | 714 | 95% | name+unit+values | 0 | [20.1, 22.3, 23.5, 24.7, 25.8, 26.8, 28, 29.3, 32] | AF[22,27] AM[22,27] | N[150];A[469];L[54];H[277] |  |  |  |  |  | Bicarbonate [Moles/volume] in Arterial blood |
| 10964 | cb-bikarbonaatti | mmol/l | mmol/l | 754 | 304 | 98% | name+unit+values | 0 | [19, 21, 23, 23.5, 24.3, 25.1, 27, 29, 33] |  | A[196];L[67];H[139] |  |  |  | Capillary blood |  | Bicarbonate [Moles/volume] in Capillary blood |
| 10965 | cb-hco3 | mmol/l | mmol/l | 6213 | 2023 | 99% | name+unit+values | 0 | [18.4, 20.3, 21.9, 23, 24, 25, 26.5, 28, 32] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | A[3953] |  |  | Bikarbonaatti | Capillary blood |  | Bicarbonate [Moles/volume] in Capillary blood |
| 10966 | cb-standardibikarbonaatti | mmol/l | mmol/l | 15822 | 6592 | 99% | name+unit+values | 0 | [20, 22.1, 23.3, 24.1, 24.9, 25.6, 26.5, 27.8, 30.1] | AF[22,26] AM[22,26] MF[22,26] | N[7019];A[8208];L[56];H[148] |  |  |  | Capillary blood |  | Bicarbonate.standard [Moles/volume] in Capillary blood |
| 10967 | cb-standardibikarbonaatti |  |  | 142 | 109 | 1% | name | 52.11 |  | AF[22,26] AM[22,26] | N[76] |  |  |  | Capillary blood |  | Bicarbonate.standard [Moles/volume] in Capillary blood |
| 10968 | p-aktuaalinenbikarbonaatti | mmol/l | mmol/l | 1912 | 905 | 100% | name+unit+values | 0 | [21, 23, 25, 26, 27, 28, 29, 30, 33] |  |  |  |  |  | Plasma |  | Bicarbonate [Moles/volume] in Serum or Plasma |
| 10969 | p-alaniiniaminotransferaasi,paikallisanalytiikka,kuivakemia | u/l | u/l | 647 | 532 | 93% | name+unit+values | 0 | [13, 15, 16, 19, 22, 25, 30, 34, 49] | AF[,35] AM[,50] | N[322];A[9];H[78] |  |  |  | Plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 10970 | p-alkalinenfosfataasi,paikallisanalytiikka,kuivakemia | u/l | u/l | 420 | 355 | 100% | name+unit+values | 0 | [47, 56, 65, 70, 77, 85, 94, 109, 148] | AF[35,105] AM[35,105] | N[205];A[9];L[8];H[83] |  |  |  | Plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 10971 | p-amylaasi,paikallisanalytiikka,kuivakemia | u/l | u/l | 316 | 276 | 100% | name+unit+values | 0 | [31, 39, 45, 53, 60, 68, 77, 86, 109] | AF[25,120] AM[25,120] | N[184];A[7];L[8];H[17] |  |  |  | Plasma |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 10972 | p-glukoosi,paikallisanalytiikka,kuivakemia | mmol/l | mmol/l | 212 | 193 | 100% | name+unit+values | 0 | [5.4, 5.8, 6.1, 6.3, 6.5, 7, 7.6, 8.6, 11.4] | AF[4,6] AM[4,6] | N[33];A[26];H[124] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 10973 | p-glutamyyliransferaasi,paikallisanalytiikka,kuivakemia | u/l | u/l | 211 | 191 | 95% | name+unit+values | 0 | [16, 19, 22, 26, 31, 39, 55, 80, 170] | AF[,40] AM[,60] | N[80];A[12];H[63] |  |  |  | Plasma |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 10974 | p-hco3 | mmol/l | mmol/l | 303605 | 33439 | 100% | name+unit+values | 0.22 | [20, 22, 23, 24, 25, 26, 27, 28, 30] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | N[154018];A[16929] |  |  | Bikarbonaatti | Plasma |  | Bicarbonate [Moles/volume] in Serum or Plasma |
| 10975 | p-hco3 |  |  | 1402 | 949 | 0% | name+values | 57.7 | [20.2, 21.9, 23.4, 25, 25.8, 27, 28.4, 30.7, 34.2] | AF[22,27] AM[22,27] | N[38];A[355] |  |  | Bikarbonaatti | Plasma |  | Bicarbonate [Moles/volume] in Serum or Plasma |
| 10976 | p-kalium,paikallisanalytiikka,kuivakemia | mmol/l | mmol/l | 2880 | 1560 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.2, 4.3, 4.4, 4.7] | AF[3.4,4.7] AM[3.4,4.7] | N[1176];A[47];L[161];H[213] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 10977 | p-kreatiniini,paikallisanalytiikka,kuivakemia | umol/l | umol/l | 1756 | 1026 | 100% | name+unit+values | 0 | [48, 54, 59, 64, 69, 75, 84, 97, 120] | AF[50,90] AM[60,100] | N[813];A[184];L[244];H[269] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 10978 | p-kreatiniini,paikallisanalytiikka,kuivakemiap-kreatiniini,paikallisanalytiikka,kuivakemia | umol/l | umol/l | 936 | 482 | 100% | name+unit+values | 0 | [47, 55, 60, 66, 72, 83, 96, 119, 170] |  | L[178];H[276] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 10979 | p-natrium,paikallisanalytiikka,kuivakemia | mmol/l | mmol/l | 2848 | 1551 | 100% | name+unit+values | 0 | [134, 137, 139, 140, 141, 142, 143, 144, 145] | AF[137,144] AM[137,144] | N[992];A[124];L[463];H[290] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 10980 | vb-aktuaalibikarbonaatti | mmol/l | mmol/l | 2275 | 849 | 89% | name+unit+values | 0 | [17, 20, 22, 24, 25, 26, 27, 29, 31] | AF[22,29] AM[22,29] MF[22,29] MM[22,29] | N[598];A[559];L[222];H[189] |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 10981 | vb-aktuaalibikarbonaatti |  |  | 271 | 206 | 11% | name+values | 17.71 | [21.1, 23.1, 24, 25.1, 25.9, 26.7, 27.9, 29, 29.9] |  |  |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 10982 | vb-bikarbonaatti | mmol/l | mmol/l | 231 | 83 | 81% | name+unit+values | 0 | [19, 21, 22, 23, 24, 25, 27, 28, 29] |  | L[7] |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 10983 | vb-hco3 | mmol/l | mmol/l | 1209 | 334 | 89% | name+unit+values | 0 | [20.5, 22, 23, 24, 24.9, 25.6, 26.8, 28, 30] | AF[24,28] AM[23,28] | N[56];A[223];L[16];H[7] |  |  | Bikarbonaatti | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 10984 | vb-hco3 |  |  | 144 | 120 | 11% | name+values | 25.69 | [20.7, 22.6, 23.4, 24.6, 25.4, 25.9, 27, 27.8, 29.2] |  | A[49] |  |  | Bikarbonaatti | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 10985 | vb-standardibikarbonaatti | mmol/l | mmol/l | 21042 | 7694 | 100% | name+unit+values | 0 | [20.1, 22, 23.1, 24, 24.8, 25.4, 26.1, 27.1, 28.9] | AF[24,28] AM[24,28] MF[24,28] MM[24,28] | N[5516];A[7630];L[2045];H[916];HH[10] |  |  |  | Venous blood |  | Bicarbonate.standard [Moles/volume] in Venous blood |
| 10986 | zb-aktuaalibikarbonaatti | mmol/l | mmol/l | 494 | 152 | 100% | name+unit+values | 0 | [22, 23, 24, 24, 25, 26, 27, 28, 30] |  | N[131];A[78];L[11] |  |  |  | Central blood |  | Bicarbonate [Moles/volume] in Central venous blood |

