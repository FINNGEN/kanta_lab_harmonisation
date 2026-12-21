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
Here is group 274.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3012512 | Microscopic observation [Identifier] in Sputum by Cyto stain | LOINC | TRUE |  | 1.000 | 0 |
| 40758731 | Microscopic observation [Identifier] in Pleural fluid by Cyto stain | LOINC | TRUE |  | 1.000 | 0 |
| 3031354 | Microscopic observation [Identifier] in Cerebral spinal fluid by Cyto stain | LOINC | TRUE |  | 1.000 | 0 |
| 3025156 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 1.000 | 17,230 |
| 40758729 | Microscopic observation [Identifier] in Peritoneal fluid by Cyto stain | LOINC | TRUE |  | 1.000 | 0 |
| 3025986 | Microscopic observation [Identifier] in Specimen by Cyto stain | LOINC | TRUE |  | 1.000 | 43,000 |
| 3035004 | Microscopic observation [Identifier] in Urine by Cyto stain | LOINC | TRUE |  | 1.000 | 12,620 |
| 3025991 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain Narrative | LOINC | TRUE |  | 0.955 | 47,800 |
| 3031677 | Microscopic observation [Identifier] in Bronchial specimen by Cyto stain | LOINC | TRUE |  | 0.954 | 0 |
| 1176175 | Microscopic observation [Identifier] in Peritoneal fluid by Giemsa stain | LOINC | TRUE |  | 0.952 | 0 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.952 | 2,280,550 |
| 36304856 | Microscopic observation [Identifier] in Cerebral spinal fluid by Giemsa stain | LOINC | TRUE |  | 0.950 | 0 |
| 36303718 | Microscopic observation [Identifier] in Pleural fluid by Giemsa stain | LOINC | TRUE |  | 0.949 | 0 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.943 | 0 |
| 3025428 | Microscopic observation [Identifier] in Cerebral spinal fluid | LOINC | TRUE |  | 0.942 | 0 |
| 3001886 | Microscopic observation [Identifier] in Cerebral spinal fluid by Gram stain | LOINC | TRUE |  | 0.936 | 712,310 |
| 3033336 | Microscopic observation [Identifier] in Peritoneal fluid by Gram stain | LOINC | TRUE |  | 0.933 | 0 |
| 3018006 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep | LOINC | TRUE |  | 0.928 | 2,172,990 |
| 40758733 | Microscopic observation [Identifier] in Endometrium by Cyto stain | LOINC | TRUE |  | 0.927 | 0 |
| 3005384 | Microscopic observation [Identifier] in Pleural fluid by Gram stain | LOINC | TRUE |  | 0.925 | 0 |
| 3035330 | Microscopic observation [Identifier] in Cervix by Other stain | LOINC | TRUE |  | 0.914 | 17,760 |
| 3012625 | Microscopic observation [Identifier] in Cerebral spinal fluid by Acid fast stain | LOINC | TRUE |  | 0.910 | 9,160 |
| 3049840 | Microscopic observation [Identifier] in Endocervical brush by Cyto stain | LOINC | TRUE |  | 0.908 | 0 |
| 40762536 | Microscopic observation [Identifier] in Cerebral spinal fluid by Acridine orange stain | LOINC | TRUE |  | 0.907 | 0 |
| 3010986 | Microscopic observation [Identifier] in Sputum by Silver stain | LOINC | TRUE |  | 0.907 | 0 |
| 3002516 | Microscopic observation [Identifier] in Sputum by Gram stain | LOINC | TRUE |  | 0.904 | 3,097,840 |
| 3020963 | Microscopic observation [Identifier] in Specimen by Giemsa stain | LOINC | TRUE |  | 0.903 | 0 |
| 3016825 | Microscopic observation [Identifier] in Body fluid by Cyto stain | LOINC | TRUE |  | 0.900 | 2,530 |
| 36305563 | Microscopic observation [Identifier] in Peritoneal fluid by Acid fast stain | LOINC | TRUE |  | 0.899 | 11,870 |
| 40758730 | Microscopic observation [Identifier] in Pericardial fluid by Cyto stain | LOINC | TRUE |  | 0.898 | 0 |
| 3030406 | Microscopic observation [Identifier] in Bronchial brush by Cyto stain.thin prep | LOINC | TRUE |  | 0.897 | 0 |
| 3039493 | Microscopic observation [Identifier] in Peritoneal fluid by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.897 | 0 |
| 3038636 | Microscopic observation [Identifier] in Cerebral spinal fluid by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.895 | 0 |
| 3011588 | Microscopic observation [Identifier] in Sputum by Acid fast stain | LOINC | TRUE |  | 0.893 | 417,360 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.889 | 0 |
| 3018156 | Microscopic observation [Identifier] in Specimen by Trichrome stain | LOINC | TRUE |  | 0.888 | 0 |
| 1091494 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep.computer assisted | LOINC | TRUE |  | 0.887 | 0 |
| 40762036 | Microscopic observation [Identifier] in Cerebral spinal fluid by Acid fast stain.Ziehl-Neelsen | LOINC | TRUE |  | 0.886 | 0 |
| 3039496 | Microscopic observation [Identifier] in Pleural fluid by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.885 | 0 |
| 1091073 | Microscopic observation [Identifier] in Bronchoalveolar lavage by Gram stain | LOINC | TRUE |  | 0.883 | 0 |
| 3025346 | Microscopic observation [Identifier] in Bronchial specimen by Gram stain | LOINC | TRUE |  | 0.882 | 931,410 |
| 3001529 | Microscopic observation [Identifier] in Cervix by Gram stain | LOINC | TRUE |  | 0.881 | 179,440 |
| 36305744 | Microscopic observation [Identifier] in Peritoneal dialysis fluid by Gram stain | LOINC | TRUE |  | 0.881 | 0 |
| 40758732 | Microscopic observation [Identifier] in Synovial fluid by Cyto stain | LOINC | TRUE |  | 0.880 | 0 |
| 3018559 | Microscopic observation [Identifier] in Buccal smear by Cyto stain | LOINC | TRUE |  | 0.880 | 0 |
| 3018042 | Microscopic observation [Identifier] in Specimen by Wright Giemsa stain | LOINC | TRUE |  | 0.879 | 0 |
| 46235761 | Microscopic observation [Identifier] in Bronchoalveolar lavage by Methenamine silver nitrate stain | LOINC | TRUE |  | 0.878 | 0 |
| 3024226 | Microscopic observation [Identifier] in Specimen by Other stain | LOINC | TRUE |  | 0.878 | 2,881,070 |
| 3016485 | Microscopic observation [Identifier] in Bronchial specimen by Acid fast stain | LOINC | TRUE |  | 0.875 | 43,210 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.874 | 0 |
| 3021641 | Microscopic observation [Identifier] in Cerebral spinal fluid by India ink prep | LOINC | TRUE |  | 0.873 | 6,760 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.873 | 0 |
| 3014739 | Microscopic observation [Identifier] in Lung fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.872 | 0 |
| 3038328 | Microscopic observation [Identifier] in Sputum by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.871 | 0 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.867 | 9,850 |
| 3040034 | Microscopic observation [Identifier] in Urine by Wright stain | LOINC | TRUE |  | 0.860 | 0 |
| 3038224 | Microscopic observation [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.854 | 15,257,480 |
| 1988274 | Cells Counted Total [#] in Bronchoalveolar lavage | LOINC | TRUE | 1 | 0.849 | 0 |
| 3003745 | Microscopic observation [Identifier] in Urine by Gram stain | LOINC | TRUE |  | 0.847 | 545,280 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.840 | 0 |
| 3050931 | Microscopic observation [Identifier] in Endometrium by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.837 | 0 |
| 1259598 | Other cells/Leukocytes in Bronchoalveolar lavage by Manual count | LOINC | TRUE | % | 0.823 | 0 |
| 3966445 | Human papilloma virus cytology and high-risk genotypes panel - Cervix | LOINC | TRUE |  | 0.821 | 0 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.820 | 1,440 |
| 40765094 | Chromosome analysis panel - Skin by G-banded | LOINC | TRUE |  | 0.817 | 0 |
| 40765087 | Chromosome analysis.interphase panel - Amniotic fluid by FISH | LOINC | TRUE |  | 0.806 | 0 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.798 | 4,080 |
| 3045788 | Cell count panel - Pleural fluid | LOINC | TRUE |  | 0.798 | 0 |
| 40765092 | Chromosome analysis panel - Amniotic fluid by G-banded | LOINC | TRUE |  | 0.797 | 0 |
| 40765095 | Chromosome analysis.metaphase panel - Amniotic fluid by FISH | LOINC | TRUE |  | 0.795 | 0 |
| 1989222 | Leukocytes [#/volume] in Bronchoalveolar lavage by Automated count | LOINC | TRUE | 10*9/L | 0.791 | 0 |
| 1989460 | Leukocytes [#/volume] in Bronchoalveolar lavage by Manual count | LOINC | TRUE | 10*9/L | 0.790 | 0 |
| 21494434 | Karyotype in Bone marrow | LOINC | TRUE |  | 0.787 | 17,050 |
| 1469804 | Lymphocytes/cells in Bronchoalveolar lavage | LOINC | TRUE | % | 0.786 | 0 |
| 40765091 | Chromosome analysis panel - Chorionic villus sample by G-banded | LOINC | TRUE |  | 0.784 | 0 |
| 40765089 | Chromosome analysis panel - Blood by G-banded | LOINC | TRUE |  | 0.777 | 9,650 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.774 | 0 |
| 21495042 | Malignant cells/cells in Bronchoalveolar lavage by Manual count | LOINC | TRUE | % | 0.774 | 0 |
| 40765098 | Chromosome analysis overall interpretation Qualitative | LOINC | TRUE |  | 0.773 | 5,030 |
| 1469835 | Neutrophils/cells in Bronchoalveolar lavage | LOINC | TRUE | % | 0.770 | 0 |
| 46236024 | Chromosome analysis basic associated observations panel - Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.770 | 0 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.763 | 3,700 |
| 40760874 | Microscopic exam [Interpretation] of Bone marrow by Cytology | LOINC | TRUE |  | 0.761 | 2,770 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.758 | 8,070 |
| 1469914 | CD3 cells/lymphocytes in Bronchoalveolar lavage by Flow cytometry (FC) | LOINC | TRUE | % | 0.756 | 0 |
| 1002418 | Chromosome analysis in Blood or Tissue by Microarray | LOINC | TRUE |  | 0.754 | 0 |
| 40766804 | Karyotype [Identifier] in Chorionic villus sample Narrative | LOINC | TRUE |  | 0.754 | 0 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.750 | 0 |
| 3053279 | X and Y chromosome [Interpretation] in Blood or Marrow by FISH--post bone marrow transplant | LOINC | TRUE |  | 0.746 | 0 |
| 40766810 | Karyotype [Identifier] in Amniotic fluid Narrative | LOINC | TRUE |  | 0.743 | 0 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.739 | 0 |
| 3033110 | Human papilloma virus high and Low risk DNA panel - Cervix | LOINC | TRUE |  | 0.735 | 2,410 |
| 40766801 | Cells karyotyped.total [#] in Chorionic villus sample | LOINC | TRUE | 1 | 0.732 | 0 |
| 40766807 | Cells karyotyped.total [#] in Amniotic fluid | LOINC | TRUE | 1 | 0.731 | 0 |
| 36031337 | Human papilloma virus high-risk genotypes panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.728 | 0 |
| 21493621 | Subtelomere analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.727 | 0 |
| 3043090 | Cervical AndOr vaginal cytology study | LOINC | TRUE |  | 0.726 | 140,080 |
| 36204323 | Chromosome analysis in Amniotic fluid or Chorionic villus sample by Microarray | LOINC | TRUE |  | 0.726 | 0 |
| 42528602 | Human papilloma virus 16 and 18+45 E6+E7 mRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.722 | 0 |
| 3050380 | Cytology report of Cervical or vaginal smear or scraping Cyto stain | LOINC | TRUE |  | 0.715 | 1,477,760 |
| 1616849 | Chromosome analysis in Products of Conception by Microarray | LOINC | TRUE |  | 0.700 | 0 |
| 3051971 | Cytology report of Cervical or vaginal smear or scraping Cyto stain.thin prep | LOINC | TRUE |  | 0.694 | 7,511,830 |
| 45763689 | Human papilloma virus screening | SNOMED | TRUE |  | 0.693 | 4,964,920 |
| 4166727 | Cervical cytology test | SNOMED | TRUE |  | 0.686 | 407,190 |
| 37398132 | Gynaecology cytology screening test | SNOMED | TRUE |  | 0.679 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11840 | -irtosolututkimus |  |  | 123 | 99 | 100% | name | 100 |  |  | A[18] |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Cyto stain |
| 11841 | -syto |  |  | 5695 | 4049 | 100% | name | 100 |  |  | N[356];A[16];AA[838] |  | -Irtosolututkimus, muu |  |  |  | Microscopic observation [Identifier] in Specimen by Cyto stain |
| 11842 | am-kromos |  |  | 206 | 194 | 95% | name | 100 |  |  | N[47] |  | Am-Kromosomitutkimus |  | Amniotic fluid |  | Chromosome analysis [Interpretation] in Amniotic fluid |
| 11843 | as-syto |  |  | 5451 | 4725 | 100% | name | 100 |  |  | N[974];A[33];AA[804] |  | As-Peritoneaalinesteen irtosolututkimus |  | Ascitic fluid |  | Microscopic observation [Identifier] in Peritoneal fluid by Cyto stain |
| 11844 | b-kromos |  |  | 1994 | 1944 | 97% | name | 100 |  |  | N[398] |  | B -Kromosomitutkimus |  | Blood |  | Chromosome analysis [Interpretation] in Blood |
| 11845 | bf-bronkuseritteenirtosolututkimus |  |  | 297 | 196 | 100% | name | 100 |  |  | A[16] |  |  |  | Bronchial fluid |  | Microscopic observation [Identifier] in Bronchial fluid by Cyto stain |
| 11846 | bf-syto |  |  | 5928 | 5183 | 100% | name | 100 |  |  | N[393];A[34];AA[244] |  | Bf-Bronkuseritteen irtosolututkimus |  | Bronchial fluid |  | Microscopic observation [Identifier] in Bronchial fluid by Cyto stain |
| 11847 | bl-bal-1 |  |  | 3829 | 2987 | 100% | name | 100 |  |  | N[705];AA[15] |  | Bl-Bronkoalveolaarinen huuhtelunäyte, solututkimus |  | Bronchoalveolar lavage |  | Cell count panel - Bronchoalveolar lavage |
| 11848 | bm-kromos |  |  | 4235 | 3554 | 99% | name | 100 |  |  | N[839];A[34] |  | Bm-Kromosomitutkimus |  | Bone marrow |  | Chromosome analysis [Interpretation] in Bone marrow |
| 11849 | bronkuseritteenirtosolututkimus |  |  | 194 | 166 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Bronchial fluid by Cyto stain |
| 11850 | cv-kromos |  |  | 202 | 190 | 97% | name | 100 |  |  | N[21] |  | Cv-Kromosomitutkimus |  | Chorionic villus |  | Chromosome analysis [Interpretation] in Chorionic villi |
| 11851 | ex-syto |  |  | 496 | 217 | 100% | name | 100 |  |  | N[94] |  | Ex-Ysköksen irtosolututkimus |  | Expectorate (sputum) |  | Microscopic observation [Identifier] in Sputum by Cyto stain |
| 11852 | gynegologinenirtosolututkimus |  |  | 239 | 177 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 11853 | gynekologinenirtosolunäyte,hpvnho+ainanestepapa |  |  | 114 | 106 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papillomavirus and Cytology panel - Cervical or vaginal smear or scraping |
| 11854 | gynekologinenirtosolunäyte,hpvnho+tarvnestepapa |  |  | 199 | 197 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papillomavirus and Cytology panel - Cervical or vaginal smear or scraping |
| 11855 | gynekologinenirtosolututkimus |  |  | 2705 | 1897 | 100% | name | 100 |  |  | N[124] |  |  |  |  |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 11856 | gynekologinenirtosolututkimus,seulonta |  |  | 3799 | 3739 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 11857 | irtosolututkimus |  |  | 158 | 136 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Cyto stain |
| 11858 | li-syto |  |  | 1186 | 975 | 100% | name | 100 |  |  | N[198];AA[20] |  | Li-Likvorin irtosolututkimus |  | Cerebrospinal fluid |  | Microscopic observation [Identifier] in Cerebral spinal fluid by Cyto stain |
| 11859 | peritoneaalinesteenirtosolututkimus |  |  | 119 | 94 | 100% | name | 100 |  |  | A[8] |  |  |  |  |  | Microscopic observation [Identifier] in Peritoneal fluid by Cyto stain |
| 11860 | pf-pleuranesteenirtosolututkimus |  |  | 195 | 115 | 100% | name | 100 |  |  | A[30] |  |  |  | Pleural fluid |  | Microscopic observation [Identifier] in Pleural fluid by Cyto stain |
| 11861 | pf-syto |  |  | 6855 | 4500 | 100% | name | 100 |  |  | N[919];A[33];AA[958] |  | Pf-Pleuranesteen irtosolututkimus |  | Pleural fluid |  | Microscopic observation [Identifier] in Pleural fluid by Cyto stain |
| 11862 | pleuranesteenirtosolututkimus |  |  | 263 | 174 | 100% | name | 100 |  |  | A[12] |  |  |  |  |  | Microscopic observation [Identifier] in Pleural fluid by Cyto stain |
| 11863 | pt-diagnostinengynekologinenirtosolunäyte,josta |  |  | 245 | 140 | 100% | name | 100 |  |  | A[83] |  |  |  | Patient |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 11864 | pt-gynegologinenirtosolututkimus |  |  | 663 | 400 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 11865 | pt-gynekol.irtosolututk |  |  | 350 | 326 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 11866 | pt-gynekologinenirtosolututkimus |  |  | 2982 | 2234 | 100% | name | 100 |  |  | N[261];A[72] |  |  |  | Patient |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 11867 | pt-gynekologinenirtosolututkimus,seulonta |  |  | 942 | 787 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 11868 | pt-papa-1 |  |  | 118611 | 76497 | 100% | name | 100 |  |  | N[11419];A[95];AA[792] |  | Pt-Gynekologinen irtosolututkimus |  | Patient |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 11869 | pt-papa-2 |  |  | 16134 | 10484 | 100% | name | 100 |  |  |  |  | Pt-Gynekologinen irtosolututkimus, seulonta |  | Patient |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 11870 | sk-kromos |  |  | 159 | 148 | 100% | name | 100 |  |  | N[30] |  | Sk-Kromosomitutkimus |  | Skin |  | Chromosome analysis [Interpretation] in Skin |
| 11871 | syto |  |  | 1107 | 814 | 100% | name | 100 |  |  |  |  |  | -Irtosolututkimus, muu; Peritoneaalinesteen irtosolututkimus; Bronkuseritteen irtosolututkimus; Likvorin irtosolututkimus; Mahalaukun irtosolututkimus; Nenän irtosolututkimus; Pleuranesteen irtosolututkimus; Rintarauhaseritteen irtosolututkimus; Virtsan irtosolututkimus; Ysköksen irtosolututkimus; Kohdun irtosolututkimus; Irtosolututkimus, nivelneste; Irtosolututkimus, poskiontelo; Irtosolututkimus, silmän sidekalvo |  |  | Microscopic observation [Identifier] in Specimen by Cyto stain |
| 11872 | sytologinenirtosolututkimus,virtsasta |  |  | 715 | 251 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Urine by Cyto stain |
| 11873 | ts-kromos |  |  | 336 | 309 | 100% | name | 100 |  |  |  |  | Ts-Kromosomitutkimus |  | Tissue |  | Chromosome analysis [Interpretation] in Tissue |
| 11874 | u-syto |  |  | 31936 | 12050 | 100% | name | 100 |  |  | N[6847];A[45];AA[330] |  | U -Virtsan irtosolututkimus |  | Urine |  | Microscopic observation [Identifier] in Urine by Cyto stain |
| 11875 | u-virtsanirtosolututkimus |  |  | 1284 | 642 | 100% | name | 100 |  |  | N[76];A[14] |  |  |  | Urine |  | Microscopic observation [Identifier] in Urine by Cyto stain |
| 11876 | ut-syto |  |  | 488 | 421 | 100% | name | 100 |  |  |  |  | Ut-Kohdun irtosolututkimus |  | Uterus (womb) |  | Microscopic observation [Identifier] in Uterus by Cyto stain |
| 11877 | virtsanirtosolututkimus |  |  | 1773 | 917 | 100% | name | 100 |  |  | N[11];A[13];AA[8] |  |  |  |  |  | Microscopic observation [Identifier] in Urine by Cyto stain |

