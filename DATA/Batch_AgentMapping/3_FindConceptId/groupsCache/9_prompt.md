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
Here is group 9.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3013512 | EKG study | LOINC | TRUE |  | 1.000 | 19,566,170 |
| 1091762 | Alpha 1 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 1092292 | Alpha 2 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 3020019 | EKG impression | LOINC | TRUE |  | 1.000 | 0 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,504,690 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 3,902,940 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 1.000 | 30,130 |
| 3015024 | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | mmol/L | 1.000 | 14,270 |
| 3016701 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mmol/L | 1.000 | 13,640 |
| 3019047 | Glucose [Moles/volume] in Serum or Plasma --2.5 hours post dose glucose | LOINC | TRUE | mmol/L | 0.971 | 0 |
| 3034101 | Glucose [Moles/volume] in Serum or Plasma --2.6 hours post dose glucose | LOINC | TRUE | mmol/L | 0.970 | 0 |
| 3036895 | Glucose [Moles/volume] in Serum or Plasma --1.5 hours post dose glucose | LOINC | TRUE | mmol/L | 0.969 | 0 |
| 3006520 | Glucose [Moles/volume] in Serum or Plasma --2.3 hours post dose glucose | LOINC | TRUE | mmol/L | 0.965 | 0 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.963 | 98,080 |
| 3007619 | Glucose [Moles/volume] in Serum or Plasma --1.6 hours post dose glucose | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 3003912 | Glucose [Moles/volume] in Serum or Plasma --1.3 hours post dose glucose | LOINC | TRUE | mmol/L | 0.962 | 0 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.961 | 0 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.956 | 14,910 |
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
| 3043723 | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.936 | 486,640 |
| 3043747 | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.934 | 489,520 |
| 3023465 | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.933 | 2,355,980 |
| 3015322 | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.922 | 2,246,980 |
| 3005229 | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.919 | 2,244,770 |
| 1091804 | Beta globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.914 | 0 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.911 | 622,780 |
| 3004501 | Glucose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 740,310,710 |
| 3042469 | Glucose [Moles/volume] in Serum or Plasma --pre-meal | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3048522 | Glucose [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 1988791 | Gamma globulin [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.887 | 0 |
| 3005719 | IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.886 | 2,866,830 |
| 3048865 | Glucose [Mass/volume] in Blood --2 hours post dose glucose | LOINC | TRUE | mg/L | 0.886 | 916,580 |
| 46236950 | Fasting glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.885 | 0 |
| 3017589 | Glucose [Moles/volume] in Serum or Plasma --3 hours post dose glucose | LOINC | TRUE | mmol/L | 0.885 | 1,440 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.885 | 0 |
| 3012584 | Beta 2 glycoprotein 1 [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.882 | 0 |
| 3009827 | Alpha-2-Macroglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.882 | 117,980 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 22,960 |
| 3048248 | Gamma 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.880 | 0 |
| 3046681 | Beta 2 globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.879 | 0 |
| 40762876 | Glucose [Moles/volume] in Serum or Plasma --3 PM specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3013201 | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.877 | 409,800 |
| 3005166 | Alpha 1 globulin [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.875 | 55,930 |
| 3045291 | Glucose [Moles/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3031266 | Glucose [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.873 | 794,670 |
| 3026285 | Alpha 1 antitrypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.873 | 522,450 |
| 3049125 | Alpha-1-Microglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.873 | 0 |
| 3010541 | Alpha 2 globulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.871 | 55,520 |
| 3033408 | Glucose [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.871 | 348,250 |
| 3001501 | Glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.871 | 15,729,290 |
| 3000483 | Glucose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.871 | 61,133,820 |
| 46235168 | Fasting glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 3030664 | Beta 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.866 | 12,710 |
| 3021886 | Globulin [Mass/volume] in Serum | LOINC | TRUE | g/L | 0.866 | 12,450,240 |
| 3004451 | EKG impression Narrative | LOINC | TRUE |  | 0.866 | 259,260 |
| 3044821 | Beta 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.863 | 146,840 |
| 3004077 | Glucose [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.862 | 14,238,870 |
| 3009544 | EKG Study overall | LOINC | TRUE |  | 0.861 | 0 |
| 3008877 | Alpha-1-acid glycoprotein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.859 | 0 |
| 3010568 | Globulin [Mass/volume] in Plasma | LOINC | TRUE | g/L | 0.854 | 5,787,200 |
| 3020192 | Gamma globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.851 | 163,820 |
| 1761753 | Glucose [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.850 | 0 |
| 3966401 | Fasting glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.850 | 0 |
| 3026848 | Alpha subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.848 | 10,230 |
| 3021525 | Glucose [Moles/volume] in Capillary blood --2 hours post meal | LOINC | TRUE | mmol/L | 0.845 | 0 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.845 | 1,936,440 |
| 3006893 | Glucose [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.841 | 29,300 |
| 3038962 | Glucose [Mass/volume] in Capillary blood --baseline | LOINC | TRUE | mg/L | 0.840 | 1,660 |
| 3010043 | Alpha 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.833 | 146,640 |
| 648264 | Glucose [Measurement] in Arterial blood | LOINC | FALSE |  | 0.822 | 0 |
| 3010479 | Ambulatory cardiac rhythm monitor (Holter) study | LOINC | TRUE |  | 0.821 | 19,190 |
| 3017703 | Fasting glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.821 | 0 |
| 3019765 | Glucose [Moles/volume] in Serum or Plasma --pre 50 g glucose PO | LOINC | TRUE | mmol/L | 0.818 | 0 |
| 40757388 | Glucose [Moles/volume] in Serum or Plasma --pre dose insulin IV | LOINC | TRUE | mmol/L | 0.812 | 0 |
| 1091284 | Glucose [Moles/volume] in Interstitial fluid | LOINC | TRUE | mmol/L | 0.808 | 0 |
| 3029396 | Erythrocyte agglutination [Presence] in Blood | LOINC | TRUE |  | 0.799 | 477,140 |
| 3029759 | Cold agglutinin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.773 | 15,800 |
| 3020855 | Comparison study [Interpretation] by EKG | LOINC | TRUE |  | 0.773 | 0 |
| 3005548 | EKG Comparison study (narrative) | LOINC | TRUE |  | 0.770 | 0 |
| 3025393 | Cold agglutinin [Presence] in Serum or Plasma by Agglutination | LOINC | TRUE |  | 0.762 | 1,340 |
| 3013792 | Study duration by EKG | LOINC | TRUE |  | 0.759 | 0 |
| 3003981 | EKG Study observation overall (narrative) | LOINC | TRUE |  | 0.755 | 425,600 |
| 3020263 | G Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.753 | 0 |
| 46235184 | Cardiac stress test EKG study Type | LOINC | TRUE |  | 0.747 | 17,430 |
| 3005724 | B Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.747 | 0 |
| 3034776 | A Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.742 | 0 |
| 3003573 | C Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.740 | 4,960 |
| 3020119 | I Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.738 | 0 |
| 42869135 | Cold agglutinin [Presence] in Serum by 28 degree C incubation | LOINC | TRUE |  | 0.737 | 0 |
| 3004182 | Recording duration by EKG | LOINC | TRUE |  | 0.734 | 0 |
| 3027009 | LW Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.731 | 0 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.719 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.704 | 0 |
| 4156045 | ECG finding | SNOMED | TRUE |  | 0.700 | 10,600,600 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 40487877 | 24 hour esophageal pH study | SNOMED | TRUE |  | 0.683 | 0 |
| 4088343 | General ECG appearance | SNOMED | TRUE |  | 0.682 | 0 |
| 3001473 | Type of EKG device | LOINC | TRUE |  | 0.676 | 0 |
| 4065263 | Ambulatory blood pressure recording | SNOMED | TRUE |  | 0.675 | 981,970 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.674 | 0 |
| 3021659 | Heart rate 24 hour | LOINC | TRUE |  | 0.668 | 0 |
| 4194579 | 24 hour blood pressure | SNOMED | TRUE |  | 0.667 | 0 |
| 3016652 | QRS complex [Interpretation] by EKG | LOINC | TRUE |  | 0.662 | 0 |
| 3015845 | QRS complex [Interpretation] Narrative by EKG | LOINC | TRUE |  | 0.657 | 0 |
| 3042945 | Cardiac monitor interpretation Narrative | LOINC | TRUE |  | 0.657 | 0 |
| 1988133 | Cardiac loop monitor study Document | LOINC | TRUE |  | 0.656 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.652 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.647 | 0 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.646 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 4261794 | Electrocardiogram with exercise test | SNOMED | TRUE |  | 0.641 | 220,900 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.609 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 291 | -agglut |  |  | 1534 | 1124 | 100% | name | 100 |  |  | N[693] |  |  |  |  |  | Agglutinins [Presence] |
| 292 | 0hp-gluk | mmol/l | mmol/l | 837 | 614 | 100% | name+unit+values | 0 | [5.3, 5.7, 5.8, 6, 6.2, 6.3, 6.5, 6.7, 7.1] |  | N[793] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 293 | 0mgluk | mmol/l | mmol/l | 2715 | 1831 | 96% | name+unit+values | 0 | [4.5, 4.7, 4.8, 5, 5.1, 5.3, 5.5, 5.9, 6.3] |  | N[556] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 294 | 120mgluk | mmol/l | mmol/l | 1309 | 816 | 98% | name+unit+values | 0 | [4.8, 5.3, 5.7, 6.1, 6.5, 6.8, 7.3, 7.8, 8.8] |  | N[595] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 295 | 120mp-gluk | mmol/l | mmol/l | 508 | 397 | 100% | name+unit+values | 0 | [5, 5.8, 6.3, 6.9, 7.5, 8.4, 9.2, 10.5, 12] |  | N[508] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 296 | 2hgluk | mmol/l | mmol/l | 1465 | 1090 | 93% | name+unit+values | 0 | [4.6, 5.4, 5.9, 6.4, 6.9, 7.6, 8.5, 9.6, 11.4] |  | N[15] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 297 | 60mgluk | mmol/l | mmol/l | 1173 | 708 | 98% | name+unit+values | 0 | [5.5, 6.2, 6.8, 7.2, 7.6, 8.1, 8.6, 9.3, 10.2] |  | N[526] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose |
| 298 | alfa1-glob | g/l | g/l | 2875 | 728 | 90% | name+unit+values | 0 | [1.3, 1.4, 1.5, 1.6, 1.8, 1.9, 2.2, 2.7, 3.1] | AF[1,2] AM[1,2] | N[29];A[516] |  |  |  |  |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma |
| 299 | alfa2-glob | g/l | g/l | 2875 | 727 | 90% | name+unit+values | 0 | [5.5, 6, 6.3, 6.6, 6.9, 7.2, 7.6, 8.1, 8.8] | AF[5,7] AM[5,7] | N[18];A[1194] |  |  |  |  |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma |
| 300 | ap-gluk | mmol/l | mmol/l | 1509 | 778 | 93% | name+unit+values | 0 | [5.1, 5.6, 6, 6.3, 6.8, 7.5, 8.4, 10, 12.6] |  | A[118] |  |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Arterial plasma |
| 301 | beta1-glob | g/l | g/l | 2866 | 719 | 90% | name+unit+values | 0 | [3.4, 3.7, 3.8, 4, 4.2, 4.3, 4.5, 4.8, 5.1] | AF[4,6] AM[4,6] | N[26];A[912] |  |  |  |  |  | Beta 1 globulin [Mass/volume] in Serum or Plasma |
| 302 | beta2-glob | g/l | g/l | 2874 | 727 | 90% | name+unit+values | 0 | [1.7, 1.9, 2, 2.1, 2.3, 2.5, 2.7, 3.1, 3.8] | AF[1,3] AM[1,3] | N[28];A[479] |  |  |  |  |  | Beta 2 globulin [Mass/volume] in Serum or Plasma |
| 303 | cfp-glucos | mmol/l | mmol/l | 1305 | 616 | 98% | name+unit+values | 0 | [5.8, 6.2, 6.6, 6.9, 7.2, 7.6, 8, 8.7, 9.7] | AF[0,6] AM[0,6] | N[191];A[1114] |  |  |  |  |  | Glucose [Moles/volume] in Capillary plasma --fasting |
| 304 | cp-glucos | mmol/l | mmol/l | 3565 | 651 | 82% | name+unit+values | 0 | [5.9, 6.5, 7.2, 7.8, 8.5, 9.3, 10.4, 11.6, 13.4] |  | N[3565] |  |  |  |  |  | Glucose [Moles/volume] in Capillary plasma |
| 305 | cp-glucos |  |  | 793 | 397 | 18% | name | 100 |  |  | N[793] |  |  |  |  |  | Glucose [Moles/volume] in Capillary plasma |
| 306 | cp-gluk | mmol/l | mmol/l | 5060 | 536 | 98% | name+unit+values | 0.02 | [5.6, 6.6, 7.8, 9, 10.4, 12.2, 14.1, 16.2, 19.2] | AF[4,6] AM[4,6] | A[2296];H[309] |  |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Capillary plasma |
| 307 | cp-gluk-hy | mmol/l | mmol/l | 16015 | 1019 | 100% | name+unit+values | 0.04 | [5.3, 6.5, 7.5, 8.5, 9.5, 10.5, 11.8, 13.3, 15.6] | AF[4,11] AM[4,11] MF[4,11] | A[6053] |  |  |  |  |  | Glucose [Moles/volume] in Capillary plasma |
| 308 | cp-gluk-lb | mmol/l | mmol/l | 10492 | 591 | 97% | name+unit+values | 0 | [5, 5.6, 6.2, 6.8, 7.4, 8.4, 9.7, 11.3, 14] | AF[4,11] AM[4,11] | A[2375] |  |  |  |  |  | Glucose [Moles/volume] in Capillary plasma |
| 309 | cp-gluk-po | mmol/l | mmol/l | 2528 | 172 | 100% | name+unit+values | 0 | [4.7, 5.9, 7, 8.2, 9.3, 10.7, 12.2, 14.5, 18.1] | AF[4,11] AM[4,11] | A[1074] |  |  |  |  |  | Glucose [Moles/volume] in Capillary plasma |
| 310 | gamma-glob | g/l | g/l | 2898 | 745 | 90% | name+unit+values | 0 | [2.5, 3.5, 4.8, 6.3, 7.6, 8.9, 10.5, 13, 17.9] | AF[5,11] AM[5,11] | N[29];A[1732] |  |  |  |  |  | Gamma globulin [Mass/volume] in Serum or Plasma |
| 311 | mb-gluk | mmol/l | mmol/l | 2504 | 51 | 96% | name+unit | 0 |  |  |  |  |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Blood |
| 312 | oma-fp-glu |  |  | 538 | 228 | 100% | name+values | 0.37 | [5.2, 5.6, 5.8, 6, 6.2, 6.5, 6.9, 7.3, 8.2] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 313 | oma-fp-gluk |  |  | 1667 | 427 | 100% | name+values | 0.42 | [5.1, 5.4, 5.7, 6, 6.3, 6.6, 7, 7.7, 8.9] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 314 | oma-gluk | mmol/l | mmol/l | 18900 | 3038 | 98% | name+unit+values | 0 | [5.4, 6.1, 6.8, 7.5, 8.3, 9.3, 10.5, 12, 14.6] |  |  |  |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Blood |
| 315 | oma-p-gluk |  |  | 6012 | 1556 | 100% | name+values | 21.32 | [5.4, 5.9, 6.4, 7.1, 7.7, 8.6, 9.6, 11.1, 13.2] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma |
| 316 | p-omagluk | mmol/l | mmol/l | 1464 | 1043 | 11% | name+unit+values | 0 | [5.5, 6, 6.4, 6.8, 7.3, 7.8, 8.5, 9.5, 12] |  |  |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 317 | p-omagluk |  |  | 11398 | 4352 | 89% | name | 100 |  |  |  |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 318 | pt-ekg,tk |  |  | 1990 | 1324 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | EKG study |
| 319 | pt-ekg-12 |  |  | 497331 | 161117 | 100% | name+values | 99.6 | [0, 0, 0, 0, 0, 0, 1, 1, 1] |  | N[25968] |  |  |  | Patient |  | 12 lead EKG panel |
| 320 | pt-ekg-15 |  |  | 2021 | 1595 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 15 lead EKG panel |
| 321 | pt-ekg-24a |  |  | 1020 | 923 | 100% | name | 100 |  |  | N[8] |  |  |  | Patient |  | 24 hour EKG study |
| 322 | pt-ekg-24h |  |  | 2419 | 2278 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 24 hour EKG study |
| 323 | pt-ekg-6tk |  |  | 2466 | 646 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 6 lead EKG panel |
| 324 | pt-ekg-atk |  |  | 112629 | 37352 | 100% | name | 100 |  |  | N[25244] |  |  |  | Patient |  | EKG study |
| 325 | pt-ekg-mon |  |  | 4596 | 2248 | 100% | name | 100 |  |  | N[4590] |  |  |  | Patient |  | Continuous EKG study |
| 326 | pt-ekg-oma |  |  | 91525 | 29994 | 100% | name+values | 99.93 | [0, 0, 0, 0, 0, 0, 1, 1, 1] |  | N[1301] |  |  |  | Patient |  | EKG study |
| 327 | pt-ekg-os |  |  | 1784 | 1165 | 100% | name | 96.19 |  |  |  |  |  |  | Patient |  | EKG study |
| 328 | pt-ekg-pa |  |  | 9285 | 7750 | 100% | name | 100 |  |  | N[169] |  |  |  | Patient | Long-term / prolonged | Ambulatory EKG study |
| 329 | pt-ekg-te |  |  | 549 | 305 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | EKG study |
| 330 | pt-ekg-tk |  |  | 3004 | 2064 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | EKG study |
| 331 | pt-ekg/päi |  |  | 1564 | 991 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | EKG study |
| 332 | pt-ekg/päiv |  |  | 753 | 587 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | EKG study |
| 333 | pt-ekg12os |  |  | 2657 | 1177 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 12 lead EKG panel |
| 334 | pt-ekg15 |  |  | 1636 | 1172 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 15 lead EKG panel |
| 335 | pt-ekghoi |  |  | 14150 | 4665 | 100% | name | 100 |  |  | N[89] |  |  |  | Patient |  | EKG study |
| 336 | pt-ekgkons |  |  | 1232 | 1013 | 100% | name | 100 |  |  | N[24] |  |  |  | Patient |  | EKG impression |
| 337 | s-a1glob | g/l | g/l | 877 | 411 | 98% | name+unit+values | 0 | [1.4, 1.6, 1.7, 1.9, 2.2, 2.5, 2.7, 3, 3.5] |  | A[83] |  |  |  | Serum |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma |
| 338 | s-a2glob | g/l | g/l | 877 | 411 | 98% | name+unit+values | 0 | [5.6, 6, 6.4, 6.7, 7.1, 7.5, 7.8, 8.3, 9.2] |  | A[71] |  |  |  | Serum |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma |
| 339 | s-b1glob | g/l | g/l | 877 | 411 | 98% | name+unit+values | 0 | [3.4, 3.7, 3.9, 4.2, 4.4, 4.6, 4.8, 5.1, 5.6] |  | A[138] |  |  |  | Serum |  | Beta 1 globulin [Mass/volume] in Serum or Plasma |
| 340 | s-b2glob | g/l | g/l | 877 | 411 | 98% | name+unit+values | 0 | [1.9, 2.1, 2.4, 2.7, 2.9, 3.1, 3.5, 4.1, 5.1] |  | A[149] |  |  |  | Serum |  | Beta 2 globulin [Mass/volume] in Serum or Plasma |
| 341 | s-gglobul | g/l | g/l | 877 | 411 | 98% | name+unit+values | 0 | [3.6, 5.2, 6.5, 7.5, 8.4, 9.3, 10.5, 12.3, 16.2] |  | A[407] |  |  |  | Serum |  | Gamma globulin [Mass/volume] in Serum or Plasma |
| 342 | vp-gluk | mmol/l | mmol/l | 10892 | 4604 | 98% | name+unit+values | 0 | [5.3, 5.8, 6.2, 6.6, 7.1, 7.8, 8.7, 10.2, 12.9] | AF[3,10] AM[3,10] MF[3,10] MM[3,10] | A[2282] |  |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Venous plasma |
| 343 | vp-gluk-0h | mmol/l | mmol/l | 715 | 574 | 62% | name+unit+values | 0 | [4.7, 4.9, 5.3, 5.6, 5.9, 6.1, 6.4, 6.8, 7.2] |  | N[574] |  |  |  |  |  | Glucose [Moles/volume] in Venous plasma --baseline |
| 344 | vp-gluk-2h | mmol/l | mmol/l | 710 | 569 | 62% | name+unit+values | 0 | [5, 5.6, 6, 6.6, 7.2, 8, 8.7, 10.1, 12.5] |  | N[574] |  |  |  |  |  | Glucose [Moles/volume] in Venous plasma --2 hours post dose glucose |

