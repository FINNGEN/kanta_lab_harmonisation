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
Here is group 1073.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3007080 | Epstein Barr virus nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 78,420 |
| 3016284 | Epstein Barr virus nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 3,180 |
| 3012208 | Herpes simplex virus 1 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 57,920 |
| 3025146 | Herpes simplex virus 2 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 68,810 |
| 3003400 | Herpes simplex virus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3013137 | Measles virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 17,310 |
| 3013927 | Measles virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 33,290 |
| 3009550 | Parvovirus B19 IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3008321 | Parvovirus B19 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 5,800 |
| 3006120 | Parvovirus B19 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 9,390 |
| 3010959 | Adenovirus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 1,260 |
| 3027721 | Dengue virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3007635 | Dengue virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3015147 | Influenza virus A IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 1,120 |
| 3016413 | Influenza virus B IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 1,320 |
| 3011268 | Mumps virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,240 |
| 3035523 | Parainfluenza virus 1 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3013027 | Respiratory syncytial virus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3028491 | Respiratory syncytial virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3009308 | Rubella virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 6,520 |
| 3016999 | Rubella virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 127,220 |
| 40769153 | Epstein Barr virus nuclear 1 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.984 | 2,210 |
| 3037155 | Herpes simplex virus 1 IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.983 | 0 |
| 3015635 | Cytomegalovirus IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.980 | 367,900 |
| 3017951 | Herpes simplex virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.978 | 3,610 |
| 3021791 | Herpes simplex virus 2 IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.977 | 0 |
| 3010130 | Cytomegalovirus IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.975 | 43,880 |
| 3012284 | Measles virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.974 | 8,000 |
| 3014994 | Measles virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.973 | 4,840 |
| 3006033 | Epstein Barr virus nuclear IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.972 | 1,250 |
| 3015828 | Influenza virus B Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3008360 | Epstein Barr virus capsid IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 112,770 |
| 3002224 | Coxsackievirus B IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 0 |
| 3006305 | Herpes simplex virus 1 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 7,180 |
| 3028498 | Mumps virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.970 | 150,710 |
| 3023555 | Coxsackievirus B5 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 0 |
| 3024195 | Respiratory syncytial virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.970 | 0 |
| 3032654 | Enterovirus IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 0 |
| 3025927 | Herpes simplex virus IgG Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 0 |
| 3005293 | Parainfluenza virus 1 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 0 |
| 3012732 | Epstein Barr virus nuclear IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.968 | 0 |
| 3003538 | Epstein Barr virus nuclear IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.968 | 250,540 |
| 3013332 | Cytomegalovirus IgM Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.968 | 30,930 |
| 3001038 | Herpes simplex virus 1 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.967 | 725,630 |
| 3008105 | Epstein Barr virus capsid IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.967 | 867,410 |
| 3017527 | Rubella virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.967 | 40,910 |
| 3036557 | Herpes simplex virus 2 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.967 | 896,180 |
| 3026047 | Herpes simplex virus 2 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.967 | 5,040 |
| 3024338 | Parvovirus B19 IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 1,200 |
| 3015681 | Epstein Barr virus capsid IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.965 | 116,540 |
| 3048901 | Influenza virus B IgG Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.965 | 0 |
| 3027272 | Dengue virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 1,700 |
| 3005517 | Herpes simplex virus 1+2 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 3,340 |
| 3025154 | Coxsackievirus B5 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 0 |
| 3051600 | Influenza virus B IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.963 | 0 |
| 3016636 | Influenza virus B IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.962 | 1,280 |
| 3006573 | Measles virus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 364,790 |
| 3041248 | Adenovirus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 0 |
| 3003237 | Herpes simplex virus 1+2 IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.962 | 0 |
| 3007375 | Measles virus IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 0 |
| 3052509 | Influenza virus A IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.961 | 0 |
| 3022351 | Herpes simplex virus 2 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.961 | 10,790 |
| 3010672 | Adenovirus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.961 | 0 |
| 3022222 | Epstein Barr virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.961 | 8,020 |
| 3002760 | Herpes simplex virus Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.961 | 0 |
| 3013750 | Rubella virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.960 | 283,380 |
| 3031952 | Herpes simplex virus 2 glycoprotein G IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.960 | 38,960 |
| 3020457 | Parvovirus B19 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 107,600 |
| 3001651 | Herpes virus 6 IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 0 |
| 3016461 | Rubella virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 77,870 |
| 3009871 | Measles virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.959 | 0 |
| 3020487 | Herpes simplex virus 1 IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.959 | 0 |
| 3025975 | Herpes simplex virus 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.959 | 21,500 |
| 3022717 | Dengue virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.958 | 0 |
| 3008560 | Mumps virus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.958 | 2,650 |
| 3003122 | Herpes virus 6 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 2,010 |
| 3020711 | Herpes simplex virus 2 IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 0 |
| 3034368 | Herpes virus 6 IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.957 | 0 |
| 3017889 | European tick borne encephalitis virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 0 |
| 40761880 | Herpes simplex virus 1 IgG Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.956 | 0 |
| 3028799 | Herpes simplex virus 1 glycoprotein G IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.956 | 39,260 |
| 3012988 | Dengue virus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 2,340 |
| 3027410 | Respiratory syncytial virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 58,520 |
| 3010937 | Rubella virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.955 | 169,320 |
| 3048553 | Influenza virus A IgG Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.954 | 0 |
| 3035903 | Mumps virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.954 | 67,470 |
| 3015064 | Parvovirus B19 IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.953 | 0 |
| 3018940 | Influenza virus B Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 0 |
| 3051415 | Herpes simplex virus 1 glycoprotein G IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.952 | 0 |
| 3002236 | Herpes simplex virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 64,800 |
| 3002484 | Dengue virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 0 |
| 3006410 | Parvovirus B19 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.951 | 2,410 |
| 3008907 | Influenza virus A IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.951 | 1,300 |
| 3006627 | Epstein Barr virus early IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 178,240 |
| 3011564 | Rubella virus IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 1,635,300 |
| 3014742 | Influenza virus A Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 0 |
| 3019941 | Measles virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 124,160 |
| 3001120 | Coxsackievirus B IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3048929 | Epstein Barr virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.948 | 72,210 |
| 3040368 | Epstein Barr virus nuclear IgG Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 3022943 | Coxsackievirus B2 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 3038217 | Adenovirus Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 3043961 | Parvovirus B19 IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.946 | 4,510 |
| 3000631 | Herpes virus 6 IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 3016518 | Coxsackievirus B1 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 3003526 | Cytomegalovirus IgM Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.945 | 167,190 |
| 3035217 | Parainfluenza virus 2 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.944 | 0 |
| 3007221 | Parvovirus B19 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.943 | 0 |
| 3026515 | Parvovirus B19 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.943 | 9,490 |
| 3053332 | Influenza virus B IgA Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.943 | 0 |
| 3016294 | Coxsackievirus A IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3037929 | Herpes simplex virus 1+2 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 1,190 |
| 3025861 | Parainfluenza virus 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3009677 | Dengue virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 2,130 |
| 3001820 | Epstein Barr virus nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.941 | 645,790 |
| 3002679 | Coxsackievirus B4 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 0 |
| 3021573 | Parainfluenza virus 3 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 0 |
| 3009273 | Parvovirus B19 IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.940 | 0 |
| 3039965 | Coxsackievirus B IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 3003389 | Herpes simplex virus 2 IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 6,050 |
| 3026215 | Coxsackievirus B Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 0 |
| 3021849 | Epstein Barr virus nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.939 | 31,380 |
| 3007844 | Epstein Barr virus capsid IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.939 | 324,400 |
| 3038866 | Parvovirus B19 IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.939 | 0 |
| 3000532 | Coxsackievirus B3 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 3003111 | Measles virus IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.938 | 9,940 |
| 3043257 | Herpes virus 6 IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.938 | 0 |
| 3004721 | European tick borne encephalitis virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 43055230 | Influenza virus B IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.937 | 0 |
| 3009594 | Cytomegalovirus Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 0 |
| 3020215 | Chikungunya virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.937 | 1,850 |
| 3002861 | Epstein Barr virus early IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.937 | 47,160 |
| 3011781 | Mumps virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.937 | 373,010 |
| 3019081 | Respiratory syncytial virus IgG Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.935 | 0 |
| 3049879 | Influenza virus B IgM Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.935 | 0 |
| 3016065 | Varicella zoster virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.935 | 6,460 |
| 3005356 | Cytomegalovirus IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 231,800 |
| 3037456 | Varicella zoster virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.935 | 8,190 |
| 3035748 | Herpes simplex virus 2 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.934 | 25,370 |
| 3006522 | Measles virus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 2,140 |
| 3024981 | Mumps virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.933 | 4,800 |
| 3006585 | Epstein Barr virus capsid IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.933 | 823,320 |
| 646703 | Parainfluenza virus 1 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.932 | 0 |
| 3002026 | Herpes virus 6 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 0 |
| 3004655 | Varicella zoster virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.932 | 131,930 |
| 3011172 | Rubella virus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 15,310 |
| 3027937 | Measles virus IgG Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 0 |
| 3027352 | Epstein Barr virus nuclear IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.931 | 0 |
| 40759718 | Epstein Barr virus early IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.931 | 1,130 |
| 645398 | Epstein Barr virus nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.931 | 0 |
| 3013339 | Measles virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.930 | 278,700 |
| 3028395 | Coxsackievirus A Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 3022706 | Epstein Barr virus capsid IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 3052846 | Influenza virus B IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.930 | 0 |
| 3012141 | Coxsackievirus B2 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 3018143 | Epstein Barr virus capsid IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.929 | 332,130 |
| 3010655 | Herpes virus 6 IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.929 | 0 |
| 3014148 | Varicella zoster virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.929 | 82,680 |
| 3009662 | Adenovirus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.929 | 4,120 |
| 3027774 | Influenza virus A Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 48,980 |
| 3040191 | Adenovirus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 0 |
| 3025919 | Coxsackievirus B1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3005028 | Coxsackievirus B6 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3042091 | Rubella virus Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 35,030 |
| 3005739 | European tick borne encephalitis virus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3051272 | Parvovirus B19 IgG Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.926 | 0 |
| 3024099 | Coxsackievirus A2 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 0 |
| 3019209 | Epstein Barr virus capsid IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.924 | 29,500 |
| 43055231 | Influenza virus A IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.924 | 0 |
| 3035716 | Adenovirus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.924 | 0 |
| 649110 | Measles virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.923 | 0 |
| 3010414 | Dengue virus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 2,730 |
| 3020929 | Rubella virus IgG Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.922 | 1,160 |
| 3005443 | Influenza virus B IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.922 | 0 |
| 3027537 | Coxsackievirus B IgG Ab [Units/volume] in Serum by Neutralization test | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 0 |
| 3016816 | Cytomegalovirus IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.922 | 495,280 |
| 3050350 | Influenza virus A IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.921 | 0 |
| 3007647 | Enterovirus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 649275 | Dengue virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.921 | 0 |
| 3040263 | Coxsackievirus B IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 3034339 | Parainfluenza virus 2 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.921 | 0 |
| 3022580 | Parainfluenza virus 3 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 647544 | Respiratory syncytial virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.921 | 0 |
| 647335 | Influenza virus B IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.920 | 0 |
| 3014661 | Parvovirus B19 IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.920 | 0 |
| 3018589 | Mumps virus Ag [Presence] in Serum | LOINC | TRUE |  | 0.920 | 0 |
| 3010448 | Parainfluenza virus 2 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.920 | 0 |
| 3028572 | Rubella virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.919 | 47,950 |
| 3007621 | Rubella virus IgM Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.919 | 0 |
| 3004512 | Rubella virus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.919 | 26,240 |
| 3001145 | Cytomegalovirus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.919 | 65,240 |
| 3032981 | Cytomegalovirus IgM Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.919 | 28,920 |
| 3020438 | Influenza virus B Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.919 | 0 |
| 3040400 | Epstein Barr virus capsid IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.919 | 2,200 |
| 40762488 | Echovirus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.918 | 0 |
| 649057 | Parvovirus B19 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.918 | 0 |
| 3027119 | Mumps virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.918 | 66,020 |
| 3033584 | Dengue virus IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.918 | 0 |
| 3034468 | Parainfluenza virus 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.917 | 0 |
| 649597 | Coxsackievirus B5 Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.917 | 0 |
| 3029206 | Dengue virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.917 | 0 |
| 3049833 | Influenza virus A IgA Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.917 | 0 |
| 3022758 | Parvovirus B19 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.917 | 4,520 |
| 3023613 | Influenza virus A IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.916 | 0 |
| 3038128 | Respiratory syncytial virus IgM Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.916 | 0 |
| 3046808 | Parainfluenza virus 1 Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.916 | 0 |
| 3053307 | Epstein Barr virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.916 | 13,700 |
| 3050404 | Influenza virus A IgM Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.916 | 0 |
| 3000723 | Epstein Barr virus nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.915 | 19,340 |
| 3018867 | Mumps virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.915 | 118,830 |
| 3025799 | Dengue virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.915 | 0 |
| 3037590 | Respiratory syncytial virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.915 | 0 |
| 3041379 | Herpes virus 6 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 0 |
| 3008850 | Measles virus Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.914 | 46,580 |
| 3037509 | Coxsackievirus B5 Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.914 | 0 |
| 3028479 | European tick borne encephalitis virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.914 | 0 |
| 3003185 | Cytomegalovirus IgG Ab [Units/volume] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.914 | 70,840 |
| 37172343 | Varicella zoster virus IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.914 | 0 |
| 3012220 | Varicella zoster virus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.914 | 20,630 |
| 3022711 | Measles virus IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.913 | 6,020 |
| 3017186 | Dengue virus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.913 | 0 |
| 3038436 | Cytomegalovirus IgM Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.913 | 30,100 |
| 3046150 | Varicella zoster virus IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.913 | 0 |
| 646708 | Epstein Barr virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 3036761 | Dengue virus Ag [Presence] in Serum | LOINC | TRUE |  | 0.913 | 0 |
| 3017047 | European tick borne encephalitis virus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.912 | 0 |
| 3031880 | Chikungunya virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 0 |
| 3030958 | Respiratory syncytial virus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.912 | 0 |
| 3016472 | Cytomegalovirus Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.912 | 19,510 |
| 648388 | Mumps virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.912 | 0 |
| 646225 | Influenza virus A IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.912 | 0 |
| 1091524 | Rubella virus IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.912 | 0 |
| 3020147 | Parvovirus B19 IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.912 | 102,120 |
| 3032863 | Rubella virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 72,010 |
| 3001581 | Dengue virus Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.912 | 0 |
| 3040735 | Parvovirus B19 IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.911 | 0 |
| 645889 | Dengue virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.911 | 0 |
| 3036668 | Dengue virus 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.911 | 0 |
| 645954 | Rubella virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.911 | 0 |
| 3001365 | Mumps virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 0 |
| 3011115 | Influenza virus A+B Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.910 | 1,100 |
| 3042986 | Parainfluenza virus 2 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.910 | 0 |
| 3042715 | Varicella zoster virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 32,350 |
| 645226 | Adenovirus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.909 | 0 |
| 3020679 | Measles virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.909 | 4,980 |
| 3010630 | Parvovirus B19 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 0 |
| 648257 | Chikungunya virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 36303650 | Rubella virus Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.907 | 0 |
| 3029795 | Epstein Barr virus capsid Ab [Presence] in Serum | LOINC | TRUE |  | 0.907 | 0 |
| 645926 | Mumps virus IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 3003220 | Varicella zoster virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.907 | 12,650 |
| 3037200 | Dengue virus 2 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 0 |
| 3050429 | Respiratory syncytial virus IgG and IgM panel [Units/volume] - Serum | LOINC | TRUE |  | 0.907 | 0 |
| 647613 | Varicella zoster virus IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 3007533 | Epstein Barr virus nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.906 | 1,040 |
| 3046451 | Rubella virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.905 | 1,060 |
| 3032029 | Measles virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.905 | 320,810 |
| 3014278 | Varicella zoster virus IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.904 | 5,640 |
| 3028027 | Mumps virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.904 | 0 |
| 647044 | Herpes virus 6 IgM Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.903 | 0 |
| 645220 | Herpes virus 6 IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.903 | 0 |
| 3025587 | Parvovirus B19 IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.903 | 0 |
| 646049 | Varicella zoster virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.902 | 0 |
| 3043953 | Rubella virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.902 | 121,050 |
| 3045494 | Influenza virus B Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 18,940 |
| 3002715 | Mumps virus IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.900 | 0 |
| 645719 | Mumps virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.900 | 0 |
| 37209012 | Varicella zoster virus antibody presence in serum | SNOMED | TRUE |  | 0.899 | 0 |
| 3039653 | Herpes virus 6 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.899 | 0 |
| 37173745 | Mumps virus IgG antibody in serum qualitative result | SNOMED | TRUE |  | 0.899 | 0 |
| 1469824 | Tick borne encephalitis virus Ab [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.898 | 0 |
| 1617240 | Herpes virus 6 IgG Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.897 | 0 |
| 3005245 | Varicella zoster virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.896 | 6,500 |
| 36304490 | Epstein Barr virus Ab panel - Serum | LOINC | TRUE |  | 0.896 | 0 |
| 3045194 | Adenovirus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.895 | 0 |
| 3019014 | Varicella zoster virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.895 | 69,560 |
| 645845 | Rubella virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 645754 | Herpes virus 6 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3020319 | Cytomegalovirus Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.894 | 0 |
| 3042683 | Measles virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.893 | 24,270 |
| 3022386 | Varicella zoster virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.893 | 528,850 |
| 3018343 | Dengue virus 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.893 | 0 |
| 3023403 | Dengue virus Ab [Presence] in Specimen | LOINC | TRUE |  | 0.893 | 0 |
| 645249 | Epstein Barr virus nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.893 | 0 |
| 3031058 | Herpes virus 6 IgM Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.892 | 0 |
| 3009771 | Influenza virus A Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.892 | 0 |
| 3017588 | European tick borne encephalitis virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.892 | 0 |
| 4196426 | Varicella-zoster virus antibody IgM measurement | SNOMED | TRUE |  | 0.892 | 7,350 |
| 645110 | European tick borne encephalitis virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.891 | 0 |
| 645395 | Cytomegalovirus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.891 | 0 |
| 3018886 | Dengue virus 3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.891 | 0 |
| 3031659 | Enterovirus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.891 | 0 |
| 3007850 | Varicella zoster virus Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.890 | 0 |
| 3007982 | Cytomegalovirus IgM Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.890 | 1,990 |
| 3017494 | Dengue virus 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.890 | 0 |
| 3019331 | Cytomegalovirus Ab [Units/volume] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.890 | 0 |
| 3024197 | Rubella virus Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.890 | 7,800 |
| 37208983 | Epstein-Barr virus antibody presence in serum | SNOMED | TRUE |  | 0.890 | 0 |
| 646705 | Influenza virus A Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.890 | 0 |
| 3028805 | Herpes virus 6 IgG Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.889 | 0 |
| 3015057 | Respiratory syncytial virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.889 | 0 |
| 3050440 | Epstein Barr virus Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.889 | 0 |
| 3022158 | Cytomegalovirus Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.888 | 16,750 |
| 37172273 | Parvovirus B19 IgG antibody in serum qualitative result | SNOMED | TRUE |  | 0.888 | 0 |
| 648966 | Measles virus IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.887 | 0 |
| 3046276 | Cytomegalovirus IgM Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 0 |
| 3017612 | Epstein Barr virus nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.886 | 33,440 |
| 3010871 | Adenovirus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.886 | 0 |
| 40483774 | Epstein-Barr virus antibody detected in serum | SNOMED | TRUE |  | 0.886 | 0 |
| 646385 | Respiratory syncytial virus IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.885 | 0 |
| 3008586 | Respiratory syncytial virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.885 | 0 |
| 42868419 | European tick borne encephalitis virus IgG Ab index [Units/volume] in Serum and CSF by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.885 | 0 |
| 647536 | Adenovirus Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.885 | 0 |
| 3040912 | Adenovirus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.884 | 0 |
| 42868499 | Enterovirus IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.884 | 0 |
| 3043512 | Parainfluenza virus 1 Ab [Titer] in Cerebral spinal fluid by Complement fixation | LOINC | TRUE | 1 | 0.884 | 0 |
| 37208998 | Cytomegalovirus antibody presence in serum | SNOMED | TRUE |  | 0.883 | 0 |
| 3040947 | Adenovirus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.883 | 0 |
| 3012887 | Cytomegalovirus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.882 | 145,060 |
| 3017918 | Cytomegalovirus IgG Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.882 | 5,060 |
| 3045748 | Herpes simplex virus 1 IgG Ab [Ratio] in Serum --1st specimen/2nd specimen | LOINC | TRUE |  | 0.881 | 0 |
| 44816713 | Chikungunya virus Ab [Presence] in Serum by Hemagglutination inhibition | LOINC | TRUE |  | 0.880 | 0 |
| 646711 | Parvovirus B19 IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.880 | 0 |
| 3018027 | Mumps virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 62,280 |
| 649025 | Cytomegalovirus IgG Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 1001924 | Chikungunya virus IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 4201774 | Parvovirus B19 IgG level | SNOMED | TRUE |  | 0.877 | 6,740 |
| 3035891 | Mumps virus soluble Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.876 | 0 |
| 3032878 | Herpes virus 6 IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.876 | 0 |
| 3031416 | Herpes virus 8 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 0 |
| 3047202 | Parvovirus B19 IgG Ab [Ratio] in Serum --1st specimen/2nd specimen | LOINC | TRUE |  | 0.874 | 0 |
| 40762487 | Echovirus IgM Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.874 | 0 |
| 3009215 | Rubella virus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 1,430 |
| 3033996 | Cytomegalovirus IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.874 | 0 |
| 40483773 | Cytomegalovirus antibody detected in serum | SNOMED | TRUE |  | 0.872 | 0 |
| 3026013 | Measles virus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.872 | 0 |
| 42868416 | European tick borne encephalitis virus IgM Ab index [Units/volume] in Serum and CSF by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 0 |
| 1259648 | European tick borne encephalitis virus IgM Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.872 | 0 |
| 3036961 | Cytomegalovirus Ag [Presence] in Blood | LOINC | TRUE |  | 0.871 | 23,180 |
| 646767 | Enterovirus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.869 | 0 |
| 37171564 | Chikungunya virus IgG antibody titre in serum | SNOMED | TRUE |  | 0.869 | 0 |
| 3036495 | Echovirus 7 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 0 |
| 3011629 | Cytomegalovirus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 2,920 |
| 646800 | Herpes simplex virus 1 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.869 | 0 |
| 3030048 | Herpes simplex virus 1 IgG Ab [Ratio] in Serum by Immunoassay --1st specimen/2nd specimen | LOINC | TRUE |  | 0.868 | 2,290 |
| 3033086 | Enterovirus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.868 | 0 |
| 37173653 | Puumala virus IgG antibody in serum immunoassay qualitative result | SNOMED | TRUE |  | 0.868 | 0 |
| 3046302 | Parvovirus B19 IgG Ab [Ratio] in Serum by Immunoassay --1st specimen/2nd specimen | LOINC | TRUE |  | 0.867 | 0 |
| 3032329 | Herpes simplex virus 1+2 IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.867 | 0 |
| 3005643 | Cytomegalovirus Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.866 | 0 |
| 3006966 | Herpes virus 6 IgM Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.866 | 0 |
| 645400 | Herpes virus 6 IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.865 | 0 |
| 40761040 | Chikungunya virus IgM Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 1,600 |
| 3031820 | Herpes simplex virus 1 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.865 | 0 |
| 645504 | Cytomegalovirus Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.864 | 0 |
| 3005596 | Cytomegalovirus Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.864 | 0 |
| 3040826 | Herpes simplex virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.863 | 5,710 |
| 3014426 | Rubella virus IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.862 | 0 |
| 44806274 | Tick borne encephalitis virus IgG antibody measurement | SNOMED | TRUE |  | 0.861 | 0 |
| 3009455 | Herpes simplex virus 1 IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.861 | 3,940 |
| 3013617 | Echovirus 4 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.860 | 0 |
| 42868500 | Enterovirus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.859 | 0 |
| 3009088 | Herpes simplex virus 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.859 | 663,150 |
| 3003663 | Parvovirus B19 IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.858 | 0 |
| 42868544 | Hantavirus puumala IgM Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.857 | 0 |
| 40762492 | Echovirus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.856 | 0 |
| 3043968 | Chikungunya virus Ab [Titer] in Serum by Hemagglutination inhibition | LOINC | TRUE | 1 | 0.855 | 0 |
| 36303388 | Chikungunya virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.855 | 0 |
| 649588 | European tick borne encephalitis virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.854 | 0 |
| 40759250 | Chikungunya virus IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.854 | 0 |
| 42868497 | Enterovirus IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.854 | 0 |
| 649469 | Hantavirus puumala IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.853 | 0 |
| 645971 | Hantavirus puumala IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.852 | 0 |
| 42868545 | Hantavirus puumala IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.851 | 0 |
| 3021630 | Parainfluenza virus 1 Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.849 | 0 |
| 36031171 | Tick-borne encephalitis virus IgG Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.849 | 0 |
| 3030363 | Parvovirus B19 IgM Ab [Ratio] in Serum --1st specimen/2nd specimen | LOINC | TRUE |  | 0.847 | 0 |
| 3028890 | Parvovirus B19 IgM Ab [Ratio] in Serum by Immunoassay --1st specimen/2nd specimen | LOINC | TRUE |  | 0.842 | 0 |
| 42868417 | European tick borne encephalitis virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.842 | 0 |
| 42868414 | European tick borne encephalitis virus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.840 | 0 |
| 3042265 | Echovirus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.839 | 0 |
| 3007330 | European tick borne encephalitis virus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.837 | 0 |
| 3007471 | Hantavirus puumala IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.831 | 0 |
| 3006454 | Hantavirus puumala IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.824 | 0 |
| 3021990 | Hantavirus puumala IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.823 | 0 |
| 3012447 | Hantavirus puumala IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.821 | 0 |
| 3964760 | Hantavirus puumala IgM Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.820 | 0 |
| 3966530 | Hantavirus puumala IgG Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.810 | 0 |
| 3016012 | Hantavirus puumala IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.809 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3288 | li-adenabg |  |  | 215 | 206 | 100% | name | 100 |  |  |  | BELOW 93% | Li-Adenovirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Adenovirus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3289 | li-cob5abg |  |  | 167 | 160 | 100% | name | 100 |  |  |  | BELOW 95% |  | Coxsackie B5 -virus, IgG-vasta-aineet | Cerebrospinal fluid |  | Coxsackievirus B5 IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3290 | li-evirabg |  |  | 494 | 451 | 99% | name | 100 |  |  | N[6] | NEG 3%, BELOW 95% | Li-Enterovirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Enterovirus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3291 | li-hhv6abg |  |  | 289 | 275 | 95% | name | 100 |  |  | N[6] | BELOW 96% | Li-Human herpesvirus-6, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Human herpesvirus 6 IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3292 | li-hhv6abm |  |  | 303 | 289 | 100% | name | 100 |  |  | N[7] | NEG 98% | Li-Human herpesvirus-6, IgM-vasta-aineet |  | Cerebrospinal fluid |  | Human herpesvirus 6 IgM Ab [Presence] in Cerebral spinal fluid |
| 3293 | li-hsvabg | eiu | eiu | 185 | 161 | 24% | name+unit+values | 0 | [1, 1, 1, 1, 2, 2, 2, 3, 5] |  |  |  | Li-Herpes simplex -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Herpes simplex virus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3294 | li-hsvabg |  |  | 573 | 514 | 76% | name | 100 |  |  | N[9] | NEG 7%, BELOW 88% | Li-Herpes simplex -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Herpes simplex virus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3295 | li-infaabg |  |  | 240 | 226 | 86% | name | 100 |  |  |  | BELOW 87% | Li-Influenssa A -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Influenza virus A IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3296 | li-infbabg |  |  | 258 | 245 | 93% | name | 100 |  |  |  | BELOW 90% | Li-Influenssa B -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Influenza virus B IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3297 | li-pin1abg |  |  | 161 | 154 | 96% | name | 100 |  |  |  | BELOW 85% | Li-Parainfluenssa 1 -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Parainfluenza virus 1 IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3298 | li-rsvabg |  |  | 209 | 202 | 95% | name | 100 |  |  |  | BELOW 86% | Li-RS-virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Respiratory syncytial virus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3299 | s-adenabg | eiu | eiu | 240 | 225 | 89% | name+unit+values | 1.25 | [29, 40, 47, 56, 67, 77, 88, 100, 123] |  |  |  | S -Adenovirus, IgG-vasta-aineet |  | Serum |  | Adenovirus IgG Ab [Units/volume] in Serum |
| 3300 | s-chikvab |  |  | 114 | 101 | 100% | name | 100 |  |  | N[7] |  | S -Chikungunya-virus, vasta-aineet |  | Serum |  | Chikungunya virus Ab in Serum |
| 3301 | s-cmvabm | u/ml | u/ml | 237 | 192 | 1% | name+unit+values | 0 | [6.02, 7.72, 8.49, 10.4, 13.8, 19, 22, 28, 53] |  | N[6];A[89];H[12] |  | S -Cytomegalovirus, IgM-vasta-aineet |  | Serum |  | Cytomegalovirus IgM Ab [Units/volume] in Serum |
| 3302 | s-cmvabm |  |  | 15679 | 10703 | 99% | name+values | 99.04 | [5.28, 6.22, 7.2, 8.45, 9.58, 11.6, 14.4, 20.1, 29.5] | AF[,18] | N[2826];A[532] | POS 7%, NEG 81%, BELOW 5% | S -Cytomegalovirus, IgM-vasta-aineet |  | Serum |  | Cytomegalovirus IgM Ab [Presence] in Serum |
| 3303 | s-cob5abg | eiu | eiu | 177 | 165 | 79% | name+unit+values | 1.69 | [23, 26, 33, 38, 42, 50, 62, 72, 85] |  |  |  | S -Coxsackie B5 -virus, IgG-vasta-aineet |  | Serum |  | Coxsackievirus B5 IgG Ab [Units/volume] in Serum |
| 3304 | s-cytomegalovirus,iggvasta-aineet |  |  | 172 | 142 | 45% | name | 100 |  |  | A[12] | POS 8%, NEG 7%, ABOVE 6%, BELOW 20% |  |  | Serum |  | Cytomegalovirus IgG Ab [Units/volume] in Serum |
| 3305 | s-cytomegalovirus,igmvasta-aineet |  |  | 374 | 308 | 100% | name | 100 |  |  | N[9];A[15] | POS 4%, NEG 71%, BELOW 2% |  |  | Serum |  | Cytomegalovirus IgM Ab [Presence] in Serum |
| 3306 | s-cytomegalovirus,vasta-aineet |  |  | 291 | 258 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Cytomegalovirus Ab in Serum |
| 3307 | s-dengab |  |  | 249 | 220 | 100% | name | 100 |  |  | N[10] |  | S -Denguevirus, vasta-aineet |  | Serum |  | Dengue virus Ab in Serum |
| 3308 | s-dengabg |  |  | 393 | 357 | 90% | name | 100 |  |  | N[26] | NEG 9%, ABOVE 3%, BELOW 84% | S -Denguevirus, IgG-vasta-aineet |  | Serum |  | Dengue virus IgG Ab [Units/volume] in Serum |
| 3309 | s-dengabm |  |  | 429 | 386 | 100% | name | 100 |  |  | N[30];A[13] | POS 7%, NEG 89% | S -Denguevirus, IgM-vasta-aineet |  | Serum |  | Dengue virus IgM Ab [Presence] in Serum |
| 3310 | s-ebnaab | u/ml | u/ml | 141 | 124 | 18% | name+unit+values | 0 | [53, 110, 163, 210, 268, 308, 364, 438, 514] |  | A[56];H[41] |  | S -Epstein-Barrin virus, tuma-antigeeni, vasta-aineet |  | Serum |  | Epstein Barr virus nuclear Ab [Units/volume] in Serum |
| 3311 | s-ebnaab |  |  | 641 | 565 | 82% | name | 97.66 |  |  | A[95] | POS 14%, NEG 6%, ABOVE 7%, BELOW 3% | S -Epstein-Barrin virus, tuma-antigeeni, vasta-aineet |  | Serum |  | Epstein Barr virus nuclear Ab in Serum |
| 3312 | s-ebvabm | u/ml | u/ml | 201 | 184 | 1% | name+unit+values | 0.5 | [13.4, 16, 19.5, 23, 26, 31.6, 40, 55, 114] | AF[,20] AM[,20] | N[23];A[74];H[54] |  | S -Epstein-Barrin virus, IgM-vasta-aineet |  | Serum |  | Epstein Barr virus IgM Ab [Units/volume] in Serum |
| 3313 | s-ebvabm |  |  | 14577 | 11232 | 99% | name | 99.65 |  | AF[,20] | N[3007];A[177] | POS 4%, NEG 83%, ABOVE <1%, BELOW 6% | S -Epstein-Barrin virus, IgM-vasta-aineet |  | Serum |  | Epstein Barr virus IgM Ab [Presence] in Serum |
| 3314 | s-ebvnabg | u/ml | u/ml | 291 | 263 | 63% | name+unit+values | 2.06 | [24.7, 58, 107, 150, 189, 254, 340, 397, 490] | AF[,5] AM[,5] | A[11];H[75] |  | S -Eppstein-Barrin virus, tuma-antigeeni, IgG-vasta-aineet |  | Serum |  | Epstein Barr virus nuclear IgG Ab [Units/volume] in Serum |
| 3315 | s-ebvnabg |  |  | 170 | 164 | 37% | name | 100 |  |  | N[15];H[8] | ABOVE 54%, BELOW 36% | S -Eppstein-Barrin virus, tuma-antigeeni, IgG-vasta-aineet |  | Serum |  | Epstein Barr virus nuclear IgG Ab [Units/volume] in Serum |
| 3316 | s-epstein-barrinvirus,vasta-aineet |  |  | 156 | 149 | 100% | name | 100 |  |  | N[39] |  |  |  | Serum |  | Epstein Barr virus Ab in Serum |
| 3317 | s-epstein-barrvirus,iggvasta-aineet | u/ml | u/ml | 114 | 107 | 58% | name+unit+values | 0 | [53, 98, 120, 150, 180, 211, 320, 517, 661] |  | A[51] |  |  |  | Serum |  | Epstein Barr virus IgG Ab [Units/volume] in Serum |
| 3318 | s-epstein-barrvirus,igmvasta-aineet |  |  | 200 | 183 | 100% | name | 100 |  |  |  | NEG 50%, BELOW 4% |  |  | Serum |  | Epstein Barr virus IgM Ab [Presence] in Serum |
| 3319 | s-epstein-barrvirus,vasta-aineet |  |  | 248 | 227 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Epstein Barr virus Ab in Serum |
| 3320 | s-evirabg | eiu | eiu | 280 | 261 | 56% | name+unit+values | 0.71 | [13, 20, 24, 30, 35, 43, 56, 71, 90] |  |  |  | S -Enterovirus, IgG-vasta-aineet |  | Serum |  | Enterovirus IgG Ab [Units/volume] in Serum |
| 3321 | s-evirabg |  |  | 220 | 208 | 44% | name | 89.55 |  |  |  | BELOW 82% | S -Enterovirus, IgG-vasta-aineet |  | Serum |  | Enterovirus IgG Ab [Units/volume] in Serum |
| 3322 | s-hhv6abg | eiu | eiu | 777 | 682 | 73% | name+unit+values | 0 | [26, 40, 52, 65, 79, 91, 103, 123, 149] |  | N[51] |  | S -Human herpesvirus-6, IgG-vasta-aineet |  | Serum |  | Human herpesvirus 6 IgG Ab [Units/volume] in Serum |
| 3323 | s-hhv6abg |  |  | 287 | 245 | 27% | name | 97.56 |  |  | N[36] | POS 17%, NEG 3%, ABOVE 29%, BELOW 39% | S -Human herpesvirus-6, IgG-vasta-aineet |  | Serum |  | Human herpesvirus 6 IgG Ab [Units/volume] in Serum |
| 3324 | s-hsv1abg | eiu | eiu | 599 | 529 | 20% | name+unit+values | 0 | [38, 65, 89, 108, 120, 130, 135, 142, 154] |  | N[114] |  | S -Herpes simplex -virus tyyppi 1, IgG-vasta-aineet |  | Serum |  | Herpes simplex virus 1 IgG Ab [Units/volume] in Serum |
| 3325 | s-hsv1abg | index | index | 202 | 184 | 7% | name+unit+values | 0 | [0.09, 0.12, 0.17, 0.39, 1.01, 4.12, 20, 33.7, 45.4] | AF[,0.9] AM[,0.9] | N[69];H[101] |  | S -Herpes simplex -virus tyyppi 1, IgG-vasta-aineet |  | Serum |  | Herpes simplex virus 1 IgG Ab [Ratio] in Serum |
| 3326 | s-hsv1abg |  |  | 2069 | 1779 | 69% | name+values | 86.56 | [0.1, 0.12, 0.18, 0.29, 0.86, 6.79, 24.1, 35.4, 54] |  | N[305];A[15];H[120] | POS 12%, NEG 29%, ABOVE 8%, BELOW 36% | S -Herpes simplex -virus tyyppi 1, IgG-vasta-aineet |  | Serum |  | Herpes simplex virus 1 IgG Ab [Ratio] in Serum |
| 3327 | s-hsv2abg | eiu | eiu | 296 | 267 | 10% | name+unit+values | 0 | [34, 52, 67, 86, 102, 117, 126, 139, 152] |  | N[52] |  | S -Herpes simplex -virus tyyppi 2, IgG-vasta-aineet |  | Serum |  | Herpes simplex virus 2 IgG Ab [Units/volume] in Serum |
| 3328 | s-hsv2abg |  |  | 2574 | 2206 | 86% | name+values | 97.2 | [0.84, 1.15, 1.67, 2.35, 3.03, 5.07, 6.91, 11.3, 84] |  | N[437];A[8];H[51] | POS 4%, NEG 36%, ABOVE 2%, BELOW 54% | S -Herpes simplex -virus tyyppi 2, IgG-vasta-aineet |  | Serum |  | Herpes simplex virus 2 IgG Ab [Units/volume] in Serum |
| 3329 | s-infaabg | eiu | eiu | 288 | 270 | 79% | name+unit+values | 0 | [44, 66, 80, 93, 100, 110, 120, 133, 151] |  | N[8] |  | S -Influenssa A -virus, IgG-vasta-aineet |  | Serum |  | Influenza virus A IgG Ab [Units/volume] in Serum |
| 3330 | s-infbabg | eiu | eiu | 203 | 189 | 91% | name+unit+values | 0 | [28, 39, 49, 55, 69, 81, 94, 118, 146] |  |  |  | S-Influenssa B -virus, IgG-vasta-aineet |  | Serum |  | Influenza virus B IgG Ab [Units/volume] in Serum |
| 3331 | s-morbabg | au/ml | au/ml | 102 | 101 | 5% | name+unit+values | 0 | [12.1, 29.1, 51.5, 62.8, 80.8, 113, 146, 172, 215] |  | N[38];A[16];H[8] |  | S -Tuhkarokkovirus, IgG-vasta-aineet |  | Serum |  | Measles virus IgG Ab [Units/volume] in Serum |
| 3332 | s-morbabg | titre | titre | 300 | 299 | 14% | name+unit+values | 0 | [320, 640, 1280, 1280, 2560, 2560, 5120, 5120, 10240] |  | N[43] |  | S -Tuhkarokkovirus, IgG-vasta-aineet |  | Serum |  | Measles virus IgG Ab [Titer] in Serum |
| 3333 | s-morbabg |  |  | 1695 | 1602 | 81% | name | 98.53 |  |  | N[662];A[63] | POS 63%, NEG 6%, ABOVE 19%, BELOW 2% | S -Tuhkarokkovirus, IgG-vasta-aineet |  | Serum |  | Measles virus IgG Ab in Serum |
| 3334 | s-paroab |  |  | 226 | 207 | 100% | name | 100 |  |  | N[58] |  | S -Sikotautivirus, vasta-aineet |  | Serum |  | Mumps virus Ab in Serum |
| 3335 | s-paroabg |  |  | 197 | 187 | 61% | name | 92.39 |  |  | N[50];A[32] | POS 37%, NEG 16%, ABOVE 14%, BELOW 20% | S -Sikotautivirus, IgG-vasta-aineet |  | Serum |  | Mumps virus IgG Ab in Serum |
| 3336 | s-paroabm |  |  | 212 | 203 | 100% | name | 100 |  |  | N[49] | POS 3%, NEG 85% | S -Sikotautivirus, IgM-vasta-aineet |  | Serum |  | Mumps virus IgM Ab [Presence] in Serum |
| 3337 | s-parvabg | index | index | 250 | 234 | 8% | name+unit+values | 0.4 | [10, 16, 23, 26, 30, 33, 37, 40, 43] | AF[0,0.9] | N[6];A[79];H[19] |  | S -Parvovirus, IgG-vasta-aineet |  | Serum |  | Parvovirus B19 IgG Ab [Ratio] in Serum |
| 3338 | s-parvabg | titre | titre | 561 | 470 | 18% | name+unit+values | 0 | [200, 400, 800, 800, 800, 1600, 1600, 1600, 1600] |  | N[59];A[19] |  | S -Parvovirus, IgG-vasta-aineet |  | Serum |  | Parvovirus B19 IgG Ab [Titer] in Serum |
| 3339 | s-parvabg |  |  | 2218 | 1740 | 70% | name+values | 92.11 | [4.6, 10, 27, 46.7, 200, 400, 800, 1600, 1600] | AF[0,0.9] | N[391];A[130];H[44] | POS 13%, NEG 16%, ABOVE 11%, BELOW 48% | S -Parvovirus, IgG-vasta-aineet |  | Serum |  | Parvovirus B19 IgG Ab [Units/volume] in Serum |
| 3340 | s-parvovirus,iggvasta-aineet |  |  | 189 | 142 | 83% | name | 100 |  | AF[,2] | N[10];A[31] | POS 25%, NEG 33%, ABOVE 4%, BELOW 21% |  |  | Serum |  | Parvovirus B19 IgG Ab in Serum |
| 3341 | s-parvovirus,igmvasta-aineet |  |  | 229 | 178 | 100% | name | 100 |  |  | N[10] | NEG 74% |  |  | Serum |  | Parvovirus B19 IgM Ab [Presence] in Serum |
| 3342 | s-parvovirus,vasta-aineet |  |  | 222 | 167 | 100% | name | 100 |  |  | N[9] |  |  |  | Serum |  | Parvovirus B19 Ab in Serum |
| 3343 | s-pin1abg | eiu | eiu | 209 | 195 | 96% | name+unit+values | 1.44 | [51, 66, 79, 88, 96, 107, 115, 128, 146] |  |  |  | S -Parainfluenssa 1 -virus, IgG-vasta-aineet |  | Serum |  | Parainfluenza virus 1 IgG Ab [Units/volume] in Serum |
| 3344 | s-puumalavirus,iggvasta-aineet |  |  | 233 | 216 | 100% | name | 100 |  |  | N[6];A[13] | POS 16%, NEG 55%, BELOW 9% |  |  | Serum |  | Puumala virus IgG Ab in Serum |
| 3345 | s-puumalavirus,igmvasta-aineet |  |  | 198 | 170 | 100% | name | 100 |  |  | N[12];A[25] | POS 12%, NEG 79% |  |  | Serum |  | Puumala virus IgM Ab [Presence] in Serum |
| 3346 | s-puumalavirus,vasta-aineet |  |  | 228 | 205 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Puumala virus Ab in Serum |
| 3347 | s-puutiaisenkefaliittivirus,vasta-aineet |  |  | 116 | 109 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Tick borne encephalitis virus Ab in Serum |
| 3348 | s-rsvabg | eiu | eiu | 136 | 127 | 100% | name+unit+values | 0 | [37, 48, 50, 54, 59, 66, 73, 79, 89] |  |  |  |  | RS-virus, IgG-vasta-aineet; -RS virus, IgG-vasta-aineet | Serum |  | Respiratory syncytial virus IgG Ab [Units/volume] in Serum |
| 3349 | s-rubeab |  |  | 400 | 367 | 100% | name | 100 |  |  | N[112] |  | S -Vihurirokkovirus, vasta-aineet |  | Serum |  | Rubella virus Ab in Serum |
| 3350 | s-rubeabg | iu/ml | iu/ml | 330 | 318 | 64% | name+unit+values | 0 | [16, 23, 29, 37, 49, 65, 82, 111, 180] |  | N[184] |  | S -Vihurirokkovirus, IgG-vasta-aineet |  | Serum |  | Rubella virus IgG Ab [Units/volume] in Serum |
| 3351 | s-rubeabg |  |  | 101 | 99 | 20% | name | 72.28 |  |  | N[33] | ABOVE 23%, BELOW 40% | S -Vihurirokkovirus, IgG-vasta-aineet |  | Serum |  | Rubella virus IgG Ab [Units/volume] in Serum |
| 3352 | s-rubeabm |  |  | 382 | 363 | 100% | name | 100 |  |  | N[107] | NEG 89% | S -Vihurirokkovirus, IgM-vasta-aineet |  | Serum |  | Rubella virus IgM Ab [Presence] in Serum |
| 3353 | s-tbeabg | ru/ml | ru/ml | 105 | 92 | 5% | name+unit+values | 0 | [19, 27, 35, 42, 67, 89, 124, 142, 160] |  |  |  | S -Puutiaisaivokuumevirus, IgG-vasta-aineet |  | Serum |  | Tick borne encephalitis virus IgG Ab [Units/volume] in Serum |
| 3354 | s-tbeabg |  |  | 1722 | 1550 | 89% | name | 99.3 |  | AF[,16] AM[,16] | N[483];A[50] | POS 7%, NEG 20%, ABOVE 3%, BELOW 43% | S -Puutiaisaivokuumevirus, IgG-vasta-aineet |  | Serum |  | Tick borne encephalitis virus IgG Ab [Units/volume] in Serum |
| 3355 | s-vesirokkovirus,igmvasta-aineet |  |  | 113 | 110 | 100% | name | 100 |  |  |  | NEG 30% |  |  | Serum |  | Varicella zoster virus IgM Ab in Serum |
| 3356 | s-vesirokkovirus,vasta-aineet |  |  | 191 | 185 | 100% | name | 100 |  |  | N[16] |  |  |  | Serum |  | Varicella zoster virus Ab in Serum |

