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
Here is group 51.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 42868555 | Amyloid beta 40 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 1.000 | 0 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 0 |
| 36304419 | Bacteria [Presence] in Urine | LOINC | TRUE |  | 1.000 | 560,830 |
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 1.000 | 6,429,010 |
| 3042736 | Bacteria [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 0 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 1.000 | 598,290 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 1.000 | 85,160 |
| 3025941 | Bacteria identified in Stool by Culture | LOINC | TRUE |  | 1.000 | 307,380 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 252,239,060 |
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 262,177,290 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 16,728,500 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 164,852,120 |
| 3002568 | Complement factor B [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 5,710 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 28,332,170 |
| 1617024 | Amyloid beta 42 peptide/Amyloid beta 40 peptide [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.981 | 2,500 |
| 3025255 | Bacteria [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.980 | 17,025,660 |
| 3022392 | Complement factor Bb [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.960 | 0 |
| 3042810 | Amyloid beta 42 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.949 | 0 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.947 | 17,330 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.940 | 1,900 |
| 3009923 | Basophils/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.931 | 8,390 |
| 3021302 | Basophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.924 | 1,744,760 |
| 3013429 | Basophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.921 | 140,363,950 |
| 3042151 | Tau protein/Amyloid beta 42 peptide [Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.918 | 1,850 |
| 46236183 | Bacillus cereus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.917 | 0 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3009107 | Complement factor B [Mass/volume] in Body fluid | LOINC | TRUE |  | 0.915 | 0 |
| 1761482 | Bacteria [#/volume] in Urine by Culture | LOINC | TRUE | 10*6/L | 0.913 | 0 |
| 3023470 | Bacteria # 2 identified in Stool by Culture | LOINC | TRUE |  | 0.913 | 0 |
| 3020138 | Lactate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.913 | 1,082,580 |
| 3006550 | Complement factor Ba [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 0 |
| 3027651 | Basophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.909 | 5,629,740 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.908 | 9,500 |
| 3007783 | Galactose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.908 | 0 |
| 21491077 | Lactyl lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.907 | 0 |
| 3030548 | Basophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.903 | 1,330,220 |
| 3016114 | Bacteria identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.901 | 63,050 |
| 3005940 | Basophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.900 | 2,500 |
| 3010332 | Basophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.900 | 0 |
| 40762097 | Lactate [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.900 | 0 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 0.899 | 12,736,890 |
| 3020156 | D-Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3003776 | Bacteria # 4 identified in Stool by Culture | LOINC | TRUE |  | 0.899 | 0 |
| 3010316 | Galactose [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.897 | 0 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 3000521 | Bacteria # 3 identified in Stool by Culture | LOINC | TRUE |  | 0.896 | 0 |
| 3031040 | Bacteria [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.895 | 2,363,030 |
| 3000455 | Bacteria identified in Stool by Anaerobe culture | LOINC | TRUE |  | 0.894 | 0 |
| 3026119 | Basophils/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.893 | 8,670 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 3002687 | Bacteria # 5 identified in Stool by Culture | LOINC | TRUE |  | 0.893 | 0 |
| 37174109 | Complement factor B mass concentration in plasma | SNOMED | TRUE |  | 0.893 | 0 |
| 3001028 | Bacteria # 6 identified in Stool by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3053320 | Bacteria # 2 identified in Blood by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.890 | 2,402,890 |
| 3045498 | Galactose [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.888 | 0 |
| 3026621 | Complement factor H [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.887 | 2,400 |
| 42868556 | Amyloid beta 40 peptide [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.886 | 3,790 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 36303984 | Clostridium botulinum [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.885 | 0 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.883 | 144,830 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 0.881 | 197,850 |
| 1092182 | Bacteria [Presence] in Urine sediment by Microscopy | LOINC | TRUE |  | 0.881 | 0 |
| 44787049 | Basophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3014990 | Bacteria identified in Specimen by Sterile body fluid culture | LOINC | TRUE |  | 0.878 | 19,430 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3019001 | Bacteria identified in Body fluid by Anaerobe culture | LOINC | TRUE |  | 0.877 | 58,330 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 3005745 | Bacteria identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.876 | 69,300 |
| 3021056 | Basophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.876 | 0 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3049876 | Bacteria # 3 identified in Blood by Culture | LOINC | TRUE |  | 0.872 | 0 |
| 3022126 | Complement C3b [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.868 | 0 |
| 40762910 | Lactate [Moles/volume] in Serum or Plasma --post exercise | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 3008721 | Complement factor I [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 2,410 |
| 3021423 | Complement factor D [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 0 |
| 1617650 | Phosphorylated tau 181/Amyloid beta 42 peptide [Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.864 | 0 |
| 1092248 | Bacteria [#/area] in Urine sediment by Microscopy | LOINC | TRUE | /[HPF] | 0.863 | 0 |
| 3032172 | Bacteria [Presence] in Urine by Automated | LOINC | TRUE |  | 0.862 | 2,897,760 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.860 | 7,220 |
| 3032890 | Immature basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 1091309 | Bacteria [#/area] in Urine sediment | LOINC | TRUE | 10*6/L | 0.859 | 0 |
| 3014390 | Basophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.857 | 9,610 |
| 3030571 | Basophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.853 | 57,750 |
| 3019415 | Bacteria identified in Food by Culture | LOINC | TRUE |  | 0.853 | 0 |
| 3050954 | Galactose [Moles/volume] in DBS | LOINC | TRUE | mmol/L | 0.853 | 0 |
| 3004562 | Bacteria [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.852 | 16,579,350 |
| 3045560 | Bacteria # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.852 | 191,810 |
| 3043102 | Amyloid beta 42 peptide [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.852 | 3,850 |
| 3001793 | Complement C2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.851 | 8,240 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.851 | 3,902,940 |
| 3010897 | Bacteria # 2 identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.851 | 0 |
| 3046136 | Bacteria # 7 identified in Specimen by Culture | LOINC | TRUE |  | 0.851 | 0 |
| 40770955 | Bacteria identified in Blood product unit by Culture | LOINC | TRUE |  | 0.850 | 3,860 |
| 3043867 | Bacteria # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.850 | 0 |
| 3045058 | Bacteria # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.848 | 149,150 |
| 3009602 | Bacteria # 4 identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.848 | 0 |
| 3046647 | Bacteria # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.848 | 119,400 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 255,264,390 |
| 3041717 | Basophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.846 | 211,920 |
| 3030902 | Basophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.846 | 0 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.845 | 60,350 |
| 40768825 | Basophils [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 3043578 | Bacteria # 5 identified in Specimen by Culture | LOINC | TRUE |  | 0.844 | 108,580 |
| 3023764 | Bacteria identified in Specimen by Respiratory culture | LOINC | TRUE |  | 0.843 | 1,460,670 |
| 3006673 | Bacteria identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.842 | 8,950 |
| 3027689 | Bacteria # 3 identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.842 | 0 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.842 | 1,859,200 |
| 3010121 | Bacteria # 5 identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.840 | 0 |
| 3045490 | Galactose [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.840 | 0 |
| 3046905 | Bacteria [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.840 | 1,030 |
| 3043614 | Bacteria identified in Aspirate by Culture | LOINC | TRUE |  | 0.840 | 55,840 |
| 3040827 | Bacteria identified in Anal by Culture | LOINC | TRUE |  | 0.839 | 32,680 |
| 1469579 | Amyloid beta 42 peptide/Amyloid beta 40 peptide [Mass Ratio] in Plasma by LC/MS/MS | LOINC | TRUE | 1 | 0.839 | 0 |
| 1469525 | Bacteria identified in Pus by Culture | LOINC | TRUE |  | 0.838 | 0 |
| 3039448 | Bacteria identified in Bile fluid by Culture | LOINC | TRUE |  | 0.837 | 33,310 |
| 645382 | Bacteria [Measurement] in Urine | LOINC | FALSE |  | 0.836 | 0 |
| 1761492 | Campylobacter sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.832 | 0 |
| 3026950 | Bacteria [#/area] in Synovial fluid by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.828 | 0 |
| 3037244 | Yeast [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.827 | 4,990,050 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.824 | 0 |
| 1091758 | Aeromonas sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.822 | 0 |
| 36304847 | Helicobacter pylori [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.822 | 0 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.821 | 29,610 |
| 3028923 | Bacteria [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.816 | 6,735,360 |
| 1092178 | Bacteria [Presence] in Urine by Computer assisted method | LOINC | TRUE |  | 0.815 | 0 |
| 3006687 | Galactose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.815 | 48,070 |
| 37169940 | Galactose molar concentration in serum | SNOMED | TRUE |  | 0.812 | 0 |
| 3004684 | Galactose [Presence] in Blood | LOINC | TRUE |  | 0.812 | 0 |
| 3027190 | Salmonella enteritidis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.812 | 0 |
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.808 | 71,435,870 |
| 3015093 | Bacteria [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.807 | 8,220 |
| 3035583 | Leukocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.805 | 76,162,200 |
| 3029742 | Clostridium botulinum [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.805 | 0 |
| 3006284 | Serpulina hyodysenteria [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.803 | 0 |
| 3051303 | Mucus [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.801 | 1,335,990 |
| 1989355 | Bacilliform bacteria [#/volume] in Urine sediment by Automated count | LOINC | TRUE | 10*6/L | 0.800 | 0 |
| 3034949 | Yeast.hyphae [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.800 | 2,126,950 |
| 1091634 | Fungus [Presence] in Specimen | LOINC | TRUE |  | 0.798 | 0 |
| 3022036 | Colony count [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.795 | 131,340 |
| 1617460 | Apolipoprotein E [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.786 | 0 |
| 3013641 | Bacteroides fragilis Ag [Presence] in Specimen | LOINC | TRUE |  | 0.780 | 0 |
| 1092202 | Streptococcus pyogenes [Presence] in Specimen | LOINC | TRUE |  | 0.776 | 0 |
| 3965570 | Beta-Amyloid [Ratio] in Plasma by LC/MS/MS | LOINC | FALSE |  | 0.776 | 0 |
| 1091801 | Beta-Amyloid 1-42 and 1-40 panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.776 | 0 |
| 3028855 | Bacteria [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.775 | 54,870 |
| 1988166 | Bacteria [Presence] in Body fluid by Automated | LOINC | TRUE |  | 0.774 | 0 |
| 648891 | Bacteria [Measurement] in Urine sediment | LOINC | FALSE |  | 0.771 | 0 |
| 40767123 | Mycobacterium sp [Presence] in Blood by Organism specific culture | LOINC | TRUE |  | 0.756 | 0 |
| 1092057 | Bacteria [#/volume] in Semen by Culture | LOINC | TRUE | 10*9/L | 0.745 | 0 |
| 3024474 | Albumin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.742 | 109,580 |
| 3006581 | Other Antibiotic [Susceptibility] | LOINC | TRUE |  | 0.730 | 13,564,150 |
| 3023143 | Ciprofloxacin [Susceptibility] | LOINC | TRUE |  | 0.709 | 1,740,340 |
| 3025242 | Penicillin [Susceptibility] | LOINC | TRUE |  | 0.704 | 225,940 |
| 3965612 | Streptococcus agalactiae [Susceptibility] in Urine by Culture | LOINC | TRUE |  | 0.704 | 0 |
| 3034838 | Amoxicillin [Susceptibility] | LOINC | TRUE |  | 0.703 | 58,660 |
| 3042086 | Cefuroxime [Susceptibility] | LOINC | TRUE |  | 0.700 | 81,560 |
| 3009403 | Ampicillin [Susceptibility] | LOINC | TRUE |  | 0.700 | 1,371,460 |
| 3027141 | Cefotaxime [Susceptibility] | LOINC | TRUE |  | 0.700 | 269,690 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2334 | -bakt-he |  |  | 111 | 65 | 100% | name | 100 |  |  |  |  |  |  |  | Antibiotic sensitivity | Bacteria [Susceptibility] in Specimen |
| 2335 | -bakt-lm |  |  | 545 | 265 | 100% | name | 100 |  |  |  |  |  |  |  | Species identification | Bacteria identified in Specimen |
| 2336 | b-ba/abs | e9/l | e9/l | 2103 | 642 | 100% | name+unit+values | 0 | [0.02, 0.02, 0.03, 0.03, 0.03, 0.04, 0.05, 0.05, 0.07] |  |  |  |  |  | Blood |  | Basophils [#/volume] in Blood |
| 2337 | b-bakt-vi |  |  | 1756 | 907 | 100% | name | 100 |  |  |  | NEG 20% |  |  | Blood | Culture | Bacteria identified in Blood by Culture |
| 2338 | b-baktsvi |  |  | 6515 | 2453 | 100% | name | 100 |  |  |  | POS 2%, NEG 92% |  |  | Blood |  | Bacteria [Presence] in Blood by Culture |
| 2339 | b-baktvi. |  |  | 2240 | 934 | 100% | name | 100 |  |  |  | NEG 3% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 2340 | b-baktvij |  |  | 1818 | 537 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 2341 | b-bas | % | % | 15327 | 10586 | 59% | name+unit+values | 0 | [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.9, 1, 1] | AF[0,1] AM[0,1] | H[1509] |  |  |  | Blood |  | Basophils/100 leukocytes in Blood |
| 2342 | b-bas | e9/l | e9/l | 10542 | 1961 | 41% | name+unit+values | 0 | [0.01, 0.01, 0.02, 0.02, 0.03, 0.03, 0.04, 0.05, 0.06] | AF[0,0.2] AM[0,0.2] MF[0,0.2] | N[9907];A[19];H[46] |  |  |  | Blood |  | Basophils [#/volume] in Blood |
| 2343 | b-bas |  |  | 119 | 111 | 0% | name | 100 |  | AF[0,0.2] AM[0,0.2] | N[6] |  |  |  | Blood |  | Basophils [#/volume] in Blood |
| 2344 | b-basabs | e9/l | e9/l | 108 | 88 | 100% | name+unit+values | 0 | [0.02, 0.03, 0.03, 0.04, 0.04, 0.04, 0.05, 0.06, 0.07] |  |  |  |  |  | Blood |  | Basophils [#/volume] in Blood |
| 2345 | b-basof | e9/l | e9/l | 25863 | 10127 | 100% | name+unit+values | 0 | [0.02, 0.03, 0.03, 0.04, 0.04, 0.05, 0.06, 0.07, 0.08] | AF[0,0.1] AM[0,0.1] MF[0,0.1] | A[1042] |  |  |  | Blood |  | Basophils [#/volume] in Blood |
| 2346 | b-gal | mmol/l | mmol/l | 1067 | 126 | 99% | name+unit+values | 2.16 | [0.48, 0.87, 1.32, 1.91, 2.55, 3.13, 3.7, 4.44, 5.25] |  |  |  | B -Galaktoosi |  | Blood |  | Galactose [Moles/volume] in Blood |
| 2347 | bakteerit |  |  | 9313 | 5285 | 100% | name | 100 |  |  | N[1217] | POS <1%, NEG 65% |  |  |  |  | Bacteria [Presence] in Specimen |
| 2348 | basof | % | % | 18762 | 13271 | 100% | name+unit+values | 0 | [0.2, 0.2, 0.3, 0.4, 0.5, 0.5, 0.6, 0.8, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[7];H[1524] |  |  |  |  |  | Basophils/100 leukocytes in Blood |
| 2349 | d-baktvi |  |  | 120 | 107 | 100% | name | 100 |  |  |  |  |  | Bakteeri, viljely; -Bakteeri, viljely; Bakteeri, viljely suonikanyylista; Bakteeri, viljely peritoneaalidialyysinesteestä |  |  | Bacteria identified in Body fluid by Culture |
| 2350 | f-bacevi |  |  | 118 | 115 | 100% | name | 100 |  |  |  |  |  |  | Feces |  | Bacillus cereus [Presence] in Stool by Organism specific culture |
| 2351 | f-baktvip |  |  | 17335 | 13603 | 100% | name | 100 |  |  | N[6527];A[1010] | NEG <1% |  |  | Feces |  | Bacteria identified in Stool by Culture |
| 2352 | l-bas | % | % | 9123 | 2482 | 99% | name+unit+values | 0 | [0.1, 0.2, 0.3, 0.4, 0.4, 0.5, 0.6, 0.7, 0.9] | AF[0,1] AM[0,1] MF[0,1] | N[5789];A[520] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 2353 | l-bas |  |  | 106 | 67 | 1% | name | 100 |  | AF[0,1] AM[0,1] |  |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 2354 | l-baso-hy | % | % | 144 | 121 | 96% | name+unit+values | 0.69 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 2355 | l-baso-kd | % | % | 111 | 56 | 100% | name+unit | 0 |  | AM[0,1] |  |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood by Automated count |
| 2356 | l-baso-m | % | % | 6826 | 2076 | 90% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 1, 2] | AF[,1] AM[,1] MF[,1] MM[,1] | N[26];A[1342] |  |  |  | Leukocyte | Supine (lying down) | Basophils/100 leukocytes in Blood by Manual count |
| 2357 | l-baso-m |  |  | 765 | 352 | 10% | name+values | 47.06 | [0, 0, 0, 0, 0, 1, 1, 1, 2] | AF[0,1] AM[,1] MF[,1] | N[71];A[115] |  |  |  | Leukocyte | Supine (lying down) | Basophils/100 leukocytes in Blood by Manual count |
| 2358 | l-basof | % | % | 105413 | 22698 | 100% | name+unit+values | 0 | [0, 0, 1, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | A[5933] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 2359 | l-basof |  |  | 306 | 217 | 0% | name | 100 |  | AF[0,1] AM[0,1] |  |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 2360 | li-ba42/40 |  |  | 358 | 351 | 100% | name+values | 0.56 | [0.042, 0.053, 0.061, 0.08, 0.09, 0.105, 0.13, 0.16, 0.2] | AF[0.07,] AM[0.07,] | A[169] |  |  |  | Cerebrospinal fluid |  | Amyloid beta 42 peptide/Amyloid beta 40 peptide [Ratio] in Cerebral spinal fluid |
| 2361 | li-bam40 |  |  | 109 | 109 | 62% | name+values | 3.67 | [5130, 6474, 7710, 8350, 9310, 10100, 11200, 12400, 13900] |  |  |  |  |  | Cerebrospinal fluid |  | Amyloid beta 40 peptide [Mass/volume] in Cerebral spinal fluid |
| 2362 | p-fakb | g/l | g/l | 120 | 114 | 77% | name+unit+values | 0 | [0.14, 0.16, 0.18, 0.2, 0.21, 0.21, 0.23, 0.26, 0.3] |  |  |  | P -Faktori B |  | Plasma |  | Complement factor B [Mass/volume] in Serum or Plasma |
| 2363 | p-lakthoi |  |  | 228 | 188 | 88% | name+values | 0 | [0.75, 0.9, 1.02, 1.13, 1.22, 1.38, 1.59, 1.91, 2.56] |  | A[36] |  |  |  | Plasma |  | Lactate [Moles/volume] in Serum or Plasma |
| 2364 | ts-basave |  |  | 591 | 527 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  |  |
| 2365 | u-bact |  |  | 4569 | 3399 | 100% | name+values | 19.15 | [0.9, 2.9, 4.9, 9.2, 17.8, 36.4, 89, 322.4, 1910] |  | N[31] |  |  |  | Urine |  | Bacteria [#/volume] in Urine |
| 2366 | u-bakt | e6/l | e6/l | 12886 | 3692 | 3% | name+unit+values | 0 | [1, 2, 4, 6, 13, 30, 94, 551, 5242] | AF[0,70] AM[0,70] MF[0,70] MM[0,70] | A[4145];H[10] |  |  |  | Urine |  | Bacteria [#/volume] in Urine |
| 2367 | u-bakt | estimate | estimate | 14086 | 7463 | 3% | name+unit | 99.67 |  |  |  |  |  |  | Urine |  | Bacteria [Presence] in Urine |
| 2368 | u-bakt |  |  | 398476 | 120981 | 94% | name+values | 99.75 | [0, 0, 0, 0, 0, 0, 0, 1, 3] | AF[0,70] AM[0,70] | N[110163];A[5074] | POS 27%, NEG 55%, ABOVE <1% |  |  | Urine |  | Bacteria [Presence] in Urine |
| 2369 | u-bakt-vi |  |  | 14927 | 4992 | 100% | name | 100 |  |  | A[868] | POS <1%, NEG 27%, ABOVE 12%, BELOW <1% |  |  | Urine | Culture | Bacteria identified in Urine by Culture |
| 2370 | u-bakt. | u/field | u/field | 554 | 314 | 25% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[554] |  |  |  | Urine |  | Bacteria [#/area] in Urine by Microscopy high power field |
| 2371 | u-bakt. |  |  | 1622 | 514 | 75% | name | 100 |  |  | N[1622] | POS 1% |  |  | Urine |  | Bacteria [Presence] in Urine |
| 2372 | u-baktb |  |  | 210 | 145 | 100% | name+values | 4.29 | [1.7, 6, 11.7, 19.5, 30.2, 63.8, 182.2, 2103, 10880] |  | N[210] |  |  |  | Urine |  | Bacteria [#/volume] in Urine |
| 2373 | u-baktbv | e6/l | e6/l | 3962 | 1595 | 98% | name+unit+values | 0 | [1, 2, 4, 7, 16, 44, 169, 1231, 12900] |  |  |  |  |  | Urine |  | Bacteria [#/volume] in Urine |
| 2374 | u-bakteeri |  |  | 3074 | 2144 | 100% | name | 100 |  |  |  | POS 36%, NEG 44% |  |  | Urine |  | Bacteria [Presence] in Urine |
| 2375 | u-bakteerit | e6/l | e6/l | 2619 | 1164 | 9% | name+unit+values | 0 | [1, 4, 7, 16, 45, 173, 950, 7155, 27360] | AF[0,70] AM[0,70] | N[23];A[12];H[1202] |  |  |  | Urine |  | Bacteria [#/volume] in Urine |
| 2376 | u-bakteerit |  |  | 28089 | 14366 | 91% | name | 99.97 |  | AF[0,70] AM[0,70] | N[1514];A[130] | POS 15%, NEG 54% |  |  | Urine |  | Bacteria [#/volume] in Urine |
| 2377 | u-baktjvi. |  |  | 11571 | 3971 | 100% | name | 100 |  |  | N[20];A[1815] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 2378 | u-baktla |  |  | 4577 | 2146 | 100% | name | 100 |  |  |  | POS 15%, NEG 77% |  |  | Urine |  | Bacteria [Presence] in Urine |
| 2379 | u-baktnim |  |  | 111 | 66 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Bacteria identified in Urine |
| 2380 | u-bakts |  |  | 1045 | 571 | 100% | name | 100 |  |  | N[1045] | NEG 24% |  |  | Urine |  | Bacteria [Presence] in Urine |
| 2381 | u-baktseu |  |  | 39889 | 9826 | 100% | name | 100 |  |  | N[15801] | NEG 28% |  |  | Urine |  | Bacteria [Presence] in Urine |
| 2382 | u-baktsjvi |  |  | 560 | 478 | 100% | name | 100 |  |  | A[32] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 2383 | u-bakttun |  |  | 653 | 297 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Bacteria identified in Urine |
| 2384 | u-baktv |  |  | 1155 | 311 | 100% | name | 100 |  |  |  | NEG 39%, ABOVE 29%, BELOW 7% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 2385 | u-baktvi/ |  |  | 563 | 245 | 100% | name | 100 |  |  |  | NEG 44%, ABOVE 16%, BELOW 7% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 2386 | u-baktvtk |  |  | 1638 | 697 | 100% | name | 100 |  |  |  | NEG 41%, ABOVE 9%, BELOW 3% |  |  | Urine |  | Bacteria identified in Urine by Culture |

