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
Here is group 54.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3016330 | Potassium [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 168,220 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 17,390 |
| 607590 | Body height | SNOMED | TRUE |  | 1.000 | 7,489,310 |
| 3010838 | Calcium [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 18,770 |
| 3018133 | Calcium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 17,260 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 6,801,420 |
| 3024666 | Lithium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,203,420 |
| 1092400 | Other cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 0 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 589,080 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 4,817,960 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 2,453,870 |
| 3002079 | Sodium [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 239,200 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 2,477,530 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3009630 | Calcium [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.958 | 0 |
| 3010796 | Potassium [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.950 | 40,000 |
| 3014485 | Sodium [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.942 | 184,850 |
| 40760494 | Potassium [Moles/time] in 12 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.940 | 0 |
| 3045684 | Alkaline phosphatase.other fractions [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.938 | 2,740 |
| 3041568 | Calcium [Moles/time] in 12 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.937 | 0 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.933 | 233,686,740 |
| 3023636 | Sodium [Moles/time] in 12 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.930 | 0 |
| 3025696 | Lithium [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.929 | 60,640 |
| 3039613 | Potassium [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.929 | 0 |
| 3041697 | Sodium [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.923 | 0 |
| 3008007 | Sodium [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.920 | 9,290 |
| 3010303 | Potassium [Moles/time] in 6 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.918 | 0 |
| 44816698 | Lithium [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | mmol/L | 0.915 | 0 |
| 3007687 | Calcium [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.915 | 420,040 |
| 3039921 | Calcium [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.914 | 0 |
| 3040170 | Potassium [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.914 | 0 |
| 3040757 | Calcium [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3018910 | Alkaline phosphatase.bone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.912 | 55,160 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.909 | 0 |
| 3015574 | Sodium [Moles/time] in 6 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.908 | 0 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.907 | 64,100 |
| 40762089 | Potassium [Moles/time] in 18 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.907 | 0 |
| 46235833 | Other cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.907 | 4,090 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 3006906 | Calcium [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.904 | 385,861,400 |
| 40760495 | Sodium [Moles/volume] in 2 hour Urine | LOINC | TRUE | mmol/L | 0.904 | 0 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 1,440,160 |
| 3017367 | Potassium [Moles/time] in 24 hour Stool | LOINC | TRUE | mmol/(24.h) | 0.903 | 0 |
| 40762087 | Sodium [Moles/time] in 18 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.900 | 0 |
| 40760469 | Potassium [Moles/volume] in 12 hour Urine | LOINC | TRUE | mmol/L | 0.898 | 0 |
| 3041543 | Other cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.898 | 4,215,980 |
| 40761510 | Other cells/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.898 | 4,060 |
| 40760493 | Potassium [Moles/volume] in 2 hour Urine | LOINC | TRUE | mmol/L | 0.897 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 40760484 | Sodium [Moles/volume] in 12 hour Urine | LOINC | TRUE | mmol/L | 0.895 | 0 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.894 | 16,160 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 40761544 | Other cells [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.893 | 8,500 |
| 3006661 | Calcium [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.893 | 227,120 |
| 44816583 | Sodium [Moles/volume] in 4 hour Urine | LOINC | TRUE | mmol/L | 0.893 | 0 |
| 3005622 | Sodium [Moles/time] in 24 hour Stool | LOINC | TRUE | mmol/(24.h) | 0.892 | 0 |
| 3041806 | Other cells [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.892 | 13,490 |
| 3001823 | Lithium, [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.891 | 819,020 |
| 3034249 | Sodium [Moles/volume] in Urine collected for unspecified duration | LOINC | TRUE | mmol/L | 0.888 | 11,710 |
| 645900 | Alkaline phosphatase.bone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.887 | 11,270 |
| 3017730 | Calcium [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.886 | 117,290 |
| 3005162 | Calcium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 5,232,020 |
| 21494225 | Lithium free [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 0 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.883 | 0 |
| 42869545 | Calcium [Moles/volume] in Urine collected for unspecified duration | LOINC | TRUE | mmol/L | 0.882 | 0 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3004741 | Calcium [Moles/time] in 2 hour Urine --12 hours fasting | LOINC | TRUE | mmol/(24.h) | 0.879 | 0 |
| 649484 | Lithium [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.879 | 0 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.879 | 544,310 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3034280 | Potassium [Moles/volume] in Urine collected for unspecified duration | LOINC | TRUE | mmol/L | 0.877 | 137,270 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.876 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.876 | 33,200 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3000235 | Alkaline phosphatase.placental [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.872 | 11,240 |
| 3013806 | Calcium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.870 | 30,270 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 37164053 | Calcium molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.868 | 0 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.868 | 34,440 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.867 | 0 |
| 3043948 | Calcium [Moles/volume] in Serum or Plasma --pre XXX challenge | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 3029984 | BRCA1+BRCA2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.865 | 3,380 |
| 3031579 | Sodium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.863 | 229,070 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3003972 | Lithium [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 0 |
| 3022652 | Lithium [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.861 | 0 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3017170 | Calcium [Mass/time] in 12 hour Urine | LOINC | TRUE | mg/(24.h) | 0.860 | 0 |
| 3035792 | Gene XXX targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.860 | 5,740 |
| 36659714 | Sodium [Moles/volume] in Urine from Fetus | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3015514 | Body height --standing | LOINC | TRUE |  | 0.859 | 0 |
| 3032543 | Calcium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.857 | 0 |
| 3004064 | Calcium [Moles/volume] corrected for total protein in Serum or Plasma | LOINC | TRUE | mmol/L | 0.857 | 439,500 |
| 3020059 | Calcium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.855 | 2,606,180 |
| 3038195 | Lithium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.855 | 0 |
| 36203729 | Whole genome sequence analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.854 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 4177340 | Body height measure | SNOMED | TRUE |  | 0.849 | 6,959,870 |
| 3031219 | Potassium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.848 | 228,640 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 44787093 | Other cells [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.848 | 0 |
| 36660348 | Potassium [Moles/volume] in Urine from Fetus | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 4093975 | Standing height | SNOMED | TRUE |  | 0.844 | 0 |
| 3023540 | Body height Measured | LOINC | TRUE |  | 0.843 | 10,059,280 |
| 1091656 | Hereditary multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.841 | 0 |
| 46234829 | Other cells/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.841 | 15,480 |
| 3017058 | Calcium [Moles/volume] in Stool | LOINC | TRUE | mmol/L | 0.841 | 0 |
| 645338 | Gene mutations present/reference genome sequence in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.840 | 0 |
| 1092160 | HBG2 gene mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.838 | 0 |
| 3045783 | Sodium and Potassium panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 3040452 | Calcium [Moles/volume] in Serum or Plasma --15 minutes pre XXX challenge | LOINC | TRUE | mmol/L | 0.836 | 0 |
| 3019171 | Body height Stated | LOINC | TRUE |  | 0.835 | 506,340 |
| 36031843 | Gene XXX mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.833 | 0 |
| 3040111 | Calcium [Moles/volume] in Serum or Plasma --45 minutes pre XXX challenge | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 3039576 | Calcium [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | mg/L | 0.832 | 0 |
| 3000726 | Lithium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.832 | 0 |
| 3009090 | Calcium [Moles/volume] in Urine --2nd specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.831 | 0 |
| 3013727 | Leukocytes other/Leukocytes in Blood | LOINC | TRUE | % | 0.831 | 75,710 |
| 3041906 | Calcium [Moles/volume] in Serum or Plasma --12 hours post XXX challenge | LOINC | TRUE | mmol/L | 0.831 | 0 |
| 1002415 | Sodium [Moles/volume] in Serum or Plasma --2 hours post dose vasopressin | LOINC | TRUE | mmol/L | 0.831 | 0 |
| 3038240 | Calcium [Moles/volume] in Serum or Plasma --2 hours post XXX challenge | LOINC | TRUE | mmol/L | 0.831 | 0 |
| 44787094 | Other cells/Leukocytes in Blood from Fetus | LOINC | TRUE | % | 0.830 | 0 |
| 3037063 | GBA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.830 | 0 |
| 1092152 | HBG1 gene mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.830 | 0 |
| 40758562 | Immature cells/Leukocytes in Blood | LOINC | TRUE | % | 0.829 | 7,261,480 |
| 3050600 | GAA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.828 | 3,480 |
| 43054874 | Cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.828 | 17,590 |
| 1001778 | Sodium [Moles/volume] in Serum or Plasma --1 hour post dose vasopressin | LOINC | TRUE | mmol/L | 0.828 | 0 |
| 3029869 | HBB gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.828 | 3,560 |
| 3004277 | Sodium [Moles/volume] in Sweat | LOINC | TRUE | mmol/L | 0.824 | 8,550 |
| 42527659 | Body height method | LOINC | TRUE |  | 0.822 | 0 |
| 3042649 | Unidentified cells/Leukocytes in Blood | LOINC | TRUE | % | 0.822 | 10,500 |
| 21492350 | BRCA1 gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.821 | 0 |
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.821 | 24,831,800 |
| 1002312 | Potassium [Moles/volume] in Serum or Plasma --2 hours post dose vasopressin | LOINC | TRUE | mmol/L | 0.821 | 0 |
| 3031042 | Nucleated cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.820 | 43,730 |
| 1001658 | Potassium [Moles/volume] in Serum or Plasma --1 hour post dose vasopressin | LOINC | TRUE | mmol/L | 0.817 | 0 |
| 21492351 | BRCA2 gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.815 | 0 |
| 3002451 | Nonhematic cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.813 | 0 |
| 37174447 | Patient height | SNOMED | TRUE |  | 0.812 | 0 |
| 3049828 | Unidentified cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.811 | 0 |
| 3035463 | Body height Estimated | LOINC | TRUE |  | 0.810 | 18,930 |
| 3034065 | Myeloid cells/cells in Blood | LOINC | TRUE | % | 0.809 | 0 |
| 3007300 | CD1 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.809 | 0 |
| 3015066 | Potassium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.809 | 4,900 |
| 36660362 | BRCA1+BRCA2 gene deletion+duplication and full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.807 | 39,790 |
| 3027995 | Electrolytes 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.804 | 23,910 |
| 3031188 | Nonhematic cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.803 | 0 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 0.800 | 362,010,460 |
| 3014149 | Body height --lying | LOINC | TRUE |  | 0.786 | 0 |
| 40762134 | BRCA1+BRCA2 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.779 | 3,200 |
| 3002832 | BRCA1 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.775 | 3,300 |
| 3049254 | BRCA2 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.767 | 3,420 |
| 3031463 | HLA Ab [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.766 | 30,600 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.762 | 655,680 |
| 3016536 | HLA Ag present [Identifier] | LOINC | TRUE |  | 0.761 | 2,050 |
| 1616323 | Hereditary breast and gynecologic cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.761 | 0 |
| 3051399 | Genetic variant clinical significance [Interpretation] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.757 | 1,100 |
| 3000288 | Sodium/Potassium [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.756 | 0 |
| 3005580 | BRCA1 gene.c.185 del AG [presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.755 | 0 |
| 1002204 | Genetic variant diagnostic significance [Interpretation] in Blood or Tissue Narrative | LOINC | TRUE |  | 0.754 | 0 |
| 4135410 | BRCA1 gene mutation detected | SNOMED | TRUE |  | 0.753 | 3,450 |
| 3000360 | BRCA1 gene c.5382insC [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.751 | 0 |
| 4038339 | Gene mutation analysis | SNOMED | TRUE |  | 0.751 | 154,250 |
| 3039047 | Heavy metals panel - Serum or Plasma | LOINC | TRUE |  | 0.748 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.745 | 0 |
| 1002087 | Genetic variant prognostic significance [Interpretation] in Blood or Tissue Narrative | LOINC | TRUE |  | 0.745 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.744 | 0 |
| 1761762 | PALB2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.743 | 0 |
| 646557 | Potassium [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.741 | 0 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.740 | 0 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.739 | 136,230 |
| 1761578 | Genetic disease analysis overall carrier interpretation in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.739 | 0 |
| 1617137 | HLA-A and B and C (class I) and HLA-DP and DQ and DR (class II) Ab [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.736 | 0 |
| 42628603 | BRCA1 (BRCA1, DNA repair associated), BRCA2 (BRCA2, DNA repair associated) (eg, hereditary breast and ovarian cancer) gene analysis; full sequence analysis and full duplication/deletion analysis (ie, detection of large gene rearrangements) | CPT4 | TRUE |  | 0.733 | 292,280 |
| 1616853 | HLA-A and B and C (class I) IgG donor specific [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.730 | 0 |
| 3015789 | Blood group antigens present [Identifier] in Blood | LOINC | TRUE |  | 0.729 | 3,460 |
| 645786 | HLA-A and B and C (class I) Ab.IgG present [Identifier] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.726 | 0 |
| 46236731 | CFTR gene mutation analysis [interpretation] in Blood or Tissue Qualitative by MS.MALDI | LOINC | TRUE |  | 0.714 | 0 |
| 1761371 | IDH2 gene exon 4 targeted mutation analysis [Presence] in Blood or Marrow by Molecular genetics method | LOINC | TRUE |  | 0.713 | 0 |
| 1761781 | IDH1 gene exon 4 targeted mutation analysis [Presence] in Blood or Marrow by Molecular genetics method | LOINC | TRUE |  | 0.711 | 0 |
| 44816651 | Blood group antigens present [Identifier] in Blood by IAT | LOINC | TRUE |  | 0.706 | 0 |
| 3010808 | HLA Ag absent [Identifier] | LOINC | TRUE |  | 0.705 | 0 |
| 646132 | HLA-A and B and C (class I) and HLA-DP and DQ and DR (class II) Ab.IgG donor specific [Identifier] in Serum or Plasma | LOINC | FALSE |  | 0.705 | 0 |
| 3030834 | Platelet genotype [Identifier] in Blood | LOINC | TRUE |  | 0.704 | 0 |
| 3029547 | Molecular diagnostic overall interpretation [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.704 | 18,070 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.695 | 3,700 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2486 | ab-k | mmol/l | mmol/l | 1089 | 614 | 97% | name+unit+values | 0 | [3.4, 3.6, 3.8, 3.9, 4, 4.1, 4.2, 4.5, 4.8] | AM[3.3,4.8] | A[159] |  |  | Kalium | Arterial blood |  | Potassium [Moles/volume] in Arterial blood |
| 2487 | ab-kalium | mmol/l | mmol/l | 656 | 403 | 99% | name+unit+values | 0 | [3.3, 3.5, 3.7, 3.8, 4, 4.1, 4.2, 4.4, 5] |  | L[61];H[80] |  |  |  | Arterial blood |  | Potassium [Moles/volume] in Arterial blood |
| 2488 | ab-na | mmol/l | mmol/l | 1125 | 635 | 100% | name+unit+values | 0 | [131, 135, 137, 138, 139, 140, 141, 143, 145] |  | A[439] |  |  | Natrium | Arterial blood | Native preparation | Sodium [Moles/volume] in Arterial blood |
| 2489 | ab-natrium | mmol/l | mmol/l | 659 | 404 | 100% | name+unit+values | 0 | [130, 134, 136, 138, 139, 140, 141, 142, 143] |  | L[218];H[45] |  |  |  | Arterial blood |  | Sodium [Moles/volume] in Arterial blood |
| 2490 | afosluusto | u/l | u/l | 630 | 555 | 74% | name+unit+values | 0 | [25, 33, 39, 47, 56, 63, 73, 83, 115] | AF[0,66] | N[28] |  |  |  |  |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 2491 | ap-kalium | mmol/l | mmol/l | 5236 | 2324 | 100% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.8, 4, 4.1, 4.2, 4.4, 4.8] | AF[3.4,4.7] AM[3.4,4.7] | N[2583];A[732];L[145];H[140] |  |  |  |  |  | Potassium [Moles/volume] in Arterial plasma |
| 2492 | ap-natrium | mmol/l | mmol/l | 5198 | 2303 | 100% | name+unit+values | 0 | [132, 135, 136, 137, 138, 139, 140, 141, 143] | AF[137,144] AM[137,144] | N[2132];A[1280];L[524];H[82] |  |  |  |  |  | Sodium [Moles/volume] in Arterial plasma |
| 2493 | b-brovmut |  |  | 975 | 973 | 100% | name | 100 |  |  | N[524] |  |  |  | Blood |  | BRCA1 and BRCA2 gene mutation analysis in Blood |
| 2494 | b-dnamut | form | form | 581 | 551 | 27% | name+unit | 100 |  |  |  |  |  |  | Blood |  | Gene mutation analysis [Interpretation] in Blood |
| 2495 | b-dnamut |  |  | 1586 | 1422 | 73% | name | 100 |  |  | A[9] |  |  |  | Blood |  | Gene mutation analysis in Blood by Molecular genetics method |
| 2496 | b-hla1mun |  |  | 863 | 810 | 100% | name | 100 |  |  | N[142] |  |  |  | Blood |  | HLA class I [Identifier] in Blood |
| 2497 | b-k | mmol/l | mmol/l | 60110 | 9453 | 86% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.9, 4, 4.1, 4.2, 4.4, 4.8] | AF[3.5,4.8] AM[3.5,4.8] MF[3.5,4.8] MM[3.5,4.8] | A[11719] |  |  | Kalium | Blood |  | Potassium [Moles/volume] in Blood |
| 2498 | b-k |  |  | 9830 | 2074 | 14% | name+values | 94.62 | [3.5, 3.7, 3.9, 4, 4, 4.1, 4.3, 4.4, 4.6] | AF[3.5,4.8] AM[3.5,4.8] MF[3.5,4.8] MM[3.5,4.8] | A[1896] |  |  | Kalium | Blood |  | Potassium [Moles/volume] in Blood |
| 2499 | b-kalium | mmol/l | mmol/l | 13294 | 3300 | 99% | name+unit+values | 0 | [3.5, 3.7, 3.8, 4, 4.1, 4.2, 4.4, 4.6, 5.1] | AF[3.5,4.8] AM[3.5,4.8] MF[3.5,4.8] MM[3.5,4.8] | N[3062];A[1962];L[356];H[627] |  |  |  | Blood |  | Potassium [Moles/volume] in Blood |
| 2500 | b-muut | e9/l | e9/l | 3089 | 2107 | 100% | name+unit+values | 0 | [0.3, 0.3, 0.4, 0.4, 0.5, 0.5, 0.6, 0.7, 0.8] |  | N[3089] |  |  |  | Blood |  | Other cells [#/volume] in Blood |
| 2501 | b-na | mmol/l | mmol/l | 60049 | 9401 | 86% | name+unit+values | 0 | [133, 135, 136, 138, 138, 139, 140, 142, 144] | AF[137,144] AM[137,144] MF[137,144] | A[23430] |  |  | Natrium | Blood | Native preparation | Sodium [Moles/volume] in Blood |
| 2502 | b-na |  |  | 9831 | 2074 | 14% | name+values | 94.63 | [133, 136, 137, 139, 139, 140, 141, 141, 142] | AF[137,144] AM[137,144] MF[137,144] MM[137,144] | A[3113] |  |  | Natrium | Blood | Native preparation | Sodium [Moles/volume] in Blood |
| 2503 | b-natrium | mmol/l | mmol/l | 13266 | 3295 | 99% | name+unit+values | 0 | [131, 134, 136, 137, 138, 139, 140, 141, 144] | AF[137,144] AM[137,144] MM[137,144] | N[2207];A[3718];L[1689];H[139] |  |  |  | Blood |  | Sodium [Moles/volume] in Blood |
| 2504 | du-ca | mmol | mmol/24h | 14429 | 8046 | 88% | name+unit+values | 0.08 | [1.77, 2.76, 3.64, 4.5, 5.4, 6.31, 7.4, 8.7, 10.71] | AF[1.3,6.5] AM[1.3,6.5] MF[1.3,6.5] | N[1703];A[4628];L[210];H[1334] |  | dU-Kalsium |  | 24-hour urine |  | Calcium [Moles/time] in 24 hour Urine |
| 2505 | du-ca |  |  | 1843 | 1309 | 11% | name | 100 |  | AF[1.2,5.5] AM[1.3,6.5] | N[24];A[184];L[25] | BELOW 8% | dU-Kalsium |  | 24-hour urine |  | Calcium [Moles/time] in 24 hour Urine |
| 2506 | du-k | mmol | mmol | 2179 | 1788 | 72% | name+unit+values | 0.37 | [39, 50, 59, 68, 77, 86, 95, 108, 133] | AF[60,90] AM[60,90] | N[160];A[1059];L[157];H[205] |  | dU-Kalium |  | 24-hour urine |  | Potassium [Moles/time] in 24 hour Urine |
| 2507 | du-k |  |  | 840 | 658 | 28% | name+values | 74.64 | [41, 50, 57, 67, 78, 89, 103, 114, 132] | AF[60,90] AM[60,90] | N[14];A[120];L[14];H[27] |  | dU-Kalium |  | 24-hour urine |  | Potassium [Moles/time] in 24 hour Urine |
| 2508 | du-na | mmol | mmol/24h | 2947 | 2295 | 73% | name+unit+values | 0.24 | [77, 98, 115, 133, 152, 170, 194, 225, 274] | AF[130,240] AM[130,240] | N[448];A[1095];L[167];H[116] |  | dU-Natrium |  | 24-hour urine | Native preparation | Sodium [Moles/time] in 24 hour Urine |
| 2509 | du-na |  |  | 1051 | 856 | 26% | name+values | 70.69 | [65, 84, 104, 118, 139, 156, 171, 208, 275] | AF[130,240] AM[130,240] | N[40];A[155];L[34];H[20] | BELOW 4% | dU-Natrium |  | 24-hour urine | Native preparation | Sodium [Moles/time] in 24 hour Urine |
| 2510 | fp-ca | mmol/l | mmol/l | 64672 | 31052 | 99% | name+unit+values | 0 | [2.2, 2.26, 2.29, 2.33, 2.35, 2.38, 2.42, 2.45, 2.51] | AF[2.15,2.51] AM[2.15,2.51] MF[2.15,2.51] MM[2.15,2.51] | N[5563];A[8916];L[298];H[712] |  | fP-Kalsium |  | Fasting plasma |  | Calcium [Moles/volume] in Serum or Plasma --fasting |
| 2511 | fp-k | mmol/l | mmol/l | 4399 | 1405 | 100% | name+unit+values | 0 | [3.6, 3.8, 3.9, 3.9, 4, 4.1, 4.2, 4.3, 4.5] | AF[3.5,4.8] AM[3.5,4.8] | A[279] |  |  | Kalium | Fasting plasma |  | Potassium [Moles/volume] in Serum or Plasma --fasting |
| 2512 | fp-na | mmol/l | mmol/l | 6047 | 1562 | 100% | name+unit+values | 0 | [136, 138, 139, 140, 140, 141, 141, 142, 143] | AF[137,144] AM[137,144] | A[920] |  |  | Natrium | Fasting plasma | Native preparation | Sodium [Moles/volume] in Serum or Plasma --fasting |
| 2513 | fs-ca | mmol/l | mmol/l | 1580 | 1112 | 99% | name+unit+values | 0 | [2.25, 2.3, 2.33, 2.36, 2.39, 2.41, 2.44, 2.47, 2.52] | AF[2.15,2.51] | N[8];A[157];H[37] |  |  | Kalsium | Fasting serum |  | Calcium [Moles/volume] in Serum or Plasma --fasting |
| 2514 | kalium | mmol/l | mmol/l | 629 | 515 | 36% | name+unit+values | 0 | [3.6, 3.7, 3.8, 3.9, 4, 4.1, 4.1, 4.2, 4.4] | AF[3.3,4.8] AM[3.3,4.8] | N[619];A[10] |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 2515 | kalium |  |  | 1079 | 798 | 62% | name | 100 |  |  | N[193] |  |  |  |  |  | Potassium [Moles/volume] |
| 2516 | kalsium | mmol/l | mmol/l | 2506 | 1923 | 94% | name+unit+values | 0.04 | [2.21, 2.26, 2.29, 2.32, 2.34, 2.37, 2.4, 2.43, 2.49] | AF[2.15,2.51] AM[2.15,2.51] | N[182];A[274] |  |  |  |  |  | Calcium [Moles/volume] in Serum or Plasma |
| 2517 | l-muut | % | % | 3178 | 2175 | 100% | name+unit+values | 0 | [4, 6, 7, 7, 8, 9, 10, 11, 13] | AF[1,15] AM[1,15] | N[3006];A[110] |  |  |  | Leukocyte |  | Other cells/100 leukocytes in Blood |
| 2518 | mittaustulos(mmol/l) |  |  | 727 | 450 | 100% | name+values | 0.69 | [1.285, 2.011, 2.47, 3.02, 3.821, 5.13, 8.645, 31.46, 62.89] |  |  |  |  |  |  |  |  |
| 2519 | muut | % | % | 8056 | 6246 | 99% | name+unit+values | 0 | [4, 4, 5, 5, 5, 6, 7, 8, 12] | AF[2,17] AM[2,17] MF[2,17] MM[2,17] | L[8];H[121] |  |  |  |  |  | Other cells/100 leukocytes in Blood |
| 2520 | natrium | mmol/l | mmol/l | 562 | 463 | 35% | name+unit+values | 0 | [136, 137, 138, 139, 139, 140, 140, 141, 142] | AF[137,144] AM[137,144] | N[481];A[81] |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 2521 | natrium |  |  | 1045 | 790 | 65% | name | 100 |  |  | N[187] |  |  |  |  |  | Sodium [Moles/volume] |
| 2522 | p-ca | mmol/l | mmol/l | 460902 | 120058 | 99% | name+unit+values | 0.01 | [2.21, 2.27, 2.31, 2.34, 2.37, 2.4, 2.43, 2.47, 2.53] | AF[2.15,2.51] AM[2.15,2.51] MF[2.15,2.51] MM[2.15,2.51] | N[133833];A[38470];L[7631];LL[44];H[33484];HH[188] |  | P -Kalsium |  | Plasma |  | Calcium [Moles/volume] in Serum or Plasma |
| 2523 | p-ca |  |  | 5915 | 3438 | 1% | name | 100 |  | AF[2.15,2.51] AM[2.15,2.51] | N[27];A[796] | BELOW <1% | P -Kalsium |  | Plasma |  | Calcium [Moles/volume] in Serum or Plasma |
| 2524 | p-k | mmol/l | mmol/l | 8010147 | 428004 | 99% | name+unit+values | 0.03 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.6] | AF[3.3,4.8] AM[3.3,4.8] MF[3.3,5.2] MM[3.3,5.2] | N[2311816];A[472058];AA[250];L[122630];LL[8884];H[111947];HH[4717] |  | P -Kalium |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 2525 | p-k |  |  | 106074 | 54980 | 1% | name | 100 |  | AF[3.5,4.8] AM[3.5,4.8] MF[3.5,4.8] MM[3.3,4.8] | N[3388];A[3962];AA[18];L[33];H[86] | ABOVE <1% | P -Kalium |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 2526 | p-kalium | mmol/l | mmol/l | 203372 | 57776 | 99% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.4, 4.6] | AF[3.3,4.8] AM[3.3,4.8] MF[3.3,4.9] | N[62260];A[12630];L[1388];LL[229];H[2698];HH[47] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 2527 | p-kalium |  |  | 1992 | 1443 | 1% | name | 100 |  | AF[3.3,4.8] AM[3.3,4.8] | N[70];A[7] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 2528 | p-kalsium | mmol/l | mmol/l | 7850 | 5546 | 99% | name+unit+values | 0 | [2.25, 2.29, 2.33, 2.35, 2.38, 2.41, 2.44, 2.48, 2.55] | AF[2.15,2.51] AM[2.15,2.51] | N[5274];A[568];L[76];H[598] |  |  |  | Plasma |  | Calcium [Moles/volume] in Serum or Plasma |
| 2529 | p-na | mmol/l | mmol/l | 7876560 | 428034 | 99% | name+unit+values | 0.02 | [134, 136, 138, 139, 140, 140, 141, 142, 143] | AF[137,144] AM[137,144] MF[137,145] MM[137,145] | N[1836407];A[1192275];AA[19];L[634526];LL[8935];H[90631];HH[520] |  | P -Natrium |  | Plasma | Native preparation | Sodium [Moles/volume] in Serum or Plasma |
| 2530 | p-na |  |  | 89310 | 45771 | 1% | name | 100 |  | AF[137,144] AM[137,144] MF[137,144] MM[137,144] | N[1334];A[6987];AA[12];L[64];H[12] | ABOVE <1% | P -Natrium |  | Plasma | Native preparation | Sodium [Moles/volume] in Serum or Plasma |
| 2531 | p-natrium | mmol/l | mmol/l | 201650 | 57760 | 99% | name+unit+values | 0 | [135, 137, 138, 139, 140, 141, 141, 142, 143] | AF[137,144] AM[137,144] MF[137,145] MM[137,145] | N[55425];A[32740];L[8431];LL[289];H[1174] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 2532 | p-natrium |  |  | 1014 | 827 | 1% | name | 100 |  | AF[137,144] AM[137,144] | N[30];A[7] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 2533 | p-natriumjakalium |  |  | 79106 | 15822 | 100% | name | 100 |  |  | N[15129] |  |  |  | Plasma |  | Sodium and Potassium panel - Serum or Plasma |
| 2534 | pituus | cm | cm | 2089 | 2016 | 98% | name+unit+values | 0 | [160, 162, 165, 168, 170, 173, 176, 179, 183] |  |  |  |  |  |  |  | Body height |
| 2535 | pituus(cm) |  |  | 4193 | 3439 | 100% | name+values | 0.02 | [158, 161, 163, 165, 166, 168, 170, 172, 174.5] |  |  |  |  |  |  |  | Body height |
| 2536 | s-afluust | u/l | u/l | 3154 | 2531 | 85% | name+unit+values | 0 | [24, 31, 37, 43, 50, 57, 66, 81, 110] | AF[,69] AM[,69] | N[905];A[407];H[445] |  |  |  | Serum |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 2537 | s-afluust |  |  | 553 | 520 | 15% | name+values | 67.81 | [23, 29, 36, 42, 49, 58, 65, 77, 92] | AF[,69] AM[,69] | N[139];A[17];H[31] |  |  |  | Serum |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 2538 | s-afmuut | u/l | u/l | 1680 | 1421 | 81% | name+unit+values | 0 | [0, 0, 0, 0, 2, 4, 8, 15, 30] |  | N[968] |  |  |  | Serum |  | Alkaline phosphatase.other [Enzymatic activity/volume] in Serum or Plasma |
| 2539 | s-ca | mmol/l | mmol/l | 24988 | 19293 | 99% | name+unit+values | 0 | [2.22, 2.26, 2.3, 2.32, 2.35, 2.37, 2.4, 2.43, 2.48] | AF[2.15,2.51] AM[2.15,2.51] MF[2.15,2.51] MM[2.15,2.51] | N[11730];A[205];L[400];H[1172] |  | S -Kalsium |  | Serum |  | Calcium [Moles/volume] in Serum or Plasma |
| 2540 | s-k | mmol/l | mmol/l | 158734 | 80052 | 99% | name+unit+values | 0 | [3.8, 4, 4.1, 4.2, 4.2, 4.3, 4.4, 4.5, 4.6] | AF[3.6,5] AM[3.6,5] MF[3.6,5] MM[3.6,5] | N[60650];A[255];L[2666];H[1676] |  | S -Kalium |  | Serum |  | Potassium [Moles/volume] in Serum or Plasma |
| 2541 | s-k |  |  | 1609 | 1325 | 1% | name+values | 78.31 | [3.6, 4, 4.1, 4.2, 4.2, 4.3, 4.4, 4.6, 4.8] | AF[3.6,5] AM[3.6,5] | N[176];L[364] |  | S -Kalium |  | Serum |  | Potassium [Moles/volume] in Serum or Plasma |
| 2542 | s-kalium | mmol/l | mmol/l | 936 | 727 | 95% | name+unit+values | 0.32 | [3.9, 4, 4.1, 4.1, 4.2, 4.3, 4.3, 4.4, 4.6] | AF[3.5,5.1] AM[3.5,5.1] | N[925];A[11] |  |  |  | Serum |  | Potassium [Moles/volume] in Serum or Plasma |
| 2543 | s-kalsium | mmol/l | mmol/l | 1466 | 922 | 100% | name+unit+values | 0.2 | [2.24, 2.29, 2.31, 2.35, 2.38, 2.4, 2.42, 2.46, 2.5] | AF[2.15,2.51] AM[2.15,2.51] | N[1311];A[155] |  |  |  | Serum |  | Calcium [Moles/volume] in Serum or Plasma |
| 2544 | s-li | mmol/l | mmol/l | 41410 | 3040 | 96% | name+unit+values | 0.03 | [0.4, 0.5, 0.55, 0.6, 0.69, 0.7, 0.8, 0.9, 1] | AF[0.5,1.2] AM[0.5,1.2] MF[0.5,1.2] | N[9477];A[7255];L[3374];H[624] |  | S -Litium |  | Serum |  | Lithium [Moles/volume] in Serum or Plasma |
| 2545 | s-li |  |  | 1773 | 1019 | 4% | name | 100 |  | AF[0.5,1.2] AM[0.4,1.2] | N[24];A[563];L[437] | BELOW 53% | S -Litium |  | Serum |  | Lithium [Moles/volume] in Serum or Plasma |
| 2546 | s-litium | mmol/l | mmol/l | 892 | 213 | 98% | name+unit+values | 0 | [0.4, 0.5, 0.5, 0.6, 0.67, 0.7, 0.8, 0.9, 1] | AF[0.6,1.2] AM[0.6,1.2] | N[244];A[204];L[84] |  |  |  | Serum |  | Lithium [Moles/volume] in Serum or Plasma |
| 2547 | s-na | mmol/l | mmol/l | 141108 | 75514 | 99% | name+unit+values | 0 | [137, 139, 139, 140, 140, 141, 141, 142, 143] | AF[137,145] AM[137,145] MF[137,145] MM[137,145] | N[53253];A[559];L[7513];H[525] |  | S -Natrium |  | Serum | Native preparation | Sodium [Moles/volume] in Serum or Plasma |
| 2548 | s-na |  |  | 1010 | 794 | 1% | name+values | 69.6 | [134, 137, 138, 139, 140, 140, 141, 141, 142] | AF[137,145] AM[137,145] | N[160];A[12];L[291] |  | S -Natrium |  | Serum | Native preparation | Sodium [Moles/volume] in Serum or Plasma |
| 2549 | s-natrium | mmol/l | mmol/l | 879 | 678 | 100% | name+unit+values | 0 | [137, 138, 138, 139, 140, 140, 141, 141, 142] | AF[137,145] AM[137,145] | N[816] |  |  |  | Serum |  | Sodium [Moles/volume] in Serum or Plasma |
| 2550 | s-ngmuut |  |  | 23270 | 20988 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2551 | ts-brcamut |  |  | 544 | 480 | 100% | name | 100 |  |  | N[362] |  |  |  | Tissue |  | BRCA1 and BRCA2 gene mutation analysis in Tissue |
| 2552 | ts-ca1mut |  |  | 944 | 839 | 100% | name | 100 |  |  | N[696] |  |  |  | Tissue |  | BRCA1 gene mutation analysis in Tissue |
| 2553 | u-ca | mmol/l | mmol/l | 2229 | 1048 | 92% | name+unit+values | 0 | [0.73, 1.19, 1.6, 2.01, 2.51, 3.08, 3.8, 4.68, 6.41] |  | N[312] |  | U -Kalsium |  | Urine |  | Calcium [Moles/volume] in Urine |
| 2554 | u-k | mmol/l | mmol/l | 3795 | 2826 | 89% | name+unit+values | 0.34 | [12, 17, 22, 27, 32, 38, 44, 53, 71] |  | N[546] |  | U -Kalium |  | Urine |  | Potassium [Moles/volume] in Urine |
| 2555 | u-na | mmol/l | mmol/l | 9746 | 6910 | 77% | name+unit+values | 1.22 | [24, 32, 40, 48, 57, 68, 81, 98, 128] |  | N[1269] |  | U -Natrium |  | Urine | Native preparation | Sodium [Moles/volume] in Urine |
| 2556 | u-na |  |  | 2974 | 2419 | 23% | name+values | 77.27 | [27, 36, 43, 52, 60, 68, 78, 92, 111] |  | N[189] | ABOVE <1%, BELOW 66% | U -Natrium |  | Urine | Native preparation | Sodium [Moles/volume] in Urine |

