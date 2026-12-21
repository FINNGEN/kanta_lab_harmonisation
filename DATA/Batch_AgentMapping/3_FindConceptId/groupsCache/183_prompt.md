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
Here is group 183.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 36304419 | Bacteria [Presence] in Urine | LOINC | TRUE |  | 1.000 | 560,830 |
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 1.000 | 6,429,010 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 12,736,890 |
| 3011298 | Bacteria identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 1.000 | 565,670 |
| 3023419 | Bacteria identified in Sputum by Culture | LOINC | TRUE |  | 1.000 | 992,120 |
| 3025941 | Bacteria identified in Stool by Culture | LOINC | TRUE |  | 1.000 | 307,380 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 3001886 | Microscopic observation [Identifier] in Cerebral spinal fluid by Gram stain | LOINC | TRUE |  | 1.000 | 712,310 |
| 3033336 | Microscopic observation [Identifier] in Peritoneal fluid by Gram stain | LOINC | TRUE |  | 1.000 | 0 |
| 3037167 | Microscopic observation [Identifier] in Specimen by Gram stain | LOINC | TRUE |  | 1.000 | 9,176,750 |
| 3002516 | Microscopic observation [Identifier] in Sputum by Gram stain | LOINC | TRUE |  | 1.000 | 3,097,840 |
| 3000855 | Microscopic observation [Identifier] in Vaginal fluid by Gram stain | LOINC | TRUE |  | 1.000 | 0 |
| 3005702 | Mycobacterium sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 492,150 |
| 3023601 | Vancomycin resistant enterococcus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 68,020 |
| 3025099 | Bacteria identified in Sputum by Respiratory culture | LOINC | TRUE |  | 0.945 | 835,070 |
| 3036272 | Microscopic observation [Identifier] in Genital fluid by Gram stain | LOINC | TRUE |  | 0.945 | 0 |
| 1176175 | Microscopic observation [Identifier] in Peritoneal fluid by Giemsa stain | LOINC | TRUE |  | 0.940 | 0 |
| 36305744 | Microscopic observation [Identifier] in Peritoneal dialysis fluid by Gram stain | LOINC | TRUE |  | 0.940 | 0 |
| 3011565 | Microscopic observation [Identifier] in Tissue by Gram stain | LOINC | TRUE |  | 0.938 | 20,150 |
| 36304856 | Microscopic observation [Identifier] in Cerebral spinal fluid by Giemsa stain | LOINC | TRUE |  | 0.938 | 0 |
| 3043183 | Mycobacterium sp # 2 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.936 | 0 |
| 3031354 | Microscopic observation [Identifier] in Cerebral spinal fluid by Cyto stain | LOINC | TRUE |  | 0.936 | 0 |
| 40762244 | Vancomycin resistant enterococcus [Presence] in Urine by Organism specific culture | LOINC | TRUE |  | 0.935 | 0 |
| 3001057 | Microscopic observation [Identifier] in Genital mucus by Gram stain | LOINC | TRUE |  | 0.934 | 0 |
| 40758729 | Microscopic observation [Identifier] in Peritoneal fluid by Cyto stain | LOINC | TRUE |  | 0.933 | 0 |
| 3044978 | Mycobacterium sp # 5 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.930 | 0 |
| 1091341 | Vancomycin resistant enterococcus [Presence] in Specimen | LOINC | TRUE |  | 0.928 | 0 |
| 1761558 | Vancomycin resistant enterococcus [Identifier] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.928 | 0 |
| 3045340 | Mycobacterium sp # 4 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.926 | 0 |
| 3024447 | Bacteria identified in Specimen by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.926 | 125,120 |
| 3047316 | Mycobacterium sp # 3 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.925 | 0 |
| 3025346 | Microscopic observation [Identifier] in Bronchial specimen by Gram stain | LOINC | TRUE |  | 0.925 | 931,410 |
| 3024461 | Microorganism identified in Specimen by Culture | LOINC | TRUE |  | 0.924 | 3,642,490 |
| 36659777 | Mycobacterial stain and culture panel - Specimen | LOINC | TRUE |  | 0.923 | 0 |
| 3024901 | Mycobacterium sp identified in Bronchial specimen by Organism specific culture | LOINC | TRUE |  | 0.923 | 51,520 |
| 3025428 | Microscopic observation [Identifier] in Cerebral spinal fluid | LOINC | TRUE |  | 0.922 | 0 |
| 3025233 | Bacteria identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.921 | 29,730 |
| 40762243 | Vancomycin resistant enterococcus [Presence] in Anal by Organism specific culture | LOINC | TRUE |  | 0.921 | 0 |
| 36305614 | Microscopic observation [Identifier] in Lower respiratory specimen by Gram stain | LOINC | TRUE |  | 0.921 | 0 |
| 3001529 | Microscopic observation [Identifier] in Cervix by Gram stain | LOINC | TRUE |  | 0.919 | 179,440 |
| 36305203 | Microscopic observation [Identifier] in Blood by Gram stain | LOINC | TRUE |  | 0.919 | 416,560 |
| 3044387 | Bacteria # 2 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.917 | 0 |
| 3012625 | Microscopic observation [Identifier] in Cerebral spinal fluid by Acid fast stain | LOINC | TRUE |  | 0.917 | 9,160 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3011588 | Microscopic observation [Identifier] in Sputum by Acid fast stain | LOINC | TRUE |  | 0.916 | 417,360 |
| 3027544 | Mycobacterium sp identified in Sputum by Organism specific culture | LOINC | TRUE |  | 0.915 | 513,680 |
| 3048285 | Microscopic observation [Identifier] in Genital specimen by Gram stain | LOINC | TRUE |  | 0.914 | 0 |
| 3021466 | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.914 | 17,550 |
| 3016649 | Mycobacterium sp identified in Tissue by Organism specific culture | LOINC | TRUE |  | 0.914 | 12,170 |
| 3023470 | Bacteria # 2 identified in Stool by Culture | LOINC | TRUE |  | 0.913 | 0 |
| 3000556 | Microscopic observation [Identifier] in Aspirate by Gram stain | LOINC | TRUE |  | 0.912 | 2,390 |
| 3032566 | Bacteria [Presence] in Pleural fluid by Light microscopy | LOINC | TRUE |  | 0.911 | 0 |
| 37019773 | Bacteria identified in Genital specimen by Anaerobe culture | LOINC | TRUE |  | 0.910 | 0 |
| 36305247 | Microscopic observation [Identifier] in Isolate by Gram stain | LOINC | TRUE |  | 0.909 | 0 |
| 3030526 | Mycobacterium sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.908 | 162,980 |
| 3043307 | Bacteria # 4 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.908 | 0 |
| 3045560 | Bacteria # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.907 | 191,810 |
| 3042631 | Mycobacterium sp identified in Specimen | LOINC | TRUE |  | 0.907 | 2,450 |
| 3005384 | Microscopic observation [Identifier] in Pleural fluid by Gram stain | LOINC | TRUE |  | 0.905 | 0 |
| 3000455 | Bacteria identified in Stool by Anaerobe culture | LOINC | TRUE |  | 0.905 | 0 |
| 3010986 | Microscopic observation [Identifier] in Sputum by Silver stain | LOINC | TRUE |  | 0.904 | 0 |
| 36303710 | Microscopic observation [Identifier] in Pericardial fluid by Gram stain | LOINC | TRUE |  | 0.904 | 0 |
| 3012512 | Microscopic observation [Identifier] in Sputum by Cyto stain | LOINC | TRUE |  | 0.904 | 0 |
| 3046547 | Bacteria # 3 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.903 | 0 |
| 3006673 | Bacteria identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.902 | 8,950 |
| 3019029 | Microscopic observation [Identifier] in Pus by Gram stain | LOINC | TRUE |  | 0.902 | 0 |
| 3046504 | Bacteria # 5 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.901 | 0 |
| 36305102 | Microscopic observation [Identifier] in Ocular fluid by Gram stain | LOINC | TRUE |  | 0.900 | 0 |
| 3002389 | Microscopic observation [Identifier] in Synovial fluid by Gram stain | LOINC | TRUE |  | 0.900 | 31,840 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 0.899 | 85,160 |
| 3003776 | Bacteria # 4 identified in Stool by Culture | LOINC | TRUE |  | 0.899 | 0 |
| 37021523 | Microscopic observation [Identifier] in Upper respiratory specimen by Gram stain | LOINC | TRUE |  | 0.899 | 0 |
| 3027003 | Microscopic observation [Identifier] in Body fluid by Gram stain | LOINC | TRUE |  | 0.899 | 72,150 |
| 1176092 | Bacteria identified in Lower respiratory specimen by Anaerobe culture | LOINC | TRUE |  | 0.898 | 0 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 3031505 | Bacteria [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.896 | 3,530 |
| 1091073 | Microscopic observation [Identifier] in Bronchoalveolar lavage by Gram stain | LOINC | TRUE |  | 0.896 | 0 |
| 3000521 | Bacteria # 3 identified in Stool by Culture | LOINC | TRUE |  | 0.896 | 0 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.895 | 1,859,200 |
| 3046647 | Bacteria # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.895 | 119,400 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 3002687 | Bacteria # 5 identified in Stool by Culture | LOINC | TRUE |  | 0.893 | 0 |
| 36305563 | Microscopic observation [Identifier] in Peritoneal fluid by Acid fast stain | LOINC | TRUE |  | 0.892 | 11,870 |
| 3023764 | Bacteria identified in Specimen by Respiratory culture | LOINC | TRUE |  | 0.892 | 1,460,670 |
| 3002946 | Microscopic observation [Identifier] in Throat by Gram stain | LOINC | TRUE |  | 0.892 | 0 |
| 3001028 | Bacteria # 6 identified in Stool by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3053320 | Bacteria # 2 identified in Blood by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3045058 | Bacteria # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 149,150 |
| 3043867 | Bacteria # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3044420 | Bacteria # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.888 | 0 |
| 43055039 | Microscopic observation [Identifier] in Anal by Gram stain | LOINC | TRUE |  | 0.887 | 0 |
| 40762536 | Microscopic observation [Identifier] in Cerebral spinal fluid by Acridine orange stain | LOINC | TRUE |  | 0.886 | 0 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 3003007 | Microscopic observation [Identifier] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.884 | 2,520 |
| 40762036 | Microscopic observation [Identifier] in Cerebral spinal fluid by Acid fast stain.Ziehl-Neelsen | LOINC | TRUE |  | 0.883 | 0 |
| 1092182 | Bacteria [Presence] in Urine sediment by Microscopy | LOINC | TRUE |  | 0.881 | 0 |
| 36304197 | Microscopic observation [Identifier] in Semen by Gram stain | LOINC | TRUE |  | 0.880 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3038636 | Microscopic observation [Identifier] in Cerebral spinal fluid by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.879 | 0 |
| 1246791 | Identification of bacteria in sputum by culture | SNOMED | TRUE |  | 0.879 | 0 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 1092049 | Bacteria identified in Bronchial specimen by Culture | LOINC | TRUE |  | 0.877 | 0 |
| 3005745 | Bacteria identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.876 | 69,300 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3024226 | Microscopic observation [Identifier] in Specimen by Other stain | LOINC | TRUE |  | 0.876 | 2,881,070 |
| 3040138 | Bacteria identified in Sputum tracheal aspirate by Culture | LOINC | TRUE |  | 0.875 | 0 |
| 37019823 | Microscopic observation [Identifier] in Genital specimen by Giemsa stain | LOINC | TRUE |  | 0.872 | 0 |
| 3049876 | Bacteria # 3 identified in Blood by Culture | LOINC | TRUE |  | 0.872 | 0 |
| 3018156 | Microscopic observation [Identifier] in Specimen by Trichrome stain | LOINC | TRUE |  | 0.867 | 0 |
| 3027744 | Microscopic observation [Identifier] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.867 | 123,230 |
| 3032172 | Bacteria [Presence] in Urine by Automated | LOINC | TRUE |  | 0.862 | 2,897,760 |
| 3000448 | Bacteria # 2 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.858 | 0 |
| 3003905 | Microscopic observation [Identifier] in Specimen by Smear | LOINC | TRUE |  | 0.857 | 10,540 |
| 3008648 | Microscopic observation [Identifier] in Specimen by Macchiavello stain | LOINC | TRUE |  | 0.856 | 0 |
| 3037418 | Microscopic observation [Identifier] in Specimen by Carbol-fuchsin stain | LOINC | TRUE |  | 0.856 | 0 |
| 3036924 | Microscopic observation [Identifier] in Specimen by Gimenez stain | LOINC | TRUE |  | 0.855 | 0 |
| 3020963 | Microscopic observation [Identifier] in Specimen by Giemsa stain | LOINC | TRUE |  | 0.854 | 0 |
| 3015360 | Microscopic observation [Identifier] in Specimen by M'Fadyean stain | LOINC | TRUE |  | 0.853 | 0 |
| 3019415 | Bacteria identified in Food by Culture | LOINC | TRUE |  | 0.853 | 0 |
| 3004562 | Bacteria [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.852 | 16,579,350 |
| 3002611 | Bacteria # 4 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.851 | 0 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 0.851 | 598,290 |
| 40770955 | Bacteria identified in Blood product unit by Culture | LOINC | TRUE |  | 0.850 | 3,860 |
| 3020072 | Bacteria # 6 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.850 | 0 |
| 3038131 | Microscopic observation [Identifier] in Specimen by Methenamine silver nitrate stain | LOINC | TRUE |  | 0.848 | 0 |
| 3043614 | Bacteria identified in Aspirate by Culture | LOINC | TRUE |  | 0.840 | 55,840 |
| 3040827 | Bacteria identified in Anal by Culture | LOINC | TRUE |  | 0.839 | 32,680 |
| 1469525 | Bacteria identified in Pus by Culture | LOINC | TRUE |  | 0.838 | 0 |
| 3042736 | Bacteria [Presence] in Specimen | LOINC | TRUE |  | 0.829 | 0 |
| 3031131 | Bacteria [Presence] in Pericardial fluid by Light microscopy | LOINC | TRUE |  | 0.819 | 0 |
| 4304958 | Vancomycin resistant Enterococcus culture | SNOMED | TRUE |  | 0.818 | 0 |
| 4328024 | Vancomycin resistant Enterococcus isolated by culture | SNOMED | TRUE |  | 0.817 | 0 |
| 645382 | Bacteria [Measurement] in Urine | LOINC | FALSE |  | 0.816 | 0 |
| 1092178 | Bacteria [Presence] in Urine by Computer assisted method | LOINC | TRUE |  | 0.815 | 0 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.809 | 0 |
| 3019902 | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.809 | 5,977,360 |
| 3032846 | Bacteria [Presence] in Peritoneal fluid by Light microscopy | LOINC | TRUE |  | 0.805 | 0 |
| 36659740 | Bacteria [Presence] in Bronchoalveolar lavage by Light microscopy | LOINC | TRUE |  | 0.784 | 0 |
| 36203648 | Erysipelothrix rhusiopathiae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.783 | 0 |
| 3028855 | Bacteria [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.777 | 54,870 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.775 | 0 |
| 4015191 | Sputum culture for mycobacterium | SNOMED | TRUE |  | 0.773 | 0 |
| 3024194 | Bacteria identified in Pleural fluid by Culture | LOINC | TRUE |  | 0.772 | 59,260 |
| 648891 | Bacteria [Measurement] in Urine sediment | LOINC | FALSE |  | 0.771 | 0 |
| 21492788 | Serial sputum smears for diagnosing pulmonary tuberculosis panel - by Acid fast stain | LOINC | TRUE |  | 0.769 | 0 |
| 1091309 | Bacteria [#/area] in Urine sediment | LOINC | TRUE | 10*6/L | 0.769 | 0 |
| 3013877 | Granulocytes [Presence] in Pleural fluid by Wright stain | LOINC | TRUE |  | 0.762 | 0 |
| 3015292 | Granulocytes [Presence] in Synovial fluid by Wright stain | LOINC | TRUE |  | 0.758 | 0 |
| 43054974 | Bacteria [Presence] in Prostatic fluid by Light microscopy | LOINC | TRUE |  | 0.752 | 0 |
| 36303760 | Microscopic observation [Presence] in Pleural fluid by Acid fast stain | LOINC | TRUE |  | 0.752 | 0 |
| 3033386 | Bacteria [Presence] in Cerebral spinal fluid by Light microscopy | LOINC | TRUE |  | 0.749 | 0 |
| 4015189 | Microbial culture of sputum | SNOMED | TRUE |  | 0.738 | 8,660 |
| 4264337 | Mycobacteria culture | SNOMED | TRUE |  | 0.734 | 451,430 |
| 36659890 | Mycobacterial identification panel - Specimen by Molecular genetics method | LOINC | TRUE |  | 0.733 | 0 |
| 4307445 | Acid fast bacilli culture | SNOMED | TRUE |  | 0.732 | 101,000 |
| 4270018 | Mycobacteria microscopy, culture and sensitivities | SNOMED | TRUE |  | 0.715 | 0 |
| 3019711 | Mycobacterium sp DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.713 | 0 |
| 4016362 | Culture, acid-fast bacilli, concentration and isolation | SNOMED | TRUE |  | 0.710 | 6,179,430 |
| 3037952 | Mycoplasma sp and Ureaplasma sp panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.710 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7896 | -anaerobibakteeriviljely |  |  | 204 | 186 | 100% | name | 100 |  |  | A[6] |  |  |  |  |  | Bacteria identified in Specimen by Anaerobe culture |
| 7897 | -bakteeri,värjäys |  |  | 1429 | 762 | 100% | name | 100 |  |  | A[53] |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Gram stain |
| 7898 | -baktvr |  |  | 22911 | 13298 | 100% | name | 100 |  |  | N[1111];A[642] | POS <1%, NEG <1% | -Bakteeri, värjäys |  |  |  | Microscopic observation [Identifier] in Specimen by Gram stain |
| 7899 | -sieni,värjäys |  |  | 1330 | 995 | 100% | name | 100 |  |  | N[19] |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Fungal stain |
| 7900 | -sienvr |  |  | 9572 | 7038 | 100% | name | 100 |  |  | N[807] |  | -Sieni, värjäys |  |  |  | Microscopic observation [Identifier] in Specimen by Fungal stain |
| 7901 | -tuberkuloosibakteeri,viljely(sisältääainamyös |  |  | 148 | 65 | 100% | name | 100 |  |  | A[49] |  |  |  |  |  | Mycobacterium sp identified in Specimen by Organism specific culture |
| 7902 | -tuberkuloosibakteeri,värjäysjaviljely |  |  | 166 | 141 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mycobacterium sp acid fast stain and culture panel - Specimen |
| 7903 | -vrevi |  |  | 11412 | 4120 | 100% | name | 100 |  |  | N[370];A[35] | NEG 12% | -Enterokokki, vankomysiiniresistentti, viljely |  |  |  | Vancomycin resistant Enterococcus [Presence] in Specimen by Organism specific culture |
| 7904 | as-baktvr |  |  | 252 | 145 | 100% | name | 100 |  |  |  |  |  | Bakteeri, värjäys; -Bakteeri, värjäys | Ascitic fluid |  | Microscopic observation [Identifier] in Peritoneal fluid by Gram stain |
| 7905 | b-bakteeri,jatkoviljely |  |  | 1113 | 534 | 100% | name | 100 |  |  |  | NEG <1% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 7906 | b-bakteeri,veriviljely |  |  | 3494 | 1791 | 100% | name | 100 |  |  | N[46] | NEG 16% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 7907 | b-baktjvi |  |  | 31163 | 14815 | 100% | name | 100 |  |  | N[3461];A[7300] | NEG <1% | B -Bakteeri, jatkoviljely |  | Blood |  | Bacteria identified in Blood by Culture |
| 7908 | bakteeri,jatkoviljely |  |  | 165 | 87 | 100% | name | 100 |  |  | N[25];A[30] | NEG 5% |  |  |  |  | Bacteria identified in Specimen by Culture |
| 7909 | bakteeri,seulontajaviljely |  |  | 12989 | 4371 | 100% | name | 100 |  |  |  | NEG 10% |  |  |  |  | Bacteria identified in Specimen by Culture |
| 7910 | bakteeri,seulontavirtsasta |  |  | 187 | 140 | 100% | name | 100 |  |  | N[187] | NEG 53% |  |  |  |  | Bacteria [Presence] in Urine |
| 7911 | bakteeri,värjäys |  |  | 1102 | 559 | 100% | name | 100 |  |  | A[24] |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Gram stain |
| 7912 | bakteeri,värjäyslikvorista |  |  | 104 | 75 | 100% | name | 100 |  |  | N[12] |  |  |  |  |  | Microscopic observation [Identifier] in Cerebral spinal fluid by Gram stain |
| 7913 | baktvr |  |  | 339 | 248 | 100% | name | 100 |  |  | A[12] |  |  | Bakteeri, värjäys; -Bakteeri, värjäys |  |  | Microscopic observation [Identifier] in Specimen by Gram stain |
| 7914 | ex-baktvr |  |  | 3217 | 1442 | 100% | name | 100 |  |  | N[28];A[51] |  |  | Bakteeri, värjäys; -Bakteeri, värjäys | Expectorate (sputum) |  | Microscopic observation [Identifier] in Sputum by Gram stain |
| 7915 | ex-tuberkuloosibakteeri,värjäysjaviljely |  |  | 225 | 112 | 100% | name | 100 |  |  | A[18] | NEG 67% |  |  | Expectorate (sputum) |  | Mycobacterium sp acid fast stain and culture panel - Sputum |
| 7916 | f-baktjvi |  |  | 299 | 279 | 100% | name | 100 |  |  | N[19];A[20] | NEG 6% |  | Bakteeri, jatkoviljely | Feces |  | Bacteria identified in Stool by Culture |
| 7917 | fl-bakteeri,värjäys |  |  | 166 | 144 | 100% | name | 100 |  |  | A[81] |  |  |  | Vaginal discharge |  | Microscopic observation [Identifier] in Vaginal fluid by Gram stain |
| 7918 | fl-bakteeri,värjäys(jorvinpyyntö) |  |  | 605 | 471 | 100% | name | 100 |  |  | A[195] |  |  |  | Vaginal discharge |  | Microscopic observation [Identifier] in Vaginal fluid by Gram stain |
| 7919 | fl-bakteerivärjäys |  |  | 167 | 145 | 100% | name | 100 |  |  |  |  |  |  | Vaginal discharge |  | Microscopic observation [Identifier] in Vaginal fluid by Gram stain |
| 7920 | fl-baktvr |  |  | 12518 | 7927 | 100% | name | 100 |  |  | N[2164];A[3113] |  | Fl-Bakteeri, värjäys |  | Vaginal discharge |  | Microscopic observation [Identifier] in Vaginal fluid by Gram stain |
| 7921 | li-baktvr |  |  | 3826 | 2441 | 100% | name | 100 |  |  | N[801] | NEG 31% | Li-Bakteeri, värjäys |  | Cerebrospinal fluid |  | Microscopic observation [Identifier] in Cerebral spinal fluid by Gram stain |
| 7922 | pf-baktvr |  |  | 258 | 230 | 100% | name | 100 |  |  |  | NEG 95% |  | Bakteeri, värjäys; -Bakteeri, värjäys | Pleural fluid |  | Bacteria [Presence] in Pleural fluid by Gram stain |
| 7923 | sieni,värjäys |  |  | 725 | 588 | 100% | name | 100 |  |  | N[26] |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Fungal stain |
| 7924 | sienvr |  |  | 174 | 146 | 100% | name | 100 |  |  |  |  |  | -Sieni, värjäys |  |  | Microscopic observation [Identifier] in Specimen by Fungal stain |
| 7925 | sy-bakteeri,värjäys |  |  | 375 | 310 | 100% | name | 100 |  |  | N[69] | NEG 87% |  |  | Synovial fluid |  | Bacteria [Presence] in Synovial fluid by Gram stain |
| 7926 | sy-baktvr |  |  | 1233 | 955 | 100% | name | 100 |  |  |  | NEG 87% |  | Bakteeri, värjäys; -Bakteeri, värjäys | Synovial fluid |  | Bacteria [Presence] in Synovial fluid by Gram stain |
| 7927 | tuberkuloosibakteeri,värjäysjaviljely,muunäyte |  |  | 263 | 169 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mycobacterium sp acid fast stain and culture panel - Specimen |
| 7928 | tuberkuloosibakteeri,värjäysjaviljely,ysköksestä |  |  | 316 | 103 | 100% | name | 100 |  |  | A[16] |  |  |  |  |  | Mycobacterium sp acid fast stain and culture panel - Sputum |
| 7929 | u-baktalv |  |  | 2264 | 1606 | 100% | name | 99.43 |  |  | N[26];A[38] | NEG 11% | U -Bakteeri, aluslasiviljely |  | Urine |  | Bacteria identified in Urine by Culture |
| 7930 | u-bakteeri,erikoisviljely |  |  | 125 | 81 | 100% | name | 100 |  |  | A[34] | NEG 12% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7931 | u-bakteeri,jatkoviljely |  |  | 15912 | 7949 | 100% | name | 100 |  |  | N[252];A[5208] | NEG 2% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7932 | u-bakteerijatkoviljely |  |  | 265 | 136 | 100% | name | 100 |  |  |  | NEG 28% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7933 | u-baktevi |  |  | 19430 | 7823 | 100% | name | 100 |  |  | N[1059];A[625] | NEG 4% | U -Bakteeri, erikoisviljely |  | Urine |  | Bacteria identified in Urine by Culture |
| 7934 | u-baktjvi |  |  | 421434 | 133768 | 100% | name | 100 |  |  | N[39824];A[100986] | POS <1%, NEG 6% | U -Bakteeri, jatkoviljely |  | Urine |  | Bacteria identified in Urine by Culture |
| 7935 | vankomysiiniresistenttienterokokki,viljely |  |  | 210 | 55 | 100% | name | 100 |  |  |  | NEG 44% |  |  |  |  | Vancomycin resistant Enterococcus [Presence] in Specimen by Organism specific culture |
| 7936 | virtsanbakteeriviljely |  |  | 13498 | 6448 | 100% | name | 100 |  |  | N[10];A[318] | NEG 37% |  |  |  |  | Bacteria identified in Urine by Culture |
| 7937 | virtsanbakteeriviljely,erikoisviljely |  |  | 540 | 335 | 100% | name | 100 |  |  |  | NEG 2% |  |  |  |  | Bacteria identified in Urine by Culture |
| 7938 | vrevi |  |  | 5662 | 1930 | 100% | name | 100 |  |  |  | NEG 2% |  | -Enterokokki, vankomysiiniresistentti, viljely |  |  | Vancomycin resistant Enterococcus [Presence] in Specimen by Organism specific culture |
| 7939 | ysköksenkolonisaatioviljely |  |  | 863 | 502 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Sputum by Culture |

