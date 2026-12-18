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
Here is group 1156.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3003694 | ABO and Rh group [Type] in Blood | LOINC | TRUE |  | 1.000 | 22,778,540 |
| 3025941 | Bacteria identified in Stool by Culture | LOINC | TRUE |  | 1.000 | 307,380 |
| 3016701 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mmol/L | 1.000 | 13,640 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 1.000 | 15,315,560 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3030467 | Casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 1.000 | 211,150 |
| 3040711 | Drugs identified in Urine | LOINC | TRUE |  | 1.000 | 700,180 |
| 3049056 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.978 | 12,020 |
| 43054952 | inv(16)(p13.1;q22.1)(MYH11,CBFB) fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.978 | 0 |
| 3019047 | Glucose [Moles/volume] in Serum or Plasma --2.5 hours post dose glucose | LOINC | TRUE | mmol/L | 0.971 | 0 |
| 3034101 | Glucose [Moles/volume] in Serum or Plasma --2.6 hours post dose glucose | LOINC | TRUE | mmol/L | 0.970 | 0 |
| 42868452 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.969 | 0 |
| 1001873 | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.968 | 0 |
| 3041559 | t(9;22)(q34.1;q11)(ABL1,BCR) b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.966 | 25,960 |
| 3006520 | Glucose [Moles/volume] in Serum or Plasma --2.3 hours post dose glucose | LOINC | TRUE | mmol/L | 0.965 | 0 |
| 3039381 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.962 | 25,960 |
| 3042391 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.959 | 28,840 |
| 42529041 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | 1 | 0.958 | 0 |
| 40758277 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.955 | 11,600 |
| 3012413 | Glucose [Moles/volume] in Serum or Plasma --2 hours post meal | LOINC | TRUE | mmol/L | 0.955 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.955 | 0 |
| 3015024 | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | mmol/L | 0.949 | 14,270 |
| 40757389 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose insulin IV | LOINC | TRUE | mmol/L | 0.948 | 0 |
| 3009154 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 100 g glucose PO | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 3026300 | Glucose [Mass/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mg/L | 0.947 | 435,380 |
| 3017538 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 75 g glucose PO | LOINC | TRUE | mmol/L | 0.946 | 17,160 |
| 3029271 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.945 | 3,090 |
| 40771901 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript/control transcript (International Scale) [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.941 | 41,100 |
| 3039156 | BRAF gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.936 | 5,490 |
| 43054953 | inv(16)(p13.1;q22.1)(MYH11,CBFB) fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.935 | 0 |
| 3032172 | Bacteria [Presence] in Urine by Automated | LOINC | TRUE |  | 0.925 | 2,897,760 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.920 | 35,200 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.920 | 1,504,690 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.919 | 3,040,140 |
| 646099 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Specimen by Molecular genetics method | LOINC | FALSE |  | 0.917 | 0 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3023470 | Bacteria # 2 identified in Stool by Culture | LOINC | TRUE |  | 0.913 | 0 |
| 40761064 | DPYD2A gene targeted mutation analysis [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.912 | 0 |
| 3045874 | Casts [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.911 | 221,840 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.911 | 622,780 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 1092116 | Bacteria DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3002529 | ABO group [Type] in Blood | LOINC | TRUE |  | 0.910 | 5,546,280 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3046498 | JAK2 gene p.Val617Phe [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.907 | 57,540 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 3031040 | Bacteria [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.903 | 2,363,030 |
| 3042469 | Glucose [Moles/volume] in Serum or Plasma --pre-meal | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3003776 | Bacteria # 4 identified in Stool by Culture | LOINC | TRUE |  | 0.899 | 0 |
| 3000521 | Bacteria # 3 identified in Stool by Culture | LOINC | TRUE |  | 0.896 | 0 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.895 | 30,130 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 3000455 | Bacteria identified in Stool by Anaerobe culture | LOINC | TRUE |  | 0.894 | 0 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 44816901 | inv(16)(p13.1;q22.1)(MYH11,CBFB) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.893 | 0 |
| 3002687 | Bacteria # 5 identified in Stool by Culture | LOINC | TRUE |  | 0.893 | 0 |
| 3001028 | Bacteria # 6 identified in Stool by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3011288 | Drugs identified in Urine by Screen method Nominal | LOINC | TRUE |  | 0.891 | 817,190 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 3048522 | Glucose [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 42868509 | Bacteroides fragilis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 43054967 | JAK2 gene p.Val617Phe [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.886 | 1,260 |
| 46236950 | Fasting glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.885 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.885 | 421,865,550 |
| 3001499 | ABO and Rh group [Type] in Capillary blood | LOINC | TRUE |  | 0.885 | 0 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.885 | 0 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 37020081 | Noninvasive prenatal fetal aneuploidy and microdeletion panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.881 | 0 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.878 | 410,617,930 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 0.876 | 85,160 |
| 36659909 | DPYD gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.875 | 0 |
| 42868504 | Streptococcus sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.875 | 17,280 |
| 42868507 | Staphylococcus haemolyticus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 1092178 | Bacteria [Presence] in Urine by Computer assisted method | LOINC | TRUE |  | 0.874 | 0 |
| 3038346 | JAK2 gene.p.Val617Phe mutant/Normal in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.871 | 9,670 |
| 42868508 | Klebsiella oxytoca DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.870 | 17,460 |
| 46236733 | Noninvasive prenatal fetal 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.869 | 0 |
| 3045765 | ABO and Rh group [Type] in Cord blood | LOINC | TRUE |  | 0.868 | 1,708,890 |
| 3028923 | Bacteria [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.868 | 6,735,360 |
| 21491346 | Pathologic casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.867 | 0 |
| 1259496 | DPYD gene.c.2846A>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.866 | 0 |
| 42868630 | inv(16)(p13.1;q22.1)(MYH11,CBFB) fusion transcript/control transcript [Log Number Ratio] in Blood or Tissue | LOINC | TRUE | 1 | 0.866 | 0 |
| 3013221 | ABO and Rh group [Type] in Blood from Newborn | LOINC | TRUE |  | 0.865 | 5,180 |
| 37020771 | Gram negative bacteria DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.863 | 0 |
| 3964632 | inv(16)(p13.1;q22.1)(MYH11,CBFB) fusion transcript in Blood or Marrow by Molecular genetics method | LOINC | TRUE |  | 0.862 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3004607 | ABO and Rh group [Type] in Blood from Donor | LOINC | TRUE |  | 0.860 | 255,940 |
| 43533989 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free DNA | LOINC | TRUE |  | 0.860 | 11,590 |
| 1091265 | DPYD gene.c.1236G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.859 | 0 |
| 3042515 | Neisseria meningitidis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.858 | 6,820 |
| 1259589 | DPYD gene.c.1905+1G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.856 | 0 |
| 42868762 | inv(16)(p13.1;q22.1)(MYH11,CBFB) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.856 | 0 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 0.854 | 12,736,890 |
| 3038222 | Protein Fractions [Interpretation] in Serum or Plasma by Immunofixation | LOINC | TRUE |  | 0.854 | 300,300 |
| 1259735 | BRAF gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.854 | 0 |
| 43054951 | t(8;21)(q22;q22.3)(RUNX1T1,RUNX1) fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.854 | 0 |
| 1259714 | DPYD gene.c.1679T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.854 | 0 |
| 46236732 | Noninvasive prenatal fetal 13 and 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.854 | 3,640 |
| 1001625 | Gram positive bacteria DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.854 | 0 |
| 3042009 | Drugs identified in Urine by Confirmatory method | LOINC | TRUE |  | 0.854 | 340,180 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 3019415 | Bacteria identified in Food by Culture | LOINC | TRUE |  | 0.853 | 0 |
| 3000437 | ABO and Rh group [Type] in Blood from Blood product unit | LOINC | TRUE |  | 0.852 | 11,700 |
| 36305353 | Listeria monocytogenes DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.852 | 0 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3034672 | Mycoplasma hominis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.851 | 34,810 |
| 3014444 | EGFR gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.850 | 25,540 |
| 40761516 | BRAF gene p.Val600Glu [Presence] in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.848 | 9,250 |
| 42529039 | t(15;17)(q24.1;q21.1)(PML,RARA) fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.847 | 2,490 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 1176428 | BRAF gene p.Val600Lys [Presence] in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.844 | 0 |
| 3031434 | Drugs identified in Body fluid | LOINC | TRUE |  | 0.844 | 0 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.843 | 34,440 |
| 40758430 | JAK2 gene exon 13 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.843 | 11,900 |
| 36303968 | JAK2 gene.p.Val617Phe mutant/Normal in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.842 | 0 |
| 3045219 | Protein Fractions [Interpretation] in Specimen by Immunofixation | LOINC | TRUE |  | 0.842 | 36,160 |
| 3048870 | JAK2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.841 | 82,490 |
| 648345 | JAK2 gene.p.Val617Phe mutant/Normal in Specimen by Molecular genetics method | LOINC | FALSE |  | 0.841 | 0 |
| 21494670 | JAK2 gene exon 14 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.840 | 0 |
| 3030981 | Hyaline casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.840 | 813,770 |
| 3040827 | Bacteria identified in Anal by Culture | LOINC | TRUE |  | 0.839 | 32,680 |
| 40758429 | JAK2 gene exon 12 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.839 | 21,690 |
| 40757548 | ABO and Rh group [Type] in Blood from Fetus | LOINC | TRUE |  | 0.837 | 0 |
| 43054955 | t(15;17)(q24.1;q21.1)(PML,RARA) bcr1 fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.836 | 0 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.833 | 125,016,930 |
| 3040799 | Casts [Presence] in Urine by Automated | LOINC | TRUE |  | 0.830 | 31,820 |
| 3041694 | Casts type not specified [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.828 | 0 |
| 1616707 | BRAF gene V600 mutations [Identifier] in Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.828 | 0 |
| 3039049 | Pharmacogenetic DNA analysis panel | LOINC | TRUE |  | 0.828 | 1,650 |
| 3026687 | IgG [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.826 | 9,580 |
| 36304419 | Bacteria [Presence] in Urine | LOINC | TRUE |  | 0.825 | 560,830 |
| 3049410 | CYP2D6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.824 | 2,060 |
| 3050745 | Protein Fractions [Interpretation] in Serum or Plasma by Immunofixation Narrative | LOINC | TRUE |  | 0.823 | 47,310 |
| 21494669 | JAK2 gene exon 12 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.823 | 18,000 |
| 40758370 | HBB gene c.19G>A [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.822 | 0 |
| 1259665 | DPYD gene.c.2846A>T [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.820 | 0 |
| 1617363 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.819 | 0 |
| 40758369 | HBB gene c.251G>A [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.818 | 0 |
| 3050441 | Protein Fractions [Interpretation] in Specimen by Immunofixation Narrative | LOINC | TRUE |  | 0.818 | 9,000 |
| 1469831 | Hyaline casts [#/volume] in Urine sediment by Automated count | LOINC | TRUE | 10*6/L | 0.817 | 0 |
| 3037756 | Immunofixation for Serum or Plasma | LOINC | TRUE |  | 0.817 | 441,910 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.817 | 0 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.816 | 7,160 |
| 3051710 | Genetic variant allelic state [Type] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.815 | 0 |
| 1259630 | DPYD gene.c.1679T>G [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.815 | 0 |
| 1761772 | Urinary tract pathogens panel - Urine by Culture | LOINC | TRUE |  | 0.814 | 0 |
| 3009762 | IgM [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.814 | 10,130 |
| 36203273 | Bacterial identification and susceptibility panel - Isolate | LOINC | TRUE |  | 0.813 | 0 |
| 40758377 | HBB gene c.79G>A [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.813 | 0 |
| 40758885 | EGFR gene exon 19 deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.813 | 2,430 |
| 3052992 | Immunofixation for Serum or Plasma Narrative | LOINC | TRUE |  | 0.812 | 39,130 |
| 1469857 | Drugs identified in Urine by Screen method Narrative | LOINC | TRUE |  | 0.812 | 0 |
| 3041130 | Mixed cellular casts [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.812 | 0 |
| 21491345 | Pathologic casts [#/area] in Urine by Automated count | LOINC | TRUE | /[HPF] | 0.812 | 0 |
| 1002240 | ABO and Rh group [Type] in Blood--during infancy | LOINC | TRUE |  | 0.812 | 0 |
| 46236098 | ABO and Rh group [Type] in Blood by Confirmatory method | LOINC | TRUE |  | 0.811 | 221,070 |
| 40758372 | HBB gene c.364G>C [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.811 | 0 |
| 3040501 | WBC casts [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.811 | 0 |
| 40758366 | HBA2 gene c.427T>C [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.810 | 0 |
| 40758376 | HBA1 gene c.223G>C [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.809 | 0 |
| 40758375 | HBA2 gene c.84G>C [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.809 | 0 |
| 40767142 | KIR3DP1 gene full variant [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.808 | 0 |
| 40758374 | HBB gene c.220G>A [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.807 | 0 |
| 3040042 | pH of 4 hour Urine | LOINC | TRUE | [pH] | 0.804 | 0 |
| 1092182 | Bacteria [Presence] in Urine sediment by Microscopy | LOINC | TRUE |  | 0.802 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 3023764 | Bacteria identified in Specimen by Respiratory culture | LOINC | TRUE |  | 0.800 | 1,460,670 |
| 4309124 | Serum immunofixation | SNOMED | TRUE |  | 0.799 | 11,300 |
| 40761583 | BRAF gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.799 | 3,380 |
| 40757581 | CYP2C9 and VKORC1 panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.798 | 0 |
| 3046976 | DPYD gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.798 | 4,060 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.798 | 1,859,200 |
| 3964908 | in Blood or Tissue by FISH | LOINC | TRUE |  | 0.798 | 0 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.797 | 1,300 |
| 46257465 | Fetal chromosomal aneuploidy (eg, trisomy 21, monosomy X) genomic sequence analysis panel, circulating cell-free fetal DNA in maternal blood, must include analysis of chromosomes 13, 18, and 21 | CPT4 | TRUE |  | 0.796 | 1,998,680 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.796 | 4,841,100 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.796 | 0 |
| 3020508 | IgA [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.795 | 8,060 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.794 | 0 |
| 40758891 | EGFR gene exon 20 insertion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.794 | 2,430 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 43534060 | CYP2D6 gene and CYP2C19 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.792 | 0 |
| 1988166 | Bacteria [Presence] in Body fluid by Automated | LOINC | TRUE |  | 0.790 | 0 |
| 1617152 | Noninvasive prenatal fetal aneuploidy and 22q11.2 deletion panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.790 | 0 |
| 40758887 | EGFR gene c.2573T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.790 | 2,430 |
| 3045560 | Bacteria # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.790 | 191,810 |
| 46235711 | KRAS gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.789 | 0 |
| 3048514 | TGFBR1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.789 | 0 |
| 3011298 | Bacteria identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.789 | 565,670 |
| 46235160 | Noninvasive prenatal fetal aneuploidy and microdeletion panel based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific circulating cell free (ccf) DNA | LOINC | TRUE |  | 0.788 | 0 |
| 21493179 | Pharmacogenomics result panel | LOINC | TRUE |  | 0.788 | 0 |
| 3043867 | Bacteria # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.787 | 0 |
| 3045058 | Bacteria # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.787 | 149,150 |
| 42528767 | Chromosome painting analysis in Blood or Tissue by FISH | LOINC | TRUE |  | 0.787 | 0 |
| 645382 | Bacteria [Measurement] in Urine | LOINC | FALSE |  | 0.787 | 0 |
| 1259464 | KRAS Somatic mutation analysis in Tumor by Molecular genetics method | LOINC | TRUE |  | 0.786 | 0 |
| 3015501 | pH of 24 hour Urine | LOINC | TRUE | [pH] | 0.786 | 81,270 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.786 | 4,420 |
| 40758886 | EGFR gene c.2156G>C+2155G>A+2155G>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.786 | 0 |
| 3046647 | Bacteria # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.785 | 119,400 |
| 40758888 | EGFR gene c.2582T>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.785 | 2,430 |
| 3048498 | TGFBR2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.785 | 0 |
| 21492686 | Pharmacogenomic analysis basic associated observations panel - Blood or Tissue | LOINC | TRUE |  | 0.783 | 0 |
| 3043578 | Bacteria # 5 identified in Specimen by Culture | LOINC | TRUE |  | 0.783 | 108,580 |
| 3009224 | EGFR gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.783 | 7,700 |
| 21493868 | CYP3A4 and CYP3A5 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.782 | 0 |
| 1989010 | Bacilliform bacteria [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.782 | 0 |
| 42529180 | BRAF gene [VCF] in Cancer specimen by Sequencing | LOINC | TRUE |  | 0.781 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 3012534 | Drugs identified in Specimen by Screen method | LOINC | TRUE |  | 0.780 | 80,280 |
| 40761501 | Specimen pH acceptable of Urine | LOINC | TRUE |  | 0.780 | 150,700 |
| 46236725 | Fetal Chromosome 21 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.779 | 0 |
| 759469 | Fetal aneuploidy (trisomy 21, 18, and 13) DNA sequence analysis of selected regions using maternal plasma without fetal fraction cutoff, algorithm reported as a risk score for each trisomy (Deprecated) | CPT4 | TRUE |  | 0.779 | 0 |
| 3053322 | Second trimester quad maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.778 | 4,920 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 0.777 | 49,285,820 |
| 3040007 | pH of 2 hour Urine | LOINC | TRUE | [pH] | 0.775 | 0 |
| 3051704 | Genechip kit panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.773 | 0 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.769 | 2,700 |
| 3034157 | Drugs identified in Blood by Screen method Nominal | LOINC | TRUE |  | 0.767 | 306,530 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3035709 | Drugs identified in Stool by Screen method | LOINC | TRUE |  | 0.765 | 0 |
| 1002327 | Warfarin response genotype panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.765 | 0 |
| 3043937 | Drugs identified in Specimen by Confirmatory method | LOINC | TRUE |  | 0.764 | 1,700 |
| 37399125 | Cytogenetic study | SNOMED | TRUE |  | 0.762 | 0 |
| 3043079 | Bacterial Ag panel - Urine | LOINC | TRUE |  | 0.761 | 0 |
| 36659869 | Psychotropic medication pharmacogenomic analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.760 | 0 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.760 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.755 | 44,370 |
| 3966320 | B-cell lymphoma chromosome analysis in Tissue by FISH | LOINC | TRUE |  | 0.753 | 0 |
| 4014502 | Bacterial culture, urine, with organism identification | SNOMED | TRUE |  | 0.749 | 29,299,330 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.746 | 0 |
| 4339098 | Special blood coagulation test, explain by report | SNOMED | TRUE |  | 0.745 | 0 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.744 | 46,470 |
| 3033521 | Obstetric 1996 panel - Serum and Blood | LOINC | TRUE |  | 0.744 | 11,350 |
| 4055298 | Urine pH test | SNOMED | TRUE |  | 0.742 | 6,066,250 |
| 1259947 | Bacteria Identification and Susceptibility in Positive blood culture Document | LOINC | TRUE |  | 0.738 | 0 |
| 4205241 | Identification of microorganisms in urine culture | SNOMED | TRUE |  | 0.736 | 0 |
| 36660133 | Platelet aggregation [Interpretation] in Platelet rich plasma | LOINC | TRUE |  | 0.736 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3015418 | Coagulation factor VIII [Interpretation] in Specimen | LOINC | TRUE |  | 0.734 | 0 |
| 3020174 | Platelet aggregation [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.731 | 15,580 |
| 40765108 | Chromosome analysis panel by FISH | LOINC | TRUE |  | 0.730 | 86,190 |
| 40762358 | Karyotype [Identifier] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.729 | 0 |
| 1552284 | Drug metabolism (eg, pharmacogenomics) genomic sequence analysis panel, must include testing of at least 6 genes, including CYP2C19, CYP2D6, and CYP2D6 duplication/deletion analysis | CPT4 | TRUE |  | 0.728 | 7,960 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.724 | 0 |
| 3022519 | Antithrombin [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.722 | 5,430 |
| 3008766 | Fibrinogen [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.718 | 0 |
| 21494992 | Neurological assessment [Interpretation] | LOINC | TRUE |  | 0.718 | 0 |
| 3052985 | von Willebrand evaluation [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.714 | 2,920 |
| 36303842 | Chromosome X and Y aneuploidy in Blood or Tissue by FISH | LOINC | TRUE |  | 0.709 | 0 |
| 3032741 | Microdeletion syndromes in Blood or Tissue by FISH | LOINC | TRUE |  | 0.706 | 0 |
| 3014391 | Thrombin time [Interpretation] in Blood | LOINC | TRUE |  | 0.704 | 2,290 |
| 3005246 | Coagulation factor Intrinsic Factor [Interpretation] in Platelet poor plasma Narrative | LOINC | TRUE |  | 0.700 | 5,220 |
| 1617658 | Protocol used for examination of sentinel lymph nodes | LOINC | TRUE |  | 0.699 | 0 |
| 46235180 | Neurology study | LOINC | TRUE |  | 0.698 | 0 |
| 40758283 | Biotinidase panel - Serum or Plasma | LOINC | TRUE |  | 0.698 | 0 |
| 648829 | Chronic eosinophilia chromosome analysis in Blood or Tissue by FISH | LOINC | FALSE |  | 0.698 | 0 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.698 | 0 |
| 3050726 | Alpha-1-Fetoprotein panel - Serum or Plasma | LOINC | TRUE |  | 0.697 | 2,600 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.696 | 0 |
| 3032411 | Platelet function (closure time) [Interpretation] in Blood Narrative | LOINC | TRUE |  | 0.696 | 6,980 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 36768184 | Sentinel Lymph Nodes | Cancer Modifier | TRUE |  | 0.675 | 0 |
| 37470991 | Length of largest metastatic neoplasm in sentinel lymph node in excised specimen | SNOMED | FALSE |  | 0.647 | 0 |
| 36203178 | Sentinel lymph nodes examined [#] in Cancer specimen by Light microscopy | LOINC | TRUE | 1 | 0.643 | 0 |
| 37019862 | Sentinel lymph nodes with metastasis [#] in Cancer specimen | LOINC | TRUE | 1 | 0.642 | 0 |
| 40479389 | Number of sentinel lymph nodes examined by microscopy in excised tissue specimen | SNOMED | TRUE |  | 0.638 | 0 |
| 36768216 | Dimension of Largest Tumor Deposit in Sentinel Lymph Node | Cancer Modifier | TRUE |  | 0.633 | 0 |
| 1075774 | Number of sentinel lymph nodes containing isolated metastatic neoplastic cells in excised specimen | SNOMED | TRUE |  | 0.627 | 0 |
| 37167459 | Number of sentinel lymph nodes containing metastatic neoplasm in excised specimen | SNOMED | TRUE |  | 0.625 | 0 |
| 4210176 | Neuromuscular junction testing | SNOMED | TRUE |  | 0.623 | 0 |
| 40768795 | Lymph node Pathology biopsy report | LOINC | TRUE |  | 0.621 | 0 |
| 40768792 | Brain Pathology biopsy report | LOINC | TRUE |  | 0.610 | 0 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.582 | 0 |
| 3020855 | Comparison study [Interpretation] by EKG | LOINC | TRUE |  | 0.574 | 0 |
| 21491904 | Overall study interpretation Left retina by EOG | LOINC | TRUE |  | 0.572 | 0 |
| 21491925 | Overall study interpretation Left retina by ERG | LOINC | TRUE |  | 0.567 | 0 |
| 21491903 | Overall study interpretation Right retina by EOG | LOINC | TRUE |  | 0.567 | 0 |
| 46235082 | Evoked potential study | LOINC | TRUE |  | 0.566 | 0 |
| 43530787 | Microscopic cytologic examination of specimen from nervous system | SNOMED | TRUE |  | 0.566 | 0 |
| 4154954 | Neurological test finding | SNOMED | TRUE |  | 0.557 | 0 |
| 21491924 | Overall study interpretation Right retina by ERG | LOINC | TRUE |  | 0.552 | 0 |
| 35226096 | Metastasis to central nervous system | Cancer Modifier | TRUE |  | 0.544 | 439,820 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.535 | 0 |
| 3022076 | Physical findings of Nervous system | LOINC | TRUE |  | 0.521 | 0 |
| 43531312 | Microscopic cytologic examination of smear of specimen from nervous system prepared using Papanicolaou technique | SNOMED | TRUE |  | 0.515 | 0 |
| 3009087 | Physical findings of Nervous system Narrative | LOINC | TRUE |  | 0.514 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6848 | -tunnetundna-variantintutkimusverestä |  |  | 170 | 169 | 100% | name | 100 |  |  | N[10] |  |  |  |  |  | Known genetic variant [Presence] in Blood by Molecular genetics method |
| 6849 | b-bakteeri,jatkotutkimus,nho |  |  | 381 | 309 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Bacteria DNA [Presence] in Blood by NAA with probe detection |
| 6850 | b-bcr-qr | form | form | 159 | 23 | 9% | name+unit | 100 |  |  |  |  | B -BCR-ABL1 -geenien fuusio-RNA: t(9:22), (kvant) |  | Blood |  | t(9;22)(ABL1,BCR) fusion transcript/control transcript [Ratio] in Blood by Molecular genetics method |
| 6851 | b-bcr-qr |  |  | 1649 | 298 | 91% | name | 100 |  |  | N[30];A[31] |  | B -BCR-ABL1 -geenien fuusio-RNA: t(9:22), (kvant) |  | Blood |  | t(9;22)(ABL1,BCR) fusion transcript/control transcript [Ratio] in Blood by Molecular genetics method |
| 6852 | b-bcr/abl-geeninfuusio-rnakr.myel.leukemiassa |  |  | 111 | 20 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | t(9;22)(ABL1,BCR) fusion transcript/control transcript [Ratio] in Blood by Molecular genetics method |
| 6853 | b-bcr/abl-geeninfuusio-rnakroonisessamyelooisessaleukemiassa |  |  | 121 | 18 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | t(9;22)(ABL1,BCR) fusion transcript/control transcript [Ratio] in Blood by Molecular genetics method |
| 6854 | b-dpyd-geeninvarianttientutkimus |  |  | 132 | 126 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | DPYD gene targeted variant analysis in Blood by Molecular genetics method |
| 6855 | b-farmakogeneettinenlaajatestipaneeli,dna-tutkimus,verestä |  |  | 117 | 107 | 100% | name | 100 |  |  | N[21] |  |  |  | Blood |  | Pharmacogenomics panel - Blood by Molecular genetics method |
| 6856 | b-jak2-d | form | form | 139 | 138 | 2% | name+unit | 100 |  |  |  |  | B -JAK2-geenin mutaatio, DNA-tutkimus |  | Blood | DNA test | JAK2 gene mutation [Presence] in Blood by Molecular genetics method |
| 6857 | b-jak2-d |  |  | 5978 | 5608 | 98% | name | 100 |  |  | N[809];A[7] | POS 2%, NEG 12% | B -JAK2-geenin mutaatio, DNA-tutkimus |  | Blood | DNA test | JAK2 gene mutation [Presence] in Blood by Molecular genetics method |
| 6858 | b-jak2-geeninmutaatio,dna-tutkimus |  |  | 269 | 222 | 100% | name | 100 |  |  |  | NEG 3% |  |  | Blood |  | JAK2 gene mutation [Presence] in Blood by Molecular genetics method |
| 6859 | b-jak2-geeninmutaatioanalyysi |  |  | 135 | 121 | 100% | name | 100 |  |  |  | POS 4%, NEG 54% |  |  | Blood |  | JAK2 gene mutation [Presence] in Blood by Molecular genetics method |
| 6860 | bakteeri,värjäys(sisältyytutkimukseen3491) |  |  | 321 | 196 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Specimen by Gram stain |
| 6861 | bakteerit,virtsasta,uf5000 |  |  | 139 | 121 | 100% | name | 100 |  |  | N[32];A[14] | NEG 78% |  |  |  |  | Bacteria [Presence] in Urine by Automated count |
| 6862 | bm-bcr-qr |  |  | 156 | 39 | 100% | name | 100 |  |  | N[12] |  | Bm-BCR-ABL1 -geenien fuusio-RNA: t(9:22), (kvant) |  | Bone marrow |  | t(9;22)(ABL1,BCR) fusion transcript/control transcript [Ratio] in Bone marrow by Molecular genetics method |
| 6863 | bm-cbfb-qr |  |  | 105 | 8 | 100% | name | 100 |  |  |  |  | Bm-CBFB/MYH11 -geenien fuusio-RNA inv(16) luuytimestä (kvant) |  | Bone marrow |  | inv(16)(MYH11,CBFB) fusion transcript/control transcript [Ratio] in Bone marrow by Molecular genetics method |
| 6864 | cn-pad |  |  | 165 | 157 | 100% | name | 100 |  |  | N[41] |  | Cn-Keskushermoston erillinen neuropatologinen tutkimus, obduktionäyte |  | Central nervous system |  | Neuropathology study in Central nervous system |
| 6865 | dpyd-geeninnukleotidivariaatiot,dna-tutkimus |  |  | 407 | 375 | 100% | name | 100 |  |  |  |  |  |  |  |  | DPYD gene targeted variant analysis in Blood or Tissue by Molecular genetics method |
| 6866 | dpyd-geeninvarianttientutkimus |  |  | 211 | 171 | 100% | name | 100 |  |  |  |  |  |  |  |  | DPYD gene targeted variant analysis in Blood or Tissue by Molecular genetics method |
| 6867 | e-veriryhmä,abojarh(veripalvelunerikoistutkimukset) |  |  | 376 | 254 | 100% | name | 100 |  |  |  |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 6868 | f-bakteeri,ulosteenpatogeenienosoitus |  |  | 151 | 122 | 100% | name | 100 |  |  |  | NEG 52% |  |  | Feces |  | Bacteria identified in Stool by Culture |
| 6869 | farmakogeneettinenlaajatestipaneeli |  |  | 167 | 167 | 100% | name | 100 |  |  | N[104] |  |  |  |  |  | Pharmacogenomics panel by Molecular genetics method |
| 6870 | farmakogeneettinenlaajatestipaneeli,dna-tutkimusverestä |  |  | 265 | 207 | 100% | name | 100 |  |  | N[59] |  |  |  |  |  | Pharmacogenomics panel - Blood by Molecular genetics method |
| 6871 | farmakogeneettinenpaneeli,dna-tutkimusverestä |  |  | 481 | 465 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pharmacogenomics panel - Blood by Molecular genetics method |
| 6872 | farmakogeneettinenpaneelitutkimus |  |  | 366 | 361 | 100% | name | 100 |  |  | N[69] |  |  |  |  |  | Pharmacogenomics panel by Molecular genetics method |
| 6873 | fp-gluk0,osatutk. |  |  | 157 | 128 | 100% | name+values | 0.64 | [4.6, 4.8, 5, 5.2, 5.4, 5.7, 6, 6.3, 6.8] |  | N[157] |  |  |  | Fasting plasma |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 6874 | immunofiksaatio,seerumista |  |  | 206 | 125 | 100% | name | 100 |  |  |  |  |  |  |  |  | Immunofixation [Interpretation] in Serum |
| 6875 | immunofiksaatiotutkimus,seerumi |  |  | 150 | 88 | 100% | name | 100 |  |  |  |  |  |  |  |  | Immunofixation [Interpretation] in Serum |
| 6876 | jak2-geeninmutaatioanalyysi,verestä |  |  | 121 | 110 | 100% | name | 100 |  |  | N[13] | NEG 14% |  |  |  |  | JAK2 gene mutation [Presence] in Blood by Molecular genetics method |
| 6877 | kalium,verikaasuosatutk. | mmol/l | mmol/l | 284 | 118 | 94% | name+unit+values | 0 | [3.6, 3.8, 3.9, 4.1, 4.2, 4.3, 4.5, 4.8, 5.1] |  | A[61] |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 6878 | kemianerikoistutkimukset |  |  | 130 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6879 | laajasemikvantitatiivinenhuume-jalääkeainetutkimus,virtsasta |  |  | 150 | 43 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drugs identified in Urine |
| 6880 | lausunto,hemostaasi-jatrombosyyttitutkimukset |  |  | 337 | 295 | 100% | name | 100 |  |  | N[17] |  |  |  |  |  | Coagulation and platelet study [Interpretation] in Blood |
| 6881 | likvorivaraputki |  |  | 185 | 93 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6882 | lisälausuntotutkimukselle |  |  | 465 | 356 | 100% | name | 100 |  |  | A[230] |  |  |  |  |  |  |
| 6883 | mikrobiologianerikoistutkimuk |  |  | 139 | 112 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6884 | natrium,verikaasuosatutk. | mmol/l | mmol/l | 286 | 118 | 95% | name+unit+values | 0 | [134, 135, 137, 138, 139, 139, 140, 141, 143] |  | A[85] |  |  |  |  |  | Sodium [Moles/volume] in Blood |
| 6885 | neuvola1,äitiysneuvolatutkimukset |  |  | 414 | 338 | 100% | name | 100 |  |  | N[108] |  |  |  |  |  | Prenatal screening panel - Serum or Blood |
| 6886 | non-invasiivinenprenataalitutkimus,seulonta |  |  | 380 | 332 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fetal chromosomal aneuploidy panel - Maternal Plasma by Sequencing |
| 6887 | p-gluk120,osatutk. |  |  | 157 | 128 | 100% | name+values | 1.91 | [5, 5.6, 6, 6.3, 6.9, 7.3, 8, 9.1, 10.5] |  | N[157] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 6888 | pt-konsn-1 |  |  | 125 | 81 | 100% | name | 100 |  |  | N[8] |  | Pt-Lausunto neurofysiologisesta tutkimuksesta, tavallinen |  | Patient |  | Neurophysiology study [Interpretation] |
| 6889 | pt-lausuntoneurofysiologisestatutkimuksesta,hälytysindikaatiot |  |  | 185 | 129 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Neurophysiology study [Interpretation] |
| 6890 | pt-nmus-1 |  |  | 190 | 145 | 100% | name | 100 |  |  |  |  | Pt-Neuromuskulaarinen ultraäänitutkimus, tavallinen |  | Patient |  | Neuromuscular system Ultrasound |
| 6891 | s-immfix | form | form | 287 | 233 | 2% | name+unit | 100 |  |  |  |  | S -Immunofiksaatiotutkimus |  | Serum |  | Immunofixation [Interpretation] in Serum |
| 6892 | s-immfix |  |  | 15667 | 9229 | 98% | name | 100 |  |  | N[1800];A[385] |  | S -Immunofiksaatiotutkimus |  | Serum |  | Immunofixation [Interpretation] in Serum |
| 6893 | ts-braf-d |  |  | 230 | 221 | 100% | name | 100 |  |  |  |  | Ts-BRAF-geenin mutaatiotutkimus |  | Tissue | DNA test | BRAF gene mutation analysis in Tissue by Molecular genetics method |
| 6894 | ts-egfr-d |  |  | 329 | 311 | 100% | name | 100 |  |  |  |  | Ts-EGFR-geenin mutaatiotutkimus |  | Tissue | DNA test | EGFR gene mutation analysis in Tissue by Molecular genetics method |
| 6895 | ts-fish |  |  | 339 | 319 | 98% | name | 100 |  |  | N[60] |  |  | Fluoresenssi in situ hybridisaatiotutkimus, virtsan solut | Tissue |  | Cytogenetic study in Tissue by FISH |
| 6896 | u-bakteerintunnistusjaherkkyys |  |  | 136 | 76 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Bacteria identification and susceptibility panel - Urine by Culture |
| 6897 | u-bakteeritosatutkuf1000 |  |  | 154 | 109 | 100% | name | 100 |  |  | N[49];A[9] | NEG 82% |  |  | Urine |  | Bacteria [Presence] in Urine by Automated count |
| 6898 | u-lieriöt,osatutkuf1000 | e6/l | e6/l | 145 | 108 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.1, 0.13, 0.4] |  | N[49] |  |  |  | Urine |  | Casts [#/volume] in Urine by Automated count |
| 6899 | u-ph,huumetutkimuksiin |  |  | 313 | 252 | 100% | name+values | 5.43 | [5.5, 5.5, 5.5, 6, 6.5, 6.5, 6.5, 7, 7.5] |  | N[11] |  |  |  | Urine |  | pH of Urine |
| 6900 | vartijaimusolmuketutkimus,for |  |  | 137 | 127 | 100% | name | 100 |  |  |  |  |  |  |  |  | Surgical pathology study in Sentinel lymph node |
| 6901 | vartijaimusolmuketutkimus,formaliinifiksaatio |  |  | 140 | 110 | 100% | name | 100 |  |  | A[11];AA[13] |  |  |  |  |  | Surgical pathology study in Sentinel lymph node |
| 6902 | virtsanliuskatutkimukset |  |  | 263 | 187 | 100% | name | 100 |  |  |  | NEG 16% |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |

