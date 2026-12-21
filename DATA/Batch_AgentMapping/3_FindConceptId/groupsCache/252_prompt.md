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
Here is group 252.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3027946 | Carbon dioxide [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 30,284,470 |
| 3013290 | Carbon dioxide [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 1.000 | 14,704,950 |
| 3023024 | Carbon dioxide [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 1.000 | 1,363,370 |
| 3003932 | Carbon dioxide [Partial pressure] in Arterial cord blood | LOINC | TRUE | mm[Hg] | 1.000 | 103,860 |
| 3021447 | Carbon dioxide [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 1,584,440 |
| 1616989 | Carbon dioxide [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 0 |
| 3007696 | Carbon dioxide [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 1.000 | 149,390 |
| 3021706 | Oxygen [Partial pressure] in Arterial cord blood | LOINC | TRUE | mm[Hg] | 1.000 | 151,370 |
| 1616654 | Oxygen [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 0 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 3,880,820 |
| 3026677 | Oxygen [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 1.000 | 117,690 |
| 3028653 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 1.000 | 4,826,990 |
| 3010517 | Carboxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 1.000 | 328,480 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 30,240,600 |
| 3027315 | Oxygen [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 1.000 | 2,596,140 |
| 3028626 | Oxygen [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 1.000 | 682,270 |
| 1616373 | Oxygen saturation in Central venous blood | LOINC | TRUE | % | 1.000 | 0 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 1.000 | 52,179,580 |
| 3021901 | Oxygen saturation in Capillary blood | LOINC | TRUE |  | 1.000 | 682,180 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 1.000 | 3,100,570 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 1.000 | 2,836,020,740 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 1.000 | 682,320 |
| 3011972 | Carbon dioxide [Partial pressure] in Cord blood | LOINC | TRUE | mm[Hg] | 0.949 | 86,160 |
| 3023081 | Carboxyhemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.946 | 1,158,940 |
| 3028646 | Oxygen [Partial pressure] in Cord blood | LOINC | TRUE | mm[Hg] | 0.942 | 111,720 |
| 36305056 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.927 | 0 |
| 1616670 | Carboxyhemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.923 | 0 |
| 3021513 | Carbon dioxide [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.921 | 278,560 |
| 3034030 | Carboxyhemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 0.912 | 11,410 |
| 3024317 | Carboxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.911 | 4,530 |
| 1617445 | Oxygen content in Central venous blood | LOINC | TRUE | mol/L | 0.909 | 0 |
| 40762499 | Oxygen saturation in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.907 | 430,503,000 |
| 40766251 | Carboxyhemoglobin/Hemoglobin.total in Venous cord blood | LOINC | TRUE | % | 0.907 | 0 |
| 40762366 | Oxygen capacity [Volume Fraction] in Arterial blood | LOINC | TRUE | % | 0.906 | 98,620 |
| 40766250 | Carboxyhemoglobin/Hemoglobin.total in Arterial cord blood | LOINC | TRUE | % | 0.903 | 0 |
| 3038071 | Oxygen [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.898 | 416,130 |
| 3029246 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.896 | 0 |
| 3027480 | Carbon dioxide [Partial pressure] in Body fluid | LOINC | TRUE | mm[Hg] | 0.895 | 1,440 |
| 3032759 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.893 | 19,920 |
| 42869639 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Venous blood | LOINC | TRUE |  | 0.892 | 0 |
| 42869644 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE |  | 0.883 | 0 |
| 40483539 | Capillary oxygen saturation | SNOMED | TRUE |  | 0.879 | 0 |
| 3004097 | Oxygen content in Capillary blood | LOINC | TRUE | mol/L | 0.878 | 29,550 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.878 | 1,080,290 |
| 3010251 | Oxygen [Partial pressure] in Body fluid | LOINC | TRUE | mm[Hg] | 0.874 | 0 |
| 3029797 | Carbon dioxide [Partial pressure] in Capillary blood by Transcutaneous CO2 monitor | LOINC | TRUE |  | 0.874 | 0 |
| 3002142 | Oxygen [Partial pressure] in Gas | LOINC | TRUE | mm[Hg] | 0.874 | 0 |
| 3001938 | Carbon dioxide [Partial pressure] (8 hour minimum) in Capillary blood | LOINC | TRUE |  | 0.874 | 0 |
| 44806429 | Partial pressure of oxygen in umbilical cord venous blood | SNOMED | TRUE |  | 0.873 | 0 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.873 | 32,190 |
| 1616289 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.872 | 0 |
| 3025516 | Carbon dioxide [Partial pressure] in Capillary blood --pre XXX treatment | LOINC | TRUE |  | 0.871 | 0 |
| 3013932 | Carbon dioxide [Partial pressure] in Blood Postductal | LOINC | TRUE |  | 0.870 | 0 |
| 21490848 | Carbon dioxide [Partial pressure] in Pulmonary artery | LOINC | TRUE |  | 0.869 | 0 |
| 3053227 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Cord blood | LOINC | TRUE | mm[Hg] | 0.869 | 0 |
| 3036839 | Oxygen [Partial pressure] in Capillary blood --pre treatment | LOINC | TRUE |  | 0.867 | 0 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.865 | 2,069,150 |
| 3003892 | Carbon dioxide [Partial pressure] in Capillary blood --pre bronchodilation | LOINC | TRUE |  | 0.865 | 0 |
| 3014204 | Oxygen saturation in Venous cord blood | LOINC | TRUE | % | 0.861 | 104,540 |
| 3034758 | Carbon dioxide [Partial pressure] in Blood Preductal | LOINC | TRUE |  | 0.859 | 0 |
| 42537408 | Partial pressure of carbon dioxide in umbilical cord venous blood | SNOMED | TRUE |  | 0.858 | 0 |
| 42869642 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial cord blood | LOINC | TRUE |  | 0.857 | 0 |
| 3033254 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.855 | 13,990 |
| 3030441 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.853 | 22,460 |
| 3035968 | Oxygen [Partial pressure] in Capillary blood --post treatment | LOINC | TRUE |  | 0.850 | 0 |
| 42869640 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE |  | 0.849 | 0 |
| 42869606 | Oxygen saturation [Pure mass fraction] in Capillary blood | LOINC | TRUE | % | 0.848 | 1,070 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.846 | 417,580 |
| 3030327 | pH of Capillary blood from Fetus | LOINC | TRUE | [pH] | 0.845 | 0 |
| 3017553 | Oxygen [Partial pressure] (8 hour minimum) in Capillary blood | LOINC | TRUE |  | 0.844 | 0 |
| 3014295 | Oxygen saturation in Arterial cord blood | LOINC | TRUE | % | 0.841 | 248,660 |
| 3018465 | Oxygen saturation in Mixed venous blood | LOINC | TRUE |  | 0.841 | 2,218,670 |
| 3041290 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.839 | 404,140 |
| 3045156 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.838 | 3,062,850 |
| 4048220 | Blood oxygen pressure | SNOMED | TRUE |  | 0.837 | 0 |
| 40483108 | Venous oxygen saturation | SNOMED | TRUE |  | 0.836 | 0 |
| 37175121 | PO2 (partial pressure of oxygen) in arterial blood | SNOMED | TRUE |  | 0.835 | 0 |
| 40483579 | Arterial oxygen saturation | SNOMED | TRUE |  | 0.835 | 140,470 |
| 3021002 | Oxygen [Partial pressure] in Inhaled gas | LOINC | TRUE | mm[Hg] | 0.834 | 0 |
| 3044904 | Oxygen content in Blood | LOINC | TRUE | mol/L | 0.833 | 655,970 |
| 42869602 | Oxygen saturation [Pure mass fraction] in Venous cord blood | LOINC | TRUE | % | 0.833 | 0 |
| 3016798 | Oxygen [Partial pressure] saturation adjusted to 0.5 in Venous blood | LOINC | TRUE | mm[Hg] | 0.829 | 187,720 |
| 3052598 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Cord blood | LOINC | TRUE | mm[Hg] | 0.828 | 0 |
| 1617274 | Carbon dioxide, total [Moles/volume] in Central venous blood | LOINC | TRUE | mmol/L | 0.820 | 0 |
| 1616855 | Fractional oxyhemoglobin in Central venous blood | LOINC | TRUE | % | 0.819 | 0 |
| 3019230 | Fractional oxyhemoglobin in Venous blood | LOINC | TRUE | % | 0.814 | 855,820 |
| 1617238 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.814 | 0 |
| 42869601 | Oxygen saturation [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.812 | 0 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.808 | 3,170,000 |
| 3040135 | pH of Capillary blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.804 | 0 |
| 3022806 | Fractional oxyhemoglobin in Capillary blood | LOINC | TRUE | % | 0.804 | 50,250 |
| 4095045 | Capillary oxygen saturation measurement | SNOMED | TRUE |  | 0.801 | 7,127,730 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.799 | 232,970 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.799 | 3,403,090 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.797 | 544,310 |
| 37017020 | Central venous oxygenation saturation | SNOMED | TRUE |  | 0.793 | 0 |
| 3039986 | Oxygen saturation Calculated from oxygen partial pressure in Capillary blood | LOINC | TRUE | % | 0.793 | 544,030 |
| 3014007 | Fractional oxyhemoglobin in Arterial blood | LOINC | TRUE | % | 0.792 | 6,721,360 |
| 4160052 | Capillary oxygen content | SNOMED | TRUE |  | 0.790 | 0 |
| 40767503 | Oxygen content in Capillary blood by calculation | LOINC | TRUE | % | 0.788 | 0 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.788 | 55,160 |
| 42869587 | Hematocrit [Pure volume fraction] of Arterial blood by calculation | LOINC | TRUE |  | 0.787 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.787 | 10,283,980 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.786 | 1,537,530 |
| 40762495 | Oxygen capacity [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.785 | 28,970 |
| 4020553 | Oxygen saturation measurement | SNOMED | TRUE |  | 0.780 | 437,480,990 |
| 42869608 | Oxygen saturation [Pure mass fraction] in Blood | LOINC | TRUE | % | 0.779 | 447,350 |
| 42869593 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Capillary blood | LOINC | TRUE |  | 0.778 | 0 |
| 40762508 | Oxygen saturation in Arterial blood by Pulse oximetry --resting | LOINC | TRUE |  | 0.774 | 0 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.774 | 0 |
| 40762501 | Oxygen saturation in Arterial blood by Pulse oximetry --on room air | LOINC | TRUE |  | 0.769 | 0 |
| 40770953 | Oxygen saturation in Cord blood | LOINC | TRUE | % | 0.765 | 4,120 |
| 37159835 | Oxygen saturation (oxygenated haemoglobin/deoxygenated haemoglobin percent) in blood | SNOMED | TRUE |  | 0.764 | 0 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.761 | 409,190 |
| 3022670 | pH of Venous cord blood | LOINC | TRUE | [pH] | 0.757 | 114,270 |
| 3006598 | pH of Arterial cord blood | LOINC | TRUE | [pH] | 0.755 | 1,096,240 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 0.742 | 28,990,570 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10825 | ab-happikyllästeisyys(hemoglobiini) | % | % | 396 | 296 | 98% | name+unit+values | 0 | [85, 89, 91, 93, 95, 96, 97, 98, 99.8] | AF[97,100] AM[97,100] | N[32];A[261];L[13] |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 10826 | ab-happikyllästeisyys(hemoglobiini),eitilattava | % | % | 11655 | 2802 | 100% | name+unit+values | 0 | [94.1, 96.2, 97.1, 98, 98.7, 99, 99, 99.8, 100] | AF[94,98] AM[94,98] | N[1482];A[5159];L[325];H[1785] |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 10827 | ab-happiosapaine | kpa | kpa | 503 | 360 | 99% | name+unit+values | 0 | [6.5, 7.3, 8, 8.6, 9.2, 10.2, 11.1, 12.8, 18.1] | AF[10,13] AM[10,13] | N[27];A[336];L[19];H[6] |  |  |  | Arterial blood |  | Oxygen [Partial pressure] in Arterial blood |
| 10828 | ab-hbo2sat | % | % | 126419 | 27477 | 92% | name+unit+values | 0 | [92, 94.7, 96, 97, 97.7, 98.2, 98.8, 99.2, 99.6] | AF[95,98.5] AM[95,98] MF[97,100] MM[94,98] | N[2188];A[60961];L[6117];H[81];HH[205] |  | aB-Happikyllästeisyys (hemoglobiini) |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 10829 | ab-hbo2sat |  |  | 10975 | 3238 | 8% | name+values | 98.03 | [79.8, 88, 91.4, 93.5, 94.4, 95.3, 96.6, 98, 99] | AF[91.9,98.5] AM[91.9,98.5] MM[91.9,98.5] | N[12];A[5507];L[66] | ABOVE 9% | aB-Happikyllästeisyys (hemoglobiini) |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 10830 | ab-hiilidioksidiosapaine | kpa | kpa | 503 | 360 | 99% | name+unit+values | 0 | [4.2, 4.6, 4.9, 5.1, 5.3, 5.6, 5.8, 6.3, 7] | AF[4.5,6] AM[4.5,6] | N[81];A[193];L[15];H[8] |  |  |  | Arterial blood |  | Carbon dioxide [Partial pressure] in Arterial blood |
| 10831 | ab-hiilimonoksidi-hb | % | % | 4809 | 2139 | 98% | name+unit+values | 0 | [0.4, 0.6, 0.7, 0.8, 0.9, 1.1, 1.2, 1.4, 1.8] | AF[0,3] AM[0,3] | N[3083];A[75] |  |  |  | Arterial blood |  | Carboxyhemoglobin/Hemoglobin.total in Arterial blood |
| 10832 | ab-hiilimonoksidihemoglobiini | % | % | 301 | 151 | 96% | name+unit+values | 0 | [0.3, 0.6, 0.8, 1, 1.2, 1.4, 1.6, 1.9, 2.3] |  |  |  |  |  | Arterial blood |  | Carboxyhemoglobin/Hemoglobin.total in Arterial blood |
| 10833 | ab-o2-sis | % | % | 5629 | 2464 | 84% | name+unit+values | 0 | [11.6, 12.6, 13.5, 14.4, 15.4, 16.3, 17.3, 18.5, 19.9] | AF[18,23] AM[18,23] | N[185];A[2560];L[419] |  | aB-Happisisältö |  | Arterial blood | Content | Oxygen [Volume Fraction] in Arterial blood |
| 10834 | ab-o2-sis | ml/l | ml/l | 413 | 284 | 6% | name+unit+values | 0 | [119, 136, 147, 156, 164, 170, 180, 188, 202] |  | A[204] |  | aB-Happisisältö |  | Arterial blood | Content | Oxygen [Volume Fraction] in Arterial blood |
| 10835 | ab-o2-sis |  |  | 697 | 584 | 10% | name | 100 |  | AF[18,23] AM[18,23] |  |  | aB-Happisisältö |  | Arterial blood | Content | Oxygen [Volume Fraction] in Arterial blood |
| 10836 | ab-pco2 | kpa | kpa | 429283 | 52761 | 98% | name+unit+values | 0 | [4.1, 4.5, 4.7, 5, 5.2, 5.4, 5.6, 5.9, 6.5] | AF[4.5,6] AM[4.5,6] MF[4.6,6] MM[4.6,6] | N[181931];A[51222];L[57712];LL[190];H[49515];HH[1490] |  | aB-Hiilidioksidiosapaine |  | Arterial blood |  | Carbon dioxide [Partial pressure] in Arterial blood |
| 10837 | ab-pco2 |  |  | 10305 | 2806 | 2% | name | 100 |  | AF[4.5,6] AM[4.5,6] MM[4.5,6] | N[50];A[3180] | ABOVE <1% | aB-Hiilidioksidiosapaine |  | Arterial blood |  | Carbon dioxide [Partial pressure] in Arterial blood |
| 10838 | ab-po2 | kpa | kpa | 428650 | 52730 | 98% | name+unit+values | 0 | [8.1, 9.1, 9.9, 10.6, 11.4, 12.5, 13.8, 16.2, 21.6] | AF[9.7,12.7] AM[9.7,12.7] MF[12,14] MM[12,14] | N[105565];A[91960];L[63015];LL[1531];H[121832];HH[387] |  | aB-Happiosapaine |  | Arterial blood |  | Oxygen [Partial pressure] in Arterial blood |
| 10839 | ab-po2 |  |  | 10304 | 2816 | 2% | name | 100 |  | AF[11,13] AM[11,13] MM[11,13] | N[56];A[7019] | BELOW <1% | aB-Happiosapaine |  | Arterial blood |  | Oxygen [Partial pressure] in Arterial blood |
| 10840 | b-happikyllästeisyys(hemoglobiini) | % | % | 107 | 22 | 100% | name+unit | 0 |  |  |  |  |  |  | Blood |  | Oxygen saturation in Blood |
| 10841 | b-happiosapaine | kpa | kpa | 106 | 22 | 100% | name+unit | 0 |  |  |  |  |  |  | Blood |  | Oxygen [Partial pressure] in Blood |
| 10842 | b-hbo2sat | % | % | 382 | 62 | 100% | name+unit+values | 0 | [58.5, 61.7, 64.8, 68.4, 70.7, 73.7, 78.3, 84.6, 94.8] |  |  |  |  | Happikyllästeisyys (hemoglobiini) | Blood |  | Oxygen saturation in Blood |
| 10843 | b-pco2 | kpa | kpa | 35552 | 9169 | 97% | name+unit+values | 1.79 | [4.2, 4.5, 4.7, 4.9, 5.1, 5.3, 5.6, 5.9, 6.6] | AF[4.5,6] AM[4.5,6] MF[4.5,6] | A[12569] |  |  | Hiilidioksidiosapaine | Blood |  | Carbon dioxide [Partial pressure] in Blood |
| 10844 | b-pco2 |  |  | 1250 | 797 | 3% | name+values | 53.44 | [4.2, 4.5, 4.7, 4.9, 5.1, 5.4, 5.7, 6.2, 6.9] | AF[4.5,6] AM[4.5,6] MM[4.5,6] | A[251] |  |  | Hiilidioksidiosapaine | Blood |  | Carbon dioxide [Partial pressure] in Blood |
| 10845 | b-po2 | kpa | kpa | 35845 | 9220 | 97% | name+unit+values | 1.78 | [6.2, 7, 7.6, 8, 8.5, 8.9, 9.5, 10.2, 11.3] | AF[10,14.7] AM[10,14.7] MF[10,14.7] MM[10,14.7] | A[27367] |  |  | Happiosapaine | Blood |  | Oxygen [Partial pressure] in Blood |
| 10846 | b-po2 |  |  | 1253 | 797 | 3% | name+values | 53.63 | [6.2, 6.8, 7.2, 7.6, 8, 8.4, 8.9, 9.5, 10.3] | AF[10,14.7] AM[10,14.7] MM[10,14.7] | A[526] |  |  | Happiosapaine | Blood |  | Oxygen [Partial pressure] in Blood |
| 10847 | cb-happikyllästeisyys(hemoglobiinin,osuustoiminnallisestahb:sta) | % | % | 190 | 136 | 100% | name+unit+values | 0 | [84, 88, 91, 93, 94, 94, 96, 96, 97] |  |  |  |  |  | Capillary blood |  | Oxygen saturation in Capillary blood |
| 10848 | cb-happiosapaine | kpa | kpa | 236 | 164 | 100% | name+unit+values | 0 | [6.6, 7.3, 8, 8.4, 8.8, 9.4, 10, 10.7, 11.5] |  | A[16] |  |  |  | Capillary blood |  | Oxygen [Partial pressure] in Capillary blood |
| 10849 | cb-hbo2sat | % | % | 30431 | 9811 | 96% | name+unit+values | 0 | [81.5, 86, 88.7, 90.4, 92, 93, 94.2, 95.3, 96.6] | AF[95,100] AM[95,100] MF[95,98] MM[95,98] | N[1190];A[15044];L[7260] |  | cB-Happikyllästeisyys (hemoglobiini) |  | Capillary blood |  | Oxygen saturation in Capillary blood |
| 10850 | cb-hbo2sat |  |  | 1426 | 1072 | 4% | name+values | 80.08 | [81, 86, 88.6, 90.4, 91.9, 93, 94, 94.6, 95.7] | AF[95,100] AM[95,100] MF[95,100] MM[95,100] | N[20];A[155];L[102] |  | cB-Happikyllästeisyys (hemoglobiini) |  | Capillary blood |  | Oxygen saturation in Capillary blood |
| 10851 | cb-hiilidioksidiosapaine | kpa | kpa | 242 | 170 | 90% | name+unit+values | 0 | [4.2, 4.5, 4.6, 4.8, 5, 5.1, 5.3, 5.7, 6] |  | N[6];A[80] |  |  |  | Capillary blood |  | Carbon dioxide [Partial pressure] in Capillary blood |
| 10852 | cb-o2-sis | % | % | 7736 | 3214 | 90% | name+unit+values | 0 | [11.8, 13.2, 14.3, 15.2, 16, 16.9, 17.8, 18.8, 20.2] |  |  |  | cB-Happisisältö |  | Capillary blood | Content | Oxygen [Volume Fraction] in Capillary blood |
| 10853 | cb-o2-sis | ml/l | ml/l | 461 | 211 | 5% | name+unit+values | 0 | [136, 143, 149, 157, 164, 171, 179, 190, 203] |  |  |  | cB-Happisisältö |  | Capillary blood | Content | Oxygen [Volume Fraction] in Capillary blood |
| 10854 | cb-o2-sis |  |  | 416 | 342 | 5% | name | 100 |  |  |  |  | cB-Happisisältö |  | Capillary blood | Content | Oxygen [Volume Fraction] in Capillary blood |
| 10855 | cb-pco2 | kpa | kpa | 124716 | 31008 | 99% | name+unit+values | 0 | [4.2, 4.5, 4.8, 4.93, 5.1, 5.3, 5.6, 5.9, 6.6] | AF[4.5,6] AM[4.5,6] MF[4.6,6] MM[4.6,6] | N[16884];A[39372];L[3064];H[2640] |  | cB-Hiilidioksidiosapaine |  | Capillary blood |  | Carbon dioxide [Partial pressure] in Capillary blood |
| 10856 | cb-pco2 |  |  | 1672 | 1330 | 1% | name | 100 |  | AF[4.5,6] AM[4.5,6] MF[4.5,6] MM[4.5,6] | N[68];A[87] |  | cB-Hiilidioksidiosapaine |  | Capillary blood |  | Carbon dioxide [Partial pressure] in Capillary blood |
| 10857 | cb-po2 | kpa | kpa | 51879 | 12604 | 98% | name+unit+values | 0 | [6.3, 7, 7.6, 8.2, 8.7, 9.3, 9.9, 10.7, 11.9] | AF[9,14] AM[9,14] MF[11.3,13.3] MM[11.3,13.3] | N[5757];A[5097];L[89];LL[93];H[10] |  | cB-Happiosapaine |  | Capillary blood |  | Oxygen [Partial pressure] in Capillary blood |
| 10858 | cb-po2 |  |  | 1063 | 892 | 2% | name | 100 |  | AF[9,14] AM[9,14] | N[12];A[57] | BELOW 5% | cB-Happiosapaine |  | Capillary blood |  | Oxygen [Partial pressure] in Capillary blood |
| 10859 | happamuusaste,kapillaariveri | ph | ph | 2142 | 908 | 97% | name+unit+values | 0.05 | [7.34, 7.36, 7.38, 7.39, 7.41, 7.42, 7.43, 7.44, 7.46] | AF[7.35,7.45] AM[7.35,7.45] MF[7.35,7.45] MM[7.35,7.45] | N[16];A[470];L[66];H[35] |  |  |  |  |  | pH of Capillary blood |
| 10860 | happikyllästeisyys(hemoglobiini),kapillaariverestä,pikatesti | % | % | 1501 | 612 | 100% | name+unit+values | 0 | [76, 81, 85, 87, 89, 90, 91, 93, 95] |  |  |  |  |  |  |  | Oxygen saturation in Capillary blood |
| 10861 | happikyllästeisyys(hemoglobiini),kapillaariveri | % | % | 480 | 243 | 78% | name+unit+values | 0 | [80.1, 85.3, 87.5, 89.2, 90.9, 92.2, 93.5, 94.5, 95.8] |  | A[403] |  |  |  |  |  | Oxygen saturation in Capillary blood |
| 10862 | happikyllästeisyys(hemoglobiini),kapillaariveri |  |  | 136 | 92 | 22% | name | 100 |  |  |  |  |  |  |  |  | Oxygen saturation in Capillary blood |
| 10863 | happikyllästeisyys(hemoglobiini),koneveri | % | % | 499 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Oxygen saturation in Blood |
| 10864 | happikyllästeisyys(hemoglobiini),laskimoveri | % | % | 3123 | 1590 | 93% | name+unit+values | 0 | [25.7, 34.3, 41.9, 49, 56.5, 63.2, 70.9, 78.8, 88.3] | AF[65,80] AM[65,80] | A[2532] |  |  |  |  |  | Oxygen saturation in Venous blood |
| 10865 | happikyllästeisyys(hemoglobiini),laskimoveri |  |  | 225 | 183 | 7% | name | 100 |  | AF[65,80] AM[65,80] |  |  |  |  |  |  | Oxygen saturation in Venous blood |
| 10866 | happikyllästeisyys(hemoglobiini),osatutk | % | % | 141 | 73 | 100% | name+unit+values | 0 | [87, 92, 93, 95, 96, 97, 97, 98, 99] |  | A[57] |  |  |  |  |  | Oxygen saturation in Blood |
| 10867 | happikyllästeisyys(hemoglobiini),valtimoveri | % | % | 101 | 81 | 73% | name+unit+values | 0 | [81.9, 86.6, 89.1, 91.1, 92.3, 93.8, 95.5, 97.4, 98.4] |  | A[67] |  |  |  |  |  | Oxygen saturation in Arterial blood |
| 10868 | happiosapaine,kapillaariveri | kpa | kpa | 596 | 296 | 96% | name+unit+values | 0 | [6, 6.5, 7, 7.5, 7.9, 8.4, 8.8, 9.4, 10.5] |  | N[8] |  |  |  |  |  | Oxygen [Partial pressure] in Capillary blood |
| 10869 | happiosapaine,koneveri | kpa | kpa | 501 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Oxygen [Partial pressure] in Blood |
| 10870 | happiosapaine,laskimoveri | kpa | kpa | 3165 | 1600 | 95% | name+unit+values | 0 | [2.7, 3.1, 3.5, 3.8, 4.2, 4.7, 5.2, 6, 7.4] | AF[4,6.7] AM[4,6.7] | A[1774] |  |  |  |  |  | Oxygen [Partial pressure] in Venous blood |
| 10871 | happiosapaine,laskimoveri |  |  | 182 | 166 | 5% | name | 100 |  | AF[4,6.7] |  |  |  |  |  |  | Oxygen [Partial pressure] in Venous blood |
| 10872 | happiosapaine,valtimoveri | kpa | kpa | 126 | 96 | 91% | name+unit+values | 0 | [5.9, 6.7, 7.3, 7.7, 8.2, 8.7, 9.6, 11.5, 13.5] |  | A[92] |  |  |  |  |  | Oxygen [Partial pressure] in Arterial blood |
| 10873 | happisisältö,kapillaariveri | % | % | 7457 | 2836 | 94% | name+unit+values | 0 | [11.8, 13.1, 14.2, 15.1, 16, 16.9, 17.8, 18.9, 20.3] |  | N[21] |  |  |  |  |  | Oxygen [Volume Fraction] in Capillary blood |
| 10874 | happisisältö,kapillaariveri |  |  | 507 | 371 | 6% | name | 100 |  |  |  |  |  |  |  |  | Oxygen [Volume Fraction] in Capillary blood |
| 10875 | happisisältö,laskimoveri | % | % | 7621 | 3786 | 95% | name+unit+values | 0 | [4.2, 5.6, 6.9, 8.3, 9.5, 10.8, 12.2, 13.8, 15.8] | AF[13,18] AM[13,18] MM[13,18] | A[5880] |  |  |  |  |  | Oxygen [Volume Fraction] in Venous blood |
| 10876 | happisisältö,laskimoveri |  |  | 376 | 302 | 5% | name | 100 |  | AF[13,18] AM[13,18] |  |  |  |  |  |  | Oxygen [Volume Fraction] in Venous blood |
| 10877 | happisisältö,valtimoveri | % | % | 1009 | 556 | 92% | name+unit+values | 0 | [12.2, 13.5, 14.6, 15.5, 16.2, 17, 17.8, 18.7, 19.8] |  | A[592] |  |  |  |  |  | Oxygen [Volume Fraction] in Arterial blood |
| 10878 | hiilidioksidiosapaine,kapillaariveri | kpa | kpa | 596 | 296 | 96% | name+unit+values | 0 | [4.2, 4.5, 4.8, 4.9, 5.1, 5.3, 5.6, 5.9, 6.7] |  | A[207] |  |  |  |  |  | Carbon dioxide [Partial pressure] in Capillary blood |
| 10879 | hiilidioksidiosapaine,koneveri | kpa | kpa | 503 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Carbon dioxide [Partial pressure] in Blood |
| 10880 | hiilidioksidiosapaine,laskimoveri | kpa | kpa | 3171 | 1602 | 95% | name+unit+values | 0 | [4.6, 5, 5.2, 5.5, 5.7, 5.9, 6.2, 6.4, 6.8] | AF[5.3,7.3] AM[5.3,7.3] | A[1103] |  |  |  |  |  | Carbon dioxide [Partial pressure] in Venous blood |
| 10881 | hiilidioksidiosapaine,laskimoveri |  |  | 176 | 161 | 5% | name | 100 |  | AF[5.3,7.3] |  |  |  |  |  |  | Carbon dioxide [Partial pressure] in Venous blood |
| 10882 | hiilidioksidiosapaine,valtimoveri | kpa | kpa | 127 | 96 | 91% | name+unit+values | 0 | [3.7, 4, 4.3, 4.6, 5, 5.3, 5.6, 6.1, 7] |  | A[72] |  |  |  |  |  | Carbon dioxide [Partial pressure] in Arterial blood |
| 10883 | ua-pco2 | kpa | kpa | 396 | 383 | 87% | name+unit+values | 0.25 | [5, 5.9, 6.4, 6.8, 7.1, 7.6, 8, 8.4, 9.5] |  | N[62] |  |  | Hiilidioksidiosapaine | Umbilical artery blood |  | Carbon dioxide [Partial pressure] in Arterial cord blood |
| 10884 | ua-po2 | kpa | kpa | 385 | 372 | 87% | name+unit+values | 0.26 | [1.9, 2.2, 2.5, 2.8, 3.1, 3.4, 3.7, 4.2, 5] |  | N[61] |  |  | Happiosapaine | Umbilical artery blood |  | Oxygen [Partial pressure] in Arterial cord blood |
| 10885 | uv-pco2 | kpa | kpa | 142 | 134 | 87% | name+unit+values | 0 | [4.5, 4.9, 5.2, 5.4, 5.7, 5.9, 6.2, 6.7, 7.9] |  | N[21] |  |  | Hiilidioksidiosapaine | Umbilical venous blood |  | Carbon dioxide [Partial pressure] in Venous cord blood |
| 10886 | uv-po2 | kpa | kpa | 140 | 132 | 86% | name+unit+values | 0 | [2.5, 2.9, 3.5, 3.7, 3.9, 4.2, 4.3, 4.7, 5.3] |  | N[21] |  |  | Happiosapaine | Umbilical venous blood |  | Oxygen [Partial pressure] in Venous cord blood |
| 10887 | vb-happikyllästeisyys(hemoglobiini) | % | % | 1633 | 875 | 100% | name+unit+values | 0 | [23, 32, 40, 48.3, 57, 65, 72, 80, 87] | AF[65,80] AM[65,80] | N[18];L[87];H[29] |  |  |  | Venous blood |  | Oxygen saturation in Venous blood |
| 10888 | vb-happikyllästeisyys(hemoglobiinin,osuustoimin | % | % | 405 | 124 | 100% | name+unit+values | 0 | [32.2, 41.4, 50.9, 59.2, 68.6, 77.5, 83.7, 91.3, 96.9] |  | A[329] |  |  |  | Venous blood |  | Oxygen saturation in Venous blood |
| 10889 | vb-happiosapaine | kpa | kpa | 2124 | 1064 | 100% | name+unit+values | 0 | [2.5, 3, 3.4, 3.8, 4.3, 4.8, 5.4, 6.2, 7.6] | AF[4,6.7] AM[4,6.7] MF[4,6.7] | N[75];A[1114];L[106];H[31] |  |  |  | Venous blood |  | Oxygen [Partial pressure] in Venous blood |
| 10890 | vb-hbo2sat | % | % | 80099 | 23883 | 98% | name+unit+values | 0 | [27.2, 36.6, 45, 53, 60.5, 67.6, 74.6, 81.9, 89.6] | AF[65,80] AM[65,80] MF[65,80] MM[65,80] | N[2450];A[48423];L[7561];H[2773] |  | vB-Happikyllästeisyys (hemoglobiini) |  | Venous blood |  | Oxygen saturation in Venous blood |
| 10891 | vb-hbo2sat |  |  | 1578 | 1267 | 2% | name+values | 89.67 | [32.9, 45, 52.3, 64.1, 70, 74.9, 80.8, 87.3, 92.5] | AF[65,80] AM[65,80] MF[65,80] MM[65,80] | N[26];A[80];L[16];H[13] |  | vB-Happikyllästeisyys (hemoglobiini) |  | Venous blood |  | Oxygen saturation in Venous blood |
| 10892 | vb-hiilidioksidiosapaine | kpa | kpa | 2384 | 1099 | 100% | name+unit+values | 0 | [4.8, 5.1, 5.4, 5.7, 5.9, 6.1, 6.4, 6.8, 7.4] | AF[5.3,7.3] AM[5.3,7.3] MF[5.3,7.3] | N[112];A[806];L[81];H[20] |  |  |  | Venous blood |  | Carbon dioxide [Partial pressure] in Venous blood |
| 10893 | vb-hiilimonoksidi-hb | % | % | 16516 | 5878 | 99% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1, 1.1, 1.3, 1.4, 1.6, 2] | AF[0,3] AM[0,3] MF[0,3] MM[0,3] | N[10410];A[436] |  |  |  | Venous blood |  | Carboxyhemoglobin/Hemoglobin.total in Venous blood |
| 10894 | vb-hiilimonoksidi-hb |  |  | 106 | 80 | 1% | name | 77.36 |  | AF[0,3] AM[0,3] | N[27];A[31] | BELOW 39% |  |  | Venous blood |  | Carboxyhemoglobin/Hemoglobin.total in Venous blood |
| 10895 | vb-o2-sis | % | % | 15043 | 5549 | 47% | name+unit+values | 0 | [4.7, 6.3, 7.6, 8.8, 10, 11.2, 12.6, 14, 15.8] | AF[13,18] AM[13,18] MF[13,18] MM[13,18] | N[103];A[2458];L[119] |  | vB-Happisisältö |  | Venous blood | Content | Oxygen [Volume Fraction] in Venous blood |
| 10896 | vb-o2-sis | ml/l | ml/l | 15632 | 5642 | 49% | name+unit+values | 0 | [8.1, 12, 18.5, 56, 77, 94, 111, 130, 152] |  |  |  | vB-Happisisältö |  | Venous blood | Content | Oxygen [Volume Fraction] in Venous blood |
| 10897 | vb-o2-sis |  |  | 1037 | 857 | 3% | name | 98.46 |  | AF[13,18] AM[13,18] |  |  | vB-Happisisältö |  | Venous blood | Content | Oxygen [Volume Fraction] in Venous blood |
| 10898 | vb-pco2 | kpa | kpa | 208104 | 49733 | 99% | name+unit+values | 0 | [4.7, 5.1, 5.3, 5.6, 5.8, 6, 6.3, 6.6, 7.1] | AF[5.3,7.3] AM[5.3,7.3] MF[5.3,7.3] MM[5.3,7.3] | N[53439];A[45267];L[24878];LL[10];H[6062];HH[312] |  | vB-Hiilidioksidiosapaine |  | Venous blood |  | Carbon dioxide [Partial pressure] in Venous blood |
| 10899 | vb-pco2 |  |  | 2660 | 1801 | 1% | name | 100 |  | AF[5.3,7.3] AM[5.3,7.3] MF[5.3,7.3] MM[5.3,7.3] | N[148];A[26] | ABOVE <1% | vB-Hiilidioksidiosapaine |  | Venous blood |  | Carbon dioxide [Partial pressure] in Venous blood |
| 10900 | vb-po2 | kpa | kpa | 151068 | 41887 | 99% | name+unit+values | 0 | [2.8, 3.4, 3.8, 4.3, 4.7, 5.1, 5.7, 6.5, 8.2] | AF[4,6.7] AM[4,6.7] MF[4,6.7] MM[4,6.7] | N[28928];A[45794];L[17651];LL[376];H[12199];HH[78] |  | vB-Happiosapaine |  | Venous blood |  | Oxygen [Partial pressure] in Venous blood |
| 10901 | vb-po2 |  |  | 1543 | 1290 | 1% | name | 100 |  | AF[4,6.7] AM[4,6.7] MF[4,6.7] MM[4,6.7] | N[67];A[41] | BELOW 2% | vB-Happiosapaine |  | Venous blood |  | Oxygen [Partial pressure] in Venous blood |
| 10902 | zb-happikyllästeisyys(hemoglobiini) | % | % | 500 | 152 | 100% | name+unit+values | 0 | [60.2, 66.9, 70.3, 73.4, 76.5, 79, 81.8, 84.7, 88.3] |  | N[71];A[232];L[27];H[65] |  |  |  | Central blood |  | Oxygen saturation in Central venous blood |
| 10903 | zb-hbo2sat | % | % | 4476 | 606 | 80% | name+unit+values | 0 | [58, 62.5, 65.8, 68.4, 71, 73.4, 76.1, 79.3, 84] | AF[70,80] AM[70,80] | A[2667] |  |  | Happikyllästeisyys (hemoglobiini) | Central blood |  | Oxygen saturation in Central venous blood |
| 10904 | zb-hbo2sat |  |  | 1107 | 148 | 20% | name | 100 |  |  | A[41] | ABOVE 4% |  | Happikyllästeisyys (hemoglobiini) | Central blood |  | Oxygen saturation in Central venous blood |
| 10905 | zb-pco2 | kpa | kpa | 4840 | 734 | 82% | name+unit+values | 0 | [5.1, 5.5, 5.7, 5.9, 6.1, 6.3, 6.5, 6.8, 7.1] | AF[5,6.7] AM[5,6.7] | N[125];A[1152];H[32] |  | zB-Hiilidioksidiosapaine |  | Central blood |  | Carbon dioxide [Partial pressure] in Central venous blood |
| 10906 | zb-pco2 |  |  | 1066 | 143 | 18% | name | 100 |  |  |  |  | zB-Hiilidioksidiosapaine |  | Central blood |  | Carbon dioxide [Partial pressure] in Central venous blood |
| 10907 | zb-po2 | kpa | kpa | 4857 | 734 | 82% | name+unit+values | 0 | [3.8, 4.2, 4.4, 4.7, 4.9, 5.2, 5.4, 5.8, 6.4] | AF[4,6.1] AM[4,6.1] | N[72];A[1147];H[87] |  | zB-Happiosapaine |  | Central blood |  | Oxygen [Partial pressure] in Central venous blood |
| 10908 | zb-po2 |  |  | 1066 | 144 | 18% | name | 100 |  |  |  |  | zB-Happiosapaine |  | Central blood |  | Oxygen [Partial pressure] in Central venous blood |

