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
Here is group 1052.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006257 | Acetylcholine receptor Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 1.000 | 23,290 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 17,390 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 11,270 |
| 3011958 | Ammonia [Moles/volume] in Plasma | LOINC | TRUE | umol/L | 1.000 | 2,536,340 |
| 3023709 | Somatotropin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 815,480 |
| 3022048 | Amoxicillin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,780 |
| 42870305 | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.974 | 0 |
| 42870306 | Alkaline phosphatase.intestinal 3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.973 | 0 |
| 40758897 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.972 | 19,000 |
| 40771478 | Acetylcholine receptor Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.961 | 0 |
| 3010454 | Acetylcholine receptor binding Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.954 | 70,260 |
| 3001102 | Acetylcholine receptor Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 3,310 |
| 3010566 | Parathyrin.intact [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.949 | 116,490 |
| 3000067 | Parathyrin.intact [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.945 | 4,824,320 |
| 40758895 | Direct antiglobulin test.complement C3d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.945 | 2,280 |
| 3011298 | Bacteria identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.938 | 565,670 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.936 | 1,859,200 |
| 3033973 | Parathyrin.intact [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.934 | 2,330 |
| 3052240 | Parathyrin.intact [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | pmol/L | 0.934 | 0 |
| 3046904 | Somatotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.927 | 4,980 |
| 40762049 | Direct antiglobulin test.complement C3b+C4d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.927 | 6,500 |
| 3014157 | Somatotropin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.927 | 3,820 |
| 40759592 | Direct antiglobulin test.complement C3c specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.922 | 0 |
| 3050084 | Parathyrin [Mass/volume] in Serum or Plasma --pre dose calcium | LOINC | TRUE | ng/L | 0.921 | 0 |
| 40760102 | Somatotropin [Mass/volume] in Serum or Plasma --1 hour post resting | LOINC | TRUE | ug/L | 0.921 | 0 |
| 3966784 | Somatotropin [Mass/volume] in Serum or Plasma --Fasting post dose insulin IV | LOINC | TRUE | mg/L | 0.920 | 0 |
| 3043403 | Acetylcholine receptor blocking Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.919 | 1,270 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.918 | 233,686,740 |
| 3027171 | Acetylcholine receptor binding Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 4,490 |
| 3045716 | Anion gap in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.918 | 284,864,180 |
| 1091658 | Atopobium vaginae DNA [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.917 | 0 |
| 3035283 | Acetylcholine receptor ganglionic neuronal Ab [Moles/volume] in Serum | LOINC | TRUE | umol/L | 0.915 | 16,610 |
| 40760100 | Somatotropin [Mass/volume] in Serum or Plasma --30 minutes post resting | LOINC | TRUE | ug/L | 0.914 | 0 |
| 40758898 | Direct antiglobulin test.IgM specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.914 | 0 |
| 40757541 | Direct antiglobulin test.complement C3 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.914 | 18,900 |
| 40760101 | Somatotropin [Mass/volume] in Serum or Plasma --90 minutes post resting | LOINC | TRUE | ug/L | 0.913 | 0 |
| 40758896 | Direct antiglobulin test.IgA specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.913 | 2,180 |
| 3033544 | Somatotropin [Mass/volume] in Serum or Plasma --pre 1 g/kg glucose PO | LOINC | TRUE | ug/L | 0.912 | 0 |
| 3018910 | Alkaline phosphatase.bone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.912 | 55,160 |
| 40761970 | Somatotropin [Mass/volume] in Serum or Plasma --31st specimen | LOINC | TRUE | ug/L | 0.911 | 0 |
| 3021888 | Direct antiglobulin test.IgG specific reagent [Interpretation] on Red Blood Cells | LOINC | TRUE |  | 0.910 | 87,420 |
| 3041144 | Somatotropin [Mass/volume] in Serum or Plasma --pre or post dose glucose | LOINC | TRUE | ug/L | 0.910 | 0 |
| 40758636 | Somatotropin [Mass/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | ug/L | 0.910 | 0 |
| 3029044 | Parathyrin.intact [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ng/L | 0.910 | 0 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.909 | 0 |
| 40758637 | Somatotropin [Mass/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | ug/L | 0.909 | 0 |
| 1175563 | Parathyrin.1-84 [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.909 | 0 |
| 3005347 | Ammonia [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.908 | 483,680 |
| 40762042 | Somatotropin [Mass/volume] in Serum or Plasma --12th specimen | LOINC | TRUE | ug/L | 0.907 | 0 |
| 645669 | Acetylcholine receptor Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 40761978 | Somatotropin [Mass/volume] in Serum or Plasma --21st specimen | LOINC | TRUE | ug/L | 0.906 | 0 |
| 3043428 | Acetylcholine receptor modulation Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3045684 | Alkaline phosphatase.other fractions [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.904 | 2,740 |
| 36031886 | Parathyrin.1-84 [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.904 | 0 |
| 3053259 | Parathyrin [Mass/volume] in Serum or Plasma --2 hours post dose calcium | LOINC | TRUE | ng/L | 0.904 | 0 |
| 40761971 | Somatotropin [Mass/volume] in Serum or Plasma --30th specimen | LOINC | TRUE | ug/L | 0.903 | 0 |
| 40761939 | Somatotropin [Mass/volume] in Serum or Plasma --19th specimen | LOINC | TRUE | ug/L | 0.903 | 0 |
| 40761976 | Somatotropin [Mass/volume] in Serum or Plasma --23rd specimen | LOINC | TRUE | ug/L | 0.903 | 0 |
| 40761937 | Somatotropin [Mass/volume] in Serum or Plasma --24th specimen | LOINC | TRUE | ug/L | 0.903 | 0 |
| 3040985 | Direct antiglobulin test.IgG specific reagent [presence] on Cord red blood cells | LOINC | TRUE |  | 0.902 | 62,350 |
| 3028961 | Parathyrin.intact [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ng/L | 0.901 | 0 |
| 1175791 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells --after transfusion reaction | LOINC | TRUE |  | 0.901 | 0 |
| 3031604 | Parathyrin.intact [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ng/L | 0.901 | 0 |
| 3036887 | Ammonia [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.899 | 733,350 |
| 3023183 | Ammonium ion [Moles/volume] in Plasma | LOINC | TRUE | umol/L | 0.899 | 0 |
| 1616941 | Acetylcholine receptor binding IgG+IgM Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.898 | 1,540 |
| 40761952 | Parathyrin.intact [Mass/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | ng/L | 0.898 | 0 |
| 40757540 | Direct antiglobulin test.complement C3+C4 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.896 | 0 |
| 3052201 | Parathyrin.intact [Moles/volume] in Serum or Plasma --5 minutes post excision | LOINC | TRUE | pmol/L | 0.894 | 0 |
| 3028238 | Ampicillin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.894 | 0 |
| 3052320 | Parathyrin.intact [Moles/volume] in Serum or Plasma --10 minutes post excision | LOINC | TRUE | pmol/L | 0.892 | 0 |
| 3024447 | Bacteria identified in Specimen by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.892 | 125,120 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.892 | 16,160 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.891 | 64,100 |
| 3029258 | Somatotropin [Units/volume] in Serum or Plasma --1 AM specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.891 | 0 |
| 37019773 | Bacteria identified in Genital specimen by Anaerobe culture | LOINC | TRUE |  | 0.890 | 0 |
| 645900 | Alkaline phosphatase.bone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 3029050 | Somatotropin [Units/volume] in Serum or Plasma --1:30 am specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.887 | 0 |
| 3006406 | Somatotropin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 0 |
| 1616938 | Parathyrin.intact [Moles/volume] in Body fluid | LOINC | TRUE | pmol/L | 0.886 | 0 |
| 645314 | Parathyrin.intact [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3052040 | Somatotropin [Units/volume] in Serum or Plasma --pre dose glucagon | LOINC | TRUE | 10*-3.[iU]/L | 0.884 | 0 |
| 3044387 | Bacteria # 2 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.882 | 0 |
| 3030430 | Somatotropin [Units/volume] in Serum or Plasma --2:30 am specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.882 | 0 |
| 3001110 | Alkaline phosphatase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.882 | 1,880,530 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.881 | 0 |
| 3032750 | Somatotropin [Units/volume] in Serum or Plasma --5 AM specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.880 | 0 |
| 3028953 | Somatotropin [Units/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.879 | 0 |
| 3030146 | Somatotropin [Units/volume] in Serum or Plasma --3 AM specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.878 | 0 |
| 3000455 | Bacteria identified in Stool by Anaerobe culture | LOINC | TRUE |  | 0.878 | 0 |
| 3032176 | Somatotropin [Units/volume] in Serum or Plasma --10 PM specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.877 | 0 |
| 3048895 | Bacteria # 8 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.877 | 0 |
| 3046547 | Bacteria # 3 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.877 | 0 |
| 3049818 | Bacteria # 7 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.877 | 0 |
| 37019938 | Bacteria identified in Upper respiratory specimen by Anaerobe culture | LOINC | TRUE |  | 0.877 | 0 |
| 3043307 | Bacteria # 4 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.876 | 0 |
| 3033670 | Parathyrin related protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.876 | 75,230 |
| 1002144 | Ammonia [Moles/volume] in Arterial blood | LOINC | TRUE | umol/L | 0.876 | 0 |
| 36660486 | Leukocytes [#/volume] in Stem cell product | LOINC | TRUE | 10*9/L | 0.876 | 0 |
| 3043573 | Bacteria # 7 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.874 | 0 |
| 3006673 | Bacteria identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.873 | 8,950 |
| 3018069 | Bacteria identified in Genital specimen by Aerobe culture | LOINC | TRUE |  | 0.873 | 957,190 |
| 3053009 | Bacteria # 3 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.873 | 0 |
| 37151757 | Ammonia molar concentration in plasma | SNOMED | TRUE |  | 0.872 | 0 |
| 3034504 | Parathyrin.C-terminal [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.872 | 0 |
| 3036185 | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.872 | 44,200 |
| 36031203 | Mononuclear cells [#] in Blood product unit | LOINC | TRUE | 10*9 | 0.872 | 0 |
| 3010475 | Direct antiglobulin test.complement specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.871 | 21,140 |
| 3001693 | Parathyrin.N-terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.871 | 5,420 |
| 3045389 | CD34 cells [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*6/L | 0.871 | 4,080 |
| 3026551 | Bacteria identified in Unknown substance by Aerobe culture | LOINC | TRUE |  | 0.870 | 72,580 |
| 3022907 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.869 | 88,920 |
| 3035062 | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.868 | 2,690 |
| 3037534 | Parathyrin related protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.867 | 32,160 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.867 | 0 |
| 3000092 | Ammonia [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.866 | 0 |
| 3966709 | Cortisol and 17-Hydroxyprogesterone post corticotropin stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.866 | 0 |
| 3024182 | Parathyrin.mid molecule [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.865 | 0 |
| 3002863 | Parathyrin.mid molecule [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.864 | 0 |
| 3024808 | Amoxicillin [Mass/volume] in Specimen | LOINC | TRUE | mg/L | 0.864 | 0 |
| 37020691 | Bacteria identified in Upper respiratory specimen by Aerobe culture | LOINC | TRUE |  | 0.864 | 0 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.863 | 2,900 |
| 3039730 | Alkaline phosphatase.intestinal 3/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.861 | 0 |
| 3005063 | Parathyrin.C-terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.860 | 16,820 |
| 3026012 | Oxacillin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.859 | 0 |
| 3005745 | Bacteria identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.857 | 69,300 |
| 3015532 | Bacteria identified in Bronchial specimen by Aerobe culture | LOINC | TRUE |  | 0.857 | 7,490 |
| 3039488 | Alkaline phosphatase.intestinal 2/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.856 | 0 |
| 3021391 | Anion gap in Serum or Plasma by Calculated.3Ions | LOINC | TRUE | mmol/L | 0.856 | 27,381,980 |
| 3028866 | Leukocytes [#/volume] in Blood Product unit.platelet pheresis by Automated count | LOINC | TRUE | 10*9/L | 0.855 | 0 |
| 649292 | Ammonia [Measurement] in Plasma | LOINC | FALSE |  | 0.854 | 0 |
| 1001790 | Cortisol post CRH stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.851 | 0 |
| 36659744 | Cortisol.free post corticotropin stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.849 | 0 |
| 42870307 | Alkaline phosphatase.placental 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.845 | 0 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.845 | 0 |
| 3965511 | Cortisol post arginine stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.845 | 0 |
| 3037278 | Anion gap in Serum or Plasma by Calculated.4Ions | LOINC | TRUE | mmol/L | 0.845 | 8,222,180 |
| 37019871 | Corticotropin post CRH stimulation panel - Plasma | LOINC | TRUE |  | 0.844 | 0 |
| 3001077 | Alkaline phosphatase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.844 | 0 |
| 36032071 | CD34 cells [#] in Blood product unit | LOINC | TRUE | 10*6 | 0.842 | 0 |
| 3024040 | Parathyrin [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.842 | 1,850 |
| 3042668 | Hematocrit [Volume Fraction] of Stem cell product by calculation | LOINC | TRUE | % | 0.841 | 5,140 |
| 3016238 | Ammonia [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.840 | 6,240 |
| 3044839 | Ampicillin [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.838 | 0 |
| 3019724 | CD34 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.837 | 8,190 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.837 | 0 |
| 3965442 | 17-Hydroxypregnenolone and 17-Hydroxyprogesterone p corticotropin stim panel - Serum or Plasma | LOINC | TRUE |  | 0.834 | 0 |
| 3005416 | Cloxacillin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.833 | 0 |
| 44816730 | CD34 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.832 | 8,440 |
| 3008493 | Amino acids [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.832 | 4,900 |
| 3030044 | CD34 cells/cells in Blood from Blood product unit | LOINC | TRUE | % | 0.828 | 0 |
| 3003604 | Penicillin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.828 | 0 |
| 46236046 | Anion gap in Serum, Plasma or Blood by Calculated.4Ions | LOINC | TRUE | mmol/L | 0.828 | 2,650 |
| 3002816 | Azithromycin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.827 | 0 |
| 3030942 | Ammonia [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.826 | 43,940 |
| 1616470 | Cortisol, glucose, and somatotropin post arginine stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.825 | 0 |
| 3040315 | Ammonia [Moles/volume] in Water | LOINC | TRUE | umol/L | 0.823 | 0 |
| 3966140 | 17-Hydroxyprogesterone post corticotropin stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.822 | 0 |
| 36305393 | Pure tone threshold audiometry panel | LOINC | TRUE |  | 0.822 | 0 |
| 3027426 | Other Antibiotic [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.820 | 0 |
| 3019731 | Penicillin V [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.819 | 0 |
| 37173598 | Plasma anion gap molar concentration in plasma | SNOMED | TRUE |  | 0.812 | 0 |
| 42870564 | Atopobium vaginae DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.810 | 630,300 |
| 3966551 | Cortisol, glucose and somatotropin post glucagon stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.810 | 0 |
| 3026696 | CD34 cells/cells in Specimen | LOINC | TRUE | % | 0.810 | 18,560 |
| 3039000 | Anion gap in Blood by calculation | LOINC | TRUE | mmol/L | 0.808 | 68,480,970 |
| 1617160 | Diagnostic audiology results panel | LOINC | TRUE |  | 0.806 | 0 |
| 3023256 | CD34 cells/cells in Blood | LOINC | TRUE | % | 0.801 | 25,530 |
| 3022592 | Ammonium ion [Moles/volume] in Arterial blood | LOINC | TRUE | umol/L | 0.799 | 0 |
| 40762032 | CD34 cells [#/volume] in Body fluid | LOINC | TRUE | 10*6/L | 0.798 | 14,500 |
| 3045515 | ACTH stimulation test using IV corticosteroids in Serum or Plasma | LOINC | TRUE |  | 0.797 | 4,760 |
| 3048433 | Leukocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.796 | 0 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.795 | 55,200 |
| 36659947 | Mononuclear cells/Leukocytes in Stem cell product by Manual count | LOINC | TRUE | % | 0.793 | 0 |
| 46236971 | CD34 dose in hematopoietic progenitor cell transfusion [#/mass] per recipient body mass | LOINC | TRUE | 10*6/kg | 0.792 | 0 |
| 3051232 | Leukocytes [#/volume] in Dialysis fluid | LOINC | TRUE | 10*9/L | 0.791 | 0 |
| 37172902 | Ammonia molar concentration in blood | SNOMED | TRUE |  | 0.790 | 0 |
| 3052641 | Anion gap in Body fluid by calculation | LOINC | TRUE | mmol/L | 0.789 | 0 |
| 648926 | Atopobium vaginae DNA [Measurement] in Vaginal fluid | LOINC | FALSE |  | 0.786 | 0 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.785 | 19,566,170 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.784 | 0 |
| 3035959 | Ammonia [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.784 | 0 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.783 | 375,926,800 |
| 37019981 | Leukocytes [#/volume] in Buffy Coat | LOINC | TRUE | 10*3/L | 0.772 | 0 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.772 | 67,064,170 |
| 36031359 | Mononuclear cell dose in hematopoietic progenitor cell transfusion [#/mass] | LOINC | TRUE |  | 0.771 | 0 |
| 3013342 | Transfuse plateletpheresis [Volume] | LOINC | TRUE | mL | 0.771 | 0 |
| 1761861 | Pure tone bone conduction threshold audiometry panel | LOINC | TRUE |  | 0.769 | 0 |
| 40770957 | Leukocytes [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.768 | 0 |
| 4071702 | Audiometric test | SNOMED | TRUE |  | 0.764 | 511,750 |
| 44816673 | Platelets [#/volume] in Platelet rich plasma by Automated count | LOINC | TRUE | 10*9/L | 0.761 | 0 |
| 3023199 | Leukocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.761 | 73,380 |
| 40758909 | Mononuclear cells [#/volume] in Bone marrow | LOINC | TRUE | 10*9/L | 0.760 | 0 |
| 3029856 | Leukocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.759 | 6,270 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.759 | 368,958,620 |
| 3033569 | Plateletpheresis units available [#] | LOINC | TRUE | 1 | 0.758 | 0 |
| 3011394 | Platelets given [Volume] | LOINC | TRUE | mL | 0.756 | 0 |
| 36674484 | Alcohol Use Disorders Identification Test for Primary Care score | SNOMED | TRUE |  | 0.752 | 0 |
| 1091963 | Bacterial vaginosis associated bacterium 2 DNA [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.751 | 0 |
| 1616467 | Auditory brainstem response panel | LOINC | TRUE |  | 0.750 | 0 |
| 36031970 | Nucleated cells [#] in Blood product unit | LOINC | TRUE | 10*9 | 0.749 | 0 |
| 3965739 | Atopobium vaginae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.747 | 0 |
| 3001870 | Mononuclear cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.747 | 18,830 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.743 | 220,887,590 |
| 3052678 | Hematocrit [Volume Fraction] of Dialysis fluid by calculation | LOINC | TRUE | % | 0.742 | 0 |
| 3031467 | Mononuclear cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.741 | 0 |
| 3042206 | Streptococcus agalactiae Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.740 | 0 |
| 44786796 | Mononuclear cells [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.737 | 0 |
| 3032893 | Mononuclear cells [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.735 | 172,770 |
| 4202350 | Basic comprehensive audiometry testing | SNOMED | TRUE |  | 0.735 | 0 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 0.733 | 394,980,000 |
| 46235082 | Evoked potential study | LOINC | TRUE |  | 0.730 | 0 |
| 3012892 | Hematocrit [Volume Fraction] of Cord blood by calculation | LOINC | TRUE | % | 0.727 | 15,220 |
| 1469590 | Hematocrit [Volume Fraction] of Peritoneal fluid | LOINC | TRUE | % | 0.727 | 0 |
| 3029735 | Chlamydia sp Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.727 | 0 |
| 3050943 | Newborn hearing screening panel | LOINC | TRUE |  | 0.725 | 0 |
| 3032246 | Trichomonas vaginalis Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.724 | 11,020 |
| 36660684 | Lymphocytes/Leukocytes in Stem cell product by Manual count | LOINC | TRUE | % | 0.723 | 0 |
| 46235438 | Mononuclear cells [#] in Pericardial fluid by Manual count | LOINC | TRUE | 1 | 0.720 | 0 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.720 | 0 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.720 | 14,770 |
| 46235437 | Mononuclear cells [#] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 1 | 0.719 | 0 |
| 3039991 | Apheresis available [#] in Blood product unit | LOINC | TRUE | 1 | 0.719 | 0 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.719 | 9,094,230 |
| 40757544 | Transfuse leukocyte-poor plateletpheresis units [#] | LOINC | TRUE | 1 | 0.718 | 0 |
| 3965109 | Bacterial Vaginosis Associated Bacteria-2+Atopobium vaginae+Megasphaera sp type 1 DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.718 | 0 |
| 3023314 | Hematocrit [Volume Fraction] of Blood by Automated count | LOINC | TRUE | % | 0.714 | 215,020,860 |
| 42869588 | Hematocrit [Pure volume fraction] of Blood by Automated count | LOINC | TRUE |  | 0.712 | 1,850 |
| 40758902 | Hematocrit [Volume Fraction] of Bone marrow by calculation | LOINC | TRUE | % | 0.711 | 0 |
| 3965290 | Total score (0 to 7) | LOINC | TRUE |  | 0.709 | 0 |
| 37208713 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Alcohol total score | SNOMED | TRUE |  | 0.707 | 0 |
| 1988459 | Total score NRS_2002 | LOINC | TRUE |  | 0.696 | 0 |
| 4091138 | Speech audiometry | SNOMED | TRUE |  | 0.696 | 239,540 |
| 4105236 | Special audiometric function test | SNOMED | TRUE |  | 0.694 | 0 |
| 43533765 | Newborn hearing screen panel of Ear - left | LOINC | TRUE |  | 0.694 | 0 |
| 37208716 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Sedative total score | SNOMED | TRUE |  | 0.689 | 0 |
| 3009544 | EKG Study overall | LOINC | TRUE |  | 0.681 | 0 |
| 1988902 | Total score age adjusted | LOINC | TRUE |  | 0.679 | 0 |
| 37208714 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Cannabis total score | SNOMED | TRUE |  | 0.677 | 0 |
| 37208712 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Tobacco total score | SNOMED | TRUE |  | 0.670 | 0 |
| 1002345 | Substance use disorder score | LOINC | TRUE |  | 0.669 | 0 |
| 37208715 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Stimulant total score | SNOMED | TRUE |  | 0.666 | 0 |
| 37021251 | Total score ORT | LOINC | TRUE |  | 0.661 | 0 |
| 649445 | Total score Reported.MNA-SF | LOINC | FALSE |  | 0.659 | 0 |
| 37208717 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Opioid total score | SNOMED | TRUE |  | 0.657 | 0 |
| 647564 | Total score Reported.SARC-F | LOINC | FALSE |  | 0.656 | 0 |
| 4091136 | Performance test of hearing | SNOMED | TRUE |  | 0.652 | 0 |
| 1259585 | Total score Hendrich II | LOINC | TRUE |  | 0.647 | 0 |
| 3007428 | Dantron [Mass] of Dose | LOINC | TRUE | mg | 0.646 | 0 |
| 36684305 | Assessment score | SNOMED | TRUE |  | 0.644 | 0 |
| 1092394 | Active ingredient strength [Dosage] Medication | LOINC | TRUE |  | 0.643 | 0 |
| 1175343 | PESI Total score | LOINC | TRUE |  | 0.640 | 0 |
| 44786712 | Dose form of Medication | LOINC | TRUE |  | 0.636 | 0 |
| 4047616 | Electroencephalogram awake and asleep with stimulation | SNOMED | TRUE |  | 0.631 | 0 |
| 3038359 | Dose form Current medication | LOINC | TRUE |  | 0.628 | 0 |
| 3006054 | Nystagmogram study | LOINC | TRUE |  | 0.624 | 0 |
| 507591 | Hearing Therapy/Aural Rehabilitation (with hearing aid) TOM (Therapy Outcome Measure) impairment score | SNOMED | TRUE |  | 0.623 | 0 |
| 4162669 | Electro-oculogram examination | SNOMED | TRUE |  | 0.623 | 0 |
| 46235180 | Neurology study | LOINC | TRUE |  | 0.619 | 0 |
| 3048780 | metyraPONE [Mass] of Dose | LOINC | TRUE | g | 0.619 | 0 |
| 3024838 | Oxedrine [Mass] of Dose | LOINC | TRUE | mg | 0.617 | 0 |
| 1091350 | Medication strength presentation information Medication | LOINC | TRUE |  | 0.617 | 0 |
| 4211253 | Portable electroencephalogram awake and asleep with stimulation | SNOMED | TRUE |  | 0.615 | 0 |
| 4142216 | Electrocorticogram with photic stimulation | SNOMED | TRUE |  | 0.613 | 0 |
| 3035665 | Morphine [Mass] of Dose | LOINC | TRUE | mg | 0.608 | 0 |
| 3005725 | Lithium [Mass] of Dose | LOINC | TRUE | mg | 0.605 | 0 |
| 46236320 | Dexamethasone [Mass] of Dose | LOINC | TRUE | mg | 0.601 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2261 | -aerobivi |  |  | 314 | 200 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Unspecified specimen by Aerobe culture |
| 2262 | -anaerobi |  |  | 320 | 204 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Unspecified specimen by Anaerobe culture |
| 2263 | afer-cd34 | e6/kg | e6/kg | 186 | 140 | 90% | name+unit+values | 0.54 | [1.71, 2.45, 3.09, 3.87, 4.72, 5.98, 7.15, 8.54, 10.96] |  |  |  |  |  |  |  | CD34 cells [#/mass] in Apheresis product |
| 2264 | afer-hkr | osuus | osuus | 203 | 151 | 100% | name+unit+values | 0 | [0.01, 0.02, 0.04, 0.05, 0.06, 0.08, 0.1, 0.11, 0.13] |  |  |  |  |  |  |  | Hematocrit [Volume Fraction] of Apheresis product |
| 2265 | afer-leuk | e9/l | e9/l | 182 | 141 | 72% | name+unit+values | 0 | [157.8, 184.2, 203.2, 229.1, 253.3, 282.4, 318.4, 338.8, 388.5] |  |  |  |  |  |  |  | Leukocytes [#/volume] in Apheresis product |
| 2266 | afer-leukt | e9/tuote | e9/tuote | 191 | 143 | 94% | name+unit+values | 0 | [33.71, 46.74, 58.97, 65.29, 76.32, 84.79, 93.57, 111.5, 130.7] |  |  |  |  |  |  |  | Leukocytes [#] in Apheresis product |
| 2267 | afer-mns | e8/kg | e8/kg | 185 | 142 | 91% | name+unit+values | 0 | [2.25, 3.02, 3.38, 4.06, 4.41, 5.01, 5.46, 5.88, 6.94] |  |  |  |  |  |  |  | Mononuclear cells [#/mass] in Apheresis product |
| 2268 | afer-mnst | e9/tuote | e9/tuote | 189 | 143 | 93% | name+unit+values | 0 | [18.17, 23.42, 27.46, 30.98, 35.26, 40.14, 42.75, 47.72, 55.92] |  |  |  |  |  |  |  | Mononuclear cells [#] in Apheresis product |
| 2269 | afer-trom | e9/l | e9/l | 204 | 152 | 100% | name+unit+values | 0 | [480, 597, 875, 1070, 1218, 1579, 2086, 2500, 3135] |  |  |  |  |  |  |  | Platelets [#/volume] in Apheresis product |
| 2270 | afosluusto | u/l | u/l | 630 | 555 | 74% | name+unit+values | 0 | [25, 33, 39, 47, 56, 63, 73, 83, 115] | AF[0,66] | N[28] |  |  |  |  |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 2271 | afosluusto |  |  | 217 | 203 | 26% | name+values | 4.15 | [24, 33, 38, 43, 51, 58, 62, 77, 102] | AF[0,66] AM[0,77] | N[18];H[9] |  |  |  |  |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 2272 | afossuoli | u/l | u/l | 478 | 420 | 53% | name+unit+values | 18.2 | [2, 3, 5, 6, 8, 11, 14, 20, 30] | AF[0,12] | N[20] |  |  |  |  |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 2273 | afossuoli |  |  | 428 | 392 | 47% | name+values | 69.16 | [2, 3, 4, 6, 8, 10, 14, 17, 25] | AF[0,12] AM[0,12] | N[16];H[11] | NEG 63%, BELOW 1% |  |  |  |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 2274 | ammonium-ioni | umol/l | umol/l | 436 | 211 | 93% | name+unit+values | 0 | [15, 20, 24, 28, 33, 39, 51, 66, 83] | AF[0,50] AM[0,50] | N[294];A[37];H[95] |  |  |  |  |  | Ammonia [Moles/volume] in Serum or Plasma |
| 2275 | amoxycilli |  |  | 180 | 177 | 97% | name | 100 |  |  |  | BELOW 100% |  |  |  |  | Amoxicillin [Mass/volume] in Serum or Plasma |
| 2276 | angap |  |  | 178 | 85 | 100% | name+values | 0.56 | [14.8, 15.9, 16.9, 17.6, 18.5, 19.1, 19.8, 20.8, 22.5] |  |  |  |  | Anionivaje |  |  | Anion gap [Moles/volume] in Serum or Plasma |
| 2277 | annosvoim |  |  | 182 | 78 | 100% | name | 65.93 |  |  |  |  |  |  |  |  | Dose strength |
| 2278 | atopobiumvaginae |  |  | 131 | 120 | 100% | name | 100 |  |  | N[61];A[61] | NEG 51% |  |  |  |  | Atopobium vaginae [Presence] in Vaginal fluid |
| 2279 | audit | form | form | 399 | 398 | 33% | name+unit+values | 0 | [0, 1, 2, 2, 3, 4, 5, 7, 9] |  |  |  |  |  |  |  | Total score [AUDIT] |
| 2280 | audit |  |  | 826 | 730 | 67% | name+values | 4.12 | [0, 1, 1, 2, 3, 4, 4, 6, 8] |  | N[132] | BELOW <1% |  |  |  |  | Total score [AUDIT] |
| 2281 | audit-c |  |  | 187 | 163 | 100% | name+values | 0 | [1, 1, 2, 2, 3, 3, 3, 4, 5] |  |  |  |  |  |  |  | Total score [AUDIT-C] |
| 2282 | auditkysely | form | form | 414 | 411 | 100% | name+unit+values | 0 | [0, 1, 1, 2, 3, 3, 4, 6, 7] |  |  |  |  |  |  |  | Total score [AUDIT] |
| 2283 | e-anti-c3d |  |  | 186 | 160 | 100% | name | 100 |  |  |  | POS 14%, NEG 3% |  |  | Erythrocyte |  | Direct antiglobulin test.C3d specific [Presence] on Red Blood Cells |
| 2284 | e-anti-igg |  |  | 186 | 160 | 100% | name | 100 |  |  |  | POS 90% |  |  | Erythrocyte |  | Direct antiglobulin test.IgG specific [Presence] on Red Blood Cells |
| 2285 | fb-nh4-ion | umol/l | umol/l | 302 | 156 | 81% | name+unit+values | 0 | [11, 14, 17, 25, 32, 42, 55, 71, 101] | AF[20,65] AM[20,65] | N[14];A[87];L[11] |  | fB-Ammonium-ioni |  | Fasting blood; Foreign body / implant | Ionized | Ammonia [Moles/volume] in Blood --fasting |
| 2286 | fp-ammonium-ioni | umol/l | umol/l | 291 | 152 | 75% | name+unit+values | 0 | [16, 19, 23, 28, 32, 37, 49, 64, 85] | AM[0,50] | N[8];A[60];H[19] |  |  |  | Fasting plasma |  | Ammonia [Moles/volume] in Plasma --fasting |
| 2287 | fp-parathormoni | ng/l | ng/l | 4358 | 2110 | 74% | name+unit+values | 0 | [40.1, 54, 66, 78, 94, 113, 140, 191, 314] | AF[18,80] AM[18,80] MM[18,80] | N[378];A[2468];H[307] |  |  |  | Fasting plasma |  | Parathyrin [Mass/volume] in Serum or Plasma --fasting |
| 2288 | fp-parathormoni | pmol/l | pmol/l | 1214 | 525 | 21% | name+unit+values | 0 | [4.1, 5.5, 7.2, 8.8, 11, 14.4, 18.4, 24.2, 42.2] | AF[1.6,6.9] AM[1.6,6.9] | N[8];A[878] |  |  |  | Fasting plasma |  | Parathyrin [Moles/volume] in Serum or Plasma --fasting |
| 2289 | fp-parathormoni |  |  | 313 | 282 | 5% | name+values | 28.12 | [32, 41, 47, 56, 61, 71, 85, 102, 129] | AF[15,65] AM[15,65] | N[122];A[132] | BELOW 10% |  |  | Fasting plasma |  | Parathyrin [Mass/volume] in Serum or Plasma --fasting |
| 2290 | fp-parathormoni(intakti) | ng/l | ng/l | 268 | 125 | 100% | name+unit+values | 0 | [30.9, 42.3, 51.4, 64.1, 75.4, 91.4, 110, 132, 175] |  | A[161] |  |  |  | Fasting plasma |  | Parathyrin.intact [Mass/volume] in Serum or Plasma --fasting |
| 2291 | fp-parathormoni,intakti | ng/l | ng/l | 718 | 529 | 65% | name+unit+values | 0 | [41, 53, 65, 77, 87, 101, 116, 138, 193] |  | A[418] |  |  |  | Fasting plasma |  | Parathyrin.intact [Mass/volume] in Serum or Plasma --fasting |
| 2292 | fp-parathormoni,intakti | pmol/l | pmol/l | 366 | 136 | 33% | name+unit+values | 0 | [5.3, 7.2, 8.9, 11.9, 15.5, 21.2, 29.3, 41.8, 58.8] |  | A[240];H[50] |  |  |  | Fasting plasma |  | Parathyrin.intact [Moles/volume] in Serum or Plasma --fasting |
| 2293 | fs-gh | mu/l | mu/l | 238 | 92 | 4% | name+unit+values | 0 | [0.43, 0.61, 0.84, 1.17, 1.61, 2.63, 3.61, 5.46, 19.3] | AF[0,14.3] |  |  | fS-Kasvuhormoni |  | Fasting serum |  | Somatotropin [Units/volume] in Serum or Plasma --fasting |
| 2294 | fs-gh | ug/l | ug/l | 4555 | 1662 | 85% | name+unit+values | 1.45 | [0.1, 0.19, 0.32, 0.51, 0.76, 1.17, 1.75, 2.86, 5.01] | AF[0.13,9.9] AM[0.05,2.5] | N[721];A[235];L[12];H[46] |  | fS-Kasvuhormoni |  | Fasting serum |  | Somatotropin [Mass/volume] in Serum or Plasma --fasting |
| 2295 | fs-gh |  |  | 536 | 421 | 10% | name+values | 84.33 | [0.12, 0.19, 0.32, 0.48, 0.72, 1.06, 1.85, 3.1, 5.2] | AF[0,8] AM[0,3] | N[53];A[90];L[11] | BELOW 73% | fS-Kasvuhormoni |  | Fasting serum |  | Somatotropin [Mass/volume] in Serum or Plasma --fasting |
| 2296 | fs-pth | ng/l | ng/l | 1065 | 588 | 69% | name+unit+values | 0 | [30, 42, 54, 65, 88, 116, 157, 232, 408] | AF[15,65] AM[15,65] | N[13];A[595];H[43] |  | fS-Parathormoni |  | Fasting serum |  | Parathyrin [Mass/volume] in Serum or Plasma --fasting |
| 2297 | fs-pth |  |  | 475 | 277 | 31% | name+values | 5.26 | [35, 48, 61, 74, 86, 99, 118, 136, 183] |  | A[164];H[142] |  | fS-Parathormoni |  | Fasting serum |  | Parathyrin [Mass/volume] in Serum or Plasma --fasting |
| 2298 | p-angap | mmol/l | mmol/l | 5888 | 3222 | 96% | name+unit+values | 0 | [6, 7, 8, 8, 9, 9, 10, 11, 13] | AF[8,16] AM[8,16] MM[8,16] | A[1802] |  | P -Anionivaje |  | Plasma |  | Anion gap [Moles/volume] in Serum or Plasma |
| 2299 | p-angap |  |  | 270 | 223 | 4% | name | 100 |  | AF[8,16] AM[8,16] |  |  | P -Anionivaje |  | Plasma |  | Anion gap [Moles/volume] in Serum or Plasma |
| 2300 | p-nh4-ion | umol/l | umol/l | 1298 | 450 | 86% | name+unit+values | 0.62 | [24, 30, 35, 41, 47, 55, 66, 83, 111] | AF[0,50] AM[0,50] | A[581] |  |  | Ammonium-ioni | Plasma | Ionized | Ammonia [Moles/volume] in Plasma |
| 2301 | p-nh4-ion |  |  | 208 | 91 | 14% | name+values | 33.65 | [23, 30, 34, 41, 50, 58, 72, 90, 125] | AF[0,50] AM[0,50] | A[68] |  |  | Ammonium-ioni | Plasma | Ionized | Ammonia [Moles/volume] in Plasma |
| 2302 | pt-acth-ro |  |  | 107 | 94 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Corticotropin stimulation panel - Serum or Plasma |
| 2303 | pt-acthrma |  |  | 217 | 120 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Corticotropin stimulation panel - Serum or Plasma |
| 2304 | pt-acthrmk |  |  | 332 | 167 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Corticotropin stimulation panel - Serum or Plasma |
| 2305 | pt-angirtg |  |  | 364 | 60 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | XR Angiography |
| 2306 | pt-aud-koj |  |  | 121 | 37 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Hearing aid evaluation |
| 2307 | pt-audio, |  |  | 249 | 238 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Audiometry panel |
| 2308 | pt-audio,tk |  |  | 446 | 407 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Audiometry panel |
| 2309 | pt-audio/i |  |  | 442 | 399 | 100% | name+values | 4.07 | [1, 1, 1, 1, 1, 1, 1, 1, 1] |  |  |  |  |  | Patient |  | Audiometry panel |
| 2310 | pt-audit |  |  | 116 | 111 | 100% | name+values | 5.17 | [0, 1, 1, 2, 3, 3, 4, 5, 8] |  |  |  |  |  | Patient |  | Total score [AUDIT] |
| 2311 | pt-eegilta |  |  | 128 | 113 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | EEG study |
| 2312 | s-achrab |  |  | 163 | 156 | 78% | name | 92.64 |  | AF[,0.25] AM[,0.25] |  | BELOW 91% |  |  | Serum |  | Acetylcholine receptor Ab [Moles/volume] in Serum |
| 2313 | s-afmuut | u/l | u/l | 1680 | 1421 | 81% | name+unit+values | 0 | [0, 0, 0, 0, 2, 4, 8, 15, 30] |  | N[968] |  |  |  | Serum |  | Alkaline phosphatase.other [Enzymatic activity/volume] in Serum |
| 2314 | s-afmuut |  |  | 384 | 368 | 19% | name | 96.88 |  |  | N[132] |  |  |  | Serum |  | Alkaline phosphatase.other [Enzymatic activity/volume] in Serum |
| 2315 | s-afsuol1 | u/l | u/l | 1064 | 914 | 87% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 2, 5, 11] | AF[,13] AM[,13] | N[12];A[78];H[19] |  |  |  | Serum |  | Alkaline phosphatase.intestinal 1 [Enzymatic activity/volume] in Serum |
| 2316 | s-afsuol1 |  |  | 158 | 148 | 13% | name+values | 1.27 | [0, 0, 0, 0, 0, 1, 3, 6, 17] | AF[,13] | A[6];H[17] |  |  |  | Serum |  | Alkaline phosphatase.intestinal 1 [Enzymatic activity/volume] in Serum |
| 2317 | s-afsuol2 | u/l | u/l | 1070 | 918 | 87% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 2, 4, 9] | AF[,13] AM[,13] | N[12];A[44];H[12] |  |  |  | Serum |  | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum |
| 2318 | s-afsuol2 |  |  | 156 | 145 | 13% | name+values | 0.64 | [0, 0, 0, 0, 0, 1, 3, 4, 8] | AF[,13] |  |  |  |  | Serum |  | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum |
| 2319 | s-afsuol3 | u/l | u/l | 1075 | 923 | 87% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 2] | AF[,13] AM[,13] | N[12];A[9] |  |  |  | Serum |  | Alkaline phosphatase.intestinal 3 [Enzymatic activity/volume] in Serum |
| 2320 | s-afsuol3 |  |  | 157 | 146 | 13% | name+values | 0.64 | [0, 0, 0, 0, 0, 0, 0, 1, 1] | AF[,13] |  |  |  |  | Serum |  | Alkaline phosphatase.intestinal 3 [Enzymatic activity/volume] in Serum |
| 2321 | s-afsuoli | u/l | u/l | 189 | 160 | 44% | name+unit+values | 0 | [1, 2, 4, 6, 7, 9, 13, 24, 36] | AF[,13] AM[,13] | A[52];H[8] |  |  |  | Serum |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum |
| 2322 | s-afsuoli |  |  | 182 | 167 | 43% | name | 100 |  |  |  | NEG 49%, BELOW 40% |  |  | Serum |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum |
| 2323 | s-gh | ug/l | ug/l | 221 | 118 | 73% | name+unit+values | 1.36 | [0.12, 0.2, 0.4, 0.63, 0.96, 1.3, 1.9, 2.5, 3.3] |  |  |  |  | Kasvuhormoni | Serum |  | Somatotropin [Mass/volume] in Serum or Plasma |

