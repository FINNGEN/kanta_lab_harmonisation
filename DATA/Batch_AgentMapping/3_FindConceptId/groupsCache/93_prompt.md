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
Here is group 93.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3048469 | 10-Hydroxycarbazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3027159 | OXcarbazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3018980 | carBAMazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,570 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,020 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3014724 | Creatinine [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 73,970 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 880,220 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 1.000 | 1,900 |
| 3007196 | Creatinine [Moles/volume] in Dialysis fluid | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3037441 | Creatinine [Moles/volume] in Peritoneal dialysis fluid | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3038385 | Creatinine [Moles/volume] in Peritoneal fluid | LOINC | TRUE | umol/L | 1.000 | 0 |
| 40771922 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by based on 1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 407,178,970 |
| 40763013 | Perphenazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 79,800 |
| 21491863 | Macroprolactin/Prolactin in Serum or Plasma | LOINC | TRUE | % | 0.979 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.961 | 6,710 |
| 3041045 | Creatinine [Moles/volume] in 24 hour Peritoneal dialysis fluid | LOINC | TRUE | umol/L | 0.958 | 0 |
| 3041197 | Creatinine [Moles/volume] in 24 hour Dialysis fluid | LOINC | TRUE | umol/L | 0.957 | 0 |
| 3001139 | carBAMazepine free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.953 | 0 |
| 3028639 | carBAMazepine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.952 | 585,630 |
| 1617628 | carBAMazepine [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.942 | 0 |
| 3048925 | Creatinine [Mass/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mg/L | 0.937 | 18,680 |
| 3005839 | 10-Hydroxycarbazepine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.936 | 13,990 |
| 3022673 | Creatinine [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.934 | 20,650 |
| 3009079 | Perphenazine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.934 | 0 |
| 3015160 | Creatine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.934 | 204,570 |
| 36303754 | OXcarbazepine [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.933 | 0 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.933 | 0 |
| 3042112 | Creatinine [Moles/time] in 12 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.932 | 0 |
| 21492443 | Creatinine [Moles/volume] in Peritoneal dialysis fluid --overnight dwell | LOINC | TRUE | umol/L | 0.932 | 0 |
| 40764999 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.932 | 12,293,620 |
| 1617081 | carBAMazepine [Moles/volume] in Serum or Plasma --peak | LOINC | TRUE | umol/L | 0.931 | 0 |
| 3016647 | Creatinine [Mass/volume] in Peritoneal fluid | LOINC | TRUE | ug/L | 0.931 | 38,440 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 1,509,540 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 0.930 | 185,449,030 |
| 43055514 | Macroprolactin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.929 | 0 |
| 3040071 | Creatinine [Moles/time] in 24 hour Body fluid | LOINC | TRUE | umol/(24.h) | 0.926 | 0 |
| 3036148 | OXcarbazepine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 18,580 |
| 3042571 | Creatinine [Moles/time] in 24 hour Dialysis fluid | LOINC | TRUE | umol/(24.h) | 0.926 | 0 |
| 3052562 | Creatinine [Moles/volume] in Dialysis fluid --overnight | LOINC | TRUE | umol/L | 0.925 | 0 |
| 40758717 | OXcarbazepine + 10-Hydroxycarbazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.924 | 0 |
| 21491015 | Creatinine [Moles/volume] in Peritoneal dialysis fluid --2 hour dwell specimen | LOINC | TRUE | umol/L | 0.923 | 0 |
| 3032932 | Creatinine [Mass or Moles] in 24 hour Urine | LOINC | TRUE |  | 0.922 | 0 |
| 21491016 | Creatinine [Moles/volume] in Peritoneal dialysis fluid --4 hour dwell specimen | LOINC | TRUE | umol/L | 0.922 | 0 |
| 36660257 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.922 | 5,620,990 |
| 42529228 | Prolactin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*-3.[iU]/L | 0.922 | 0 |
| 3040510 | Creatinine [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.921 | 0 |
| 40760977 | Perphenazine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.920 | 0 |
| 1616777 | Creatinine [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | umol/L | 0.919 | 0 |
| 648759 | Macroprolactin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.918 | 0 |
| 1988208 | Creatinine [Moles/time] in 6 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.918 | 0 |
| 3030104 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (Schwartz)/1.73 sq M | LOINC | TRUE | mL/min | 0.917 | 300,519,620 |
| 3045443 | Creatinine [Moles/time] in 2 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.915 | 0 |
| 40763381 | OXcarbazepine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.912 | 0 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3027569 | carBAMazepine.bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.909 | 40,380 |
| 3029859 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Cystatin C-based formula/1.73 sq M | LOINC | TRUE | mL/min | 0.909 | 1,502,770 |
| 3004239 | Creatinine [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.908 | 1,359,250 |
| 37162432 | Creatinine molar concentration in dialysis fluid | SNOMED | TRUE |  | 0.908 | 0 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.906 | 0 |
| 3043636 | Macroprolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.906 | 7,020 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 646897 | carBAMazepine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.905 | 0 |
| 3016662 | Creatinine [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.903 | 17,918,990 |
| 647047 | Creatinine [Measurement] in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.903 | 0 |
| 3045558 | Creatinine [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | umol/L | 0.903 | 0 |
| 40763014 | Perphenazine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.901 | 0 |
| 648312 | Creatinine [Measurement] in Dialysis fluid | LOINC | FALSE |  | 0.900 | 0 |
| 3965919 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine, Cystatin C and Urea-based formula (CKiD)/1.73 sq M | LOINC | TRUE | mL/min | 0.899 | 0 |
| 44816844 | Macroprolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.899 | 0 |
| 3050975 | Creatinine [Moles/volume] in Dialysis fluid --4 hour specimen | LOINC | TRUE | umol/L | 0.898 | 0 |
| 1002191 | Creatinine [Moles/time] in 5 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.898 | 0 |
| 40760837 | Creatinine [Mass/volume] in 24 hour Peritoneal dialysis fluid | LOINC | TRUE | mg/L | 0.897 | 0 |
| 44816864 | carBAMazepine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.897 | 0 |
| 3023985 | carBAMazepine free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.897 | 7,440 |
| 3028415 | carBAMazepine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.896 | 0 |
| 1619025 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.895 | 19,297,660 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3030244 | Macroprolactin/Prolactin [Mass] in Serum or Plasma | LOINC | TRUE | % | 0.893 | 174,910 |
| 42869913 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among male population | LOINC | TRUE | mL/min | 0.893 | 16,400 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.893 | 17,660 |
| 40763007 | OXcarbazepine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.891 | 0 |
| 1091942 | Creatine/Creatinine [Molar ratio] in Serum or Plasma | LOINC | TRUE | /10*3 | 0.891 | 0 |
| 44816840 | Perphenazine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.889 | 0 |
| 3048276 | Creatinine [Mass/volume] in Peritoneal fluid --pre dialysis | LOINC | TRUE | ug/L | 0.887 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3017250 | Creatinine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.884 | 35,760,710 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.883 | 0 |
| 3022976 | Prolactin [Units/volume] in Serum or Plasma by 3rd IS | LOINC | TRUE |  | 0.882 | 0 |
| 646651 | Prolactin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 3038830 | Creatinine [Moles/volume] in Urine --baseline | LOINC | TRUE | mmol/L | 0.878 | 0 |
| 3022689 | Creatine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.876 | 0 |
| 43055493 | OXcarbazepine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.876 | 0 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.875 | 9,380 |
| 3015481 | Prolactin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.874 | 97,750 |
| 648565 | Perphenazine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.871 | 0 |
| 1092280 | Pregabalin [Presence] in Urine | LOINC | TRUE |  | 0.870 | 0 |
| 3051050 | Macroprolactin/Prolactin [Moles] in Serum or Plasma | LOINC | TRUE | % | 0.870 | 2,870 |
| 40763094 | 10-Hydroxycarbazepine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.870 | 0 |
| 40763015 | Perphenazine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.869 | 0 |
| 3042611 | fluPHENAZine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.865 | 0 |
| 3041578 | Trifluoperazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.865 | 0 |
| 40763219 | Perphenazine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.863 | 0 |
| 3027012 | Platinum [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.857 | 0 |
| 40757506 | Creatinine [Moles/volume] in Pleural fluid | LOINC | TRUE | umol/L | 0.856 | 0 |
| 43055409 | Macroprolactin/Prolactin [Pure mass fraction] in Serum or Plasma | LOINC | TRUE |  | 0.855 | 0 |
| 1259476 | Pregabalin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.851 | 0 |
| 37172807 | Creatine molar concentration in plasma | SNOMED | TRUE |  | 0.851 | 0 |
| 40763008 | OXcarbazepine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.850 | 0 |
| 3014435 | Carbamazepine 10,11-Epoxide [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.843 | 0 |
| 3012731 | Oxazepam [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.843 | 0 |
| 1259775 | Creatine [Moles/volume] in DBS | LOINC | TRUE | mmol/L | 0.843 | 0 |
| 3048406 | Carbamazepine 10,11-epoxide free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.841 | 0 |
| 37170469 | Macroprolactin mass concentration in plasma | SNOMED | TRUE |  | 0.841 | 0 |
| 40765162 | Creatinine [Moles/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | umol/L | 0.838 | 0 |
| 3044558 | Creatinine [Moles/volume] in Serum or Plasma --pre XXX challenge | LOINC | TRUE | umol/L | 0.835 | 0 |
| 3039552 | Creatinine [Moles/volume] in Serum or Plasma --1 hour pre XXX challenge | LOINC | TRUE | umol/L | 0.835 | 0 |
| 3045185 | Creatine [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.835 | 0 |
| 3041320 | Creatinine [Moles/volume] in Serum or Plasma --1 hour post XXX challenge | LOINC | TRUE | umol/L | 0.829 | 0 |
| 44789223 | Macroprolactin measurement | SNOMED | TRUE |  | 0.823 | 0 |
| 46257491 | Pregabalin | CPT4 | TRUE |  | 0.822 | 4,050,120 |
| 3034426 | Prothrombin time (PT) | LOINC | TRUE | s | 0.817 | 241,198,140 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.815 | 7,019,740 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.809 | 3,020 |
| 3016754 | Carbamazepine 10,11-Epoxide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.798 | 7,620 |
| 645718 | Pregabalin [Presence] in Saliva (oral fluid) | LOINC | FALSE |  | 0.792 | 0 |
| 43055077 | 3-Hydroxysuberate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.792 | 0 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.790 | 795,060 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.783 | 192,170 |
| 3041133 | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.778 | 0 |
| 37020221 | Pregabalin [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.777 | 16,400 |
| 40766851 | Pregabalin [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.764 | 10,420 |
| 3043450 | Prothrombin time (PT) factor substitution in Platelet poor plasma by Coagulation assay --1H post incubation with 1:4 normal plasma | LOINC | TRUE | s | 0.764 | 0 |
| 3046608 | Prothrombin time (PT) factor substitution in Platelet poor plasma by Coagulation assay --1H post incubation with normal plasma | LOINC | TRUE | s | 0.763 | 5,340 |
| 3046589 | Prothrombin time (PT) factor substitution in Platelet poor plasma by Coagulation assay --2H post incubation with 1:4 normal plasma | LOINC | TRUE | s | 0.762 | 0 |
| 4245261 | Prothrombin time | SNOMED | TRUE |  | 0.762 | 110,208,370 |
| 44789246 | Pregabalin level | SNOMED | TRUE |  | 0.760 | 0 |
| 3021574 | Platinum [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.758 | 0 |
| 3012916 | Platinum [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.747 | 0 |
| 3029590 | Platinum [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.745 | 0 |
| 646336 | Platinum [Measurement] in Urine | LOINC | FALSE |  | 0.744 | 0 |
| 3040810 | Platinum [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.739 | 0 |
| 3039605 | Platinum [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.726 | 0 |
| 40763178 | Palladium [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.726 | 0 |
| 3001091 | Platinum [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.717 | 0 |
| 3033635 | Gold [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.702 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4222 | -krea | umol/l | umol/l | 810 | 558 | 98% | name+unit+values | 0 | [48, 57, 65, 75, 86, 102, 126, 175, 440] |  | N[270] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4223 | as-krea | umol/l | umol/l | 167 | 112 | 86% | name+unit+values | 0.6 | [53, 62, 76, 86, 116, 256, 431, 493, 621] |  | N[12] |  | As-Kreatiniini |  | Ascitic fluid |  | Creatinine [Moles/volume] in Peritoneal fluid |
| 4224 | b-krea |  |  | 529 | 369 | 100% | name+values | 0.38 | [57, 64, 71, 77, 83, 91, 99, 115, 160] | AF[50,90] AM[60,100] | A[195] |  |  | Kreatiniini | Blood |  | Creatinine [Moles/volume] in Blood |
| 4225 | b-kreatiniini |  |  | 128 | 110 | 72% | name+values | 0 | [66, 72, 76, 83, 89, 97, 104, 125, 162] | AF[50,90] AM[60,100] | N[75];A[53] |  |  |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 4226 | di-krea | umol/l | umol/l | 448 | 61 | 100% | name+unit+values | 0 | [144, 232, 292, 348, 413, 476, 558, 658, 800] |  |  |  | Di-Kreatiniini |  | Dialysis fluid |  | Creatinine [Moles/volume] in Dialysis fluid |
| 4227 | du-krea | mmol | mmol | 1712 | 1226 | 77% | name+unit+values | 0.18 | [3, 5, 6.8, 8, 9, 10, 11.5, 13.3, 16] | AF[6,13] AM[9,19] | N[241];A[736];L[31];H[38] |  | dU-Kreatiniini |  | 24-hour urine |  | Creatinine [Moles/time] in 24 hour Urine |
| 4228 | du-krea |  |  | 493 | 350 | 22% | name+values | 44.02 | [5.7, 7.2, 8, 8.7, 9.1, 9.8, 10.7, 11.9, 14.5] | AF[10,18] AM[10,18] | A[174] |  | dU-Kreatiniini |  | 24-hour urine |  | Creatinine [Moles/time] in 24 hour Urine |
| 4229 | fp-krea | umol/l | umol/l | 784895 | 115485 | 100% | name+unit+values | 0 | [56, 62, 68, 73, 78, 84, 92, 105, 139] | AF[50,90] AM[60,100] MF[50,90] MM[,95] | N[60868];A[230259];L[927];H[11137] |  | fP-Kreatiniini |  | Fasting plasma |  | Creatinine [Moles/volume] in Serum or Plasma --fasting |
| 4230 | fp-krea |  |  | 2724 | 1508 | 0% | name | 100 |  | AF[50,90] AM[60,100] | N[419];A[91] |  | fP-Kreatiniini |  | Fasting plasma |  | Creatinine [Moles/volume] in Serum or Plasma --fasting |
| 4231 | fp-kreatiniini | umol/l | umol/l | 977 | 521 | 100% | name+unit+values | 0 | [55, 62, 67, 71, 76, 82, 88, 98, 113] | AF[50,90] AM[60,100] | N[702];A[59];L[60];H[156] |  |  |  | Fasting plasma |  | Creatinine [Moles/volume] in Serum or Plasma --fasting |
| 4232 | fs-krea | umol/l | umol/l | 310896 | 130801 | 99% | name+unit+values | 0 | [58, 62, 66, 70, 73, 77, 81, 87, 95] | AF[50,90] AM[60,100] MF[50,90] MM[60,100] | N[100268];A[1553];L[8383];H[22197] |  | fS-Kreatiniini |  | Fasting serum |  | Creatinine [Moles/volume] in Serum or Plasma --fasting |
| 4233 | fs-krea |  |  | 1807 | 1469 | 1% | name+values | 71.78 | [63, 66, 70, 73, 76, 80, 84, 90, 98] | AF[50,90] AM[60,100] | N[259];A[23];L[428] |  | fS-Kreatiniini |  | Fasting serum |  | Creatinine [Moles/volume] in Serum or Plasma --fasting |
| 4234 | fs-kreatiniini | umol/l | umol/l | 1124 | 823 | 99% | name+unit+values | 0 | [59, 63, 67, 71, 74, 78, 83, 89, 98] | AF[50,90] AM[60,100] | N[978];A[130] |  |  |  | Fasting serum |  | Creatinine [Moles/volume] in Serum or Plasma --fasting |
| 4235 | fs-pt |  |  | 238 | 201 | 100% | name | 100 |  |  |  |  |  | Platina | Fasting serum |  | Platinum in Serum or Plasma --fasting |
| 4236 | kreatiniini | mmol/l | mmol/l | 501 | 368 | 1% | name+unit+values | 0 | [3.8, 5.3, 6.24, 7.2, 8.3, 9.6, 11.2, 13.4, 18.1] |  | N[407] |  |  |  |  |  | Creatinine [Moles/volume] in Urine |
| 4237 | kreatiniini | umol/l | umol/l | 60566 | 14450 | 95% | name+unit+values | 0 | [56, 63, 69, 75, 81, 90, 100, 117, 154] | AF[50,90] AM[60,100] | N[652];A[23793] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4238 | kreatiniini |  |  | 2799 | 1837 | 4% | name | 100 |  | AF[50,90] AM[60,100] | N[392] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4239 | p-krea | ml/min/173m2 | ml/min/173m2 | 185 | 124 | 0% | name+unit+values | 0 | [61.1, 63.5, 65.5, 68.6, 72, 74.1, 76.4, 79.7, 83.7] |  | N[14];A[171] |  | P -Kreatiniini |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood |
| 4240 | p-krea | umol | umol | 1295 | 373 | 0% | name+unit+values | 0 | [57, 63, 67, 71, 76, 82, 88, 98, 120] | AF[50,90] AM[60,105] | A[314] |  | P -Kreatiniini |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4241 | p-krea | umol/l | umol/l | 8353154 | 426647 | 98% | name+unit+values | 0.02 | [54, 60, 66, 71, 76, 83, 91, 104, 135] | AF[50,90] AM[60,100] MF[10,76] MM[10,76] | N[1667513];A[1724765];AA[35];L[281417];H[746279];HH[13970] |  | P -Kreatiniini |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4242 | p-krea |  |  | 132904 | 61330 | 2% | name | 100 |  | AF[50,90] AM[60,100] MF[50,90] MM[35,95] | N[2226];A[14674];AA[8];L[415];H[57] | ABOVE <1%, BELOW <1% | P -Kreatiniini |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4243 | p-kreatiniini | umol/l | umol/l | 173230 | 44585 | 100% | name+unit+values | 0 | [55, 61, 67, 72, 77, 83, 91, 104, 131] | AF[50,90] AM[60,100] | N[46206];A[39547];L[2783];H[13365] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4244 | p-kreatiniini |  |  | 471 | 410 | 0% | name | 100 |  | AF[50,90] AM[60,100] | N[8] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4245 | p-kreatiniini-vt |  |  | 292 | 202 | 98% | name+values | 0 | [54, 62, 67, 72, 80, 89, 105, 129, 188] |  |  |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4246 | p-prl | mu/l | mu/l | 10969 | 6514 | 98% | name+unit+values | 0 | [139, 185, 223, 260, 305, 361, 435, 568, 902] | AF[102,496] AM[86,324] MF[102,496] | N[872];A[3035];L[63];H[441];HH[29] |  | P -Prolaktiini |  | Plasma |  | Prolactin [Units/volume] in Serum or Plasma |
| 4247 | p-prl |  |  | 173 | 132 | 2% | name | 100 |  | AF[102,496] | A[52] | BELOW 39% | P -Prolaktiini |  | Plasma |  | Prolactin [Units/volume] in Serum or Plasma |
| 4248 | p-prolaktiini | mu/l | mu/l | 462 | 377 | 100% | name+unit+values | 0 | [130, 166, 214, 245, 281, 326, 399, 519, 826] | AF[102,496] AM[86,324] | N[150];A[104];L[8];H[39] |  |  |  | Plasma |  | Prolactin [Units/volume] in Serum or Plasma |
| 4249 | p-pt | s | s | 184 | 25 | 100% | name+unit | 0 |  |  | A[32] |  |  | Platina | Plasma |  | Prothrombin time (PT) in Plasma |
| 4250 | pd-krea | umol/l | umol/l | 1008 | 168 | 97% | name+unit+values | 0.4 | [184, 257, 317, 370, 416, 474, 550, 651, 796] |  | N[96] |  | Pd-Kreatiniini |  | Peritoneal dialysis fluid |  | Creatinine [Moles/volume] in Peritoneal dialysis fluid |
| 4251 | pika-kreatiniini | umol/l | umol/l | 183 | 103 | 100% | name+unit+values | 0 | [52, 58, 64, 70, 76, 84, 91, 103, 130] |  |  |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4252 | plasmankreatiniini(k) | umol/l | umol/l | 3139 | 848 | 100% | name+unit+values | 0 | [47, 55, 61, 68, 76, 85, 97, 116, 152] | AF[50,90] AM[60,100] | N[1602];H[980] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4253 | pregabaliini |  |  | 127 | 72 | 100% | name | 100 |  |  |  | NEG 84% |  |  |  |  | Pregabalin [Presence] |
| 4254 | prolaktiini | mu/l | mu/l | 158 | 129 | 100% | name+unit+values | 0 | [155, 210, 241, 276, 315, 380, 521, 725, 1235] | AF[102,496] AM[86,324] | N[35];A[47];H[12] |  |  |  |  |  | Prolactin [Units/volume] in Serum or Plasma |
| 4255 | provtagnin |  |  | 476 | 225 | 100% | name | 100 |  |  | N[476] |  |  |  |  |  |  |
| 4256 | s-karba | umol/l | umol/l | 3581 | 1194 | 76% | name+unit+values | 0.06 | [18, 22, 25, 28, 30, 33, 35, 39, 44] | AF[20,50] AM[20,50] | N[524];A[620];L[113];H[114] |  | S -Karbamatsepiini |  | Serum |  | Carbamazepine [Moles/volume] in Serum or Plasma |
| 4257 | s-karba |  |  | 1125 | 643 | 24% | name+values | 59.64 | [18, 22, 26, 28, 30, 32, 34, 38, 42] | AF[20,40] AM[20,40] | N[27];A[343];L[136];H[12] | BELOW 33% | S -Karbamatsepiini |  | Serum |  | Carbamazepine [Moles/volume] in Serum or Plasma |
| 4258 | s-krea | umol/l | umol/l | 17889 | 11078 | 95% | name+unit+values | 0 | [58, 64, 68, 72, 76, 81, 86, 93, 107] | AF[50,90] AM[60,100] MF[15,90] | N[12939];A[75];L[337];H[2797] |  | S -Kreatiniini |  | Serum |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4259 | s-krea |  |  | 973 | 830 | 5% | name | 95.27 |  | AF[40,90] AM[60,100] | L[10];H[43] |  | S -Kreatiniini |  | Serum |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4260 | s-kreatiniini | umol/l | umol/l | 927 | 830 | 98% | name+unit+values | 0 | [57, 63, 67, 71, 75, 79, 84, 90, 99] | AF[50,90] AM[60,100] | N[804];H[78] |  |  |  | Serum |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4261 | s-krtiin | umol/l | umol/l | 337 | 253 | 100% | name+unit+values | 0.59 | [53, 58, 63, 66, 70, 74, 79, 86, 91] | AF[50,90] | N[18];A[15];L[9];H[11] |  | S -Kreatiini |  | Serum |  | Creatine [Moles/volume] in Serum or Plasma |
| 4262 | s-ohkarba | umol/l | umol/l | 4339 | 1740 | 84% | name+unit+values | 0.02 | [27, 36, 42, 48, 55, 62, 69, 81, 100] | AF[30,160] AM[30,160] | N[1045];A[453];L[231];H[19] |  | S -Hydroksikarbatsepiini (10-) |  | Serum |  | 10-Hydroxycarbazepine [Moles/volume] in Serum or Plasma |
| 4263 | s-ohkarba |  |  | 823 | 460 | 16% | name+values | 53.95 | [25, 34, 41, 48, 54, 60, 70, 85, 105] | AF[30,120] AM[30,120] | N[7];A[226];L[39] | BELOW 25% | S -Hydroksikarbatsepiini (10-) |  | Serum |  | 10-Hydroxycarbazepine [Moles/volume] in Serum or Plasma |
| 4264 | s-okarba | umol/l | umol/l | 190 | 98 | 52% | name+unit+values | 8.95 | [0.4, 0.4, 0.8, 0.8, 0.8, 1, 1.2, 2, 2] |  | N[11] |  | S -Okskarbatsepiini |  | Serum |  | Oxcarbazepine [Moles/volume] in Serum or Plasma |
| 4265 | s-okarba |  |  | 174 | 101 | 48% | name | 91.38 |  |  |  | BELOW 91% | S -Okskarbatsepiini |  | Serum |  | Oxcarbazepine [Moles/volume] in Serum or Plasma |
| 4266 | s-perfen | nmol/l | nmol/l | 321 | 161 | 77% | name+unit+values | 0.31 | [0.5, 0.8, 1.1, 1.5, 2, 2.6, 3.6, 4.9, 6.9] | AF[1.5,6] AM[1.5,6] | N[68];A[91];L[60];H[9] |  | S -Perfenatsiini |  | Serum |  | Perphenazine [Moles/volume] in Serum or Plasma |
| 4267 | s-prl | miu/l | miu/l | 1647 | 1529 | 5% | name+unit+values | 0 | [99, 123, 142, 161, 182, 206, 242, 295, 454] | AF[96,770] AM[53,360] | N[169];A[21];L[90];H[74] |  | S -Prolaktiini |  | Serum |  | Prolactin [Units/volume] in Serum or Plasma |
| 4268 | s-prl | mu/l | mu/l | 33340 | 19561 | 93% | name+unit+values | 0.12 | [116, 154, 188, 223, 266, 318, 394, 527, 841] | AF[102,496] AM[86,324] MF[50,496] MM[86,324] | N[7521];A[5394];L[647];H[3647] |  | S -Prolaktiini |  | Serum |  | Prolactin [Units/volume] in Serum or Plasma |
| 4269 | s-prl |  |  | 816 | 561 | 2% | name | 100 |  | AF[102,496] AM[86,324] | N[13];A[165];L[130] | BELOW 28% | S -Prolaktiini |  | Serum |  | Prolactin [Units/volume] in Serum or Plasma |
| 4270 | s-prlmakr |  |  | 2058 | 1497 | 100% | name | 100 |  |  | N[114] |  | S -Prolaktiini, makro |  | Serum |  | Macroprolactin in Serum or Plasma |
| 4271 | s-prolaktiini | mu/l | mu/l | 1477 | 1189 | 95% | name+unit+values | 0 | [109, 142, 177, 210, 244, 289, 356, 433, 703] | AF[102,496] AM[,324] | N[46];A[330];H[22] |  |  |  | Serum |  | Prolactin [Units/volume] in Serum or Plasma |
| 4272 | se-krea | umol/l | umol/l | 827 | 352 | 97% | name+unit+values | 0.36 | [49, 68, 90, 140, 255, 331, 414, 523, 775] |  | N[7] |  | Se-Kreatiniini |  | Secretion |  | Creatinine [Moles/volume] in Body fluid |
| 4273 | se-kreatiniini | umol/l | umol/l | 112 | 54 | 100% | name+unit | 0 |  |  | N[19] |  |  |  | Secretion |  | Creatinine [Moles/volume] in Body fluid |
| 4274 | u-krea | mmol/l | mmol/l | 548673 | 155475 | 98% | name+unit+values | 0.02 | [3.1, 4.1, 5, 5.9, 6.9, 8, 9.4, 11.4, 14.7] | AF[1.7,19.4] AM[2.3,23.5] | N[94459];A[3250];L[3168];H[2208] |  | U -Kreatiniini |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 4275 | u-krea | umol/l | umol/l | 4279 | 2778 | 1% | name+unit+values | 0 | [3114, 4108, 4962, 5881, 6826, 7935, 9290, 11120, 14040] |  | N[325] |  | U -Kreatiniini |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 4276 | u-krea |  |  | 5815 | 4800 | 1% | name | 100 |  | AF[1.7,19.4] AM[2.3,23.5] | N[287];A[18];L[14] | BELOW 1% | U -Kreatiniini |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 4277 | u-kreatiniini | mmol/l | mmol/l | 44285 | 26174 | 98% | name+unit+values | 0 | [3.3, 4.2, 5, 5.9, 6.7, 7.7, 9, 10.7, 13.4] | AF[1.7,19.4] AM[2.3,23.5] | N[4559];A[163] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 4278 | u-kreatiniini |  |  | 691 | 183 | 2% | name | 100 |  |  | N[7] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |

