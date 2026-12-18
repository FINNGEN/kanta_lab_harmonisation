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
Here is group 128.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3028167 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 1,335,590 |
| 3014037 | CD3+CD4+ (T4 helper) cells/cells in Blood | LOINC | TRUE | % | 1.000 | 1,379,560 |
| 3001405 | CD3+CD8+ (T8 suppressor) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 1,101,260 |
| 3007449 | CD3+CD8+ (T8 suppressor) cells/cells in Blood | LOINC | TRUE | % | 1.000 | 1,055,440 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 158,057,640 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 184,384,600 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 280,827,340 |
| 3003329 | Lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 50,660 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 263,055,230 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 276,690,310 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 162,710,420 |
| 1761703 | CD3+CD8+ (T8 suppressor) cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.974 | 0 |
| 1761320 | CD3+CD4+ (T4 helper) cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.961 | 0 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.948 | 9,813,340 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.942 | 412,020 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 3020927 | Lymphocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.931 | 113,720 |
| 3041141 | CD3+CD8+ (T8 suppressor) cells [#/volume] in Tissue | LOINC | TRUE | 10*6/L | 0.930 | 0 |
| 3038211 | CD3+CD8+ (T8 suppressor) cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.927 | 10,690 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.925 | 1,990,990 |
| 3002870 | CD3+CD4+ (T4 helper) cells/cells in Body fluid | LOINC | TRUE | % | 0.924 | 2,760 |
| 3013942 | Lymphocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.924 | 11,050 |
| 3028022 | Lymphocytes [#/volume] in Specimen by Automated count | LOINC | TRUE | 10*9/L | 0.923 | 13,629,720 |
| 3000683 | CD3+CD8+ (T8 suppressor) cells/cells in Body fluid | LOINC | TRUE | % | 0.922 | 3,110 |
| 3033622 | Lymphocytes/Leukocytes in Specimen by Automated count | LOINC | TRUE | % | 0.920 | 353,140 |
| 3038104 | Monocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.917 | 2,797,130 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.917 | 5,701,050 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.915 | 137,788,160 |
| 3013529 | CD3+CD8+ (T8 suppressor) cells [#/volume] in Bone marrow | LOINC | TRUE | 10*6/L | 0.914 | 0 |
| 3039367 | Monocytes+Macrophages/Leukocytes in Blood | LOINC | TRUE | % | 0.914 | 0 |
| 37021413 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood by Rapid immunoassay | LOINC | TRUE | 10*6/L | 0.912 | 0 |
| 3019424 | CD4+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.907 | 213,920,280 |
| 3046317 | Variant lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.905 | 3,660 |
| 3029895 | CD3+CD4+ (T4 helper) cells/cells in Tissue | LOINC | TRUE | % | 0.905 | 5,580 |
| 3016304 | Abnormal lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.904 | 0 |
| 3033899 | CD3+CD8+ (T8 suppressor) cells/cells in Specimen | LOINC | TRUE | % | 0.903 | 89,190 |
| 3001694 | CD3+CD4+ (T4 helper) cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.903 | 38,810 |
| 3018724 | CD3+CD8+ (T8 suppressor) cells/cells in Bone marrow | LOINC | TRUE | % | 0.901 | 5,810 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 2,504,440 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 3040697 | CD3+CD4+ (T4 helper) cells [#/volume] in Tissue | LOINC | TRUE | 10*6/L | 0.896 | 0 |
| 3046553 | Variant lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.895 | 4,030 |
| 3000739 | CD3+CD4+ (T4 helper) cells/cells in Specimen | LOINC | TRUE | % | 0.895 | 63,660 |
| 36203592 | CD3+CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.893 | 0 |
| 3004411 | Monocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.892 | 79,190 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.890 | 1,809,660 |
| 3031141 | Monocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 1,329,820 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 3031781 | Immature monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 36304225 | CD3+CD4+CD28+HLA DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.884 | 0 |
| 44787042 | Monocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 40766181 | CD3+CD8+ (T8 suppressor) cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 0.878 | 0 |
| 3011412 | CD3 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 521,710 |
| 3005532 | Lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.875 | 80,160 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.875 | 0 |
| 1175938 | Lymphocyte subset and B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.874 | 0 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.874 | 11,540 |
| 3023029 | CD3+CD4+ (T4 helper) cells/cells in Bone marrow | LOINC | TRUE | % | 0.872 | 4,680 |
| 3013084 | Monocytes Abnormal/Leukocytes in Blood | LOINC | TRUE | % | 0.872 | 0 |
| 3026022 | CD4+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 0 |
| 3032382 | CD3+TCR alpha beta+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.871 | 24,740 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.871 | 11,070 |
| 3016751 | Abnormal lymphocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.871 | 0 |
| 43055371 | Lymphocytes/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.870 | 1,670 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 3019402 | Monocytes Abnormal/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 21493690 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Blood | LOINC | TRUE |  | 0.868 | 0 |
| 3031793 | Immature monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.868 | 0 |
| 3006178 | CD8+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.867 | 0 |
| 3026710 | Lymphocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*6/L | 0.866 | 14,860 |
| 3030357 | Immature monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.866 | 0 |
| 3035854 | CD4+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.866 | 2,340 |
| 3032064 | Lymphocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.865 | 4,660 |
| 3026260 | Monocytes Abnormal [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.865 | 7,850 |
| 3045776 | CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.864 | 1,500 |
| 3011429 | Monocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.863 | 10,660 |
| 3031368 | Variant lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.862 | 287,160 |
| 3028920 | Lymphocytes Immunoblastic [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.861 | 0 |
| 1761806 | Plasma cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.861 | 0 |
| 44787043 | Monocytes/Leukocytes in Cord blood | LOINC | TRUE | % | 0.860 | 0 |
| 3003611 | Monocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.859 | 67,380 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.858 | 0 |
| 3031805 | Promonocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.858 | 66,730 |
| 3003540 | Lymphocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.856 | 88,370 |
| 3001362 | Plasma cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.853 | 45,610 |
| 3035166 | CD4+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 40763512 | CD4+ CD26- Cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 3025183 | CD4+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.848 | 6,570 |
| 3015233 | Abnormal lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.848 | 5,924,150 |
| 3031240 | B lymphocytes [#/volume] in Bone marrow | LOINC | TRUE | 10*6/L | 0.848 | 0 |
| 40759893 | Lymphocytes/Leukocytes in Tissue | LOINC | TRUE | % | 0.841 | 0 |
| 21493687 | Lymphocyte TCR gamma delta and alpha beta subsets panel - Blood | LOINC | TRUE |  | 0.841 | 0 |
| 3026462 | Lymphocytes clefted/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 0 |
| 40768448 | T-cell subsets CD4 and CD8 panel - Blood | LOINC | TRUE |  | 0.834 | 21,710 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.830 | 3,530 |
| 3028895 | Lymphoblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.830 | 1,750 |
| 40762156 | Lymphocyte proliferation panel - Blood | LOINC | TRUE |  | 0.814 | 0 |
| 3010503 | CD19 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.814 | 208,520 |
| 4293725 | Lymphocyte subsets | SNOMED | TRUE |  | 0.814 | 0 |
| 3018071 | CD20 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.810 | 26,610 |
| 3001552 | Prolymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.806 | 95,340 |
| 36305810 | CD19+CD27+IgD+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.803 | 0 |
| 40768447 | T-cell helper (CD4) subset panel - Blood | LOINC | TRUE |  | 0.795 | 14,730 |
| 3964960 | Lymphocyte TCR alpha beta double negative subsets panel - Blood | LOINC | TRUE |  | 0.776 | 0 |
| 1175604 | T-cell regulatory (Treg) subsets panel - Blood | LOINC | TRUE |  | 0.761 | 0 |
| 36031400 | T-cell naive and memory and activated subsets panel - Blood | LOINC | TRUE |  | 0.759 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5593 | b-b-lymfosyytit | e6/l | e6/l | 947 | 431 | 100% | name+unit+values | 0 | [0, 0, 5, 30, 58, 108, 170, 251, 399] |  | N[399];A[548] |  |  |  | Blood |  | B cells [#/volume] in Blood |
| 5594 | b-ly | % | % | 21101 | 13564 | 2% | name+unit+values | 0 | [18, 22.5, 25.8, 28, 30.5, 33, 35.4, 38.5, 43] | AF[20,45] AM[20,45] MF[20,45] MM[20,45] | N[2293];A[776];L[2072];H[1395] |  | B -Lymfosyytit |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 5595 | b-ly | e9/l | e9/l | 1202579 | 187252 | 98% | name+unit+values | 0 | [0.86, 1.12, 1.34, 1.53, 1.71, 1.92, 2.16, 2.46, 2.94] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] MM[1.3,3.6] | N[309724];A[194368];L[125236];H[18208] |  | B -Lymfosyytit |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 5596 | b-ly |  |  | 8761 | 4062 | 1% | name | 100 |  | AF[1.2,3.5] AM[1.2,3.5] MF[1.2,3.5] | N[1317];A[1078];L[107] |  | B -Lymfosyytit |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 5597 | b-lycd4 |  |  | 530 | 240 | 100% | name | 100 |  |  |  |  | B -Lymfosyytti CD4-alaluokka |  | Blood |  | CD4 cells [#/volume] in Blood |
| 5598 | b-lydiff |  |  | 5829 | 2579 | 100% | name | 100 |  |  | N[14] |  | B -Lymfosyytit, erittely |  | Blood |  | Lymphocyte subsets panel - Blood |
| 5599 | b-lymfosyytit | % | % | 585 | 244 | 1% | name+unit+values | 0 | [0.276, 0.306, 0.348, 0.384, 0.433, 11.1, 27, 32.9, 40] | AF[20,45] | N[499];L[22] |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 5600 | b-lymfosyytit | e9/l | e9/l | 78599 | 25596 | 99% | name+unit+values | 0 | [0.93, 1.19, 1.4, 1.59, 1.78, 1.98, 2.2, 2.5, 3] | AF[1.2,3.5] AM[1.2,3.5] MM[1.2,3.6] | N[8344];A[18267];L[384];H[32] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 5601 | b-lymfosyytit,3-osa | e9/l | e9/l | 3038 | 2437 | 100% | name+unit+values | 0 | [1.1, 1.3, 1.5, 1.7, 1.8, 2, 2.2, 2.4, 2.8] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] | N[2477];L[472];H[50] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood by Automated count |
| 5602 | b-lymfosyytit,abs | e9/l | e9/l | 4366 | 3484 | 100% | name+unit+values | 0 | [1.13, 1.37, 1.56, 1.73, 1.9, 2.08, 2.29, 2.57, 3.08] | AF[1.3,3.6] AM[1.3,3.6] | N[3435];L[696];H[217] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 5603 | b-lymfosyytitsuhde | % | % | 576 | 487 | 100% | name+unit+values | 0 | [18, 23, 25, 28, 30, 33, 36, 39, 44] | AF[20,45] AM[20,45] MF[17,51] MM[17,57] | N[469];L[71];H[36] |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 5604 | b-monos | % | % | 21583 | 13919 | 1% | name+unit+values | 0 | [5.9, 7, 7.6, 8.1, 9, 9.7, 10.4, 11.4, 13] | AF[1,11] AM[1,11] MF[1,11] MM[2,12] | N[1142];A[127];L[14];H[3958] |  | B -Monosyytit |  | Blood |  | Monocytes/100 leukocytes in Blood |
| 5605 | b-monos | e9/l | e9/l | 1432238 | 222713 | 97% | name+unit+values | 0.02 | [0.33, 0.4, 0.47, 0.51, 0.57, 0.62, 0.7, 0.8, 0.94] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] MM[0.2,0.8] | N[360186];A[169170];L[8891];H[100118] |  | B -Monosyytit |  | Blood |  | Monocytes [#/volume] in Blood |
| 5606 | b-monos |  |  | 21037 | 8023 | 1% | name | 100 |  | AF[0.2,0.8] AM[0.2,0.8] MF[0,0.5] MM[0,0.5] | N[1446];A[1019];L[121];H[6] |  | B -Monosyytit |  | Blood |  | Monocytes [#/volume] in Blood |
| 5607 | b-monosyytit | e9/l | e9/l | 70566 | 22372 | 97% | name+unit+values | 0 | [0.35, 0.41, 0.47, 0.51, 0.57, 0.62, 0.69, 0.77, 0.9] | AF[0.2,0.8] AM[0.2,0.8] MM[0.2,0.8] | N[4998];A[12493];H[147] |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 5608 | b-monosyytit |  |  | 2274 | 789 | 3% | name | 100 |  | AF[0.2,0.8] AM[0.2,0.8] | N[33] |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 5609 | b-monosyytitsuhde | % | % | 576 | 487 | 100% | name+unit+values | 0 | [6, 7, 7, 8, 8, 9, 10, 10, 12] | AF[1,11] AM[1,11] MF[4,12] MM[4,12] | N[500];H[65] |  |  |  | Blood |  | Monocytes/100 leukocytes in Blood |
| 5610 | b-t-cd4 | e6/l | e6/l | 1652 | 762 | 19% | name+unit+values | 0 | [168, 248, 331, 427, 547, 668, 813, 956, 1243] | AF[404,1612] AM[404,1612] MM[404,1612] | A[687] |  |  | Lymfosyytit, T-auttajasolujen osuus | Blood |  | CD3+CD4+ (T4 helper) cells [#/volume] in Blood |
| 5611 | b-t-cd4 | e9/l | e9/l | 6350 | 2605 | 75% | name+unit+values | 0 | [0.168, 0.26, 0.354, 0.45, 0.559, 0.679, 0.815, 0.991, 1.306] | AF[0.4,1.61] AM[0.4,1.61] | N[1506];A[1314];L[598];H[91] |  |  | Lymfosyytit, T-auttajasolujen osuus | Blood |  | CD3+CD4+ (T4 helper) cells [#/volume] in Blood |
| 5612 | b-t-cd8 | e6/l | e6/l | 1195 | 616 | 27% | name+unit+values | 0 | [142, 210, 285, 364, 448, 526, 636, 792, 1174] | AF[220,1129] AM[220,1129] MM[220,1129] | A[378] |  |  | Lymfosyytit, T-estäjäsolujen osuus | Blood |  | CD3+CD8+ (T8 suppressor) cells [#/volume] in Blood |
| 5613 | b-t-cd8 | e9/l | e9/l | 2861 | 1249 | 65% | name+unit+values | 0 | [0.15, 0.23, 0.3, 0.37, 0.46, 0.56, 0.69, 0.87, 1.14] |  | N[759];A[332];L[102];H[86] |  |  | Lymfosyytit, T-estäjäsolujen osuus | Blood |  | CD3+CD8+ (T8 suppressor) cells [#/volume] in Blood |
| 5614 | l-ly | % | % | 146733 | 33039 | 95% | name+unit+values | 0 | [12.6, 18, 22, 25, 28, 31, 34.5, 38.5, 45] | AF[18,52] AM[18,52] MF[20,52] MM[20,52] | N[10520];A[38220];L[1136];H[1515];HH[78] |  |  | Lymfosyytit | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 5615 | l-ly | e9/l | e9/l | 2847 | 1081 | 2% | name+unit+values | 0 | [1.1, 1.3, 1.5, 1.7, 1.83, 2, 2.2, 2.5, 2.9] | AF[1.2,3.5] AM[1.2,3.5] | A[489] |  |  | Lymfosyytit | Leukocyte |  | Lymphocytes [#/volume] in Blood |
| 5616 | l-ly |  |  | 4314 | 2029 | 3% | name | 100 |  | AF[18,52] AM[18,52] MF[18,52] | N[150];A[913];L[6] |  |  | Lymfosyytit | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 5617 | l-lymfosyytit | % | % | 119564 | 34844 | 100% | name+unit+values | 0 | [12, 17, 21, 24, 27, 30, 34, 38, 44] | AF[20,45] AM[20,45] MF[25,45] MM[20,45] | N[46414];A[36322];L[1794];H[725] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 5618 | l-lymfosyytti | % | % | 17791 | 4657 | 100% | name+unit+values | 0 | [14, 20, 23, 26, 29, 31, 35, 38, 44] | AF[23,53] AM[23,53] | A[5687] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 5619 | l-monos | % | % | 476373 | 89779 | 98% | name+unit+values | 0.06 | [5.2, 7, 7.5, 8, 9, 10, 10.2, 11.8, 13] | AF[3,11] AM[3,11] MF[0,5] MM[0,5] | N[23508];A[90768];L[1503];H[13803];HH[43] |  |  | Monosyytit | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 5620 | l-monos | e9/l | e9/l | 2593 | 806 | 1% | name+unit+values | 0 | [0.33, 0.39, 0.45, 0.5, 0.54, 0.59, 0.65, 0.73, 0.87] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] | N[70];A[337] |  |  | Monosyytit | Leukocyte |  | Monocytes [#/volume] in Blood |
| 5621 | l-monos |  |  | 6246 | 3467 | 1% | name | 100 |  | AF[4,12] AM[4,12] MF[4,12] MM[0,5] | N[175];A[957] |  |  | Monosyytit | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 5622 | l-monosyytit | % | % | 103590 | 28378 | 100% | name+unit+values | 0 | [5, 7, 7.5, 8, 9, 10, 10.5, 12, 13.1] | AF[1,11] AM[1,11] MF[1,11] MM[1,11] | N[51550];A[23019];L[164];H[1222] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 5623 | l-monosyytti | % | % | 29910 | 9091 | 99% | name+unit+values | 0 | [6, 7, 7, 8, 9, 9, 10, 11, 13] | AF[3,11] AM[3,11] | A[6007] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 5624 | ly | % | % | 10735 | 2007 | 100% | name+unit+values | 0 | [13.3, 17.8, 21.4, 24.6, 27.5, 30.4, 33.5, 36.9, 41.9] | AF[20,45] AM[20,45] MF[14,41] | N[7266] |  |  | Lymfosyytit |  |  | Lymphocytes/100 leukocytes in Blood |
| 5625 | ly-t-cd4 | % | % | 2121 | 976 | 34% | name+unit+values | 0.05 | [19, 25, 30, 34.6, 39, 43, 48, 52, 58] | AF[33,58] AM[33,58] MM[33,58] | N[93];A[887];L[32] |  | Ly-Lymfosyytit, T-auttajasolujen osuus |  | Lymphocyte |  | CD3+CD4+ (T4 helper) cells/100 cells in Blood |
| 5626 | ly-t-cd4 |  |  | 4093 | 1815 | 66% | name | 100 |  | AF[33,58] AM[33,58] | N[849];A[110] |  | Ly-Lymfosyytit, T-auttajasolujen osuus |  | Lymphocyte |  | CD3+CD4+ (T4 helper) cells/100 cells in Blood |
| 5627 | ly-t-cd8 | % | % | 3097 | 1451 | 93% | name+unit+values | 0 | [15, 19, 23, 27, 30, 34, 38, 44, 53] | AF[13,39] AM[13,39] MM[13,39] | N[877];A[552];L[36];H[210] |  | Ly-Lymfosyytit, T-estäjäsolujen osuus |  | Lymphocyte |  | CD3+CD8+ (T8 suppressor) cells/100 cells in Blood |
| 5628 | lymfosyytit | % | % | 32905 | 11554 | 99% | name+unit+values | 0 | [13, 18, 22, 25, 28, 31, 34, 38, 44] | AF[23,53] AM[23,53] MF[25,45] MM[25,45] | N[20773];A[1779];L[8516];H[870] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 5629 | lymfosyytit,3-osa | % | % | 3040 | 2438 | 100% | name+unit+values | 0 | [16.5, 20.8, 24.4, 27, 29.7, 32.1, 34.7, 37.5, 41.8] | AF[20,45] AM[20,45] MF[13,45] MM[13,48] | N[2338];L[529];H[173] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 5630 | lymfosyytit,5-osa | % | % | 6309 | 5173 | 100% | name+unit+values | 0 | [20.1, 24.3, 27, 29.5, 31.8, 33.8, 36.4, 39.5, 43.9] | AF[20,45] AM[20,45] | N[5192];L[612];H[505] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 5631 | lymfosyytit-osuus | % | % | 3051 | 2581 | 99% | name+unit+values | 0 | [21, 25, 28, 30, 32, 35, 37, 40, 45] | AF[20,45] AM[20,45] | N[2531];A[203];L[180] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 5632 | lymfosyytitosuus | % | % | 6381 | 4898 | 100% | name+unit+values | 0 | [20, 24, 26, 28, 31, 33, 36, 38, 43] | AF[20,45] AM[20,45] | N[5360];L[636] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 5633 | monos | % | % | 27793 | 14668 | 99% | name+unit+values | 0 | [6, 6.9, 7.4, 8, 8.5, 9, 9.8, 10.6, 12] | AF[2,10] AM[2,10] MF[2,10] MM[2,10] | N[6320];L[50];H[6558] |  |  | Monosyytit |  |  | Monocytes/100 leukocytes in Blood |
| 5634 | monosyytit | % | % | 32748 | 11453 | 99% | name+unit+values | 0 | [5, 7, 7, 8, 9, 9, 10, 11, 13] | AF[3,11] AM[3,11] MF[0,5] MM[0,5] | N[24939];A[981];L[598];H[5114] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 5635 | monosyytit,5-osa | % | % | 6309 | 5174 | 100% | name+unit+values | 0 | [5.8, 6.5, 7.1, 7.6, 8.1, 8.7, 9.3, 10.1, 11.4] | AF[2,10] AM[2,10] | N[5023] |  |  |  |  |  | Monocytes/100 leukocytes in Blood by Automated count |
| 5636 | monosyytit-osuus | % | % | 2965 | 2517 | 99% | name+unit+values | 0 | [6, 7, 7, 8, 8, 9, 9.7, 10, 12] | AF[1,11] AM[1,11] | N[2676];H[167] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 5637 | monosyytitosuus | % | % | 6381 | 4898 | 100% | name+unit+values | 0 | [6, 7, 7, 8, 8, 9, 9, 10, 12] | AF[2,12] AM[2,12] | N[5944];H[426] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 5638 | sy-ly | % | % | 1172 | 909 | 88% | name+unit+values | 0 | [2, 4, 7, 11, 17, 26, 38, 55, 75] |  | N[17] |  | Sy-Lymfosyytit |  | Synovial fluid |  | Lymphocytes/100 leukocytes in Synovial fluid |

