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
Here is group 281.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40757494 | Bilirubin.total [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 494,300 |
| 3006140 | Bilirubin.total [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 4,943,730 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 1.000 | 613,875,770 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 1.000 | 0 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 255,264,390 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 1.000 | 11,820,360 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 2,402,890 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 282,512,310 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 4,832,210 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 118,510 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3044254 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.992 | 666,060 |
| 3005156 | Respiratory syncytial virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.973 | 59,790 |
| 37021152 | Respiratory syncytial virus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.973 | 1,529,540 |
| 36203323 | Respiratory syncytial virus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.971 | 263,600 |
| 46235782 | Bilirubin.total [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.970 | 0 |
| 1091042 | Respiratory syncytial virus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.970 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 1176171 | Respiratory syncytial virus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3020426 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.963 | 59,180 |
| 648689 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.961 | 0 |
| 21492988 | Influenza virus A Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.958 | 42,890 |
| 3965617 | Respiratory syncytial virus A RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 3000108 | Respiratory syncytial virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 59,780 |
| 43534059 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Rapid immunoassay | LOINC | TRUE |  | 0.951 | 1,340 |
| 1091048 | Respiratory syncytial virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 0 |
| 648025 | Respiratory syncytial virus Ag [Presence] in Nose by Rapid immunoassay | LOINC | FALSE |  | 0.938 | 0 |
| 3028459 | Influenza virus A Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.935 | 19,620 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.930 | 15,420 |
| 40771500 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.926 | 1,320 |
| 3005444 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.920 | 459,470 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.917 | 153,493,630 |
| 3023609 | Respiratory syncytial virus Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.916 | 0 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.915 | 16,700 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 1,283,810 |
| 3031579 | Sodium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.914 | 229,070 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 23,396,520 |
| 1616780 | Bilirubin.total [Moles/volume] in Capillary blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.907 | 102,780 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.907 | 880,220 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.906 | 2,658,390 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 143,776,910 |
| 1175191 | Bilirubin.total [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3012646 | Influenza virus A+B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.905 | 3,750 |
| 1175183 | Bilirubin.total [Moles/volume] in Arterial blood | LOINC | TRUE | umol/L | 0.905 | 0 |
| 3031219 | Potassium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.905 | 228,640 |
| 3024128 | Bilirubin.total [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 239,247,560 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 836,870 |
| 3036768 | Bilirubin.total [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.902 | 381,120 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.902 | 4,651,140 |
| 3024400 | Influenza virus A Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.902 | 749,210 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.902 | 1,878,280 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.901 | 142,440,150 |
| 3046524 | Influenza virus A Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.901 | 59,320 |
| 36304759 | Respiratory syncytial virus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.901 | 0 |
| 3002523 | Influenza virus A Ag [Presence] in Specimen | LOINC | TRUE |  | 0.900 | 48,790 |
| 36304868 | Influenza virus A Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.899 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 3028833 | Bilirubin.total [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.895 | 5,693,580 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.894 | 7,220 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3027995 | Electrolytes 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.894 | 23,910 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 40762125 | Lactate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.893 | 489,350 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 1,900 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 1,335,220 |
| 3026784 | Influenza virus A Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.891 | 14,930 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.890 | 28,332,170 |
| 3032917 | Immature eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 3,885,950 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 43054998 | Influenza virus A+B Ag [Presence] in Nose by Rapid immunoassay | LOINC | TRUE |  | 0.884 | 4,370 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.882 | 544,310 |
| 3966445 | Human papilloma virus cytology and high-risk genotypes panel - Cervix | LOINC | TRUE |  | 0.882 | 0 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.881 | 3,680,570 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3047225 | Influenza virus A Ag [Presence] in Nose by Immunoassay | LOINC | TRUE |  | 0.880 | 10,200 |
| 3012310 | Bilirubin.total [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.880 | 0 |
| 3005772 | Bilirubin.conjugated [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.879 | 14,420 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 46236091 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.878 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.877 | 0 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 0.877 | 197,850 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.875 | 237,200 |
| 40759053 | Lactate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3020768 | Bilirubin.delta [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.873 | 0 |
| 3033521 | Obstetric 1996 panel - Serum and Blood | LOINC | TRUE |  | 0.873 | 11,350 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 649466 | Bilirubin.total [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.872 | 0 |
| 3019907 | Respiratory syncytial virus Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.871 | 0 |
| 44787047 | Eosinophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.871 | 0 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 4339534 | Obstetric panel | SNOMED | TRUE |  | 0.868 | 0 |
| 3028638 | Bilirubin.direct [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.868 | 334,670 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.868 | 144,830 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 3035132 | Ketones [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.866 | 233,350 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.866 | 1,185,480 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.864 | 1,890 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.861 | 375,926,800 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.861 | 13,205,110 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3026514 | Neutrophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.860 | 36,630 |
| 647477 | Ketones [Measurement] in Urine | LOINC | FALSE |  | 0.858 | 0 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.857 | 15,180,960 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 42868673 | Bilirubin.total [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.854 | 110,680 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.854 | 18,073,290 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.853 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.852 | 20,710 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3003556 | Acetoacetate [Presence] in Urine | LOINC | TRUE |  | 0.852 | 0 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.848 | 108,200 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 5,898,250 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.847 | 25,700 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.846 | 252,239,060 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.845 | 2,670 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 3032072 | Eosinophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.836 | 1,110 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.834 | 6,710 |
| 3019518 | Acetone [Presence] in Urine | LOINC | TRUE |  | 0.833 | 39,870 |
| 3032459 | Ketones [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.831 | 3,753,420 |
| 3001019 | Free T4 and TSH panel - Serum or Plasma | LOINC | TRUE |  | 0.827 | 926,070 |
| 46234839 | Creatinine [Moles/volume] in Vitreous fluid | LOINC | TRUE | umol/L | 0.826 | 0 |
| 3023858 | Phenylketones [Presence] in Urine | LOINC | TRUE |  | 0.822 | 0 |
| 36305197 | Thyroglobulin and thyroperoxidase Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.817 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.813 | 0 |
| 3033110 | Human papilloma virus high and Low risk DNA panel - Cervix | LOINC | TRUE |  | 0.811 | 2,410 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.808 | 76,920 |
| 40760890 | Thyroglobulin and Thyroglobulin Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.804 | 45,150 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.802 | 0 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.801 | 5,911,060 |
| 1175900 | Thyroxine and Thyroxine.free panel - Serum or Plasma | LOINC | TRUE |  | 0.800 | 0 |
| 1175464 | Levothyroxine absorption panel - Serum or Plasma | LOINC | TRUE |  | 0.799 | 0 |
| 43020943 | Fetal chromosomal abnormality screening | SNOMED | TRUE |  | 0.795 | 8,950 |
| 3015002 | Electrolytes 3 panel - Urine | LOINC | TRUE |  | 0.792 | 237,680 |
| 46257465 | Fetal chromosomal aneuploidy (eg, trisomy 21, monosomy X) genomic sequence analysis panel, circulating cell-free fetal DNA in maternal blood, must include analysis of chromosomes 13, 18, and 21 | CPT4 | TRUE |  | 0.790 | 1,998,680 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.788 | 0 |
| 3013885 | Electrolytes 3 panel - Body fluid | LOINC | TRUE |  | 0.786 | 0 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.783 | 655,680 |
| 3044023 | Electrolytes 1998 and Venous pH panel - Serum or Plasma + Blood venous | LOINC | TRUE |  | 0.782 | 0 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.781 | 0 |
| 40765090 | Chromosome analysis panel - Blood from Fetus by G-banded | LOINC | TRUE |  | 0.780 | 0 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.777 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.776 | 0 |
| 36031337 | Human papilloma virus high-risk genotypes panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.772 | 0 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 136,230 |
| 3039047 | Heavy metals panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 42528602 | Human papilloma virus 16 and 18+45 E6+E7 mRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.767 | 0 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.760 | 0 |
| 3029867 | Triple bolus stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.753 | 0 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.753 | 0 |
| 3034112 | Fetal cell screen [Interpretation] in Blood | LOINC | TRUE |  | 0.753 | 13,630 |
| 46235449 | Electrolytes 3 panel - 24 hour Urine | LOINC | TRUE |  | 0.747 | 0 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.742 | 0 |
| 46236725 | Fetal Chromosome 21 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.740 | 0 |
| 4016801 | Fetal cell screen | SNOMED | TRUE |  | 0.739 | 0 |
| 4066848 | Electrolytes measurement, serum | SNOMED | TRUE |  | 0.739 | 0 |
| 3011312 | Electrolytes 3 panel - Stool | LOINC | TRUE |  | 0.738 | 1,630 |
| 3965356 | Somatotropin post insulin stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.735 | 0 |
| 46235498 | Fetal Chromosome 13+18+21+X+Y aneuploidy [Presence] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.731 | 66,720 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.731 | 44,370 |
| 3043090 | Cervical AndOr vaginal cytology study | LOINC | TRUE |  | 0.730 | 140,080 |
| 21491978 | Prolactin isoforms panel - Serum or Plasma | LOINC | TRUE |  | 0.729 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.729 | 684,850 |
| 3966724 | Phenylalanine and Tyrosine panel - Serum or Plasma | LOINC | TRUE |  | 0.728 | 0 |
| 46236282 | Fetal chromosome 13+18+21+Y aneuploidy [Presence] based on dosage of chromosome-specific cell-free DNA from Maternal plasma | LOINC | TRUE |  | 0.728 | 0 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.725 | 0 |
| 2212094 | Obstetric panel This panel must include the following: Blood count, complete (CBC), automated and automated differential WBC count (85025 or 85027 and 85004) OR Blood count, complete (CBC), automated (85027) and appropriate manual differential WBC coun... | CPT4 | TRUE |  | 0.724 | 4,167,020 |
| 1469700 | Breast cancer molecular subtype in Tissue by Prosigna Nominal | LOINC | TRUE |  | 0.723 | 0 |
| 42628031 | Obstetric panel (includes HIV testing) This panel must include the following: Blood count, complete (CBC), and automated differential WBC count (85025 or 85027 and 85004) OR Blood count, complete (CBC), automated (85027) and appropriate manual differen... | CPT4 | TRUE |  | 0.722 | 2,095,850 |
| 4166727 | Cervical cytology test | SNOMED | TRUE |  | 0.719 | 407,190 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.716 | 7,160 |
| 46257431 | Oncology (breast), mRNA analysis of 58 genes using hybrid capture, on formalin-fixed paraffin-embedded (FFPE) tissue, prognostic algorithm reported as a risk score (Deprecated) | CPT4 | TRUE |  | 0.715 | 0 |
| 3000264 | Human papilloma virus Ag [Presence] in Cervix | LOINC | TRUE |  | 0.714 | 10,910 |
| 1259531 | Human papilloma virus 31+33+52+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.713 | 0 |
| 3031455 | OB ultrasound panel | LOINC | TRUE |  | 0.713 | 0 |
| 36203795 | Cancer pathology panel - Breast cancer specimen by CAP cancer protocols | LOINC | TRUE |  | 0.710 | 0 |
| 42870371 | Human papilloma virus 16 and 18 and 31+33+35+39+45+51+52+56+58+59+66+68 DNA - Cervix | LOINC | TRUE |  | 0.709 | 59,200 |
| 646357 | Human papilloma virus 16 panel - Plasma cell-free DNA | LOINC | FALSE |  | 0.709 | 0 |
| 46234856 | Breast cancer 10-year risk of distant recurrence panel by Prosigna | LOINC | TRUE |  | 0.704 | 0 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.701 | 0 |
| 2721222 | Gene expression profiling panel for use in the management of breast cancer treatment | HCPCS | TRUE |  | 0.699 | 92,790 |
| 40760201 | Antepartum record panel | LOINC | TRUE |  | 0.695 | 0 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.693 | 1,300 |
| 1002387 | ABO and Rh group during infancy panel - Blood | LOINC | TRUE |  | 0.693 | 0 |
| 725102 | Oncology (breast), mRNA gene expression profiling by hybrid capture of 58 genes (50 content and 8 housekeeping), utilizing formalin-fixed paraffin-embedded tissue, algorithm reported as a recurrence risk score | CPT4 | TRUE |  | 0.685 | 2,410 |
| 43533728 | Pathology report preliminary diagnosis [Interpretation] in Specimen | LOINC | TRUE |  | 0.684 | 716,020 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.683 | 0 |
| 3025763 | Microscopic exam [Interpretation] of Tissue fine needle aspirate by Cytology | LOINC | TRUE |  | 0.682 | 2,660 |
| 46236490 | Tumor morphology panel Cancer | LOINC | TRUE |  | 0.681 | 0 |
| 927154 | Oncology (breast), mRNA, gene expression profiling by real-time RT-PCR of 11 genes (7 content and 4 housekeeping), utilizing formalin-fixed paraffin-embedded tissue, algorithms reported as percentage risk for metastatic recurrence and likelihood of ben... | CPT4 | TRUE |  | 0.680 | 7,830 |
| 1259975 | Breast Cancer recurrence risk multigene analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.680 | 0 |
| 3039150 | Biopsy [Interpretation] in Specimen Narrative | LOINC | TRUE |  | 0.668 | 76,070 |
| 40765093 | Chromosome analysis panel - Products of Conception by G-banded | LOINC | TRUE |  | 0.655 | 0 |
| 46237006 | Karyotype [Identifier] in Products of Conception Nominal | LOINC | TRUE |  | 0.650 | 0 |
| 1617280 | Sex [Type] in Products of Conception by Molecular genetics method | LOINC | TRUE |  | 0.650 | 0 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.646 | 0 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.643 | 0 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.641 | 17,650 |
| 4183583 | Histochemical stain with frozen section | SNOMED | TRUE |  | 0.641 | 0 |
| 3027275 | Pathology report comments [Interpretation] Narrative | LOINC | TRUE |  | 0.628 | 10,175,810 |
| 3030243 | Pathologist interpretation of Specimen tests | LOINC | TRUE |  | 0.627 | 80,820 |
| 1616849 | Chromosome analysis in Products of Conception by Microarray | LOINC | TRUE |  | 0.627 | 0 |
| 40768796 | Uterus Pathology biopsy report | LOINC | TRUE |  | 0.627 | 0 |
| 40765106 | Diagnostic impression [Interpretation] in Specimen Narrative | LOINC | TRUE |  | 0.626 | 115,300 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12039 | -influenssaavirusantigeeni,vieritutkimus |  |  | 118 | 108 | 100% | name | 100 |  |  |  | NEG 86% |  |  |  |  | Influenza virus A Ag [Presence] in Respiratory specimen by Rapid immunoassay |
| 12040 | -kalium,vieritutkimus | mmol/l | mmol/l | 142 | 123 | 100% | name+unit+values | 0 | [3.5, 3.6, 3.8, 3.8, 4, 4.1, 4.1, 4.3, 4.6] |  | A[9] |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 12041 | -kreatiniini,vieritutkimus | umol/l | umol/l | 142 | 123 | 100% | name+unit+values | 0 | [60, 67, 74, 81, 90, 100, 109, 119, 137] |  | A[65] |  |  |  |  |  | Creatinine [Moles/volume] in Blood |
| 12042 | -natrium,vieritutkimus | mmol/l | mmol/l | 142 | 123 | 100% | name+unit+values | 0 | [135, 136, 138, 139, 139, 140, 141, 142, 142] |  | A[30] |  |  |  |  |  | Sodium [Moles/volume] in Blood |
| 12043 | -respiratorysyncytialvirus,antigeeni,vieritutkimus |  |  | 118 | 108 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory syncytial virus Ag [Presence] in Respiratory specimen by Rapid immunoassay |
| 12044 | b-bil-vt |  |  | 652 | 39 | 93% | name | 100 |  |  |  |  | B -Bilirubiini, vieritutkimus |  | Blood |  | Bilirubin.total [Moles/volume] in Blood |
| 12045 | b-eosinofiilit,b-diffiosatutkimus | e9/l | e9/l | 971 | 566 | 96% | name+unit+values | 0 | [0.05, 0.09, 0.12, 0.15, 0.18, 0.21, 0.25, 0.31, 0.41] | AF[0.01,0.4] AM[0.01,0.4] | N[397];A[101] |  |  |  | Blood |  | Eosinophils [#/volume] in Blood |
| 12046 | b-k-vt | mmol/l | mmol/l | 26997 | 4008 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4.1, 4.2, 4.3, 4.5, 4.8] | AF[3.3,4.9] AM[3.3,4.9] MF[3.3,4.9] MM[3.3,4.9] | N[24050];H[2165] |  | B -Kalium, vieritutkimus |  | Blood |  | Potassium [Moles/volume] in Blood |
| 12047 | b-kalium,vieritutkimus | mmol/l | mmol/l | 445 | 266 | 100% | name+unit+values | 0 | [3.4, 3.7, 3.8, 3.9, 4.1, 4.2, 4.3, 4.5, 4.9] |  | A[59] |  |  |  | Blood |  | Potassium [Moles/volume] in Blood |
| 12048 | b-krea-vt | mmol/l | mmol/l | 155 | 114 | 9% | name+unit+values | 0 | [56, 62, 71, 79, 85, 89, 96, 114, 144] | AF[50,90] AM[60,100] | N[93];L[13];H[49] |  | B -Kreatiniini, vieritutkimus |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 12049 | b-krea-vt | umol/l | umol/l | 1513 | 1091 | 90% | name+unit+values | 0 | [56, 63, 69, 75, 82, 89, 100, 119, 162] |  | N[912];L[108];H[493] |  | B -Kreatiniini, vieritutkimus |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 12050 | b-laktaatti,vieritutkimus | mmol/l | mmol/l | 474 | 278 | 100% | name+unit+values | 0 | [0.8, 0.9, 1, 1.2, 1.3, 1.5, 1.8, 2.2, 2.9] | AF[0.5,1.7] AM[0.5,1.7] | N[29];A[81];H[10] |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 12051 | b-na-vt | mmol/l | mmol/l | 27007 | 4011 | 100% | name+unit+values | 0 | [131, 135, 136, 137, 139, 139, 141, 142, 144] | AF[137,145] AM[137,145] MM[137,145] | N[16728];L[8760] |  | B -Natrium, vieritutkimus |  | Blood |  | Sodium [Moles/volume] in Blood |
| 12052 | b-natrium,vieritutkimus | mmol/l | mmol/l | 448 | 265 | 100% | name+unit+values | 0 | [132, 135, 137, 139, 140, 141, 142, 143, 145] |  | A[133] |  |  |  | Blood |  | Sodium [Moles/volume] in Blood |
| 12053 | b-neut-vt | e9/l | e9/l | 247 | 222 | 94% | name+unit+values | 0.4 | [2.8, 3.3, 3.8, 4.5, 5.1, 5.7, 6.4, 7.7, 8.6] |  | N[178] |  | B -Neutrofiilit, vieritutkimus |  | Blood |  | Neutrophils [#/volume] in Blood |
| 12054 | b-neutrofiili,erillistutkimuksena | e9/l | e9/l | 38236 | 5922 | 100% | name+unit+values | 0 | [1.17, 1.78, 2.31, 2.81, 3.36, 4.01, 4.82, 6, 8.33] | AF[1.5,6.7] AM[1.5,6.7] | N[26230];A[11741] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 12055 | b-neutrofiili,erillistutkimuksena |  |  | 140 | 94 | 0% | name | 100 |  | AF[1.5,6.7] |  |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 12056 | b-neutrofiilit,b-diffiosatutkimus | e9/l | e9/l | 1017 | 600 | 100% | name+unit+values | 0 | [1.9, 2.5, 2.9, 3.4, 3.7, 4.2, 4.8, 5.5, 6.7] | AF[1.6,6.3] AM[1.6,6.3] | N[406];A[176] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 12057 | b-neutrofiilit,erillistutkimuksena | e9/l | e9/l | 1651 | 589 | 95% | name+unit+values | 0 | [2.08, 2.62, 3.1, 3.44, 3.76, 4.26, 4.86, 5.56, 7.25] | AF[1.5,6.7] AM[1.5,6.7] | N[728];A[256] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 12058 | b-neutrofiilit,vieritutkimus |  |  | 200 | 168 | 100% | name+values | 0.5 | [2.7, 3.3, 4, 4.9, 6.1, 7.1, 8.8, 10.2, 14.2] |  |  |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 12059 | b-neutrofiiliterillistutkimuksena | e9/l | e9/l | 564 | 153 | 53% | name+unit+values | 0 | [1.83, 2.43, 2.88, 3.3, 3.64, 4.11, 4.71, 5.55, 7.08] |  | N[269];A[108] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 12060 | b-neutrofiiliterillistutkimuksena |  |  | 508 | 288 | 47% | name+values | 0.79 | [1.86, 2.49, 2.95, 3.33, 3.76, 4.26, 4.82, 5.59, 6.72] | AF[1.5,6.7] | N[425];A[83] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 12061 | b-non-invasiivinenprenataalitutkimus,seulonta |  |  | 1324 | 1220 | 100% | name | 100 |  |  | N[142];A[41] | POS <1% |  |  | Blood |  | Fetal chromosome aneuploidy screening panel - Blood |
| 12062 | b-perusverenkuva,minidiff,vieritutkimus |  |  | 198 | 185 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC W Auto Differential panel - Blood |
| 12063 | hpv+nestepapa,refleksitutkimus |  |  | 969 | 951 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papillomavirus and Cervical cytology panel - Cervix |
| 12064 | kemianerikoistutkimukset |  |  | 130 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 12065 | kreatiniini,pikatutkimus |  |  | 313 | 155 | 100% | name+values | 16.93 | [56, 62, 66, 71, 76, 82, 91, 105, 123] |  | L[16];H[63] |  |  |  |  |  | Creatinine [Moles/volume] in Blood |
| 12066 | kreatiniiniverestä,vieritutkimuksena |  |  | 104 | 84 | 100% | name+values | 2.88 | [54, 67, 70, 77, 87, 96, 114, 138, 173] |  | N[13] |  |  |  |  |  | Creatinine [Moles/volume] in Blood |
| 12067 | l-neutrofiilit-osuus,vieritutkimus | % | % | 193 | 181 | 100% | name+unit+values | 0 | [51, 55, 60, 64, 67, 69, 71, 75, 79] | AF[40,75] | N[154] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 12068 | mikrobiologianerikoistutkimuk |  |  | 139 | 112 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 12069 | nestearvot,pikatutkimus |  |  | 263 | 155 | 100% | name | 100 |  |  |  |  |  |  |  |  | Electrolytes panel - Blood |
| 12070 | neuvola1,äitiysneuvolatutkimukset |  |  | 414 | 338 | 100% | name | 100 |  |  | N[108] |  |  |  |  |  | Obstetric panel - Serum and Blood |
| 12071 | non-invasiivinenprenataalitutkimus,seulonta |  |  | 380 | 332 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fetal chromosome aneuploidy screening panel - Blood |
| 12072 | p-bil-vt | umol/l | umol/l | 697 | 139 | 5% | name+unit+values | 0 | [21, 23, 26, 29, 34, 40, 50, 65, 103] | AM[,20] | N[41];H[656] |  |  | Bilirubiini, vieritutkimus | Plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 12073 | p-bil-vt |  |  | 12296 | 4791 | 95% | name | 100 |  | AF[,20] AM[,20] MF[,20] MM[,20] | N[7701] | BELOW 100% |  | Bilirubiini, vieritutkimus | Plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 12074 | p-k-vt | 1 | 1 | 1467 | 762 | 40% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.8, 3.9, 4, 4.2, 4.3, 4.5] | AF[3.5,4.8] AM[3.5,4.8] | N[344];A[171] |  |  | Kalium, vieritutkimus | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 12075 | p-k-vt | mmol/l | mmol/l | 2213 | 1106 | 60% | name+unit+values | 0.05 | [3.4, 3.6, 3.8, 3.9, 4, 4, 4.2, 4.3, 4.5] | AF[3.5,4.8] AM[3.5,4.8] | N[157];A[256] |  |  | Kalium, vieritutkimus | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 12076 | p-kalium,vieritutkimus | mmol/l | mmol/l | 292 | 171 | 75% | name+unit+values | 0 | [3.5, 3.6, 3.8, 3.9, 4, 4.2, 4.3, 4.4, 4.8] | AF[3.5,4.8] AM[3.5,4.8] | N[169];A[41] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 12077 | p-krea-vt | umol/l | umol/l | 2816 | 1388 | 76% | name+unit+values | 0 | [50, 58, 64, 69, 75, 82, 91, 104, 137] |  | N[127];A[542] |  |  | Kreatiniini, vieritutkimus | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 12078 | p-krea-vt |  |  | 776 | 332 | 21% | name+values | 3.35 | [53, 61, 70, 77, 84, 93, 105, 122, 153] | AF[50,90] AM[60,100] | N[167];A[257] | BELOW 1% |  | Kreatiniini, vieritutkimus | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 12079 | p-kreatiniini,pikatutkimus | umol/l | umol/l | 192 | 158 | 100% | name+unit+values | 0 | [62, 68, 75, 80, 86, 91, 95, 103, 121] |  | N[119];A[8];H[53] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 12080 | p-kreatiniini,vieritutkimus | umol/l | umol/l | 253 | 150 | 77% | name+unit+values | 0 | [50, 59, 65, 70, 78, 86, 99, 124, 158] | AF[50,90] AM[60,100] | N[114];A[85];H[16] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 12081 | p-na-vt | mmol/l | mmol/l | 2863 | 1393 | 78% | name+unit+values | 0.03 | [134, 137, 138, 139, 140, 141, 142, 143, 144] | AF[137,144] AM[137,144] | N[130];A[698] |  |  | Natrium, vieritutkimus | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 12082 | p-na-vt |  |  | 767 | 323 | 21% | name+values | 1.56 | [132, 135, 136, 138, 139, 140, 141, 142, 144] | AF[137,144] AM[137,144] | N[262];A[189] |  |  | Natrium, vieritutkimus | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 12083 | p-natrium,vieritutkimus | mmol/l | mmol/l | 308 | 176 | 79% | name+unit+values | 0 | [131, 135, 138, 139, 140, 141, 142, 143, 144] | AF[137,144] AM[137,144] | N[131];A[82];L[18] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 12084 | p-nestearvot,pikatutkimus |  |  | 192 | 159 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Electrolytes panel - Serum or Plasma |
| 12085 | p-nestearvot,vieritutkimus |  |  | 452 | 316 | 100% | name | 95.35 |  |  | N[177] |  |  |  | Plasma |  | Electrolytes panel - Serum or Plasma |
| 12086 | rsvnhom10,vieritutkimus |  |  | 400 | 381 | 100% | name | 100 |  |  |  | NEG 96% |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 12087 | ts-abortti |  |  | 341 | 325 | 100% | name | 100 |  |  | N[52] |  | Ts-Aborttikudoksen dissektiotutkimus |  | Tissue |  | Surgical pathology [Interpretation] in Products of conception |
| 12088 | ts-padpika |  |  | 8358 | 6912 | 100% | name | 100 |  |  | N[1354];A[24];AA[737] |  | Ts-Kudoksen pikaleiketutkimus |  | Tissue |  | Surgical pathology [Interpretation] in Tissue by Frozen section |
| 12089 | ts-rintasyövänennustekijätutkimus |  |  | 249 | 229 | 100% | name | 100 |  |  | N[52] |  |  |  | Tissue |  | Breast cancer prognostic panel - Tissue |
| 12090 | tyreotropiinirefleksointitutkimus |  |  | 2354 | 2038 | 100% | name | 100 |  |  | N[2354] |  |  |  |  |  | Thyrotropin reflex panel - Serum or Plasma |
| 12091 | u-ketoaineet,vieritutkimus |  |  | 358 | 301 | 100% | name | 94.97 |  |  |  | POS 9%, NEG 66% |  |  | Urine |  | Ketones [Presence] in Urine |
| 12092 | vb-k-vt |  |  | 378 | 299 | 100% | name+values | 0 | [3.4, 3.6, 3.8, 3.9, 4, 4.1, 4.3, 4.4, 4.6] |  |  |  |  | Kalium, vieritutkimus | Venous blood |  | Potassium [Moles/volume] in Venous blood |
| 12093 | vb-krea-vt |  |  | 123 | 105 | 100% | name+values | 0 | [60, 65, 71, 78, 81, 89, 99, 110, 131] |  |  |  |  | Kreatiniini, vieritutkimus | Venous blood |  | Creatinine [Moles/volume] in Venous blood |
| 12094 | vb-na-vt |  |  | 379 | 301 | 100% | name+values | 0 | [131, 135, 136, 138, 139, 139, 140, 141, 142] |  |  |  |  | Natrium, vieritutkimus | Venous blood |  | Sodium [Moles/volume] in Venous blood |

