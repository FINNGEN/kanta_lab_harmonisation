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
Here is group 91.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3025839 | Triglyceride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,225,460 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3026493 | Urate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,228,620 |
| 40771025 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 340,880 |
| 3000690 | Aldosterone [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 1.000 | 0 |
| 3001788 | Aldosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 3,460 |
| 3003171 | Aldosterone [Moles/volume] in Serum or Plasma --upright | LOINC | TRUE | pmol/L | 1.000 | 0 |
| 3022411 | Androstenedione [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 4,720 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 394,272,380 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3046279 | Procalcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 3,378,780 |
| 3005082 | Progesterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 47,990 |
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 67,010 |
| 3018301 | Testosterone Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 32,580 |
| 36032269 | Testosterone Free [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | pmol/L | 1.000 | 3,660 |
| 3008486 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 1,747,240 |
| 3026989 | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 153,240 |
| 42868691 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma by Dialysis | LOINC | TRUE | pmol/L | 1.000 | 0 |
| 3042010 | Triglyceride [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 16,525,740 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3024675 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma by Dialysis | LOINC | TRUE | ng/L | 0.971 | 186,110 |
| 3001784 | Prostate Specific Ag Free/Prostate specific Ag.total in Serum or Plasma | LOINC | TRUE | % | 0.970 | 2,174,130 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 3019985 | Aldosterone [Moles/volume] in 24 hour Urine | LOINC | TRUE | pmol/L | 0.962 | 0 |
| 3010657 | Triiodothyronine (T3) Free [Mass/volume] in Serum or Plasma by Dialysis | LOINC | TRUE | ng/L | 0.962 | 43,110 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.955 | 1,125,480 |
| 3000831 | Aldosterone [Mass/volume] in Serum or Plasma --upright | LOINC | TRUE | ng/L | 0.954 | 5,470 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.952 | 38,655,570 |
| 3004280 | Aldosterone [Moles/volume] in Serum or Plasma --supine | LOINC | TRUE | pmol/L | 0.950 | 0 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.949 | 2,326,960 |
| 40765040 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.949 | 12,297,920 |
| 3008598 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.949 | 29,415,200 |
| 3014620 | Thyroxine (T4) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.948 | 16,320 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.948 | 11,465,700 |
| 3034207 | Triglyceride [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 0.947 | 17,880 |
| 3000067 | Parathyrin.intact [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.945 | 4,824,320 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.944 | 3,073,020 |
| 3051659 | 25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.944 | 0 |
| 3024390 | 25-hydroxyvitamin D3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.943 | 14,300 |
| 42529255 | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.941 | 0 |
| 3026925 | Triiodothyronine (T3) Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.940 | 4,863,590 |
| 3966536 | Testosterone Free [Mass/volume] in Serum or Plasma by Calculation | LOINC | TRUE | ng/L | 0.938 | 0 |
| 3008304 | Triiodothyronine (T3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.938 | 8,360 |
| 3019038 | Triglyceride [Moles/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mmol/L | 0.937 | 0 |
| 42529188 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.937 | 0 |
| 42529232 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.934 | 0 |
| 3033973 | Parathyrin.intact [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.934 | 2,330 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.934 | 1,614,860 |
| 3011337 | Aldosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.934 | 319,330 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 40758972 | Androstenediol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.933 | 0 |
| 1469740 | 24,25-dihydroxyvitamin D3+24,25-dihydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.931 | 0 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 3019677 | Aldosterone [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.930 | 19,790 |
| 44817130 | Procalcitonin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.929 | 412,750 |
| 1988947 | Procalcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.927 | 0 |
| 3022192 | Triglyceride [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 122,062,100 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.925 | 0 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.925 | 0 |
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.925 | 3,139,390 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 648404 | Procalcitonin [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.922 | 0 |
| 3002278 | Androstenedione [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.921 | 62,670 |
| 3050084 | Parathyrin [Mass/volume] in Serum or Plasma --pre dose calcium | LOINC | TRUE | ng/L | 0.921 | 0 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 3037556 | Urate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.921 | 38,093,470 |
| 3016049 | Testosterone Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.920 | 3,283,860 |
| 42529227 | Progesterone [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.919 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.918 | 562,590 |
| 3011825 | Androstenedione [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.916 | 0 |
| 646074 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.915 | 0 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.913 | 2,660 |
| 42529563 | Testosterone [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.910 | 0 |
| 3029044 | Parathyrin.intact [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ng/L | 0.910 | 0 |
| 40758648 | Testosterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 1175563 | Parathyrin.1-84 [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.909 | 0 |
| 3027144 | Progesterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.905 | 1,865,960 |
| 3052251 | Progesterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 649327 | Procalcitonin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.905 | 0 |
| 3053259 | Parathyrin [Mass/volume] in Serum or Plasma --2 hours post dose calcium | LOINC | TRUE | ng/L | 0.904 | 0 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.904 | 919,580 |
| 3028961 | Parathyrin.intact [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ng/L | 0.901 | 0 |
| 3008893 | Testosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.901 | 6,572,560 |
| 3031604 | Parathyrin.intact [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ng/L | 0.901 | 0 |
| 3010566 | Parathyrin.intact [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.901 | 116,490 |
| 42868436 | Triglyceride [Moles/volume] in Pericardial fluid | LOINC | TRUE | mmol/L | 0.900 | 0 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 483,130 |
| 3005294 | Aldosterone [Mass/volume] in Serum or Plasma --supine | LOINC | TRUE | ng/L | 0.899 | 2,930 |
| 3038920 | Triglyceride in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 1,410 |
| 40761952 | Parathyrin.intact [Mass/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | ng/L | 0.898 | 0 |
| 648106 | Testosterone Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.897 | 0 |
| 43533877 | Aldosterone-18-glucuronide [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.897 | 0 |
| 43055410 | Prostate Specific Ag Free/Prostate specific Ag.total [Pure mass fraction] in Serum or Plasma | LOINC | TRUE |  | 0.896 | 0 |
| 646156 | Thyroxine (T4) free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.895 | 0 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3007225 | Aldosterone free [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.895 | 0 |
| 3024457 | Aldosterone [Mass/volume] in 24 hour Urine | LOINC | TRUE | ng/L | 0.893 | 1,820 |
| 647113 | Triiodothyronine (T3) Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.893 | 0 |
| 3021614 | Rheumatoid factor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 3,621,630 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 3036664 | Testosterone Free [Moles/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | pmol/L | 0.892 | 7,350 |
| 3004541 | Aldosterone [Moles/volume] in Urine | LOINC | TRUE | pmol/L | 0.892 | 0 |
| 42529254 | Triiodothyronine (T3) [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.892 | 0 |
| 42868692 | Triglyceride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.892 | 54,410 |
| 40769427 | Triglyceride [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.891 | 0 |
| 3020189 | Cholesterol in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.891 | 9,530 |
| 3049536 | 25-hydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.890 | 446,260 |
| 3030625 | Rheumatoid factor IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 37,100 |
| 3022632 | Rheumatoid factor IgM [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 53,760 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.888 | 6,720,790 |
| 3012789 | Triglyceride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.887 | 7,410 |
| 40758600 | Aldosterone [Moles/volume] in Serum or Plasma --1 hour post dose corticotropin | LOINC | TRUE | pmol/L | 0.887 | 0 |
| 3028566 | Urate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.886 | 0 |
| 3017954 | Androsterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.886 | 0 |
| 3016585 | Aldosterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.885 | 8,420 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 36659751 | 24,25-dihydroxyvitamin D3+24,25-dihydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.885 | 0 |
| 648209 | Aldosterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 42868714 | Testosterone Free [Moles/volume] in Serum or Plasma by Detection limit <= 3.47 pmol/L | LOINC | TRUE | pmol/L | 0.884 | 0 |
| 3020149 | 25-hydroxyvitamin D3 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.883 | 36,451,450 |
| 3050630 | Triglyceride in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.883 | 0 |
| 40761932 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.882 | 0 |
| 3027828 | Triiodothyronine (T3).reverse [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.882 | 1,580 |
| 3005561 | Cholesterol in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.881 | 0 |
| 42529233 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.881 | 502,830 |
| 3033031 | Aldosterone [Moles/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | pmol/L | 0.880 | 0 |
| 42529231 | Thyroxine (T4) [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.880 | 0 |
| 3013678 | Triglyceride [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.879 | 4,620 |
| 3010340 | Triiodothyronine (T3) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.879 | 3,023,810 |
| 42529256 | Triiodothyronine (T3) Free [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.878 | 62,250 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 1616521 | Androstenedione [Moles/volume] in Body fluid | LOINC | TRUE | nmol/L | 0.876 | 0 |
| 3008464 | Androstenedione [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.875 | 0 |
| 3015719 | Androstanediol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.875 | 0 |
| 1091917 | Rheumatoid factor [Units/volume] in Specimen | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 0 |
| 37161966 | Procalcitonin mass concentration in serum | SNOMED | TRUE |  | 0.874 | 0 |
| 3027874 | Urate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.874 | 27,490 |
| 3026101 | Triglyceride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.873 | 11,160 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.873 | 34,820 |
| 3039084 | Triglyceride [Moles/volume] in Synovial fluid | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 43533876 | Aldosterone-18-glucuronide [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.871 | 0 |
| 3024588 | Androstanolone [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.870 | 0 |
| 647936 | Urate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.870 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3030162 | Aldosterone [Moles/volume] in Serum or Plasma --pre or post XXX challenge | LOINC | TRUE | pmol/L | 0.868 | 0 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 37168951 | Procalcitonin mass concentration in plasma | SNOMED | TRUE |  | 0.866 | 0 |
| 3015688 | Rheumatoid factor [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.865 | 38,810 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.864 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3023530 | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.862 | 3,310 |
| 40762329 | Prostate Specific Ag Free/Prostate specific Ag.total in Body fluid | LOINC | TRUE | % | 0.861 | 3,770 |
| 40759253 | Cholesterol in HDL 2a [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.861 | 1,620 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3038571 | Testosterone.free+weakly bound [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.860 | 0 |
| 3024763 | Rheumatoid factor [Units/volume] in Serum by Nephelometry | LOINC | TRUE | 10*3.[iU]/L | 0.860 | 199,410 |
| 3030930 | Rheumatoid factor IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.860 | 43,860 |
| 3007070 | Cholesterol in HDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.859 | 120,196,300 |
| 648630 | Androstenedione [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.858 | 0 |
| 3008520 | Urate [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.858 | 1,860 |
| 3040324 | Triglyceride in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.858 | 0 |
| 645536 | Testosterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.858 | 0 |
| 3027114 | Cholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.856 | 125,403,880 |
| 3035161 | Testosterone [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.855 | 0 |
| 40762331 | Testosterone [Moles/volume] in Body fluid | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.852 | 1,397,470 |
| 40759254 | Cholesterol in HDL 2b [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.852 | 0 |
| 649172 | Prostate Specific Ag Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.852 | 0 |
| 40757504 | Cholesterol.non-esterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.851 | 0 |
| 3040682 | Aldosterone [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.850 | 0 |
| 3034213 | Progesterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | g/L | 0.849 | 0 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.849 | 4,788,950 |
| 3030028 | Progesterone [Moles/volume] in Serum or Plasma --1st specimen post XXX challenge | LOINC | TRUE | nmol/L | 0.848 | 0 |
| 645424 | Progesterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.848 | 0 |
| 40761929 | Testosterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.846 | 0 |
| 3016102 | Rheumatoid factor IgM [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.845 | 58,790 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.845 | 0 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.845 | 78,560 |
| 3023800 | Rheumatoid factor [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.845 | 3,200 |
| 3003095 | Rheumatoid factor [Units/volume] in Synovial fluid | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 0 |
| 3010774 | Pregnenolone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.842 | 0 |
| 3001138 | Prostate Specific Ag Free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.842 | 109,040 |
| 37173398 | Aldosterone mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.842 | 0 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.842 | 28,650 |
| 42529226 | Progesterone [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.841 | 15,450 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.841 | 534,400 |
| 1092223 | Testosterone [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ng/L | 0.839 | 0 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.838 | 350,670 |
| 42868678 | Cholesterol non HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.838 | 483,670 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.838 | 3,110,520 |
| 44787075 | Cholestanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.834 | 0 |
| 40762328 | Prostate Specific Ag Free/Prostate specific Ag.total in Pleural fluid | LOINC | TRUE | % | 0.834 | 0 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.834 | 1,267,800 |
| 3012713 | Urate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.833 | 0 |
| 3010989 | Calcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.830 | 111,180 |
| 3042301 | Urate [Moles/volume] in Synovial fluid | LOINC | TRUE | umol/L | 0.828 | 0 |
| 21491327 | Allopurinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 0 |
| 3023386 | Triglyceride [Mass/volume] in Peritoneal fluid | LOINC | TRUE | mg/L | 0.827 | 13,990 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.825 | 0 |
| 3040680 | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma --pre dose triple bolus | LOINC | TRUE | pmol/L | 0.825 | 0 |
| 40757500 | Chloride [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.821 | 6,590 |
| 3036349 | Prostate Specific Ag Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.821 | 7,430 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.820 | 73,930 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 37170198 | Calculated free testosterone molar concentration in serum | SNOMED | TRUE |  | 0.812 | 0 |
| 3965143 | Calprotectin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.795 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 871,840 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 3018840 | Calcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.774 | 0 |
| 21494138 | Phytanate and pristanate panel - Serum or Plasma | LOINC | TRUE |  | 0.738 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4139 | d-vitamiini-25-oh,plasmasta | nmol/l | nmol/l | 694 | 485 | 100% | name+unit+values | 0 | [45, 53, 59, 65, 70, 76, 82, 92, 105] |  | N[592];A[102] |  |  |  |  |  | 25-hydroxyvitamin D3+25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma |
| 4140 | du-aldos | nmol | nmol | 1171 | 1019 | 81% | name+unit+values | 1.2 | [10.3, 16, 20, 25, 31, 37, 43, 54, 75] | AF[2.1,40] AM[,40] | N[155];A[263];H[116] |  | dU-Aldosteroni |  | 24-hour urine |  | Aldosterone [Moles/time] in 24 hour Urine |
| 4141 | fp-aldos | pmol/l | pmol/l | 829 | 686 | 91% | name+unit+values | 0.12 | [100, 179, 233, 290, 346, 411, 483, 599, 839] | AF[60,980] AM[60,980] | N[85];A[53];H[27] |  | fP-Aldosteroni |  | Fasting plasma |  | Aldosterone [Moles/volume] in Serum or Plasma --fasting |
| 4142 | fp-trigly | mmol/l | mmol/l | 1397666 | 350744 | 99% | name+unit+values | 0 | [0.7, 0.83, 0.96, 1.1, 1.21, 1.4, 1.6, 1.9, 2.42] | AF[0.45,1.7] AM[0.45,1.7] MF[0.3,1.7] MM[0.31,1.7] | N[257025];A[158847];AA[14];L[107];H[76611] |  | fP-Triglyseridit |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 4143 | fp-trigly |  |  | 19123 | 15715 | 1% | name | 100 |  | AF[,1.7] AM[,1.7] | N[653];A[811];H[9] | ABOVE <1% | fP-Triglyseridit |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 4144 | fp-triglyseridit | mmol/l | mmol/l | 27146 | 17082 | 99% | name+unit+values | 0 | [0.69, 0.83, 0.95, 1.08, 1.21, 1.36, 1.55, 1.82, 2.3] | AF[,1.7] AM[,1.7] | N[2609];A[5590];H[837] |  |  |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 4145 | fp-triglyseriditplasmasta | mmol/l | mmol/l | 1454 | 751 | 100% | name+unit+values | 0 | [0.5, 0.61, 0.72, 0.8, 0.98, 1.1, 1.3, 1.55, 2.07] |  | N[1237];A[217] |  |  |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 4146 | fs-trigly | mmol/l | mmol/l | 283728 | 117110 | 100% | name+unit+values | 0 | [0.69, 0.83, 0.97, 1.1, 1.26, 1.43, 1.66, 1.99, 2.55] | AF[,2] AM[,2] MF[,1.7] MM[,2] | N[62431];A[3709];H[59326] |  | fS-Triglyseridit |  | Fasting serum |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 4147 | fs-trigly |  |  | 829 | 719 | 0% | name | 100 |  | AF[,2] AM[,2] | N[61];H[11] | ABOVE 13% | fS-Triglyseridit |  | Fasting serum |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 4148 | fs-triglyseridit | mmol/l | mmol/l | 3446 | 2497 | 99% | name+unit+values | 0.03 | [0.66, 0.79, 0.9, 1, 1.16, 1.3, 1.5, 1.8, 2.32] | AF[0,1.7] AM[0,1.7] | N[2756];A[673] |  |  |  | Fasting serum |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 4149 | kalium,plasmasta | mmol/l | mmol/l | 782 | 327 | 90% | name+unit+values | 0 | [3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.4, 4.6] | AF[3.5,4.8] | N[714];A[54] |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 4150 | kloridi,plasma | mmol/l | mmol/l | 8344 | 4131 | 95% | name+unit+values | 0 | [95, 99, 101, 103, 104, 106, 107, 108, 110] | AF[96,111] AM[96,111] MF[96,111] MM[96,111] | N[544];A[1297];L[31];H[47] |  |  |  |  |  | Chloride [Moles/volume] in Serum or Plasma |
| 4151 | kolesteroli,highdensitylipoprotein,plasmasta,paastotilassa(fp-kol-hdl) | mmol/l | mmol/l | 3523 | 2434 | 100% | name+unit+values | 0 | [1.02, 1.18, 1.31, 1.44, 1.58, 1.72, 1.85, 2.03, 2.28] | AF[1.2,2.7] AM[1,2.1] | N[3104];A[419] |  |  |  |  |  | Cholesterol in HDL [Moles/volume] in Serum or Plasma --fasting |
| 4152 | kolesteroli,plasmasta,paastotilassa(fp-kol) | mmol/l | mmol/l | 3522 | 2434 | 100% | name+unit+values | 0 | [4.2, 4.5, 4.8, 5.1, 5.3, 5.6, 5.9, 6.2, 6.7] | AF[0,5] AM[0,5] | N[1343];A[2179] |  |  |  |  |  | Cholesterol [Moles/volume] in Serum or Plasma --fasting |
| 4153 | lipidit,paasto |  |  | 1810 | 1169 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | Lipid panel - Serum or Plasma --fasting |
| 4154 | lipidit,plasma |  |  | 17803 | 8642 | 100% | name | 100 |  |  | N[1278] |  |  |  |  |  | Lipid panel - Serum or Plasma |
| 4155 | p-aldos | pmol/l | pmol/l | 983 | 793 | 93% | name+unit+values | 0 | [87, 146, 189, 236, 289, 348, 418, 543, 781] | AF[60,980] AM[60,980] | N[90];A[98] |  | P -Aldosteroni |  | Plasma |  | Aldosterone [Moles/volume] in Serum or Plasma |
| 4156 | p-t3-v | pmol/l | pmol/l | 87185 | 23356 | 99% | name+unit+values | 0.04 | [3.5, 3.8, 4.1, 4.3, 4.6, 4.8, 5.1, 5.5, 6.2] | AF[3.1,6.8] AM[3.1,6.8] MF[2.6,6] MM[2.6,6] | N[21329];A[7221];L[575];H[2877] |  | P -Trijodityroniini, vapaa |  | Plasma | Free or unconjugated | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma |
| 4157 | p-t3-v |  |  | 1023 | 798 | 1% | name | 100 |  | AF[2.6,6.3] AM[2.6,6.3] | A[198];L[70];H[45] | ABOVE 6%, BELOW 24% | P -Trijodityroniini, vapaa |  | Plasma | Free or unconjugated | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma |
| 4158 | p-t4-v | pmol/l | pmol/l | 1186699 | 282178 | 98% | name+unit+values | 0.01 | [12, 13, 14, 14.7, 15.3, 16, 17, 18, 19.6] | AF[11,22] AM[11,22] MF[11,21] MM[11,21] | N[343489];A[56460];AA[9];L[8558];LL[26];H[10561];HH[285] |  | P -Tyroksiini, vapaa |  | Plasma | Free or unconjugated | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 4159 | p-t4-v |  |  | 21077 | 13804 | 2% | name | 100 |  | AF[10.2,21] AM[10.2,21] MF[10.2,21] | N[733];A[714];L[120];LL[100];H[16] | ABOVE <1%, BELOW 2% | P -Tyroksiini, vapaa |  | Plasma | Free or unconjugated | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 4160 | p-trigly | mmol/l | mmol/l | 346901 | 159543 | 99% | name+unit+values | 0 | [0.7, 0.85, 0.98, 1.1, 1.24, 1.4, 1.62, 1.92, 2.48] | AF[,2] AM[,2] MF[0.3,1.9] MM[0.3,1.9] | N[150212];A[30149];H[30236];I[10] |  | P -Triglyseridit |  | Plasma |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 4161 | p-trigly |  |  | 2786 | 2475 | 1% | name | 100 |  | AF[0.45,2] AM[,2] | N[30];A[13] | ABOVE <1% | P -Triglyseridit |  | Plasma |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 4162 | p-triglyseridit | mmol/l | mmol/l | 5904 | 4579 | 100% | name+unit+values | 0 | [0.73, 0.87, 0.99, 1.12, 1.25, 1.42, 1.63, 1.91, 2.43] | AF[,2] AM[,2] | N[916];A[883];H[122] |  |  |  | Plasma |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 4163 | p-trijodityroniini,vapaa | pmol/l | pmol/l | 887 | 465 | 92% | name+unit+values | 0 | [3.6, 3.9, 4.2, 4.4, 4.6, 4.7, 4.9, 5.2, 5.6] | AF[3.1,6.8] AM[3.1,6.8] | N[374];A[44];L[8];H[7] |  |  |  | Plasma |  | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma |
| 4164 | p-trijodityroniini,vapaa,plasmasta | pmol/l | pmol/l | 685 | 296 | 100% | name+unit+values | 0 | [3.8, 4.2, 4.4, 4.6, 4.8, 5, 5.2, 5.5, 6.3] | AF[2.6,6] | N[29];A[67] |  |  |  | Plasma |  | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma |
| 4165 | p-tyroksiini,vapaa | pmol/l | pmol/l | 43759 | 25054 | 100% | name+unit+values | 0 | [12.8, 14, 14.6, 15.1, 16, 16.7, 17.4, 18.3, 20] | AF[11,22] AM[11,22] MF[11,23] | N[20876];A[1664];L[230];H[393] |  |  |  | Plasma |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 4166 | parathormoni,plasmasta,paastotilassa | ng/l | ng/l | 2184 | 851 | 99% | name+unit+values | 0 | [45, 62, 82, 102, 126, 158, 207, 298, 469] | AF[15,70] AM[15,70] | A[1560];H[90] |  |  |  |  |  | Parathyrin.intact [Mass/volume] in Serum or Plasma --fasting |
| 4167 | pf-trigly | mmol/l | mmol/l | 598 | 481 | 65% | name+unit+values | 0.67 | [0.16, 0.2, 0.24, 0.28, 0.31, 0.4, 0.46, 0.6, 1.83] |  | N[6];A[15] |  | Pf-Triglyseridit |  | Pleural fluid |  | Triglyceride [Moles/volume] in Pleural fluid |
| 4168 | prokalsitoniini,plasmasta | ug/l | ug/l | 836 | 447 | 100% | name+unit+values | 0 | [0.05, 0.09, 0.15, 0.26, 0.48, 0.89, 1.61, 3.95, 13.8] |  |  |  |  |  |  |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 4169 | psa-vapaa/totaali-suhde,plasmasta | % | % | 1486 | 617 | 23% | name+unit+values | 0 | [8, 11, 14, 16, 18, 21, 25, 30, 40] | AM[15,] | A[512] |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 4170 | psa-vapaa/totaali-suhde,plasmasta |  |  | 5117 | 1717 | 77% | name | 100 |  |  |  |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 4171 | reumafaktori,seerumista,paastotilassa␤ |  |  | 579 | 529 | 84% | name | 100 |  |  |  |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum --fasting |
| 4172 | s-adioni | nmol/l | nmol/l | 1321 | 857 | 93% | name+unit+values | 0.38 | [0.9, 1.9, 2.8, 3.7, 4.7, 5.7, 6.8, 8.3, 11] | AF[0.3,10.3] | N[240];A[138];L[9];H[91] |  | S -Androstendioni |  | Serum |  | Androstenedione [Moles/volume] in Serum or Plasma |
| 4173 | s-aldos | pmol/l | pmol/l | 5875 | 4547 | 81% | name+unit+values | 0.78 | [83, 118, 155, 198, 242, 298, 368, 467, 681] | AF[0,520] AM[0,520] MF[0,520] MM[0,520] | N[1512];A[325];H[385] |  | S -Aldosteroni |  | Serum |  | Aldosterone [Moles/volume] in Serum or Plasma |
| 4174 | s-aldos |  |  | 1378 | 1143 | 19% | name+values | 72.79 | [93, 129, 170, 215, 272, 341, 443, 556, 862] | AF[0,520] AM[0,520] MF[,520] | N[403];A[28];H[25] | BELOW 68% | S -Aldosteroni |  | Serum |  | Aldosterone [Moles/volume] in Serum or Plasma |
| 4175 | s-aldos-p | pmol/l | pmol/l | 824 | 707 | 71% | name+unit+values | 0 | [78, 113, 152, 192, 235, 291, 365, 472, 643] | AF[,520] AM[,520] | N[7];A[126];H[14] |  | S -Aldosteroni, pysty |  | Serum | Upright (standing) | Aldosterone [Moles/volume] in Serum or Plasma --upright |
| 4176 | s-prog | nmol/l | nmol/l | 4601 | 3131 | 91% | name+unit+values | 0 | [1.4, 8.1, 20.3, 27.7, 35, 41.3, 49.7, 61.4, 82.8] |  | N[861];A[35] |  | S -Progesteroni |  | Serum |  | Progesterone [Moles/volume] in Serum or Plasma |
| 4177 | s-t3-v | pmol/l | pmol/l | 20430 | 8986 | 92% | name+unit+values | 0 | [3.7, 4, 4.3, 4.5, 4.7, 4.9, 5.1, 5.4, 6] | AF[3.5,6.5] AM[3.5,6.5] MF[3.2,6.5] | N[4448];A[1410];L[151];H[513] |  | S -Trijodityroniini, vapaa |  | Serum | Free or unconjugated | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma |
| 4178 | s-t3-v |  |  | 1716 | 1016 | 8% | name+values | 53.9 | [3.5, 3.8, 4.1, 4.3, 4.5, 4.7, 4.9, 5.2, 6] | AF[3.2,6.5] AM[3.2,6.5] | N[24];A[199];L[28];H[39] | ABOVE 2%, BELOW <1% | S -Trijodityroniini, vapaa |  | Serum | Free or unconjugated | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma |
| 4179 | s-t3-vdi | pmol/l | pmol/l | 576 | 492 | 80% | name+unit+values | 0 | [4.1, 4.5, 4.8, 5, 5.3, 5.5, 5.8, 6.2, 6.9] | AF[3.5,7.5] AM[3.5,7.5] | N[162];A[37];L[7];H[19] |  | S -Trijodityroniini, vapaa, dialyysimenetelmä |  | Serum |  | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma by Dialysis |
| 4180 | s-t4-v | pmol/l | pmol/l | 273104 | 125040 | 96% | name+unit+values | 0 | [11, 12, 12.8, 13, 14, 14.36, 15, 16, 17.4] | AF[10,21] AM[10,21] MF[10,21] MM[10,21] | N[84633];A[1728];L[2965];H[3362] |  | S -Tyroksiini, vapaa |  | Serum | Free or unconjugated | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 4181 | s-t4-v |  |  | 11016 | 8414 | 4% | name | 100 |  | AF[9,19] AM[9,19] | N[8208];A[23];L[79] | BELOW <1% | S -Tyroksiini, vapaa |  | Serum | Free or unconjugated | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 4182 | s-t4-vdi | pmol/l | pmol/l | 1969 | 1406 | 82% | name+unit+values | 0.2 | [9.7, 11, 12, 14, 15, 16, 17, 18, 21] | AF[8,21] AM[8,21] | N[231];A[134];L[8];H[38] |  | S -Tyroksiini, vapaa, dialyysimenetelmä |  | Serum |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma by Dialysis |
| 4183 | s-testo | nmol/l | nmol/l | 96487 | 41948 | 93% | name+unit+values | 0.02 | [1.8, 6.8, 9.1, 11, 13, 14.9, 17, 20, 24.7] | AF[0.4,2] AM[10,38] MF[0.4,2] MM[10,38] | N[26050];A[16355];L[11107];H[1829] |  | S -Testosteroni |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 4184 | s-testo |  |  | 6963 | 4275 | 7% | name | 100 |  | AF[0.4,2] AM[10,38] | N[326];A[1916];L[2091];H[102] | ABOVE 4%, BELOW 59% | S -Testosteroni |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 4185 | s-testo-v | pmol/l | pmol/l | 1396 | 1083 | 75% | name+unit+values | 0 | [12, 20.1, 25.3, 29.5, 34.3, 41.8, 56.2, 121, 214] | AF[2.9,11.8] AM[24.3,104] | N[93];A[253];L[91];H[74] |  | S -Testosteroni, vapaa |  | Serum | Free or unconjugated | Testosterone Free [Moles/volume] in Serum or Plasma |
| 4186 | s-testosteroni | nmol/l | nmol/l | 1119 | 730 | 97% | name+unit+values | 0.18 | [4.7, 7.2, 9.1, 11, 13, 14.7, 17, 20, 24] | AF[0.4,2] AM[10,38] | N[609];A[200];L[141];H[13] |  |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 4187 | s-testosteroni,vapaa,laskettu | pmol/l | pmol/l | 3508 | 2575 | 97% | name+unit+values | 0 | [127, 162, 184, 205, 225, 245, 271, 300, 361] | AF[9,30] AM[220,800] | N[1931];A[165];L[1265];H[19] |  |  |  | Serum |  | Testosterone Free [Moles/volume] in Serum or Plasma by calculation |
| 4188 | s-testosteroni,vapaa,laskettuimmunok | pmol/l | pmol/l | 1557 | 1370 | 99% | name+unit+values | 0 | [133, 165, 186, 202, 219, 237, 260, 293, 340] | AF[9,30] AM[220,800] | N[794];L[755];H[8] |  |  |  | Serum |  | Testosterone Free [Moles/volume] in Serum or Plasma by calculation |
| 4189 | s-testovl | pmol/l | pmol/l | 16124 | 9269 | 87% | name+unit+values | 0.09 | [81, 128, 153, 174, 196, 219, 246, 284, 364] | AF[9,30] AM[155,800] | N[2537];A[2255];L[3081];H[164] |  | S -Testosteroni, vapaa, laskettu |  | Serum |  | Testosterone Free [Moles/volume] in Serum or Plasma by calculation |
| 4190 | s-testovl |  |  | 2320 | 1476 | 13% | name+values | 66.47 | [80, 126, 152, 175, 193, 215, 239, 278, 354] | AF[9,30] AM[155,800] | N[529];A[191];L[149];H[32] | ABOVE 2%, BELOW 1% | S -Testosteroni, vapaa, laskettu |  | Serum |  | Testosterone Free [Moles/volume] in Serum or Plasma by calculation |
| 4191 | s-trigly | mmol/l | mmol/l | 50745 | 40506 | 100% | name+unit+values | 0 | [0.7, 0.8, 0.92, 1.08, 1.2, 1.4, 1.6, 1.9, 2.4] | AF[,2] AM[,2] | N[40336];A[153];H[8415];I[6] |  | S -Triglyseridit |  | Serum |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 4192 | s-tyroksiini,vapaa | pmol/l | pmol/l | 697 | 522 | 99% | name+unit+values | 0.14 | [12, 12.9, 13.55, 14, 14.66, 15.34, 15.93, 16.9, 18.3] | AF[10,21] AM[10,21] | N[674] |  |  |  | Serum |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 4193 | testosteroni,vapaalask | pmol/l | pmol/l | 1066 | 805 | 99% | name+unit+values | 0 | [117, 155, 178, 200, 223, 246, 271, 319, 407] | AM[155,800] | N[880];L[161];H[25] |  |  |  |  |  | Testosterone Free [Moles/volume] in Serum or Plasma by calculation |
| 4194 | testosteroni,vapaalaskettu | pmol/l | pmol/l | 586 | 339 | 85% | name+unit+values | 0 | [112, 153, 180, 205, 229, 259, 292, 351, 449] | AF[9,30] AM[155,800] | N[387];A[175] |  |  |  |  |  | Testosterone Free [Moles/volume] in Serum or Plasma by calculation |
| 4195 | triglyseridit | mmol/l | mmol/l | 26561 | 20123 | 99% | name+unit+values | 0 | [0.7, 0.82, 0.93, 1.06, 1.19, 1.33, 1.52, 1.8, 2.29] | AF[,1.7] AM[,1.7] | N[10028];A[1400];H[2393] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 4196 | triglyseridit(trigly)/lipidit | mmol/l | mmol/l | 2759 | 1792 | 99% | name+unit+values | 0 | [0.66, 0.78, 0.91, 1.06, 1.2, 1.37, 1.61, 1.91, 2.51] | AF[,1.7] AM[,1.7] | N[2005];A[754] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 4197 | triglyseridit(trigly)/lipiditosatutkimus | mmol/l | mmol/l | 1185 | 892 | 100% | name+unit+values | 0 | [0.68, 0.81, 0.94, 1.07, 1.22, 1.39, 1.59, 1.93, 2.5] |  | N[873];A[312] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 4198 | triglyseridit,plasmasta | mmol/l | mmol/l | 1039 | 843 | 99% | name+unit+values | 0 | [0.65, 0.76, 0.87, 1, 1.12, 1.26, 1.44, 1.65, 2.05] | AF[,2] AM[,2] | N[882];A[113] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 4199 | triglyseridit,plasmasta,paastotilassa(fp-trigly) | mmol/l | mmol/l | 3521 | 2434 | 100% | name+unit+values | 0 | [0.62, 0.77, 0.88, 1.01, 1.15, 1.3, 1.5, 1.79, 2.33] | AF[0,1.7] AM[0,1.7] | N[2932];A[589] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 4200 | triglyseriditplasmasta,paastotila | mmol/l | mmol/l | 1584 | 889 | 100% | name+unit+values | 0 | [0.61, 0.73, 0.84, 0.94, 1.07, 1.22, 1.4, 1.66, 2.07] |  | N[1315];A[269] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 4201 | trijodityroniini,vapaa | pmol/l | pmol/l | 591 | 292 | 93% | name+unit+values | 0 | [3.4, 3.8, 4.1, 4.3, 4.5, 4.7, 4.9, 5.4, 5.8] | AF[3.1,6.8] AM[3.1,6.8] | N[102];A[49] |  |  |  |  |  | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma |
| 4202 | troponiinii,plasmasta | ng/l | ng/l | 1051 | 593 | 79% | name+unit+values | 0 | [3, 4, 6, 8, 11, 16, 25, 57, 201] |  | A[219] |  |  |  |  |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 4203 | troponiinit,plasma | ng/l | ng/l | 7126 | 2487 | 91% | name+unit+values | 0 | [7, 9, 12, 15, 19, 25, 36, 55, 107] | AF[0,14] AM[0,14] | A[2501];H[1834] |  |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4204 | troponiinit,plasma |  |  | 747 | 545 | 9% | name | 100 |  | AF[0,14] AM[0,15] |  | BELOW 88% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4205 | troponiinit,plasmasta | ng/l | ng/l | 1601 | 748 | 85% | name+unit+values | 0 | [5, 6, 8, 10, 13, 17, 23, 33, 58] | AF[,15] AM[,15] | N[16];A[27];H[681] |  |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4206 | tyroksiini,vapaa | pmol/l | pmol/l | 808 | 704 | 56% | name+unit+values | 0 | [12.6, 13.7, 14.3, 15, 15.7, 16.3, 17.1, 18, 19.1] | AF[11,22] AM[11,22] | N[761];A[47] |  |  |  |  |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 4207 | tyroksiini,vapaa |  |  | 643 | 224 | 44% | name | 100 |  |  | N[305] |  |  |  |  |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 4208 | tyroksiini,vapaa(t4v) | pmol/l | pmol/l | 782 | 578 | 94% | name+unit+values | 0 | [12.9, 13.6, 14.3, 15, 15.6, 16.2, 17, 18.1, 19.7] | AF[11,22] AM[11,22] | N[748];A[34] |  |  |  |  |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 4209 | uraatti,plasma | umol/l | umol/l | 2339 | 1064 | 99% | name+unit+values | 0 | [220, 258, 286, 310, 337, 361, 391, 425, 479] | AM[230,480] | N[63];A[325];L[48];H[180] |  |  |  |  |  | Urate [Moles/volume] in Serum or Plasma |
| 4210 | uraatti,plasmasta | umol/l | umol/l | 3912 | 1541 | 100% | name+unit+values | 0 | [240, 284, 318, 349, 381, 412, 449, 490, 555] | AF[155,400] AM[230,480] | A[1292];H[52] |  |  |  |  |  | Urate [Moles/volume] in Serum or Plasma |

