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
Here is group 182.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 1.000 | 1,859,200 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 1.000 | 598,290 |
| 40763091 | Bacteria identified in Peritoneal dialysis fluid by Culture | LOINC | TRUE |  | 1.000 | 6,480 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 3013146 | Bacteria identified in Wound by Aerobe culture | LOINC | TRUE |  | 1.000 | 91,620 |
| 3000494 | Fungus identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 543,550 |
| 3002951 | Fungus identified in Skin by Culture | LOINC | TRUE |  | 1.000 | 159,350 |
| 3001355 | Fungus identified in Sputum by Culture | LOINC | TRUE |  | 1.000 | 82,020 |
| 46234833 | Bacteria identified in Abscess by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.961 | 0 |
| 3018368 | Bacteria identified in Wound deep by Aerobe culture | LOINC | TRUE |  | 0.957 | 18,870 |
| 3014137 | Bacteria identified in Wound shallow by Aerobe culture | LOINC | TRUE |  | 0.948 | 26,470 |
| 3011797 | Bacteria identified in Abscess by Aerobe culture | LOINC | TRUE |  | 0.948 | 26,320 |
| 1470002 | Bacteria identified in Abscess by Anaerobe culture | LOINC | TRUE |  | 0.946 | 0 |
| 3009986 | Bacteria identified in Catheter tip by Culture | LOINC | TRUE |  | 0.944 | 219,690 |
| 1175982 | Bacteria identified in Peritoneal dialysis fluid by Aerobe culture | LOINC | TRUE |  | 0.934 | 0 |
| 3003930 | Fungus identified in Sputum tracheal aspirate by Culture | LOINC | TRUE |  | 0.929 | 0 |
| 3013607 | Fungus # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.929 | 152,390 |
| 3026031 | Bacteria identified in Urethra by Aerobe culture | LOINC | TRUE |  | 0.927 | 1,720 |
| 3024447 | Bacteria identified in Specimen by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.927 | 125,120 |
| 1175346 | Bacteria identified in Peritoneal dialysis fluid by Anaerobe culture | LOINC | TRUE |  | 0.925 | 0 |
| 3025037 | Bacteria identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.923 | 154,390 |
| 3014948 | Fungus # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.918 | 151,960 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3027244 | Fungus identified in Specimen by Environmental culture | LOINC | TRUE |  | 0.914 | 7,540 |
| 3046138 | Fungus # 5 identified in Specimen by Culture | LOINC | TRUE |  | 0.914 | 0 |
| 3052845 | Fungus # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.912 | 0 |
| 3011033 | Fungus # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.911 | 151,950 |
| 3027969 | Bacteria identified in Wound by Anaerobe culture | LOINC | TRUE |  | 0.911 | 10,420 |
| 3053009 | Bacteria # 3 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.911 | 0 |
| 3029977 | Fungus # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.910 | 0 |
| 3003714 | Bacteria identified in Wound by Culture | LOINC | TRUE |  | 0.909 | 1,260,350 |
| 3049736 | Fungus # 7 identified in Specimen by Culture | LOINC | TRUE |  | 0.908 | 0 |
| 3048895 | Bacteria # 8 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.908 | 0 |
| 3049818 | Bacteria # 7 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.906 | 0 |
| 3033427 | Fungus identified in Specimen | LOINC | TRUE |  | 0.906 | 3,560 |
| 3016114 | Bacteria identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.901 | 63,050 |
| 3035734 | Bacteria # 2 identified in Wound deep by Aerobe culture | LOINC | TRUE |  | 0.900 | 0 |
| 3024212 | Fungus identified in Bronchial specimen by Culture | LOINC | TRUE |  | 0.899 | 14,760 |
| 3036465 | Bacteria # 4 identified in Wound deep by Aerobe culture | LOINC | TRUE |  | 0.898 | 0 |
| 3015532 | Bacteria identified in Bronchial specimen by Aerobe culture | LOINC | TRUE |  | 0.897 | 7,490 |
| 3019439 | Fungus identified in Tissue by Culture | LOINC | TRUE |  | 0.896 | 8,120 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 0.895 | 12,736,890 |
| 3018069 | Bacteria identified in Genital specimen by Aerobe culture | LOINC | TRUE |  | 0.894 | 957,190 |
| 1176112 | Fungus identified in Lower respiratory specimen by Culture | LOINC | TRUE |  | 0.894 | 0 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 3036247 | Bacteria # 3 identified in Wound deep by Aerobe culture | LOINC | TRUE |  | 0.893 | 0 |
| 3023050 | Bacteria # 5 identified in Wound deep by Aerobe culture | LOINC | TRUE |  | 0.892 | 0 |
| 3008129 | Bacteria # 2 identified in Wound shallow by Aerobe culture | LOINC | TRUE |  | 0.891 | 0 |
| 3005745 | Bacteria identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.891 | 69,300 |
| 3016043 | Bacteria # 4 identified in Wound shallow by Aerobe culture | LOINC | TRUE |  | 0.891 | 0 |
| 3024362 | Bacteria identified in Dialysis fluid by Culture | LOINC | TRUE |  | 0.890 | 0 |
| 3016337 | Bacteria # 5 identified in Wound shallow by Aerobe culture | LOINC | TRUE |  | 0.889 | 0 |
| 3052283 | Bacteria # 7 identified in Wound shallow by Aerobe culture | LOINC | TRUE |  | 0.888 | 0 |
| 37020691 | Bacteria identified in Upper respiratory specimen by Aerobe culture | LOINC | TRUE |  | 0.888 | 0 |
| 3043814 | Bacteria identified in Wound deep by Culture | LOINC | TRUE |  | 0.887 | 3,840 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 37021217 | Fungus identified in Upper respiratory specimen by Culture | LOINC | TRUE |  | 0.885 | 1,840 |
| 3052875 | Bacteria # 8 identified in Wound shallow by Aerobe culture | LOINC | TRUE |  | 0.883 | 0 |
| 3011765 | Bacteria # 6 identified in Wound shallow by Aerobe culture | LOINC | TRUE |  | 0.881 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 1259619 | Campylobacter and Salmonella and Shigella and Yersinia sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.879 | 0 |
| 3014990 | Bacteria identified in Specimen by Sterile body fluid culture | LOINC | TRUE |  | 0.878 | 19,430 |
| 3015506 | Bacteria # 3 identified in Wound shallow by Aerobe culture | LOINC | TRUE |  | 0.878 | 0 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 1092302 | Bacteria identified in Surgical wound by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3019001 | Bacteria identified in Body fluid by Anaerobe culture | LOINC | TRUE |  | 0.877 | 58,330 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 1175363 | Bacteria identified in Semen by Aerobe culture | LOINC | TRUE |  | 0.877 | 0 |
| 36305217 | Fungus identified in Pleural fluid by Culture | LOINC | TRUE |  | 0.876 | 12,100 |
| 1469485 | Fungus identified in Pus by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3005433 | Fungus identified in Nail by Culture | LOINC | TRUE |  | 0.874 | 5,760 |
| 3026870 | Bacteria identified in Penis by Aerobe culture | LOINC | TRUE |  | 0.872 | 0 |
| 3035133 | Fungus identified in Wound by Culture | LOINC | TRUE |  | 0.871 | 11,950 |
| 36303914 | Fungus identified in Bronchoalveolar lavage by Culture | LOINC | TRUE |  | 0.870 | 23,380 |
| 3000943 | Bacteria # 2 identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.870 | 0 |
| 1469525 | Bacteria identified in Pus by Culture | LOINC | TRUE |  | 0.868 | 0 |
| 3016528 | Bacteria # 4 identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.867 | 0 |
| 1091932 | Fungus identified in Throat by Culture | LOINC | TRUE |  | 0.867 | 0 |
| 1176221 | Bacteria identified in Catheter tip by Aerobe culture | LOINC | TRUE |  | 0.866 | 0 |
| 3028269 | Bacteria identified in Vaginal fluid by Aerobe culture | LOINC | TRUE |  | 0.865 | 115,580 |
| 3009171 | Fungus identified in Blood by Culture | LOINC | TRUE |  | 0.863 | 8,250 |
| 1175370 | Bacteria identified in Catheter tip by Anaerobe culture | LOINC | TRUE |  | 0.862 | 0 |
| 3021618 | Bacteria # 5 identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.860 | 0 |
| 36305689 | Fungus identified in Peritoneal dialysis fluid by Culture | LOINC | TRUE |  | 0.860 | 1,430 |
| 3010799 | Bacteria # 3 identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.860 | 0 |
| 3019359 | Fungus identified in Hair by Culture | LOINC | TRUE |  | 0.858 | 0 |
| 1469672 | Bacteria identified in Pus by Anaerobe culture | LOINC | TRUE |  | 0.858 | 0 |
| 3000372 | Fungus identified in Isolate by Culture | LOINC | TRUE |  | 0.856 | 10,330 |
| 3000186 | Fungus identified in Aspirate by Culture | LOINC | TRUE |  | 0.852 | 17,260 |
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 0.851 | 6,429,010 |
| 3010897 | Bacteria # 2 identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.851 | 0 |
| 1259757 | Campylobacter and Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.850 | 0 |
| 1091323 | Fungus identified in Catheter tip by Culture | LOINC | TRUE |  | 0.850 | 0 |
| 3009602 | Bacteria # 4 identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.848 | 0 |
| 1259916 | Salmonella and Shigella and Campylobacter and E. coli sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.848 | 0 |
| 3027689 | Bacteria # 3 identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.842 | 0 |
| 3010121 | Bacteria # 5 identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.840 | 0 |
| 3039448 | Bacteria identified in Bile fluid by Culture | LOINC | TRUE |  | 0.837 | 33,310 |
| 21492393 | Bacteria identified in Implanted device by Culture | LOINC | TRUE |  | 0.835 | 0 |
| 1091465 | Bacteria # 2 identified in Catheter tip by Aerobe culture | LOINC | TRUE |  | 0.830 | 0 |
| 3042645 | Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.829 | 547,870 |
| 3017227 | Bacteria identified in Wound deep by Anaerobe culture | LOINC | TRUE |  | 0.828 | 18,330 |
| 1761775 | Enterobacteriaceae.extended spectrum beta lactamase resistance phenotype [Identifier] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.828 | 0 |
| 1091909 | Bacteria # 2 identified in Catheter tip by Anaerobe culture | LOINC | TRUE |  | 0.824 | 0 |
| 3016437 | Bacteria identified in Aspirate by Anaerobe culture | LOINC | TRUE |  | 0.823 | 5,930 |
| 3012966 | Bacteria identified in Tissue by Anaerobe culture | LOINC | TRUE |  | 0.822 | 17,250 |
| 1091871 | Bacteria identified in Surgical wound by Anaerobe culture | LOINC | TRUE |  | 0.822 | 0 |
| 3043614 | Bacteria identified in Aspirate by Culture | LOINC | TRUE |  | 0.820 | 55,840 |
| 43533858 | Bacteria.extended spectrum beta lactamase resistance [Identifier] in Anal by Organism specific culture | LOINC | TRUE |  | 0.819 | 0 |
| 1092431 | Bacteria # 3 identified in Catheter tip by Aerobe culture | LOINC | TRUE |  | 0.818 | 0 |
| 1091623 | Bacteria # 3 identified in Catheter tip by Anaerobe culture | LOINC | TRUE |  | 0.818 | 0 |
| 46234834 | Bacteria identified in Bone by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.816 | 62,530 |
| 3044495 | Bacteria identified in Tissue by Culture | LOINC | TRUE |  | 0.813 | 3,220,380 |
| 42529411 | Gastrointestinal pathogens panel - Stool by Culture | LOINC | TRUE |  | 0.802 | 0 |
| 645850 | Bacteria identified in Fistula by Culture | LOINC | FALSE |  | 0.798 | 0 |
| 1091706 | Campylobacter and Salmonella and Shigella sp # 3 identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.798 | 0 |
| 1091673 | Campylobacter and Salmonella and Shigella sp # 2 identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.795 | 0 |
| 3032530 | Salmonella and Shigella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.794 | 0 |
| 3015778 | Bacteria identified in Cannula specimen by Aerobe culture | LOINC | TRUE |  | 0.790 | 0 |
| 36659777 | Mycobacterial stain and culture panel - Specimen | LOINC | TRUE |  | 0.790 | 0 |
| 3050147 | Salmonella sp+Shigella sp+Escherichia coli enterotoxic identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.784 | 75,460 |
| 3004716 | Salmonella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.782 | 0 |
| 4015189 | Microbial culture of sputum | SNOMED | TRUE |  | 0.776 | 8,660 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.775 | 60,350 |
| 1246791 | Identification of bacteria in sputum by culture | SNOMED | TRUE |  | 0.766 | 0 |
| 3023155 | Clostridioides difficile [Presence] in Stool by Aerobe culture | LOINC | TRUE |  | 0.764 | 29,070 |
| 3023419 | Bacteria identified in Sputum by Culture | LOINC | TRUE |  | 0.764 | 992,120 |
| 36659872 | Clostridioides difficile toxin and BI-NAP1-027 strain DNA panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.762 | 7,670 |
| 3051608 | Shigella sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.759 | 0 |
| 40758434 | Fungus [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.758 | 48,660 |
| 4045646 | Clostridium difficile culture | SNOMED | TRUE |  | 0.757 | 13,360 |
| 3964720 | Bacteria.extended spectrum beta lactamase (ESBL) [Presence] in Stool based on lab data | LOINC | TRUE |  | 0.756 | 0 |
| 4015310 | Fungal culture, skin, with isolation | SNOMED | TRUE |  | 0.755 | 1,450 |
| 3043075 | Burkholderia sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.754 | 0 |
| 1616369 | Campylobacter sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.754 | 0 |
| 46236183 | Bacillus cereus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.753 | 0 |
| 1092259 | Beta lactamase.extended spectrum [Presence] | LOINC | TRUE |  | 0.753 | 0 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.752 | 0 |
| 3008193 | Fungus identified in Specimen by Fungus stain | LOINC | TRUE |  | 0.750 | 72,430 |
| 37019628 | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.748 | 0 |
| 3046492 | Brucella sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.743 | 0 |
| 1091400 | Fungus [Presence] in Tissue by KOH preparation | LOINC | TRUE |  | 0.741 | 0 |
| 1091245 | Enteric bacteria panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.739 | 0 |
| 3024522 | Salmonella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.737 | 0 |
| 3032383 | Salmonella enteritidis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.731 | 0 |
| 1761571 | Yeast and Candida sp identification panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.730 | 0 |
| 3025099 | Bacteria identified in Sputum by Respiratory culture | LOINC | TRUE |  | 0.728 | 835,070 |
| 3038738 | Fungus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.726 | 27,900 |
| 1761466 | Staph aureus and MRSA screening panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.726 | 0 |
| 3012167 | Candida sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.726 | 0 |
| 21492659 | Gastrointestinal pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.726 | 72,560 |
| 3010991 | Clostridioides difficile [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.725 | 0 |
| 1091634 | Fungus [Presence] in Specimen | LOINC | TRUE |  | 0.724 | 0 |
| 21493361 | Gastrointestinal pathogens DNA and RNA panel - Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.721 | 2,480 |
| 4057614 | Identification of organism on gram stain of sputum | SNOMED | TRUE |  | 0.720 | 0 |
| 645405 | Fungus identified in Wound deep by Culture | LOINC | FALSE |  | 0.717 | 0 |
| 4015191 | Sputum culture for mycobacterium | SNOMED | TRUE |  | 0.717 | 0 |
| 2212999 | Culture, fungi (mold or yeast) isolation, with presumptive identification of isolates; skin, hair, or nail | CPT4 | TRUE |  | 0.716 | 1,562,240 |
| 3013754 | Clostridioides difficile [Presence] in Stool by Agglutination | LOINC | TRUE |  | 0.715 | 27,050 |
| 648072 | Fungus identified in Wound shallow by Culture | LOINC | FALSE |  | 0.711 | 0 |
| 3025233 | Bacteria identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.711 | 29,730 |
| 4015312 | Stool culture for bacteria | SNOMED | TRUE |  | 0.710 | 0 |
| 3012927 | Fungus identified in Stool by Culture | LOINC | TRUE |  | 0.710 | 0 |
| 40758432 | Fungus [Presence] in Skin by KOH preparation | LOINC | TRUE |  | 0.709 | 0 |
| 4016944 | Blood culture for bacteria, including anaerobic screen | SNOMED | TRUE |  | 0.706 | 0 |
| 37398651 | Culture for fungi | SNOMED | TRUE |  | 0.705 | 0 |
| 40758433 | Fungus [Presence] in Sputum by KOH preparation | LOINC | TRUE |  | 0.701 | 55,230 |
| 1470017 | Fungus # 2 identified in Blood by Culture | LOINC | TRUE |  | 0.701 | 0 |
| 40758435 | Fungus [Presence] in Nail by KOH preparation | LOINC | TRUE |  | 0.701 | 0 |
| 36032270 | Cell count and Differential panel - Sputum by Manual count | LOINC | TRUE |  | 0.700 | 0 |
| 36306097 | Fungus identified in Burn by Culture | LOINC | TRUE |  | 0.700 | 0 |
| 36306120 | Microbiology CNAMTS panel - Sputum | LOINC | TRUE |  | 0.694 | 0 |
| 40758447 | Fungus [Presence] in Bronchial specimen by KOH preparation | LOINC | TRUE |  | 0.693 | 24,540 |
| 3015592 | Fungus identified in Body fluid by Culture | LOINC | TRUE |  | 0.693 | 12,980 |
| 3045436 | Fungus identified in Body fluid by Fungus stain | LOINC | TRUE |  | 0.690 | 18,690 |
| 1092191 | Enteric pathogen panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.687 | 0 |
| 37021149 | Gastrointestinal parasitic pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.685 | 0 |
| 44817158 | Bacteria identified in Genital specimen by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.682 | 1,650 |
| 1616367 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.682 | 0 |
| 3011298 | Bacteria identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.676 | 565,670 |
| 3027005 | Bacteria identified in Tissue by Aerobe culture | LOINC | TRUE |  | 0.676 | 25,990 |
| 4056132 | Specimen bacteria cultured | SNOMED | TRUE |  | 0.661 | 2,110 |
| 4291647 | Microbial culture, anaerobic, screen | SNOMED | TRUE |  | 0.655 | 0 |
| 2212987 | Culture, bacterial; quantitative, anaerobic with isolation and presumptive identification of isolates, any source except urine, blood or stool | CPT4 | TRUE |  | 0.655 | 465,930 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7849 | -esblvi |  |  | 2661 | 1256 | 100% | name | 100 |  |  | N[713];A[57] | NEG 2% | -Bakteeri, laajakirjoista beta-laktamaasia tuottava, viljely |  |  |  | Extended-spectrum beta-lactamase producing bacteria [Presence] in Specimen by Organism specific culture |
| 7850 | bakteeri,seulontaviljely,steriilitnestemäisetnäytteet |  |  | 141 | 67 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Body fluid by Culture |
| 7851 | bakteeri,viljely(1:aerobitjaanaerobitsyvänäytteestä),märkäeritteestä |  |  | 338 | 153 | 100% | name | 100 |  |  | A[155] |  |  |  |  |  | Bacteria identified in Abscess by Aerobe and anaerobe culture |
| 7852 | bakteeri,viljely(aerobiviljely,pintamärkä) |  |  | 143 | 101 | 100% | name | 100 |  |  | A[59] |  |  |  |  |  | Bacteria identified in Wound.superficial by Aerobe culture |
| 7853 | bakteeri,viljely(ysköksestä,sisältäävärjäyksen) |  |  | 177 | 91 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria culture and Gram stain panel - Sputum |
| 7854 | bakteeri,viljely1(anaerobi-sekäaerobiviljelysekävärjäys) |  |  | 1174 | 618 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria aerobe and anaerobe culture and Gram stain panel - Specimen |
| 7855 | bakteeri,viljely1(salmonella,shigella,yersinia,campylobacter) |  |  | 135 | 123 | 100% | name | 100 |  |  | N[11] | NEG 65% |  |  |  |  | Salmonella and Shigella and Yersinia and Campylobacter panel - Specimen by Organism specific culture |
| 7856 | bakteeri,viljely1,syvämärkänäyte(anaerobi+aerobi) |  |  | 1146 | 610 | 100% | name | 100 |  |  | A[362] |  |  |  |  |  | Bacteria identified in Abscess by Aerobe and anaerobe culture |
| 7857 | bakteeri,viljely2(aerobiviljely) |  |  | 535 | 366 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Specimen by Aerobe culture |
| 7858 | bakteeri,viljely2,pinnallinenmärkänäyte(aerobi) |  |  | 985 | 578 | 100% | name | 100 |  |  | A[371] |  |  |  |  |  | Bacteria identified in Wound.superficial by Aerobe culture |
| 7859 | ca-baktvi |  |  | 1648 | 1207 | 100% | name | 100 |  |  | A[118] | NEG 20% | Ca-Bakteeri, viljely suonikanyylista |  |  |  | Bacteria identified in Vascular catheter tip by Culture |
| 7860 | ex-bakteeri,viljely(ysköksestä,sisältäävärjäyksen) |  |  | 173 | 104 | 100% | name | 100 |  |  |  |  |  |  | Expectorate (sputum) |  | Bacteria culture and Gram stain panel - Sputum |
| 7861 | ex-sieni,viljely,yskös |  |  | 523 | 238 | 100% | name | 100 |  |  | A[76] | NEG 19% |  |  | Expectorate (sputum) |  | Fungus identified in Sputum by Culture |
| 7862 | f-bakteeri,viljelyjanukleiinihappoulosteesta |  |  | 184 | 150 | 100% | name | 100 |  |  |  | NEG 45% |  |  | Feces |  | Bacteria culture and nucleic acid panel - Stool |
| 7863 | f-baktvi1 |  |  | 33380 | 26722 | 100% | name | 100 |  |  | N[3211];A[200] | NEG 21% | F -Bakteeri, viljely 1 (Salmonella, Shigella, Yersinia, Campylobacter) |  | Feces |  | Salmonella and Shigella and Yersinia and Campylobacter panel - Stool by Organism specific culture |
| 7864 | f-baktvi2 |  |  | 739 | 656 | 100% | name | 100 |  |  | N[140];A[12] | NEG 1% | F -Bakteeri, viljely 2 (Clostridium difficile, Staphylococcus aureus, candida) |  | Feces |  | Clostridioides difficile and Staphylococcus aureus and Candida panel - Stool by Culture |
| 7865 | f-baktvi3 |  |  | 1454 | 1377 | 100% | name | 100 |  |  | N[111];A[56] | NEG 7% | F -Bakteeri, viljely 3 (viljely 1 + Bacillus cereus, Clostridium perfringens, Staphylococcus aureus) |  | Feces |  | Salmonella and Shigella and Yersinia and Campylobacter and Bacillus cereus and Clostridium perfringens and Staphylococcus aureus panel - Stool by Organism specific culture |
| 7866 | pd-baktvi |  |  | 980 | 268 | 100% | name | 100 |  |  | N[119];A[81] | NEG 18% | Pd-Bakteeri, viljely peritoneaalidialyysinesteestä |  | Peritoneal dialysis fluid |  | Bacteria identified in Peritoneal dialysis fluid by Culture |
| 7867 | pu-bakteeri,märkäviljely2,(aerobinen,pinnallisetmärkänäytteet) |  |  | 109 | 61 | 100% | name | 100 |  |  | A[43] |  |  |  | Pus |  | Bacteria identified in Wound.superficial by Aerobe culture |
| 7868 | pu-bakteeri,viljely(aerobiviljely,pintamärkä) |  |  | 319 | 238 | 100% | name | 100 |  |  |  |  |  |  | Pus |  | Bacteria identified in Wound.superficial by Aerobe culture |
| 7869 | pu-bakteeri,viljely1(aerobitjaanaerobitsyvän |  |  | 225 | 186 | 100% | name | 100 |  |  | A[126] |  |  |  | Pus |  | Bacteria identified in Abscess by Aerobe and anaerobe culture |
| 7870 | pu-bakteeri,viljely1(anaerobi+aerobiviljely, |  |  | 1767 | 1009 | 100% | name | 100 |  |  | N[99];A[814] |  |  |  | Pus |  | Bacteria identified in Abscess by Aerobe and anaerobe culture |
| 7871 | pu-bakteeri,viljely1(anaerobi-jaaerobiviljelysekävärjäys) |  |  | 634 | 364 | 100% | name | 100 |  |  |  |  |  |  | Pus |  | Bacteria aerobe and anaerobe culture and Gram stain panel - Abscess |
| 7872 | pu-bakteeri,viljely1(punk,kudos,ymsyvät) |  |  | 919 | 556 | 100% | name | 100 |  |  |  | NEG 7% |  |  | Pus |  | Bacteria identified in Abscess by Culture |
| 7873 | pu-bakteeri,viljely1(punktio-,kudos-,syvänäyt |  |  | 199 | 169 | 100% | name | 100 |  |  | A[114] |  |  |  | Pus |  | Bacteria identified in Abscess by Culture |
| 7874 | pu-bakteeri,viljely1anaerobi+aerobi(syvämärkä, |  |  | 214 | 119 | 100% | name | 100 |  |  | A[56] |  |  |  | Pus |  | Bacteria identified in Abscess by Aerobe and anaerobe culture |
| 7875 | pu-bakteeri,viljely2(aerobitpintamärästä) |  |  | 341 | 282 | 100% | name | 100 |  |  | A[210] |  |  |  | Pus |  | Bacteria identified in Wound.superficial by Aerobe culture |
| 7876 | pu-bakteeri,viljely2(aerobiviljely) |  |  | 704 | 487 | 100% | name | 100 |  |  |  |  |  |  | Pus |  | Bacteria identified in Wound by Aerobe culture |
| 7877 | pu-bakteeri,viljely2(aerobiviljely,pintamärkä) |  |  | 2496 | 1752 | 100% | name | 100 |  |  | N[163];A[643] | NEG <1% |  |  | Pus |  | Bacteria identified in Wound.superficial by Aerobe culture |
| 7878 | pu-bakteeri,viljely2(pintamärkä,iho,ym) |  |  | 912 | 627 | 100% | name | 100 |  |  |  | NEG 2% |  |  | Pus |  | Bacteria identified in Wound.superficial by Culture |
| 7879 | pu-bakteeri,viljely2(pintamärkä,ihoyms.) |  |  | 495 | 353 | 100% | name | 100 |  |  | A[340] |  |  |  | Pus |  | Bacteria identified in Wound.superficial by Culture |
| 7880 | pu-bakteeri,viljely2aerobiviljely(pintamärkä, |  |  | 159 | 101 | 100% | name | 100 |  |  | A[49] |  |  |  | Pus |  | Bacteria identified in Wound.superficial by Aerobe culture |
| 7881 | pu-baktvi1 |  |  | 140459 | 67343 | 100% | name | 100 |  |  | N[17244];A[18979] | POS <1%, NEG 5% | Pu-Bakteeri, viljely 1 (anaerobi + aerobiviljely, syvämärkä) |  | Pus |  | Bacteria identified in Abscess by Aerobe and anaerobe culture |
| 7882 | pu-baktvi2 |  |  | 102865 | 57148 | 100% | name | 100 |  |  | N[11446];A[19581] | POS <1%, NEG 2% | Pu-Bakteeri, viljely 2 (aerobiviljely, pintamärkä) |  | Pus |  | Bacteria identified in Wound.superficial by Aerobe culture |
| 7883 | pu-sieni,viljely(syväsieniviljely,sisältäävärjäyksen) |  |  | 121 | 104 | 100% | name | 100 |  |  |  |  |  |  | Pus |  | Fungus culture and stain panel - Abscess |
| 7884 | sieni,viljely(syvänäyte) |  |  | 155 | 112 | 100% | name | 100 |  |  | A[53] |  |  |  |  |  | Fungus identified in Specimen by Culture |
| 7885 | sieni,viljely(syväsieniviljely,sisältääväräjyksen) |  |  | 128 | 99 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fungus culture and stain panel - Specimen |
| 7886 | sieni,viljelyjanatiivi |  |  | 169 | 146 | 100% | name | 100 |  |  | N[21];A[61] |  |  |  |  |  | Fungus culture and KOH preparation panel - Specimen |
| 7887 | sienvi,viljely(pintasieniviljely,sisältäävärjäyksen) |  |  | 473 | 386 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fungus culture and stain panel - Specimen |
| 7888 | sk-sieni,viljely(pintanäyte) |  |  | 667 | 539 | 100% | name | 100 |  |  | A[270] |  |  |  | Skin |  | Fungus identified in Skin by Culture |
| 7889 | sk-sieni,viljely(pintasieni) |  |  | 122 | 106 | 100% | name | 100 |  |  | N[15] | NEG 64% |  |  | Skin |  | Fungus identified in Skin by Culture |
| 7890 | sk-sieni,viljely(pintasieniviljely,sisältäävärjäyksen) |  |  | 574 | 452 | 100% | name | 100 |  |  |  |  |  |  | Skin |  | Fungus culture and stain panel - Skin |
| 7891 | u-bakteeri,viljely,seulottupositiivinen |  |  | 108 | 71 | 100% | name | 100 |  |  |  | NEG 8% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7892 | u-bakteeri,viljelytk(suupohja,kuusiokunnat,jik) |  |  | 1415 | 618 | 100% | name | 100 |  |  |  | NEG 8% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7893 | u-bakteeri,virtsanäytteenjatkoviljely |  |  | 6177 | 2860 | 100% | name | 100 |  |  |  | NEG 5% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7894 | u-bakteeriviljely,seulottunäyte,jatkoviljely |  |  | 759 | 272 | 100% | name | 100 |  |  | A[440] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 7895 | u-baktvi2 |  |  | 283 | 241 | 100% | name | 100 |  |  |  |  |  | Bakteeri, viljely 2 (Clostridium difficile, Staphylococcus aureus, candida); Bakteeri, viljely 2 (aerobiviljely, pintamärkä) | Urine |  | Bacteria identified in Urine by Aerobe culture |

