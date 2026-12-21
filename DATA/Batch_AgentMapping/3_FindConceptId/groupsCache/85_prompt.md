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
Here is group 85.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3006093 | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,446,550 |
| 3024950 | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 1.000 | 730,630 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3011371 | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 565,760 |
| 3003510 | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,186,050 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 38,655,570 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3052931 | Troponin T.cardiac [Presence] in Blood | LOINC | TRUE |  | 1.000 | 0 |
| 37019810 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 36031325 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 3050361 | Neisseria gonorrhoeae DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 50,650 |
| 40758897 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.972 | 19,000 |
| 1092096 | Chlamydia trachomatis L1 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.971 | 0 |
| 3024421 | Chlamydia trachomatis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.967 | 70,120 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 46236265 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.965 | 0 |
| 3000866 | Neisseria gonorrhoeae DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.959 | 42,370 |
| 1091948 | Chlamydia trachomatis L3 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 3020115 | Chlamydia trachomatis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.957 | 28,050 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 3051893 | Chlamydia trachomatis L2 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 3030560 | Chlamydia sp DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.953 | 367,850 |
| 42868635 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3034878 | Chlamydia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 14,480 |
| 37021472 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 40758895 | Direct antiglobulin test.complement C3d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.945 | 2,280 |
| 3004275 | Chlamydia trachomatis DNA [Presence] in Conjunctival specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 3042837 | Troponin T.cardiac [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.937 | 218,840 |
| 3045281 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.937 | 48,860 |
| 40763311 | Neisseria gonorrhoeae rRNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.936 | 418,720 |
| 40766734 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 354,370 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 3020200 | Chlamydia trachomatis DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.931 | 206,130 |
| 40760299 | Neisseria gonorrhoeae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3049703 | Chlamydia trachomatis DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 2,700 |
| 40762049 | Direct antiglobulin test.complement C3b+C4d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.927 | 6,500 |
| 3031356 | Chlamydia trachomatis rRNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.927 | 304,060 |
| 3036736 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 32,420 |
| 3033270 | Neisseria gonorrhoeae DNA [Presence] in Specimen from Donor by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3036119 | Neisseria gonorrhoeae DNA [Presence] in Conjunctival specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 36032175 | Neisseria gonorrhoeae DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.924 | 165,820 |
| 3042761 | Neisseria gonorrhoeae DNA [Presence] in Specimen by Probe with signal amplification | LOINC | TRUE |  | 0.923 | 44,690 |
| 40759592 | Direct antiglobulin test.complement C3c specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.922 | 0 |
| 3045028 | Neisseria gonorrhoeae rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 3,986,310 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 0.921 | 993,040 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 3965719 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 42868636 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 40758898 | Direct antiglobulin test.IgM specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.914 | 0 |
| 40757541 | Direct antiglobulin test.complement C3 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.914 | 18,900 |
| 40758896 | Direct antiglobulin test.IgA specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.913 | 2,180 |
| 3033989 | Chlamydia sp DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3021888 | Direct antiglobulin test.IgG specific reagent [Interpretation] on Red Blood Cells | LOINC | TRUE |  | 0.910 | 87,420 |
| 3050388 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.910 | 1,001,130 |
| 3043533 | Chlamydia trachomatis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.905 | 148,510 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.903 | 0 |
| 1469653 | Neisseria gonorrhoeae DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 43055688 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen | LOINC | TRUE |  | 0.902 | 109,370 |
| 3046574 | Neisseria gonorrhoeae DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.902 | 166,990 |
| 3040985 | Direct antiglobulin test.IgG specific reagent [presence] on Cord red blood cells | LOINC | TRUE |  | 0.902 | 62,350 |
| 1175791 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells --after transfusion reaction | LOINC | TRUE |  | 0.901 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 1091777 | Neisseria gonorrhoeae DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 40757540 | Direct antiglobulin test.complement C3+C4 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.896 | 0 |
| 42868637 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 42528656 | Mycobacterium bovis tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.894 | 0 |
| 42529524 | Mycobacterium avium tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.894 | 0 |
| 42868638 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 36304997 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 66,300 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3048446 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon [Units/volume] in Control Blood | LOINC | TRUE | 10*3.[iU]/L | 0.887 | 686,690 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 3023542 | Prothrombin index in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.875 | 2,580 |
| 1617039 | Mycobacterium tuberculosis stimulated gamma interferon release by T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 3010475 | Direct antiglobulin test.complement specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.871 | 21,140 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 3022907 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.869 | 88,920 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.869 | 3,361,380 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.863 | 3,020 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 40766800 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.861 | 1,258,310 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.858 | 359,320 |
| 3038351 | Mycobacterium bovis tuberculin stimulated gamma interferon-control stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.857 | 0 |
| 40766287 | aPTT actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.857 | 0 |
| 42869528 | Mycobacterium tuberculosis stimulated gamma interferon [Interpretation] in Blood Qualitative | LOINC | TRUE |  | 0.856 | 754,360 |
| 3042274 | Mycobacterium bovis tuberculin stimulated gamma interferon-Mycobacterium avium tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.855 | 0 |
| 36305335 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.855 | 935,450 |
| 3030960 | Fetal nuchal translucency measured by US | LOINC | TRUE |  | 0.854 | 0 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.853 | 220,360 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 1092202 | Streptococcus pyogenes [Presence] in Specimen | LOINC | TRUE |  | 0.852 | 0 |
| 3033658 | Prothrombin time (PT) actual/Normal | LOINC | TRUE | % | 0.851 | 8,572,880 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 46235895 | Troponin I.cardiac [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.841 | 0 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.840 | 795,060 |
| 3002681 | Prothrombin Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.837 | 0 |
| 3041133 | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.831 | 0 |
| 1091858 | Prothrombin time (PT) factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE |  | 0.830 | 0 |
| 3014536 | Streptococcus agalactiae Ag [Presence] in Throat | LOINC | TRUE |  | 0.828 | 4,300 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 0.817 | 174,950 |
| 40771489 | Streptococcus pyogenes rRNA [Presence] in Throat by Probe | LOINC | TRUE |  | 0.811 | 6,310 |
| 645624 | Troponin T.cardiac [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.811 | 0 |
| 3013176 | aPTT normal/actual in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.810 | 1,148,610 |
| 3005033 | Fetal Nuchal fold Thickness US | LOINC | TRUE |  | 0.809 | 160,580 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 1,518,890 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.802 | 4,280 |
| 3964796 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.793 | 0 |
| 40763543 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.791 | 1,129,550 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.789 | 0 |
| 3048559 | Fetal Nuchal fold [Multiple of the median] Thickness US | LOINC | TRUE |  | 0.785 | 145,370 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 72,776,170 |
| 36304662 | Troponin T.cardiac [Interpretation] in Serum or Plasma Qualitative by High sensitivity method | LOINC | TRUE |  | 0.768 | 303,020 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 3015370 | Fetal Nuchal fold Study observation US | LOINC | TRUE |  | 0.749 | 0 |
| 3001951 | Fetal Crown Rump length US | LOINC | TRUE |  | 0.725 | 160,500 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 3008803 | Fetal Nuchal fold Narrative Study observation US | LOINC | TRUE |  | 0.716 | 0 |
| 3046005 | Fetal Spine Length from T6 to L3 US | LOINC | TRUE |  | 0.716 | 0 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 3002155 | Fetal Femur diaphysis [Length] US | LOINC | TRUE |  | 0.706 | 0 |
| 3010441 | Fetal Femur length/Abdominal circumference derived by US | LOINC | TRUE |  | 0.703 | 0 |
| 3040332 | Fetal Nasal bone diaphysis [Length] US | LOINC | TRUE |  | 0.702 | 5,940 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.697 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.695 | 192,170 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3791 | -ctgcnh,tk |  |  | 154 | 86 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen by NAA with probe detection |
| 3792 | -ctnh,tk |  |  | 154 | 86 | 100% | name | 100 |  |  |  | POS 5%, NEG 95% |  |  |  |  | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection |
| 3793 | -gcnh,tk |  |  | 154 | 86 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 3794 | b-hb,tk |  |  | 1021 | 734 | 100% | name+values | 0.59 | [99, 108, 115, 120, 126, 131, 136, 140, 150] |  |  |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 3795 | b-tnipika | ug/l | ug/l | 187 | 179 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.01, 0.01, 0.02] |  | A[9] |  |  |  | Blood |  | Troponin I.cardiac [Mass/volume] in Blood |
| 3796 | b-tnt,tk |  |  | 365 | 286 | 100% | name | 94.52 |  |  |  | BELOW 89% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 3797 | b-tnt- |  |  | 791 | 412 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 3798 | b-tnt-hy |  |  | 351 | 282 | 87% | name | 100 |  |  |  | NEG 2%, BELOW 92% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 3799 | b-tnt-o-p |  |  | 203 | 159 | 100% | name | 97.04 |  | AF[0,2000] AM[0,2000] |  | NEG 12%, BELOW 70% |  |  | Blood | Upright (standing) | Troponin T.cardiac [Mass/volume] in Blood |
| 3800 | b-tnt-o-pika |  |  | 506 | 352 | 100% | name | 95.45 |  | AF[0,2000] AM[0,2000] |  | POS 1%, NEG 52%, BELOW 32% |  |  | Blood |  | Troponin T.cardiac [Presence] in Blood |
| 3801 | b-tnt-oho |  |  | 212 | 148 | 100% | name | 84.91 |  |  |  | BELOW 69% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 3802 | b-tnt-os |  |  | 141 | 86 | 100% | name | 86.52 |  |  |  | BELOW 79% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 3803 | b-tnt-ospkl |  |  | 139 | 96 | 100% | name | 84.17 |  |  |  | BELOW 80% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 3804 | b-tnt-pika |  |  | 257 | 138 | 100% | name | 86.77 |  |  |  | NEG 18%, BELOW 65% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 3805 | b-tnt-pt | ng/l | ng/l | 110 | 75 | 7% | name+unit+values | 0 | [42, 44, 45, 51, 58, 70, 86, 114, 239] | AF[0,50] AM[0,50] | N[17];A[69] |  |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 3806 | b-tnt-pt |  |  | 1523 | 1196 | 93% | name | 95.4 |  | AF[0,50] AM[0,50] | N[465];A[33];H[8] | BELOW 92% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 3807 | b-tnt/pik |  |  | 181 | 146 | 100% | name | 100 |  |  |  | POS 5%, NEG 69%, BELOW 12% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 3808 | b-tnt/pika |  |  | 606 | 454 | 100% | name | 91.91 |  |  |  | POS 2%, NEG 17%, BELOW 67% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 3809 | b-tntp |  |  | 1273 | 1133 | 96% | name | 100 |  | AF[,50] AM[,50] |  | NEG 4%, BELOW 96% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 3810 | crp,tk |  | mg/l | 13305 | 4161 | 100% | name+unit+values | 33.01 | [2, 5, 7, 11, 15, 22, 30, 46, 73] | AF[,10] AM[,10] MF[,10] MM[,10] | N[7830];H[5428] | ABOVE <1%, BELOW 32% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 3811 | e-anti-c3d |  |  | 186 | 160 | 100% | name | 100 |  |  |  | POS 14%, NEG 3% |  |  | Erythrocyte |  | Direct antiglobulin test.C3d specific [Presence] on Red Blood Cells |
| 3812 | e-anti-igg |  |  | 186 | 160 | 100% | name | 100 |  |  |  | POS 90% |  |  | Erythrocyte |  | Direct antiglobulin test.IgG specific [Presence] on Red Blood Cells |
| 3813 | inr,tk |  |  | 2984 | 167 | 100% | name+values | 1.34 | [1.8, 2, 2.2, 2.3, 2.4, 2.6, 2.8, 3, 3.4] | AF[2,3] AM[2,3] | N[1875];L[500];H[569] |  |  |  |  |  | INR in Blood by Coagulation assay |
| 3814 | nt- |  |  | 3324 | 2553 | 100% | name+values | 4.36 | [0.8, 1, 1.01, 1.1, 1.2, 1.3, 1.4, 1.6, 1.8] |  |  |  |  |  |  |  | Nuchal translucency [Length] in Fetus by US |
| 3815 | p-tnt-hy |  |  | 699 | 517 | 93% | name | 93.85 |  | AF[0,40] AM[0,40] |  | BELOW 91% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 3816 | p-tnt-lb | ng/l | ng/l | 160 | 85 | 14% | name+unit+values | 0 | [44, 47, 52, 55, 65, 81, 115, 179, 425] | AF[,50] AM[,50] | A[115] |  |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 3817 | p-tnt-lb |  |  | 991 | 635 | 86% | name | 100 |  | AF[,50] AM[,50] | A[69] | BELOW 93% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 3818 | p-tnt-pt | ng/l | ng/l | 191 | 113 | 11% | name+unit+values | 0 | [42, 44, 47, 49, 58, 73, 92, 162, 327] | AF[,50] AM[,50] | A[109] |  |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 3819 | p-tnt-pt |  |  | 1476 | 1102 | 89% | name | 100 |  | AF[,50] AM[,50] |  | BELOW 97% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 3820 | p-tnt/pik |  |  | 150 | 109 | 100% | name | 100 |  |  |  | BELOW 89% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 3821 | p-tnt/pika |  |  | 464 | 302 | 100% | name | 97.63 |  |  |  | BELOW 90% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 3822 | p-tntpika |  |  | 998 | 732 | 95% | name | 98.7 |  |  | N[173];A[15] | BELOW 97% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 3823 | p-tt- | % | % | 1432 | 250 | 98% | name+unit+values | 0 | [60.1, 72, 78, 83, 89, 95, 102, 112, 122] | AF[70,130] AM[70,130] MF[70,130] MM[70,130] | A[320] |  |  |  | Plasma |  | Prothrombin time (PT) actual/normal [Relative time] in Platelet poor plasma by Coagulation assay |
| 3824 | ps-srtep,tk |  |  | 258 | 222 | 100% | name | 100 |  |  |  | NEG 83% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes [Presence] in Throat |
| 3825 | tb1antigen-putki |  |  | 944 | 895 | 97% | name | 100 |  |  |  | BELOW 96% |  |  |  |  | Mycobacterium tuberculosis TB1 antigen stimulated gamma interferon [Units/volume] in Blood |
| 3826 | tb2antigen-putki |  |  | 947 | 898 | 97% | name | 100 |  |  |  | BELOW 96% |  |  |  |  | Mycobacterium tuberculosis TB2 antigen stimulated gamma interferon [Units/volume] in Blood |
| 3827 | u-ctgcnh,tk |  |  | 172 | 89 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 3828 | u-ctnho,tk |  |  | 131 | 94 | 100% | name | 100 |  |  |  | POS 5%, NEG 95% |  |  | Urine |  | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection |
| 3829 | u-gcnho,tk |  |  | 131 | 94 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection |

