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
Here is group 1104.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 1.000 | 10,283,980 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 1.000 | 622,250 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 6,801,420 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 1.000 | 362,010,460 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 2,559,630 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 1.000 | 10,082,680 |
| 3019284 | Hepatitis B virus surface Ag [Presence] in Serum | LOINC | TRUE |  | 1.000 | 13,563,770 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 1.000 | 11,820,360 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 2,402,890 |
| 3035999 | Lactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 1.000 | 16,790 |
| 3023383 | Lactate [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 375,926,800 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 280,827,340 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 282,512,310 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 67,064,170 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 4,832,210 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3044254 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 666,060 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 118,510 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 38,655,570 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 3005156 | Respiratory syncytial virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.984 | 59,790 |
| 648689 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.970 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 37021152 | Respiratory syncytial virus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 1,529,540 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3028459 | Influenza virus A Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.965 | 19,620 |
| 3000108 | Respiratory syncytial virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 59,780 |
| 1091042 | Respiratory syncytial virus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 36203323 | Respiratory syncytial virus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 263,600 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.960 | 0 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 1176171 | Respiratory syncytial virus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.956 | 0 |
| 3017797 | Hepatitis B virus surface Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 2,521,900 |
| 3010557 | Basophils+Eosinophils+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.951 | 150,000 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.948 | 613,875,770 |
| 3965617 | Respiratory syncytial virus A RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 1091048 | Respiratory syncytial virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 21492988 | Influenza virus A Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.938 | 42,890 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 3012646 | Influenza virus A+B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.933 | 3,750 |
| 3024400 | Influenza virus A Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.932 | 749,210 |
| 3002523 | Influenza virus A Ag [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 48,790 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.925 | 55,200 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3019510 | Hepatitis B virus surface Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.922 | 5,099,370 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 3025022 | Lactate [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.917 | 4,620 |
| 3049865 | Hepatitis B virus surface IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 0 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.915 | 16,700 |
| 3031579 | Sodium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.914 | 229,070 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3040757 | Calcium [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 23,396,520 |
| 3042397 | Hepatitis B virus surface Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.910 | 24,450 |
| 3010910 | Erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.910 | 11,519,080 |
| 3021879 | Hepatitis B virus core Ab [Presence] in Serum | LOINC | TRUE |  | 0.910 | 2,588,590 |
| 3006453 | Hepatitis B virus surface Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 1,970,780 |
| 44816931 | D-Lactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.909 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.907 | 102,780 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.907 | 880,220 |
| 3010064 | Influenza virus A+B Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.906 | 18,110 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 143,776,910 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 21,580 |
| 3031219 | Potassium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.905 | 228,640 |
| 3006906 | Calcium [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.904 | 385,861,400 |
| 37208994 | Hepatitis B virus surface antigen presence in serum | SNOMED | TRUE |  | 0.904 | 0 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 1,440,160 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.903 | 1,890 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.903 | 0 |
| 1091321 | Hemoglobin [Mass/volume] in Venous blood by calculation | LOINC | TRUE | g/L | 0.903 | 0 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 836,870 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.902 | 4,651,140 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.901 | 15,180,960 |
| 3002864 | Erythrocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.900 | 4,886,040 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 1002216 | Hemoglobin [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 43054990 | Influenza virus A and B Ag [Identifier] in Specimen by Rapid immunoassay | LOINC | TRUE |  | 0.898 | 11,360 |
| 3004563 | Hepatitis B virus surface Ag [Presence] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE |  | 0.898 | 496,700 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.898 | 221,540 |
| 3046524 | Influenza virus A Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.897 | 59,320 |
| 21490721 | Hemoglobin [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.894 | 7,220 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 40762125 | Lactate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.893 | 489,350 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 1,900 |
| 3012817 | Influenza virus A+B+C Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.893 | 0 |
| 40757371 | Influenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.893 | 0 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.892 | 3,715,640 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.890 | 827,210 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.890 | 11,507,800 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.890 | 28,332,170 |
| 3045115 | Hepatitis B virus core IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.890 | 146,190 |
| 3006239 | Hemoglobin [Mass/volume] in Arterial blood by Oximetry | LOINC | TRUE | g/L | 0.890 | 934,310 |
| 46235392 | Hemoglobin [Mass/volume] in Venous blood by Oximetry | LOINC | TRUE | g/L | 0.889 | 97,550 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.887 | 213,920,280 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 3,885,950 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.886 | 220,887,590 |
| 3052191 | Erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*15/L | 0.886 | 0 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.885 | 5,093,210 |
| 3005162 | Calcium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 5,232,020 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.883 | 21,201,480 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.883 | 0 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.882 | 544,310 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.881 | 2,670 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.881 | 156,950 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.881 | 3,680,570 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.879 | 220,404,730 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 267,765,170 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.878 | 1,185,480 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.877 | 0 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 0.877 | 197,850 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.876 | 211,150 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3027017 | Erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*12/L | 0.875 | 83,150 |
| 40759053 | Lactate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3010834 | Platelets [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.874 | 296,530 |
| 3001657 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood | LOINC | TRUE | 10*9/L | 0.873 | 1,860,570 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3009179 | Lactate [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.872 | 0 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 645703 | Hemoglobin [Measurement] in Arterial blood | LOINC | FALSE |  | 0.871 | 0 |
| 3013806 | Calcium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.870 | 30,270 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.869 | 2,658,390 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 649284 | Hemoglobin [Measurement] in Venous blood | LOINC | FALSE |  | 0.868 | 0 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.868 | 237,200 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.868 | 1,687,850 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.868 | 144,830 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 3043948 | Calcium [Moles/volume] in Serum or Plasma --pre XXX challenge | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 3035132 | Ketones [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.866 | 233,350 |
| 3013149 | Basophils+Eosinophils+Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.865 | 55,060 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.864 | 33,315,770 |
| 3031586 | Platelets [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.863 | 9,187,420 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.862 | 5,921,990 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 647477 | Ketones [Measurement] in Urine | LOINC | FALSE |  | 0.858 | 0 |
| 1092445 | Erythrocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.857 | 0 |
| 3032543 | Calcium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.857 | 0 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.857 | 2,900 |
| 3004064 | Calcium [Moles/volume] corrected for total protein in Serum or Plasma | LOINC | TRUE | mmol/L | 0.857 | 439,500 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.857 | 11,540 |
| 3020059 | Calcium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.855 | 2,606,180 |
| 3015233 | Abnormal lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.855 | 5,924,150 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 37169118 | Lactate molar concentration in CSF | SNOMED | TRUE |  | 0.853 | 0 |
| 3007357 | Lymphoma cells/Leukocytes in Blood | LOINC | TRUE | % | 0.852 | 0 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3026820 | Hemoglobin [Mass/volume] in Venous cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3003556 | Acetoacetate [Presence] in Urine | LOINC | TRUE |  | 0.852 | 0 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.849 | 1,809,660 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.849 | 0 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 5,898,250 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.847 | 142,440,150 |
| 3040005 | Erythroid cells [#/volume] in Blood or Marrow | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 3044637 | Erythrocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.846 | 2,430 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 40771454 | Erythrocytes [#/volume] by Light microscopy in Urine sediment collected for unspecified duration | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.841 | 15,200 |
| 3038141 | Acute hepatitis 2000 panel - Serum | LOINC | TRUE |  | 0.841 | 0 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 3,530 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.840 | 368,958,620 |
| 3027475 | Erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.840 | 91,870 |
| 1616298 | Platelets [#/volume] in Blood by Automated count.optical | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.838 | 1,878,280 |
| 3009015 | Lactate [Moles/volume] in Synovial fluid | LOINC | TRUE | mmol/L | 0.837 | 0 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.834 | 6,710 |
| 3005836 | Basophils+Eosinophils+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.833 | 150,000 |
| 3019518 | Acetone [Presence] in Urine | LOINC | TRUE |  | 0.833 | 39,870 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.832 | 136,230 |
| 3026514 | Neutrophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.832 | 36,630 |
| 46237023 | Hepatitis B virus core and surface Ab and surface Ag panel - Serum | LOINC | TRUE |  | 0.832 | 0 |
| 3032459 | Ketones [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.831 | 3,753,420 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.828 | 18,073,290 |
| 3027995 | Electrolytes 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.827 | 23,910 |
| 46235425 | Hepatitis B virus little e Ag and Ab panel - Serum | LOINC | TRUE |  | 0.827 | 0 |
| 646144 | Platelets [Measurement] in Blood | LOINC | FALSE |  | 0.826 | 0 |
| 3039827 | Platelets [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.826 | 11,552,610 |
| 46234839 | Creatinine [Moles/volume] in Vitreous fluid | LOINC | TRUE | umol/L | 0.826 | 0 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.823 | 0 |
| 3023858 | Phenylketones [Presence] in Urine | LOINC | TRUE |  | 0.822 | 0 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.821 | 184,384,600 |
| 3031745 | Lymphocytes Plasmacytoid/Leukocytes in Blood | LOINC | TRUE | % | 0.820 | 20,370 |
| 3029461 | Hemoglobin [Mass/volume] in Arterial cord blood by calculation | LOINC | TRUE | g/L | 0.818 | 5,240 |
| 3013498 | Variant lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.818 | 7,261,480 |
| 40757440 | Lactate/Pyruvate [Molar ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.818 | 3,820 |
| 3051266 | Erythrocytes.non-dysmorphic [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.815 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.813 | 0 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 0.812 | 0 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.810 | 20,710 |
| 1092102 | Creatine, guanidinoacetate and creatinine panel - Serum or Plasma | LOINC | TRUE |  | 0.810 | 0 |
| 43055060 | 4-Hydroxyphenyllactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.808 | 0 |
| 3042527 | Neutrophils.immature/Leukocytes in Blood | LOINC | TRUE | % | 0.804 | 5,527,820 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.804 | 267,035,210 |
| 3039367 | Monocytes+Macrophages/Leukocytes in Blood | LOINC | TRUE | % | 0.803 | 0 |
| 3012113 | Leucine [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.802 | 0 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.800 | 655,680 |
| 36660125 | Hepatitis B virus surface Ag and Hepatitis B virus e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.795 | 0 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.795 | 0 |
| 36660589 | Hepatitis B virus core Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.794 | 0 |
| 36659717 | Hepatitis A virus IgM panel - Serum | LOINC | TRUE |  | 0.794 | 0 |
| 3050932 | Hepatitis A virus Ab panel - Serum | LOINC | TRUE |  | 0.792 | 6,280 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.792 | 276,690,310 |
| 3033735 | Hepatitis A and B and C 7a panel - Serum | LOINC | TRUE |  | 0.791 | 0 |
| 3013950 | Basophils+Eosinophils+Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.788 | 55,330 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.788 | 0 |
| 21492524 | Creatine and guanidinoacetate panel - Serum or Plasma | LOINC | TRUE |  | 0.787 | 0 |
| 36660011 | Hepatitis B virus surface Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.786 | 0 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.775 | 5,911,060 |
| 36304718 | Metabolic panel.dialysis patient - Serum or Plasma | LOINC | TRUE |  | 0.768 | 0 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.755 | 76,920 |
| 3044460 | Amylase and Creatinine clearance panel - Urine and Serum or Plasma | LOINC | TRUE |  | 0.749 | 0 |
| 36031364 | Hyperoxaluria panel - Serum or Plasma | LOINC | TRUE |  | 0.746 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.741 | 684,850 |
| 3044023 | Electrolytes 1998 and Venous pH panel - Serum or Plasma + Blood venous | LOINC | TRUE |  | 0.737 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.732 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4641 | -influenssaavirusantigeeni,vieritutkimus |  |  | 118 | 108 | 100% | name | 100 |  |  |  | NEG 86% |  |  |  |  | Influenza virus A Ag [Presence] in Specimen by Rapid immunoassay |
| 4642 | -kalium,vieritutkimus | mmol/l | mmol/l | 142 | 123 | 100% | name+unit+values | 0 | [3.5, 3.6, 3.8, 3.8, 4, 4.1, 4.1, 4.3, 4.6] |  | A[9] |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 4643 | -kreatiniini,vieritutkimus | umol/l | umol/l | 142 | 123 | 100% | name+unit+values | 0 | [60, 67, 74, 81, 90, 100, 109, 119, 137] |  | A[65] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4644 | -natrium,vieritutkimus | mmol/l | mmol/l | 142 | 123 | 100% | name+unit+values | 0 | [135, 136, 138, 139, 139, 140, 141, 142, 142] |  | A[30] |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 4645 | ab-hb-vt | g/l | g/l | 225 | 144 | 100% | name+unit+values | 0 | [112, 121, 131, 136, 140, 145, 151, 157, 167] |  | A[80] |  |  | Hemoglobiini, vieritutkimus | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 4646 | b-eryt-vt | e12/l | e12/l | 264 | 239 | 100% | name+unit+values | 0.38 | [3.51, 3.86, 4.08, 4.26, 4.44, 4.6, 4.72, 4.86, 5.07] |  | N[187] |  | B -Erytrosyytit, vieritutkimus |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 4647 | b-kalium,vieritutkimus | mmol/l | mmol/l | 445 | 266 | 100% | name+unit+values | 0 | [3.4, 3.7, 3.8, 3.9, 4.1, 4.2, 4.3, 4.5, 4.9] |  | A[59] |  |  |  | Blood |  | Potassium [Moles/volume] in Blood |
| 4648 | b-krea-vt | mmol/l | mmol/l | 155 | 114 | 9% | name+unit+values | 0 | [56, 62, 71, 79, 85, 89, 96, 114, 144] | AF[50,90] AM[60,100] | N[93];L[13];H[49] |  | B -Kreatiniini, vieritutkimus |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 4649 | b-krea-vt | umol/l | umol/l | 1513 | 1091 | 90% | name+unit+values | 0 | [56, 63, 69, 75, 82, 89, 100, 119, 162] |  | N[912];L[108];H[493] |  | B -Kreatiniini, vieritutkimus |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 4650 | b-laktaatti,vieritutkimus | mmol/l | mmol/l | 474 | 278 | 100% | name+unit+values | 0 | [0.8, 0.9, 1, 1.2, 1.3, 1.5, 1.8, 2.2, 2.9] | AF[0.5,1.7] AM[0.5,1.7] | N[29];A[81];H[10] |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 4651 | b-leuk-vt | e9/l | e9/l | 5662 | 3607 | 97% | name+unit+values | 0 | [4.9, 5.7, 6.4, 6.9, 7.6, 8.3, 9.1, 10.3, 12.1] | AF[3.4,8.2] AM[3.4,8.2] | N[1425];A[641];L[38];H[807] |  | B -Leukosyytit, vieritutkimus |  | Blood |  | Leukocytes [#/volume] in Blood |
| 4652 | b-leuk-vt | ng/l | ng/l | 134 | 76 | 2% | name+unit+values | 0 | [4.8, 5.9, 6.6, 7.6, 8, 8.8, 9.7, 10.4, 12.3] |  |  |  | B -Leukosyytit, vieritutkimus |  | Blood |  | Leukocytes [#/volume] in Blood |
| 4653 | b-leukosyytit,vieritutkimus |  |  | 378 | 287 | 100% | name+values | 0.53 | [4.8, 5.8, 6.5, 7.3, 8.1, 8.9, 10, 11.5, 13.3] | AF[3.2,8.2] AM[3.2,8.2] | N[26];A[25] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 4654 | b-natrium,vieritutkimus | mmol/l | mmol/l | 448 | 265 | 100% | name+unit+values | 0 | [132, 135, 137, 139, 140, 141, 142, 143, 145] |  | A[133] |  |  |  | Blood |  | Sodium [Moles/volume] in Blood |
| 4655 | b-neut-vt | e9/l | e9/l | 247 | 222 | 94% | name+unit+values | 0.4 | [2.8, 3.3, 3.8, 4.5, 5.1, 5.7, 6.4, 7.7, 8.6] |  | N[178] |  | B -Neutrofiilit, vieritutkimus |  | Blood |  | Neutrophils [#/volume] in Blood |
| 4656 | b-neutrofiili,erillistutkimuksena | e9/l | e9/l | 38236 | 5922 | 100% | name+unit+values | 0 | [1.17, 1.78, 2.31, 2.81, 3.36, 4.01, 4.82, 6, 8.33] | AF[1.5,6.7] AM[1.5,6.7] | N[26230];A[11741] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 4657 | b-neutrofiili,erillistutkimuksena |  |  | 140 | 94 | 0% | name | 100 |  | AF[1.5,6.7] |  |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 4658 | b-neutrofiilit,vieritutkimus |  |  | 200 | 168 | 100% | name+values | 0.5 | [2.7, 3.3, 4, 4.9, 6.1, 7.1, 8.8, 10.2, 14.2] |  |  |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 4659 | b-perusverenkuva,minidiff,vieritutkimus |  |  | 198 | 185 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC W Differential panel - Blood |
| 4660 | b-tni-vt |  |  | 278 | 203 | 76% | name | 100 |  |  |  | NEG 3%, BELOW 93% | B -Troponiini I, vieritutkimus |  | Blood |  | Troponin I.cardiac [Mass/volume] in Blood |
| 4661 | b-tnt-vt | ng/l | ng/l | 256 | 171 | 4% | name+unit+values | 1.95 | [42, 44, 46, 51, 55, 62, 82, 127, 235] | AF[,50] AM[,50] | N[22];A[133];H[26] |  | B -Troponiini T, vieritutkimus |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 4662 | b-tnt-vt |  |  | 6104 | 4888 | 96% | name+values | 97.84 | [41, 47, 51, 53, 60, 71, 86, 116, 172] |  | N[2282];A[36] | NEG <1%, BELOW 45% | B -Troponiini T, vieritutkimus |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 4663 | b-trom-vt | e9/l | e9/l | 262 | 237 | 100% | name+unit+values | 0.38 | [148, 170, 185, 205, 224, 244, 261, 284, 336] |  | N[217];L[28];H[17] |  | B -Trombosyytit, vieritutkimus |  | Blood |  | Platelets [#/volume] in Blood |
| 4664 | b-troponiinitosoitus |  |  | 106 | 91 | 100% | name | 100 |  |  |  | BELOW 100% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 4665 | fb-leukosyytitpvk:nosatutkimus | e9/l | e9/l | 336 | 236 | 100% | name+unit+values | 0 | [4.4, 4.9, 5.3, 5.7, 5.9, 6.2, 6.8, 7.4, 8.5] | AF[3.4,8.2] AM[3.4,8.2] | N[296];A[40] |  |  |  | Fasting blood; Foreign body / implant |  | Leukocytes [#/volume] in Blood |
| 4666 | hemoglobiini,vieritutkimus | g/l | g/l | 176 | 122 | 79% | name+unit+values | 0 | [97, 108, 120, 127, 135, 140, 144, 149, 157] | AF[117,155] | N[112] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 4667 | kalium,pikatutkimus |  |  | 264 | 156 | 100% | name+values | 0.38 | [3.4, 3.7, 3.8, 3.8, 3.9, 4, 4.1, 4.2, 4.4] |  | L[27] |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 4668 | kalsium,osatutkimus(p-ca) | mmol/l | mmol/l | 167 | 140 | 100% | name+unit+values | 0 | [2.26, 2.3, 2.32, 2.34, 2.37, 2.38, 2.41, 2.43, 2.47] | AF[2.15,2.51] AM[2.15,2.51] | N[156];A[11] |  |  |  |  |  | Calcium [Moles/volume] in Serum or Plasma |
| 4669 | kreatiniini,pikatutkimus |  |  | 313 | 155 | 100% | name+values | 16.93 | [56, 62, 66, 71, 76, 82, 91, 105, 123] |  | L[16];H[63] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4670 | kreatiniiniverestä,vieritutkimuksena |  |  | 104 | 84 | 100% | name+values | 2.88 | [54, 67, 70, 77, 87, 96, 114, 138, 173] |  | N[13] |  |  |  |  |  | Creatinine [Moles/volume] in Blood |
| 4671 | l-lymfosyytit-osuus,vieritutkimus | % | % | 195 | 183 | 100% | name+unit+values | 0 | [12, 16, 20, 22, 24, 27, 31, 34, 38] | AF[20,45] | N[131];L[58];H[6] |  |  |  | Leukocyte |  | Lymphocytes/Leukocytes in Blood |
| 4672 | l-mxd-osuus,vieritutkimus | % | % | 195 | 183 | 100% | name+unit+values | 0 | [5, 6.4, 8, 9, 9, 10, 11, 12, 14] | AF[2,12] | N[158];H[37] |  |  |  | Leukocyte |  | Monocytes+Eosinophils+Basophils/Leukocytes in Blood |
| 4673 | l-neutrofiilit-osuus,vieritutkimus | % | % | 193 | 181 | 100% | name+unit+values | 0 | [51, 55, 60, 64, 67, 69, 71, 75, 79] | AF[40,75] | N[154] |  |  |  | Leukocyte |  | Neutrophils/Leukocytes in Blood |
| 4674 | li-laktaatti,päivystystutkimus | mmol/l | mmol/l | 113 | 84 | 100% | name+unit+values | 0 | [1.4, 1.5, 1.6, 1.8, 2, 2.2, 2.5, 2.9, 3.8] |  | N[36];A[11];H[14] |  |  |  | Cerebrospinal fluid |  | Lactate [Moles/volume] in Cerebral spinal fluid |
| 4675 | natrium,pikatutkimus |  |  | 265 | 157 | 100% | name+values | 0 | [134, 136, 138, 139, 140, 140, 141, 142, 142] |  | L[54] |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 4676 | nestearvot,pikatutkimus |  |  | 263 | 155 | 100% | name | 100 |  |  |  |  |  |  |  |  | Electrolytes and Creatinine panel - Serum or Plasma |
| 4677 | p-kalium,pikatutkimus | mmol/l | mmol/l | 192 | 158 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.5] |  | N[156];L[14] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 4678 | p-kalium,vieritutkimus | mmol/l | mmol/l | 292 | 171 | 75% | name+unit+values | 0 | [3.5, 3.6, 3.8, 3.9, 4, 4.2, 4.3, 4.4, 4.8] | AF[3.5,4.8] AM[3.5,4.8] | N[169];A[41] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 4679 | p-kreatiniini,pikatutkimus | umol/l | umol/l | 192 | 158 | 100% | name+unit+values | 0 | [62, 68, 75, 80, 86, 91, 95, 103, 121] |  | N[119];A[8];H[53] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4680 | p-kreatiniini,vieritutkimus | umol/l | umol/l | 253 | 150 | 77% | name+unit+values | 0 | [50, 59, 65, 70, 78, 86, 99, 124, 158] | AF[50,90] AM[60,100] | N[114];A[85];H[16] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4681 | p-natrium,pikatutkimus | mmol/l | mmol/l | 191 | 158 | 100% | name+unit+values | 0 | [137, 138, 139, 140, 140, 141, 142, 142, 143] |  | N[154];L[14] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 4682 | p-natrium,vieritutkimus | mmol/l | mmol/l | 308 | 176 | 79% | name+unit+values | 0 | [131, 135, 138, 139, 140, 141, 142, 143, 144] | AF[137,144] AM[137,144] | N[131];A[82];L[18] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 4683 | p-nestearvot,pikatutkimus |  |  | 192 | 159 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Electrolytes and Creatinine panel - Serum or Plasma |
| 4684 | p-nestearvot,vieritutkimus |  |  | 452 | 316 | 100% | name | 95.35 |  |  | N[177] |  |  |  | Plasma |  | Electrolytes and Creatinine panel - Serum or Plasma |
| 4685 | p-troponiinit,pikatutkimus | ng/l | ng/l | 179 | 109 | 12% | name+unit+values | 0 | [43, 44, 46, 49, 55, 61, 78, 102, 236] | AF[,50] AM[,50] | N[70];H[76] |  |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4686 | p-troponiinit,pikatutkimus |  |  | 1309 | 938 | 88% | name | 100 |  | AF[,50] AM[,50] | N[1086] | BELOW 99% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4687 | p-troponiinit,vieritesti | ng/l | ng/l | 117 | 76 | 13% | name+unit+values | 0 | [41, 43, 45, 47, 52, 64, 82, 101, 202] |  | A[8];H[54] |  |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4688 | p-troponiinit,vieritesti |  |  | 753 | 539 | 87% | name | 100 |  |  |  | BELOW 100% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4689 | p-troponiinit,vieritutkimus |  |  | 405 | 318 | 92% | name | 96.79 |  | AF[0,50] AM[0,50] | N[161] | BELOW 94% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4690 | p-troponiinit,vieritutkimus,plasmasta |  |  | 309 | 245 | 100% | name | 89 |  |  |  | BELOW 88% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4691 | p-troponiinit:nosoituskoe |  |  | 469 | 394 | 90% | name | 100 |  | AF[0,40] AM[0,40] | N[434] | BELOW 98% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4692 | pf-laktaatti,päivystystutkimus | mmol/l | mmol/l | 179 | 142 | 100% | name+unit+values | 0 | [1.1, 1.2, 1.4, 1.7, 2.2, 2.9, 3.6, 4.7, 8] |  | N[26];A[30];H[55] |  |  |  | Pleural fluid |  | Lactate [Moles/volume] in Pleural fluid |
| 4693 | rsvnhom10,vieritutkimus |  |  | 400 | 381 | 100% | name | 100 |  |  |  | NEG 96% |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 4694 | s-akuutinhepatiittib-viruksentutkimuspaketti |  |  | 164 | 153 | 100% | name | 100 |  |  |  | NEG 52% |  |  | Serum |  | Hepatitis B acute panel - Serum |
| 4695 | s-hepatiittib-virustutkimus |  |  | 201 | 180 | 100% | name | 100 |  |  | N[37] |  |  |  | Serum |  | Hepatitis B virus surface Ag [Presence] in Serum |
| 4696 | troponiinimääritys,tk:ntekemä |  |  | 192 | 155 | 100% | name | 83.85 |  |  | N[35] | BELOW 84% |  |  |  |  | Troponin [Mass/volume] in Serum or Plasma |
| 4697 | troponiinit,pikatutkimus |  |  | 168 | 119 | 93% | name | 100 |  |  |  |  |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4698 | troponiinit,vieritutkimus |  |  | 178 | 144 | 92% | name | 96.63 |  |  |  | BELOW 93% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4699 | u-erytrosyytit(kval),osatutkimus |  |  | 211 | 82 | 100% | name | 79.15 |  |  | N[154];A[57] | POS 27%, NEG 73% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 4700 | u-erytrosyytit,osatutkimus | e6/l | e6/l | 120 | 91 | 100% | name+unit+values | 0 | [3.7, 5.5, 7.8, 10.4, 13.5, 16.5, 21.2, 36.8, 82.5] |  | N[19];A[37] |  |  |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 4701 | u-ketoaineet,vieritutkimus |  |  | 358 | 301 | 100% | name | 94.97 |  |  |  | POS 9%, NEG 66% |  |  | Urine |  | Ketones [Presence] in Urine |
| 4702 | vb-hb-vt | g/l | g/l | 789 | 483 | 62% | name+unit+values | 0 | [111, 125, 132, 138, 143, 147, 152, 159, 166] |  | A[289] |  |  | Hemoglobiini, vieritutkimus | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |
| 4703 | vb-hb-vt |  |  | 417 | 334 | 33% | name+values | 0.24 | [109, 122, 129, 133, 136, 139, 144, 150, 156] |  |  |  |  | Hemoglobiini, vieritutkimus | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |
| 4704 | vb-k-vt |  |  | 378 | 299 | 100% | name+values | 0 | [3.4, 3.6, 3.8, 3.9, 4, 4.1, 4.3, 4.4, 4.6] |  |  |  |  | Kalium, vieritutkimus | Venous blood |  | Potassium [Moles/volume] in Venous blood |
| 4705 | vb-krea-vt |  |  | 123 | 105 | 100% | name+values | 0 | [60, 65, 71, 78, 81, 89, 99, 110, 131] |  |  |  |  | Kreatiniini, vieritutkimus | Venous blood |  | Creatinine [Moles/volume] in Venous blood |
| 4706 | vb-na-vt |  |  | 379 | 301 | 100% | name+values | 0 | [131, 135, 136, 138, 139, 139, 140, 141, 142] |  |  |  |  | Natrium, vieritutkimus | Venous blood |  | Sodium [Moles/volume] in Venous blood |

