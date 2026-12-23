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
Here is group 122.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 71,435,870 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 667,050 |
| 3009220 | Epithelial cells.squamous [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.974 | 4,177,890 |
| 3001008 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.950 | 11,910,750 |
| 3043366 | Epithelial cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.928 | 463,900 |
| 3015023 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.925 | 3,211,370 |
| 3042062 | Epithelial cells.non-squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.924 | 4,094,730 |
| 3030306 | Epithelial cells.non-squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.921 | 33,740 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.919 | 211,150 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.915 | 139,050 |
| 3029879 | Epithelial cells.squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.915 | 208,750 |
| 3029071 | Hemoglobin F/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.909 | 18,170 |
| 3011760 | Epithelial cells.extrarenal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.906 | 50,240 |
| 1092204 | Epithelial cells.squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.905 | 0 |
| 1092420 | Epithelial cells.non-squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.905 | 0 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.897 | 0 |
| 3020322 | Bladder cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.891 | 0 |
| 3018738 | Hemoglobin F/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.888 | 990,390 |
| 3020277 | Hemoglobin F1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.877 | 0 |
| 3043863 | Epithelial casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.876 | 0 |
| 1092089 | Epithelial cells.squamous [Presence] in Urine | LOINC | TRUE |  | 0.873 | 0 |
| 3020297 | Epithelial cells.renal [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.870 | 71,820 |
| 3046731 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.869 | 154,750 |
| 40768448 | T-cell subsets CD4 and CD8 panel - Blood | LOINC | TRUE |  | 0.868 | 21,710 |
| 1092007 | Epithelial cells.non-squamous [Presence] in Urine | LOINC | TRUE |  | 0.867 | 0 |
| 36031367 | Epithelial cells.squamous [#/volume] in Sputum by Manual count | LOINC | TRUE | 10*6/L | 0.866 | 0 |
| 3045405 | Hemoglobin F/Hemoglobin.total in Blood by Electrophoresis | LOINC | TRUE | % | 0.861 | 108,140 |
| 1091537 | Epithelial cells.squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.859 | 0 |
| 3041412 | Epithelial cells.non-squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.856 | 186,910 |
| 3966064 | B-cell CD19 and CD20 subsets panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.856 | 0 |
| 3029162 | Epithelial cells.squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.854 | 6,848,910 |
| 3019724 | CD34 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 8,190 |
| 1091041 | Epithelial cells.non-squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.853 | 0 |
| 3024867 | Hemoglobin F/Hemoglobin.total in Blood from Newborn | LOINC | TRUE | % | 0.847 | 0 |
| 3047166 | Epithelial cells [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.844 | 162,840 |
| 42869619 | Hemoglobin F/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.842 | 0 |
| 36032396 | Epithelial cells.squamous [#/volume] in Bronchial specimen by Manual count | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 3018663 | Hemoglobin F/Hemoglobin.total in Amniotic fluid | LOINC | TRUE | % | 0.841 | 0 |
| 40768447 | T-cell helper (CD4) subset panel - Blood | LOINC | TRUE |  | 0.836 | 14,730 |
| 3003515 | Hemoglobin F/Hemoglobin.total in Blood by Kleihauer-Betke method | LOINC | TRUE | % | 0.835 | 67,410 |
| 647537 | Epithelial cells [Measurement] in Urine sediment | LOINC | FALSE |  | 0.833 | 0 |
| 3966204 | Leukemia and lymphoma immunophenotyping in Specimen Document by Flow cytometry (FC) | LOINC | TRUE |  | 0.826 | 0 |
| 1175604 | T-cell regulatory (Treg) subsets panel - Blood | LOINC | TRUE |  | 0.826 | 0 |
| 3051554 | Hemoglobin F/Hemoglobin.total in DBS | LOINC | TRUE | % | 0.824 | 0 |
| 21493686 | B-cell CD27 and IgD subsets panel - Blood | LOINC | TRUE |  | 0.818 | 0 |
| 1176291 | B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.816 | 0 |
| 40762032 | CD34 cells [#/volume] in Body fluid | LOINC | TRUE | 10*6/L | 0.815 | 14,500 |
| 44816730 | CD34 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.815 | 8,440 |
| 40763402 | Viable CD34 cells [#/volume] in Body fluid | LOINC | TRUE | 10*6/L | 0.812 | 5,960 |
| 1175938 | Lymphocyte subset and B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.810 | 0 |
| 36303681 | Cells.CD4-CD8-CD45R+TCR alpha beta+ [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*6/L | 0.810 | 0 |
| 42869620 | Hemoglobin F/Hemoglobin.total [Pure mass fraction] in Blood by Electrophoresis | LOINC | TRUE |  | 0.808 | 0 |
| 1175706 | B-cell TACI and BAFF-R subsets panel - Blood | LOINC | TRUE |  | 0.807 | 0 |
| 42870522 | Lymphocyte proliferation antigen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.799 | 0 |
| 21493685 | T-cell activated (CD38+HLA-DR+) subsets panel - Blood | LOINC | TRUE |  | 0.799 | 0 |
| 3045389 | CD34 cells [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*6/L | 0.797 | 4,080 |
| 21493687 | Lymphocyte TCR gamma delta and alpha beta subsets panel - Blood | LOINC | TRUE |  | 0.796 | 0 |
| 3023256 | CD34 cells/cells in Blood | LOINC | TRUE | % | 0.792 | 25,530 |
| 3965374 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.791 | 0 |
| 36031400 | T-cell naive and memory and activated subsets panel - Blood | LOINC | TRUE |  | 0.790 | 0 |
| 3045592 | Acute leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.788 | 1,250 |
| 40757357 | Lymphoma panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.788 | 66,260 |
| 3007972 | CD3-CD19+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.787 | 5,640 |
| 3036429 | Epithelial cells/cells in Body fluid | LOINC | TRUE | % | 0.787 | 8,610 |
| 3023834 | CD24 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.785 | 0 |
| 40757359 | Lymphoma - CLL screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.783 | 2,190 |
| 3047142 | Chronic leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.783 | 0 |
| 40757360 | Lymphoma - T-cell screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.781 | 0 |
| 21493690 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Blood | LOINC | TRUE |  | 0.780 | 0 |
| 3046551 | Epithelial cells.squamous [#/area] in Vaginal fluid by Light microscopy | LOINC | TRUE |  | 0.777 | 0 |
| 40757358 | Lymphoma - acute screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.774 | 0 |
| 21493689 | T-cell naive and memory and effector (CD27 and CD45RA) subsets panel - Blood | LOINC | TRUE |  | 0.774 | 0 |
| 3044481 | Immunodeficiency panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.763 | 0 |
| 40768449 | Lymphocyte subset interpretation in Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.760 | 2,090 |
| 3965049 | Monocyte subsets panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.740 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.739 | 2,250 |
| 3044298 | Cell count and Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.738 | 30,610 |
| 3044290 | Cell count panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.735 | 15,300 |
| 3966039 | B-cell precursors in Bone marrow by Flow cytometry (FC) | LOINC | TRUE | % | 0.724 | 0 |
| 42870519 | Lymphocyte proliferation mitogen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.721 | 0 |
| 3036663 | Lymphocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.717 | 2,620,500 |
| 1616714 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Lower respiratory specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.717 | 0 |
| 645119 | Cells.CD20+/Cells.CD19+ in Bone marrow by Flow cytometry (FC) | LOINC | FALSE |  | 0.685 | 0 |
| 647663 | Cells.CD200+CD19+/Cells in Blood by Flow cytometry (FC) | LOINC | FALSE |  | 0.684 | 0 |
| 647208 | CD20 cells/Cells in Bone marrow by Flow cytometry (FC) | LOINC | FALSE |  | 0.683 | 0 |
| 36303804 | IgM cells/Cells.CD19 in Blood | LOINC | TRUE | % | 0.679 | 0 |
| 646164 | Blasts/Cells in Blood by Flow cytometry (FC) | LOINC | FALSE |  | 0.677 | 0 |
| 3012323 | Lymphocytes/Leukocytes in Blood by Flow cytometry (FC) | LOINC | TRUE | % | 0.677 | 8,090 |
| 36032287 | B cell median channel shift in Patient serum and Donor blood by Flow cytometry (FC) | LOINC | TRUE | [arb'U] | 0.676 | 0 |
| 1091851 | CD40 cells [Presence] in Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.671 | 0 |
| 647561 | Cells.CD123+CD19+/Cells in Blood by Flow cytometry (FC) | LOINC | FALSE |  | 0.670 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5558 | b-cd34-fc | e6/l | e6/l | 152 | 56 | 14% | name+unit | 0 |  |  |  |  | B -Immunofenotyypitys, kantasolut |  | Blood | Flow cytometry | Cells.CD34 [#/volume] in Blood by Flow cytometry |
| 5559 | b-cd34-fc |  |  | 926 | 437 | 86% | name | 100 |  |  | N[191] |  | B -Immunofenotyypitys, kantasolut |  | Blood | Flow cytometry | Cells.CD34 [#/volume] in Blood by Flow cytometry |
| 5560 | b-hbf-fc |  |  | 237 | 223 | 85% | name | 100 |  |  | N[79] | BELOW 70% | B -Immunofenotyypitys, fetaalihemoglobiini |  | Blood | Flow cytometry | Hemoglobin F/Hemoglobin.total in Blood by Flow cytometry |
| 5561 | b-hemafc |  |  | 860 | 700 | 95% | name | 100 |  |  |  |  | B -Immunofenotyypitys, veritauti |  | Blood |  | Leukemia and lymphoma immunophenotyping panel - Blood by Flow cytometry |
| 5562 | b-lmark |  |  | 186 | 162 | 100% | name | 100 |  |  | N[75] |  |  | Immunofenotyypitys, veritauti | Blood |  | Leukemia and lymphoma immunophenotyping panel - Blood by Flow cytometry |
| 5563 | b-smb-fc |  |  | 324 | 254 | 100% | name | 100 |  |  | N[29] |  | B -Immunofenotyypitys, B-muistisolut |  | Blood | Flow cytometry | B cells.memory in Blood by Flow cytometry |
| 5564 | bm-hemafc | form | form | 379 | 260 | 11% | name+unit | 100 |  |  |  |  | Bm-Immunofenotyypitys, veritauti |  | Bone marrow |  | Leukemia and lymphoma immunophenotyping panel - Bone marrow by Flow cytometry |
| 5565 | bm-hemafc |  |  | 3229 | 2089 | 89% | name | 100 |  |  |  |  | Bm-Immunofenotyypitys, veritauti |  | Bone marrow |  | Leukemia and lymphoma immunophenotyping panel - Bone marrow by Flow cytometry |
| 5566 | bm-immunofenotyypitys,veritauti(luuydin) |  |  | 111 | 78 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Leukemia and lymphoma immunophenotyping panel - Bone marrow by Flow cytometry |
| 5567 | bm-lmark |  |  | 162 | 144 | 100% | name | 100 |  |  |  |  |  | Immunofenotyypitys, veritauti | Bone marrow |  | Leukemia and lymphoma immunophenotyping panel - Bone marrow by Flow cytometry |
| 5568 | eitullut |  |  | 443 | 410 | 100% | name | 100 |  |  | N[21] |  |  |  |  |  |  |
| 5569 | epit.solut |  |  | 319 | 289 | 97% | name+values | 0.94 | [0.1, 0.4, 0.7, 1, 1.5, 2, 3.1, 4.8, 9.6] |  |  |  |  |  |  |  | Epithelial cells [#/volume] |
| 5570 | epiteelit | e6/l | e6/l | 8173 | 4592 | 96% | name+unit+values | 0.06 | [0.3, 0.6, 1, 1.5, 2.2, 3.2, 5, 8.9, 18.9] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[6487];A[890];H[572] |  |  |  |  |  | Epithelial cells [#/volume] |
| 5571 | epiteelit |  |  | 377 | 332 | 4% | name+values | 59.68 | [0.3, 0.7, 1.1, 1.4, 2, 2.8, 4.2, 6.8, 17.1] |  |  |  |  |  |  |  | Epithelial cells [#/volume] |
| 5572 | immunofenotyypitys,veritauti |  |  | 115 | 80 | 100% | name | 100 |  |  |  |  |  |  |  |  | Leukemia and lymphoma immunophenotyping panel by Flow cytometry |
| 5573 | levyepiteelit | e6/l | e6/l | 444 | 411 | 37% | name+unit+values | 0 | [1.1, 1.3, 1.5, 1.8, 2.2, 2.8, 3.5, 5.2, 8.8] | AF[,10] AM[,10] | N[397];H[39] |  |  |  |  |  | Epithelial cells.squamous [#/volume] |
| 5574 | levyepiteelit |  |  | 728 | 639 | 61% | name | 100 |  |  | N[369] |  |  |  |  |  | Epithelial cells.squamous [#/volume] |
| 5575 | li-lmark |  |  | 120 | 93 | 100% | name | 100 |  |  |  |  | Li-Immunofenotyypitys, veritauti |  | Cerebrospinal fluid |  | Leukemia and lymphoma immunophenotyping panel - Cerebral spinal fluid by Flow cytometry |
| 5576 | ly-bsc-fc |  |  | 138 | 128 | 89% | name | 100 |  |  | N[18] |  | Ly-Immunofenotyypitys, B-solut alaluokat, laaja |  | Lymphocyte | Flow cytometry | B cell subset panel - Blood by Flow cytometry |
| 5577 | ly-tsc-fc |  |  | 122 | 110 | 88% | name | 100 |  |  | N[12] |  | Ly-Immunofenotyypitys, T-solut alaluokat, laaja |  | Lymphocyte | Flow cytometry | T cell subset panel - Blood by Flow cytometry |
| 5578 | pienetepiteelisolut | e6/l | e6/l | 370 | 341 | 19% | name+unit+values | 0 | [1, 1.2, 1.3, 1.5, 1.8, 2.1, 2.7, 3.9, 6] | AF[,10] AM[,10] | N[348];H[13] |  |  |  |  |  | Epithelial cells.non-squamous [#/volume] |
| 5579 | pienetepiteelisolut |  |  | 1545 | 1201 | 81% | name | 99.48 |  |  | N[603] | POS 42%, BELOW 56% |  |  |  |  | Epithelial cells.non-squamous [#/volume] |
| 5580 | ts-hemafc | form | form | 226 | 194 | 17% | name+unit | 100 |  |  |  |  | Ts-Immunofenotyypitys, veritauti |  | Tissue |  | Leukemia and lymphoma immunophenotyping panel - Tissue by Flow cytometry |
| 5581 | ts-hemafc |  |  | 1087 | 848 | 83% | name | 100 |  |  | N[87];AA[19] |  | Ts-Immunofenotyypitys, veritauti |  | Tissue |  | Leukemia and lymphoma immunophenotyping panel - Tissue by Flow cytometry |
| 5582 | ts-lmark |  |  | 640 | 555 | 100% | name | 100 |  |  |  |  |  | Immunofenotyypitys, veritauti | Tissue |  | Leukemia and lymphoma immunophenotyping panel - Tissue by Flow cytometry |
| 5583 | u-epilevy | e6/l | e6/l | 15950 | 8480 | 98% | name+unit+values | 0 | [0, 0.1, 0.3, 0.6, 1, 1.4, 2.5, 4.8, 11.6] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | A[771];H[1052] |  |  |  | Urine |  | Epithelial cells.squamous [#/volume] in Urine |
| 5584 | u-epilevy |  |  | 248 | 233 | 2% | name | 100 |  | AF[0,10] | A[9];H[8] | ABOVE 7% |  |  | Urine |  | Epithelial cells.squamous [#/volume] in Urine |
| 5585 | u-epipien | e6/l | e6/l | 17739 | 9134 | 99% | name+unit+values | 0 | [0.1, 0.2, 0.4, 0.6, 0.9, 1.1, 1.7, 2.7, 5.2] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | A[3247];H[3945] |  |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 5586 | u-epipien |  |  | 240 | 226 | 1% | name | 100 |  |  |  |  |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 5587 | u-epiteelisolu | e6/l | e6/l | 4732 | 2483 | 99% | name+unit+values | 0 | [0.3, 0.7, 1.2, 1.7, 2.5, 3.6, 5.6, 9.5, 18.8] | AF[0,10] AM[0,10] | A[774] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 5588 | u-epiteelisolut | e6/l | e6/l | 35320 | 13964 | 99% | name+unit+values | 0 | [0.3, 0.6, 1, 1.4, 2, 3, 4.7, 7.9, 16.1] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[17282];A[2542];H[2552] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 5589 | u-epiteelisolut |  |  | 358 | 312 | 1% | name+values | 58.66 | [0, 0, 0, 0, 0, 0.3, 0.9, 1.6, 3.3] | AF[0,10] AM[0,10] | N[117];A[27];H[17] | ABOVE 11% |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 5590 | u-epiteelit | e6/l | e6/l | 4206 | 2401 | 99% | name+unit+values | 0.02 | [0.2, 0.4, 0.8, 1.2, 1.7, 2.5, 3.7, 6, 12.9] | AF[0,10] AM[0,10] | N[771];A[462] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 5591 | u-epitel |  | u/field | 1994 | 844 | 59% | name+unit+values | 43.78 | [0, 0, 0, 0, 1, 1, 1, 1, 2] | AF[0,4] AM[0,4] | N[1937];A[57] | ABOVE <1% |  |  | Urine |  | Epithelial cells [#/area] in Urine sediment by Microscopy high power field |
| 5592 | u-epitel | u/field | u/field | 1382 | 506 | 41% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 2] |  | N[1382] |  |  |  | Urine |  | Epithelial cells [#/area] in Urine sediment by Microscopy high power field |
| 5593 | u-epitla | e6/l | e6/l | 2612 | 1465 | 98% | name+unit+values | 0.04 | [0, 1, 1, 2, 3, 3, 5, 8, 14] | AF[,10] AM[,10] | A[393] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 5594 | u-levyepiteelisolut | e6/l | e6/l | 13133 | 6844 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 4, 10] | AF[,10] AM[,10] MF[,10] MM[,10] | N[612];A[1292];H[34] |  |  |  | Urine |  | Epithelial cells.squamous [#/volume] in Urine |
| 5595 | u-levyepiteelisolut |  |  | 502 | 383 | 4% | name | 97.01 |  | AF[,10] | N[168];A[41] | ABOVE 8%, BELOW 7% |  |  | Urine |  | Epithelial cells.squamous [#/volume] in Urine |
| 5596 | u-pienetepiteelisolut | e6/l | e6/l | 13016 | 6734 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 2, 4] | AF[,10] AM[,10] MF[,10] MM[,10] | N[489];A[381];H[8] |  |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 5597 | u-pienetepiteelisolut |  |  | 509 | 395 | 4% | name | 98.04 |  |  | N[201] | POS 2%, BELOW 3% |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |

