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
Here is group 20.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 36304745 | Adenovirus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,220 |
| 37020445 | Astrovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,360 |
| 1988899 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3037875 | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 49,960 |
| 3012477 | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 171,820 |
| 3964675 | Candida albicans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 36305771 | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,220 |
| 1616599 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 37020300 | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3965492 | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3964938 | Trichophyton interdigitale DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3965727 | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 37020937 | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1988720 | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 40764127 | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,140 |
| 40765161 | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 59,790 |
| 3044938 | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 704,380 |
| 3038288 | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 706,020 |
| 3965193 | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3964758 | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 40764126 | Parainfluenza virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3009595 | Pneumocystis jirovecii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 53,860 |
| 3966760 | Trichophyton verrucosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3964786 | Trichophyton violaceum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1617136 | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3024270 | Haemophilus influenzae A DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.988 | 1,110 |
| 648164 | Haemophilus influenzae E DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.982 | 0 |
| 21492659 | Gastrointestinal pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.982 | 72,560 |
| 649183 | Haemophilus influenzae F DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 645732 | Haemophilus influenzae D DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 646127 | Influenza virus B RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 1175392 | Giardia sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.978 | 0 |
| 21493473 | Cryptosporidium sp DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.977 | 69,620 |
| 1469897 | Bordetella parapertussis DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.977 | 0 |
| 21493474 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.976 | 69,620 |
| 37021229 | Gastrointestinal viral pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.976 | 0 |
| 1175462 | Candida sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 2,710 |
| 37019810 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 36031325 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 1988089 | Influenza virus A N1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 0 |
| 1469600 | Bordetella pertussis DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 0 |
| 21493349 | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.974 | 14,420 |
| 40765199 | Influenza virus A+B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 54,600 |
| 1091113 | Influenza virus B RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 21493475 | Entamoeba histolytica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.971 | 69,620 |
| 21493476 | Giardia lamblia DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.971 | 69,620 |
| 3024794 | Haemophilus influenzae B DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.970 | 13,600 |
| 21493353 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.970 | 14,420 |
| 647158 | Influenza virus A RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.970 | 0 |
| 1616645 | Escherichia coli enteroaggregative DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.969 | 0 |
| 3041642 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 714,800 |
| 3012158 | Parainfluenza virus 2 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 329,480 |
| 3025634 | Parainfluenza virus 1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 329,480 |
| 647875 | Respiratory pathogens DNA and RNA panel - Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.967 | 0 |
| 37019628 | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 1616308 | Escherichia coli enteropathogenic DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 46236265 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.965 | 0 |
| 40763620 | Respiratory pathogens DNA and RNA 12b panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 3,990 |
| 1469884 | Haemophilus influenzae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 3030120 | Influenza virus A H1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 96,550 |
| 37021252 | Influenza virus B RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 10,706,190 |
| 3038546 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 714,730 |
| 3029826 | Respiratory pathogens DNA and RNA 12a panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 40,080 |
| 3006262 | Parainfluenza virus 3 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 329,480 |
| 36203322 | Influenza virus B RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 181,810 |
| 37019602 | Bordetella parapertussis DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 1,450 |
| 40761091 | Influenza virus A H2 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 648705 | Haemophilus influenzae C DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.956 | 0 |
| 3038297 | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 328,080 |
| 37021247 | Adenovirus 40+41 DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.955 | 10,430 |
| 37021212 | Respiratory pathogens DNA and RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 1259863 | Entamoeba hartmanni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 1092106 | Parainfluenza virus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 37021179 | Bordetella parapertussis DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 1091344 | Haemophilus parainfluenzae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 37019554 | Parainfluenza virus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 1617314 | Vibrio vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 36304620 | Parainfluenza virus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 37020862 | Bordetella pertussis DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 1,440 |
| 1091443 | Influenza virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 40766162 | Bordetella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 6,000 |
| 36203321 | Influenza virus A RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 191,140 |
| 40763598 | Giardia lamblia DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 87,490 |
| 3034972 | Bordetella parapertussis DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.951 | 996,720 |
| 37020160 | Bordetella pertussis DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 0 |
| 36305655 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 19,790 |
| 42868428 | Astrovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 87,490 |
| 3036107 | Influenza virus A H5 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 42868635 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3040359 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 720,260 |
| 3047713 | Influenza virus A cDNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 102,220 |
| 37020278 | Cryptosporidium parvum+hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 40765160 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 720,310 |
| 36660466 | Haemophilus influenzae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 646724 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.948 | 0 |
| 3030134 | Influenza virus B RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.947 | 392,430 |
| 1617673 | Vibrio cholerae DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 647485 | Pneumocystis jirovecii DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | FALSE |  | 0.946 | 0 |
| 37021472 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 1091764 | Bordetella parapertussis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 40770419 | Parainfluenza virus 4a RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 645848 | Vibrio sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.945 | 0 |
| 36304562 | Pneumocystis jirovecii DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 36304919 | Influenza virus B RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 36659767 | Bordetella pertussis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3965992 | Candida parapsilosis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 1259851 | Entamoeba coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 645449 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.944 | 0 |
| 42868429 | Trichophyton rubrum DNA [Presence] in Nail by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3036500 | Entamoeba histolytica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 57,840 |
| 40770420 | Parainfluenza virus 4b RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 37021002 | Bordetella parapertussis DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 40763599 | Cryptosporidium sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 87,490 |
| 3047117 | Bordetella pertussis DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.942 | 691,100 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.942 | 0 |
| 36204249 | Human bocavirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 3029077 | Cyclospora cayetanensis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 78,300 |
| 36032393 | Pneumocystis jirovecii DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 3966151 | Candida krusei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 37020168 | Bordetella pertussis DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 37021202 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 1469496 | Human bocavirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 1091221 | Influenza virus B RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 3965007 | Candida tropicalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1259587 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1092055 | Human bocavirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 46235759 | Influenza virus B RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.936 | 205,840 |
| 21493564 | Giardia lamblia 18S rRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.936 | 28,780 |
| 3031357 | Vibrio parahaemolyticus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1176131 | Pneumocystis jirovecii DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 40764132 | Vibrio cholerae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 78,290 |
| 40766734 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 354,370 |
| 36660039 | Respiratory pathogens DNA and RNA panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 1617228 | Escherichia coli enterotoxigenic DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 3965660 | Candida lusitaniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3964667 | Candida glabrata DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36303776 | Human bocavirus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3964610 | Candida guilliermondii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36304464 | Human coronavirus OC43 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 343,340 |
| 21491816 | Respiratory pathogens DNA and RNA panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.933 | 1,550 |
| 3965970 | Human coronavirus 229E RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 1617384 | Influenza virus types A and B and subtypes RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 3029123 | Cryptosporidium parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 1,890 |
| 3048762 | Shigella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 87,540 |
| 3029521 | Vibrio sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 78,350 |
| 1988703 | Candida albicans DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.931 | 0 |
| 21493477 | Adenovirus 40+41 DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.930 | 69,620 |
| 645895 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.930 | 0 |
| 3965975 | Dermatophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 36304601 | Human coronavirus 229E RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 21,030 |
| 1092421 | Human coronavirus OC43 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 21493563 | Entamoeba histolytica 18S rRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.929 | 28,780 |
| 42868511 | Candida albicans DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.929 | 17,510 |
| 21493468 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.929 | 69,620 |
| 646769 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.929 | 0 |
| 3965321 | Trichophyton mentagrophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 3966223 | Trichophyton eriotrephon DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 3965981 | Microsporum ferrugineum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 21493469 | Vibrio cholerae DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.924 | 69,620 |
| 46235394 | Respiratory pathogens RNA 8 panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 1091130 | Pneumocystis murina DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 36305676 | Human coronavirus HKU1 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 308,090 |
| 3966673 | Human coronavirus OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 37021149 | Gastrointestinal parasitic pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 1989596 | Streptococcus pyogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 36304330 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 2,720 |
| 37021437 | Respiratory pathogens DNA and RNA panel - Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 1091709 | Human coronavirus NL63 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 3966743 | Escherichia coli enteroinvasive DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 21493361 | Gastrointestinal pathogens DNA and RNA panel - Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.920 | 2,480 |
| 3023352 | Astrovirus RNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 37020039 | Entamoeba histolytica DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 3964787 | Human coronavirus HKU1 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.919 | 0 |
| 36659876 | Respiratory viral pathogens DNA and RNA panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.919 | 0 |
| 3966334 | Trichophyton quinckeanum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 36304548 | Human coronavirus NL63 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 316,240 |
| 3041623 | Adenovirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 722,170 |
| 3965357 | Trichophyton bullosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 1617150 | Escherichia coli O157 DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 36660491 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 1469822 | Escherichia coli shiga-like toxin DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 3965719 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 42868636 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 3965977 | Trichophyton equinum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 1092191 | Enteric pathogen panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 3038874 | Streptococcus pneumoniae DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.914 | 17,690 |
| 1091933 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 3965812 | Trichophyton benhamiae (yellow) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 706162 | Respiratory viral pathogens DNA and RNA panel - Respiratory system specimen Qualitative by NAA with probe detection | LOINC | TRUE |  | 0.913 | 15,350 |
| 36305591 | Cryptosporidium sp DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 21492842 | Escherichia coli enteropathogenic eae gene [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.913 | 72,300 |
| 36305656 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.912 | 0 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.912 | 13,580 |
| 36304961 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.912 | 2,720 |
| 37020181 | Influenza virus types A and B panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 1091185 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 36660364 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.911 | 3,100 |
| 21493555 | Adenovirus 40+41 fiber protein gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 1091854 | Cyclospora cayetanensis DNA [Presence] in Stool | LOINC | TRUE |  | 0.910 | 0 |
| 36203756 | Adenovirus DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 37021321 | Human bocavirus 1+2+3 DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 1988894 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.909 | 0 |
| 36303825 | Escherichia coli eaeA gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.909 | 0 |
| 3965395 | Human coronavirus NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 36305349 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 2,720 |
| 36660329 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 21493148 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.906 | 110,260 |
| 1091342 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.906 | 0 |
| 3025023 | Rhinovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.906 | 139,720 |
| 37020776 | Human coronavirus 229E+NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.906 | 0 |
| 1091403 | Cryptosporidium sp DNA [Presence] in Stool | LOINC | TRUE |  | 0.904 | 0 |
| 1469633 | Shigella species+EIEC DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 1091086 | Streptococcus pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 1091866 | Human coronavirus NL63 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 3032699 | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 3,640 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 0 |
| 1091444 | Human coronavirus 229E RNA [Presence] in Specimen | LOINC | TRUE |  | 0.902 | 0 |
| 43055688 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen | LOINC | TRUE |  | 0.902 | 109,370 |
| 42868767 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.901 | 80,210 |
| 3045281 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.901 | 48,860 |
| 46235749 | Adenovirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.901 | 33,360 |
| 36659667 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.901 | 0 |
| 3034322 | Cryptosporidium hominis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 36303607 | Human coronavirus 229E RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 645310 | Adenovirus DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.900 | 0 |
| 21493478 | Astrovirus subtypes 1-8 RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.900 | 69,620 |
| 36203754 | Adenovirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 1091209 | Haemophilus influenzae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 21493147 | Human coronavirus 229E RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.898 | 388,100 |
| 3034012 | Cyclospora papionis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 1617553 | Streptococcus pneumoniae DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 3039777 | Haemophilus influenzae B DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 3016881 | Enterovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.897 | 28,480 |
| 40764159 | Escherichia coli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.897 | 231,800 |
| 1988730 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 1092029 | Giardia lamblia DNA [Presence] in Stool | LOINC | TRUE |  | 0.897 | 0 |
| 3036736 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 32,420 |
| 21494892 | Influenza virus types A and B and subtypes RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 36304729 | Human coronavirus OC43 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 42868637 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 3035296 | Cyclospora colobi DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 21492843 | Escherichia coli enteroaggregative pAA plasmid aggR+aatA genes [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.894 | 69,620 |
| 1092159 | Adenovirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 37020998 | Streptococcus pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 42868638 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 1616586 | Haemophilus influenzae DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 3034348 | Cyclospora carcopitheci DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 37019786 | Giardia sp DNA [Presence] in Duodenal fluid by NAA with probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 40763579 | Parechovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 36305615 | Human coronavirus NL63 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3040684 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.890 | 721,700 |
| 3041258 | Parechovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3048504 | Influenza virus A and B RNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.890 | 33,810 |
| 36304096 | Influenza virus types A and B panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.889 | 0 |
| 1092180 | Entamoeba histolytica DNA [Presence] in Stool | LOINC | TRUE |  | 0.889 | 0 |
| 21493331 | Human coronavirus NL63 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.888 | 110,260 |
| 36305386 | Human coronavirus HKU1 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 21493330 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.888 | 110,260 |
| 3966496 | Trichophyton concentricum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 3966163 | Shigella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 37019802 | Human coronavirus HKU1+OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 1616730 | Entamoeba moshkovskii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 37020058 | Rotavirus A RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 1469787 | Haemophilus influenzae DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.885 | 0 |
| 1091501 | Haemophilus influenzae DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 647461 | Rotavirus RNA [Presence] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.883 | 0 |
| 42868763 | Blastocystis hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 36305477 | Microsporidia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 1091245 | Enteric bacteria panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 1002451 | Enterovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 3008909 | Norovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.879 | 87,530 |
| 1175348 | Hepatitis A virus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 36303484 | Enterovirus G RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 21492668 | Gastrointestinal pathogens identified in Stool by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 1092075 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 42869862 | Sapovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.874 | 87,490 |
| 649026 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.873 | 0 |
| 40759867 | Norovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.872 | 4,160 |
| 3009161 | Rotavirus dsRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.872 | 75,520 |
| 1175359 | Enterovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.871 | 0 |
| 1092116 | Bacteria DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.866 | 0 |
| 1091951 | Staphylococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.864 | 0 |
| 3966081 | Proteus vulgaris DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.860 | 0 |
| 1091300 | Yersinia enterocolitica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.855 | 0 |
| 36305767 | Norovirus genogroups I and II RNA panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.852 | 0 |
| 3965391 | Trichophyton erinacei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.852 | 0 |
| 1988643 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.846 | 0 |
| 1092353 | Enteric parasite panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.844 | 0 |
| 3040868 | Escherichia coli O157:H7 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.844 | 87,480 |
| 40764131 | Salmonella enterica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.843 | 48,390 |
| 36303358 | Gastrointestinal pathogens identified in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.842 | 0 |
| 3001391 | Mycobacterium sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.832 | 0 |
| 1988744 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.829 | 0 |
| 21493348 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.813 | 8,850 |
| 21493352 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.810 | 14,420 |
| 36305080 | Acanthamoeba sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.808 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 815 | -bocanho |  |  | 1114 | 832 | 100% | name | 100 |  |  | N[11] | POS <1%, NEG 98% |  |  |  |  | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection |
| 816 | -bopanho |  |  | 1796 | 1336 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 817 | -bopenho. |  |  | 1755 | 1344 | 100% | name | 100 |  |  | N[368] | NEG 98% |  |  |  |  | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection |
| 818 | -boppnho |  |  | 3772 | 2551 | 100% | name | 100 |  |  | N[69] | NEG 66% |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 819 | -calbnho |  |  | 592 | 515 | 100% | name | 100 |  |  | N[91] | POS 4%, NEG 94% |  |  |  |  | Candida albicans DNA [Presence] in Specimen by NAA with probe detection |
| 820 | -ctngnho |  |  | 13455 | 6721 | 100% | name | 100 |  |  | N[129] |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen by NAA with probe detection |
| 821 | -eflonho |  |  | 553 | 480 | 100% | name | 100 |  |  | N[83] | NEG 98% |  |  |  |  | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection |
| 822 | -hinnho |  |  | 3635 | 2441 | 100% | name | 100 |  |  | N[14] | POS 7%, NEG 61% |  |  |  |  | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection |
| 823 | -maudnho |  |  | 583 | 507 | 100% | name | 100 |  |  | N[83] | NEG 98% |  |  |  |  | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection |
| 824 | -mcannho |  |  | 583 | 507 | 100% | name | 100 |  |  | N[83] | NEG 98% |  |  |  |  | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection |
| 825 | -piconh0 |  |  | 1477 | 802 | 100% | name | 100 |  |  | N[6] | POS 13%, NEG 86% |  |  |  |  | Picornavirus RNA [Presence] in Specimen by NAA with probe detection |
| 826 | -pinfnho |  |  | 5039 | 3387 | 100% | name | 100 |  |  | N[17] | POS 2%, NEG 69% |  |  |  |  | Parainfluenza virus RNA [Presence] in Specimen by NAA with probe detection |
| 827 | -pncanho |  |  | 1152 | 828 | 100% | name | 100 |  |  | A[39] | POS 9%, NEG 36% |  |  |  |  | Pneumocystis jirovecii DNA [Presence] in Specimen by NAA with probe detection |
| 828 | -rmiknho |  |  | 1328 | 939 | 100% | name | 100 |  |  | N[12] | POS <1%, NEG 5% |  |  |  |  | Respiratory pathogen DNA and RNA panel - Specimen by NAA with probe detection |
| 829 | -rvirnho |  |  | 8825 | 5718 | 100% | name | 100 |  |  | N[149];A[22] | NEG <1% |  |  |  |  | Respiratory viral panel - Specimen by NAA with probe detection |
| 830 | -tintnho |  |  | 606 | 507 | 100% | name | 100 |  |  | N[105] | POS 4%, NEG 93% |  |  |  |  | Trichophyton interdigitale DNA [Presence] in Specimen by NAA with probe detection |
| 831 | -trrunho |  |  | 501 | 485 | 100% | name | 100 |  |  | N[7] | NEG 62% |  |  |  |  | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection |
| 832 | -trubnho |  |  | 595 | 515 | 100% | name | 100 |  |  | N[91];A[26] | POS 38%, NEG 59% |  |  |  |  | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection |
| 833 | -tvernho |  |  | 583 | 507 | 100% | name | 100 |  |  | N[83] | NEG 98% |  |  |  |  | Trichophyton verrucosum DNA [Presence] in Specimen by NAA with probe detection |
| 834 | -tvionho |  |  | 583 | 507 | 100% | name | 100 |  |  | N[83] | NEG 98% |  |  |  |  | Trichophyton violaceum DNA [Presence] in Specimen by NAA with probe detection |
| 835 | bparanho |  |  | 1752 | 1418 | 100% | name | 100 |  |  | N[6] |  |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 836 | f-adenonho |  |  | 2772 | 1978 | 100% | name | 100 |  |  | N[37];A[7] | POS <1%, NEG 99% |  |  | Feces |  | Adenovirus DNA [Presence] in Stool by NAA with probe detection |
| 837 | f-astronho |  |  | 2770 | 1977 | 100% | name | 100 |  |  | N[37];A[11] | POS <1%, NEG 99% |  |  | Feces |  | Astrovirus RNA [Presence] in Stool by NAA with probe detection |
| 838 | f-crypnho |  |  | 4358 | 3530 | 100% | name | 100 |  |  | N[109];A[39] | POS 3%, NEG 93% |  |  | Feces |  | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection |
| 839 | f-cyclnho |  |  | 561 | 452 | 100% | name | 100 |  |  | N[16] | NEG 98% |  |  | Feces |  | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection |
| 840 | f-eaecnho |  |  | 856 | 738 | 100% | name | 100 |  |  | N[7] | POS 3%, NEG 96% |  |  | Feces |  | Enteroaggregative Escherichia coli DNA [Presence] in Stool by NAA with probe detection |
| 841 | f-ehisnho |  |  | 2519 | 2053 | 100% | name | 100 |  |  | N[61] | NEG 94% |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 842 | f-ehistnho |  |  | 1595 | 1265 | 100% | name | 100 |  |  | N[34] | NEG 99% |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 843 | f-epecnho |  |  | 858 | 738 | 100% | name | 100 |  |  | N[7];A[20] | POS 6%, NEG 92% |  |  | Feces |  | Enteropathogenic Escherichia coli DNA [Presence] in Stool by NAA with probe detection |
| 844 | f-giarnho |  |  | 4304 | 3484 | 100% | name | 100 |  |  | N[112];A[15] | POS <1%, NEG 95% |  |  | Feces |  | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection |
| 845 | f-mikrnho |  |  | 596 | 483 | 100% | name | 100 |  |  |  | NEG 2% |  |  | Feces |  | Gastrointestinal pathogen panel - Stool by NAA with probe detection |
| 846 | f-vibrnho |  |  | 1293 | 1056 | 100% | name | 100 |  |  | N[110] | NEG 97% |  |  | Feces |  | Vibrio sp DNA [Presence] in Stool by NAA with probe detection |
| 847 | f-virnho |  |  | 4753 | 3483 | 100% | name | 100 |  |  | N[49];A[189] | POS 2%, NEG 15% |  |  | Feces |  | Gastrointestinal viral panel - Stool by NAA with probe detection |
| 848 | f-vparnho |  |  | 553 | 444 | 100% | name | 100 |  |  | N[8] | NEG 98% |  |  | Feces |  | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection |
| 849 | hinflnho |  |  | 752 | 648 | 100% | name | 100 |  |  | A[20] | POS 8%, NEG 92% |  |  |  |  | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection |
| 850 | inanho |  |  | 7498 | 5287 | 100% | name | 100 |  |  |  | POS 3%, NEG 64% |  |  |  |  | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection |
| 851 | inbnho |  |  | 7498 | 5287 | 100% | name | 100 |  |  |  | POS <1%, NEG 67% |  |  |  |  | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection |
| 852 | infnho |  |  | 766 | 674 | 100% | name | 100 |  |  | A[24] |  |  |  |  |  | Influenza virus A and B RNA panel - Specimen by NAA with probe detection |
| 853 | kv229enho |  |  | 6137 | 3780 | 100% | name | 100 |  |  | A[33] | POS <1%, NEG 99% |  |  |  |  | Coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection |
| 854 | kvhku1nho |  |  | 537 | 438 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection |
| 855 | kvnl63nho |  |  | 6136 | 3780 | 100% | name | 100 |  |  | A[11] | POS <1%, NEG 99% |  |  |  |  | Coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection |
| 856 | kvoc43nho |  |  | 6138 | 3780 | 100% | name | 100 |  |  | A[29] | POS 2%, NEG 98% |  |  |  |  | Coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection |
| 857 | li-hinfnho |  |  | 685 | 585 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 858 | li-mibnho |  |  | 647 | 469 | 100% | name | 100 |  |  | A[10] |  |  |  | Cerebrospinal fluid |  | Bacteria identified in Cerebral spinal fluid by NAA with probe detection |
| 859 | li-spnenho |  |  | 685 | 585 | 100% | name | 100 |  |  |  | NEG 99% |  |  | Cerebrospinal fluid |  | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 860 | resvirnho |  |  | 3262 | 1634 | 100% | name | 100 |  |  | A[590] |  |  |  |  |  | Respiratory viral panel - Specimen by NAA with probe detection |
| 861 | sh/eiecnho |  |  | 8409 | 5946 | 100% | name | 100 |  |  | N[247] | POS <1%, NEG 99% |  |  |  |  | Shigella sp and Enteroinvasive Escherichia coli DNA [Presence] in Specimen by NAA with probe detection |
| 862 | u-ctngnho |  |  | 27134 | 12270 | 100% | name | 100 |  |  | N[206] |  |  |  | Urine |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 863 | vibrnho |  |  | 7901 | 5585 | 100% | name | 100 |  |  | N[248] | POS <1%, NEG 99% |  |  |  |  | Vibrio sp DNA [Presence] in Specimen by NAA with probe detection |

