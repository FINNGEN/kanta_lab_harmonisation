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
Here is group 164.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3041623 | Adenovirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 722,170 |
| 1092116 | Bacteria DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 40765161 | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 59,790 |
| 3041642 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 714,800 |
| 40765160 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 720,310 |
| 3040359 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 720,260 |
| 3038546 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 714,730 |
| 3042194 | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 330,480 |
| 3044938 | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 704,380 |
| 3038288 | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 706,020 |
| 3025634 | Parainfluenza virus 1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 329,480 |
| 3012158 | Parainfluenza virus 2 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 329,480 |
| 3006262 | Parainfluenza virus 3 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 329,480 |
| 3038297 | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 328,080 |
| 3040684 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 721,700 |
| 40765591 | Rotavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 88,320 |
| 42869862 | Sapovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,490 |
| 40770421 | Human metapneumovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.988 | 0 |
| 40770420 | Parainfluenza virus 4b RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.987 | 0 |
| 40770419 | Parainfluenza virus 4a RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.987 | 0 |
| 646724 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.983 | 0 |
| 36204411 | Rotavirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.982 | 10,360 |
| 645449 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 646127 | Influenza virus B RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 645902 | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.978 | 0 |
| 646769 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.977 | 0 |
| 649026 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.976 | 0 |
| 1988089 | Influenza virus A N1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 0 |
| 647029 | Human metapneumovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.974 | 0 |
| 645627 | Parainfluenza virus 2 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.974 | 0 |
| 40765199 | Influenza virus A+B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 54,600 |
| 647875 | Respiratory pathogens DNA and RNA panel - Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.973 | 0 |
| 40770422 | Human metapneumovirus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 1091113 | Influenza virus B RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 645895 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.972 | 0 |
| 40763620 | Respiratory pathogens DNA and RNA 12b panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.971 | 3,990 |
| 647158 | Influenza virus A RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.970 | 0 |
| 649299 | Parainfluenza virus 1 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.969 | 0 |
| 645310 | Adenovirus DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.969 | 0 |
| 647882 | Parainfluenza virus 3 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.969 | 0 |
| 37019683 | Rhinovirus+Enterovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 0 |
| 40764126 | Parainfluenza virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 0 |
| 3029826 | Respiratory pathogens DNA and RNA 12a panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.967 | 40,080 |
| 1091251 | Parainfluenza virus 4 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.965 | 0 |
| 37021212 | Respiratory pathogens DNA and RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.964 | 0 |
| 36305676 | Human coronavirus HKU1 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 308,090 |
| 36304464 | Human coronavirus OC43 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 343,340 |
| 1091709 | Human coronavirus NL63 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 1092421 | Human coronavirus OC43 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.961 | 0 |
| 36203958 | Adenovirus E(4) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 37021346 | Parainfluenza virus 2 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 37020335 | Parainfluenza virus 4 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 3030120 | Influenza virus A H1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 96,550 |
| 1091967 | Parainfluenza virus 2 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 37021252 | Influenza virus B RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 10,706,190 |
| 1092023 | Parainfluenza virus 3 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 37020808 | Human metapneumovirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 36204410 | Rotavirus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 37019984 | Parainfluenza virus 4 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 36304601 | Human coronavirus 229E RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 21,030 |
| 36203322 | Influenza virus B RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 181,810 |
| 36031829 | Adenovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 37019613 | Parainfluenza virus 2 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 36304548 | Human coronavirus NL63 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 316,240 |
| 3965970 | Human coronavirus 229E RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 36304319 | Parainfluenza virus 2 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 40761091 | Influenza virus A H2 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 1091332 | Parainfluenza virus 1 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 37019976 | Parainfluenza virus 3 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 19,790 |
| 1091752 | Human metapneumovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 36204409 | Rotavirus C RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 647635 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.954 | 0 |
| 37020057 | Human metapneumovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 19,790 |
| 37019589 | Parainfluenza virus 1 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 36304298 | Parainfluenza virus 4 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 37021465 | Parainfluenza virus 3 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 19,220 |
| 3964787 | Human coronavirus HKU1 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 40763309 | Parainfluenza virus 1+2+3 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 1,370 |
| 1091443 | Influenza virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 36203321 | Influenza virus A RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 191,140 |
| 37020881 | Parainfluenza virus 1 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3966673 | Human coronavirus OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3007174 | Rotavirus RNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.951 | 53,660 |
| 36305655 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 19,790 |
| 36305681 | Parainfluenza virus 1 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3036107 | Influenza virus A H5 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3047713 | Influenza virus A cDNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 102,220 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 3,940 |
| 36303784 | Parainfluenza virus 3 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 37021116 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3965395 | Human coronavirus NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3030134 | Influenza virus B RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.947 | 392,430 |
| 1091933 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 37020093 | Adenovirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 1091683 | Adenovirus DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 44787116 | Middle East respiratory syndrome coronavirus (MERS-CoV) N2 gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 36305656 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 1091652 | Human metapneumovirus RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 1091866 | Human coronavirus NL63 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 706164 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 36304330 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 2,720 |
| 36304919 | Influenza virus B RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 647461 | Rotavirus RNA [Presence] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.944 | 0 |
| 36305349 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 2,720 |
| 1616605 | Rhinovirus+Enterovirus A+B+C RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 1176113 | Human metapneumovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 36304423 | Rhinovirus+Enterovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.943 | 14,450 |
| 21491816 | Respiratory pathogens DNA and RNA panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.942 | 1,550 |
| 36660039 | Respiratory pathogens DNA and RNA panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.942 | 0 |
| 40763471 | Parainfluenza virus 3 RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.942 | 392,440 |
| 36204249 | Human bocavirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 36032114 | Adenovirus DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 1,270 |
| 36304961 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 2,720 |
| 36660329 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 1091342 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 37020753 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 36660364 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.940 | 3,100 |
| 36660491 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 36203953 | Adenovirus B(21) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 46236734 | Human metapneumovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.938 | 44,490 |
| 44787115 | Middle East respiratory syndrome coronavirus (MERS-CoV) N3 gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 3025023 | Rhinovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 139,720 |
| 37021047 | Adenovirus B+E DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 1091444 | Human coronavirus 229E RNA [Presence] in Specimen | LOINC | TRUE |  | 0.937 | 0 |
| 1469496 | Human bocavirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 1091221 | Influenza virus B RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 36203959 | Adenovirus B(3) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1259587 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1092055 | Human bocavirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 46235759 | Influenza virus B RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.936 | 205,840 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 2,160 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 1,380 |
| 21493148 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 110,260 |
| 37020792 | Rhinovirus+Enterovirus RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 10,940 |
| 37020058 | Rotavirus A RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36303776 | Human bocavirus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 37020146 | Rhinovirus+Enterovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36305615 | Human coronavirus NL63 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36659667 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 46235394 | Respiratory pathogens RNA 8 panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 36303607 | Human coronavirus 229E RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 3042596 | Human coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 1,730 |
| 37020635 | Influenza virus A RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 10,705,630 |
| 36303657 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 37020776 | Human coronavirus 229E+NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 40763328 | Rotavirus RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.930 | 1,370 |
| 36305830 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 36305386 | Human coronavirus HKU1 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 36304729 | Human coronavirus OC43 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 37021547 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 21493147 | Human coronavirus 229E RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 388,100 |
| 21493331 | Human coronavirus NL63 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 110,260 |
| 37021437 | Respiratory pathogens DNA and RNA panel - Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 21493341 | Rhinovirus+Enterovirus RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.924 | 228,640 |
| 36659876 | Respiratory viral pathogens DNA and RNA panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 3966123 | Rotavirus B RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 21493330 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.920 | 110,260 |
| 706162 | Respiratory viral pathogens DNA and RNA panel - Respiratory system specimen Qualitative by NAA with probe detection | LOINC | TRUE |  | 0.919 | 15,350 |
| 44787117 | Middle East respiratory syndrome coronavirus (MERS-CoV) upE gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.917 | 0 |
| 37019747 | Rhinovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 1092017 | Rotavirus A RNA [Presence] in Specimen | LOINC | TRUE |  | 0.912 | 0 |
| 1091185 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 37021321 | Human bocavirus 1+2+3 DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 1091951 | Staphylococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 46234881 | Bacterial 16S rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.906 | 10,260 |
| 706169 | SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.905 | 224,890 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 13,580 |
| 3965131 | Sapovirus genogroup V RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 40764159 | Escherichia coli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.899 | 231,800 |
| 40764165 | Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.897 | 28,060 |
| 40759867 | Norovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.893 | 4,160 |
| 36032352 | SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 1092209 | Streptococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 3035833 | XXX microorganism DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.884 | 765,270 |
| 3028815 | Burkholderia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 1091141 | Micrococcus luteus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 3964934 | Sapovirus genogroups I+II+IV RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 40764162 | Pseudomonas aeruginosa DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.880 | 17,060 |
| 706158 | SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 40,630 |
| 1092075 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 37020957 | Sapovirus genogroups I+II+IV+V RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.873 | 0 |
| 36661375 | Influenza virus A and B and SARS-CoV-2 (COVID-19) identified in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.870 | 0 |
| 42868428 | Astrovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.867 | 87,490 |
| 21493481 | Sapovirus genogroups I+II+IV+V RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.859 | 69,620 |
| 3008909 | Norovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.854 | 87,530 |
| 21493328 | Respiratory pathogens DNA and RNA panel - Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.853 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7241 | -adenovirus,nukleiinihaponosoitus |  |  | 227 | 177 | 100% | name | 100 |  |  | N[9] | NEG 55% |  |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 7242 | -influenssaavirus,nukleiinihaponosoitus |  |  | 661 | 429 | 100% | name | 100 |  |  | A[49] | NEG 92% |  |  |  |  | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection |
| 7243 | -influenssavirus,nukleiinihaponosoitus. |  |  | 133 | 119 | 100% | name | 100 |  |  | N[15] | NEG 95% |  |  |  |  | Influenza virus RNA [Presence] in Specimen by NAA with probe detection |
| 7244 | -influenssavirusb,nukleiinihaponositus(kval) |  |  | 661 | 429 | 100% | name | 100 |  |  |  |  |  |  |  |  | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection |
| 7245 | -koronavirus229e,nukleiinihaponosoitus |  |  | 835 | 524 | 100% | name | 100 |  |  | N[205] |  |  |  |  |  | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection |
| 7246 | -koronavirusnl63,nukleiinihaponosoitus |  |  | 835 | 524 | 100% | name | 100 |  |  | N[208] |  |  |  |  |  | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection |
| 7247 | -koronavirusoc43,nukleiinihaponosoitus |  |  | 835 | 524 | 100% | name | 100 |  |  | N[203];A[11] | NEG 98% |  |  |  |  | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection |
| 7248 | -metapneumovirus,nukleiinihaponositus(kval) |  |  | 104 | 82 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7249 | -metapneumovirus,nukleiinihaponosoitus |  |  | 835 | 524 | 100% | name | 100 |  |  | N[201];A[22] | POS 3%, NEG 97% |  |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7250 | -metapneumovirus,nukleiinihappo(kval) |  |  | 1038 | 779 | 100% | name | 100 |  |  | N[10];A[17] | NEG 98% |  |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7251 | -parainfluenssa1virus,nukleiinihaponositus(kval) |  |  | 104 | 82 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 1 RNA [Presence] in Specimen by NAA with probe detection |
| 7252 | -parainfluenssa1virus,nukleiinihaponosoittaminen(kval) |  |  | 835 | 524 | 100% | name | 100 |  |  | N[208] |  |  |  |  |  | Parainfluenza virus 1 RNA [Presence] in Specimen by NAA with probe detection |
| 7253 | -parainfluenssa2virus,nukleiinihaponositus(kval) |  |  | 104 | 82 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 2 RNA [Presence] in Specimen by NAA with probe detection |
| 7254 | -parainfluenssa2virus,nukleiinihaponosoittaminen(kval) |  |  | 835 | 524 | 100% | name | 100 |  |  | N[208] |  |  |  |  |  | Parainfluenza virus 2 RNA [Presence] in Specimen by NAA with probe detection |
| 7255 | -parainfluenssa3virus,nukleiinihaponositus(kval) |  |  | 104 | 82 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 3 RNA [Presence] in Specimen by NAA with probe detection |
| 7256 | -parainfluenssa3virus,nukleiinihaponosoittaminen(kval) |  |  | 835 | 524 | 100% | name | 100 |  |  | N[204];A[25] | POS 3%, NEG 97% |  |  |  |  | Parainfluenza virus 3 RNA [Presence] in Specimen by NAA with probe detection |
| 7257 | -parainfluenssa4virus,nukleiinihaponositus(kval) |  |  | 104 | 82 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with probe detection |
| 7258 | -parainfluenssa4virus,nukleiinihaponosoitus |  |  | 835 | 524 | 100% | name | 100 |  |  | N[208] |  |  |  |  |  | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with probe detection |
| 7259 | -respiratorisetvirukset,nukleiinihaponosoittaminen(kval) |  |  | 855 | 555 | 100% | name | 100 |  |  | N[208] |  |  |  |  |  | Respiratory viral panel - Specimen by NAA with probe detection |
| 7260 | -rino-/enterovirus,nukleiinihappo(kval) |  |  | 346 | 278 | 100% | name | 100 |  |  | A[36] | NEG 89% |  |  |  |  | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7261 | -rino/enterovirus,nukleiinihappo |  |  | 919 | 735 | 100% | name | 100 |  |  | A[53] | NEG 94% |  |  |  |  | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7262 | adenovirus,nukleiinihaponosoitus |  |  | 217 | 197 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 7263 | adenovirus,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 7264 | adenovirusnukleiinihaponosoitusosatutk |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 7265 | bakteeri,nukleiinihaponosoittaminen(kval) |  |  | 251 | 186 | 100% | name | 100 |  |  | A[56] |  |  |  |  |  | Bacteria DNA [Presence] in Specimen by NAA with probe detection |
| 7266 | bokavirus,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 127 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection |
| 7267 | coronavirus229e,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection |
| 7268 | coronavirushku1,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection |
| 7269 | coronavirusnl63,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection |
| 7270 | coronavirusoc43,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection |
| 7271 | covid-19,influenssaajab,rs-virus,nukleiinihaponosoitus |  |  | 4235 | 2359 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) and Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection |
| 7272 | influenssaa,nukleiinihaponosoitus(kval) |  |  | 542 | 424 | 100% | name | 100 |  |  | A[42] | NEG 92% |  |  |  |  | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection |
| 7273 | influenzaavirus,nukleiinihappoosoitus |  |  | 1300 | 733 | 100% | name | 100 |  |  |  | NEG 94% |  |  |  |  | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection |
| 7274 | influenzabvirus,nukleiinihappoosoitus |  |  | 1300 | 733 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection |
| 7275 | inluenssab-virus,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 379 | 256 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection |
| 7276 | koronavirus229e,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 127 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection |
| 7277 | koronavirushku1,nukleiinihaponosoittaminen,osatutkimus |  |  | 127 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection |
| 7278 | koronavirushku1,nukleiinihaponosoitus(pcr) |  |  | 387 | 321 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection |
| 7279 | koronavirusnl63,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 127 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection |
| 7280 | koronavirusoc43,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 127 | 104 | 100% | name | 100 |  |  |  | NEG 94% |  |  |  |  | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection |
| 7281 | mers-koronavirus,nukleiinihaponosoitus(pcr) |  |  | 388 | 322 | 100% | name | 100 |  |  |  |  |  |  |  |  | Middle East respiratory syndrome coronavirus RNA [Presence] in Specimen by NAA with probe detection |
| 7282 | metapneumovirus,nukleiinihaponosoitus |  |  | 422 | 348 | 100% | name | 100 |  |  | A[11] | NEG 96% |  |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7283 | metapneumovirus,nukleiinihaponosoitus(pcr)osatutk8340 |  |  | 109 | 91 | 100% | name | 100 |  |  |  | NEG 94% |  |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7284 | metapneumovirus,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7285 | np-rino-entero-rs-virus,nukleiinihaponosoitus(kval) |  |  | 221 | 180 | 100% | name | 100 |  |  | N[41] |  |  |  |  |  | Rhinovirus+Enterovirus and Respiratory syncytial virus RNA panel - Nasopharynx by NAA with probe detection |
| 7286 | parainfluenssavirus1,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 109 | 91 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 1 RNA [Presence] in Specimen by NAA with probe detection |
| 7287 | parainfluenssavirus2,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 109 | 91 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 2 RNA [Presence] in Specimen by NAA with probe detection |
| 7288 | parainfluenssavirus3,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 109 | 91 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 3 RNA [Presence] in Specimen by NAA with probe detection |
| 7289 | parainfluenssavirus4,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 109 | 91 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with probe detection |
| 7290 | parainfluenza1,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 1 RNA [Presence] in Specimen by NAA with probe detection |
| 7291 | parainfluenza2,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 2 RNA [Presence] in Specimen by NAA with probe detection |
| 7292 | parainfluenzavirus3,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Parainfluenza virus 3 RNA [Presence] in Specimen by NAA with probe detection |
| 7293 | respiratorisetmikrobit,nukleiinihaponosoittaminen(kval) |  |  | 129 | 106 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory pathogens DNA and RNA panel - Specimen by NAA with probe detection |
| 7294 | rhinovirus/enterovirus,nukleiinihaponosoitus(kval),osatutkimus |  |  | 127 | 104 | 100% | name | 100 |  |  | A[8] | NEG 86% |  |  |  |  | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7295 | rino7enterovirus,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  | NEG 90% |  |  |  |  | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7296 | rinovirus/enterovirus,nukleiinihaponosoitus(pcr) |  |  | 387 | 321 | 100% | name | 100 |  |  | A[39] | NEG 89% |  |  |  |  | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7297 | rotavirusnukleiinihaponosoitusosatutk |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Rotavirus RNA [Presence] in Specimen by NAA with probe detection |
| 7298 | sapovirusnukleiinihaponosoitusosatutk |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sapovirus RNA [Presence] in Specimen by NAA with probe detection |

