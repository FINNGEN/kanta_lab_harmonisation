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
Here is group 9.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 535,060 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 73,560,830 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 39,235,080 |
| 3018834 | Bilirubin.total [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 59,610,140 |
| 3037426 | Urobilinogen [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 8,153,690 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 124,044,480 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 19,218,720 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 23,396,520 |
| 3000348 | Leukocyte esterase [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 121,712,060 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 1.000 | 125,016,930 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 40763086 | Leukocyte esterase [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.970 | 754,820 |
| 3030477 | Bilirubin.total [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.960 | 3,677,780 |
| 3044963 | Bilirubin.total [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.956 | 7,100 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.952 | 3,676,940 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.949 | 754,820 |
| 1091414 | Leukocyte esterase [Presence] in Urine | LOINC | TRUE |  | 0.947 | 0 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.945 | 3,680,570 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.943 | 1,410 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.942 | 3,683,640 |
| 40765224 | Urobilinogen [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.937 | 3,678,370 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.935 | 3,715,660 |
| 3042804 | Leukocyte esterase+Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.931 | 167,470 |
| 46236251 | Leukocyte esterase [Presence] in Body fluid by Automated test strip | LOINC | TRUE |  | 0.925 | 999,210 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.912 | 3,340 |
| 3006513 | Bilirubin.total [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.912 | 16,757,980 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 0.910 | 11,820,360 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 0.910 | 8,603,460 |
| 3011258 | Bilirubin.total [Presence] in Urine | LOINC | TRUE |  | 0.910 | 12,079,710 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 596,910 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.904 | 6,760,160 |
| 3041012 | Bilirubin.total [Moles/volume] in Urine by Test strip | LOINC | TRUE | umol/L | 0.902 | 147,530 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.901 | 4,841,100 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.901 | 130,388,900 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.899 | 11,072,790 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.898 | 2,700 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.896 | 1,355,120 |
| 3037072 | Urobilinogen [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.894 | 109,936,920 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.894 | 83,500 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.889 | 10,082,680 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.888 | 0 |
| 3005897 | Protein [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.886 | 129,934,090 |
| 3032051 | Urobilinogen [Moles/volume] in Urine by Test strip | LOINC | TRUE | umol/L | 0.884 | 14,340 |
| 3023539 | Ketones [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.884 | 123,481,110 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.883 | 38,093,470 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 0.882 | 38,093,470 |
| 3006473 | Urobilinogen [Units/volume] in Urine by Test strip | LOINC | TRUE | [EU]/L | 0.882 | 26,645,450 |
| 3008116 | Ketones [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.882 | 1,444,360 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 0.878 | 0 |
| 3040519 | Bilirubin.total [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.878 | 359,000 |
| 3016360 | Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.875 | 7,868,940 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.874 | 21,201,480 |
| 3003453 | Glucose [Presence] in Urine by Test strip --30 minutes post dose glucose | LOINC | TRUE |  | 0.873 | 414,910 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.873 | 4,910 |
| 3019493 | Glucose [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.871 | 8,430 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.870 | 0 |
| 40762353 | Leukocyte esterase [Presence] in Cerebral spinal fluid by Test strip | LOINC | TRUE |  | 0.870 | 0 |
| 3051227 | Blood [Presence] in Urine by Visual | LOINC | TRUE |  | 0.868 | 772,800 |
| 40766103 | Ketones [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.868 | 0 |
| 40770956 | Bilirubin.total [Moles/volume] in Urine by Automated test strip | LOINC | TRUE | umol/L | 0.866 | 203,440 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.866 | 0 |
| 3005589 | Glucose [Presence] in Urine by Test strip --1.5 hours post dose glucose | LOINC | TRUE |  | 0.865 | 0 |
| 648594 | Leukocyte esterase [Measurement] in Urine | LOINC | FALSE |  | 0.861 | 0 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.857 | 3,715,640 |
| 40766104 | Ketones [Presence] in Urine by Test strip --3 hours post dose glucose | LOINC | TRUE |  | 0.853 | 0 |
| 3030830 | pH of Body fluid by Test strip | LOINC | TRUE | [pH] | 0.851 | 0 |
| 40766105 | Ketones [Presence] in Urine by Test strip --4 hours post dose glucose | LOINC | TRUE |  | 0.849 | 6,950 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.847 | 16,700 |
| 3030267 | Hemoglobin [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.843 | 604,640 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.842 | 102,610 |
| 3018479 | Urobilinogen [Presence] in Stool | LOINC | TRUE |  | 0.841 | 0 |
| 3013171 | Leukocyte esterase [Units/volume] in Urine | LOINC | TRUE |  | 0.840 | 7,897,610 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.839 | 45,060 |
| 3024183 | Urobilinogen [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.839 | 12,470 |
| 43055234 | pH of Vaginal fluid by Test strip | LOINC | TRUE | [pH] | 0.836 | 0 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.835 | 827,210 |
| 3029870 | Urobilinogen [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.835 | 551,040 |
| 646312 | Bilirubin.total [Measurement] in Urine | LOINC | FALSE |  | 0.835 | 0 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 0.833 | 15,315,560 |
| 3029872 | Protein [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.828 | 1,383,240 |
| 37208988 | Haemoglobin presence in urine | SNOMED | TRUE |  | 0.825 | 0 |
| 1616736 | Protein/Creatinine Qualitative in Urine by Test strip | LOINC | TRUE |  | 0.824 | 0 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.813 | 211,150 |
| 3036634 | Albumin [Presence] in 24 hour Urine by Electrophoresis | LOINC | TRUE |  | 0.809 | 29,280 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.808 | 0 |
| 4098200 | Urine dipstick for leukocyte esterase | SNOMED | TRUE |  | 0.808 | 16,970 |
| 3010169 | Leukocyte esterase [Enzymatic activity/volume] in Leukocytes | LOINC | TRUE |  | 0.807 | 3,140 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.802 | 3,768,370 |
| 40771046 | pH of Peritoneal fluid by Test strip | LOINC | TRUE | [pH] | 0.800 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.798 | 0 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.796 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.789 | 15,320 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.786 | 2,313,390 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.785 | 0 |
| 40761558 | Sulfites [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.784 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 40770969 | pH of Synovial fluid by Test strip | LOINC | TRUE | [pH] | 0.772 | 0 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.770 | 15,200 |
| 37168531 | Presence of blood in urine | SNOMED | TRUE |  | 0.769 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.748 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 383 | u-kemse-o |  |  | 535 | 289 | 100% | name | 100 |  |  |  | POS 14%, NEG 9% |  |  | Urine | Qualitative test (also semi-quantitative) | Urinalysis macro (dipstick) panel - Urine |
| 384 | u-kemseu |  |  | 15299 | 4663 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 385 | u-kemseu,eryt |  |  | 294 | 151 | 100% | name | 100 |  | AF[5,7] AM[5,7] |  | POS 22%, NEG 9% |  |  | Urine |  | Erythrocytes [Presence] in Urine by Test strip |
| 386 | u-kemseu,gluk |  |  | 298 | 154 | 100% | name | 100 |  |  |  | POS 5%, NEG 11% |  |  | Urine |  | Glucose [Presence] in Urine by Test strip |
| 387 | u-kemseu,ket |  |  | 263 | 125 | 100% | name | 100 |  |  |  | POS 6% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 388 | u-kemseu,leuk |  |  | 291 | 151 | 100% | name | 100 |  |  |  | POS 29%, NEG 9% |  |  | Urine |  | Leukocyte esterase [Presence] in Urine by Test strip |
| 389 | u-kemseu,nit |  |  | 260 | 124 | 100% | name | 100 |  |  |  | POS 9% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 390 | u-kemseu,op |  |  | 262 | 124 | 100% | name+values | 11.07 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  |  |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 391 | u-kemseu,ph |  |  | 295 | 151 | 100% | name+values | 4.07 | [5, 5.5, 5.5, 5.5, 6, 6, 6.5, 7, 7] |  |  |  |  |  | Urine |  | pH of Urine by Test strip |
| 392 | u-kemseu,prot |  |  | 261 | 124 | 100% | name | 100 |  |  |  | POS 8% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 393 | u-kemseul, |  |  | 257 | 216 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 394 | u-kemseul,bil |  |  | 415 | 186 | 100% | name | 100 |  |  |  | POS 4% |  |  | Urine |  | Bilirubin.total [Presence] in Urine by Test strip |
| 395 | u-kemseul,bld |  |  | 3949 | 1209 | 100% | name | 99.34 |  |  |  | POS 28%, NEG 71% |  |  | Urine |  | Blood [Presence] in Urine by Test strip |
| 396 | u-kemseul,eryt |  |  | 6369 | 2187 | 100% | name+values | 82.68 | [1, 1, 1, 1, 2, 2, 2, 3, 3] | AF[5,7] AM[5,7] |  | POS 21%, NEG 49% |  |  | Urine |  | Erythrocytes [Presence] in Urine by Test strip |
| 397 | u-kemseul,glu |  |  | 3993 | 1216 | 100% | name | 100 |  |  |  | POS 6%, NEG 94% |  |  | Urine |  | Glucose [Presence] in Urine by Test strip |
| 398 | u-kemseul,gluk |  |  | 11618 | 4763 | 100% | name+values | 97.75 | [1, 1, 2, 3, 3, 3, 3, 3, 4] |  | N[3256] | POS 3%, NEG 35% |  |  | Urine |  | Glucose [Presence] in Urine by Test strip |
| 399 | u-kemseul,ket |  |  | 4814 | 1595 | 100% | name | 99.83 |  |  |  | POS 5%, NEG 79% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 400 | u-kemseul,keto |  |  | 1299 | 825 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 401 | u-kemseul,leu |  |  | 3936 | 1208 | 100% | name | 99.19 |  |  |  | POS 27%, NEG 72% |  |  | Urine |  | Leukocyte esterase [Presence] in Urine by Test strip |
| 402 | u-kemseul,leuk |  |  | 6355 | 2186 | 100% | name+values | 78.73 | [1, 1, 2, 2, 2, 3, 3, 3, 4] |  |  | POS 26%, NEG 46% |  |  | Urine |  | Leukocyte esterase [Presence] in Urine by Test strip |
| 403 | u-kemseul,nit |  |  | 4375 | 1405 | 100% | name | 100 |  |  |  | POS 11%, NEG 81% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 404 | u-kemseul,nitr |  |  | 5947 | 1991 | 100% | name | 100 |  |  |  | POS 7%, NEG 65% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 405 | u-kemseul,omin.p |  |  | 4066 | 962 | 100% | name+values | 15.27 | [1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.02, 1.025] |  |  | ABOVE 4%, BELOW 2% |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 406 | u-kemseul,op |  |  | 392 | 187 | 100% | name+values | 11.99 | [1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025, 1.025] |  |  |  |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 407 | u-kemseul,ph |  |  | 9754 | 3191 | 100% | name+values | 15.59 | [5.5, 5.5, 6, 6, 6, 6, 6.5, 7, 7] |  |  |  |  |  | Urine |  | pH of Urine by Test strip |
| 408 | u-kemseul,pro |  |  | 3972 | 1211 | 100% | name | 99.67 |  |  |  | POS 6%, NEG 94% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 409 | u-kemseul,prot |  |  | 6363 | 2188 | 100% | name+values | 89.56 | [1, 1, 1, 1, 1, 2, 2, 2, 2] |  |  | POS 12%, NEG 56% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 410 | u-kemseul,u-alb-o |  |  | 185 | 85 | 100% | name | 72.43 |  |  |  | NEG 72% |  |  | Urine | Qualitative test (also semi-quantitative) | Albumin [Presence] in Urine by Test strip |
| 411 | u-kemseul,u-eryt |  |  | 184 | 69 | 100% | name | 83.7 |  |  |  | POS 16%, NEG 75% |  |  | Urine |  | Erythrocytes [Presence] in Urine by Test strip |
| 412 | u-kemseul,u-gluk |  |  | 184 | 69 | 100% | name | 89.67 |  |  |  | NEG 89% |  |  | Urine |  | Glucose [Presence] in Urine by Test strip |
| 413 | u-kemseul,u-gluk-o |  |  | 1845 | 539 | 100% | name | 92.68 |  |  |  | POS 7%, NEG 91% |  |  | Urine | Qualitative test (also semi-quantitative) | Glucose [Presence] in Urine by Test strip |
| 414 | u-kemseul,u-hb-o |  |  | 1652 | 454 | 100% | name+values | 85.23 | [1, 1, 1, 2, 2, 2, 2, 2, 3] |  |  | POS 17%, NEG 68% |  |  | Urine | Qualitative test (also semi-quantitative) | Hemoglobin [Presence] in Urine by Test strip |
| 415 | u-kemseul,u-keto |  |  | 184 | 69 | 100% | name | 94.57 |  |  |  | NEG 94% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 416 | u-kemseul,u-keto-o |  |  | 1842 | 539 | 100% | name | 96.53 |  |  |  | POS 4%, NEG 95% |  |  | Urine | Qualitative test (also semi-quantitative) | Ketones [Presence] in Urine by Test strip |
| 417 | u-kemseul,u-leuc |  |  | 184 | 69 | 100% | name | 84.78 |  |  |  | NEG 84% |  |  | Urine |  | Leukocyte esterase [Presence] in Urine by Test strip |
| 418 | u-kemseul,u-leuk-o |  |  | 1817 | 539 | 100% | name+values | 77.49 | [1, 1, 2, 2, 2, 3, 3, 3, 4] |  |  | POS 25%, NEG 74% |  |  | Urine | Qualitative test (also semi-quantitative) | Leukocyte esterase [Presence] in Urine by Test strip |
| 419 | u-kemseul,u-nitr |  |  | 184 | 69 | 100% | name | 100 |  |  |  | NEG 91% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 420 | u-kemseul,u-nitr-o |  |  | 1822 | 539 | 100% | name | 100 |  |  |  | POS 12%, NEG 87% |  |  | Urine | Qualitative test (also semi-quantitative) | Nitrite [Presence] in Urine by Test strip |
| 421 | u-kemseul,u-ph |  |  | 2019 | 605 | 100% | name+values | 0.74 | [5.5, 6, 6.5, 6.5, 7, 7, 7, 7, 7.5] |  |  |  |  |  | Urine |  | pH of Urine by Test strip |
| 422 | u-kemseul,u-prot |  |  | 184 | 69 | 100% | name | 83.7 |  |  |  | POS 16%, NEG 78% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 423 | u-kemseul,u-prot-o |  |  | 1642 | 454 | 100% | name+values | 88.12 | [1, 1, 1, 1, 1, 2, 2, 2, 3] |  |  | POS 13%, NEG 79% |  |  | Urine | Qualitative test (also semi-quantitative) | Protein [Presence] in Urine by Test strip |
| 424 | u-kemseul,u-sg |  |  | 184 | 69 | 100% | name+values | 8.7 | [1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.02, 1.025] |  |  |  |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 425 | u-kemseul,u-suhti |  |  | 1659 | 458 | 100% | name+values | 11.15 | [1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.02, 1.025, 1.025] |  |  | ABOVE <1% |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 426 | u-kemseul,u-suhtih |  |  | 176 | 77 | 100% | name+values | 4.55 | [1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.02, 1.025, 1.025] | AF[1.01,1.04] AM[1.01,1.04] | N[169];L[7] |  |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 427 | u-kemseul,u-veri-o |  |  | 181 | 81 | 100% | name | 76.24 |  |  |  | POS 25%, NEG 75% |  |  | Urine | Qualitative test (also semi-quantitative) | Blood [Presence] in Urine by Test strip |
| 428 | u-kemseul,urobil |  |  | 415 | 186 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urobilinogen [Presence] in Urine by Test strip |
| 429 | u-kemseula |  |  | 124 | 82 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 430 | u-kemseula,u-alb-o |  |  | 327 | 112 | 100% | name | 85.02 |  |  |  | POS 15%, NEG 85% |  |  | Urine | Qualitative test (also semi-quantitative) | Albumin [Presence] in Urine by Test strip |
| 431 | u-kemseula,u-gluk-o |  |  | 327 | 112 | 100% | name | 89.91 |  |  |  | POS 10%, NEG 90% |  |  | Urine | Qualitative test (also semi-quantitative) | Glucose [Presence] in Urine by Test strip |
| 432 | u-kemseula,u-keto-o |  |  | 328 | 112 | 100% | name | 95.43 |  |  |  | POS 5%, NEG 95% |  |  | Urine | Qualitative test (also semi-quantitative) | Ketones [Presence] in Urine by Test strip |
| 433 | u-kemseula,u-leuk-o |  |  | 326 | 112 | 100% | name | 73.93 |  |  |  | NEG 73% |  |  | Urine | Qualitative test (also semi-quantitative) | Leukocyte esterase [Presence] in Urine by Test strip |
| 434 | u-kemseula,u-nitr-o |  |  | 326 | 112 | 100% | name | 100 |  |  |  | POS 12%, NEG 88% |  |  | Urine | Qualitative test (also semi-quantitative) | Nitrite [Presence] in Urine by Test strip |
| 435 | u-kemseula,u-ph |  |  | 328 | 112 | 100% | name+values | 0.61 | [5.5, 5.5, 5.5, 6, 6.5, 7, 7, 7, 7.5] |  |  |  |  |  | Urine |  | pH of Urine by Test strip |
| 436 | u-kemseula,u-suhtih |  |  | 328 | 112 | 100% | name+values | 5.49 | [1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025, 1.025, 1.03] | AF[1.01,1.04] AM[1.01,1.04] | N[320] | ABOVE 5% |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 437 | u-kemseula,u-veri-o |  |  | 328 | 112 | 100% | name | 71.04 |  |  |  | POS 31%, NEG 69% |  |  | Urine | Qualitative test (also semi-quantitative) | Blood [Presence] in Urine by Test strip |
| 438 | u-kemseulosatut |  |  | 343 | 297 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 439 | u-kemseup |  |  | 5481 | 4170 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |

