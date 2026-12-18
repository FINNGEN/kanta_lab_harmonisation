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
Here is group 1043.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3023410 | Appearance of Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 117,320 |
| 3015421 | Appearance of Peritoneal fluid | LOINC | TRUE |  | 1.000 | 128,660 |
| 3041209 | Appearance of Peritoneal dialysis fluid | LOINC | TRUE |  | 1.000 | 6,240 |
| 3014891 | Appearance of Pleural fluid | LOINC | TRUE |  | 1.000 | 117,490 |
| 3024263 | Appearance of Synovial fluid | LOINC | TRUE |  | 1.000 | 114,780 |
| 3015024 | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | mmol/L | 1.000 | 14,270 |
| 3016701 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mmol/L | 1.000 | 13,640 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 1.000 | 30,130 |
| 3006511 | Appearance of Amniotic fluid | LOINC | TRUE |  | 1.000 | 0 |
| 40760944 | Appearance of Dialysis fluid | LOINC | TRUE |  | 1.000 | 0 |
| 3007876 | Appearance of Urine | LOINC | TRUE |  | 1.000 | 72,146,970 |
| 3019047 | Glucose [Moles/volume] in Serum or Plasma --2.5 hours post dose glucose | LOINC | TRUE | mmol/L | 0.971 | 0 |
| 3034101 | Glucose [Moles/volume] in Serum or Plasma --2.6 hours post dose glucose | LOINC | TRUE | mmol/L | 0.970 | 0 |
| 3036895 | Glucose [Moles/volume] in Serum or Plasma --1.5 hours post dose glucose | LOINC | TRUE | mmol/L | 0.969 | 0 |
| 3006520 | Glucose [Moles/volume] in Serum or Plasma --2.3 hours post dose glucose | LOINC | TRUE | mmol/L | 0.965 | 0 |
| 3007619 | Glucose [Moles/volume] in Serum or Plasma --1.6 hours post dose glucose | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 3003912 | Glucose [Moles/volume] in Serum or Plasma --1.3 hours post dose glucose | LOINC | TRUE | mmol/L | 0.962 | 0 |
| 3012413 | Glucose [Moles/volume] in Serum or Plasma --2 hours post meal | LOINC | TRUE | mmol/L | 0.955 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.955 | 0 |
| 3040659 | Glucose [Moles/volume] in Serum or Plasma --1 hour post meal | LOINC | TRUE | mmol/L | 0.951 | 0 |
| 3037432 | Glucose [Moles/volume] in Serum or Plasma --1 hour post 100 g glucose PO | LOINC | TRUE | mmol/L | 0.950 | 0 |
| 40757389 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose insulin IV | LOINC | TRUE | mmol/L | 0.948 | 0 |
| 3039422 | Glucose [Moles/volume] in Serum or Plasma --1 hour post 75 g glucose PO | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 3009154 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 100 g glucose PO | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 3026300 | Glucose [Mass/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mg/L | 0.947 | 435,380 |
| 3010300 | Glucose [Mass/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | mg/L | 0.947 | 2,348,200 |
| 3017538 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 75 g glucose PO | LOINC | TRUE | mmol/L | 0.946 | 17,160 |
| 3020869 | Glucose [Moles/volume] in Serum or Plasma --1 hour post 50 g glucose PO | LOINC | TRUE | mmol/L | 0.946 | 0 |
| 3002666 | Glucose [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | mg/L | 0.936 | 29,890 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.920 | 1,504,690 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.911 | 622,780 |
| 4056982 | Synovial fluid appearance | SNOMED | TRUE |  | 0.903 | 0 |
| 3042469 | Glucose [Moles/volume] in Serum or Plasma --pre-meal | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 4057151 | Amniotic fluid appearance | SNOMED | TRUE |  | 0.901 | 0 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 3048522 | Glucose [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 4065661 | Cerebrospinal fluid appearance | SNOMED | TRUE |  | 0.888 | 0 |
| 4056999 | Pleural fluid appearance | SNOMED | TRUE |  | 0.888 | 0 |
| 46236950 | Fasting glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.885 | 0 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.885 | 0 |
| 4143063 | Urine appearance | SNOMED | TRUE |  | 0.882 | 1,027,580 |
| 3039862 | Appearance of Spun Dialysis fluid | LOINC | TRUE |  | 0.873 | 0 |
| 3039637 | Appearance of Spun Peritoneal fluid | LOINC | TRUE |  | 0.870 | 0 |
| 3045291 | Glucose [Moles/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 3020979 | Major crossmatch.re-crossmatch [Interpretation] | LOINC | TRUE |  | 0.860 | 0 |
| 40762876 | Glucose [Moles/volume] in Serum or Plasma --3 PM specimen | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 3033870 | Appearance of Spun Cerebral spinal fluid | LOINC | TRUE |  | 0.856 | 91,940 |
| 3038529 | Appearance of Spun Synovial fluid | LOINC | TRUE |  | 0.854 | 0 |
| 46235778 | Appearance of Cerebral spinal fluid--2nd tube | LOINC | TRUE |  | 0.851 | 0 |
| 3040784 | Appearance of Spun Pleural fluid | LOINC | TRUE |  | 0.849 | 0 |
| 46235777 | Appearance of Cerebral spinal fluid--1st tube | LOINC | TRUE |  | 0.849 | 0 |
| 46235779 | Appearance of Cerebral spinal fluid--3rd tube | LOINC | TRUE |  | 0.846 | 0 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 0.840 | 824,550 |
| 21492966 | Color of Peritoneal dialysis fluid | LOINC | TRUE |  | 0.839 | 22,960 |
| 46235780 | Appearance of Cerebral spinal fluid--4th tube | LOINC | TRUE |  | 0.838 | 0 |
| 3007636 | Appearance of Pericardial fluid | LOINC | TRUE |  | 0.832 | 2,790 |
| 3041816 | Color of Dialysis fluid | LOINC | TRUE |  | 0.828 | 0 |
| 3001729 | Color of Synovial fluid | LOINC | TRUE |  | 0.826 | 149,080 |
| 3036932 | Minor crossmatch [Interpretation] | LOINC | TRUE |  | 0.825 | 0 |
| 3027162 | Color of Urine | LOINC | TRUE |  | 0.824 | 145,418,810 |
| 3010437 | Character of Cerebral spinal fluid | LOINC | TRUE |  | 0.817 | 6,990 |
| 3029810 | Clarity of Cerebral spinal fluid | LOINC | TRUE |  | 0.816 | 84,710 |
| 3038077 | Color of Cerebral spinal fluid | LOINC | TRUE |  | 0.812 | 162,900 |
| 4057617 | Ascitic fluid appearance | SNOMED | TRUE |  | 0.808 | 0 |
| 3021660 | Color of Peritoneal fluid | LOINC | TRUE |  | 0.800 | 170,480 |
| 3003488 | Major crossmatch [Interpretation] by Immediate spin | LOINC | TRUE |  | 0.787 | 18,646,360 |
| 3015213 | Urine output [Appearance] | LOINC | TRUE |  | 0.786 | 0 |
| 3049927 | Color of Amniotic fluid | LOINC | TRUE |  | 0.783 | 0 |
| 40480857 | Evaluation of peritoneal fluid | SNOMED | TRUE |  | 0.783 | 0 |
| 3000809 | Color of Pleural fluid | LOINC | TRUE |  | 0.780 | 120,830 |
| 3041112 | Appearance of Spun Pericardial fluid | LOINC | TRUE |  | 0.779 | 0 |
| 3003160 | Major crossmatch [Interpretation] --post immediate spin | LOINC | TRUE |  | 0.778 | 0 |
| 3012027 | Character of Synovial fluid | LOINC | TRUE |  | 0.776 | 0 |
| 3014429 | Appearance of Body fluid | LOINC | TRUE |  | 0.771 | 2,701,720 |
| 4237318 | Vision screening | SNOMED | TRUE |  | 0.770 | 11,219,410 |
| 4090652 | Peritoneal dialysis observable | SNOMED | TRUE |  | 0.766 | 0 |
| 3049997 | Major crossmatch [Interpretation] --after transfusion reaction | LOINC | TRUE |  | 0.766 | 0 |
| 3001997 | Major crossmatch [Interpretation] by Prewarmed | LOINC | TRUE |  | 0.763 | 0 |
| 4260778 | Dialysis fluid examination | SNOMED | TRUE |  | 0.762 | 0 |
| 3028632 | Character of Urine | LOINC | TRUE |  | 0.759 | 745,320 |
| 3051807 | B cell crossmatch [Interpretation] | LOINC | TRUE |  | 0.753 | 49,260 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.749 | 0 |
| 3038350 | Major crossmatch [Interpretation] by Electronic | LOINC | TRUE |  | 0.747 | 13,187,150 |
| 3008204 | Clarity of Urine | LOINC | TRUE |  | 0.742 | 13,394,490 |
| 4057464 | Synovial fluid examination | SNOMED | TRUE |  | 0.730 | 0 |
| 40771023 | Appearance of Vitreous fluid | LOINC | TRUE |  | 0.729 | 0 |
| 4057149 | Amniotic fluid examination | SNOMED | TRUE |  | 0.723 | 90,800 |
| 4133662 | Peritoneal dialysis fluid cell count | SNOMED | TRUE |  | 0.722 | 0 |
| 21492967 | Volume of Peritoneal dialysis fluid | LOINC | TRUE | mL | 0.716 | 2,800 |
| 40771453 | Erythrocytes [Presence] in Dialysis fluid | LOINC | TRUE |  | 0.714 | 0 |
| 3005439 | General appearance | LOINC | TRUE |  | 0.712 | 269,540 |
| 3029925 | Color of Urine by Auto | LOINC | TRUE |  | 0.706 | 3,711,250 |
| 4057154 | Amniotic fluid microscopy | SNOMED | TRUE |  | 0.703 | 0 |
| 37175377 | Urinalysis observable | SNOMED | TRUE |  | 0.702 | 0 |
| 4266626 | Appearance of stool | SNOMED | TRUE |  | 0.701 | 368,160 |
| 4271759 | Urine observable | SNOMED | TRUE |  | 0.698 | 0 |
| 4269440 | Dialysis observable | SNOMED | TRUE |  | 0.697 | 0 |
| 4152367 | Visual test interpretation | SNOMED | TRUE |  | 0.693 | 0 |
| 40759112 | Phoropter Right eye Comment near vision [Interpretation] | LOINC | TRUE |  | 0.665 | 0 |
| 3011522 | Phoropter Left eye Comment near vision [Interpretation] | LOINC | TRUE |  | 0.661 | 0 |
| 4167406 | Eye disorder screening | SNOMED | TRUE |  | 0.653 | 3,747,370 |
| 3024984 | Phoropter Left eye Comment far vision [Interpretation] | LOINC | TRUE |  | 0.649 | 0 |
| 3024155 | Phoropter Right eye Comment far vision [Interpretation] | LOINC | TRUE |  | 0.649 | 0 |
| 21494991 | Pupil assessment [Interpretation] | LOINC | TRUE |  | 0.648 | 0 |
| 1259934 | Views screening for diabetic retinopathy of Left eye | LOINC | TRUE |  | 0.644 | 0 |
| 1259699 | Views screening for diabetic retinopathy of Right eye | LOINC | TRUE |  | 0.637 | 0 |
| 3039544 | Appearance of Skin | LOINC | TRUE |  | 0.595 | 0 |
| 3046572 | Appearance of Specimen | LOINC | TRUE |  | 0.566 | 208,260 |
| 21494964 | Appearance of Abdomen | LOINC | TRUE |  | 0.524 | 0 |
| 3006545 | Appearance of Stone | LOINC | TRUE |  | 0.522 | 28,260 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1871 | am-unäkö |  |  | 233 | 153 | 100% | name | 100 |  |  | N[52] |  |  |  | Amniotic fluid |  | Appearance of Amniotic fluid |
| 1872 | as-unäkö-n |  |  | 194 | 97 | 100% | name | 100 |  |  |  |  |  |  | Ascitic fluid |  | Appearance of Peritoneal fluid |
| 1873 | b-sopivuusnäyte |  |  | 324 | 170 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 1874 | di-unäkö-o |  |  | 189 | 11 | 100% | name | 100 |  |  |  |  |  | Ulkonäkö (kval) | Dialysis fluid | Qualitative test (also semi-quantitative) | Appearance of Dialysis fluid |
| 1875 | erik.näyte |  |  | 254 | 222 | 100% | name+values | 41.34 | [0.17, 0.27, 0.4, 0.55, 0.83, 1.4, 2.1, 5, 9] |  | H[41] |  |  |  |  |  |  |
| 1876 | erikoisnäyte |  |  | 147 | 128 | 100% | name | 57.82 |  |  |  |  |  |  |  |  |  |
| 1877 | fp-glukoosirasitus,0-näyte | mmol/l | mmol/l | 388 | 368 | 100% | name+unit+values | 0 | [4.6, 4.8, 5.1, 5.3, 5.5, 5.6, 5.9, 6.2, 6.5] |  |  |  |  |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 1878 | li-unäkö |  |  | 106 | 98 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Appearance of Cerebral spinal fluid |
| 1879 | li-unäkö-s |  |  | 219 | 201 | 100% | name | 100 |  |  | N[6] |  |  |  | Cerebrospinal fluid | Stimulation, stimulated | Appearance of Cerebral spinal fluid |
| 1880 | näköseula |  |  | 207 | 183 | 100% | name+values | 3.86 | [1, 1, 1, 1, 1, 1, 1, 1, 1] |  |  |  |  |  |  |  | Vision screening [Interpretation] |
| 1881 | p-glukoosirasitus,0-näyte | mmol/l | mmol/l | 191 | 160 | 88% | name+unit+values | 0 | [4.7, 4.8, 4.9, 5.1, 5.3, 5.6, 5.9, 6.2, 6.8] |  | N[40] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 1882 | p-glukoosirasitus,60minnäyte | mmol/l | mmol/l | 250 | 208 | 94% | name+unit+values | 0 | [5, 6, 6.5, 7, 7.5, 8, 8.6, 9.2, 10] |  |  |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose |
| 1883 | pd-unäkö-o |  |  | 279 | 36 | 100% | name | 100 |  |  |  |  |  | Ulkonäkö (kval) | Peritoneal dialysis fluid | Qualitative test (also semi-quantitative) | Appearance of Peritoneal dialysis fluid |
| 1884 | pf-unäkö-n |  |  | 356 | 282 | 100% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Appearance of Pleural fluid |
| 1885 | pt-gluk-r1:fp-gluk0-näyte | mmol/l | mmol/l | 174 | 164 | 100% | name+unit+values | 0 | [5.3, 5.7, 6, 6.1, 6.2, 6.4, 6.5, 6.8, 7.1] |  |  |  |  |  | Patient |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 1886 | pt-gluk-r1:p-gluk2hnäyte | mmol/l | mmol/l | 174 | 164 | 100% | name+unit+values | 0 | [5.1, 5.7, 6.2, 6.8, 7.6, 8.8, 9.7, 10.6, 11.9] |  |  |  |  |  | Patient |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 1887 | pt-gluk-r6:fp-gluk0-näyte | mmol/l | mmol/l | 195 | 145 | 100% | name+unit+values | 0 | [4.4, 4.5, 4.6, 4.7, 4.8, 4.9, 5, 5.1, 5.3] |  |  |  |  |  | Patient |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 1888 | pt-gluk-r6:p-gluk1hnäyte | mmol/l | mmol/l | 194 | 145 | 100% | name+unit+values | 0 | [5.2, 5.7, 6.2, 6.7, 7.3, 7.7, 8.1, 8.6, 9.5] |  |  |  |  |  | Patient |  | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose |
| 1889 | pt-gluk-r6:p-gluk2hnäyte | mmol/l | mmol/l | 194 | 145 | 100% | name+unit+values | 0 | [4.5, 4.9, 5.4, 5.7, 6.1, 6.5, 6.8, 7.3, 7.8] |  |  |  |  |  | Patient |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 1890 | pt-näkös |  |  | 112 | 105 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Vision screening [Interpretation] |
| 1891 | pt-tutkimusnäyte2 |  |  | 110 | 70 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 1892 | pt-tutkimusnäyte3 |  |  | 341 | 38 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 1893 | sokerirasitus,2hnäyte | mmol/l | mmol/l | 104 | 65 | 100% | name+unit+values | 0 | [4.4, 5.1, 5.7, 5.9, 6.4, 6.9, 8.3, 9.1, 12.2] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 1894 | sy-ulkonäkö(kval) |  |  | 406 | 351 | 100% | name | 100 |  |  | N[6] |  |  |  | Synovial fluid |  | Appearance of Synovial fluid |
| 1895 | sy-unäkö-0 |  |  | 147 | 123 | 100% | name | 100 |  |  | N[24] |  |  |  | Synovial fluid |  | Appearance of Synovial fluid |
| 1896 | ts-kudospankkinäyte |  |  | 166 | 157 | 100% | name | 100 |  |  | N[33] |  |  |  | Tissue |  |  |
| 1897 | u-unäkö-o |  |  | 120 | 93 | 100% | name | 100 |  |  | N[23] |  | U -Ulkonäkö (kval) |  | Urine | Qualitative test (also semi-quantitative) | Appearance of Urine |
| 1898 | ulkonäkö |  |  | 107 | 76 | 100% | name | 100 |  |  |  |  |  |  |  |  | Appearance |
| 1899 | verensopivuuskoenäyte |  |  | 167 | 54 | 100% | name | 100 |  |  | N[47] |  |  |  |  |  | Crossmatch [Interpretation] in Blood |
| 1900 | verinäyte |  |  | 493 | 107 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |

