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
Here is group 81.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 3030703 | Everolimus [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 30,850 |
| 3021374 | Sirolimus [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 80,270 |
| 3026250 | Tacrolimus [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 1,049,950 |
| 44786754 | Tacrolimus [Mass/volume] in Blood by LC/MS/MS | LOINC | TRUE | ug/L | 1.000 | 328,140 |
| 3000185 | Iron saturation [Mass Fraction] in Serum or Plasma | LOINC | TRUE | % | 1.000 | 9,230,980 |
| 3003633 | Ovomucoid IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 23,010 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 67,064,170 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3011587 | Promyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 888,630 |
| 3047204 | Trichomonas vaginalis [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 1.000 | 81,010 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 61,170 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3001076 | Trimethoprim [Susceptibility] | LOINC | TRUE |  | 1.000 | 84,950 |
| 3021253 | Trimethoprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 1.000 | 1,579,940 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3019420 | Tryptase [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 267,340 |
| 3014506 | Trichomonas vaginalis [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.968 | 5,610 |
| 3040897 | Promyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.966 | 62,580 |
| 3006320 | Francisella tularensis Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.965 | 0 |
| 3045254 | Francisella tularensis Ab [Presence] in Serum by Microagglutination | LOINC | TRUE |  | 0.957 | 0 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 3014913 | Francisella tularensis Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.951 | 0 |
| 3023581 | Promyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.951 | 11,410 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.949 | 2,326,960 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.948 | 11,465,700 |
| 46236054 | Everolimus [Mass/volume] in Blood by LC/MS/MS --trough | LOINC | TRUE | ug/L | 0.948 | 1,750 |
| 46236053 | Tacrolimus [Mass/volume] in Blood --trough | LOINC | TRUE | ug/L | 0.947 | 210,520 |
| 40763593 | Tryptase.beta [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.945 | 0 |
| 3017903 | Francisella tularensis Ab [Presence] in Serum | LOINC | TRUE |  | 0.944 | 0 |
| 3023316 | Promyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 7,400 |
| 3009814 | Iron saturation [Molar fraction] in Serum or Plasma | LOINC | TRUE | % | 0.941 | 308,110 |
| 3019055 | Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.938 | 0 |
| 3019038 | Triglyceride [Moles/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mmol/L | 0.937 | 0 |
| 44786753 | Tacrolimus [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ug/L | 0.937 | 130,800 |
| 3035595 | Trichomonas vaginalis [Presence] in Urethra by Wet preparation | LOINC | TRUE |  | 0.936 | 0 |
| 3034835 | Trichomonas vaginalis [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.935 | 25,230 |
| 3028497 | Francisella tularensis Ag [Presence] in Serum | LOINC | TRUE |  | 0.934 | 0 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 3042084 | Tryptase [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.933 | 0 |
| 3015433 | Francisella tularensis Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.932 | 3,230 |
| 3032246 | Trichomonas vaginalis Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.932 | 11,020 |
| 3046918 | Francisella tularensis Ab [Presence] in Specimen by Slide agglutination | LOINC | TRUE |  | 0.930 | 0 |
| 3046310 | Tacrolimus [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.929 | 245,740 |
| 3009536 | Francisella tularensis Ag [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.927 | 0 |
| 3025839 | Triglyceride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.925 | 3,225,460 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.925 | 55,200 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3027502 | Tryptase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.922 | 0 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 1616397 | Ovomucoid IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.920 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.918 | 562,590 |
| 37020504 | Tacrolimus [Mass/volume] in Blood --2 hours post dose | LOINC | TRUE | ug/L | 0.917 | 0 |
| 37020499 | Tacrolimus [Mass/volume] in Blood --1 hour post dose | LOINC | TRUE | ug/L | 0.917 | 0 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3037089 | Francisella tularensis IgG Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.915 | 0 |
| 37020008 | Tacrolimus [Mass/volume] in Blood --4 hours post dose | LOINC | TRUE | ug/L | 0.915 | 0 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.913 | 38,655,570 |
| 3022070 | Francisella tularensis Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.912 | 0 |
| 3042837 | Troponin T.cardiac [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.912 | 218,840 |
| 3000998 | Ovalbumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.911 | 21,300 |
| 1091847 | Trichomonas vaginalis [Presence] in Specimen | LOINC | TRUE |  | 0.911 | 0 |
| 1176102 | Trichomonas vaginalis [Presence] in Vaginal fluid by Light microscopy | LOINC | TRUE |  | 0.908 | 0 |
| 3018229 | Myelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.904 | 1,870,090 |
| 43533618 | Ormetroprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.902 | 0 |
| 3000666 | Metamyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.902 | 2,192,280 |
| 43055505 | Everolimus [Mass/volume] in Plasma --trough | LOINC | TRUE | ug/L | 0.901 | 0 |
| 3014599 | Egg white IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 414,710 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 3042655 | Tryptase [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.900 | 0 |
| 43055510 | Sirolimus [Mass/volume] in Plasma --trough | LOINC | TRUE | mg/L | 0.899 | 0 |
| 3045665 | Trichomonas vaginalis [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.897 | 0 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 3013267 | Promyelocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.892 | 0 |
| 44816780 | Sterols panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.892 | 0 |
| 3018352 | Whole Egg IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 112,440 |
| 3015123 | Egg yolk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 46,600 |
| 3020874 | Milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 229,430 |
| 3046878 | Tacrolimus [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.890 | 293,630 |
| 3016834 | Myeloblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.888 | 64,240 |
| 37020440 | Trichomonas vaginalis [Presence] in Genital specimen by Light microscopy | LOINC | TRUE |  | 0.887 | 0 |
| 46235671 | Sterols panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.886 | 0 |
| 3018001 | Oat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 64,180 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.886 | 7,160 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.886 | 220,887,590 |
| 46235279 | Trichomonas vaginalis [Presence] in Specimen by Gram stain | LOINC | TRUE |  | 0.886 | 0 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 36032083 | Sirolimus [Moles/volume] in Blood by Immunoassay | LOINC | TRUE | nmol/L | 0.883 | 0 |
| 646602 | Tryptase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.883 | 0 |
| 3002538 | Oyster IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.883 | 36,660 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.883 | 7,261,480 |
| 37209008 | Tacrolimus mass concentration in whole blood | SNOMED | TRUE |  | 0.883 | 0 |
| 3035654 | Conalbumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 0 |
| 37208678 | Sirolimus mass concentration in whole blood | SNOMED | TRUE |  | 0.880 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3013678 | Triglyceride [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.879 | 4,620 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 37172731 | Everolimus mass concentration in whole blood | SNOMED | TRUE |  | 0.879 | 0 |
| 3031086 | Tryptase.mature [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.878 | 0 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 645222 | Tacrolimus [Measurement] in Blood | LOINC | FALSE |  | 0.877 | 0 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3005829 | Sulfonamide [Susceptibility] | LOINC | TRUE |  | 0.876 | 0 |
| 3013635 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.875 | 336,720 |
| 3010834 | Platelets [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.874 | 296,530 |
| 1092070 | Trichomonas vaginalis [Presence] in Urine sediment | LOINC | TRUE |  | 0.873 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.872 | 16,730,830 |
| 3022192 | Triglyceride [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.870 | 122,062,100 |
| 3005080 | Thrombin time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.870 | 1,570 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.869 | 8,706,620 |
| 3033315 | Trimethoprim [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.868 | 0 |
| 3014695 | Myeloblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.867 | 0 |
| 3036234 | Promyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.866 | 0 |
| 3031586 | Platelets [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.863 | 9,187,420 |
| 36303309 | Sulfathiazole [Susceptibility] | LOINC | TRUE |  | 0.860 | 0 |
| 3018522 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.857 | 0 |
| 3018037 | Trimethoprim [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.857 | 0 |
| 1176352 | Trichomonas vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 21493227 | Everolimus [Mass/volume] in DBS | LOINC | TRUE | ug/L | 0.853 | 0 |
| 21493246 | Sirolimus [Mass/volume] in DBS | LOINC | TRUE | ug/L | 0.853 | 0 |
| 3038920 | Triglyceride in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.852 | 1,410 |
| 3034406 | Trimethoprim [Susceptibility] by Serum bactericidal titer | LOINC | TRUE | 1 | 0.851 | 0 |
| 42868409 | Thrombin time.high dose in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.848 | 0 |
| 46235895 | Troponin I.cardiac [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.847 | 0 |
| 3014391 | Thrombin time [Interpretation] in Blood | LOINC | TRUE |  | 0.846 | 2,290 |
| 36304622 | Ormetoprim+Sulfadimethoxine [Susceptibility] | LOINC | TRUE |  | 0.845 | 0 |
| 36303396 | Sulfadimethoxine [Susceptibility] | LOINC | TRUE |  | 0.845 | 0 |
| 3023245 | Trypsinogen [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.844 | 0 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.842 | 1,470 |
| 37208683 | Iron saturation in serum | SNOMED | TRUE |  | 0.840 | 0 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.840 | 368,958,620 |
| 1616298 | Platelets [#/volume] in Blood by Automated count.optical | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 3052931 | Troponin T.cardiac [Presence] in Blood | LOINC | TRUE |  | 0.839 | 0 |
| 3012789 | Triglyceride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.838 | 7,410 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.837 | 4,420 |
| 42868692 | Triglyceride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.835 | 54,410 |
| 3048233 | Platelet aggregation panel - Platelet rich plasma | LOINC | TRUE |  | 0.831 | 6,960 |
| 3031312 | Sirolimus [Mass] of Dose | LOINC | TRUE | mg | 0.830 | 0 |
| 3050630 | Triglyceride in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.829 | 0 |
| 37208684 | Iron saturation in plasma | SNOMED | TRUE |  | 0.827 | 0 |
| 646144 | Platelets [Measurement] in Blood | LOINC | FALSE |  | 0.826 | 0 |
| 3039827 | Platelets [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.826 | 11,552,610 |
| 44810004 | International normalized ratio time in therapeutic range expressed as percentage | SNOMED | TRUE |  | 0.825 | 0 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.823 | 0 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.821 | 0 |
| 3030073 | Trypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.821 | 3,520 |
| 3039998 | Platelet aggregation arachidonate induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.820 | 28,290 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.819 | 44,370 |
| 3023017 | Iron/Transferrin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | /10*6 | 0.815 | 166,840 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.814 | 324,020 |
| 3050402 | First trimester maternal screen with nuchal translucency panel | LOINC | TRUE |  | 0.811 | 0 |
| 645624 | Troponin T.cardiac [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.810 | 0 |
| 647353 | Troponin I.cardiac [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.805 | 0 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 44814172 | Whole blood sirolimus concentration measurement | SNOMED | TRUE |  | 0.803 | 0 |
| 3048886 | First and Second trimester integrated maternal screen panel | LOINC | TRUE |  | 0.802 | 0 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.802 | 17,170,840 |
| 40758926 | cycloSPORINE [Mass/volume] in Blood by LC/MS/MS | LOINC | TRUE | ug/L | 0.802 | 18,700 |
| 4197648 | Platelet function test | SNOMED | TRUE |  | 0.802 | 0 |
| 40759126 | Platelet aggregation ADP induced in Blood --5 umol/L | LOINC | TRUE |  | 0.801 | 0 |
| 3048415 | Thrombin time in Platelet poor plasma by Coagulation assay --after addition of heparinase | LOINC | TRUE | s | 0.800 | 1,250 |
| 37172644 | Tryptase enzyme activity in serum | SNOMED | TRUE |  | 0.799 | 0 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.799 | 0 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.798 | 1,300 |
| 3028938 | Iron [Mass/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | ug/L | 0.797 | 0 |
| 36303967 | Iron saturation goal Serum or Plasma | LOINC | TRUE |  | 0.796 | 105,460 |
| 3023763 | Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.796 | 0 |
| 3053322 | Second trimester quad maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.795 | 4,920 |
| 44812101 | Whole blood everolimus concentration measurement | SNOMED | TRUE |  | 0.794 | 0 |
| 3043980 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after addition of normal plasma | LOINC | TRUE | s | 0.793 | 4,260 |
| 3036489 | Thrombin time | LOINC | TRUE | s | 0.791 | 528,230 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.791 | 3,020 |
| 3017055 | Platelet aggregation ADP induced in Platelet rich plasma | LOINC | TRUE | % | 0.790 | 8,060 |
| 43055222 | Platelet function.collagen + Adenosine diphosphate induced and EPINEPHrine induced panel - Blood | LOINC | TRUE |  | 0.790 | 2,340 |
| 3049710 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after addition of bovine thrombin | LOINC | TRUE | s | 0.790 | 2,030 |
| 4040636 | Platelet aggregation with ADP test | SNOMED | TRUE |  | 0.790 | 0 |
| 3042234 | Platelet aggregation ADP induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.789 | 6,530 |
| 40759127 | Platelet aggregation ADP induced in Blood --10 umol/L | LOINC | TRUE |  | 0.789 | 3,830 |
| 3009549 | Trypsin [Presence] in Stool | LOINC | TRUE |  | 0.789 | 2,850 |
| 4212897 | Thrombin time reference | SNOMED | TRUE |  | 0.788 | 0 |
| 3046008 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after addition of protamine sulfate | LOINC | TRUE | s | 0.788 | 1,010 |
| 1175102 | Platelet function with adenosine diphosphate induction panel - Blood by Resonance TEG | LOINC | TRUE |  | 0.788 | 0 |
| 36660282 | Platelet aggregation ADP induced in Platelet rich plasma --0.6 umol/L | LOINC | TRUE | % | 0.785 | 0 |
| 40759128 | Platelet aggregation arachidonate induced in Blood --500 umol/L | LOINC | TRUE |  | 0.785 | 0 |
| 3039382 | Trypsinogen I Free [Presence] in DBS | LOINC | TRUE |  | 0.784 | 0 |
| 36660109 | Platelet aggregation ADP induced in Platelet rich plasma --1.2 umol/L | LOINC | TRUE | % | 0.782 | 0 |
| 40761507 | Platelet morphology panel - Blood | LOINC | TRUE |  | 0.777 | 1,420 |
| 21491003 | Platelet aggregation ADP induced in Platelet rich plasma --2.5 umol/L | LOINC | TRUE | % | 0.776 | 0 |
| 648876 | Platelet mapping (function) panel - Blood by Resonance TEG | LOINC | FALSE |  | 0.776 | 0 |
| 3039182 | Platelet aggregation ADP induced in Platelet rich plasma --50 umol/mL | LOINC | TRUE | % | 0.776 | 0 |
| 21491005 | Platelet aggregation ADP induced in Platelet rich plasma --5 umol/L | LOINC | TRUE | % | 0.775 | 0 |
| 3032802 | Second trimester triple maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.773 | 9,020 |
| 40765098 | Chromosome analysis overall interpretation Qualitative | LOINC | TRUE |  | 0.773 | 5,030 |
| 4055338 | Platelet aggregation test | SNOMED | TRUE |  | 0.771 | 3,211,880 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.770 | 1,440 |
| 37020281 | 7-Alpha,12-alpha dihydroxycholest-4-en-3-one and 7-Alpha hydroxy-4-cholesten-3-one panel - Serum or Plasma | LOINC | TRUE |  | 0.770 | 0 |
| 46236024 | Chromosome analysis basic associated observations panel - Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.770 | 0 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.768 | 9,850 |
| 21492562 | Sterols pattern [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.768 | 0 |
| 3050758 | Platelet aggregation arachidonate induced [Units/volume] in Platelet rich plasma | LOINC | TRUE | [arb'U] | 0.765 | 32,370 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.764 | 4,080 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.763 | 3,700 |
| 40759134 | Platelet aggregation arachidonate induced ATP secretion in Blood --500 umol/L | LOINC | TRUE |  | 0.760 | 0 |
| 21491244 | Platelet aggregation adenosine diphosphate+prostaglandin E1 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.758 | 0 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.758 | 8,070 |
| 40759140 | Platelet aggregation thrombin induced ATP secretion in Blood --1 U/mL | LOINC | TRUE |  | 0.757 | 0 |
| 3049557 | Second trimester penta maternal screen [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.756 | 7,280 |
| 3050583 | Platelets panel - Blood by Automated count | LOINC | TRUE |  | 0.756 | 0 |
| 3966559 | Platelet function profile in plasma | LOINC | TRUE |  | 0.756 | 0 |
| 36304114 | Troponin I.cardiac [Interpretation] in Serum or Plasma Qualitative by High sensitivity method | LOINC | TRUE |  | 0.756 | 794,630 |
| 4015594 | Platelet aggregation with arachidonate test | SNOMED | TRUE |  | 0.755 | 0 |
| 1092039 | Platelet aggregation arachidonate induced in Plasma --1 umol/L | LOINC | TRUE | % | 0.754 | 0 |
| 1002418 | Chromosome analysis in Blood or Tissue by Microarray | LOINC | TRUE |  | 0.754 | 0 |
| 36304662 | Troponin T.cardiac [Interpretation] in Serum or Plasma Qualitative by High sensitivity method | LOINC | TRUE |  | 0.754 | 303,020 |
| 645991 | Trypsinogen [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.753 | 0 |
| 40759141 | Platelet aggregation thrombin induced ATP secretion in Blood --5 U/mL | LOINC | TRUE |  | 0.753 | 0 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.751 | 0 |
| 44792519 | International normalised ratio within target range | SNOMED | TRUE |  | 0.750 | 0 |
| 3966492 | External Steroid panel Serum or Plasma | LOINC | TRUE |  | 0.749 | 0 |
| 37020072 | 7-Alpha,12-alpha dihydroxycholest-4-en-3-one and 7-Alpha hydroxy-4-cholesten-3-one panel - Blood | LOINC | TRUE |  | 0.749 | 0 |
| 3049229 | Second trimester quad maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.745 | 162,700 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.745 | 0 |
| 43533875 | 7-Dehydrocholesterol and 8-Dehydrocholesterol panel - Serum or Plasma | LOINC | TRUE |  | 0.742 | 0 |
| 21491008 | Platelet aggregation arachidonate induced in Platelet rich plasma --1.6 mmol/L | LOINC | TRUE | % | 0.742 | 0 |
| 3038629 | Platelet aggregation arachidonate induced in Platelet rich plasma --500 ug/mL | LOINC | TRUE | % | 0.741 | 3,300 |
| 4274014 | Platelet aggregation with drug test | SNOMED | TRUE |  | 0.738 | 0 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.738 | 0 |
| 37019497 | Cholestane-3-beta, 5-alpha, 6-beta triol and Lyso-sphingomyelin panel - Blood | LOINC | TRUE |  | 0.735 | 0 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.735 | 82,760 |
| 40759132 | Platelet aggregation ADP induced ATP secretion in Blood --10 umol/L | LOINC | TRUE |  | 0.734 | 0 |
| 4020120 | Trypsinogen measurement | SNOMED | TRUE |  | 0.734 | 0 |
| 4017359 | Trypsinogen I, free measurement | SNOMED | TRUE |  | 0.734 | 0 |
| 3002815 | Trypsinogen [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.728 | 0 |
| 1001555 | Platelet surface glycoprotein disorders panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.728 | 0 |
| 3000275 | Trypsinogen I Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.727 | 0 |
| 43055246 | Days in therapeutic INR range/Days INR result determined [Ratio] | LOINC | TRUE | % | 0.722 | 0 |
| 1001553 | PT mixing study panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.722 | 0 |
| 42710021 | Prothrombin time within target range | SNOMED | TRUE |  | 0.721 | 0 |
| 43533909 | Steroid fractions panel - Urine | LOINC | TRUE |  | 0.717 | 0 |
| 4094433 | Platelet aggregation ratio measurement | SNOMED | TRUE |  | 0.715 | 0 |
| 645145 | Trypsin [Measurement] in Stool | LOINC | FALSE |  | 0.714 | 0 |
| 4306576 | International normalized ratio within reference range | SNOMED | TRUE |  | 0.699 | 34,900 |
| 4306446 | Thrombin time within reference range | SNOMED | TRUE |  | 0.666 | 0 |
| 44813798 | International normalised ratio above target range | SNOMED | TRUE |  | 0.648 | 0 |
| 4196718 | International normalized ratio above reference range | SNOMED | TRUE |  | 0.643 | 4,030 |
| 607832 | Serum phenytoin within therapeutic range | SNOMED | TRUE |  | 0.628 | 0 |
| 4306577 | International normalized ratio outside reference range | SNOMED | TRUE |  | 0.624 | 12,160 |
| 43533840 | Percent heparin inhibition [Ratio] in Serum | LOINC | TRUE | % | 0.604 | 2,760 |
| 37172998 | Antithrombin III percent activity in plasma | SNOMED | TRUE |  | 0.597 | 0 |
| 40769417 | Clot lysis estimate [Percentile] by Thromboelastography | LOINC | TRUE | % | 0.583 | 75,600 |
| 4236438 | Thrombin time ratio | SNOMED | TRUE |  | 0.581 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3590 | -sulfa-trimetopriimi |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trimethoprim+Sulfamethoxazole [Susceptibility] |
| 3591 | -trfe-sa | % | % | 262 | 147 | 100% | name+unit+values | 0 | [7, 11, 14, 17, 19, 22, 27, 32, 41] | AF[15,50] AM[15,50] | N[32];A[93] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 3592 | -trimethopriimi |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trimethoprim [Susceptibility] |
| 3593 | b-everoli | ug/l | ug/l | 275 | 18 | 92% | name+unit | 0 |  |  | A[65] |  | B -Everolimuusi |  | Blood |  | Everolimus [Mass/volume] in Blood |
| 3594 | b-everolimuusi | ug/l | ug/l | 101 | 10 | 100% | name+unit | 0 |  |  |  |  |  |  | Blood |  | Everolimus [Mass/volume] in Blood |
| 3595 | b-everoms | ug/l | ug/l | 1357 | 87 | 86% | name+unit+values | 0 | [2.7, 3.2, 3.7, 4.1, 4.6, 5.2, 5.9, 6.9, 8.3] |  | N[384] |  |  |  | Blood |  | Everolimus [Mass/volume] in Blood by LC/MS/MS |
| 3596 | b-everoms |  |  | 218 | 55 | 14% | name | 84.86 |  |  | N[36] | BELOW 65% |  |  | Blood |  | Everolimus [Mass/volume] in Blood by LC/MS/MS |
| 3597 | b-sirolim | ug/l | ug/l | 463 | 48 | 90% | name+unit | 0.86 |  |  |  |  | B -Sirolimuusi |  | Blood |  | Sirolimus [Mass/volume] in Blood |
| 3598 | b-siroms | ug/l | ug/l | 1469 | 78 | 96% | name+unit+values | 0 | [3.4, 4.1, 5, 5.8, 6.6, 7.7, 8.8, 10.4, 12.6] |  | N[848] |  |  |  | Blood |  | Sirolimus [Mass/volume] in Blood by LC/MS/MS |
| 3599 | b-tacro | ug/l | ug/l | 50082 | 1385 | 98% | name+unit+values | 0.1 | [4.5, 5.3, 5.9, 6.5, 7.2, 7.9, 8.7, 9.9, 11.6] | AF[5,15] AM[5,15] MF[5,15] MM[5,15] | N[2504];A[3396];L[296];H[40] |  | B -Tacrolimus |  | Blood |  | Tacrolimus [Mass/volume] in Blood |
| 3600 | b-tacro |  |  | 1167 | 454 | 2% | name | 100 |  | AF[5,15] AM[5,15] | N[15];A[282] | BELOW 42% | B -Tacrolimus |  | Blood |  | Tacrolimus [Mass/volume] in Blood |
| 3601 | b-tacrolimus | ug/l | ug/l | 755 | 94 | 98% | name+unit+values | 0 | [4.5, 5.1, 5.7, 6.1, 6.6, 7.1, 7.7, 8.5, 9.6] | AM[5,15] | N[50];L[18] |  |  |  | Blood |  | Tacrolimus [Mass/volume] in Blood |
| 3602 | b-tacroms | ug/l | ug/l | 54151 | 1760 | 98% | name+unit+values | 0 | [4.5, 5.4, 6.1, 6.8, 7.4, 8.2, 9, 10.2, 12] |  | N[27596] |  |  |  | Blood |  | Tacrolimus [Mass/volume] in Blood by LC/MS/MS |
| 3603 | b-tacroms |  |  | 1085 | 558 | 2% | name | 87.65 |  |  | N[486] | BELOW 67% |  |  | Blood |  | Tacrolimus [Mass/volume] in Blood by LC/MS/MS |
| 3604 | b-trfupfa |  |  | 855 | 640 | 100% | name | 100 |  |  | N[181] |  |  |  | Blood |  | Platelet function panel - Blood by PFA |
| 3605 | b-trimatp |  |  | 1179 | 1165 | 100% | name | 100 |  |  | N[1037];A[10] |  |  |  | Blood |  | Platelet aggregation and ATP release panel - Blood |
| 3606 | b-trmulti |  |  | 396 | 104 | 100% | name | 100 |  |  | N[301] |  |  |  | Blood |  | Platelet aggregation panel - Blood by Multiple electrode aggregometry |
| 3607 | b-trom-s | e9/l | e9/l | 587 | 233 | 83% | name+unit+values | 0 | [23, 47, 63, 77, 96, 123, 153, 204, 256] |  | A[29] |  |  |  | Blood | Stimulation, stimulated | Platelets [#/volume] in Blood |
| 3608 | b-trom-s |  |  | 121 | 61 | 17% | name | 92.56 |  |  | N[10] |  |  |  | Blood | Stimulation, stimulated | Platelets [#/volume] in Blood |
| 3609 | b-tromb | e9/l | e9/l | 398588 | 41214 | 99% | name+unit+values | 0 | [164, 191, 210, 228, 245, 263, 285, 313, 360] | AF[150,360] AM[150,360] MF[150,360] MM[150,360] | N[12788];A[14047];L[17685];LL[1718];H[31398];HH[290] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 3610 | b-tromb |  |  | 3206 | 2623 | 1% | name | 100 |  | AF[150,360] AM[150,360] | N[254];H[12] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 3611 | b-trombos | e9/l | e9/l | 2826 | 641 | 100% | name+unit+values | 0 | [169, 192, 212, 230, 246, 262, 283, 305, 345] | AF[150,360] AM[150,360] | N[1387];A[153];L[82];H[129] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 3612 | b-tromp | e9/l | e9/l | 1290 | 194 | 99% | name+unit+values | 0 | [173, 196, 218, 237, 250, 267, 284, 306, 341] | AF[150,360] AM[150,360] | N[1133];L[58];H[99] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 3613 | b-tromto |  |  | 140 | 125 | 96% | name | 100 |  |  |  |  |  |  | Blood |  | Platelet function panel - Blood |
| 3614 | b-trveadp | pru | pru | 767 | 577 | 97% | name+unit+values | 0 | [20, 50, 75, 98, 121, 142, 166, 188, 216] |  | N[319];A[39];H[13] |  |  |  | Blood |  | Platelet aggregation.ADP induced [PRU] in Blood by VerifyNow |
| 3615 | b-trveasa | au | au | 340 | 277 | 98% | name+unit+values | 0 | [374, 383, 394, 419, 452, 477, 500, 526, 567] |  | N[130];A[36];H[17] |  |  |  | Blood |  | Platelet aggregation.arachidonic acid induced [Units] in Blood by VerifyNow |
| 3616 | fl-tric |  |  | 329 | 105 | 100% | name | 100 |  |  |  | NEG 8% |  |  | Vaginal discharge |  | Trichomonas vaginalis [Presence] in Vaginal fluid |
| 3617 | fl-tric-na |  |  | 273 | 197 | 100% | name | 100 |  |  | A[22] | NEG 90% |  |  | Vaginal discharge | Native preparation | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation |
| 3618 | fp-trfe-sa | % | % | 1262 | 658 | 84% | name+unit+values | 0 | [11, 14, 17, 20, 22, 25, 28, 32, 38] | AF[17,50] AM[17,50] | A[396] |  |  |  | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 3619 | fp-trfe-sa |  |  | 234 | 97 | 16% | name+values | 51.28 | [5, 8, 11, 12, 13, 15, 17, 21, 40] |  | A[88] |  |  |  | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 3620 | fp-trigl | mmol/l | mmol/l | 8568 | 1590 | 99% | name+unit+values | 0 | [0.76, 0.92, 1.06, 1.21, 1.36, 1.53, 1.75, 2.06, 2.55] | AF[0,2] AM[0,2] | N[6594];A[1974] |  |  |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 3621 | l-prom-m | % | % | 1463 | 538 | 68% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0.5, 1] |  | N[20];A[196] |  |  |  | Leukocyte | Supine (lying down) | Promyelocytes/100 leukocytes in Blood by Manual count |
| 3622 | l-prom-m |  |  | 700 | 320 | 32% | name+values | 49.29 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[73];A[15] |  |  |  | Leukocyte | Supine (lying down) | Promyelocytes/100 leukocytes in Blood by Manual count |
| 3623 | l-promye | % | % | 331 | 147 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 3624 | l-promyel | % | % | 23969 | 6547 | 14% | name+unit+values | 1.25 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[348];A[2876];H[602] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 3625 | l-promyel |  |  | 149440 | 33897 | 86% | name+values | 99.61 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[2935];A[23];H[24] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 3626 | p-traispr | s | s | 110 | 103 | 20% | name+unit | 100 |  |  |  |  |  |  | Plasma |  | Thrombin time in Plasma by Coagulation assay |
| 3627 | p-traispr |  |  | 447 | 408 | 80% | name | 100 |  |  | N[6] |  |  |  | Plasma |  | Thrombin time in Plasma by Coagulation assay |
| 3628 | p-troptkon |  |  | 282 | 172 | 95% | name | 100 |  |  | A[206] | BELOW 26% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 3629 | pt-ttr+inr | % | % | 1974 | 196 | 76% | name+unit+values | 0 | [36, 52, 60, 68, 73, 78, 83, 91, 99] |  |  |  |  |  | Patient |  | INR time in therapeutic range [Percent] |
| 3630 | pt-ttr+inr |  |  | 609 | 202 | 24% | name | 100 |  |  |  |  |  |  | Patient |  | INR time in therapeutic range |
| 3631 | s-frtuaba |  |  | 149 | 127 | 100% | name | 100 |  |  |  | NEG 89% |  |  | Serum |  | Francisella tularensis Ab [Presence] in Serum by Agglutination |
| 3632 | s-ovomuke | u/ml | u/ml | 467 | 309 | 86% | name+unit+values | 0.21 | [0, 0.01, 0.05, 0.18, 0.48, 1.41, 3.39, 8.4, 34.5] |  | N[70];A[128];H[116] |  |  |  | Serum |  | Ovomucoid IgE Ab [Units/volume] in Serum |
| 3633 | s-sterols |  |  | 238 | 135 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Sterols panel - Serum |
| 3634 | s-tr1horm |  |  | 10502 | 6190 | 100% | name | 100 |  |  | N[54] |  |  |  | Serum |  | 1st trimester maternal screen panel - Serum |
| 3635 | s-tr1kem |  |  | 157 | 77 | 100% | name | 100 |  |  | N[56] |  |  |  | Serum |  | 1st trimester maternal screen panel - Serum |
| 3636 | s-trypt | ug/l | ug/l | 3752 | 2416 | 91% | name+unit+values | 0.08 | [2.7, 3.5, 4.2, 4.9, 5.9, 7.6, 12, 18.5, 44.4] | AF[,13.5] AM[,13.5] MF[,13.5] MM[,13.5] | N[675];A[718];H[328] |  |  |  | Serum |  | Tryptase [Mass/volume] in Serum or Plasma |
| 3637 | s-trypt |  |  | 369 | 327 | 9% | name+values | 18.7 | [2.9, 3.4, 4, 4.6, 5.2, 6.1, 7.2, 9.7, 16.4] | AF[,13.5] AM[,13.5] | A[48] | BELOW 7% |  |  | Serum |  | Tryptase [Mass/volume] in Serum or Plasma |
| 3638 | s-tryptaasi | ug/l | ug/l | 534 | 421 | 100% | name+unit+values | 0 | [3, 3.8, 4.5, 5.2, 6, 6.8, 8.3, 12.5, 21.2] | AF[,11] AM[,11] | N[330];A[79];H[24] |  |  |  | Serum |  | Tryptase [Mass/volume] in Serum or Plasma |
| 3639 | trhicl-na |  |  | 202 | 147 | 100% | name | 100 |  |  |  |  |  |  |  | Native preparation | Trichomonas vaginalis [Presence] in Specimen by Wet preparation |
| 3640 | trich.nat. |  |  | 286 | 139 | 100% | name | 100 |  |  | N[286] |  |  |  |  |  | Trichomonas vaginalis [Presence] in Specimen by Wet preparation |
| 3641 | trim |  |  | 179 | 104 | 100% | name | 100 |  |  | A[17] |  |  |  |  |  | Trimethoprim [Susceptibility] |
| 3642 | trimethop |  |  | 600 | 290 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trimethoprim [Susceptibility] |
| 3643 | trimetop |  |  | 109 | 66 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trimethoprim [Susceptibility] |
| 3644 | trimetopri |  |  | 931 | 326 | 100% | name | 100 |  |  | N[931] |  |  |  |  |  | Trimethoprim [Susceptibility] |
| 3645 | trop-t |  |  | 393 | 264 | 88% | name | 100 |  | AF[0,40] AM[0,40] | N[372] | NEG 5%, BELOW 93% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 3646 | tropo |  |  | 243 | 210 | 100% | name | 100 |  |  |  | POS 3%, NEG 93% |  |  |  |  | Troponin [Presence] in Serum or Plasma |
| 3647 | tryptaasi | ug/l | ug/l | 187 | 132 | 100% | name+unit+values | 0 | [2.9, 3.5, 4.4, 5.4, 6.2, 7.6, 14.7, 26.9, 95.1] | AF[0,13.5] AM[0,13.5] | N[69];A[49];H[11] |  |  |  |  |  | Tryptase [Mass/volume] in Serum or Plasma |
| 3648 | tu-kromos |  |  | 126 | 115 | 100% | name | 100 |  |  |  |  |  | Kromosomitutkimus |  |  | Chromosome analysis [Interpretation] in Tissue |
| 3649 | u-tryp2-o |  |  | 148 | 88 | 100% | name | 100 |  |  | N[12] | NEG 76% |  |  | Urine | Qualitative test (also semi-quantitative) | Trypsinogen-2 [Presence] in Urine |
| 3650 | u-uricult |  |  | 650 | 237 | 100% | name | 100 |  |  | N[650] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |

