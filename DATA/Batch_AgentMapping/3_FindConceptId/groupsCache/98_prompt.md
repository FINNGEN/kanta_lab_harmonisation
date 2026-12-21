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
Here is group 98.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3025662 | Manual Differential panel - Blood | LOINC | TRUE |  | 1.000 | 3,594,510 |
| 3004809 | Band form neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 19,107,730 |
| 3013429 | Basophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 140,363,950 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 164,852,120 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 143,776,910 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 153,493,630 |
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 262,177,290 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 169,163,810 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 267,035,210 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 158,057,640 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 184,384,600 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 280,827,340 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 142,440,150 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 137,788,160 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 162,710,420 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 276,690,310 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 18,073,290 |
| 648729 | TIF1-gamma Ab [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.976 | 0 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.955 | 4,637,190 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.952 | 16,728,500 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.951 | 325,230 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.948 | 9,813,340 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.940 | 1,283,810 |
| 646529 | TIF1-gamma IgG Ab [Presence] in Serum by Immunoassay | LOINC | FALSE |  | 0.939 | 0 |
| 3027651 | Basophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.938 | 5,629,740 |
| 3017161 | Band form neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.935 | 614,200 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.934 | 7,427,620 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.933 | 2,504,440 |
| 3022005 | Segmented neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.933 | 680,130 |
| 3007591 | Band form neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.930 | 6,906,650 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.927 | 1,878,280 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.926 | 1,803,510 |
| 42528593 | TIF1-gamma Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.925 | 4,730 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.925 | 1,990,990 |
| 3021302 | Basophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.924 | 1,744,760 |
| 646881 | TIF1-gamma Ab [Measurement] in Serum | LOINC | FALSE |  | 0.924 | 0 |
| 3028022 | Lymphocytes [#/volume] in Specimen by Automated count | LOINC | TRUE | 10*9/L | 0.923 | 13,629,720 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.922 | 10,781,090 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.921 | 252,239,060 |
| 3033622 | Lymphocytes/Leukocytes in Specimen by Automated count | LOINC | TRUE | % | 0.920 | 353,140 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.919 | 3,885,950 |
| 3038104 | Monocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.917 | 2,797,130 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.917 | 255,264,390 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.917 | 5,701,050 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.915 | 263,055,230 |
| 3039367 | Monocytes+Macrophages/Leukocytes in Blood | LOINC | TRUE | % | 0.914 | 0 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.912 | 1,650 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.908 | 9,500 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.907 | 213,920,280 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.906 | 1,900 |
| 42529123 | TIF1-gamma IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.906 | 0 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.906 | 278,180,760 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.904 | 17,330 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.903 | 267,765,170 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.902 | 80,500 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.901 | 282,512,310 |
| 3034531 | Granulocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.899 | 26,001,190 |
| 3046553 | Variant lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.895 | 4,030 |
| 1091380 | TIF1-gamma Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.892 | 684,850 |
| 3004411 | Monocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.892 | 79,190 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.890 | 1,809,660 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.889 | 0 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.888 | 5,898,250 |
| 3009923 | Basophils/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.887 | 8,390 |
| 3014886 | Neutrophils [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.887 | 0 |
| 3037285 | Segmented neutrophils/cells in Bone marrow | LOINC | TRUE | % | 0.886 | 22,720 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 14,850 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.882 | 36,630 |
| 3011136 | Eosinophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.882 | 7,070 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.878 | 108,200 |
| 3042845 | Band form neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.876 | 0 |
| 40768826 | Monocytes [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.876 | 0 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.876 | 9,610 |
| 3021056 | Basophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.876 | 0 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.875 | 0 |
| 43055373 | Basophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.875 | 2,740 |
| 40768825 | Basophils [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3011185 | Granulocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.874 | 19,828,660 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.874 | 11,540 |
| 3016970 | Eosinophils/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.872 | 221,780 |
| 3013084 | Monocytes Abnormal/Leukocytes in Blood | LOINC | TRUE | % | 0.872 | 0 |
| 3023500 | Segmented neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.872 | 71,460 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.871 | 11,070 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.870 | 0 |
| 43055371 | Lymphocytes/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.870 | 1,670 |
| 3005940 | Basophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.870 | 2,500 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 3030345 | Segmented neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.869 | 0 |
| 3019402 | Monocytes Abnormal/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 3030332 | Immature monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.868 | 0 |
| 3013942 | Lymphocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.868 | 11,050 |
| 3031793 | Immature monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.868 | 0 |
| 40761510 | Other cells/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.867 | 4,060 |
| 3014725 | Band form neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.867 | 141,640 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.866 | 18,074,310 |
| 3026710 | Lymphocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*6/L | 0.866 | 14,860 |
| 3030357 | Immature monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.866 | 0 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.865 | 0 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.865 | 64,780 |
| 43055372 | Eosinophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.864 | 1,670 |
| 3010332 | Basophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.864 | 0 |
| 3001465 | Band form neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.863 | 325,080 |
| 3011429 | Monocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.863 | 10,660 |
| 3032929 | Immature eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 3031368 | Variant lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.862 | 287,160 |
| 3028920 | Lymphocytes Immunoblastic [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.861 | 0 |
| 3013950 | Basophils+Eosinophils+Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.860 | 55,330 |
| 44787043 | Monocytes/Leukocytes in Cord blood | LOINC | TRUE | % | 0.860 | 0 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 3003611 | Monocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.859 | 67,380 |
| 3037799 | Differential panel - Body fluid | LOINC | TRUE |  | 0.858 | 33,030 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.858 | 0 |
| 40768824 | Eosinophils [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.858 | 0 |
| 3041717 | Basophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.858 | 211,920 |
| 3014390 | Basophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.857 | 9,610 |
| 3003540 | Lymphocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.856 | 88,370 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.855 | 25,700 |
| 36031500 | TIF1-gamma Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.854 | 2,710 |
| 43055369 | Neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.854 | 5,500 |
| 3030571 | Basophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.853 | 57,750 |
| 3014528 | Neutrophils [#/volume] in Pleural fluid by Automated count | LOINC | TRUE | 10*9/L | 0.851 | 0 |
| 1091122 | Band form neutrophils [Presence] in Blood | LOINC | TRUE |  | 0.850 | 0 |
| 1989444 | Band form neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.849 | 0 |
| 3015233 | Abnormal lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.848 | 5,924,150 |
| 3029798 | Monocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.847 | 25,760 |
| 43055370 | Monocytes/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.846 | 1,670 |
| 36305608 | TIF1-gamma Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.845 | 11,060 |
| 3023468 | Monocytes Abnormal [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 40759893 | Lymphocytes/Leukocytes in Tissue | LOINC | TRUE | % | 0.841 | 0 |
| 3026462 | Lymphocytes clefted/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 0 |
| 44787056 | Differential panel - Cord blood | LOINC | TRUE |  | 0.831 | 0 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.830 | 3,530 |
| 3028895 | Lymphoblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.830 | 1,750 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.826 | 613,875,770 |
| 3024117 | Large unstained cells/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.823 | 6,674,520 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 0.821 | 3,040 |
| 3041543 | Other cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.818 | 4,215,980 |
| 3016819 | Reticulin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.792 | 2,490 |
| 3044775 | Unidentified cells/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.786 | 0 |
| 3029569 | Fibrillarin Ab [Presence] in Serum | LOINC | TRUE |  | 0.784 | 7,990 |
| 3016018 | Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.769 | 15,140 |
| 3012441 | Differential panel - Pleural fluid | LOINC | TRUE |  | 0.767 | 0 |
| 3045285 | Unidentified cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.767 | 0 |
| 3033799 | Differential panel - Peritoneal fluid | LOINC | TRUE |  | 0.760 | 0 |
| 3042177 | Leukocytes other/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.758 | 3,010 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.753 | 2,670 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.753 | 237,200 |
| 3044481 | Immunodeficiency panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.750 | 0 |
| 1091096 | Monocyte and dendritic cell panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.749 | 0 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.749 | 1,890 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.730 | 0 |
| 3030494 | Manual differential performed [Presence] in Blood | LOINC | TRUE |  | 0.719 | 765,700 |
| 3021223 | Hemogram without Platelets and with Manual Differential panel - Blood | LOINC | TRUE |  | 0.707 | 142,340 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4433 | -tif1y |  |  | 874 | 765 | 100% | name | 100 |  |  | A[14] | NEG 98% |  |  |  |  | TIF1-gamma Ab [Presence] in Serum |
| 4434 | b-diff |  |  | 144 | 49 | 100% | name | 100 |  |  | N[144] |  |  |  | Blood |  | Differential panel - Blood |
| 4435 | b-diff-mik |  |  | 5213 | 1828 | 100% | name | 100 |  |  | N[28] |  |  |  | Blood |  | Manual Differential panel - Blood |
| 4436 | b-diffi,bas | % | % | 125 | 76 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 1, 2] | AF[0,1] | N[107] |  |  |  | Blood |  | Basophils/100 leukocytes in Blood |
| 4437 | b-diffi,eos | % | % | 127 | 77 | 100% | name+unit+values | 0 | [0, 1, 1, 2, 2, 3, 4, 5, 7] | AF[1,6] | N[97];L[15] |  |  |  | Blood |  | Eosinophils/100 leukocytes in Blood |
| 4438 | b-diffi,l-mon | % | % | 105 | 64 | 100% | name+unit+values | 0 | [2, 4, 5, 5, 7, 8, 10, 11, 15] | AM[2,10] | N[72] |  |  |  | Blood |  | Monocytes/100 leukocytes in Blood |
| 4439 | b-diffi,lymf | % | % | 131 | 78 | 100% | name+unit+values | 0 | [15, 22, 25, 29, 33, 36, 40, 46, 57] | AF[15,45] | N[91];H[26] |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 4440 | b-diffi,mon | % | % | 129 | 77 | 100% | name+unit+values | 0 | [3, 4, 4, 5, 6, 7, 8, 10, 13] | AF[2,10] | N[101] |  |  |  | Blood |  | Monocytes/100 leukocytes in Blood |
| 4441 | b-diffi,nlt | % | % | 129 | 78 | 100% | name+unit+values | 0 | [23, 37, 43, 48, 53, 57, 61, 67, 72] | AF[40,75] | N[91];L[30] |  |  |  | Blood |  | Segmented neutrophils/100 leukocytes in Blood |
| 4442 | b-diffi,nst | % | % | 130 | 78 | 100% | name+unit+values | 0 | [0, 0, 0, 1, 1, 2, 2, 4, 8] | AF[0,5] | N[108] |  |  |  | Blood |  | Band form neutrophils/100 leukocytes in Blood |
| 4443 | b-diffi-k |  |  | 136 | 89 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Automated Differential panel - Blood |
| 4444 | b-diffi-kd |  |  | 16103 | 3750 | 100% | name | 100 |  |  | N[113] |  |  |  | Blood |  | Automated Differential panel - Blood |
| 4445 | b-diffi-m |  |  | 8771 | 2642 | 100% | name | 100 |  |  | N[184] |  |  |  | Blood | Supine (lying down) | Manual Differential panel - Blood |
| 4446 | b-diffihy |  |  | 105 | 93 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Differential panel - Blood |
| 4447 | b-diffik |  |  | 141 | 45 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Automated Differential panel - Blood |
| 4448 | b-diffim |  |  | 1623 | 597 | 100% | name | 100 |  |  | N[292] |  |  |  | Blood |  | Manual Differential panel - Blood |
| 4449 | b-diffmik |  |  | 10901 | 3222 | 100% | name | 100 |  |  | N[176] |  |  |  | Blood |  | Manual Differential panel - Blood |
| 4450 | b-difftark |  |  | 1574 | 822 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Manual Differential panel - Blood |
| 4451 | b-difmorf |  |  | 650 | 274 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Manual Differential panel - Blood |
| 4452 | b-kdiffi,b-baso | e9/l | e9/l | 465 | 59 | 98% | name+unit | 0 |  | AF[0,0.09] AM[0,0.09] |  |  |  |  | Blood |  | Basophils [#/volume] in Blood by Automated count |
| 4453 | b-kdiffi,b-eos | e9/l | e9/l | 466 | 59 | 98% | name+unit | 0 |  | AF[0.01,0.4] AM[0.01,0.4] | N[253];L[184];H[29] |  |  |  | Blood |  | Eosinophils [#/volume] in Blood by Automated count |
| 4454 | b-kdiffi,b-lymf | e9/l | e9/l | 466 | 59 | 98% | name+unit | 0 |  | AF[1.2,3.5] AM[1.2,3.5] | N[401] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood by Automated count |
| 4455 | b-kdiffi,b-monos | e9/l | e9/l | 466 | 59 | 98% | name+unit | 0 |  | AF[0.2,0.8] AM[0.2,0.8] | N[387] |  |  |  | Blood |  | Monocytes [#/volume] in Blood by Automated count |
| 4456 | b-kdiffi,b-neut | e9/l | e9/l | 468 | 59 | 98% | name+unit | 0 |  | AF[1.6,6.3] AM[1.6,6.3] | N[408] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood by Automated count |
| 4457 | b-kdiffi,baso | % | % | 469 | 60 | 98% | name+unit+values | 0 | [0.1, 0.2, 0.3, 0.3, 0.4, 0.4, 0.5, 0.6, 0.8] | AF[0,1] AM[0,1] | N[453];H[16] |  |  |  | Blood |  | Basophils/100 leukocytes in Blood by Automated count |
| 4458 | b-kdiffi,eos | % | % | 469 | 60 | 98% | name+unit+values | 0 | [0, 0, 0, 0.1, 1.3, 2.1, 2.5, 3.4, 4.6] | AF[1,6] AM[1,6] | N[233];L[227];H[9] |  |  |  | Blood |  | Eosinophils/100 leukocytes in Blood by Automated count |
| 4459 | b-kdiffi,lymf | % | % | 473 | 60 | 98% | name+unit+values | 0 | [18.3, 21.1, 22.8, 24, 25.9, 27.2, 29.7, 32.9, 40.4] | AF[18,52] AM[18,52] | N[423] |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 4460 | b-kdiffi,mono | % | % | 472 | 60 | 98% | name+unit+values | 0 | [6.2, 7.2, 7.9, 8.4, 9, 9.7, 10.3, 10.8, 11.6] | AF[4,12] AM[4,12] | N[439] |  |  |  | Blood |  | Monocytes/100 leukocytes in Blood by Automated count |
| 4461 | b-kdiffi,neut | % | % | 467 | 59 | 96% | name+unit | 0 |  | AF[35,72] AM[35,72] | N[421] |  |  |  | Blood |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 4462 | b-konedif,baso |  |  | 410 | 106 | 100% | name+values | 0 | [0.1, 0.2, 0.2, 0.3, 0.3, 0.4, 0.4, 0.5, 0.6] |  |  |  |  |  | Blood |  | Basophils/100 leukocytes in Blood by Automated count |
| 4463 | b-konedif,eos |  |  | 410 | 106 | 100% | name+values | 0 | [0.2, 1, 1.5, 2.1, 2.6, 3.2, 3.6, 4.5, 5.4] |  |  |  |  |  | Blood |  | Eosinophils/100 leukocytes in Blood by Automated count |
| 4464 | b-konedif,lymf |  |  | 410 | 106 | 100% | name+values | 0 | [16.2, 18.5, 20.7, 23, 25.5, 27.5, 29.6, 33, 37.5] |  |  |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 4465 | b-konedif,lymph | % | % | 1312 | 591 | 100% | name+unit+values | 0 | [18, 23, 26, 29, 31, 34, 36, 39, 43] |  |  |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 4466 | b-konedif,monos |  |  | 410 | 106 | 100% | name+values | 0 | [6, 7, 7.8, 8.4, 9, 9.7, 10.2, 11, 12.4] |  |  |  |  |  | Blood |  | Monocytes/100 leukocytes in Blood by Automated count |
| 4467 | b-konedif,mxd | % | % | 1306 | 588 | 100% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 11, 12, 14] |  |  |  |  |  | Blood |  | Mid-sized cells/100 leukocytes in Blood by Automated count |
| 4468 | b-konedif,neut | % | % | 1304 | 587 | 100% | name+unit+values | 0 | [47, 51, 55, 57, 60, 63, 66, 69, 74] |  |  |  |  |  | Blood |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 4469 | b-konedif,neutro |  |  | 412 | 106 | 100% | name+values | 0 | [48.6, 54.1, 57, 59.4, 61.9, 64.1, 67.1, 70, 73.6] |  |  |  |  |  | Blood |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 4470 | b-konedif,neuttot | e9/l | e9/l | 1301 | 586 | 100% | name+unit+values | 0 | [2.4, 2.8, 3, 3.3, 3.7, 4.1, 4.6, 5.2, 6.3] |  |  |  |  |  | Blood |  | Neutrophils [#/volume] in Blood by Automated count |
| 4471 | b-tdif-fc |  |  | 302 | 233 | 100% | name | 100 |  |  | N[38] |  |  |  | Blood | Flow cytometry | Differential panel - Blood by Flow cytometry |
| 4472 | konediffi,baso | % | % | 2384 | 778 | 100% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 1, 1, 1] |  |  |  |  |  |  |  | Basophils/100 leukocytes in Blood by Automated count |
| 4473 | konediffi,eos | % | % | 2392 | 779 | 100% | name+unit+values | 0 | [1, 1, 2, 2, 3, 3, 4, 5, 6] |  |  |  |  |  |  |  | Eosinophils/100 leukocytes in Blood by Automated count |
| 4474 | konediffi,lym | % | % | 2407 | 780 | 100% | name+unit+values | 0 | [16, 20, 24, 27, 29, 32, 34, 37, 42] |  |  |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 4475 | konediffi,mono | % | % | 2404 | 780 | 100% | name+unit+values | 0 | [6, 7, 8, 9, 9, 10, 10, 11, 12] |  |  |  |  |  |  |  | Monocytes/100 leukocytes in Blood by Automated count |
| 4476 | konediffi,neut | % | % | 2399 | 779 | 100% | name+unit+values | 0 | [43, 48, 52, 54, 57, 60, 63, 67, 73] |  |  |  |  |  |  |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 4477 | konediffi,neuttot | e9/l | e9/l | 2378 | 778 | 100% | name+unit+values | 0 | [2.1, 2.5, 2.9, 3.3, 3.6, 4, 4.6, 5.5, 7.1] |  |  |  |  |  |  |  | Neutrophils [#/volume] in Blood by Automated count |
| 4478 | s-tif1g-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] | POS <1%, NEG 99% |  |  | Serum | Qualitative test (also semi-quantitative) | TIF1-gamma Ab [Presence] in Serum |
| 4479 | tif1y |  |  | 1433 | 1286 | 100% | name | 100 |  |  | N[26] | POS <1%, NEG 90% |  |  |  |  | TIF1-gamma Ab [Presence] in Serum |

