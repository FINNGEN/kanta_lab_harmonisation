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
Here is group 276.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 6,801,420 |
| 3030467 | Casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 1.000 | 211,150 |
| 3016701 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mmol/L | 1.000 | 13,640 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 2,402,890 |
| 3035999 | Lactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 1.000 | 16,790 |
| 3023383 | Lactate [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3037167 | Microscopic observation [Identifier] in Specimen by Gram stain | LOINC | TRUE |  | 1.000 | 9,176,750 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3019047 | Glucose [Moles/volume] in Serum or Plasma --2.5 hours post dose glucose | LOINC | TRUE | mmol/L | 0.971 | 0 |
| 3034101 | Glucose [Moles/volume] in Serum or Plasma --2.6 hours post dose glucose | LOINC | TRUE | mmol/L | 0.970 | 0 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3006520 | Glucose [Moles/volume] in Serum or Plasma --2.3 hours post dose glucose | LOINC | TRUE | mmol/L | 0.965 | 0 |
| 3012413 | Glucose [Moles/volume] in Serum or Plasma --2 hours post meal | LOINC | TRUE | mmol/L | 0.955 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.955 | 0 |
| 3015024 | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | mmol/L | 0.949 | 14,270 |
| 40757389 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose insulin IV | LOINC | TRUE | mmol/L | 0.948 | 0 |
| 3009154 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 100 g glucose PO | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 3026300 | Glucose [Mass/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mg/L | 0.947 | 435,380 |
| 3017538 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 75 g glucose PO | LOINC | TRUE | mmol/L | 0.946 | 17,160 |
| 3011565 | Microscopic observation [Identifier] in Tissue by Gram stain | LOINC | TRUE |  | 0.938 | 20,150 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.931 | 0 |
| 3032172 | Bacteria [Presence] in Urine by Automated | LOINC | TRUE |  | 0.925 | 2,897,760 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.920 | 1,504,690 |
| 36305203 | Microscopic observation [Identifier] in Blood by Gram stain | LOINC | TRUE |  | 0.919 | 416,560 |
| 3025022 | Lactate [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.917 | 4,620 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 19,578,100 |
| 3040757 | Calcium [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3000556 | Microscopic observation [Identifier] in Aspirate by Gram stain | LOINC | TRUE |  | 0.912 | 2,390 |
| 3045874 | Casts [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.911 | 221,840 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.911 | 622,780 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 36305247 | Microscopic observation [Identifier] in Isolate by Gram stain | LOINC | TRUE |  | 0.909 | 0 |
| 44816931 | D-Lactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.909 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.907 | 102,780 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.906 | 164,060 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 3006906 | Calcium [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.904 | 385,861,400 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 1,440,160 |
| 3031040 | Bacteria [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.903 | 2,363,030 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 836,870 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.902 | 4,651,140 |
| 3042469 | Glucose [Moles/volume] in Serum or Plasma --pre-meal | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3019029 | Microscopic observation [Identifier] in Pus by Gram stain | LOINC | TRUE |  | 0.902 | 0 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 3027003 | Microscopic observation [Identifier] in Body fluid by Gram stain | LOINC | TRUE |  | 0.899 | 72,150 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.895 | 30,130 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.894 | 7,220 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 40762125 | Lactate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.893 | 489,350 |
| 3025346 | Microscopic observation [Identifier] in Bronchial specimen by Gram stain | LOINC | TRUE |  | 0.893 | 931,410 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.890 | 2,422,920 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.890 | 28,332,170 |
| 3048285 | Microscopic observation [Identifier] in Genital specimen by Gram stain | LOINC | TRUE |  | 0.890 | 0 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 3048522 | Glucose [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 43055039 | Microscopic observation [Identifier] in Anal by Gram stain | LOINC | TRUE |  | 0.887 | 0 |
| 46236950 | Fasting glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.885 | 0 |
| 3005162 | Calcium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 5,232,020 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.885 | 0 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 0.877 | 197,850 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 40759053 | Lactate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 1092178 | Bacteria [Presence] in Urine by Computer assisted method | LOINC | TRUE |  | 0.874 | 0 |
| 3009179 | Lactate [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.872 | 0 |
| 3013806 | Calcium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.870 | 30,270 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.868 | 144,830 |
| 3028923 | Bacteria [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.868 | 6,735,360 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 21491346 | Pathologic casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.867 | 0 |
| 3043948 | Calcium [Moles/volume] in Serum or Plasma --pre XXX challenge | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3032543 | Calcium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.857 | 0 |
| 3004064 | Calcium [Moles/volume] corrected for total protein in Serum or Plasma | LOINC | TRUE | mmol/L | 0.857 | 439,500 |
| 3020059 | Calcium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.855 | 2,606,180 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 37169118 | Lactate molar concentration in CSF | SNOMED | TRUE |  | 0.853 | 0 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 3030981 | Hyaline casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.840 | 813,770 |
| 3009015 | Lactate [Moles/volume] in Synovial fluid | LOINC | TRUE | mmol/L | 0.837 | 0 |
| 3040799 | Casts [Presence] in Urine by Automated | LOINC | TRUE |  | 0.830 | 31,820 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 3041694 | Casts type not specified [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.828 | 0 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.827 | 0 |
| 42868504 | Streptococcus sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.826 | 17,280 |
| 36304419 | Bacteria [Presence] in Urine | LOINC | TRUE |  | 0.825 | 560,830 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 42868507 | Staphylococcus haemolyticus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.822 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.822 | 6,953,000 |
| 40757440 | Lactate/Pyruvate [Molar ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.818 | 3,820 |
| 42868509 | Bacteroides fragilis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.818 | 0 |
| 1469831 | Hyaline casts [#/volume] in Urine sediment by Automated count | LOINC | TRUE | 10*6/L | 0.817 | 0 |
| 1002190 | Gram negative blood culture panel by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.817 | 0 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 37021439 | Staphylococcus sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.813 | 2,910 |
| 3041130 | Mixed cellular casts [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.812 | 0 |
| 21491345 | Pathologic casts [#/area] in Urine by Automated count | LOINC | TRUE | /[HPF] | 0.812 | 0 |
| 42868508 | Klebsiella oxytoca DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.812 | 17,460 |
| 3040501 | WBC casts [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.811 | 0 |
| 42868505 | Staphylococcus sp.coagulase negative DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.810 | 0 |
| 1001735 | Bacteroides fragilis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.809 | 6,430 |
| 43055060 | 4-Hydroxyphenyllactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.808 | 0 |
| 37019807 | Bacillus cereus group DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.806 | 0 |
| 37019695 | Gram positive blood culture panel by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.806 | 0 |
| 1092182 | Bacteria [Presence] in Urine sediment by Microscopy | LOINC | TRUE |  | 0.802 | 0 |
| 3012113 | Leucine [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.802 | 0 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.796 | 0 |
| 1988166 | Bacteria [Presence] in Body fluid by Automated | LOINC | TRUE |  | 0.790 | 0 |
| 645382 | Bacteria [Measurement] in Urine | LOINC | FALSE |  | 0.787 | 0 |
| 1989010 | Bacilliform bacteria [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.782 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11919 | b-bakteeri,jatkotutkimus,nho |  |  | 381 | 309 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Bacteria identified in Blood by NAA with probe detection |
| 11920 | b-laktaatti,päivystystutkimus | mmol/l | mmol/l | 13581 | 3850 | 99% | name+unit+values | 0 | [0.6, 0.7, 0.9, 1, 1.1, 1.3, 1.6, 2, 2.8] | AF[0.5,1.7] AM[0.5,1.7] | N[2891];A[2449];L[83];H[1116] |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 11921 | bakteeri,värjäys(sisältyytutkimukseen3491) |  |  | 321 | 196 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Gram stain |
| 11922 | crp,pikaquikread | mg/l | mg/l | 122 | 65 | 66% | name+unit+values | 0 | [2, 4, 7, 9, 17, 28, 39, 63, 94] | AF[,5] AM[,5] | N[32];H[90] |  |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 11923 | crppikatutkimusoma | mg/l | mg/l | 159 | 123 | 78% | name+unit+values | 0 | [5, 5, 5, 6, 8, 10, 13, 20, 42] |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 11924 | fp-gluk0,osatutk. |  |  | 157 | 128 | 100% | name+values | 0.64 | [4.6, 4.8, 5, 5.2, 5.4, 5.7, 6, 6.3, 6.8] |  | N[157] |  |  |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 11925 | kalium,pikatutkimus |  |  | 264 | 156 | 100% | name+values | 0.38 | [3.4, 3.7, 3.8, 3.8, 3.9, 4, 4.1, 4.2, 4.4] |  | L[27] |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 11926 | kalium,verikaasuosatutk. | mmol/l | mmol/l | 284 | 118 | 94% | name+unit+values | 0 | [3.6, 3.8, 3.9, 4.1, 4.2, 4.3, 4.5, 4.8, 5.1] |  | A[61] |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 11927 | kalsium,osatutkimus(p-ca) | mmol/l | mmol/l | 167 | 140 | 100% | name+unit+values | 0 | [2.26, 2.3, 2.32, 2.34, 2.37, 2.38, 2.41, 2.43, 2.47] | AF[2.15,2.51] AM[2.15,2.51] | N[156];A[11] |  |  |  |  |  | Calcium [Moles/volume] in Serum or Plasma |
| 11928 | laktaatti,päivystystutkimus,verestä | mmol/l | mmol/l | 575 | 153 | 100% | name+unit+values | 0 | [0.7, 0.8, 1, 1.1, 1.4, 1.7, 2, 2.4, 3.2] |  | A[231] |  |  |  |  |  | Lactate [Moles/volume] in Blood |
| 11929 | li-laktaatti,päivystystutkimus | mmol/l | mmol/l | 113 | 84 | 100% | name+unit+values | 0 | [1.4, 1.5, 1.6, 1.8, 2, 2.2, 2.5, 2.9, 3.8] |  | N[36];A[11];H[14] |  |  |  | Cerebrospinal fluid |  | Lactate [Moles/volume] in Cerebral spinal fluid |
| 11930 | likvorivaraputki |  |  | 185 | 93 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 11931 | natrium,pikatutkimus |  |  | 265 | 157 | 100% | name+values | 0 | [134, 136, 138, 139, 140, 140, 141, 142, 142] |  | L[54] |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 11932 | natrium,verikaasuosatutk. | mmol/l | mmol/l | 286 | 118 | 95% | name+unit+values | 0 | [134, 135, 137, 138, 139, 139, 140, 141, 143] |  | A[85] |  |  |  |  |  | Sodium [Moles/volume] in Blood |
| 11933 | p-gluk120,osatutk. |  |  | 157 | 128 | 100% | name+values | 1.91 | [5, 5.6, 6, 6.3, 6.9, 7.3, 8, 9.1, 10.5] |  | N[157] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 11934 | p-kalium,pikatutkimus | mmol/l | mmol/l | 192 | 158 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.5] |  | N[156];L[14] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 11935 | p-natrium,pikatutkimus | mmol/l | mmol/l | 191 | 158 | 100% | name+unit+values | 0 | [137, 138, 139, 140, 140, 141, 142, 142, 143] |  | N[154];L[14] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 11936 | pf-laktaatti,päivystystutkimus | mmol/l | mmol/l | 179 | 142 | 100% | name+unit+values | 0 | [1.1, 1.2, 1.4, 1.7, 2.2, 2.9, 3.6, 4.7, 8] |  | N[26];A[30];H[55] |  |  |  | Pleural fluid |  | Lactate [Moles/volume] in Pleural fluid |
| 11937 | u-bakteeritosatutkuf1000 |  |  | 154 | 109 | 100% | name | 100 |  |  | N[49];A[9] | NEG 82% |  |  | Urine |  | Bacteria [Presence] in Urine by Automated count |
| 11938 | u-lieriöt,osatutkuf1000 | e6/l | e6/l | 145 | 108 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.1, 0.13, 0.4] |  | N[49] |  |  |  | Urine |  | Casts [#/volume] in Urine by Automated count |

