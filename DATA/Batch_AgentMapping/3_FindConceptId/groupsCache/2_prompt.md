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
  - **A code that tests for several analytes or pathogens at once is a panel, not its first one.** When the name or `LongName` joins them (`ja`, `+`, or an abbreviation built from several, such as a respiratory test for influenza A and B and SARS-CoV-2), take the panel that covers all of them; mapping it to one of them silently drops the others.
  - **A row with no unit and no values of a bundle code is the order, not a value.** The same `TEST_NAME` often also arrives with a unit and numbers (a component reported under the panel's code); that does not make the empty row a component. If the code orders a bundle, answer the panel for the row with no unit and no values, whatever its other rows are.
  - **The cells of a body fluid** (`Li-`, `Pf-`, `Sy-`, `As-`, `Pd-Solut`: *solut*, cells) are counted and classified together; for the row with no unit and no values, take the fluid's `Cell count panel` when the candidates offer one, not `Cells [#/volume]`.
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
Here is group 2.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 1,860,420 |
| 3015322 | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,246,980 |
| 3005229 | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,244,770 |
| 3043723 | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 486,640 |
| 3043747 | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 489,520 |
| 3021119 | Calcium.ionized [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 5,502,240 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 255,264,390 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 1.000 | 361,155,380 |
| 3023465 | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,355,980 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 1.000 | 3,403,090 |
| 3046681 | Beta 2 globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.955 | 0 |
| 3044331 | Calcium.ionized [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.937 | 2,055,570 |
| 3048816 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Blood | LOINC | TRUE | mmol/L | 0.937 | 10,440 |
| 3048248 | Gamma 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.933 | 0 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.933 | 0 |
| 3036426 | Calcium.ionized [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.927 | 24,992,550 |
| 3035279 | Calcium.ionized [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.922 | 544,330 |
| 1091762 | Alpha 1 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.922 | 0 |
| 3033705 | Calcium.ionized [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.921 | 349,580 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.921 | 1,936,440 |
| 1092292 | Alpha 2 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.919 | 0 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.917 | 153,493,630 |
| 3030664 | Beta 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 12,710 |
| 3044821 | Beta 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 146,840 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 1,283,810 |
| 3020192 | Gamma globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.914 | 163,820 |
| 1988791 | Gamma globulin [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.912 | 0 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.911 | 1,440,160 |
| 3029431 | Calcium.ionized [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.911 | 0 |
| 3030947 | Beta 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.910 | 99,000 |
| 3028602 | Gamma globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.910 | 53,670 |
| 40757485 | Beta 2 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.908 | 6,790 |
| 40757484 | Beta 1 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.907 | 1,400 |
| 3008512 | Albumin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.907 | 111,620 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 143,776,910 |
| 3000516 | Gamma globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.904 | 0 |
| 3012633 | Alpha 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.903 | 270,020 |
| 3022361 | Alpha 1 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.903 | 21,130 |
| 3045286 | Beta globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.902 | 0 |
| 3045561 | Albumin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.899 | 0 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.896 | 1,963,280 |
| 3037039 | Alpha 2 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.895 | 15,160 |
| 3030972 | Beta 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.895 | 99,000 |
| 43055428 | Alpha 1 globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.894 | 49,490 |
| 3010043 | Alpha 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.893 | 146,640 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 1,335,220 |
| 3041671 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Venous blood | LOINC | TRUE | mmol/L | 0.892 | 0 |
| 40757498 | Calcium.ionized [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.891 | 0 |
| 1988608 | Beta 2 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.890 | 0 |
| 1988171 | Alpha 1 antitrypsin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.889 | 0 |
| 1989002 | Beta 1 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.888 | 0 |
| 40759043 | IgG [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3002590 | Prealbumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.888 | 8,740 |
| 3032917 | Immature eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 3,885,950 |
| 43055424 | Alpha 2 globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.886 | 49,490 |
| 43055432 | Albumin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.886 | 49,490 |
| 3018997 | Alpha 1 globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.886 | 0 |
| 3024800 | Alpha 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.885 | 455,340 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 3006330 | Alpha 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.881 | 433,330 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 3046948 | Albumin/Globulin [Mass Ratio] in Serum or Plasma by Electrophoresis | LOINC | TRUE | 1 | 0.878 | 99,050 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 3000939 | Alpha 2 globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.876 | 0 |
| 3030511 | Albumin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.874 | 0 |
| 44787047 | Eosinophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.871 | 0 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.870 | 0 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.869 | 246,772,240 |
| 3009581 | Albumin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.868 | 0 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.861 | 375,926,800 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3046299 | Protein.monoclonal [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.848 | 952,780 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 5,898,250 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.847 | 25,700 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.847 | 0 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.846 | 252,239,060 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.839 | 11,134,140 |
| 3032072 | Eosinophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.836 | 1,110 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.834 | 0 |
| 40759046 | IgM [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.821 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.818 | 18,125,380 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.810 | 39,847,170 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.806 | 1,537,530 |
| 3045398 | Protein.monoclonal [Units/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.803 | 1,530 |
| 3038908 | pH of Blood product unit | LOINC | TRUE | [pH] | 0.801 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.799 | 682,320 |
| 3018672 | pH of Body fluid | LOINC | TRUE | [pH] | 0.788 | 3,876,790 |
| 3046859 | Protein.monoclonal/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.786 | 83,190 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 0.779 | 28,990,570 |
| 3039818 | Protein.monoclonal [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.771 | 20,630 |
| 1176181 | Protein electrophoresis and M protein isotype panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 3029379 | Protein.monoclonal band 4 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.768 | 0 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.761 | 59,584,140 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.759 | 0 |
| 3018418 | pH of Serum or Plasma | LOINC | TRUE | [pH] | 0.754 | 2,714,570 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.754 | 409,190 |
| 3030091 | pH of Blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.749 | 2,047,740 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.721 | 2,795,540 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 54 | 10081 | mmol/l | mmol/l | 240 | 48 | 100% | name+unit | 0 |  |  | A[111] |  |  |  |  |  |  |
| 55 | 10299 | mmol/l | mmol/l | 25390 | 6491 | 99% | name+unit+values | 0 | [1.14, 1.19, 1.21, 1.24, 1.25, 1.27, 1.29, 1.31, 1.35] | AF[1.2,1.33] AM[1.2,1.33] MF[1.2,1.33] | A[8918] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Blood |
| 56 | 10299 |  |  | 159 | 148 | 1% | name | 100 |  | AF[1.2,1.33] AM[1.2,1.33] |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Blood |
| 57 | 10503 | mmol/l | mmol/l | 176 | 149 | 100% | name+unit+values | 0 | [2.4, 3.1, 4.4, 5.5, 6.8, 8.1, 9.2, 11.3, 14.2] |  |  |  |  |  |  |  |  |
| 58 | 10900 |  |  | 1521 | 1097 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 59 | 11086 | % | % | 802 | 262 | 99% | name+unit+values | 0 | [12.4, 12.7, 12.9, 13.1, 13.4, 13.8, 14.3, 15.3, 17] | AF[,15] AM[,14] | N[794];A[8] |  |  |  |  |  | Erythrocyte distribution width [Ratio] |
| 60 | 11090 |  |  | 115 | 105 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 61 | 11092 |  |  | 169 | 89 | 81% | name | 100 |  |  |  |  |  |  |  |  |  |
| 62 | 11253 |  |  | 199 | 196 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 63 | 11308 | nmol/l | nmol/l | 246 | 184 | 76% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.2, 0.3] |  |  |  |  |  |  |  |  |
| 64 | 11505 |  |  | 323 | 285 | 100% | name | 100 |  |  |  | NEG 3% |  |  |  |  |  |
| 65 | 11554 |  |  | 25524 | 6501 | 100% | name+values | 0.54 | [7.36, 7.38, 7.39, 7.41, 7.42, 7.43, 7.44, 7.46, 7.48] |  |  |  |  |  |  |  | pH of Blood |
| 66 | 11564 | mmol/l | mmol/l | 22675 | 5845 | 99% | name+unit+values | 0 | [1.12, 1.18, 1.21, 1.23, 1.24, 1.26, 1.28, 1.31, 1.35] |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Blood |
| 67 | 11564 |  |  | 136 | 127 | 1% | name | 100 |  |  |  |  |  |  |  |  |  |
| 68 | 11615 | ug/l | ug/l | 1551 | 69 | 97% | name+unit+values | 0 | [61, 74, 86, 101, 118, 137.9, 160, 195, 248.5] |  |  |  |  |  |  |  |  |
| 69 | 11616 | ug/l | ug/l | 3186 | 112 | 99% | name+unit+values | 0 | [5.2, 6.1, 6.7, 7.4, 8, 8.7, 9.6, 10.7, 12.6] |  |  |  |  |  |  |  |  |
| 70 | 11624 |  |  | 163 | 163 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 71 | 11659 | ug/l | ug/l | 974 | 254 | 94% | name+unit+values | 0 | [0.1, 0.16, 0.24, 0.36, 0.55, 0.82, 1.57, 3.19, 9.43] |  | A[863] |  |  |  |  |  |  |
| 72 | 11663 | umol/l | umol/l | 294 | 219 | 37% | name+unit+values | 0 | [0.05, 0.09, 0.13, 0.2, 0.29, 0.45, 0.64, 0.98, 1.54] |  | A[147] |  |  |  |  |  |  |
| 73 | 11663 |  |  | 507 | 353 | 63% | name | 100 |  |  |  | BELOW 97% |  |  |  |  |  |
| 74 | 11664 |  |  | 764 | 727 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 75 | 11751 |  |  | 143 | 134 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 76 | 11752 |  |  | 143 | 135 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 77 | 11753 |  |  | 143 | 134 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 78 | 11784 | nmol/l | nmol/l | 211 | 181 | 95% | name+unit+values | 0 | [0.2, 0.3, 0.3, 0.4, 0.5, 0.6, 0.7, 1, 3] |  | A[161] |  |  |  |  |  |  |
| 79 | 14021 |  |  | 203 | 176 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 80 | 14025 | mg/l | mg/l | 110 | 51 | 100% | name+unit | 3.64 |  |  |  |  |  |  |  |  |  |
| 81 | 14078 | ug/l | ug/l | 113 | 31 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  |  |
| 82 | 14125 | e9/l | e9/l | 164 | 95 | 100% | name+unit+values | 0 | [2.22, 5.4, 10.4, 15.26, 19.37, 24.24, 29.03, 38.85, 59.88] |  | A[139] |  |  |  |  |  |  |
| 83 | 14175 | ug/l | ug/l | 116 | 7 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  |  |
| 84 | 14228 |  |  | 256 | 140 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 85 | 14272 | e9/l | e9/l | 84724 | 9616 | 100% | name+unit+values | 0 | [1.08, 1.73, 2.24, 2.73, 3.24, 3.83, 4.61, 5.76, 8.02] | AF[1.5,6.7] AM[1.5,6.7] | A[25759] |  |  |  |  |  | Neutrophils [#/volume] in Blood |
| 86 | 14272 |  |  | 317 | 221 | 0% | name | 100 |  | AF[1.5,6.7] AM[1.5,6.7] | A[13] |  |  |  |  |  | Neutrophils [#/volume] in Blood |
| 87 | 14273 | e9/l | e9/l | 681 | 511 | 91% | name+unit+values | 0 | [0.07, 0.11, 0.15, 0.17, 0.22, 0.26, 0.34, 0.46, 0.66] |  | A[157] |  |  |  |  |  | Eosinophils [#/volume] in Blood |
| 88 | 14286 | ng/l | ng/l | 219 | 213 | 100% | name+unit+values | 0 | [3823, 5303, 6056, 6866, 7531, 8384, 9368, 10070, 12390] |  |  |  |  |  |  |  |  |
| 89 | 14288 |  |  | 202 | 182 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 90 | 14346 | g/l | g/l | 3889 | 1671 | 100% | name+unit+values | 0 | [35.3, 38.3, 40.1, 41.4, 42.6, 43.6, 44.6, 45.8, 47.5] | AF[41.9,53.5] AM[41.9,53.5] | A[1630] |  |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 91 | 14347 | g/l | g/l | 3883 | 1667 | 99% | name+unit+values | 0 | [1.3, 1.5, 1.6, 1.6, 1.7, 1.8, 1.9, 2.1, 2.5] | AF[1,2.1] AM[1,2.1] | A[629] |  |  |  |  |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 92 | 14348 | g/l | g/l | 3880 | 1670 | 99% | name+unit+values | 0 | [5.5, 5.9, 6.3, 6.6, 6.8, 7.2, 7.5, 7.9, 8.7] | AF[5.1,8.1] AM[5.1,8.1] | A[790] |  |  |  |  |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 93 | 14349 | g/l | g/l | 3880 | 1669 | 99% | name+unit+values | 0 | [3.6, 3.8, 4, 4.2, 4.4, 4.5, 4.7, 5, 5.3] | AF[3.8,5.8] AM[3.8,5.8] | A[730] |  |  |  |  |  | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 94 | 14350 | g/l | g/l | 3880 | 1669 | 99% | name+unit+values | 0 | [1.8, 2.1, 2.2, 2.4, 2.6, 2.8, 3.1, 3.6, 4.8] | AF[0.9,3.4] AM[0.9,3.4] | A[826] |  |  |  |  |  | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 95 | 14351 | g/l | g/l | 3880 | 1669 | 99% | name+unit+values | 0 | [3.5, 5, 6.2, 7.1, 8, 8.9, 10.2, 12, 16.5] | AF[4.7,12.2] AM[4.7,12.2] | A[1407] |  |  |  |  |  | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 96 | 14352 | g/l | g/l | 3664 | 1529 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1.9, 4.3, 7.7, 14.5] | AF[,0] AM[,0] | A[1462] |  |  |  |  |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 97 | 14353 | g/l | g/l | 627 | 391 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | A[38] |  |  |  |  |  |  |
| 98 | 14354 | g/l | g/l | 524 | 362 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  |  |  |  |
| 99 | 14355 | g/l | g/l | 216 | 177 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  |  |  |  |
| 100 | 14401 | ug/l | ug/l | 111 | 55 | 100% | name+unit | 0 |  |  | A[15] |  |  |  |  |  |  |
| 101 | 14416 |  |  | 103 | 90 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 102 | 14584 |  |  | 108 | 106 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 103 | 14585 |  |  | 202 | 197 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 104 | 14586 |  |  | 202 | 197 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 105 | 14587 |  |  | 202 | 197 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 106 | 14588 |  |  | 201 | 196 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 107 | 14589 |  |  | 202 | 197 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 108 | 14590 |  |  | 202 | 197 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 109 | 14591 |  |  | 202 | 197 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 110 | 14592 |  |  | 202 | 197 | 100% | name | 96.04 |  |  |  |  |  |  |  |  |  |
| 111 | 14593 |  |  | 202 | 197 | 100% | name+values | 28.71 | [11, 11, 11, 11, 15, 137, 1415, 1515, 1520] |  |  |  |  |  |  |  |  |
| 112 | 14594 |  |  | 202 | 197 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 113 | 14595 |  |  | 202 | 197 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 114 | 30431 |  |  | 1294 | 470 | 100% | name | 100 |  |  |  | NEG 10% |  |  |  |  |  |

