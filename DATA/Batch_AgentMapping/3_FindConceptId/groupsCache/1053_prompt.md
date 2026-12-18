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
Here is group 1053.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3026493 | Urate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,228,620 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 1.000 | 30,113,660 |
| 3052944 | ARIPiprazole [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3041293 | ARIPiprazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 0 |
| 3004809 | Band form neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 19,107,730 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 324,020 |
| 3035651 | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE |  | 1.000 | 1,570 |
| 3021614 | Rheumatoid factor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 3,621,630 |
| 3019832 | Treponema pallidum Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,043,280 |
| 3042602 | Urea [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3039815 | Urea [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3005715 | Vancomycin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,198,530 |
| 3035707 | Francisella tularensis IgA Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3002809 | Reticulocytes/Erythrocytes in Blood by Manual | LOINC | TRUE | % | 1.000 | 210,660 |
| 3044254 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.992 | 666,060 |
| 3040926 | Yersinia pseudotuberculosis 1 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.982 | 0 |
| 3005156 | Respiratory syncytial virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.973 | 59,790 |
| 37021152 | Respiratory syncytial virus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.973 | 1,529,540 |
| 36203323 | Respiratory syncytial virus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.971 | 263,600 |
| 1091042 | Respiratory syncytial virus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.970 | 0 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 16,821,960 |
| 3011736 | Yersinia pseudotuberculosis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.968 | 0 |
| 1176171 | Respiratory syncytial virus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 648689 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.961 | 0 |
| 706170 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 4,132,310 |
| 3018198 | Francisella tularensis IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.956 | 1,980 |
| 3965617 | Respiratory syncytial virus A RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 3000108 | Respiratory syncytial virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 59,780 |
| 3001307 | Neutrophil Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 7,470 |
| 1091048 | Respiratory syncytial virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 0 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.951 | 325,230 |
| 3022907 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.946 | 88,920 |
| 3013620 | Francisella tularensis IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.944 | 3,160 |
| 3036856 | Francisella tularensis IgA Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.941 | 0 |
| 3005080 | Thrombin time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.941 | 1,570 |
| 3030625 | Rheumatoid factor IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 37,100 |
| 3039914 | Respiratory syncytial virus Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE |  | 0.941 | 0 |
| 3011520 | Treponema pallidum Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.940 | 261,010 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.940 | 127,870 |
| 3004786 | Treponema pallidum Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.939 | 82,360 |
| 3040617 | Yersinia pseudotuberculosis 2 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.937 | 0 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.937 | 0 |
| 3010935 | Vancomycin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.936 | 0 |
| 3017161 | Band form neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.935 | 614,200 |
| 706164 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.934 | 16,730,830 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.933 | 702,620 |
| 3000515 | Antithrombin actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.932 | 142,730 |
| 3011981 | Treponema pallidum IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.932 | 1,142,110 |
| 3022632 | Rheumatoid factor IgM [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.931 | 53,760 |
| 3051230 | Paraneoplastic Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.931 | 0 |
| 37021116 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3007591 | Band form neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.930 | 6,906,650 |
| 44816822 | ARIPiprazole [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.929 | 0 |
| 3040944 | Yersinia pseudotuberculosis 3 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.929 | 0 |
| 3044276 | Yersinia enterocolitica O:3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.928 | 0 |
| 3038714 | Yersinia pseudotuberculosis Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.927 | 0 |
| 1002273 | Francisella tularensis IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.927 | 0 |
| 3038842 | Yersinia enterocolitica O:9 Ab [Presence] in Serum | LOINC | TRUE |  | 0.926 | 0 |
| 3024286 | Treponema pallidum Ab [Presence] in Serum by Immobilization | LOINC | TRUE |  | 0.925 | 0 |
| 706159 | SARS-related coronavirus+MERS coronavirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 3015688 | Rheumatoid factor [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.924 | 38,810 |
| 3034104 | Urea nitrogen [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.923 | 133,530 |
| 3018920 | Vancomycin [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.923 | 3,716,970 |
| 37020753 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 3037556 | Urate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.921 | 38,093,470 |
| 3028061 | Treponema pallidum Ab [Presence] in Serum by Hemagglutination | LOINC | TRUE |  | 0.920 | 170,480 |
| 649402 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.919 | 0 |
| 3035868 | Respiratory syncytial virus Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.919 | 0 |
| 3016587 | Treponema sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.919 | 23,850 |
| 646174 | Francisella tularensis IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.918 | 0 |
| 3022164 | Urea nitrogen [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.918 | 35,780 |
| 3024763 | Rheumatoid factor [Units/volume] in Serum by Nephelometry | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 199,410 |
| 1091917 | Rheumatoid factor [Units/volume] in Specimen | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 0 |
| 3031171 | Neutrophil associated Ab [Presence] in Blood | LOINC | TRUE |  | 0.917 | 0 |
| 3003771 | Antithrombin Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.915 | 114,000 |
| 3004772 | Treponema pallidum Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.915 | 518,360 |
| 3017903 | Francisella tularensis Ab [Presence] in Serum | LOINC | TRUE |  | 0.914 | 0 |
| 21491453 | ARIPiprazole [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.913 | 0 |
| 3005886 | Vancomycin Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.913 | 0 |
| 1002424 | Francisella tularensis IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.913 | 0 |
| 40760151 | Treponema pallidum Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.912 | 0 |
| 46236724 | Urea [Molar ratio] in Serum or Plasma --post dialysis/pre dialysis | LOINC | TRUE | 1 | 0.912 | 0 |
| 3015057 | Respiratory syncytial virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 0 |
| 3023849 | Yersinia enterocolitica Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 0 |
| 586526 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.910 | 134,970 |
| 37021547 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 3031852 | SARS coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 109,410 |
| 647635 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.910 | 0 |
| 3024614 | Yersinia enterocolitica O:3 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.909 | 0 |
| 706165 | SARS-related coronavirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.909 | 63,750 |
| 3010055 | Treponema pallidum Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 0 |
| 3037089 | Francisella tularensis IgG Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.908 | 0 |
| 42528737 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.907 | 0 |
| 36304988 | Human coronavirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.906 | 0 |
| 3008947 | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE |  | 0.905 | 0 |
| 42868409 | Thrombin time.high dose in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.905 | 0 |
| 3042596 | Human coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.905 | 1,730 |
| 3011461 | Vancomycin [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.904 | 138,710 |
| 3042807 | Francisella tularensis IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.904 | 0 |
| 706160 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 220,570 |
| 706161 | SARS-CoV-2 (COVID-19) N gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 11,070 |
| 723472 | SARS-related coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 0 |
| 1616334 | Vancomycin [Mass/volume] in Serum or Plasma --2 hours post dose | LOINC | TRUE | mg/L | 0.901 | 0 |
| 3040606 | Yersinia sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.901 | 0 |
| 646880 | Yersinia enterocolitica O:3 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.901 | 0 |
| 3028504 | Yersinia enterocolitica O:9 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.900 | 0 |
| 3030930 | Rheumatoid factor IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 43,860 |
| 36303657 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 44787116 | Middle East respiratory syndrome coronavirus (MERS-CoV) N2 gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.898 | 0 |
| 3007124 | Reticulocytes/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.897 | 2,886,790 |
| 647852 | Yersinia enterocolitica O:9 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.897 | 0 |
| 757677 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.896 | 6,690 |
| 36303355 | Human coronavirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 646343 | ARIPiprazole [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.896 | 0 |
| 706158 | SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 40,630 |
| 1246796 | Rheumatoid factor in serum | SNOMED | TRUE |  | 0.895 | 0 |
| 3016656 | Respiratory syncytial virus IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.895 | 0 |
| 44787115 | Middle East respiratory syndrome coronavirus (MERS-CoV) N3 gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 3042436 | aPTT in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.894 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.893 | 0 |
| 3016102 | Rheumatoid factor IgM [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 58,790 |
| 3003095 | Rheumatoid factor [Units/volume] in Synovial fluid | LOINC | TRUE | 10*3.[iU]/L | 0.892 | 0 |
| 3015490 | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation --2nd specimen | LOINC | TRUE |  | 0.892 | 0 |
| 3037590 | Respiratory syncytial virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.892 | 0 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.891 | 3,020 |
| 3023800 | Rheumatoid factor [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 3,200 |
| 40766287 | aPTT actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.889 | 0 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.888 | 5,898,250 |
| 21492422 | ARIPiprazole [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.888 | 0 |
| 36305830 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 3028566 | Urate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.886 | 0 |
| 3016643 | Respiratory syncytial virus IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.886 | 0 |
| 3052303 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells --after transfusion reaction | LOINC | TRUE |  | 0.886 | 33,610 |
| 3005709 | Yersinia enterocolitica O:5 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.885 | 0 |
| 645187 | Iron [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3008586 | Respiratory syncytial virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.883 | 0 |
| 3023542 | Prothrombin index in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.883 | 2,580 |
| 3038981 | Yersinia enterocolitica O:3 Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.882 | 0 |
| 46236343 | Yersinia enterocolitica O:3 IgG Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.882 | 0 |
| 3045509 | PT and aPTT panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.882 | 160,480 |
| 3052636 | Yersinia enterocolitica O:9 Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.878 | 0 |
| 3039012 | Yersinia enterocolitica O:5 Ab [Presence] in Serum | LOINC | TRUE |  | 0.878 | 0 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 8,190 |
| 1091931 | Rheumatoid Factor IgM and IgA antibody panel - Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 3042845 | Band form neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.876 | 0 |
| 3000307 | PM-SCL extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.876 | 8,210 |
| 3040917 | Yersinia enterocolitica Ab [Presence] in Serum | LOINC | TRUE |  | 0.875 | 0 |
| 3027874 | Urate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.874 | 27,490 |
| 46236344 | Yersinia enterocolitica O:9 IgG Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.874 | 0 |
| 40758897 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.873 | 19,000 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.873 | 359,320 |
| 3009779 | Yersinia enterocolitica O:9 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 0 |
| 3029581 | Direct antiglobulin test.unspecified reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.872 | 928,130 |
| 3039547 | Neutrophil Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.871 | 0 |
| 3039257 | Vancomycin [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.871 | 3,100 |
| 3052968 | aPTT in Platelet poor plasma by Coagulation assay --after addition of APC | LOINC | TRUE | s | 0.870 | 10,610 |
| 647936 | Urate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.870 | 0 |
| 3041269 | Direct antiglobulin test.polyspecific reagent [presence] on Cord red blood cells | LOINC | TRUE |  | 0.870 | 22,270 |
| 40763881 | PM-SCL-100 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.870 | 8,040 |
| 3043203 | Urea [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.869 | 0 |
| 37151752 | Vancomycin mass concentration in serum | SNOMED | TRUE |  | 0.868 | 0 |
| 3040717 | Yersinia enterocolitica O:8 Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 0 |
| 1616911 | Urea [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 3011358 | Neutrophil Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.868 | 0 |
| 3038463 | Food Allergen Mix 74 (Herring+Cod+Plaice+Mackerel) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 0 |
| 40762472 | Vancomycin [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.867 | 0 |
| 3014725 | Band form neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.867 | 141,640 |
| 3027945 | Reticulocytes/Erythrocytes in Blood | LOINC | TRUE | % | 0.866 | 3,837,440 |
| 3035630 | Yersinia enterocolitica O:3 Ab [Titer] in Specimen | LOINC | TRUE | 1 | 0.866 | 75,470 |
| 3026096 | Yersinia enterocolitica O:3 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.866 | 0 |
| 3003810 | PM-SCL extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.865 | 2,040 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.865 | 72,776,170 |
| 3022519 | Antithrombin [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.865 | 5,430 |
| 3005020 | Calcium carbonate crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.865 | 0 |
| 3044105 | Urea [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | mmol/L | 0.863 | 0 |
| 3027686 | Food Allergen Mix A (Peanut+Cow milk+Egg white+Soybean+Wheat) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.863 | 0 |
| 1091032 | Multiple myeloma minimal residual disease analysis [Presence] in Bone marrow by NAA with non-probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 3016906 | Vancomycin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.862 | 0 |
| 3046728 | Iron [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.861 | 2,930 |
| 3024641 | Urea nitrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.861 | 1,499,880 |
| 3010424 | Ferritin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.859 | 132,980 |
| 3053158 | Urea [Moles/volume] in Dialysis fluid --overnight | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 3013176 | aPTT normal/actual in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.859 | 1,148,610 |
| 46235781 | Urea [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 1260040 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells from Fetus | LOINC | TRUE |  | 0.858 | 0 |
| 3008520 | Urate [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.858 | 1,860 |
| 3010475 | Direct antiglobulin test.complement specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.858 | 21,140 |
| 3048415 | Thrombin time in Platelet poor plasma by Coagulation assay --after addition of heparinase | LOINC | TRUE | s | 0.857 | 1,250 |
| 3044922 | Food Allergen Mix 26 (Peanut+Cow milk+Egg white+Mustard) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.855 | 0 |
| 1761539 | Cariprazine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.854 | 0 |
| 40758898 | Direct antiglobulin test.IgM specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.854 | 0 |
| 1092287 | PM-SCL-100 Ab [Units/volume] in Serum | LOINC | TRUE | [iU]/L | 0.852 | 0 |
| 3041154 | Reticulocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.851 | 17,700 |
| 3002681 | Prothrombin Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.850 | 0 |
| 3009176 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.850 | 0 |
| 3004817 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 1091122 | Band form neutrophils [Presence] in Blood | LOINC | TRUE |  | 0.850 | 0 |
| 3030225 | Food Allergen Mix 26 (Peanut+Cow milk+Egg white+Mustard) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 42868413 | Food Allergen Mix fx73 (Beef+Chicken+Pork) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 1989444 | Band form neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.849 | 0 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.848 | 795,060 |
| 42528735 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.848 | 0 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.848 | 42,560 |
| 40758896 | Direct antiglobulin test.IgA specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.847 | 2,180 |
| 3021862 | Iron [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.845 | 78,030 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.843 | 31,430 |
| 36304167 | Respiratory pathogens panel - Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.843 | 0 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.842 | 0 |
| 646647 | Antithrombin Ag [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.842 | 0 |
| 3043745 | Rheumatoid factor [Presence] in Serum | LOINC | TRUE |  | 0.842 | 580,460 |
| 40762049 | Direct antiglobulin test.complement C3b+C4d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.841 | 6,500 |
| 3009628 | Neutrophil cytoplasmic Ab [Presence] in Serum | LOINC | TRUE |  | 0.840 | 121,560 |
| 44816894 | Food Allergen Mix 7A (Peanut+Cow milk+Egg white+Soybean+Wheat+Rice) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.840 | 0 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.840 | 35,660 |
| 43533736 | Food Allergen Mix 18 (Peanut+Soybean+Peas) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.839 | 0 |
| 3030714 | Food Allergen Mix 27 (Hazelnut+Codfish+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 3032532 | Neutrophil Ab [Presence] in Serum by Flow cytometry (FC) | LOINC | TRUE |  | 0.837 | 2,020 |
| 645974 | Neutrophil Ab [Measurement] in Serum | LOINC | FALSE |  | 0.836 | 0 |
| 21493146 | Food Allergen Mix 26 (Peanut+Cow milk+Egg white+Mustard) IgE Ab RAST class [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.836 | 0 |
| 37170701 | Pm-1 (polymyositis-scleroderma) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.836 | 0 |
| 3041679 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.835 | 0 |
| 3010645 | SCL-70 extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.835 | 372,910 |
| 40759840 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.834 | 0 |
| 42528736 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab RAST class [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.834 | 0 |
| 3965405 | PM-SCL-100 extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.834 | 0 |
| 36305535 | Cytomegalovirus DNA [Presence] in Bone marrow by NAA with probe detection | LOINC | TRUE |  | 0.834 | 0 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.833 | 0 |
| 3012713 | Urate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.833 | 0 |
| 3026797 | Rheumatoid factor [Titer] in Serum | LOINC | TRUE | 1 | 0.833 | 174,500 |
| 1761365 | Brexpiprazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.833 | 0 |
| 1616739 | Blood pressure panel 24 hour mean | LOINC | TRUE |  | 0.832 | 0 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.832 | 8,090 |
| 40762373 | Cardiac stress echo study | LOINC | TRUE |  | 0.831 | 0 |
| 3028846 | Blood pressure device panel | LOINC | TRUE |  | 0.831 | 0 |
| 36660231 | Paraneoplastic Ab panel - Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.830 | 0 |
| 4014495 | Reticulocyte count, manual | SNOMED | TRUE |  | 0.830 | 2,404,050 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.829 | 0 |
| 42868509 | Bacteroides fragilis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.829 | 0 |
| 3042301 | Urate [Moles/volume] in Synovial fluid | LOINC | TRUE | umol/L | 0.828 | 0 |
| 646959 | Rheumatoid factor [Measurement] in Serum | LOINC | FALSE |  | 0.828 | 0 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.828 | 0 |
| 21491327 | Allopurinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 0 |
| 42868508 | Klebsiella oxytoca DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.826 | 17,460 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.825 | 109,190 |
| 36203196 | Neutrophil membrane Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.824 | 0 |
| 3003195 | risperiDONE [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.823 | 4,360 |
| 36304010 | Dehydroaripiprazole [Mass/volume] in Serum or Plasma by Confirmatory method | LOINC | TRUE | ug/L | 0.822 | 0 |
| 1092120 | Neutrophil membrane Ab [Presence] in Serum or Plasma by Agglutination | LOINC | TRUE |  | 0.822 | 0 |
| 3033658 | Prothrombin time (PT) actual/Normal | LOINC | TRUE | % | 0.821 | 8,572,880 |
| 4194579 | 24 hour blood pressure | SNOMED | TRUE |  | 0.821 | 0 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.820 | 0 |
| 43055558 | PM-SCL-75 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.819 | 0 |
| 44787040 | Reticulocytes/Erythrocytes in Cord blood by Automated count | LOINC | TRUE | % | 0.819 | 26,070 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.818 | 0 |
| 3016005 | Antithrombin Ag [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | mg/L | 0.817 | 15,100 |
| 40758705 | QUEtiapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.816 | 0 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.816 | 0 |
| 3024019 | Plasmin inhibitor actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.816 | 0 |
| 646665 | PM-SCL extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.815 | 0 |
| 3022600 | Neutrophil cytoplasmic IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.815 | 186,780 |
| 3050238 | Crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.814 | 29,520 |
| 3041133 | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.814 | 0 |
| 3052524 | SCL-70 extractable nuclear IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.814 | 69,650 |
| 42868504 | Streptococcus sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.812 | 17,280 |
| 3008009 | Antithrombin Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.812 | 25,090 |
| 3049710 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after addition of bovine thrombin | LOINC | TRUE | s | 0.811 | 2,030 |
| 36304411 | PM-SCL-100 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.811 | 3,060 |
| 3025245 | SCL-70 extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.810 | 175,860 |
| 40763938 | Paraneoplastic Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.808 | 3,100 |
| 3028973 | Iron [Mass/volume] in Serum or Plasma --7th specimen | LOINC | TRUE | ug/L | 0.807 | 0 |
| 3038864 | risperiDONE [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.807 | 0 |
| 40758546 | Short blood pressure panel | LOINC | TRUE |  | 0.807 | 0 |
| 3033067 | Iron [Mass/volume] in Serum or Plasma --8th specimen | LOINC | TRUE | ug/L | 0.806 | 0 |
| 42868507 | Staphylococcus haemolyticus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.806 | 0 |
| 21491816 | Respiratory pathogens DNA and RNA panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.806 | 1,550 |
| 46235810 | Reticulocytes.hypochromic/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.805 | 0 |
| 3030122 | Iron [Mass/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 36204233 | Herpes virus 6 DNA [Presence] in Bone marrow by NAA with probe detection | LOINC | TRUE |  | 0.804 | 0 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.804 | 0 |
| 3041578 | Trifluoperazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.804 | 0 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.803 | 7,810 |
| 3040370 | OLANZapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.802 | 0 |
| 46236739 | Respiratory pathogens DNA and RNA 14 panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.802 | 1,260 |
| 3036701 | Epstein Barr virus DNA [Presence] in Bone marrow by NAA with probe detection | LOINC | TRUE |  | 0.801 | 0 |
| 46235796 | Respiratory pathogens DNA and RNA 4 panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.801 | 0 |
| 46235366 | Rheumatoid arthritis disease activity panel - Serum or Plasma by VectraDA | LOINC | TRUE |  | 0.800 | 0 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.799 | 25,430,930 |
| 3006804 | Neuronal Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.799 | 0 |
| 3024253 | Rheumatoid factor [Titer] in Serum by Nephelometry | LOINC | TRUE | 1 | 0.798 | 32,800 |
| 21493328 | Respiratory pathogens DNA and RNA panel - Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.797 | 0 |
| 42529059 | PM-SCL-100 IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.796 | 0 |
| 3000430 | Pyrophosphate crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.796 | 11,990 |
| 3022120 | Rheumatoid factor [Presence] in Body fluid | LOINC | TRUE |  | 0.795 | 0 |
| 3047029 | Rheumatoid factor [Titer] in Body fluid | LOINC | TRUE | 1 | 0.794 | 0 |
| 3041389 | PM-SCL extractable nuclear Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.793 | 0 |
| 36305353 | Listeria monocytogenes DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.792 | 0 |
| 3044609 | Paraneoplastic Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.791 | 3,040 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.791 | 27,120 |
| 36032352 | SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.790 | 0 |
| 42868513 | Candida parapsilosis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.789 | 19,020 |
| 3038874 | Streptococcus pneumoniae DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.789 | 17,690 |
| 3010350 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.789 | 29,030 |
| 3014424 | Cardiac echo study Procedure stress method | LOINC | TRUE |  | 0.788 | 0 |
| 1001735 | Bacteroides fragilis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.788 | 6,430 |
| 3041131 | U1 small nuclear ribonucleoprotein 70kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.787 | 0 |
| 21492987 | Influenza virus A and B Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.787 | 1,550 |
| 4101715 | General health panel | SNOMED | TRUE |  | 0.787 | 61,285,320 |
| 40768829 | Reticulocytes [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.786 | 0 |
| 3966282 | SARS coronavirus 2 and Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.786 | 0 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.786 | 5,203,540 |
| 36303977 | Respiratory pathogens panel - Throat by Immunofluorescence | LOINC | TRUE |  | 0.786 | 0 |
| 3050667 | Rheumatoid Factor and Cyclic Citrullinated Peptide IgG panel [Units/volume] - Serum | LOINC | TRUE |  | 0.786 | 3,300 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.785 | 1,380 |
| 42868505 | Staphylococcus sp.coagulase negative DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.785 | 0 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.783 | 3,940 |
| 1092423 | Bacterial beta-lactam resistance blaZ gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.783 | 0 |
| 3027260 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.783 | 0 |
| 3015825 | Phentermine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.781 | 1,890 |
| 3047159 | Hypnotics [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.781 | 354,480 |
| 3006932 | Cannabinoids [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.778 | 20,704,000 |
| 36304262 | Toxoplasma gondii DNA [Presence] in Bone marrow by NAA with probe detection | LOINC | TRUE |  | 0.776 | 0 |
| 3032785 | Parvovirus B19 DNA [Presence] in Bone marrow by NAA with probe detection | LOINC | TRUE |  | 0.775 | 0 |
| 3036363 | Urate crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.775 | 24,490 |
| 40766039 | PM-SCL extractable nuclear Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.775 | 0 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.775 | 13,580 |
| 646314 | Respiratory syncytial virus Ag [Measurement] in Nasopharynx | LOINC | FALSE |  | 0.774 | 0 |
| 44817131 | Antipsychotics [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.774 | 10,310 |
| 3023596 | Amphetamines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.773 | 8,191,070 |
| 37393424 | Rheumatoid arthritis screening test | SNOMED | TRUE |  | 0.772 | 0 |
| 44789342 | Rheumatoid arthritis test | SNOMED | TRUE |  | 0.772 | 0 |
| 40766026 | Nuclear Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.770 | 0 |
| 3011402 | Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.767 | 246,110 |
| 36303714 | Connective tissue autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.766 | 0 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.764 | 6,580,830 |
| 4064383 | Rheumatoid arthritis screening | SNOMED | TRUE |  | 0.764 | 34,030 |
| 1001552 | ALPRAZolam [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.762 | 0 |
| 3044016 | Orthostatic blood pressure panel | LOINC | TRUE |  | 0.761 | 0 |
| 3012767 | Neuronal Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.757 | 0 |
| 3038586 | HTLV I Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.756 | 0 |
| 3038863 | HTLV II Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.755 | 0 |
| 3045465 | Mycoplasma fermentans DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.754 | 0 |
| 1450315 | Minimum 24 hour blood pressure | SNOMED | TRUE |  | 0.753 | 0 |
| 40758308 | Calcium phosphate crystals [Presence] in Specimen by Light microscopy | LOINC | TRUE |  | 0.752 | 0 |
| 3034672 | Mycoplasma hominis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.752 | 34,810 |
| 3046513 | Cardiolipin IgA and IgG and IgM panel - Serum | LOINC | TRUE |  | 0.752 | 26,040 |
| 3012487 | Cardiolipin IgG and IgM panel - Serum | LOINC | TRUE |  | 0.752 | 11,570 |
| 3022683 | Crystals [type] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.752 | 158,900 |
| 4236249 | Stress echocardiography test interpretation | SNOMED | TRUE |  | 0.749 | 0 |
| 3033235 | Herpes virus 8 DNA [#/volume] (viral load) in Bone marrow by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.749 | 0 |
| 3027467 | Mycoplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.743 | 43,790 |
| 3022327 | Calcium phosphate crystals [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.739 | 851,460 |
| 3007501 | Calcium carbonate crystals [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.735 | 1,884,030 |
| 45770187 | Self-monitoring of blood pressure | SNOMED | TRUE |  | 0.734 | 103,710 |
| 3045520 | Calcium bilirubinate crystals [Presence] in Bile fluid by Light microscopy | LOINC | TRUE |  | 0.732 | 0 |
| 4065263 | Ambulatory blood pressure recording | SNOMED | TRUE |  | 0.728 | 981,970 |
| 3040997 | Urate crystals [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.726 | 1,170 |
| 1450303 | Average 24 hour blood pressure | SNOMED | TRUE |  | 0.725 | 0 |
| 4077808 | Screening - health check | SNOMED | TRUE |  | 0.718 | 86,480 |
| 4197167 | 24 hour systolic blood pressure | SNOMED | TRUE |  | 0.718 | 0 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.715 | 0 |
| 3038023 | Reticulin Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.715 | 190,300 |
| 3004861 | Intercellular substance Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.715 | 1,130 |
| 3018099 | Collagen type 1 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.714 | 0 |
| 3052628 | Collagen type 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.711 | 0 |
| 3035942 | Collagen type 4 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.711 | 0 |
| 4159701 | FIRST screening test | SNOMED | TRUE |  | 0.710 | 0 |
| 3015684 | Reticulin IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.709 | 5,340 |
| 44806419 | Blood screening test | SNOMED | TRUE |  | 0.704 | 45,880 |
| 3000561 | Reticulin IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.704 | 0 |
| 3002044 | Basement membrane Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.703 | 2,230 |
| 42868728 | Nuclear IgG Ab [Ratio] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.703 | 80,590 |
| 4136881 | Blood pressure recorded by patient at home | SNOMED | TRUE |  | 0.697 | 0 |
| 36203185 | Blood pressure panel with all children optional | LOINC | TRUE |  | 0.692 | 0 |
| 4149382 | Endocrine/metabolic screening | SNOMED | TRUE |  | 0.691 | 2,214,620 |
| 4065035 | Adult screening | SNOMED | TRUE |  | 0.690 | 1,547,010 |
| 3033145 | Hemoglobin A1c measurement device panel | LOINC | TRUE |  | 0.686 | 1,410 |
| 4339534 | Obstetric panel | SNOMED | TRUE |  | 0.683 | 0 |
| 4258412 | Echocardiography test interpretation | SNOMED | TRUE |  | 0.673 | 0 |
| 46235184 | Cardiac stress test EKG study Type | LOINC | TRUE |  | 0.672 | 17,430 |
| 40758534 | Heart failure tracking panel | LOINC | TRUE |  | 0.671 | 0 |
| 3051560 | Endocrine newborn screening panel | LOINC | TRUE |  | 0.670 | 0 |
| 4182854 | Kidney panel | SNOMED | TRUE |  | 0.669 | 0 |
| 3019512 | Cardiac stress study Procedure | LOINC | TRUE |  | 0.653 | 0 |
| 4234466 | Cardiovascular stress test interpretation | SNOMED | TRUE |  | 0.650 | 0 |
| 4181448 | Pharmacologic and exercise stress test | SNOMED | TRUE |  | 0.640 | 0 |
| 4261794 | Electrocardiogram with exercise test | SNOMED | TRUE |  | 0.633 | 220,900 |
| 4236565 | Transthoracic echocardiography test interpretation | SNOMED | TRUE |  | 0.630 | 0 |
| 3012900 | Fluid intake urinary bladder irrigation 1 hour | LOINC | TRUE |  | 0.630 | 0 |
| 3016750 | Collection duration of Urine | LOINC | TRUE | h | 0.617 | 1,005,460 |
| 3036289 | Fluid intake urinary bladder irrigation 12 hour | LOINC | TRUE |  | 0.612 | 0 |
| 3037423 | Fluid intake urinary bladder irrigation 24 hour | LOINC | TRUE |  | 0.611 | 0 |
| 3008117 | Fluid intake urinary bladder irrigation 10 hour | LOINC | TRUE |  | 0.604 | 0 |
| 3018421 | Fluid intake urinary bladder irrigation 8 hour | LOINC | TRUE |  | 0.598 | 0 |
| 4092644 | Rate of urinary bladder filling | SNOMED | TRUE |  | 0.586 | 0 |
| 3025704 | Body temperature - Urinary bladder | LOINC | TRUE |  | 0.571 | 32,240 |
| 3010804 | Urinary bladder Length by US | LOINC | TRUE |  | 0.569 | 0 |
| 3035875 | Fluid intake urinary bladder irrigation Estimated | LOINC | TRUE |  | 0.566 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2324 | -merscov |  |  | 329 | 257 | 100% | name | 100 |  |  | N[11] | NEG 70% |  |  |  |  | MERS coronavirus RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 2325 | -pmscl10 |  |  | 194 | 176 | 100% | name | 100 |  |  |  |  |  |  |  |  | PM-Scl 100kD Ab [Presence] in Serum |
| 2326 | -pmscl75 |  |  | 271 | 240 | 100% | name | 100 |  |  |  |  |  |  |  |  | PM-Scl 75kD Ab [Presence] in Serum |
| 2327 | -rescov |  |  | 227 | 163 | 100% | name | 100 |  |  |  |  |  |  |  |  | Coronavirus RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 2328 | -respcv19 |  |  | 197 | 193 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 2329 | -rsv |  |  | 220 | 211 | 100% | name | 100 |  |  |  | POS 4%, NEG 96% |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 2330 | b-blapcr |  |  | 138 | 102 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Beta-lactamase gene [Presence] in Blood by NAA with probe detection |
| 2331 | b-neuvspr |  |  | 257 | 174 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Neutrophil Ab [Presence] in Blood |
| 2332 | bm-mmpcr |  |  | 128 | 108 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Multiple myeloma DNA [Presence] in Bone marrow by NAA with probe detection |
| 2333 | e-reti-ma | % | % | 227 | 56 | 100% | name+unit | 0 |  |  | N[119] |  |  |  | Erythrocyte | Macro | Reticulocytes/100 erythrocytes in Blood by Manual |
| 2334 | e-sprcoom |  |  | 118 | 61 | 100% | name | 100 |  |  |  | POS 92% |  |  | Erythrocyte |  | Direct antiglobulin test.polyvalent reagent [Presence] on Red Blood Cells |
| 2335 | fs-rauta | umol/l | umol/l | 156 | 123 | 90% | name+unit+values | 0 | [6, 8, 10, 12, 14, 16, 18, 21, 26] | AF[9,34] AM[9,34] | N[113] |  |  |  | Fasting serum |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 2336 | l-sauva | % | % | 4828 | 1346 | 95% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 3.5, 6] | AF[1,6] AM[1,6] MM[1,5] | N[63];A[1648] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 2337 | l-sauva |  |  | 244 | 141 | 5% | name+values | 43.03 | [0, 0, 0, 0, 1, 1, 2, 2.5, 4] | AF[1,6] AM[1,6] | N[136];A[62] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 2338 | l-sauvat | % | % | 3143 | 1179 | 93% | name+unit+values | 0.03 | [0, 0, 0, 0, 1, 1, 2, 3, 4] | AF[1,6] AM[1,6] | A[1334] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 2339 | l-sauvat |  |  | 224 | 180 | 7% | name | 100 |  | AF[1,6] AM[1,6] |  |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 2340 | li-aitpara |  |  | 318 | 310 | 100% | name | 100 |  |  | N[131] | POS 6%, NEG 70% |  |  | Cerebrospinal fluid |  | Paraneoplastic Ab [Presence] in Cerebral spinal fluid |
| 2341 | mediscrn |  |  | 141 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drug screen [Presence] in Urine |
| 2342 | np-respiag |  |  | 123 | 117 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory virus Ag panel - Nasopharynx |
| 2343 | np-resplaajasiscv19ag |  |  | 125 | 122 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory virus and SARS-CoV-2 Ag panel - Nasopharynx |
| 2344 | p-apttspr | s | s | 146 | 137 | 78% | name+unit+values | 0.68 | [31.4, 32.3, 33.4, 34.9, 35.8, 36.3, 37.3, 38.5, 43.4] | AF[32,39] |  |  |  |  | Plasma |  | aPTT in Platelet poor plasma by Coagulation assay |
| 2345 | p-at3-spr | % | % | 329 | 313 | 73% | name+unit+values | 0 | [87, 91, 95, 98, 100, 103, 107, 110, 116] | AF[87,111] | A[88] |  |  |  | Plasma |  | Antithrombin actual/normal in Platelet poor plasma |
| 2346 | p-at3-spr |  |  | 124 | 118 | 27% | name+values | 5.65 | [91, 95, 99, 101, 104, 106, 108, 112, 116] | AF[87,111] AM[87,111] | A[32] |  |  |  | Plasma |  | Antithrombin actual/normal in Platelet poor plasma |
| 2347 | p-posturea | mmol/l | mmol/l | 1584 | 157 | 92% | name+unit+values | 0.06 | [2.6, 3.2, 3.7, 4.3, 4.8, 5.4, 6.1, 6.8, 8.1] |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 2348 | p-posturea |  |  | 146 | 68 | 8% | name+values | 2.05 | [3, 3, 3, 4, 4, 5, 6, 6, 8] |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 2349 | p-pre-urea | mmol/l | mmol/l | 338 | 35 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 2350 | p-preurea | mmol/l | mmol/l | 2928 | 178 | 90% | name+unit+values | 0 | [11.6, 13.4, 14.9, 16.4, 17.7, 19, 20.4, 22.2, 24.9] |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 2351 | p-preurea |  |  | 327 | 105 | 10% | name+values | 0 | [10, 13, 14, 16, 17, 19, 20, 22, 25] |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 2352 | p-rasuraat | umol/l | umol/l | 153 | 51 | 62% | name+unit | 0 |  |  | A[129] |  |  |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 2353 | p-rauta | umol/l | umol/l | 140 | 91 | 100% | name+unit+values | 0 | [4.8, 6.5, 7.4, 10.3, 12.5, 14.8, 16.7, 21.9, 28.4] |  | A[55] |  |  |  | Plasma |  | Iron [Moles/volume] in Serum or Plasma |
| 2354 | p-reumafa |  |  | 198 | 171 | 75% | name | 100 |  |  |  | BELOW 100% |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 2355 | p-traispr | s | s | 110 | 103 | 20% | name+unit | 100 |  |  |  |  |  |  | Plasma |  | Thrombin time in Platelet poor plasma by Coagulation assay |
| 2356 | p-traispr |  |  | 447 | 408 | 80% | name | 100 |  |  | N[6] |  |  |  | Plasma |  | Thrombin time in Platelet poor plasma by Coagulation assay |
| 2357 | p-tt-spa | % | % | 450 | 400 | 78% | name+unit+values | 0.22 | [62, 74, 80, 87, 92, 97, 102, 110, 122] | AF[72,130] AM[70,130] | N[12];A[120] |  |  |  | Plasma |  | Prothrombin time actual/normal in Platelet poor plasma |
| 2358 | p-tt-spa |  |  | 124 | 120 | 22% | name+values | 12.9 | [77, 84, 89, 96, 101, 107, 113, 120, 128] | AF[75,123] AM[75,123] | A[28] | ABOVE 6% |  |  | Plasma |  | Prothrombin time actual/normal in Platelet poor plasma |
| 2359 | p-urat | umol/l | umol/l | 177 | 95 | 100% | name+unit+values | 0 | [244, 291, 326, 349, 389, 411, 451, 504, 589] | AF[155,400] AM[230,480] | N[111];A[66] |  |  |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 2360 | perus-screen |  |  | 463 | 286 | 100% | name | 100 |  |  |  |  |  |  |  |  | Basic screening panel |
| 2361 | pm-sc1100 |  |  | 376 | 361 | 100% | name | 100 |  |  |  | NEG 67% |  |  |  |  | PM-Scl 100kD Ab [Presence] in Serum |
| 2362 | pm-sc175 |  |  | 376 | 361 | 100% | name | 100 |  |  |  | NEG 66% |  |  |  |  | PM-Scl 75kD Ab [Presence] in Serum |
| 2363 | post-urea | mmol/l | mmol/l | 279 | 31 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 2364 | pt-radjodh |  |  | 272 | 261 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Iodine-131 therapy |
| 2365 | pt-rasukg |  |  | 109 | 104 | 100% | name | 100 |  |  | N[6] |  |  |  | Patient |  | Echocardiography stress |
| 2366 | pt-rr-pa |  |  | 378 | 323 | 100% | name | 100 |  |  |  |  |  |  | Patient | Long-term / prolonged | 24 hour Blood pressure monitoring panel |
| 2367 | pt-rrkoti |  |  | 209 | 124 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Home blood pressure monitoring panel |
| 2368 | pt-tthscr1 |  |  | 145 | 112 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2369 | rajcv19 |  |  | 409 | 329 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 2370 | rauta | umol/l | umol/l | 4737 | 2896 | 97% | name+unit+values | 0 | [5.2, 7.4, 9.2, 10.9, 12.5, 14.2, 16.1, 18.6, 22.9] | AF[9,34] AM[9,34] MM[5,25] | N[3068];A[127];L[1227];H[91] |  |  |  |  |  | Iron [Moles/volume] in Serum or Plasma |
| 2371 | rauta |  |  | 170 | 124 | 3% | name+values | 44.71 | [3, 4.2, 4.9, 5.5, 6, 7.3, 7.9, 8.6, 8.9] |  | A[94] |  |  |  |  |  | Iron [Moles/volume] in Serum or Plasma |
| 2372 | reuma |  |  | 264 | 255 | 100% | name | 100 |  |  |  |  |  |  |  |  | Rheumatoid factor in Serum or Plasma |
| 2373 | s-aripi | nmol/l | nmol/l | 778 | 381 | 69% | name+unit+values | 0.13 | [195, 272.1, 341, 403, 481, 562, 636, 771, 1010] | AF[340,1100] | N[70];A[158];L[26];H[47] |  | S -Aripipratsoli |  | Serum |  | Aripiprazole [Moles/volume] in Serum or Plasma |
| 2374 | s-aripi | ug/l | ug/l | 131 | 95 | 12% | name+unit+values | 0 | [75.9, 115, 138, 176, 199, 221, 258, 317, 475] |  | N[47] |  | S -Aripipratsoli |  | Serum |  | Aripiprazole [Mass/volume] in Serum or Plasma |
| 2375 | s-aripi |  |  | 216 | 137 | 19% | name+values | 46.3 | [162, 238, 370, 500, 584, 649, 776, 963, 1220] | AF[340,1100] AM[340,1100] | N[21];A[39] | BELOW 10% | S -Aripipratsoli |  | Serum |  | Aripiprazole [Moles/volume] in Serum or Plasma |
| 2376 | s-aripipr | nmol/l | nmol/l | 316 | 174 | 65% | name+unit+values | 0 | [234, 358, 426, 515, 602, 669, 774, 890, 1170] |  | N[195];L[29];H[92] |  |  |  | Serum |  | Aripiprazole [Moles/volume] in Serum or Plasma |
| 2377 | s-aripipr | ug/l | ug/l | 156 | 91 | 32% | name+unit+values | 0 | [79.3, 121, 153, 180, 226, 261, 318, 444, 580] |  | N[92] |  |  |  | Serum |  | Aripiprazole [Mass/volume] in Serum or Plasma |
| 2378 | s-ctdscr |  |  | 123 | 121 | 100% | name+values | 15.45 | [0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.3, 0.4, 1.2] |  | H[15] | NEG 11% |  |  | Serum |  | Connective tissue disease Ab [Ratio] in Serum |
| 2379 | s-frtuaba |  |  | 149 | 127 | 100% | name | 100 |  |  |  | NEG 89% |  |  | Serum |  | Francisella tularensis IgA Ab [Presence] in Serum |
| 2380 | s-pm-scl | u/ml | u/ml | 166 | 161 | 56% | name+unit+values | 0 | [1, 1, 1, 1, 1, 1, 2, 2, 3] | AF[,7] AM[,7] | A[6] |  |  |  | Serum |  | PM-Scl Ab [Units/volume] in Serum |
| 2381 | s-pm-scl |  |  | 129 | 126 | 44% | name | 100 |  |  |  |  |  |  | Serum |  | PM-Scl Ab in Serum |
| 2382 | s-reumapa |  |  | 172 | 167 | 100% | name | 100 |  |  | N[7] |  |  |  | Serum |  | Rheumatoid arthritis panel - Serum |
| 2383 | s-rsvcf | titre | titre | 605 | 521 | 58% | name+unit+values | 0 | [8, 8, 8, 8, 8, 16, 16, 32, 32] |  | N[11];H[6] |  |  |  | Serum |  | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation |
| 2384 | s-rsvcf |  |  | 447 | 395 | 42% | name | 91.05 |  |  | N[27] | BELOW 84% |  |  | Serum |  | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation |
| 2385 | s-ruoat | u/ml | u/ml | 123 | 122 | 36% | name+unit+values | 0 | [0.11, 0.12, 0.13, 0.16, 0.19, 0.24, 0.33, 0.41, 0.75] |  | A[6];H[29] |  |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 2386 | s-ruoat |  |  | 223 | 222 | 64% | name | 100 |  |  |  |  |  |  | Serum |  | Food allergen mix IgE Ab in Serum |
| 2387 | s-ruokryh | u/ml | u/ml | 102 | 100 | 59% | name+unit+values | 0 | [0.02, 0.03, 0.04, 0.05, 0.07, 0.13, 0.15, 0.23, 0.42] | AF[,0.35] AM[,0.35] | H[8] |  |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 2388 | s-trpaab,s-tpha |  |  | 125 | 86 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Treponema pallidum Ab [Presence] in Serum |
| 2389 | s-vancom | mg/l | mg/l | 138 | 37 | 100% | name+unit | 0 |  |  | A[54] |  |  |  | Serum |  | Vancomycin [Mass/volume] in Serum or Plasma |
| 2390 | s-ye-col3 |  |  | 265 | 260 | 98% | name | 100 |  |  |  | NEG 63%, BELOW 32% |  |  | Serum |  | Yersinia enterocolitica O3 Ab in Serum |
| 2391 | s-ye-col9 |  |  | 262 | 257 | 98% | name | 100 |  |  |  | NEG 66%, BELOW 32% |  |  | Serum |  | Yersinia enterocolitica O9 Ab in Serum |
| 2392 | s-ypstu1a |  |  | 116 | 111 | 100% | name | 100 |  |  | N[17] | NEG 9%, BELOW 77% |  |  | Serum |  | Yersinia pseudotuberculosis 1a Ab [Titer] in Serum |
| 2393 | sars-cov-2 |  |  | 119 | 104 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 2394 | sy-alitsvr |  |  | 181 | 133 | 100% | name | 100 |  |  |  |  |  |  | Synovial fluid |  | Calcium crystals [Presence] in Synovial fluid by Alizarin red stain |
| 2395 | u-rakkoai | h | h | 373 | 242 | 100% | name+unit+values | 0 | [3, 4, 4, 4, 5, 6, 7, 8, 8] |  |  |  |  |  | Urine |  | Urine bladder incubation [Time] |

