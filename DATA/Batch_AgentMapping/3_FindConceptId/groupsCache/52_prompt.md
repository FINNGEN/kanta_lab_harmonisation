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
Here is group 52.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 6,720,790 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 3,902,940 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 1.000 | 394,980,000 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 324,020 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3035651 | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE |  | 1.000 | 1,570 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 67,010 |
| 43534077 | Urea [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 1,086,630 |
| 36032269 | Testosterone Free [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | pmol/L | 0.983 | 3,660 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 0.962 | 361,155,380 |
| 3028479 | European tick borne encephalitis virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 0 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.953 | 42,560 |
| 3018517 | Mitochondria Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 190,160 |
| 40762632 | Urea nitrogen [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.941 | 57,380 |
| 3039914 | Respiratory syncytial virus Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE |  | 0.941 | 0 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 15,420 |
| 46235781 | Urea [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.936 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.934 | 16,730,830 |
| 3017889 | European tick borne encephalitis virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 0 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.931 | 1,125,480 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.930 | 40,030 |
| 43534101 | Urea [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.928 | 0 |
| 3966536 | Testosterone Free [Mass/volume] in Serum or Plasma by Calculation | LOINC | TRUE | ng/L | 0.922 | 0 |
| 3004721 | European tick borne encephalitis virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 0 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.920 | 35,200 |
| 43534100 | Urea [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.920 | 0 |
| 3035868 | Respiratory syncytial virus Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.919 | 0 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.919 | 3,040,140 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.915 | 9,094,230 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3018301 | Testosterone Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.913 | 32,580 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.913 | 2,660 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3009810 | Urea [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.912 | 0 |
| 3015057 | Respiratory syncytial virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 0 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3001501 | Glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.910 | 15,729,290 |
| 3017588 | European tick borne encephalitis virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 0 |
| 42529563 | Testosterone [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.910 | 0 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 40758648 | Testosterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.908 | 1,963,280 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.907 | 880,220 |
| 3005739 | European tick borne encephalitis virus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.906 | 0 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 3008947 | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE |  | 0.905 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.905 | 534,400 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.904 | 919,580 |
| 3004077 | Glucose [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.904 | 14,238,870 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 4,788,950 |
| 3012898 | Urea [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.903 | 5,310 |
| 3008893 | Testosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.901 | 6,572,560 |
| 3017047 | European tick borne encephalitis virus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.900 | 0 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 483,130 |
| 649588 | European tick borne encephalitis virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.899 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.897 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 3016656 | Respiratory syncytial virus IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.895 | 0 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.894 | 98,080 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.894 | 6,797,280 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.894 | 14,910 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 1092223 | Testosterone [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ng/L | 0.893 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 1,900 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.892 | 3,170,000 |
| 3015490 | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation --2nd specimen | LOINC | TRUE |  | 0.892 | 0 |
| 3014594 | Urea [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.892 | 0 |
| 3037590 | Respiratory syncytial virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.892 | 0 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.891 | 78,560 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.889 | 350,670 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.888 | 394,272,380 |
| 40758230 | Respiratory syncytial virus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.886 | 2,590 |
| 3016643 | Respiratory syncytial virus IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.886 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.885 | 421,865,550 |
| 3020426 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.885 | 59,180 |
| 44786921 | Mycobacterium tuberculosis stimulated gamma interferon ESAT-6 Ag spot count [#] in Blood | LOINC | TRUE | 1 | 0.884 | 83,520 |
| 3005277 | Mitochondria Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.884 | 94,480 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 37020439 | Respiratory syncytial virus [Presence] in Upper respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.884 | 0 |
| 645187 | Iron [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3044037 | Mitochondria M9 Ab [Presence] in Serum | LOINC | TRUE |  | 0.883 | 0 |
| 3008586 | Respiratory syncytial virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.883 | 0 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 22,960 |
| 44786920 | Mycobacterium tuberculosis stimulated gamma interferon CFP10 Ag spot count [#] in Blood | LOINC | TRUE | 1 | 0.879 | 105,200 |
| 3044036 | Mitochondria M4 Ab [Presence] in Serum | LOINC | TRUE |  | 0.878 | 0 |
| 40760525 | Mitochondria Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.878 | 0 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.878 | 410,617,930 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.876 | 17,660 |
| 37019563 | Respiratory syncytial virus [Presence] in Lower respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.876 | 0 |
| 40760155 | Phadiatop inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 0 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.873 | 1,504,690 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.872 | 544,310 |
| 3000483 | Glucose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.871 | 61,133,820 |
| 3005444 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.871 | 459,470 |
| 46235168 | Fasting glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.869 | 232,970 |
| 645110 | European tick borne encephalitis virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.869 | 0 |
| 1469824 | Tick borne encephalitis virus Ab [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.868 | 0 |
| 3016156 | Mitochondria M2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.867 | 190,200 |
| 3004295 | Urea nitrogen [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.867 | 398,360,290 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.867 | 64,470 |
| 36304759 | Respiratory syncytial virus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.867 | 0 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.867 | 0 |
| 3044254 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.865 | 666,060 |
| 3018086 | Chloride [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.865 | 28,740 |
| 40766009 | Mitochondria Ab [Presence] in Body fluid by Immunofluorescence | LOINC | TRUE |  | 0.865 | 0 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.864 | 0 |
| 1092081 | Respiratory syncytial virus RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.864 | 0 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.863 | 8,190 |
| 3965145 | Mitochondria M2-3E Ab [Presence] in Serum | LOINC | TRUE |  | 0.862 | 0 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.862 | 487,640 |
| 3020896 | Bacterial susceptibility panel | LOINC | TRUE |  | 0.862 | 1,810 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.862 | 18,125,380 |
| 3005156 | Respiratory syncytial virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.862 | 59,790 |
| 646093 | Mitochondria Ab [Measurement] in Serum | LOINC | FALSE |  | 0.861 | 0 |
| 3046728 | Iron [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.861 | 2,930 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3020979 | Major crossmatch.re-crossmatch [Interpretation] | LOINC | TRUE |  | 0.860 | 0 |
| 3010424 | Ferritin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.859 | 132,980 |
| 645536 | Testosterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.858 | 0 |
| 42868419 | European tick borne encephalitis virus IgG Ab index [Units/volume] in Serum and CSF by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.857 | 0 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.856 | 0 |
| 3035161 | Testosterone [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.855 | 0 |
| 40762331 | Testosterone [Moles/volume] in Body fluid | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 3034770 | Mitochondria Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.852 | 85,270 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3028005 | Isocyanate IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.848 | 0 |
| 42868537 | Multiple inhalant allergen IgE Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.846 | 0 |
| 40761929 | Testosterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.846 | 0 |
| 3021862 | Iron [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.845 | 78,030 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.845 | 34,820 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 1,267,800 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.843 | 34,440 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.842 | 0 |
| 3006893 | Glucose [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.841 | 29,300 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.840 | 143,900 |
| 3001151 | Sole IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.840 | 2,350 |
| 42529564 | Testosterone [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.840 | 16,310 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 0.840 | 824,550 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.840 | 35,660 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.839 | 0 |
| 3017427 | Lupus anticoagulant neutralization dilute phospholipid [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.838 | 16,880 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 0 |
| 3011951 | Aspergillus fumigatus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 510,120 |
| 21493175 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.836 | 0 |
| 647347 | Glucose [Measurement] in Capillary blood | LOINC | FALSE |  | 0.835 | 0 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.834 | 6,710 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.833 | 0 |
| 37473899 | Testosterone molar concentration in serum by mass spectrometry | SNOMED | FALSE |  | 0.833 | 0 |
| 3036664 | Testosterone Free [Moles/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | pmol/L | 0.830 | 7,350 |
| 645112 | Stenotrophomonas maltophilia.multidrug resistant [Presence] in Specimen by Organism specific culture | LOINC | FALSE |  | 0.826 | 0 |
| 3036932 | Minor crossmatch [Interpretation] | LOINC | TRUE |  | 0.825 | 0 |
| 3016049 | Testosterone Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.825 | 3,283,860 |
| 3005687 | Testosterone.bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.821 | 0 |
| 42868713 | Testosterone [Moles/volume] in Serum or Plasma by Detection limit <= 3.47 pmol/L | LOINC | TRUE | pmol/L | 0.819 | 0 |
| 3050388 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.819 | 1,001,130 |
| 46235835 | Testosterone/Cortisol [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.818 | 0 |
| 36304997 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.818 | 66,300 |
| 40766210 | Pseudomonas aeruginosa.multidrug resistant isolate [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.818 | 0 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.816 | 0 |
| 3013770 | Testosterone [Mass/volume] adjusted for sex hormone binding globulin in Serum or Plasma | LOINC | TRUE | ng/L | 0.816 | 53,640 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 3043079 | Bacterial Ag panel - Urine | LOINC | TRUE |  | 0.815 | 0 |
| 3004248 | Sex hormone binding globulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.814 | 843,460 |
| 37170198 | Calculated free testosterone molar concentration in serum | SNOMED | TRUE |  | 0.814 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.813 | 0 |
| 3011099 | Sex hormone binding globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.807 | 151,630 |
| 3028973 | Iron [Mass/volume] in Serum or Plasma --7th specimen | LOINC | TRUE | ug/L | 0.807 | 0 |
| 3038697 | Lupus anticoagulant neutralization platelet [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.806 | 2,790 |
| 3033067 | Iron [Mass/volume] in Serum or Plasma --8th specimen | LOINC | TRUE | ug/L | 0.806 | 0 |
| 3046425 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon [Presence] in Blood | LOINC | TRUE |  | 0.806 | 929,350 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.806 | 11,134,140 |
| 3030122 | Iron [Mass/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 3027184 | Lupus anticoagulant [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.804 | 113,720 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.803 | 0 |
| 1092044 | Influenza virus A RNA [Presence] in Specimen | LOINC | TRUE |  | 0.802 | 0 |
| 3040373 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon in Blood | LOINC | TRUE |  | 0.799 | 34,800 |
| 3039189 | Lupus anticoagulant neutralization dilute phospholipid [Time] in Platelet poor plasma | LOINC | TRUE |  | 0.798 | 28,000 |
| 3038571 | Testosterone.free+weakly bound [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.794 | 0 |
| 36305335 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.794 | 935,450 |
| 44786924 | Mycobacterium tuberculosis stimulated gamma interferon and spot count panel - Blood | LOINC | TRUE |  | 0.793 | 34,900 |
| 42868714 | Testosterone Free [Moles/volume] in Serum or Plasma by Detection limit <= 3.47 pmol/L | LOINC | TRUE | pmol/L | 0.793 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 1617039 | Mycobacterium tuberculosis stimulated gamma interferon release by T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.791 | 0 |
| 1175203 | Rhinovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.791 | 0 |
| 648106 | Testosterone Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.790 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 871,840 |
| 40757371 | Influenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.789 | 0 |
| 37020003 | Rhinovirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.789 | 0 |
| 40766800 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.788 | 1,258,310 |
| 3030692 | Respiratory virus DNA+RNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.788 | 99,780 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.787 | 39,847,170 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.787 | 5,390,340 |
| 3000481 | Estrogen+Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.787 | 0 |
| 3003488 | Major crossmatch [Interpretation] by Immediate spin | LOINC | TRUE |  | 0.787 | 18,646,360 |
| 3017523 | Thyroxine (T4)/Thyroxine binding globulin [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.787 | 2,310 |
| 21491103 | Multiple drug resistant gram negative organism [Identifier] in Specimen by Culture | LOINC | TRUE |  | 0.785 | 15,120 |
| 36203323 | Respiratory syncytial virus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.782 | 263,600 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 3003160 | Major crossmatch [Interpretation] --post immediate spin | LOINC | TRUE |  | 0.778 | 0 |
| 3009299 | Lupus anticoagulant neutralization platelet [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.768 | 58,100 |
| 3049997 | Major crossmatch [Interpretation] --after transfusion reaction | LOINC | TRUE |  | 0.766 | 0 |
| 3015717 | Testosterone.weakly bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.766 | 0 |
| 4173097 | Estrogen-progesterone receptor assay measurement | SNOMED | TRUE |  | 0.766 | 0 |
| 3001997 | Major crossmatch [Interpretation] by Prewarmed | LOINC | TRUE |  | 0.763 | 0 |
| 3033295 | Lupus anticoagulant neutralization dilute phospholipid actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.759 | 0 |
| 3038950 | Acinetobacter sp multidrug resistant identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.758 | 0 |
| 36203273 | Bacterial identification and susceptibility panel - Isolate | LOINC | TRUE |  | 0.758 | 0 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.758 | 2,795,540 |
| 1761772 | Urinary tract pathogens panel - Urine by Culture | LOINC | TRUE |  | 0.756 | 0 |
| 3051807 | B cell crossmatch [Interpretation] | LOINC | TRUE |  | 0.753 | 49,260 |
| 3003289 | Progesterone receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.750 | 4,870 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.749 | 0 |
| 1092060 | Bacterial resistance panel | LOINC | TRUE |  | 0.748 | 0 |
| 3038350 | Major crossmatch [Interpretation] by Electronic | LOINC | TRUE |  | 0.747 | 13,187,150 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.747 | 59,584,140 |
| 3004390 | Estrogen receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.738 | 4,480 |
| 3031939 | Bacterial susceptibility panel by Gradient strip | LOINC | TRUE |  | 0.733 | 0 |
| 3027627 | Lupus anticoagulant neutralization high phospholipid [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.732 | 2,440 |
| 3030687 | Bacterial susceptibility panel by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.732 | 22,150 |
| 4064983 | Allergy skin test positive | SNOMED | TRUE |  | 0.732 | 0 |
| 44810401 | Lupus anticoagulant positive | SNOMED | TRUE |  | 0.729 | 0 |
| 3041343 | Estrogen receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.729 | 11,420 |
| 1259791 | Lupus anticoagulant aPTT screening panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.725 | 0 |
| 3019902 | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.722 | 5,977,360 |
| 40760300 | Lupus anticoagulant neutralization dilute phospholipid/Lupus anticoagulant neutralization.high phospholipid [Ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.721 | 28,260 |
| 3965612 | Streptococcus agalactiae [Susceptibility] in Urine by Culture | LOINC | TRUE |  | 0.711 | 0 |
| 3023601 | Vancomycin resistant enterococcus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.711 | 68,020 |
| 36203648 | Erysipelothrix rhusiopathiae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.705 | 0 |
| 1989494 | Urinary tract pathogens panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.704 | 0 |
| 3029385 | Bacterial susceptibility panel by Disk diffusion (KB) | LOINC | TRUE |  | 0.703 | 0 |
| 42529404 | Yersinia enterocolitica [Presence] in Specimen by Culture | LOINC | TRUE |  | 0.703 | 0 |
| 37020771 | Gram negative bacteria DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.699 | 0 |
| 3041608 | Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.699 | 11,390 |
| 21493055 | Regional Allergen Mix 1 (Mugwort+Silver birch+Pellitory+Timothy+English plantain) IgE Ab RAST class [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.698 | 0 |
| 1091341 | Vancomycin resistant enterococcus [Presence] in Specimen | LOINC | TRUE |  | 0.697 | 0 |
| 3966193 | Privet IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.694 | 1,320 |
| 3016794 | Cells.estrogen receptor/cells in Tissue by Immune stain | LOINC | TRUE | % | 0.693 | 7,310 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.692 | 0 |
| 3022156 | Cells.progesterone receptor/cells in Tissue by Immune stain | LOINC | TRUE | % | 0.692 | 7,340 |
| 37174421 | Status of progesterone receptor stain in control cells by immunohistochemistry | SNOMED | TRUE |  | 0.691 | 0 |
| 3008363 | Regional Allergen Mix 1 (Mugwort+Silver birch+Pellitory+Timothy+English plantain) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.691 | 0 |
| 4091130 | Test for allergens | SNOMED | TRUE |  | 0.690 | 34,900 |
| 3966278 | Miscellaneous allergen IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.690 | 34,950 |
| 3965214 | White Alder IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.688 | 0 |
| 3006336 | Allergens tested for in Serum | LOINC | TRUE |  | 0.685 | 10,400 |
| 3966284 | Latex IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.685 | 4,050 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2390 | -respvt |  |  | 3458 | 2723 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory virus [Presence] in Respiratory specimen |
| 2391 | -rsvvt |  |  | 3458 | 2723 | 100% | name | 100 |  |  | A[92] | POS 3%, NEG 96% |  |  |  |  | Respiratory syncytial virus [Presence] in Respiratory specimen |
| 2392 | b-mito |  |  | 1191 | 978 | 100% | name | 100 |  |  | N[12] |  |  |  | Blood |  | Mitochondria Ab [Presence] in Blood |
| 2393 | b-mito. |  |  | 4095 | 3713 | 100% | name | 100 |  |  | N[2343] |  |  |  | Blood |  | Mitochondria Ab [Presence] in Blood |
| 2394 | b-ristaus |  |  | 4487 | 2025 | 100% | name | 100 |  |  | N[2801] | POS 3%, NEG 94% |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 2395 | e-rdv | % | % | 3960 | 1415 | 99% | name+unit+values | 0 | [12.7, 13, 13, 13.8, 14, 14, 15, 15, 17] | AF[0,15] AM[0,14] | N[960];A[1012];H[30] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Blood |
| 2396 | fp-fe | umol/l | umol/l | 170684 | 63198 | 99% | name+unit+values | 0.03 | [5, 7, 8.7, 10.3, 11.9, 13.6, 15.5, 18, 22] | AF[9,34] AM[9,34] MF[9,34] MM[9,34] | N[49631];A[32146];L[22762];H[1108] |  | fP-Rauta |  | Fasting plasma |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 2397 | fp-fe |  |  | 1548 | 1267 | 1% | name | 100 |  | AF[9,34] AM[9,34] | N[38];A[19];L[13] | BELOW 2% | fP-Rauta |  | Fasting plasma |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 2398 | fp-rauta | umol/l | umol/l | 6749 | 3757 | 93% | name+unit+values | 0.03 | [5, 7.1, 9, 10.6, 12.3, 14.2, 16, 18.6, 22.5] | AF[9,34] AM[9,34] | N[404];A[2057];L[84] |  |  |  | Fasting plasma |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 2399 | fp-rauta |  |  | 543 | 470 | 7% | name+values | 11.05 | [5, 7, 8, 10, 12, 14, 16, 18, 22] | AF[9,34] AM[9,34] | N[328];A[155] |  |  |  | Fasting plasma |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 2400 | fs-fe | umol/l | umol/l | 44959 | 21495 | 97% | name+unit+values | 0 | [5, 7.5, 9, 11, 13, 15, 17, 20, 24] | AF[9,34] AM[9,34] MF[9,34] MM[9,34] | N[4910];A[11156];L[1320];H[209] |  | fS-Rauta |  | Fasting serum |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 2401 | fs-fe |  |  | 1241 | 816 | 3% | name+values | 52.86 | [5, 7, 9, 10, 12, 13.4, 15, 18, 23] | AF[9,34] AM[9,34] | N[293];A[344];AA[22];L[32] | BELOW <1% | fS-Rauta |  | Fasting serum |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 2402 | i-statcl |  |  | 574 | 347 | 93% | name+values | 0 | [96, 99, 100, 101, 102, 103, 104, 105, 107] |  |  |  |  |  |  |  | Chloride [Moles/volume] in Blood |
| 2403 | i-statcrea | umol/l | umol/l | 1603 | 781 | 100% | name+unit+values | 0 | [55, 64, 71, 78, 87, 96, 109, 126, 162] |  | N[208] |  |  |  |  |  | Creatinine [Moles/volume] in Blood |
| 2404 | i-statglu |  |  | 575 | 347 | 93% | name+values | 0.35 | [5.3, 5.6, 5.9, 6.3, 6.6, 6.9, 7.5, 8.4, 10] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 2405 | i-stathct |  |  | 1243 | 619 | 89% | name+values | 0.16 | [0.34, 0.37, 0.4, 0.41, 0.43, 0.45, 0.47, 0.52, 40] |  |  |  |  |  |  |  | Hematocrit [Volume Fraction] of Blood |
| 2406 | i-statk | mmol/l | mmol/l | 1405 | 668 | 100% | name+unit+values | 0 | [3.3, 3.6, 3.7, 3.8, 3.9, 4, 4.2, 4.3, 4.5] |  |  |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 2407 | i-statna | mmol/l | mmol/l | 1409 | 667 | 100% | name+unit+values | 0 | [133, 135, 137, 138, 139, 140, 141, 142, 143] |  |  |  |  |  |  |  | Sodium [Moles/volume] in Blood |
| 2408 | i-staturea |  |  | 525 | 329 | 93% | name+values | 0.38 | [3.7, 4.5, 5.2, 6.1, 6.9, 7.8, 8.8, 10.5, 13.5] |  |  |  |  |  |  |  | Urea [Moles/volume] in Blood |
| 2409 | ihopisto | mmol/l | mmol/l | 4295 | 2058 | 49% | name+unit+values | 0 | [5.7, 6.2, 6.7, 7, 7.4, 7.8, 8.3, 9.1, 10.4] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood |
| 2410 | ihopisto |  |  | 4472 | 3002 | 51% | name+values | 94.92 | [5.4, 6, 6.4, 6.8, 7.1, 7.8, 8.5, 9.5, 11.5] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood |
| 2411 | ly-tbspota | spot/e6lymfos | spot/e6lymfos | 701 | 660 | 58% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 3, 10] |  | N[260];A[17];H[18] |  |  |  | Lymphocyte |  | Mycobacterium tuberculosis ESAT-6 stimulated gamma interferon releasing cells [#] in Blood by ELISPOT |
| 2412 | ly-tbspotb | spot/e6lymfos | spot/e6lymfos | 701 | 660 | 60% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 2, 3, 16] |  | N[252];A[28];H[26] |  |  |  | Lymphocyte |  | Mycobacterium tuberculosis CFP-10 stimulated gamma interferon releasing cells [#] in Blood by ELISPOT |
| 2413 | ly-tbspppd |  |  | 607 | 558 | 52% | name+values | 57 | [0, 9, 19, 32, 59, 96, 132, 198, 330] |  | N[145];H[83] |  |  |  | Lymphocyte |  | Mycobacterium tuberculosis PPD stimulated gamma interferon releasing cells [#] in Blood by ELISPOT |
| 2414 | p-fe | umol/l | umol/l | 2840 | 1754 | 79% | name+unit+values | 0 | [5.5, 7.7, 9.5, 11.2, 13.2, 14.9, 16.9, 19.4, 23.3] | AF[9,34] AM[9,34] MF[9,34] | A[211];L[584];H[45] |  |  | Rauta | Plasma |  | Iron [Moles/volume] in Serum or Plasma |
| 2415 | p-fe |  |  | 760 | 564 | 21% | name+values | 35.66 | [5.1, 6.8, 8.6, 10, 12.2, 14, 16.4, 19.5, 23.5] |  | L[162];H[13] |  |  | Rauta | Plasma |  | Iron [Moles/volume] in Serum or Plasma |
| 2416 | p-rvvt-l |  |  | 1905 | 1521 | 100% | name | 100 |  |  | N[34] | POS 6%, NEG 76% |  |  | Plasma |  | Lupus anticoagulant [Presence] in Platelet poor plasma by Dilute Russell viper venom time |
| 2417 | phadiatop |  |  | 1814 | 1701 | 83% | name+values | 80.71 | [0.5, 0.82, 1.2, 2, 3.6, 6.2, 10, 18, 35] | AF[,0.35] AM[,0.35] MF[,0.35] | N[7];A[360] | ABOVE <1%, BELOW 79% |  |  |  |  | Inhalant allergens IgE Ab [Units/volume] in Serum |
| 2418 | rasvat |  |  | 811 | 461 | 100% | name | 100 |  |  |  |  |  |  |  |  | Lipid panel - Serum or Plasma |
| 2419 | rauta | umol/l | umol/l | 4737 | 2896 | 97% | name+unit+values | 0 | [5.2, 7.4, 9.2, 10.9, 12.5, 14.2, 16.1, 18.6, 22.9] | AF[9,34] AM[9,34] MM[5,25] | N[3068];A[127];L[1227];H[91] |  |  |  |  |  | Iron [Moles/volume] in Serum or Plasma |
| 2420 | resgnsvi |  |  | 2111 | 966 | 100% | name | 100 |  |  |  | NEG 11% |  |  |  |  | Gram negative rods.multidrug resistant [Presence] in Specimen by Culture |
| 2421 | rsv |  |  | 1507 | 946 | 100% | name | 100 |  |  |  | POS 2%, NEG 98% |  |  |  |  | Respiratory syncytial virus [Presence] in Respiratory specimen |
| 2422 | s-hstesto | nmol/l | nmol/l | 613 | 418 | 96% | name+unit+values | 0 | [0.4, 1.5, 6.1, 8.2, 10.6, 12.2, 14.6, 16.8, 22.7] |  | A[96];L[115];H[13] |  |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 2423 | s-pisto1 |  |  | 533 | 426 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Allergen [Presence] in Skin by Prick test |
| 2424 | s-pisto2 |  |  | 912 | 358 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Allergen [Presence] in Skin by Prick test |
| 2425 | s-rsvcf | titre | titre | 605 | 521 | 58% | name+unit+values | 0 | [8, 8, 8, 8, 8, 16, 16, 32, 32] |  | N[11];H[6] |  |  |  | Serum |  | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation |
| 2426 | s-tbetot |  |  | 604 | 547 | 87% | name | 100 |  |  | N[53] | POS 3%, NEG 19%, BELOW 71% |  |  | Serum |  | Tick-borne encephalitis virus Ab [Units/volume] in Serum |
| 2427 | s-testo-vl | pmol/l | pmol/l | 1580 | 911 | 81% | name+unit+values | 0 | [89, 124, 145, 163, 183, 203, 230, 266, 334] | AM[190,560] | N[12];A[815] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 2428 | s-testoms | nmol/l | nmol/l | 869 | 572 | 90% | name+unit+values | 0 | [0.4, 0.6, 0.9, 1.2, 1.8, 3.5, 7.3, 11.3, 15.5] | AF[0.4,2] | N[409];A[84];L[118];H[101] |  |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma by Tandem mass spectrometry |
| 2429 | testo/shbg |  |  | 667 | 523 | 100% | name+values | 0 | [9.3, 15.3, 23.3, 36.8, 69, 220.6, 343.8, 438, 592.6] | AM[410,1400] | A[244] |  |  |  |  |  | Testosterone/Sex hormone binding globulin [Molar ratio] in Serum or Plasma |
| 2430 | ts-resepto |  |  | 1079 | 933 | 100% | name | 100 |  |  | A[74] |  |  |  | Tissue |  | Estrogen and Progesterone receptor panel - Tissue |
| 2431 | u-resist. |  |  | 931 | 326 | 100% | name | 100 |  |  | N[931] |  |  |  | Urine |  | Bacterial susceptibility panel - Urine |

