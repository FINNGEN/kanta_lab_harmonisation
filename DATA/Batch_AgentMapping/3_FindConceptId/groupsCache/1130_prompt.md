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
Here is group 1130.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3026493 | Urate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,228,620 |
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3019145 | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 53,260 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 72,776,170 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 324,020 |
| 3018418 | pH of Serum or Plasma | LOINC | TRUE | [pH] | 1.000 | 2,714,570 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 1.000 | 0 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3000788 | Lamellar bodies [#/volume] in Amniotic fluid | LOINC | TRUE | 10*9/L | 1.000 | 1,900 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 1.000 | 824,550 |
| 40762499 | Oxygen saturation in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 1.000 | 430,503,000 |
| 3009410 | PHENobarbital [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,650 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 1.000 | 0 |
| 36032269 | Testosterone Free [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | pmol/L | 0.983 | 3,660 |
| 3022915 | Valproate Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.970 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.970 | 1,518,890 |
| 3023030 | Cortisol Free [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.970 | 5,250 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 3011465 | Choriogonadotropin.beta subunit free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.965 | 17,610 |
| 3019497 | Choriogonadotropin.beta subunit free [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.956 | 2,860 |
| 40758990 | Choriogonadotropin.beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.952 | 150,100 |
| 4087260 | Peak expiratory flow rate | SNOMED | TRUE |  | 0.951 | 1,465,220 |
| 3036932 | Minor crossmatch [Interpretation] | LOINC | TRUE |  | 0.950 | 0 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.949 | 2,326,960 |
| 46235129 | Cortisol Free [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.946 | 0 |
| 3024966 | Hemoglobin.gastrointestinal [Mass/mass] in Stool | LOINC | TRUE | /10*9 | 0.939 | 192,270 |
| 647911 | Choriogonadotropin.beta subunit free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.939 | 0 |
| 3019038 | Triglyceride [Moles/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mmol/L | 0.937 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.934 | 16,730,830 |
| 40758988 | Choriogonadotropin.beta subunit free [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.934 | 0 |
| 3014702 | Chromogranin A [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.932 | 26,030 |
| 3020911 | Cortisol [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.932 | 0 |
| 3025411 | PHENobarbital [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 338,000 |
| 3025839 | Triglyceride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.925 | 3,225,460 |
| 3009466 | Valproate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 22,610 |
| 3021600 | Valproate Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.923 | 38,110 |
| 3966536 | Testosterone Free [Mass/volume] in Serum or Plasma by Calculation | LOINC | TRUE | ng/L | 0.922 | 0 |
| 3027328 | Cortisol Free [Moles/time] in 24 hour Urine by HPLC | LOINC | TRUE | nmol/(24.h) | 0.922 | 0 |
| 3038136 | Choriogonadotropin.beta subunit [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.922 | 602,210 |
| 3037556 | Urate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.921 | 38,093,470 |
| 3019309 | Folate [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.920 | 5,340 |
| 3011996 | Choriogonadotropin.beta subunit [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.918 | 604,090 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 3005309 | Salicylates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.918 | 1,490 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.917 | 0 |
| 649070 | Salicylates [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.915 | 0 |
| 3014564 | Cortisol Free [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.911 | 74,100 |
| 3033621 | Mycoplasma hominis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.910 | 34,760 |
| 3020979 | Major crossmatch.re-crossmatch [Interpretation] | LOINC | TRUE |  | 0.910 | 0 |
| 36305393 | Pure tone threshold audiometry panel | LOINC | TRUE |  | 0.909 | 0 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 0.909 | 1,972,810 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 0.907 | 52,179,580 |
| 3016401 | Ureaplasma urealyticum [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.907 | 29,760 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.907 | 0 |
| 3030823 | Cortisol [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.906 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 3000787 | Salicylates [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.903 | 1,017,310 |
| 1002102 | Choriogonadotropin.intact+Beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.903 | 0 |
| 3026283 | Cortisol Free [Moles/volume] in 24 hour Urine by HPLC | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 3037739 | Cortisol Free [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.902 | 4,930 |
| 645803 | Choriogonadotropin.beta subunit [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 4106714 | Peak expiratory flow measurement | SNOMED | TRUE |  | 0.898 | 3,370,090 |
| 3049997 | Major crossmatch [Interpretation] --after transfusion reaction | LOINC | TRUE |  | 0.896 | 0 |
| 3012503 | Cortisol Free [Moles/time] in 24 hour Urine by Radioimmunoassay (RIA) | LOINC | TRUE | nmol/(24.h) | 0.893 | 0 |
| 3021614 | Rheumatoid factor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 3,621,630 |
| 37021229 | Gastrointestinal viral pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 1091245 | Enteric bacteria panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.891 | 59,780 |
| 3030625 | Rheumatoid factor IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 37,100 |
| 1092191 | Enteric pathogen panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3022632 | Rheumatoid factor IgM [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 53,760 |
| 3046858 | Cortisol Free [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.889 | 7,390 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3003160 | Major crossmatch [Interpretation] --post immediate spin | LOINC | TRUE |  | 0.887 | 0 |
| 3028566 | Urate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.886 | 0 |
| 3018301 | Testosterone Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.885 | 32,580 |
| 3040395 | PHENobarbital [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 645187 | Iron [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 36660011 | Hepatitis B virus surface Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.884 | 0 |
| 1092353 | Enteric parasite panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 36659896 | Hepatitis C virus Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.882 | 0 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3023456 | Valproate Free/Valproate.total in Serum or Plasma | LOINC | TRUE | % | 0.880 | 6,870 |
| 3007629 | Mephobarbital [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.879 | 0 |
| 3013678 | Triglyceride [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.879 | 4,620 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 3009305 | Lamellar bodies [Presence] in Amniotic fluid | LOINC | TRUE |  | 0.879 | 0 |
| 649330 | PHENobarbital [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.878 | 0 |
| 3022989 | PENTobarbital [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.876 | 0 |
| 36660589 | Hepatitis B virus core Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.876 | 0 |
| 3003488 | Major crossmatch [Interpretation] by Immediate spin | LOINC | TRUE |  | 0.876 | 18,646,360 |
| 3006407 | Chromogranin A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.875 | 65,850 |
| 1761861 | Pure tone bone conduction threshold audiometry panel | LOINC | TRUE |  | 0.874 | 0 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.874 | 0 |
| 3001997 | Major crossmatch [Interpretation] by Prewarmed | LOINC | TRUE |  | 0.874 | 0 |
| 1091917 | Rheumatoid factor [Units/volume] in Specimen | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.874 | 0 |
| 3027874 | Urate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.874 | 27,490 |
| 3017950 | Salicylates [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3016201 | Valproate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.873 | 2,305,500 |
| 43055511 | Salicylates [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.872 | 0 |
| 3045233 | Primidone+PHENobarbital [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.871 | 0 |
| 3022192 | Triglyceride [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.870 | 122,062,100 |
| 647936 | Urate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.870 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 36660732 | Hepatitis B virus DNA panel - Serum or Plasma | LOINC | TRUE |  | 0.868 | 0 |
| 3024886 | PHENobarbital [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 0 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.866 | 0 |
| 37172997 | Salicylate mass concentration in serum | SNOMED | TRUE |  | 0.865 | 0 |
| 3034871 | T cell crossmatch [Interpretation] | LOINC | TRUE |  | 0.865 | 10,330 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.865 | 30,113,660 |
| 3015688 | Rheumatoid factor [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.865 | 38,810 |
| 44816817 | PHENobarbital [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.864 | 0 |
| 21492659 | Gastrointestinal pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.864 | 72,560 |
| 3006476 | PHENobarbital Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.862 | 1,330 |
| 3046728 | Iron [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.861 | 2,930 |
| 3024763 | Rheumatoid factor [Units/volume] in Serum by Nephelometry | LOINC | TRUE | 10*3.[iU]/L | 0.860 | 199,410 |
| 3006270 | Folate [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.860 | 0 |
| 3030930 | Rheumatoid factor IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.860 | 43,860 |
| 3010424 | Ferritin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.859 | 132,980 |
| 1469947 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --1st specimen | LOINC | TRUE | ug/L | 0.859 | 0 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.858 | 62,320 |
| 3008520 | Urate [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.858 | 1,860 |
| 618886 | Peak expiratory flow rate after exercise | SNOMED | TRUE |  | 0.856 | 0 |
| 36660489 | Hepatitis B virus core IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.853 | 0 |
| 42868423 | Ureaplasma parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.853 | 11,210 |
| 40759126 | Platelet aggregation ADP induced in Blood --5 umol/L | LOINC | TRUE |  | 0.852 | 0 |
| 4066034 | Peak expiratory pressure | SNOMED | TRUE |  | 0.852 | 0 |
| 3038920 | Triglyceride in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.852 | 1,410 |
| 3035336 | Opiates [Presence] in Unknown substance | LOINC | TRUE |  | 0.852 | 0 |
| 3038350 | Major crossmatch [Interpretation] by Electronic | LOINC | TRUE |  | 0.851 | 13,187,150 |
| 646927 | Hemoglobin [Measurement] in Stool from gastrointestinal | LOINC | FALSE |  | 0.850 | 0 |
| 3019732 | Mycoplasma hominis Ab [Presence] in Serum | LOINC | TRUE |  | 0.849 | 0 |
| 4208965 | Expected peak expiratory flow rate | SNOMED | TRUE |  | 0.848 | 644,840 |
| 3037605 | Salicylurate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.848 | 0 |
| 21493361 | Gastrointestinal pathogens DNA and RNA panel - Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.846 | 2,480 |
| 37170468 | Salicylate mass concentration in plasma | SNOMED | TRUE |  | 0.846 | 0 |
| 3021862 | Iron [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.845 | 78,030 |
| 3016102 | Rheumatoid factor IgM [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.845 | 58,790 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.845 | 0 |
| 3023800 | Rheumatoid factor [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.845 | 3,200 |
| 3034549 | Salicylates [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | mg/L | 0.844 | 0 |
| 3035569 | Folate [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.844 | 903,400 |
| 21494218 | Salicylates free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.844 | 0 |
| 3003095 | Rheumatoid factor [Units/volume] in Synovial fluid | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 0 |
| 36660125 | Hepatitis B virus surface Ag and Hepatitis B virus e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.843 | 0 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.842 | 0 |
| 40759127 | Platelet aggregation ADP induced in Blood --10 umol/L | LOINC | TRUE |  | 0.842 | 3,830 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.840 | 35,660 |
| 3022620 | Valproate [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.839 | 0 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.839 | 0 |
| 36305767 | Norovirus genogroups I and II RNA panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.839 | 0 |
| 1470053 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --2nd specimen | LOINC | TRUE | ug/L | 0.839 | 0 |
| 3026895 | Opiates [Presence] in Stool | LOINC | TRUE |  | 0.838 | 0 |
| 3009237 | Chromogranin A [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.838 | 7,790 |
| 3001858 | Opiates [Presence] in Meconium | LOINC | TRUE |  | 0.838 | 5,960 |
| 3012789 | Triglyceride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.838 | 7,410 |
| 37019734 | Chronic hepatitis differentiation between hepatitis B and C virus panel - Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 40762508 | Oxygen saturation in Arterial blood by Pulse oximetry --resting | LOINC | TRUE |  | 0.837 | 0 |
| 40760885 | Valproate.free and Valproate panel - Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.837 | 919,580 |
| 4091134 | Pure tone audiometry | SNOMED | TRUE |  | 0.836 | 459,010 |
| 1469504 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --3rd specimen | LOINC | TRUE | ug/L | 0.836 | 0 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.835 | 3,020 |
| 3020155 | Valproate Free [Mass/volume] in Saliva (oral fluid) | LOINC | TRUE | mg/L | 0.835 | 92,940 |
| 42868692 | Triglyceride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.835 | 54,410 |
| 645212 | Chromogranin A [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.835 | 0 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.833 | 0 |
| 3012713 | Urate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.833 | 0 |
| 37151702 | Chromogranin A molar concentration in serum | SNOMED | TRUE |  | 0.833 | 0 |
| 37021540 | Ureaplasma parvum DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.833 | 0 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.832 | 2,660 |
| 42870504 | Mycoplasma hominis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.832 | 60,580 |
| 40762501 | Oxygen saturation in Arterial blood by Pulse oximetry --on room air | LOINC | TRUE |  | 0.832 | 0 |
| 3039962 | Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.830 | 78,520 |
| 40761554 | Hemoglobin.gastrointestinal.lower [Mass/volume] in Stool by Immunoassay | LOINC | TRUE | ug/L | 0.830 | 389,550 |
| 3036664 | Testosterone Free [Moles/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | pmol/L | 0.830 | 7,350 |
| 4090330 | Single peak expiratory flow rate | SNOMED | TRUE |  | 0.830 | 0 |
| 1175359 | Enterovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.829 | 0 |
| 3048564 | Hepatitis C virus FibroSURE panel - Serum or Plasma | LOINC | TRUE |  | 0.829 | 7,290 |
| 3050630 | Triglyceride in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.829 | 0 |
| 3042301 | Urate [Moles/volume] in Synovial fluid | LOINC | TRUE | umol/L | 0.828 | 0 |
| 21491327 | Allopurinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 0 |
| 37020268 | Mycoplasma hominis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.828 | 5,030 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.826 | 0 |
| 3016049 | Testosterone Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.825 | 3,283,860 |
| 37473900 | Chromogranin A mass concentration in serum | SNOMED | FALSE |  | 0.824 | 0 |
| 3039326 | INR in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | 1 | 0.823 | 0 |
| 37019628 | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.822 | 0 |
| 42870505 | Ureaplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.821 | 46,570 |
| 37156003 | pO2 (oxygen percent saturation) in arterial blood by pulse oximetry | SNOMED | TRUE |  | 0.821 | 0 |
| 4090327 | Maximum expiratory flow rate | SNOMED | TRUE |  | 0.821 | 0 |
| 37021149 | Gastrointestinal parasitic pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.820 | 0 |
| 3040934 | Opiates [Presence] in Hair | LOINC | TRUE |  | 0.819 | 0 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.818 | 0 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.818 | 702,620 |
| 37172763 | Chromogranin A molar concentration in plasma | SNOMED | TRUE |  | 0.818 | 0 |
| 3042234 | Platelet aggregation ADP induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.817 | 6,530 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.816 | 0 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.816 | 483,130 |
| 42868424 | Ureaplasma urealyticum+Ureaplasma parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.816 | 0 |
| 40481341 | Measurement of protein and glucose in urine specimen using reagent test strip | SNOMED | TRUE |  | 0.815 | 0 |
| 4193576 | Peak expiratory flow rate after bronchodilation | SNOMED | TRUE |  | 0.814 | 163,440 |
| 3011061 | Mycoplasma sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.814 | 0 |
| 37020575 | Ureaplasma urealyticum DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.814 | 0 |
| 44509509 | Measurement of peak expiratory flow rate | OPCS4 | TRUE |  | 0.814 | 0 |
| 37170198 | Calculated free testosterone molar concentration in serum | SNOMED | TRUE |  | 0.814 | 0 |
| 40762506 | Oxygen saturation in Arterial blood by Pulse oximetry --pre physiotherapy | LOINC | TRUE |  | 0.813 | 0 |
| 3017055 | Platelet aggregation ADP induced in Platelet rich plasma | LOINC | TRUE | % | 0.812 | 8,060 |
| 3018279 | Valproate.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.812 | 63,240 |
| 3021022 | Opiates [Presence] in Gastric fluid | LOINC | TRUE |  | 0.810 | 0 |
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.810 | 67,010 |
| 1091626 | Ureaplasma parvum DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.808 | 0 |
| 1259621 | Platelet aggregation ADP induced ATP secretion in Blood --2 umol/L | LOINC | TRUE | % | 0.808 | 0 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.807 | 247,690 |
| 3028973 | Iron [Mass/volume] in Serum or Plasma --7th specimen | LOINC | TRUE | ug/L | 0.807 | 0 |
| 40759123 | Platelet aggregation ADP induced ATP secretion in Blood --5 umol/L | LOINC | TRUE |  | 0.807 | 0 |
| 3033067 | Iron [Mass/volume] in Serum or Plasma --8th specimen | LOINC | TRUE | ug/L | 0.806 | 0 |
| 40759132 | Platelet aggregation ADP induced ATP secretion in Blood --10 umol/L | LOINC | TRUE |  | 0.806 | 0 |
| 3021960 | Folate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.806 | 172,080 |
| 3030122 | Iron [Mass/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 40762332 | Chromogranin A [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.805 | 0 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.804 | 795,060 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.804 | 73,560,830 |
| 3016251 | Hemoglobin.gastrointestinal [Presence] in Stool | LOINC | TRUE |  | 0.804 | 11,360,700 |
| 3036275 | Valproate.bound/Valproate.total in Serum or Plasma | LOINC | TRUE | % | 0.804 | 0 |
| 1469805 | Hemoglobin-haptoglobin complex [Mass/volume] in Stool | LOINC | TRUE | ug/L | 0.802 | 0 |
| 4193585 | Peak expiratory flow rate before bronchodilation | SNOMED | TRUE |  | 0.800 | 646,890 |
| 1091847 | Trichomonas vaginalis [Presence] in Specimen | LOINC | TRUE |  | 0.799 | 0 |
| 36031280 | Stenotrophomonas maltophilia DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.799 | 5,810 |
| 4152161 | Total body plethysmography | SNOMED | TRUE |  | 0.798 | 159,670 |
| 1617179 | Oxygen saturation in 12 hour mean Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.798 | 0 |
| 40762897 | Mycoplasma sp+Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.798 | 0 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.798 | 7,649,810 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.797 | 0 |
| 3002112 | Folate [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.796 | 9,457,600 |
| 3035428 | Opiates [Presence] in Vitreous fluid | LOINC | TRUE |  | 0.796 | 0 |
| 37020464 | Mycoplasma hominis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.795 | 0 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.795 | 2,836,020,740 |
| 3038571 | Testosterone.free+weakly bound [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.794 | 0 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 0.793 | 0 |
| 42868714 | Testosterone Free [Moles/volume] in Serum or Plasma by Detection limit <= 3.47 pmol/L | LOINC | TRUE | pmol/L | 0.793 | 0 |
| 3023562 | Opiates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.792 | 1,023,680 |
| 3041066 | Chromogranin A [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.792 | 0 |
| 1002107 | Stenotrophomonas maltophilia DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.790 | 5,530 |
| 37163397 | Chromogranin B molar concentration in serum | SNOMED | TRUE |  | 0.790 | 0 |
| 648106 | Testosterone Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.790 | 0 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.790 | 3,715,660 |
| 40762507 | Oxygen saturation in Arterial blood by Pulse oximetry --pre treatment | LOINC | TRUE |  | 0.789 | 0 |
| 36660109 | Platelet aggregation ADP induced in Platelet rich plasma --1.2 umol/L | LOINC | TRUE | % | 0.788 | 0 |
| 36305237 | Oxygen saturation in Arterial blood by Pulse oximetry --W exercise | LOINC | TRUE | % | 0.787 | 0 |
| 3042736 | Bacteria [Presence] in Specimen | LOINC | TRUE |  | 0.787 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.785 | 57,870 |
| 3038915 | Platelet aggregation ADP induced in Platelet rich plasma --20 umol/mL | LOINC | TRUE | % | 0.784 | 2,750 |
| 1091702 | Ureaplasma parvum DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.783 | 0 |
| 3033167 | Mycoplasma sp [Presence] in Specimen by Hoechst stain | LOINC | TRUE |  | 0.782 | 0 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.782 | 1,410 |
| 21491003 | Platelet aggregation ADP induced in Platelet rich plasma --2.5 umol/L | LOINC | TRUE | % | 0.782 | 0 |
| 1091927 | Ureaplasma parvum DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.781 | 0 |
| 1091234 | Mycoplasma hominis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.780 | 0 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.779 | 19,218,720 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.778 | 17,650 |
| 3052851 | Hemolysis interference index of Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.778 | 1,095,980 |
| 3051611 | Lipemic interference index of Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.776 | 22,570 |
| 37208755 | Folate mass concentration in red blood cells | SNOMED | TRUE |  | 0.775 | 0 |
| 1469541 | Mycoplasma hominis DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.775 | 0 |
| 1091288 | Mycoplasma hominis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.774 | 0 |
| 42869893 | Pathology report.section heading | LOINC | TRUE |  | 0.773 | 0 |
| 1092073 | Hemoglobin.gastrointestinal.lower [Presence] in Stool | LOINC | TRUE |  | 0.771 | 0 |
| 3007597 | Pathology report gross observation Narrative | LOINC | TRUE |  | 0.769 | 2,926,940 |
| 645112 | Stenotrophomonas maltophilia.multidrug resistant [Presence] in Specimen by Organism specific culture | LOINC | FALSE |  | 0.769 | 0 |
| 3025891 | Pathology report final diagnosis Narrative | LOINC | TRUE |  | 0.766 | 16,562,420 |
| 40768793 | Breast Pathology biopsy report | LOINC | TRUE |  | 0.764 | 0 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.764 | 0 |
| 37172678 | Folate molar concentration in whole blood | SNOMED | TRUE |  | 0.761 | 0 |
| 3005897 | Protein [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.761 | 129,934,090 |
| 3005025 | FEV1 --pre bronchodilation | LOINC | TRUE |  | 0.758 | 646,720 |
| 3036987 | Folate [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.758 | 15,426,500 |
| 4040211 | Lamellar bodies count | SNOMED | TRUE |  | 0.757 | 11,610 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.756 | 130,388,900 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.754 | 3,403,090 |
| 1616736 | Protein/Creatinine Qualitative in Urine by Test strip | LOINC | TRUE |  | 0.753 | 0 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.753 | 3,683,640 |
| 3012471 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.753 | 8,500,280 |
| 645985 | Folate [Measurement] in Blood | LOINC | FALSE |  | 0.752 | 0 |
| 3023550 | FEV1 --post bronchodilation | LOINC | TRUE |  | 0.752 | 163,210 |
| 3005983 | Pathology report Cancer Narrative | LOINC | TRUE |  | 0.749 | 16,470 |
| 3005534 | Adenovirus Ag [Presence] in Throat | LOINC | TRUE |  | 0.749 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.748 | 0 |
| 3022830 | FEV1 Predicted --post bronchodilation | LOINC | TRUE |  | 0.748 | 8,650 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.747 | 0 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.744 | 0 |
| 3019480 | FEV1 Predicted --pre bronchodilation | LOINC | TRUE |  | 0.743 | 0 |
| 44786996 | Sodium and Potassium panel [Moles/volume] - Blood | LOINC | TRUE |  | 0.743 | 0 |
| 3005794 | Folate [Presence] in Blood | LOINC | TRUE |  | 0.743 | 0 |
| 4090981 | Body plethysmography - oscillation technique | SNOMED | TRUE |  | 0.741 | 0 |
| 3015977 | Adenovirus Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.741 | 0 |
| 1469908 | Stenotrophomonas maltophilia DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.739 | 0 |
| 21494138 | Phytanate and pristanate panel - Serum or Plasma | LOINC | TRUE |  | 0.738 | 0 |
| 647014 | Adenovirus Ag [Measurement] in Throat | LOINC | FALSE |  | 0.734 | 0 |
| 42868459 | FEV1/FVC --post bronchodilation | LOINC | TRUE |  | 0.734 | 148,800 |
| 40491344 | Measurement of pH of serum or plasma of fetal blood specimen | SNOMED | TRUE |  | 0.732 | 0 |
| 3038908 | pH of Blood product unit | LOINC | TRUE | [pH] | 0.730 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.730 | 682,320 |
| 4092964 | Body plethysmography - interruptor technique | SNOMED | TRUE |  | 0.729 | 0 |
| 1617160 | Diagnostic audiology results panel | LOINC | TRUE |  | 0.729 | 0 |
| 40485069 | Measurement of pH of plasma of arterial blood specimen at 37 degrees Celsius | SNOMED | TRUE |  | 0.728 | 0 |
| 3045783 | Sodium and Potassium panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.728 | 0 |
| 4202350 | Basic comprehensive audiometry testing | SNOMED | TRUE |  | 0.727 | 0 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.727 | 0 |
| 3008787 | Adenovirus Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.727 | 0 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 0.726 | 993,040 |
| 40764164 | Stenotrophomonas maltophilia DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.726 | 0 |
| 4079014 | Pure tone audiometry using attention raising techniques | SNOMED | TRUE |  | 0.723 | 0 |
| 3031442 | DNA index in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.723 | 0 |
| 4069408 | Basic pure tone audiometry, air and bone | SNOMED | TRUE |  | 0.722 | 0 |
| 3010417 | Phosphatidylglycerol [Mass/volume] in Amniotic fluid | LOINC | TRUE | mg/L | 0.721 | 0 |
| 3018672 | pH of Body fluid | LOINC | TRUE | [pH] | 0.720 | 3,876,790 |
| 3051651 | Icteric interference index of Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.720 | 24,380 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.720 | 1,537,530 |
| 3024762 | Glucose [Mass/volume] in Serum or Plasma --8 hours fasting | LOINC | TRUE | mg/L | 0.720 | 437,840 |
| 3013585 | Phosphatidylglycerol [Units/volume] in Amniotic fluid | LOINC | TRUE |  | 0.719 | 0 |
| 1616467 | Auditory brainstem response panel | LOINC | TRUE |  | 0.719 | 0 |
| 3017678 | Lecithin [Units/volume] in Amniotic fluid | LOINC | TRUE |  | 0.719 | 0 |
| 4294874 | FEV1 after bronchodilation | SNOMED | TRUE |  | 0.718 | 46,980 |
| 3025211 | Glucose [Mass/volume] in Serum or Plasma --10 hours fasting | LOINC | TRUE | mg/L | 0.715 | 82,150 |
| 42528767 | Chromosome painting analysis in Blood or Tissue by FISH | LOINC | TRUE |  | 0.715 | 0 |
| 4091727 | Air conduction pure tone audiometry, manual with ear phones | SNOMED | TRUE |  | 0.715 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.714 | 871,840 |
| 1002133 | Osmolality of Serum or Plasma--5 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.714 | 0 |
| 4091729 | Automated pure tone audiometry | SNOMED | TRUE |  | 0.714 | 0 |
| 3002009 | Glucose [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.713 | 161,860 |
| 1617281 | Inspiratory capacity by Spirometry --post bronchodilation | LOINC | TRUE |  | 0.713 | 0 |
| 3019225 | pH of Specimen | LOINC | TRUE | [pH] | 0.713 | 881,140 |
| 3030171 | Hydrogen ion [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.712 | 0 |
| 3009482 | Gastrin [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.711 | 0 |
| 36303801 | Heart rate --post bronchodilation | LOINC | TRUE |  | 0.710 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.710 | 0 |
| 3039618 | Terminal deoxyribonucleotidyl transferase cells/cells in Tissue by Flow cytometry (FC) | LOINC | TRUE | % | 0.709 | 0 |
| 36304575 | Protein and creatinine panel - Urine | LOINC | TRUE |  | 0.709 | 280,910 |
| 1002379 | Osmolality of Serum or Plasma--7 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.709 | 0 |
| 1002040 | Osmolality of Serum or Plasma--6 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.709 | 0 |
| 3004540 | DNA index in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.708 | 0 |
| 1617391 | Inspiratory capacity by Spirometry --pre bronchodilation | LOINC | TRUE |  | 0.707 | 0 |
| 3964908 | in Blood or Tissue by FISH | LOINC | TRUE |  | 0.707 | 0 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 0.705 | 174,950 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.704 | 4,280 |
| 1091896 | Stenotrophomonas maltophilia DNA [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.704 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.704 | 0 |
| 36304429 | Pseudomonas aeruginosa sodA gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.702 | 0 |
| 40762868 | Phosphatidylglycerol [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.702 | 0 |
| 3013094 | Hepatic function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.701 | 275,740 |
| 36203580 | Serratia marcescens DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.700 | 8,990 |
| 648566 | Sodium/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.700 | 0 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.698 | 0 |
| 37171918 | Stenotrophomonas maltophilia culture qualitative result | SNOMED | TRUE |  | 0.697 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 3035904 | Lecithin/Sphingomyelin [Ratio] in Amniotic fluid | LOINC | TRUE | 1 | 0.695 | 1,740 |
| 40758900 | Erythrocytes [#/volume] in Amniotic fluid | LOINC | TRUE | 10*9/L | 0.695 | 0 |
| 3011305 | Lecithin/Sphingomyelin [Mass Ratio] in Amniotic fluid | LOINC | TRUE |  | 0.694 | 0 |
| 43055237 | Amylase and triacylglycerol lipase panel - Serum or Plasma | LOINC | TRUE |  | 0.693 | 0 |
| 36203227 | Pseudomonas aeruginosa DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.690 | 9,390 |
| 3964803 | Pharyngeal pathogens DNA and RNA panel - Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.689 | 0 |
| 3028067 | Functional residual capacity by Plethysmograph body box | LOINC | TRUE |  | 0.687 | 0 |
| 40763308 | DNA index 4 in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.686 | 0 |
| 3031196 | DNA index 2 in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.685 | 0 |
| 646204 | Terminal deoxyribonucleotidyl transferase cells/Cells in Specimen by Flow cytometry (FC) | LOINC | FALSE |  | 0.685 | 0 |
| 21492525 | Creatine, guanidinoacetate and creatinine panel - Urine | LOINC | TRUE |  | 0.685 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 3007515 | Volume Thoracic gas by Plethysmograph body box | LOINC | TRUE |  | 0.683 | 0 |
| 648972 | Terminal deoxyribonucleotidyl transferase cells/Cells in Bone marrow by Flow cytometry (FC) | LOINC | FALSE |  | 0.683 | 0 |
| 3966678 | Adenovirus DNA [Presence] in Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.682 | 0 |
| 4082379 | Plethysmographic monitoring | SNOMED | TRUE |  | 0.682 | 0 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.681 | 0 |
| 42868488 | Positive airway pressure panel | LOINC | TRUE |  | 0.679 | 0 |
| 1092102 | Creatine, guanidinoacetate and creatinine panel - Serum or Plasma | LOINC | TRUE |  | 0.677 | 0 |
| 37020604 | Airway resistance measured/predicted by Plethysmograph body box | LOINC | TRUE |  | 0.677 | 0 |
| 3045045 | FEV1 --post dose methacholine | LOINC | TRUE |  | 0.676 | 0 |
| 3047005 | Sodium/Creatinine [Ratio] in Urine | LOINC | TRUE | mol/kg | 0.674 | 45,960 |
| 4070662 | Plethysmography | SNOMED | TRUE |  | 0.672 | 3,030 |
| 3043291 | FEV1 --post 10 mg/mL methacholine | LOINC | TRUE |  | 0.668 | 0 |
| 40760099 | Sodium/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | mol/kg | 0.667 | 0 |
| 37473074 | Post-bronchodilator response evaluation by plethysmography | SNOMED | FALSE |  | 0.666 | 0 |
| 3046522 | FEV1 --post 25 mg/mL methacholine | LOINC | TRUE |  | 0.666 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.665 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.664 | 0 |
| 4036125 | Inhalation bronchial challenge testing | SNOMED | TRUE |  | 0.663 | 0 |
| 3046754 | FEV1 --post 2.5 mg/mL methacholine | LOINC | TRUE |  | 0.662 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.660 | 0 |
| 3010057 | Respiratory rate --pre inhalation therapy | LOINC | TRUE |  | 0.659 | 1,960 |
| 3046800 | FEV1 --post 0.025 mg/mL methacholine | LOINC | TRUE |  | 0.659 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 40758294 | Paroxysmal nocturnal panel - Blood | LOINC | TRUE |  | 0.650 | 2,160 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.648 | 0 |
| 3019610 | Respiratory rate --post inhalation therapy | LOINC | TRUE |  | 0.643 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 21494982 | Neurological assessment panel | LOINC | TRUE |  | 0.642 | 0 |
| 21491758 | Electroretinography (ERG) panel | LOINC | TRUE |  | 0.641 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 36031935 | Sedation panel NPASS | LOINC | TRUE |  | 0.638 | 0 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.638 | 19,566,170 |
| 3029194 | Respiratory therapy goal Respiratory therapy | LOINC | TRUE |  | 0.635 | 0 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |
| 4091608 | Inhalational provocation test | SNOMED | TRUE |  | 0.567 | 0 |
| 21493094 | Meals 24 hour Measured | LOINC | TRUE |  | 0.565 | 0 |
| 3007743 | Respiratory therapy service attachment | LOINC | TRUE |  | 0.564 | 0 |
| 21493944 | Percentage of meal eaten | LOINC | TRUE |  | 0.553 | 0 |
| 40491485 | Transcranial Doppler ultrasound velocimetry | SNOMED | TRUE |  | 0.524 | 0 |
| 4201551 | Time of last oral fluid intake | SNOMED | TRUE |  | 0.513 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5868 | 1.savuke(min) |  |  | 114 | 112 | 100% | name+values | 31.58 | [0, 0, 0, 0, 0, 0, 0, 0, 10] |  |  |  |  |  |  |  | How soon after you wake up do you smoke your first cigarette |
| 5869 | am-lamel | e9/l | e9/l | 333 | 233 | 97% | name+unit+values | 0 | [8, 13, 17, 21, 28, 34, 41, 50, 62] |  | N[51] |  | Am-Lamellaarikappaleet |  | Amniotic fluid |  | Lamellar bodies [#/volume] in Amniotic fluid |
| 5870 | b-multiplateadp |  |  | 152 | 137 | 100% | name+values | 1.97 | [16, 23, 27, 30, 34, 41, 50, 58, 74] |  | N[33];A[119] |  |  |  | Blood |  | Platelet aggregation.ADP induced in Blood |
| 5871 | b-nakkrea(na,k,krea),vieritesti(klooni) |  |  | 128 | 110 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Sodium and Potassium and Creatinine panel - Blood |
| 5872 | b-stenotrophomonasmaltophilia |  |  | 370 | 311 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Stenotrophomonas maltophilia [Presence] in Blood |
| 5873 | bodypl |  |  | 326 | 153 | 100% | name | 100 |  |  |  |  | Bodyplethysmografia |  |  |  | Body plethysmography panel |
| 5874 | brdil |  |  | 428 | 374 | 100% | name | 100 |  |  | N[139] |  | Bronkodilaatiokoe, spirometria tai PEF |  |  |  | Spirometry panel --pre and post bronchodilation |
| 5875 | c-reakt.prot,oma |  |  | 119 | 42 | 100% | name | 57.98 |  |  | N[9] | BELOW 58% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 5876 | crpvastaanotolla | mg/l | mg/l | 302 | 206 | 17% | name+unit+values | 0 | [5, 5, 5, 7, 9, 13, 19, 27, 45] |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 5877 | crpvastaanotolla |  |  | 1455 | 545 | 83% | name+values | 46.94 | [6, 7, 9, 10, 14, 18, 25, 36, 56] |  |  | BELOW 40% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 5878 | du-kors-v | nmol | nmol/24h | 2523 | 1745 | 85% | name+unit+values | 0.2 | [26, 38, 50, 63, 76, 95, 121, 164, 256] | AF[30,144] AM[30,144] MF[30,144] | N[397];A[671];L[78];H[165] |  | dU-Kortisoli, vapaa |  | 24-hour urine | Free or unconjugated | Cortisol.free [Moles/time] in 24 hour Urine |
| 5879 | du-kors-v |  |  | 294 | 258 | 10% | name+values | 51.02 | [25, 36, 50, 64, 79, 100, 120, 159, 221] | AF[30,144] AM[30,144] | N[16];A[52];L[7];H[15] | BELOW 6% | dU-Kortisoli, vapaa |  | 24-hour urine | Free or unconjugated | Cortisol.free [Moles/time] in 24 hour Urine |
| 5880 | ekg,hoitoyksikönottama |  |  | 214 | 150 | 100% | name | 100 |  |  |  |  |  |  |  |  | 12 lead EKG panel |
| 5881 | ekgasiakkaanottama |  |  | 267 | 196 | 100% | name | 100 |  |  | N[10] |  |  |  |  |  | 12 lead EKG panel |
| 5882 | folaatti(fe-folaat) | nmol/l | nmol/l | 320 | 288 | 96% | name+unit+values | 0 | [1455, 1637, 1740, 1864, 2017, 2153, 2306, 2524, 2767] | AF[1187,2854] AM[1187,2854] | N[292];A[28] |  |  |  |  |  | Folate [Moles/volume] in Red Blood Cells --fasting |
| 5883 | fp-rauta(osat.) | umol/l | umol/l | 398 | 300 | 100% | name+unit+values | 0 | [9, 12, 14, 15, 17, 18, 19, 22, 25] | AF[9,34] AM[9,34] | N[348];A[50] |  |  |  | Fasting plasma |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 5884 | fp-triglyseridit,plasmasta,paastotilassa | mmol/l | mmol/l | 217 | 154 | 100% | name+unit+values | 0 | [0.77, 0.9, 1, 1.08, 1.16, 1.27, 1.45, 1.67, 1.96] | AF[,1.7] AM[,1.7] | N[172];A[22] |  |  |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 5885 | fs-lipidit,paketti(kol,hdl,trigly,ldl) |  |  | 436 | 169 | 100% | name | 100 |  |  | N[381] |  |  |  | Fasting serum |  | Lipid panel - Serum or Plasma --fasting |
| 5886 | gastroskopiakoepalat |  |  | 139 | 116 | 100% | name | 100 |  |  |  |  |  |  |  |  | Surgical pathology report |
| 5887 | happisaturaatiovastaanotolla |  |  | 231 | 163 | 100% | name | 94.81 |  |  |  |  |  |  |  |  | Oxygen saturation in Arterial blood by Pulse oximetry |
| 5888 | hengalp |  |  | 300 | 281 | 100% | name | 100 |  |  |  |  | Hengityksen allergeenialtistus (spirometria tai PEF) |  |  |  | Spirometry panel --post allergen challenge |
| 5889 | kolonoskopiakoepalat |  |  | 134 | 92 | 100% | name | 100 |  |  |  |  |  |  |  |  | Surgical pathology report |
| 5890 | kromograniinia,plasmasta,paastotilassa | nmol/l | nmol/l | 102 | 39 | 60% | name+unit | 0 |  |  | A[68] |  |  |  |  |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 5891 | lisävastaus,patologia |  |  | 216 | 142 | 100% | name | 100 |  |  |  |  |  |  |  |  | Surgical pathology report |
| 5892 | mycoplasmahominis |  |  | 167 | 142 | 100% | name | 100 |  |  | N[35] | POS 9%, NEG 91% |  |  |  |  | Mycoplasma hominis [Presence] in Specimen |
| 5893 | neulanpistopaketti(kohde) |  |  | 180 | 79 | 100% | name | 100 |  |  | N[180] |  |  |  |  |  | Hepatitis B and C and HIV panel - Serum or Plasma |
| 5894 | neulanpistopaketti(kohde)pyydäerikseenp-alat |  |  | 437 | 175 | 100% | name | 100 |  |  | N[437] |  |  |  |  |  | Hepatitis B and C and HIV panel - Serum or Plasma |
| 5895 | nielunag(strepa+adeno) |  |  | 470 | 455 | 100% | name | 100 |  |  |  |  |  |  |  |  | Streptococcus pyogenes and Adenovirus Ag panel - Throat |
| 5896 | näyteenlaatu,lipehemoikte,advia |  |  | 142 | 111 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hemolysis and Icterus and Lipemia indices panel - Serum or Plasma |
| 5897 | opiaatit |  |  | 135 | 73 | 100% | name | 100 |  |  | N[20] | NEG 100% |  |  |  |  | Opiates [Presence] |
| 5898 | osastonottamaekg |  |  | 260 | 230 | 100% | name | 100 |  |  |  |  |  |  |  |  | 12 lead EKG panel |
| 5899 | p-uraatti,plasma(umol/l) | umol/l | umol/l | 226 | 119 | 100% | name+unit+values | 0 | [240, 277, 304, 328, 354, 383, 410, 443, 487] |  | A[50] |  |  |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 5900 | paastoplasmanph |  |  | 174 | 114 | 100% | name+values | 0 | [7.3, 7.33, 7.35, 7.37, 7.38, 7.39, 7.4, 7.42, 7.45] |  |  |  |  |  |  |  | pH of Serum or Plasma --fasting |
| 5901 | pef-seurantavastaanotolla |  |  | 182 | 133 | 100% | name | 60.99 |  |  |  |  |  |  |  |  | Peak expiratory flow |
| 5902 | plasmaninr(k) |  |  | 341 | 66 | 100% | name+values | 0.88 | [1.2, 1.5, 1.8, 2, 2.3, 2.5, 2.8, 3, 3.5] |  | N[138];L[132] |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 5903 | plasmanph | 1 | 1 | 146 | 122 | 88% | name+unit+values | 0 | [7.33, 7.35, 7.36, 7.37, 7.38, 7.39, 7.41, 7.42, 7.44] |  |  |  |  |  |  |  | pH of Serum or Plasma |
| 5904 | plasmanrauta | umol/l | umol/l | 421 | 245 | 100% | name+unit+values | 0 | [5.2, 7.6, 8.7, 10.4, 11.7, 13, 14.5, 17.3, 21.2] |  | N[29];A[93];L[46] |  |  |  |  |  | Iron [Moles/volume] in Serum or Plasma |
| 5905 | pot.syönyt(pvm,klo) |  |  | 183 | 59 | 100% | name | 79.23 |  |  |  |  |  |  |  |  | Last meal date and time |
| 5906 | pt-lisälausuntoilmanlaboratoriotyötä |  |  | 449 | 299 | 100% | name | 100 |  |  | A[211];AA[8] |  |  |  | Patient |  |  |
| 5907 | pt-magneettistimulaatiohoito |  |  | 156 | 61 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Transcranial magnetic stimulation |
| 5908 | pt-vaativainhalaatiohoito |  |  | 116 | 12 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Inhalation therapy |
| 5909 | reumafaktori,seerumista,paastotilassa␤ | iu/ml | iu/ml | 113 | 101 | 16% | name+unit+values | 0 | [13, 15, 18, 21, 28, 34, 51, 72, 186] |  | A[81] |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum --fasting |
| 5910 | reumafaktori,seerumista,paastotilassa␤ |  |  | 579 | 529 | 84% | name | 100 |  |  |  |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum --fasting |
| 5911 | s-fenob | umol/l | umol/l | 232 | 27 | 90% | name+unit | 0 |  |  | A[29] |  | S -Fenobarbitaali |  | Serum |  | Phenobarbital [Moles/volume] in Serum or Plasma |
| 5912 | s-hcgb-alayksikkö,vapaa | ug/l | ug/l | 349 | 324 | 100% | name+unit+values | 0 | [18.94, 26.38, 33.98, 41.09, 47.23, 56.19, 65.72, 83.01, 111.1] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 5913 | s-salis |  |  | 131 | 113 | 45% | name | 100 |  |  | A[40];L[26] |  | S -Salisylaatit |  | Serum |  | Salicylate in Serum or Plasma |
| 5914 | s-testo,vap,laskmassasp | pmol/l | pmol/l | 292 | 244 | 100% | name+unit+values | 0 | [11, 17, 35, 140, 177, 203, 234, 267, 329] | AM[220,800] | N[160];L[114] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 5915 | s-valpr-v | umol/l | umol/l | 887 | 510 | 78% | name+unit+values | 0 | [26, 30, 35, 40, 45, 50, 57, 68, 86] | AF[30,60] AM[30,60] | N[294];A[135];L[149];H[121] |  | S -Valproaatti, vapaa |  | Serum | Free or unconjugated | Valproate.free [Moles/volume] in Serum or Plasma |
| 5916 | s-valpr-v |  |  | 243 | 188 | 22% | name | 83.54 |  | AF[30,60] | A[70];L[141] | BELOW 77% | S -Valproaatti, vapaa |  | Serum | Free or unconjugated | Valproate.free [Moles/volume] in Serum or Plasma |
| 5917 | toinenlisälausuntoilmanlaboratoriotyötä |  |  | 139 | 107 | 100% | name | 100 |  |  | A[83] |  |  |  |  |  |  |
| 5918 | triglyseriditplasmasta,paastotila(ko) | mmol/l | mmol/l | 103 | 100 | 100% | name+unit+values | 0 | [0.66, 0.74, 0.84, 0.97, 1.03, 1.17, 1.31, 1.65, 1.95] |  | N[94];A[9] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 5919 | ts-dnafc |  |  | 468 | 255 | 93% | name | 100 |  |  |  |  | Ts-DNA, virtaussytometria |  | Tissue |  | DNA analysis in Tissue by Flow cytometry |
| 5920 | tth:ssavirtsanprotjagluk |  |  | 294 | 238 | 100% | name | 100 |  |  |  | NEG 5% |  |  |  |  | Protein and Glucose panel - Urine by Test strip |
| 5921 | ulosteenripulivirukset,nukle |  |  | 142 | 121 | 100% | name | 100 |  |  |  |  |  |  |  |  | Enteric viruses panel - Stool by NAA with probe detection |
| 5922 | ulosteenveri(kvant) |  |  | 198 | 93 | 87% | name | 100 |  |  | A[8] | ABOVE 4%, BELOW 59% |  |  |  |  | Hemoglobin.gastrointestinal [Mass/mass] in Stool |
| 5923 | uniapneatutkimus(yöpolygrafia) |  |  | 465 | 358 | 100% | name | 100 |  |  |  |  |  |  |  |  | Polysomnography panel |
| 5924 | ureaplasmaparvum |  |  | 167 | 142 | 100% | name | 100 |  |  | N[24];A[14] | POS 27%, NEG 73% |  |  |  |  | Ureaplasma parvum [Presence] in Specimen |
| 5925 | ureaplasmaurealyticum |  |  | 167 | 142 | 100% | name | 100 |  |  | N[33] | POS 11%, NEG 89% |  |  |  |  | Ureaplasma urealyticum [Presence] in Specimen |
| 5926 | verensopivuuskoe(vainlaboratorionkäyttöön) |  |  | 268 | 188 | 100% | name | 100 |  |  |  |  |  |  |  |  | Major crossmatch [Interpretation] |
| 5927 | äänesaudiometria |  |  | 266 | 255 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pure tone audiometry panel |

