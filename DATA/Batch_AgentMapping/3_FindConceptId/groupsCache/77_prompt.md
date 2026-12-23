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
Here is group 77.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 880,220 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3040209 | Creatinine [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3042602 | Urea [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3039815 | Urea [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3036525 | Urea [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 5,460 |
| 43534077 | Urea [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 1,086,630 |
| 43534100 | Urea [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3012898 | Urea [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 5,310 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3014594 | Urea [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3043203 | Urea [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3040661 | Urea [Moles/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 46235781 | Urea [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.968 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 3024045 | Urea nitrogen [Moles/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mmol/L | 0.962 | 0 |
| 3024641 | Urea nitrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.953 | 1,499,880 |
| 3042592 | Urea [Moles/volume] in 24 hour Dialysis fluid | LOINC | TRUE | mmol/L | 0.950 | 0 |
| 3018968 | Creatinine [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.949 | 0 |
| 40761979 | Urea [Mass/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mg/L | 0.948 | 0 |
| 3022243 | Creatinine [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.947 | 30,180 |
| 3011408 | Urea nitrogen [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.947 | 3,180 |
| 3015672 | Urea [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 40762632 | Urea nitrogen [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.941 | 57,380 |
| 3966666 | Urea [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.941 | 0 |
| 3038856 | Urea [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.938 | 0 |
| 3053158 | Urea [Moles/volume] in Dialysis fluid --overnight | LOINC | TRUE | mmol/L | 0.937 | 0 |
| 3011493 | Urea nitrogen [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.935 | 0 |
| 3034204 | Urea [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.933 | 2,687,660 |
| 44786739 | Urea [Moles/time] in 12 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.930 | 0 |
| 43534101 | Urea [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.928 | 0 |
| 40760504 | Urea [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.927 | 76,530 |
| 3034104 | Urea nitrogen [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.923 | 133,530 |
| 3038227 | Urea [Moles/time] in 24 hour Body fluid | LOINC | TRUE | mmol/(24.h) | 0.922 | 0 |
| 3050448 | Urea [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.922 | 60,520 |
| 40760500 | Urea [Mass/volume] in 24 hour Peritoneal dialysis fluid | LOINC | TRUE | mg/L | 0.920 | 0 |
| 3022164 | Urea nitrogen [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.918 | 35,780 |
| 1616911 | Urea [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | mmol/L | 0.916 | 0 |
| 3013067 | Urea nitrogen [Mass/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mg/L | 0.916 | 4,040 |
| 648165 | Urea [Measurement] in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.915 | 0 |
| 40762261 | Urea [Moles/time] in 24 hour Stool | LOINC | TRUE | mmol/(24.h) | 0.913 | 0 |
| 3040504 | Urea [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.913 | 0 |
| 3009810 | Urea [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.912 | 0 |
| 46236724 | Urea [Molar ratio] in Serum or Plasma --post dialysis/pre dialysis | LOINC | TRUE | 1 | 0.912 | 0 |
| 3046582 | Urea nitrogen [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.911 | 0 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.908 | 6,710 |
| 3006601 | Urea nitrogen [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.906 | 10,400 |
| 3044688 | Urea [Moles/volume] in Dialysis fluid --4 hour specimen | LOINC | TRUE | mmol/L | 0.906 | 0 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3044105 | Urea [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | mmol/L | 0.905 | 0 |
| 3005124 | Urea [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.904 | 0 |
| 21492445 | Urea nitrogen [Moles/volume] in Peritoneal dialysis fluid --overnight dwell | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 40760862 | Urea [Mass/volume] in Peritoneal dialysis fluid --overnight | LOINC | TRUE | mg/L | 0.899 | 0 |
| 645730 | Urea [Measurement] in Dialysis fluid | LOINC | FALSE |  | 0.898 | 0 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 1,900 |
| 3027219 | Urea nitrogen [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.893 | 4,791,570 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.893 | 17,660 |
| 3034734 | Urea [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.891 | 548,000 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3017250 | Creatinine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.884 | 35,760,710 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3013682 | Urea nitrogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.881 | 237,270,300 |
| 645941 | Urea [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 3040510 | Creatinine [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.879 | 0 |
| 3038830 | Creatinine [Moles/volume] in Urine --baseline | LOINC | TRUE | mmol/L | 0.878 | 0 |
| 3017457 | Urea nitrogen [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.878 | 1,051,020 |
| 3019930 | Urea nitrogen [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.875 | 32,980 |
| 645576 | Urea [Measurement] in Body fluid | LOINC | FALSE |  | 0.868 | 0 |
| 3004295 | Urea nitrogen [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.867 | 398,360,290 |
| 3045262 | Creatinine and Glomerular filtration rate.predicted panel - Serum, Plasma or Blood | LOINC | TRUE |  | 0.856 | 7,499,640 |
| 3007196 | Creatinine [Moles/volume] in Dialysis fluid | LOINC | TRUE | umol/L | 0.845 | 0 |
| 40762241 | Calcium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.843 | 0 |
| 40759093 | Phosphate [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.843 | 0 |
| 1616777 | Creatinine [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | umol/L | 0.839 | 0 |
| 3045558 | Creatinine [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | umol/L | 0.835 | 0 |
| 43055236 | Creatinine [Mass/volume] in Serum or Plasma --pre contrast | LOINC | TRUE | mg/L | 0.832 | 15,420 |
| 3039552 | Creatinine [Moles/volume] in Serum or Plasma --1 hour pre XXX challenge | LOINC | TRUE | umol/L | 0.830 | 0 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.821 | 655,680 |
| 1092102 | Creatine, guanidinoacetate and creatinine panel - Serum or Plasma | LOINC | TRUE |  | 0.820 | 0 |
| 36304157 | Cystatin C and Glomerular filtration rate by Cystatin C-based formula panel - Serum or Plasma | LOINC | TRUE |  | 0.808 | 21,760 |
| 21492524 | Creatine and guanidinoacetate panel - Serum or Plasma | LOINC | TRUE |  | 0.804 | 0 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.799 | 136,230 |
| 36032050 | Renal clearance and Renal plasma flow panel - Urine and Serum or Plasma | LOINC | TRUE |  | 0.777 | 0 |
| 36304718 | Metabolic panel.dialysis patient - Serum or Plasma | LOINC | TRUE |  | 0.757 | 0 |
| 1175526 | Iothalamate clearance panel - Urine and Serum or Plasma | LOINC | TRUE |  | 0.749 | 0 |
| 4010187 | Urea renal clearance | SNOMED | TRUE |  | 0.711 | 0 |
| 37208931 | Kt/V (clearance multiplied by time divided by volume) by combined peritoneal dialysate and urine method | SNOMED | TRUE |  | 0.702 | 0 |
| 37168962 | Urea molar concentration in dialysate | SNOMED | TRUE |  | 0.695 | 0 |
| 3040475 | Urea [Moles/time] in 24 hour Dialysis fluid | LOINC | TRUE | mmol/(24.h) | 0.693 | 0 |
| 3053019 | Urea nitrogen peritoneal dialysis clearance/1.73 sq M | LOINC | TRUE | mL/min | 0.692 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3399 | b-krea-pt | umol/l | umol/l | 568 | 460 | 82% | name+unit+values | 0 | [60, 69, 76, 84, 91, 98, 112, 129, 167] | AF[50,90] AM[60,100] | N[275];A[270] |  |  |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 3400 | b-krea-pt |  |  | 124 | 102 | 18% | name+values | 0.81 | [60, 69, 73, 80, 85, 92, 104, 121, 155] | AF[50,90] | N[78];A[46] |  |  |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 3401 | b-kreases | umol/l | umol/l | 446 | 142 | 97% | name+unit+values | 0 | [54, 64, 71, 78, 90, 101, 117, 139, 198] |  | A[241] |  |  |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 3402 | b-urea-vt | mmol/l | mmol/l | 1121 | 851 | 100% | name+unit+values | 0 | [3.6, 4.5, 5.3, 5.9, 6.6, 7.6, 8.8, 10.9, 15.1] |  | N[650];L[54];H[417] |  |  |  | Blood |  | Urea [Moles/volume] in Blood |
| 3403 | di-urea | mmol/l | mmol/l | 443 | 62 | 100% | name+unit+values | 0 | [8.7, 11.5, 13, 14.5, 16, 17, 18, 19.5, 22.4] |  |  |  | Di-Urea |  | Dialysis fluid |  | Urea [Moles/volume] in Dialysis fluid |
| 3404 | du-urea | mmol | mmol | 1272 | 516 | 59% | name+unit+values | 0.39 | [18, 32, 45, 59, 75, 95, 117, 147, 197] | AF[300,600] AM[300,600] | N[8];A[1010];L[47] |  | dU-Urea |  | 24-hour urine |  | Urea [Moles/time] in 24 hour Urine |
| 3405 | du-urea |  |  | 876 | 312 | 41% | name | 96.46 |  | AF[7.35,7.45] | N[21];A[9] |  | dU-Urea |  | 24-hour urine |  | Urea [Moles/time] in 24 hour Urine |
| 3406 | fp-urea | mmol/l | mmol/l | 140204 | 17885 | 98% | name+unit+values | 0.12 | [5, 6.9, 8.9, 11.3, 13.8, 16.3, 19, 22.3, 27.3] | AF[3.1,7.9] AM[3.5,8.1] MF[2.6,6.4] MM[3.2,8.1] | N[4005];A[95961];L[90];H[10596] |  | fP-Urea |  | Fasting plasma |  | Urea [Moles/volume] in Serum or Plasma --fasting |
| 3407 | fp-urea |  |  | 3149 | 1149 | 2% | name | 100 |  | AF[3.1,7.9] AM[3.5,8.1] | N[6];A[1348] | BELOW <1% | fP-Urea |  | Fasting plasma |  | Urea [Moles/volume] in Serum or Plasma --fasting |
| 3408 | fp-ureaed | mmol/l | mmol/l | 161 | 11 | 100% | name+unit | 0 |  |  |  |  |  |  | Fasting plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 3409 | fp-ureajd | mmol/l | mmol/l | 153 | 8 | 100% | name+unit | 0 |  |  |  |  |  |  | Fasting plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 3410 | fs-urea | mmol/l | mmol/l | 819 | 615 | 99% | name+unit+values | 0 | [3.8, 4.4, 4.8, 5.3, 5.7, 6.2, 6.9, 8.3, 12.7] | AF[3.1,7.9] AM[3.5,8.1] | N[246];A[30];L[18];H[163] |  | fS-Urea |  | Fasting serum |  | Urea [Moles/volume] in Serum or Plasma --fasting |
| 3411 | p-krea+gfr |  |  | 164 | 143 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Creatinine and Glomerular filtration rate panel - Serum or Plasma |
| 3412 | p-krea-pa | umol/l | umol/l | 349 | 263 | 100% | name+unit+values | 0 | [47, 54, 62, 67, 75, 85, 93, 112, 152] | AF[60,100] AM[60,100] | L[84];H[95] |  |  |  | Plasma | Long-term / prolonged | Creatinine [Moles/volume] in Serum or Plasma |
| 3413 | p-krea-pt | umol/l | umol/l | 530 | 309 | 100% | name+unit+values | 0 | [58, 67, 72, 77, 82, 89, 94, 102, 115] |  | A[121] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 3414 | p-krea. | umol/l | umol/l | 1719 | 861 | 100% | name+unit+values | 0 | [55, 62, 68, 72, 78, 85, 94, 107, 142] |  | A[525] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 3415 | p-kreaed | umol/l | umol/l | 227 | 11 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis |
| 3416 | p-kreahoi | umol/l | umol/l | 282 | 229 | 100% | name+unit+values | 0 | [51, 60, 68, 73, 82, 93, 102, 121, 170] |  | A[125] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 3417 | p-kreajd | umol/l | umol/l | 153 | 8 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma --post dialysis |
| 3418 | p-kreap | umol/l | umol/l | 344 | 109 | 100% | name+unit+values | 0 | [49, 58, 64, 72, 78, 84, 98, 112, 151] | AF[50,90] AM[60,100] | N[193];L[46];H[105] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 3419 | p-urea | mmol/l | mmol/l | 184105 | 25109 | 100% | name+unit+values | 0 | [4.2, 5.6, 7, 8.7, 10.9, 13.4, 16.4, 20, 25.3] | AF[3.1,7.9] AM[3.5,8.1] MF[2.6,5.9] MM[3,5.9] | N[23248];A[71032];L[2311];H[53503];HH[22] |  | P -Urea |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma |
| 3420 | p-urea |  |  | 821 | 611 | 0% | name | 100 |  | AF[2.6,6.4] AM[3.5,8.1] MF[3,5.9] MM[3,5.9] | N[240];A[84];L[199] | BELOW 39% | P -Urea |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma |
| 3421 | p-urea-de | mmol/l | mmol/l | 1912 | 94 | 98% | name+unit+values | 0 | [13.3, 15.3, 16.7, 18, 19.1, 20.3, 21.6, 23.3, 25.9] |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 3422 | p-urea-dj | mmol/l | mmol/l | 7790 | 711 | 97% | name+unit+values | 0.01 | [2.8, 3.4, 3.8, 4.3, 4.8, 5.3, 5.8, 6.6, 8.2] |  | N[1932] |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 3423 | p-urea-dj |  |  | 245 | 143 | 3% | name | 66.53 |  |  | N[57] | BELOW 38% |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 3424 | p-urea-ed | mmol/l | mmol/l | 745 | 83 | 90% | name+unit+values | 0 | [12.7, 14.8, 16.1, 17.5, 18.7, 20.2, 21.7, 23.2, 25.1] |  | A[168] |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 3425 | p-urea-jd | mmol/l | mmol/l | 711 | 82 | 89% | name+unit+values | 0 | [3, 3.5, 4, 4.4, 4.7, 5.2, 5.9, 6.6, 8] |  | A[37] |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 3426 | p-ureaed | mmol/l | mmol/l | 233 | 35 | 90% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 3427 | p-ureajd | mmol/l | mmol/l | 213 | 34 | 89% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 3428 | pd-urea | mmol/l | mmol/l | 969 | 166 | 93% | name+unit+values | 0.52 | [8.6, 12.3, 14.1, 15.8, 17.3, 19, 20.8, 22.5, 25.4] |  | N[96] |  | Pd-Urea |  | Peritoneal dialysis fluid |  | Urea [Moles/volume] in Peritoneal dialysis fluid |
| 3429 | pt-ureaind |  |  | 790 | 85 | 100% | name+values | 11.39 | [1.2, 1.3, 1.4, 1.4, 1.5, 1.5, 1.6, 1.6, 1.6] |  |  |  |  |  | Patient |  | Urea Kt/V |
| 3430 | se-urea | mmol/l | mmol/l | 511 | 113 | 93% | name+unit+values | 0 | [3.2, 7.5, 9.9, 11.7, 13.2, 14.9, 16.7, 19.3, 22.3] |  | N[17] |  | Se-Urea |  | Secretion |  | Urea [Moles/volume] in Body fluid |
| 3431 | u-kreahu |  |  | 197 | 131 | 91% | name | 100 |  |  | N[15] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 3432 | u-kreahuu | mmol/l | mmol/l | 213 | 84 | 88% | name+unit+values | 0 | [2, 3, 4.2, 7.2, 8.9, 10.7, 13.5, 16, 19.8] | AF[2,] | N[47];A[21] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 3433 | u-kreat | mmol/l | mmol/l | 2905 | 1917 | 99% | name+unit+values | 0 | [3.6, 4.5, 5.4, 6.2, 7.1, 8.1, 9.4, 11.3, 14] |  | N[2905] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 3434 | u-urea | mmol/l | mmol/l | 768 | 476 | 91% | name+unit+values | 0.65 | [64, 79, 98, 117, 141, 175, 219, 280, 356] |  | N[35] |  | U -Urea |  | Urine |  | Urea [Moles/volume] in Urine |
| 3435 | vb-urea-vt |  |  | 172 | 142 | 100% | name+values | 0 | [3.7, 4.4, 5.3, 5.9, 6.7, 7.4, 8.8, 9.8, 13.9] |  |  |  |  |  | Venous blood |  | Urea [Moles/volume] in Venous blood |

