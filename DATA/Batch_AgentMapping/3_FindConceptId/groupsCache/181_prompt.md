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
Here is group 181.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 1175680 | Candida auris [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 0 |
| 3034171 | Yeast [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 2,560,900 |
| 3002951 | Fungus identified in Skin by Culture | LOINC | TRUE |  | 1.000 | 159,350 |
| 3009171 | Fungus identified in Blood by Culture | LOINC | TRUE |  | 1.000 | 8,250 |
| 3000494 | Fungus identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 543,550 |
| 3001355 | Fungus identified in Sputum by Culture | LOINC | TRUE |  | 1.000 | 82,020 |
| 3028433 | Virus identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 57,060 |
| 3051608 | Shigella sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.944 | 0 |
| 42529406 | Shigella sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.937 | 0 |
| 3003930 | Fungus identified in Sputum tracheal aspirate by Culture | LOINC | TRUE |  | 0.929 | 0 |
| 3013607 | Fungus # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.929 | 152,390 |
| 3014765 | Yersinia sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.928 | 11,640 |
| 3027190 | Salmonella enteritidis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.927 | 0 |
| 1470017 | Fungus # 2 identified in Blood by Culture | LOINC | TRUE |  | 0.927 | 0 |
| 42529407 | Salmonella sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.926 | 11,640 |
| 3026389 | Candida sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.922 | 42,010 |
| 3046983 | Nocardia sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.920 | 33,290 |
| 3004716 | Salmonella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.919 | 0 |
| 3014948 | Fungus # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.918 | 151,960 |
| 3020356 | Listeria sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.917 | 0 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3028371 | Actinomyces sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.916 | 13,720 |
| 3027244 | Fungus identified in Specimen by Environmental culture | LOINC | TRUE |  | 0.914 | 7,540 |
| 3034456 | Yeast [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.914 | 14,660 |
| 3046138 | Fungus # 5 identified in Specimen by Culture | LOINC | TRUE |  | 0.914 | 0 |
| 3037692 | Legionella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.914 | 85,800 |
| 1469621 | Fungus # 3 identified in Blood by Culture | LOINC | TRUE |  | 0.913 | 0 |
| 3052845 | Fungus # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.912 | 0 |
| 3011033 | Fungus # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.911 | 151,950 |
| 3029977 | Fungus # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.910 | 0 |
| 3049736 | Fungus # 7 identified in Specimen by Culture | LOINC | TRUE |  | 0.908 | 0 |
| 36305818 | Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.908 | 0 |
| 3020635 | Virus # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.906 | 0 |
| 3033427 | Fungus identified in Specimen | LOINC | TRUE |  | 0.906 | 3,560 |
| 1469485 | Fungus identified in Pus by Culture | LOINC | TRUE |  | 0.904 | 0 |
| 3024212 | Fungus identified in Bronchial specimen by Culture | LOINC | TRUE |  | 0.899 | 14,760 |
| 3019439 | Fungus identified in Tissue by Culture | LOINC | TRUE |  | 0.896 | 8,120 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 3020560 | Listeria sp [Presence] in Milk by Organism specific culture | LOINC | TRUE |  | 0.895 | 0 |
| 1176112 | Fungus identified in Lower respiratory specimen by Culture | LOINC | TRUE |  | 0.894 | 0 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 3038154 | Virus identified in Tissue by Culture | LOINC | TRUE |  | 0.890 | 0 |
| 3015592 | Fungus identified in Body fluid by Culture | LOINC | TRUE |  | 0.890 | 12,980 |
| 3009504 | Listeria sp [Presence] in Cheese by Organism specific culture | LOINC | TRUE |  | 0.888 | 0 |
| 3036675 | Virus # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.888 | 0 |
| 3001098 | Virus identified in Isolate by Culture | LOINC | TRUE |  | 0.887 | 0 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 37021217 | Fungus identified in Upper respiratory specimen by Culture | LOINC | TRUE |  | 0.885 | 1,840 |
| 3000186 | Fungus identified in Aspirate by Culture | LOINC | TRUE |  | 0.884 | 17,260 |
| 36304527 | Legionella sp identified in Water by Organism specific culture | LOINC | TRUE |  | 0.882 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3044537 | Virus identified in Genital specimen by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3021697 | Fungus identified in Bone marrow by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 4252860 | Bone marrow culture | SNOMED | TRUE |  | 0.877 | 0 |
| 36305181 | Actinomyces sp identified in Tissue by Organism specific culture | LOINC | TRUE |  | 0.876 | 0 |
| 36305217 | Fungus identified in Pleural fluid by Culture | LOINC | TRUE |  | 0.876 | 12,100 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3005074 | Virus identified in Blood by Culture | LOINC | TRUE |  | 0.875 | 1,320 |
| 3005433 | Fungus identified in Nail by Culture | LOINC | TRUE |  | 0.874 | 5,760 |
| 3042645 | Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.874 | 547,870 |
| 3030526 | Mycobacterium sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.874 | 162,980 |
| 3035133 | Fungus identified in Wound by Culture | LOINC | TRUE |  | 0.871 | 11,950 |
| 36303914 | Fungus identified in Bronchoalveolar lavage by Culture | LOINC | TRUE |  | 0.870 | 23,380 |
| 3010385 | Legionella sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.868 | 6,800 |
| 1761492 | Campylobacter sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.867 | 0 |
| 3015409 | Nocardia sp identified in Isolate by Organism specific culture | LOINC | TRUE |  | 0.867 | 0 |
| 3038738 | Fungus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.867 | 27,900 |
| 1091932 | Fungus identified in Throat by Culture | LOINC | TRUE |  | 0.867 | 0 |
| 3013807 | Legionella sp identified in Bronchial specimen by Organism specific culture | LOINC | TRUE |  | 0.866 | 0 |
| 3047726 | Legionella sp identified in Urine by Organism specific culture | LOINC | TRUE |  | 0.865 | 0 |
| 1469789 | Legionella sp identified in Aspirate by Organism specific culture | LOINC | TRUE |  | 0.865 | 0 |
| 36304786 | Virus identified in Lower respiratory specimen by Culture | LOINC | TRUE |  | 0.865 | 0 |
| 3028793 | Virus identified in Specimen | LOINC | TRUE |  | 0.864 | 2,360 |
| 1176155 | Actinomyces sp identified in Aspirate by Organism specific culture | LOINC | TRUE |  | 0.862 | 0 |
| 3025468 | Yersinia sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.861 | 9,020 |
| 37020053 | Nocardia sp identified in Aspirate by Organism specific culture | LOINC | TRUE |  | 0.860 | 0 |
| 3019359 | Fungus identified in Hair by Culture | LOINC | TRUE |  | 0.858 | 0 |
| 36304774 | Legionella sp identified in Lower respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.857 | 0 |
| 3000372 | Fungus identified in Isolate by Culture | LOINC | TRUE |  | 0.856 | 10,330 |
| 3020672 | Legionella sp identified in Sputum by Organism specific culture | LOINC | TRUE |  | 0.856 | 0 |
| 3032175 | Virus identified in Specimen by Shell vial culture | LOINC | TRUE |  | 0.855 | 960,700 |
| 3012167 | Candida sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 3032383 | Salmonella enteritidis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 1091758 | Aeromonas sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 3047425 | Legionella sp identified in Pleural fluid by Organism specific culture | LOINC | TRUE |  | 0.849 | 0 |
| 1176258 | Nocardia sp identified in Lower respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.849 | 0 |
| 3014940 | Shigella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.849 | 0 |
| 42529404 | Yersinia enterocolitica [Presence] in Specimen by Culture | LOINC | TRUE |  | 0.847 | 0 |
| 37020877 | Listeria sp identified in Isolate by Organism specific culture | LOINC | TRUE |  | 0.847 | 0 |
| 3003733 | Legionella pneumophila Ag [Presence] in Specimen | LOINC | TRUE |  | 0.846 | 0 |
| 3024522 | Salmonella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.845 | 0 |
| 1259757 | Campylobacter and Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.845 | 0 |
| 3047455 | Cryptococcus neoformans [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.843 | 0 |
| 1616908 | Candida auris DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.843 | 0 |
| 42529410 | Plesiomonas shigelloides [Presence] in Stool by Culture | LOINC | TRUE |  | 0.840 | 0 |
| 1616369 | Campylobacter sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.840 | 0 |
| 1176352 | Trichomonas vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.839 | 0 |
| 3050147 | Salmonella sp+Shigella sp+Escherichia coli enterotoxic identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.839 | 75,460 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.836 | 29,610 |
| 1176383 | Actinomyces sp identified in Lower respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.836 | 0 |
| 1260070 | Yersinia enterocolitica biotype [Presence] in Stool | LOINC | TRUE |  | 0.835 | 0 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.835 | 60,350 |
| 37020248 | Candida auris DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.835 | 6,150 |
| 645405 | Fungus identified in Wound deep by Culture | LOINC | FALSE |  | 0.834 | 0 |
| 3030343 | Yersinia pestis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.833 | 0 |
| 3029742 | Clostridium botulinum [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.832 | 0 |
| 647359 | Yeast [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.832 | 0 |
| 36304350 | Candida auris ITS2 gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.832 | 0 |
| 3015969 | Actinobacillus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.831 | 0 |
| 40758442 | Yeast [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.830 | 7,100 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.830 | 15,520 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.829 | 0 |
| 1175708 | Actinomyces sp identified in Implanted device by Organism specific culture | LOINC | TRUE |  | 0.827 | 0 |
| 3025633 | Candida sp identified in Saliva (oral fluid) by Organism specific culture | LOINC | TRUE |  | 0.826 | 0 |
| 1176136 | Gardnerella vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.826 | 0 |
| 36031871 | Candida auris DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.826 | 5,810 |
| 36031763 | Candida auris DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.825 | 0 |
| 3042263 | Yeast identified in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.823 | 0 |
| 3046492 | Brucella sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.823 | 0 |
| 3012927 | Fungus identified in Stool by Culture | LOINC | TRUE |  | 0.822 | 0 |
| 3043075 | Burkholderia sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.819 | 0 |
| 3006425 | Neisseria gonorrhoeae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.818 | 0 |
| 46236183 | Bacillus cereus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.818 | 0 |
| 3023461 | Yersinia sp identified in Dairy product by Organism specific culture | LOINC | TRUE |  | 0.817 | 0 |
| 648072 | Fungus identified in Wound shallow by Culture | LOINC | FALSE |  | 0.816 | 0 |
| 1761571 | Yeast and Candida sp identification panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.815 | 0 |
| 3006863 | Aeromonas sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.812 | 80,560 |
| 1176346 | Nocardia sp identified in Implanted device by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |
| 3030926 | Yersinia pestis [Presence] in Isolate by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |
| 1617684 | Cryptococcus sp [Presence] in Isolate by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |
| 1260126 | Yersinia enterocolitica O:5 Ab [Presence] in Stool | LOINC | TRUE |  | 0.810 | 0 |
| 3028450 | Bacillus anthracis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.809 | 0 |
| 3050757 | Neorickettsia sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.809 | 0 |
| 3020321 | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.808 | 216,800 |
| 645286 | Nocardia and actinomyces sp [Identifier] in Lower respiratory specimen by Organism specific culture | LOINC | FALSE |  | 0.805 | 0 |
| 37020517 | Yeast identified in Upper respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.803 | 0 |
| 3022562 | Streptococcus pyogenes [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.801 | 96,860 |
| 44816657 | Yeast [Presence] in Specimen by Gram stain | LOINC | TRUE |  | 0.801 | 46,540 |
| 37020541 | Yeast identified in Isolate by Organism specific culture | LOINC | TRUE |  | 0.753 | 0 |
| 3010420 | Mycoplasma sp [Presence] in Exudate by Organism specific culture | LOINC | TRUE |  | 0.740 | 0 |
| 3045749 | Viable cells/cells in Bone marrow | LOINC | TRUE | % | 0.685 | 0 |
| 3030234 | CD64 cells/cells in Bone marrow | LOINC | TRUE | % | 0.683 | 6,310 |
| 21494434 | Karyotype in Bone marrow | LOINC | TRUE |  | 0.680 | 17,050 |
| 3039404 | Other cells/cells in Bone marrow | LOINC | TRUE | % | 0.676 | 4,590 |
| 36768357 | Bone Marrow Cellularity | Cancer Modifier | TRUE |  | 0.675 | 0 |
| 3029629 | CD105 cells/cells in Bone marrow | LOINC | TRUE | % | 0.675 | 0 |
| 2213256 | Tissue culture for neoplastic disorders; bone marrow, blood cells | CPT4 | TRUE |  | 0.672 | 1,322,650 |
| 4094377 | Bone marrow laboratory procedure | SNOMED | TRUE |  | 0.667 | 0 |
| 3029330 | CD61 cells/cells in Bone marrow | LOINC | TRUE | % | 0.659 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7816 | -activi |  |  | 531 | 474 | 100% | name | 100 |  |  | A[61] | NEG 8% | -Actinomyces, viljely |  |  |  | Actinomyces sp [Presence] in Specimen by Organism specific culture |
| 7817 | -caauvi |  |  | 583 | 178 | 100% | name | 100 |  |  | N[257] | NEG 4% | -Candida auris, viljely |  |  |  | Candida auris [Presence] in Specimen by Organism specific culture |
| 7818 | -candida,viljely |  |  | 157 | 149 | 100% | name | 100 |  |  | N[9];A[51] |  |  |  |  |  | Candida sp [Presence] in Specimen by Organism specific culture |
| 7819 | -candidaauris,viljely |  |  | 168 | 40 | 100% | name | 100 |  |  |  | NEG 8% |  |  |  |  | Candida auris [Presence] in Specimen by Organism specific culture |
| 7820 | -candvi |  |  | 10027 | 7455 | 100% | name | 100 |  |  | N[1074];A[1177] | POS <1%, NEG 14% | -Hiiva, viljely |  |  |  | Yeast [Presence] in Specimen by Organism specific culture |
| 7821 | -hiiva,viljely |  |  | 547 | 471 | 100% | name | 100 |  |  | N[43] | NEG 2% |  |  |  |  | Yeast [Presence] in Specimen by Organism specific culture |
| 7822 | -legivi |  |  | 2162 | 1504 | 100% | name | 100 |  |  | N[16] | NEG 7% | -Legionella, viljely |  |  |  | Legionella sp [Presence] in Specimen by Organism specific culture |
| 7823 | -listvi |  |  | 423 | 370 | 100% | name | 100 |  |  | N[85];A[7] | NEG 3% | -Listeria, viljely |  |  |  | Listeria sp [Presence] in Specimen by Organism specific culture |
| 7824 | -nocavi |  |  | 2379 | 1594 | 100% | name | 100 |  |  | N[158];A[9] | NEG 3% | -Nokardia, viljely |  |  |  | Nocardia sp [Presence] in Specimen by Organism specific culture |
| 7825 | -sienvi |  |  | 11565 | 7571 | 100% | name | 100 |  |  | N[1572];A[129] | NEG <1% | -Sieni, viljely |  |  |  | Fungus identified in Specimen by Culture |
| 7826 | -virvi |  |  | 1654 | 1412 | 100% | name | 100 |  |  | N[32];A[9] |  | -Virus, viljely |  |  |  | Virus identified in Specimen by Culture |
| 7827 | b-sienvi |  |  | 479 | 330 | 100% | name | 100 |  |  | N[29] | NEG 37% | B -Sieni, viljely |  | Blood |  | Fungus identified in Blood by Culture |
| 7828 | bm-soluvi |  |  | 105 | 96 | 100% | name | 100 |  |  | A[6] |  | Bm-Soluviljely |  | Bone marrow |  | Cell culture in Bone marrow |
| 7829 | candidaauris,viljely |  |  | 174 | 39 | 100% | name | 100 |  |  |  | NEG 22% |  |  |  |  | Candida auris [Presence] in Specimen by Organism specific culture |
| 7830 | candvi |  |  | 507 | 433 | 100% | name | 100 |  |  | A[30] |  |  | -Hiiva, viljely |  |  | Yeast [Presence] in Specimen by Organism specific culture |
| 7831 | ex-sienvi |  |  | 1427 | 632 | 100% | name | 100 |  |  | A[27] |  |  | Sieni, viljely; -Sieni, viljely | Expectorate (sputum) |  | Fungus identified in Sputum by Culture |
| 7832 | f-salmonella,viljely |  |  | 588 | 440 | 100% | name | 100 |  |  | N[397] | NEG 19% |  |  | Feces |  | Salmonella sp [Presence] in Stool by Organism specific culture |
| 7833 | f-salmvi |  |  | 33830 | 24009 | 100% | name | 99.95 |  | AF[0,0] AM[0,0] | N[3852];A[357] | NEG 11% | F -Salmonella, viljely |  | Feces |  | Salmonella sp [Presence] in Stool by Organism specific culture |
| 7834 | f-shigella,viljely |  |  | 309 | 295 | 100% | name | 100 |  |  | N[300] | NEG 7% |  |  | Feces |  | Shigella sp [Presence] in Stool by Organism specific culture |
| 7835 | f-shigvi |  |  | 14878 | 12667 | 100% | name | 100 |  |  | N[465];A[17] | NEG 5% | F -Shigella, viljely |  | Feces |  | Shigella sp [Presence] in Stool by Organism specific culture |
| 7836 | f-yersinia,viljely |  |  | 311 | 297 | 100% | name | 100 |  |  | N[295] | NEG 7% |  |  | Feces |  | Yersinia sp [Presence] in Stool by Organism specific culture |
| 7837 | f-yersvi |  |  | 14747 | 12636 | 100% | name | 100 |  |  | N[464];A[110] | NEG 5% | F -Yersinia, viljely |  | Feces |  | Yersinia sp [Presence] in Stool by Organism specific culture |
| 7838 | fl-candvi |  |  | 787 | 633 | 100% | name | 100 |  |  | A[232] |  |  | -Hiiva, viljely | Vaginal discharge |  | Yeast [Presence] in Vaginal fluid by Organism specific culture |
| 7839 | fl-hiiva,viljely |  |  | 534 | 365 | 100% | name | 100 |  |  | A[119] | NEG 6% |  |  | Vaginal discharge |  | Yeast [Presence] in Vaginal fluid by Organism specific culture |
| 7840 | fl-hiivaviljely |  |  | 155 | 128 | 100% | name | 100 |  |  | N[8];A[11] | NEG 28% |  |  | Vaginal discharge |  | Yeast [Presence] in Vaginal fluid by Organism specific culture |
| 7841 | hiiva,viljely,limakalvo |  |  | 179 | 146 | 100% | name | 100 |  |  | A[55] |  |  |  |  |  | Yeast [Presence] in Mucous membrane by Organism specific culture |
| 7842 | pu-sieni,viljely |  |  | 313 | 261 | 100% | name | 100 |  |  | A[49] | NEG 2% |  |  | Pus |  | Fungus identified in Abscess by Culture |
| 7843 | pu-sienvi |  |  | 21673 | 11801 | 100% | name | 100 |  |  | N[2715];A[2171] | NEG 10% | Pu-Sieni, viljely |  | Pus |  | Fungus identified in Abscess by Culture |
| 7844 | sieni,viljely |  |  | 414 | 357 | 100% | name | 100 |  |  | N[180];A[31] |  |  |  |  |  | Fungus identified in Specimen by Culture |
| 7845 | sienvi |  |  | 5591 | 4454 | 100% | name | 100 |  |  | A[391] |  |  | Sieni, viljely; -Sieni, viljely |  |  | Fungus identified in Specimen by Culture |
| 7846 | sk-sieni,viljely |  |  | 1734 | 1481 | 100% | name | 100 |  |  | N[13];A[377] | NEG 2% |  |  | Skin |  | Fungus identified in Skin by Culture |
| 7847 | sk-sienvi |  |  | 49674 | 37814 | 100% | name | 100 |  |  | N[6760];A[9729] | POS <1%, NEG 8% | Sk-Sieni, viljely |  | Skin |  | Fungus identified in Skin by Culture |
| 7848 | u-jatkoviljely |  |  | 2048 | 1686 | 100% | name | 100 |  |  | A[826] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |

