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
Here is group 59.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006923 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 246,945,240 |
| 3025159 | Blasts/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3023643 | Blasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 903,970 |
| 3016481 | Chlamydia sp Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 0 |
| 3001218 | Citrate [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 1.000 | 99,790 |
| 3012989 | Citrate [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 0 |
| 3000876 | Codfish IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 373,340 |
| 3026610 | Fish IgE Ab [Units/volume] in Serum | LOINC | TRUE |  | 1.000 | 6,420 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 1.000 | 622,250 |
| 3025886 | Oxalate [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 1.000 | 100,770 |
| 3027570 | Oxalate [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 1.000 | 5,760 |
| 3038458 | Plasmodium sp [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 1.000 | 0 |
| 3011048 | Pyruvate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3028714 | Urate [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 3,060 |
| 3027874 | Urate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 1.000 | 27,490 |
| 3026493 | Urate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,228,620 |
| 46236949 | Alanine aminotransferase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.975 | 12,980 |
| 3024765 | Citrate [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.959 | 0 |
| 3045207 | Oxalate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.956 | 0 |
| 647346 | Codfish IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.955 | 0 |
| 40760457 | Citrate [Mass/time] in 12 hour Urine | LOINC | TRUE | mg/(24.h) | 0.954 | 0 |
| 40760489 | Oxalate [Mass/time] in 12 hour Urine | LOINC | TRUE | mg/(24.h) | 0.953 | 0 |
| 3036931 | Citrate [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.952 | 24,320 |
| 3012713 | Urate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.952 | 0 |
| 3038056 | Oxalate [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.952 | 9,480 |
| 3016358 | Codfish IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3007786 | Chlamydia trachomatis Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.939 | 0 |
| 3007708 | Blasts/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.937 | 25,430 |
| 3042400 | Pyruvate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.935 | 0 |
| 46235106 | Alanine aminotransferase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.933 | 3,050,320 |
| 3021960 | Folate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.930 | 172,080 |
| 3040192 | Pyruvate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.929 | 0 |
| 46235544 | Chlamydia sp Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.928 | 0 |
| 3006270 | Folate [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.927 | 0 |
| 3003458 | Phosphate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.923 | 2,606,590 |
| 3035201 | Calcium oxalate [Mass/time] in 24 hour Urine | LOINC | TRUE |  | 0.923 | 20,250 |
| 3021835 | Urate [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.922 | 139,910 |
| 3037556 | Urate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.921 | 38,093,470 |
| 3019309 | Folate [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.920 | 5,340 |
| 3026596 | Blasts/Leukocytes in Body fluid | LOINC | TRUE | % | 0.919 | 1,060 |
| 3013319 | Chlamydia sp Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE | 10*3.[arb'U]/L | 0.916 | 0 |
| 645137 | Codfish IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.912 | 0 |
| 3004446 | Plasmodium sp identified in Blood by Light microscopy | LOINC | TRUE |  | 0.912 | 6,780 |
| 40760487 | Oxalate [Mass/volume] in 12 hour Urine | LOINC | TRUE | mg/L | 0.910 | 0 |
| 40760455 | Citrate [Mass/volume] in 12 hour Urine | LOINC | TRUE | mg/L | 0.909 | 0 |
| 3052018 | Alanine aminotransferase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.908 | 0 |
| 3005755 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by With P-5'-P | LOINC | TRUE | U/L | 0.907 | 5,494,120 |
| 3043915 | Codfish IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.907 | 0 |
| 3005011 | Chlamydia sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.904 | 0 |
| 3013721 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.903 | 244,847,400 |
| 1091321 | Hemoglobin [Mass/volume] in Venous blood by calculation | LOINC | TRUE | g/L | 0.903 | 0 |
| 3016447 | Pyruvate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.903 | 49,610 |
| 40766203 | Codfish recombinant (rGad c) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 0 |
| 3017310 | Chlamydia sp Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.901 | 0 |
| 3049220 | Codfish IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.901 | 4,730 |
| 3024471 | HLA-A [Type] | LOINC | TRUE |  | 0.900 | 34,740 |
| 40760456 | Citrate [Mass/volume] in 2 hour Urine | LOINC | TRUE | mg/L | 0.900 | 0 |
| 40760488 | Oxalate [Mass/volume] in 2 hour Urine | LOINC | TRUE | mg/L | 0.899 | 0 |
| 1002216 | Hemoglobin [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3013888 | Pyruvate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.897 | 8,180 |
| 40759349 | Codfish IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.897 | 0 |
| 3038881 | HLA-DQB1 [Type] | LOINC | TRUE |  | 0.896 | 11,070 |
| 3026777 | HLA-C [Type] | LOINC | TRUE |  | 0.894 | 33,690 |
| 3033526 | Urate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.894 | 603,590 |
| 3027019 | Chlamydia sp Ab [Titer] in Cerebral spinal fluid by Complement fixation | LOINC | TRUE | 1 | 0.893 | 0 |
| 40764029 | Codfish IgG Ab/IgE total in Serum | LOINC | TRUE | % | 0.893 | 0 |
| 3044319 | Citrate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.891 | 0 |
| 3033554 | Citrate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.890 | 5,680 |
| 3044194 | HLA-A2 panel - Blood | LOINC | TRUE |  | 0.890 | 0 |
| 3019056 | Alanine aminotransferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.890 | 20,710 |
| 46235392 | Hemoglobin [Mass/volume] in Venous blood by Oximetry | LOINC | TRUE | g/L | 0.889 | 97,550 |
| 3025311 | HLA-B [Type] | LOINC | TRUE |  | 0.888 | 35,120 |
| 37160120 | Citrate molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.887 | 0 |
| 3028566 | Urate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.887 | 0 |
| 3019808 | Fish Feed IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 0 |
| 3000784 | Alanine aminotransferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.884 | 6,111,260 |
| 40760417 | HLA-DRB1 [Type] | LOINC | TRUE |  | 0.884 | 12,440 |
| 645672 | Alanine aminotransferase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.883 | 0 |
| 40758046 | Angler IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 0 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.881 | 156,950 |
| 3042733 | HLA Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 12,760 |
| 37168947 | Oxalate molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.879 | 0 |
| 3012870 | Urate [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.879 | 37,540 |
| 43055362 | Blasts/Leukocytes [Pure number fraction] in Blood by Manual count | LOINC | TRUE |  | 0.879 | 0 |
| 3042676 | Chlamydia trachomatis Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.879 | 0 |
| 3027388 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by No addition of P-5'-P | LOINC | TRUE | U/L | 0.878 | 3,425,910 |
| 3005936 | Oxalate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.878 | 25,130 |
| 3001204 | Oxalate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.877 | 0 |
| 3016640 | Chlamydophila psittaci Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.876 | 0 |
| 3014372 | Whitefish IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 3,230 |
| 3043580 | Citrate/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*9 | 0.873 | 5,800 |
| 3036987 | Folate [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.871 | 15,426,500 |
| 647936 | Urate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.870 | 0 |
| 3007245 | HLA-A+B [Type] | LOINC | TRUE |  | 0.869 | 0 |
| 3009859 | Flounder IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.869 | 14,210 |
| 3007310 | Grayfish IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.869 | 0 |
| 649284 | Hemoglobin [Measurement] in Venous blood | LOINC | FALSE |  | 0.868 | 0 |
| 3024218 | Fig IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.868 | 0 |
| 3030988 | Plasmodium sp Ag [Presence] in Blood | LOINC | TRUE |  | 0.868 | 0 |
| 3008534 | Eel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 0 |
| 3034138 | Urate [Mass/time] in 2 hour Urine | LOINC | TRUE | g/(24.h) | 0.867 | 0 |
| 3008520 | Urate [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.867 | 1,860 |
| 37169259 | Urate molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.867 | 0 |
| 3027626 | Tilapia IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.862 | 3,820 |
| 3003606 | Chlamydia sp IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.862 | 0 |
| 3022422 | Urate [Mass/time] in 4 hour Urine | LOINC | TRUE | g/(24.h) | 0.861 | 0 |
| 40760499 | Urate [Mass/time] in 12 hour Urine | LOINC | TRUE | g/(24.h) | 0.858 | 0 |
| 36659999 | Blasts/Leukocytes in Stem cell product by Manual count | LOINC | TRUE | % | 0.858 | 0 |
| 647081 | HLA-A and B and C (class I) and HLA-DP and DQ and DR (class II) Ab.IgG donor specific [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.858 | 0 |
| 3008833 | Blasts/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.858 | 53,160 |
| 3005357 | Urate [Mass/time] in 6 hour Urine | LOINC | TRUE | g/(24.h) | 0.857 | 0 |
| 44816743 | Blasts/cells in Lymph node by Manual count | LOINC | TRUE | % | 0.856 | 0 |
| 3034043 | HLA-Cw [Type] | LOINC | TRUE |  | 0.855 | 7,290 |
| 3009992 | Blasts/cells in Bone marrow | LOINC | TRUE | % | 0.855 | 79,400 |
| 3026820 | Hemoglobin [Mass/volume] in Venous cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.852 | 404,041,080 |
| 3011904 | Phosphate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.850 | 54,640,470 |
| 3016988 | Pyruvate [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.849 | 0 |
| 3000705 | Pyruvate [Mass/volume] in Blood --baseline | LOINC | TRUE | mg/L | 0.847 | 0 |
| 3042301 | Urate [Moles/volume] in Synovial fluid | LOINC | TRUE | umol/L | 0.846 | 0 |
| 3041314 | Citrate [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.845 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.845 | 0 |
| 40759093 | Phosphate [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.844 | 0 |
| 3035569 | Folate [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.844 | 903,400 |
| 3002112 | Folate [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.842 | 9,457,600 |
| 44787098 | Blasts/Leukocytes in Cord blood | LOINC | TRUE | % | 0.842 | 0 |
| 3012898 | Urea [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.841 | 5,310 |
| 37019529 | Parasite [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.840 | 0 |
| 44787103 | Blasts/Leukocytes in Blood from Fetus | LOINC | TRUE | % | 0.839 | 0 |
| 3032298 | Plasmodium stage [Identifier] in Blood by Light microscopy | LOINC | TRUE |  | 0.839 | 0 |
| 37171426 | Urate molar concentration in urine | SNOMED | TRUE |  | 0.839 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.838 | 10,283,980 |
| 3043889 | HLA Ab in Serum | LOINC | TRUE | % | 0.838 | 35,540 |
| 3014971 | Pyruvate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 0.834 | 1,950 |
| 646693 | Folate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.833 | 0 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.833 | 545,330 |
| 37170994 | Pyruvate molar concentration in whole blood | SNOMED | TRUE |  | 0.832 | 0 |
| 3018913 | Phosphate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.831 | 0 |
| 3028765 | HLA-DR [Type] | LOINC | TRUE |  | 0.830 | 39,060 |
| 3052599 | HLA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.830 | 26,800 |
| 3035516 | HLA Ab [Presence] | LOINC | TRUE |  | 0.829 | 3,710 |
| 36031489 | HLA-A [Type] in Donor | LOINC | TRUE |  | 0.828 | 0 |
| 21491327 | Allopurinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 0 |
| 3047319 | Plasmodium sp Ag [Presence] in Blood by Immunoassay | LOINC | TRUE |  | 0.828 | 0 |
| 3031349 | 5-Methyltetrahydrofolate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 0 |
| 36659966 | HLA-DQA1 [Type] | LOINC | TRUE |  | 0.828 | 0 |
| 3028880 | Blasts/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.827 | 0 |
| 3019631 | Plasmodium sp identified in Blood by Thick film | LOINC | TRUE |  | 0.826 | 3,400 |
| 40762110 | HLA-DPB1 [Type] by High resolution | LOINC | TRUE |  | 0.826 | 1,920 |
| 36031803 | HLA-C [Type] in Donor | LOINC | TRUE |  | 0.825 | 0 |
| 36031750 | HLA-DQB1 [Type] in Donor | LOINC | TRUE |  | 0.823 | 0 |
| 40762115 | HLA-DRB3 [Type] | LOINC | TRUE |  | 0.822 | 11,140 |
| 36032264 | HLA-Bw [Type] | LOINC | TRUE |  | 0.821 | 0 |
| 3018390 | Pyruvate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.818 | 2,780 |
| 3049552 | Phosphate [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.818 | 0 |
| 36032349 | HLA-DRB1 [Type] in Donor | LOINC | TRUE |  | 0.816 | 0 |
| 4212065 | Erythrocyte sedimentation rate measurement | SNOMED | TRUE |  | 0.816 | 9,435,020 |
| 646132 | HLA-A and B and C (class I) and HLA-DP and DQ and DR (class II) Ab.IgG donor specific [Identifier] in Serum or Plasma | LOINC | FALSE |  | 0.815 | 0 |
| 1616853 | HLA-A and B and C (class I) IgG donor specific [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.814 | 0 |
| 3002978 | Plasmodium sp identified in Blood by Thin film | LOINC | TRUE |  | 0.813 | 0 |
| 3024389 | HLA-DQ [Type] | LOINC | TRUE |  | 0.812 | 38,300 |
| 43055127 | Homocyst(e)ine [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | umol/L | 0.811 | 0 |
| 649431 | Phosphate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.810 | 0 |
| 40760418 | HLA-DQB1 [Type] by High resolution | LOINC | TRUE |  | 0.810 | 4,220 |
| 3013294 | Phosphate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.810 | 3,840 |
| 36031232 | HLA-B [Type] in Donor | LOINC | TRUE |  | 0.809 | 0 |
| 40762648 | HLA IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.808 | 0 |
| 434481 | Erythrocyte sedimentation rate - finding | SNOMED | TRUE |  | 0.808 | 0 |
| 42870522 | Lymphocyte proliferation antigen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.807 | 0 |
| 3029285 | HLA Ab [Type] in Serum | LOINC | TRUE |  | 0.807 | 9,140 |
| 3015183 | Erythrocyte sedimentation rate [Velocity] in Red Blood Cells | LOINC | TRUE | mm/h | 0.804 | 20,843,310 |
| 3049683 | HLA Ab panel - Serum | LOINC | TRUE |  | 0.803 | 18,220 |
| 40763590 | HLA-DQ beta [Type] | LOINC | TRUE |  | 0.802 | 2,080 |
| 3039364 | Plasmodium sp lactate dehydrogenase [Presence] in Blood | LOINC | TRUE |  | 0.802 | 0 |
| 3038478 | HLA-A+B+Bw+DR [Type] | LOINC | TRUE |  | 0.801 | 0 |
| 3044076 | HLA-DQB1 [Presence] | LOINC | TRUE |  | 0.801 | 33,470 |
| 40760409 | HLA-A [Type] by High resolution | LOINC | TRUE |  | 0.800 | 3,250 |
| 3006143 | HLA-A+B+Bw [Type] | LOINC | TRUE |  | 0.800 | 0 |
| 645985 | Folate [Measurement] in Blood | LOINC | FALSE |  | 0.800 | 0 |
| 46236302 | HLA-C [Type] by High resolution typing | LOINC | TRUE |  | 0.799 | 3,220 |
| 36031588 | HLA-DPB1 [Type] in Donor by High resolution | LOINC | TRUE |  | 0.798 | 0 |
| 3000800 | HLA-DR+DQ [Type] | LOINC | TRUE |  | 0.797 | 3,350 |
| 3045592 | Acute leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.796 | 1,250 |
| 40762113 | HLA-DRB5 [Type] | LOINC | TRUE |  | 0.794 | 12,730 |
| 36031581 | HLA-DPB1 [Type] in Donor by Low resolution | LOINC | TRUE |  | 0.793 | 0 |
| 3029295 | HPA-1a [Type] in Blood | LOINC | TRUE |  | 0.790 | 0 |
| 648009 | HLA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.789 | 0 |
| 3050655 | Plasmodium sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.789 | 0 |
| 40762114 | HLA-DRB4 [Type] | LOINC | TRUE |  | 0.789 | 12,640 |
| 3024932 | HLA-DR beta [Type] | LOINC | TRUE |  | 0.788 | 9,850 |
| 40757357 | Lymphoma panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.788 | 66,260 |
| 3043016 | HLA-DRB1 [Presence] | LOINC | TRUE |  | 0.788 | 74,530 |
| 3047142 | Chronic leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.787 | 0 |
| 36031457 | HLA-DPB1 [Type] by Low resolution | LOINC | TRUE |  | 0.787 | 0 |
| 3966204 | Leukemia and lymphoma immunophenotyping in Specimen Document by Flow cytometry (FC) | LOINC | TRUE |  | 0.786 | 0 |
| 36031724 | HLA-A and B and C (class I) typing panel - Blood or Tissue from Donor by Low resolution | LOINC | TRUE |  | 0.786 | 0 |
| 3031536 | HLA-Cw locus [Type] | LOINC | TRUE |  | 0.786 | 8,390 |
| 36031384 | HLA-C [Type] by Low resolution | LOINC | TRUE |  | 0.785 | 0 |
| 40760410 | HLA-B [Type] by High resolution | LOINC | TRUE |  | 0.785 | 4,580 |
| 46236612 | HLA-DQB1 [Type] by Low resolution | LOINC | TRUE |  | 0.784 | 11,830 |
| 36031573 | HLA-A and B and C (class I) typing panel - Blood or Tissue by Low resolution | LOINC | TRUE |  | 0.784 | 0 |
| 37172678 | Folate molar concentration in whole blood | SNOMED | TRUE |  | 0.783 | 0 |
| 3010841 | HLA-DQ alpha [Type] | LOINC | TRUE |  | 0.783 | 2,120 |
| 40760412 | HLA-DRB1 [Type] by High resolution | LOINC | TRUE |  | 0.782 | 3,250 |
| 3049406 | HLA-B*51 [Type] in Leukocytes | LOINC | TRUE |  | 0.781 | 0 |
| 3050450 | Phosphate [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.780 | 0 |
| 40757359 | Lymphoma - CLL screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.780 | 2,190 |
| 3022229 | Phosphate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.778 | 16,340 |
| 3026160 | Phosphate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.777 | 0 |
| 46236981 | HLA-A and B and DRB and DQB1 panel [Type] - Blood or Tissue by Low resolution | LOINC | TRUE |  | 0.776 | 0 |
| 36660484 | Platelet and HLA glycoprotein antibody panel - Blood | LOINC | TRUE |  | 0.776 | 0 |
| 3005794 | Folate [Presence] in Blood | LOINC | TRUE |  | 0.775 | 0 |
| 37208755 | Folate mass concentration in red blood cells | SNOMED | TRUE |  | 0.775 | 0 |
| 36031258 | HLA-A and B and C (class I) typing panel - Blood or Tissue from Donor by High resolution | LOINC | TRUE |  | 0.775 | 0 |
| 3047222 | HLA typing for narcolepsy panel - Blood | LOINC | TRUE |  | 0.775 | 1,400 |
| 40760416 | HLA-Cw [Type] by High resolution | LOINC | TRUE |  | 0.774 | 1,700 |
| 36031353 | HLA-DP and DQ and DR (class II) typing panel - Blood or Tissue from Donor by Low resolution | LOINC | TRUE |  | 0.774 | 0 |
| 36032108 | HLA-DP and DQ and DR (class II) typing panel - Blood or Tissue by Low resolution | LOINC | TRUE |  | 0.772 | 0 |
| 37208756 | Folate mass concentration in serum | SNOMED | TRUE |  | 0.772 | 0 |
| 4016246 | Erythrocyte sedimentation rate, automated | SNOMED | TRUE |  | 0.771 | 24,936,950 |
| 40757360 | Lymphoma - T-cell screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.769 | 0 |
| 3030105 | 5-Methyltetrahydrofolate/Folate in Serum or Plasma | LOINC | TRUE | % | 0.767 | 0 |
| 40757358 | Lymphoma - acute screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.767 | 0 |
| 36032168 | HLA-A and B and C (class I) typing panel - Blood or Tissue by High resolution | LOINC | TRUE |  | 0.767 | 0 |
| 3013862 | HLA-DP [Type] | LOINC | TRUE |  | 0.766 | 29,660 |
| 4021679 | Consistency of specimen | SNOMED | TRUE |  | 0.765 | 0 |
| 1989097 | Urate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.765 | 0 |
| 3033826 | Folate [Interpretation] in Blood | LOINC | TRUE |  | 0.764 | 0 |
| 36031422 | HLA-DP and DQ and DR (class II) typing panel - Blood or Tissue from Donor by High resolution | LOINC | TRUE |  | 0.764 | 0 |
| 1259917 | HLA-DPB1+DPA1 Typing panel - Blood or Tissue | LOINC | TRUE |  | 0.764 | 0 |
| 3044481 | Immunodeficiency panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.761 | 0 |
| 1176291 | B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.759 | 0 |
| 40769406 | Specimen type | LOINC | TRUE |  | 0.754 | 2,876,440 |
| 4015181 | Erythrocyte sedimentation rate, non-automated | SNOMED | TRUE |  | 0.751 | 15,837,600 |
| 3030515 | HPA-1 [Type] in Blood | LOINC | TRUE |  | 0.748 | 3,380 |
| 3013707 | Erythrocyte sedimentation rate [Velocity] in Red Blood Cells by Westergren method | LOINC | TRUE | mm/h | 0.746 | 9,827,300 |
| 4013851 | Erythrocyte sedimentation rate within reference range | SNOMED | TRUE |  | 0.744 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.740 | 2,250 |
| 3044045 | Cell count and Differential panel - Body fluid | LOINC | TRUE |  | 0.738 | 130,020 |
| 42870519 | Lymphocyte proliferation mitogen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.724 | 0 |
| 3046312 | Clarity of Specimen | LOINC | TRUE |  | 0.723 | 4,140,490 |
| 3044039 | Cell count panel - Body fluid | LOINC | TRUE |  | 0.723 | 35,050 |
| 4013526 | Erythrocyte sedimentation rate above reference range | SNOMED | TRUE |  | 0.722 | 2,573,400 |
| 3019251 | Erythrocyte sedimentation rate [Relative Velocity] in Red Blood Cells by Zetafuge | LOINC | TRUE |  | 0.717 | 1,150 |
| 3046572 | Appearance of Specimen | LOINC | TRUE |  | 0.700 | 208,260 |
| 37021329 | Specimen condition [Type] | LOINC | TRUE |  | 0.683 | 9,000 |
| 3045711 | Specimen length | LOINC | TRUE | cm | 0.678 | 0 |
| 3003891 | Specimen preparation [Type] | LOINC | TRUE |  | 0.678 | 92,200 |
| 36660247 | Specimen Processing comment | LOINC | TRUE |  | 0.660 | 5,360 |
| 4094450 | Color of specimen | SNOMED | TRUE |  | 0.655 | 0 |
| 3035258 | Number of specimens obtained | LOINC | TRUE |  | 0.649 | 14,100 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2738 | b-blamark |  |  | 403 | 339 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Leukemia lymphoma immunophenotyping panel - Blood by Flow cytometry |
| 2739 | b-hla-bw |  |  | 611 | 603 | 93% | name | 100 |  |  | N[117] |  |  |  | Blood |  | HLA-B [Type] in Blood |
| 2740 | b-hla1pk |  |  | 325 | 320 | 100% | name | 100 |  |  | N[68] |  |  |  | Blood |  | HLA class I panel - Blood |
| 2741 | b-hla2frk |  |  | 128 | 120 | 100% | name | 100 |  |  | N[33] |  |  |  | Blood |  | HLA class II panel - Blood |
| 2742 | b-hla2prk |  |  | 160 | 150 | 100% | name | 100 |  |  | N[19] |  |  |  | Blood |  | HLA class II panel - Blood |
| 2743 | b-hlaag |  |  | 199 | 194 | 100% | name | 100 |  |  | N[26] |  |  |  | Blood |  | HLA-A [Type] in Blood |
| 2744 | b-hlabg |  |  | 199 | 194 | 100% | name | 100 |  |  | N[26] |  |  |  | Blood |  | HLA-B [Type] in Blood |
| 2745 | b-hlacg |  |  | 182 | 182 | 100% | name | 100 |  |  | N[24] |  |  |  | Blood |  | HLA-C [Type] in Blood |
| 2746 | b-hladpb1g |  |  | 182 | 182 | 100% | name | 100 |  |  | N[24] |  |  |  | Blood |  | HLA-DPB1 [Type] in Blood |
| 2747 | b-hladqb1g |  |  | 182 | 182 | 100% | name | 100 |  |  | N[24] |  |  |  | Blood |  | HLA-DQB1 [Type] in Blood |
| 2748 | b-hladrb1g |  |  | 197 | 192 | 100% | name | 100 |  |  | N[25] |  |  |  | Blood |  | HLA-DRB1 [Type] in Blood |
| 2749 | b-hlamaks |  |  | 293 | 274 | 100% | name | 100 |  |  | N[106] |  |  |  | Blood |  | HLA class I and II panel - Blood |
| 2750 | b-hlasyke |  |  | 363 | 342 | 100% | name | 100 |  |  | N[96] |  |  |  | Blood |  | HLA class I and II panel - Blood |
| 2751 | b-hlatrb |  |  | 147 | 123 | 100% | name | 100 |  |  | N[65] |  |  |  | Blood |  | HLA class I and II panel - Blood |
| 2752 | b-la | form | form | 155 | 153 | 0% | name+unit+values | 0 | [2, 2, 3, 5, 6, 7, 8, 13, 16] | AF[0,20] AM[0,13] | H[7] |  | B -Lasko |  | Blood |  | Erythrocyte sedimentation rate |
| 2753 | b-la | mm/h | mm/h | 1479880 | 333692 | 98% | name+unit+values | 0.01 | [2, 4, 5, 7, 9, 12, 17, 25, 38] | AF[0,30] AM[0,20] MF[1,15] MM[1,15] | N[323495];A[205793];AA[63];H[83286];HH[7] |  | B -Lasko |  | Blood |  | Erythrocyte sedimentation rate |
| 2754 | b-la | mmol | mmol | 365 | 118 | 0% | name+unit+values | 0 | [3, 6, 7, 10, 11, 15, 21, 26, 40] | AF[1,20] | N[12];A[126] |  | B -Lasko |  | Blood |  | Erythrocyte sedimentation rate |
| 2755 | b-la |  |  | 24062 | 17356 | 2% | name | 100 |  | AF[0,25] AM[1,16] MF[0,20] MM[1,15] | N[1296];A[1640];L[56];H[83] | ABOVE <1%, BELOW 3% | B -Lasko |  | Blood |  | Erythrocyte sedimentation rate |
| 2756 | b-lasko | mm/h | mm/h | 26117 | 14381 | 93% | name+unit+values | 0 | [2, 5, 5, 8, 10, 14, 20, 27, 41] | AF[0,30] AM[0,25] | N[6449];A[3037];H[1760] |  |  |  | Blood |  | Erythrocyte sedimentation rate |
| 2757 | b-lasko |  |  | 2076 | 1636 | 7% | name | 100 |  | AF[0,30] AM[0,20] | N[19];A[19] | ABOVE <1%, BELOW <1% |  |  | Blood |  | Erythrocyte sedimentation rate |
| 2758 | b-malarv |  |  | 130 | 57 | 100% | name | 100 |  |  |  | NEG 84% |  |  | Blood |  | Plasmodium sp [Presence] in Blood by Light microscopy |
| 2759 | b-pyruv | umol/l | umol/l | 407 | 305 | 90% | name+unit+values | 1.23 | [44, 58, 69, 76, 84, 91, 99, 108, 128] |  | A[229];H[25] |  | B -Pyruvaatti |  | Blood |  | Pyruvate [Moles/volume] in Blood |
| 2760 | blankko |  |  | 174 | 152 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2761 | blasti | % | % | 1162 | 349 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | A[66] |  |  |  |  |  | Blasts/100 leukocytes in Blood |
| 2762 | bm-blamark |  |  | 998 | 786 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Leukemia lymphoma immunophenotyping panel - Bone marrow by Flow cytometry |
| 2763 | du-oksal | mg/24h | mg/24h | 169 | 139 | 17% | name+unit+values | 1.18 | [13.4, 18.5, 23.1, 27.9, 31.7, 36, 39.8, 49, 63.2] |  | N[7];A[71] |  | dU-Oksalaatti |  | 24-hour urine |  | Oxalate [Mass/time] in 24 hour Urine |
| 2764 | du-oksal | umol/24h | umol/24h | 794 | 535 | 78% | name+unit+values | 0 | [157, 212, 253, 290, 330, 371, 429, 504, 636] | AF[46,353] AM[80,502] | N[252];A[177];H[78] |  | dU-Oksalaatti |  | 24-hour urine |  | Oxalate [Moles/time] in 24 hour Urine |
| 2765 | du-sitraat | mg/24h | mg/24h | 227 | 140 | 33% | name+unit+values | 0 | [77, 129, 205, 277, 344, 404, 466, 530, 722] |  | N[55];A[76];L[20];H[19] |  | dU-Sitraatti |  | 24-hour urine |  | Citrate [Mass/time] in 24 hour Urine |
| 2766 | du-sitraat | mmol | mmol | 162 | 104 | 23% | name+unit+values | 6.79 | [0.36, 0.7, 0.91, 1.26, 1.55, 1.97, 2.5, 3.01, 3.83] |  | N[24];A[58];L[8] |  | dU-Sitraatti |  | 24-hour urine |  | Citrate [Moles/time] in 24 hour Urine |
| 2767 | du-sitraat | mmol/24h | mmol/24h | 175 | 116 | 25% | name+unit+values | 0 | [0.6, 0.8, 1.4, 1.6, 1.9, 2.2, 2.6, 3.1, 3.7] |  | N[23];A[76] |  | dU-Sitraatti |  | 24-hour urine |  | Citrate [Moles/time] in 24 hour Urine |
| 2768 | du-sitraat |  |  | 131 | 85 | 19% | name | 87.79 |  |  | A[47] | BELOW 37% | dU-Sitraatti |  | 24-hour urine |  | Citrate [Moles/time] in 24 hour Urine |
| 2769 | du-uraat | mmol | mmol | 246 | 224 | 59% | name+unit+values | 0 | [1.6, 2.1, 2.5, 2.8, 3.1, 3.4, 3.9, 4.3, 5] | AF[3,6] AM[3,6] | N[34];A[91];L[28] |  | dU-Uraatti |  | 24-hour urine |  | Urate [Moles/time] in 24 hour Urine |
| 2770 | f-uloste |  |  | 174 | 105 | 100% | name | 100 |  |  | N[40] |  |  |  | Feces |  |  |
| 2771 | fb-folaat | nmol/l | nmol/l | 2987 | 2572 | 84% | name+unit+values | 0.03 | [138, 182, 234, 297, 359, 419, 481, 547, 647] | AF[150,] AM[280,] | N[156];A[10];L[13] |  | fB-Folaatti |  | Fasting blood; Foreign body / implant |  | Folate [Moles/volume] in Blood --fasting |
| 2772 | fb-folaat |  |  | 581 | 533 | 16% | name+values | 54.04 | [233, 280, 323, 359, 386, 419, 470, 544, 641] |  | N[255];A[9] | ABOVE 2%, BELOW 5% | fB-Folaatti |  | Fasting blood; Foreign body / implant |  | Folate [Moles/volume] in Blood --fasting |
| 2773 | fe-folaat | nmol/l | nmol/l | 103929 | 69609 | 83% | name+unit+values | 0.17 | [342, 435, 540, 687.5, 910, 1220, 1518, 1799, 2234] | AF[285,1475] AM[285,1475] MF[285,1475] MM[640,2854] | N[4382];A[11569];AA[48];L[352];H[2593];HH[166] |  | fE-Folaatti |  | Fasting erythrocyte |  | Folate [Moles/volume] in Red Blood Cells --fasting |
| 2774 | fe-folaat |  |  | 21403 | 15148 | 17% | name | 100 |  | AF[285,1475] AM[285,1475] | N[572];A[1646];L[43];H[121];HH[26] | ABOVE 8%, BELOW <1% | fE-Folaatti |  | Fasting erythrocyte |  | Folate [Moles/volume] in Red Blood Cells --fasting |
| 2775 | fe-folaatt | nmol/l | nmol/l | 173 | 154 | 100% | name+unit+values | 0 | [1045, 1127, 1208, 1331, 1453, 1567, 1823, 2041, 2545] |  | A[34] |  |  |  | Fasting erythrocyte |  | Folate [Moles/volume] in Red Blood Cells --fasting |
| 2776 | fp-folaat | nmol/l | nmol/l | 855 | 701 | 97% | name+unit+values | 0 | [7.5, 10.4, 12.6, 14.9, 18.1, 22, 28.5, 36, 45.4] | AF[7,40] AM[7,40] | N[39];A[270] |  | fP-Folaatti |  | Fasting plasma |  | Folate [Moles/volume] in Serum or Plasma --fasting |
| 2777 | fp-fosfaatti | mmol/l | mmol/l | 1954 | 515 | 91% | name+unit+values | 0 | [0.81, 0.93, 1.02, 1.1, 1.18, 1.28, 1.4, 1.53, 1.74] | AM[0.71,1.23] | A[816] |  |  |  | Fasting plasma |  | Phosphate [Moles/volume] in Serum or Plasma --fasting |
| 2778 | fp-fosfaatti |  |  | 183 | 165 | 9% | name+values | 27.87 | [0.8, 0.91, 0.94, 1, 1.04, 1.08, 1.12, 1.19, 1.29] | AF[0.76,1.41] AM[0.71,1.23] | N[115];A[18] |  |  |  | Fasting plasma |  | Phosphate [Moles/volume] in Serum or Plasma --fasting |
| 2779 | fp-uraat | umol/l | umol/l | 136 | 80 | 100% | name+unit+values | 0 | [295, 344, 384, 422, 453, 479, 508, 549, 628] |  | A[57] |  |  | Uraatti | Fasting plasma |  | Urate [Moles/volume] in Serum or Plasma --fasting |
| 2780 | fs-folaat | nmol/l | nmol/l | 222038 | 131118 | 93% | name+unit+values | 0.05 | [7.4, 9.6, 11.7, 14, 16.9, 20.8, 26.1, 33.5, 43.6] | AF[7,46] AM[7,42.4] MF[8,40] MM[8,40] | N[82438];A[13733];L[8108];H[777];HH[10] |  | fS-Folaatti |  | Fasting serum |  | Folate [Moles/volume] in Serum or Plasma --fasting |
| 2781 | fs-folaat |  |  | 16017 | 12769 | 7% | name | 100 |  | AF[8,] AM[8,42.4] MF[8,] MM[8,] | N[5944];A[1519];L[981];H[171] | ABOVE 64%, BELOW 12% | fS-Folaatti |  | Fasting serum |  | Folate [Moles/volume] in Serum or Plasma --fasting |
| 2782 | fs-folaatti | nmol/l | nmol/l | 12083 | 10199 | 91% | name+unit+values | 0 | [6.9, 8.9, 11, 13.4, 16.6, 21, 27.7, 36.8, 48.5] | AF[7,] AM[7,] | N[5521];A[911];L[426] |  |  |  | Fasting serum |  | Folate [Moles/volume] in Serum or Plasma --fasting |
| 2783 | fs-folaatti |  |  | 1244 | 1084 | 9% | name | 100 |  | AF[7,] AM[7,] | N[256];A[252] | ABOVE 60%, BELOW 20% |  |  | Fasting serum |  | Folate [Moles/volume] in Serum or Plasma --fasting |
| 2784 | l-blas-m | % | % | 297 | 92 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 4] |  |  |  |  |  | Leukocyte | Supine (lying down) | Blasts/100 leukocytes in Blood by Manual count |
| 2785 | l-blast | % | % | 5234 | 1673 | 89% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 2] | AF[0,0] AM[0,0] MF[,0] MM[,0] | N[140];A[942];H[200];HH[21] |  |  |  | Leukocyte |  | Blasts/100 leukocytes in Blood |
| 2786 | l-blast |  |  | 670 | 360 | 11% | name+values | 75.67 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,0] AM[,0] | N[542];A[17] |  |  |  | Leukocyte |  | Blasts/100 leukocytes in Blood |
| 2787 | l-blast-m | % | % | 1522 | 513 | 68% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 1.5, 6] | AF[,0] AM[,0] MF[,0] | N[15];A[586] |  |  |  | Leukocyte | Supine (lying down) | Blasts/100 leukocytes in Blood by Manual count |
| 2788 | l-blast-m |  |  | 711 | 324 | 32% | name+values | 48.8 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0] AM[,0] MF[,0] | N[80];A[64] |  |  |  | Leukocyte | Supine (lying down) | Blasts/100 leukocytes in Blood by Manual count |
| 2789 | l-blasti |  |  | 153 | 100 | 85% | name+values | 8.5 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[95] |  |  |  | Leukocyte |  | Blasts/100 leukocytes in Blood |
| 2790 | lasko | mm/h | mm/h | 461 | 353 | 63% | name+unit+values | 0 | [2, 2, 5, 5, 8, 10, 14, 20, 34] | AF[0,30] AM[0,20] | N[394];A[53] |  |  |  |  |  | Erythrocyte sedimentation rate |
| 2791 | lasko |  |  | 272 | 76 | 37% | name | 100 |  |  | N[101] |  |  |  |  |  | Erythrocyte sedimentation rate |
| 2792 | ln-blamark |  |  | 545 | 453 | 100% | name | 100 |  |  |  |  |  |  | Lymph node |  | Leukemia lymphoma immunophenotyping panel - Lymph node by Flow cytometry |
| 2793 | nlaatu |  |  | 36739 | 9338 | 100% | name | 100 |  |  |  |  |  |  |  |  | Specimen quality |
| 2794 | p-alat. | u/l | u/l | 896 | 626 | 99% | name+unit+values | 0 | [12, 15, 18, 20, 22, 25, 29, 36, 47] |  | A[125] |  |  |  | Plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 2795 | p-laite | ug/l | ug/l | 106 | 85 | 100% | name+unit+values | 0 | [2.9, 3.2, 3.5, 3.7, 4, 4.4, 5.3, 6.2, 8] |  |  |  |  |  | Plasma |  |  |
| 2796 | p-uraat | mmol/l | mmol/l | 2952 | 1329 | 1% | name+unit+values | 0 | [244, 281, 311, 339, 363, 389, 418, 451, 503] | AF[155,400] AM[230,480] | N[1312];A[468];L[31];H[195] |  | P -Uraatti |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 2797 | p-uraat | umol/l | umol/l | 277115 | 96885 | 97% | name+unit+values | 0.01 | [227, 268, 300, 329, 358, 389, 423, 466, 529] | AF[155,400] AM[230,480] MF[120,330] MM[120,330] | N[51270];A[54357];L[3937];H[24435] |  | P -Uraatti |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 2798 | p-uraat |  |  | 4785 | 3083 | 2% | name | 100 |  | AF[155,400] AM[230,480] MF[120,330] MM[120,330] | N[101];A[860];L[134] | BELOW 10% | P -Uraatti |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 2799 | p-uraatti | umol/l | umol/l | 9913 | 6108 | 88% | name+unit+values | 0.03 | [232, 269, 298, 324, 351, 380, 411, 453, 512] | AF[155,400] AM[230,480] | N[881];A[2340];L[23];H[242] |  |  |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 2800 | p-uraatti |  |  | 1325 | 1139 | 12% | name+values | 49.43 | [229, 259, 288, 318, 343, 368, 398, 430, 495] | AF[155,400] AM[230,480] | N[522];A[143];H[16] |  |  |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 2801 | pn-blamark |  |  | 135 | 116 | 100% | name | 100 |  |  |  |  |  |  |  |  | Leukemia lymphoma immunophenotyping panel - Body fluid by Flow cytometry |
| 2802 | pt-ttlaite |  |  | 589 | 130 | 100% | name | 100 |  |  | N[208] |  |  |  | Patient |  |  |
| 2803 | s-chlacf |  |  | 1093 | 943 | 98% | name | 100 |  |  | N[30] | BELOW 74% |  |  | Serum |  | Chlamydia sp Ab [Titer] in Serum by Complement fixation |
| 2804 | s-hladsa |  |  | 913 | 480 | 100% | name | 100 |  |  | N[342] |  |  |  | Serum |  | HLA donor specific Ab [Presence] in Serum |
| 2805 | s-kalatue |  |  | 177 | 176 | 100% | name | 100 |  |  |  | BELOW 100% |  |  | Serum |  | Codfish IgE Ab [Units/volume] in Serum |
| 2806 | s-kolaige |  |  | 181 | 181 | 93% | name | 100 |  |  |  |  |  |  | Serum |  | Fish IgE Ab [Units/volume] in Serum |
| 2807 | s-uraat | umol/l | umol/l | 39564 | 25316 | 99% | name+unit+values | 0 | [237, 269, 293, 316, 340, 363, 390, 425, 474] | AF[155,400] AM[230,480] | N[9160];A[261];L[470];H[5551] |  | S -Uraatti |  | Serum |  | Urate [Moles/volume] in Serum or Plasma |
| 2808 | s-uraat |  |  | 344 | 295 | 1% | name+values | 38.95 | [208, 248, 289, 308, 335, 360, 396, 434, 484] | AF[155,400] AM[230,480] | N[39];A[11];L[55];H[9] |  | S -Uraatti |  | Serum |  | Urate [Moles/volume] in Serum or Plasma |
| 2809 | s-uraatti | umol/l | umol/l | 625 | 547 | 94% | name+unit+values | 0 | [233, 258, 279, 298, 318, 345, 368, 403, 449] | AF[155,400] AM[230,480] | N[536];A[89] |  |  |  | Serum |  | Urate [Moles/volume] in Serum or Plasma |
| 2810 | u-uraat | mmol/l | mmol/l | 123 | 109 | 59% | name+unit+values | 0.81 | [0.57, 0.81, 1.07, 1.36, 1.7, 2, 2.5, 2.8, 3.5] |  | N[14] |  | U -Uraatti |  | Urine |  | Urate [Moles/volume] in Urine |
| 2811 | uraatti | umol/l | umol/l | 5308 | 3142 | 100% | name+unit+values | 0 | [230, 266, 295, 322, 349, 379, 410, 452, 512] | AF[155,400] AM[230,480] | N[1488];A[954];L[71];H[340] |  |  |  |  |  | Urate [Moles/volume] in Serum or Plasma |
| 2812 | vb-hblask | g/l | g/l | 444 | 339 | 100% | name+unit+values | 0 | [105, 116, 126, 133, 139, 143, 150, 156, 163] |  | N[94] |  |  |  | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |

