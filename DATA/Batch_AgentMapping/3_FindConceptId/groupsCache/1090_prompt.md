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
Here is group 1090.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006093 | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,446,550 |
| 3024950 | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 1.000 | 730,630 |
| 3011371 | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 565,760 |
| 3003510 | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,186,050 |
| 1988730 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 21493351 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.975 | 14,420 |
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
| 42868635 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3034878 | Chlamydia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 14,480 |
| 37021472 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 3004275 | Chlamydia trachomatis DNA [Presence] in Conjunctival specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3045281 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.937 | 48,860 |
| 40763311 | Neisseria gonorrhoeae rRNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.936 | 418,720 |
| 40766734 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 354,370 |
| 3020200 | Chlamydia trachomatis DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.931 | 206,130 |
| 40760299 | Neisseria gonorrhoeae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3049703 | Chlamydia trachomatis DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 2,700 |
| 3042515 | Neisseria meningitidis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.928 | 6,820 |
| 3031356 | Chlamydia trachomatis rRNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.927 | 304,060 |
| 3036736 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 32,420 |
| 3033270 | Neisseria gonorrhoeae DNA [Presence] in Specimen from Donor by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 3036119 | Neisseria gonorrhoeae DNA [Presence] in Conjunctival specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 36032175 | Neisseria gonorrhoeae DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.924 | 165,820 |
| 3042761 | Neisseria gonorrhoeae DNA [Presence] in Specimen by Probe with signal amplification | LOINC | TRUE |  | 0.923 | 44,690 |
| 3045028 | Neisseria gonorrhoeae rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 3,986,310 |
| 3030388 | Neisseria meningitidis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 4,010 |
| 3965719 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 42868636 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 3033989 | Chlamydia sp DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3043533 | Chlamydia trachomatis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.905 | 148,510 |
| 1469653 | Neisseria gonorrhoeae DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 1002168 | Neisseria meningitidis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.903 | 0 |
| 43055688 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen | LOINC | TRUE |  | 0.902 | 109,370 |
| 3046574 | Neisseria gonorrhoeae DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.902 | 166,990 |
| 1470026 | Neisseria meningitidis DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 1091777 | Neisseria gonorrhoeae DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 42868637 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 1988899 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 42868638 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 37020949 | Neisseria meningitidis DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 3016574 | Neisseria gonorrhoeae Ag [Presence] in Urethra | LOINC | TRUE |  | 0.887 | 0 |
| 36203226 | Neisseria meningitidis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.885 | 18,730 |
| 44817210 | Neisseria meningitidis serogroup C DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 1175837 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 1761792 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Throat by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 3024885 | Neisseria gonorrhoeae Ag [Presence] in Specimen | LOINC | TRUE |  | 0.856 | 1,590 |
| 3025529 | Neisseria gonorrhoeae Ag [Presence] in Genital specimen | LOINC | TRUE |  | 0.847 | 0 |
| 3016732 | Neisseria meningitidis Ab [Presence] in Serum | LOINC | TRUE |  | 0.840 | 0 |
| 3044087 | Neisseria meningitidis serogroup B Ag [Presence] in Serum | LOINC | TRUE |  | 0.828 | 0 |
| 3025462 | Neisseria meningitidis Ag [Presence] in Specimen | LOINC | TRUE |  | 0.828 | 0 |
| 3017555 | Neisseria meningitidis Ag [Presence] in Urine | LOINC | TRUE |  | 0.823 | 0 |
| 3026422 | Neisseria meningitidis Ag [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.822 | 0 |
| 3027809 | Neisseria gonorrhoeae [Presence] in Urethra by Organism specific culture | LOINC | TRUE |  | 0.818 | 2,200 |
| 3037665 | Neisseria meningitidis serogroup B Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.818 | 0 |
| 3046036 | Neisseria gonorrhoeae Ab [Presence] in Serum | LOINC | TRUE |  | 0.817 | 0 |
| 3026245 | Neisseria meningitidis serogroup B Ag [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.807 | 0 |
| 1091846 | Neisseria gonorrhoeae rRNA [Presence] in Specimen | LOINC | TRUE |  | 0.805 | 0 |
| 3018142 | Neisseria gonorrhoeae Ag [Presence] in Genital specimen by Immunoassay | LOINC | TRUE |  | 0.799 | 0 |
| 3017816 | Listeria sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.794 | 0 |
| 36305353 | Listeria monocytogenes DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.785 | 0 |
| 36204425 | Listeria monocytogenes DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.779 | 9,240 |
| 37020933 | Listeria monocytogenes DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.777 | 2,190 |
| 37021583 | Listeria sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.743 | 0 |
| 3004664 | Listeria sp Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.742 | 0 |
| 3007165 | Listeria monocytogenes Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.720 | 0 |
| 36305783 | Listeria sp tuf gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.715 | 0 |
| 648413 | Listeria monocytogenes Ab [Measurement] in Serum | LOINC | FALSE |  | 0.705 | 0 |
| 645566 | Listeria sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.700 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4012 | -chlamydiatrachomatis,nukleiinihaponosoittaminen |  |  | 240 | 161 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection |
| 4013 | -chlamydiatrachomatis,nukleiinihaponosoittaminen(kval) |  |  | 159 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection |
| 4014 | -chlamydiatrachomatisjaneisseriagonorrhoeae,nukleiinihappo(kval),klamydia |  |  | 195 | 132 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen by NAA with probe detection |
| 4015 | -itseotettuc.trachomatisjan.gonorrhoeae,nukleiinihappo |  |  | 142 | 100 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen by NAA with probe detection |
| 4016 | -neisseriagomorrhoeae,nukleiinihappo(kval) |  |  | 159 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4017 | -neisseriagonorrhoea,nukleiinihaponosoittaminen |  |  | 231 | 161 | 100% | name | 100 |  |  |  |  |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4018 | b-listeriamonocytogenes |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Listeria monocytogenes [Presence] in Blood |
| 4019 | b-neisseriameningitidis |  |  | 370 | 311 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Neisseria meningitidis [Presence] in Blood |
| 4020 | c.trachomatisjan.gonnorreae,nukeliinihappomuistanäytteistä |  |  | 288 | 174 | 100% | name | 100 |  |  | N[176] |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen by NAA with probe detection |
| 4021 | c.trachomatisjan.gonorrhoeae,nukleiinihappovirtsasta |  |  | 184 | 156 | 100% | name | 100 |  |  | N[114] |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 4022 | chl.trachom.jan.gonorrhoeae,nukleiinihappo( |  |  | 236 | 167 | 100% | name | 100 |  |  | N[62] |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen by NAA with probe detection |
| 4023 | chl.trachom.jan.gonorrhoeae,nukleiinihappo(kval) |  |  | 242 | 202 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen by NAA with probe detection |
| 4024 | chl.trachomatisjan.gonorrhoenukleiinihappo(kval |  |  | 166 | 126 | 100% | name | 100 |  |  | N[36] |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen by NAA with probe detection |
| 4025 | chlamydiatrachomatis+neisseriagonorrhoeae,nukl.happo(kval),virtsasta |  |  | 111 | 70 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 4026 | chlamydiatrachomatis,nukeliinihappo(kval) |  |  | 288 | 174 | 100% | name | 100 |  |  | N[176] |  |  |  |  |  | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection |
| 4027 | chlamydiatrachomatis,nukleiinihaponos.,osatutk.1738 |  |  | 193 | 157 | 100% | name | 100 |  |  |  | NEG 64% |  |  |  |  | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection |
| 4028 | chlamydiatrachomatis,nukleiinihaponos.,virtsasta,osatutk.4816 |  |  | 177 | 119 | 100% | name | 100 |  |  |  | NEG 68% |  |  |  |  | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection |
| 4029 | chlamydiatrachomatis,nukleiinihaponosoittaminen |  |  | 172 | 147 | 100% | name | 100 |  |  | N[50] |  |  |  |  |  | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection |
| 4030 | chlamydiatrachomatis,nukleiinihappovirtsasta |  |  | 348 | 260 | 100% | name | 100 |  |  | A[10] | NEG 97% |  |  |  |  | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection |
| 4031 | chlamydiatrachomatisjan.gonorrhoeae,nukleiinihaponos.,virtsasta |  |  | 177 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 4032 | chlamydiatrachomatisjaneisseriagonorrhoeae,nukl.happo(kval)limakalvolta |  |  | 189 | 151 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Mucous membrane by NAA with probe detection |
| 4033 | chlamydiatrachomatisjaneisseriagonorrhoeae,nukleiinihappo(kval),virtsasta |  |  | 118 | 102 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 4034 | chlamydiatrachomatisjaneisseriagonorrhoeaenukleiinihappo(kval) |  |  | 105 | 69 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen by NAA with probe detection |
| 4035 | li-neisseriameningitidisnukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Cerebrospinal fluid |  | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4036 | li-nemenho |  |  | 238 | 224 | 100% | name | 100 |  |  |  | NEG 95% | Li-Neisseria meningitidis, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4037 | neisseriagononorrhoeae,nukleiinihappo(kval) |  |  | 288 | 174 | 100% | name | 100 |  |  | N[176] |  |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4038 | neisseriagonorr.nho |  |  | 474 | 416 | 100% | name | 100 |  |  |  |  |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4039 | neisseriagonorrhoea,nukleiinihaponos.,osatutk.1738 |  |  | 193 | 157 | 100% | name | 100 |  |  |  | NEG 65% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4040 | neisseriagonorrhoea,nukleiinihaponos.,virtsasta,osatutk.4816 |  |  | 177 | 119 | 100% | name | 100 |  |  |  | NEG 69% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection |
| 4041 | neisseriagonorrhoeae,nukleiinihaponosoittaminen |  |  | 138 | 116 | 100% | name | 100 |  |  | N[26] | NEG 100% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4042 | neisseriagonorrhoeaevirtsasta |  |  | 370 | 278 | 100% | name | 100 |  |  | N[17] |  |  |  |  |  | Neisseria gonorrhoeae [Presence] in Urine |
| 4043 | neisseriameningitidis,nukleiinihappo(kval),likvori |  |  | 210 | 193 | 100% | name | 100 |  |  | N[12] | NEG 58% |  |  |  |  | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4044 | u-chl.trach.janeisser.gonorrh.nukl.happo(kval) |  |  | 189 | 108 | 100% | name | 100 |  |  | N[24] |  |  |  | Urine |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 4045 | u-chlamydiatrachomatis+neisseriagonorrhoeae,nu |  |  | 350 | 261 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 4046 | u-chlamydiatrachomatis,nukleiinihaponosoittaminen(kval) |  |  | 297 | 280 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection |
| 4047 | u-chlamydiatrachomatis,nukleiinihaponosoitus |  |  | 190 | 152 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection |
| 4048 | u-chlamydiatrachomatis,nukleiinihaponosoitus(ensivirtsa) |  |  | 111 | 70 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection |
| 4049 | u-chlamydiatrachomatis,nukleiinihappo(kval)(klamydia) |  |  | 144 | 83 | 100% | name | 100 |  |  | A[9] | POS 6%, NEG 87% |  |  | Urine |  | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection |
| 4050 | u-chlamydiatrachomatisjaneisseriagonorrhoeaennukleiinihappo(kval),virtsa |  |  | 189 | 151 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 4051 | u-chlamydiatrachomatisjaneisseriagonorrhoeanukleiinihappo |  |  | 137 | 108 | 100% | name | 100 |  |  | N[83] |  |  |  | Urine |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 4052 | u-neisseriagonorrhoeae,nukeliinihappo(kval) |  |  | 119 | 91 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection |
| 4053 | u-neisseriagonorrhoeae,nukl.os.(kval) |  |  | 168 | 103 | 100% | name | 100 |  |  | N[20] | NEG 93% |  |  | Urine |  | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection |
| 4054 | u-neisseriagonorrhoeae,nukleiinihaponosoitus |  |  | 190 | 152 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection |

