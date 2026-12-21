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
Here is group 261.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 252,239,060 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 255,264,390 |
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 262,177,290 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 164,852,120 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 267,035,210 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 169,163,810 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 143,776,910 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 282,512,310 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 142,440,150 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 20,710 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 68,730 |
| 3042503 | Neutrophils/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 1.000 | 4,430 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 27,380 |
| 3000919 | Neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 79,580 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.955 | 4,637,190 |
| 3019580 | Neutrophils/Leukocytes in Cerebral spinal fluid by Microscopy | LOINC | TRUE | % | 0.953 | 0 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.952 | 16,728,500 |
| 3041780 | Neutrophils/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.947 | 6,270 |
| 3022340 | Neutrophils/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.942 | 19,950 |
| 3007458 | Neutrophils/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.942 | 37,930 |
| 3023999 | Neutrophils/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.940 | 24,210 |
| 3040949 | Neutrophils/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 30,900 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.928 | 23,920 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.927 | 1,878,280 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.926 | 1,803,510 |
| 3021302 | Basophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.924 | 1,744,760 |
| 3013429 | Basophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.921 | 140,363,950 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.919 | 88,370 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.919 | 3,885,950 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.917 | 153,493,630 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.915 | 0 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 1,283,810 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.912 | 1,650 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.909 | 102,610 |
| 3027651 | Basophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.909 | 5,629,740 |
| 3017900 | Segmented neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.909 | 6,520 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.908 | 9,500 |
| 3030345 | Segmented neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.907 | 0 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.906 | 1,900 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.906 | 2,658,390 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.904 | 17,330 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.903 | 4,810 |
| 3030548 | Basophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.903 | 1,330,220 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.902 | 80,500 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.900 | 48,290 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.900 | 8,120 |
| 3034531 | Granulocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.899 | 26,001,190 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.898 | 0 |
| 3024684 | Eosinophils [Presence] in Sputum by Wright stain | LOINC | TRUE |  | 0.896 | 0 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 1,335,220 |
| 3029802 | Eosinophils [Presence] in Sputum by Hansel stain | LOINC | TRUE |  | 0.892 | 0 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.891 | 14,850 |
| 3032917 | Immature eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3009923 | Basophils/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.887 | 8,390 |
| 3014886 | Neutrophils [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.887 | 0 |
| 3005207 | Neutrophils/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.886 | 1,400 |
| 3027416 | Neutrophils/Leukocytes in Nose | LOINC | TRUE | % | 0.885 | 0 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.885 | 213,920,280 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.885 | 7,427,620 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.882 | 36,630 |
| 3011136 | Eosinophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.882 | 7,070 |
| 44787049 | Basophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.878 | 108,200 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.878 | 1,185,480 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.876 | 9,610 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 3021056 | Basophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.876 | 0 |
| 3050081 | Neutrophils [Presence] in Nose by Wright stain | LOINC | TRUE |  | 0.876 | 0 |
| 3011185 | Granulocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.874 | 19,828,660 |
| 3016970 | Eosinophils/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.872 | 221,780 |
| 44787047 | Eosinophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.871 | 0 |
| 3026086 | Segmented neutrophils/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.871 | 40,690 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 3005940 | Basophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.870 | 2,500 |
| 3004437 | Lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.870 | 61,580 |
| 3023099 | Granulocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.870 | 28,640 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.865 | 20,300 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.865 | 64,780 |
| 40762526 | Lymphocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.864 | 4,430 |
| 3010332 | Basophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.864 | 0 |
| 3001465 | Band form neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.863 | 325,080 |
| 3033463 | Neutrophils [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.862 | 59,040 |
| 3032929 | Immature eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.861 | 375,926,800 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.861 | 13,205,110 |
| 3026514 | Neutrophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.861 | 36,630 |
| 3032890 | Immature basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 3020829 | Basophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.860 | 88,090 |
| 3014390 | Basophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.857 | 9,610 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 43055369 | Neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.854 | 5,500 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.854 | 18,073,290 |
| 3030571 | Basophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.853 | 57,750 |
| 3014528 | Neutrophils [#/volume] in Pleural fluid by Automated count | LOINC | TRUE | 10*9/L | 0.851 | 0 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.851 | 25,690 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 5,898,250 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.847 | 25,700 |
| 3041717 | Basophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.846 | 211,920 |
| 3039479 | Monocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.846 | 4,430 |
| 3030902 | Basophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.846 | 0 |
| 40768825 | Basophils [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.844 | 10,781,090 |
| 37021492 | Other cells/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.839 | 0 |
| 3051273 | Basophils/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.838 | 0 |
| 3032072 | Eosinophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.836 | 1,110 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.835 | 325,230 |
| 3039369 | Macrophages/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.827 | 0 |
| 44787105 | Basophils/Leukocytes in Blood from Fetus | LOINC | TRUE | % | 0.815 | 0 |
| 3028676 | Leukocytes [Presence] in Sputum by Light microscopy | LOINC | TRUE |  | 0.815 | 33,000 |
| 3010557 | Basophils+Eosinophils+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.815 | 150,000 |
| 3006867 | Basophils/Leukocytes in Nose | LOINC | TRUE | % | 0.811 | 5,310 |
| 3011954 | Neutrophils [Presence] in Stool | LOINC | TRUE |  | 0.809 | 3,660 |
| 3025031 | Leukocytes [Presence] in Nose by Light microscopy | LOINC | TRUE |  | 0.805 | 0 |
| 3042527 | Neutrophils.immature/Leukocytes in Blood | LOINC | TRUE | % | 0.804 | 5,527,820 |
| 3048921 | Eosinophils [Presence] in Specimen by Light microscopy | LOINC | TRUE |  | 0.794 | 22,800,600 |
| 3045014 | Basophils [Presence] in Nose by Light microscopy | LOINC | TRUE |  | 0.793 | 0 |
| 3002844 | Eosinophils [Presence] in Specimen by Wright stain | LOINC | TRUE |  | 0.788 | 16,900 |
| 3037579 | Eosinophils [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.786 | 48,580 |
| 3041765 | Neutrophils [Presence] in Urine by Light microscopy | LOINC | TRUE |  | 0.784 | 2,250 |
| 40763574 | Eosinophils [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.780 | 0 |
| 3020688 | Eosinophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.780 | 2,130 |
| 3028754 | Eosinophils [Presence] in Nose by Wright stain | LOINC | TRUE |  | 0.780 | 0 |
| 36031714 | Neutrophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.765 | 0 |
| 3007144 | Neutrophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.764 | 6,880 |
| 3015817 | Epithelial cells [Presence] in Nose by Light microscopy | LOINC | TRUE |  | 0.761 | 6,670 |
| 3032183 | Eosinophils [Presence] in Nose by Hansel stain | LOINC | TRUE |  | 0.760 | 0 |
| 3002845 | Eosinophils/Leukocytes in Nose | LOINC | TRUE | % | 0.749 | 5,310 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11238 | -baso | % | ratio | 1172 | 341 | 100% | name+unit+values | 0 | [0.001, 0.002, 0.002, 0.003, 0.003, 0.004, 0.005, 0.006, 0.007] |  | A[35] |  |  |  |  |  | Basophils/Leukocytes in Blood |
| 11239 | -neut | % | ratio | 1172 | 341 | 100% | name+unit+values | 0 | [0.426, 0.469, 0.504, 0.531, 0.557, 0.588, 0.621, 0.659, 0.722] |  | A[130] |  |  |  |  |  | Neutrophils/Leukocytes in Blood |
| 11240 | as-neut | % | % | 145 | 96 | 86% | name+unit+values | 0 | [3, 6, 9, 12, 20, 28, 36, 52, 77.5] |  |  |  |  | Neutrofiilit | Ascitic fluid |  | Neutrophils/100 leukocytes in Peritoneal fluid |
| 11241 | b-baso | % | % | 10525 | 3599 | 1% | name+unit+values | 0.01 | [0, 0, 0.1, 0.3, 0.5, 0.7, 1, 1, 1] | AF[0,1] AM[0,1] MF[0,1] | N[1017];A[401];H[149] |  | B -Basofiiliset leukosyytit |  | Blood |  | Basophils/100 leukocytes in Blood |
| 11242 | b-baso | e9/l | e9/l | 1478166 | 226744 | 98% | name+unit+values | 0.02 | [0.01, 0.02, 0.02, 0.03, 0.04, 0.04, 0.05, 0.07, 0.09] | AF[0,0.1] AM[0,0.1] MF[0,0.1] MM[0,0.1] | N[441028];A[34115];L[904];H[19566] |  | B -Basofiiliset leukosyytit |  | Blood |  | Basophils [#/volume] in Blood |
| 11243 | b-baso |  |  | 21100 | 8096 | 1% | name | 100 |  | AF[0.01,0.09] AM[0.01,0.09] MF[0,0.1] MM[0,0.1] | N[1473];A[126] |  | B -Basofiiliset leukosyytit |  | Blood |  | Basophils [#/volume] in Blood |
| 11244 | b-basofiilisetleukosyytit | e9/l | e9/l | 39981 | 13057 | 97% | name+unit+values | 0 | [0.01, 0.02, 0.03, 0.04, 0.04, 0.05, 0.06, 0.09, 0.14] | AF[0,0.1] AM[0,0.1] MM[0,0.1] | N[9743];A[1307];L[17];H[487] |  |  |  | Blood |  | Basophils [#/volume] in Blood |
| 11245 | b-basofiilisetleukosyytit |  |  | 1052 | 592 | 3% | name+values | 74.24 | [0.01, 0.02, 0.03, 0.03, 0.04, 0.04, 0.05, 0.06, 0.08] | AF[0.01,0.09] AM[0.01,0.09] | N[278];H[7] |  |  |  | Blood |  | Basophils [#/volume] in Blood |
| 11246 | b-basofiilit | % | % | 122 | 71 | 0% | name+unit+values | 0 | [0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 1, 1] | AF[0,1] |  |  |  |  | Blood |  | Basophils/100 leukocytes in Blood |
| 11247 | b-basofiilit | e9/l | e9/l | 27143 | 9274 | 95% | name+unit+values | 0 | [0, 0.02, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.1] | AF[0.01,0.09] AM[0.01,0.09] | N[3394];A[1294] |  |  |  | Blood |  | Basophils [#/volume] in Blood |
| 11248 | b-basofiilit |  |  | 1439 | 397 | 5% | name | 100 |  | AF[0.01,0.09] AM[0.01,0.09] |  |  |  |  | Blood |  | Basophils [#/volume] in Blood |
| 11249 | b-eos | % | % | 25788 | 14018 | 2% | name+unit+values | 0 | [1, 1.4, 2, 2.2, 2.9, 3.1, 4, 4.9, 6.2] | AF[1,5] AM[1,5] MF[1,5] | N[762];A[1369];L[1527];H[2393] |  | B -Eosinofiilit |  | Blood |  | Eosinophils/100 leukocytes in Blood |
| 11250 | b-eos | e6/l | e6/l | 172 | 132 | 0% | name+unit+values | 2.33 | [40, 90, 140, 170, 200, 240, 300, 370, 500] | AF[10,400] AM[10,400] | N[50];A[28] |  | B -Eosinofiilit |  | Blood |  | Eosinophils [#/volume] in Blood |
| 11251 | b-eos | e9/l | e9/l | 1568651 | 234181 | 97% | name+unit+values | 0.02 | [0.02, 0.06, 0.1, 0.12, 0.15, 0.19, 0.23, 0.3, 0.4] | AF[0.03,0.44] AM[0.03,0.44] MF[0.03,0.44] MM[0.03,0.44] | N[398145];A[167816];L[72071];H[48041] |  | B -Eosinofiilit |  | Blood |  | Eosinophils [#/volume] in Blood |
| 11252 | b-eos |  |  | 22413 | 8789 | 1% | name | 100 |  | AF[0.01,0.45] AM[0.01,0.45] MF[0,0.3] MM[0,0.3] | N[1586];A[1426];L[92] | BELOW 3% | B -Eosinofiilit |  | Blood |  | Eosinophils [#/volume] in Blood |
| 11253 | b-eosinofiilit | e9/l | e9/l | 80390 | 27495 | 97% | name+unit+values | 0 | [0.01, 0.06, 0.1, 0.12, 0.15, 0.2, 0.23, 0.3, 0.4] | AF[0.01,0.44] AM[0.01,0.44] MM[0.03,0.44] | N[11664];A[12469];L[827];H[810] |  |  |  | Blood |  | Eosinophils [#/volume] in Blood |
| 11254 | b-eosinofiilit |  |  | 2352 | 835 | 3% | name | 100 |  | AF[0.01,0.45] AM[0.01,0.45] | N[35] |  |  |  | Blood |  | Eosinophils [#/volume] in Blood |
| 11255 | b-eosinofiilit,verestä | e9/l | e9/l | 732 | 557 | 100% | name+unit+values | 0.68 | [0.05, 0.08, 0.11, 0.13, 0.16, 0.19, 0.22, 0.26, 0.37] | AF[0.03,0.44] AM[0.03,0.44] | N[645];A[87] |  |  |  | Blood |  | Eosinophils [#/volume] in Blood |
| 11256 | b-neut | % | % | 25622 | 15005 | 1% | name+unit+values | 0.02 | [42, 47, 50.5, 53.5, 56.1, 59, 62, 66, 71] | AF[40,80] AM[40,80] MF[40,75] MM[40,75] | N[2980];A[499];L[1454];H[449] |  | B -Neutrofiilit |  | Blood |  | Neutrophils/100 leukocytes in Blood |
| 11257 | b-neut | e9/l | e9/l | 2638717 | 266453 | 98% | name+unit+values | 0.03 | [1.69, 2.3, 2.76, 3.2, 3.67, 4.2, 4.85, 5.8, 7.57] | AF[1.5,6.7] AM[1.5,6.7] MF[1.5,6.7] MM[1.5,6.7] | N[626178];A[367796];L[63079];LL[6103];H[136016] |  | B -Neutrofiilit |  | Blood |  | Neutrophils [#/volume] in Blood |
| 11258 | b-neut |  |  | 36097 | 11185 | 1% | name | 100 |  | AF[1.6,6.3] AM[1.6,6.3] MF[1.6,6.3] MM[1.5,6.7] | N[3139];A[8221];L[956];LL[1535];H[6] | BELOW 24% | B -Neutrofiilit |  | Blood |  | Neutrophils [#/volume] in Blood |
| 11259 | b-neutrofiilit | % | % | 1076 | 691 | 1% | name+unit+values | 0 | [0.514, 0.583, 0.715, 44, 50, 55, 59, 63, 68] | AF[41,81] AM[41,81] MF[29,73] MM[29,73] | N[968];L[33];H[9] |  |  |  | Blood |  | Neutrophils/100 leukocytes in Blood |
| 11260 | b-neutrofiilit | e9/l | e9/l | 112867 | 30284 | 98% | name+unit+values | 0 | [1.82, 2.4, 2.88, 3.3, 3.74, 4.26, 4.9, 5.81, 7.5] | AF[1.5,6.7] AM[1.5,6.7] MF[1.5,6.7] MM[1.5,6.7] | N[18532];A[20934];L[579];LL[11];H[1984] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 11261 | b-neutrofiilit |  |  | 773 | 401 | 1% | name | 100 |  | AF[1.5,6.7] AM[1.6,6.2] | N[37];A[183] | BELOW 25% |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 11262 | b-neutrofiilit,3-osa | e9/l | e9/l | 3039 | 2437 | 100% | name+unit+values | 0 | [2.3, 2.9, 3.3, 3.8, 4.2, 4.7, 5.2, 6, 7.5] | AF[1.5,6.7] AM[1.5,6.7] MF[1.5,6.7] | N[2530];L[38];LL[8];H[422] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood by Automated count |
| 11263 | baso | % | % | 50307 | 14272 | 57% | name+unit+values | 0 | [0, 0, 0, 0.4, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[9538];A[4708];H[235] |  |  | Basofiiliset leukosyytit |  |  | Basophils/100 leukocytes in Blood |
| 11264 | baso | e9/l | e9/l | 38239 | 9554 | 43% | name+unit+values | 0 | [0, 0.02, 0.03, 0.04, 0.05, 0.06, 0.1, 1, 1] | AF[0,0.1] AM[0,0.1] MF[0,0.1] MM[0,0.1] | N[28];A[3531];H[11] |  |  | Basofiiliset leukosyytit |  |  | Basophils [#/volume] in Blood |
| 11265 | baso |  |  | 255 | 183 | 0% | name | 100 |  | AF[0,1.5] AM[0,1.5] | N[6] |  |  | Basofiiliset leukosyytit |  |  | Basophils/100 leukocytes in Blood |
| 11266 | basofiilit | % | % | 30237 | 9838 | 99% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] MM[0,1] | N[27395];A[218];H[1372] |  |  |  |  |  | Basophils/100 leukocytes in Blood |
| 11267 | basofiilit |  |  | 242 | 179 | 1% | name | 92.56 |  |  | N[25] |  |  |  |  |  | Basophils/100 leukocytes in Blood |
| 11268 | basofiilit,5-osa | % | % | 6309 | 5173 | 100% | name+unit+values | 0 | [0.3, 0.5, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.3] | AF[0,1] AM[0,1] | N[5091];H[1218] |  |  |  |  |  | Basophils/100 leukocytes in Blood by Automated count |
| 11269 | basofiilit-osuus | % | % | 1422 | 1208 | 100% | name+unit+values | 0 | [0, 0.3, 1, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] | N[1180];A[179];H[63] |  |  |  |  |  | Basophils/100 leukocytes in Blood |
| 11270 | basofiilitosuus | % | % | 6381 | 4898 | 100% | name+unit+values | 0 | [0, 1, 1, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] | N[4121] |  |  |  |  |  | Basophils/100 leukocytes in Blood |
| 11271 | di-neut | % | % | 102 | 14 | 25% | name+unit | 0 |  |  |  |  |  | Neutrofiilit | Dialysis fluid |  | Neutrophils/100 leukocytes in Dialysis fluid |
| 11272 | di-neut |  |  | 306 | 14 | 75% | name | 100 |  |  |  |  |  | Neutrofiilit | Dialysis fluid |  | Neutrophils/100 leukocytes in Dialysis fluid |
| 11273 | eosinofiil. |  |  | 4414 | 3161 | 100% | name+values | 4.58 | [0, 0, 0, 0, 0, 1, 1, 2, 3] |  |  |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 11274 | eosinofiilit | % | % | 31078 | 10299 | 97% | name+unit+values | 0 | [0, 1, 1, 2, 2, 3, 3, 4, 6] | AF[1,6] AM[1,6] MF[0,3] MM[0,3] | N[23902];A[998];L[3088];H[1980] |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 11275 | eosinofiilit | e9/l | e9/l | 685 | 520 | 2% | name+unit+values | 0 | [0.06, 0.09, 0.11, 0.13, 0.16, 0.2, 0.24, 0.3, 0.4] | AF[0.01,0.44] AM[0.03,0.44] | N[615];A[64] |  |  |  |  |  | Eosinophils [#/volume] in Blood |
| 11276 | eosinofiilit |  |  | 253 | 194 | 1% | name | 86.56 |  |  | N[17];A[9] |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 11277 | eosinofiilit,5-osa | % | % | 6310 | 5174 | 100% | name+unit+values | 0 | [0.9, 1.3, 1.8, 2.2, 2.6, 3, 3.6, 4.5, 6] | AF[1,6] AM[1,6] | N[5017];L[667];H[626] |  |  |  |  |  | Eosinophils/100 leukocytes in Blood by Automated count |
| 11278 | eosinofiilit,osuus | % | % | 4885 | 4026 | 100% | name+unit+values | 0 | [1, 1, 2, 2, 3, 3, 4, 5, 6] | AF[1,6] AM[1,6] | N[4260];H[429] |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 11279 | eosinofiilit-osuus | % | % | 1427 | 1212 | 100% | name+unit+values | 0 | [1, 1, 2, 2, 3, 3, 4, 4.5, 6] | AF[1,6] AM[1,6] | N[1206];A[191];L[13];H[17] |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 11280 | eosinofiilitosuus | % | % | 1495 | 1144 | 99% | name+unit+values | 0 | [1, 1, 2, 2, 2, 3, 3, 4, 5] | AF[1,6] | N[1304];L[110];H[81] |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 11281 | ex-eos |  |  | 610 | 473 | 100% | name+values | 87.7 | [0, 0, 0, 0, 0, 0, 1, 1, 2] |  | N[14];A[39] | POS 18%, NEG 37% | Ex-Eosinofiilit, yskös |  | Expectorate (sputum) |  | Eosinophils [Presence] in Sputum |
| 11282 | ex-neut |  |  | 184 | 169 | 100% | name | 66.3 |  |  | A[57] | POS 27%, NEG 12% | Ex-Neutrofiilit |  | Expectorate (sputum) |  | Neutrophils [Presence] in Sputum |
| 11283 | l-baso | % | % | 1004409 | 149415 | 99% | name+unit+values | 0.03 | [0, 0, 0, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[310229];A[48921];H[51701] |  | L -Basofiiliset leukosyytit |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 11284 | l-baso | e9/l | e9/l | 4072 | 1355 | 0% | name+unit+values | 0 | [0.01, 0.01, 0.02, 0.02, 0.03, 0.03, 0.04, 0.05, 0.07] | AF[0,0.09] AM[0,0.09] MF[0,0.09] | N[190];A[110] |  | L -Basofiiliset leukosyytit |  | Leukocyte |  | Basophils [#/volume] in Blood |
| 11285 | l-baso |  |  | 10180 | 5015 | 1% | name | 100 |  | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[1970];A[349] |  | L -Basofiiliset leukosyytit |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 11286 | l-basobasofiilit | % | % | 106 | 79 | 100% | name+unit+values | 0 | [0, 1, 1, 1, 1, 1, 1, 1, 1] |  | N[96];A[10] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 11287 | l-basofiili | % | % | 18105 | 4773 | 99% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] | A[1069] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 11288 | l-basofiilisetleukosyytit | % | % | 19755 | 6410 | 100% | name+unit+values | 0.01 | [0, 0, 1, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[434];A[1601];H[30] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 11289 | l-basofiilisetsolut | % | % | 192 | 157 | 100% | name+unit+values | 0 | [0.1, 0.3, 0.5, 0.6, 0.9, 1, 1, 1, 1] | AF[0,1] AM[0,1] | N[166] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 11290 | l-basofiilit | % | % | 77792 | 19589 | 100% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[51546];A[10463];H[25] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 11291 | l-basofiilit |  |  | 189 | 121 | 0% | name | 100 |  | AF[0,1] AM[0,1] | N[114] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 11292 | l-basofiilit(l-baso) | % | % | 443 | 369 | 100% | name+unit+values | 0.23 | [0, 1, 1, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] | N[385] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 11293 | l-eos | % | % | 1021444 | 151654 | 99% | name+unit+values | 0.03 | [0, 1, 1, 2, 2, 3, 4, 4, 6] | AF[1,6] AM[1,6] MF[0,6] MM[0,6] | N[262591];A[152991];L[69650];H[39149];HH[9] |  | L -Eosinofiilit |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 11294 | l-eos | e9/l | e9/l | 4141 | 1351 | 0% | name+unit+values | 0 | [0, 0.02, 0.08, 0.11, 0.15, 0.19, 0.23, 0.29, 0.38] | AF[0.01,0.4] AM[0.01,0.4] MF[0.01,0.4] | N[192];A[1044] |  | L -Eosinofiilit |  | Leukocyte |  | Eosinophils [#/volume] in Blood |
| 11295 | l-eos |  |  | 9608 | 4581 | 1% | name | 100 |  | AF[1,6] AM[1,6] MF[0,3] MM[0,6] | N[1414];A[1340];L[13] |  | L -Eosinofiilit |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 11296 | l-eoseosinofiilit | % | % | 106 | 79 | 100% | name+unit+values | 0 | [1, 1, 2, 2, 2, 3, 4, 5, 6] | AF[0,6] AM[0,6] | N[96];A[10] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 11297 | l-eosinifiilit(l-eos) | % | % | 443 | 369 | 100% | name+unit+values | 0.23 | [1, 1, 2, 2, 3, 3, 4, 5, 6] | AF[1,6] | N[386];H[35] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 11298 | l-eosinofiili | % | % | 17787 | 4657 | 100% | name+unit+values | 0 | [0, 1, 1, 2, 2, 3, 4, 4, 6] | AF[1,6] AM[1,6] | A[3975] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 11299 | l-eosinofiilit | % | % | 85247 | 22124 | 100% | name+unit+values | 0 | [0, 1, 2, 2, 2, 3, 4, 5, 6] | AF[1,5] AM[1,5] | N[40393];A[27751];L[85];H[36] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 11300 | l-eosinofiilit |  |  | 212 | 144 | 0% | name | 100 |  | AF[1,5] AM[1,5] | N[119] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 11301 | l-eosonofiilit | % | % | 11887 | 4338 | 99% | name+unit+values | 0 | [0, 1, 1, 2, 2, 3, 4, 4, 6] | AF[1,6] AM[1,6] | A[2450] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 11302 | l-neut | % | % | 411075 | 77554 | 97% | name+unit+values | 0.07 | [40, 47, 51.6, 55, 58, 62, 65, 70, 76] | AF[37,75] AM[37,75] MF[40,75] MM[40,75] | N[27530];A[55979];L[5096];H[7587];HH[42] |  |  | Neutrofiilit | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 11303 | l-neut | e9/l | e9/l | 4519 | 1546 | 1% | name+unit+values | 0 | [1.98, 2.49, 2.91, 3.37, 3.8, 4.3, 4.9, 5.7, 7] | AF[1.6,6.3] AM[1.6,6.3] MF[1.6,6.3] | N[64];A[730] |  |  | Neutrofiilit | Leukocyte |  | Neutrophils [#/volume] in Blood |
| 11304 | l-neut |  |  | 6122 | 3326 | 1% | name | 100 |  | AF[35,72] AM[35,72] MF[35,72] MM[35,72] | N[124];A[787];L[9] |  |  | Neutrofiilit | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 11305 | l-neutrofiilit | % | % | 118623 | 34679 | 100% | name+unit+values | 0 | [42, 48.1, 53, 56, 59, 62, 65.6, 70, 76] | AF[41,81] AM[41,81] MF[40,75] MM[40,75] | N[57940];A[15144];L[535];H[922] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 11306 | l-neutrofiilit | e9/l | e9/l | 124 | 94 | 0% | name+unit+values | 0 | [2.4, 2.7, 2.9, 3.2, 3.4, 3.8, 4.3, 4.9, 5.6] | AF[2.1,6.5] AM[2.1,6.5] | N[112];A[12] |  |  |  | Leukocyte |  | Neutrophils [#/volume] in Blood |
| 11307 | l-neutrofiilit |  |  | 388 | 267 | 0% | name | 100 |  | AF[41,81] AM[40,75] | N[146] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 11308 | l-neutrofiilit(l-neut) | % | % | 443 | 369 | 100% | name+unit+values | 0.23 | [42, 46, 49, 52, 55, 58, 60, 64, 69] | AF[40,75] | N[400];L[28];H[15] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 11309 | li-neut | % | % | 331 | 206 | 74% | name+unit+values | 0 | [0, 1, 4, 16, 33, 54, 68, 78, 88] |  |  |  |  | Neutrofiilit | Cerebrospinal fluid |  | Neutrophils/100 leukocytes in Cerebral spinal fluid |
| 11310 | li-neut |  |  | 115 | 112 | 26% | name | 100 |  |  |  |  |  | Neutrofiilit | Cerebrospinal fluid |  | Neutrophils/100 leukocytes in Cerebral spinal fluid |
| 11311 | neut | % | % | 74114 | 20294 | 94% | name+unit+values | 0 | [43, 48.9, 52.1, 56, 59, 62, 65, 69, 75] | AF[41,81] AM[41,81] MF[41,81] MM[41,81] | N[17854];A[8312];L[636];H[713] |  |  | Neutrofiilit |  |  | Neutrophils/100 leukocytes in Blood |
| 11312 | neut | e9/l | e9/l | 4351 | 591 | 6% | name+unit+values | 0 | [1.9, 2.5, 3, 3.4, 3.9, 4.4, 5.1, 5.9, 7.3] | AF[1.6,6.3] AM[1.6,6.3] | A[1001] |  |  | Neutrofiilit |  |  | Neutrophils [#/volume] in Blood |
| 11313 | neut |  |  | 274 | 203 | 0% | name | 100 |  | AF[39,75] AM[40,75] | N[65] |  |  | Neutrofiilit |  |  | Neutrophils/100 leukocytes in Blood |
| 11314 | neutrofiilit | % | % | 45173 | 15912 | 71% | name+unit+values | 0 | [42, 48, 52, 56, 59, 62, 65, 69, 76] | AF[37,75] AM[37,75] MF[40,75] MM[40,75] | N[26586];A[2542];L[1391];H[2934] |  |  |  |  |  | Neutrophils/100 leukocytes in Blood |
| 11315 | neutrofiilit | e9/l | e9/l | 12354 | 1659 | 19% | name+unit+values | 0 | [1.51, 2.18, 2.7, 3.21, 3.77, 4.4, 5.2, 6.42, 9.14] | AF[1.6,6.2] AM[1.6,6.2] | N[757];A[2386];L[614];H[967] |  |  |  |  |  | Neutrophils [#/volume] in Blood |
| 11316 | neutrofiilit |  |  | 6036 | 4128 | 9% | name+values | 11.5 | [2, 6, 11, 20, 34, 53, 70, 82, 90] | AF[1.6,6.2] AM[1.6,6.2] | N[40];A[28] | BELOW <1% |  |  |  |  | Neutrophils/100 leukocytes in Blood |
| 11317 | neutrofiilit,3-osa | % | % | 3040 | 2438 | 100% | name+unit+values | 0 | [52.3, 56.9, 59.9, 62.7, 65.1, 68, 70.7, 74.3, 79] | AF[40,75] AM[40,75] MF[40,76] MM[36,77] | N[2445];L[45];H[550] |  |  |  |  |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 11318 | neutrofiilit,5-osa | % | % | 6309 | 5174 | 100% | name+unit+values | 0 | [42.4, 47.3, 50.4, 53.2, 55.7, 58.2, 60.9, 64.1, 69] | AF[40,75] AM[40,75] | N[5660];L[430];H[219] |  |  |  |  |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 11319 | neutrofiilit,osuus | % | % | 4886 | 4027 | 100% | name+unit+values | 0 | [43, 48, 51, 54, 56, 59, 61, 65, 69] | AF[40,75] AM[40,75] | N[4464];L[266] |  |  |  |  |  | Neutrophils/100 leukocytes in Blood |
| 11320 | neutrofiilit-osuus | % | % | 2977 | 2526 | 99% | name+unit+values | 0 | [41, 46, 50, 53, 55, 58, 60.7, 64, 68] | AF[40,80] AM[41,81] | N[2687];A[140];L[125];H[25] |  |  |  |  |  | Neutrophils/100 leukocytes in Blood |
| 11321 | neutrofiilitosuus | % | % | 1495 | 1144 | 99% | name+unit+values | 0 | [44, 48, 52, 55, 58, 60, 63, 67, 71] | AF[40,75] | N[1328];L[85];H[82] |  |  |  |  |  | Neutrophils/100 leukocytes in Blood |
| 11322 | ns-neut |  |  | 423 | 411 | 100% | name | 87 |  |  | N[66];A[111] | POS 33%, NEG 41% | Ns-Neutrofiilit |  | Nasal secretion |  | Neutrophils [Presence] in Nose |
| 11323 | pd-neut | % | % | 157 | 24 | 100% | name+unit | 0 |  |  |  |  |  | Neutrofiilit | Peritoneal dialysis fluid |  | Neutrophils/100 leukocytes in Peritoneal dialysis fluid |
| 11324 | pf-neut | % | % | 1292 | 974 | 89% | name+unit+values | 3.33 | [2, 3, 5, 7, 10, 16, 25, 44, 71] |  | A[30] |  |  | Neutrofiilit | Pleural fluid |  | Neutrophils/100 leukocytes in Pleural fluid |
| 11325 | pf-neut |  |  | 165 | 133 | 11% | name | 100 |  |  |  |  |  | Neutrofiilit | Pleural fluid |  | Neutrophils/100 leukocytes in Pleural fluid |
| 11326 | sy-neut | % | % | 1433 | 1027 | 86% | name+unit+values | 0 | [6, 15, 33, 52, 67, 78, 85, 90, 94] |  | N[8];A[211] |  |  | Neutrofiilit | Synovial fluid |  | Neutrophils/100 leukocytes in Synovial fluid |
| 11327 | sy-neut |  |  | 242 | 217 | 14% | name+values | 62.81 | [5, 26, 43, 56, 74, 82, 86, 89, 95] |  |  |  |  | Neutrofiilit | Synovial fluid |  | Neutrophils/100 leukocytes in Synovial fluid |

