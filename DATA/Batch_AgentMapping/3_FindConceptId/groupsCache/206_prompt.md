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
Here is group 206.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3041918 | Cholesterol [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 1.000 | 14,550 |
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,139,390 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,110,520 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,073,020 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 28,650 |
| 42868678 | Cholesterol non HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 483,670 |
| 42868674 | Cholesterol in HDL/Cholesterol.total [Molar ratio] in Serum or Plasma | LOINC | TRUE | /10*3 | 1.000 | 0 |
| 3016087 | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 1,334,960 |
| 42870529 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay | LOINC | TRUE | mmol/L | 1.000 | 316,650 |
| 42868677 | Cholesterol in VLDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.947 | 0 |
| 3023884 | Cholesterol in HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.944 | 5,105,590 |
| 3020189 | Cholesterol in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.939 | 9,530 |
| 3011163 | Cholesterol.total/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.938 | 75,064,970 |
| 3009966 | Cholesterol in LDL [Mass/volume] in Serum or Plasma by Direct assay | LOINC | TRUE | mg/L | 0.937 | 28,910,310 |
| 3033364 | Cholesterol [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 0.936 | 21,530 |
| 1175998 | Cholesterol in LDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.934 | 0 |
| 1175889 | Cholesterol in LDL 1 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.931 | 0 |
| 3005561 | Cholesterol in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.930 | 0 |
| 1175571 | Cholesterol in LDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.928 | 0 |
| 1175617 | Cholesterol in LDL 5 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.925 | 0 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.922 | 0 |
| 3028437 | Cholesterol in LDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.919 | 124,476,490 |
| 1175794 | Cholesterol in LDL 7 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.919 | 0 |
| 3027114 | Cholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 125,403,880 |
| 3038920 | Triglyceride in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.914 | 1,410 |
| 3007352 | Cholesterol in VLDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 4,535,580 |
| 3044491 | Cholesterol non HDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.912 | 60,248,620 |
| 1175225 | Cholesterol in LDL 6 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.911 | 0 |
| 3049783 | Cholesterol in HDL/Cholesterol in HDL+VLDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 0 |
| 3052202 | Cholesterol non HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 882,520 |
| 3007070 | Cholesterol in HDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.907 | 120,196,300 |
| 40759253 | Cholesterol in HDL 2a [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.904 | 1,620 |
| 40768809 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.902 | 155,520 |
| 44787075 | Cholestanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.902 | 0 |
| 3045001 | Cholesterol in LDL/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.900 | 71,410 |
| 40757504 | Cholesterol.non-esterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.900 | 0 |
| 3038988 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.896 | 298,720 |
| 40759254 | Cholesterol in HDL 2b [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.894 | 0 |
| 44817191 | Cholesterol sulfate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.893 | 0 |
| 21491001 | Cholesterol [Moles/volume] in Pericardial fluid | LOINC | TRUE | mmol/L | 0.891 | 0 |
| 3015548 | Cholesterol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.888 | 17,040 |
| 3052261 | Cholesterol in VLDL 3 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.885 | 77,770 |
| 40757502 | Cholesterol [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.883 | 0 |
| 3013104 | Cholesterol.total/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.880 | 9,710 |
| 3048229 | Cholesterol in VLDL [Mass/volume] in Serum or Plasma ultracentrifugate | LOINC | TRUE | mg/L | 0.875 | 0 |
| 3030792 | Cholesterol in HDL [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.871 | 0 |
| 3041537 | Cholesterol [Moles/volume] in Synovial fluid | LOINC | TRUE | mmol/L | 0.869 | 0 |
| 3027939 | Cholesterol in HDL/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 142,360 |
| 3010132 | Cholesterol in LDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.849 | 111,830 |
| 3011570 | Cholesterol [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 40758736 | Triglyceride/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.844 | 13,170 |
| 3002109 | Cholesterol in LDL/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.839 | 11,690,630 |
| 3028288 | Cholesterol in LDL [Mass/volume] in Serum or Plasma by calculation | LOINC | TRUE | mg/L | 0.835 | 86,999,640 |
| 44787076 | Cholestanol/Cholesterol in Serum or Plasma | LOINC | TRUE | % | 0.822 | 0 |
| 3009596 | Cholesterol in VLDL [Mass/volume] in Serum or Plasma by calculation | LOINC | TRUE | mg/L | 0.818 | 46,419,010 |
| 3002651 | Cholesterol [Mass/volume] in Peritoneal fluid | LOINC | TRUE | mg/L | 0.816 | 5,080 |
| 645821 | Cholesterol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.812 | 0 |
| 40760031 | Cholesterol [Mass/volume] in Pericardial fluid | LOINC | TRUE | mg/L | 0.810 | 0 |
| 3001506 | Lipoprotein.beta [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.807 | 0 |
| 3031775 | Cholesterol in VLDL/Triglyceride [Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.799 | 3,210 |
| 40758959 | Cholesterol/Phospholipid [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.798 | 0 |
| 36031267 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Calculated by Martin-Hopkins | LOINC | TRUE | mmol/L | 0.795 | 0 |
| 3028195 | Cholesterol.non-esterified [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.793 | 0 |
| 3024723 | Cholesterol/Triglyceride [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.791 | 401,380 |
| 3037598 | Cholesterol esters/Cholesterol.total in Serum or Plasma | LOINC | TRUE | % | 0.784 | 0 |
| 3008254 | Cholesterol esters [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.778 | 0 |
| 3049873 | Cholesterol [Mass/volume] in Serum or Plasma ultracentrifugate | LOINC | TRUE | mg/L | 0.766 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9104 | fp-kol | mmol/l | mmol/l | 1462861 | 357125 | 99% | name+unit+values | 0 | [3.2, 3.6, 4, 4.3, 4.6, 4.9, 5.2, 5.6, 6.2] | AF[,5] AM[,5] MF[,5] MM[,5] | N[225549];A[233357];H[134569] |  | fP-Kolesteroli |  | Fasting plasma |  | Cholesterol [Moles/volume] in Serum or Plasma --fasting |
| 9105 | fp-kol |  |  | 20106 | 16439 | 1% | name | 100 |  | AF[,5] AM[,5] MF[,5] MM[,5] | N[505];A[1017];H[24] |  | fP-Kolesteroli |  | Fasting plasma |  | Cholesterol [Moles/volume] in Serum or Plasma --fasting |
| 9106 | fp-kolesteroli | mmol/l | mmol/l | 22402 | 14626 | 99% | name+unit+values | 0 | [2.9, 3.3, 3.6, 3.9, 4.2, 4.5, 4.9, 5.3, 5.9] | AF[,5] AM[,5] MF[,5] MM[,5] | N[1814];A[6122];H[46] |  |  |  | Fasting plasma |  | Cholesterol [Moles/volume] in Serum or Plasma --fasting |
| 9107 | fp-kolesteroli |  |  | 324 | 222 | 1% | name | 94.14 |  | AF[,5] AM[,5] |  |  |  |  | Fasting plasma |  | Cholesterol [Moles/volume] in Serum or Plasma --fasting |
| 9108 | fp-non-hdl | mmol/l | mmol/l | 7128 | 6499 | 94% | name+unit+values | 0.01 | [1.6, 1.9, 2.1, 2.4, 2.6, 2.9, 3.2, 3.6, 4.1] | AF[,3.8] AM[,3.8] MF[,3.8] MM[,3.8] | N[5382];A[555];H[598] |  | fP-non-HDL-kolesteroli |  | Fasting plasma |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma --fasting |
| 9109 | fp-non-hdl |  |  | 438 | 428 | 6% | name+values | 3.42 | [1.8, 2.1, 2.4, 2.7, 2.9, 3.1, 3.5, 3.8, 4.3] | AF[,3.8] AM[,3.8] | N[333];H[89] |  | fP-non-HDL-kolesteroli |  | Fasting plasma |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma --fasting |
| 9110 | fp-non-hdl-kolesteroli,laskennallinen | mmol/l | mmol/l | 1632 | 1425 | 100% | name+unit+values | 0 | [1.6, 1.9, 2.2, 2.5, 2.7, 3, 3.3, 3.7, 4.3] | AF[,3.8] | N[12];A[295] |  |  |  | Fasting plasma |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma by calculation --fasting |
| 9111 | fs-kol | mmol/l | mmol/l | 278474 | 116055 | 100% | name+unit+values | 0 | [3.7, 4.1, 4.4, 4.7, 5, 5.3, 5.6, 5.9, 6.4] | AF[,5] AM[,5] MF[,5] MM[,5] | N[42866];A[7988];H[125302] |  | fS-Kolesteroli |  | Fasting serum |  | Cholesterol [Moles/volume] in Serum or Plasma --fasting |
| 9112 | fs-kol |  |  | 542 | 477 | 0% | name | 100 |  | AF[,5] AM[,5] | N[62];H[27] |  | fS-Kolesteroli |  | Fasting serum |  | Cholesterol [Moles/volume] in Serum or Plasma --fasting |
| 9113 | fs-kolesteroli | mmol/l | mmol/l | 3987 | 2850 | 100% | name+unit+values | 0 | [3.8, 4.2, 4.5, 4.8, 5.1, 5.4, 5.7, 6, 6.5] | AF[0,5] AM[0,5] | N[1945];A[1926];H[83] |  |  |  | Fasting serum |  | Cholesterol [Moles/volume] in Serum or Plasma --fasting |
| 9114 | fs-kolesteroli/hdl-kolesteroli-suhde |  |  | 382 | 321 | 100% | name+values | 54.97 | [2.2, 2.4, 2.7, 2.9, 3.2, 3.4, 3.8, 4.1, 4.6] |  |  |  |  |  | Fasting serum |  | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma --fasting |
| 9115 | fs-kolesterolinjahdl-kolesterolinsuhde |  |  | 303 | 251 | 100% | name+values | 20.13 | [2.3, 2.6, 2.9, 3.1, 3.3, 3.6, 4, 4.5, 5.2] |  | N[229] |  |  |  | Fasting serum |  | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma --fasting |
| 9116 | fs-non-hdl | % | % | 563 | 547 | 28% | name+unit+values | 0 | [22, 26, 28, 30, 33, 35, 38, 41, 46] |  | N[563] |  | fS-non-HDL-kolesteroli |  | Fasting serum |  | Cholesterol non HDL/Cholesterol.total [Ratio] in Serum or Plasma --fasting |
| 9117 | fs-non-hdl | mmol/l | mmol/l | 1032 | 975 | 50% | name+unit+values | 0 | [2, 2.4, 2.7, 3, 3.2, 3.5, 3.8, 4.1, 4.6] | AF[,3.8] AM[,3.8] | N[579];A[40];H[97] |  | fS-non-HDL-kolesteroli |  | Fasting serum |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma --fasting |
| 9118 | fs-non-hdl |  |  | 450 | 444 | 22% | name | 96.22 |  |  | N[14] |  | fS-non-HDL-kolesteroli |  | Fasting serum |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma --fasting |
| 9119 | fs-non-hdl-kolesteroli | mmol/l | mmol/l | 432 | 383 | 77% | name+unit+values | 0 | [2.3, 2.6, 2.9, 3.1, 3.4, 3.7, 3.9, 4.4, 4.9] |  |  |  |  |  | Fasting serum |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma --fasting |
| 9120 | fs-non-hdl-kolesteroli |  |  | 132 | 125 | 23% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma --fasting |
| 9121 | hdl-kol/kol-suhde | ratio | ratio | 331 | 131 | 100% | name+unit+values | 0 | [0.2, 0.23, 0.25, 0.27, 0.29, 0.32, 0.34, 0.38, 0.41] | AF[0.2,] AM[0.2,] | N[301];A[30] |  |  |  |  |  | Cholesterol in HDL/Cholesterol.total [Molar ratio] in Serum or Plasma |
| 9122 | hdl-kolesteroli | mmol/l | mmol/l | 12413 | 9314 | 100% | name+unit+values | 0 | [1.01, 1.14, 1.25, 1.35, 1.45, 1.55, 1.68, 1.84, 2.08] | AF[1.2,] AM[1,] | N[3926];L[657] |  |  |  |  |  | Cholesterol in HDL [Moles/volume] in Serum or Plasma |
| 9123 | kolesteroli | mmol/l | mmol/l | 28078 | 21007 | 99% | name+unit+values | 0 | [3, 3.4, 3.7, 4, 4.3, 4.6, 5, 5.4, 5.9] | AF[,5] AM[,5] | N[8695];A[2564];H[3591] |  |  |  |  |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 9124 | kolesteroli |  |  | 205 | 199 | 1% | name | 96.59 |  |  |  |  |  |  |  |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 9125 | kolesteroli,lowdensity | mmol/l | mmol/l | 5977 | 4618 | 100% | name+unit+values | 0 | [1.7, 2.1, 2.4, 2.7, 2.9, 3.2, 3.5, 3.8, 4.2] | AF[,3] AM[,3] | N[3308];H[2669] |  |  |  |  |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma |
| 9126 | kolesteroli,plasmasta | mmol/l | mmol/l | 431 | 418 | 96% | name+unit+values | 0 | [3.3, 3.7, 4, 4.2, 4.5, 4.8, 5.1, 5.5, 6] | AF[,5] AM[,5] | N[276];A[13];H[130] |  |  |  |  |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 9127 | kolesteroli/hdl-kolesteroli-suhde |  |  | 5526 | 4445 | 100% | name+values | 92 | [2.2, 2.4, 2.7, 2.9, 3.2, 3.4, 3.7, 4.1, 4.6] |  | N[87];H[15] |  |  |  |  |  | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma |
| 9128 | kolesteroli/hdl-suhde |  | ratio | 51597 | 34581 | 100% | name+unit+values | 0.03 | [2.3, 2.6, 2.8, 3, 3.3, 3.5, 3.8, 4.2, 4.9] |  | N[21190];H[6434] |  |  |  |  |  | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma |
| 9129 | kolesteroli/hdl-suhdevv65 |  |  | 250 | 226 | 100% | name+values | 0 | [2.1, 2.4, 2.5, 2.7, 2.9, 3.1, 3.3, 3.7, 4] |  | N[223];H[27] |  |  |  |  |  | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma |
| 9130 | kolesteroli/lipidit | mmol/l | mmol/l | 2903 | 1922 | 100% | name+unit+values | 0 | [3.7, 4, 4.3, 4.6, 4.8, 5.1, 5.4, 5.7, 6.2] | AF[,5] AM[,5] | N[1580];A[1323] |  |  |  |  |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 9131 | kolesterolinjahdl-kolest.suhde |  | ratio | 268 | 163 | 100% | name+unit+values | 0.37 | [2.6, 2.8, 3, 3.2, 3.4, 3.6, 3.8, 4.1, 4.7] |  | N[207] |  |  |  |  |  | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma |
| 9132 | kolesterolinjahdl-kolesterolinsuhde |  |  | 865 | 662 | 98% | name+values | 1.97 | [2.5, 2.8, 3, 3.2, 3.4, 3.7, 4, 4.3, 5.08] | AF[0,4] | N[635];A[221] |  |  |  |  |  | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma |
| 9133 | kolesteroliplasmasta | mmol/l | mmol/l | 695 | 501 | 100% | name+unit+values | 0 | [3.7, 4.1, 4.4, 4.7, 4.9, 5.1, 5.4, 5.7, 6.1] |  | N[385];A[310] |  |  |  |  |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 9134 | ldl-kolesteroli | mmol/l | mmol/l | 20920 | 12806 | 100% | name+unit+values | 0 | [1.1, 1.4, 1.6, 1.8, 2, 2.2, 2.6, 3, 3.5] | AF[,3] AM[,3] | N[7156];H[1537] |  |  |  |  |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma |
| 9135 | non-hdl |  | mmol/l | 80866 | 46653 | 100% | name+unit+values | 0.04 | [2.2, 2.6, 2.9, 3.2, 3.5, 3.7, 4, 4.4, 4.9] | AF[,3.8] AM[,3.8] | N[15287];A[139];H[21870] |  |  |  |  |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma |
| 9136 | non-hdl-kolesteroli | mmol/l | mmol/l | 4043 | 3496 | 91% | name+unit+values | 0 | [2, 2.3, 2.6, 2.9, 3.2, 3.5, 3.7, 4.1, 4.6] |  | N[49];A[8] |  |  |  |  |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma |
| 9137 | non-hdl-kolesteroli |  |  | 402 | 378 | 9% | name | 100 |  |  |  |  |  |  |  |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma |
| 9138 | non-hdl-kolesteroli(-non-hdl) | mmol/l | mmol/l | 1864 | 1605 | 100% | name+unit+values | 0 | [2, 2.3, 2.6, 2.8, 3.1, 3.4, 3.6, 4, 4.4] |  |  |  |  |  |  |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma |
| 9139 | non-hdl-kolesteroli,paastoplasma | mmol/l | mmol/l | 10959 | 9320 | 100% | name+unit+values | 0 | [1.6, 1.9, 2.1, 2.3, 2.6, 2.8, 3.1, 3.6, 4.1] | AF[,3.8] AM[,3.8] | A[1777] |  |  |  |  |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma --fasting |
| 9140 | non-hdl-kolesteroli,plasma | mmol/l | mmol/l | 7624 | 6773 | 100% | name+unit+values | 0 | [1.6, 1.9, 2.1, 2.3, 2.6, 2.9, 3.2, 3.6, 4.2] | AF[,3.8] | A[1351] |  |  |  |  |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma |
| 9141 | non-hdl-kolesteroli,plasmasta,laskennallinen | mmol/l | mmol/l | 1449 | 1322 | 100% | name+unit+values | 0 | [2, 2.3, 2.6, 2.8, 3, 3.2, 3.5, 3.9, 4.3] | AF[,3.8] AM[,3.8] | N[972];A[158];H[144] |  |  |  |  |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma by calculation |
| 9142 | p-kol | mmol/l | mmol/l | 370108 | 165336 | 99% | name+unit+values | 0 | [3, 3.4, 3.7, 4, 4.3, 4.6, 4.9, 5.3, 5.9] | AF[,5] AM[,5] MF[,5] MM[,5] | N[142256];A[42110];H[47337] |  | P -Kolesteroli |  | Plasma |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 9143 | p-kol |  |  | 3648 | 3213 | 1% | name | 100 |  | AF[0,5] AM[0,5] | N[199];A[6] |  | P -Kolesteroli |  | Plasma |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 9144 | p-kolesteroli | mmol/l | mmol/l | 9208 | 6868 | 100% | name+unit+values | 0.01 | [2.9, 3.3, 3.6, 3.9, 4.2, 4.5, 4.9, 5.3, 5.9] | AF[,5] AM[,5] | N[1202];A[2288];H[44] |  |  |  | Plasma |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 9145 | p-kolesteroli,hdl | mmol/l | mmol/l | 548 | 444 | 100% | name+unit+values | 0 | [0.91, 1.04, 1.15, 1.24, 1.33, 1.42, 1.55, 1.73, 1.97] | AF[1.2,] AM[1,] | N[202];L[65] |  |  |  | Plasma |  | Cholesterol in HDL [Moles/volume] in Serum or Plasma |
| 9146 | p-kolesteroli,ldl | mmol/l | mmol/l | 1557 | 1306 | 99% | name+unit+values | 0 | [1, 1.1, 1.3, 1.4, 1.6, 1.8, 2, 2.4, 3] | AF[,3] AM[,3] | N[917];H[89] |  |  |  | Plasma |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma |
| 9147 | p-kolesteroli-ldl | mmol/l | mmol/l | 136 | 102 | 100% | name+unit+values | 0 | [1.3, 1.6, 1.7, 2, 2.2, 2.4, 2.8, 3.2, 3.8] | AF[,3] AM[,3] | N[99];A[37] |  |  |  | Plasma |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma |
| 9148 | p-ldl-kolesteroli,suoramittaus | mmol/l | mmol/l | 191 | 162 | 100% | name+unit+values | 0 | [2.2, 2.4, 2.8, 3, 3.3, 3.6, 3.8, 4.2, 4.5] |  | N[77];A[114] |  |  |  | Plasma |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay |
| 9149 | p-non-hdl | mmol/l | mmol/l | 24011 | 21442 | 98% | name+unit+values | 0 | [1.7, 1.9, 2.2, 2.5, 2.7, 3, 3.3, 3.7, 4.2] | AF[,3.8] AM[,3.8] MF[,3.8] MM[,3.8] | N[18442];A[703];H[3602] |  | P -non-HDL-kolesteroli |  | Plasma |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma |
| 9150 | p-non-hdl |  |  | 393 | 380 | 2% | name | 100 |  |  |  |  | P -non-HDL-kolesteroli |  | Plasma |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma |
| 9151 | p-non-hdl-kolesteroli,laskennallinen | mmol/l | mmol/l | 5083 | 4906 | 100% | name+unit+values | 0 | [1.6, 1.9, 2.1, 2.4, 2.6, 2.9, 3.3, 3.6, 4.1] | AF[,3.8] AM[,3.8] MF[,3.8] MM[,3.8] | N[279];A[748];H[71] |  |  |  | Plasma |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma by calculation |
| 9152 | pf-kol | mmol/l | mmol/l | 674 | 545 | 63% | name+unit+values | 0 | [0.67, 0.95, 1.1, 1.3, 1.5, 1.8, 2, 2.3, 2.8] |  | H[22] |  | Pf-Kolesteroli |  | Pleural fluid |  | Cholesterol [Moles/volume] in Pleural fluid |
| 9153 | pf-kol |  |  | 390 | 349 | 37% | name | 98.46 |  |  |  | BELOW 2% | Pf-Kolesteroli |  | Pleural fluid |  | Cholesterol [Moles/volume] in Pleural fluid |
| 9154 | s-hdl-kolesteroli | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.9, 2.1] | AF[1.2,] AM[1,] | N[225];L[42] |  |  |  | Serum |  | Cholesterol in HDL [Moles/volume] in Serum or Plasma |
| 9155 | s-kol | mmol/l | mmol/l | 54860 | 42194 | 99% | name+unit+values | 0 | [3.5, 3.9, 4.2, 4.5, 4.8, 5, 5.3, 5.7, 6.1] | AF[,5] AM[,5] | N[31049];A[341];H[22247] |  | S -Kolesteroli |  | Serum |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 9156 | s-kol |  |  | 460 | 400 | 1% | name | 91.52 |  | AF[0,5] AM[0,5] | H[40] |  | S -Kolesteroli |  | Serum |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 9157 | s-kol/kol-hdl-suhde |  |  | 126 | 102 | 100% | name+values | 36.51 | [2.6, 2.9, 3.2, 3.3, 3.5, 3.7, 4, 4.5, 5] |  | N[103];A[23] |  |  |  | Serum |  | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma |
| 9158 | s-kolesteroli/hdl-kolesterolisuhde |  |  | 1155 | 629 | 100% | name+values | 39.39 | [2.1, 2.3, 2.4, 2.6, 2.8, 3, 3.3, 3.7, 4.3] |  | N[28] |  |  |  | Serum |  | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma |
| 9159 | s-kolesterolitasapaino |  |  | 267 | 245 | 100% | name+values | 0 | [50, 60, 65, 70, 76, 80, 83, 87, 92] |  |  |  |  |  | Serum |  | Cholesterol balance in Serum or Plasma |
| 9160 | s-ldl-kolesteroli | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [1.9, 2.1, 2.4, 2.6, 2.8, 3, 3.2, 3.5, 3.8] | AF[,3] AM[,3] | N[159];H[108] |  |  |  | Serum |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma |
| 9161 | s-ngkokonaiskolesteroli | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [3.8, 4.1, 4.5, 4.7, 4.9, 5.2, 5.4, 5.7, 6.3] | AF[,5] AM[,5] | N[147];H[120] |  |  |  | Serum |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 9162 | s-non-hdl | mmol/l | mmol/l | 4539 | 4287 | 87% | name+unit+values | 0 | [2, 2.3, 2.6, 2.8, 3.1, 3.4, 3.7, 4, 4.6] | AF[,3.8] AM[,3.8] | N[3288];H[637];I[6] |  | S -non-HDL-kolesteroli |  | Serum |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma |
| 9163 | s-non-hdl |  |  | 659 | 644 | 13% | name+values | 86.8 | [2.3, 2.5, 2.7, 2.9, 3.1, 3.3, 3.6, 4.2, 5.2] |  | N[87] |  | S -non-HDL-kolesteroli |  | Serum |  | Cholesterol non HDL [Moles/volume] in Serum or Plasma |
| 9164 | s-vldl-kolesteroli | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.32, 0.39, 0.46, 0.52, 0.56, 0.62, 0.68, 0.76, 0.93] | AF[0.1,1.7] AM[0.1,1.7] | N[267] |  |  |  | Serum |  | Cholesterol in VLDL [Moles/volume] in Serum or Plasma |

