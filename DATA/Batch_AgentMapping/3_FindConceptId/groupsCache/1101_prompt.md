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
Here is group 1101.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,355,120 |
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 252,300 |
| 3002020 | Barbiturates [Presence] in Urine | LOINC | TRUE |  | 1.000 | 4,373,540 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 14,571,980 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 1.000 | 11,820,360 |
| 3022551 | Methylenedioxymethamphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 157,010 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 1.000 | 38,093,470 |
| 3036265 | Hemosiderin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 10,390 |
| 3041184 | Isoniazid [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.963 | 9,018,420 |
| 40763812 | Methylenedioxyethylamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.934 | 338,020 |
| 3008236 | Barbiturates [Presence] in Specimen | LOINC | TRUE |  | 0.930 | 29,850 |
| 3041060 | Methylenedioxymethamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 25,560 |
| 3029115 | Methylenedioxyamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.926 | 49,500 |
| 3039550 | Methamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.921 | 26,740 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.917 | 634,720 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.915 | 16,700 |
| 4076931 | Amphetamine in urine | SNOMED | TRUE |  | 0.915 | 0 |
| 3020993 | Methylenedioxymethamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.912 | 113,380 |
| 3002148 | Methylenedioxymethamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.911 | 113,560 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 23,396,520 |
| 3038807 | Methylenedioxymethamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.910 | 7,380 |
| 3023022 | Amphetaminil [Presence] in Urine | LOINC | TRUE |  | 0.909 | 0 |
| 3007260 | Hemosiderin [Presence] in Urine by Light microscopy | LOINC | TRUE |  | 0.904 | 3,970 |
| 3000144 | Amphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.904 | 3,980,010 |
| 3011402 | Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.904 | 246,110 |
| 3014028 | Methamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.903 | 155,360 |
| 3005058 | Barbiturates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.903 | 17,278,110 |
| 3003017 | Amphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 159,220 |
| 3016856 | Barbiturates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 565,450 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.896 | 535,060 |
| 3003132 | Barbiturates [Presence] in Serum, Plasma or Blood | LOINC | TRUE |  | 0.895 | 67,080 |
| 3007771 | Amphetamines [Presence] in Specimen | LOINC | TRUE |  | 0.895 | 51,190 |
| 3040639 | Cocaine [Presence] in Specimen | LOINC | TRUE |  | 0.892 | 35,110 |
| 645265 | Methylenedioxymethamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.889 | 5,203,540 |
| 648306 | Methamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.888 | 0 |
| 648501 | Amphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 3011341 | Barbiturates [Presence] in Stool | LOINC | TRUE |  | 0.886 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.884 | 15,520 |
| 3035722 | Cocaine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.884 | 617,240 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.884 | 0 |
| 3008524 | Methamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 5,360 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.883 | 73,560,830 |
| 3025767 | Methamphetamine [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.882 | 0 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.881 | 3,680,570 |
| 40763813 | Methylenedioxyethylamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.880 | 5,550 |
| 40762905 | Methylenedioxyethylamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.874 | 9,980 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.871 | 0 |
| 3043798 | Albumin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 15,160 |
| 3029752 | Hemosiderin [Presence] in Specimen | LOINC | TRUE |  | 0.868 | 26,560 |
| 647898 | Barbiturates [Measurement] in Urine | LOINC | FALSE |  | 0.866 | 0 |
| 3035132 | Ketones [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.866 | 233,350 |
| 3011035 | Amyloid A component Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.865 | 0 |
| 3044250 | Barbiturates [Presence] in Meconium | LOINC | TRUE |  | 0.865 | 1,970 |
| 648307 | Cocaine [Measurement] in Urine | LOINC | FALSE |  | 0.865 | 0 |
| 3026879 | Butabarbital [Presence] in Urine | LOINC | TRUE |  | 0.864 | 5,140 |
| 3041499 | Barbiturates [Presence] in Hair | LOINC | TRUE |  | 0.864 | 0 |
| 647477 | Ketones [Measurement] in Urine | LOINC | FALSE |  | 0.858 | 0 |
| 3030814 | Protein [Interpretation] in Urine | LOINC | TRUE |  | 0.856 | 7,230 |
| 3036778 | Hemosiderin [Mass/volume] in Urine | LOINC | TRUE |  | 0.854 | 0 |
| 3013632 | Cocaine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 25,400 |
| 3003556 | Acetoacetate [Presence] in Urine | LOINC | TRUE |  | 0.852 | 0 |
| 3022890 | Cocaine [Presence] in Blood | LOINC | TRUE |  | 0.852 | 21,010 |
| 3012516 | Albumin [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.851 | 18,841,060 |
| 647761 | Protein [Measurement] in Urine | LOINC | FALSE |  | 0.851 | 0 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.847 | 3,715,660 |
| 3040568 | Hemosiderin [Presence] in Sputum | LOINC | TRUE |  | 0.837 | 0 |
| 3009648 | Yeast [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.835 | 1,480 |
| 3036634 | Albumin [Presence] in 24 hour Urine by Electrophoresis | LOINC | TRUE |  | 0.833 | 29,280 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.833 | 1,410 |
| 3019518 | Acetone [Presence] in Urine | LOINC | TRUE |  | 0.833 | 39,870 |
| 3032459 | Ketones [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.831 | 3,753,420 |
| 3018019 | Cocaine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.830 | 798,810 |
| 3017756 | Protein [Units/volume] in Urine | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 999,130 |
| 3039801 | Cocaine [Presence] in Meconium | LOINC | TRUE |  | 0.827 | 7,480 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.826 | 18,259,490 |
| 40758442 | Yeast [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.826 | 7,100 |
| 3023858 | Phenylketones [Presence] in Urine | LOINC | TRUE |  | 0.822 | 0 |
| 3047178 | Yeast [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.822 | 93,320 |
| 3045744 | Candida sp identified in Vaginal fluid by Cyto stain | LOINC | TRUE |  | 0.821 | 30,830 |
| 3044221 | Cocaine [Presence] in Hair | LOINC | TRUE |  | 0.820 | 0 |
| 3025093 | Yeast [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.818 | 24,710 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.818 | 14,770 |
| 37020469 | Candida sp DNA [Presence] in Vaginal fluid by Probe | LOINC | TRUE |  | 0.817 | 0 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.815 | 61,170 |
| 3038906 | Protein [Presence] in Urine by SSA method | LOINC | TRUE |  | 0.815 | 899,490 |
| 40758436 | Fungus [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.814 | 0 |
| 21494148 | Amyloid A [Mass/mass] in Tissue | LOINC | TRUE | /10*6 | 0.812 | 0 |
| 3019614 | Amyloid.prealbumin Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.812 | 0 |
| 37168987 | Isoniazid mass concentration in urine | SNOMED | TRUE |  | 0.810 | 0 |
| 3014667 | Amyloid P component Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.807 | 0 |
| 4097903 | Urinary hemosiderin detection | SNOMED | TRUE |  | 0.803 | 0 |
| 3008960 | Albumin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.798 | 25,290 |
| 4133764 | Urine isoniazid measurement | SNOMED | TRUE |  | 0.798 | 0 |
| 3024291 | Alpha 1 globulin [Presence] in Urine | LOINC | TRUE |  | 0.796 | 24,700 |
| 4277286 | Hemosiderin measurement, urine | SNOMED | TRUE |  | 0.788 | 0 |
| 37173623 | Albumin mass concentration in urine | SNOMED | TRUE |  | 0.784 | 0 |
| 648207 | Isoniazid [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.779 | 0 |
| 3005280 | Beta-2-Microglobulin amyloid Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.779 | 0 |
| 3020389 | Ova and parasites identified in Stool by Concentration | LOINC | TRUE |  | 0.775 | 1,962,380 |
| 1469614 | Amyloid Beta Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.775 | 0 |
| 3005518 | Ova and parasites identified in Stool by Immune stain | LOINC | TRUE |  | 0.772 | 0 |
| 3001298 | Ova and parasites identified in Stool by McMaster concentration | LOINC | TRUE |  | 0.771 | 0 |
| 3002388 | Ova and parasites identified in Stool by Parasite sedimentation | LOINC | TRUE |  | 0.770 | 1,320 |
| 44789180 | Isoniazid measurement | SNOMED | TRUE |  | 0.770 | 0 |
| 3003327 | Ova and parasites identified in Stool by Light microscopy | LOINC | TRUE |  | 0.769 | 197,340 |
| 3019733 | Toxoplasma gondii [Presence] in Stool | LOINC | TRUE |  | 0.769 | 0 |
| 3005448 | Ova and parasites identified in Stool by Iron hematoxylin stain | LOINC | TRUE |  | 0.764 | 0 |
| 37393925 | Urine haemosiderin level | SNOMED | TRUE |  | 0.761 | 0 |
| 3964997 | Hemosiderin [Presence] in Blood or Marrow by Prussian blue stain | LOINC | TRUE |  | 0.760 | 0 |
| 3004361 | Ova and parasites identified in Stool by Kinyoun iron hematoxylin stain | LOINC | TRUE |  | 0.759 | 0 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.758 | 11,072,790 |
| 3019383 | Ova and parasites identified in Stool by Baermann concentration | LOINC | TRUE |  | 0.757 | 0 |
| 1091149 | Ova and parasites identified in Specimen | LOINC | TRUE |  | 0.756 | 0 |
| 4145847 | Amyloid A level | SNOMED | TRUE |  | 0.745 | 0 |
| 3965650 | Amyloid protein in Tissue Document | LOINC | TRUE |  | 0.743 | 0 |
| 3020283 | Immunoglobulin light chains.lambda amyloid Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.735 | 0 |
| 3011941 | Isoniazid [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.731 | 0 |
| 3049126 | Amyloid A [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.729 | 8,840 |
| 3035662 | Isoniazid [Susceptibility] | LOINC | TRUE |  | 0.727 | 0 |
| 3020406 | Isoniazid [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.725 | 0 |
| 3023738 | Nicotinamide [Presence] in Urine | LOINC | TRUE |  | 0.709 | 0 |
| 3004530 | Isocitrate [Presence] in Urine | LOINC | TRUE |  | 0.699 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4511 | albumiini(kval) | estimate | estimate | 1812 | 1151 | 89% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[551] |  |  |  |  |  | Albumin [Presence] in Urine |
| 4512 | albumiini(kval) |  |  | 223 | 160 | 11% | name+values | 11.66 | [1, 1, 1, 1, 1, 1, 2, 2, 2] |  | N[68] | POS 88%, NEG 4% |  |  |  |  | Albumin [Presence] in Urine |
| 4513 | amfetamiini |  |  | 127 | 74 | 100% | name | 100 |  |  | N[8] |  |  |  |  |  | Amphetamine [Presence] in Urine |
| 4514 | amfetamiini,kval |  |  | 407 | 151 | 100% | name | 100 |  |  |  | POS 7%, NEG 90% |  |  |  |  | Amphetamine [Presence] in Urine |
| 4515 | asetoniaineet(kval) | estimate | estimate | 1990 | 1215 | 88% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[594] |  |  |  |  |  | Ketones [Presence] in Urine |
| 4516 | asetoniaineet(kval) |  |  | 281 | 238 | 12% | name | 85.41 |  |  | N[89] | POS 14%, NEG 51% |  |  |  |  | Ketones [Presence] in Urine |
| 4517 | f-parasiitit(kval) |  |  | 216 | 162 | 100% | name | 100 |  |  | N[19];A[12] | NEG 6% |  |  | Feces |  | Ova and parasites [Presence] in Stool |
| 4518 | fl-candidanatiivi(kval) |  |  | 256 | 224 | 100% | name | 100 |  |  | N[208];A[48] | POS 16%, NEG 80% |  |  | Vaginal discharge |  | Candida sp [Presence] in Vaginal fluid by Wet preparation |
| 4519 | kokaiini,kval |  |  | 407 | 151 | 100% | name | 100 |  |  |  | NEG 96% |  |  |  |  | Cocaine [Presence] in Urine |
| 4520 | metamfetamiini |  |  | 116 | 53 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Methamphetamine [Presence] in Urine |
| 4521 | proteiini(kval) |  |  | 242 | 199 | 100% | name | 80.99 |  |  | N[67] | POS 40%, NEG 38% |  |  |  |  | Protein [Presence] in Urine |
| 4522 | ts-aa-o |  |  | 245 | 217 | 100% | name | 100 |  |  | N[35] |  | Ts-Amyloidi (kval) |  | Tissue | Qualitative test (also semi-quantitative) | Amyloid A [Presence] in Tissue |
| 4523 | u-alb-o | estimate | estimate | 185667 | 53392 | 38% | name+unit+values | 2.57 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[8181];A[204] | POS 9% | U -Albumiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Albumin [Presence] in Urine |
| 4524 | u-alb-o | form | form | 289 | 182 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[281] |  | U -Albumiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Albumin [Presence] in Urine |
| 4525 | u-alb-o |  |  | 304328 | 75586 | 62% | name | 100 |  | AF[0,0] AM[0,0] MM[0,0] | N[24247];A[39393] | POS 17%, NEG 80%, BELOW <1% | U -Albumiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Albumin [Presence] in Urine |
| 4526 | u-amfet-o | estimate | estimate | 206 | 140 | 0% | name+unit | 100 |  |  |  |  | U -Amfetamiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Amphetamine [Presence] in Urine |
| 4527 | u-amfet-o |  |  | 52734 | 25828 | 100% | name | 100 |  |  | N[7901];A[616] | POS 4%, NEG 93% | U -Amfetamiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Amphetamine [Presence] in Urine |
| 4528 | u-asetoniaineet(kval),eitil |  |  | 173 | 116 | 100% | name | 100 |  |  | N[14] |  |  |  | Urine |  | Ketones [Presence] in Urine |
| 4529 | u-barbituraatit(kval) |  |  | 276 | 156 | 100% | name | 100 |  |  |  | NEG 92% |  |  | Urine |  | Barbiturates [Presence] in Urine |
| 4530 | u-hemsi-o |  |  | 244 | 230 | 97% | name | 100 |  |  | N[30];A[8] | POS 5%, NEG 59% | U -Hemosideriini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Hemosiderin [Presence] in Urine |
| 4531 | u-inh-o |  |  | 124 | 49 | 100% | name | 100 |  |  | A[33] | POS 79% | U -Isoniatsidi (kval) |  | Urine | Qualitative test (also semi-quantitative) | Isoniazid [Presence] in Urine |
| 4532 | u-ketoaineet,kval |  |  | 234 | 161 | 100% | name | 100 |  |  | N[194];A[8] | POS 3%, NEG 97% |  |  | Urine |  | Ketones [Presence] in Urine |
| 4533 | u-koka-o | estimate | estimate | 206 | 140 | 0% | name+unit | 100 |  |  |  |  | U -Kokaiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Cocaine [Presence] in Urine |
| 4534 | u-koka-o |  |  | 52986 | 24404 | 100% | name | 100 |  |  | N[7867];A[21] | POS <1%, NEG 97% | U -Kokaiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Cocaine [Presence] in Urine |
| 4535 | u-metamfetamiini(kval) |  |  | 123 | 89 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Methamphetamine [Presence] in Urine |
| 4536 | u-metyleenidioksimetamfetamiini(kval) |  |  | 319 | 251 | 100% | name | 100 |  |  |  | POS 3%, NEG 92% |  |  | Urine |  | Methylenedioxymethamphetamine [Presence] in Urine |
| 4537 | u-proteiinikval |  |  | 233 | 161 | 100% | name | 100 |  |  | N[165];A[42] | POS 18%, NEG 82% |  |  | Urine |  | Protein [Presence] in Urine |

