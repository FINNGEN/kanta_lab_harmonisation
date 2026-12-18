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
Here is group 1146.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 233,686,740 |
| 3016771 | Amylase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 7,957,750 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 12,736,890 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 255,264,390 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 267,035,210 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 64,780 |
| 3035611 | Eosinophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 31,280 |
| 3026910 | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 38,093,470 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,504,690 |
| 3042602 | Urea [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3039815 | Urea [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3022640 | Eosinophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 126,470 |
| 3000494 | Fungus identified in Specimen by Culture | LOINC | TRUE |  | 0.969 | 543,550 |
| 3002951 | Fungus identified in Skin by Culture | LOINC | TRUE |  | 0.968 | 159,350 |
| 46236951 | Amylase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.965 | 25,350 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.960 | 64,100 |
| 40760949 | Eosinophils/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.952 | 0 |
| 1469856 | Bacteria identified in Mother's milk by Culture | LOINC | TRUE |  | 0.951 | 0 |
| 3005685 | Amylase.salivary [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.949 | 6,430 |
| 3010034 | Eosinophils/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.948 | 34,500 |
| 40760503 | Eosinophils/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.946 | 22,680 |
| 3038413 | Eosinophils/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.945 | 20,480 |
| 3018948 | Eosinophils/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.941 | 53,180 |
| 3016417 | Amylase.pancreatic [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.939 | 13,270 |
| 3014729 | Amylase.P1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.935 | 0 |
| 3016625 | Amylase S1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.933 | 0 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.930 | 16,160 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.926 | 1,803,510 |
| 3024461 | Microorganism identified in Specimen by Culture | LOINC | TRUE |  | 0.924 | 3,642,490 |
| 3004155 | Amylase S2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.924 | 0 |
| 3034104 | Urea nitrogen [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.923 | 133,530 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.923 | 4,637,190 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.920 | 169,163,810 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.918 | 11,270 |
| 3001110 | Alkaline phosphatase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.918 | 1,880,530 |
| 3022164 | Urea nitrogen [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.918 | 35,780 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.917 | 153,493,630 |
| 3009039 | Amylase.P2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.916 | 0 |
| 40771878 | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting | LOINC | TRUE | U/L | 0.915 | 0 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 1,283,810 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 0 |
| 3020233 | Acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 8,620 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.912 | 1,650 |
| 46236724 | Urea [Molar ratio] in Serum or Plasma --post dialysis/pre dialysis | LOINC | TRUE | 1 | 0.912 | 0 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.911 | 17,390 |
| 3037597 | Macroamylase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.910 | 1,180 |
| 3045560 | Bacteria # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.907 | 191,810 |
| 3004501 | Glucose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 740,310,710 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.905 | 0 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.903 | 0 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.903 | 30,130 |
| 3013607 | Fungus # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.902 | 152,390 |
| 3019298 | Eosinophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.900 | 89,410 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 0.899 | 85,160 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.895 | 1,859,200 |
| 3046647 | Bacteria # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.895 | 119,400 |
| 3014948 | Fungus # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.895 | 151,960 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.893 | 0 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 1,335,220 |
| 3023764 | Bacteria identified in Specimen by Respiratory culture | LOINC | TRUE |  | 0.892 | 1,460,670 |
| 3011033 | Fungus # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 151,950 |
| 3045058 | Bacteria # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 149,150 |
| 3043867 | Bacteria # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3046138 | Fungus # 5 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.889 | 9,610 |
| 3027244 | Fungus identified in Specimen by Environmental culture | LOINC | TRUE |  | 0.889 | 7,540 |
| 3044420 | Bacteria # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.888 | 0 |
| 3028465 | Gamma glutamyl transferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.888 | 12,653,490 |
| 3052845 | Fungus # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.888 | 0 |
| 3032917 | Immature eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3032072 | Eosinophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.884 | 1,110 |
| 3029977 | Fungus # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.883 | 0 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.882 | 36,630 |
| 3049736 | Fungus # 7 identified in Specimen by Culture | LOINC | TRUE |  | 0.881 | 0 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.880 | 0 |
| 3033427 | Fungus identified in Specimen | LOINC | TRUE |  | 0.879 | 3,560 |
| 3028515 | Gamma glutamyl transferase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.879 | 0 |
| 40762876 | Glucose [Moles/volume] in Serum or Plasma --3 PM specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 1616911 | Urea [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3045291 | Glucose [Moles/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.874 | 622,780 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.873 | 3,902,940 |
| 44787047 | Eosinophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.871 | 0 |
| 3043203 | Urea [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.869 | 0 |
| 3016487 | Eosinophils/Leukocytes in Pericardial fluid by Manual count | LOINC | TRUE | % | 0.869 | 2,760 |
| 3012610 | Eosinophils/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.868 | 0 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.868 | 80,500 |
| 3042503 | Neutrophils/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.865 | 4,430 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.864 | 23,920 |
| 3010307 | Gamma glutamyl transferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE |  | 0.864 | 0 |
| 3044105 | Urea [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | mmol/L | 0.863 | 0 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.862 | 0 |
| 3032929 | Immature eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 3024641 | Urea nitrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.861 | 1,499,880 |
| 3019439 | Fungus identified in Tissue by Culture | LOINC | TRUE |  | 0.860 | 8,120 |
| 3053158 | Urea [Moles/volume] in Dialysis fluid --overnight | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 46235781 | Urea [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 3031163 | Eosinophils [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.858 | 16,350 |
| 3020829 | Basophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.857 | 88,090 |
| 43055354 | Eosinophils/Leukocytes [Pure number fraction] in Cerebral spinal fluid by Manual count | LOINC | TRUE |  | 0.856 | 0 |
| 3044688 | Urea [Moles/volume] in Dialysis fluid --4 hour specimen | LOINC | TRUE | mmol/L | 0.853 | 0 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.852 | 68,730 |
| 43055315 | Eosinophils/Leukocytes [Pure number fraction] in Synovial fluid by Manual count | LOINC | TRUE |  | 0.852 | 0 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.849 | 4,810 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.847 | 25,700 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.846 | 252,239,060 |
| 1469485 | Fungus identified in Pus by Culture | LOINC | TRUE |  | 0.842 | 0 |
| 3048921 | Eosinophils [Presence] in Specimen by Light microscopy | LOINC | TRUE |  | 0.841 | 22,800,600 |
| 3035133 | Fungus identified in Wound by Culture | LOINC | TRUE |  | 0.840 | 11,950 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 3005433 | Fungus identified in Nail by Culture | LOINC | TRUE |  | 0.835 | 5,760 |
| 3040615 | Basophils/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.835 | 20,480 |
| 37208636 | Gamma-glutamyl transferase enzyme activity in plasma | SNOMED | TRUE |  | 0.834 | 0 |
| 3022979 | Gamma glutamyl cysteine synthetase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.833 | 0 |
| 648148 | Epithelial cells [Presence] in Bronchial specimen by Light microscopy | LOINC | FALSE |  | 0.832 | 0 |
| 3009171 | Fungus identified in Blood by Culture | LOINC | TRUE |  | 0.830 | 8,250 |
| 3000186 | Fungus identified in Aspirate by Culture | LOINC | TRUE |  | 0.830 | 17,260 |
| 3013721 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.829 | 244,847,400 |
| 37208637 | Gamma-glutamyl transferase enzyme activity in serum | SNOMED | TRUE |  | 0.828 | 0 |
| 3002844 | Eosinophils [Presence] in Specimen by Wright stain | LOINC | TRUE |  | 0.827 | 16,900 |
| 3019359 | Fungus identified in Hair by Culture | LOINC | TRUE |  | 0.825 | 0 |
| 3000372 | Fungus identified in Isolate by Culture | LOINC | TRUE |  | 0.824 | 10,330 |
| 3051273 | Basophils/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.823 | 0 |
| 40762526 | Lymphocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.822 | 4,430 |
| 3026365 | Gamma glutamyl transferase [Enzymatic activity/volume] in Semen | LOINC | TRUE | U/L | 0.821 | 0 |
| 36032012 | Gamma glutamyl transferase [Enzymatic activity/volume] in DBS | LOINC | TRUE | U/L | 0.821 | 0 |
| 40770433 | Eosinophils [#/volume] in Pleural fluid from Fetus | LOINC | TRUE | 10*6/L | 0.814 | 0 |
| 3006210 | Bacteria identified in Milk by Aerobe culture | LOINC | TRUE |  | 0.814 | 0 |
| 3029802 | Eosinophils [Presence] in Sputum by Hansel stain | LOINC | TRUE |  | 0.810 | 0 |
| 3011136 | Eosinophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.805 | 7,070 |
| 40770987 | Eosinophils [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.803 | 0 |
| 3024684 | Eosinophils [Presence] in Sputum by Wright stain | LOINC | TRUE |  | 0.799 | 0 |
| 43055306 | Eosinophils/Leukocytes [Pure number fraction] in Pleural fluid by Manual count | LOINC | TRUE |  | 0.794 | 0 |
| 646576 | Leukocytes [Presence] in Bronchial specimen by Light microscopy | LOINC | FALSE |  | 0.790 | 0 |
| 43055289 | Eosinophils/Leukocytes [Pure number fraction] in Bronchial specimen by Manual count | LOINC | TRUE |  | 0.789 | 0 |
| 3015055 | Bacteria identified in Amniotic fluid by Culture | LOINC | TRUE |  | 0.782 | 0 |
| 40770427 | Eosinophils [#/volume] in Pericardial fluid | LOINC | TRUE | 10*6/L | 0.779 | 0 |
| 36305541 | Fungus identified in Mouth by Culture | LOINC | TRUE |  | 0.778 | 1,120 |
| 3019415 | Bacteria identified in Food by Culture | LOINC | TRUE |  | 0.778 | 0 |
| 36659777 | Mycobacterial stain and culture panel - Specimen | LOINC | TRUE |  | 0.776 | 0 |
| 4296649 | Mycology microscopy, culture and sensitivities | SNOMED | TRUE |  | 0.776 | 0 |
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 0.775 | 6,429,010 |
| 3025941 | Bacteria identified in Stool by Culture | LOINC | TRUE |  | 0.773 | 307,380 |
| 1469798 | Fungus identified in Vaginal fluid by Culture | LOINC | TRUE |  | 0.773 | 0 |
| 3038590 | Bacteria identified in Semen by Culture | LOINC | TRUE |  | 0.767 | 0 |
| 37020517 | Yeast identified in Upper respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.766 | 0 |
| 43533982 | Bacteria identified in Mouth by Culture | LOINC | TRUE |  | 0.765 | 58,690 |
| 1091932 | Fungus identified in Throat by Culture | LOINC | TRUE |  | 0.765 | 0 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 0.760 | 598,290 |
| 1470012 | Fungus identified in Urethra by Culture | LOINC | TRUE |  | 0.757 | 0 |
| 37397870 | Fungal microscopy | SNOMED | TRUE |  | 0.753 | 0 |
| 46235752 | Fungus identified in Nose by Culture | LOINC | TRUE |  | 0.751 | 0 |
| 3001355 | Fungus identified in Sputum by Culture | LOINC | TRUE |  | 0.751 | 82,020 |
| 1469478 | Fungus identified in Semen by Culture | LOINC | TRUE |  | 0.747 | 0 |
| 40771453 | Erythrocytes [Presence] in Dialysis fluid | LOINC | TRUE |  | 0.747 | 0 |
| 4165398 | Mycology culture | SNOMED | TRUE |  | 0.736 | 218,240 |
| 1761571 | Yeast and Candida sp identification panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.735 | 0 |
| 3039479 | Monocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.727 | 4,430 |
| 37398651 | Culture for fungi | SNOMED | TRUE |  | 0.727 | 0 |
| 4151551 | Fungus detected in specimen by direct microscopy | SNOMED | TRUE |  | 0.716 | 0 |
| 4015310 | Fungal culture, skin, with isolation | SNOMED | TRUE |  | 0.709 | 1,450 |
| 3006601 | Urea nitrogen [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.684 | 10,400 |
| 3966666 | Urea [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.683 | 0 |
| 3042592 | Urea [Moles/volume] in 24 hour Dialysis fluid | LOINC | TRUE | mmol/L | 0.672 | 0 |
| 37208931 | Kt/V (clearance multiplied by time divided by volume) by combined peritoneal dialysate and urine method | SNOMED | TRUE |  | 0.669 | 0 |
| 645730 | Urea [Measurement] in Dialysis fluid | LOINC | FALSE |  | 0.668 | 0 |
| 3040475 | Urea [Moles/time] in 24 hour Dialysis fluid | LOINC | TRUE | mmol/(24.h) | 0.660 | 0 |
| 3053280 | Urea nitrogen [Mass ratio] in Serum or Plasma--post dialysis/pre dialysis | LOINC | TRUE | % | 0.656 | 0 |
| 37208932 | Kt/V (clearance multiplied by time divided by volume) for haemodialysis | SNOMED | TRUE |  | 0.654 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6507 | -dialyysinjälkeen,p-urea | mmol/l | mmol/l | 236 | 74 | 100% | name+unit+values | 0 | [3.1, 3.7, 4.2, 4.5, 5.1, 5.6, 6.3, 7.3, 8.9] |  | N[51] |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 6508 | -ennendialyysiä,p-urea | mmol/l | mmol/l | 271 | 74 | 100% | name+unit+values | 0 | [12, 14.4, 16, 17.4, 18.1, 19.3, 20.7, 22.7, 25.5] |  | N[60] |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 6509 | -hygvi |  |  | 276 | 39 | 100% | name | 100 |  |  |  |  | -Hygienianäyte, viljely |  |  |  | Bacteria identified in Specimen by Culture |
| 6510 | bf-eos |  |  | 199 | 197 | 100% | name | 100 |  |  |  | NEG 54% |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Bronchial fluid |  | Eosinophils [Presence] in Bronchial specimen |
| 6511 | di-eos | % | % | 130 | 18 | 30% | name+unit | 0 |  |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Dialysis fluid |  | Eosinophils/100 leukocytes in Dialysis fluid |
| 6512 | di-eos |  |  | 308 | 16 | 70% | name | 100 |  |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Dialysis fluid |  | Eosinophils in Dialysis fluid |
| 6513 | eos | % | % | 64284 | 17994 | 93% | name+unit+values | 0 | [0, 1, 2, 2, 3, 3, 4, 5, 7] | AF[1,5] AM[1,5] MF[1,5] MM[1,5] | N[8873];A[20038];L[54];H[958] |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös |  |  | Eosinophils/100 leukocytes in Blood |
| 6514 | eos | e9/l | e9/l | 4351 | 591 | 6% | name+unit+values | 0 | [0, 0, 0.01, 0.07, 0.11, 0.16, 0.21, 0.28, 0.41] | AF[0.01,0.4] AM[0.01,0.4] | A[1558] |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös |  |  | Eosinophils [#/volume] in Blood |
| 6515 | eos |  |  | 217 | 179 | 0% | name | 100 |  | AF[0,6] AM[0,6] | N[6] |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös |  |  | Eosinophils/100 leukocytes in Blood |
| 6516 | hiiva,viljely,limakalvo |  |  | 179 | 146 | 100% | name | 100 |  |  | A[55] |  |  |  |  |  | Yeast identified in Mucous membrane by Culture |
| 6517 | hygienianäyte,viljely,äidinmaito |  |  | 111 | 16 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Breast milk by Culture |
| 6518 | li-eos | % | % | 231 | 154 | 75% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 7] |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Cerebrospinal fluid |  | Eosinophils/100 leukocytes in Cerebral spinal fluid |
| 6519 | mm-hygienianäyte,viljely(äidinmaito) |  |  | 190 | 12 | 100% | name | 100 |  |  |  |  |  |  | Maternal milk |  | Bacteria identified in Breast milk by Culture |
| 6520 | p-alkalinenfosfataasi,paikallisanalytiikka,kuivakemia | u/l | u/l | 420 | 355 | 100% | name+unit+values | 0 | [47, 56, 65, 70, 77, 85, 94, 109, 148] | AF[35,105] AM[35,105] | N[205];A[9];L[8];H[83] |  |  |  | Plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 6521 | p-amylaasi,paikallisanalytiikka,kuivakemia | u/l | u/l | 316 | 276 | 100% | name+unit+values | 0 | [31, 39, 45, 53, 60, 68, 77, 86, 109] | AF[25,120] AM[25,120] | N[184];A[7];L[8];H[17] |  |  |  | Plasma |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 6522 | p-glukoosi,paikallisanalytiikka,kuivakemia | mmol/l | mmol/l | 212 | 193 | 100% | name+unit+values | 0 | [5.4, 5.8, 6.1, 6.3, 6.5, 7, 7.6, 8.6, 11.4] | AF[4,6] AM[4,6] | N[33];A[26];H[124] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 6523 | p-glutamyyliransferaasi,paikallisanalytiikka,kuivakemia | u/l | u/l | 211 | 191 | 95% | name+unit+values | 0 | [16, 19, 22, 26, 31, 39, 55, 80, 170] | AF[,40] AM[,60] | N[80];A[12];H[63] |  |  |  | Plasma |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 6524 | p-urea,10mindialyysinjälkeen | mmol/l | mmol/l | 214 | 35 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --10 minutes post dialysis |
| 6525 | p-urea,dialyysinjälkeen | mmol/l | mmol/l | 104 | 13 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 6526 | p-urea,ennendialyysiä | mmol/l | mmol/l | 224 | 35 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 6527 | pd-eos | % | % | 126 | 23 | 100% | name+unit | 0 |  |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Peritoneal dialysis fluid |  | Eosinophils/100 leukocytes in Peritoneal dialysis fluid |
| 6528 | pf-eos | % | % | 1318 | 992 | 82% | name+unit+values | 3.57 | [0, 0, 0, 0, 1, 1, 2, 3, 7] |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Pleural fluid |  | Eosinophils/100 leukocytes in Pleural fluid |
| 6529 | pf-eos |  |  | 299 | 243 | 18% | name | 100 |  |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Pleural fluid |  | Eosinophils in Pleural fluid |
| 6530 | pt-hemodialyysinteho(daugirdas) |  |  | 117 | 13 | 100% | name | 23.08 |  |  |  |  |  |  | Patient |  | Urea Kt/V [Ratio] by Daugirdas |
| 6531 | sieni,viljely(syvänäyte) |  |  | 155 | 112 | 100% | name | 100 |  |  | A[53] |  |  |  |  |  | Fungi identified in Specimen by Culture |
| 6532 | sieni,viljelyjanatiivi |  |  | 169 | 146 | 100% | name | 100 |  |  | N[21];A[61] |  |  |  |  |  | Fungi microscopy and culture panel - Specimen |
| 6533 | sk-sieni,viljely(pintasieni) |  |  | 122 | 106 | 100% | name | 100 |  |  | N[15] | NEG 64% |  |  | Skin |  | Fungi identified in Skin by Culture |
| 6534 | sy-eos | % | % | 361 | 204 | 80% | name+unit+values | 0 | [0, 0, 0, 0.1, 0.1, 0.3, 0.4, 0.7, 1.9] |  | N[6] |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Synovial fluid |  | Eosinophils/100 leukocytes in Synovial fluid |
| 6535 | urea,dialyysinjälkee | mmol/l | mmol/l | 234 | 37 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 6536 | urea,dialyysinjälkeen,plasmasta | mmol/l | mmol/l | 128 | 22 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 6537 | urea,ennendialyysia,plasmasta | mmol/l | mmol/l | 163 | 25 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 6538 | urea,ennendialyysiä | mmol/l | mmol/l | 247 | 37 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |

