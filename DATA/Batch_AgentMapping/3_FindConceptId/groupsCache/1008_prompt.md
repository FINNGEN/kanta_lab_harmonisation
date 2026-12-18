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
Here is group 1008.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 252,300 |
| 3000764 | Benzodiazepines [Presence] in Urine | LOINC | TRUE |  | 1.000 | 3,467,410 |
| 3007463 | Buprenorphine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 3,135,670 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 14,571,980 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,972,810 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,729,720 |
| 3022551 | Methylenedioxymethamphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 157,010 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 1.000 | 15,315,560 |
| 3045284 | traMADol [Presence] in Urine | LOINC | TRUE |  | 1.000 | 23,580 |
| 40761781 | Temperature of Urine | LOINC | TRUE | Cel | 1.000 | 81,410 |
| 3028064 | Tetrahydrocannabinol [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,599,510 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.963 | 9,018,420 |
| 3052141 | Buprenorphine+Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.937 | 132,200 |
| 40763812 | Methylenedioxyethylamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.934 | 338,020 |
| 3013542 | traMADol [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.930 | 223,770 |
| 3041060 | Methylenedioxymethamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 25,560 |
| 3029115 | Methylenedioxyamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.926 | 49,500 |
| 1092084 | Beta hydroxybutyrate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.926 | 0 |
| 3009272 | traMADol [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.925 | 728,920 |
| 3015116 | Methadone [Presence] in Specimen | LOINC | TRUE |  | 0.922 | 253,490 |
| 3039550 | Methamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.921 | 26,740 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.920 | 83,690 |
| 1260020 | traMADol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.920 | 0 |
| 3045942 | Benzodiazepines [Presence] in Specimen | LOINC | TRUE |  | 0.918 | 55,450 |
| 3045280 | Tetrahydrocannabinol [Presence] in Specimen | LOINC | TRUE |  | 0.917 | 46,710 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.917 | 634,720 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 59,780 |
| 4076931 | Amphetamine in urine | SNOMED | TRUE |  | 0.915 | 0 |
| 3020993 | Methylenedioxymethamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.912 | 113,380 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.912 | 71,900 |
| 3002148 | Methylenedioxymethamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.911 | 113,560 |
| 1001926 | Buprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.911 | 30,570 |
| 3038807 | Methylenedioxymethamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.910 | 7,380 |
| 3023022 | Amphetaminil [Presence] in Urine | LOINC | TRUE |  | 0.909 | 0 |
| 647106 | Designer benzodiazepines [Presence] in Urine | LOINC | FALSE |  | 0.908 | 0 |
| 3000144 | Amphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.904 | 3,980,010 |
| 3011402 | Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.904 | 246,110 |
| 3014028 | Methamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.903 | 155,360 |
| 3014603 | Buprenorphine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.903 | 745,350 |
| 3000201 | Tetrahydrocannabinol [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.900 | 2,313,680 |
| 3011112 | Carboxy tetrahydrocannabinol [Presence] in Urine | LOINC | TRUE |  | 0.898 | 20,550 |
| 3007682 | Benzodiazepines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.898 | 22,087,550 |
| 3003071 | Tetrahydrocannabinol [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 18,060 |
| 3003017 | Amphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 159,220 |
| 3035732 | Benzodiazepines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 645,360 |
| 3007771 | Amphetamines [Presence] in Specimen | LOINC | TRUE |  | 0.895 | 51,190 |
| 645851 | Tetrahydrocannabinol [Measurement] in Urine | LOINC | FALSE |  | 0.894 | 0 |
| 3042009 | Drugs identified in Urine by Confirmatory method | LOINC | TRUE |  | 0.894 | 340,180 |
| 3013830 | Methadone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.892 | 770,660 |
| 3040639 | Cocaine [Presence] in Specimen | LOINC | TRUE |  | 0.892 | 35,110 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.892 | 25,430,930 |
| 645265 | Methylenedioxymethamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.891 | 0 |
| 3006107 | Tetrahydrocannabinol [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.890 | 5,800 |
| 645740 | traMADol [Measurement] in Urine | LOINC | FALSE |  | 0.890 | 0 |
| 3031951 | Benzodiazepines [Presence] in Blood | LOINC | TRUE |  | 0.889 | 35,930 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.889 | 5,203,540 |
| 648306 | Methamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.888 | 0 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.887 | 6,580,830 |
| 647935 | Buprenorphine [Measurement] in Urine | LOINC | FALSE |  | 0.887 | 0 |
| 648501 | Amphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 3012728 | Benzodiazepines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.886 | 192,410 |
| 3019121 | Opiates [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.885 | 0 |
| 3035722 | Cocaine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.884 | 617,240 |
| 3008524 | Methamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 5,360 |
| 3023562 | Opiates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.883 | 1,023,680 |
| 3025767 | Methamphetamine [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.882 | 0 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 62,320 |
| 40763813 | Methylenedioxyethylamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.880 | 5,550 |
| 3026895 | Opiates [Presence] in Stool | LOINC | TRUE |  | 0.879 | 0 |
| 3007282 | Tetrahydrocannabinol [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.879 | 0 |
| 21492215 | traMADol [Presence] in Blood by Confirmatory method | LOINC | TRUE |  | 0.879 | 2,480 |
| 3028300 | Cannabinoids [Presence] in Urine | LOINC | TRUE |  | 0.878 | 647,870 |
| 3018646 | Tetrahydrocannabinol [Presence] in Urine by Screen method >50 ng/mL | LOINC | TRUE |  | 0.876 | 625,400 |
| 3027641 | Methadone [Presence] in Stool | LOINC | TRUE |  | 0.876 | 0 |
| 3034832 | Methadone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.876 | 114,070 |
| 647235 | Benzodiazepines [Measurement] in Urine | LOINC | FALSE |  | 0.875 | 0 |
| 40762905 | Methylenedioxyethylamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.874 | 9,980 |
| 40761460 | Buprenorphine+Norbuprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.872 | 19,000 |
| 1092378 | Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.869 | 0 |
| 647067 | Opiates [Measurement] in Urine | LOINC | FALSE |  | 0.869 | 0 |
| 42529510 | Buprenorphine [Presence] in Specimen by Screen method | LOINC | TRUE |  | 0.869 | 39,530 |
| 21492216 | traMADol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.868 | 21,860 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.868 | 0 |
| 648045 | Methadone [Measurement] in Urine | LOINC | FALSE |  | 0.867 | 0 |
| 648307 | Cocaine [Measurement] in Urine | LOINC | FALSE |  | 0.865 | 0 |
| 3046816 | Methadone [Presence] in Meconium | LOINC | TRUE |  | 0.865 | 8,470 |
| 1469855 | Buprenorphine [Presence] in Hair | LOINC | TRUE |  | 0.863 | 0 |
| 1001641 | Benzodiazepines panel [Presence] - Urine by Screen method | LOINC | TRUE |  | 0.863 | 0 |
| 3034662 | Methadone+Metabolite [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.860 | 7,670 |
| 3001858 | Opiates [Presence] in Meconium | LOINC | TRUE |  | 0.859 | 5,960 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.858 | 13,290 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.858 | 295,160 |
| 3015271 | Benzodiazepines [Presence] in Stool | LOINC | TRUE |  | 0.857 | 0 |
| 3011288 | Drugs identified in Urine by Screen method Nominal | LOINC | TRUE |  | 0.854 | 817,190 |
| 3013632 | Cocaine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 25,400 |
| 1001608 | traMADol [Presence] in Meconium by Screen method | LOINC | TRUE |  | 0.853 | 2,330 |
| 3001272 | Opiates [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.852 | 0 |
| 3022890 | Cocaine [Presence] in Blood | LOINC | TRUE |  | 0.852 | 21,010 |
| 1175818 | Buprenorphine-3-glucuronide [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.851 | 3,480 |
| 1469937 | Drugs tested for in Urine by Screen method | LOINC | TRUE |  | 0.849 | 0 |
| 3009803 | traMADol [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.849 | 630,690 |
| 44786767 | traMADol [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.849 | 44,600 |
| 43055437 | Beta hydroxybutyrate + Acetoacetate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.849 | 0 |
| 3003985 | Beta hydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.843 | 208,010 |
| 3041426 | Ketones [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.841 | 15,450 |
| 3023596 | Amphetamines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.839 | 8,191,070 |
| 3052990 | Drugs of abuse panel - Meconium | LOINC | TRUE |  | 0.838 | 0 |
| 3006363 | Amphetamines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.836 | 633,900 |
| 1175815 | Drugs of abuse panel - Tissue | LOINC | TRUE |  | 0.835 | 0 |
| 3028166 | Beta hydroxybutyrate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.835 | 6,080 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.834 | 0 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.833 | 125,016,930 |
| 42868350 | 3-Hydroxyisobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.833 | 0 |
| 3018019 | Cocaine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.830 | 798,810 |
| 3039801 | Cocaine [Presence] in Meconium | LOINC | TRUE |  | 0.827 | 7,480 |
| 3043937 | Drugs identified in Specimen by Confirmatory method | LOINC | TRUE |  | 0.823 | 1,700 |
| 44787074 | Acetoacetate [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.822 | 0 |
| 40770436 | Mephedrone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.820 | 51,670 |
| 3044221 | Cocaine [Presence] in Hair | LOINC | TRUE |  | 0.820 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.819 | 0 |
| 40769111 | Beta hydroxybutyrate [Moles/volume] in Blood by Test strip | LOINC | TRUE | mmol/L | 0.817 | 58,060 |
| 3013404 | Flunitrazepam [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.817 | 37,920 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.817 | 0 |
| 43055048 | Beta hydroxybutyrate [Moles/volume] in Blood --pre-meal | LOINC | TRUE | mmol/L | 0.809 | 0 |
| 21491052 | 3,4-Dihydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.807 | 0 |
| 3040042 | pH of 4 hour Urine | LOINC | TRUE | [pH] | 0.804 | 0 |
| 3040711 | Drugs identified in Urine | LOINC | TRUE |  | 0.797 | 700,180 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.796 | 4,841,100 |
| 3015501 | pH of 24 hour Urine | LOINC | TRUE | [pH] | 0.786 | 81,270 |
| 40761501 | Specimen pH acceptable of Urine | LOINC | TRUE |  | 0.780 | 150,700 |
| 3040007 | pH of 2 hour Urine | LOINC | TRUE | [pH] | 0.775 | 0 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.769 | 2,700 |
| 646786 | Synthetic opioids [Presence] in Urine | LOINC | FALSE |  | 0.767 | 0 |
| 4238668 | Drug of abuse, qualitative screen | SNOMED | TRUE |  | 0.752 | 0 |
| 40761832 | Drugs of abuse [Interpretation] in Meconium | LOINC | TRUE |  | 0.746 | 1,140 |
| 4055298 | Urine pH test | SNOMED | TRUE |  | 0.742 | 6,066,250 |
| 4232336 | Drug of abuse screen | SNOMED | TRUE |  | 0.739 | 0 |
| 3013990 | Amphetamines [Presence] in Unknown substance | LOINC | TRUE |  | 0.729 | 0 |
| 3025704 | Body temperature - Urinary bladder | LOINC | TRUE |  | 0.671 | 32,240 |
| 3046698 | Temperature of Semen | LOINC | TRUE | Cel | 0.634 | 0 |
| 44782835 | Core body temperature measured at urinary bladder | SNOMED | TRUE |  | 0.621 | 0 |
| 3027162 | Color of Urine | LOINC | TRUE |  | 0.614 | 145,418,810 |
| 3026782 | Osmolality of Urine | LOINC | TRUE | mmol/kg | 0.612 | 1,849,520 |
| 3028632 | Character of Urine | LOINC | TRUE |  | 0.611 | 745,320 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.609 | 92,125,400 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 255 | b-ohbutm | mmol/l | mmol/l | 431 | 183 | 81% | name+unit+values | 0 | [0.1, 0.2, 0.2, 0.3, 0.5, 0.9, 1.7, 2.9, 4.5] |  | N[24];A[218];H[53] |  |  |  | Blood |  | 3-Hydroxybutyrate [Moles/volume] in Blood |
| 256 | pt-nohuume |  |  | 128 | 97 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Drugs of abuse [Presence] |
| 257 | u-huum-10 |  |  | 109 | 6 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Drugs of abuse panel - Urine |
| 258 | u-huum-10,amp |  |  | 413 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Amphetamine [Presence] in Urine |
| 259 | u-huum-10,bup |  |  | 411 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Buprenorphine [Presence] in Urine |
| 260 | u-huum-10,bzd |  |  | 409 | 13 | 100% | name | 100 |  |  |  | NEG 64% |  |  | Urine |  | Benzodiazepines [Presence] in Urine |
| 261 | u-huum-10,coc |  |  | 409 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Cocaine [Presence] in Urine |
| 262 | u-huum-10,lämpötila |  |  | 141 | 6 | 100% | name | 7.8 |  |  |  |  |  |  | Urine |  | Temperature of Urine |
| 263 | u-huum-10,mdma |  |  | 407 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Methylenedioxymethamphetamine [Presence] in Urine |
| 264 | u-huum-10,met |  |  | 405 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Methamphetamine [Presence] in Urine |
| 265 | u-huum-10,mtd |  |  | 404 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Methadone [Presence] in Urine |
| 266 | u-huum-10,opi |  |  | 399 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Opiates [Presence] in Urine |
| 267 | u-huum-10,ph |  |  | 394 | 13 | 100% | name | 2.54 |  |  |  |  |  |  | Urine |  | pH of Urine |
| 268 | u-huum-10,thc |  |  | 397 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Tetrahydrocannabinol [Presence] in Urine |
| 269 | u-huum-10,tml |  |  | 395 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Tramadol [Presence] in Urine |
| 270 | u-huum-7,amp |  |  | 325 | 6 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Amphetamine [Presence] in Urine |
| 271 | u-huum-7,bup |  |  | 325 | 6 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Buprenorphine [Presence] in Urine |
| 272 | u-huum-7,bzd |  |  | 325 | 6 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Benzodiazepines [Presence] in Urine |
| 273 | u-huum-7,coc |  |  | 325 | 6 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Urine |  | Cocaine [Presence] in Urine |
| 274 | u-huum-7,met |  |  | 325 | 6 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Methamphetamine [Presence] in Urine |
| 275 | u-huum-7,opi |  |  | 325 | 6 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Opiates [Presence] in Urine |
| 276 | u-huum-7,ph |  |  | 325 | 6 | 100% | name | 3.08 |  |  |  |  |  |  | Urine |  | pH of Urine |
| 277 | u-huum-7,thc |  |  | 325 | 6 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Tetrahydrocannabinol [Presence] in Urine |
| 278 | u-huum-op |  |  | 163 | 107 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Drugs of abuse [Presence] in Urine |
| 279 | u-huum-ps |  |  | 162 | 148 | 100% | name | 100 |  |  | N[15] |  |  |  | Urine | Basic screening | Drugs of abuse [Presence] in Urine by Screen method |
| 280 | u-huum4a |  |  | 118 | 113 | 100% | name | 100 |  |  |  | NEG 92% |  |  | Urine |  | Drugs of abuse [Presence] in Urine |
| 281 | u-huum5b |  |  | 128 | 123 | 100% | name | 100 |  |  |  | NEG 90% |  |  | Urine |  | Drugs of abuse [Presence] in Urine |
| 282 | u-huum6a |  |  | 241 | 235 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Urine |  | Drugs of abuse [Presence] in Urine |
| 283 | u-huume-5b |  |  | 172 | 163 | 100% | name | 100 |  |  |  | NEG 95% |  |  | Urine |  | Drugs of abuse [Presence] in Urine |
| 284 | u-huume-6a |  |  | 115 | 106 | 100% | name | 100 |  |  | N[6] | NEG 90% |  |  | Urine |  | Drugs of abuse [Presence] in Urine |
| 285 | u-huume-o |  |  | 425 | 198 | 100% | name | 100 |  |  | A[259] |  |  |  | Urine | Qualitative test (also semi-quantitative) | Drugs of abuse [Presence] in Urine |
| 286 | u-huume-vt |  |  | 123 | 53 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Drugs of abuse [Presence] in Urine by Confirmatory method |

