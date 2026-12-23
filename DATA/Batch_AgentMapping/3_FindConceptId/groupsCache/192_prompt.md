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
Here is group 192.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3012516 | Albumin [Mass/volume] in Urine | LOINC | TRUE | g/L | 1.000 | 18,841,060 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 246,772,240 |
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 1,860,420 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,355,120 |
| 3020682 | Albumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 1.000 | 547,330 |
| 3015322 | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,246,980 |
| 3005229 | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,244,770 |
| 3043723 | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 486,640 |
| 3043747 | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 489,520 |
| 3020059 | Calcium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 2,606,180 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,440,160 |
| 3023465 | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,355,980 |
| 3045462 | Protein/Creatinine [Ratio] in Urine | LOINC | TRUE | kg/mol | 1.000 | 225,930 |
| 3034485 | Albumin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.957 | 18,042,310 |
| 3046681 | Beta 2 globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.955 | 0 |
| 3027035 | Albumin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.948 | 136,390 |
| 3004064 | Calcium [Moles/volume] corrected for total protein in Serum or Plasma | LOINC | TRUE | mmol/L | 0.948 | 439,500 |
| 3002812 | Albumin/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*3 | 0.947 | 77,890 |
| 46235897 | Albumin/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | g/mol | 0.946 | 0 |
| 3001582 | Protein/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.943 | 6,359,740 |
| 3027694 | Calcium.ionized [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.940 | 1,648,920 |
| 3015774 | Calcium.ionized [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.934 | 71,120 |
| 3048248 | Gamma 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.933 | 0 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.933 | 0 |
| 3047107 | Calcium [Mass/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mg/L | 0.933 | 734,480 |
| 3016431 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma | LOINC | TRUE | mmol/L | 0.932 | 288,870 |
| 3013784 | Calcium.ionized [Moles/volume] in Serum or Plasma by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.930 | 42,760 |
| 3038404 | Protein/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | kg/mol | 0.930 | 15,480 |
| 649500 | Albumin/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.927 | 0 |
| 3050449 | Albumin [Mass/time] in Urine collected for unspecified duration | LOINC | TRUE |  | 0.923 | 108,160 |
| 3008960 | Albumin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.923 | 25,290 |
| 1091762 | Alpha 1 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.922 | 0 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.921 | 1,936,440 |
| 1092292 | Alpha 2 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.919 | 0 |
| 3000819 | Albumin/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.918 | 137,720 |
| 3030664 | Beta 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 12,710 |
| 3044821 | Beta 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 146,840 |
| 3020192 | Gamma globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.914 | 163,820 |
| 647174 | Calcium.ionized [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.913 | 0 |
| 1988791 | Gamma globulin [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.912 | 0 |
| 3021119 | Calcium.ionized [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.911 | 5,502,240 |
| 3030947 | Beta 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.910 | 99,000 |
| 3028602 | Gamma globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.910 | 53,670 |
| 37173623 | Albumin mass concentration in urine | SNOMED | TRUE |  | 0.909 | 0 |
| 40757485 | Beta 2 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.908 | 6,790 |
| 40757484 | Beta 1 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.907 | 1,400 |
| 3008512 | Albumin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.907 | 111,620 |
| 3000516 | Gamma globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.904 | 0 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 6,801,420 |
| 3012633 | Alpha 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.903 | 270,020 |
| 3022361 | Alpha 1 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.903 | 21,130 |
| 3045286 | Beta globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.902 | 0 |
| 3045561 | Albumin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.899 | 0 |
| 40757478 | Albumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.898 | 613,550 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.898 | 0 |
| 3022826 | Microalbumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.897 | 527,850 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.896 | 535,060 |
| 3037039 | Alpha 2 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.895 | 15,160 |
| 3030972 | Beta 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.895 | 99,000 |
| 3035279 | Calcium.ionized [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.894 | 544,330 |
| 43055428 | Alpha 1 globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.894 | 49,490 |
| 3010043 | Alpha 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.893 | 146,640 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.893 | 0 |
| 3037791 | Protein/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.892 | 161,310 |
| 1988608 | Beta 2 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.890 | 0 |
| 3002000 | Albumin [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.889 | 20,960 |
| 1988171 | Alpha 1 antitrypsin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.889 | 0 |
| 3049461 | Calcium [Moles/volume] corrected for total protein in Blood | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 1989002 | Beta 1 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.888 | 0 |
| 40759043 | IgG [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.888 | 0 |
| 646542 | Albumin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 3002590 | Prealbumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.888 | 8,740 |
| 43055424 | Alpha 2 globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.886 | 49,490 |
| 43055432 | Albumin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.886 | 49,490 |
| 3018997 | Alpha 1 globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.886 | 0 |
| 3024800 | Alpha 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.885 | 455,340 |
| 3015205 | Calcium.ionized [Moles/volume] in Serum or Plasma --5th specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.884 | 0 |
| 3008392 | Creatinine/Protein [Mass Ratio] in Urine | LOINC | TRUE |  | 0.884 | 64,610 |
| 3033268 | Albumin [Mass/time] in Urine collected for unspecified duration --supine | LOINC | TRUE |  | 0.884 | 0 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.884 | 0 |
| 1260115 | Albumin [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | g/L | 0.882 | 0 |
| 3006330 | Alpha 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.881 | 433,330 |
| 3030597 | Calcium [Mass/volume] corrected for total protein in Serum or Plasma | LOINC | TRUE | mg/L | 0.881 | 0 |
| 37173201 | Albumin/creatinine mass concentration ratio in urine | SNOMED | TRUE |  | 0.880 | 0 |
| 3046948 | Albumin/Globulin [Mass Ratio] in Serum or Plasma by Electrophoresis | LOINC | TRUE | 1 | 0.878 | 99,050 |
| 646827 | Protein/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.877 | 0 |
| 36305571 | Albumin goal [Mass/volume] Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 3000939 | Alpha 2 globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.876 | 0 |
| 40763957 | Albumin [Mass/volume] in Urine from Fetus | LOINC | TRUE | mg/L | 0.876 | 0 |
| 3030511 | Albumin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.874 | 0 |
| 3043798 | Albumin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 15,160 |
| 3009581 | Albumin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.868 | 0 |
| 3013523 | Calcium.ionized [Moles/volume] in Serum or Plasma --2nd specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 40763732 | Protein/Creatinine [Mass Ratio] in 12 hour Urine | LOINC | TRUE | /10*3 | 0.864 | 26,180 |
| 3000837 | Albumin/Creatinine [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.863 | 19,700 |
| 4108431 | Albumin/creatinine ratio measurement | SNOMED | TRUE |  | 0.861 | 2,174,500 |
| 37172388 | Albumin mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.861 | 0 |
| 37173249 | Protein/creatinine mass concentration ratio in urine | SNOMED | TRUE |  | 0.861 | 0 |
| 3025313 | Albumin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.861 | 529,700 |
| 3046299 | Protein.monoclonal [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.861 | 952,780 |
| 40763956 | Albumin [Mass/volume] in Serum or Plasma from Fetus | LOINC | TRUE | g/L | 0.859 | 5,520 |
| 3000955 | Protein/Creatinine [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.857 | 110,860 |
| 3038276 | Urea/Creatinine [Ratio] in Urine | LOINC | TRUE | mol/kg | 0.855 | 4,370 |
| 3018097 | Albumin [Mass/time] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/(24.h) | 0.844 | 20,000 |
| 37173399 | Paraprotein mass concentration in serum | SNOMED | TRUE |  | 0.836 | 0 |
| 3036634 | Albumin [Presence] in 24 hour Urine by Electrophoresis | LOINC | TRUE |  | 0.833 | 29,280 |
| 3032782 | Calcium.ionized/Calcium.total corrected for albumin in Serum or Plasma | LOINC | TRUE | % | 0.829 | 0 |
| 40768058 | Magnesium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.820 | 0 |
| 3045398 | Protein.monoclonal [Units/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.812 | 1,530 |
| 3040757 | Calcium [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.804 | 0 |
| 3046859 | Protein.monoclonal/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.799 | 83,190 |
| 37208621 | Calcium substance concentration in serum adjusted for albumin | SNOMED | TRUE |  | 0.798 | 0 |
| 3024291 | Alpha 1 globulin [Presence] in Urine | LOINC | TRUE |  | 0.796 | 24,700 |
| 40759046 | IgM [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.790 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.773 | 0 |
| 40761532 | Microalbumin panel - 24 hour Urine | LOINC | TRUE |  | 0.723 | 6,810 |
| 4017498 | Albumin measurement, urine, quantitative | SNOMED | TRUE |  | 0.715 | 23,903,220 |
| 3032641 | Amino acids panel - Urine | LOINC | TRUE |  | 0.708 | 0 |
| 40757377 | Protein and Glucose panel [Mass/volume] - Body fluid | LOINC | TRUE |  | 0.706 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8387 | -albumiini,seerumi,elektroforeesifraktio(g/l) | g/l | g/l | 1065 | 282 | 99% | name+unit+values | 0 | [31.9, 34.3, 36, 37.2, 38.2, 39.4, 40.8, 42.1, 44.4] |  | N[132];A[427];L[267] |  |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8388 | -alfa-1-globuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1067 | 282 | 100% | name+unit+values | 0 | [1.6, 1.9, 2.4, 2.6, 2.8, 3, 3.2, 3.4, 3.9] |  | N[309];A[142];H[93] |  |  |  |  |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8389 | -alfa-2-globuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1068 | 282 | 100% | name+unit+values | 0 | [5.3, 5.9, 6.2, 6.6, 6.9, 7.3, 7.6, 8.3, 9.3] |  | N[316];A[251];L[29];H[63] |  |  |  |  |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8390 | -beta-1-globuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1069 | 282 | 100% | name+unit+values | 0 | [3.2, 3.5, 3.7, 3.8, 4, 4.1, 4.3, 4.5, 4.8] |  | N[330];A[189];L[69];H[9] |  |  |  |  |  | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8391 | -beta-2-globuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1069 | 282 | 100% | name+unit+values | 0 | [1.9, 2.1, 2.3, 2.5, 2.7, 2.9, 3.1, 3.6, 4.1] |  | N[321];A[97];L[53];H[34] |  |  |  |  |  | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8392 | -gammaglobuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1065 | 282 | 99% | name+unit+values | 0 | [3.1, 3.9, 4.9, 6.2, 7.7, 9, 10.6, 13, 17.9] |  | N[144];A[422];L[194];H[69] |  |  |  |  |  | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8393 | -m-komponentti-1,seerumi,elektroforeesifraktio(g/l) | g/l | g/l | 322 | 68 | 100% | name+unit+values | 0 | [2.2, 3.5, 4.7, 6.9, 8.8, 11.1, 13.3, 15.7, 21.1] |  | A[205] |  |  |  |  |  | Paraprotein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8394 | albumiini(kval) | estimate | estimate | 1812 | 1151 | 89% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[551] |  |  |  |  |  | Albumin [Presence] in Urine |
| 8395 | albumiini(kval) |  |  | 223 | 160 | 11% | name+values | 11.66 | [1, 1, 1, 1, 1, 1, 2, 2, 2] |  | N[68] | POS 88%, NEG 4% |  |  |  |  | Albumin [Presence] in Urine |
| 8396 | albumiini,proteiinifraktio | g/l | g/l | 1286 | 632 | 100% | name+unit+values | 0 | [32, 34.9, 36.9, 38.1, 39.2, 40.1, 41, 42.1, 43.5] |  |  |  |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8397 | albumiini,seerumi,elektroforeesifraktio(g/l),osatutk.2522 | g/l | g/l | 202 | 51 | 100% | name+unit | 0 |  |  | A[121] |  |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8398 | albumiininjakreatiininsuhde(virtsa) | mg/mmol | mg/mmol | 693 | 440 | 60% | name+unit+values | 0 | [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 1, 1.6, 4.1] | AF[0,2.3] AM[0,2.3] | N[591];A[102] |  |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 8399 | albumiininjakreatiininsuhde(virtsa) |  |  | 458 | 323 | 40% | name | 100 |  | AF[0,2.3] AM[0,2.3] | N[458] |  |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 8400 | albumiininjakreatiniininsuh | mg/mmol | mg/mmol | 253 | 198 | 84% | name+unit+values | 0 | [0.9, 1.8, 3.5, 7, 10.8, 20, 44.2, 67.9, 163.3] |  | A[185] |  |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 8401 | albumiininjakreatiniininsuhde | mg/mmol | mg/mmol | 389 | 337 | 33% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.9, 1.3, 2.1, 3.2, 7.1, 34] | AF[0,2.3] AM[0,2.3] | N[209];A[123] |  |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 8402 | albumiininjakreatiniininsuhde |  |  | 797 | 533 | 67% | name | 100 |  | AF[0,2.3] AM[0,2.3] | N[483] | BELOW 26% |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 8403 | albumiininjakreatiniininsuhde,virtsasta |  |  | 218 | 158 | 100% | name+values | 49.54 | [0.4, 0.5, 0.6, 0.8, 1.3, 1.9, 3.3, 6.7, 33.7] | AF[,3] AM[,3] | N[157];A[36] | BELOW 16% |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 8404 | alfa1-globuliini,seerumi,elektroforeesifraktio,osatutk.2522 | g/l | g/l | 202 | 51 | 100% | name+unit | 0 |  |  | A[45] |  |  |  |  |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8405 | alfa2-globuliini,seerumi,elektroforeesifraktio,osatutk.2522 | g/l | g/l | 202 | 51 | 100% | name+unit | 0 |  |  | A[48] |  |  |  |  |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8406 | beta1-globuliini,seerumi,elektroforeesifraktio,osatutk.2522 | g/l | g/l | 202 | 51 | 100% | name+unit | 0 |  |  | A[40] |  |  |  |  |  | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8407 | beta2-globuliini,seerumi,elektroforeesifraktio,osatutk.2522 | g/l | g/l | 202 | 51 | 100% | name+unit | 0 |  |  | A[35] |  |  |  |  |  | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8408 | cu-alb-mi | ug/min | ug/min | 7267 | 3631 | 80% | name+unit+values | 0 | [2, 3, 5, 7, 12, 22, 45.3, 98, 247.6] | AF[,20] AM[,20] | N[789];A[2757];H[234] |  | cU-Albumiini, mikroalbuminuria |  | Collected urine | Micro | Albumin [Mass/time] in Urine |
| 8409 | cu-alb-mi |  |  | 1840 | 1256 | 20% | name | 100 |  | AF[,20] AM[,20] | N[187] | BELOW 62% | cU-Albumiini, mikroalbuminuria |  | Collected urine | Micro | Albumin [Mass/time] in Urine |
| 8410 | fs-kalsium-ioni.aktuaali | mmol/l | mmol/l | 216 | 182 | 87% | name+unit+values | 0 | [1.16, 1.18, 1.19, 1.2, 1.22, 1.23, 1.24, 1.26, 1.3] |  | N[216] |  |  |  | Fasting serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 8411 | gamma-globuliini,seerumi,elektroforeesifraktio,osatutk.2522 | g/l | g/l | 202 | 51 | 100% | name+unit | 0 |  |  | A[101] |  |  |  |  |  | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8412 | kalsium,albumiinikorjattu | mmol/l | mmol/l | 5880 | 4429 | 92% | name+unit+values | 0 | [2.34, 2.38, 2.41, 2.43, 2.46, 2.48, 2.51, 2.55, 2.61] | AF[2.15,2.51] AM[2.15,2.51] | N[770];A[1735] |  |  |  |  |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8413 | kalsium,albumiinikorjattu |  |  | 520 | 461 | 8% | name | 100 |  | AF[2.15,2.51] | N[301] |  |  |  |  |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8414 | kalsium,albumiinikorjattu(p-,sis.p-alb) | mmol/l | mmol/l | 405 | 353 | 90% | name+unit+values | 0 | [2.3, 2.34, 2.36, 2.39, 2.41, 2.43, 2.45, 2.49, 2.52] | AF[2.15,2.51] AM[2.15,2.51] | N[359];A[46] |  |  |  |  |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8415 | kalsium,albumiinikorjattu,plasma | mmol/l | mmol/l | 4253 | 1825 | 90% | name+unit+values | 0 | [2.33, 2.37, 2.4, 2.43, 2.46, 2.48, 2.51, 2.55, 2.62] | AF[2.15,2.51] AM[2.15,2.51] | N[53];A[966];H[313] |  |  |  |  |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8416 | kalsium,albumiinikorjattu,plasma |  |  | 484 | 111 | 10% | name | 100 |  | AM[2.15,2.51] |  |  |  |  |  |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8417 | kalsium,albumiinikorjattu,plasmasta | mmol/l | mmol/l | 3664 | 1825 | 100% | name+unit+values | 0 | [2.34, 2.38, 2.41, 2.44, 2.47, 2.5, 2.53, 2.57, 2.63] | AF[2.15,2.51] AM[2.15,2.51] | N[68];A[1240] |  |  |  |  |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8418 | kalsium,albumiinikorjattu,plasmasta␤(huom.alb-pitoisuus) | mmol/l | mmol/l | 2007 | 1156 | 100% | name+unit+values | 0 | [2.22, 2.26, 2.29, 2.32, 2.34, 2.37, 2.4, 2.45, 2.51] | AF[2.15,2.51] AM[2.15,2.51] | A[246] |  |  |  |  |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8419 | nu-alb-mi | ug/min | ug/min | 165 | 126 | 51% | name+unit+values | 0 | [5, 9, 20, 32, 69, 109, 177, 296, 530] | AM[,20] | N[26];A[67];H[26] |  | nU-Albumiini, mikroalbuminuria |  | Night (morning) urine | Micro | Albumin [Mass/time] in Urine |
| 8420 | nu-alb-mi |  |  | 147 | 122 | 45% | name | 72.79 |  | AF[,20] AM[,20] | N[89];A[27] | BELOW 46% | nU-Albumiini, mikroalbuminuria |  | Night (morning) urine | Micro | Albumin [Mass/time] in Urine |
| 8421 | nu-albkre | mg/mmol | mg/mmol | 438 | 433 | 15% | name+unit+values | 0 | [0.3, 0.5, 0.6, 0.9, 1.3, 2, 4.1, 8.4, 22.8] | AF[,3] AM[,3] | N[29];A[14];H[121] |  |  | Albumiinin ja kreatiniinin suhde | Night (morning) urine |  | Albumin/Creatinine [Ratio] in Urine |
| 8422 | nu-albkre |  |  | 2493 | 1336 | 85% | name+values | 64.54 | [0.4, 0.5, 0.7, 0.9, 1.2, 1.7, 2.8, 6.2, 19] | AF[,3] AM[,3] | N[1267];A[8];H[248] | BELOW 44% |  | Albumiinin ja kreatiniinin suhde | Night (morning) urine |  | Albumin/Creatinine [Ratio] in Urine |
| 8423 | p-ca-albk | mmol/l | mmol/l | 184971 | 69034 | 84% | name+unit+values | 0 | [2.33, 2.38, 2.41, 2.44, 2.47, 2.5, 2.53, 2.57, 2.63] | AF[2.15,2.51] AM[2.15,2.51] MF[2.15,2.65] MM[2.15,2.65] | N[32412];A[26508];L[389];H[34840];HH[195] |  | P -Kalsium, albumiinikorjattu |  | Plasma |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8424 | p-ca-albk |  |  | 36341 | 21592 | 16% | name | 100 |  | AF[2.15,2.51] AM[2.15,2.51] | N[364];A[17];H[6] |  | P -Kalsium, albumiinikorjattu |  | Plasma |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8425 | p-kalsium,alb.korjattu | mmol/l | mmol/l | 2188 | 1809 | 100% | name+unit+values | 0 | [2.16, 2.21, 2.24, 2.27, 2.3, 2.32, 2.35, 2.38, 2.44] | AF[2.15,2.51] | N[1943];L[177];H[68] |  |  |  | Plasma |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8426 | p-kalsium,albumiinikorjattu | mmol/l | mmol/l | 9229 | 6809 | 98% | name+unit+values | 0 | [2.32, 2.37, 2.4, 2.43, 2.46, 2.48, 2.52, 2.56, 2.62] | AF[2.15,2.51] AM[2.15,2.51] | N[3163];A[1524];L[15];H[1331] |  |  |  | Plasma |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8427 | p-kalsium,albumiinikorjattu |  |  | 209 | 194 | 2% | name | 95.22 |  | AF[2.15,2.51] | N[11] |  |  |  | Plasma |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8428 | p-kalsium-ioni,aktuaali | mmol/l | mmol/l | 21998 | 6794 | 100% | name+unit+values | 0 | [1.04, 1.08, 1.1, 1.12, 1.14, 1.16, 1.18, 1.2, 1.23] |  | N[23] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8429 | p-kalsiumioni,aktuaali | mmol/l | mmol/l | 1798 | 678 | 100% | name+unit+values | 0 | [1.06, 1.1, 1.12, 1.15, 1.17, 1.18, 1.2, 1.22, 1.25] |  |  |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8430 | paastoplasmankalsium-ioni,aktuaali | mmol/l | mmol/l | 759 | 389 | 100% | name+unit+values | 0 | [1.12, 1.15, 1.17, 1.19, 1.2, 1.22, 1.23, 1.25, 1.29] |  | N[10] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 8431 | paastoseeruminkalsium-ioni. | mmol/l | mmol/l | 1249 | 786 | 99% | name+unit+values | 0 | [1.14, 1.17, 1.19, 1.2, 1.22, 1.23, 1.25, 1.28, 1.33] | AF[1.16,1.3] AM[1.16,1.3] | N[887];H[168] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 8432 | paastoseeruminkalsium-ioni.aktuaali | mmol/l | mmol/l | 371 | 166 | 100% | name+unit+values | 0 | [1.13, 1.16, 1.17, 1.19, 1.2, 1.22, 1.23, 1.26, 1.31] |  | N[8] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 8433 | paastoseeruminkalsium.ioni.aktuaali | mmol/l | mmol/l | 1937 | 833 | 100% | name+unit+values | 0 | [1.14, 1.17, 1.19, 1.2, 1.21, 1.23, 1.24, 1.27, 1.31] |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 8434 | plasmankalsium-ioni,aktuaali | mmol/l | mmol/l | 395 | 317 | 100% | name+unit+values | 0 | [1.11, 1.15, 1.17, 1.19, 1.2, 1.22, 1.24, 1.26, 1.31] |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8435 | s-albumiini,indeksi | g/l | g/l | 115 | 110 | 93% | name+unit+values | 0 | [32.7, 36.9, 38.9, 40.2, 40.9, 42.3, 43.5, 44.6, 46.5] |  | N[86] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 8436 | s-albumiini-fraktio | g/l | g/l | 3544 | 1631 | 98% | name+unit+values | 0 | [33.3, 37.1, 38.9, 40.3, 41.6, 42.8, 44.1, 45.4, 47.1] | AF[41.9,53.5] AM[41.9,53.5] | N[1952];A[1541] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8437 | s-albumiinifraktio | g/l | g/l | 1063 | 459 | 100% | name+unit+values | 0 | [31.8, 34.5, 36.5, 38, 39.5, 40.8, 41.9, 43.1, 44.4] | AF[31,46.5] | N[7];A[120] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8438 | s-ca-albk | mmol/l | mmol/l | 11291 | 8750 | 91% | name+unit+values | 0 | [2.24, 2.28, 2.31, 2.34, 2.37, 2.39, 2.42, 2.45, 2.51] | AF[2.15,2.51] AM[2.15,2.51] | N[5992];A[377];L[69];H[637] |  | S -Kalsium, albumiinikorjattu |  | Serum |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8439 | s-ca-albk |  |  | 1063 | 827 | 9% | name | 98.31 |  | AF[2.15,2.51] | N[399];A[15];L[15] |  | S -Kalsium, albumiinikorjattu |  | Serum |  | Calcium [Moles/volume] corrected for albumin in Serum or Plasma |
| 8440 | s-kalsium-ioni.aktuaali | mmol/l | mmol/l | 13654 | 3901 | 99% | name+unit+values | 0 | [1.13, 1.16, 1.18, 1.2, 1.21, 1.23, 1.24, 1.26, 1.3] |  | N[24] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8441 | s-kalsium-ioni.aktuaali |  |  | 101 | 75 | 1% | name | 100 |  |  |  |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8442 | seeruminkalsium-ioni.aktuaali | mmol/l | mmol/l | 1233 | 783 | 99% | name+unit+values | 0 | [1.14, 1.17, 1.19, 1.21, 1.22, 1.24, 1.25, 1.28, 1.33] |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8443 | u-alb-mi | mg/l | mg/l | 7488 | 2787 | 71% | name+unit+values | 0 | [3, 4, 5.1, 7, 10.6, 17, 32, 75.2, 290] | AF[,25] AM[,25] | N[1299];A[89] |  |  | Albumiini, mikroalbuminuria | Urine | Micro | Albumin [Mass/volume] in Urine |
| 8444 | u-alb-mi |  |  | 3032 | 1676 | 29% | name | 100 |  | AF[,25] AM[,25] | N[542] | ABOVE <1%, BELOW 96% |  | Albumiini, mikroalbuminuria | Urine | Micro | Albumin [Mass/volume] in Urine |
| 8445 | u-alb-o | estimate | estimate | 185667 | 53392 | 38% | name+unit+values | 2.57 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[8181];A[204] | POS 9% | U -Albumiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Albumin [Presence] in Urine |
| 8446 | u-alb-o | form | form | 289 | 182 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[281] |  | U -Albumiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Albumin [Presence] in Urine |
| 8447 | u-alb-o |  |  | 304328 | 75586 | 62% | name | 100 |  | AF[0,0] AM[0,0] MM[0,0] | N[24247];A[39393] | POS 17%, NEG 80%, BELOW <1% | U -Albumiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Albumin [Presence] in Urine |
| 8448 | u-albkre | mg/mmol | mg/mmol | 328695 | 101566 | 59% | name+unit+values | 0.23 | [0.3, 0.5, 0.7, 1, 1.6, 2.7, 5.5, 13.5, 49.7] | AF[0,3] AM[0,3] MF[0,3] MM[0,3] | N[56186];A[90988];H[36846] |  | U -Albumiinin ja kreatiniinin suhde |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 8449 | u-albkre |  |  | 224218 | 86223 | 41% | name | 100 |  | AF[,3] AM[0,3] MF[,3] MM[,3] | N[40212];A[688];H[51] | ABOVE <1%, BELOW 55% | U -Albumiinin ja kreatiniinin suhde |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 8450 | u-albumiini(kval) | estimate | estimate | 18984 | 9709 | 23% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[188] |  |  |  | Urine |  | Albumin [Presence] in Urine |
| 8451 | u-albumiini(kval) |  |  | 62383 | 25980 | 77% | name+values | 93.83 | [1, 1, 1, 1, 1, 1, 2, 2, 2] |  | N[10272];A[2473] | POS 23%, NEG 75% |  |  | Urine |  | Albumin [Presence] in Urine |
| 8452 | u-albumiini,kval |  |  | 1481 | 771 | 100% | name | 100 |  |  | A[185] | POS 13%, NEG 86% |  |  | Urine |  | Albumin [Presence] in Urine |
| 8453 | u-albumiini-kreatiniini-suhde,osatutk. |  |  | 716 | 534 | 100% | name+values | 44.97 | [0.3, 0.5, 0.6, 0.8, 1, 1.7, 2.7, 4.9, 19.1] | AF[,3] AM[,3] | N[605];A[111] | BELOW 23% |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 8454 | u-albumiinijaglukoosi |  |  | 356 | 291 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Albumin and Glucose panel - Urine |
| 8455 | u-albumiinimikroalbuminuriamg/l(u-albkre) | mg/l | mg/l | 1114 | 762 | 68% | name+unit+values | 0 | [3.7, 4.7, 6.2, 8.3, 11.5, 18.5, 32.5, 72.3, 245.3] |  | N[20];A[412] |  |  |  | Urine |  | Albumin [Mass/volume] in Urine |
| 8456 | u-albumiinimikroalbuminuriamg/l(u-albkre) |  |  | 529 | 445 | 32% | name | 100 |  |  | N[9] | BELOW 96% |  |  | Urine |  | Albumin [Mass/volume] in Urine |
| 8457 | u-albumiininjakreatiniininsuhde | mg/mmol | mg/mmol | 9337 | 6231 | 58% | name+unit+values | 0 | [0.4, 0.5, 0.7, 1, 1.4, 2.2, 3.7, 7.8, 24.5] | AF[,3] AM[,3] | N[285];A[3152];H[7] |  |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 8458 | u-albumiininjakreatiniininsuhde |  |  | 6865 | 5106 | 42% | name | 100 |  | AF[,3] AM[,3] | N[251];A[9] | BELOW 96% |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 8459 | u-albumiininjakreatiniininsuhde(mikroalbumiini) |  |  | 518 | 403 | 96% | name | 100 |  |  | N[117] |  |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 8460 | u-albumiininjakreatiniininsuhde(osatutkimus) |  |  | 447 | 434 | 100% | name+values | 40.27 | [0.4, 0.5, 0.6, 0.8, 1.1, 1.6, 2.4, 4.7, 12.5] | AF[,3] AM[,3] | N[378];H[69] | BELOW 40% |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 8461 | u-albumiininjakreatiniininsuhde,klooni |  |  | 3513 | 3371 | 100% | name+values | 41.87 | [0.4, 0.5, 0.7, 1, 1.4, 2, 3.2, 5.4, 12.3] | AF[,3] AM[,3] | N[2866];A[634] | BELOW 42% |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 8462 | u-prokre | g/mol | g/mol | 1078 | 237 | 26% | name+unit+values | 0.37 | [5, 7, 9, 11, 14, 19, 26.7, 48.1, 143] | AF[0,20] AM[0,20] | N[98];A[181];H[142] |  | U -Proteiinin ja kreatiniinin suhde |  | Urine |  | Protein/Creatinine [Ratio] in Urine |
| 8463 | u-prokre | mg/mmol | mg/mmol | 2295 | 652 | 56% | name+unit+values | 0 | [9, 12, 15, 18, 25, 36, 64, 185, 758] |  | N[686];A[433];H[923] |  | U -Proteiinin ja kreatiniinin suhde |  | Urine |  | Protein/Creatinine [Ratio] in Urine |
| 8464 | u-prokre |  |  | 703 | 254 | 17% | name | 100 |  |  | N[117];A[56] | BELOW 33% | U -Proteiinin ja kreatiniinin suhde |  | Urine |  | Protein/Creatinine [Ratio] in Urine |

