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
Here is group 1127.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 24,831,800 |
| 3015235 | Bicarbonate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 953,280 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 1,240,060 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 98,080 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 14,910 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 4,651,140 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 836,870 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 1.000 | 0 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 0.954 | 197,850 |
| 3007628 | Bicarbonate [Moles/volume] standard in Venous blood | LOINC | TRUE | mmol/L | 0.938 | 1,034,110 |
| 3014218 | Bicarbonate [Moles/volume] standard in Arterial blood | LOINC | TRUE | mmol/L | 0.937 | 3,062,860 |
| 3004490 | Bicarbonate [Moles/volume] standard in Capillary blood | LOINC | TRUE | mmol/L | 0.936 | 0 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.931 | 144,830 |
| 3002106 | Lactate [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.918 | 2,740 |
| 3031266 | Glucose [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.913 | 794,670 |
| 3005949 | Lactate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.913 | 27,320 |
| 3033408 | Glucose [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.912 | 348,250 |
| 3035561 | Lactate [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.911 | 277,570 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.908 | 0 |
| 3006576 | Bicarbonate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.904 | 9,677,810 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.903 | 2,402,890 |
| 1616794 | Bicarbonate [Moles/volume] in Central venous blood | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3018650 | Bicarbonate [Moles/volume] in Venous cord blood | LOINC | TRUE | mmol/L | 0.895 | 105,290 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.894 | 3,902,940 |
| 1761753 | Glucose [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.893 | 0 |
| 3025817 | Bicarbonate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.892 | 275,350 |
| 3017809 | Bicarbonate [Moles/volume] in Arterial cord blood | LOINC | TRUE | mmol/L | 0.892 | 584,490 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.878 | 102,780 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.878 | 15,852,820 |
| 1617100 | Bicarbonate [Moles/volume] standard in Central venous blood | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.873 | 0 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.870 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3966401 | Fasting glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.867 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.859 | 3,770 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.858 | 118,510 |
| 3006538 | Bicarbonate [Moles/volume] standard in Mixed venous blood | LOINC | TRUE | mmol/L | 0.855 | 0 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.855 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 648264 | Glucose [Measurement] in Arterial blood | LOINC | FALSE |  | 0.852 | 0 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.850 | 0 |
| 648698 | Glucose [Measurement] in Venous blood | LOINC | FALSE |  | 0.850 | 0 |
| 3041008 | Bicarbonate [Moles/volume] standard in Arterial cord blood | LOINC | TRUE | mmol/L | 0.850 | 0 |
| 3037749 | Bicarbonate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.849 | 41,200 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 40484615 | Measurement of blood gases in arterial cord blood | SNOMED | TRUE |  | 0.848 | 34,410 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.847 | 7,220 |
| 3040637 | Bicarbonate [Moles/volume] standard in Venous cord blood | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.847 | 544,340 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.844 | 2,453,870 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.841 | 28,332,170 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.836 | 1,504,690 |
| 3035173 | Hydrogen ion [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 3016293 | Bicarbonate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.831 | 32,866,510 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.830 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.829 | 534,400 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.824 | 207,270 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.821 | 22,960 |
| 4030799 | Blood gases, capillary measurement | SNOMED | TRUE |  | 0.817 | 7,160 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.815 | 1,655,540 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.812 | 0 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 0.805 | 554,540 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.795 | 0 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.794 | 0 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.787 | 0 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.786 | 0 |
| 44806427 | Umbilical cord blood gas | SNOMED | TRUE |  | 0.783 | 0 |
| 40484161 | Measurement of blood gases in venous cord blood | SNOMED | TRUE |  | 0.782 | 37,530 |
| 3044023 | Electrolytes 1998 and Venous pH panel - Serum or Plasma + Blood venous | LOINC | TRUE |  | 0.779 | 0 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.776 | 2,080,280 |
| 3041849 | Gas panel - Venous cord blood | LOINC | TRUE |  | 0.771 | 4,140 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.770 | 0 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.769 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.766 | 48,240 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.762 | 5,934,010 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.757 | 2,300,850 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.753 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.751 | 0 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.748 | 1,095,870 |
| 40492414 | Measurement of blood gases in mixed venous blood specimen | SNOMED | TRUE |  | 0.732 | 225,280 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.727 | 0 |
| 1260092 | Basic metabolic with hemoglobin and hematocrit panel - Blood | LOINC | TRUE |  | 0.720 | 0 |
| 3964676 | Basic metabolic and hematocrit panel - Blood | LOINC | TRUE |  | 0.720 | 0 |
| 3041230 | Basic metabolic panel - Blood | LOINC | TRUE |  | 0.711 | 938,260 |
| 21493223 | Uroflowmetry panel | LOINC | TRUE |  | 0.708 | 0 |
| 3023550 | FEV1 --post bronchodilation | LOINC | TRUE |  | 0.707 | 163,210 |
| 4294874 | FEV1 after bronchodilation | SNOMED | TRUE |  | 0.707 | 46,980 |
| 42868459 | FEV1/FVC --post bronchodilation | LOINC | TRUE |  | 0.705 | 148,800 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.703 | 0 |
| 3022830 | FEV1 Predicted --post bronchodilation | LOINC | TRUE |  | 0.702 | 8,650 |
| 44811092 | FEV1 (forced expiratory volume in 1 second) after change of bronchodilator | SNOMED | TRUE |  | 0.702 | 0 |
| 3005025 | FEV1 --pre bronchodilation | LOINC | TRUE |  | 0.696 | 646,720 |
| 37473074 | Post-bronchodilator response evaluation by plethysmography | SNOMED | FALSE |  | 0.696 | 0 |
| 3013885 | Electrolytes 3 panel - Body fluid | LOINC | TRUE |  | 0.696 | 0 |
| 738874 | Bronchodilatation test | OMOP Extension | TRUE |  | 0.687 | 0 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.670 | 0 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.668 | 0 |
| 3034937 | Oxygen saturation device panel | LOINC | TRUE |  | 0.665 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5696 | ab-verikaasuanalyysi,perus |  |  | 213 | 158 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas panel - Arterial blood |
| 5697 | ab-verikaasuanalyysi,valtimoveri |  |  | 102 | 67 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas panel - Arterial blood |
| 5698 | ab-verikaasuanalyysilaaja,elektrolyytit,glu,lakt |  |  | 353 | 157 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas and electrolyte and glucose and lactate panel - Arterial blood |
| 5699 | bikarbonaatti(aktuaali),kapi | mmol/l | mmol/l | 3944 | 1562 | 96% | name+unit+values | 0 | [19.2, 21.3, 22.9, 24.1, 25.2, 26.4, 27.8, 29.9, 33.2] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | N[1600];A[296];L[842];H[1206] |  |  |  |  |  | Bicarbonate [Moles/volume] in Capillary blood |
| 5700 | bikarbonaatti(aktuaali),kapi |  |  | 146 | 126 | 4% | name | 100 |  |  |  |  |  |  |  |  | Bicarbonate [Moles/volume] in Capillary blood |
| 5701 | bikarbonaatti(aktuaali),kapillaariveri | mmol/l | mmol/l | 3757 | 1650 | 97% | name+unit+values | 0 | [18.5, 20.6, 22.1, 23.2, 24.2, 25.3, 26.5, 28.1, 30.9] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | N[622];A[952];L[531];H[559] |  |  |  |  |  | Bicarbonate [Moles/volume] in Capillary blood |
| 5702 | bikarbonaatti(aktuaali),kapillaariveri |  |  | 115 | 111 | 3% | name | 100 |  | AF[22,27] AM[22,27] |  |  |  |  |  |  | Bicarbonate [Moles/volume] in Capillary blood |
| 5703 | bikarbonaatti(aktuaali),lask | mmol/l | mmol/l | 195 | 146 | 73% | name+unit+values | 0 | [21.4, 23.6, 24.9, 25.6, 26.4, 27.2, 28.1, 29.2, 30.3] | AM[22,29] | N[133];A[49];L[7];H[6] |  |  |  |  |  | Bicarbonate [Moles/volume] in Venous blood |
| 5704 | bikarbonaatti(aktuaali),laskimoveri | mmol/l | mmol/l | 7825 | 3896 | 96% | name+unit+values | 0 | [21, 23, 24.3, 25.2, 26.2, 27.1, 27.9, 29, 30.7] | AF[22,29] AM[22,29] MF[22,29] MM[22,29] | N[105];A[2565];L[47];H[19] |  |  |  |  |  | Bicarbonate [Moles/volume] in Venous blood |
| 5705 | bikarbonaatti(aktuaali),laskimoveri |  |  | 346 | 307 | 4% | name | 100 |  | AF[22,29] AM[22,29] |  |  |  |  |  |  | Bicarbonate [Moles/volume] in Venous blood |
| 5706 | bikarbonaatti(aktuaali),valt | mmol/l | mmol/l | 750 | 303 | 88% | name+unit+values | 0 | [21.1, 23.1, 24.2, 25.2, 26.1, 27.1, 28.1, 29.4, 31.7] | AF[22,27] AM[22,27] | N[341];A[334];L[15];H[60] |  |  |  |  |  | Bicarbonate [Moles/volume] in Arterial blood |
| 5707 | bikarbonaatti(aktuaali),valt |  |  | 104 | 71 | 12% | name | 100 |  |  |  |  |  |  |  |  | Bicarbonate [Moles/volume] in Arterial blood |
| 5708 | cb-verikaasuanalyysi(po2,pco2,ph,laskenta) |  |  | 207 | 139 | 100% | name | 100 |  |  |  |  |  |  | Capillary blood |  | Blood gas panel - Capillary blood |
| 5709 | cb-verikaasuanalyysi,laaja |  |  | 486 | 263 | 100% | name | 100 |  |  |  |  |  |  | Capillary blood |  | Blood gas and electrolyte panel - Capillary blood |
| 5710 | cb-verikaasuanalyysi,perus |  |  | 155 | 94 | 100% | name | 100 |  |  |  |  |  |  | Capillary blood |  | Blood gas panel - Capillary blood |
| 5711 | glukoosi(verikaasulaite),laskimoveri | mmol/l | mmol/l | 7059 | 3700 | 96% | name+unit+values | 0 | [5, 5.4, 5.8, 6.2, 6.6, 7.1, 7.9, 9.1, 11.6] | AF[4,6] AM[4,6] MF[4,6] MM[4,6] | N[30];A[4548];H[30] |  |  |  |  |  | Glucose [Moles/volume] in Venous blood |
| 5712 | glukoosi(verikaasulaite),laskimoveri |  |  | 318 | 282 | 4% | name | 100 |  | AF[4,6] AM[4,6] |  |  |  |  |  |  | Glucose [Moles/volume] in Venous blood |
| 5713 | glukoosi(verikaasulaite),val | mmol/l | mmol/l | 389 | 143 | 88% | name+unit+values | 0 | [5.3, 5.9, 6.3, 6.8, 7.4, 8, 8.5, 9.2, 11.4] | AF[4,6] AM[4,6] | N[94];A[244] |  |  |  |  |  | Glucose [Moles/volume] in Arterial blood |
| 5714 | kalium(verikaasulaite),plasm | mmol/l | mmol/l | 415 | 164 | 88% | name+unit+values | 0 | [3.4, 3.6, 3.8, 3.9, 4, 4.1, 4.3, 4.5, 5] | AM[3.3,4.8] | N[339];A[68] |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 5715 | kalium(verikaasulaite),plasma | mmol/l | mmol/l | 7877 | 3961 | 94% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4.1, 4.2, 4.3, 4.5, 4.8] | AF[3.3,4.8] AM[3.3,4.8] MF[3.3,4.8] MM[3.3,4.8] | N[182];A[1093];L[46];H[30] |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 5716 | kalium(verikaasulaite),plasma |  |  | 476 | 379 | 6% | name | 100 |  | AF[3.3,4.8] AM[3.3,4.8] |  |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 5717 | laktaatti(verikaasulaite),laskimoveri | mmol/l | mmol/l | 7055 | 3698 | 96% | name+unit+values | 0 | [0.8, 0.9, 1.1, 1.2, 1.4, 1.5, 1.8, 2.1, 2.9] | AF[0.5,2.2] AM[0.5,2.2] MF[0.5,2.2] MM[0.5,2.2] | N[44];A[1273];H[11] |  |  |  |  |  | Lactate [Moles/volume] in Venous blood |
| 5718 | laktaatti(verikaasulaite),laskimoveri |  |  | 321 | 285 | 4% | name | 100 |  | AF[0.5,2.2] AM[0.5,2.2] |  |  |  |  |  |  | Lactate [Moles/volume] in Venous blood |
| 5719 | laktaatti(verikaasulaite),va | mmol/l | mmol/l | 389 | 143 | 88% | name+unit+values | 0 | [0.6, 0.7, 0.8, 0.9, 1.1, 1.3, 1.5, 1.9, 3.1] | AF[0.5,1.6] AM[0.5,1.6] | N[271];A[102] |  |  |  |  |  | Lactate [Moles/volume] in Arterial blood |
| 5720 | natrium(verikaasulaite),plas | mmol/l | mmol/l | 414 | 163 | 88% | name+unit+values | 0 | [132, 133, 135, 136, 137, 138, 140, 141, 143] | AM[137,144] | N[208];A[175] |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 5721 | natrium(verikaasulaite),plasma | mmol/l | mmol/l | 7886 | 3962 | 96% | name+unit+values | 0 | [130, 134, 136, 138, 139, 140, 141, 142, 144] | AF[137,144] AM[137,144] MF[137,144] MM[137,144] | N[151];A[2958];L[125];H[33] |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 5722 | natrium(verikaasulaite),plasma |  |  | 338 | 293 | 4% | name | 100 |  | AF[137,144] AM[137,144] |  |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 5723 | pt-virtaustilavuus-spirometria |  |  | 264 | 255 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry panel |
| 5724 | pt-virtaustilavuus-spirometriailmanlausuntoa |  |  | 194 | 174 | 100% | name | 100 |  |  | N[54] |  |  |  | Patient |  | Spirometry panel |
| 5725 | pt-virtaustilavuus-spirometriajabronkodilataatiokoe |  |  | 351 | 329 | 100% | name | 100 |  |  | N[351] |  |  |  | Patient |  | Spirometry pre and post bronchodilator panel |
| 5726 | pt-virtaustilavuus-spirometrialääk.tehonseuranta |  |  | 124 | 108 | 100% | name | 100 |  |  | N[124] |  |  |  | Patient |  | Spirometry panel |
| 5727 | spiromd |  |  | 229 | 207 | 100% | name | 88.21 |  |  | N[193] |  | Aika-tilavuusspirometria ja bronkodilaatiokoe |  |  |  | Spirometry pre and post bronchodilator panel |
| 5728 | ua-vekaas |  |  | 200 | 194 | 100% | name | 100 |  |  | N[11] |  | uA-Verikaasuanalyysi, napavaltimoveri |  | Umbilical artery blood |  | Blood gas panel - Arterial cord blood |
| 5729 | vb-verikaasuanalyysi(po2,pco2,ph,laskenta) |  |  | 408 | 127 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Blood gas panel - Venous blood |
| 5730 | vb-verikaasuanalyysi,laskimoveri |  |  | 312 | 138 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Blood gas panel - Venous blood |
| 5731 | verikaasuanalyysi,laaja,laskimoverestä |  |  | 125 | 50 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas and electrolyte panel - Venous blood |
| 5732 | verikaasuanalyysi,laskimoveri |  |  | 370 | 208 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas panel - Venous blood |
| 5733 | verikaasuanalyysi,valtimoveri |  |  | 340 | 176 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas panel - Arterial blood |
| 5734 | verikaasut,elektrolyytitym.(laboratorio),laskimo |  |  | 209 | 105 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas and electrolyte panel - Venous blood |
| 5735 | verikaasut,elektrolyytitym., |  |  | 472 | 173 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas and electrolyte panel - Blood |
| 5736 | verikaasut,metaboliititym.(osasto),kapillaariveri |  |  | 150 | 115 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas and metabolite panel - Capillary blood |
| 5737 | veritapaturma,kohde |  |  | 137 | 87 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5738 | veritapaturma,lähde |  |  | 127 | 120 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5739 | veritapaturmatutk,kohde |  |  | 264 | 150 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5740 | veritartunnankohde |  |  | 347 | 190 | 100% | name | 100 |  |  | N[31] |  |  |  |  |  |  |
| 5741 | virtaustilavuus-spirometriajabronkodil. |  |  | 212 | 184 | 100% | name | 100 |  |  | N[8] |  |  |  |  |  | Spirometry pre and post bronchodilator panel |
| 5742 | virtaustilavuus-spirometriajabronkodil.koelausunnolla |  |  | 128 | 117 | 100% | name | 100 |  |  | N[52] |  |  |  |  |  | Spirometry pre and post bronchodilator panel |
| 5743 | virtaustilavuus-spirometriajabronkodilataatiokoeilmanlau |  |  | 231 | 215 | 100% | name | 100 |  |  |  |  |  |  |  |  | Spirometry pre and post bronchodilator panel |
| 5744 | virtaustilavuus-spirometriajabronkodilataatiokoeilmanlausuntoa |  |  | 125 | 87 | 100% | name | 100 |  |  |  |  |  |  |  |  | Spirometry pre and post bronchodilator panel |
| 5745 | zb-verikaasuanalyysi,laaja |  |  | 343 | 141 | 100% | name | 100 |  |  |  |  |  |  | Central blood |  | Blood gas and electrolyte panel - Central venous blood |
| 5746 | zb-verikaasuanalyysi,perus |  |  | 161 | 54 | 100% | name | 100 |  |  |  |  |  |  | Central blood |  | Blood gas panel - Central venous blood |

