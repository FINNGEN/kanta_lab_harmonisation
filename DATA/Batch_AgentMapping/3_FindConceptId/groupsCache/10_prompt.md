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
Here is group 10.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3041230 | Basic metabolic panel - Blood | LOINC | TRUE |  | 1.000 | 938,260 |
| 3042086 | Cefuroxime [Susceptibility] | LOINC | TRUE |  | 1.000 | 81,560 |
| 3026402 | Cephalexin [Susceptibility] | LOINC | TRUE |  | 1.000 | 0 |
| 3024141 | Cephalothin [Susceptibility] | LOINC | TRUE |  | 1.000 | 51,760 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 19,218,720 |
| 3013139 | Helicobacter pylori Ag [Presence] in Stool | LOINC | TRUE |  | 1.000 | 78,460 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 39,235,080 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 73,560,830 |
| 3041426 | Ketones [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,450 |
| 3035132 | Ketones [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 233,350 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 1.000 | 11,820,360 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 23,396,520 |
| 3000348 | Leukocyte esterase [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 121,712,060 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 124,044,480 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 40763086 | Leukocyte esterase [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.970 | 754,820 |
| 36660697 | Celiac disease serology panel - Serum | LOINC | TRUE |  | 0.966 | 0 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.952 | 3,676,940 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.949 | 754,820 |
| 1091414 | Leukocyte esterase [Presence] in Urine | LOINC | TRUE |  | 0.947 | 0 |
| 3036120 | Cefuroxime Oral [Susceptibility] | LOINC | TRUE |  | 0.946 | 21,990 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.945 | 3,680,570 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.943 | 1,410 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.942 | 3,683,640 |
| 3016100 | Helicobacter pylori Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.938 | 263,890 |
| 3046325 | Ketones [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.935 | 8,670 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.935 | 3,715,660 |
| 3012190 | Cefuroxime Parenteral [Susceptibility] | LOINC | TRUE |  | 0.931 | 103,480 |
| 3042804 | Leukocyte esterase+Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.931 | 167,470 |
| 3027141 | Cefotaxime [Susceptibility] | LOINC | TRUE |  | 0.928 | 269,690 |
| 46236251 | Leukocyte esterase [Presence] in Body fluid by Automated test strip | LOINC | TRUE |  | 0.925 | 999,210 |
| 21492861 | Helicobacter pylori Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.921 | 1,420 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.915 | 16,700 |
| 3011269 | Cephradine [Susceptibility] | LOINC | TRUE |  | 0.912 | 0 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.912 | 3,340 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 0.910 | 8,603,460 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 596,910 |
| 3032459 | Ketones [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.910 | 3,753,420 |
| 3004707 | Ketones [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.909 | 661,160 |
| 3033834 | Cefmenoxime [Susceptibility] | LOINC | TRUE |  | 0.908 | 0 |
| 647732 | Ketones [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.906 | 0 |
| 3024814 | Ceftizoxime [Susceptibility] | LOINC | TRUE |  | 0.905 | 8,230 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.904 | 6,760,160 |
| 3050201 | Ketones [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.902 | 0 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.901 | 130,388,900 |
| 40758760 | Cephalothin+Sulbactam [Susceptibility] | LOINC | TRUE |  | 0.900 | 0 |
| 3007268 | Ketones [Moles/volume] in Serum or Plasma by Test strip | LOINC | TRUE | mmol/L | 0.900 | 17,930 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.899 | 11,072,790 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.894 | 83,500 |
| 3008116 | Ketones [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.893 | 1,444,360 |
| 3007374 | Cefoperazone [Susceptibility] | LOINC | TRUE |  | 0.893 | 10,670 |
| 3006713 | Cefprozil [Susceptibility] | LOINC | TRUE |  | 0.893 | 6,060 |
| 1988957 | Cefteram [Susceptibility] | LOINC | TRUE |  | 0.892 | 0 |
| 3016143 | Cefixime [Susceptibility] | LOINC | TRUE |  | 0.892 | 52,640 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3010349 | Cephaloridine [Susceptibility] | LOINC | TRUE |  | 0.888 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3005897 | Protein [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.886 | 129,934,090 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 37158668 | Presence of Helicobacter pylori in stool | SNOMED | TRUE |  | 0.884 | 0 |
| 3023539 | Ketones [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.884 | 123,481,110 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.883 | 38,093,470 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 0.882 | 38,093,470 |
| 3004191 | Cefonicid [Susceptibility] | LOINC | TRUE |  | 0.882 | 0 |
| 3024729 | Cephapirin [Susceptibility] | LOINC | TRUE |  | 0.882 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 648272 | Helicobacter pylori Ag [Measurement] in Stool | LOINC | FALSE |  | 0.879 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3003453 | Glucose [Presence] in Urine by Test strip --30 minutes post dose glucose | LOINC | TRUE |  | 0.873 | 414,910 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.873 | 4,910 |
| 3007072 | Cephalothin [Susceptibility] by Serum bactericidal titer | LOINC | TRUE | 1 | 0.873 | 0 |
| 3019493 | Glucose [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.871 | 8,430 |
| 40762251 | Ketones [Moles/volume] in Urine by Automated test strip | LOINC | TRUE | mmol/L | 0.870 | 3,800 |
| 40762353 | Leukocyte esterase [Presence] in Cerebral spinal fluid by Test strip | LOINC | TRUE |  | 0.870 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3015792 | Cefadroxil [Susceptibility] | LOINC | TRUE |  | 0.868 | 0 |
| 40766103 | Ketones [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.868 | 0 |
| 3015486 | Cefaclor [Susceptibility] | LOINC | TRUE |  | 0.867 | 0 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.866 | 0 |
| 3001791 | Acetoacetate [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 1,740 |
| 3005589 | Glucose [Presence] in Urine by Test strip --1.5 hours post dose glucose | LOINC | TRUE |  | 0.865 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3035526 | Acetoacetate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.861 | 17,930 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 648594 | Leukocyte esterase [Measurement] in Urine | LOINC | FALSE |  | 0.861 | 0 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 647477 | Ketones [Measurement] in Urine | LOINC | FALSE |  | 0.858 | 0 |
| 3965153 | 2-Ketobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.857 | 0 |
| 3044814 | Acetoacetate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.856 | 0 |
| 44787074 | Acetoacetate [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.855 | 0 |
| 3022859 | Acetone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 169,680 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 3003428 | Acetone [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.854 | 0 |
| 40766104 | Ketones [Presence] in Urine by Test strip --3 hours post dose glucose | LOINC | TRUE |  | 0.853 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3003556 | Acetoacetate [Presence] in Urine | LOINC | TRUE |  | 0.852 | 0 |
| 3020710 | Acetone [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.851 | 7,400 |
| 46234794 | Acetone [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.849 | 0 |
| 40766105 | Ketones [Presence] in Urine by Test strip --4 hours post dose glucose | LOINC | TRUE |  | 0.849 | 6,950 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.848 | 535,060 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 40760886 | Gliadin peptide IgA and IgG panel - Serum | LOINC | TRUE |  | 0.846 | 2,060 |
| 3030267 | Hemoglobin [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.843 | 604,640 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.842 | 102,610 |
| 3013171 | Leukocyte esterase [Units/volume] in Urine | LOINC | TRUE |  | 0.840 | 7,897,610 |
| 1092084 | Beta hydroxybutyrate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.840 | 0 |
| 3043006 | Beta hydroxybutyrate [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.840 | 5,420 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.839 | 45,060 |
| 37172594 | Ketone molar concentration in blood | SNOMED | TRUE |  | 0.835 | 0 |
| 36304847 | Helicobacter pylori [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.835 | 0 |
| 1175949 | Helicobacter pylori DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.835 | 0 |
| 3019518 | Acetone [Presence] in Urine | LOINC | TRUE |  | 0.833 | 39,870 |
| 3029872 | Protein [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.828 | 1,383,240 |
| 37208988 | Haemoglobin presence in urine | SNOMED | TRUE |  | 0.825 | 0 |
| 1616736 | Protein/Creatinine Qualitative in Urine by Test strip | LOINC | TRUE |  | 0.824 | 0 |
| 42870586 | Tissue transglutaminase IgA + Gliadin peptides IgA and IgG panel - Serum | LOINC | TRUE |  | 0.822 | 3,540 |
| 3023858 | Phenylketones [Presence] in Urine | LOINC | TRUE |  | 0.822 | 0 |
| 43055437 | Beta hydroxybutyrate + Acetoacetate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.822 | 0 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 40758856 | Tissue transglutaminase IgA and IgG panel - Serum | LOINC | TRUE |  | 0.818 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.818 | 0 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.817 | 0 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.816 | 0 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 1246418 | Detection of Helicobacter pylori antigen in stool | SNOMED | TRUE |  | 0.809 | 0 |
| 4098200 | Urine dipstick for leukocyte esterase | SNOMED | TRUE |  | 0.808 | 16,970 |
| 3010169 | Leukocyte esterase [Enzymatic activity/volume] in Leukocytes | LOINC | TRUE |  | 0.807 | 3,140 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.805 | 76,920 |
| 3038177 | Helicobacter pylori Ab [Presence] in Serum | LOINC | TRUE |  | 0.804 | 349,210 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.803 | 871,840 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.803 | 136,230 |
| 3039047 | Heavy metals panel - Serum or Plasma | LOINC | TRUE |  | 0.803 | 0 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.802 | 3,768,370 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.801 | 125,016,930 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.801 | 10,660 |
| 1091592 | Copper panel - Serum or Plasma | LOINC | TRUE |  | 0.800 | 0 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.798 | 655,680 |
| 3027995 | Electrolytes 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.795 | 23,910 |
| 3022035 | Basic metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.794 | 4,632,130 |
| 3964676 | Basic metabolic and hematocrit panel - Blood | LOINC | TRUE |  | 0.790 | 0 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.789 | 15,320 |
| 3013058 | Helicobacter pylori IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.787 | 135,490 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.786 | 2,313,390 |
| 40761558 | Sulfites [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.784 | 0 |
| 36660558 | Celiac disease IgA and HLA typing and serology panel - Blood or Tissue | LOINC | TRUE |  | 0.783 | 0 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.779 | 0 |
| 4310351 | Celiac disease screen | SNOMED | TRUE |  | 0.778 | 83,730 |
| 3017324 | Toxicology panel - Blood | LOINC | TRUE |  | 0.766 | 4,180 |
| 3004775 | Volume in Urine collected for unspecified duration | LOINC | TRUE | mL | 0.758 | 540,620 |
| 3661627 | Serum metabolic panel | SNOMED | TRUE |  | 0.757 | 0 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.754 | 31,430 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.748 | 0 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.745 | 0 |
| 2212090 | Basic metabolic panel (Calcium, total) This panel must include the following: Calcium, total (82310) Carbon dioxide (bicarbonate) (82374) Chloride (82435) Creatinine (82565) Glucose (82947) Potassium (84132) Sodium (84295) Urea nitrogen (BUN) (84520) | CPT4 | TRUE |  | 0.741 | 475,502,670 |
| 3018148 | Heavy metals panel - Blood | LOINC | TRUE |  | 0.741 | 1,430 |
| 37397947 | Coeliac disease screen | SNOMED | TRUE |  | 0.735 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.734 | 0 |
| 3006343 | Basic metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.730 | 20,170 |
| 40771561 | Enterocyte Ab panel - Serum | LOINC | TRUE |  | 0.726 | 0 |
| 4014134 | Blood chemistry | SNOMED | TRUE |  | 0.725 | 24,762,280 |
| 1260092 | Basic metabolic with hemoglobin and hematocrit panel - Blood | LOINC | TRUE |  | 0.724 | 0 |
| 2212089 | Basic metabolic panel (Calcium, ionized) This panel must include the following: Calcium, ionized (82330) Carbon dioxide (bicarbonate) (82374) Chloride (82435) Creatinine (82565) Glucose (82947) Potassium (84132) Sodium (84295) Urea Nitrogen (BUN) (84520) | CPT4 | TRUE |  | 0.717 | 17,103,930 |
| 3661905 | Comprehensive metabolic panel | SNOMED | TRUE |  | 0.714 | 204,470,460 |
| 4078134 | Serum chemistry test | SNOMED | TRUE |  | 0.709 | 0 |
| 3016750 | Collection duration of Urine | LOINC | TRUE | h | 0.708 | 1,005,460 |
| 3015749 | Type of Urine collection method | LOINC | TRUE |  | 0.704 | 153,390 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.702 | 0 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.700 | 0 |
| 21492887 | Urine collection associated observations panel - 24 hour Urine | LOINC | TRUE |  | 0.689 | 0 |
| 3017817 | Protein [Mass] in Urine collected for unspecified duration | LOINC | TRUE | g | 0.673 | 7,700 |
| 3037052 | Creatinine [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.667 | 299,840 |
| 3015872 | Creatinine [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.662 | 4,320 |
| 3035511 | Protein [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.661 | 154,850 |
| 4065542 | Measurement of urine volume over 6 hours | SNOMED | TRUE |  | 0.657 | 0 |
| 3024240 | Urea [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.656 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 440 | -kefaleksiimi |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cephalexin [Susceptibility] |
| 441 | -kefuroksiimi |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cefuroxime [Susceptibility] |
| 442 | b-hemocue | g/l | g/l | 414 | 283 | 85% | name+unit+values | 0 | [100, 110, 116, 120, 127, 131, 136, 141, 150] |  |  |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 443 | b-kem1-vt |  |  | 135 | 97 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Chemistry panel - Blood |
| 444 | b-keto/pik |  | mmol/l | 442 | 313 | 72% | name+unit+values | 0.45 | [0, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.3, 0.4] |  |  |  |  |  | Blood |  | Ketones [Moles/volume] in Blood |
| 445 | b-keto/pik | mmol/l | mmol/l | 173 | 133 | 28% | name+unit+values | 0 | [0, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.3, 0.6] |  |  |  |  |  | Blood |  | Ketones [Moles/volume] in Blood |
| 446 | cu-kesto | min | min | 2609 | 1064 | 72% | name+unit+values | 0 | [417, 447, 473, 491, 510, 532, 548, 575, 619] |  | N[14] |  |  |  | Collected urine |  | Collection duration of Urine |
| 447 | cu-kesto |  |  | 1037 | 716 | 28% | name+values | 24.3 | [399, 435, 460, 479, 498, 517, 540, 567, 614] |  |  |  |  |  | Collected urine |  | Collection duration of Urine |
| 448 | f-heli-ag |  |  | 165 | 139 | 100% | name | 100 |  |  |  | NEG 91% |  |  | Feces | Antigen | Helicobacter pylori Ag [Presence] in Stool |
| 449 | kef |  |  | 179 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cephalothin [Susceptibility] |
| 450 | kefaleks |  |  | 601 | 291 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cephalexin [Susceptibility] |
| 451 | kefuksoks |  |  | 600 | 290 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cefuroxime [Susceptibility] |
| 452 | kefuroks |  |  | 108 | 66 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cefuroxime [Susceptibility] |
| 453 | kemiachem8 |  |  | 899 | 725 | 100% | name | 100 |  |  |  |  |  |  |  |  | Basic metabolic panel - Blood |
| 454 | p-k. | mmol/l | mmol/l | 1513 | 743 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.4, 4.6] | AF[3.3,4.9] | A[87] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 455 | p-k: | mmol/l | mmol/l | 625 | 280 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.9, 4, 4.1, 4.3, 4.5, 4.6, 4.9] |  | A[85] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 456 | p-keto-o |  |  | 569 | 466 | 100% | name | 100 |  |  | N[164];A[21] | POS 37%, NEG 61% |  | Asetoniaineet (kval) | Plasma | Qualitative test (also semi-quantitative) | Ketones [Presence] in Serum or Plasma |
| 457 | p-kp | mmol/l | mmol/l | 346 | 110 | 100% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.8, 3.9, 4, 4.1, 4.3, 4.6] | AF[3.5,4.8] AM[3.5,4.8] | N[299];L[37];H[10] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 458 | pt-keli-la |  |  | 312 | 299 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Celiac disease panel - Serum |
| 459 | pt-keli-su |  |  | 1886 | 1771 | 100% | name | 100 |  |  |  | BELOW 4% |  |  | Patient |  | Celiac disease panel - Serum |
| 460 | pt-keli-xl |  |  | 692 | 685 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Celiac disease panel - Serum |
| 461 | pt-kelia-m |  |  | 229 | 225 | 100% | name | 100 |  |  |  |  |  |  | Patient | Supine (lying down) | Celiac disease panel - Serum |
| 462 | pt-kelilaa |  |  | 133 | 133 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Celiac disease panel - Serum |
| 463 | pt-keliseu |  |  | 1388 | 1350 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Celiac disease panel - Serum |
| 464 | s-keli-s |  |  | 506 | 502 | 100% | name | 100 |  |  |  |  |  |  | Serum | Stimulation, stimulated | Celiac disease panel - Serum |
| 465 | s-keli-t |  |  | 433 | 360 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Celiac disease panel - Serum |
| 466 | s-keli-tl |  |  | 134 | 134 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Celiac disease panel - Serum |
| 467 | s-kelia-l |  |  | 546 | 528 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Celiac disease panel - Serum |
| 468 | s-kelia-m |  |  | 1699 | 1667 | 100% | name | 100 |  |  |  |  |  |  | Serum | Supine (lying down) | Celiac disease panel - Serum |
| 469 | s-kelia-se |  |  | 464 | 461 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Celiac disease panel - Serum |
| 470 | s-keliab |  |  | 9351 | 6608 | 100% | name | 100 |  |  | N[418] |  |  |  | Serum |  | Celiac disease panel - Serum |
| 471 | s-keliat1 |  |  | 535 | 528 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Celiac disease panel - Serum |
| 472 | s-kelila |  |  | 1465 | 1334 | 100% | name | 100 |  |  | N[89] |  |  |  | Serum |  | Celiac disease panel - Serum |
| 473 | s-keliseu |  |  | 30985 | 26396 | 100% | name | 100 |  |  | N[9044] |  |  |  | Serum |  | Celiac disease panel - Serum |
| 474 | s-keliseul |  |  | 10249 | 8340 | 100% | name | 100 |  |  | N[770] |  |  |  | Serum |  | Celiac disease panel - Serum |
| 475 | s-kelisu |  |  | 3374 | 2870 | 100% | name | 100 |  |  | N[729] |  |  |  | Serum |  | Celiac disease panel - Serum |
| 476 | s-kem |  |  | 1500 | 467 | 100% | name | 100 |  |  | N[347] |  |  |  | Serum |  | Chemistry panel - Serum or Plasma |
| 477 | s-kem10.1 |  |  | 113 | 26 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Chemistry panel - Serum or Plasma |
| 478 | s-keto,tk |  |  | 129 | 108 | 100% | name+values | 2.33 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.3, 0.4] |  |  |  |  |  | Serum |  | Ketones [Moles/volume] in Serum or Plasma |
| 479 | u-kemvt,blo |  |  | 222 | 138 | 100% | name | 68.02 |  |  |  | POS 47%, NEG 24% |  |  | Urine |  | Hemoglobin [Presence] in Urine by Test strip |
| 480 | u-kemvt,glu |  |  | 219 | 136 | 100% | name | 92.69 |  |  |  | POS 8%, NEG 51% |  |  | Urine |  | Glucose [Presence] in Urine by Test strip |
| 481 | u-kemvt,ket |  |  | 225 | 139 | 100% | name | 95.56 |  |  |  | POS 7%, NEG 51% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 482 | u-kemvt,leu |  |  | 220 | 138 | 100% | name | 74.55 |  |  |  | POS 39%, NEG 34% |  |  | Urine |  | Leukocyte esterase [Presence] in Urine by Test strip |
| 483 | u-kemvt,nit |  |  | 223 | 138 | 100% | name | 100 |  |  |  | POS 17%, NEG 47% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 484 | u-kemvt,pro |  |  | 225 | 139 | 100% | name | 83.11 |  |  |  | POS 24%, NEG 42% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 485 | u-kemvt,sg |  |  | 225 | 139 | 100% | name+values | 16 | [1.01, 1.01, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025, 1.025] |  |  |  |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 486 | u-ket |  |  | 821 | 466 | 100% | name | 94.4 |  |  |  | POS 8%, NEG 90% |  |  | Urine |  | Ketones [Presence] in Urine |
| 487 | u-ket-o |  |  | 212 | 149 | 100% | name+values | 65.09 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | A[16] | POS 9%, NEG 56% |  |  | Urine | Qualitative test (also semi-quantitative) | Ketones [Moles/volume] in Urine |
| 488 | u-keto |  |  | 3886 | 2166 | 100% | name | 98.58 |  |  | N[120] | POS 9%, NEG 63% |  |  | Urine |  | Ketones [Presence] in Urine |
| 489 | u-keto,tk |  |  | 165 | 151 | 100% | name+values | 41.21 | [0, 0, 0, 0, 0, 0, 0, 0, 0.1] | AF[,0] AM[,0] |  | NEG 31% |  |  | Urine |  | Ketones [Moles/volume] in Urine |
| 490 | u-keto-0 |  |  | 2647 | 875 | 100% | name | 97.73 |  |  | N[1478];A[115] | POS 7%, NEG 44% |  |  | Urine |  | Ketones [Presence] in Urine |
| 491 | u-keto-de |  |  | 153 | 150 | 100% | name+values | 0 | [1174, 1244, 1318, 1347, 1383, 1420, 1478, 1521, 1673] |  |  |  |  |  | Urine |  | Ketones [Moles/volume] in Urine |
| 492 | u-keto-hy |  |  | 2642 | 1400 | 100% | name | 100 |  |  | A[298] | NEG 89% |  |  | Urine |  | Ketones [Presence] in Urine |
| 493 | u-keto-o. |  |  | 25732 | 11462 | 100% | name | 99.96 |  |  | N[6956] | POS 2%, NEG 97% |  |  | Urine |  | Ketones [Presence] in Urine |
| 494 | u-keto-ov |  |  | 813 | 547 | 100% | name | 99.02 |  |  |  | POS 12%, NEG 88% |  |  | Urine |  | Ketones [Presence] in Urine |
| 495 | u-keto-pi |  |  | 421 | 273 | 100% | name | 86.94 |  |  |  | POS 15%, NEG 83% |  |  | Urine |  | Ketones [Presence] in Urine |
| 496 | u-keto-pika |  |  | 247 | 185 | 100% | name | 86.23 |  |  |  | POS 17%, NEG 80% |  |  | Urine |  | Ketones [Presence] in Urine |
| 497 | u-ketostix |  |  | 1046 | 767 | 100% | name | 94.84 |  |  |  | POS 8%, NEG 72% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |

