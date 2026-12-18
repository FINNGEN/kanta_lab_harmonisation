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
Here is group 1.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 98,080 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 3,902,940 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 14,910 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,504,690 |
| 3020044 | Glucose [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 1.000 | 7,120 |
| 3036257 | Glucose [Moles/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3023044 | Glucose [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3036782 | Glucose [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 1.000 | 30,130 |
| 3015024 | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | mmol/L | 1.000 | 14,270 |
| 3016701 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mmol/L | 1.000 | 13,640 |
| 3012413 | Glucose [Moles/volume] in Serum or Plasma --2 hours post meal | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 1.000 | 38,093,470 |
| 46236367 | Glucose [Moles/volume] in Serum, Plasma or Blood --2 hours post meal | LOINC | TRUE | mmol/L | 0.987 | 0 |
| 3019047 | Glucose [Moles/volume] in Serum or Plasma --2.5 hours post dose glucose | LOINC | TRUE | mmol/L | 0.971 | 0 |
| 3034101 | Glucose [Moles/volume] in Serum or Plasma --2.6 hours post dose glucose | LOINC | TRUE | mmol/L | 0.970 | 0 |
| 3036895 | Glucose [Moles/volume] in Serum or Plasma --1.5 hours post dose glucose | LOINC | TRUE | mmol/L | 0.969 | 0 |
| 3006520 | Glucose [Moles/volume] in Serum or Plasma --2.3 hours post dose glucose | LOINC | TRUE | mmol/L | 0.965 | 0 |
| 3007619 | Glucose [Moles/volume] in Serum or Plasma --1.6 hours post dose glucose | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 3003912 | Glucose [Moles/volume] in Serum or Plasma --1.3 hours post dose glucose | LOINC | TRUE | mmol/L | 0.962 | 0 |
| 3040659 | Glucose [Moles/volume] in Serum or Plasma --1 hour post meal | LOINC | TRUE | mmol/L | 0.960 | 0 |
| 3009154 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 100 g glucose PO | LOINC | TRUE | mmol/L | 0.955 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.955 | 0 |
| 3042995 | Glucose [Moles/volume] in Serum or Plasma --1.5 hours post meal | LOINC | TRUE | mmol/L | 0.953 | 3,350 |
| 3037432 | Glucose [Moles/volume] in Serum or Plasma --1 hour post 100 g glucose PO | LOINC | TRUE | mmol/L | 0.950 | 0 |
| 40757389 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose insulin IV | LOINC | TRUE | mmol/L | 0.948 | 0 |
| 3017538 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 75 g glucose PO | LOINC | TRUE | mmol/L | 0.948 | 17,160 |
| 3021737 | Glucose [Mass/volume] in Serum or Plasma --2 hours post meal | LOINC | TRUE | mg/L | 0.948 | 527,660 |
| 3039422 | Glucose [Moles/volume] in Serum or Plasma --1 hour post 75 g glucose PO | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 3026300 | Glucose [Mass/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mg/L | 0.947 | 435,380 |
| 3010300 | Glucose [Mass/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | mg/L | 0.947 | 2,348,200 |
| 3041930 | Glucose [Moles/volume] in Serum or Plasma --post meal | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 3015544 | Glucose [Mass/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mg/L | 0.946 | 6,490 |
| 3020869 | Glucose [Moles/volume] in Serum or Plasma --1 hour post 50 g glucose PO | LOINC | TRUE | mmol/L | 0.946 | 0 |
| 3001501 | Glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.937 | 15,729,290 |
| 3002240 | Glucose [Mass/volume] in Peritoneal fluid | LOINC | TRUE | mg/L | 0.936 | 20,990 |
| 3002666 | Glucose [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | mg/L | 0.936 | 29,890 |
| 43054914 | Glucose tolerance 2 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.934 | 0 |
| 40758510 | Glucose [Moles/volume] in Serum or Plasma --2.5 hours post 75 g glucose PO | LOINC | TRUE | mmol/L | 0.933 | 0 |
| 3003403 | Glucose [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 0.933 | 39,120 |
| 3030737 | Glucose tolerance 5 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.928 | 0 |
| 3022548 | Glucose [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.927 | 172,140 |
| 21492444 | Glucose [Moles/volume] in Peritoneal dialysis fluid --overnight dwell | LOINC | TRUE | mmol/L | 0.925 | 0 |
| 3030997 | Glucose tolerance 3 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.923 | 0 |
| 37175290 | Glucose molar concentration in peritoneal dialysis fluid | SNOMED | TRUE |  | 0.922 | 0 |
| 3029335 | Glucose tolerance 4 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.918 | 0 |
| 3016083 | Glucose [Mass/volume] in 24 hour Peritoneal dialysis fluid | LOINC | TRUE | mg/L | 0.914 | 0 |
| 3031266 | Glucose [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.913 | 794,670 |
| 3033408 | Glucose [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.912 | 348,250 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.911 | 622,780 |
| 3029596 | Glucose tolerance 6 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.908 | 0 |
| 21491018 | Glucose [Moles/volume] in Peritoneal dialysis fluid --4 hour dwell specimen | LOINC | TRUE | mmol/L | 0.908 | 0 |
| 3004501 | Glucose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 740,310,710 |
| 21491017 | Glucose [Moles/volume] in Peritoneal dialysis fluid --2 hour dwell specimen | LOINC | TRUE | mmol/L | 0.905 | 0 |
| 3004077 | Glucose [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.904 | 14,238,870 |
| 3020722 | Glucose [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.904 | 8,830 |
| 648103 | Glucose [Measurement] in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.904 | 0 |
| 1002388 | Glucose tolerance and insulin sensitivity 2 hour panel - Serum or Plasma | LOINC | TRUE |  | 0.902 | 0 |
| 3042469 | Glucose [Moles/volume] in Serum or Plasma --pre-meal | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.898 | 0 |
| 3007308 | Glucose [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.895 | 0 |
| 1761753 | Glucose [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.893 | 0 |
| 21492888 | Glucose tolerance 2 hours gestational panel - Serum or Plasma | LOINC | TRUE |  | 0.890 | 0 |
| 46235205 | Glucose [Moles/volume] in Cerebral spinal fluid --3rd tube | LOINC | TRUE | mmol/L | 0.890 | 0 |
| 3048522 | Glucose [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 3030753 | Glucose tolerance 3 hours gestational panel - Serum or Plasma | LOINC | TRUE |  | 0.886 | 7,100 |
| 46236950 | Fasting glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.885 | 0 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.885 | 0 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.882 | 19,218,720 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 22,960 |
| 46235204 | Glucose [Moles/volume] in Cerebral spinal fluid --2nd tube | LOINC | TRUE | mmol/L | 0.879 | 0 |
| 46235203 | Glucose [Moles/volume] in Cerebral spinal fluid --1st tube | LOINC | TRUE | mmol/L | 0.878 | 0 |
| 40762876 | Glucose [Moles/volume] in Serum or Plasma --3 PM specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3025791 | Fasting glucose [Presence] in Urine | LOINC | TRUE |  | 0.876 | 3,060 |
| 3045291 | Glucose [Moles/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3030783 | Glucose tolerance gestational panel - Urine and Serum or Plasma | LOINC | TRUE |  | 0.872 | 0 |
| 46235206 | Glucose [Moles/volume] in Cerebral spinal fluid --4th tube | LOINC | TRUE | mmol/L | 0.871 | 0 |
| 3000483 | Glucose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.871 | 61,133,820 |
| 46235168 | Fasting glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 3966401 | Fasting glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 3042173 | Glucose [Moles/volume] in Pericardial fluid | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 43055143 | Glucose [Moles/volume] in Blood by Automated test strip | LOINC | TRUE | mmol/L | 0.866 | 14,810 |
| 37020480 | Glucose post glucagon stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.865 | 0 |
| 3017703 | Fasting glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.863 | 0 |
| 37151665 | Glucose molar concentration in CSF | SNOMED | TRUE |  | 0.853 | 0 |
| 648264 | Glucose [Measurement] in Arterial blood | LOINC | FALSE |  | 0.852 | 0 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.852 | 3,683,640 |
| 648698 | Glucose [Measurement] in Venous blood | LOINC | FALSE |  | 0.850 | 0 |
| 645854 | Glucose [Measurement] in Urine | LOINC | FALSE |  | 0.846 | 0 |
| 3049817 | Glucose [Mass/volume] in Peritoneal fluid --24 hours post peritoneal dialysis | LOINC | TRUE | mg/L | 0.842 | 0 |
| 3004617 | Glucose [Mass/volume] in Peritoneal fluid --2 hours post peritoneal dialysis | LOINC | TRUE | mg/L | 0.841 | 0 |
| 3028016 | Galactose [Presence] in Urine | LOINC | TRUE |  | 0.841 | 0 |
| 3006893 | Glucose [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.841 | 29,300 |
| 3034962 | Glucose [Mass/volume] in Capillary blood by Glucometer | LOINC | TRUE | mg/L | 0.839 | 105,889,160 |
| 1092005 | Glucose [Mass/volume] in Venous blood by Glucometer | LOINC | TRUE | mg/L | 0.838 | 0 |
| 647347 | Glucose [Measurement] in Capillary blood | LOINC | FALSE |  | 0.835 | 0 |
| 3039379 | Sucrose [Presence] in Urine | LOINC | TRUE |  | 0.834 | 0 |
| 1091312 | Glucose [Mass/volume] in Arterial blood by Glucometer | LOINC | TRUE | mg/L | 0.833 | 0 |
| 3020399 | Glucose [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.830 | 12,905,940 |
| 3020618 | Glucose [Moles/volume] in Synovial fluid | LOINC | TRUE | mmol/L | 0.817 | 0 |
| 3040980 | Glucose [Presence] in Stool | LOINC | TRUE |  | 0.816 | 0 |
| 1091284 | Glucose [Moles/volume] in Interstitial fluid | LOINC | TRUE | mmol/L | 0.815 | 0 |
| 3023929 | Glycine [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.815 | 0 |
| 40762874 | Glucose [Moles/volume] in Capillary blood by Glucometer --7 AM specimen | LOINC | TRUE | mmol/L | 0.812 | 0 |
| 40757417 | Glycolate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.810 | 0 |
| 3030618 | Glucose [Mass/volume] in Pericardial fluid | LOINC | TRUE | mg/L | 0.785 | 2,720 |
| 43055485 | Glucose in serum - glucose in pleural fluid [Molar concentration difference] | LOINC | TRUE | mmol/L | 0.783 | 0 |
| 3042010 | Triglyceride [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 0.783 | 0 |
| 36304575 | Protein and creatinine panel - Urine | LOINC | TRUE |  | 0.755 | 280,910 |
| 40757377 | Protein and Glucose panel [Mass/volume] - Body fluid | LOINC | TRUE |  | 0.746 | 0 |
| 3044927 | Protein electrophoresis panel - Urine | LOINC | TRUE |  | 0.739 | 10,820 |
| 40481341 | Measurement of protein and glucose in urine specimen using reagent test strip | SNOMED | TRUE |  | 0.739 | 0 |
| 40758523 | Protein and Glucose panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.728 | 15,900 |
| 3029645 | Glucose screen gestational panel - Urine and Serum or Plasma | LOINC | TRUE |  | 0.716 | 4,240 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ab-gluk | mmol/l | mmol/l | 3961 | 2037 | 93% | name+unit+values | 0 | [5.3, 5.8, 6.3, 6.8, 7.4, 8, 8.8, 10.1, 13] | AF[4,6] AM[4,6] | A[2409] |  |  | Glukoosi; -Glukoosi | Arterial blood |  | Glucose [Moles/volume] in Arterial blood |
| 2 | ab-glukoosi | mmol/l | mmol/l | 645 | 399 | 97% | name+unit+values | 0 | [5.1, 5.6, 6, 6.4, 7, 7.5, 8.4, 9.9, 13] |  | L[12];H[107] |  |  |  | Arterial blood |  | Glucose [Moles/volume] in Arterial blood |
| 3 | as-gluk | mmol/l | mmol/l | 749 | 603 | 90% | name+unit+values | 0 | [4.7, 5.5, 5.9, 6.2, 6.6, 7, 7.6, 8.7, 11.5] |  | N[280] |  | As-Glukoosi |  | Ascitic fluid |  | Glucose [Moles/volume] in Peritoneal fluid |
| 4 | b-gluk | mmol/l | mmol/l | 663 | 352 | 44% | name+unit+values | 0 | [4.9, 5.4, 5.7, 6, 6.5, 7.1, 8, 9.4, 11.8] | AF[4,6] AM[4,6] | N[107];A[301];H[9] |  | B -Glukoosi |  | Blood |  | Glucose [Moles/volume] in Blood |
| 5 | b-gluk |  |  | 841 | 687 | 56% | name+values | 5.23 | [5.1, 5.5, 5.8, 6.2, 6.7, 7.4, 8.4, 10.1, 13.4] |  | N[48] |  | B -Glukoosi |  | Blood |  | Glucose [Moles/volume] in Blood |
| 6 | b-gluk-vt | mmol/l | mmol/l | 26387 | 3812 | 99% | name+unit+values | 0 | [5.3, 5.8, 6.4, 6.9, 7.4, 8, 8.8, 9.8, 11.9] | AF[4,6] AM[4,6] MF[4,6] MM[4,6] | N[6008];L[200];H[20122] |  |  |  | Blood |  | Glucose [Moles/volume] in Blood by Glucometer |
| 7 | cb-gluk | mmol/l | mmol/l | 4603 | 2817 | 91% | name+unit+values | 0.02 | [4.8, 5.2, 5.6, 5.9, 6.4, 7, 7.8, 9.2, 12.7] | AF[4,6] AM[4,6] MF[4,6] MM[4,6] | N[245];A[1417];L[15];H[657];HH[116] |  | cB-Glukoosi |  | Capillary blood |  | Glucose [Moles/volume] in Capillary blood |
| 8 | fp-gluk | mmol/l | mmol/l | 2036668 | 409949 | 98% | name+unit+values | 0.01 | [5, 5.3, 5.5, 5.7, 5.9, 6.1, 6.4, 6.9, 7.9] | AF[4,6] AM[4,6] MF[4,6] MM[3.8,7] | N[341826];A[549669];AA[6];L[1476];LL[8];H[327859];HH[379] |  | fP-Glukoosi |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 9 | fp-gluk | nmol/l | nmol/l | 551 | 347 | 0% | name+unit+values | 0 | [5.1, 5.4, 5.6, 5.8, 6.1, 6.4, 6.8, 7.6, 9] | AM[4,6] | N[6];A[279] |  | fP-Glukoosi |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 10 | fp-gluk |  |  | 40040 | 30854 | 2% | name | 100 |  | AF[4.2,6] AM[4.2,6] MF[4.2,6] MM[4.2,6] | N[1299];A[1097];L[367];H[117] |  | fP-Glukoosi |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 11 | fp-gluk,t |  |  | 773 | 566 | 100% | name+values | 2.98 | [5.6, 6, 6.3, 6.7, 7.1, 7.5, 7.9, 8.8, 10.4] | AF[,6.1] AM[,6.1] |  |  |  |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 12 | fp-gluk,tk |  |  | 1207 | 1054 | 100% | name+values | 0 | [4.8, 5, 5.3, 5.5, 5.9, 6.4, 7.1, 7.9, 9.3] | AF[,6.1] AM[,6.1] | N[657];H[540] |  |  |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 13 | fp-gluk-sn | mmol/l | mmol/l | 1398 | 180 | 98% | name+unit+values | 0 | [5, 5.7, 6.2, 6.7, 7.2, 7.7, 8.3, 9.1, 10.8] |  |  |  |  |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 14 | fp-gluk0 | mmol/l | mmol/l | 1777 | 1283 | 91% | name+unit+values | 0 | [4.6, 4.7, 4.9, 5, 5.2, 5.4, 5.7, 6, 6.5] | AF[4,6] AM[4,6] | N[14];A[174] |  |  |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 15 | fp-glukoosi | mmol/l | mmol/l | 36443 | 21595 | 99% | name+unit+values | 0 | [5.1, 5.4, 5.6, 5.8, 6, 6.2, 6.6, 7.2, 8.3] | AF[4,6] AM[4,6] | N[2352];A[16949];H[454] |  |  |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 16 | fp-glukos | mmol/l | mmol/l | 977 | 374 | 100% | name+unit+values | 0 | [4.8, 5.1, 5.4, 5.6, 5.9, 6.1, 6.4, 7, 8] | AM[4,6] | N[555];A[422] |  |  |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 17 | fp-glukr0h | mmol/l | mmol/l | 961 | 889 | 97% | name+unit+values | 0 | [5.4, 5.7, 5.9, 6, 6.2, 6.3, 6.5, 6.8, 7.2] |  | N[13];A[7];H[35] |  |  |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 18 | fs-gluk | mmol/l | mmol/l | 18673 | 11336 | 98% | name+unit+values | 0 | [4.8, 5, 5.1, 5.3, 5.5, 5.6, 5.8, 6.1, 6.7] | AF[4,6] AM[4,6] MF[4.2,6] | N[6603];A[1637];L[44];H[2521] |  | fS-Glukoosi |  | Fasting serum |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 19 | fs-glukoosi | mmol/l | mmol/l | 854 | 735 | 99% | name+unit+values | 0 | [4.9, 5.1, 5.2, 5.4, 5.5, 5.6, 5.8, 6, 6.5] | AF[4,6] AM[4,6] | N[698];A[156] |  |  |  | Fasting serum |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 20 | glukbel-vp | mmol/l | mmol/l | 664 | 216 | 76% | name+unit+values | 0 | [4.8, 5.3, 5.8, 6.1, 6.4, 6.9, 7.3, 8.2, 10.2] | AF[0,8.6] AM[0,7.7] | N[649];A[15] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 21 | glukoosi | mmol/l | mmol/l | 724 | 607 | 73% | name+unit+values | 0 | [5, 5.2, 5.4, 5.6, 5.7, 5.9, 6.1, 6.5, 7.1] | AF[4,6.1] AM[4,6.1] | N[537];A[187] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma |
| 22 | glukr0-n | mmol/l | mmol/l | 618 | 413 | 100% | name+unit+values | 0 | [4.7, 4.9, 5.1, 5.3, 5.6, 5.8, 6, 6.3, 6.7] |  | A[184] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 23 | glukr2h | mmol/l | mmol/l | 780 | 506 | 100% | name+unit+values | 0 | [4.8, 5.3, 5.8, 6.2, 6.6, 7, 7.5, 8.2, 9.8] |  | A[205] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 24 | glukrvalm |  |  | 2879 | 2044 | 100% | name | 100 |  |  | N[110] |  |  |  |  |  | Glucose tolerance panel - Serum or Plasma |
| 25 | li-gluk | mmol/l | mmol/l | 14177 | 10834 | 94% | name+unit+values | 0.08 | [2.9, 3.1, 3.3, 3.4, 3.5, 3.7, 3.8, 4.1, 4.8] | AF[2.3,4.3] AM[2.3,4.3] MF[2.3,4.3] MM[2.3,4.3] | N[2908];A[2390];L[115];H[527] |  | Li-Glukoosi |  | Cerebrospinal fluid |  | Glucose [Moles/volume] in Cerebral spinal fluid |
| 26 | li-gluk |  |  | 892 | 777 | 6% | name+values | 42.94 | [3, 3.1, 3.2, 3.4, 3.5, 3.7, 4, 4.1, 4.9] | AF[2.2,4.2] AM[2.2,4.2] MF[2.3,4.3] MM[2.3,4.3] | A[189];L[8];H[11] | BELOW 3% | Li-Glukoosi |  | Cerebrospinal fluid |  | Glucose [Moles/volume] in Cerebral spinal fluid |
| 27 | p-glu/0 | mmol/l | mmol/l | 1832 | 1314 | 99% | name+unit+values | 0 | [4.4, 4.6, 4.9, 5.1, 5.3, 5.6, 5.9, 6.2, 6.7] | AF[,5.3] AM[,6.1] | N[337];A[440] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 28 | p-glu/1h | mmol/l | mmol/l | 684 | 451 | 98% | name+unit+values | 0 | [5.2, 5.9, 6.4, 7, 7.4, 7.8, 8.3, 8.8, 9.7] | AF[,10] | N[184];A[57] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose |
| 29 | p-glu/2h | mmol/l | mmol/l | 1814 | 1307 | 98% | name+unit+values | 0 | [4.5, 5.1, 5.5, 5.9, 6.39, 6.9, 7.7, 8.86, 11] | AF[,8.6] AM[,7.8] | N[328];A[456] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 30 | p-gluc | mmol/l | mmol/l | 904 | 448 | 38% | name+unit+values | 0 | [5.7, 6.1, 6.5, 6.9, 7.2, 7.6, 8.2, 8.9, 10.5] | AF[4,6] AM[4,6] | N[162];A[742] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 31 | p-gluc |  |  | 1464 | 464 | 62% | name | 100 |  | AF[4,6] AM[4,6] | N[142];A[1322] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 32 | p-gluk | mmol/l | mmol/l | 1278664 | 254265 | 98% | name+unit+values | 0.04 | [5.1, 5.5, 5.8, 6.2, 6.6, 7.1, 7.8, 8.8, 10.8] | AF[4,6] AM[4,6] MF[3.8,7] MM[3.8,7] | N[148826];A[291915];L[3060];LL[48];H[320603];HH[2476] |  | P -Glukoosi |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 33 | p-gluk |  |  | 27331 | 11906 | 2% | name | 100 |  | AF[4.2,6] AM[4.2,6] MF[4.2,6] MM[4.2,6] | N[4339];A[10470];L[52];H[744];HH[40] | ABOVE <1% | P -Glukoosi |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 34 | p-gluk,tk |  | mmol/l | 7423 | 2698 | 100% | name+unit+values | 1.75 | [5.6, 6.2, 6.7, 7.3, 8.1, 9, 10.2, 11.8, 14.5] | AF[,6.1] AM[,6.1] | N[630];H[2768] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 35 | p-gluk-0h | mmol/l | mmol/l | 761 | 548 | 99% | name+unit+values | 0 | [4.5, 4.7, 5, 5.2, 5.4, 5.8, 6.1, 6.3, 6.7] |  | A[138] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 36 | p-gluk-2h | mmol/l | mmol/l | 888 | 652 | 77% | name+unit+values | 0 | [4.8, 5.3, 5.8, 6.2, 6.5, 7.1, 7.7, 8.5, 10] | AF[,7.8] AM[,7.8] | N[16];A[200];H[6] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 37 | p-gluk-a2 | mmol/l | mmol/l | 1644 | 1311 | 85% | name+unit+values | 0.06 | [6.1, 7.4, 8.8, 10.1, 11.3, 12.7, 14.3, 16.7, 19.4] |  | N[711] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post meal |
| 38 | p-gluk-o | mmol/l | mmol/l | 1307 | 486 | 88% | name+unit+values | 0.08 | [3.8, 4.3, 4.5, 4.7, 4.9, 5.2, 5.4, 5.9, 6.6] |  | N[188];H[8] |  |  | Glukoosi (kval) | Plasma | Qualitative test (also semi-quantitative) | Glucose [Moles/volume] in Serum or Plasma |
| 39 | p-gluk-po | mmol/l | mmol/l | 820 | 282 | 75% | name+unit+values | 0 | [5.7, 6.4, 7.2, 7.8, 8.6, 9.4, 10.2, 11.5, 13.5] |  |  |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 40 | p-gluk-sn | mmol/l | mmol/l | 1252 | 343 | 32% | name+unit+values | 0 | [5.6, 6.2, 6.9, 7.6, 8.7, 10.1, 11.5, 13.6, 16.4] |  | N[1252] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 41 | p-gluk-sn |  |  | 2688 | 413 | 68% | name | 100 |  |  | N[2688] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 42 | p-gluk-vt | 1 | 1 | 3378 | 1431 | 62% | name+unit+values | 0 | [5, 5.7, 6.3, 7.2, 8.2, 9.4, 11, 12.8, 15.9] | AF[4.2,6.3] AM[4.2,6] | N[247];A[792];H[30] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma by Glucometer |
| 43 | p-gluk-vt | mmol/l | mmol/l | 2049 | 1377 | 38% | name+unit+values | 0.05 | [4.5, 4.7, 4.9, 5.1, 5.4, 5.8, 6.5, 7.6, 9.7] | AF[3.7,6.2] | N[154];A[633] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma by Glucometer |
| 44 | p-gluk. | mmol/l | mmol/l | 752 | 269 | 92% | name+unit+values | 0 | [4.6, 4.9, 5.2, 5.6, 5.9, 6.4, 6.8, 7.4, 8.6] |  |  |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 45 | p-gluk120 | mmol/l | mmol/l | 1796 | 1221 | 96% | name+unit+values | 0 | [4.8, 5.3, 5.7, 6.1, 6.5, 7, 7.6, 8.4, 10] |  | N[30] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 46 | p-gluk60 | mmol/l | mmol/l | 1023 | 649 | 96% | name+unit+values | 0.2 | [5.6, 6.2, 6.7, 7.2, 7.6, 8.1, 8.7, 9.3, 10.2] |  |  |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose |
| 47 | p-gluk: | mmol/l | mmol/l | 627 | 281 | 100% | name+unit+values | 0 | [5.4, 6, 6.3, 6.7, 7.1, 7.7, 8.5, 9.6, 11.8] |  | A[118] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 48 | p-glukoosi | mmol/l | mmol/l | 15416 | 8713 | 98% | name+unit+values | 0.01 | [5.1, 5.5, 5.8, 6.1, 6.5, 7, 7.6, 8.7, 10.9] | AF[4,6] AM[4,6] | N[762];A[5981];L[15];H[960];HH[9] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 49 | p-glukpoc | mmol/l | mmol/l | 2518 | 878 | 100% | name+unit+values | 0 | [5.9, 6.6, 7.1, 7.8, 8.3, 9.1, 9.9, 11.2, 13.1] |  |  |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma by Glucometer |
| 50 | p-glukr0h | mmol/l | mmol/l | 535 | 344 | 100% | name+unit+values | 0 | [4.5, 4.7, 4.9, 5, 5.1, 5.3, 5.4, 5.7, 6.2] |  |  |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 51 | p-glukr2h | mmol/l | mmol/l | 1610 | 1289 | 96% | name+unit+values | 0 | [4.6, 5.2, 5.7, 6.1, 6.6, 7.2, 7.9, 9, 10.5] |  | N[8];H[7] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 52 | pd-gluk | mmol/l | mmol/l | 729 | 136 | 94% | name+unit+values | 0 | [9.4, 21.2, 28.7, 34.7, 38.1, 41.9, 46.7, 54.8, 74.5] |  | N[98] |  | Pd-Glukoosi |  | Peritoneal dialysis fluid |  | Glucose [Moles/volume] in Peritoneal dialysis fluid |
| 53 | pf-gluk | mmol/l | mmol/l | 5455 | 4161 | 91% | name+unit+values | 0.13 | [3.5, 4.8, 5.3, 5.7, 6.1, 6.5, 7, 7.8, 9.4] | AF[4,6.1] AM[4,6.1] | N[1402];A[463];L[7];H[58] |  | Pf-Glukoosi |  | Pleural fluid |  | Glucose [Moles/volume] in Pleural fluid |
| 54 | pf-gluk |  |  | 543 | 490 | 9% | name+values | 82.69 | [3.1, 5, 5.5, 6.1, 6.5, 6.9, 7.5, 8.1, 9.5] |  | N[47];A[13] | BELOW 28% | Pf-Glukoosi |  | Pleural fluid |  | Glucose [Moles/volume] in Pleural fluid |
| 55 | pt-gluk-0h | mmol/l | mmol/l | 955 | 621 | 87% | name+unit+values | 0 | [4.4, 4.6, 4.8, 4.9, 5, 5.2, 5.5, 5.8, 6.5] |  | A[13] |  |  |  | Patient |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 56 | pt-gluk-1h | mmol/l | mmol/l | 773 | 513 | 99% | name+unit+values | 0 | [5.2, 5.9, 6.4, 6.9, 7.4, 8, 8.6, 9.3, 10.4] |  |  |  |  |  | Patient |  | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose |
| 57 | pt-gluk-2h | mmol/l | mmol/l | 1500 | 1089 | 91% | name+unit+values | 0 | [4.5, 5, 5.4, 5.8, 6.3, 6.7, 7.4, 8.2, 9.8] |  | A[18] |  |  |  | Patient |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 58 | pt-gluk-sd |  |  | 824 | 527 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Glucose tolerance panel - Serum or Plasma |
| 59 | pt-glukr1p |  |  | 902 | 831 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Glucose tolerance panel - Serum or Plasma |
| 60 | pt-glukr1v |  |  | 1247 | 990 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Glucose tolerance panel - Serum or Plasma |
| 61 | pt-glukr2h |  |  | 5359 | 3639 | 100% | name | 100 |  |  | N[12] |  |  |  | Patient |  | Glucose tolerance panel - Serum or Plasma |
| 62 | u-gluk |  |  | 8196 | 4230 | 99% | name+values | 92.98 | [0, 0, 0, 0, 0, 1, 2, 3, 4] |  | N[140] | POS 5%, NEG 71%, BELOW <1% | U -Glukoosi |  | Urine |  | Glucose [Presence] in Urine |
| 63 | u-gluk-0 |  |  | 9319 | 2064 | 100% | name+values | 46.82 | [0, 0, 0, 0, 0, 0, 0, 0, 3] |  | N[8271];A[111] | POS 9%, NEG 27% |  |  | Urine |  | Glucose [Presence] in Urine |
| 64 | u-gluk-hy |  |  | 2667 | 1395 | 100% | name | 100 |  |  | A[286] | NEG 89% |  |  | Urine |  | Glucose [Presence] in Urine |
| 65 | u-gluk-o. |  |  | 25748 | 11469 | 100% | name | 99.96 |  |  | N[6967] | POS 9%, NEG 90% |  |  | Urine |  | Glucose [Presence] in Urine |
| 66 | u-gluk-ov |  |  | 816 | 549 | 100% | name | 100 |  |  |  | POS 6%, NEG 94% |  |  | Urine |  | Glucose [Presence] in Urine |
| 67 | u-gluprot |  |  | 2096 | 1917 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Glucose and Protein panel - Urine |
| 68 | vb-gluk | mmol/l | mmol/l | 16908 | 5741 | 96% | name+unit+values | 0 | [5.1, 5.5, 5.8, 6.3, 6.7, 7.3, 8.2, 9.6, 12] | AF[4,6] AM[4,6] MF[4,6] MM[4,6] | A[11078] |  |  | Glukoosi; -Glukoosi | Venous blood |  | Glucose [Moles/volume] in Venous blood |
| 69 | vb-gluk |  |  | 634 | 543 | 4% | name+values | 81.39 | [5.3, 5.6, 5.9, 6.1, 6.7, 7.2, 7.8, 9, 11.8] | AF[4,6] AM[4,6] | A[66] |  |  | Glukoosi; -Glukoosi | Venous blood |  | Glucose [Moles/volume] in Venous blood |

