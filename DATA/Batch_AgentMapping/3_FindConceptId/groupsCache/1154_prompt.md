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
Here is group 1154.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 1.000 | 10,283,980 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 1.000 | 622,250 |
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 1,860,420 |
| 3015322 | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,246,980 |
| 3005229 | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,244,770 |
| 3043723 | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 486,640 |
| 3043747 | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 489,520 |
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 24,831,800 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 1,240,060 |
| 3023465 | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,355,980 |
| 3026782 | Osmolality of Urine | LOINC | TRUE | mmol/kg | 1.000 | 1,849,520 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 1.000 | 28,990,570 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 1.000 | 1,537,530 |
| 3030467 | Casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 1.000 | 211,150 |
| 3002864 | Erythrocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 1.000 | 4,886,040 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.974 | 211,150 |
| 3046681 | Beta 2 globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.955 | 0 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.943 | 139,050 |
| 3007628 | Bicarbonate [Moles/volume] standard in Venous blood | LOINC | TRUE | mmol/L | 0.938 | 1,034,110 |
| 3014218 | Bicarbonate [Moles/volume] standard in Arterial blood | LOINC | TRUE | mmol/L | 0.937 | 3,062,860 |
| 3048248 | Gamma 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.933 | 0 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.933 | 221,540 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.933 | 0 |
| 3032172 | Bacteria [Presence] in Urine by Automated | LOINC | TRUE |  | 0.925 | 2,897,760 |
| 3029879 | Epithelial cells.squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.925 | 208,750 |
| 3030306 | Epithelial cells.non-squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.925 | 33,740 |
| 1091762 | Alpha 1 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.922 | 0 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.922 | 211,150 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.921 | 1,936,440 |
| 1092292 | Alpha 2 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.919 | 0 |
| 3030664 | Beta 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 12,710 |
| 3044821 | Beta 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 146,840 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.915 | 667,050 |
| 3020192 | Gamma globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.914 | 163,820 |
| 3047166 | Epithelial cells [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.913 | 162,840 |
| 1988791 | Gamma globulin [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.912 | 0 |
| 3045874 | Casts [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.911 | 221,840 |
| 3030947 | Beta 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.910 | 99,000 |
| 3028602 | Gamma globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.910 | 53,670 |
| 40757485 | Beta 2 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.908 | 6,790 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.907 | 220,404,730 |
| 40757484 | Beta 1 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.907 | 1,400 |
| 3008512 | Albumin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.907 | 111,620 |
| 3006576 | Bicarbonate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.904 | 9,677,810 |
| 3000516 | Gamma globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.904 | 0 |
| 3012633 | Alpha 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.903 | 270,020 |
| 3022361 | Alpha 1 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.903 | 21,130 |
| 1091321 | Hemoglobin [Mass/volume] in Venous blood by calculation | LOINC | TRUE | g/L | 0.903 | 0 |
| 3031040 | Bacteria [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.903 | 2,363,030 |
| 3045286 | Beta globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.902 | 0 |
| 1616794 | Bicarbonate [Moles/volume] in Central venous blood | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.900 | 2,559,630 |
| 1002216 | Hemoglobin [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3045561 | Albumin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.899 | 0 |
| 21490721 | Hemoglobin [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 3037039 | Alpha 2 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.895 | 15,160 |
| 3030972 | Beta 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.895 | 99,000 |
| 3018650 | Bicarbonate [Moles/volume] in Venous cord blood | LOINC | TRUE | mmol/L | 0.895 | 105,290 |
| 43055428 | Alpha 1 globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.894 | 49,490 |
| 3010043 | Alpha 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.893 | 146,640 |
| 3025817 | Bicarbonate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.892 | 275,350 |
| 3017809 | Bicarbonate [Moles/volume] in Arterial cord blood | LOINC | TRUE | mmol/L | 0.892 | 584,490 |
| 3048402 | Erythrocytes [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.891 | 1,298,800 |
| 1988608 | Beta 2 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.890 | 0 |
| 3006239 | Hemoglobin [Mass/volume] in Arterial blood by Oximetry | LOINC | TRUE | g/L | 0.890 | 934,310 |
| 1988171 | Alpha 1 antitrypsin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.889 | 0 |
| 46235392 | Hemoglobin [Mass/volume] in Venous blood by Oximetry | LOINC | TRUE | g/L | 0.889 | 97,550 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.888 | 0 |
| 1989002 | Beta 1 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.888 | 0 |
| 40759043 | IgG [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3002590 | Prealbumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.888 | 8,740 |
| 43055424 | Alpha 2 globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.886 | 49,490 |
| 43055432 | Albumin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.886 | 49,490 |
| 3018997 | Alpha 1 globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.886 | 0 |
| 3024800 | Alpha 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.885 | 455,340 |
| 3003159 | Erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.885 | 80,110 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.883 | 409,190 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.881 | 156,950 |
| 3006330 | Alpha 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.881 | 433,330 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.880 | 404,041,080 |
| 3046948 | Albumin/Globulin [Mass Ratio] in Serum or Plasma by Electrophoresis | LOINC | TRUE | 1 | 0.878 | 99,050 |
| 1617100 | Bicarbonate [Moles/volume] standard in Central venous blood | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3000939 | Alpha 2 globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.876 | 0 |
| 3030511 | Albumin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.874 | 0 |
| 1092178 | Bacteria [Presence] in Urine by Computer assisted method | LOINC | TRUE |  | 0.874 | 0 |
| 40760950 | Erythrocytes [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*12/L | 0.872 | 0 |
| 645703 | Hemoglobin [Measurement] in Arterial blood | LOINC | FALSE |  | 0.871 | 0 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.870 | 0 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.869 | 246,772,240 |
| 649284 | Hemoglobin [Measurement] in Venous blood | LOINC | FALSE |  | 0.868 | 0 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.868 | 0 |
| 3009581 | Albumin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.868 | 0 |
| 3028923 | Bacteria [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.868 | 6,735,360 |
| 21491346 | Pathologic casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.867 | 0 |
| 3006147 | Osmolality of 24 hour Urine | LOINC | TRUE | mmol/kg | 0.859 | 10,800 |
| 3015235 | Bicarbonate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.858 | 953,280 |
| 3006538 | Bicarbonate [Moles/volume] standard in Mixed venous blood | LOINC | TRUE | mmol/L | 0.855 | 0 |
| 40758490 | Osmolality of Urine--baseline | LOINC | TRUE | mmol/kg | 0.855 | 0 |
| 3006598 | pH of Arterial cord blood | LOINC | TRUE | [pH] | 0.855 | 1,096,240 |
| 3039904 | Epithelial cells.renal [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.854 | 19,440 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3026820 | Hemoglobin [Mass/volume] in Venous cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 37398646 | Urine osmolality | SNOMED | TRUE |  | 0.851 | 0 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.850 | 545,330 |
| 3041008 | Bicarbonate [Moles/volume] standard in Arterial cord blood | LOINC | TRUE | mmol/L | 0.850 | 0 |
| 3029162 | Epithelial cells.squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.849 | 6,848,910 |
| 3046299 | Protein.monoclonal [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.848 | 952,780 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.848 | 21,201,480 |
| 3040637 | Bicarbonate [Moles/volume] standard in Venous cord blood | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 3051698 | Osmolality of Urine by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.845 | 18,180 |
| 3022670 | pH of Venous cord blood | LOINC | TRUE | [pH] | 0.841 | 114,270 |
| 3041412 | Epithelial cells.non-squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.840 | 186,910 |
| 3030981 | Hyaline casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.840 | 813,770 |
| 4193226 | Osmolality measurement, urine | SNOMED | TRUE |  | 0.834 | 5,086,180 |
| 3035173 | Hydrogen ion [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 3040799 | Casts [Presence] in Urine by Automated | LOINC | TRUE |  | 0.830 | 31,820 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.829 | 534,400 |
| 3041694 | Casts type not specified [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.828 | 0 |
| 36304419 | Bacteria [Presence] in Urine | LOINC | TRUE |  | 0.825 | 560,830 |
| 40759046 | IgM [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.821 | 0 |
| 3029461 | Hemoglobin [Mass/volume] in Arterial cord blood by calculation | LOINC | TRUE | g/L | 0.818 | 5,240 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.818 | 18,540 |
| 1469831 | Hyaline casts [#/volume] in Urine sediment by Automated count | LOINC | TRUE | 10*6/L | 0.817 | 0 |
| 44806434 | pH of umbilical cord arterial blood | SNOMED | TRUE |  | 0.815 | 0 |
| 3041130 | Mixed cellular casts [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.812 | 0 |
| 21491345 | Pathologic casts [#/area] in Urine by Automated count | LOINC | TRUE | /[HPF] | 0.812 | 0 |
| 44806428 | pH of umbilical cord venous blood | SNOMED | TRUE |  | 0.811 | 0 |
| 3040501 | WBC casts [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.811 | 0 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.806 | 3,403,090 |
| 40760486 | Osmolality of 12 hour Urine | LOINC | TRUE | mmol/kg | 0.806 | 0 |
| 3045398 | Protein.monoclonal [Units/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.803 | 1,530 |
| 1092182 | Bacteria [Presence] in Urine sediment by Microscopy | LOINC | TRUE |  | 0.802 | 0 |
| 3028160 | Osmolality of Specimen | LOINC | TRUE | mmol/kg | 0.800 | 30,430 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.796 | 0 |
| 36659836 | Osmolality of Urine from Fetus | LOINC | TRUE | mmol/kg | 0.795 | 0 |
| 4237146 | Osmolality | SNOMED | TRUE |  | 0.792 | 0 |
| 1988166 | Bacteria [Presence] in Body fluid by Automated | LOINC | TRUE |  | 0.790 | 0 |
| 645382 | Bacteria [Measurement] in Urine | LOINC | FALSE |  | 0.787 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.786 | 682,320 |
| 3046859 | Protein.monoclonal/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.786 | 83,190 |
| 1989010 | Bacilliform bacteria [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.782 | 0 |
| 3039818 | Protein.monoclonal [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.771 | 20,630 |
| 1176181 | Protein electrophoresis and M protein isotype panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 3029379 | Protein.monoclonal band 4 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.768 | 0 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.763 | 3,062,840 |
| 606776 | Finding of venous blood pH | SNOMED | TRUE |  | 0.756 | 0 |
| 1469660 | pH of Arterial cord blood by calculation adjusted to eucapnic level | LOINC | TRUE | [pH] | 0.753 | 0 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.743 | 404,160 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6820 | -m-komponentti-1,seerumi,elektroforeesifraktio(g/l) | g/l | g/l | 322 | 68 | 100% | name+unit+values | 0 | [2.2, 3.5, 4.7, 6.9, 8.8, 11.1, 13.3, 15.7, 21.1] |  | A[205] |  |  |  |  |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6821 | aktuaalibikarbonaatti,arteriaverestä,osatutk. | mmol/l | mmol/l | 142 | 74 | 100% | name+unit+values | 0 | [19, 23, 24, 25, 26, 27, 28, 30, 31] |  | A[53] |  |  |  |  |  | Bicarbonate [Moles/volume] in Arterial blood |
| 6822 | aktuaalibikarbonaatti,venaverestä,osatutk. | mmol/l | mmol/l | 115 | 49 | 100% | name+unit | 0 |  |  | A[45] |  |  |  |  |  | Bicarbonate [Moles/volume] in Venous blood |
| 6823 | aktuaalibikarbonaatti,venaverestä,pikatesti | mmol/l | mmol/l | 119 | 95 | 93% | name+unit+values | 0 | [19, 21, 23, 24, 25, 27, 28, 29, 35] |  | A[79] |  |  |  |  |  | Bicarbonate [Moles/volume] in Venous blood |
| 6824 | albumiini,seerumi,elektroforeesifraktio(g/l),osatutk.2522 | g/l | g/l | 202 | 51 | 100% | name+unit | 0 |  |  | A[121] |  |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6825 | alfa1-globuliini,seerumi,elektroforeesifraktio,osatutk.2522 | g/l | g/l | 202 | 51 | 100% | name+unit | 0 |  |  | A[45] |  |  |  |  |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6826 | alfa2-globuliini,seerumi,elektroforeesifraktio,osatutk.2522 | g/l | g/l | 202 | 51 | 100% | name+unit | 0 |  |  | A[48] |  |  |  |  |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6827 | bakteerit,virtsasta,partikkelinlaskijalla,osatutk. |  |  | 353 | 192 | 100% | name | 100 |  |  | A[57] | POS 14%, NEG 83% |  |  |  |  | Bacteria [Presence] in Urine by Automated count |
| 6828 | beta1-globuliini,seerumi,elektroforeesifraktio,osatutk.2522 | g/l | g/l | 202 | 51 | 100% | name+unit | 0 |  |  | A[40] |  |  |  |  |  | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6829 | beta2-globuliini,seerumi,elektroforeesifraktio,osatutk.2522 | g/l | g/l | 202 | 51 | 100% | name+unit | 0 |  |  | A[35] |  |  |  |  |  | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6830 | epiteelisolut,virtsasta,partikkelinlaskijalla,osatutk. | e6/l | e6/l | 343 | 190 | 97% | name+unit+values | 0 | [0.2, 0.4, 0.5, 1, 1.3, 1.9, 2.6, 3.8, 8.7] |  | A[26] |  |  |  |  |  | Epithelial cells [#/volume] in Urine by Automated count |
| 6831 | erytrosyytit,virtsasta,partikkelinlaskijalla,osatutk. | e6/l | e6/l | 342 | 189 | 97% | name+unit+values | 0 | [3.2, 4.3, 5.6, 7, 8.9, 11.2, 15.6, 24.9, 81.6] |  | A[77];H[6] |  |  |  |  |  | Erythrocytes [#/volume] in Urine by Automated count |
| 6832 | gamma-globuliini,seerumi,elektroforeesifraktio,osatutk.2522 | g/l | g/l | 202 | 51 | 100% | name+unit | 0 |  |  | A[101] |  |  |  |  |  | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6833 | happamuusaste,arteriaverestä,osatutk |  |  | 138 | 70 | 100% | name+values | 1.45 | [7.34, 7.39, 7.4, 7.41, 7.42, 7.43, 7.44, 7.45, 7.47] |  | A[34] |  |  |  |  |  | pH of Arterial blood |
| 6834 | happamuusaste,venaverestä,osatutk |  |  | 110 | 48 | 100% | name | 2.73 |  |  | A[32] |  |  |  |  |  | pH of Venous blood |
| 6835 | hemoglobiini,arteriaverestä,osatutk | g/l | g/l | 141 | 73 | 100% | name+unit+values | 0 | [99, 114, 122, 127, 133, 140, 145, 154, 168] |  | A[71] |  |  |  |  |  | Hemoglobin [Mass/volume] in Arterial blood |
| 6836 | hemoglobiini,venaverestä,osatutk | g/l | g/l | 115 | 49 | 100% | name+unit | 0 |  |  | A[66] |  |  |  |  |  | Hemoglobin [Mass/volume] in Venous blood |
| 6837 | lieriöt,virtsasta,partikkelinlaskijalla,osatutk. | e6/l | e6/l | 343 | 190 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.1, 0.1, 0.7] |  | A[20] |  |  |  |  |  | Casts [#/volume] in Urine by Automated count |
| 6838 | osmolaliteetti,virtsasta,partikkelinlaskijalla,osatutk. | mosm/kgh2o | mosm/kgh2o | 343 | 190 | 97% | name+unit+values | 0 | [314, 373, 431, 481, 527, 575, 623, 678, 739] |  | A[30] |  |  |  |  |  | Osmolality of Urine |

