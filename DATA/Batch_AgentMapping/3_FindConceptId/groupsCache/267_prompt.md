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
Here is group 267.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 1.000 | 361,155,380 |
| 3035124 | Erythrocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 72,649,860 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 1.000 | 362,010,460 |
| 3010910 | Erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 1.000 | 11,519,080 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 2,559,630 |
| 3027475 | Erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 1.000 | 91,870 |
| 3028308 | Erythrocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 1.000 | 18,640 |
| 3010144 | Erythrocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 1.000 | 24,580 |
| 3009613 | Erythrocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 1.000 | 37,580 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 1.000 | 10,082,680 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 1.000 | 3,170,000 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 1.000 | 394,980,000 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 1.000 | 232,970 |
| 3024731 | MCV [Entitic mean volume] in Red Blood Cells | LOINC | TRUE | fL | 1.000 | 360,858,490 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.960 | 0 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.956 | 0 |
| 42869584 | Hematocrit [Pure volume fraction] of Venous blood by calculation | LOINC | TRUE |  | 0.948 | 5,970 |
| 42869587 | Hematocrit [Pure volume fraction] of Arterial blood by calculation | LOINC | TRUE |  | 0.945 | 0 |
| 3001494 | Erythrocytes [#/volume] in Urine sediment by Microscopy high power field | LOINC | TRUE | 10*3/L | 0.944 | 12,195,060 |
| 21493866 | Erythrocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*12/L | 0.935 | 0 |
| 3040573 | Erythrocytes [#/volume] in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | 10*6/L | 0.930 | 22,960 |
| 3020762 | Erythrocytes [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.930 | 191,850 |
| 3005064 | Erythrocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*9/L | 0.928 | 14,430 |
| 3000078 | Erythrocytes [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.927 | 626,240 |
| 3014341 | Erythrocytes [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.927 | 131,280 |
| 3012986 | Erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.927 | 21,630 |
| 40760952 | Erythrocytes [#/volume] in Peritoneal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.926 | 10,390 |
| 3020775 | Erythrocytes [#/volume] in Pleural fluid by Automated count | LOINC | TRUE | 10*9/L | 0.922 | 17,540 |
| 3010409 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.920 | 14,509,840 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.915 | 9,094,230 |
| 3034840 | Erythrocytes [#/volume] in Pericardial fluid | LOINC | TRUE | 10*6/L | 0.912 | 1,480 |
| 3026237 | Erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.910 | 228,560 |
| 40770429 | Erythrocytes [#/volume] in Pleural fluid from Fetus | LOINC | TRUE | 10*6/L | 0.910 | 0 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.908 | 1,963,280 |
| 40761545 | Erythrocytes.dysmorphic [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.902 | 151,950 |
| 3015637 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 3003159 | Erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.901 | 80,110 |
| 3002864 | Erythrocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.900 | 4,886,040 |
| 40761550 | Erythrocyte clumps [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.898 | 84,430 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.898 | 221,540 |
| 3038315 | Erythrocytes.dysmorphic/Erythrocytes in Urine sediment by Light microscopy | LOINC | TRUE | % | 0.896 | 94,110 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.892 | 3,715,640 |
| 3034037 | Hematocrit [Volume Fraction] of Mixed venous blood by calculation | LOINC | TRUE | % | 0.891 | 2,510 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.890 | 827,210 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.888 | 12,080 |
| 3052191 | Erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*15/L | 0.886 | 0 |
| 1092445 | Erythrocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.884 | 0 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.883 | 21,201,480 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.879 | 220,404,730 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.877 | 0 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.876 | 211,150 |
| 3027017 | Erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*12/L | 0.875 | 83,150 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.872 | 544,310 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.867 | 64,470 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.867 | 0 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.864 | 0 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.864 | 33,315,770 |
| 3043133 | Erythrocytes.dysmorphic [#/volume] in Urine by Light microscopy | LOINC | TRUE | 10*6/L | 0.863 | 63,330 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.862 | 487,640 |
| 1988124 | Erythrocytes.dysmorphic [Presence] in Urine sediment by Computer assisted method | LOINC | TRUE |  | 0.862 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.862 | 18,125,380 |
| 40761861 | Erythrocytes [#/area] in Semen by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.861 | 4,230 |
| 3029409 | Erythrocytes [#/area] in Synovial fluid by Light microscopy | LOINC | TRUE | /[HPF] | 0.861 | 0 |
| 42869585 | Hematocrit [Pure volume fraction] of Mixed venous blood by calculation | LOINC | TRUE |  | 0.860 | 0 |
| 3039174 | Erythrocytes.dysmorphic G1/Erythrocytes in Urine sediment by Light microscopy | LOINC | TRUE | % | 0.859 | 0 |
| 3047130 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --3rd tube | LOINC | TRUE | 10*6/L | 0.859 | 0 |
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.858 | 71,435,870 |
| 1988449 | Erythrocytes.dysmorphic/Erythrocytes in Urine by Automated count | LOINC | TRUE | % | 0.856 | 0 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.856 | 0 |
| 40760950 | Erythrocytes [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*12/L | 0.856 | 0 |
| 3043031 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --4th tube | LOINC | TRUE | 10*6/L | 0.855 | 0 |
| 46235775 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --1st tube | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 44817126 | Erythrocytes [#/area] in Synovial fluid by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.852 | 0 |
| 3038646 | Erythrocytes [#/volume] in Dialysis fluid by Manual count | LOINC | TRUE | 10*12/L | 0.851 | 1,640 |
| 40765174 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 3048402 | Erythrocytes [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.849 | 1,298,800 |
| 3046467 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --2nd tube | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.848 | 0 |
| 3040005 | Erythroid cells [#/volume] in Blood or Marrow | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 3025298 | Erythrocytes [#/volume] in Pericardial fluid by Manual count | LOINC | TRUE | 10*6/L | 0.847 | 3,210 |
| 3044637 | Erythrocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.846 | 2,430 |
| 40765175 | Nucleated erythrocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*6/L | 0.845 | 0 |
| 40771454 | Erythrocytes [#/volume] by Light microscopy in Urine sediment collected for unspecified duration | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.841 | 15,200 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.839 | 11,134,140 |
| 3042421 | RBC casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.839 | 2,001,330 |
| 3028053 | Eosinophils [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.829 | 28,720 |
| 3023599 | MCV [Entitic mean volume] in Red Blood Cells by Automated count | LOINC | TRUE | fL | 0.825 | 221,833,740 |
| 3051266 | Erythrocytes.non-dysmorphic [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.817 | 0 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 0.812 | 0 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.810 | 39,847,170 |
| 3051950 | MCV [Entitic mean volume] in Cord blood | LOINC | TRUE | fL | 0.796 | 5,060 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.761 | 59,584,140 |
| 37393851 | MCV - Mean corpuscular volume | SNOMED | TRUE |  | 0.760 | 10,899,750 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.758 | 2,795,540 |
| 3049858 | Reticulocyte mean volume [Entitic volume] in Reticulocytes | LOINC | TRUE | fL | 0.733 | 17,080 |
| 3022919 | MCV [Entitic mean volume] in Cord blood by Automated count | LOINC | TRUE | fL | 0.730 | 66,530 |
| 40765003 | MCV [Entitic mean volume] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | fL | 0.723 | 4,570 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11532 | -eryt | e6/l | e6/l | 676 | 587 | 86% | name+unit+values | 0 | [500, 1890, 4900, 13500, 27200, 51600, 96600, 198600, 619200] |  | N[308] |  |  |  |  |  | Erythrocytes [#/volume] in Body fluid |
| 11533 | -eryt |  |  | 112 | 107 | 14% | name | 100 |  |  | N[57] | BELOW 5% |  |  |  |  | Erythrocytes [#/volume] in Body fluid |
| 11534 | ab-erytrosyytit,tilavuusosuus | osuus | osuus | 652 | 403 | 98% | name+unit+values | 0 | [0.3, 0.33, 0.35, 0.37, 0.38, 0.4, 0.42, 0.45, 0.47] |  | A[20];L[268];H[41] |  |  |  | Arterial blood |  | Hematocrit [Volume Fraction] of Arterial blood |
| 11535 | ab-hkr | osuus | osuus | 864 | 535 | 77% | name+unit+values | 0 | [0.3, 0.32, 0.35, 0.37, 0.39, 0.41, 0.42, 0.45, 0.47] |  | A[338] |  |  | Erytrosyytit, tilavuusosuus | Arterial blood |  | Hematocrit [Volume Fraction] of Arterial blood |
| 11536 | ab-hkr |  |  | 263 | 179 | 23% | name+values | 13.31 | [0.31, 0.34, 0.36, 0.38, 0.4, 0.41, 0.42, 0.45, 0.47] |  | A[70] |  |  | Erytrosyytit, tilavuusosuus | Arterial blood |  | Hematocrit [Volume Fraction] of Arterial blood |
| 11537 | as-eryt | e6/l | e6/l | 2136 | 1197 | 82% | name+unit+values | 0 | [67, 200, 380, 600, 1000, 1530, 2690, 5000, 14000] |  | N[632];A[381] |  | As-Erytrosyytit |  | Ascitic fluid |  | Erythrocytes [#/volume] in Peritoneal fluid |
| 11538 | as-eryt |  |  | 471 | 255 | 18% | name | 85.99 |  |  | N[13];H[7] | POS 4%, NEG 43%, BELOW 23% | As-Erytrosyytit |  | Ascitic fluid |  | Erythrocytes [#/volume] in Peritoneal fluid |
| 11539 | b-eryt | % | % | 866 | 404 | 0% | name+unit+values | 0 | [12, 13, 13, 13, 13, 13, 14, 14, 14] | AF[0,15] AM[0,14] | N[740];A[64];H[6] |  | B -Erytrosyytit |  | Blood |  | Erythrocyte distribution width [Ratio] in Blood |
| 11540 | b-eryt | e12/l | e12/l | 11537204 | 476727 | 99% | name+unit+values | 0.02 | [3.3, 3.7, 3.96, 4.17, 4.33, 4.5, 4.65, 4.82, 5.08] | AF[3.9,5.2] AM[4.25,5.7] MF[4,5.2] MM[4,5.3] | N[2135867];A[2720489];L[1341883];H[106809];HH[150] |  | B -Erytrosyytit |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 11541 | b-eryt | e9/l | e9/l | 777 | 638 | 0% | name+unit+values | 0 | [3.9, 4.18, 4.34, 4.46, 4.57, 4.68, 4.82, 4.96, 5.17] |  | N[646] |  | B -Erytrosyytit |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 11542 | b-eryt |  |  | 94422 | 42583 | 1% | name | 100 |  | AF[3.9,5.2] AM[4.25,5.7] MF[3.9,5.2] MM[4.25,5.3] | N[2646];A[21476];L[252];H[14] |  | B -Erytrosyytit |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 11543 | b-erytrosyytit | e12/l | e12/l | 513240 | 101457 | 99% | name+unit+values | 0 | [3.31, 3.7, 4, 4.2, 4.34, 4.5, 4.66, 4.82, 5.1] | AF[3.9,5.2] AM[4.3,5.7] MF[3.9,5.2] MM[4.3,5.7] | N[91155];A[138422];L[34031];H[3421] |  |  |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 11544 | b-erytrosyytit |  |  | 2615 | 1958 | 1% | name | 100 |  | AF[3.9,5.2] AM[4.3,5.7] | N[104] |  |  |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 11545 | b-erytrosyytit(tilavuusosuus) | osuus | osuus | 1808 | 665 | 100% | name+unit+values | 0 | [0.32, 0.35, 0.37, 0.39, 0.4, 0.42, 0.43, 0.44, 0.47] | AF[0.35,0.46] | L[459];H[91] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11546 | b-erytrosyytit,kokojakaumaprosentti | % | % | 616 | 398 | 100% | name+unit+values | 0 | [11.9, 12.2, 12.5, 12.7, 12.8, 13, 13.2, 13.4, 14.2] | AF[,15] AM[,14] | N[590];A[14];H[12] |  |  |  | Blood |  | Erythrocyte distribution width [Ratio] |
| 11547 | b-erytrosyytit,tilavuusosuus | % | % | 123949 | 20807 | 22% | name+unit+values | 0 | [31, 35, 37, 38, 40, 41, 42, 44, 46] | AF[35,46] AM[39,50] MF[35,46] MM[39,50] | N[10925];A[39542];L[789];H[108] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11548 | b-erytrosyytit,tilavuusosuus | osuus | ratio | 433951 | 85573 | 78% | name+unit+values | 0 | [0.31, 0.35, 0.37, 0.39, 0.4, 0.41, 0.42, 0.44, 0.46] | AF[0.35,0.46] AM[0.39,0.5] MF[0.35,0.46] MM[0.39,0.5] | N[93341];A[88509];L[36586];H[4492] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11549 | b-erytrosyytit,tilavuusosuus |  |  | 1983 | 1488 | 0% | name | 100 |  | AF[0.35,0.46] AM[0.39,0.5] | N[108];A[43] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11550 | b-erytrosyytit,tilavuusosuus(hematokriitti) | % | % | 177 | 167 | 100% | name+unit+values | 0 | [40, 41, 42, 42, 43, 44, 45.7, 47, 49] | AF[35,46] AM[39,50] | N[159];A[18] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11551 | b-erytrosyytit,tilavuusosuus,pikahoitoyksiköt |  |  | 258 | 184 | 82% | name+values | 0.39 | [0.29, 0.32, 0.35, 0.36, 0.38, 0.4, 0.41, 0.43, 0.46] |  | A[102] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11552 | b-erytrosyytit,tilavuusosuuspoc-tutkimus | % | % | 584 | 151 | 100% | name+unit+values | 0 | [35.2, 38.4, 40, 40.7, 41.5, 42.4, 43.2, 44.2, 45.9] | AF[35,46] AM[39,50] | N[476];L[85];H[23] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11553 | b-erytrosyyttientilavuusosuus | % | % | 7609 | 3811 | 55% | name+unit+values | 0 | [37.5, 38.7, 39.6, 40.4, 41.1, 41.8, 42.6, 43.6, 45] | AF[35,46] AM[39,50] | N[7364];A[245] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11554 | b-erytrosyyttientilavuusosuus | osuus | % | 6321 | 3290 | 45% | name+unit+values | 0 | [38, 39, 40, 41, 42, 42, 43, 44, 46] | AF[35,46] AM[39,] | N[6098];A[223] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11555 | b-hkr | % | % | 5489471 | 332953 | 47% | name+unit+values | 0 | [30, 33, 36, 38, 39, 41, 42, 43, 45] | AF[35,46] AM[39,50] MF[35,45] MM[35,45] | N[1713334];A[728265];L[904553];H[94863] |  | B -Erytrosyytit, tilavuusosuus |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11556 | b-hkr | fl | fl | 9436 | 6419 | 0% | name+unit+values | 0 | [85, 86, 87, 88, 89, 90, 91, 93, 95] | AF[82,98] AM[82,98] MF[76,92] MM[76,92] | N[5953];L[288];H[179] |  | B -Erytrosyytit, tilavuusosuus |  | Blood |  | MCV [Entitic volume] |
| 11557 | b-hkr | l/l | l/l | 3621 | 1451 | 0% | name+unit+values | 0 | [0.36, 0.38, 0.39, 0.4, 0.41, 0.42, 0.43, 0.442, 0.46] | AF[0.35,0.46] AM[0.39,0.5] | N[1015];A[48];L[421];H[95] |  | B -Erytrosyytit, tilavuusosuus |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11558 | b-hkr | osuus | ratio | 6118946 | 299418 | 52% | name+unit+values | 0.04 | [0.31, 0.34, 0.36, 0.38, 0.4, 0.41, 0.42, 0.44, 0.46] | AF[0.35,0.46] AM[0.39,0.5] MF[0.35,0.46] MM[0.36,0.48] | N[640197];A[1695813];AA[165];L[277718];H[31449] |  | B -Erytrosyytit, tilavuusosuus |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11559 | b-hkr |  |  | 125713 | 49779 | 1% | name | 100 |  | AF[0.35,0.46] AM[0.39,0.5] MF[0.35,0.46] MM[0.39,0.5] | N[2758];A[35142];AA[8];L[298];H[25] |  | B -Erytrosyytit, tilavuusosuus |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11560 | b-hkr(erytrosyytit,tilavuusosuus) | osuus | ratio | 81224 | 15051 | 99% | name+unit+values | 0 | [0.3, 0.34, 0.36, 0.38, 0.39, 0.41, 0.42, 0.44, 0.46] | AF[0.35,0.46] AM[0.39,0.5] MF[0.35,0.46] | A[25409];L[3092];H[301] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11561 | b-hkr(erytrosyytit,tilavuusosuus) |  |  | 699 | 540 | 1% | name | 100 |  | AF[0.35,0.46] AM[0.39,0.5] | A[21] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11562 | b-hkr-vt | % | % | 264 | 239 | 100% | name+unit+values | 0 | [33, 36, 37, 39, 40, 41, 43, 44, 45] |  | N[187];L[70] |  | B -Erytrosyytit, tilavuusosuus, vieritutkimus |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 11563 | b-mcv | fl | fl | 1253 | 819 | 100% | name+unit+values | 0 | [85, 86, 88, 89, 90, 91, 92, 93, 95] | AF[82,98] AM[82,98] | L[35];H[28] |  |  | Erytrosyytit, keskitilavuus | Blood |  | MCV [Entitic volume] |
| 11564 | e-cdw | % | % | 255 | 200 | 100% | name+unit+values | 0 | [12, 13, 13, 13, 13, 14, 14, 14, 15] | AF[,15] | N[20];H[19] |  | E -Erytrosyytit, kokojakaumaindeksi |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 11565 | e-erytrosyytiit,kokojakaumaprosentti | % | % | 2057 | 1182 | 100% | name+unit+values | 0 | [12, 12.3, 12.8, 13, 13, 13, 13.4, 14, 14.1] |  | N[1888];A[169] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 11566 | e-erytrosyytit,keskitilavuus | fl | fl | 171940 | 51123 | 100% | name+unit+values | 0 | [86, 88, 89.2, 91, 92, 93, 95, 96, 99] | AF[82,98] AM[82,98] MF[82,98] MM[82,98] | N[88246];A[15150];L[1669];H[7680] |  |  |  | Erythrocyte |  | MCV [Entitic volume] |
| 11567 | e-erytrosyytit,keskitilavuus |  |  | 274 | 236 | 0% | name | 100 |  | AF[82,98] AM[82,98] | N[116] |  |  |  | Erythrocyte |  | MCV [Entitic volume] |
| 11568 | e-erytrosyytit,keskitilavuus,poc-tutkimus | fl | fl | 584 | 151 | 100% | name+unit+values | 0 | [86.4, 88.4, 89.4, 90.7, 91.8, 92.8, 94, 95.1, 97.2] | AF[82,98] AM[82,98] | N[531] |  |  |  | Erythrocyte |  | MCV [Entitic volume] |
| 11569 | e-erytrosyytit,kokojakauma | % | % | 179386 | 27460 | 99% | name+unit+values | 0 | [12, 13, 13, 13, 14, 14, 15, 16, 17] | AF[,15] AM[,14] MM[,14] | N[42101];A[39867];H[15444] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 11570 | e-erytrosyytit,kokojakauma |  |  | 1225 | 905 | 1% | name | 100 |  | AF[,15] | N[82] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 11571 | e-erytrosyytit,kokojakaumaindeksi | % | % | 92965 | 9344 | 99% | name+unit+values | 0 | [12, 13, 13, 13, 14, 14, 15, 16, 17] | AF[0,15] AM[0,14] MF[0,15] MM[0,15] | N[600];A[14700];H[10337] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 11572 | e-erytrosyytit,kokojakaumaindeksi |  |  | 1065 | 691 | 1% | name | 100 |  | AF[0,15] AM[0,14] |  |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 11573 | e-erytrosyytit,kokojakaumaprosentti | % | % | 37253 | 5197 | 100% | name+unit+values | 0 | [12.5, 12.8, 13.1, 13.4, 13.7, 14.2, 14.6, 15.5, 17] | AF[,15] AM[,14] | N[19];A[646];H[12013] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 11574 | e-erytrosyytit,kokojakumaprosentti | % | % | 749 | 41 | 100% | name+unit | 0 |  |  | A[86] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 11575 | e-erytrosyytit,tilavuus | fl | fl | 45313 | 7875 | 100% | name+unit+values | 0 | [86, 88, 90, 91, 92, 93, 95, 97, 99] | AF[82,98] AM[82,98] | N[4014];A[7686] |  |  |  | Erythrocyte |  | MCV [Entitic volume] |
| 11576 | e-erytrosyyttienkeskitilavuus | fl | fl | 7549 | 3786 | 100% | name+unit+values | 0 | [84.5, 86.4, 87.8, 88.8, 89.9, 91, 92.1, 93.4, 95.3] | AF[82,98] AM[82,98] | N[7045];A[504] |  |  |  | Erythrocyte |  | MCV [Entitic volume] |
| 11577 | e-mcv | % | % | 3171 | 1399 | 0% | name+unit+values | 0 | [12.2, 12.6, 12.8, 13, 13.2, 13.3, 13.6, 14, 14.6] | AF[0,15] AM[0,14] | N[3102];A[62] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 11578 | e-mcv | e12/l | e12/l | 189 | 85 | 0% | name+unit+values | 0 | [3.43, 3.64, 3.85, 3.98, 4.12, 4.25, 4.38, 4.53, 4.78] | AF[3.9,5.2] | N[105] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | Erythrocytes [#/volume] in Blood |
| 11579 | e-mcv | fl | fl | 11731011 | 477102 | 99% | name+unit+values | 0.02 | [85, 87, 89, 90, 91, 93, 94, 96, 99] | AF[82,98] AM[82,98] MF[78,92] MM[75,90] | N[2834921];A[1102854];L[150400];H[507067] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | MCV [Entitic volume] |
| 11580 | e-mcv | l/l | l/l | 172 | 70 | 0% | name+unit+values | 0 | [0.32, 0.35, 0.36, 0.37, 0.38, 0.4, 0.4, 0.41, 0.43] | AF[0.35,0.46] AM[0.39,0.5] | N[121];A[51] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | Hematocrit [Volume Fraction] of Blood |
| 11581 | e-mcv | pg | pg | 773 | 637 | 0% | name+unit+values | 0 | [87, 88, 89, 91, 91, 92, 93, 95, 97] |  | N[725] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | MCV [Entitic volume] |
| 11582 | e-mcv |  |  | 96667 | 43996 | 1% | name | 100 |  | AF[82,98] AM[82,98] MF[82,98] MM[76,98] | N[2783];A[7383];L[210];H[51] |  | E -Erytrosyytit, keskitilavuus |  | Erythrocyte |  | MCV [Entitic volume] |
| 11583 | e-mcv(erytrosyytit,keskitilavuus) | fl | fl | 68488 | 14243 | 99% | name+unit+values | 0 | [85, 87, 89, 90, 92, 93, 95, 97, 99] | AF[82,98] AM[82,98] | A[11277] |  |  |  | Erythrocyte |  | MCV [Entitic volume] |
| 11584 | e-mcv(erytrosyytit,keskitilavuus) |  |  | 599 | 471 | 1% | name | 100 |  | AF[82,98] AM[82,98] |  |  |  |  | Erythrocyte |  | MCV [Entitic volume] |
| 11585 | e-mcv-vt | fl | fl | 264 | 239 | 100% | name+unit+values | 0 | [85, 87, 88, 89, 90, 92, 93, 95, 98] |  | N[229];H[27] |  | E -Erytrosyytit, keskitilavuus, vieritutkimus |  | Erythrocyte |  | MCV [Entitic volume] |
| 11586 | eryt | e6/l | e6/l | 10128 | 5945 | 91% | name+unit+values | 0 | [3.7, 6, 7.8, 9.7, 11.7, 13.8, 17, 23.5, 43.4] | AF[0,20] AM[0,20] | A[339];H[2089];HH[41] |  |  | Erytrosyytit |  |  | Erythrocytes [#/volume] in Urine |
| 11587 | eryt |  |  | 1025 | 807 | 9% | name | 99.32 |  | AF[0,20] AM[0,20] | A[90];H[610];HH[38] | POS <1%, NEG 1%, ABOVE 72% |  | Erytrosyytit |  |  | Erythrocytes [#/volume] in Urine |
| 11588 | erytrosyytit | e12/l | e12/l | 16915 | 4702 | 65% | name+unit+values | 0 | [3.5, 3.9, 4.1, 4.3, 4.4, 4.6, 4.7, 4.9, 5.1] | AF[3.9,5.2] | N[3286];A[4695] |  |  |  |  |  | Erythrocytes [#/volume] in Blood |
| 11589 | erytrosyytit | e6/l | e6/l | 8641 | 4955 | 33% | name+unit+values | 0.06 | [1.6, 2.4, 3.5, 4.8, 6.6, 9.8, 15.5, 30.4, 111.1] | AF[0,18] AM[0,18] MF[0,18] MM[0,18] | N[6288];A[1207];H[941] |  |  |  |  |  | Erythrocytes [#/volume] in Urine |
| 11590 | erytrosyytit |  |  | 568 | 493 | 2% | name | 89.61 |  | AF[3.9,5.2] AM[4.3,5.7] | N[95] | POS 19%, NEG 14%, ABOVE 7% |  |  |  |  | Erythrocytes [#/volume] in Blood |
| 11591 | erytrosyytit(kval) | estimate | estimate | 2448 | 1638 | 84% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[1364] |  |  |  |  |  | Erythrocytes [Presence] in Urine |
| 11592 | erytrosyytit(kval) |  |  | 482 | 331 | 16% | name+values | 11.62 | [1, 1, 1, 1, 2, 2, 3, 3, 3] |  | N[149] | POS 88%, NEG 5% |  |  |  |  | Erythrocytes [Presence] in Urine |
| 11593 | erytrosyytit,keskitilavuus | fl | fl | 1360 | 1054 | 100% | name+unit+values | 0 | [87, 88, 90, 91, 92, 93, 94, 96, 98] | AF[82,98] | N[1232];A[128] |  |  |  |  |  | MCV [Entitic volume] |
| 11594 | erytrosyytit,kokojakauma | % | % | 235 | 173 | 100% | name+unit+values | 0 | [12.6, 12.8, 12.9, 13.2, 13.3, 13.5, 13.8, 14.1, 14.6] |  | N[235] |  |  |  |  |  | Erythrocyte distribution width [Ratio] |
| 11595 | erytrosyytit,kokojakaumaindeksi,osatutk.2474 | % | % | 18679 | 2997 | 99% | name+unit+values | 0 | [12.3, 12.8, 13, 13.2, 13.5, 14, 14.3, 15, 16.6] | AF[,15] AM[,14] | A[663] |  |  |  |  |  | Erythrocyte distribution width [Ratio] |
| 11596 | erytrosyytit,kokojakaumaindeksi,osatutk.2474 |  |  | 144 | 120 | 1% | name | 100 |  |  |  |  |  |  |  |  | Erythrocyte distribution width [Ratio] |
| 11597 | erytrosyytit,nivelnesteestä | e6/l | e6/l | 105 | 74 | 77% | name+unit+values | 0 | [600, 1000, 1000, 2050, 4000, 9000, 18250, 41000, 84000] |  |  |  |  |  |  |  | Erythrocytes [#/volume] in Synovial fluid |
| 11598 | erytrosyytit,tilavuusosuus | osuus | ratio | 16907 | 4697 | 100% | name+unit+values | 0 | [0.33, 0.36, 0.38, 0.4, 0.41, 0.42, 0.43, 0.45, 0.47] | AF[0.35,0.46] | N[3400];A[4027] |  |  |  |  |  | Hematocrit [Volume Fraction] of Blood |
| 11599 | erytrosyytit,virtsa | e6/l | e6/l | 9501 | 3275 | 97% | name+unit+values | 0 | [1.4, 2.2, 3.1, 4.3, 5.9, 8.3, 12.4, 23.2, 74.4] | AF[0,18] AM[0,18] MF[0,18] | N[27];A[2202] |  |  |  |  |  | Erythrocytes [#/volume] in Urine |
| 11600 | erytrosyytit,virtsa |  |  | 322 | 255 | 3% | name | 100 |  | AF[0,18] AM[0,18] |  |  |  |  |  |  | Erythrocytes [#/volume] in Urine |
| 11601 | li-eryt | e6/l | e6/l | 15593 | 10512 | 97% | name+unit+values | 0.12 | [0, 0, 1, 2, 4, 12, 47, 230, 2145] | AF[0,0] AM[0,0] MF[0,1] MM[0,0] | N[1460];A[7387];H[2924] |  | Li-Erytrosyytit |  | Cerebrospinal fluid |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 11602 | li-eryt |  |  | 549 | 477 | 3% | name+values | 73.04 | [0, 0, 0, 0, 2, 6, 15, 74, 530] | AF[0,1] AM[0,1] | A[156];H[46] | BELOW 5% | Li-Erytrosyytit |  | Cerebrospinal fluid |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 11603 | li-erytrosyytit | e6/l | e6/l | 265 | 256 | 91% | name+unit+values | 0 | [0, 0, 1, 1, 3, 8, 25, 108, 666] |  | A[166] |  |  |  | Cerebrospinal fluid |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 11604 | li-erytrosyytit,likvor | e6/l | e6/l | 132 | 118 | 91% | name+unit+values | 0 | [0, 0, 1, 1, 3, 8, 14, 60, 302] |  | A[38];H[40] |  |  |  | Cerebrospinal fluid |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 11605 | pd-eryt | e6/l | e6/l | 388 | 70 | 82% | name+unit+values | 0 | [1, 4, 9, 18, 35, 81, 109, 200, 500] |  | N[13] |  |  | Erytrosyytit | Peritoneal dialysis fluid |  | Erythrocytes [#/volume] in Peritoneal dialysis fluid |
| 11606 | pf-eryt | e6/l | e6/l | 5833 | 4050 | 85% | name+unit+values | 0 | [300, 750, 1470, 2700, 5000, 8970, 16200, 36800, 109000] |  | N[2314];A[121] |  | Pf-Erytrosyytit |  | Pleural fluid |  | Erythrocytes [#/volume] in Pleural fluid |
| 11607 | pf-eryt |  |  | 1029 | 855 | 15% | name+values | 87.17 | [400, 700, 1188, 2000, 2800, 4600, 11700, 20600, 53300] |  | N[44] | POS 9%, NEG 12%, BELOW 49% | Pf-Erytrosyytit |  | Pleural fluid |  | Erythrocytes [#/volume] in Pleural fluid |
| 11608 | se-erytrosyytit |  |  | 216 | 30 | 93% | name | 100 |  |  | N[21] |  |  |  | Secretion |  | Erythrocytes [#/volume] in Body fluid |
| 11609 | sy-eryt | e6/l | e6/l | 3691 | 2729 | 60% | name+unit+values | 0 | [37, 106, 340, 814, 2100, 5600, 12000, 30000, 86500] | AF[0,2] AM[0,2] | N[71];A[1056];H[396];HH[228] |  | Sy-Erytrosyytit |  | Synovial fluid |  | Erythrocytes [#/volume] in Synovial fluid |
| 11610 | sy-eryt |  |  | 2452 | 1848 | 40% | name+values | 87.81 | [55, 180, 490, 1310, 2090, 4000, 8620, 20400, 66000] | AF[0,0] | N[153];A[37];H[58];HH[70] | POS 6%, NEG 17%, ABOVE <1%, BELOW 48% | Sy-Erytrosyytit |  | Synovial fluid |  | Erythrocytes [#/volume] in Synovial fluid |
| 11611 | u-eryt | e6/l | e6/l | 457553 | 135616 | 95% | name+unit+values | 0.07 | [1.3, 3, 5, 7, 9.5, 13, 20, 36, 120] | AF[0,15] AM[0,15] MF[0,18] MM[0,10] | N[100205];A[74783];H[73843] | POS <1% | U -Erytrosyytit |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 11612 | u-eryt | form | form | 1195 | 543 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 5] | AF[0,2] AM[0,2] | N[998] |  | U -Erytrosyytit |  | Urine |  | Erythrocytes [#/area] in Urine sediment by Microscopy high power field |
| 11613 | u-eryt | u/field | u/field | 3775 | 2014 | 1% | name+unit+values | 0.74 | [0, 0, 0, 0, 1, 1, 2, 3, 5] | AF[0,2] AM[0,2] | N[1291];A[102];H[19] |  | U -Erytrosyytit |  | Urine |  | Erythrocytes [#/area] in Urine sediment by Microscopy high power field |
| 11614 | u-eryt |  |  | 19189 | 12395 | 4% | name | 100 |  | AF[0,10] AM[0,10] MF[0,18] MM[0,10] | N[2528];A[4108];H[3595] | POS 4%, NEG 11%, ABOVE 42%, BELOW <1% | U -Erytrosyytit |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 11615 | u-eryt-o | estimate | estimate | 112171 | 40237 | 24% | name+unit+values | 5.39 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[5959] |  | U -Erytrosyytit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Erythrocytes [Presence] in Urine |
| 11616 | u-eryt-o | form | form | 706 | 477 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 2] | AM[0,0] | N[647] |  | U -Erytrosyytit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Erythrocytes [Presence] in Urine |
| 11617 | u-eryt-o |  |  | 352839 | 123314 | 76% | name+values | 69.24 | [0, 0, 0, 1, 1, 1, 2, 2, 3] |  | N[36461];A[47727] | POS 33%, NEG 52% | U -Erytrosyytit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Erythrocytes [Presence] in Urine |
| 11618 | u-erytdys |  |  | 362 | 323 | 100% | name | 100 |  |  | N[23];A[16] |  | U -Erytrosyytit, dysmorfiset |  | Urine |  | Erythrocytes.dysmorphic in Urine |
| 11619 | u-erytrosyytit | e6/l | e6/l | 47284 | 21865 | 94% | name+unit+values | 0.01 | [1.6, 3, 4.3, 6.2, 8.6, 11.5, 16.2, 27.8, 77.7] | AF[0,20] AM[0,18] MF[0,18] MM[0,18] | N[6057];A[7759];H[4351] |  |  |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 11620 | u-erytrosyytit |  |  | 2881 | 1947 | 6% | name+values | 86.19 | [0, 0, 0, 1, 3, 5, 11, 27, 79] | AF[0,20] AM[0,20] | N[257];A[470];H[1426] | POS <1%, NEG 1%, ABOVE 62% |  |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 11621 | u-erytrosyytit(kval) | estimate | estimate | 13311 | 7239 | 21% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[125] |  |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 11622 | u-erytrosyytit(kval) |  |  | 48718 | 19336 | 79% | name+values | 89.86 | [1, 1, 1, 1, 1, 2, 2, 3, 3] |  | N[9275];A[947] | POS 38%, NEG 61% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 11623 | u-erytrosyytit,kval |  |  | 1479 | 771 | 100% | name | 100 |  |  | A[579] | POS 40%, NEG 60% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 11624 | u-erytrosyytitkval |  |  | 365 | 274 | 100% | name | 95.89 |  |  | N[277];A[71] | POS 24%, NEG 72% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 11625 | vb-hkr-vt |  |  | 160 | 107 | 72% | name+values | 5 | [0.32, 0.36, 0.4, 0.45, 0.53, 35, 39, 42, 44] |  | N[27] |  |  | Erytrosyytit, tilavuusosuus, vieritutkimus | Venous blood |  | Hematocrit [Volume Fraction] of Venous blood |

