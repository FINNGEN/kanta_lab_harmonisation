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
Here is group 1099.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40771922 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by based on 1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 407,178,970 |
| 3014724 | Creatinine [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 73,970 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 1.000 | 1,900 |
| 3007196 | Creatinine [Moles/volume] in Dialysis fluid | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,020 |
| 3030366 | Cystatin C [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 680,530 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 17,170,840 |
| 3016115 | Histidine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 30,640 |
| 3037826 | lamoTRIgine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3046279 | Procalcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 3,378,780 |
| 40758705 | QUEtiapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3033882 | Carnitine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 35,900 |
| 3025911 | Cotinine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 1.000 | 148,680 |
| 3038385 | Creatinine [Moles/volume] in Peritoneal fluid | LOINC | TRUE | umol/L | 1.000 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.961 | 6,710 |
| 3041197 | Creatinine [Moles/volume] in 24 hour Dialysis fluid | LOINC | TRUE | umol/L | 0.957 | 0 |
| 3023261 | lamoTRIgine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.957 | 96,420 |
| 3009482 | Gastrin [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.943 | 0 |
| 3037441 | Creatinine [Moles/volume] in Peritoneal dialysis fluid | LOINC | TRUE | umol/L | 0.941 | 0 |
| 3004511 | QUEtiapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.939 | 2,220 |
| 3023623 | Histidine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.935 | 0 |
| 3022673 | Creatinine [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.934 | 20,650 |
| 3015160 | Creatine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.934 | 204,570 |
| 3018840 | Calcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.933 | 0 |
| 3042112 | Creatinine [Moles/time] in 12 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.932 | 0 |
| 40764999 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.932 | 12,293,620 |
| 3016647 | Creatinine [Mass/volume] in Peritoneal fluid | LOINC | TRUE | ug/L | 0.931 | 38,440 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 0.930 | 185,449,030 |
| 44817130 | Procalcitonin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.929 | 412,750 |
| 3010370 | Gastrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.929 | 0 |
| 1988947 | Procalcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.927 | 0 |
| 3040071 | Creatinine [Moles/time] in 24 hour Body fluid | LOINC | TRUE | umol/(24.h) | 0.926 | 0 |
| 3017215 | Carnitine esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.926 | 7,080 |
| 3042571 | Creatinine [Moles/time] in 24 hour Dialysis fluid | LOINC | TRUE | umol/(24.h) | 0.926 | 0 |
| 3052562 | Creatinine [Moles/volume] in Dialysis fluid --overnight | LOINC | TRUE | umol/L | 0.925 | 0 |
| 3032932 | Creatinine [Mass or Moles] in 24 hour Urine | LOINC | TRUE |  | 0.922 | 0 |
| 648404 | Procalcitonin [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.922 | 0 |
| 3028297 | Cotinine [Mass/volume] in Specimen | LOINC | TRUE | mg/L | 0.922 | 1,020 |
| 36660257 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.922 | 5,620,990 |
| 3000722 | Carnitine free (C0) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.922 | 15,800 |
| 3040510 | Creatinine [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.921 | 0 |
| 1616777 | Creatinine [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | umol/L | 0.919 | 0 |
| 1988208 | Creatinine [Moles/time] in 6 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.918 | 0 |
| 3030104 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (Schwartz)/1.73 sq M | LOINC | TRUE | mL/min | 0.917 | 300,519,620 |
| 3045443 | Creatinine [Moles/time] in 2 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.915 | 0 |
| 648081 | lamoTRIgine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.915 | 0 |
| 3011961 | Ferritin [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.915 | 188,280 |
| 40763367 | lamoTRIgine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.914 | 0 |
| 37175300 | Cotinine mass concentration in urine | SNOMED | TRUE |  | 0.912 | 0 |
| 3045730 | Cotinine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.912 | 84,800 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3029859 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Cystatin C-based formula/1.73 sq M | LOINC | TRUE | mL/min | 0.909 | 1,502,770 |
| 40763387 | QUEtiapine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 3004239 | Creatinine [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.908 | 1,359,250 |
| 3019715 | Histidine [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 0 |
| 37162432 | Creatinine molar concentration in dialysis fluid | SNOMED | TRUE |  | 0.908 | 0 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3006028 | Cotinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.907 | 164,920 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.907 | 880,220 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3015242 | Ferritin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.905 | 1,296,910 |
| 649327 | Procalcitonin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.905 | 0 |
| 44816835 | lamoTRIgine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.903 | 0 |
| 3016662 | Creatinine [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.903 | 17,918,990 |
| 3010424 | Ferritin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.903 | 132,980 |
| 3045558 | Creatinine [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | umol/L | 0.903 | 0 |
| 3041045 | Creatinine [Moles/volume] in 24 hour Peritoneal dialysis fluid | LOINC | TRUE | umol/L | 0.900 | 0 |
| 648312 | Creatinine [Measurement] in Dialysis fluid | LOINC | FALSE |  | 0.900 | 0 |
| 3965919 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine, Cystatin C and Urea-based formula (CKiD)/1.73 sq M | LOINC | TRUE | mL/min | 0.899 | 0 |
| 3050975 | Creatinine [Moles/volume] in Dialysis fluid --4 hour specimen | LOINC | TRUE | umol/L | 0.898 | 0 |
| 1002191 | Creatinine [Moles/time] in 5 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.898 | 0 |
| 3026025 | Cotinine cutoff [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.897 | 1,170 |
| 40763023 | QUEtiapine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.895 | 0 |
| 1619025 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.895 | 19,297,660 |
| 3000149 | Gastrin [Moles/volume] in Serum or Plasma --post meal | LOINC | TRUE | pmol/L | 0.895 | 0 |
| 3028751 | Histidine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 42869913 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among male population | LOINC | TRUE | mL/min | 0.893 | 16,400 |
| 37155455 | Copeptin molar concentration in serum | SNOMED | TRUE |  | 0.892 | 0 |
| 1091942 | Creatine/Creatinine [Molar ratio] in Serum or Plasma | LOINC | TRUE | /10*3 | 0.891 | 0 |
| 645964 | Ferritin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.890 | 0 |
| 42870325 | Hepcidin 25 amino acid peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.890 | 0 |
| 36305726 | Ferritin goal [Mass/volume] Serum or Plasma | LOINC | TRUE |  | 0.890 | 0 |
| 649561 | Cotinine [Measurement] in Urine | LOINC | FALSE |  | 0.888 | 0 |
| 40762979 | lamoTRIgine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.887 | 0 |
| 43055646 | Cotinine [Mass/volume] in Urine by Screen method | LOINC | TRUE | ug/L | 0.887 | 0 |
| 3048276 | Creatinine [Mass/volume] in Peritoneal fluid --pre dialysis | LOINC | TRUE | ug/L | 0.887 | 0 |
| 3051083 | Cystatin C [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.886 | 1,190 |
| 3045820 | Cotinine/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*9 | 0.885 | 0 |
| 44816827 | QUEtiapine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.885 | 0 |
| 3029138 | lamoTRIgine [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | mg/L | 0.884 | 0 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 46236482 | Norcotinine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.882 | 3,680 |
| 37169095 | Copeptin molar concentration in plasma | SNOMED | TRUE |  | 0.881 | 0 |
| 3036285 | 1-Methylhistidine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.881 | 11,350 |
| 645619 | QUEtiapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 3041404 | Ferritin [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.879 | 1,065,490 |
| 3020167 | Histidine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 3005050 | Acylcarnitine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.876 | 65,010 |
| 3022689 | Creatine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.876 | 0 |
| 3048925 | Creatinine [Mass/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mg/L | 0.874 | 18,680 |
| 37161966 | Procalcitonin mass concentration in serum | SNOMED | TRUE |  | 0.874 | 0 |
| 40758329 | Carnitine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.873 | 0 |
| 40761986 | Calcitonin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.873 | 0 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.872 | 16,730,830 |
| 3052622 | Pro-hepcidin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.871 | 0 |
| 646492 | Carnitine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.870 | 0 |
| 3038191 | Carnitine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.869 | 0 |
| 40762631 | Calcitonin [Moles/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | pmol/L | 0.869 | 0 |
| 37208752 | Ferritin mass concentration in plasma | SNOMED | TRUE |  | 0.869 | 0 |
| 3010989 | Calcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.869 | 111,180 |
| 21491015 | Creatinine [Moles/volume] in Peritoneal dialysis fluid --2 hour dwell specimen | LOINC | TRUE | umol/L | 0.868 | 0 |
| 3039052 | lamoTRIgine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 1,580 |
| 37168951 | Procalcitonin mass concentration in plasma | SNOMED | TRUE |  | 0.866 | 0 |
| 21491016 | Creatinine [Moles/volume] in Peritoneal dialysis fluid --4 hour dwell specimen | LOINC | TRUE | umol/L | 0.866 | 0 |
| 37208753 | Ferritin mass concentration in serum | SNOMED | TRUE |  | 0.866 | 0 |
| 21492443 | Creatinine [Moles/volume] in Peritoneal dialysis fluid --overnight dwell | LOINC | TRUE | umol/L | 0.866 | 0 |
| 3009927 | Gastrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.864 | 54,120 |
| 3007382 | Histidine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.862 | 0 |
| 3003388 | Carnitine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.861 | 6,120 |
| 40762892 | Gastrin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.860 | 0 |
| 3018524 | Acetylcarnitine (C2) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.858 | 8,350 |
| 46236276 | Calcitonin [Moles/volume] in Serum or Plasma --1 minute post XXX challenge | LOINC | TRUE | pmol/L | 0.857 | 0 |
| 37208599 | Cystatin C mass concentration in plasma | SNOMED | TRUE |  | 0.857 | 0 |
| 40757506 | Creatinine [Moles/volume] in Pleural fluid | LOINC | TRUE | umol/L | 0.856 | 0 |
| 3040639 | Cocaine [Presence] in Specimen | LOINC | TRUE |  | 0.855 | 35,110 |
| 46236277 | Calcitonin [Moles/volume] in Serum or Plasma --10 minutes post XXX challenge | LOINC | TRUE | pmol/L | 0.854 | 0 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 0.854 | 14,571,980 |
| 3026864 | Gastrin [Moles/volume] in Serum or Plasma --1st specimen post XXX challenge | LOINC | TRUE | pmol/L | 0.854 | 0 |
| 46236322 | Calcitonin [Moles/volume] in Serum or Plasma --2 minutes post XXX challenge | LOINC | TRUE | pmol/L | 0.853 | 0 |
| 3012965 | Cystine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.853 | 1,120 |
| 3038974 | Carnitine esters/Carnitine.free (C0) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.853 | 14,960 |
| 46236365 | Calcitonin [Moles/volume] in Serum or Plasma --30 minutes post XXX challenge | LOINC | TRUE | pmol/L | 0.852 | 0 |
| 37172807 | Creatine molar concentration in plasma | SNOMED | TRUE |  | 0.851 | 0 |
| 37208600 | Cystatin C mass concentration in serum | SNOMED | TRUE |  | 0.850 | 0 |
| 3022890 | Cocaine [Presence] in Blood | LOINC | TRUE |  | 0.849 | 21,010 |
| 3013020 | Histidine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.849 | 0 |
| 21492571 | Gastrin [Moles/volume] in Serum or Plasma --pre XXX challenge | LOINC | TRUE | pmol/L | 0.848 | 0 |
| 3010687 | Cocaine [Presence] in Unknown substance | LOINC | TRUE |  | 0.848 | 0 |
| 3052588 | Histidine/Amino acids.total in Serum or Plasma | LOINC | TRUE | % | 0.848 | 0 |
| 40762980 | lamoTRIgine [Moles/volume] in Gastric fluid | LOINC | TRUE | umol/L | 0.846 | 0 |
| 46236364 | Calcitonin [Moles/volume] in Serum or Plasma --5 minutes post XXX challenge | LOINC | TRUE | pmol/L | 0.846 | 0 |
| 37170220 | Histidine molar concentration in serum | SNOMED | TRUE |  | 0.846 | 0 |
| 3030197 | Calcitonin [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ng/L | 0.844 | 0 |
| 3029395 | Gastrin [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ng/L | 0.844 | 0 |
| 40763024 | QUEtiapine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.843 | 0 |
| 3002602 | Gastrin [Moles/volume] in Serum or Plasma --pre 0.2 U/kg secretin | LOINC | TRUE | pmol/L | 0.843 | 0 |
| 46236366 | Gastrin [Moles/volume] in Serum or Plasma --1 minute post XXX challenge | LOINC | TRUE | pmol/L | 0.843 | 0 |
| 1259775 | Creatine [Moles/volume] in DBS | LOINC | TRUE | mmol/L | 0.843 | 0 |
| 3038126 | Propionylcarnitine (C3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.841 | 8,360 |
| 37162431 | Carnitine, free molar concentration in plasma | SNOMED | TRUE |  | 0.841 | 0 |
| 3021905 | Carnitine free (C0)/Carnitine.total in Serum or Plasma | LOINC | TRUE | % | 0.840 | 0 |
| 1092446 | QUEtiapine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.839 | 0 |
| 40757511 | Cystatin C [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.837 | 0 |
| 3045185 | Creatine [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.835 | 0 |
| 3026603 | Cystine+Cysteine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.830 | 0 |
| 3001690 | Carnitine free (C0) [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.828 | 0 |
| 3052944 | ARIPiprazole [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.813 | 0 |
| 37171532 | Quetiapine mass concentration in serum | SNOMED | TRUE |  | 0.812 | 0 |
| 3005335 | Cystine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.812 | 30,050 |
| 3020900 | Cysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.809 | 0 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.809 | 324,020 |
| 3013632 | Cocaine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.797 | 25,400 |
| 3965143 | Calprotectin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.795 | 0 |
| 3044221 | Cocaine [Presence] in Hair | LOINC | TRUE |  | 0.790 | 0 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.788 | 0 |
| 3027923 | C peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.784 | 25,620 |
| 3039801 | Cocaine [Presence] in Meconium | LOINC | TRUE |  | 0.782 | 7,480 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.776 | 35,660 |
| 1617205 | lamoTRIgine [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.771 | 0 |
| 3051180 | Cocaine [Presence] in Gastric fluid | LOINC | TRUE |  | 0.770 | 0 |
| 3014076 | Cocaine [Presence] in Unknown substance by Confirmatory method | LOINC | TRUE |  | 0.763 | 0 |
| 46235396 | Heptacarboxylporphyrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.756 | 0 |
| 42868683 | Haptoglobin [Moles/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.753 | 8,270 |
| 3020512 | Cocaine [Presence] in Unknown substance by Screen method | LOINC | TRUE |  | 0.752 | 0 |
| 3020080 | Proinsulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.746 | 14,800 |
| 3034858 | Corticotropin releasing hormone [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.745 | 0 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.737 | 1,050,440 |
| 3036481 | Cortisol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.735 | 59,840 |
| 3009340 | Metanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.733 | 11,300 |
| 3024303 | Vasopressin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.732 | 14,800 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4391 | as-krea | umol/l | umol/l | 167 | 112 | 86% | name+unit+values | 0.6 | [53, 62, 76, 86, 116, 256, 431, 493, 621] |  | N[12] |  | As-Kreatiniini |  | Ascitic fluid |  | Creatinine [Moles/volume] in Peritoneal fluid |
| 4392 | b-kreatiniini |  |  | 128 | 110 | 72% | name+values | 0 | [66, 72, 76, 83, 89, 97, 104, 125, 162] | AF[50,90] AM[60,100] | N[75];A[53] |  |  |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 4393 | di-krea | umol/l | umol/l | 448 | 61 | 100% | name+unit+values | 0 | [144, 232, 292, 348, 413, 476, 558, 658, 800] |  |  |  | Di-Kreatiniini |  | Dialysis fluid |  | Creatinine [Moles/volume] in Dialysis fluid |
| 4394 | du-krea | mmol | mmol | 1712 | 1226 | 77% | name+unit+values | 0.18 | [3, 5, 6.8, 8, 9, 10, 11.5, 13.3, 16] | AF[6,13] AM[9,19] | N[241];A[736];L[31];H[38] |  | dU-Kreatiniini |  | 24-hour urine |  | Creatinine [Moles/time] in 24 hour Urine |
| 4395 | du-krea |  |  | 493 | 350 | 22% | name+values | 44.02 | [5.7, 7.2, 8, 8.7, 9.1, 9.8, 10.7, 11.9, 14.5] | AF[10,18] AM[10,18] | A[174] |  | dU-Kreatiniini |  | 24-hour urine |  | Creatinine [Moles/time] in 24 hour Urine |
| 4396 | ferritiini | ug/l | ug/l | 434 | 364 | 82% | name+unit+values | 0 | [20, 31, 42, 53, 65, 81, 99, 145, 235] | AF[13,150] AM[30,400] | N[349];A[85] |  |  |  |  |  | Ferritin [Mass/volume] in Serum or Plasma |
| 4397 | fs-ct | pmol/l | pmol/l | 660 | 116 | 60% | name+unit+values | 2.42 | [1.5, 3.8, 8.6, 18.8, 38.9, 80, 173.1, 298, 1121] |  | N[16];A[409];H[112] |  | fS-Kalsitoniini |  | Fasting serum | Confirmation, confirmatory test | Calcitonin [Moles/volume] in Serum or Plasma --fasting |
| 4398 | fs-ct |  |  | 444 | 243 | 40% | name | 94.37 |  | AF[,1.5] | N[82];A[24] | BELOW 90% | fS-Kalsitoniini |  | Fasting serum | Confirmation, confirmatory test | Calcitonin [Moles/volume] in Serum or Plasma --fasting |
| 4399 | fs-gastr | pmol/l | pmol/l | 1226 | 667 | 84% | name+unit+values | 0.08 | [7, 9, 11, 13, 17, 25, 39, 70.5, 144.4] | AF[6.2,54.8] | N[199];A[270];H[40] |  | fS-Gastriini |  | Fasting serum |  | Gastrin [Moles/volume] in Serum or Plasma --fasting |
| 4400 | fs-gastr |  |  | 235 | 169 | 16% | name | 86.38 |  |  | N[30];A[100];H[9] | ABOVE 19%, BELOW 50% | fS-Gastriini |  | Fasting serum |  | Gastrin [Moles/volume] in Serum or Plasma --fasting |
| 4401 | kokaiini |  |  | 205 | 118 | 100% | name | 100 |  |  | N[8] | NEG 94% |  |  |  |  | Cocaine [Presence] |
| 4402 | p-kopept | pmol/l | pmol/l | 951 | 747 | 82% | name+unit+values | 0 | [1.99, 2.6, 3.2, 3.87, 4.9, 7.04, 10.5, 16, 33.2] | AF[0.8,28.2] AM[0.8,28.2] | N[148];A[32];H[29] |  | P -Kopeptiini |  | Plasma |  | Copeptin [Moles/volume] in Serum or Plasma |
| 4403 | p-kopept |  |  | 211 | 192 | 18% | name+values | 36.97 | [1.86, 2.2, 2.6, 2.9, 3.4, 4.5, 6.19, 8.3, 14] |  | N[14];A[6] | BELOW 24% | P -Kopeptiini |  | Plasma |  | Copeptin [Moles/volume] in Serum or Plasma |
| 4404 | p-krea | ml/min/173m2 | ml/min/173m2 | 185 | 124 | 0% | name+unit+values | 0 | [61.1, 63.5, 65.5, 68.6, 72, 74.1, 76.4, 79.7, 83.7] |  | N[14];A[171] |  | P -Kreatiniini |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood |
| 4405 | p-krea | umol | umol | 1295 | 373 | 0% | name+unit+values | 0 | [57, 63, 67, 71, 76, 82, 88, 98, 120] | AF[50,90] AM[60,105] | A[314] |  | P -Kreatiniini |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4406 | p-krea | umol/l | umol/l | 8353154 | 426647 | 98% | name+unit+values | 0.02 | [54, 60, 66, 71, 76, 83, 91, 104, 135] | AF[50,90] AM[60,100] MF[10,76] MM[10,76] | N[1667513];A[1724765];AA[35];L[281417];H[746279];HH[13970] |  | P -Kreatiniini |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4407 | p-krea |  |  | 132904 | 61330 | 2% | name | 100 |  | AF[50,90] AM[60,100] MF[50,90] MM[35,95] | N[2226];A[14674];AA[8];L[415];H[57] | ABOVE <1%, BELOW <1% | P -Kreatiniini |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4408 | p-kreatiniini | umol/l | umol/l | 173230 | 44585 | 100% | name+unit+values | 0 | [55, 61, 67, 72, 77, 83, 91, 104, 131] | AF[50,90] AM[60,100] | N[46206];A[39547];L[2783];H[13365] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4409 | p-kreatiniini |  |  | 471 | 410 | 0% | name | 100 |  | AF[50,90] AM[60,100] | N[8] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4410 | p-kreatiniini-vt |  |  | 292 | 202 | 98% | name+values | 0 | [54, 62, 67, 72, 80, 89, 105, 129, 188] |  |  |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4411 | p-kysc | mg/l | mg/l | 61163 | 13671 | 100% | name+unit+values | 0.03 | [0.85, 0.97, 1.09, 1.23, 1.41, 1.63, 1.92, 2.33, 3.11] | AF[0,1.2] AM[0,1.2] MF[0,1] MM[0,1] | N[6631];A[21864];H[20279] |  | P -Kystatiini C |  | Plasma |  | Cystatin C [Mass/volume] in Serum or Plasma |
| 4412 | p-kysc |  |  | 233 | 201 | 0% | name | 100 |  | AF[0,1.2] AM[0,1.4] MF[,1.2] MM[,1.2] | N[8];A[10];L[6] | BELOW 3% | P -Kystatiini C |  | Plasma |  | Cystatin C [Mass/volume] in Serum or Plasma |
| 4413 | p-prokalsitoniini | ng/ml | ng/ml | 158 | 112 | 6% | name+unit+values | 0 | [0.09, 0.12, 0.2, 0.3, 0.6, 1.49, 2.93, 9.62, 25.07] |  | A[66];H[16] |  |  |  | Plasma |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 4414 | p-prokalsitoniini | ug/l | ug/l | 2400 | 1480 | 93% | name+unit+values | 0 | [0.07, 0.1, 0.14, 0.19, 0.27, 0.42, 0.68, 1.38, 4.48] | AF[0,0.05] AM[0,0.05] | N[26];A[1470];H[812] |  |  |  | Plasma |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 4415 | pika-kreatiniini | umol/l | umol/l | 183 | 103 | 100% | name+unit+values | 0 | [52, 58, 64, 70, 76, 84, 91, 103, 130] |  |  |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4416 | s-ferritiini(pi) | ug/l | ug/l | 267 | 147 | 100% | name+unit+values | 0 | [20, 32, 39, 47, 63, 79, 108, 144, 207] | AF[13,150] AM[30,400] | N[215];A[52] |  |  |  | Serum |  | Ferritin [Mass/volume] in Serum or Plasma |
| 4417 | s-hepsid | nmol/l | nmol/l | 946 | 562 | 83% | name+unit+values | 0.42 | [1, 2, 3.1, 4.2, 5.3, 6.8, 8.4, 11.2, 15.9] | AF[0.4,9.2] AM[1.1,15.6] | N[278];A[89];L[17];H[117] |  | S -Hepsidiini |  | Serum |  | Hepcidin [Moles/volume] in Serum or Plasma |
| 4418 | s-hepsid |  |  | 172 | 154 | 15% | name | 73.26 |  | AF[0.4,9.2] | A[68];L[46] | BELOW 63% | S -Hepsidiini |  | Serum |  | Hepcidin [Moles/volume] in Serum or Plasma |
| 4419 | s-histidiini | mmol/l | mmol/l | 265 | 243 | 100% | name+unit+values | 0 | [0.074, 0.077, 0.079, 0.081, 0.083, 0.085, 0.087, 0.089, 0.093] | AF[0.06,0.11] AM[0.06,0.11] | N[265] |  |  |  | Serum |  | Histidine [Moles/volume] in Serum or Plasma |
| 4420 | s-karni | umol/l | umol/l | 350 | 114 | 96% | name+unit+values | 0 | [18, 26, 30, 34, 37, 40, 45, 50, 56] |  | N[127];A[50];L[7] |  | S -Karnitiini |  | Serum |  | Carnitine [Moles/volume] in Serum or Plasma |
| 4421 | s-karni-v | umol/l | umol/l | 364 | 119 | 98% | name+unit+values | 0 | [12, 17, 20, 22.33, 25, 28, 31, 35, 43] |  | N[107];A[66];L[22];H[12] |  | S -Karnitiini, vapaa |  | Serum | Free or unconjugated | Carnitine.free [Moles/volume] in Serum or Plasma |
| 4422 | s-ketiap | nmol/l | nmol/l | 721 | 439 | 74% | name+unit+values | 0 | [92, 168, 246, 330, 416, 519, 660, 889, 1343] | AF[260,1300] AM[260,1300] | N[95];A[167];L[73];H[27] |  | S -Ketiapiini |  | Serum |  | Quetiapine [Moles/volume] in Serum or Plasma |
| 4423 | s-ketiap |  |  | 259 | 133 | 26% | name+values | 22.39 | [87, 139, 223, 303, 425, 491, 592, 820, 1315] | AF[260,1300] AM[260,1300] | A[64] | BELOW 9% | S -Ketiapiini |  | Serum |  | Quetiapine [Moles/volume] in Serum or Plasma |
| 4424 | s-kopept | pmol/l | pmol/l | 431 | 328 | 78% | name+unit+values | 0.46 | [1.9, 2.4, 3.1, 3.7, 4.8, 6.3, 9.2, 14.8, 34.8] |  | N[16] |  | S -Kopeptiini |  | Serum |  | Copeptin [Moles/volume] in Serum or Plasma |
| 4425 | s-kopept |  |  | 125 | 99 | 22% | name | 76.8 |  |  | N[18] | BELOW 25% | S -Kopeptiini |  | Serum |  | Copeptin [Moles/volume] in Serum or Plasma |
| 4426 | s-krtiin | umol/l | umol/l | 337 | 253 | 100% | name+unit+values | 0.59 | [53, 58, 63, 66, 70, 74, 79, 86, 91] | AF[50,90] | N[18];A[15];L[9];H[11] |  | S -Kreatiini |  | Serum |  | Creatine [Moles/volume] in Serum or Plasma |
| 4427 | s-lamotri | umol/l | umol/l | 2753 | 1293 | 87% | name+unit+values | 0.07 | [5.1, 7.8, 10, 12.8, 15.2, 18, 22, 26.8, 34] | AF[12,59] AM[12,59] | N[560];A[323];L[22] |  | S -Lamotrigiini |  | Serum |  | Lamotrigine [Moles/volume] in Serum or Plasma |
| 4428 | s-lamotri |  |  | 425 | 267 | 13% | name+values | 32.71 | [5.1, 7.8, 9.4, 12, 15, 17.6, 21.5, 25, 30.9] | AF[10,60] AM[10,60] | N[19];A[89] | BELOW 16% | S -Lamotrigiini |  | Serum |  | Lamotrigine [Moles/volume] in Serum or Plasma |
| 4429 | s-lamotrigiini | umol/l | umol/l | 161 | 88 | 87% | name+unit+values | 0 | [5, 8, 10, 12, 14.8, 17, 23, 25, 31] |  | A[26] |  |  |  | Serum |  | Lamotrigine [Moles/volume] in Serum or Plasma |
| 4430 | se-kreatiniini | umol/l | umol/l | 112 | 54 | 100% | name+unit | 0 |  |  | N[19] |  |  |  | Secretion |  | Creatinine [Moles/volume] in Body fluid |
| 4431 | u-cot |  |  | 474 | 366 | 79% | name | 100 |  |  | N[178] | BELOW 96% | U -Kotiniini |  | Urine |  | Cotinine [Mass/volume] in Urine |

