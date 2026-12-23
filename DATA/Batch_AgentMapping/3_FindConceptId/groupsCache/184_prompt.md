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
Here is group 184.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 1.000 | 6,429,010 |
| 3043614 | Bacteria identified in Aspirate by Culture | LOINC | TRUE |  | 1.000 | 55,840 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 12,736,890 |
| 1092251 | Bacteria identified in Bronchoalveolar lavage by Culture | LOINC | TRUE |  | 1.000 | 0 |
| 3023419 | Bacteria identified in Sputum by Culture | LOINC | TRUE |  | 1.000 | 992,120 |
| 3016914 | Bacteria identified in Cerebral spinal fluid by Culture | LOINC | TRUE |  | 1.000 | 87,480 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 1.000 | 1,859,200 |
| 3011298 | Bacteria identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 1.000 | 565,670 |
| 3025941 | Bacteria identified in Stool by Culture | LOINC | TRUE |  | 1.000 | 307,380 |
| 3012475 | Bacteria identified in Throat by Culture | LOINC | TRUE |  | 1.000 | 765,930 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 3053028 | Streptococcus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 5,980 |
| 3024135 | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 1.000 | 60,470 |
| 3025099 | Bacteria identified in Sputum by Respiratory culture | LOINC | TRUE |  | 0.945 | 835,070 |
| 3045360 | Bacteria identified in Bronchoalveolar lavage by Aerobe culture | LOINC | TRUE |  | 0.938 | 4,790 |
| 1470002 | Bacteria identified in Abscess by Anaerobe culture | LOINC | TRUE |  | 0.930 | 0 |
| 3008582 | Bacteria identified in Aspirate by Aerobe culture | LOINC | TRUE |  | 0.928 | 6,600 |
| 3024447 | Bacteria identified in Specimen by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.927 | 125,120 |
| 3025722 | Staphylococcus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.926 | 5,200 |
| 3011797 | Bacteria identified in Abscess by Aerobe culture | LOINC | TRUE |  | 0.925 | 26,320 |
| 3024461 | Microorganism identified in Specimen by Culture | LOINC | TRUE |  | 0.924 | 3,642,490 |
| 3025233 | Bacteria identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.921 | 29,730 |
| 3044387 | Bacteria # 2 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.917 | 0 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3023470 | Bacteria # 2 identified in Stool by Culture | LOINC | TRUE |  | 0.913 | 0 |
| 40763313 | Bacteria identified in Bone marrow by Culture | LOINC | TRUE |  | 0.912 | 0 |
| 3053009 | Bacteria # 3 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.911 | 0 |
| 37019773 | Bacteria identified in Genital specimen by Anaerobe culture | LOINC | TRUE |  | 0.910 | 0 |
| 3014398 | Bacteria identified in Bone by Aerobe culture | LOINC | TRUE |  | 0.909 | 60,660 |
| 3048895 | Bacteria # 8 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.908 | 0 |
| 3042975 | Streptococcus sp identified in Isolate by Organism specific culture | LOINC | TRUE |  | 0.908 | 3,100 |
| 36305419 | Bacteria identified in Cerebral spinal fluid by Aerobe culture | LOINC | TRUE |  | 0.908 | 0 |
| 3043307 | Bacteria # 4 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.908 | 0 |
| 3045560 | Bacteria # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.907 | 191,810 |
| 3049818 | Bacteria # 7 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.906 | 0 |
| 3035740 | Bacteria identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.905 | 316,740 |
| 3000455 | Bacteria identified in Stool by Anaerobe culture | LOINC | TRUE |  | 0.905 | 0 |
| 3024740 | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.903 | 1,086,600 |
| 3046547 | Bacteria # 3 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.903 | 0 |
| 3006673 | Bacteria identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.902 | 8,950 |
| 3046504 | Bacteria # 5 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.901 | 0 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 0.899 | 85,160 |
| 3003776 | Bacteria # 4 identified in Stool by Culture | LOINC | TRUE |  | 0.899 | 0 |
| 1176092 | Bacteria identified in Lower respiratory specimen by Anaerobe culture | LOINC | TRUE |  | 0.898 | 0 |
| 3015532 | Bacteria identified in Bronchial specimen by Aerobe culture | LOINC | TRUE |  | 0.897 | 7,490 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 3000521 | Bacteria # 3 identified in Stool by Culture | LOINC | TRUE |  | 0.896 | 0 |
| 3046647 | Bacteria # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.895 | 119,400 |
| 3018069 | Bacteria identified in Genital specimen by Aerobe culture | LOINC | TRUE |  | 0.894 | 957,190 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 3002687 | Bacteria # 5 identified in Stool by Culture | LOINC | TRUE |  | 0.893 | 0 |
| 3023764 | Bacteria identified in Specimen by Respiratory culture | LOINC | TRUE |  | 0.892 | 1,460,670 |
| 3016437 | Bacteria identified in Aspirate by Anaerobe culture | LOINC | TRUE |  | 0.892 | 5,930 |
| 3005745 | Bacteria identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.891 | 69,300 |
| 3001028 | Bacteria # 6 identified in Stool by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3053320 | Bacteria # 2 identified in Blood by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3045058 | Bacteria # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 149,150 |
| 3043867 | Bacteria # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 1092049 | Bacteria identified in Bronchial specimen by Culture | LOINC | TRUE |  | 0.889 | 0 |
| 46234833 | Bacteria identified in Abscess by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.888 | 0 |
| 3044420 | Bacteria # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.888 | 0 |
| 37020691 | Bacteria identified in Upper respiratory specimen by Aerobe culture | LOINC | TRUE |  | 0.888 | 0 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 46234834 | Bacteria identified in Bone by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.884 | 62,530 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 36303545 | Bacteria identified in Cerebral spinal fluid by Anaerobe culture | LOINC | TRUE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 1246791 | Identification of bacteria in sputum by culture | SNOMED | TRUE |  | 0.879 | 0 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3045873 | Bacteria identified in Nasopharynx by Culture | LOINC | TRUE |  | 0.875 | 2,120 |
| 3040138 | Bacteria identified in Sputum tracheal aspirate by Culture | LOINC | TRUE |  | 0.875 | 0 |
| 36304569 | Bacteria identified in Bronchoalveolar lavage by Anaerobe culture | LOINC | TRUE |  | 0.875 | 0 |
| 3049876 | Bacteria # 3 identified in Blood by Culture | LOINC | TRUE |  | 0.872 | 0 |
| 1469525 | Bacteria identified in Pus by Culture | LOINC | TRUE |  | 0.868 | 0 |
| 36303914 | Fungus identified in Bronchoalveolar lavage by Culture | LOINC | TRUE |  | 0.868 | 23,380 |
| 3012809 | Bacteria # 2 identified in Bone by Aerobe culture | LOINC | TRUE |  | 0.867 | 0 |
| 3000686 | Virus identified in Throat by Culture | LOINC | TRUE |  | 0.864 | 0 |
| 3013301 | Bacteria # 4 identified in Bone by Aerobe culture | LOINC | TRUE |  | 0.862 | 0 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.861 | 3,361,380 |
| 3002996 | Fungus identified in Cerebral spinal fluid by Culture | LOINC | TRUE |  | 0.859 | 6,910 |
| 3015969 | Actinobacillus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.859 | 0 |
| 3000448 | Bacteria # 2 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.858 | 0 |
| 3027326 | Bacteria # 3 identified in Bone by Aerobe culture | LOINC | TRUE |  | 0.857 | 0 |
| 3020356 | Listeria sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.856 | 0 |
| 3014365 | Bacteria # 6 identified in Bone by Aerobe culture | LOINC | TRUE |  | 0.855 | 0 |
| 3036266 | Bacteria # 2 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.854 | 0 |
| 3011116 | Haemophilus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.854 | 0 |
| 3028371 | Actinomyces sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.854 | 13,720 |
| 3017611 | Mycoplasma sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.854 | 4,240 |
| 3010729 | Bacteria # 5 identified in Bone by Aerobe culture | LOINC | TRUE |  | 0.853 | 0 |
| 3019415 | Bacteria identified in Food by Culture | LOINC | TRUE |  | 0.853 | 0 |
| 3002611 | Bacteria # 4 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.851 | 0 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 0.851 | 598,290 |
| 40770955 | Bacteria identified in Blood product unit by Culture | LOINC | TRUE |  | 0.850 | 3,860 |
| 3020072 | Bacteria # 6 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.850 | 0 |
| 3035949 | Bacteria identified in Bone marrow by Aerobe culture | LOINC | TRUE |  | 0.850 | 0 |
| 3019101 | Bacteria # 6 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.849 | 0 |
| 3005702 | Mycobacterium sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.849 | 492,150 |
| 3001248 | Bacteria # 5 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.849 | 0 |
| 3002416 | Bacteria # 4 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.847 | 0 |
| 3000088 | Virus identified in Cerebral spinal fluid by Culture | LOINC | TRUE |  | 0.847 | 2,970 |
| 3044495 | Bacteria identified in Tissue by Culture | LOINC | TRUE |  | 0.846 | 3,220,380 |
| 3044670 | Neisseria sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.842 | 0 |
| 43533982 | Bacteria identified in Mouth by Culture | LOINC | TRUE |  | 0.842 | 58,690 |
| 1092021 | Bacteria [#/volume] in Bronchoalveolar lavage by Culture | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 3029151 | Bacteria identified in Bronchial specimen | LOINC | TRUE |  | 0.840 | 81,610 |
| 3003509 | Bacteria # 3 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.839 | 0 |
| 3040827 | Bacteria identified in Anal by Culture | LOINC | TRUE |  | 0.839 | 32,680 |
| 3024194 | Bacteria identified in Pleural fluid by Culture | LOINC | TRUE |  | 0.837 | 59,260 |
| 46235131 | Bacteria identified in Cerebral spinal fluid by Latex agglutination | LOINC | TRUE |  | 0.835 | 0 |
| 3036007 | Streptococcus agalactiae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.834 | 41,320 |
| 1469672 | Bacteria identified in Pus by Anaerobe culture | LOINC | TRUE |  | 0.832 | 0 |
| 3005214 | Streptococcus.beta-hemolytic [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.827 | 5,460 |
| 3000186 | Fungus identified in Aspirate by Culture | LOINC | TRUE |  | 0.823 | 17,260 |
| 3042936 | Bacteria identified in Isolate by Culture | LOINC | TRUE |  | 0.816 | 2,444,890 |
| 3015055 | Bacteria identified in Amniotic fluid by Culture | LOINC | TRUE |  | 0.811 | 0 |
| 3016298 | Mycobacterium sp identified in Cerebral spinal fluid by Organism specific culture | LOINC | TRUE |  | 0.809 | 7,880 |
| 3003714 | Bacteria identified in Wound by Culture | LOINC | TRUE |  | 0.808 | 1,260,350 |
| 1092302 | Bacteria identified in Surgical wound by Culture | LOINC | TRUE |  | 0.799 | 0 |
| 1091594 | Streptococcus.beta-hemolytic [Presence] in Specimen | LOINC | TRUE |  | 0.799 | 0 |
| 645850 | Bacteria identified in Fistula by Culture | LOINC | FALSE |  | 0.798 | 0 |
| 1761772 | Urinary tract pathogens panel - Urine by Culture | LOINC | TRUE |  | 0.786 | 0 |
| 3022562 | Streptococcus pyogenes [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.780 | 96,860 |
| 3011263 | Bordetella pertussis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.776 | 0 |
| 3042736 | Bacteria [Presence] in Specimen | LOINC | TRUE |  | 0.774 | 0 |
| 4211363 | Bacterial culture and sensitivity | SNOMED | TRUE |  | 0.769 | 0 |
| 36305005 | Neisseria meningitidis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.766 | 0 |
| 3026966 | Neisseria gonorrhoeae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.764 | 4,500 |
| 40767123 | Mycobacterium sp [Presence] in Blood by Organism specific culture | LOINC | TRUE |  | 0.756 | 0 |
| 3043079 | Bacterial Ag panel - Urine | LOINC | TRUE |  | 0.751 | 0 |
| 1761482 | Bacteria [#/volume] in Urine by Culture | LOINC | TRUE | 10*6/L | 0.750 | 0 |
| 46236183 | Bacillus cereus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.749 | 0 |
| 37019628 | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.748 | 0 |
| 1092057 | Bacteria [#/volume] in Semen by Culture | LOINC | TRUE | 10*9/L | 0.745 | 0 |
| 3020896 | Bacterial susceptibility panel | LOINC | TRUE |  | 0.743 | 1,810 |
| 42529411 | Gastrointestinal pathogens panel - Stool by Culture | LOINC | TRUE |  | 0.739 | 0 |
| 1091245 | Enteric bacteria panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.739 | 0 |
| 36659777 | Mycobacterial stain and culture panel - Specimen | LOINC | TRUE |  | 0.737 | 0 |
| 4024509 | Urine culture | SNOMED | TRUE |  | 0.731 | 1,432,840 |
| 36203273 | Bacterial identification and susceptibility panel - Isolate | LOINC | TRUE |  | 0.727 | 0 |
| 21492659 | Gastrointestinal pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.726 | 72,560 |
| 2720515 | Culture, bacterial, urine; quantitative, sensitivity study | HCPCS | TRUE |  | 0.723 | 20,840 |
| 4014502 | Bacterial culture, urine, with organism identification | SNOMED | TRUE |  | 0.722 | 29,299,330 |
| 21493361 | Gastrointestinal pathogens DNA and RNA panel - Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.721 | 2,480 |
| 36659872 | Clostridioides difficile toxin and BI-NAP1-027 strain DNA panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.715 | 7,670 |
| 4098501 | Culture and susceptibility | SNOMED | TRUE |  | 0.715 | 0 |
| 43055688 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen | LOINC | TRUE |  | 0.714 | 109,370 |
| 4015312 | Stool culture for bacteria | SNOMED | TRUE |  | 0.710 | 0 |
| 3965612 | Streptococcus agalactiae [Susceptibility] in Urine by Culture | LOINC | TRUE |  | 0.705 | 0 |
| 1617182 | Acanthamoeba sp and Naegleria fowleri and Balamuthia mandrillaris DNA panel - Specimen | LOINC | TRUE |  | 0.705 | 0 |
| 40763620 | Respiratory pathogens DNA and RNA 12b panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.701 | 3,990 |
| 1092116 | Bacteria DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.693 | 0 |
| 1001706 | Mumps virus RNA and N gene panel - Specimen | LOINC | TRUE |  | 0.692 | 0 |
| 36305444 | Trichomonas vaginalis and Mycoplasma genitalium DNA panel - Specimen | LOINC | TRUE |  | 0.692 | 0 |
| 1092191 | Enteric pathogen panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.687 | 0 |
| 37021149 | Gastrointestinal parasitic pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.685 | 0 |
| 1616367 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.682 | 0 |
| 4039859 | Bacterial nucleic acid assay | SNOMED | TRUE |  | 0.678 | 0 |
| 40765163 | Bordetella sp DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.677 | 113,860 |
| 3029826 | Respiratory pathogens DNA and RNA 12a panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.674 | 40,080 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7940 | -bakteeri,viljely |  |  | 826 | 614 | 100% | name | 100 |  |  | A[55] |  |  |  |  |  | Bacteria identified in Specimen by Culture |
| 7941 | -bakteeriviljely,aerobi |  |  | 6373 | 2808 | 100% | name | 100 |  |  | N[119] | NEG 90% |  |  |  |  | Bacteria identified in Specimen by Aerobe culture |
| 7942 | -bakteeriviljely,anaerobi |  |  | 6364 | 2805 | 100% | name | 100 |  |  | N[130] | NEG 90% |  |  |  |  | Bacteria identified in Specimen by Anaerobe culture |
| 7943 | -baktvi |  |  | 1842 | 1440 | 100% | name | 100 |  |  | N[94] |  | -Bakteeri, viljely |  |  |  | Bacteria identified in Specimen by Culture |
| 7944 | -strjvi |  |  | 4358 | 3639 | 100% | name | 100 |  |  | N[1091];A[1346] | NEG 3% | -Streptococcus, jatkoviljely (seulottu näyte) |  |  |  | Streptococcus sp identified in Specimen by Organism specific culture |
| 7945 | af-baktvi |  |  | 262 | 180 | 100% | name | 100 |  |  | A[55] |  |  | Bakteeri, viljely; -Bakteeri, viljely; Bakteeri, viljely suonikanyylista; Bakteeri, viljely peritoneaalidialyysinesteestä | Aspiration fluid |  | Bacteria identified in Aspirate by Culture |
| 7946 | b-bakteeri,jatkoviljely(verestä),seulottunäyte |  |  | 745 | 315 | 100% | name | 100 |  |  | A[513] |  |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 7947 | b-bakteeri,jatkoviljely,seulottunäyte |  |  | 1027 | 459 | 100% | name | 100 |  |  | N[97];A[854] | NEG 1% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 7948 | b-bakteeri,veriviljely,seulonta |  |  | 753 | 327 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Bacteria [Presence] in Blood by Culture |
| 7949 | b-bakteeri,viljely |  |  | 4673 | 2272 | 100% | name | 100 |  |  | N[574];A[38] | POS 2%, NEG 36% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 7950 | b-bakteeri,viljely,seulonta |  |  | 7807 | 2297 | 100% | name | 100 |  |  |  | NEG 90% |  |  | Blood |  | Bacteria [Presence] in Blood by Culture |
| 7951 | b-bakteeri,viljelyverestä |  |  | 5977 | 2497 | 100% | name | 100 |  |  | N[38] | POS <1%, NEG 9% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 7952 | b-baktvi |  |  | 536752 | 126945 | 100% | name | 100 |  |  | N[95458];A[4115] | POS <1%, NEG 63% | B -Bakteeri, viljely |  | Blood |  | Bacteria identified in Blood by Culture |
| 7953 | bakteeri,jatkoviljely,veriviljelynäytteestä |  |  | 110 | 40 | 100% | name | 100 |  |  | A[47] |  |  |  |  |  | Bacteria identified in Blood by Culture |
| 7954 | bakteeri,jatkoviljelyvirtsasta |  |  | 5410 | 2089 | 100% | name | 100 |  |  |  | NEG 10% |  |  |  |  | Bacteria identified in Urine by Culture |
| 7955 | bakteeri,jatkoviljelyvirtsastakäytössä |  |  | 1253 | 551 | 100% | name | 100 |  |  | A[468] | NEG <1% |  |  |  |  | Bacteria identified in Urine by Culture |
| 7956 | bakteeri,maljaviljely,virtsasta |  |  | 1132 | 714 | 100% | name | 100 |  |  | A[172] | NEG <1% |  |  |  |  | Bacteria identified in Urine by Culture |
| 7957 | bakteeri,viljely |  |  | 101 | 94 | 100% | name | 100 |  |  | N[67];A[9] | NEG 44% |  |  |  |  | Bacteria identified in Specimen by Culture |
| 7958 | bakteeri,viljely(verestä) |  |  | 4372 | 1442 | 100% | name | 100 |  |  |  | NEG 63% |  |  |  |  | Bacteria identified in Blood by Culture |
| 7959 | bakteeri,viljely(virtsasta) |  |  | 11308 | 5206 | 100% | name | 100 |  |  |  | NEG 6% |  |  |  |  | Bacteria identified in Urine by Culture |
| 7960 | bakteeri,viljely,verestä |  |  | 7627 | 2441 | 100% | name | 100 |  |  |  | NEG <1% |  |  |  |  | Bacteria identified in Blood by Culture |
| 7961 | bakteeri,viljely,virtsasta |  |  | 3297 | 1305 | 100% | name | 100 |  |  | N[16] | NEG 3% |  |  |  |  | Bacteria identified in Urine by Culture |
| 7962 | bakteeri,viljely,ysköksestä |  |  | 252 | 122 | 100% | name | 100 |  |  | A[108] |  |  |  |  |  | Bacteria identified in Sputum by Culture |
| 7963 | bakteeri,viljelyjanuk |  |  | 133 | 129 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria culture and nucleic acid panel - Specimen |
| 7964 | bakteeri,viljelyvirtsasta |  |  | 12744 | 4291 | 100% | name | 100 |  |  | N[13] | NEG 27% |  |  |  |  | Bacteria identified in Urine by Culture |
| 7965 | bakteerit,jatkoviljely,uloste |  |  | 116 | 91 | 100% | name | 100 |  |  | N[8] | NEG 16% |  |  |  |  | Bacteria identified in Stool by Culture |
| 7966 | bakteeriulosteviljelyjanho |  |  | 856 | 812 | 100% | name | 100 |  |  | N[372];A[163] | NEG 60% |  |  |  |  | Bacteria culture and nucleic acid panel - Stool |
| 7967 | bakteeriviljely,virtsasta |  |  | 463 | 242 | 100% | name | 100 |  |  |  | NEG 34% |  |  |  |  | Bacteria identified in Urine by Culture |
| 7968 | bakteeriviljelyverestä |  |  | 752 | 406 | 100% | name | 100 |  |  |  | POS 1%, NEG 7% |  |  |  |  | Bacteria identified in Blood by Culture |
| 7969 | bl-bakteeri,viljely,bal-näyte |  |  | 124 | 110 | 100% | name | 100 |  |  | A[14] |  |  |  | Bronchoalveolar lavage |  | Bacteria identified in Bronchoalveolar lavage by Culture |
| 7970 | bl-baktvi |  |  | 307 | 272 | 100% | name | 100 |  |  |  |  |  | Bakteeri, viljely; -Bakteeri, viljely; Bakteeri, viljely suonikanyylista; Bakteeri, viljely peritoneaalidialyysinesteestä | Bronchoalveolar lavage |  | Bacteria identified in Bronchoalveolar lavage by Culture |
| 7971 | bo-baktvi |  |  | 314 | 251 | 100% | name | 100 |  |  |  |  |  | Bakteeri, viljely; -Bakteeri, viljely; Bakteeri, viljely suonikanyylista; Bakteeri, viljely peritoneaalidialyysinesteestä | Bone |  | Bacteria identified in Bone by Culture |
| 7972 | ex-bakteeri,viljely |  |  | 297 | 190 | 100% | name | 100 |  |  | A[172] |  |  |  | Expectorate (sputum) |  | Bacteria identified in Sputum by Culture |
| 7973 | ex-bakteeri,viljelyysköksestä |  |  | 107 | 52 | 100% | name | 100 |  |  | A[40] |  |  |  | Expectorate (sputum) |  | Bacteria identified in Sputum by Culture |
| 7974 | ex-baktvi |  |  | 15349 | 5822 | 100% | name | 100 |  |  | N[773];A[3006] | NEG <1% | Ex-Bakteeri, viljely |  | Expectorate (sputum) |  | Bacteria identified in Sputum by Culture |
| 7975 | f-bakt.viljelyjanho |  |  | 587 | 564 | 100% | name | 100 |  |  |  | NEG 1% |  |  | Feces |  | Bacteria culture and nucleic acid panel - Stool |
| 7976 | li-bakteeri,viljely |  |  | 139 | 130 | 100% | name | 100 |  |  | N[12] | NEG 15% |  |  | Cerebrospinal fluid |  | Bacteria identified in Cerebral spinal fluid by Culture |
| 7977 | li-baktvi |  |  | 7493 | 4953 | 100% | name | 100 |  |  | N[776];A[147] | NEG 11% | Li-Bakteeri, viljely |  | Cerebrospinal fluid |  | Bacteria identified in Cerebral spinal fluid by Culture |
| 7978 | ps-bakteeri,viljely |  |  | 279 | 265 | 100% | name | 100 |  |  | N[15];A[46] |  |  |  | Pharyngeal secretion |  | Bacteria identified in Throat by Culture |
| 7979 | ps-baktvi |  |  | 4056 | 3708 | 100% | name | 100 |  |  | N[424];A[206] |  | Ps-Bakteeri, viljely |  | Pharyngeal secretion |  | Bacteria identified in Throat by Culture |
| 7980 | ps-streptokokki,jatkoviljely(seulottunäyte) |  |  | 182 | 158 | 100% | name | 100 |  |  | A[143] | NEG 21% |  |  | Pharyngeal secretion |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 7981 | ps-strjvi |  |  | 8075 | 6309 | 100% | name | 100 |  |  | N[80];A[3297] | POS <1%, NEG 2% |  | -Streptococcus, jatkoviljely (seulottu näyte) | Pharyngeal secretion |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 7982 | pu-bakteeri,viljely1 |  |  | 858 | 451 | 100% | name | 100 |  |  |  |  |  |  | Pus |  | Bacteria identified in Abscess by Culture |
| 7983 | u-bakteeri,jatkoviljely,herkkyydet |  |  | 557 | 296 | 100% | name | 100 |  |  |  | NEG 14% |  |  | Urine |  | Bacteria culture and susceptibility panel - Urine |
| 7984 | u-bakteeri,jatkoviljely,seulottun{yt |  |  | 175 | 113 | 100% | name | 100 |  |  | N[108] | NEG 13% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7985 | u-bakteeri,jatkoviljely,seulottunäyt |  |  | 117 | 76 | 100% | name | 100 |  |  | A[102] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7986 | u-bakteeri,jatkoviljely,seulottunäyte |  |  | 10854 | 5348 | 100% | name | 100 |  |  | N[1908];A[6600] | POS <1%, NEG 7% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7987 | u-bakteeri,jatkoviljelyseulottunäyte |  |  | 988 | 394 | 100% | name | 100 |  |  | A[229] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7988 | u-bakteeri,jatkoviljelyseulottunäyte(ko) |  |  | 103 | 65 | 100% | name | 100 |  |  | N[95];A[8] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7989 | u-bakteeri,partikkelilask.jatko |  |  | 7613 | 2522 | 100% | name | 100 |  |  | A[2861] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7990 | u-bakteeri,viljely |  |  | 61500 | 27838 | 100% | name | 100 |  |  | N[5172];A[55] | POS 3%, NEG 13%, ABOVE <1%, BELOW <1% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7991 | u-bakteeri,viljely(virtsa) |  |  | 1056 | 577 | 100% | name | 100 |  |  |  | NEG 5% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7992 | u-bakteeri,viljely,virtsa |  |  | 379 | 211 | 100% | name | 100 |  |  | N[379] | POS 16%, NEG 44% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7993 | u-bakteeri,viljelyvirtsasta |  |  | 5966 | 2111 | 100% | name | 100 |  |  | N[796] | POS 7%, NEG 34% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7994 | u-bakteerijatkoviljely,seulottunäyte |  |  | 7315 | 3737 | 100% | name | 100 |  |  | N[283];A[269] | NEG <1% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7995 | u-bakteeriviljely |  |  | 254 | 157 | 100% | name | 100 |  |  | N[50] | NEG 64% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7996 | u-baktvi |  |  | 1406212 | 298630 | 100% | name | 100 |  |  | N[193752];A[19790] | POS 4%, NEG 28%, ABOVE <1%, BELOW <1% | U -Bakteeri, viljely |  | Urine |  | Bacteria identified in Urine by Culture |
| 7997 | virtsanjatkoviljely,seulottunäyte |  |  | 183 | 106 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Urine by Culture |

