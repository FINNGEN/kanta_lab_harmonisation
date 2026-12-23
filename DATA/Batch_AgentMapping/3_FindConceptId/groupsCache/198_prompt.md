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
Here is group 198.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3027923 | C peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 25,620 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 6,801,420 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 394,272,380 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3013742 | Prealbumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,829,810 |
| 3046279 | Procalcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 3,378,780 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 79,800 |
| 3021614 | Rheumatoid factor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 3,621,630 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3026101 | Triglyceride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 1.000 | 11,160 |
| 3042010 | Triglyceride [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3025839 | Triglyceride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,225,460 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 16,525,740 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 1.000 | 1,516,890 |
| 3026493 | Urate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,228,620 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.971 | 1,614,860 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 2,507,330 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.957 | 0 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.955 | 1,125,480 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.952 | 38,655,570 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.949 | 2,326,960 |
| 3034207 | Triglyceride [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 0.947 | 17,880 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.944 | 3,073,020 |
| 3010084 | C peptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.944 | 510,920 |
| 3030625 | Rheumatoid factor IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 37,100 |
| 3019038 | Triglyceride [Moles/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mmol/L | 0.937 | 0 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.933 | 0 |
| 3000637 | Triglyceride [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.933 | 9,859,270 |
| 3014702 | Chromogranin A [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.932 | 26,030 |
| 3022632 | Rheumatoid factor IgM [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.931 | 53,760 |
| 3032836 | C peptide [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | nmol/L | 0.931 | 0 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 1,509,540 |
| 44817130 | Procalcitonin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.929 | 412,750 |
| 1988947 | Procalcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.927 | 0 |
| 3022192 | Triglyceride [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 122,062,100 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.925 | 0 |
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.925 | 3,139,390 |
| 3015688 | Rheumatoid factor [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.924 | 38,810 |
| 648404 | Procalcitonin [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.922 | 0 |
| 42529228 | Prolactin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*-3.[iU]/L | 0.922 | 0 |
| 3037556 | Urate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.921 | 38,093,470 |
| 3017925 | Prealbumin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.918 | 57,440 |
| 3024763 | Rheumatoid factor [Units/volume] in Serum by Nephelometry | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 199,410 |
| 1091917 | Rheumatoid factor [Units/volume] in Specimen | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 0 |
| 3044974 | Prealbumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | mg/L | 0.916 | 6,780 |
| 3040757 | Calcium [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.910 | 0 |
| 46237024 | Prealbumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3030808 | C peptide [Moles/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | nmol/L | 0.907 | 0 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.906 | 0 |
| 649327 | Procalcitonin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.905 | 0 |
| 3030298 | C peptide [Moles/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3006906 | Calcium [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.904 | 385,861,400 |
| 3029605 | C peptide [Moles/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 3050769 | C peptide [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 1,440,160 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.902 | 11,465,700 |
| 3030208 | C peptide [Moles/volume] in Serum or Plasma --7th specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 3029593 | C peptide [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 40759040 | C peptide [Moles/volume] in Serum or Plasma --post meal | LOINC | TRUE | nmol/L | 0.901 | 0 |
| 3030930 | Rheumatoid factor IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 43,860 |
| 42868436 | Triglyceride [Moles/volume] in Pericardial fluid | LOINC | TRUE | mmol/L | 0.900 | 0 |
| 44816844 | Macroprolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.899 | 0 |
| 3038920 | Triglyceride in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 1,410 |
| 647466 | Prealbumin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.896 | 0 |
| 3016102 | Rheumatoid factor IgM [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 58,790 |
| 3003095 | Rheumatoid factor [Units/volume] in Synovial fluid | LOINC | TRUE | 10*3.[iU]/L | 0.892 | 0 |
| 42868692 | Triglyceride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.892 | 54,410 |
| 40769427 | Triglyceride [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.891 | 0 |
| 3020189 | Cholesterol in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.891 | 9,530 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.889 | 0 |
| 3023800 | Rheumatoid factor [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 3,200 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.888 | 58,160 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.888 | 6,720,790 |
| 3012789 | Triglyceride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.887 | 7,410 |
| 3028566 | Urate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.886 | 0 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 3005162 | Calcium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 5,232,020 |
| 3050630 | Triglyceride in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.883 | 0 |
| 3022976 | Prolactin [Units/volume] in Serum or Plasma by 3rd IS | LOINC | TRUE |  | 0.882 | 0 |
| 3000067 | Parathyrin.intact [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.881 | 4,824,320 |
| 3005561 | Cholesterol in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.881 | 0 |
| 37170634 | Triglyceride molar concentration in body fluid | SNOMED | TRUE |  | 0.881 | 0 |
| 3002590 | Prealbumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.880 | 8,740 |
| 646651 | Prolactin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 3013678 | Triglyceride [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.879 | 4,620 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.878 | 15,852,820 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3006407 | Chromogranin A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.875 | 65,850 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.875 | 9,380 |
| 3015481 | Prolactin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.874 | 97,750 |
| 37161966 | Procalcitonin mass concentration in serum | SNOMED | TRUE |  | 0.874 | 0 |
| 3027874 | Urate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.874 | 27,490 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.873 | 34,820 |
| 3039084 | Triglyceride [Moles/volume] in Synovial fluid | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3001693 | Parathyrin.N-terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.871 | 5,420 |
| 647936 | Urate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.870 | 0 |
| 3013806 | Calcium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.870 | 30,270 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3033973 | Parathyrin.intact [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.869 | 2,330 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3037534 | Parathyrin related protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.867 | 32,160 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 36303871 | Troponin T.cardiac panel - Serum or Plasma by High sensitivity method | LOINC | TRUE |  | 0.866 | 0 |
| 37168951 | Procalcitonin mass concentration in plasma | SNOMED | TRUE |  | 0.866 | 0 |
| 3043948 | Calcium [Moles/volume] in Serum or Plasma --pre XXX challenge | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 3002863 | Parathyrin.mid molecule [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.864 | 0 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.864 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 40759253 | Cholesterol in HDL 2a [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.861 | 1,620 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3039522 | Prealbumin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.860 | 0 |
| 3005063 | Parathyrin.C-terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.860 | 16,820 |
| 3007070 | Cholesterol in HDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.859 | 120,196,300 |
| 3008520 | Urate [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.858 | 1,860 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.858 | 118,510 |
| 3040324 | Triglyceride in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.858 | 0 |
| 3032543 | Calcium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.857 | 0 |
| 3004064 | Calcium [Moles/volume] corrected for total protein in Serum or Plasma | LOINC | TRUE | mmol/L | 0.857 | 439,500 |
| 3027114 | Cholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.856 | 125,403,880 |
| 3020059 | Calcium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.855 | 2,606,180 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 3050084 | Parathyrin [Mass/volume] in Serum or Plasma --pre dose calcium | LOINC | TRUE | ng/L | 0.853 | 0 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 40759254 | Cholesterol in HDL 2b [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.852 | 0 |
| 40757504 | Cholesterol.non-esterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.851 | 0 |
| 3029044 | Parathyrin.intact [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ng/L | 0.851 | 0 |
| 3044624 | von Willebrand factor (vWf) cleaving protease [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.850 | 3,010 |
| 3033670 | Parathyrin related protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.849 | 75,230 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.849 | 4,788,950 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.848 | 246,772,240 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.847 | 544,340 |
| 40761952 | Parathyrin.intact [Mass/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | ng/L | 0.846 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.845 | 0 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.845 | 78,560 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.844 | 2,453,870 |
| 3020287 | Protein C actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.844 | 80,090 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.842 | 28,650 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.841 | 534,400 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.838 | 350,670 |
| 3009237 | Chromogranin A [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.838 | 7,790 |
| 42868678 | Cholesterol non HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.838 | 483,670 |
| 3029791 | Prealbumin [Mass/volume] in Cord blood | LOINC | TRUE | mg/L | 0.838 | 0 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.838 | 3,110,520 |
| 3042272 | von Willebrand factor (vWf) cleaving protease actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.838 | 5,640 |
| 646959 | Rheumatoid factor [Measurement] in Serum | LOINC | FALSE |  | 0.835 | 0 |
| 645212 | Chromogranin A [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.835 | 0 |
| 44787075 | Cholestanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.834 | 0 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.834 | 1,267,800 |
| 3012713 | Urate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.833 | 0 |
| 37151702 | Chromogranin A molar concentration in serum | SNOMED | TRUE |  | 0.833 | 0 |
| 1617530 | von Willebrand factor (vWf) cleaving protease actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.832 | 5,100 |
| 3010989 | Calcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.830 | 111,180 |
| 3042301 | Urate [Moles/volume] in Synovial fluid | LOINC | TRUE | umol/L | 0.828 | 0 |
| 21491327 | Allopurinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 0 |
| 3023386 | Triglyceride [Mass/volume] in Peritoneal fluid | LOINC | TRUE | mg/L | 0.827 | 13,990 |
| 37473900 | Chromogranin A mass concentration in serum | SNOMED | FALSE |  | 0.824 | 0 |
| 40757500 | Chloride [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.821 | 6,590 |
| 37393614 | Protein C level | SNOMED | TRUE |  | 0.818 | 24,840 |
| 37172763 | Chromogranin A molar concentration in plasma | SNOMED | TRUE |  | 0.818 | 0 |
| 3045206 | von Willebrand factor (vWf) cleaving protease inhibitor [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.818 | 1,050 |
| 3037384 | Protein C actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.814 | 29,520 |
| 37170413 | Prealbumin molar concentration in serum | SNOMED | TRUE |  | 0.810 | 0 |
| 40762332 | Chromogranin A [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.805 | 0 |
| 3007399 | Protein C Ag [Mass/volume] in Platelet poor plasma | LOINC | TRUE |  | 0.798 | 1,930 |
| 37172551 | Protein C arbitrary concentration in plasma | SNOMED | TRUE |  | 0.796 | 0 |
| 3965143 | Calprotectin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.795 | 0 |
| 3002022 | Protein C Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.794 | 40,750 |
| 3042349 | von Willebrand factor (vWf) cleaving protease inhibitor [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.793 | 1,670 |
| 3041066 | Chromogranin A [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.792 | 0 |
| 37163397 | Chromogranin B molar concentration in serum | SNOMED | TRUE |  | 0.790 | 0 |
| 3029242 | Protein C/Coagulation factor X [Mass Ratio] in Platelet poor plasma | LOINC | TRUE |  | 0.775 | 0 |
| 3018840 | Calcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.774 | 0 |
| 1002334 | von Willebrand factor (vWf) cleaving protease activity [Enzymatic activity/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.U/L | 0.766 | 0 |
| 3020665 | Protein C [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[iU]/L | 0.764 | 28,310 |
| 3003296 | Protein C cofactor [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.759 | 0 |
| 44816700 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay --immediately after 1:1 addition of normal plasma | LOINC | TRUE | % | 0.723 | 0 |
| 3036035 | von Willebrand factor (vWf) Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.718 | 49,160 |
| 37174018 | von Willebrand factor arbitrary concentration in plasma | SNOMED | TRUE |  | 0.718 | 0 |
| 40770918 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.714 | 6,870 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8678 | -trigly | mmol/l | mmol/l | 234 | 183 | 91% | name+unit+values | 0 | [0.27, 0.44, 0.63, 0.87, 1.11, 1.34, 1.97, 3.36, 5.75] |  | N[86] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 8679 | c-peptidi,plasmasta | nmol/l | nmol/l | 342 | 222 | 98% | name+unit+values | 0 | [0.48, 0.61, 0.75, 0.95, 1.26, 1.59, 1.79, 2.2, 2.87] |  |  |  |  |  |  |  | C peptide [Moles/volume] in Serum or Plasma |
| 8680 | fp-trigly | mmol/l | mmol/l | 1397666 | 350744 | 99% | name+unit+values | 0 | [0.7, 0.83, 0.96, 1.1, 1.21, 1.4, 1.6, 1.9, 2.42] | AF[0.45,1.7] AM[0.45,1.7] MF[0.3,1.7] MM[0.31,1.7] | N[257025];A[158847];AA[14];L[107];H[76611] |  | fP-Triglyseridit |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 8681 | fp-trigly |  |  | 19123 | 15715 | 1% | name | 100 |  | AF[,1.7] AM[,1.7] | N[653];A[811];H[9] | ABOVE <1% | fP-Triglyseridit |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 8682 | fp-triglyseridit | mmol/l | mmol/l | 27146 | 17082 | 99% | name+unit+values | 0 | [0.69, 0.83, 0.95, 1.08, 1.21, 1.36, 1.55, 1.82, 2.3] | AF[,1.7] AM[,1.7] | N[2609];A[5590];H[837] |  |  |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 8683 | fp-triglyseridit |  |  | 338 | 239 | 1% | name | 97.63 |  | AF[,1.7] AM[,1.7] |  |  |  |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 8684 | fp-triglyseridit,plasmasta,paastotilassa | mmol/l | mmol/l | 217 | 154 | 100% | name+unit+values | 0 | [0.77, 0.9, 1, 1.08, 1.16, 1.27, 1.45, 1.67, 1.96] | AF[,1.7] AM[,1.7] | N[172];A[22] |  |  |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 8685 | fp-triglyseriditplasmasta | mmol/l | mmol/l | 1454 | 751 | 100% | name+unit+values | 0 | [0.5, 0.61, 0.72, 0.8, 0.98, 1.1, 1.3, 1.55, 2.07] |  | N[1237];A[217] |  |  |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 8686 | fs-trigly | mmol/l | mmol/l | 283728 | 117110 | 100% | name+unit+values | 0 | [0.69, 0.83, 0.97, 1.1, 1.26, 1.43, 1.66, 1.99, 2.55] | AF[,2] AM[,2] MF[,1.7] MM[,2] | N[62431];A[3709];H[59326] |  | fS-Triglyseridit |  | Fasting serum |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 8687 | fs-trigly |  |  | 829 | 719 | 0% | name | 100 |  | AF[,2] AM[,2] | N[61];H[11] | ABOVE 13% | fS-Triglyseridit |  | Fasting serum |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 8688 | fs-triglyseridit | mmol/l | mmol/l | 3446 | 2497 | 99% | name+unit+values | 0.03 | [0.66, 0.79, 0.9, 1, 1.16, 1.3, 1.5, 1.8, 2.32] | AF[0,1.7] AM[0,1.7] | N[2756];A[673] |  |  |  | Fasting serum |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 8689 | kalium,plasma |  |  | 203 | 178 | 100% | name | 100 |  |  |  |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 8690 | kalium,plasmasta | mmol/l | mmol/l | 782 | 327 | 90% | name+unit+values | 0 | [3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.4, 4.6] | AF[3.5,4.8] | N[714];A[54] |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 8691 | kalsium,plasma |  |  | 267 | 63 | 100% | name | 100 |  |  |  |  |  |  |  |  | Calcium [Moles/volume] in Serum or Plasma |
| 8692 | kloridi,plasma | mmol/l | mmol/l | 8344 | 4131 | 95% | name+unit+values | 0 | [95, 99, 101, 103, 104, 106, 107, 108, 110] | AF[96,111] AM[96,111] MF[96,111] MM[96,111] | N[544];A[1297];L[31];H[47] |  |  |  |  |  | Chloride [Moles/volume] in Serum or Plasma |
| 8693 | kloridi,plasma |  |  | 407 | 342 | 5% | name | 100 |  | AF[96,111] AM[96,111] |  |  |  |  |  |  | Chloride [Moles/volume] in Serum or Plasma |
| 8694 | kolesteroli,highdensitylipoprotein,plasmasta,paastotilassa(fp-kol-hdl) | mmol/l | mmol/l | 3523 | 2434 | 100% | name+unit+values | 0 | [1.02, 1.18, 1.31, 1.44, 1.58, 1.72, 1.85, 2.03, 2.28] | AF[1.2,2.7] AM[1,2.1] | N[3104];A[419] |  |  |  |  |  | Cholesterol in HDL [Moles/volume] in Serum or Plasma --fasting |
| 8695 | kolesteroli,plasmasta,paastotilassa(fp-kol) | mmol/l | mmol/l | 3522 | 2434 | 100% | name+unit+values | 0 | [4.2, 4.5, 4.8, 5.1, 5.3, 5.6, 5.9, 6.2, 6.7] | AF[0,5] AM[0,5] | N[1343];A[2179] |  |  |  |  |  | Cholesterol [Moles/volume] in Serum or Plasma --fasting |
| 8696 | kromograniinia,plasmasta,paastotilassa | nmol/l | nmol/l | 102 | 39 | 60% | name+unit | 0 |  |  | A[68] |  |  |  |  |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 8697 | natrium,plasma |  |  | 199 | 174 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 8698 | natrium,plasmasta | mmol/l | mmol/l | 166 | 78 | 83% | name+unit+values | 0 | [135, 137, 138, 139, 140, 141, 141, 142, 143] | AF[137,144] AM[137,144] | N[133];A[33] |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 8699 | p-adam13 | % | % | 325 | 209 | 95% | name+unit+values | 0 | [25, 38, 43, 49, 55, 63, 72, 83, 99] |  | N[98];A[31];L[76] |  | P -ADAMTS13, aktiivisuus, plasmasta |  | Plasma |  | von Willebrand factor cleaving protease [Actual/normal] in Plasma |
| 8700 | p-reumafaktori,plasmasta | iu/ml | iu/ml | 279 | 262 | 41% | name+unit+values | 0 | [5, 5, 6, 6, 7, 9, 10, 19, 49] |  | A[66] |  |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 8701 | p-reumafaktori,plasmasta |  |  | 403 | 384 | 59% | name | 100 |  |  |  |  |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 8702 | p-trigly | mmol/l | mmol/l | 346901 | 159543 | 99% | name+unit+values | 0 | [0.7, 0.85, 0.98, 1.1, 1.24, 1.4, 1.62, 1.92, 2.48] | AF[,2] AM[,2] MF[0.3,1.9] MM[0.3,1.9] | N[150212];A[30149];H[30236];I[10] |  | P -Triglyseridit |  | Plasma |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 8703 | p-trigly |  |  | 2786 | 2475 | 1% | name | 100 |  | AF[0.45,2] AM[,2] | N[30];A[13] | ABOVE <1% | P -Triglyseridit |  | Plasma |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 8704 | p-triglyseridit | mmol/l | mmol/l | 5904 | 4579 | 100% | name+unit+values | 0 | [0.73, 0.87, 0.99, 1.12, 1.25, 1.42, 1.63, 1.91, 2.43] | AF[,2] AM[,2] | N[916];A[883];H[122] |  |  |  | Plasma |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 8705 | p-uraatti,plasma(umol/l) | umol/l | umol/l | 226 | 119 | 100% | name+unit+values | 0 | [240, 277, 304, 328, 354, 383, 410, 443, 487] |  | A[50] |  |  |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 8706 | parathormoni,plasmasta,paastotilassa | ng/l | ng/l | 2184 | 851 | 99% | name+unit+values | 0 | [45, 62, 82, 102, 126, 158, 207, 298, 469] | AF[15,70] AM[15,70] | A[1560];H[90] |  |  |  |  |  | Parathyrin [Mass/volume] in Serum or Plasma --fasting |
| 8707 | pf-trigly | mmol/l | mmol/l | 598 | 481 | 65% | name+unit+values | 0.67 | [0.16, 0.2, 0.24, 0.28, 0.31, 0.4, 0.46, 0.6, 1.83] |  | N[6];A[15] |  | Pf-Triglyseridit |  | Pleural fluid |  | Triglyceride [Moles/volume] in Pleural fluid |
| 8708 | pf-trigly |  |  | 329 | 292 | 35% | name | 100 |  |  |  | BELOW 4% | Pf-Triglyseridit |  | Pleural fluid |  | Triglyceride [Moles/volume] in Pleural fluid |
| 8709 | prealbumiini,plasma | g/l | g/l | 134 | 88 | 100% | name+unit+values | 0 | [0.08, 0.12, 0.15, 0.17, 0.19, 0.21, 0.23, 0.25, 0.27] |  | A[68];L[22] |  |  |  |  |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 8710 | prokalsitoniini,plasmasta | ug/l | ug/l | 836 | 447 | 100% | name+unit+values | 0 | [0.05, 0.09, 0.15, 0.26, 0.48, 0.89, 1.61, 3.95, 13.8] |  |  |  |  |  |  |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 8711 | prolaktiini,plasmasta | mu/l | mu/l | 263 | 209 | 100% | name+unit+values | 0 | [117, 150, 199, 238, 285, 338, 400, 517, 910] |  | A[37] |  |  |  |  |  | Prolactin [Units/volume] in Serum or Plasma |
| 8712 | proteiinic,plasma | % | % | 127 | 123 | 100% | name+unit+values | 0 | [80, 91, 100, 106, 115, 121, 125, 134, 146] |  | A[32] |  |  |  |  |  | Protein C [Actual/normal] in Plasma |
| 8713 | reumafaktori,plasmasta |  |  | 171 | 162 | 87% | name | 100 |  |  | N[171] |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 8714 | reumafaktori,seerumista,paastotilassa␤ | iu/ml | iu/ml | 113 | 101 | 16% | name+unit+values | 0 | [13, 15, 18, 21, 28, 34, 51, 72, 186] |  | A[81] |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum or Plasma --fasting |
| 8715 | reumafaktori,seerumista,paastotilassa␤ |  |  | 579 | 529 | 84% | name | 100 |  |  |  |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum or Plasma --fasting |
| 8716 | s-trigly | mmol/l | mmol/l | 50745 | 40506 | 100% | name+unit+values | 0 | [0.7, 0.8, 0.92, 1.08, 1.2, 1.4, 1.6, 1.9, 2.4] | AF[,2] AM[,2] | N[40336];A[153];H[8415];I[6] |  | S -Triglyseridit |  | Serum |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 8717 | s-trigly |  |  | 173 | 163 | 0% | name | 95.95 |  |  |  | BELOW 5% | S -Triglyseridit |  | Serum |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 8718 | s-triglyseridit | mmol/l | mmol/l | 377 | 348 | 100% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1, 1.1, 1.3, 1.48, 1.7, 2.3] | AF[,2] AM[,2] | N[333];H[29] |  |  |  | Serum |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 8719 | se-trigly | mmol/l | mmol/l | 366 | 257 | 95% | name+unit+values | 0 | [0.3, 0.47, 0.74, 1.1, 1.66, 2.33, 3.25, 4.87, 8.9] |  | N[49] |  | Se-Triglyseridit |  | Secretion |  | Triglyceride [Moles/volume] in Body fluid |
| 8720 | triglyseridit | mmol/l | mmol/l | 26561 | 20123 | 99% | name+unit+values | 0 | [0.7, 0.82, 0.93, 1.06, 1.19, 1.33, 1.52, 1.8, 2.29] | AF[,1.7] AM[,1.7] | N[10028];A[1400];H[2393] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 8721 | triglyseridit |  |  | 207 | 201 | 1% | name | 96.62 |  |  | N[10] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 8722 | triglyseridit(trigly)/lipidit | mmol/l | mmol/l | 2759 | 1792 | 99% | name+unit+values | 0 | [0.66, 0.78, 0.91, 1.06, 1.2, 1.37, 1.61, 1.91, 2.51] | AF[,1.7] AM[,1.7] | N[2005];A[754] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 8723 | triglyseridit(trigly)/lipiditosatutkimus | mmol/l | mmol/l | 1185 | 892 | 100% | name+unit+values | 0 | [0.68, 0.81, 0.94, 1.07, 1.22, 1.39, 1.59, 1.93, 2.5] |  | N[873];A[312] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 8724 | triglyseridit,plasmasta | mmol/l | mmol/l | 1039 | 843 | 99% | name+unit+values | 0 | [0.65, 0.76, 0.87, 1, 1.12, 1.26, 1.44, 1.65, 2.05] | AF[,2] AM[,2] | N[882];A[113] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 8725 | triglyseridit,plasmasta,paastotilassa(fp-trigly) | mmol/l | mmol/l | 3521 | 2434 | 100% | name+unit+values | 0 | [0.62, 0.77, 0.88, 1.01, 1.15, 1.3, 1.5, 1.79, 2.33] | AF[0,1.7] AM[0,1.7] | N[2932];A[589] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 8726 | triglyseriditplasmasta,paastotila | mmol/l | mmol/l | 1584 | 889 | 100% | name+unit+values | 0 | [0.61, 0.73, 0.84, 0.94, 1.07, 1.22, 1.4, 1.66, 2.07] |  | N[1315];A[269] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 8727 | triglyseriditplasmasta,paastotila(ko) | mmol/l | mmol/l | 103 | 100 | 100% | name+unit+values | 0 | [0.66, 0.74, 0.84, 0.97, 1.03, 1.17, 1.31, 1.65, 1.95] |  | N[94];A[9] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 8728 | troponiinii,plasmasta | ng/l | ng/l | 1051 | 593 | 79% | name+unit+values | 0 | [3, 4, 6, 8, 11, 16, 25, 57, 201] |  | A[219] |  |  |  |  |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 8729 | troponiinii,plasmasta |  |  | 284 | 207 | 21% | name | 100 |  |  | N[6] | BELOW 92% |  |  |  |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 8730 | troponiinit,plasma | ng/l | ng/l | 7126 | 2487 | 91% | name+unit+values | 0 | [7, 9, 12, 15, 19, 25, 36, 55, 107] | AF[0,14] AM[0,14] | A[2501];H[1834] |  |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method |
| 8731 | troponiinit,plasma |  |  | 747 | 545 | 9% | name | 100 |  | AF[0,14] AM[0,15] |  | BELOW 88% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method |
| 8732 | troponiinit,plasmasta | ng/l | ng/l | 1601 | 748 | 85% | name+unit+values | 0 | [5, 6, 8, 10, 13, 17, 23, 33, 58] | AF[,15] AM[,15] | N[16];A[27];H[681] |  |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method |
| 8733 | troponiinit,plasmasta |  |  | 274 | 182 | 15% | name | 100 |  | AF[,15] AM[,15] | N[14] | BELOW 97% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method |
| 8734 | uraatti,plasma | umol/l | umol/l | 2339 | 1064 | 99% | name+unit+values | 0 | [220, 258, 286, 310, 337, 361, 391, 425, 479] | AM[230,480] | N[63];A[325];L[48];H[180] |  |  |  |  |  | Urate [Moles/volume] in Serum or Plasma |
| 8735 | uraatti,plasmasta | umol/l | umol/l | 3912 | 1541 | 100% | name+unit+values | 0 | [240, 284, 318, 349, 381, 412, 449, 490, 555] | AF[155,400] AM[230,480] | A[1292];H[52] |  |  |  |  |  | Urate [Moles/volume] in Serum or Plasma |

