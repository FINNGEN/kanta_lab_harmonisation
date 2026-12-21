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
Here is group 208.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044290 | Cell count panel - Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 15,300 |
| 3044941 | Cell count panel - Synovial fluid | LOINC | TRUE |  | 1.000 | 2,680 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 64,780 |
| 3027475 | Erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 1.000 | 91,870 |
| 3015024 | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | mmol/L | 1.000 | 14,270 |
| 3016701 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mmol/L | 1.000 | 13,640 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 1.000 | 30,130 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,420 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 1.000 | 28,650 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 36,910 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 1.000 | 20,300 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 48,290 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,120 |
| 3000919 | Neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 79,580 |
| 3019473 | Protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 1.000 | 750,640 |
| 3019047 | Glucose [Moles/volume] in Serum or Plasma --2.5 hours post dose glucose | LOINC | TRUE | mmol/L | 0.971 | 0 |
| 3034101 | Glucose [Moles/volume] in Serum or Plasma --2.6 hours post dose glucose | LOINC | TRUE | mmol/L | 0.970 | 0 |
| 3036895 | Glucose [Moles/volume] in Serum or Plasma --1.5 hours post dose glucose | LOINC | TRUE | mmol/L | 0.969 | 0 |
| 3006520 | Glucose [Moles/volume] in Serum or Plasma --2.3 hours post dose glucose | LOINC | TRUE | mmol/L | 0.965 | 0 |
| 3007619 | Glucose [Moles/volume] in Serum or Plasma --1.6 hours post dose glucose | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 3003912 | Glucose [Moles/volume] in Serum or Plasma --1.3 hours post dose glucose | LOINC | TRUE | mmol/L | 0.962 | 0 |
| 3014792 | Clue cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.957 | 12,060 |
| 3012413 | Glucose [Moles/volume] in Serum or Plasma --2 hours post meal | LOINC | TRUE | mmol/L | 0.955 | 0 |
| 647478 | Clue cells [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.955 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.955 | 0 |
| 3040659 | Glucose [Moles/volume] in Serum or Plasma --1 hour post meal | LOINC | TRUE | mmol/L | 0.951 | 0 |
| 3037432 | Glucose [Moles/volume] in Serum or Plasma --1 hour post 100 g glucose PO | LOINC | TRUE | mmol/L | 0.950 | 0 |
| 40757389 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose insulin IV | LOINC | TRUE | mmol/L | 0.948 | 0 |
| 3010034 | Eosinophils/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.948 | 34,500 |
| 3039422 | Glucose [Moles/volume] in Serum or Plasma --1 hour post 75 g glucose PO | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 3009154 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 100 g glucose PO | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 3026300 | Glucose [Mass/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mg/L | 0.947 | 435,380 |
| 3010300 | Glucose [Mass/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | mg/L | 0.947 | 2,348,200 |
| 3017538 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 75 g glucose PO | LOINC | TRUE | mmol/L | 0.946 | 17,160 |
| 3020869 | Glucose [Moles/volume] in Serum or Plasma --1 hour post 50 g glucose PO | LOINC | TRUE | mmol/L | 0.946 | 0 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.943 | 85,270 |
| 3037429 | Mononuclear cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.943 | 26,140 |
| 3022340 | Neutrophils/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.942 | 19,950 |
| 3020707 | Mononuclear cells/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.941 | 370,630 |
| 3009490 | Mononuclear cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.941 | 33,060 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 25,690 |
| 3040145 | Nucleated cells [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.939 | 28,940 |
| 3002666 | Glucose [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | mg/L | 0.936 | 29,890 |
| 3039497 | Nucleated cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.935 | 6,030 |
| 40761998 | Nucleated cells [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.934 | 22,960 |
| 3036468 | Granulocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.932 | 19,520 |
| 42868526 | Granulocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 3044298 | Cell count and Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.931 | 30,610 |
| 1988206 | Nucleated cells [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*9/L | 0.930 | 0 |
| 3041408 | Nucleated cells [#/volume] in Peritoneal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.930 | 5,360 |
| 42869454 | Mononuclear cells/Leukocytes in Body fluid by Automated count | LOINC | TRUE | % | 0.930 | 1,800 |
| 3045777 | Cell count and Differential panel - Synovial fluid | LOINC | TRUE |  | 0.928 | 0 |
| 42868549 | Mononuclear cells/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.927 | 0 |
| 3012986 | Erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.927 | 21,630 |
| 3041079 | Nucleated cells [#/volume] in Pleural fluid by Automated count | LOINC | TRUE | 10*9/L | 0.926 | 73,890 |
| 42868550 | Granulocytes/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.923 | 0 |
| 3010409 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.920 | 14,509,840 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.920 | 1,504,690 |
| 42868528 | Mononuclear cells/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.920 | 0 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.920 | 58,800 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.914 | 23,920 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.911 | 622,780 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.909 | 2,680 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.902 | 1,803,510 |
| 3042469 | Glucose [Moles/volume] in Serum or Plasma --pre-meal | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3015637 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 3047152 | Clue cells [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.901 | 85,900 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.899 | 3,280 |
| 3019298 | Eosinophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.899 | 89,410 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.898 | 0 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.897 | 20,710 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.896 | 88,370 |
| 44786796 | Mononuclear cells [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.895 | 0 |
| 40757361 | Cell count and Diff panel with Gluc and Prot - Cerebral spinal fluid | LOINC | TRUE |  | 0.893 | 0 |
| 46234960 | Protein [Mass/volume] in Cerebral spinal fluid --3rd tube | LOINC | TRUE | kg/L | 0.892 | 0 |
| 3031154 | Granulocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.891 | 40,790 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.890 | 67,960 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 3048522 | Glucose [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 46234959 | Protein [Mass/volume] in Cerebral spinal fluid --2nd tube | LOINC | TRUE | kg/L | 0.887 | 0 |
| 3005207 | Neutrophils/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.886 | 1,400 |
| 3035611 | Eosinophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.886 | 31,280 |
| 46236950 | Fasting glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.885 | 0 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 11,070 |
| 3043387 | Monocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.885 | 78,870 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.885 | 0 |
| 40758914 | Nucleated cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.883 | 85,350 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.882 | 13,205,110 |
| 46235202 | Protein [Mass/volume] in Cerebral spinal fluid --4th tube | LOINC | TRUE | kg/L | 0.880 | 0 |
| 3023487 | Leukocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.880 | 32,990 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.879 | 102,610 |
| 3031467 | Mononuclear cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.879 | 0 |
| 3012720 | Neutrophils [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.878 | 0 |
| 46234958 | Protein [Mass/volume] in Cerebral spinal fluid --1st tube | LOINC | TRUE | g/L | 0.878 | 0 |
| 3030872 | Granulocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.878 | 2,800 |
| 3020853 | Mononuclear cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.877 | 48,480 |
| 42868524 | Mononuclear cells/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.876 | 0 |
| 3030884 | Polymorphonuclear cells [#/volume] in Cerebral spinal fluid | LOINC | FALSE |  | 0.876 | 53,660 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.876 | 36,630 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.874 | 27,380 |
| 3029856 | Leukocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.873 | 6,270 |
| 3031142 | Granulocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.871 | 6,450 |
| 3000541 | Mononuclear cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.870 | 6,570 |
| 3016487 | Eosinophils/Leukocytes in Pericardial fluid by Manual count | LOINC | TRUE | % | 0.869 | 2,760 |
| 3012610 | Eosinophils/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.868 | 0 |
| 3032893 | Mononuclear cells [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.868 | 172,770 |
| 3031004 | Mononuclear cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.867 | 1,488,010 |
| 3023199 | Leukocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.867 | 73,380 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.867 | 9,610 |
| 3045291 | Glucose [Moles/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 3044364 | Nucleated erythrocytes [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.864 | 0 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.863 | 2,658,390 |
| 40761570 | Nucleated cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.863 | 40,800 |
| 44816705 | Nucleated cells [#/volume] in Dialysis fluid by Manual count | LOINC | TRUE | 10*6/L | 0.863 | 0 |
| 3021538 | Neutrophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.863 | 4,140 |
| 1761382 | Granulocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.863 | 0 |
| 3015187 | Cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.861 | 12,520 |
| 3008109 | Cells [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.861 | 0 |
| 40765175 | Nucleated erythrocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*6/L | 0.861 | 0 |
| 3020057 | Protein [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.861 | 1,940 |
| 3026514 | Neutrophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.861 | 36,630 |
| 3021855 | Mononuclear cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.860 | 4,680 |
| 1989222 | Leukocytes [#/volume] in Bronchoalveolar lavage by Automated count | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 3020979 | Major crossmatch.re-crossmatch [Interpretation] | LOINC | TRUE |  | 0.860 | 0 |
| 3008359 | Neutrophils [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.860 | 9,840 |
| 3041071 | Nucleated cells [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.859 | 0 |
| 40762876 | Glucose [Moles/volume] in Serum or Plasma --3 PM specimen | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 3047130 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --3rd tube | LOINC | TRUE | 10*6/L | 0.859 | 0 |
| 3010144 | Erythrocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.857 | 24,580 |
| 1989460 | Leukocytes [#/volume] in Bronchoalveolar lavage by Manual count | LOINC | TRUE | 10*9/L | 0.857 | 0 |
| 3018425 | Cells [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.857 | 0 |
| 44786797 | Granulocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.857 | 0 |
| 37169147 | Protein, total mass concentration in CSF | SNOMED | TRUE |  | 0.856 | 0 |
| 3040477 | Monocytes/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.856 | 0 |
| 3043031 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --4th tube | LOINC | TRUE | 10*6/L | 0.855 | 0 |
| 4263865 | Cell count of synovial fluid | SNOMED | TRUE |  | 0.855 | 0 |
| 3032916 | Mesothelial cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.853 | 1,700 |
| 46235775 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --1st tube | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 3032928 | Mesothelial cells [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.852 | 2,590 |
| 4014487 | Cell count, cerebrospinal fluid | SNOMED | TRUE |  | 0.852 | 57,690 |
| 40765174 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 3046467 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --2nd tube | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 3045788 | Cell count panel - Pleural fluid | LOINC | TRUE |  | 0.849 | 0 |
| 46234782 | Granulocytes [#] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 1 | 0.846 | 0 |
| 3000242 | Tau protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.845 | 0 |
| 3045768 | Protein and Glucose panel [Mass/volume] - Cerebral spinal fluid | LOINC | TRUE |  | 0.844 | 0 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.844 | 0 |
| 1988100 | Leukocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.844 | 0 |
| 3026842 | Granulocytes [Presence] in Cerebral spinal fluid by Wright stain | LOINC | TRUE |  | 0.843 | 0 |
| 3040562 | Leukocytes [#/volume] in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | 10*9/L | 0.843 | 0 |
| 3005184 | Globulin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.843 | 0 |
| 3028949 | Nucleated cells [#/volume] in Bronchial specimen by Manual count | LOINC | TRUE | 10*6/L | 0.842 | 6,880 |
| 4286658 | Cell count and differential, cerebrospinal fluid | SNOMED | TRUE |  | 0.841 | 135,040 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 0.840 | 824,550 |
| 1988274 | Cells Counted Total [#] in Bronchoalveolar lavage | LOINC | TRUE | 1 | 0.839 | 0 |
| 3037577 | Monocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.839 | 68,730 |
| 3034152 | Mononuclear cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.835 | 16,830 |
| 3044039 | Cell count panel - Body fluid | LOINC | TRUE |  | 0.833 | 35,050 |
| 46235444 | Granulocytes [#] in Synovial fluid by Manual count | LOINC | TRUE | 1 | 0.833 | 0 |
| 46235437 | Mononuclear cells [#] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 1 | 0.832 | 0 |
| 37174432 | Clue cells in high vaginal swab microscopy qualitative result | SNOMED | TRUE |  | 0.831 | 0 |
| 1259598 | Other cells/Leukocytes in Bronchoalveolar lavage by Manual count | LOINC | TRUE | % | 0.830 | 0 |
| 3015292 | Granulocytes [Presence] in Synovial fluid by Wright stain | LOINC | TRUE |  | 0.827 | 0 |
| 3036932 | Minor crossmatch [Interpretation] | LOINC | TRUE |  | 0.825 | 0 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.825 | 4,810 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.823 | 68,730 |
| 3017900 | Segmented neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.823 | 6,520 |
| 3044007 | Cell count panel - Peritoneal fluid | LOINC | TRUE |  | 0.821 | 10,420 |
| 3026397 | Monocytes+Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.820 | 40,970 |
| 3004206 | Cells Counted Total [#] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.820 | 215,500 |
| 42870590 | Cell count panel - Pericardial fluid | LOINC | TRUE |  | 0.817 | 0 |
| 1989461 | Erythrocytes [#/volume] in Bronchoalveolar lavage by Manual count | LOINC | TRUE | 10*12/L | 0.816 | 0 |
| 43055310 | Granulocytes/Leukocytes [Pure number fraction] in Synovial fluid by Manual count | LOINC | TRUE |  | 0.814 | 0 |
| 3036391 | Cells Counted Total [#] in Synovial fluid | LOINC | TRUE | 1 | 0.814 | 15,210 |
| 3035848 | Granulocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.813 | 53,320 |
| 1988099 | Erythrocytes [#/volume] in Bronchoalveolar lavage by Automated count | LOINC | TRUE | 10*12/L | 0.813 | 0 |
| 4269727 | Synovial fluid cell count - finding | SNOMED | TRUE |  | 0.809 | 0 |
| 1469835 | Neutrophils/cells in Bronchoalveolar lavage | LOINC | TRUE | % | 0.809 | 0 |
| 3042424 | Monocytoid cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.807 | 17,060 |
| 3009823 | Mononuclear cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.803 | 3,990 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.802 | 14,850 |
| 3028029 | Mesothelial cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.802 | 18,630 |
| 3024271 | Mesothelial cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.800 | 21,010 |
| 3020951 | Lymphocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.800 | 68,730 |
| 37399247 | CSF (cerebrospinal fluid) cell count | SNOMED | TRUE |  | 0.797 | 0 |
| 3039071 | Ependymal cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.796 | 0 |
| 42868535 | Granulocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*6/L | 0.796 | 1,270 |
| 3029037 | Other cells/Leukocytes [Identifier] in Synovial fluid | LOINC | TRUE |  | 0.791 | 0 |
| 4133662 | Peritoneal dialysis fluid cell count | SNOMED | TRUE |  | 0.788 | 0 |
| 3034891 | Synovial lining cells/cells in Synovial fluid | LOINC | TRUE | % | 0.788 | 28,280 |
| 3003488 | Major crossmatch [Interpretation] by Immediate spin | LOINC | TRUE |  | 0.787 | 18,646,360 |
| 3019580 | Neutrophils/Leukocytes in Cerebral spinal fluid by Microscopy | LOINC | TRUE | % | 0.784 | 0 |
| 3045918 | Clue cells [#/area] in Vaginal fluid by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.784 | 18,510 |
| 3031314 | Other cells/Leukocytes [Identifier] in Cerebral spinal fluid | LOINC | TRUE |  | 0.779 | 2,200 |
| 3003160 | Major crossmatch [Interpretation] --post immediate spin | LOINC | TRUE |  | 0.778 | 0 |
| 3042713 | Malignant cells/cells in Peritoneal fluid | LOINC | TRUE | % | 0.777 | 15,010 |
| 3032882 | Unidentified cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.771 | 0 |
| 3042923 | Malignant cells/cells in Pleural fluid | LOINC | TRUE | % | 0.769 | 10,320 |
| 46234826 | Other cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.768 | 88,370 |
| 3007666 | Histiocytes/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.767 | 2,800 |
| 3049997 | Major crossmatch [Interpretation] --after transfusion reaction | LOINC | TRUE |  | 0.766 | 0 |
| 3004437 | Lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.764 | 61,580 |
| 3042862 | CD235a cells/cells in Peritoneal fluid | LOINC | TRUE | % | 0.764 | 0 |
| 3001997 | Major crossmatch [Interpretation] by Prewarmed | LOINC | TRUE |  | 0.763 | 0 |
| 3016396 | Synovial cells [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.761 | 1,010 |
| 3036353 | Mesothelial cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.761 | 41,940 |
| 3003542 | Nonhematic cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.759 | 0 |
| 46234832 | Other cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.757 | 0 |
| 3011271 | Mesothelial cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.754 | 68,730 |
| 3029692 | CD61 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.753 | 0 |
| 3051807 | B cell crossmatch [Interpretation] | LOINC | TRUE |  | 0.753 | 49,260 |
| 3034689 | CD3 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.752 | 0 |
| 3006800 | Mesothelial cells [Presence] in Peritoneal fluid by Light microscopy | LOINC | TRUE |  | 0.751 | 0 |
| 3030283 | CD81 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.749 | 0 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.749 | 0 |
| 3043989 | Variant lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.748 | 21,010 |
| 3030843 | Unidentified cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.748 | 0 |
| 3038350 | Major crossmatch [Interpretation] by Electronic | LOINC | TRUE |  | 0.747 | 13,187,150 |
| 37398307 | Sample microscopy - clue cells | SNOMED | TRUE |  | 0.747 | 13,860 |
| 3029053 | CD9 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.747 | 0 |
| 3030186 | CD42 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.747 | 0 |
| 3011241 | Epithelial cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.742 | 3,590 |
| 3043694 | Mesothelial cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.739 | 11,650 |
| 3041209 | Appearance of Peritoneal dialysis fluid | LOINC | TRUE |  | 0.734 | 6,240 |
| 46234831 | Other cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.733 | 2,190 |
| 3023869 | Synovial lining cells [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.732 | 10,200 |
| 3006700 | Mesothelial cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.732 | 0 |
| 3032894 | Unidentified cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.727 | 0 |
| 3045971 | Malignant cells/cells in Synovial fluid | LOINC | TRUE | % | 0.722 | 0 |
| 3024435 | Mesothelial cells [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.721 | 4,590 |
| 40763641 | Cell count and Differential panel - Peritoneal dialysis fluid | LOINC | TRUE |  | 0.721 | 0 |
| 46235833 | Other cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.720 | 4,090 |
| 37021492 | Other cells/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.712 | 0 |
| 3030856 | Unidentified cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.709 | 0 |
| 3029735 | Chlamydia sp Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.699 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.693 | 15,520 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.693 | 14,770 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9224 | b-sopivuuskoenäyte |  |  | 833 | 453 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 9225 | b-sopivuusnäyte |  |  | 324 | 170 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 9226 | b-sopnäyt |  |  | 2063 | 804 | 100% | name | 100 |  |  | N[293] |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 9227 | b-verensopivuuskoe |  |  | 2230 | 1294 | 100% | name | 100 |  |  | N[301] |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 9228 | b-verensopivuuskoenäyte |  |  | 590 | 310 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 9229 | b-xkoe | form | form | 2985 | 2561 | 1% | name+unit | 100 |  |  |  |  | B -Veren sopivuuskoe |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 9230 | b-xkoe |  |  | 379116 | 150588 | 99% | name | 100 |  |  | N[81898] |  | B -Veren sopivuuskoe |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 9231 | clue-solut,vaginaeritteestä |  |  | 112 | 90 | 100% | name | 100 |  |  | A[41] | POS 34%, NEG 61% |  |  |  |  | Clue cells [Presence] in Vaginal fluid |
| 9232 | eosinofiilit,pleuraneste | % | % | 335 | 243 | 78% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 3, 6] |  |  |  |  |  |  |  | Eosinophils/100 leukocytes in Pleural fluid |
| 9233 | erik.näyte |  |  | 254 | 222 | 100% | name+values | 41.34 | [0.17, 0.27, 0.4, 0.55, 0.83, 1.4, 2.1, 5, 9] |  | H[41] |  |  |  |  |  |  |
| 9234 | erikoisnäyte |  |  | 147 | 128 | 100% | name | 57.82 |  |  |  |  |  |  |  |  |  |
| 9235 | erytrosyytit,selkäydinneste | e6/l | e6/l | 105 | 102 | 83% | name+unit+values | 0 | [0, 0, 0, 0, 1, 3, 10, 62, 330] |  | A[48] |  |  |  |  |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 9236 | fp-glukoosirasitus,0-näyte | mmol/l | mmol/l | 388 | 368 | 100% | name+unit+values | 0 | [4.6, 4.8, 5.1, 5.3, 5.5, 5.6, 5.9, 6.2, 6.5] |  |  |  |  |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 9237 | li-mononukleaarisetsolut |  |  | 369 | 323 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Mononuclear cells in Cerebral spinal fluid |
| 9238 | li-mononukleaarisetvalkosolut |  |  | 185 | 175 | 76% | name | 100 |  |  | N[42] |  |  |  | Cerebrospinal fluid |  | Mononuclear cells in Cerebral spinal fluid |
| 9239 | li-polymorfonukleaarisetvalkosolut |  |  | 185 | 175 | 76% | name | 100 |  |  | N[42] |  |  |  | Cerebrospinal fluid |  | Polymorphonuclear cells in Cerebral spinal fluid |
| 9240 | mononukleaariset |  |  | 5578 | 3796 | 100% | name+values | 3.64 | [9, 17, 30, 46, 65, 79, 88, 94, 97] |  |  |  |  |  |  |  | Mononuclear cells/100 leukocytes in Body fluid |
| 9241 | mononukleaarisetsolut,niveln | % | % | 242 | 174 | 58% | name+unit+values | 0 | [5, 9, 12, 19, 28, 40, 52, 73, 87] |  |  |  |  |  |  |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 9242 | mononukleaarisetsolut,niveln |  |  | 176 | 149 | 42% | name | 100 |  |  |  |  |  |  |  |  | Mononuclear cells in Synovial fluid |
| 9243 | mononukleaarisetsolut,nivelneste | % | % | 694 | 466 | 56% | name+unit+values | 0 | [6, 10, 14, 21, 28, 40, 56, 77, 89] |  |  |  |  |  |  |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 9244 | mononukleaarisetsolut,nivelneste |  |  | 536 | 398 | 44% | name | 100 |  |  |  |  |  |  |  |  | Mononuclear cells in Synovial fluid |
| 9245 | mononukleaarisetsolut,peritoneaalidialyysineste | % | % | 147 | 17 | 61% | name+unit | 0 |  |  |  |  |  |  |  |  | Mononuclear cells/100 leukocytes in Peritoneal dialysis fluid |
| 9246 | mononukleaarisetsolut,pleuraneste | % | % | 257 | 192 | 78% | name+unit+values | 0 | [13, 31, 42, 54, 68, 78, 86, 92, 96] |  |  |  |  |  |  |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 9247 | mononukleaarisetsolut,selkäy |  |  | 170 | 125 | 85% | name | 100 |  |  |  |  |  |  |  |  | Mononuclear cells in Cerebral spinal fluid |
| 9248 | mononukleaarisetsolut,selkäydinneste |  |  | 441 | 356 | 89% | name | 100 |  |  | N[9] |  |  |  |  |  | Mononuclear cells in Cerebral spinal fluid |
| 9249 | muutsolut,askitesneste |  |  | 174 | 79 | 69% | name | 100 |  |  |  |  |  |  |  |  | Other cells in Peritoneal fluid |
| 9250 | muutsolut,nivelneste |  |  | 1223 | 851 | 98% | name | 100 |  |  |  |  |  |  |  |  | Other cells in Synovial fluid |
| 9251 | muutsolut,peritoneaalidialyysineste |  |  | 215 | 29 | 100% | name | 100 |  |  |  |  |  |  |  |  | Other cells in Peritoneal dialysis fluid |
| 9252 | muutsolut,pleuraneste |  |  | 226 | 152 | 70% | name | 100 |  |  |  |  |  |  |  |  | Other cells in Pleural fluid |
| 9253 | muutsolut,selkäydinneste |  |  | 721 | 562 | 100% | name | 100 |  |  | N[12] |  |  |  |  |  | Other cells in Cerebral spinal fluid |
| 9254 | neutrofiilit,pleuraneste | % | % | 348 | 252 | 80% | name+unit+values | 0 | [2, 4, 6, 10, 15, 24, 36, 59, 82] |  |  |  |  |  |  |  | Neutrophils/100 leukocytes in Pleural fluid |
| 9255 | p-glukoosirasitus,0-näyte | mmol/l | mmol/l | 191 | 160 | 88% | name+unit+values | 0 | [4.7, 4.8, 4.9, 5.1, 5.3, 5.6, 5.9, 6.2, 6.8] |  | N[40] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 9256 | p-glukoosirasitus,120minnäyte | mmol/l | mmol/l | 610 | 556 | 95% | name+unit+values | 0 | [4.7, 5.2, 5.6, 6.1, 6.6, 7.2, 7.9, 8.7, 10.2] |  | N[40] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 9257 | p-glukoosirasitus,60minnäyte | mmol/l | mmol/l | 250 | 208 | 94% | name+unit+values | 0 | [5, 6, 6.5, 7, 7.5, 8, 8.6, 9.2, 10] |  |  |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose |
| 9258 | p-hepnäyt |  |  | 186 | 104 | 100% | name | 100 |  |  | N[31] |  |  |  | Plasma |  |  |
| 9259 | patonäyte |  |  | 1431 | 1003 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9260 | pf-mononukleaarisetsolut | % | % | 174 | 139 | 83% | name+unit+values | 0 | [28, 43, 55, 72, 82, 89, 93, 96, 98] |  |  |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 9261 | pf-mononukleaarisetvalkosolut | % | % | 263 | 214 | 94% | name+unit+values | 0 | [30, 47, 68, 83, 90, 93, 95, 97, 98] |  | N[53] |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 9262 | pf-polymorfonukleaarisetvalkosolut | % | % | 263 | 214 | 94% | name+unit+values | 0 | [2, 3, 5, 7, 10, 17, 33, 53, 70] |  | N[53] |  |  |  | Pleural fluid |  | Polymorphonuclear cells/100 leukocytes in Pleural fluid |
| 9263 | proteiini,selkäydinnesteestä | g/l | g/l | 126 | 113 | 100% | name+unit+values | 0 | [0.27, 0.33, 0.36, 0.4, 0.44, 0.48, 0.58, 0.73, 1.26] |  | A[57] |  |  |  |  |  | Protein [Mass/volume] in Cerebral spinal fluid |
| 9264 | pt-biopankkinäyte |  |  | 609 | 604 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 9265 | pt-gluk-r1:fp-gluk0-näyte | mmol/l | mmol/l | 174 | 164 | 100% | name+unit+values | 0 | [5.3, 5.7, 6, 6.1, 6.2, 6.4, 6.5, 6.8, 7.1] |  |  |  |  |  | Patient |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 9266 | pt-gluk-r1:p-gluk2hnäyte | mmol/l | mmol/l | 174 | 164 | 100% | name+unit+values | 0 | [5.1, 5.7, 6.2, 6.8, 7.6, 8.8, 9.7, 10.6, 11.9] |  |  |  |  |  | Patient |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 9267 | pt-gluk-r6:fp-gluk0-näyte | mmol/l | mmol/l | 195 | 145 | 100% | name+unit+values | 0 | [4.4, 4.5, 4.6, 4.7, 4.8, 4.9, 5, 5.1, 5.3] |  |  |  |  |  | Patient |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 9268 | pt-gluk-r6:p-gluk1hnäyte | mmol/l | mmol/l | 194 | 145 | 100% | name+unit+values | 0 | [5.2, 5.7, 6.2, 6.7, 7.3, 7.7, 8.1, 8.6, 9.5] |  |  |  |  |  | Patient |  | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose |
| 9269 | pt-gluk-r6:p-gluk2hnäyte | mmol/l | mmol/l | 194 | 145 | 100% | name+unit+values | 0 | [4.5, 4.9, 5.4, 5.7, 6.1, 6.5, 6.8, 7.3, 7.8] |  |  |  |  |  | Patient |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 9270 | pt-neunäyt |  |  | 114 | 64 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 9271 | sokerirasitus,2hnäyte | mmol/l | mmol/l | 104 | 65 | 100% | name+unit+values | 0 | [4.4, 5.1, 5.7, 5.9, 6.4, 6.9, 8.3, 9.1, 12.2] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 9272 | solut,askitesneste | e6/l | e6/l | 132 | 79 | 93% | name+unit+values | 0 | [113, 140, 184, 229, 337, 457, 786, 1463, 3864] |  |  |  |  |  |  |  | Nucleated cells [#/volume] in Peritoneal fluid |
| 9273 | solut,bronkoalveolaarineste | e6/l | e6/l | 236 | 225 | 98% | name+unit+values | 0 | [106, 149, 199, 249, 312, 410, 501, 637, 804] |  |  |  |  |  |  |  | Nucleated cells [#/volume] in Bronchoalveolar lavage |
| 9274 | solut,nivelneste | e6/l | e6/l | 891 | 596 | 82% | name+unit+values | 0 | [120, 251, 508, 1215, 3074, 5952, 10180, 19260, 40100] |  | A[566] |  |  |  |  |  | Nucleated cells [#/volume] in Synovial fluid |
| 9275 | solut,nivelneste |  |  | 199 | 167 | 18% | name | 100 |  |  |  |  |  |  |  |  | Cell count panel - Synovial fluid |
| 9276 | solut,nivelnesteestä |  |  | 173 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cell count panel - Synovial fluid |
| 9277 | solut,peritoneaalidialyysineste | e6/l | e6/l | 181 | 19 | 85% | name+unit | 0 |  |  |  |  |  |  |  |  | Nucleated cells [#/volume] in Peritoneal dialysis fluid |
| 9278 | solut,pleuraneste | e6/l | e6/l | 235 | 173 | 81% | name+unit+values | 0 | [162, 261, 408, 597, 870, 1171, 1683, 2433, 4080] |  |  |  |  |  |  |  | Nucleated cells [#/volume] in Pleural fluid |
| 9279 | solut,selkäydinneste |  |  | 461 | 397 | 100% | name | 100 |  |  | N[12] |  |  |  |  |  | Cell count panel - Cerebral spinal fluid |
| 9280 | sopivuuskoe,verestä |  |  | 7482 | 3351 | 100% | name | 100 |  |  |  |  |  |  |  |  | Crossmatch [Interpretation] in Blood |
| 9281 | sy-mononukleaarisetsolut | % | % | 460 | 366 | 81% | name+unit+values | 0 | [6, 10, 13, 21, 31, 48, 64, 82, 93] |  | N[27] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 9282 | sy-mononukleaarisetsolut |  |  | 106 | 101 | 19% | name | 100 |  |  |  |  |  |  | Synovial fluid |  | Mononuclear cells in Synovial fluid |
| 9283 | sy-mononukleaarisetvalkosolut | % | % | 565 | 386 | 83% | name+unit+values | 0 | [6, 12, 16, 24, 34, 51, 66, 78, 92] |  | N[113] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 9284 | sy-mononukleaarisetvalkosolut |  |  | 112 | 102 | 17% | name | 92.86 |  |  | N[14] |  |  |  | Synovial fluid |  | Mononuclear cells in Synovial fluid |
| 9285 | sy-polymorfonukleaarisetvalkosolut | % | % | 568 | 388 | 83% | name+unit+values | 0 | [8, 22, 34, 50, 66, 77, 84, 88, 94] |  | N[116] |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 9286 | sy-polymorfonukleaarisetvalkosolut |  |  | 113 | 103 | 17% | name | 92.92 |  |  | N[15] |  |  |  | Synovial fluid |  | Polymorphonuclear cells in Synovial fluid |
| 9287 | ts-kudospankkinäyte |  |  | 166 | 157 | 100% | name | 100 |  |  | N[33] |  |  |  | Tissue |  |  |
| 9288 | verensopivuuskoe,verestä |  |  | 577 | 392 | 100% | name | 100 |  |  |  |  |  |  |  |  | Crossmatch [Interpretation] in Blood |
| 9289 | verensopivuuskoenäyte |  |  | 167 | 54 | 100% | name | 100 |  |  | N[47] |  |  |  |  |  | Crossmatch [Interpretation] in Blood |
| 9290 | verinäyte |  |  | 493 | 107 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |

