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
Here is group 38.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 255,264,390 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 267,035,210 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 4,637,190 |
| 3013023 | Jo-1 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 100,380 |
| 3035004 | Microscopic observation [Identifier] in Urine by Cyto stain | LOINC | TRUE |  | 1.000 | 12,620 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 263,055,230 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 276,690,310 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 9,813,340 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 85,270 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,420 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 36,910 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 1.000 | 2,069,150 |
| 3004097 | Oxygen content in Capillary blood | LOINC | TRUE | mol/L | 1.000 | 29,550 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 1.000 | 1,080,290 |
| 3023328 | Complement C3d [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.990 | 0 |
| 3045238 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.973 | 1,540 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.955 | 169,163,810 |
| 3005872 | Hemoglobin [Presence] in Blood | LOINC | TRUE |  | 0.949 | 143,870 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.948 | 162,710,420 |
| 3018576 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.948 | 14,630 |
| 40759850 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.946 | 8,580 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.944 | 80,500 |
| 3037429 | Mononuclear cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.943 | 26,140 |
| 3034152 | Mononuclear cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.941 | 16,830 |
| 3009490 | Mononuclear cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.941 | 33,060 |
| 3004411 | Monocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.939 | 79,190 |
| 3006250 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.935 | 0 |
| 42868549 | Mononuclear cells/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.927 | 0 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.926 | 1,803,510 |
| 42868528 | Mononuclear cells/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.920 | 0 |
| 3017916 | Jo-1 extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.918 | 27,120 |
| 40766262 | Jo-1 extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.918 | 0 |
| 3011136 | Eosinophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.917 | 7,070 |
| 3016970 | Eosinophils/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.917 | 221,780 |
| 3038104 | Monocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.917 | 2,797,130 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.917 | 153,493,630 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.917 | 0 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.915 | 137,788,160 |
| 647285 | Jo-1 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 1,283,810 |
| 3039367 | Monocytes+Macrophages/Leukocytes in Blood | LOINC | TRUE | % | 0.914 | 0 |
| 3011429 | Monocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.913 | 10,660 |
| 3020326 | Toxoplasma gondii Ab [Titer] in Serum by Hemagglutination | LOINC | TRUE | 1 | 0.912 | 0 |
| 3024408 | Eosinophils/Leukocytes in Urine sediment by Manual count | LOINC | TRUE | % | 0.912 | 122,460 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.912 | 1,650 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.909 | 2,680 |
| 3032265 | Toxoplasma gondii Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 0 |
| 3003611 | Monocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.907 | 67,380 |
| 3030357 | Immature monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.907 | 0 |
| 3020688 | Eosinophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.906 | 2,130 |
| 3006803 | Eosinophils/Leukocytes in Nose by Manual count | LOINC | TRUE | % | 0.906 | 3,710 |
| 40758897 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.905 | 19,000 |
| 3014505 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.905 | 1,220 |
| 3022907 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.905 | 88,920 |
| 42529053 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.902 | 0 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 2,504,440 |
| 4160052 | Capillary oxygen content | SNOMED | TRUE |  | 0.901 | 0 |
| 3019402 | Monocytes Abnormal/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.899 | 0 |
| 3040708 | Monocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.898 | 25,350 |
| 3012055 | Complement C4d [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.896 | 0 |
| 3011198 | Toxoplasma gondii IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.896 | 0 |
| 40758898 | Direct antiglobulin test.IgM specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.894 | 0 |
| 3033173 | Hemoglobin [Presence] in Specimen | LOINC | TRUE |  | 0.894 | 153,620 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.893 | 58,800 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 1,335,220 |
| 3037577 | Monocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.892 | 68,730 |
| 3037855 | Complement C3 fragment [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.888 | 0 |
| 3006637 | Toxoplasma gondii IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.888 | 0 |
| 3032917 | Immature eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3031141 | Monocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 1,329,820 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.887 | 102,610 |
| 3016825 | Microscopic observation [Identifier] in Body fluid by Cyto stain | LOINC | TRUE |  | 0.885 | 2,530 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 11,070 |
| 3043387 | Monocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.885 | 78,870 |
| 3008905 | Diffusion capacity.carbon monoxide | LOINC | TRUE |  | 0.884 | 69,320 |
| 3031781 | Immature monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 3028874 | Hemoglobin [Presence] in Body fluid | LOINC | TRUE |  | 0.884 | 0 |
| 40758896 | Direct antiglobulin test.IgA specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.883 | 2,180 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.882 | 36,630 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.882 | 28,650 |
| 44787042 | Monocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3029581 | Direct antiglobulin test.unspecified reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.880 | 928,130 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.878 | 55,160 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.878 | 48,290 |
| 3021901 | Oxygen saturation in Capillary blood | LOINC | TRUE |  | 0.878 | 682,180 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 0.878 | 3,100,570 |
| 3016123 | Toxoplasma gondii IgG Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.878 | 1,700 |
| 3010475 | Direct antiglobulin test.complement specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.877 | 21,140 |
| 40767503 | Oxygen content in Capillary blood by calculation | LOINC | TRUE | % | 0.877 | 0 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.876 | 9,610 |
| 3013758 | Toxoplasma gondii IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.875 | 4,450 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.875 | 0 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.873 | 8,120 |
| 3042424 | Monocytoid cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.873 | 17,060 |
| 3025986 | Microscopic observation [Identifier] in Specimen by Cyto stain | LOINC | TRUE |  | 0.872 | 43,000 |
| 3013084 | Monocytes Abnormal/Leukocytes in Blood | LOINC | TRUE | % | 0.872 | 0 |
| 3012512 | Microscopic observation [Identifier] in Sputum by Cyto stain | LOINC | TRUE |  | 0.872 | 0 |
| 44787047 | Eosinophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.871 | 0 |
| 1617445 | Oxygen content in Central venous blood | LOINC | TRUE | mol/L | 0.871 | 0 |
| 3036563 | Toxoplasma gondii Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.868 | 0 |
| 3031793 | Immature monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.868 | 0 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.866 | 11,072,790 |
| 3019847 | Complement C3b-C4b receptor [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.866 | 0 |
| 3021855 | Mononuclear cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.865 | 4,680 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 0.865 | 52,179,580 |
| 3026260 | Monocytes Abnormal [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.865 | 7,850 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.865 | 64,780 |
| 3026397 | Monocytes+Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.865 | 40,970 |
| 3016719 | Toxoplasma gondii IgM Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.864 | 0 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.864 | 3,880,820 |
| 42870577 | Diffusion capacity.carbon monoxide/Alveolar volume adjusted for hemoglobin | LOINC | TRUE |  | 0.863 | 0 |
| 3017620 | Toxoplasma gondii IgM Ab [Titer] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 1 | 0.862 | 0 |
| 40762049 | Direct antiglobulin test.complement C3b+C4d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.862 | 6,500 |
| 3032929 | Immature eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 3044904 | Oxygen content in Blood | LOINC | TRUE | mol/L | 0.861 | 655,970 |
| 40763483 | Toxoplasma gondii IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.861 | 0 |
| 40758895 | Direct antiglobulin test.complement C3d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.860 | 2,280 |
| 3040034 | Microscopic observation [Identifier] in Urine by Wright stain | LOINC | TRUE |  | 0.860 | 0 |
| 44787043 | Monocytes/Leukocytes in Cord blood | LOINC | TRUE | % | 0.860 | 0 |
| 3018975 | Free Hemoglobin [Presence] in Plasma | LOINC | TRUE |  | 0.858 | 0 |
| 3031805 | Promonocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.858 | 66,730 |
| 3038224 | Microscopic observation [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.854 | 15,257,480 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.853 | 0 |
| 3033354 | Complement C3d [Entitic number] in Red Blood Cells | LOINC | TRUE |  | 0.853 | 0 |
| 1175791 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells --after transfusion reaction | LOINC | TRUE |  | 0.852 | 0 |
| 40759592 | Direct antiglobulin test.complement C3c specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.851 | 0 |
| 3041888 | Hemoglobin H [Presence] in Blood | LOINC | TRUE |  | 0.849 | 0 |
| 3020263 | G Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.849 | 0 |
| 3028626 | Oxygen [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.849 | 682,270 |
| 3046299 | Protein.monoclonal [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.848 | 952,780 |
| 3020119 | I Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.848 | 0 |
| 3003573 | C Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.848 | 4,960 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.847 | 25,700 |
| 3003745 | Microscopic observation [Identifier] in Urine by Gram stain | LOINC | TRUE |  | 0.847 | 545,280 |
| 40762365 | Oxygen content in Arterial blood by calculation | LOINC | TRUE | % | 0.846 | 3,191,940 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.846 | 252,239,060 |
| 40763791 | Oxygen content in Venous blood by calculation | LOINC | TRUE | % | 0.846 | 7,280 |
| 3035351 | Complement+Immunoglobulin [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.845 | 20,820 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.845 | 0 |
| 3034776 | A Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.842 | 0 |
| 40771499 | Rg Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.837 | 0 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.837 | 2,280,550 |
| 3032072 | Eosinophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.836 | 1,110 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 40758729 | Microscopic observation [Identifier] in Peritoneal fluid by Cyto stain | LOINC | TRUE |  | 0.835 | 0 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.833 | 30,240,600 |
| 3005724 | B Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.831 | 0 |
| 3964978 | Ge3 Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.826 | 0 |
| 3006400 | Diffusion capacity.carbon monoxide adjusted for hemoglobin | LOINC | TRUE |  | 0.823 | 8,000 |
| 3017645 | D Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.821 | 11,870 |
| 40759046 | IgM [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.821 | 0 |
| 3033593 | V Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.820 | 0 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.820 | 45,060 |
| 3035970 | Hemoglobin Denver [Presence] in Blood | LOINC | TRUE |  | 0.815 | 0 |
| 3037765 | U Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.813 | 0 |
| 3029379 | Protein.monoclonal band 4 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.809 | 0 |
| 3040522 | Hemoglobin M [Presence] in Blood | LOINC | TRUE |  | 0.808 | 0 |
| 1617299 | Diffusion capacity.carbon monoxide/Predicted | LOINC | TRUE |  | 0.805 | 0 |
| 3045398 | Protein.monoclonal [Units/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.803 | 1,530 |
| 3035797 | Protein.monoclonal band 2 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.799 | 98,300 |
| 3017572 | Hemoglobin A2 [Presence] in Blood | LOINC | TRUE |  | 0.799 | 60,970 |
| 1616654 | Oxygen [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.792 | 0 |
| 40483539 | Capillary oxygen saturation | SNOMED | TRUE |  | 0.791 | 0 |
| 40757541 | Direct antiglobulin test.complement C3 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.790 | 18,900 |
| 3029338 | Protein.monoclonal band 3 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.790 | 59,730 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.789 | 1,936,440 |
| 40759043 | IgG [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.789 | 0 |
| 3046859 | Protein.monoclonal/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.786 | 83,190 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.786 | 32,190 |
| 1617225 | Diffusion capacity.carbon monoxide --pre bronchodilation | LOINC | TRUE |  | 0.785 | 0 |
| 3015145 | Diffusion capacity.carbon monoxide Predicted | LOINC | TRUE |  | 0.782 | 0 |
| 1616566 | Diffusion capacity.carbon monoxide --post bronchodilation | LOINC | TRUE |  | 0.777 | 0 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.776 | 417,580 |
| 3023465 | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.775 | 2,355,980 |
| 3039818 | Protein.monoclonal [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.771 | 20,630 |
| 40767504 | Oxygen content in Arterial cord blood by calculation | LOINC | TRUE | % | 0.770 | 0 |
| 1176181 | Protein electrophoresis and M protein isotype panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 40762366 | Oxygen capacity [Volume Fraction] in Arterial blood | LOINC | TRUE | % | 0.765 | 98,620 |
| 4265529 | Carbon monoxide diffusing capacity measurement | SNOMED | TRUE |  | 0.763 | 3,013,090 |
| 3023300 | Diffusion capacity/Alveolar volume by Single breath.carbon monoxide+Helium | LOINC | TRUE |  | 0.753 | 0 |
| 3029708 | Protein.monoclonal band 4/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.752 | 0 |
| 3043747 | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.752 | 489,520 |
| 37471414 | Single breath carbon monoxide diffusing capacity | SNOMED | FALSE |  | 0.752 | 0 |
| 1988175 | Protein.monoclonal band 2 [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.745 | 0 |
| 3012384 | IgM [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.745 | 0 |
| 3029713 | Protein.monoclonal band 1 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.744 | 180,750 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1742 | -jo-1 |  |  | 819 | 714 | 100% | name | 100 |  |  | A[17] | NEG 97% |  |  |  |  | Jo-1 extractable nuclear Ab [Presence] in Serum |
| 1743 | -mono | % | ratio | 1159 | 333 | 100% | name+unit+values | 0 | [0.069, 0.078, 0.084, 0.089, 0.096, 0.102, 0.11, 0.119, 0.139] |  | A[495] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 1744 | 4078u-syto-1 |  |  | 796 | 340 | 100% | name | 100 |  |  | A[12] |  |  |  |  |  | Microscopic observation [Identifier] in Urine by Cyto stain |
| 1745 | ab-to2c | ml/dl | ml/dl | 1861 | 616 | 96% | name+unit+values | 3.39 | [11.3, 11.8, 12.3, 12.9, 13.4, 14.1, 14.9, 16, 17.4] | AM[15.8,25] | A[1414] |  |  |  | Arterial blood |  | Oxygen content in Arterial blood |
| 1746 | b-eosin | e9/l | e9/l | 33276 | 12749 | 100% | name+unit+values | 0 | [0.04, 0.08, 0.11, 0.14, 0.17, 0.21, 0.25, 0.32, 0.44] | AF[0.03,0.44] AM[0.03,0.44] MF[0.03,0.44] MM[0.03,0.44] | N[8];A[5579] |  |  |  | Blood |  | Eosinophils [#/volume] in Blood |
| 1747 | b-mon | e9/l | e9/l | 1247 | 521 | 98% | name+unit+values | 0 | [0.37, 0.42, 0.47, 0.51, 0.56, 0.61, 0.66, 0.77, 0.91] |  | N[600];A[89];H[113] |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 1748 | b-mono | % | % | 4619 | 1317 | 6% | name+unit+values | 0 | [6, 7, 8, 9, 9.3, 10, 11, 12, 14] | AF[1,11] AM[1,11] MF[1,11] | A[625] |  |  |  | Blood |  | Monocytes/100 leukocytes in Blood |
| 1749 | b-mono | e9/l | e9/l | 69738 | 13435 | 94% | name+unit+values | 0 | [0.33, 0.4, 0.49, 0.5, 0.6, 0.62, 0.7, 0.8, 0.94] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] MM[0.2,0.8] | N[12097];A[10880];L[18];H[737] |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 1750 | cb-to2c | % | % | 7533 | 2851 | 45% | name+unit+values | 0 | [11.8, 13.2, 14.2, 15.1, 15.9, 16.8, 17.7, 18.6, 20] |  |  |  |  |  | Capillary blood |  | Oxygen content in Capillary blood |
| 1751 | cb-to2c | ml/dl | ml/dl | 8900 | 4949 | 53% | name+unit+values | 2.22 | [12, 13.5, 14.7, 15.6, 16.5, 17.4, 18.1, 19, 20.2] |  |  |  |  |  | Capillary blood |  | Oxygen content in Capillary blood |
| 1752 | e-coomc3d |  |  | 3676 | 2365 | 100% | name | 100 |  |  | N[1394];A[75] | POS 11%, NEG 15% |  |  | Erythrocyte |  | Complement C3d [Presence] on Red Blood Cells |
| 1753 | e-coomigg |  |  | 3678 | 2366 | 100% | name | 100 |  |  | N[1391];A[190] | POS 32%, NEG 6% |  |  | Erythrocyte |  | IgG [Presence] on Red Blood Cells |
| 1754 | eosin | % | % | 18343 | 13259 | 97% | name+unit+values | 0 | [1, 1.5, 1.9, 2.3, 2.7, 3.2, 3.8, 4.5, 5.9] | AF[1,6] AM[1,6] MF[1,6] | L[1633];H[1698] |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 1755 | hb-o |  |  | 3796 | 1377 | 100% | name | 100 |  |  | A[1475] | NEG 61% |  |  | Hemoglobin | Qualitative test (also semi-quantitative) | Hemoglobin [Presence] |
| 1756 | jo-1 |  |  | 1509 | 1322 | 98% | name | 100 |  |  | N[26];A[7] | POS 1%, NEG 85%, BELOW 4% |  | Fonokardiografia, suppea |  |  | Jo-1 extractable nuclear Ab [Presence] in Serum |
| 1757 | l-eos-m | % | % | 7452 | 2232 | 91% | name+unit+values | 0.01 | [0, 0, 1, 1, 1, 2, 3, 3.5, 5] | AF[1,6] AM[1,6] | N[17];A[2746] |  |  |  | Leukocyte | Supine (lying down) | Eosinophils/100 leukocytes in Blood by Manual count |
| 1758 | l-eos-m |  |  | 775 | 356 | 9% | name+values | 47.23 | [0, 0, 1, 1, 1, 2, 3, 3, 5] | AF[1,6] AM[1,6] | N[38];A[286] |  |  |  | Leukocyte | Supine (lying down) | Eosinophils/100 leukocytes in Blood by Manual count |
| 1759 | l-eosin | % | % | 103921 | 22348 | 100% | name+unit+values | 0 | [1, 1, 2, 2, 3, 3, 4, 5, 6] | AF[1,5] AM[1,5] MF[1,5] MM[1,5] | A[24712] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 1760 | l-mon | % | % | 14839 | 4101 | 90% | name+unit+values | 0 | [5.8, 7, 7.7, 8.1, 9, 9.7, 10.4, 11.4, 13] | AF[1,11] AM[1,11] MF[1,11] | A[1884] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 1761 | l-mon | e9/l | e9/l | 1709 | 614 | 10% | name+unit+values | 0 | [0.4, 0.4, 0.5, 0.5, 0.6, 0.6, 0.7, 0.8, 1] | AF[0.2,0.8] AM[0.2,0.8] | A[365] |  |  |  | Leukocyte |  | Monocytes [#/volume] in Blood |
| 1762 | l-mono | % | % | 65566 | 14530 | 97% | name+unit+values | 0 | [4, 6, 7, 8, 9, 9.2, 10, 11.6, 14] | AF[3,11] AM[3,11] MF[3,10] MM[3,10] | N[7418];A[19187];H[134] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 1763 | l-mono | e9/l | e9/l | 1397 | 432 | 2% | name+unit+values | 0 | [0.38, 0.45, 0.5, 0.55, 0.6, 0.67, 0.76, 0.89, 1.07] | AF[0.2,0.8] AM[0.2,0.8] | A[378] |  |  |  | Leukocyte |  | Monocytes [#/volume] in Blood |
| 1764 | l-mono+muu | % | % | 1440 | 1221 | 100% | name+unit+values | 0 | [4.6, 5.9, 6.9, 7.9, 8.7, 9.7, 10.7, 11.9, 13.9] | AF[2,12] AM[2,12] MF[2,12] MM[2,12] | L[6];H[279] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 1765 | l-monos-m | % | % | 6557 | 2000 | 89% | name+unit+values | 0 | [1.5, 3, 4, 5, 6, 7, 8, 10, 14] | AF[4,12] AM[4,12] | N[18];A[2701] |  |  |  | Leukocyte | Supine (lying down) | Monocytes/100 leukocytes in Blood by Manual count |
| 1766 | l-monos-m |  |  | 773 | 354 | 11% | name+values | 47.22 | [1, 2, 3, 4, 5, 6, 8, 10, 15] | AF[4,12] AM[4,12] | N[60];A[363] |  |  |  | Leukocyte | Supine (lying down) | Monocytes/100 leukocytes in Blood by Manual count |
| 1767 | l:e-coombo |  |  | 663 | 630 | 100% | name | 100 |  |  | N[46] | POS 11%, NEG 85% |  |  |  |  | Direct antiglobulin test [Presence] on Red Blood Cells |
| 1768 | li-mononuk | % | % | 632 | 489 | 38% | name+unit+values | 63.13 | [19, 33, 42, 60, 73, 90, 97, 99, 100] | AF[94,100] AM[94,100] | A[139] |  |  |  | Cerebrospinal fluid |  | Mononuclear cells/100 leukocytes in Cerebral spinal fluid |
| 1769 | li-mononuk |  |  | 1049 | 907 | 62% | name | 100 |  | AF[94,100] AM[94,100] |  |  |  |  | Cerebrospinal fluid |  | Mononuclear cells/100 leukocytes in Cerebral spinal fluid |
| 1770 | m-komp-1 | g/l | g/l | 1119 | 135 | 72% | name+unit+values | 0 | [2.1, 2.9, 4.2, 6.2, 8.1, 10.4, 12.7, 17.3, 26.3] |  |  |  |  |  | Muscle |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1771 | mkomp-1 | g/l | g/l | 785 | 196 | 35% | name+unit+values | 0 | [1.8, 2.4, 3.5, 4.9, 6.7, 8.8, 12.2, 16.8, 23.2] |  |  |  |  |  |  |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1772 | mkomp-1 |  |  | 1475 | 981 | 65% | name | 100 |  |  | N[8] |  |  |  |  |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1773 | mkomp-2 |  |  | 2222 | 1131 | 99% | name | 100 |  |  | N[10] |  |  |  |  |  | M-protein 2 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1774 | mkomp-3 |  |  | 2244 | 1137 | 100% | name | 100 |  |  | N[10] |  |  |  |  |  | M-protein 3 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1775 | mon | % | % | 685 | 113 | 50% | name+unit+values | 0 | [3.7, 4.3, 4.6, 4.9, 5.2, 5.5, 5.8, 6.2, 6.9] |  | A[92] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 1776 | mon | e9/l | e9/l | 690 | 113 | 50% | name+unit+values | 0 | [0.2, 0.3, 0.3, 0.3, 0.4, 0.4, 0.4, 0.5, 0.5] |  |  |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 1777 | mono | % | % | 55481 | 16824 | 69% | name+unit+values | 0 | [5.9, 7, 8, 8, 9, 10, 11, 12, 14] | AF[1,11] AM[1,11] MF[1,11] MM[1,11] | N[610];A[13832];L[11];H[43] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 1778 | mono | e9/l | e9/l | 24494 | 9206 | 31% | name+unit+values | 0 | [0.38, 0.44, 0.5, 0.55, 0.6, 0.67, 0.73, 0.82, 1] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] MM[0.2,0.8] | A[5586] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 1779 | pf-mononuk | % | % | 836 | 618 | 81% | name+unit+values | 5.14 | [23, 45, 63, 74, 82, 89, 93, 96, 98] |  |  |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 1780 | pt-dcosb-x |  |  | 2245 | 1628 | 100% | name | 100 |  |  | N[10] |  |  |  | Patient |  | Diffusion capacity.carbon monoxide [Volume/time/pressure] |
| 1781 | s-mkomp-1 | g/l | g/l | 38717 | 15913 | 99% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.7, 2.5, 5.9, 12.3] | AF[0,0] AM[0,0] MF[0,0] | N[11199];A[6302];H[7285] |  |  |  | Serum |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1782 | s-mkomp-1 |  |  | 565 | 431 | 1% | name | 100 |  |  | N[19] |  |  |  | Serum |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1783 | s-mkomp-2 | g/l | g/l | 31414 | 13265 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[0,0] AM[0,0] MF[0,0] | N[14617];A[666];H[1077] |  |  |  | Serum |  | M-protein 2 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1784 | s-mkomp-2 |  |  | 761 | 521 | 2% | name | 100 |  |  | N[19] |  |  |  | Serum |  | M-protein 2 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1785 | s-mkomp-3 | g/l | g/l | 29807 | 12419 | 95% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[0,0] AM[0,0] MF[0,0] | N[15358];A[122];H[205] |  |  |  | Serum |  | M-protein 3 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1786 | s-mkomp-3 |  |  | 1545 | 921 | 5% | name | 100 |  |  | N[19] |  |  |  | Serum |  | M-protein 3 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1787 | s-mkomp-4 | g/l | g/l | 29682 | 12317 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[0,0] AM[0,0] MF[0,0] | N[15512] |  |  |  | Serum |  | M-protein 4 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1788 | s-toxocf |  |  | 924 | 787 | 88% | name | 99.03 |  |  | N[32] | BELOW 97% |  |  | Serum |  | Toxoplasma gondii Ab [Titer] in Serum by Complement fixation |
| 1789 | sy-mononuk | % | % | 2080 | 1359 | 55% | name+unit+values | 15.34 | [6, 10, 14, 20, 28, 39, 53, 72, 89] |  | N[12] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 1790 | sy-mononuk |  |  | 1403 | 1113 | 37% | name+values | 85.82 | [0.18, 0.38, 0.75, 4, 11, 18, 27, 50, 66] |  | N[11] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 1791 | u-syto-1 |  |  | 10816 | 4978 | 100% | name | 100 |  |  | N[159];A[72] |  |  |  | Urine |  | Microscopic observation [Identifier] in Urine by Cyto stain |
| 1792 | vb-to2c | ml/dl | ml/dl | 801 | 113 | 97% | name+unit+values | 3 | [8.1, 9.4, 10.1, 10.9, 12, 13.1, 14.2, 14.9, 16.4] |  | A[343] |  |  |  | Venous blood |  | Oxygen content in Venous blood |

