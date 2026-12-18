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
Here is group 131.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.950 | 0 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.927 | 0 |
| 3046246 | Microscopic observation [Identifier] in Tissue by Rapid stain | LOINC | TRUE |  | 0.925 | 0 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.925 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.924 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.920 | 0 |
| 3016717 | Microscopic observation [Identifier] in Tissue by Steiner stain | LOINC | TRUE |  | 0.919 | 0 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.918 | 0 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.917 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.910 | 49,040 |
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.905 | 0 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.887 | 0 |
| 3002202 | Microscopic observation [Identifier] in Tissue by Dark field examination | LOINC | TRUE |  | 0.876 | 0 |
| 3014739 | Microscopic observation [Identifier] in Lung fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.869 | 0 |
| 3023360 | Microscopic observation [Identifier] in Stool by Trichrome stain | LOINC | TRUE |  | 0.868 | 81,430 |
| 3038224 | Microscopic observation [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.865 | 15,257,480 |
| 40760960 | Microscopic observation [Identifier] in Urethra by Wet preparation | LOINC | TRUE |  | 0.863 | 0 |
| 3007738 | Microscopic observation [Identifier] in Breast fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.859 | 0 |
| 3020068 | Microscopic observation [Identifier] in Duodenal fluid by Trichrome stain | LOINC | TRUE |  | 0.858 | 0 |
| 3006595 | Microscopic observation [Identifier] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.847 | 50,450 |
| 3037143 | Microscopic observation [Identifier] in Urethra by Gram stain | LOINC | TRUE |  | 0.847 | 0 |
| 3001952 | Microscopic observation [Identifier] in Stool by Wet preparation | LOINC | TRUE |  | 0.846 | 5,800 |
| 3035461 | Microscopic observation [Identifier] in Duodenal fluid by Wet preparation | LOINC | TRUE |  | 0.845 | 0 |
| 37019823 | Microscopic observation [Identifier] in Genital specimen by Giemsa stain | LOINC | TRUE |  | 0.843 | 0 |
| 3001426 | Microscopic observation [Identifier] in Stool by Gram stain | LOINC | TRUE |  | 0.842 | 9,920 |
| 3006650 | Microscopic observation [Identifier] in Gastric fluid by Dark field examination | LOINC | TRUE |  | 0.839 | 0 |
| 3048285 | Microscopic observation [Identifier] in Genital specimen by Gram stain | LOINC | TRUE |  | 0.835 | 0 |
| 36031764 | Microscopic observation [Identifier] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.833 | 0 |
| 3036272 | Microscopic observation [Identifier] in Genital fluid by Gram stain | LOINC | TRUE |  | 0.832 | 0 |
| 3003745 | Microscopic observation [Identifier] in Urine by Gram stain | LOINC | TRUE |  | 0.829 | 545,280 |
| 3017672 | Microscopic observation [Identifier] in Gastric fluid by Cyto stain | LOINC | TRUE |  | 0.827 | 0 |
| 3025056 | Microscopic observation [Identifier] in Gastric fluid by Acid fast stain | LOINC | TRUE |  | 0.827 | 0 |
| 46235761 | Microscopic observation [Identifier] in Bronchoalveolar lavage by Methenamine silver nitrate stain | LOINC | TRUE |  | 0.822 | 0 |
| 3001057 | Microscopic observation [Identifier] in Genital mucus by Gram stain | LOINC | TRUE |  | 0.822 | 0 |
| 3026123 | Microscopic observation [Identifier] in Stool by Acid fast stain | LOINC | TRUE |  | 0.821 | 3,070 |
| 3006910 | Microscopic observation [Identifier] in Stool by Dark field examination | LOINC | TRUE |  | 0.821 | 0 |
| 3005428 | Microscopic observation [Identifier] in Tissue by Bielschowsky stain | LOINC | TRUE |  | 0.820 | 0 |
| 36304856 | Microscopic observation [Identifier] in Cerebral spinal fluid by Giemsa stain | LOINC | TRUE |  | 0.820 | 0 |
| 3029178 | Microscopic observation [Identifier] in Bronchial specimen by Iron hematoxylin stain | LOINC | TRUE |  | 0.820 | 0 |
| 1091073 | Microscopic observation [Identifier] in Bronchoalveolar lavage by Gram stain | LOINC | TRUE |  | 0.816 | 0 |
| 3025428 | Microscopic observation [Identifier] in Cerebral spinal fluid | LOINC | TRUE |  | 0.810 | 0 |
| 3016485 | Microscopic observation [Identifier] in Bronchial specimen by Acid fast stain | LOINC | TRUE |  | 0.809 | 43,210 |
| 3031677 | Microscopic observation [Identifier] in Bronchial specimen by Cyto stain | LOINC | TRUE |  | 0.807 | 0 |
| 36305245 | Microscopic observation [Identifier] in Lower respiratory specimen by Giemsa stain | LOINC | TRUE |  | 0.807 | 0 |
| 3037998 | Microscopic observation [Identifier] in Specimen by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.804 | 0 |
| 3006413 | Microscopic observation [Identifier] in Nipple discharge by Cyto stain | LOINC | TRUE |  | 0.804 | 0 |
| 1176246 | Microscopic observation [Identifier] in Lower respiratory specimen by Acid fast stain | LOINC | TRUE |  | 0.802 | 0 |
| 3029205 | Microscopic observation [Identifier] in Bronchial specimen by Oil red O stain | LOINC | TRUE |  | 0.798 | 0 |
| 3031354 | Microscopic observation [Identifier] in Cerebral spinal fluid by Cyto stain | LOINC | TRUE |  | 0.796 | 0 |
| 3036321 | Microscopic observation [Identifier] in Submandibular fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.795 | 0 |
| 3035975 | Microscopic observation [Identifier] in Neck mass fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.794 | 0 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.787 | 0 |
| 3003539 | Microscopic observation [Identifier] in Tissue by Bodian stain | LOINC | TRUE |  | 0.785 | 0 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.785 | 0 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.782 | 0 |
| 3001886 | Microscopic observation [Identifier] in Cerebral spinal fluid by Gram stain | LOINC | TRUE |  | 0.782 | 712,310 |
| 3004993 | Microscopic observation [Identifier] in Superficial tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.779 | 0 |
| 3009522 | Microscopic observation [Identifier] in Parotid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.779 | 0 |
| 3002946 | Microscopic observation [Identifier] in Throat by Gram stain | LOINC | TRUE |  | 0.777 | 0 |
| 3012625 | Microscopic observation [Identifier] in Cerebral spinal fluid by Acid fast stain | LOINC | TRUE |  | 0.776 | 9,160 |
| 3001977 | Microscopic observation [Identifier] in Tissue by Hematoxylin-eosin-Mayers progressive stain | LOINC | TRUE |  | 0.772 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5738 | -kudosnäytteenhistologinentutkimus,makropreparaatti |  |  | 528 | 514 | 100% | name | 100 |  |  | N[106] |  |  |  |  |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5739 | br-pad-4 |  |  | 5558 | 4838 | 100% | name | 100 |  |  | N[150];A[225];AA[1333] |  | Br-Rinnan histologinen tutkimus, laaja leikkauspreparaatti |  |  |  | Microscopic observation [Identifier] in Breast by Light microscopy |
| 5740 | gi-pad-4 |  |  | 4626 | 4310 | 100% | name | 100 |  |  | N[311];A[137];AA[944] |  | Gi-Gi-alueen näytteen histologinen tutkimus, laaja leikkauspreparaatti |  | Gastrointestinal canal |  | Microscopic observation [Identifier] in Gastrointestinal tract by Light microscopy |
| 5741 | kudoksenhistologinentutkimus,pienikudosnäyte |  |  | 2104 | 1324 | 100% | name | 100 |  |  | A[322] |  |  |  |  |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5742 | kudosnäytteenhist.tutk.,laajaleik.prep. |  |  | 695 | 510 | 100% | name | 100 |  |  | A[283] |  |  |  |  |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5743 | kudosnäytteenhist.tutk.,suppealeikkauspreparaatti |  |  | 989 | 784 | 100% | name | 100 |  |  | A[75] |  |  |  |  |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5744 | kudosnäytteenhistologinentutkimus,pienikudosnäyte |  |  | 4570 | 3066 | 100% | name | 100 |  |  | N[181];A[465] |  |  |  |  |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5745 | kudosnäytteenhistologinentutkimus,suppealeikkauspreparaatti |  |  | 576 | 456 | 100% | name | 100 |  |  | A[19] |  |  |  |  |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5746 | lu-pad |  |  | 2366 | 1653 | 100% | name | 100 |  |  | N[488];A[14];AA[657] |  | Lu-Keuhkon histologinen tutkimus, parenkyymitaudin selvittely; Lu-Keuhkon parenkyymitaudin selvittely, biopsianäyte |  | Lung |  | Microscopic observation [Identifier] in Lung by Light microscopy |
| 5747 | lu-pad-4 |  |  | 828 | 762 | 100% | name | 100 |  |  | N[68];A[23];AA[253] |  | Lu-Keuhkonäytteen histologinen tutkimus, laaja leikkauspreparaatti |  | Lung |  | Microscopic observation [Identifier] in Lung by Light microscopy |
| 5748 | ts-histologinentutkimus,1-3näytettä |  |  | 948 | 587 | 100% | name | 100 |  |  | N[553] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5749 | ts-kudoksenhistologinentutkimus,laajaleikkauspreparaatti |  |  | 517 | 336 | 100% | name | 100 |  |  | A[173] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5750 | ts-kudoksenhistologinentutkimus,suppealeikkauspreparaatti |  |  | 1125 | 791 | 100% | name | 100 |  |  | A[97] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5751 | ts-kudosnäytteenhist.tutk.,suppealeikkauspreparaatti |  |  | 1326 | 962 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5752 | ts-kudosnäytteenhistol.tutk.(1-3näyt.) |  |  | 3845 | 2299 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5753 | ts-kudosnäytteenhistologinenerikois-/lisävärjäys |  |  | 1385 | 1224 | 100% | name | 100 |  |  | N[281] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Special stain |
| 5754 | ts-kudosnäytteenhistologinentutkimus,laajaleik |  |  | 1116 | 778 | 100% | name | 100 |  |  | A[384] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5755 | ts-kudosnäytteenhistologinentutkimus,pieni |  |  | 4259 | 2616 | 100% | name | 100 |  |  | A[503] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5756 | ts-kudosnäytteenhistologinentutkimus,pienikudosnäyte |  |  | 3013 | 1835 | 100% | name | 100 |  |  | A[534] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5757 | ts-kudosnäytteenhistologinentutkimus,suppeaprepar |  |  | 1112 | 859 | 100% | name | 100 |  |  | A[105] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5758 | ts-kudosnäytteenhistologinentutkimus1-3n |  |  | 936 | 553 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5759 | ts-pad-1 |  |  | 274076 | 151330 | 100% | name | 100 |  |  | N[26649];A[2125];AA[8620] |  | Ts-Kudosnäytteen histologinen tutkimus, 1-3 eriteltyä pientä näytettä, samaan kokonaisuuteen kuuluvia |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5760 | ts-pad-2 |  |  | 10499 | 9053 | 100% | name | 100 |  |  | N[381];A[14];AA[208] |  | Ts-Kudosnäytteen histologinen tutkimus, 4 tai useampia eriteltyjä pieniä näytteitä |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5761 | ts-pad-3 |  |  | 82572 | 62136 | 100% | name | 100 |  |  | N[13101];A[790];AA[5441] |  | Ts-Kudosnäytteen histologinen tutkimus, suppea leikkauspreparaatti |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5762 | ts-pad-4 |  |  | 36176 | 29691 | 100% | name | 100 |  |  | N[6197];A[613];AA[4289] |  | Ts-Kudosnäytteen histologinen tutkimus, laaja leikkauspreparaatti |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5763 | ts-pad-5 |  |  | 5120 | 4569 | 100% | name | 100 |  |  | N[778];A[8];AA[1316] |  | Ts-Erittäin laaja histologinen tutkimus tai monielinkudospreparaatti |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5764 | ts-pad4-hn |  |  | 974 | 874 | 100% | name | 100 |  |  | N[84];AA[254] |  | Ts-Pään ja kaulan alueen histologinen tutkimus, laaja leikkauspreparaatti |  | Tissue |  | Microscopic observation [Identifier] in Head and neck by Light microscopy |
| 5765 | ts-padcns |  |  | 1224 | 1021 | 100% | name | 100 |  |  | N[35] |  | Ts-Keskushermoston histologinen tutkimus, kirurginen näyte |  | Tissue |  | Microscopic observation [Identifier] in Central nervous system by Light microscopy |
| 5766 | ts-yksinkertainenhistologinentutkimus(perusterv |  |  | 519 | 455 | 100% | name | 100 |  |  | N[186] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5767 | ts-yksinkertainenhistologinentutkimus(perusterv.huolto)turku |  |  | 1471 | 1364 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 5768 | ug-pad-4 |  |  | 4926 | 4577 | 100% | name | 100 |  |  | N[258];A[44];AA[595] |  | Ug- Urogenitaalialueen näytteen histologinen tutkimus, laaja leikkauspreparaatti |  |  |  | Microscopic observation [Identifier] in Genitourinary tract by Light microscopy |

