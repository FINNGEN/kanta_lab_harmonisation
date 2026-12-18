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
Here is group 1037.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006093 | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,446,550 |
| 3024950 | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 1.000 | 730,630 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 23,396,520 |
| 3025986 | Microscopic observation [Identifier] in Specimen by Cyto stain | LOINC | TRUE |  | 1.000 | 43,000 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 1.000 | 0 |
| 3011371 | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 565,760 |
| 3003510 | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,186,050 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 3041426 | Ketones [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,450 |
| 3012512 | Microscopic observation [Identifier] in Sputum by Cyto stain | LOINC | TRUE |  | 1.000 | 0 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.983 | 7,160 |
| 37019810 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 36031325 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 3050361 | Neisseria gonorrhoeae DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 50,650 |
| 1092096 | Chlamydia trachomatis L1 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.971 | 0 |
| 3024421 | Chlamydia trachomatis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.967 | 70,120 |
| 46236265 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.965 | 0 |
| 3000866 | Neisseria gonorrhoeae DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.959 | 42,370 |
| 1091948 | Chlamydia trachomatis L3 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 3020115 | Chlamydia trachomatis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.957 | 28,050 |
| 3051893 | Chlamydia trachomatis L2 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 3030560 | Chlamydia sp DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.953 | 367,850 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.951 | 38,655,570 |
| 42868635 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.948 | 2,507,330 |
| 3034878 | Chlamydia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 14,480 |
| 37021472 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.945 | 3,680,570 |
| 3004275 | Chlamydia trachomatis DNA [Presence] in Conjunctival specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.939 | 4,420 |
| 3045281 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.937 | 48,860 |
| 40763311 | Neisseria gonorrhoeae rRNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.936 | 418,720 |
| 40766734 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 354,370 |
| 3046325 | Ketones [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.935 | 8,670 |
| 3020200 | Chlamydia trachomatis DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.931 | 206,130 |
| 40760299 | Neisseria gonorrhoeae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3049703 | Chlamydia trachomatis DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 2,700 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 0.928 | 3,100,570 |
| 3031356 | Chlamydia trachomatis rRNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.927 | 304,060 |
| 3036736 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 32,420 |
| 3033270 | Neisseria gonorrhoeae DNA [Presence] in Specimen from Donor by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 3036119 | Neisseria gonorrhoeae DNA [Presence] in Conjunctival specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 36032175 | Neisseria gonorrhoeae DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.924 | 165,820 |
| 3042761 | Neisseria gonorrhoeae DNA [Presence] in Specimen by Probe with signal amplification | LOINC | TRUE |  | 0.923 | 44,690 |
| 3045028 | Neisseria gonorrhoeae rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 3,986,310 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 0.921 | 993,040 |
| 3965719 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 42868636 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.914 | 0 |
| 3031677 | Microscopic observation [Identifier] in Bronchial specimen by Cyto stain | LOINC | TRUE |  | 0.913 | 0 |
| 3053322 | Second trimester quad maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.911 | 4,920 |
| 3033989 | Chlamydia sp DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 0.910 | 11,820,360 |
| 3032459 | Ketones [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.910 | 3,753,420 |
| 3004707 | Ketones [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.909 | 661,160 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.909 | 0 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.908 | 1,300 |
| 3010986 | Microscopic observation [Identifier] in Sputum by Silver stain | LOINC | TRUE |  | 0.907 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.906 | 0 |
| 3043533 | Chlamydia trachomatis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.905 | 148,510 |
| 3002516 | Microscopic observation [Identifier] in Sputum by Gram stain | LOINC | TRUE |  | 0.904 | 3,097,840 |
| 1469653 | Neisseria gonorrhoeae DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 3020963 | Microscopic observation [Identifier] in Specimen by Giemsa stain | LOINC | TRUE |  | 0.903 | 0 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.902 | 16,525,740 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.902 | 0 |
| 43055688 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen | LOINC | TRUE |  | 0.902 | 109,370 |
| 3046574 | Neisseria gonorrhoeae DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.902 | 166,990 |
| 3017324 | Toxicology panel - Blood | LOINC | TRUE |  | 0.901 | 4,180 |
| 3016825 | Microscopic observation [Identifier] in Body fluid by Cyto stain | LOINC | TRUE |  | 0.900 | 2,530 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.900 | 0 |
| 3007268 | Ketones [Moles/volume] in Serum or Plasma by Test strip | LOINC | TRUE | mmol/L | 0.900 | 17,930 |
| 647732 | Ketones [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.898 | 0 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.898 | 0 |
| 1091777 | Neisseria gonorrhoeae DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 42868637 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 42868638 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.893 | 0 |
| 3011588 | Microscopic observation [Identifier] in Sputum by Acid fast stain | LOINC | TRUE |  | 0.893 | 417,360 |
| 3008116 | Ketones [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.893 | 1,444,360 |
| 3050201 | Ketones [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.892 | 0 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.892 | 0 |
| 3046246 | Microscopic observation [Identifier] in Tissue by Rapid stain | LOINC | TRUE |  | 0.891 | 0 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.890 | 1,516,890 |
| 3018156 | Microscopic observation [Identifier] in Specimen by Trichrome stain | LOINC | TRUE |  | 0.888 | 0 |
| 3023539 | Ketones [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.884 | 123,481,110 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.881 | 2,280,550 |
| 3018042 | Microscopic observation [Identifier] in Specimen by Wright Giemsa stain | LOINC | TRUE |  | 0.879 | 0 |
| 3024226 | Microscopic observation [Identifier] in Specimen by Other stain | LOINC | TRUE |  | 0.878 | 2,881,070 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.877 | 0 |
| 46235748 | Erythrocytes.hypochromic/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.875 | 114,510 |
| 3018559 | Microscopic observation [Identifier] in Buccal smear by Cyto stain | LOINC | TRUE |  | 0.872 | 0 |
| 3035004 | Microscopic observation [Identifier] in Urine by Cyto stain | LOINC | TRUE |  | 0.872 | 12,620 |
| 3038328 | Microscopic observation [Identifier] in Sputum by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.871 | 0 |
| 40762251 | Ketones [Moles/volume] in Urine by Automated test strip | LOINC | TRUE | mmol/L | 0.870 | 3,800 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.869 | 3,361,380 |
| 3035132 | Ketones [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 233,350 |
| 40766103 | Ketones [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.868 | 0 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.867 | 0 |
| 3035526 | Acetoacetate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.861 | 17,930 |
| 3965153 | 2-Ketobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.857 | 0 |
| 3044814 | Acetoacetate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.856 | 0 |
| 44787074 | Acetoacetate [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.855 | 0 |
| 3003428 | Acetone [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.854 | 0 |
| 40766104 | Ketones [Presence] in Urine by Test strip --3 hours post dose glucose | LOINC | TRUE |  | 0.853 | 0 |
| 1092202 | Streptococcus pyogenes [Presence] in Specimen | LOINC | TRUE |  | 0.852 | 0 |
| 3017672 | Microscopic observation [Identifier] in Gastric fluid by Cyto stain | LOINC | TRUE |  | 0.852 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.852 | 1,614,860 |
| 3020710 | Acetone [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.851 | 7,400 |
| 46234794 | Acetone [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.849 | 0 |
| 40766105 | Ketones [Presence] in Urine by Test strip --4 hours post dose glucose | LOINC | TRUE |  | 0.849 | 6,950 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.847 | 16,700 |
| 647477 | Ketones [Measurement] in Urine | LOINC | FALSE |  | 0.847 | 0 |
| 3025056 | Microscopic observation [Identifier] in Gastric fluid by Acid fast stain | LOINC | TRUE |  | 0.843 | 0 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.843 | 19,218,720 |
| 1092084 | Beta hydroxybutyrate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.840 | 0 |
| 37172594 | Ketone molar concentration in blood | SNOMED | TRUE |  | 0.835 | 0 |
| 3006650 | Microscopic observation [Identifier] in Gastric fluid by Dark field examination | LOINC | TRUE |  | 0.834 | 0 |
| 3014536 | Streptococcus agalactiae Ag [Presence] in Throat | LOINC | TRUE |  | 0.828 | 4,300 |
| 3026893 | Collection duration of Specimen | LOINC | TRUE | h | 0.828 | 47,710 |
| 3025954 | Urinalysis specimen collection method | LOINC | TRUE |  | 0.827 | 397,190 |
| 3033173 | Hemoglobin [Presence] in Specimen | LOINC | TRUE |  | 0.826 | 153,620 |
| 40481511 | Asthma control test | SNOMED | TRUE |  | 0.825 | 538,060 |
| 1091594 | Streptococcus.beta-hemolytic [Presence] in Specimen | LOINC | TRUE |  | 0.825 | 0 |
| 3015749 | Type of Urine collection method | LOINC | TRUE |  | 0.824 | 153,390 |
| 43055437 | Beta hydroxybutyrate + Acetoacetate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.822 | 0 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 0.817 | 174,950 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.816 | 44,370 |
| 3038595 | Microscopic observation [Identifier] in Gastric fluid by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.815 | 0 |
| 3015885 | Microscopic observation [Identifier] in Gastric fluid by Acid fast stain.Ziehl-Neelsen | LOINC | TRUE |  | 0.814 | 0 |
| 36660087 | Specimen Collection procedure comment | LOINC | TRUE |  | 0.814 | 0 |
| 1469562 | Drug toxicology panel - Specimen | LOINC | TRUE |  | 0.812 | 0 |
| 40771489 | Streptococcus pyogenes rRNA [Presence] in Throat by Probe | LOINC | TRUE |  | 0.811 | 6,310 |
| 3020068 | Microscopic observation [Identifier] in Duodenal fluid by Trichrome stain | LOINC | TRUE |  | 0.810 | 0 |
| 3011798 | Microscopic observation [Identifier] in Tissue by Mucicarmine stain | LOINC | TRUE |  | 0.810 | 0 |
| 3028410 | Acid hemolysis [Presence] of Blood | LOINC | TRUE |  | 0.809 | 1,230 |
| 3036801 | Microscopic observation [Identifier] in Tissue by Periodic acid-Schiff stain with diatase digestion | LOINC | TRUE |  | 0.809 | 0 |
| 3004309 | Sample hemolyzed [Presence] of Serum or Plasma Qualitative | LOINC | TRUE |  | 0.806 | 6,822,150 |
| 3014204 | Oxygen saturation in Venous cord blood | LOINC | TRUE | % | 0.805 | 104,540 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.802 | 4,280 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.798 | 1,080,290 |
| 1616373 | Oxygen saturation in Central venous blood | LOINC | TRUE | % | 0.798 | 0 |
| 46235795 | Erythrocytes.hyperchromic/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.797 | 0 |
| 3964796 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.793 | 0 |
| 40763543 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.791 | 1,129,550 |
| 40483108 | Venous oxygen saturation | SNOMED | TRUE |  | 0.791 | 0 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.789 | 0 |
| 3018465 | Oxygen saturation in Mixed venous blood | LOINC | TRUE |  | 0.787 | 2,218,670 |
| 46235392 | Hemoglobin [Mass/volume] in Venous blood by Oximetry | LOINC | TRUE | g/L | 0.786 | 97,550 |
| 1176375 | Specimen collection setting type | LOINC | TRUE |  | 0.784 | 87,350 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.781 | 32,190 |
| 46235810 | Reticulocytes.hypochromic/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.771 | 0 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.770 | 2,836,020,740 |
| 44811605 | Childhood Asthma Control Test | SNOMED | TRUE |  | 0.770 | 0 |
| 3004752 | Heavy metals panel - Urine | LOINC | TRUE |  | 0.770 | 0 |
| 40483854 | Asthma control questionnaire | SNOMED | TRUE |  | 0.769 | 0 |
| 4095044 | Venous oxygen saturation measurement | SNOMED | TRUE |  | 0.769 | 857,760 |
| 37393634 | Urine ketone test | SNOMED | TRUE |  | 0.765 | 0 |
| 3034824 | Hypochromia [Presence] in Blood | LOINC | TRUE |  | 0.759 | 3,791,620 |
| 4195512 | Toxicology screening test | SNOMED | TRUE |  | 0.756 | 468,850 |
| 3047289 | Bacteria producing hemolysis [Presence] in Isolate | LOINC | TRUE |  | 0.755 | 0 |
| 3049557 | Second trimester penta maternal screen [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.755 | 7,280 |
| 3032802 | Second trimester triple maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.752 | 9,020 |
| 3028647 | Sucrose hemolysis [Presence] of Blood | LOINC | TRUE |  | 0.750 | 1,150 |
| 44816659 | Microcytes/Erythrocytes in Blood | LOINC | TRUE | % | 0.749 | 0 |
| 3048886 | First and Second trimester integrated maternal screen panel | LOINC | TRUE |  | 0.748 | 0 |
| 40769406 | Specimen type | LOINC | TRUE |  | 0.747 | 2,876,440 |
| 4039373 | Examination of specimen for hemolysis | SNOMED | TRUE |  | 0.747 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.740 | 0 |
| 3050402 | First trimester maternal screen with nuchal translucency panel | LOINC | TRUE |  | 0.740 | 0 |
| 3029752 | Hemosiderin [Presence] in Specimen | LOINC | TRUE |  | 0.738 | 26,560 |
| 3013344 | Toxic substance identified in Urine | LOINC | TRUE |  | 0.737 | 0 |
| 3042242 | Collection method - Specimen | LOINC | TRUE |  | 0.737 | 66,180 |
| 3016750 | Collection duration of Urine | LOINC | TRUE | h | 0.733 | 1,005,460 |
| 40761809 | Adulterants panel - Urine | LOINC | TRUE |  | 0.732 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.731 | 1,136,100 |
| 3008563 | Sucrose hemolysis [Presence] of Red Blood Cells | LOINC | TRUE |  | 0.730 | 0 |
| 3021329 | Hemoglobin F [Presence] in Specimen | LOINC | TRUE |  | 0.726 | 1,220 |
| 3021303 | Hypochromia [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.721 | 2,365,280 |
| 36305093 | Veterinary toxicology panel [Presence] - Specimen | LOINC | TRUE |  | 0.718 | 0 |
| 36304971 | Veterinary toxicology quantitative panel - Unspecified specimen | LOINC | TRUE |  | 0.717 | 0 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.717 | 71,900 |
| 3017294 | Collection duration of Stool | LOINC | TRUE | h | 0.715 | 6,960 |
| 1091911 | Volume of unspecified time Specimen | LOINC | TRUE | mL | 0.704 | 0 |
| 1244074 | Asthma Therapy Assessment Questionnaire Adult | SNOMED | TRUE |  | 0.698 | 0 |
| 3038315 | Erythrocytes.dysmorphic/Erythrocytes in Urine sediment by Light microscopy | LOINC | TRUE | % | 0.695 | 94,110 |
| 3052350 | Collection duration of Dialysis fluid | LOINC | TRUE | h | 0.690 | 0 |
| 1989324 | Specimen collection supervision level | LOINC | TRUE |  | 0.689 | 0 |
| 3029815 | Collection interval from baseline of Unspecified specimen | LOINC | TRUE | min | 0.677 | 1,590 |
| 43055006 | Microscopic method - Urine | LOINC | TRUE |  | 0.675 | 141,290 |
| 1244075 | Asthma Therapy Assessment Questionnaire for children and adolescents | SNOMED | TRUE |  | 0.670 | 0 |
| 3003891 | Specimen preparation [Type] | LOINC | TRUE |  | 0.666 | 92,200 |
| 37159142 | Control of Allergic Rhinitis and Asthma Test | SNOMED | TRUE |  | 0.663 | 0 |
| 3014910 | Collection duration of Gastric fluid | LOINC | TRUE | min | 0.657 | 0 |
| 37394449 | Urine specimen observable | SNOMED | TRUE |  | 0.657 | 0 |
| 21492828 | Urine collection device | LOINC | TRUE |  | 0.656 | 0 |
| 4014026 | Specimen volume measurement for timed urine collection | SNOMED | TRUE |  | 0.651 | 1,795,890 |
| 4139278 | Cytokine assay | SNOMED | TRUE |  | 0.638 | 0 |
| 3019656 | Events counted [#] in Specimen | LOINC | TRUE | 1 | 0.634 | 28,900 |
| 4330074 | Examination of midstream urine specimen | SNOMED | TRUE |  | 0.633 | 78,360 |
| 40761009 | Age of Specimen | LOINC | TRUE | d | 0.633 | 0 |
| 36684442 | Chronic Obstructive Pulmonary Disease Assessment Test scale | SNOMED | TRUE |  | 0.630 | 0 |
| 44812277 | Symptom Assessment Scale - breathing problems score | SNOMED | TRUE |  | 0.604 | 0 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.604 | 0 |
| 4247014 | Lymphokine assay | SNOMED | TRUE |  | 0.594 | 0 |
| 44795853 | Royal College of Physicians asthma assessment | SNOMED | TRUE |  | 0.593 | 0 |
| 3043962 | Cytokines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.592 | 0 |
| 1260044 | Lambda lymphocytes/Lymphocytes in Bone marrow | LOINC | TRUE | % | 0.589 | 0 |
| 3028353 | IgM lymphocytes/Lymphocytes in Leukocytes | LOINC | TRUE | % | 0.583 | 0 |
| 40760851 | Lymphocyte proliferation stimulated by OKT3 in Blood | LOINC | TRUE |  | 0.582 | 0 |
| 36770522 | Bone Marrow Lymphocytes | Cancer Modifier | TRUE |  | 0.578 | 0 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.576 | 11,540 |
| 3027829 | IgG lymphocytes/Lymphocytes in Leukocytes | LOINC | TRUE | % | 0.568 | 0 |
| 3042678 | Cytokines [Presence] in Specimen | LOINC | TRUE |  | 0.567 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1644 | -ctgcnh,tk |  |  | 154 | 86 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen by NAA with probe detection |
| 1645 | -ctnh,tk |  |  | 154 | 86 | 100% | name | 100 |  |  |  | POS 5%, NEG 95% |  |  |  |  | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection |
| 1646 | -gcnh,tk |  |  | 154 | 86 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 1647 | -näythem |  |  | 258 | 86 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hemolysis [Presence] in Specimen |
| 1648 | -näytkäs |  |  | 143 | 29 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1649 | -sytoblok |  |  | 226 | 186 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Cyto stain |
| 1650 | -sytokiir |  |  | 252 | 220 | 100% | name | 100 |  |  | A[19] |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Cyto stain |
| 1651 | astmatesti | u | u | 138 | 63 | 49% | name+unit+values | 0 | [14, 16, 18, 19, 20, 21, 22, 23, 24] |  |  |  |  |  |  |  | Asthma Control Test [Score] |
| 1652 | astmatesti |  |  | 144 | 116 | 51% | name+values | 0.69 | [12, 15, 17, 19, 20, 22, 23, 24, 25] |  |  |  |  |  |  |  | Asthma Control Test [Score] |
| 1653 | astmatesti,tk |  |  | 161 | 124 | 100% | name+values | 0 | [13, 17, 18, 19, 21, 21, 22, 23, 24] |  |  |  |  |  |  |  | Asthma Control Test [Score] |
| 1654 | b-keto/pik |  | mmol/l | 442 | 313 | 72% | name+unit+values | 0.45 | [0, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.3, 0.4] |  |  |  |  |  | Blood |  | Ketones [Moles/volume] in Blood |
| 1655 | b-keto/pik | mmol/l | mmol/l | 173 | 133 | 28% | name+unit+values | 0 | [0, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.3, 0.6] |  |  |  |  |  | Blood |  | Ketones [Moles/volume] in Blood |
| 1656 | b-tnt,tk |  |  | 365 | 286 | 100% | name | 94.52 |  |  |  | BELOW 89% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 1657 | bm-notto |  |  | 364 | 338 | 100% | name | 100 |  |  | N[19] |  |  |  | Bone marrow |  |  |
| 1658 | e-hypokr | % | % | 350 | 81 | 95% | name+unit+values | 0 | [0.6, 1, 1.2, 1.7, 2.2, 2.9, 3.8, 5, 7.6] | AM[0,4] | A[92] |  |  |  | Erythrocyte |  | Erythrocytes.hypochromic/Erythrocytes in Blood |
| 1659 | ex-syto-1 |  |  | 325 | 151 | 100% | name | 100 |  |  |  |  |  |  | Expectorate (sputum) |  | Microscopic observation [Identifier] in Sputum by Cyto stain |
| 1660 | ex-syto-1c |  |  | 435 | 144 | 100% | name | 100 |  |  |  |  |  |  | Expectorate (sputum) |  | Microscopic observation [Identifier] in Sputum by Cyto stain |
| 1661 | ly-sytotuo |  |  | 102 | 74 | 100% | name | 100 |  |  | N[35] |  |  |  | Lymphocyte |  | Cytokine production in Lymphocytes |
| 1662 | n-otto |  |  | 165 | 126 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1663 | n.otto |  |  | 258 | 189 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1664 | notto,tyks |  |  | 417 | 293 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1665 | notto/eris |  |  | 444 | 352 | 100% | name | 100 |  |  | N[133] |  |  |  |  |  |  |
| 1666 | näyt.ot-1 |  |  | 174 | 112 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1667 | näytekulje |  |  | 408 | 287 | 100% | name | 100 |  |  | N[35] |  |  |  |  |  |  |
| 1668 | näytteenlausunto |  |  | 140 | 97 | 100% | name | 100 |  |  | N[18] |  |  |  |  |  |  |
| 1669 | näytteenottojakäsittel |  |  | 101 | 81 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1670 | näytteenottomaksu |  |  | 177 | 140 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1671 | ottotapa | h | h | 452 | 304 | 1% | name+unit+values | 0 | [2, 3, 4, 4, 4, 5, 6, 7, 8] |  |  |  |  |  |  |  | Collection duration [Time] in Specimen |
| 1672 | ottotapa |  |  | 73400 | 24977 | 99% | name | 100 |  |  | N[3574] |  |  |  |  |  | Specimen collection method |
| 1673 | ps-srtep,tk |  |  | 258 | 222 | 100% | name | 100 |  |  |  | NEG 83% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes [Presence] in Throat |
| 1674 | pt-notto-h |  |  | 253 | 188 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 1675 | pt-notto2 |  |  | 352 | 146 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 1676 | pt-näytteenotto,päivystys |  |  | 302 | 218 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 1677 | pt-vai-tk |  |  | 397 | 396 | 100% | name | 100 |  |  | N[7] |  |  |  | Patient |  |  |
| 1678 | s-keto,tk |  |  | 129 | 108 | 100% | name+values | 2.33 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.3, 0.4] |  |  |  |  |  | Serum |  | Ketones [Moles/volume] in Serum or Plasma |
| 1679 | s-tr1tutk |  |  | 213 | 199 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | First trimester maternal screening panel - Serum or Plasma |
| 1680 | ts-gas1-tk |  |  | 202 | 198 | 100% | name | 100 |  |  | N[108] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Gastric tissue by Light microscopy |
| 1681 | ts-gasttk |  |  | 173 | 167 | 100% | name | 100 |  |  | N[82] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Gastric tissue by Light microscopy |
| 1682 | ts-näytker |  |  | 488 | 487 | 100% | name | 100 |  |  | N[184] |  |  |  | Tissue |  |  |
| 1683 | ts-sytobl |  |  | 116 | 101 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Cyto stain |
| 1684 | u-ctgcnh,tk |  |  | 172 | 89 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 1685 | u-ctnho,tk |  |  | 131 | 94 | 100% | name | 100 |  |  |  | POS 5%, NEG 95% |  |  | Urine |  | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection |
| 1686 | u-gcnho,tk |  |  | 131 | 94 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection |
| 1687 | u-intoks |  |  | 158 | 150 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Toxicology panel - Urine |
| 1688 | u-keto,tk |  |  | 165 | 151 | 100% | name+values | 41.21 | [0, 0, 0, 0, 0, 0, 0, 0, 0.1] | AF[,0] AM[,0] |  | NEG 31% |  |  | Urine |  | Ketones [Moles/volume] in Urine |
| 1689 | u-keto-de |  |  | 153 | 150 | 100% | name+values | 0 | [1174, 1244, 1318, 1347, 1383, 1420, 1478, 1521, 1673] |  |  |  |  |  | Urine |  | Ketones in Urine |
| 1690 | u-keto-pi |  |  | 421 | 273 | 100% | name | 86.94 |  |  |  | POS 15%, NEG 83% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 1691 | u-keto-pika |  |  | 247 | 185 | 100% | name | 86.23 |  |  |  | POS 17%, NEG 80% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 1692 | u-näytk10 |  |  | 391 | 129 | 100% | name | 100 |  |  | N[40] |  |  |  | Urine |  |  |
| 1693 | u-näytkäs |  |  | 240 | 121 | 100% | name | 100 |  |  | N[17] |  |  |  | Urine |  |  |
| 1694 | u-ottotap |  |  | 363 | 248 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Specimen collection method in Urine |
| 1695 | vb-het-oks |  |  | 482 | 94 | 100% | name | 100 |  |  | N[8] |  |  |  | Venous blood |  | Oxygen saturation in Venous blood by Oximetry |

