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
Here is group 262.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3004809 | Band form neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 19,107,730 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 252,239,060 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 255,264,390 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 164,852,120 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 169,163,810 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 1.000 | 1,990,990 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 280,827,340 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 184,384,600 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 263,055,230 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 276,690,310 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 162,710,420 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 85,270 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 1.000 | 102,610 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,420 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 58,800 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 88,370 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 36,910 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 48,290 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,120 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 282,512,310 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 142,440,150 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 18,073,290 |
| 3007238 | Nucleated erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 20,005,040 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.955 | 4,637,190 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.952 | 16,728,500 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.951 | 325,230 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.948 | 9,813,340 |
| 3035848 | Granulocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.948 | 53,320 |
| 3023099 | Granulocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.947 | 28,640 |
| 3020853 | Mononuclear cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.944 | 48,480 |
| 3037429 | Mononuclear cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.943 | 26,140 |
| 3034152 | Mononuclear cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.941 | 16,830 |
| 3009490 | Mononuclear cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.941 | 33,060 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 25,690 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 3017161 | Band form neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.935 | 614,200 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.934 | 7,427,620 |
| 3022005 | Segmented neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.933 | 680,130 |
| 42868524 | Mononuclear cells/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 3036468 | Granulocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.932 | 19,520 |
| 42868526 | Granulocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 42868525 | Granulocytes/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.931 | 0 |
| 3007591 | Band form neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.930 | 6,906,650 |
| 3006135 | Nucleated erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.930 | 9,040,580 |
| 40765176 | Nucleated erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.928 | 0 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.927 | 1,878,280 |
| 42868549 | Mononuclear cells/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.927 | 0 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.925 | 158,057,640 |
| 3013260 | Lymphocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.924 | 84,940 |
| 42868550 | Granulocytes/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.923 | 0 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.922 | 10,781,090 |
| 3013429 | Basophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.921 | 140,363,950 |
| 3033622 | Lymphocytes/Leukocytes in Specimen by Automated count | LOINC | TRUE | % | 0.920 | 353,140 |
| 42868528 | Mononuclear cells/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.920 | 0 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.920 | 267,035,210 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.920 | 20,300 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.919 | 23,920 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.918 | 27,380 |
| 3038104 | Monocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.917 | 2,797,130 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.917 | 153,493,630 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.917 | 5,701,050 |
| 40765009 | Nucleated erythrocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*9/L | 0.916 | 0 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.915 | 137,788,160 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 1,283,810 |
| 3039367 | Monocytes+Macrophages/Leukocytes in Blood | LOINC | TRUE | % | 0.914 | 0 |
| 3045984 | Lymphoblasts [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 0 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.913 | 33,315,770 |
| 3028920 | Lymphocytes Immunoblastic [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.913 | 0 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.911 | 68,730 |
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 0.910 | 262,177,290 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.909 | 2,680 |
| 3027651 | Basophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.909 | 5,629,740 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.906 | 1,900 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.906 | 2,658,390 |
| 3000919 | Neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.906 | 79,580 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 143,776,910 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.904 | 17,330 |
| 3030548 | Basophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.903 | 1,330,220 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.902 | 80,500 |
| 3017128 | Prolymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.902 | 1,820 |
| 40768823 | Lymphocytes [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.902 | 0 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 2,504,440 |
| 3035572 | Variant lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 110,060 |
| 3029185 | Lymphocytes Plasmacytoid [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.900 | 16,240 |
| 3033483 | Monocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.899 | 28,960 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.899 | 3,280 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.898 | 5,093,210 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.898 | 220,404,730 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.897 | 20,710 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 1,335,220 |
| 3037577 | Monocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.892 | 68,730 |
| 3004411 | Monocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.892 | 79,190 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.890 | 67,960 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.890 | 1,809,660 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.888 | 5,898,250 |
| 3032917 | Immature eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3031141 | Monocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 1,329,820 |
| 3009923 | Basophils/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.887 | 8,390 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 3,885,950 |
| 3037285 | Segmented neutrophils/cells in Bone marrow | LOINC | TRUE | % | 0.886 | 22,720 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 14,850 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 11,070 |
| 3043387 | Monocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.885 | 78,870 |
| 3031781 | Immature monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.882 | 13,205,110 |
| 3011136 | Eosinophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.882 | 7,070 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.882 | 28,650 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.881 | 1,650 |
| 44787042 | Monocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3031467 | Mononuclear cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 44787049 | Basophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 40765175 | Nucleated erythrocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*6/L | 0.879 | 0 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.878 | 108,200 |
| 40765174 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*6/L | 0.878 | 0 |
| 3042845 | Band form neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.876 | 0 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.875 | 0 |
| 3019580 | Neutrophils/Leukocytes in Cerebral spinal fluid by Microscopy | LOINC | TRUE | % | 0.874 | 0 |
| 3011185 | Granulocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.874 | 19,828,660 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.874 | 11,540 |
| 3042424 | Monocytoid cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.873 | 17,060 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.873 | 9,500 |
| 3016970 | Eosinophils/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.872 | 221,780 |
| 3013084 | Monocytes Abnormal/Leukocytes in Blood | LOINC | TRUE | % | 0.872 | 0 |
| 3023500 | Segmented neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.872 | 71,460 |
| 44787047 | Eosinophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.871 | 0 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.871 | 1,803,510 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.870 | 0 |
| 3005940 | Basophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.870 | 2,500 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 3030345 | Segmented neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.869 | 0 |
| 3019402 | Monocytes Abnormal/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.869 | 4,810 |
| 3006032 | Nucleated erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.869 | 49,780 |
| 3013942 | Lymphocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.868 | 11,050 |
| 3031793 | Immature monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.868 | 0 |
| 3014725 | Band form neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.867 | 141,640 |
| 3030357 | Immature monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.866 | 0 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.866 | 1,185,480 |
| 3021855 | Mononuclear cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.865 | 4,680 |
| 3026260 | Monocytes Abnormal [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.865 | 7,850 |
| 3026397 | Monocytes+Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.865 | 40,970 |
| 3010332 | Basophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.864 | 0 |
| 3017900 | Segmented neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.864 | 6,520 |
| 1616424 | Nucleated erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.864 | 0 |
| 3011429 | Monocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.863 | 10,660 |
| 3030884 | Polymorphonuclear cells [#/volume] in Cerebral spinal fluid | LOINC | FALSE |  | 0.862 | 53,660 |
| 3031368 | Variant lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.862 | 287,160 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.861 | 375,926,800 |
| 3032890 | Immature basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 3026514 | Neutrophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.860 | 36,630 |
| 44787043 | Monocytes/Leukocytes in Cord blood | LOINC | TRUE | % | 0.860 | 0 |
| 3003611 | Monocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.859 | 67,380 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.858 | 0 |
| 3031805 | Promonocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.858 | 66,730 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3003540 | Lymphocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.856 | 88,370 |
| 1091122 | Band form neutrophils [Presence] in Blood | LOINC | TRUE |  | 0.850 | 0 |
| 1989444 | Band form neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.849 | 0 |
| 3015233 | Abnormal lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.848 | 5,924,150 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.847 | 25,700 |
| 3041717 | Basophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.846 | 211,920 |
| 3030902 | Basophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.846 | 0 |
| 40768825 | Basophils [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 40759893 | Lymphocytes/Leukocytes in Tissue | LOINC | TRUE | % | 0.841 | 0 |
| 43055369 | Neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.840 | 5,500 |
| 3026462 | Lymphocytes clefted/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 0 |
| 3032072 | Eosinophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.836 | 1,110 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 40766108 | Lactoferrin [Presence] in Stool | LOINC | TRUE |  | 0.830 | 19,070 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.830 | 3,530 |
| 3028895 | Lymphoblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.830 | 1,750 |
| 36203863 | Transferrin.gastrointestinal [Mass/volume] in Stool by Immunoassay | LOINC | TRUE | ug/L | 0.802 | 0 |
| 3039568 | Lactoferrin [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.766 | 19,040 |
| 3035602 | Porphyrins [Presence] in Stool | LOINC | TRUE |  | 0.766 | 0 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.753 | 15,200 |
| 3024733 | Bilirubin.total [Presence] in Stool | LOINC | TRUE |  | 0.751 | 12,830 |
| 3013547 | Lactoferrin [Presence] in Stool by Latex agglutination | LOINC | TRUE |  | 0.750 | 36,810 |
| 648574 | Lactoferrin [Measurement] in Stool | LOINC | FALSE |  | 0.740 | 0 |
| 3042734 | Beta-2 transferrin [Presence] in Serum | LOINC | TRUE |  | 0.740 | 0 |
| 3009549 | Trypsin [Presence] in Stool | LOINC | TRUE |  | 0.740 | 2,850 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11328 | as-leukosyytit,liuskatumaiset | % | % | 111 | 41 | 82% | name+unit | 0 |  |  |  |  |  |  | Ascitic fluid |  | Polymorphonuclear cells/100 leukocytes in Peritoneal fluid |
| 11329 | as-leukosyytit,yksitumaiset | % | % | 111 | 41 | 82% | name+unit | 0 |  |  |  |  |  |  | Ascitic fluid |  | Mononuclear cells/100 leukocytes in Peritoneal fluid |
| 11330 | b-eosinofiilit,lukumäärä | e9/l | e9/l | 2863 | 904 | 100% | name+unit+values | 0 | [0.01, 0.06, 0.09, 0.12, 0.15, 0.18, 0.22, 0.27, 0.38] | AF[0.03,0.44] AM[0.03,0.44] | N[21];A[116];L[299];H[156] |  |  |  | Blood |  | Eosinophils [#/volume] in Blood |
| 11331 | b-erytroblastit,absoluuttiset,automaattidiffi | e9/l | e9/l | 11113 | 6063 | 95% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[808] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood by Automated count |
| 11332 | b-erytroblastit,absoluuttiset,automaattidiffi |  |  | 525 | 424 | 5% | name+values | 50.48 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[182] | BELOW 49% |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood by Automated count |
| 11333 | b-lymfosyytit,lukumäärä | e9/l | e9/l | 158 | 74 | 77% | name+unit+values | 0 | [0.7, 1, 1.2, 1.5, 1.9, 3, 4.2, 5.2, 7.6] |  | L[48];H[57] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 11334 | b-lymfosyytit,lukumäärä,mikroskoopissa |  |  | 147 | 61 | 100% | name+values | 0 | [0.8, 1, 1.5, 2.1, 3.8, 4.4, 5, 6.7, 8.4] |  | A[116] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood by Manual count |
| 11335 | b-neutrofiilit,lukumäärä | e9/l | e9/l | 3154 | 947 | 100% | name+unit+values | 0 | [2.09, 2.72, 3.23, 3.65, 4.04, 4.52, 5.16, 6.19, 8.12] | AF[1.5,6.7] AM[1.5,6.7] | N[22];A[127];L[119];H[390] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 11336 | b-neutrofiilitabsoluuttinenarvo | e9/l | e9/l | 204 | 121 | 100% | name+unit+values | 0 | [2.1, 2.61, 3.07, 3.42, 3.9, 4.35, 4.97, 5.87, 8.06] |  | N[96];A[34] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 11337 | basofiilit,absol.arvot | e9/l | e9/l | 28314 | 9691 | 93% | name+unit+values | 0 | [0.02, 0.02, 0.03, 0.04, 0.04, 0.05, 0.05, 0.06, 0.08] | AF[0.01,0.09] AM[0.01,0.09] MM[0,0.1] | N[25325];A[279];L[362];H[1147] |  |  |  |  |  | Basophils [#/volume] in Blood |
| 11338 | basofiilit,absol.arvot |  |  | 2070 | 807 | 7% | name | 100 |  | AF[0.01,0.09] AM[0.01,0.09] | N[20] |  |  |  |  |  | Basophils [#/volume] in Blood |
| 11339 | basofiilit,absoluuttiset | e9/l | e9/l | 148 | 99 | 94% | name+unit+values | 0 | [0.02, 0.03, 0.03, 0.04, 0.04, 0.05, 0.05, 0.06, 0.08] |  |  |  |  |  |  |  | Basophils [#/volume] in Blood |
| 11340 | eosinofiilit,absol.arvot | e9/l | e9/l | 28914 | 9984 | 93% | name+unit+values | 0 | [0.03, 0.06, 0.09, 0.12, 0.15, 0.18, 0.22, 0.28, 0.39] | AF[0.01,0.45] AM[0.01,0.45] MM[0,0.3] | N[24341];A[610];L[1112];H[1718] |  |  |  |  |  | Eosinophils [#/volume] in Blood |
| 11341 | eosinofiilit,absol.arvot |  |  | 2060 | 805 | 7% | name | 100 |  | AF[0.01,0.45] AM[0.01,0.45] | N[20] |  |  |  |  |  | Eosinophils [#/volume] in Blood |
| 11342 | f-transfo |  |  | 116 | 91 | 100% | name | 100 |  |  | A[29] | NEG 70% |  | Lymfoblastitransformaatio | Feces |  | Transferrin [Presence] in Stool |
| 11343 | l-basofiilit,automaatio | % | % | 15896 | 5750 | 98% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[495];A[2206];H[124] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood by Automated count |
| 11344 | l-basofiilit,automaatio |  |  | 263 | 222 | 2% | name+values | 1.9 | [0, 0, 0, 1, 1, 1, 1, 1, 1] | AF[0,1] | N[227] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood by Automated count |
| 11345 | l-eosinofiilit,automaatio | % | % | 15896 | 5750 | 100% | name+unit+values | 0 | [1, 1, 2, 2, 3, 3, 4, 5, 6] | AF[1,6] AM[1,6] | N[454];A[4243];L[122];H[145] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood by Automated count |
| 11346 | l-eosnofiilit,automaatio |  |  | 259 | 219 | 100% | name+values | 0 | [0, 1, 1, 2, 2, 3, 4, 4, 6] | AF[1,6] | N[176];L[58];H[25] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood by Automated count |
| 11347 | l-lylymfosyytit,absoluuttiset/tvk | % | % | 104 | 78 | 100% | name+unit+values | 0 | [21, 25, 27, 29, 31, 33, 36, 40, 43] | AF[20,45] AM[20,45] | N[93];A[11] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 11348 | l-lymfoosyytit,automaatio |  |  | 260 | 220 | 100% | name+values | 0 | [13, 18, 20, 23, 26, 29, 33, 36, 40] | AF[20,45] | N[171];L[75];H[14] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 11349 | l-lymfosyytit,automaatio | % | % | 27348 | 10057 | 100% | name+unit+values | 0 | [15, 20, 24, 27, 29, 32, 35, 39, 44] | AF[20,45] AM[20,45] MF[20,45] | N[3954];A[7488];L[89];H[39] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 11350 | l-monosmonosyytit,absoluuttiset/tvk | % | % | 104 | 78 | 100% | name+unit+values | 0 | [7, 8, 8, 8, 9, 9, 10, 10, 11] | AF[1,11] AM[1,11] | N[95];A[9] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 11351 | l-monosyytit,automaatio | % | % | 27343 | 10057 | 99% | name+unit+values | 0 | [6, 7, 7, 8, 9, 9, 10, 11, 13] | AF[1,11] AM[1,11] MF[1,11] | N[4148];A[5265];H[159] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood by Automated count |
| 11352 | l-monosyytit,automaatio |  |  | 283 | 238 | 1% | name+values | 8.48 | [6, 7, 7, 8, 8, 9, 10, 11, 13] | AF[1,11] AM[1,11] | N[213];H[54] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood by Automated count |
| 11353 | l-neutneutrofiilit,absoluuttiset/tvk | % | % | 104 | 78 | 100% | name+unit+values | 0 | [44, 46, 49, 54, 57, 58, 61, 64, 67] | AF[41,81] AM[41,81] |  |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 11354 | l-neutrofiilit,automaatio | % | % | 27346 | 10057 | 99% | name+unit+values | 0 | [41, 47, 51, 54, 57, 60, 63, 67, 73] | AF[41,81] AM[41,81] MF[41,81] | N[4204];A[3259];L[41];H[13] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 11355 | l-neutrofiilit,automaatio |  |  | 321 | 264 | 1% | name+values | 19 | [44, 49, 54, 57, 61, 64, 67, 71, 76] | AF[41,81] AM[41,81] | N[239];L[19];H[9] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 11356 | l-neutrofiilit,liuskatumaiset | % | % | 5173 | 1725 | 98% | name+unit+values | 0 | [19, 36, 45, 52, 59, 65, 71, 77, 84] | AF[41,81] AM[41,81] | N[2887];A[1937];L[45];H[27] |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 11357 | l-neutrofiilit,liuskatumaiset |  |  | 113 | 81 | 2% | name | 44.25 |  | AF[41,81] AM[41,81] | N[43];A[29] |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 11358 | l-neutrofiilit,sauvatumaiset | % | % | 5094 | 1711 | 99% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 5] | AF[0,5] AM[0,5] | N[4190];A[436] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 11359 | li-leukosyytit,liuskatumaiset |  |  | 283 | 237 | 85% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid |
| 11360 | li-leukosyytit,yksitumaiset |  |  | 283 | 237 | 85% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Mononuclear cells/100 leukocytes in Cerebral spinal fluid |
| 11361 | lymfosyytit,absol.arvot | e9/l | e9/l | 30936 | 10117 | 99% | name+unit+values | 0 | [0.84, 1.12, 1.35, 1.54, 1.74, 1.95, 2.2, 2.53, 3.06] | AF[1.2,3.5] AM[1.2,3.5] MM[1,4.5] | N[21096];A[1229];L[6157];H[1437] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 11362 | lymfosyytit,absol.arvot |  |  | 212 | 161 | 1% | name | 100 |  |  |  |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 11363 | lymfosyytit,absoluuttiset | e9/l | e9/l | 152 | 101 | 94% | name+unit+values | 0 | [1.05, 1.26, 1.42, 1.61, 1.74, 1.89, 2.06, 2.21, 2.5] |  | N[115];A[37] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 11364 | monosyytit,absol.arvot | e9/l | e9/l | 27352 | 9105 | 93% | name+unit+values | 0 | [0.35, 0.42, 0.48, 0.53, 0.58, 0.63, 0.7, 0.79, 0.93] | AF[0.2,0.8] AM[0.2,0.8] MM[0,0.5] | N[20729];A[694];L[417];H[4476] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 11365 | monosyytit,absol.arvot |  |  | 2072 | 808 | 7% | name | 100 |  | AF[0.2,0.8] AM[0.2,0.8] | N[20] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 11366 | monosyytit,absoluuttiset | e9/l | e9/l | 150 | 100 | 94% | name+unit+values | 0 | [0.26, 0.3, 0.33, 0.37, 0.41, 0.45, 0.5, 0.54, 0.61] |  | N[143];A[7] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 11367 | monosyytitabsol.arvot | e9/l | e9/l | 1582 | 1111 | 100% | name+unit+values | 0 | [0.33, 0.38, 0.43, 0.46, 0.51, 0.55, 0.6, 0.66, 0.77] | AF[0.2,0.8] AM[0.2,0.8] | N[1449];A[133] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 11368 | neutrofiilit,absol.arvot | e9/l | e9/l | 41605 | 13635 | 99% | name+unit+values | 0 | [1.97, 2.54, 2.99, 3.39, 3.82, 4.31, 4.92, 5.83, 7.41] | AF[1.6,6.2] AM[1.6,6.2] MF[1.6,7.5] MM[1.6,7.5] | N[21497];A[3585];L[1565];H[4362] |  |  |  |  |  | Neutrophils [#/volume] in Blood |
| 11369 | neutrofiilit,absol.arvot |  |  | 278 | 221 | 1% | name | 100 |  | AF[1.6,6.2] AM[1.6,6.2] |  |  |  |  |  |  | Neutrophils [#/volume] in Blood |
| 11370 | neutrofiilit,absoluuttiset | e9/l | e9/l | 152 | 101 | 94% | name+unit+values | 0 | [1.73, 2.17, 2.67, 3.03, 3.46, 3.84, 4.45, 5.09, 6.33] |  | N[130];A[22] |  |  |  |  |  | Neutrophils [#/volume] in Blood |
| 11371 | neutrofiilit.absol.arvot | e9/l | e9/l | 1613 | 1115 | 100% | name+unit+values | 0 | [2.07, 2.56, 2.9, 3.26, 3.58, 4, 4.47, 5.05, 6.07] | AF[1.6,6.2] AM[1.6,6.2] | N[1411];A[202] |  |  |  |  |  | Neutrophils [#/volume] in Blood |
| 11372 | pf-leukosyytit,liuskatumaiset | % | % | 163 | 130 | 84% | name+unit+values | 0 | [3, 5, 7, 12, 18, 26, 38, 63, 82] |  | A[30];H[75] |  |  |  | Pleural fluid |  | Polymorphonuclear cells/100 leukocytes in Pleural fluid |
| 11373 | pf-leukosyytit,yksitumaiset | % | % | 163 | 130 | 85% | name+unit+values | 0 | [18, 37, 62, 74, 82, 88, 93, 95, 97] |  | A[30];L[75] |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 11374 | sy-leukosyytit,liuskatumaiset | % | % | 270 | 225 | 76% | name+unit+values | 0 | [11, 28, 46, 67, 77, 84, 88, 91, 94] |  | N[17];A[73];H[71] |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 11375 | sy-leukosyytit,yksitumaiset | % | % | 270 | 225 | 76% | name+unit+values | 0 | [6, 9, 12, 16, 23, 33, 53, 72, 89] |  | N[17];A[73];L[71] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |

