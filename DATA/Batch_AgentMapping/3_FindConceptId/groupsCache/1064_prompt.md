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
Here is group 1064.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3000764 | Benzodiazepines [Presence] in Urine | LOINC | TRUE |  | 1.000 | 3,467,410 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 1.000 | 361,155,380 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 39,235,080 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 263,055,230 |
| 3006093 | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 1,446,550 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.949 | 754,820 |
| 3020200 | Chlamydia trachomatis DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.949 | 206,130 |
| 1469934 | Homologous recombination deficiency status analysis [Presence] in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.949 | 0 |
| 3024421 | Chlamydia trachomatis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 70,120 |
| 3046976 | DPYD gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.947 | 4,060 |
| 40758895 | Direct antiglobulin test.complement C3d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.945 | 2,280 |
| 3009106 | TP53 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.942 | 3,100 |
| 3024950 | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.941 | 730,630 |
| 3020115 | Chlamydia trachomatis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.940 | 28,050 |
| 36304594 | Chlamydia trachomatis DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 1092096 | Chlamydia trachomatis L1 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 36203728 | Whole exome sequence analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.933 | 0 |
| 1091948 | Chlamydia trachomatis L3 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3022063 | Chlamydia trachomatis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 3046848 | Chlamydia trachomatis DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.928 | 6,130 |
| 40762049 | Direct antiglobulin test.complement C3b+C4d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.927 | 6,500 |
| 40759592 | Direct antiglobulin test.complement C3c specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.922 | 0 |
| 40758733 | Microscopic observation [Identifier] in Endometrium by Cyto stain | LOINC | TRUE |  | 0.921 | 0 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.921 | 2,280,550 |
| 3045942 | Benzodiazepines [Presence] in Specimen | LOINC | TRUE |  | 0.918 | 55,450 |
| 46237016 | CALR gene exon 9 mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.917 | 20,670 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.915 | 137,788,160 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.915 | 0 |
| 40757541 | Direct antiglobulin test.complement C3 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.914 | 18,900 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.913 | 0 |
| 647106 | Designer benzodiazepines [Presence] in Urine | LOINC | FALSE |  | 0.908 | 0 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.906 | 0 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 2,504,440 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.899 | 11,072,790 |
| 3007682 | Benzodiazepines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.898 | 22,087,550 |
| 3035732 | Benzodiazepines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 645,360 |
| 40757540 | Direct antiglobulin test.complement C3+C4 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.896 | 0 |
| 3041893 | Gene XXX mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.896 | 6,390 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.896 | 1,963,280 |
| 3028494 | Microscopic observation [Identifier] in Tissue by Dry mount | LOINC | TRUE |  | 0.895 | 0 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.894 | 83,500 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.893 | 0 |
| 3018006 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep | LOINC | TRUE |  | 0.890 | 2,172,990 |
| 3050931 | Microscopic observation [Identifier] in Endometrium by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.890 | 0 |
| 3031951 | Benzodiazepines [Presence] in Blood | LOINC | TRUE |  | 0.889 | 35,930 |
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.889 | 0 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.889 | 0 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.888 | 0 |
| 1176003 | Microscopic observation [Identifier] in Skin by Gram stain | LOINC | TRUE |  | 0.888 | 0 |
| 3031141 | Monocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 1,329,820 |
| 1469500 | CALR gene exon 9 mutations found [Identifier] in Blood or Tissue by Sequencing Nominal | LOINC | TRUE |  | 0.887 | 0 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.886 | 0 |
| 3001529 | Microscopic observation [Identifier] in Cervix by Gram stain | LOINC | TRUE |  | 0.886 | 179,440 |
| 3012728 | Benzodiazepines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.886 | 192,410 |
| 3000130 | Microscopic observation [Identifier] in Cervix by KOH preparation | LOINC | TRUE |  | 0.886 | 0 |
| 3035330 | Microscopic observation [Identifier] in Cervix by Other stain | LOINC | TRUE |  | 0.885 | 17,760 |
| 3025156 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 0.885 | 17,230 |
| 3031781 | Immature monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.883 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.883 | 49,040 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.883 | 0 |
| 3002208 | Microscopic observation [Identifier] in Prostate fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.882 | 0 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.881 | 0 |
| 44787042 | Monocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 36305844 | Microscopic observation [Identifier] in Cervix by Acid fast stain | LOINC | TRUE |  | 0.879 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.878 | 0 |
| 36660327 | Microscopic observation [Identifier] in Skin by Acid fast stain | LOINC | TRUE |  | 0.878 | 0 |
| 647235 | Benzodiazepines [Measurement] in Urine | LOINC | FALSE |  | 0.875 | 0 |
| 40758897 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.874 | 19,000 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3010475 | Direct antiglobulin test.complement specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.871 | 21,140 |
| 3007738 | Microscopic observation [Identifier] in Breast fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.871 | 0 |
| 3049840 | Microscopic observation [Identifier] in Endocervical brush by Cyto stain | LOINC | TRUE |  | 0.871 | 0 |
| 3019634 | Microscopic observation [Identifier] in Tissue by Wright stain | LOINC | TRUE |  | 0.870 | 0 |
| 3025991 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain Narrative | LOINC | TRUE |  | 0.867 | 47,800 |
| 36203729 | Whole genome sequence analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.866 | 0 |
| 3026260 | Monocytes Abnormal [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.865 | 7,850 |
| 3016717 | Microscopic observation [Identifier] in Tissue by Steiner stain | LOINC | TRUE |  | 0.864 | 0 |
| 3023360 | Microscopic observation [Identifier] in Stool by Trichrome stain | LOINC | TRUE |  | 0.863 | 81,430 |
| 1001641 | Benzodiazepines panel [Presence] - Urine by Screen method | LOINC | TRUE |  | 0.863 | 0 |
| 1633488 | Minimal residual disease | Cancer Modifier | TRUE |  | 0.862 | 0 |
| 40758898 | Direct antiglobulin test.IgM specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.861 | 0 |
| 40761064 | DPYD2A gene targeted mutation analysis [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.860 | 0 |
| 3022001 | Microscopic observation [Identifier] in Skin by KOH preparation | LOINC | TRUE |  | 0.858 | 3,220 |
| 3031805 | Promonocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.858 | 66,730 |
| 3000821 | NB gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.858 | 0 |
| 3015271 | Benzodiazepines [Presence] in Stool | LOINC | TRUE |  | 0.857 | 0 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.853 | 0 |
| 1988594 | MET gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.850 | 0 |
| 36305951 | Bacterial 23S rRNA gene azithromycin resistance mutation [Presence] by Molecular method | LOINC | TRUE |  | 0.847 | 0 |
| 3020068 | Microscopic observation [Identifier] in Duodenal fluid by Trichrome stain | LOINC | TRUE |  | 0.847 | 0 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.847 | 0 |
| 3022907 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.846 | 88,920 |
| 1091265 | DPYD gene.c.1236G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.846 | 0 |
| 3001745 | CBS gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.846 | 3,440 |
| 40758896 | Direct antiglobulin test.IgA specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.845 | 2,180 |
| 3030267 | Hemoglobin [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.843 | 604,640 |
| 1259714 | DPYD gene.c.1679T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.842 | 0 |
| 1259496 | DPYD gene.c.2846A>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.842 | 0 |
| 3001952 | Microscopic observation [Identifier] in Stool by Wet preparation | LOINC | TRUE |  | 0.841 | 5,800 |
| 3001426 | Microscopic observation [Identifier] in Stool by Gram stain | LOINC | TRUE |  | 0.841 | 9,920 |
| 3036403 | TP73L gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.841 | 0 |
| 3049199 | MDCR gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.841 | 0 |
| 3035461 | Microscopic observation [Identifier] in Duodenal fluid by Wet preparation | LOINC | TRUE |  | 0.841 | 0 |
| 3005426 | HP gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.840 | 0 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.839 | 45,060 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.839 | 11,134,140 |
| 3044226 | AR gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.839 | 0 |
| 46235083 | SI gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.838 | 0 |
| 1259589 | DPYD gene.c.1905+1G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.838 | 0 |
| 3026226 | HBB gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.838 | 2,260 |
| 645603 | Microscopic observation [Identifier] in Lymph node by Acid fast stain.Kinyoun modified | LOINC | FALSE |  | 0.838 | 0 |
| 3038971 | TH gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.838 | 0 |
| 3026719 | Microscopic observation [Identifier] in Skin by Tzanck smear | LOINC | TRUE |  | 0.834 | 1,020 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.834 | 0 |
| 3010451 | Benzodiazepines [Presence] in Gastric fluid | LOINC | TRUE |  | 0.831 | 0 |
| 40763092 | PIK3CA gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.831 | 0 |
| 3017672 | Microscopic observation [Identifier] in Gastric fluid by Cyto stain | LOINC | TRUE |  | 0.826 | 0 |
| 1091308 | DNMT3A gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.826 | 0 |
| 37208988 | Haemoglobin presence in urine | SNOMED | TRUE |  | 0.825 | 0 |
| 42528716 | CALR gene exon 9 full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.823 | 0 |
| 3025056 | Microscopic observation [Identifier] in Gastric fluid by Acid fast stain | LOINC | TRUE |  | 0.822 | 0 |
| 1001873 | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.821 | 0 |
| 3026123 | Microscopic observation [Identifier] in Stool by Acid fast stain | LOINC | TRUE |  | 0.819 | 3,070 |
| 3006413 | Microscopic observation [Identifier] in Nipple discharge by Cyto stain | LOINC | TRUE |  | 0.819 | 0 |
| 3001099 | RB1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.818 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.818 | 18,125,380 |
| 3044222 | Benzodiazepines [Presence] in Meconium | LOINC | TRUE |  | 0.817 | 7,880 |
| 3013469 | CTNNB1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.814 | 0 |
| 3006650 | Microscopic observation [Identifier] in Gastric fluid by Dark field examination | LOINC | TRUE |  | 0.814 | 0 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.813 | 73,560,830 |
| 3020720 | BRCA1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.813 | 8,980 |
| 40761035 | CDKN2A+CDK4 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.813 | 0 |
| 1617608 | TP53 gene deletion and duplication mutation analysis [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.813 | 0 |
| 3031701 | CCND1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.813 | 0 |
| 3028927 | DYS gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.811 | 4,140 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.810 | 39,847,170 |
| 1002050 | NUDT15 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.806 | 3,000 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.806 | 535,060 |
| 3045008 | CASR gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.806 | 0 |
| 40760960 | Microscopic observation [Identifier] in Urethra by Wet preparation | LOINC | TRUE |  | 0.804 | 0 |
| 3000339 | Benzodiazepines [Presence] in Vitreous fluid | LOINC | TRUE |  | 0.804 | 0 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.804 | 0 |
| 43055450 | Benzodiazepines [Presence] in Saliva (oral fluid) | LOINC | TRUE |  | 0.802 | 0 |
| 3035975 | Microscopic observation [Identifier] in Neck mass fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.799 | 0 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.799 | 19,218,720 |
| 3037998 | Microscopic observation [Identifier] in Specimen by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.798 | 0 |
| 40757581 | CYP2C9 and VKORC1 panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.798 | 0 |
| 3039049 | Pharmacogenetic DNA analysis panel | LOINC | TRUE |  | 0.798 | 1,650 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.795 | 0 |
| 46236477 | Mycobacterium abscessus complex clarithromycin resistance erm(41) truncated gene [Presence] by Molecular method | LOINC | TRUE |  | 0.793 | 0 |
| 40765019 | Erythromyin+clindamycin resistance ermA + ermC genes [Presence] by Molecular method | LOINC | TRUE |  | 0.793 | 0 |
| 43534060 | CYP2D6 gene and CYP2C19 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.792 | 0 |
| 3036551 | Spermatozoa [Morphology] in Semen | LOINC | TRUE |  | 0.791 | 79,420 |
| 43534037 | Mycobacterium tuberculosis rpsL+rrs genes aminoglycoside resistance mutation [Presence] by Molecular method | LOINC | TRUE |  | 0.789 | 0 |
| 3003905 | Microscopic observation [Identifier] in Specimen by Smear | LOINC | TRUE |  | 0.789 | 10,540 |
| 36303293 | Microscopic observation [Identifier] in Wound by Acid fast stain | LOINC | TRUE |  | 0.788 | 0 |
| 3004993 | Microscopic observation [Identifier] in Superficial tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.788 | 0 |
| 3034564 | CLA2 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.787 | 0 |
| 3040122 | Chronic lymphocytic leukemia gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.787 | 0 |
| 645338 | Gene mutations present/reference genome sequence in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.787 | 0 |
| 46236476 | Mycobacterium abscessus complex clarithromycin resistance erm(41) full length gene [Presence] by Molecular method | LOINC | TRUE |  | 0.786 | 0 |
| 21492686 | Pharmacogenomic analysis basic associated observations panel - Blood or Tissue | LOINC | TRUE |  | 0.783 | 0 |
| 21493868 | CYP3A4 and CYP3A5 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.782 | 0 |
| 3007654 | Microscopic observation [Identifier] in Wound by Gram stain | LOINC | TRUE |  | 0.781 | 1,005,790 |
| 3043405 | Microscopic observation [Identifier] in Specimen by Non-gynecological cytology method | LOINC | TRUE |  | 0.781 | 10,840 |
| 1091656 | Hereditary multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.780 | 0 |
| 21493179 | Pharmacogenomics result panel | LOINC | TRUE |  | 0.780 | 0 |
| 3035792 | Gene XXX targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.780 | 5,740 |
| 37020700 | Microorganism resistance mutation detected [Presence] by Molecular method | LOINC | TRUE |  | 0.778 | 0 |
| 3021466 | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.777 | 17,550 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.777 | 0 |
| 3039253 | RS1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.777 | 0 |
| 43534039 | Mycobacterium tuberculosis ethA gene ethionamide resistance mutation [Presence] by Molecular method | LOINC | TRUE |  | 0.776 | 0 |
| 3035517 | SCA gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.776 | 2,070 |
| 3051704 | Genechip kit panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.773 | 0 |
| 1092354 | Mycoplasma pneumoniae DNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.773 | 0 |
| 3020271 | Microscopic observation [Identifier] in Pelvis fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.772 | 0 |
| 43534038 | Mycobacterium tuberculosis ethB gene ethionamide resistance mutation [Presence] by Molecular method | LOINC | TRUE |  | 0.772 | 0 |
| 36304372 | Mycobacterium tuberculosis complex rpoB gene rifAMPin resistance mutation [Presence] by Molecular method | LOINC | TRUE |  | 0.772 | 2,670 |
| 1469793 | Spermatozoa [#] in Semen | LOINC | TRUE | 10*6 | 0.772 | 0 |
| 3037143 | Microscopic observation [Identifier] in Urethra by Gram stain | LOINC | TRUE |  | 0.766 | 0 |
| 36031843 | Gene XXX mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.766 | 0 |
| 1002327 | Warfarin response genotype panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.765 | 0 |
| 1988979 | Hearing loss multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.762 | 0 |
| 3039993 | HEXA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.762 | 4,130 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.761 | 59,584,140 |
| 3006595 | Microscopic observation [Identifier] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.761 | 50,450 |
| 1091032 | Multiple myeloma minimal residual disease analysis [Presence] in Bone marrow by NAA with non-probe detection | LOINC | TRUE |  | 0.761 | 0 |
| 36659869 | Psychotropic medication pharmacogenomic analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.760 | 0 |
| 3044197 | NEB gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.759 | 3,990 |
| 3049172 | Sequence variation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.747 | 0 |
| 43055144 | Spermatozoa [#] in Semen --post ejaculate | LOINC | TRUE | 10*6 | 0.741 | 14,940 |
| 3039635 | Spermatids/Spermatozoa in Semen | LOINC | TRUE | % | 0.740 | 0 |
| 1733805 | Targeted genomic sequence analysis panel, solid organ neoplasm, circulating cell-free DNA (cfDNA) analysis from plasma of 521 genes, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, and microsatellite instabili... | CPT4 | FALSE |  | 0.738 | 0 |
| 745519 | Oncology (solid tumor), cell-free circulating DNA, targeted genomic sequence analysis panel of 84 genes, interrogation for sequence variants, aneuploidy-corrected gene copy number amplifications and losses, gene rearrangements, and microsatellite insta... | CPT4 | TRUE |  | 0.735 | 0 |
| 3000606 | Spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.734 | 52,490 |
| 1389540 | Targeted genomic sequence analysis panel, solid organ neoplasm, cell-free circulating DNA analysis of 55-74 genes, interrogation for sequence variants, gene copy number amplifications, and gene rearrangements | CPT4 | TRUE |  | 0.732 | 11,470 |
| 645983 | Clonal frequency in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.730 | 0 |
| 3017312 | HC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.729 | 2,600 |
| 3029547 | Molecular diagnostic overall interpretation [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.729 | 18,070 |
| 3051399 | Genetic variant clinical significance [Interpretation] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.724 | 1,100 |
| 927015 | Targeted genomic sequence analysis panel, acute myelogenous leukemia, DNA analysis, 194 genes, interrogation for sequence variants, copy number variants or rearrangements | CPT4 | TRUE |  | 0.723 | 0 |
| 1552109 | Targeted genomic sequence analysis panel, solid organ neoplasm, cell-free circulating DNA analysis of 83 or more genes, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, microsatellite instability and tumor muta... | CPT4 | TRUE |  | 0.721 | 5,290 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.721 | 2,795,540 |
| 1761870 | Platelet disorders multigene analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.720 | 0 |
| 46236291 | ENG gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.718 | 0 |
| 3030619 | Spermatozoa Progressive [Presence] in Semen | LOINC | TRUE |  | 0.716 | 2,410 |
| 46235726 | HEXB gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.715 | 0 |
| 3965536 | Acute myeloid leukemia minimal residual disease in Bone marrow by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.714 | 0 |
| 3023258 | Spermatozoa Normal/Spermatozoa in Semen | LOINC | TRUE | % | 0.711 | 13,490 |
| 3023566 | Spermatozoa Ab [Presence] in Semen | LOINC | TRUE |  | 0.711 | 0 |
| 3039076 | Gene product metabolic activity interpretation in Blood or Tissue Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.709 | 0 |
| 21494695 | Spermatozoa Aggregated [Presence] in Semen | LOINC | TRUE |  | 0.709 | 7,930 |
| 40763629 | HC gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.709 | 7,310 |
| 3014662 | BRCA2 gene c.6174delT [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.708 | 0 |
| 3017425 | TCRD gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.701 | 0 |
| 3051038 | Chromosome [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.700 | 20,870 |
| 3017962 | TCRG gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.699 | 7,120 |
| 3053078 | Spermatozoa Amorphous Head [Presence] in Semen | LOINC | TRUE |  | 0.698 | 0 |
| 46236485 | PCDH15 gene c.733C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.697 | 0 |
| 46235518 | HTR2C gene c.-759C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.695 | 0 |
| 1091504 | H3C14 gene targeted mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.694 | 0 |
| 648776 | Combined humoral and cell-mediated immunodeficiency multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.693 | 0 |
| 46235516 | HTR2C gene c.796G>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.691 | 0 |
| 3035480 | NSD1 gene deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.691 | 0 |
| 3964788 | Bone marrow transplant chimerism panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.686 | 0 |
| 36032206 | TERT gene promotor region targeted mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.683 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.682 | 2,250 |
| 1761578 | Genetic disease analysis overall carrier interpretation in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.682 | 0 |
| 43533999 | Cancer related multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.681 | 2,080 |
| 3050645 | TCRB and HC gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.680 | 0 |
| 649098 | B-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.680 | 0 |
| 1092341 | POLE targeted gene mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.680 | 0 |
| 3029298 | HC gene rearrangements in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.678 | 47,490 |
| 648479 | CLL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.670 | 0 |
| 3037009 | MLL gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.670 | 0 |
| 645216 | T-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.667 | 0 |
| 3045253 | Malignant cells/cells in Bone marrow | LOINC | TRUE | % | 0.663 | 0 |
| 3965853 | B-Cell lymphoblastic leukemia monitoring minimal residual disease detection in Blood or Marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.660 | 0 |
| 44786698 | BCR-ABL1 p210 Major Molecular Response (MMR) [Presence] in Blood or Tissue by Molecular genetics method --post treatment | LOINC | TRUE |  | 0.656 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2873 | -c3d |  |  | 313 | 259 | 100% | name | 89.14 |  |  |  | NEG 87% |  |  |  |  | Direct antiglobulin test.C3d specific [Presence] on Red Blood Cells |
| 2874 | -ctr-d |  |  | 115 | 69 | 100% | name | 100 |  |  |  |  |  |  |  | DNA test | Chlamydia trachomatis DNA [Presence] by NAA with probe detection |
| 2875 | 4049ln-pad |  |  | 152 | 89 | 100% | name | 100 |  |  | A[56] |  |  |  |  |  | Microscopic observation [Identifier] in Lymph node |
| 2876 | 4184sk-padihot |  |  | 251 | 173 | 100% | name | 100 |  |  | A[9] |  |  |  |  |  | Microscopic observation [Identifier] in Skin |
| 2877 | 4194ts-pad-4 |  |  | 386 | 299 | 100% | name | 100 |  |  | A[46] |  |  |  |  |  | Microscopic observation [Identifier] in Tissue |
| 2878 | 4763ts-padpros |  |  | 169 | 138 | 100% | name | 100 |  |  | A[116] |  |  |  |  |  | Microscopic observation [Identifier] in Prostate |
| 2879 | 4765ln-padsent |  |  | 133 | 95 | 100% | name | 100 |  |  | A[28] |  |  |  |  |  | Microscopic observation [Identifier] in Sentinel lymph node |
| 2880 | 6144ts-padbrea |  |  | 133 | 89 | 100% | name | 100 |  |  | A[59] |  |  |  |  |  | Microscopic observation [Identifier] in Breast |
| 2881 | 6146br-pad-4 |  |  | 239 | 150 | 100% | name | 100 |  |  | A[129] |  |  |  |  |  | Microscopic observation [Identifier] in Breast |
| 2882 | 6147gi-pad-4 |  |  | 208 | 119 | 100% | name | 100 |  |  | A[124] |  |  |  |  |  | Microscopic observation [Identifier] in Gastrointestinal tract |
| 2883 | 6388ts-padkolp |  |  | 250 | 162 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Cervix |
| 2884 | 6389ts-padendo |  |  | 450 | 316 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Endometrium |
| 2885 | b-calr-d |  |  | 429 | 418 | 100% | name | 100 |  |  | N[10];A[7] |  |  |  | Blood | DNA test | CALR gene mutations found [Identifier] in Blood by Molecular genetics method |
| 2886 | b-dpyd-d | form | form | 211 | 210 | 6% | name+unit | 100 |  |  |  |  |  |  | Blood | DNA test | DPYD gene mutations found [Identifier] in Blood by Molecular genetics method |
| 2887 | b-dpyd-d |  |  | 3117 | 3029 | 94% | name | 100 |  |  | N[804] |  |  |  | Blood | DNA test | DPYD gene mutations found [Identifier] in Blood by Molecular genetics method |
| 2888 | b-dpydl-d |  |  | 101 | 97 | 100% | name | 100 |  |  |  |  |  |  | Blood | DNA test | DPYD gene mutations found [Identifier] in Blood by Molecular genetics method |
| 2889 | b-exkon-d |  |  | 227 | 226 | 100% | name | 100 |  |  | N[91] |  |  |  | Blood | DNA test | Whole exome sequence analysis in Blood by Molecular genetics method |
| 2890 | b-exseq-d |  |  | 105 | 103 | 100% | name | 100 |  |  | N[57] |  |  |  | Blood | DNA test | Whole exome sequence analysis in Blood by Molecular genetics method |
| 2891 | b-extri-d |  |  | 151 | 150 | 100% | name | 100 |  |  | N[78] |  |  |  | Blood | DNA test | Whole exome sequence analysis trio in Blood by Molecular genetics method |
| 2892 | b-farml-d |  |  | 214 | 210 | 100% | name | 100 |  |  | N[25] |  |  |  | Blood | DNA test | Pharmacogenomics panel - Blood by Molecular genetics method |
| 2893 | b-kim-d |  |  | 246 | 65 | 100% | name | 100 |  |  |  |  |  |  | Blood | DNA test | Chimerism in Blood by Molecular genetics method |
| 2894 | b-mon,tmd | e3/ul | e3/ul | 146 | 139 | 100% | name+unit+values | 0 | [0.2, 0.2, 0.3, 0.3, 0.4, 0.4, 0.5, 0.6, 0.7] |  |  |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 2895 | b-mut-d |  |  | 262 | 257 | 100% | name | 100 |  |  |  |  |  |  | Blood | DNA test | Gene mutations found [Identifier] in Blood by Molecular genetics method |
| 2896 | b-ngs-d |  |  | 279 | 271 | 100% | name | 100 |  |  |  |  |  |  | Blood | DNA test | Targeted gene panel - Blood by Sequencing |
| 2897 | b-tp53-d |  |  | 242 | 217 | 100% | name | 100 |  |  | N[110] |  |  |  | Blood | DNA test | TP53 gene mutations found [Identifier] in Blood by Molecular genetics method |
| 2898 | bentsod |  |  | 170 | 29 | 100% | name | 100 |  |  |  | POS 59%, NEG 31% |  |  |  |  | Benzodiazepines [Presence] |
| 2899 | bm-resid |  |  | 474 | 137 | 100% | name | 100 |  |  | N[118] |  |  |  | Bone marrow |  | Minimal residual disease [Presence] in Bone marrow |
| 2900 | bzd |  |  | 146 | 56 | 100% | name | 100 |  |  |  | POS 30%, NEG 70% |  |  |  |  | Benzodiazepines [Presence] |
| 2901 | cpd |  |  | 179 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2902 | e-rwd | % | % | 171 | 149 | 100% | name+unit+values | 0 | [12, 12, 12, 13, 13, 13, 13, 13, 14] |  | N[152];H[19] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 2903 | mpmut-d |  |  | 404 | 278 | 100% | name | 100 |  |  |  |  |  |  |  | DNA test | Mycoplasma pneumoniae macrolide resistance mutation [Presence] by Molecular genetics method |
| 2904 | pt-notsd |  |  | 226 | 211 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2905 | sp-pesud |  |  | 150 | 31 | 100% | name | 100 |  |  | N[76] |  |  |  | Sperm / semen |  | Spermatozoa [Interpretation] in Semen |
| 2906 | ts-hrd-d |  |  | 137 | 126 | 100% | name | 100 |  |  | N[88] |  |  |  | Tissue | DNA test | Homologous recombination deficiency [Presence] in Tissue by Molecular genetics method |
| 2907 | ts-makon-d |  |  | 268 | 228 | 100% | name | 100 |  |  | N[98] |  |  |  | Tissue | DNA test | Molecular genetics study [Interpretation] in Tissue by Molecular genetics method |
| 2908 | ts.pad-ih |  |  | 224 | 195 | 100% | name | 100 |  |  |  |  |  |  |  | Immunohistochemical | Microscopic observation [Identifier] in Tissue by Immune stain |
| 2909 | tspadbrea |  |  | 128 | 122 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Breast |
| 2910 | u-bld-o |  |  | 209 | 147 | 100% | name+values | 30.14 | [0, 0, 0, 0, 0, 0, 1, 2, 3] |  | N[176] | POS 22%, NEG 13% |  |  | Urine | Qualitative test (also semi-quantitative) | Hemoglobin [Presence] in Urine by Test strip |
| 2911 | u-bzd |  |  | 143 | 10 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Benzodiazepines [Presence] in Urine |

