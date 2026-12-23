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
Here is group 56.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3004562 | Bacteria [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 1.000 | 16,579,350 |
| 3005658 | Casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 1.000 | 36,778,250 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 71,435,870 |
| 3035124 | Erythrocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 72,649,860 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,504,690 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 19,218,720 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 39,235,080 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 73,560,830 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 23,396,520 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 4,651,140 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 1.000 | 197,850 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 2,402,890 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 102,780 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 836,870 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 28,332,170 |
| 3035999 | Lactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 1.000 | 16,790 |
| 3009015 | Lactate [Moles/volume] in Synovial fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3023383 | Lactate [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3000348 | Leukocyte esterase [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 121,712,060 |
| 3035583 | Leukocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 76,162,200 |
| 43055190 | Macrophages [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 0 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 124,044,480 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3008486 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 1,747,240 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.971 | 144,830 |
| 40763086 | Leukocyte esterase [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.970 | 754,820 |
| 1092182 | Bacteria [Presence] in Urine sediment by Microscopy | LOINC | TRUE |  | 0.969 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 3038224 | Microscopic observation [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.955 | 15,257,480 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.952 | 3,676,940 |
| 3001008 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.950 | 11,910,750 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.949 | 754,820 |
| 3008598 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.949 | 29,415,200 |
| 3014620 | Thyroxine (T4) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.948 | 16,320 |
| 1091414 | Leukocyte esterase [Presence] in Urine | LOINC | TRUE |  | 0.947 | 0 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.945 | 3,680,570 |
| 3001494 | Erythrocytes [#/volume] in Urine sediment by Microscopy high power field | LOINC | TRUE | 10*3/L | 0.944 | 12,195,060 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.943 | 1,410 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.942 | 3,683,640 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.935 | 3,715,660 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.935 | 3,119,440 |
| 42529232 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.934 | 0 |
| 3042804 | Leukocyte esterase+Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.931 | 167,470 |
| 3043366 | Epithelial cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.928 | 463,900 |
| 3015023 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.925 | 3,211,370 |
| 46236251 | Leukocyte esterase [Presence] in Body fluid by Automated test strip | LOINC | TRUE |  | 0.925 | 999,210 |
| 3042062 | Epithelial cells.non-squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.924 | 4,094,730 |
| 3043507 | Leukocytes [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.923 | 29,270 |
| 3002106 | Lactate [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.918 | 2,740 |
| 3025022 | Lactate [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.917 | 4,620 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3005949 | Lactate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.913 | 27,320 |
| 3020138 | Lactate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.913 | 1,082,580 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.912 | 3,340 |
| 3040968 | Lactate [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.912 | 2,370 |
| 3035561 | Lactate [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.911 | 277,570 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 0.910 | 11,820,360 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 0.910 | 8,603,460 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 596,910 |
| 3017179 | Broad casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.910 | 2,258,340 |
| 44816931 | D-Lactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.909 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 21491077 | Lactyl lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.907 | 0 |
| 3011760 | Epithelial cells.extrarenal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.906 | 50,240 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 3004501 | Glucose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 740,310,710 |
| 3050658 | Leukocyte clumps [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.905 | 2,169,020 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.904 | 6,760,160 |
| 3009292 | Casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.904 | 1,335,990 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.903 | 30,130 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.901 | 130,388,900 |
| 3026989 | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.900 | 153,240 |
| 40762097 | Lactate [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.900 | 0 |
| 3020156 | D-Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.899 | 11,072,790 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 43055189 | Lymphocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.899 | 0 |
| 40761550 | Erythrocyte clumps [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.898 | 84,430 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.897 | 0 |
| 44786992 | Lactose [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 646156 | Thyroxine (T4) free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.895 | 0 |
| 1092217 | Leukocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.895 | 0 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.894 | 7,220 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.894 | 83,500 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.894 | 192,550 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 40762125 | Lactate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.893 | 489,350 |
| 3004472 | Leukocytes [#/area] in Sputum by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.893 | 0 |
| 3020322 | Bladder cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.891 | 0 |
| 42868691 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma by Dialysis | LOINC | TRUE | pmol/L | 0.887 | 0 |
| 3005897 | Protein [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.886 | 129,934,090 |
| 1092445 | Erythrocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.884 | 0 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 3023539 | Ketones [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.884 | 123,481,110 |
| 3048267 | Leukocytes [#/area] in Semen by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.884 | 38,800 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.883 | 38,093,470 |
| 40761932 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.882 | 0 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 0.882 | 38,093,470 |
| 3008116 | Ketones [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.882 | 1,444,360 |
| 3000745 | Histiocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.882 | 0 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 42529233 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.881 | 502,830 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.880 | 0 |
| 42529231 | Thyroxine (T4) [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.880 | 0 |
| 3039057 | Leukocytes [#/area] in Stool by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.879 | 21,750 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.878 | 225,450 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 40762876 | Glucose [Moles/volume] in Serum or Plasma --3 PM specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.876 | 880,220 |
| 3043863 | Epithelial casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.876 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 40759053 | Lactate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3045291 | Glucose [Moles/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.874 | 622,780 |
| 3029482 | Bacterial casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.873 | 116,160 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.873 | 3,902,940 |
| 3003453 | Glucose [Presence] in Urine by Test strip --30 minutes post dose glucose | LOINC | TRUE |  | 0.873 | 414,910 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.873 | 4,910 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3009179 | Lactate [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.872 | 0 |
| 3042588 | Mixed cellular casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.871 | 2,008,470 |
| 3019493 | Glucose [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.871 | 8,430 |
| 40766281 | Leukocytes [#/volume] by Microscopy high power field in Urine sediment collected for unspecified duration | LOINC | TRUE | 10*9/L | 0.870 | 0 |
| 40762353 | Leukocyte esterase [Presence] in Cerebral spinal fluid by Test strip | LOINC | TRUE |  | 0.870 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3046731 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.869 | 154,750 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3029741 | Coarse Granular Casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.868 | 194,760 |
| 40766103 | Ketones [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.868 | 0 |
| 40762910 | Lactate [Moles/volume] in Serum or Plasma --post exercise | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 3044844 | Fine Granular Casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.866 | 762,580 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.866 | 0 |
| 3051014 | Leukocytes [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.865 | 1,429,420 |
| 3005589 | Glucose [Presence] in Urine by Test strip --1.5 hours post dose glucose | LOINC | TRUE |  | 0.865 | 0 |
| 3030605 | Pseudocasts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.865 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 40761861 | Erythrocytes [#/area] in Semen by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.861 | 4,230 |
| 648594 | Leukocyte esterase [Measurement] in Urine | LOINC | FALSE |  | 0.861 | 0 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3035004 | Microscopic observation [Identifier] in Urine by Cyto stain | LOINC | TRUE |  | 0.860 | 12,620 |
| 3009693 | Lactate [Mass/volume] in Blood --fasting | LOINC | TRUE | mg/L | 0.858 | 0 |
| 3011483 | Granular casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.858 | 8,578,880 |
| 40771492 | Microscopic observation [Identifier] in Urine by KOH preparation | LOINC | TRUE |  | 0.857 | 0 |
| 3020851 | Waxy casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.856 | 3,055,720 |
| 3040034 | Microscopic observation [Identifier] in Urine by Wright stain | LOINC | TRUE |  | 0.854 | 0 |
| 3002052 | WBC casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.854 | 5,594,120 |
| 40766104 | Ketones [Presence] in Urine by Test strip --3 hours post dose glucose | LOINC | TRUE |  | 0.853 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 37169118 | Lactate molar concentration in CSF | SNOMED | TRUE |  | 0.853 | 0 |
| 36304419 | Bacteria [Presence] in Urine | LOINC | TRUE |  | 0.852 | 560,830 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 44817126 | Erythrocytes [#/area] in Synovial fluid by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.852 | 0 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 40766105 | Ketones [Presence] in Urine by Test strip --4 hours post dose glucose | LOINC | TRUE |  | 0.849 | 6,950 |
| 3048402 | Erythrocytes [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.849 | 1,298,800 |
| 3021344 | Bacteria [Presence] in Semen by Light microscopy | LOINC | TRUE |  | 0.849 | 1,110 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.848 | 535,060 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.847 | 16,700 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 3030267 | Hemoglobin [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.843 | 604,640 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.842 | 102,610 |
| 3013171 | Leukocyte esterase [Units/volume] in Urine | LOINC | TRUE |  | 0.840 | 7,897,610 |
| 3028855 | Bacteria [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.840 | 54,870 |
| 1092248 | Bacteria [#/area] in Urine sediment by Microscopy | LOINC | TRUE | /[HPF] | 0.840 | 0 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.839 | 45,060 |
| 3042421 | RBC casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.839 | 2,001,330 |
| 37169616 | Lactate molar concentration in plasma | SNOMED | TRUE |  | 0.838 | 0 |
| 36031764 | Microscopic observation [Identifier] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.838 | 0 |
| 43054974 | Bacteria [Presence] in Prostatic fluid by Light microscopy | LOINC | TRUE |  | 0.836 | 0 |
| 3024850 | Microscopic observation [Identifier] in Urine by Acid fast stain | LOINC | TRUE |  | 0.835 | 6,820 |
| 3003745 | Microscopic observation [Identifier] in Urine by Gram stain | LOINC | TRUE |  | 0.834 | 545,280 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 0.833 | 282,360 |
| 3004261 | Microscopic observation [Identifier] in Urine by Dark field examination | LOINC | TRUE |  | 0.833 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.829 | 1,136,100 |
| 3041765 | Neutrophils [Presence] in Urine by Light microscopy | LOINC | TRUE |  | 0.829 | 2,250 |
| 40762098 | Lactate [Moles/volume] in Serum or Plasma --1 minute post XXX challenge | LOINC | TRUE | mmol/L | 0.829 | 0 |
| 3029288 | Lactate [Moles/volume] in Serum or Plasma --pre or post XXX challenge | LOINC | TRUE | mmol/L | 0.829 | 0 |
| 3028053 | Eosinophils [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.829 | 28,720 |
| 3029872 | Protein [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.828 | 1,383,240 |
| 3051303 | Mucus [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.828 | 1,335,990 |
| 40761538 | Microorganisms seen [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.828 | 0 |
| 37208988 | Haemoglobin presence in urine | SNOMED | TRUE |  | 0.825 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.824 | 267,200 |
| 1616736 | Protein/Creatinine Qualitative in Urine by Test strip | LOINC | TRUE |  | 0.824 | 0 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.821 | 5,911,060 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.820 | 0 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 3025255 | Bacteria [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.818 | 17,025,660 |
| 40757440 | Lactate/Pyruvate [Molar ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.818 | 3,820 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.817 | 0 |
| 3025472 | Microscopic observation [Identifier] in Body fluid by Wet preparation | LOINC | TRUE |  | 0.817 | 0 |
| 4212065 | Erythrocyte sedimentation rate measurement | SNOMED | TRUE |  | 0.816 | 9,435,020 |
| 434481 | Erythrocyte sedimentation rate - finding | SNOMED | TRUE |  | 0.808 | 0 |
| 43055060 | 4-Hydroxyphenyllactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.808 | 0 |
| 4098200 | Urine dipstick for leukocyte esterase | SNOMED | TRUE |  | 0.808 | 16,970 |
| 3010169 | Leukocyte esterase [Enzymatic activity/volume] in Leukocytes | LOINC | TRUE |  | 0.807 | 3,140 |
| 3015183 | Erythrocyte sedimentation rate [Velocity] in Red Blood Cells | LOINC | TRUE | mm/h | 0.804 | 20,843,310 |
| 3029287 | Urinalysis microscopic panel [#/volume] - Urine by Automated count | LOINC | TRUE |  | 0.803 | 131,020 |
| 3041668 | Urinalysis microscopic panel [#/area] - Urine sediment by Automated count | LOINC | TRUE |  | 0.802 | 69,690 |
| 3012113 | Leucine [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.802 | 0 |
| 3044014 | Lactate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.801 | 0 |
| 37208932 | Kt/V (clearance multiplied by time divided by volume) for haemodialysis | SNOMED | TRUE |  | 0.795 | 0 |
| 40759052 | Lactate [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.795 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.794 | 989,750 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.791 | 613,875,770 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.789 | 15,320 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.786 | 2,313,390 |
| 40761558 | Sulfites [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.784 | 0 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.777 | 0 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.773 | 1,890 |
| 37208931 | Kt/V (clearance multiplied by time divided by volume) by combined peritoneal dialysate and urine method | SNOMED | TRUE |  | 0.772 | 0 |
| 4016246 | Erythrocyte sedimentation rate, automated | SNOMED | TRUE |  | 0.771 | 24,936,950 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.758 | 15,180,960 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.756 | 2,670 |
| 4015181 | Erythrocyte sedimentation rate, non-automated | SNOMED | TRUE |  | 0.751 | 15,837,600 |
| 3013707 | Erythrocyte sedimentation rate [Velocity] in Red Blood Cells by Westergren method | LOINC | TRUE | mm/h | 0.746 | 9,827,300 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.745 | 237,200 |
| 4013851 | Erythrocyte sedimentation rate within reference range | SNOMED | TRUE |  | 0.744 | 0 |
| 4089853 | kt/V | SNOMED | TRUE |  | 0.733 | 0 |
| 4013526 | Erythrocyte sedimentation rate above reference range | SNOMED | TRUE |  | 0.722 | 2,573,400 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.719 | 0 |
| 3019251 | Erythrocyte sedimentation rate [Relative Velocity] in Red Blood Cells by Zetafuge | LOINC | TRUE |  | 0.717 | 1,150 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.694 | 0 |
| 4092506 | kt/V - log ratio | SNOMED | TRUE |  | 0.689 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.654 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.645 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.638 | 19,566,170 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.624 | 0 |
| 4090318 | kt/V - iteration | SNOMED | TRUE |  | 0.617 | 0 |
| 4271754 | Measure of dialysis | SNOMED | TRUE |  | 0.600 | 0 |
| 4166597 | Renal index | SNOMED | TRUE |  | 0.591 | 0 |
| 36304044 | Isotopic Tubular extraction rate/1.73 sq M [Volume Rate/Area] in Serum or Blood | LOINC | TRUE | mL/min | 0.591 | 0 |
| 40757510 | Cystatin C/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.584 | 0 |
| 3022673 | Creatinine [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.584 | 20,650 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2579 | ab-laktaat | mmol/l | mmol/l | 5664 | 2554 | 94% | name+unit+values | 0.9 | [0.6, 0.7, 0.9, 1, 1.1, 1.3, 1.6, 1.9, 2.7] | AM[0.5,1.6] | A[1688] |  |  | Laktaatti; -Laktaatti | Arterial blood |  | Lactate [Moles/volume] in Arterial blood |
| 2580 | ab-laktaat |  |  | 386 | 340 | 6% | name | 90.67 |  | AF[0.5,1.6] AM[0.5,1.6] | A[24] |  |  | Laktaatti; -Laktaatti | Arterial blood |  | Lactate [Moles/volume] in Arterial blood |
| 2581 | ab-laktaatti | mmol/l | mmol/l | 653 | 403 | 98% | name+unit+values | 0 | [0.6, 0.7, 0.8, 1, 1.1, 1.3, 1.6, 2, 3] |  | L[90];H[154] |  |  |  | Arterial blood |  | Lactate [Moles/volume] in Arterial blood |
| 2582 | ap-lakt | mmol/l | mmol/l | 1456 | 704 | 99% | name+unit+values | 0 | [0.7, 0.8, 0.97, 1.1, 1.3, 1.5, 1.8, 2.3, 3.2] | AF[0.5,1.6] AM[0.5,1.6] | A[539] |  |  |  |  |  | Lactate [Moles/volume] in Arterial plasma |
| 2583 | ap-laktaat | mmol/l | mmol/l | 49219 | 10416 | 99% | name+unit+values | 0.02 | [0.7, 0.8, 0.9, 1, 1.2, 1.3, 1.6, 1.9, 2.6] | AF[0.5,1.6] AM[0.5,1.6] MF[0.5,1.6] MM[0.5,1.6] | A[10523];L[126];H[2759] |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Arterial plasma |
| 2584 | ap-laktaat |  |  | 255 | 214 | 1% | name | 94.51 |  | AF[0.5,1.6] AM[0.5,1.6] | A[35];H[10] | ABOVE 14% |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Arterial plasma |
| 2585 | ap-laktaatti | mmol/l | mmol/l | 5262 | 2303 | 99% | name+unit+values | 0 | [0.6, 0.7, 0.8, 1, 1.1, 1.3, 1.5, 1.9, 2.9] | AF[0.5,1.6] AM[0.5,1.6] | N[2519];A[954];L[31];H[561] |  |  |  |  |  | Lactate [Moles/volume] in Arterial plasma |
| 2586 | b-lakt-vt | mmol/l | mmol/l | 25937 | 3575 | 100% | name+unit+values | 0 | [0.5, 0.6, 0.8, 0.9, 1, 1.2, 1.4, 1.7, 2.4] | AF[0.5,2.2] AM[0.5,2.2] MF[0.5,2.2] MM[0.5,2.2] | N[21660];L[1308];H[2969] |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 2587 | b-lakt-vt |  |  | 102 | 77 | 0% | name | 100 |  |  |  |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 2588 | b-laktaat | mmol/l | mmol/l | 348 | 266 | 49% | name+unit+values | 21.55 | [0.61, 0.71, 0.82, 0.93, 1.08, 1.22, 1.47, 1.89, 2.79] |  | N[11];A[58] |  | B -Laktaatti |  | Blood |  | Lactate [Moles/volume] in Blood |
| 2589 | b-laktaat |  |  | 360 | 324 | 51% | name | 100 |  |  | A[9] |  | B -Laktaatti |  | Blood |  | Lactate [Moles/volume] in Blood |
| 2590 | b-laktevt | mmol/l | mmol/l | 409 | 268 | 42% | name+unit+values | 0 | [0.74, 0.85, 1, 1.17, 1.35, 1.53, 1.77, 2.2, 2.88] |  | N[32];A[137] |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 2591 | b-laktevt |  |  | 572 | 370 | 58% | name+values | 1.57 | [0.72, 0.87, 1, 1.15, 1.33, 1.54, 1.74, 2.12, 2.85] |  | A[172] |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 2592 | b-pvkt-vt |  |  | 264 | 239 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC panel - Blood |
| 2593 | cb-laktaat | mmol/l | mmol/l | 12061 | 6482 | 98% | name+unit+values | 1.64 | [0.9, 1.1, 1.2, 1.4, 1.5, 1.7, 2, 2.3, 2.9] | AF[0.5,1.6] AM[0.5,1.6] MF[0.5,1.6] MM[0.5,1.6] | A[4919];H[252] |  |  | Laktaatti; -Laktaatti | Capillary blood |  | Lactate [Moles/volume] in Capillary blood |
| 2594 | cb-laktaat |  |  | 290 | 272 | 2% | name | 97.93 |  | AF[0.5,1.6] AM[0.5,1.6] | A[6] |  |  | Laktaatti; -Laktaatti | Capillary blood |  | Lactate [Moles/volume] in Capillary blood |
| 2595 | cp-laktaat | mmol/l | mmol/l | 301 | 140 | 96% | name+unit+values | 0 | [0.9, 1, 1.2, 1.3, 1.5, 1.7, 1.9, 2.3, 3.1] |  | A[11] |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Capillary plasma |
| 2596 | fp-laktaat | mmol/l | mmol/l | 308301 | 33918 | 99% | name+unit+values | 0.01 | [0.5, 0.7, 0.8, 0.9, 1, 1.2, 1.4, 1.7, 2.3] | AF[0.5,2.2] AM[0.5,2.2] MF[0.5,2.2] MM[0.5,2.2] | N[241598];A[4579];L[13925];H[30092];HH[11] |  | fP-Laktaatti |  | Fasting plasma |  | Lactate [Moles/volume] in Serum or Plasma --fasting |
| 2597 | fp-laktaat |  |  | 1661 | 854 | 1% | name | 100 |  | AF[0.5,2.2] AM[0.5,2.2] | N[1248];A[20] | BELOW <1% | fP-Laktaatti |  | Fasting plasma |  | Lactate [Moles/volume] in Serum or Plasma --fasting |
| 2598 | fp-laktaatti | mmol/l | mmol/l | 2461 | 1401 | 100% | name+unit+values | 0 | [0.8, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2.1, 2.7] | AF[0.5,2.2] AM[0.5,2.2] MM[0.5,2.2] | A[449] |  |  |  | Fasting plasma |  | Lactate [Moles/volume] in Serum or Plasma --fasting |
| 2599 | kt/v |  |  | 1964 | 191 | 100% | name+values | 0.36 | [1.15, 1.26, 1.32, 1.37, 1.42, 1.46, 1.51, 1.57, 1.64] |  |  |  |  |  |  |  | Kt/V [Ratio] |
| 2600 | li-laktaat | mmol/l | mmol/l | 4275 | 3525 | 92% | name+unit+values | 0.26 | [1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.2, 2.5, 3.3] | AF[0.6,2.7] AM[0.6,2.7] | N[295];A[503];H[16] |  | Li-Laktaatti |  | Cerebrospinal fluid |  | Lactate [Moles/volume] in Cerebral spinal fluid |
| 2601 | li-laktaat |  |  | 385 | 356 | 8% | name+values | 44.68 | [1.49, 1.6, 1.7, 1.9, 2, 2, 2, 2.2, 3] | AF[0.6,2.7] AM[0.6,2.7] | N[41];A[37] |  | Li-Laktaatti |  | Cerebrospinal fluid |  | Lactate [Moles/volume] in Cerebral spinal fluid |
| 2602 | mb-k-veka | mmol/l | mmol/l | 2503 | 51 | 96% | name+unit | 0 |  |  |  |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 2603 | mb-k-veka |  |  | 109 | 31 | 4% | name | 100 |  |  |  |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 2604 | mb-laktaat | mmol/l | mmol/l | 2454 | 51 | 94% | name+unit | 0 |  |  |  |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Blood |
| 2605 | mb-laktaat |  |  | 157 | 35 | 6% | name | 100 |  |  |  |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Blood |
| 2606 | mb-na-veka | mmol/l | mmol/l | 2502 | 51 | 96% | name+unit | 0 |  |  |  |  |  |  |  |  | Sodium [Moles/volume] in Blood |
| 2607 | mb-na-veka |  |  | 108 | 30 | 4% | name | 100 |  |  |  |  |  |  |  |  | Sodium [Moles/volume] in Blood |
| 2608 | p-gluveka | mmol/l | mmol/l | 1581 | 551 | 98% | name+unit+values | 0 | [4.7, 5.1, 5.4, 5.8, 6.2, 6.9, 7.8, 9.2, 12.1] |  |  |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 2609 | p-k-veka | mmol/l | mmol/l | 22018 | 7621 | 96% | name+unit+values | 0 | [3.5, 3.7, 3.8, 4, 4.1, 4.2, 4.3, 4.5, 4.8] | AF[3.3,4.8] AM[3.3,4.8] MF[3.3,4.8] MM[3.3,4.8] | A[3153] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 2610 | p-k-veka |  |  | 968 | 809 | 4% | name+values | 88.12 | [3.5, 3.8, 3.8, 3.9, 4, 4.1, 4.3, 4.5, 4.7] | AF[3.3,4.8] AM[3.3,4.8] | A[10] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 2611 | p-laktaat | mmol/l | mmol/l | 21538 | 7392 | 99% | name+unit+values | 0 | [0.7, 0.9, 1, 1.1, 1.3, 1.5, 1.7, 2.1, 2.7] | AF[0.6,2.4] AM[0.6,2.4] MF[0.6,2.4] MM[0.6,2.4] | A[2165];L[120];H[1017] |  |  | Laktaatti; -Laktaatti | Plasma |  | Lactate [Moles/volume] in Serum or Plasma |
| 2612 | p-laktaat |  |  | 119 | 102 | 1% | name | 58.82 |  | AF[0.6,2.4] AM[0.6,2.4] |  |  |  | Laktaatti; -Laktaatti | Plasma |  | Lactate [Moles/volume] in Serum or Plasma |
| 2613 | p-laktaatti | mmol/l | mmol/l | 18054 | 6560 | 100% | name+unit+values | 0 | [0.7, 0.9, 1, 1.1, 1.3, 1.5, 1.7, 2.1, 2.7] | AF[0.6,2.4] AM[0.6,2.4] MF[0.6,2.4] MM[0.6,2.4] | N[9440];A[1906];L[154];H[849] |  |  |  | Plasma |  | Lactate [Moles/volume] in Serum or Plasma |
| 2614 | p-lakveka | mmol/l | mmol/l | 1581 | 550 | 98% | name+unit+values | 0 | [0.9, 1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.1, 2.8] |  | A[290] |  |  |  | Plasma |  | Lactate [Moles/volume] in Serum or Plasma |
| 2615 | p-na-veka | mmol/l | mmol/l | 22020 | 7618 | 96% | name+unit+values | 0 | [133, 136, 137, 138, 139, 140, 141, 142, 144] | AF[137,144] AM[137,144] MF[137,144] MM[137,144] | A[7174] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 2616 | p-na-veka |  |  | 964 | 808 | 4% | name+values | 87.97 | [132, 136, 138, 139, 140, 141, 142, 142, 144] | AF[137,144] AM[137,144] MM[137,144] | A[35] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 2617 | p-neste-pika,p-k |  |  | 242 | 120 | 100% | name+values | 0.41 | [3.3, 3.6, 3.7, 3.8, 3.9, 4, 4.1, 4.3, 4.5] | AM[3.5,4.8] | N[198];L[35];H[9] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 2618 | p-neste-pika,p-krea |  |  | 238 | 118 | 100% | name+values | 0.42 | [58, 66, 72, 78, 86, 96, 110, 124, 180] | AM[60,100] | N[124];L[18];H[96] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 2619 | p-neste-pika,p-na |  |  | 243 | 120 | 100% | name+values | 0.41 | [130, 134, 137, 139, 140, 141, 142, 143, 144] | AM[137,144] | N[155];L[70];H[18] |  |  |  | Plasma | Native preparation | Sodium [Moles/volume] in Serum or Plasma |
| 2620 | p-t4v | pmol/l | pmol/l | 110932 | 30444 | 95% | name+unit+values | 0 | [12.6, 13.7, 14.5, 15.2, 15.9, 16.6, 17.4, 18.4, 20] | AF[11,22] AM[11,22] MF[11.4,21] MM[11.4,21] | N[630];A[1939];L[1526];LL[14];H[2842] |  |  |  | Plasma |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 2621 | p-t4v |  |  | 5757 | 4154 | 5% | name | 100 |  | AF[11,22] AM[11,22] | A[19] | ABOVE <1%, BELOW <1% |  |  | Plasma |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 2622 | pf-laktaat | mmol/l | mmol/l | 996 | 774 | 92% | name+unit+values | 0.8 | [1.22, 1.5, 1.8, 2.2, 2.7, 3.3, 4.16, 5.5, 8.14] |  | N[25];A[332];H[33] |  |  | Laktaatti; -Laktaatti | Pleural fluid |  | Lactate [Moles/volume] in Pleural fluid |
| 2623 | pf-laktaatti | mmol/l | mmol/l | 199 | 164 | 100% | name+unit+values | 0 | [1.2, 1.5, 1.7, 2.1, 2.6, 3.1, 3.9, 5.3, 7.3] |  | A[102] |  |  |  | Pleural fluid |  | Lactate [Moles/volume] in Pleural fluid |
| 2624 | pt-kt/v |  |  | 2375 | 150 | 100% | name+values | 4.17 | [1.18, 1.28, 1.32, 1.36, 1.39, 1.41, 1.45, 1.49, 1.53] |  | N[6];A[48] |  |  |  | Patient |  | Kt/V [Ratio] |
| 2625 | pt-kt/v1 |  |  | 6200 | 635 | 100% | name+values | 5.34 | [1.107, 1.28, 1.398, 1.487, 1.568, 1.655, 1.744, 1.853, 2.025] |  | N[1925] |  |  |  | Patient |  | Kt/V [Ratio] |
| 2626 | pt-tk-ekg |  |  | 522 | 354 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 12 lead EKG panel |
| 2627 | pt-tko-ekg |  |  | 1342 | 726 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 12 lead EKG panel |
| 2628 | s-laktaatti | mmol/l | mmol/l | 264 | 242 | 100% | name+unit+values | 0 | [1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.1, 2.4] | AF[0.5,2.2] AM[0.5,2.2] | N[224];H[40] |  |  |  | Serum |  | Lactate [Moles/volume] in Serum or Plasma |
| 2629 | s-sänka |  |  | 102 | 76 | 100% | name+values | 0 | [2, 2, 4, 5, 7, 8, 12, 15, 36] | AF[0,30] AM[0,25] | N[91];A[11] |  |  |  | Serum |  | Erythrocyte sedimentation rate |
| 2630 | s-t4v | pmol/l | pmol/l | 1087 | 647 | 100% | name+unit+values | 0 | [13, 13, 14, 14, 15, 16, 16, 17, 18] | AF[10.2,21] AM[10.2,21] MF[10.2,21] | A[37] |  |  |  | Serum |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 2631 | s-tk-äpkl |  |  | 523 | 404 | 100% | name | 100 |  |  | N[100] |  |  |  | Serum |  |  |
| 2632 | satks,haj |  |  | 1150 | 341 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2633 | sjukhus |  |  | 698 | 230 | 100% | name | 100 |  |  | N[698] |  |  |  |  |  |  |
| 2634 | sy-laktaat | mmol/l | mmol/l | 253 | 217 | 46% | name+unit+values | 1.58 | [2.8, 3.3, 3.8, 4.2, 4.6, 5.4, 6.3, 8.2, 11.6] |  | A[205] |  | Sy-Laktaatti |  | Synovial fluid |  | Lactate [Moles/volume] in Synovial fluid |
| 2635 | sy-laktaat |  |  | 300 | 256 | 54% | name | 92.33 |  |  | N[47];A[18] |  | Sy-Laktaatti |  | Synovial fluid |  | Lactate [Moles/volume] in Synovial fluid |
| 2636 | u-sakka |  |  | 2747 | 1892 | 100% | name | 100 |  |  | N[875] |  |  | Sakka | Urine |  | Urinalysis microscopic panel - Urine |
| 2637 | u-sakka,bakt |  |  | 330 | 195 | 100% | name | 80.91 |  |  |  | POS 69%, NEG 15% |  |  | Urine |  | Bacteria [Presence] in Urine sediment by Light microscopy |
| 2638 | u-sakka,epit |  |  | 1253 | 611 | 100% | name+values | 71.35 | [0, 0, 0, 0, 0, 0, 0, 1, 2] |  |  | NEG 1% |  |  | Urine |  | Epithelial cells [#/area] in Urine sediment by Microscopy high power field |
| 2639 | u-sakka,eryt | u/field | u/field | 1249 | 652 | 91% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 3, 7] | AF[0,2] AM[0,2] | N[59];H[27] |  |  |  | Urine |  | Erythrocytes [#/area] in Urine sediment by Microscopy high power field |
| 2640 | u-sakka,eryt |  |  | 121 | 84 | 9% | name | 100 |  | AF[0,2] AM[0,2] |  | ABOVE 47% |  |  | Urine |  | Erythrocytes [#/area] in Urine sediment by Microscopy high power field |
| 2641 | u-sakka,leuk | u/field | u/field | 1089 | 623 | 81% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 2, 5, 10] | AF[0,4] AM[0,4] | N[75];H[10] |  |  |  | Urine |  | Leukocytes [#/area] in Urine sediment by Microscopy high power field |
| 2642 | u-sakka,leuk |  |  | 261 | 141 | 19% | name | 100 |  | AF[0,4] AM[0,4] |  | ABOVE 55% |  |  | Urine |  | Leukocytes [#/area] in Urine sediment by Microscopy high power field |
| 2643 | u-sakka,lier |  |  | 367 | 231 | 100% | name+values | 5.72 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Urine |  | Casts [#/area] in Urine sediment by Microscopy low power field |
| 2644 | u-sakka,makrof |  |  | 367 | 231 | 100% | name+values | 4.63 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Urine |  | Macrophages [#/area] in Urine sediment by Microscopy high power field |
| 2645 | u-sakka,muuta |  |  | 456 | 299 | 100% | name+values | 25.88 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Urine |  | Microscopic observation [Identifier] in Urine sediment |
| 2646 | u-seul-pika,gluk |  |  | 286 | 175 | 100% | name | 95.45 |  |  |  | POS 10%, NEG 48% |  |  | Urine |  | Glucose [Presence] in Urine by Test strip |
| 2647 | u-seul-pika,ket |  |  | 285 | 175 | 100% | name | 95.09 |  |  |  | POS 10%, NEG 47% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 2648 | u-seul-pika,leuk |  |  | 289 | 176 | 100% | name | 81.31 |  |  |  | POS 40%, NEG 29% |  |  | Urine |  | Leukocyte esterase [Presence] in Urine by Test strip |
| 2649 | u-seul-pika,nitr |  |  | 288 | 176 | 100% | name | 100 |  |  |  | POS 10%, NEG 49% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 2650 | u-seul-pika,prot |  |  | 286 | 175 | 100% | name | 86.01 |  |  |  | POS 33%, NEG 31% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 2651 | u-seul-pika,veri |  |  | 285 | 175 | 100% | name | 84.56 |  |  |  | POS 41%, NEG 26% |  |  | Urine |  | Hemoglobin [Presence] in Urine by Test strip |
| 2652 | vb-laktaat | mmol/l | mmol/l | 17600 | 6205 | 96% | name+unit+values | 0.07 | [0.8, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2.1, 2.8] | AF[0.5,2.2] AM[0.5,2.2] MF[0.5,2.2] MM[0.5,2.2] | A[3058] |  |  | Laktaatti; -Laktaatti | Venous blood |  | Lactate [Moles/volume] in Venous blood |
| 2653 | vb-laktaat |  |  | 703 | 598 | 4% | name+values | 83.21 | [0.8, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2, 2.4] | AF[0.5,2.2] AM[0.5,2.2] | A[17] |  |  | Laktaatti; -Laktaatti | Venous blood |  | Lactate [Moles/volume] in Venous blood |
| 2654 | vp-laktaat | mmol/l | mmol/l | 10893 | 4607 | 98% | name+unit+values | 0 | [0.9, 1.1, 1.2, 1.3, 1.5, 1.7, 1.9, 2.3, 2.9] | AF[0.5,2.2] AM[0.5,2.2] MF[0.5,2.2] MM[0.5,2.2] | A[2203] |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Venous plasma |
| 2655 | vp-laktaat |  |  | 179 | 174 | 2% | name | 100 |  | AM[0.5,2.2] |  |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Venous plasma |

