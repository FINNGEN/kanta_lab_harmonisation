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
Here is group 105.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1988744 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 263,055,230 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 276,690,310 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 9,813,340 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 85,270 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 1.000 | 28,650 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,420 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 1.000 | 20,300 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 58,800 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 36,910 |
| 21493350 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.977 | 14,420 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.948 | 162,710,420 |
| 3020853 | Mononuclear cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.944 | 48,480 |
| 3037429 | Mononuclear cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.943 | 26,140 |
| 3034152 | Mononuclear cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.941 | 16,830 |
| 3009490 | Mononuclear cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.941 | 33,060 |
| 3004411 | Monocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.939 | 79,190 |
| 42868524 | Mononuclear cells/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 42868549 | Mononuclear cells/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.927 | 0 |
| 42868528 | Mononuclear cells/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.920 | 0 |
| 3038104 | Monocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.917 | 2,797,130 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.917 | 0 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.915 | 137,788,160 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.914 | 23,920 |
| 3039367 | Monocytes+Macrophages/Leukocytes in Blood | LOINC | TRUE | % | 0.914 | 0 |
| 3011429 | Monocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.913 | 10,660 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.909 | 2,680 |
| 3003611 | Monocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.907 | 67,380 |
| 3030357 | Immature monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.907 | 0 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.904 | 88,370 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 2,504,440 |
| 3033483 | Monocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.899 | 28,960 |
| 3019402 | Monocytes Abnormal/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.899 | 0 |
| 3040708 | Monocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.898 | 25,350 |
| 44786796 | Mononuclear cells [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.895 | 0 |
| 40764130 | Listeria monocytogenes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 17,860 |
| 3039479 | Monocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.894 | 4,430 |
| 3037577 | Monocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.892 | 68,730 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.892 | 11,070 |
| 1988894 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 36305353 | Listeria monocytogenes DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3031141 | Monocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 1,329,820 |
| 1091287 | Listeria sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.887 | 102,610 |
| 3020707 | Mononuclear cells/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.885 | 370,630 |
| 3043387 | Monocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.885 | 78,870 |
| 3031781 | Immature monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 44787042 | Monocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3031467 | Mononuclear cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3013084 | Monocytes Abnormal/Leukocytes in Blood | LOINC | TRUE | % | 0.879 | 0 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.878 | 48,290 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.875 | 0 |
| 42869454 | Mononuclear cells/Leukocytes in Body fluid by Automated count | LOINC | TRUE | % | 0.874 | 1,800 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.873 | 8,120 |
| 3042424 | Monocytoid cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.873 | 17,060 |
| 37020933 | Listeria monocytogenes DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.871 | 2,190 |
| 21493352 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.870 | 14,420 |
| 1988643 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.870 | 0 |
| 1988730 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 3031793 | Immature monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.868 | 0 |
| 3012671 | Monocytes+Macrophages/Leukocytes in Body fluid | LOINC | TRUE | % | 0.866 | 34,270 |
| 3021855 | Mononuclear cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.865 | 4,680 |
| 3026260 | Monocytes Abnormal [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.865 | 7,850 |
| 3026397 | Monocytes+Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.865 | 40,970 |
| 44787043 | Monocytes/Leukocytes in Cord blood | LOINC | TRUE | % | 0.860 | 0 |
| 3031805 | Promonocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.858 | 66,730 |
| 3040477 | Monocytes/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.856 | 0 |
| 37021492 | Other cells/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.856 | 0 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.853 | 0 |
| 3000541 | Mononuclear cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.853 | 6,570 |
| 3035768 | Promonocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.850 | 191,190 |
| 3042503 | Neutrophils/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.849 | 4,430 |
| 40762526 | Lymphocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.846 | 4,430 |
| 3001870 | Mononuclear cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.844 | 18,830 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.844 | 0 |
| 43055312 | Mononuclear cells/Leukocytes [Pure number fraction] in Synovial fluid by Manual count | LOINC | TRUE |  | 0.843 | 0 |
| 3010095 | Monocytes+Macrophages/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.843 | 4,660 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.842 | 3,530 |
| 3040525 | Monocytes+Macrophages/Leukocytes in Bone marrow | LOINC | TRUE | % | 0.841 | 0 |
| 3010636 | Monocytes+Macrophages/Leukocytes in Specimen | LOINC | TRUE | % | 0.837 | 0 |
| 3041073 | Monocytes+Macrophages/Leukocytes in Tissue | LOINC | TRUE | % | 0.837 | 0 |
| 40768816 | Mononuclear cells atypical/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.833 | 0 |
| 3964927 | Monocytes/Leukocytes in Blood by Flow cytometry (FC) | LOINC | TRUE | % | 0.823 | 0 |
| 3039369 | Macrophages/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.821 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4737 | -mono | % | ratio | 1159 | 333 | 100% | name+unit+values | 0 | [0.069, 0.078, 0.084, 0.089, 0.096, 0.102, 0.11, 0.119, 0.139] |  | A[495] |  |  |  |  |  | Monocytes/Leukocytes in Blood |
| 4738 | as-mononuk | % | % | 343 | 200 | 56% | name+unit+values | 11.66 | [21, 41, 57, 68, 75, 80, 84, 89, 93] |  |  |  |  |  | Ascitic fluid |  | Mononuclear cells/100 leukocytes in Peritoneal fluid |
| 4739 | as-mononuk |  |  | 217 | 115 | 35% | name | 100 |  |  |  |  |  |  | Ascitic fluid |  | Mononuclear cells/100 leukocytes in Peritoneal fluid |
| 4740 | b-mon | e9/l | e9/l | 1247 | 521 | 98% | name+unit+values | 0 | [0.37, 0.42, 0.47, 0.51, 0.56, 0.61, 0.66, 0.77, 0.91] |  | N[600];A[89];H[113] |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 4741 | b-mon,tmd | e3/ul | e3/ul | 146 | 139 | 100% | name+unit+values | 0 | [0.2, 0.2, 0.3, 0.3, 0.4, 0.4, 0.5, 0.6, 0.7] |  |  |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 4742 | b-mono | % | % | 4619 | 1317 | 6% | name+unit+values | 0 | [6, 7, 8, 9, 9.3, 10, 11, 12, 14] | AF[1,11] AM[1,11] MF[1,11] | A[625] |  |  |  | Blood |  | Monocytes/100 leukocytes in Blood |
| 4743 | b-mono | e9/l | e9/l | 69738 | 13435 | 94% | name+unit+values | 0 | [0.33, 0.4, 0.49, 0.5, 0.6, 0.62, 0.7, 0.8, 0.94] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] MM[0.2,0.8] | N[12097];A[10880];L[18];H[737] |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 4744 | b-mono |  |  | 184 | 143 | 0% | name | 100 |  | AF[0.1,1] AM[0.16,1] | N[19] |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 4745 | di-ly+mono |  |  | 315 | 16 | 77% | name | 100 |  |  |  |  |  |  | Dialysis fluid |  | Mononuclear cells/100 leukocytes in Dialysis fluid |
| 4746 | l-lmono | % | % | 124 | 94 | 57% | name+unit+values | 0 | [5.8, 6.5, 6.9, 7.3, 7.9, 8.3, 9.3, 9.7, 10.6] | AF[2,9] AM[2,9] | N[93];A[31] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 4747 | l-mon | % | % | 14839 | 4101 | 90% | name+unit+values | 0 | [5.8, 7, 7.7, 8.1, 9, 9.7, 10.4, 11.4, 13] | AF[1,11] AM[1,11] MF[1,11] | A[1884] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 4748 | l-mon | e9/l | e9/l | 1709 | 614 | 10% | name+unit+values | 0 | [0.4, 0.4, 0.5, 0.5, 0.6, 0.6, 0.7, 0.8, 1] | AF[0.2,0.8] AM[0.2,0.8] | A[365] |  |  |  | Leukocyte |  | Monocytes [#/volume] in Blood |
| 4749 | l-mono | % | % | 65566 | 14530 | 97% | name+unit+values | 0 | [4, 6, 7, 8, 9, 9.2, 10, 11.6, 14] | AF[3,11] AM[3,11] MF[3,10] MM[3,10] | N[7418];A[19187];H[134] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 4750 | l-mono | e9/l | e9/l | 1397 | 432 | 2% | name+unit+values | 0 | [0.38, 0.45, 0.5, 0.55, 0.6, 0.67, 0.76, 0.89, 1.07] | AF[0.2,0.8] AM[0.2,0.8] | A[378] |  |  |  | Leukocyte |  | Monocytes [#/volume] in Blood |
| 4751 | l-mono |  |  | 348 | 193 | 1% | name | 100 |  | AF[2,11] AM[2,11] | N[33] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 4752 | l-mono+muu | % | % | 1440 | 1221 | 100% | name+unit+values | 0 | [4.6, 5.9, 6.9, 7.9, 8.7, 9.7, 10.7, 11.9, 13.9] | AF[2,12] AM[2,12] MF[2,12] MM[2,12] | L[6];H[279] |  |  |  | Leukocyte |  | Monocytes+Other cells/100 leukocytes in Blood |
| 4753 | l-mono-hy | % | % | 144 | 121 | 96% | name+unit+values | 1.39 | [3, 4, 5, 5, 5, 6, 7, 7, 8] |  | A[7] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 4754 | l-mono-kd | % | % | 111 | 56 | 100% | name+unit | 0 |  | AM[1,8] | N[34];H[77] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 4755 | l-mono-m | % | % | 297 | 92 | 100% | name+unit+values | 0 | [1, 2.5, 3, 4, 5, 6, 7.5, 9.5, 12] |  | A[130] |  |  |  | Leukocyte | Supine (lying down) | Monocytes/100 leukocytes in Blood by Manual count |
| 4756 | l-monos-m | % | % | 6557 | 2000 | 89% | name+unit+values | 0 | [1.5, 3, 4, 5, 6, 7, 8, 10, 14] | AF[4,12] AM[4,12] | N[18];A[2701] |  |  |  | Leukocyte | Supine (lying down) | Monocytes/100 leukocytes in Blood by Manual count |
| 4757 | l-monos-m |  |  | 773 | 354 | 11% | name+values | 47.22 | [1, 2, 3, 4, 5, 6, 8, 10, 15] | AF[4,12] AM[4,12] | N[60];A[363] |  |  |  | Leukocyte | Supine (lying down) | Monocytes/100 leukocytes in Blood by Manual count |
| 4758 | li-limonho |  |  | 229 | 215 | 100% | name | 100 |  |  |  | NEG 94% |  |  | Cerebrospinal fluid |  | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4759 | li-lmonnho |  |  | 685 | 585 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4760 | li-mononuk | % | % | 632 | 489 | 38% | name+unit+values | 63.13 | [19, 33, 42, 60, 73, 90, 97, 99, 100] | AF[94,100] AM[94,100] | A[139] |  |  |  | Cerebrospinal fluid |  | Mononuclear cells/100 leukocytes in Cerebral spinal fluid |
| 4761 | li-mononuk |  |  | 1049 | 907 | 62% | name | 100 |  | AF[94,100] AM[94,100] |  |  |  |  | Cerebrospinal fluid |  | Mononuclear cells/100 leukocytes in Cerebral spinal fluid |
| 4762 | mon | % | % | 685 | 113 | 50% | name+unit+values | 0 | [3.7, 4.3, 4.6, 4.9, 5.2, 5.5, 5.8, 6.2, 6.9] |  | A[92] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 4763 | mon | e9/l | e9/l | 690 | 113 | 50% | name+unit+values | 0 | [0.2, 0.3, 0.3, 0.3, 0.4, 0.4, 0.4, 0.5, 0.5] |  |  |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 4764 | mono | % | % | 55481 | 16824 | 69% | name+unit+values | 0 | [5.9, 7, 8, 8, 9, 10, 11, 12, 14] | AF[1,11] AM[1,11] MF[1,11] MM[1,11] | N[610];A[13832];L[11];H[43] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 4765 | mono | e9/l | e9/l | 24494 | 9206 | 31% | name+unit+values | 0 | [0.38, 0.44, 0.5, 0.55, 0.6, 0.67, 0.73, 0.82, 1] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] MM[0.2,0.8] | A[5586] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 4766 | mono |  |  | 189 | 122 | 0% | name | 100 |  |  |  |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 4767 | mononuk | osuus | osuus | 181 | 148 | 73% | name+unit+values | 0 | [0.18, 0.37, 0.58, 0.75, 0.83, 0.87, 0.91, 0.95, 0.97] |  |  |  |  |  |  |  | Mononuclear cells/Leukocytes in Body fluid |
| 4768 | pd-mononuk | % | % | 443 | 48 | 58% | name+unit | 19.86 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Mononuclear cells/100 leukocytes in Peritoneal dialysis fluid |
| 4769 | pd-mononuk |  |  | 253 | 59 | 33% | name | 100 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Mononuclear cells/100 leukocytes in Peritoneal dialysis fluid |
| 4770 | pf-ly+mono | % | % | 135 | 102 | 87% | name+unit+values | 0 | [27.7, 45.6, 67, 76.6, 85.1, 91, 93.9, 96.4, 97.7] |  |  |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 4771 | pf-mononuk | % | % | 836 | 618 | 81% | name+unit+values | 5.14 | [23, 45, 63, 74, 82, 89, 93, 96, 98] |  |  |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 4772 | pf-mononuk |  |  | 202 | 163 | 19% | name | 92.08 |  |  |  |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 4773 | sy-ly+mono | % | % | 338 | 206 | 74% | name+unit+values | 0 | [6.8, 11.4, 16.5, 24, 33, 42.6, 58.3, 80.4, 91.3] |  | N[7] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 4774 | sy-ly+mono |  |  | 118 | 86 | 26% | name | 60.17 |  |  |  |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 4775 | sy-monon | % | % | 165 | 128 | 96% | name+unit+values | 0 | [5, 8, 13, 18, 31, 43, 61, 79, 92] |  | A[129] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 4776 | sy-mononuk | % | % | 2080 | 1359 | 55% | name+unit+values | 15.34 | [6, 10, 14, 20, 28, 39, 53, 72, 89] |  | N[12] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 4777 | sy-mononuk | osuus | osuus | 274 | 188 | 7% | name+unit+values | 0 | [0.06, 0.09, 0.13, 0.2, 0.27, 0.38, 0.52, 0.65, 0.86] |  |  |  |  |  | Synovial fluid |  | Mononuclear cells/Leukocytes in Synovial fluid |
| 4778 | sy-mononuk |  |  | 1403 | 1113 | 37% | name+values | 85.82 | [0.18, 0.38, 0.75, 4, 11, 18, 27, 50, 66] |  | N[11] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 4779 | xxmono | % | % | 199 | 161 | 100% | name+unit+values | 0 | [6, 6, 7, 7, 8, 8, 9, 10, 11] | AF[1,11] AM[1,11] | N[187];A[12] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |

