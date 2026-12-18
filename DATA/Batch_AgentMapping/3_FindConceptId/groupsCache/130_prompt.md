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
Here is group 130.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 252,239,060 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 255,264,390 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 164,852,120 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 16,728,500 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 153,493,630 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 169,163,810 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 143,776,910 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 4,637,190 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 184,384,600 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 5,701,050 |
| 3000666 | Metamyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 2,192,280 |
| 3018229 | Myelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 1,870,090 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 263,055,230 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 162,710,420 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 9,813,340 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 142,440,150 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 1,878,280 |
| 3045129 | Metamyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.964 | 227,620 |
| 3042053 | Myelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.955 | 235,110 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.947 | 17,330 |
| 3022545 | Myelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.945 | 12,600 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.944 | 80,500 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.940 | 1,900 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.940 | 1,283,810 |
| 3004411 | Monocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.939 | 79,190 |
| 3003540 | Lymphocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.939 | 88,370 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.937 | 108,200 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.935 | 8,706,620 |
| 3011454 | Metamyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.935 | 12,060 |
| 3009923 | Basophils/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.931 | 8,390 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.929 | 7,261,480 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.923 | 267,035,210 |
| 3013429 | Basophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.921 | 140,363,950 |
| 3033622 | Lymphocytes/Leukocytes in Specimen by Automated count | LOINC | TRUE | % | 0.920 | 353,140 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.919 | 3,885,950 |
| 3011136 | Eosinophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.917 | 7,070 |
| 3016970 | Eosinophils/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.917 | 221,780 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.917 | 0 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.915 | 137,788,160 |
| 40763641 | Cell count and Differential panel - Peritoneal dialysis fluid | LOINC | TRUE |  | 0.914 | 0 |
| 3044298 | Cell count and Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.914 | 30,610 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.913 | 276,690,310 |
| 44787071 | Metamyelocytes.neutrophilic/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.913 | 0 |
| 3011429 | Monocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.913 | 10,660 |
| 3024408 | Eosinophils/Leukocytes in Urine sediment by Manual count | LOINC | TRUE | % | 0.912 | 122,460 |
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 0.911 | 262,177,290 |
| 44787068 | Myelocytes.neutrophilic/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.910 | 0 |
| 3027651 | Basophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.909 | 5,629,740 |
| 3003611 | Monocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.907 | 67,380 |
| 3011587 | Promyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.907 | 888,630 |
| 3030357 | Immature monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.907 | 0 |
| 3020688 | Eosinophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.906 | 2,130 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.906 | 1,470 |
| 3044320 | Cell count and Differential panel - Peritoneal fluid | LOINC | TRUE |  | 0.906 | 0 |
| 3006803 | Eosinophils/Leukocytes in Nose by Manual count | LOINC | TRUE | % | 0.906 | 3,710 |
| 3030548 | Basophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.903 | 1,330,220 |
| 3020175 | Myelocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.903 | 0 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.903 | 158,057,640 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.902 | 282,512,310 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 2,504,440 |
| 3005940 | Basophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.900 | 2,500 |
| 3010332 | Basophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.900 | 0 |
| 3044282 | Cell count and Differential panel - Pleural fluid | LOINC | TRUE |  | 0.900 | 0 |
| 3019402 | Monocytes Abnormal/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.899 | 0 |
| 3034531 | Granulocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.899 | 26,001,190 |
| 3040708 | Monocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.898 | 25,350 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 3040949 | Neutrophils/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.894 | 30,900 |
| 3026119 | Basophils/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.893 | 8,670 |
| 3021753 | Lymphocytes clefted/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.893 | 0 |
| 3024394 | Myelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.893 | 754,790 |
| 3045777 | Cell count and Differential panel - Synovial fluid | LOINC | TRUE |  | 0.892 | 0 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 1,335,220 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 36031714 | Neutrophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.891 | 0 |
| 1002289 | Metamyelocytes.neutrophilic/Leukocytes in Bone marrow by Manual count | LOINC | TRUE | % | 0.891 | 0 |
| 3022340 | Neutrophils/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.890 | 19,950 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,990,990 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.889 | 10,781,090 |
| 3000518 | Abnormal lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.888 | 49,270 |
| 3020927 | Lymphocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.888 | 113,720 |
| 3032917 | Immature eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3031141 | Monocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 1,329,820 |
| 3021876 | Lymphocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.887 | 45,070 |
| 3014886 | Neutrophils [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.887 | 0 |
| 3028895 | Lymphoblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.886 | 1,750 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.885 | 213,920,280 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.885 | 7,427,620 |
| 3031781 | Immature monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 3023570 | Neutrophils/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.884 | 2,970 |
| 3030945 | Neutrophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.882 | 38,530 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.881 | 1,650 |
| 44787042 | Monocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 44787049 | Basophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 44816740 | Lymphocytes/cells in Lymph node by Manual count | LOINC | TRUE | % | 0.877 | 0 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.877 | 280,827,340 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 3011185 | Granulocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.874 | 19,828,660 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.873 | 9,500 |
| 44787047 | Eosinophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.871 | 0 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.871 | 1,803,510 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 3013942 | Lymphocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.868 | 11,050 |
| 3026260 | Monocytes Abnormal [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.865 | 7,850 |
| 43055372 | Eosinophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.864 | 1,670 |
| 3001465 | Band form neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.863 | 325,080 |
| 3031368 | Variant lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.862 | 287,160 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.861 | 375,926,800 |
| 3032890 | Immature basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 40768824 | Eosinophils [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.858 | 0 |
| 3031805 | Promonocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.858 | 66,730 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.855 | 25,700 |
| 43055369 | Neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.854 | 5,500 |
| 3044290 | Cell count panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.851 | 15,300 |
| 3014528 | Neutrophils [#/volume] in Pleural fluid by Automated count | LOINC | TRUE | 10*9/L | 0.851 | 0 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 5,898,250 |
| 3041717 | Basophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.846 | 211,920 |
| 3030902 | Basophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.846 | 0 |
| 3045788 | Cell count panel - Pleural fluid | LOINC | TRUE |  | 0.845 | 0 |
| 40768825 | Basophils [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 3012441 | Differential panel - Pleural fluid | LOINC | TRUE |  | 0.845 | 0 |
| 3044941 | Cell count panel - Synovial fluid | LOINC | TRUE |  | 0.841 | 2,680 |
| 3044007 | Cell count panel - Peritoneal fluid | LOINC | TRUE |  | 0.838 | 10,420 |
| 3032072 | Eosinophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.836 | 1,110 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.835 | 325,230 |
| 40757361 | Cell count and Diff panel with Gluc and Prot - Cerebral spinal fluid | LOINC | TRUE |  | 0.834 | 0 |
| 3021788 | Differential panel - Synovial fluid | LOINC | TRUE |  | 0.830 | 7,630 |
| 36032270 | Cell count and Differential panel - Sputum by Manual count | LOINC | TRUE |  | 0.826 | 0 |
| 3033799 | Differential panel - Peritoneal fluid | LOINC | TRUE |  | 0.824 | 0 |
| 4220540 | Cell count and differential, pleural fluid | SNOMED | TRUE |  | 0.818 | 0 |
| 4281824 | Cell count and differential, peritoneal fluid | SNOMED | TRUE |  | 0.816 | 0 |
| 37174417 | Differential count of white blood cells by manual method | SNOMED | TRUE |  | 0.814 | 0 |
| 37174416 | Differential count of white blood cells by automated method | SNOMED | TRUE |  | 0.814 | 0 |
| 4261983 | Complete blood count with white cell differential, manual | SNOMED | TRUE |  | 0.807 | 42,801,540 |
| 4286658 | Cell count and differential, cerebrospinal fluid | SNOMED | TRUE |  | 0.806 | 135,040 |
| 3016018 | Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.805 | 15,140 |
| 4319466 | Complete blood count with white cell differential, automated | SNOMED | TRUE |  | 0.804 | 241,509,740 |
| 3050452 | Leukogram panel - Blood | LOINC | TRUE |  | 0.804 | 0 |
| 40762348 | Cell count and Differential panel - Pericardial fluid | LOINC | TRUE |  | 0.803 | 0 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.796 | 20,300 |
| 21495030 | Cell count and Differential panel - Dialysis fluid | LOINC | TRUE |  | 0.795 | 0 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.791 | 0 |
| 3044045 | Cell count and Differential panel - Body fluid | LOINC | TRUE |  | 0.789 | 130,020 |
| 3965374 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.788 | 0 |
| 21492677 | Synovial fluid analysis panel - Synovial fluid | LOINC | TRUE |  | 0.785 | 0 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.777 | 237,200 |
| 3028788 | Bacterial Ag panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.775 | 0 |
| 3029856 | Leukocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.775 | 6,270 |
| 3004268 | Protein electrophoresis panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.773 | 1,280 |
| 40761508 | Leukocyte morphology panel - Blood | LOINC | TRUE |  | 0.773 | 0 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.772 | 613,875,770 |
| 3041920 | Lymphocytes/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.767 | 6,270 |
| 3050583 | Platelets panel - Blood by Automated count | LOINC | TRUE |  | 0.762 | 0 |
| 4016236 | White blood cell count, automated, synovial fluid | SNOMED | TRUE |  | 0.760 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.760 | 0 |
| 4016931 | White blood cell count, automated, pleural fluid | SNOMED | TRUE |  | 0.760 | 0 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.757 | 58,800 |
| 3053331 | Differential cell count method - Blood | LOINC | TRUE |  | 0.756 | 2,691,310 |
| 4016930 | White blood cell count, automated, peritoneal fluid | SNOMED | TRUE |  | 0.755 | 0 |
| 4087714 | Cell count of synovial fluid with differential count | SNOMED | TRUE |  | 0.752 | 0 |
| 1761756 | Cell count and Differential panel - Amniotic fluid by Manual count | LOINC | TRUE |  | 0.751 | 0 |
| 3032083 | Borrelia burgdorferi IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.750 | 3,000 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.748 | 684,850 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.748 | 0 |
| 37393316 | Differential white cell count | SNOMED | TRUE |  | 0.747 | 0 |
| 37397907 | Pleural fluid cell count | SNOMED | TRUE |  | 0.743 | 0 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.742 | 2,670 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.738 | 1,890 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5695 | as-diffi |  |  | 2712 | 1405 | 100% | name | 100 |  |  | N[631] |  | As-Leukosyytit, erittelylaskenta |  | Ascitic fluid |  | WBC Differential panel - Peritoneal fluid |
| 5696 | b-diffi |  |  | 1074788 | 158295 | 100% | name | 100 |  | AF[0.01,0.06] AM[0.01,0.06] | N[258750];A[62];L[23] |  | B -Leukosyytit, erittelylaskenta |  | Blood |  | WBC Differential panel - Blood |
| 5697 | b-leukosyytit,erittelylaskenta |  |  | 17256 | 6833 | 100% | name | 100 |  |  | N[2300] |  |  |  | Blood |  | WBC Differential panel - Blood |
| 5698 | b-leukosyytit,erittelylaskenta(mikrosk.) |  |  | 17887 | 6827 | 100% | name | 100 |  |  | N[2230] |  |  |  | Blood |  | WBC Differential panel - Blood by Manual count |
| 5699 | b-leukosyytit,erittelylaskenta,mikroskopointi |  |  | 2304 | 881 | 100% | name | 100 |  |  | N[21] |  |  |  | Blood |  | WBC Differential panel - Blood by Manual count |
| 5700 | b-leukosyytit,erittelylaskenta,osa |  |  | 1823 | 1532 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | WBC Differential panel - Blood |
| 5701 | b-leukosyytit,erittelylaskenta,osuudet |  |  | 1081 | 701 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | WBC Differential panel - Blood |
| 5702 | b-leukosyytit,erittelylaskenta,veri |  |  | 2213 | 510 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | WBC Differential panel - Blood |
| 5703 | b-leukosyytiterittelylaskenta,koneellinen |  |  | 617 | 357 | 100% | name | 100 |  |  | N[84] |  |  |  | Blood |  | WBC Differential panel - Blood by Automated count |
| 5704 | b-leukosyyttienerittelylaskenta,tarkistettumikroskoopissa |  |  | 1081 | 567 | 100% | name | 100 |  |  | N[189] |  |  |  | Blood |  | WBC Differential panel - Blood by Manual count |
| 5705 | basofiilit,absol.arvot | e9/l | e9/l | 28314 | 9691 | 93% | name+unit+values | 0 | [0.02, 0.02, 0.03, 0.04, 0.04, 0.05, 0.05, 0.06, 0.08] | AF[0.01,0.09] AM[0.01,0.09] MM[0,0.1] | N[25325];A[279];L[362];H[1147] |  |  |  |  |  | Basophils [#/volume] in Blood |
| 5706 | basofiilit,absol.arvot |  |  | 2070 | 807 | 7% | name | 100 |  | AF[0.01,0.09] AM[0.01,0.09] | N[20] |  |  |  |  |  | Basophils [#/volume] in Blood |
| 5707 | basofiilit,konediffi(),osatutk.b-diffi | % | % | 1539 | 402 | 100% | name+unit+values | 0 | [0.2, 0.3, 0.5, 0.6, 0.7, 0.9, 1, 1, 1.3] | AF[0,1] | H[284] |  |  |  |  |  | Basophils/100 leukocytes in Blood by Automated count |
| 5708 | eosinofiilit,absol.arvot | e9/l | e9/l | 28914 | 9984 | 93% | name+unit+values | 0 | [0.03, 0.06, 0.09, 0.12, 0.15, 0.18, 0.22, 0.28, 0.39] | AF[0.01,0.45] AM[0.01,0.45] MM[0,0.3] | N[24341];A[610];L[1112];H[1718] |  |  |  |  |  | Eosinophils [#/volume] in Blood |
| 5709 | eosinofiilit,absol.arvot |  |  | 2060 | 805 | 7% | name | 100 |  | AF[0.01,0.45] AM[0.01,0.45] | N[20] |  |  |  |  |  | Eosinophils [#/volume] in Blood |
| 5710 | eosinofiilit,konediffi(),osatutk.b-diffi | % | % | 1540 | 402 | 100% | name+unit+values | 0 | [0.2, 1.2, 1.9, 2.4, 3, 3.5, 4.1, 5, 6.7] | AF[1,6] | L[240];H[182] |  |  |  |  |  | Eosinophils/100 leukocytes in Blood by Automated count |
| 5711 | eosinofiilitabs,konediffi,osatutk.b-diffi | e9/l | e9/l | 1540 | 402 | 100% | name+unit+values | 0 | [0.01, 0.07, 0.11, 0.14, 0.17, 0.21, 0.27, 0.32, 0.45] | AF[0.01,0.4] AM[0.01,0.4] | L[124];H[186] |  |  |  |  |  | Eosinophils [#/volume] in Blood by Automated count |
| 5712 | l-basofiilit,automaatio | % | % | 15896 | 5750 | 98% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[495];A[2206];H[124] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood by Automated count |
| 5713 | l-eosinofiilit,automaatio | % | % | 15896 | 5750 | 100% | name+unit+values | 0 | [1, 1, 2, 2, 3, 3, 4, 5, 6] | AF[1,6] AM[1,6] | N[454];A[4243];L[122];H[145] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood by Automated count |
| 5714 | l-leukosyytit,basofiiliset,mikroskopointi | % | % | 2222 | 846 | 99% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 1, 2, 2] | AF[,1] AM[,1] | N[555];A[324];H[161] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood by Manual count |
| 5715 | l-leukosyytit,eosinofiiliset,mikroskopointi | % | % | 2220 | 848 | 99% | name+unit+values | 0 | [0, 0, 1, 1, 1, 2, 3, 4, 5] | AF[1,6] AM[1,6] | N[503];A[480];L[161];H[50] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood by Manual count |
| 5716 | l-lymfosyytit,automaatio | % | % | 27348 | 10057 | 100% | name+unit+values | 0 | [15, 20, 24, 27, 29, 32, 35, 39, 44] | AF[20,45] AM[20,45] MF[20,45] | N[3954];A[7488];L[89];H[39] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 5717 | l-lymfosyytit,mikroskopointi | % | % | 2222 | 853 | 98% | name+unit+values | 0 | [9, 16, 23, 30, 36, 41.5, 48, 57, 69] | AF[18,52] AM[18,52] | N[415];A[717];L[160];H[148] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood by Manual count |
| 5718 | l-metamyelosyytit,mikroskopointi | % | % | 579 | 252 | 90% | name+unit+values | 0.17 | [0, 1, 1, 1, 1, 2, 2, 3, 4] |  | N[38];A[303];H[192] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood by Manual count |
| 5719 | l-monosyytit,automaatio | % | % | 27343 | 10057 | 99% | name+unit+values | 0 | [6, 7, 7, 8, 9, 9, 10, 11, 13] | AF[1,11] AM[1,11] MF[1,11] | N[4148];A[5265];H[159] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood by Automated count |
| 5720 | l-monosyytit,mikroskopointi | % | % | 2231 | 862 | 98% | name+unit+values | 0 | [2, 3, 4, 5, 6, 7, 8, 11, 16] | AF[4,12] AM[4,12] | N[439];A[680];L[154];H[130] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood by Manual count |
| 5721 | l-myelosyytit,mikroskopointi | % | % | 653 | 284 | 91% | name+unit+values | 0.15 | [1, 1, 1, 1, 1, 2, 2, 3, 4] |  | N[33];A[355];H[224] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood by Manual count |
| 5722 | l-neutrofiilit,automaatio | % | % | 27346 | 10057 | 99% | name+unit+values | 0 | [41, 47, 51, 54, 57, 60, 63, 67, 73] | AF[41,81] AM[41,81] MF[41,81] | N[4204];A[3259];L[41];H[13] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 5723 | l-neutrofiilit,mikroskopointi | % | % | 2294 | 900 | 99% | name+unit+values | 0 | [20, 31, 39, 45, 51, 56, 62, 69, 80] | AF[35,72] AM[35,72] | N[546];A[685];L[134];H[108] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood by Manual count |
| 5724 | li-diffi |  |  | 8918 | 5978 | 100% | name | 100 |  |  | N[2418] |  | Li-Leukosyytit, erittelylaskenta |  | Cerebrospinal fluid |  | WBC Differential panel - Cerebral spinal fluid |
| 5725 | lymfosyytit,absol.arvot | e9/l | e9/l | 30936 | 10117 | 99% | name+unit+values | 0 | [0.84, 1.12, 1.35, 1.54, 1.74, 1.95, 2.2, 2.53, 3.06] | AF[1.2,3.5] AM[1.2,3.5] MM[1,4.5] | N[21096];A[1229];L[6157];H[1437] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 5726 | lymfosyytit,konediffi(),osatutk.b-diffi | % | % | 1540 | 402 | 100% | name+unit+values | 0 | [14.5, 18.4, 21.2, 24, 27, 30, 33, 36.6, 41] | AF[18,52] AM[18,52] | L[278];H[12] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 5727 | monosyytit,absol.arvot | e9/l | e9/l | 27352 | 9105 | 93% | name+unit+values | 0 | [0.35, 0.42, 0.48, 0.53, 0.58, 0.63, 0.7, 0.79, 0.93] | AF[0.2,0.8] AM[0.2,0.8] MM[0,0.5] | N[20729];A[694];L[417];H[4476] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 5728 | monosyytit,absol.arvot |  |  | 2072 | 808 | 7% | name | 100 |  | AF[0.2,0.8] AM[0.2,0.8] | N[20] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 5729 | monosyytit,konediffi(),osatutk.b-diffi | % | % | 1540 | 402 | 100% | name+unit+values | 0 | [6, 7, 7.6, 8.2, 9, 9.6, 10.6, 11.7, 13.2] | AF[4,12] | L[26];H[250] |  |  |  |  |  | Monocytes/100 leukocytes in Blood by Automated count |
| 5730 | monosyytitabsol.arvot | e9/l | e9/l | 1582 | 1111 | 100% | name+unit+values | 0 | [0.33, 0.38, 0.43, 0.46, 0.51, 0.55, 0.6, 0.66, 0.77] | AF[0.2,0.8] AM[0.2,0.8] | N[1449];A[133] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 5731 | neutrofiiliset,konediffi(),osatutk.b-diffi | % | % | 1540 | 402 | 100% | name+unit+values | 0 | [43.8, 48.4, 52.4, 56, 59, 61.8, 65, 69.5, 74] | AF[35,72] AM[35,72] | L[42];H[217] |  |  |  |  |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 5732 | neutrofiilit,absol.arvot | e9/l | e9/l | 41605 | 13635 | 99% | name+unit+values | 0 | [1.97, 2.54, 2.99, 3.39, 3.82, 4.31, 4.92, 5.83, 7.41] | AF[1.6,6.2] AM[1.6,6.2] MF[1.6,7.5] MM[1.6,7.5] | N[21497];A[3585];L[1565];H[4362] |  |  |  |  |  | Neutrophils [#/volume] in Blood |
| 5733 | neutrofiilit.absol.arvot | e9/l | e9/l | 1613 | 1115 | 100% | name+unit+values | 0 | [2.07, 2.56, 2.9, 3.26, 3.58, 4, 4.47, 5.05, 6.07] | AF[1.6,6.2] AM[1.6,6.2] | N[1411];A[202] |  |  |  |  |  | Neutrophils [#/volume] in Blood |
| 5734 | neutrofiilitabs,konediffi,osatutk.b-diffi | e9/l | e9/l | 1540 | 402 | 100% | name+unit+values | 0 | [1.9, 2.39, 2.8, 3.23, 3.61, 4.1, 4.66, 5.4, 6.69] | AF[1.6,6.3] AM[1.6,6.3] | L[84];H[192] |  |  |  |  |  | Neutrophils [#/volume] in Blood by Automated count |
| 5735 | pd-diffi |  |  | 1160 | 137 | 100% | name | 100 |  |  | N[13] |  | Pd-Leukosyytit, erittelylaskenta |  | Peritoneal dialysis fluid |  | WBC Differential panel - Peritoneal dialysis fluid |
| 5736 | pf-diffi |  |  | 6714 | 4550 | 100% | name | 99.91 |  |  | N[1705] |  | Pf-Leukosyytit, erittelylaskenta |  | Pleural fluid |  | WBC Differential panel - Pleural fluid |
| 5737 | sy-diffi |  |  | 14003 | 8892 | 99% | name | 99.72 |  |  | N[2828] |  | Sy-Leukosyytit, erittelylaskenta |  | Synovial fluid |  | WBC Differential panel - Synovial fluid |

