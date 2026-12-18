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
Here is group 1021.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 1.000 | 622,250 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3015322 | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,246,980 |
| 3005229 | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,244,770 |
| 3043723 | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 486,640 |
| 3043747 | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 489,520 |
| 3033705 | Calcium.ionized [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 349,580 |
| 3011412 | CD3 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 521,710 |
| 3023465 | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,355,980 |
| 3021820 | Salmonella paratyphi B H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 1.000 | 0 |
| 3044613 | Salmonella typhi H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 1.000 | 0 |
| 3045198 | Salmonella typhimurium H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 1.000 | 0 |
| 1175426 | CD3 cells/Lymphocytes in Blood | LOINC | TRUE | % | 1.000 | 0 |
| 42870555 | Ku Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3045186 | Salmonella enteritidis H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 1.000 | 0 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 118,510 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.986 | 232,970 |
| 3040147 | Neutrophil cytoplasmic Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.982 | 13,500 |
| 3026712 | Neutrophil cytoplasmic Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.982 | 28,420 |
| 3052884 | Salmonella typhi H D Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.980 | 0 |
| 3011418 | Salmonella paratyphi B O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.974 | 0 |
| 3038085 | Salmonella paratyphi A H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.969 | 0 |
| 3044332 | Salmonella typhimurium H Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.967 | 0 |
| 3000250 | Salmonella paratyphi B H Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.966 | 0 |
| 3044323 | Salmonella enteritidis H Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.965 | 0 |
| 3051553 | Smith extractable nuclear B Ab [Presence] in Serum | LOINC | TRUE |  | 0.964 | 0 |
| 3051565 | Smith extractable nuclear D Ab [Presence] in Serum | LOINC | TRUE |  | 0.963 | 0 |
| 3036588 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum | LOINC | TRUE |  | 0.957 | 15,340 |
| 36303881 | Smith extractable nuclear D Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.957 | 0 |
| 40759849 | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.956 | 0 |
| 3046681 | Beta 2 globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.955 | 0 |
| 36303954 | Smith extractable nuclear B Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.955 | 0 |
| 3037615 | Salmonella typhi H Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.954 | 13,150 |
| 3019444 | Salmonella typhimurium Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.952 | 0 |
| 3030938 | Salmonella paratyphi A O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.950 | 0 |
| 3045480 | Salmonella paratyphi C H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.950 | 0 |
| 3004383 | Neutrophil cytoplasmic Ab.classic [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.949 | 189,950 |
| 3003004 | Salmonella paratyphi B Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.948 | 13,150 |
| 3018757 | Neutrophil cytoplasmic IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.947 | 12,500 |
| 40762533 | Calcium.ionized [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.944 | 1,691,830 |
| 42869584 | Hematocrit [Pure volume fraction] of Venous blood by calculation | LOINC | TRUE |  | 0.944 | 5,970 |
| 3044621 | Salmonella typhi O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.943 | 0 |
| 3040548 | Neutrophil Cytoplasmic Ab atypical [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.941 | 10,640 |
| 3003284 | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.939 | 193,180 |
| 3008700 | Salmonella typhi H D Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.939 | 0 |
| 3002522 | Salmonella paratyphi A H Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.937 | 0 |
| 3041671 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Venous blood | LOINC | TRUE | mmol/L | 0.935 | 0 |
| 36303864 | CD3+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.935 | 0 |
| 3033443 | Salmonella paratyphi B O Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.935 | 0 |
| 3048248 | Gamma 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.933 | 0 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.933 | 0 |
| 3046294 | Neutrophil cytoplasmic Ab.classic [Titer] in Serum | LOINC | TRUE | 1 | 0.933 | 2,610 |
| 3043453 | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum | LOINC | TRUE | 1 | 0.933 | 18,110 |
| 40762107 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.932 | 0 |
| 3000423 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.931 | 63,960 |
| 3012702 | Salmonella paratyphi B H Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.930 | 0 |
| 40766175 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.928 | 0 |
| 3011258 | Bilirubin.total [Presence] in Urine | LOINC | TRUE |  | 0.927 | 12,079,710 |
| 36305673 | CD3-CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.927 | 0 |
| 3021583 | Cardiolipin Ab [Presence] in Serum | LOINC | TRUE |  | 0.926 | 14,030 |
| 3028967 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.923 | 188,700 |
| 1091762 | Alpha 1 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.922 | 0 |
| 40766024 | Neutrophil cytoplasmic Ab [Titer] in Body fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.922 | 0 |
| 3032271 | Calcium.ionized [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.922 | 68,400 |
| 3021119 | Calcium.ionized [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.921 | 5,502,240 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.921 | 1,936,440 |
| 3037978 | Salmonella typhimurium Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.921 | 0 |
| 3030947 | Beta 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.921 | 99,000 |
| 3011265 | Neutrophil cytoplasmic Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 0 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.919 | 117,310 |
| 3001775 | Smith extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.919 | 1,116,270 |
| 1092292 | Alpha 2 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.919 | 0 |
| 3032382 | CD3+TCR alpha beta+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.918 | 24,740 |
| 3030664 | Beta 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 12,710 |
| 3044821 | Beta 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 146,840 |
| 3032543 | Calcium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.915 | 0 |
| 3035279 | Calcium.ionized [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.915 | 544,330 |
| 3004652 | Salmonella typhi O D Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.915 | 0 |
| 3006330 | Alpha 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.915 | 433,330 |
| 3020192 | Gamma globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.914 | 163,820 |
| 3031579 | Sodium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.914 | 229,070 |
| 3024800 | Alpha 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.912 | 455,340 |
| 3023452 | Smith extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.912 | 0 |
| 1988791 | Gamma globulin [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.912 | 0 |
| 3030972 | Beta 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.912 | 99,000 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.911 | 15,852,820 |
| 1091466 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum | LOINC | TRUE |  | 0.910 | 0 |
| 3010993 | CD3 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.910 | 5,610 |
| 3028602 | Gamma globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.910 | 53,670 |
| 3044331 | Calcium.ionized [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 2,055,570 |
| 3032467 | Bilirubin+Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.909 | 6,010 |
| 646231 | Neutrophil cytoplasmic Ab.perinuclear [Measurement] in Serum | LOINC | FALSE |  | 0.909 | 0 |
| 3037960 | Salmonella typhi O Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 0 |
| 3009628 | Neutrophil cytoplasmic Ab [Presence] in Serum | LOINC | TRUE |  | 0.908 | 121,560 |
| 40757485 | Beta 2 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.908 | 6,790 |
| 40757349 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.908 | 1,059,540 |
| 40757484 | Beta 1 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.907 | 1,400 |
| 3001219 | Smith extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.907 | 3,270 |
| 3041067 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 24,930 |
| 647872 | Neutrophil cytoplasmic Ab.perinuclear.IgG [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.906 | 0 |
| 3041423 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.906 | 20,970 |
| 3965484 | CD3 cells [#/volume] in Blood from Donor | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 3013936 | CD3+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.905 | 14,500 |
| 40759844 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.905 | 0 |
| 1091134 | Sjogrens syndrome-A extractable nuclear 52kD IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 0 |
| 3000516 | Gamma globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.904 | 0 |
| 3012633 | Alpha 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.903 | 270,020 |
| 3022361 | Alpha 1 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.903 | 21,130 |
| 1091321 | Hemoglobin [Mass/volume] in Venous blood by calculation | LOINC | TRUE | g/L | 0.903 | 0 |
| 3045286 | Beta globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.902 | 0 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.902 | 2,453,870 |
| 3022533 | CD3 cells/cells in Blood | LOINC | TRUE | % | 0.902 | 793,800 |
| 3041690 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.900 | 14,460 |
| 1002216 | Hemoglobin [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3018030 | Neutrophil cytoplasmic Ab.perinuclear [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 5,380 |
| 3037039 | Alpha 2 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.895 | 15,160 |
| 42529064 | Sjogrens syndrome-A extractable nuclear 52kD IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.895 | 0 |
| 3040499 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.895 | 9,190 |
| 3001334 | Neutrophil cytoplasmic Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.894 | 123,400 |
| 646007 | Neutrophil cytoplasmic Ab.perinuclear.IgA [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.894 | 0 |
| 3018500 | CD3-CD16+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.894 | 0 |
| 43055428 | Alpha 1 globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.894 | 49,490 |
| 3010043 | Alpha 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.893 | 146,640 |
| 3022761 | Ku Ab [Presence] in Serum | LOINC | TRUE |  | 0.892 | 30,750 |
| 3013191 | CD2 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.890 | 15,270 |
| 1988608 | Beta 2 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.890 | 0 |
| 1988171 | Alpha 1 antitrypsin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.889 | 0 |
| 46235392 | Hemoglobin [Mass/volume] in Venous blood by Oximetry | LOINC | TRUE | g/L | 0.889 | 97,550 |
| 3025180 | Gamma globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.889 | 401,930 |
| 3000713 | CD3+IL2R1+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.888 | 0 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3039348 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.888 | 1,380 |
| 1989002 | Beta 1 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.888 | 0 |
| 40759043 | IgG [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.888 | 0 |
| 40759843 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.887 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 43055424 | Alpha 2 globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.886 | 49,490 |
| 3018997 | Alpha 1 globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.886 | 0 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.885 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.882 | 544,340 |
| 40766142 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.882 | 9,600 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.881 | 156,950 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.881 | 1,440,160 |
| 3034037 | Hematocrit [Volume Fraction] of Mixed venous blood by calculation | LOINC | TRUE | % | 0.881 | 2,510 |
| 40768023 | Ku Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 2,160 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3002529 | ABO group [Type] in Blood | LOINC | TRUE |  | 0.879 | 5,546,280 |
| 1469798 | Fungus identified in Vaginal fluid by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3043792 | Cardiolipin Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.879 | 2,320 |
| 3017995 | Smith extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.878 | 60,460 |
| 3045389 | CD34 cells [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*6/L | 0.878 | 4,080 |
| 40766074 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.878 | 0 |
| 3028333 | Cardiolipin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.877 | 13,040 |
| 3000939 | Alpha 2 globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.876 | 0 |
| 1469883 | Sjogrens syndrome-A extractable nuclear 60kD IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 0 |
| 40759669 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 9,460 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.873 | 35,200 |
| 3044070 | Beta 2 globulin+Gamma globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.871 | 0 |
| 42868729 | Sjogrens syndrome-A extractable nuclear 52kD IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.870 | 11,370 |
| 3032077 | Neutrophil cytoplasmic Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.869 | 21,080 |
| 649284 | Hemoglobin [Measurement] in Venous blood | LOINC | FALSE |  | 0.868 | 0 |
| 3029431 | Calcium.ionized [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.867 | 0 |
| 3034458 | CD4+CD45RA+ cells/CD8 Cells [# Ratio] in Blood | LOINC | TRUE |  | 0.866 | 0 |
| 40761551 | Bilirubin [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.865 | 381,440 |
| 3010463 | Neutrophil cytoplasmic Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.865 | 0 |
| 3036073 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum | LOINC | TRUE |  | 0.864 | 20,170 |
| 1988945 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.862 | 1,400 |
| 3047173 | CD3+TCR cells/cells in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 646891 | Cardiolipin Ab [Measurement] in Serum | LOINC | FALSE |  | 0.862 | 0 |
| 40762014 | CD4+CD45RO+ cells/CD3+CD4+ (T4 helper) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.861 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3021871 | Sjogrens syndrome-A extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.861 | 20,970 |
| 3022594 | Sjogrens syndrome-B extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.860 | 20,770 |
| 3036071 | Salmonella sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.859 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 40760026 | CD3+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.859 | 0 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 42869585 | Hematocrit [Pure volume fraction] of Mixed venous blood by calculation | LOINC | TRUE |  | 0.858 | 0 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.858 | 410,617,930 |
| 37174054 | CD4/CD8 ratio in blood | SNOMED | TRUE |  | 0.858 | 0 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 0.858 | 394,980,000 |
| 3043998 | Sjogrens syndrome-A extractable nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.857 | 83,370 |
| 3017396 | Urobilin [Presence] in Urine | LOINC | TRUE |  | 0.857 | 0 |
| 3018499 | Cardiolipin IgG Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.857 | 13,350 |
| 3019724 | CD34 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.856 | 8,190 |
| 3047217 | Beta globulin [Presence] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.855 | 12,280 |
| 3001982 | Cardiolipin IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.855 | 8,320 |
| 3026820 | Hemoglobin [Mass/volume] in Venous cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 37173165 | 6-Thioguanine nucleotide mass concentration in plasma | SNOMED | TRUE |  | 0.851 | 0 |
| 645609 | Neutrophil cytoplasmic Ab [Measurement] in Serum | LOINC | FALSE |  | 0.850 | 0 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.850 | 1,226,520 |
| 36306113 | CD3-CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.850 | 0 |
| 3002398 | Sjogrens syndrome-B extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.850 | 16,210 |
| 3022600 | Neutrophil cytoplasmic IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.849 | 186,780 |
| 44816730 | CD34 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.849 | 8,440 |
| 3000925 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.848 | 4,490 |
| 648758 | Sjogrens syndrome-A extractable nuclear 52kD IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.847 | 0 |
| 3007766 | Cardiolipin IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.847 | 10,590 |
| 3008914 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.846 | 138,580 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 1470003 | CD3 cells [#/volume] in Hematopoietic progenitor cells from Blood product unit | LOINC | TRUE | 10*6/L | 0.846 | 0 |
| 647135 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Measurement] in Serum | LOINC | FALSE |  | 0.844 | 0 |
| 3018834 | Bilirubin.total [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.844 | 59,610,140 |
| 3023939 | Sjogrens syndrome-A extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.843 | 622,390 |
| 3020259 | Cardiolipin IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.843 | 2,080 |
| 3028269 | Bacteria identified in Vaginal fluid by Aerobe culture | LOINC | TRUE |  | 0.841 | 115,580 |
| 3043997 | Sjogrens syndrome-B extractable nuclear IgG Ab [Units/volume] in Serum by Immunoblot | LOINC | TRUE | 10*3.[arb'U]/L | 0.839 | 0 |
| 3020915 | Virus identified in Vaginal fluid by Culture | LOINC | TRUE |  | 0.839 | 0 |
| 3004874 | Cardiolipin IgM Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.839 | 13,350 |
| 3003694 | ABO and Rh group [Type] in Blood | LOINC | TRUE |  | 0.837 | 22,778,540 |
| 40759850 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.837 | 8,580 |
| 3006441 | Cardiolipin IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.835 | 7,540 |
| 3014859 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Body fluid | LOINC | TRUE |  | 0.835 | 0 |
| 3022077 | Beta globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.834 | 417,520 |
| 4077510 | Bilirubin in urine - finding | SNOMED | TRUE |  | 0.834 | 0 |
| 1988114 | Alpha 1 antitrypsin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.832 | 0 |
| 3030044 | CD34 cells/cells in Blood from Blood product unit | LOINC | TRUE | % | 0.832 | 0 |
| 40759863 | PL-7 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.831 | 8,540 |
| 4056388 | Organism isolated in vaginal swab by culture | SNOMED | TRUE |  | 0.831 | 1,950 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.831 | 3,170,000 |
| 3044790 | Chlamydia sp identified in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.830 | 0 |
| 3041326 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Tissue | LOINC | TRUE |  | 0.829 | 0 |
| 37172964 | 6-TGN (thioguanine nucleotide) molar concentration in red blood cells | SNOMED | TRUE |  | 0.829 | 0 |
| 40766001 | Ku Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.828 | 0 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.828 | 544,310 |
| 3030477 | Bilirubin.total [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.827 | 3,677,780 |
| 43055416 | Gamma globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.826 | 49,490 |
| 42529573 | Ha Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.826 | 0 |
| 3040462 | Alpha 1 antitrypsin [Presence] in Serum or Plasma by Immunoelectrophoresis | LOINC | TRUE |  | 0.825 | 0 |
| 36032071 | CD34 cells [#] in Blood product unit | LOINC | TRUE | 10*6 | 0.825 | 0 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.822 | 34,440 |
| 40759864 | PL-12 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.822 | 8,540 |
| 3019891 | Alpha 1 globulin/Protein.total in Body fluid by Electrophoresis | LOINC | TRUE | % | 0.821 | 196,560 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.821 | 9,094,230 |
| 3046897 | Bilirubin.total [Presence] in Specimen | LOINC | TRUE |  | 0.820 | 7,550 |
| 36032412 | CD3 cells [#] in Blood product unit | LOINC | TRUE | 10*6 | 0.819 | 0 |
| 3044963 | Bilirubin.total [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.818 | 7,100 |
| 3045330 | Bacteria identified in Cervix by Culture | LOINC | TRUE |  | 0.817 | 77,980 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.816 | 4,832,210 |
| 40762032 | CD34 cells [#/volume] in Body fluid | LOINC | TRUE | 10*6/L | 0.815 | 14,500 |
| 3041474 | Alpha-1-acid glycoprotein [Presence] in Serum or Plasma by Immunoelectrophoresis | LOINC | TRUE |  | 0.815 | 0 |
| 3038873 | Alpha 2 globulin [Presence] in Urine by Electrophoresis | LOINC | TRUE |  | 0.815 | 25,430 |
| 3005504 | Alpha 2 globulin/Protein.total in Body fluid by Electrophoresis | LOINC | TRUE | % | 0.814 | 164,040 |
| 3020073 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Specimen | LOINC | TRUE |  | 0.814 | 71,700 |
| 3035854 | CD4+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.811 | 2,340 |
| 3016360 | Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.810 | 7,868,940 |
| 40757291 | Ki Ab [Presence] in Serum | LOINC | TRUE |  | 0.808 | 0 |
| 44809312 | 6-thioguanine nucleotide level | SNOMED | TRUE |  | 0.807 | 0 |
| 42529054 | Ku IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.807 | 0 |
| 3038831 | Alpha-2-Macroglobulin [Presence] in Serum by Immunoelectrophoresis | LOINC | TRUE |  | 0.807 | 0 |
| 3026696 | CD34 cells/cells in Specimen | LOINC | TRUE | % | 0.807 | 18,560 |
| 3036482 | CD8+CD11b+ cells/cells in Blood | LOINC | TRUE | % | 0.807 | 0 |
| 3013023 | Jo-1 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.805 | 100,380 |
| 42870556 | OJ Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.803 | 8,530 |
| 3045238 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.803 | 1,540 |
| 42529580 | Ks Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.802 | 0 |
| 3043176 | Beta globulin+Gamma globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.801 | 0 |
| 3043219 | CD3 cells/CD4 cells [# Ratio] in Specimen | LOINC | TRUE |  | 0.800 | 0 |
| 3013172 | CD3 cells [#/volume] in Bone marrow | LOINC | TRUE | 10*6/L | 0.799 | 1,850 |
| 3016597 | I Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.799 | 0 |
| 3042263 | Yeast identified in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.798 | 0 |
| 3015209 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Bone marrow | LOINC | TRUE | % | 0.796 | 0 |
| 3043838 | 6-Thioguanine [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.795 | 1,970 |
| 3024461 | Microorganism identified in Specimen by Culture | LOINC | TRUE |  | 0.795 | 3,642,490 |
| 3037816 | CD4+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.792 | 33,660 |
| 42529053 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.792 | 0 |
| 3004333 | ABO group [Type] in Blood from Blood product unit | LOINC | TRUE |  | 0.790 | 2,520 |
| 3023256 | CD34 cells/cells in Blood | LOINC | TRUE | % | 0.789 | 25,530 |
| 3010936 | Mycoplasma sp and Ureaplasma sp [Identifier] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.788 | 0 |
| 40763402 | Viable CD34 cells [#/volume] in Body fluid | LOINC | TRUE | 10*6/L | 0.788 | 5,960 |
| 40759851 | Ribosomal P Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.787 | 0 |
| 4056285 | Organism isolated in high vaginal swab by culture | SNOMED | TRUE |  | 0.787 | 0 |
| 3014037 | CD3+CD4+ (T4 helper) cells/cells in Blood | LOINC | TRUE | % | 0.786 | 1,379,560 |
| 37174048 | CD8 positive count in blood | SNOMED | TRUE |  | 0.786 | 0 |
| 3047843 | CD2+CD3+ cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.785 | 0 |
| 3026471 | CD8+CD11b+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.785 | 0 |
| 36660486 | Leukocytes [#/volume] in Stem cell product | LOINC | TRUE | 10*9/L | 0.785 | 0 |
| 3006250 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.785 | 0 |
| 40763882 | CD8-CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.784 | 29,450 |
| 3035607 | CD8+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.782 | 0 |
| 21494814 | CD8 cells/Lymphocytes in Specimen | LOINC | TRUE | % | 0.782 | 74,250 |
| 3018576 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.782 | 14,630 |
| 3026340 | CD5+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.781 | 0 |
| 46236971 | CD34 dose in hematopoietic progenitor cell transfusion [#/mass] per recipient body mass | LOINC | TRUE | 10*6/kg | 0.780 | 0 |
| 3038735 | ABO group [Type] in Cord blood | LOINC | TRUE |  | 0.779 | 41,070 |
| 3019424 | CD4+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.778 | 0 |
| 40760533 | CD34 cells/cells in Body fluid | LOINC | TRUE | % | 0.778 | 15,050 |
| 3034801 | CD8+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.777 | 15,560 |
| 3035314 | CD8+CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.776 | 3,060 |
| 3014505 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.775 | 1,220 |
| 40760512 | CD34 cells/cells in Bone marrow | LOINC | TRUE | % | 0.773 | 20,210 |
| 647458 | Viable cells.CD34 [#] in Blood product unit | LOINC | FALSE |  | 0.773 | 0 |
| 3035506 | CD8+CD95+ cells/cells in Blood | LOINC | TRUE | % | 0.772 | 0 |
| 3010652 | ABO group [Type] in Blood from Newborn | LOINC | TRUE |  | 0.771 | 0 |
| 3030635 | PL-7 Ab [Presence] in Serum | LOINC | TRUE |  | 0.770 | 14,560 |
| 3044609 | Paraneoplastic Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.767 | 3,040 |
| 3017916 | Jo-1 extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.766 | 27,120 |
| 40759873 | sp100 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.766 | 0 |
| 40759839 | Ma+Ta Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.765 | 0 |
| 3035441 | CD4+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.764 | 0 |
| 44812020 | Red blood cell 6-thioguanine nucleotides measurement | SNOMED | TRUE |  | 0.764 | 0 |
| 21493667 | Viable CD34 cells/CD34 cells in Hematopoietic progenitor cells from Blood product unit | LOINC | TRUE | % | 0.764 | 0 |
| 3035479 | CD8+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.764 | 0 |
| 36304547 | Proteinase 3 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.762 | 0 |
| 3006178 | CD8+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.762 | 0 |
| 3045723 | Viable cells/cells in Specimen | LOINC | TRUE | % | 0.762 | 61,970 |
| 3030951 | 6-Thioguanine [Entitic substance] in Red Blood Cells | LOINC | TRUE |  | 0.760 | 39,640 |
| 3034660 | CD4+CD45RO+ cells/cells in Blood | LOINC | TRUE | % | 0.760 | 4,280 |
| 3013221 | ABO and Rh group [Type] in Blood from Newborn | LOINC | TRUE |  | 0.758 | 5,180 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.758 | 280,827,340 |
| 40763883 | CD8-CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.758 | 29,500 |
| 3045483 | Thioguanine [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 3003238 | ABO group [Type] in Blood from Donor | LOINC | TRUE |  | 0.757 | 2,670 |
| 1617222 | Ryanodine receptor Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.755 | 0 |
| 3003410 | CD8+CD28+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.755 | 0 |
| 3030939 | PL-12 Ab [Presence] in Serum | LOINC | TRUE |  | 0.754 | 14,500 |
| 40759872 | PML Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.753 | 0 |
| 37170240 | Thioguanine mass concentration in plasma | SNOMED | TRUE |  | 0.752 | 0 |
| 3964771 | Titin Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.752 | 0 |
| 648643 | Jo-1 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.752 | 0 |
| 3016761 | CD8+CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.752 | 2,960 |
| 40759836 | Histone Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.751 | 0 |
| 3001694 | CD3+CD4+ (T4 helper) cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.751 | 38,810 |
| 3038211 | CD3+CD8+ (T8 suppressor) cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.750 | 10,690 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.750 | 0 |
| 3004607 | ABO and Rh group [Type] in Blood from Donor | LOINC | TRUE |  | 0.750 | 255,940 |
| 44804921 | Thioguanine measurement | SNOMED | TRUE |  | 0.749 | 0 |
| 3000437 | ABO and Rh group [Type] in Blood from Blood product unit | LOINC | TRUE |  | 0.749 | 11,700 |
| 3002234 | CD8+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.748 | 3,720 |
| 3012292 | CD4+CD29+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.747 | 0 |
| 647285 | Jo-1 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.745 | 0 |
| 3015789 | Blood group antigens present [Identifier] in Blood | LOINC | TRUE |  | 0.742 | 3,460 |
| 3028167 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.741 | 1,335,590 |
| 37173434 | 6-Methylmercaptopurine/6-thioguanine molar concentration ratio in red blood cells | SNOMED | TRUE |  | 0.733 | 0 |
| 3045702 | Viable cells/cells in Blood | LOINC | TRUE | % | 0.682 | 31,560 |
| 647343 | Viable cells.CD34/Cells in Specimen | LOINC | FALSE |  | 0.662 | 0 |
| 3045749 | Viable cells/cells in Bone marrow | LOINC | TRUE | % | 0.643 | 0 |
| 3033596 | Euploid+Aneuploid cells population 1/cells in Specimen | LOINC | TRUE | % | 0.641 | 0 |
| 3028699 | XXX cells/cells in Specimen | LOINC | TRUE | % | 0.621 | 14,990 |
| 3034134 | Euploid+Aneuploid cells population 2/cells in Specimen | LOINC | TRUE | % | 0.615 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 877 | -lab-läh |  |  | 167 | 153 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 878 | -tb-lh |  |  | 292 | 144 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 879 | 7-acl |  |  | 143 | 55 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cardiolipin Ab in Serum |
| 880 | acl |  |  | 217 | 16 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cardiolipin Ab in Serum |
| 881 | alfa1-glob | g/l | g/l | 2875 | 728 | 90% | name+unit+values | 0 | [1.3, 1.4, 1.5, 1.6, 1.8, 1.9, 2.2, 2.7, 3.1] | AF[1,2] AM[1,2] | N[29];A[516] |  |  |  |  |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 882 | alfa1-glob |  |  | 317 | 112 | 10% | name | 100 |  | AF[1,2] AM[1,2] | A[50] |  |  |  |  |  | Alpha 1 globulin in Serum or Plasma by Electrophoresis |
| 883 | alfa2-glob | g/l | g/l | 2875 | 727 | 90% | name+unit+values | 0 | [5.5, 6, 6.3, 6.6, 6.9, 7.2, 7.6, 8.1, 8.8] | AF[5,7] AM[5,7] | N[18];A[1194] |  |  |  |  |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 884 | alfa2-glob |  |  | 317 | 112 | 10% | name | 100 |  | AF[5,7] AM[5,7] | A[182] |  |  |  |  |  | Alpha 2 globulin in Serum or Plasma by Electrophoresis |
| 885 | b-6-tgn | pmol/02ml | pmol/02ml | 369 | 251 | 25% | name+unit+values | 0 | [77, 102, 129, 148, 176, 201, 226, 271, 363] |  |  |  |  |  | Blood |  | 6-Thioguanine nucleotide [Moles/volume] in Blood |
| 886 | b-6-tgn | umol/l | umol/l | 116 | 83 | 8% | name+unit+values | 0 | [1.5, 2, 2.5, 2.7, 3, 3.2, 3.8, 4.4, 6.1] |  | A[9] |  |  |  | Blood |  | 6-Thioguanine nucleotide [Moles/volume] in Blood |
| 887 | b-6-tgn |  |  | 967 | 554 | 67% | name+values | 23.68 | [79, 110, 130, 157, 182, 211, 242, 289, 386] |  | N[317] | BELOW 6% |  |  | Blood |  | 6-Thioguanine nucleotide [Moles/volume] in Blood |
| 888 | b-t-cd3 | e6/l | e6/l | 1195 | 616 | 28% | name+unit+values | 0 | [368, 548, 733, 932, 1096, 1271, 1486, 1753, 2255] | AF[742,2750] AM[742,2750] MM[742,2750] | A[422] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 889 | b-t-cd3 | e9/l | e9/l | 2800 | 1226 | 65% | name+unit+values | 0.07 | [0.43, 0.68, 0.87, 1.06, 1.26, 1.47, 1.71, 2.04, 2.61] | AF[0.7,2.1] | N[750];A[377];L[122];H[63] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 890 | b-t-cd3 |  |  | 304 | 232 | 7% | name | 82.24 |  | AF[742,2750] AM[742,2750] | N[8];A[50] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 891 | beta1-glob | g/l | g/l | 2866 | 719 | 90% | name+unit+values | 0 | [3.4, 3.7, 3.8, 4, 4.2, 4.3, 4.5, 4.8, 5.1] | AF[4,6] AM[4,6] | N[26];A[912] |  |  |  |  |  | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 892 | beta1-glob |  |  | 317 | 112 | 10% | name | 100 |  | AF[4,6] AM[4,6] | A[88] |  |  |  |  |  | Beta 1 globulin in Serum or Plasma by Electrophoresis |
| 893 | beta2-glob | g/l | g/l | 2874 | 727 | 90% | name+unit+values | 0 | [1.7, 1.9, 2, 2.1, 2.3, 2.5, 2.7, 3.1, 3.8] | AF[1,3] AM[1,3] | N[28];A[479] |  |  |  |  |  | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 894 | beta2-glob |  |  | 317 | 112 | 10% | name | 100 |  | AF[1,3] AM[1,3] | A[51] |  |  |  |  |  | Beta 2 globulin in Serum or Plasma by Electrophoresis |
| 895 | c-anca |  |  | 204 | 165 | 97% | name | 100 |  |  | A[17] | BELOW 87% |  | Neutrofiilien sytoplasma-antigeeni, vasta-aineet |  |  | Neutrophil cytoplasmic Ab.cytoplasmic [Titer] in Serum |
| 896 | e-vr-ty2 |  |  | 113 | 111 | 100% | name | 100 |  |  | N[36] |  |  |  | Erythrocyte |  | Blood group [Type] in Blood |
| 897 | gamma-glob | g/l | g/l | 2898 | 745 | 90% | name+unit+values | 0 | [2.5, 3.5, 4.8, 6.3, 7.6, 8.9, 10.5, 13, 17.9] | AF[5,11] AM[5,11] | N[29];A[1732] |  |  |  |  |  | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 898 | gamma-glob |  |  | 317 | 112 | 10% | name | 100 |  | AF[5,11] AM[5,11] | A[168] |  |  |  |  |  | Gamma globulin in Serum or Plasma by Electrophoresis |
| 899 | jo-1-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Histidyl tRNA synthetase [Jo-1] Ab [Presence] in Serum by Immunoblot |
| 900 | ks-viabil |  |  | 220 | 190 | 100% | name | 100 |  |  | N[77] |  |  |  |  |  | Cells.viable/Cells.total in Specimen |
| 901 | ku-ab(ib) |  |  | 419 | 384 | 100% | name | 100 |  |  | N[52] |  |  |  |  |  | Ku Ab [Presence] in Serum by Immunoblot |
| 902 | la-cd34 | e6/kg | e6/kg | 156 | 72 | 27% | name+unit+values | 0 | [0.6, 0.9, 1.2, 1.4, 1.7, 2.1, 2.5, 3.4, 4.9] |  |  |  |  |  |  |  | CD34 cells [#/mass] in Leukapheresis product |
| 903 | la-cd34 | e9/l | e9/l | 412 | 304 | 73% | name+unit+values | 0 | [0.352, 0.494, 0.662, 0.816, 1.025, 1.258, 1.498, 2.03, 2.978] |  | N[148] |  |  |  |  |  | CD34 cells [#/volume] in Leukapheresis product |
| 904 | la-cd34-ks |  |  | 414 | 305 | 100% | name | 100 |  |  | N[148] |  |  |  |  |  | CD34 cells in Leukapheresis product |
| 905 | la-cd34-os | % | % | 412 | 304 | 100% | name+unit+values | 0 | [0.22, 0.3, 0.39, 0.49, 0.59, 0.7, 0.87, 1.17, 1.75] |  | N[148] |  |  |  |  |  | CD34 cells/Leukocytes in Leukapheresis product |
| 906 | la-t-cd3 | e9/l | e9/l | 167 | 135 | 100% | name+unit+values | 0 | [27.67, 34.96, 38.43, 42.18, 45.58, 48.74, 51.18, 56.11, 60.55] |  | N[68] |  |  |  |  |  | CD3 cells [#/volume] in Leukapheresis product |
| 907 | la-t-cd4 | e9/l | e9/l | 167 | 135 | 100% | name+unit+values | 0 | [15.35, 18.56, 20.97, 23.41, 26.15, 28.6, 30.72, 33.81, 37.07] |  | N[68] |  |  | Lymfosyytit, T-auttajasolujen osuus |  |  | CD4 cells [#/volume] in Leukapheresis product |
| 908 | la-t-cd8 | e9/l | e9/l | 167 | 135 | 100% | name+unit+values | 0 | [10.77, 13.29, 14.59, 15.5, 16.78, 17.92, 19.4, 22.17, 25.95] |  | N[68] |  |  | Lymfosyytit, T-estäjäsolujen osuus |  |  | CD8 cells [#/volume] in Leukapheresis product |
| 909 | ly-t-cd3 | % | % | 4056 | 1868 | 94% | name+unit+values | 0 | [56, 65, 70, 74, 78, 81, 84, 88, 92] | AF[56,86] AM[56,86] MM[56,86] | N[746];A[804];L[36];H[149] |  |  |  | Lymphocyte |  | CD3 cells/Lymphocytes in Blood |
| 910 | ly-t-cd3 |  |  | 264 | 199 | 6% | name | 100 |  | AF[56,86] AM[56,86] | N[9];A[72] |  |  |  | Lymphocyte |  | CD3 cells/Lymphocytes in Blood |
| 911 | ly-t-cd4/8 | ratio | ratio | 1838 | 797 | 89% | name+unit+values | 0 | [0.5, 0.8, 1.1, 1.3, 1.5, 1.8, 2.1, 2.6, 3.6] | AF[0.6,2.8] AM[0.6,2.8] MM[0.6,2.8] | A[518];L[13] |  |  |  | Lymphocyte |  | CD4 cells/CD8 cells [# Ratio] in Blood |
| 912 | ly-t-cd4/8 |  |  | 224 | 162 | 11% | name | 100 |  | AF[0.6,2.8] AM[0.6,2.8] | A[61] |  |  |  | Lymphocyte |  | CD4 cells/CD8 cells [# Ratio] in Blood |
| 913 | mb-hb | g/l | g/l | 3102 | 268 | 97% | name+unit+values | 0 | [90, 95, 100, 104, 107, 110, 114, 119, 127] |  | N[82];L[510] |  |  | Hemoglobiini; Hemoglobiini, kokonais |  |  | Hemoglobin [Mass/volume] in Blood |
| 914 | mb-hb |  |  | 105 | 31 | 3% | name | 100 |  |  |  |  |  | Hemoglobiini; Hemoglobiini, kokonais |  |  | Hemoglobin [Mass/volume] in Blood |
| 915 | oma-b-hb | g/l | g/l | 614 | 435 | 68% | name+unit+values | 0 | [91, 102, 112, 117, 123, 128, 133, 139, 147] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 916 | oma-b-hb |  |  | 285 | 190 | 32% | name+values | 5.96 | [96, 111, 118, 122, 124, 128, 134, 139, 148] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 917 | pl-12-ab(ib) |  |  | 270 | 258 | 100% | name | 100 |  |  | N[26] |  |  |  | Placenta |  | Alanyl tRNA synthetase [PL-12] Ab [Presence] in Serum by Immunoblot |
| 918 | pl-7-ab(ib) |  |  | 270 | 258 | 100% | name | 100 |  |  | N[26] | NEG 95% |  |  | Placenta |  | Threonyl tRNA synthetase [PL-7] Ab [Presence] in Serum by Immunoblot |
| 919 | s-c-anca | titre | titre | 307 | 143 | 3% | name+unit+values | 0 | [20, 20, 40, 40, 80, 160, 160, 160, 320] | AF[0,20] AM[0,20] | A[259] |  |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic [Titer] in Serum |
| 920 | s-c-anca |  |  | 9249 | 7627 | 97% | name | 99.68 |  | AF[0,20] AM[0,20] MF[0,20] | N[75];A[35] | NEG 16%, ABOVE <1%, BELOW 38% |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic [Titer] in Serum |
| 921 | s-c-ancab |  |  | 342 | 327 | 100% | name | 100 |  |  | N[13] | NEG 67% |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic in Serum |
| 922 | s-c-ancif | titre | titre | 186 | 139 | 4% | name+unit+values | 0 | [20, 50, 50, 50, 50, 200, 200, 200, 1280] | AF[,20] AM[,20] | A[124];H[25] |  |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic [Titer] in Serum by Immunofluorescence |
| 923 | s-c-ancif |  |  | 4710 | 3901 | 96% | name | 99.81 |  | AF[,20] AM[,20] MF[,20] MM[,20] | N[1608];A[13];H[7] | ABOVE <1%, BELOW 99% |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic [Titer] in Serum by Immunofluorescence |
| 924 | s-kb-lop |  |  | 192 | 190 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 925 | s-p-ancab |  |  | 235 | 222 | 88% | name | 100 |  |  | N[12] | POS 11%, NEG 46%, BELOW 39% |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear in Serum |
| 926 | s-ssa-52 | u/ml | u/ml | 332 | 239 | 8% | name+unit+values | 0 | [1.3, 3, 4, 7, 14, 26, 62, 96, 150] |  | A[199] |  |  |  | Serum |  | Sjogrens syndrome-A 52kD Ab [Units/volume] in Serum |
| 927 | s-ssa-52 |  |  | 3785 | 3160 | 92% | name | 99.71 |  | AF[0,7] AM[0,7] | A[195] | ABOVE 5%, BELOW 21% |  |  | Serum |  | Sjogrens syndrome-A 52kD Ab [Units/volume] in Serum |
| 928 | s-ssa-60 | u/ml | u/ml | 201 | 145 | 5% | name+unit+values | 0 | [2, 6, 12, 25, 48, 85, 103, 138, 173] |  | A[153] |  |  |  | Serum |  | Sjogrens syndrome-A 60kD Ab [Units/volume] in Serum |
| 929 | s-ssa-60 |  |  | 3897 | 3240 | 95% | name | 99.74 |  | AF[0,7] AM[0,7] | A[237] | ABOVE 6%, BELOW 23% |  |  | Serum |  | Sjogrens syndrome-A 60kD Ab [Units/volume] in Serum |
| 930 | s-w-h:b | titre | titre | 338 | 318 | 31% | name+unit+values | 0 | [160, 160, 320, 320, 320, 320, 640, 640, 2500] | AF[,320] AM[,320] | N[14];A[110];H[23] |  |  |  | Serum |  | Salmonella paratyphi B H Ab [Titer] in Serum by Agglutination |
| 931 | s-w-h:b |  |  | 761 | 726 | 69% | name | 95.8 |  | AF[,320] AM[,320] | N[179];H[14] | BELOW 92% |  |  | Serum |  | Salmonella paratyphi B H Ab [Titer] in Serum by Agglutination |
| 932 | s-w-h:d | titre | titre | 161 | 144 | 15% | name+unit+values | 0 | [160, 160, 320, 320, 320, 640, 640, 1280, 2500] | AF[,320] | A[56];H[12] |  |  |  | Serum |  | Salmonella typhi H Ab [Titer] in Serum by Agglutination |
| 933 | s-w-h:d |  |  | 938 | 891 | 85% | name | 97.76 |  | AF[,320] AM[,320] | N[197];A[6] | BELOW 95% |  |  | Serum |  | Salmonella typhi H Ab [Titer] in Serum by Agglutination |
| 934 | s-w-h:g.m | titre | titre | 121 | 113 | 11% | name+unit+values | 0 | [160, 160, 160, 320, 320, 320, 640, 640, 1280] | AF[,320] | N[7];A[36];H[9] |  |  |  | Serum |  | Salmonella enteritidis H Ab [Titer] in Serum by Agglutination |
| 935 | s-w-h:g.m |  |  | 978 | 920 | 89% | name | 98.16 |  | AF[,320] AM[,320] | N[192] | BELOW 96% |  |  | Serum |  | Salmonella enteritidis H Ab [Titer] in Serum by Agglutination |
| 936 | s-w-h:i | titre | titre | 243 | 225 | 22% | name+unit+values | 0 | [160, 160, 160, 160, 320, 320, 320, 640, 640] | AF[,320] AM[,320] | N[15];A[42];H[17] |  |  |  | Serum |  | Salmonella typhimurium H Ab [Titer] in Serum by Agglutination |
| 937 | s-w-h:i |  |  | 856 | 811 | 78% | name | 97.78 |  | AF[,320] AM[,320] | N[177] | BELOW 95% |  |  | Serum |  | Salmonella typhimurium H Ab [Titer] in Serum by Agglutination |
| 938 | sm-b-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  | Smith extractable nuclear B Ab [Presence] in Serum by Immunoblot |
| 939 | sm-d-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  | Smith extractable nuclear D Ab [Presence] in Serum by Immunoblot |
| 940 | so-t-cd3 | % | % | 167 | 135 | 100% | name+unit+values | 0 | [17.2, 20, 21.9, 23.5, 24.8, 27.5, 29.2, 32.4, 48.5] |  | N[68] |  |  |  |  |  | CD3 cells/Leukocytes in Blood |
| 941 | so-t-cd4 | % | % | 167 | 135 | 100% | name+unit+values | 0 | [9.4, 11.1, 12.3, 13.3, 14.7, 16, 17.2, 19.5, 23.2] |  | N[68] |  |  | Lymfosyytit, T-auttajasolujen osuus |  |  | CD4 cells/Leukocytes in Blood |
| 942 | so-t-cd8 | % | % | 167 | 135 | 100% | name+unit+values | 0 | [6.1, 7, 7.9, 8.5, 9.6, 10.6, 12.1, 13.9, 19.9] |  | N[68] |  |  | Lymfosyytit, T-estäjäsolujen osuus |  |  | CD8 cells/Leukocytes in Blood |
| 943 | ss-a-52-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | POS 8%, NEG 92% |  |  |  |  | Sjogrens syndrome-A 52kD Ab [Presence] in Serum by Immunoblot |
| 944 | ss-a-60-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | POS 5%, NEG 95% |  |  |  |  | Sjogrens syndrome-A 60kD Ab [Presence] in Serum by Immunoblot |
| 945 | ss-b-ib |  |  | 105 | 101 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sjogrens syndrome-B Ab [Presence] in Serum by Immunoblot |
| 946 | ts-vgh-ml |  |  | 309 | 293 | 100% | name | 100 |  |  | N[75] |  |  |  | Tissue |  |  |
| 947 | u.-bil-o |  |  | 189 | 185 | 100% | name | 100 |  |  |  | POS 21%, NEG 79% |  |  |  | Qualitative test (also semi-quantitative) | Bilirubin [Presence] in Urine |
| 948 | v-hb |  |  | 253 | 142 | 100% | name+values | 17 | [109, 119, 126, 133, 136, 143, 150, 156, 163] |  |  |  |  | Hemoglobiini; Hemoglobiini, kokonais |  |  | Hemoglobin [Mass/volume] in Venous blood |
| 949 | v-hct |  |  | 258 | 144 | 100% | name+values | 1.16 | [0.33, 0.36, 0.38, 0.4, 0.41, 0.42, 0.45, 0.46, 0.49] |  |  |  |  |  |  |  | Hematocrit [Volume Fraction] in Venous blood |
| 950 | v-ica |  |  | 294 | 171 | 100% | name+values | 0.68 | [1.08, 1.12, 1.15, 1.17, 1.19, 1.2, 1.22, 1.24, 1.27] |  | N[294] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Venous blood |
| 951 | v-na |  |  | 265 | 149 | 100% | name+values | 0.75 | [130, 134, 136, 138, 138, 139, 140, 141, 142] |  | N[265] |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Venous blood |
| 952 | vagicul |  |  | 122 | 78 | 100% | name | 100 |  |  | N[122] |  |  |  |  |  | Microorganism identified in Vaginal fluid by Culture |

