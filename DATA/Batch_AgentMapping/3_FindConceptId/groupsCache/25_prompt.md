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
Here is group 25.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3008364 | Apolipoprotein A-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 472,610 |
| 3014791 | Apolipoprotein B [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 559,670 |
| 3048689 | Calprotectin [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 1.000 | 327,940 |
| 3035637 | Corticotropin [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 1.000 | 444,180 |
| 43055514 | Macroprolactin [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 79,800 |
| 3020876 | Protein [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 1.000 | 1,339,360 |
| 3019473 | Protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 1.000 | 750,640 |
| 3015201 | Protein [Mass/volume] in Dialysis fluid | LOINC | TRUE | g/L | 1.000 | 1,150 |
| 3033926 | Protein [Mass/volume] in Peritoneal dialysis fluid | LOINC | TRUE | g/L | 1.000 | 19,610 |
| 3002331 | Protein [Mass/volume] in Peritoneal fluid | LOINC | TRUE | g/L | 1.000 | 101,760 |
| 3003434 | Protein [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 1.000 | 140,500 |
| 3036670 | Protein [Mass/volume] in Synovial fluid | LOINC | TRUE | g/L | 1.000 | 65,100 |
| 3020630 | Protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 233,663,530 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 18,259,490 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 73,560,830 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 16,525,740 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 3034387 | Apolipoprotein B-100 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.965 | 78,440 |
| 3018876 | Apolipoprotein A [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.958 | 1,910 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.952 | 38,655,570 |
| 42529010 | Calprotectin [Mass/volume] in Stool | LOINC | TRUE | mg/L | 0.949 | 11,860 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.943 | 1,410 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 3011705 | Protein [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.941 | 1,065,270 |
| 3033812 | Protein [Mass/time] in 12 hour Urine | LOINC | TRUE | g/(24.h) | 0.937 | 0 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.935 | 3,715,660 |
| 3013320 | Apolipoprotein B-48 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.935 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.934 | 1,614,860 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.933 | 0 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 3014702 | Chromogranin A [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.932 | 26,030 |
| 40762085 | Protein [Mass/time] in 18 hour Urine | LOINC | TRUE | g/(24.h) | 0.931 | 0 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 1,509,540 |
| 3040816 | Protein [Mass/time] in 1 hour Urine | LOINC | TRUE | g/(24.h) | 0.929 | 0 |
| 46234768 | Apolipoprotein A-I [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 0 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.925 | 0 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.925 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3022452 | Apolipoprotein B-150 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.923 | 0 |
| 42529228 | Prolactin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*-3.[iU]/L | 0.922 | 0 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 37174200 | Protein mass concentration in pleural fluid | SNOMED | TRUE |  | 0.919 | 0 |
| 46234767 | Apolipoprotein B [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.919 | 0 |
| 21491863 | Macroprolactin/Prolactin in Serum or Plasma | LOINC | TRUE | % | 0.917 | 0 |
| 3028250 | Protein [Mass/time] in 6 hour Urine | LOINC | TRUE | g/(24.h) | 0.916 | 151,250 |
| 3031076 | Corticotropin [Mass/volume] in Plasma --baseline | LOINC | TRUE | ng/L | 0.916 | 19,350 |
| 1450380 | Protein mass concentration in dialysis fluid | SNOMED | TRUE |  | 0.915 | 0 |
| 3016568 | Apolipoprotein C-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.915 | 0 |
| 3033561 | Apolipoprotein A-II [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.915 | 0 |
| 3017756 | Protein [Units/volume] in Urine | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 999,130 |
| 3035963 | Corticotropin [Moles/volume] in Plasma | LOINC | TRUE | pmol/L | 0.914 | 5,670 |
| 3018796 | Apolipoprotein A-III [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.910 | 0 |
| 3035074 | Protein [Mass/volume] in Peritoneal dialysis fluid --3rd specimen | LOINC | TRUE | g/L | 0.908 | 0 |
| 3013150 | Protein [Mass/volume] in Peritoneal dialysis fluid --6th specimen | LOINC | TRUE | g/L | 0.908 | 0 |
| 3013861 | Lipoprotein a [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 263,010 |
| 648759 | Macroprolactin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.907 | 0 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.906 | 0 |
| 3009348 | Protein [Mass/volume] in Peritoneal dialysis fluid --5th specimen | LOINC | TRUE | g/L | 0.906 | 0 |
| 3019982 | Protein [Mass/volume] in Peritoneal dialysis fluid --4th specimen | LOINC | TRUE | g/L | 0.903 | 0 |
| 3034774 | Protein [Mass/volume] in Peritoneal dialysis fluid --2nd specimen | LOINC | TRUE | g/L | 0.899 | 0 |
| 44816844 | Macroprolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.899 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 3043636 | Macroprolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.897 | 7,020 |
| 3035433 | Protein [Mass/volume] in Peritoneal dialysis fluid --8th specimen | LOINC | TRUE | g/L | 0.897 | 0 |
| 3017810 | Protein [Mass/volume] in Peritoneal dialysis fluid --7th specimen | LOINC | TRUE | g/L | 0.897 | 0 |
| 3031315 | Corticotropin [Mass/volume] in Plasma --3 PM specimen | LOINC | TRUE | ng/L | 0.897 | 0 |
| 3032992 | Corticotropin [Mass/volume] in Plasma --6 PM specimen | LOINC | TRUE | ng/L | 0.896 | 0 |
| 40761661 | Corticotropin [Mass/volume] in Plasma --2 PM specimen | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3027206 | Corticotropin [Mass/volume] in Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | ng/L | 0.894 | 58,370 |
| 3052667 | Corticotropin [Mass/volume] in Plasma --12 PM specimen | LOINC | TRUE | ng/L | 0.893 | 0 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 40761634 | Corticotropin [Mass/volume] in Plasma --10 PM specimen | LOINC | TRUE | ng/L | 0.893 | 0 |
| 3051361 | Corticotropin [Mass/volume] in Plasma --4 PM specimen | LOINC | TRUE | ng/L | 0.893 | 0 |
| 46234960 | Protein [Mass/volume] in Cerebral spinal fluid --3rd tube | LOINC | TRUE | kg/L | 0.892 | 0 |
| 3003969 | Apolipoprotein C [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.890 | 0 |
| 3027225 | Protein nitrogen [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.889 | 0 |
| 3039271 | Protein [Mass/time] in 12 hour Urine --resting | LOINC | TRUE | g/(24.h) | 0.889 | 0 |
| 3030244 | Macroprolactin/Prolactin [Mass] in Serum or Plasma | LOINC | TRUE | % | 0.888 | 174,910 |
| 46234959 | Protein [Mass/volume] in Cerebral spinal fluid --2nd tube | LOINC | TRUE | kg/L | 0.887 | 0 |
| 3005897 | Protein [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.886 | 129,934,090 |
| 37208677 | Protein mass concentration in urine | SNOMED | TRUE |  | 0.886 | 0 |
| 3001237 | Protein [Mass/volume] in 12 hour Urine | LOINC | TRUE | mg/L | 0.885 | 39,890 |
| 1469680 | Protein [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.885 | 0 |
| 3045121 | Protein [Mass/volume] in Pericardial fluid | LOINC | TRUE | g/L | 0.885 | 5,120 |
| 3020287 | Protein C actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.885 | 80,090 |
| 3040443 | Protein [Mass/time] in 12 hour Urine --upright | LOINC | TRUE | g/(24.h) | 0.884 | 0 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.883 | 38,093,470 |
| 37171137 | Protein mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.883 | 0 |
| 3022976 | Prolactin [Units/volume] in Serum or Plasma by 3rd IS | LOINC | TRUE |  | 0.882 | 0 |
| 3035511 | Protein [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.881 | 154,850 |
| 46235202 | Protein [Mass/volume] in Cerebral spinal fluid --4th tube | LOINC | TRUE | kg/L | 0.880 | 0 |
| 646651 | Prolactin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 46234958 | Protein [Mass/volume] in Cerebral spinal fluid --1st tube | LOINC | TRUE | g/L | 0.878 | 0 |
| 3017661 | Apolipoprotein C-II [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.877 | 2,430 |
| 3007675 | Apolipoprotein E [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.877 | 0 |
| 37208505 | Apolipoprotein B mass concentration in serum | SNOMED | TRUE |  | 0.876 | 0 |
| 40759157 | Apolipoprotein B/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.876 | 0 |
| 647761 | Protein [Measurement] in Urine | LOINC | FALSE |  | 0.876 | 0 |
| 3036669 | Protein S actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.875 | 118,250 |
| 3006407 | Chromogranin A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.875 | 65,850 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.875 | 9,380 |
| 3015481 | Prolactin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.874 | 97,750 |
| 3026692 | Albumin [Mass/volume] in Peritoneal fluid | LOINC | TRUE | g/L | 0.874 | 117,040 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 3051050 | Macroprolactin/Prolactin [Moles] in Serum or Plasma | LOINC | TRUE | % | 0.872 | 2,870 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 3002997 | Globulin [Mass/volume] in Peritoneal fluid | LOINC | TRUE | g/L | 0.867 | 0 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3046664 | Lipoprotein a [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.864 | 278,610 |
| 3020057 | Protein [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.861 | 1,940 |
| 37169939 | Calprotectin mass content in faeces | SNOMED | TRUE |  | 0.858 | 0 |
| 37169147 | Protein, total mass concentration in CSF | SNOMED | TRUE |  | 0.856 | 0 |
| 3000515 | Antithrombin actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.856 | 142,730 |
| 3029872 | Protein [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.853 | 1,383,240 |
| 3037384 | Protein C actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.851 | 29,520 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.850 | 58,160 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.848 | 535,060 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.847 | 358,790 |
| 37019871 | Corticotropin post CRH stimulation panel - Plasma | LOINC | TRUE |  | 0.846 | 0 |
| 3027984 | Protein [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.845 | 26,960 |
| 3000242 | Tau protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.845 | 0 |
| 3036489 | Thrombin time | LOINC | TRUE | s | 0.845 | 528,230 |
| 3045768 | Protein and Glucose panel [Mass/volume] - Cerebral spinal fluid | LOINC | TRUE |  | 0.844 | 0 |
| 3005184 | Globulin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.843 | 0 |
| 3005029 | Protein [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.843 | 485,620 |
| 3003771 | Antithrombin Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.842 | 114,000 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.842 | 14,530 |
| 37208676 | Protein mass concentration in serum | SNOMED | TRUE |  | 0.842 | 0 |
| 3000187 | Globulin [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 0.842 | 0 |
| 3002348 | Coagulation factor XII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.840 | 6,310 |
| 3019599 | Protein S actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.840 | 19,870 |
| 3011544 | Albumin [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 0.839 | 41,740 |
| 3009237 | Chromogranin A [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.838 | 7,790 |
| 43055409 | Macroprolactin/Prolactin [Pure mass fraction] in Serum or Plasma | LOINC | TRUE |  | 0.838 | 0 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.838 | 8,740 |
| 3036416 | Protein.monoclonal [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.836 | 40,520 |
| 645212 | Chromogranin A [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.835 | 0 |
| 3023752 | Lipoprotein.alpha [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.834 | 1,124,400 |
| 3002022 | Protein C Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.834 | 40,750 |
| 37151702 | Chromogranin A molar concentration in serum | SNOMED | TRUE |  | 0.833 | 0 |
| 37393614 | Protein C level | SNOMED | TRUE |  | 0.832 | 24,840 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.832 | 246,772,240 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.831 | 7,810 |
| 3026136 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation.2 stage | LOINC | TRUE | % | 0.830 | 1,060 |
| 3035774 | Cholesterol. in Lipoprotein (a) [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.830 | 78,400 |
| 3025380 | Albumin [Mass/volume] in Synovial fluid | LOINC | TRUE | g/L | 0.829 | 1,219,680 |
| 3036773 | Calcium [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.829 | 0 |
| 40763399 | Lipoprotein a/total Lipoprotein in Serum or Plasma | LOINC | TRUE | % | 0.828 | 0 |
| 3019361 | Globulin [Mass/volume] in Synovial fluid | LOINC | TRUE | g/L | 0.828 | 0 |
| 3001850 | Coagulation factor XI activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.828 | 10,350 |
| 3005080 | Thrombin time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.828 | 1,570 |
| 40758853 | Apolipoprotein A-I and A-II and B and C panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.827 | 1,360 |
| 37208675 | Protein mass concentration in plasma | SNOMED | TRUE |  | 0.825 | 0 |
| 3037201 | Protein S Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.825 | 48,140 |
| 3024402 | Coagulation factor VII+Acarboxy Ag activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.824 | 0 |
| 37473900 | Chromogranin A mass concentration in serum | SNOMED | FALSE |  | 0.824 | 0 |
| 1616736 | Protein/Creatinine Qualitative in Urine by Test strip | LOINC | TRUE |  | 0.824 | 0 |
| 37161900 | Protein S arbitrary concentration in plasma | SNOMED | TRUE |  | 0.824 | 0 |
| 37174123 | Coagulation factor II arbitrary concentration in plasma | SNOMED | TRUE |  | 0.824 | 0 |
| 4212897 | Thrombin time reference | SNOMED | TRUE |  | 0.823 | 0 |
| 37208688 | Lipoprotein(a) mass concentration in serum | SNOMED | TRUE |  | 0.823 | 0 |
| 3032768 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE |  | 0.821 | 0 |
| 3035817 | Triglyceride in Lipoprotein a [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.821 | 0 |
| 3965143 | Calprotectin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.819 | 0 |
| 37171531 | Free protein S/total protein S ratio in plasma | SNOMED | TRUE |  | 0.818 | 0 |
| 37172763 | Chromogranin A molar concentration in plasma | SNOMED | TRUE |  | 0.818 | 0 |
| 37208504 | Apolipoprotein B mass concentration in plasma | SNOMED | TRUE |  | 0.817 | 0 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.817 | 19,218,720 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.817 | 0 |
| 3001510 | Protein [Mass/volume] in Amniotic fluid | LOINC | TRUE | g/L | 0.817 | 1,190 |
| 3020629 | Protein S Free Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.817 | 41,160 |
| 1091125 | Protein.monoclonal [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.811 | 0 |
| 37170469 | Macroprolactin mass concentration in plasma | SNOMED | TRUE |  | 0.809 | 0 |
| 37172551 | Protein C arbitrary concentration in plasma | SNOMED | TRUE |  | 0.806 | 0 |
| 3017785 | Apolipoprotein LPA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.806 | 0 |
| 40762332 | Chromogranin A [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.805 | 0 |
| 37208687 | Lipoprotein(a) mass concentration in plasma | SNOMED | TRUE |  | 0.803 | 0 |
| 37172998 | Antithrombin III percent activity in plasma | SNOMED | TRUE |  | 0.799 | 0 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.799 | 2,326,960 |
| 42868409 | Thrombin time.high dose in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.797 | 0 |
| 42870499 | Thrombin time actual/Normal | LOINC | TRUE | % | 0.793 | 0 |
| 3041066 | Chromogranin A [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.792 | 0 |
| 1001530 | Calprotectin [Mass/volume] in Synovial fluid | LOINC | TRUE | mg/L | 0.791 | 0 |
| 3007399 | Protein C Ag [Mass/volume] in Platelet poor plasma | LOINC | TRUE |  | 0.791 | 1,930 |
| 37163397 | Chromogranin B molar concentration in serum | SNOMED | TRUE |  | 0.790 | 0 |
| 37170053 | Macroprolactin arbitrary concentration in serum | SNOMED | TRUE |  | 0.790 | 0 |
| 3014391 | Thrombin time [Interpretation] in Blood | LOINC | TRUE |  | 0.784 | 2,290 |
| 2212143 | Corticotropic releasing hormone (CRH) stimulation panel This panel must include the following: Cortisol (82533 x 6) Adrenocorticotropic hormone (ACTH) (82024 x 6) | CPT4 | TRUE |  | 0.783 | 2,040 |
| 4315019 | Protein S, functional assay | SNOMED | TRUE |  | 0.783 | 0 |
| 4268295 | Plasma antithrombin III activity | SNOMED | TRUE |  | 0.781 | 1,162,770 |
| 3034356 | Lactoferrin [Mass/volume] in Stool | LOINC | TRUE | kg/L | 0.780 | 29,140 |
| 3022519 | Antithrombin [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.780 | 5,430 |
| 3043980 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after addition of normal plasma | LOINC | TRUE | s | 0.780 | 4,260 |
| 4236438 | Thrombin time ratio | SNOMED | TRUE |  | 0.779 | 0 |
| 3048415 | Thrombin time in Platelet poor plasma by Coagulation assay --after addition of heparinase | LOINC | TRUE | s | 0.778 | 1,250 |
| 40757350 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after 1:4 addition of normal plasma | LOINC | TRUE | s | 0.776 | 0 |
| 1259712 | Giardia lamblia trophozoites [Presence] in Stool by Microscopy | LOINC | TRUE |  | 0.773 | 0 |
| 37394218 | Plasma antithrombin III level | SNOMED | TRUE |  | 0.771 | 0 |
| 4306427 | Plasma protein C antigen level | SNOMED | TRUE |  | 0.767 | 344,120 |
| 3031800 | Alpha 1 antitrypsin actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.755 | 0 |
| 3039568 | Lactoferrin [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.755 | 19,040 |
| 3042044 | Coproporphyrin [Mass/mass] in Stool | LOINC | TRUE |  | 0.751 | 0 |
| 646647 | Antithrombin Ag [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.751 | 0 |
| 40759632 | Porphyrins [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 0.750 | 0 |
| 40484574 | Quantitative measurement of calprotectin in stool specimen | SNOMED | TRUE |  | 0.750 | 15,820 |
| 3051707 | Protein [Mass/volume] in Stool | LOINC | TRUE | g/L | 0.747 | 0 |
| 3050463 | Anaplasma sp [Presence] in Specimen by Light microscopy | LOINC | TRUE |  | 0.745 | 0 |
| 3005296 | Entamoeba histolytica [Presence] in Stool by Trichrome stain | LOINC | TRUE |  | 0.745 | 1,240 |
| 36203863 | Transferrin.gastrointestinal [Mass/volume] in Stool by Immunoassay | LOINC | TRUE | ug/L | 0.745 | 0 |
| 3016005 | Antithrombin Ag [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | mg/L | 0.742 | 15,100 |
| 36659744 | Cortisol.free post corticotropin stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.742 | 0 |
| 37020440 | Trichomonas vaginalis [Presence] in Genital specimen by Light microscopy | LOINC | TRUE |  | 0.735 | 0 |
| 37019529 | Parasite [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.733 | 0 |
| 649150 | Giardia sp [Presence] in Stool by Light microscopy | LOINC | FALSE |  | 0.731 | 0 |
| 1616470 | Cortisol, glucose, and somatotropin post arginine stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.731 | 0 |
| 3966709 | Cortisol and 17-Hydroxyprogesterone post corticotropin stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.727 | 0 |
| 3038458 | Plasmodium sp [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.726 | 0 |
| 3965442 | 17-Hydroxypregnenolone and 17-Hydroxyprogesterone p corticotropin stim panel - Serum or Plasma | LOINC | TRUE |  | 0.725 | 0 |
| 3049218 | Ehrlichia sp [Presence] in Specimen by Light microscopy | LOINC | TRUE |  | 0.724 | 0 |
| 2212138 | ACTH stimulation panel; for adrenal insufficiency This panel must include the following: Cortisol (82533 x 2) | CPT4 | TRUE |  | 0.721 | 110,040 |
| 1616939 | Acanthamoeba sp Ab [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.717 | 0 |
| 36304283 | Amoeba identified in Stool by Wet preparation | LOINC | TRUE |  | 0.717 | 0 |
| 4014028 | Chorionic gonadotropin stimulation panel, testosterone response | SNOMED | TRUE |  | 0.714 | 62,650 |
| 3045515 | ACTH stimulation test using IV corticosteroids in Serum or Plasma | LOINC | TRUE |  | 0.710 | 4,760 |
| 1761839 | Gliadin 33 mer peptide [Mass/volume] in Stool by Immunoassay | LOINC | TRUE | ug/L | 0.710 | 0 |
| 4170855 | Adrenocorticotropic hormone measurement | SNOMED | TRUE |  | 0.704 | 818,970 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1066 | -amebvr |  |  | 731 | 357 | 100% | name | 100 |  |  | N[16];A[45] |  | -Ameeba, värjäys (trofozoiitit) |  |  |  | Amoeba trophozoites [Presence] in Specimen by Light microscopy |
| 1067 | as-prot | g/l | g/l | 1040 | 799 | 72% | name+unit+values | 0.1 | [7.1, 11.9, 16.6, 23.6, 28, 32.6, 36.5, 39.3, 44] | AF[0,30] AM[0,30] | N[262];A[179] |  | As-Proteiini |  | Ascitic fluid |  | Protein [Mass/volume] in Peritoneal fluid |
| 1068 | b-tnt |  |  | 2359 | 1306 | 96% | name+values | 94.4 | [42, 46, 49, 57, 66, 84, 144, 246, 439] | AF[0,50] AM[0,50] | N[407];A[81] | BELOW 91% |  | Troponiini T | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 1069 | b-tnt-o | ng/l | ng/l | 1257 | 822 | 8% | name+unit+values | 0.4 | [0, 41, 45, 50, 56, 65, 85, 129, 225] | AF[0,50] AM[0,50] | N[75];A[313];H[11] |  |  | Troponiini T (kval) | Blood | Qualitative test (also semi-quantitative) | Troponin T.cardiac [Mass/volume] in Blood |
| 1070 | b-tnt-o |  |  | 14295 | 8892 | 92% | name+values | 97.34 | [40, 40, 40, 42, 50, 56, 70, 106, 161] | AF[0,50] AM[0,50] | N[2468];A[172] | POS <1%, NEG 5%, ABOVE <1%, BELOW 86% |  | Troponiini T (kval) | Blood | Qualitative test (also semi-quantitative) | Troponin T.cardiac [Mass/volume] in Blood |
| 1071 | di-prot | mg/l | mg/l | 603 | 101 | 82% | name+unit+values | 0 | [293, 363, 422, 495, 561, 657, 778, 1007, 1327] |  | N[85] |  | Di-Proteiini |  | Dialysis fluid |  | Protein [Mass/volume] in Dialysis fluid |
| 1072 | du-prot | g | g/24h | 6031 | 2567 | 27% | name+unit+values | 0.96 | [0.12, 0.2, 0.34, 0.5, 0.8, 1.19, 1.7, 2.52, 4.11] | AF[,0.1] AM[,0.1] | N[55];A[5251];H[131] |  | dU-Proteiini |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 1073 | du-prot | mg | mg | 11113 | 4279 | 49% | name+unit+values | 0 | [99, 153, 252, 412, 652, 1007, 1580, 2523, 4354] | AF[0,140] AM[0,140] | N[217];A[7283];H[2015];HH[29] |  | dU-Proteiini |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 1074 | du-prot |  |  | 4980 | 2574 | 22% | name | 100 |  | AF[0,100] AM[0,100] | N[314];A[735];H[53] | ABOVE <1%, BELOW 31% | dU-Proteiini |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 1075 | f-calpro | ug/g | ug/g | 160560 | 60844 | 89% | name+unit+values | 0.43 | [14, 24, 36, 55, 84, 130, 214, 391, 887] | AF[0,100] AM[0,100] MF[0,100] MM[,100] | N[27368];A[48060];H[26205] |  | F -Kalprotektiini; F -Calprotectin |  | Feces |  | Calprotectin [Mass/mass] in Stool |
| 1076 | f-calpro |  |  | 19830 | 14572 | 11% | name | 100 |  | AF[0,100] AM[0,100] MF[0,100] MM[0,100] | N[3304];A[1322];H[405] | POS <1%, NEG 4%, ABOVE 8%, BELOW 71% | F -Kalprotektiini; F -Calprotectin |  | Feces |  | Calprotectin [Mass/mass] in Stool |
| 1077 | f-kalprotektiini | ug/g | ug/g | 1704 | 1246 | 91% | name+unit+values | 0 | [18, 27, 39, 56, 75, 104, 157, 249, 503] | AF[0,100] AM[0,100] | N[457];A[457];H[240] |  |  |  | Feces |  | Calprotectin [Mass/mass] in Stool |
| 1078 | f-kalprotektiini,feia | ug/g | ug/g | 1145 | 598 | 98% | name+unit+values | 0 | [20, 32, 46, 62, 90, 121, 163, 243, 462] | AF[,100] | A[527] |  |  |  | Feces |  | Calprotectin [Mass/mass] in Stool by Immunoassay |
| 1079 | f-kalprotektiini,ulosteesta | ug/g | ug/g | 1098 | 713 | 87% | name+unit+values | 0 | [38, 73, 120, 183, 270, 380, 517, 725, 1188] | AF[0,100] AM[0,100] | N[65];A[817] |  |  |  | Feces |  | Calprotectin [Mass/mass] in Stool |
| 1080 | fp-cga | nmol/l | nmol/l | 10783 | 3352 | 95% | name+unit+values | 0.04 | [0.7, 1, 1.7, 2.2, 2.7, 3.4, 4.4, 7.5, 18.1] | AF[,3] AM[,3] MM[,3] | N[2820];A[4233];H[1292] |  | fP-Kromograniini A |  | Fasting plasma |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 1081 | fp-cga |  |  | 621 | 405 | 5% | name+values | 76.97 | [1.9, 2.3, 2.5, 2.9, 3.1, 3.7, 4.5, 5.8, 8] | AF[,3] AM[,3] | N[82];A[133];H[19] | BELOW 39% | fP-Kromograniini A |  | Fasting plasma |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 1082 | fs-cga | nmol/l | nmol/l | 6435 | 1973 | 95% | name+unit+values | 0.22 | [0.7, 0.9, 1.2, 1.4, 1.9, 2.5, 3.4, 5.3, 12.9] | AF[,2.1] AM[,2.1] | N[169];A[2483];H[159] |  | fS-Kromograniini A |  | Fasting serum |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 1083 | fs-lipo(a) | mg/l | mg/l | 1013 | 906 | 85% | name+unit+values | 0.3 | [30, 50, 70, 92, 131, 193, 320, 516, 790] | AF[,300] AM[,300] | N[421];A[35];H[173] |  | fS-Lipoproteiini (a) |  | Fasting serum |  | Lipoprotein (a) [Mass/volume] in Serum or Plasma --fasting |
| 1084 | fs-lipoa1 | g/l | g/l | 4188 | 3136 | 99% | name+unit+values | 0 | [1.24, 1.32, 1.39, 1.45, 1.51, 1.58, 1.65, 1.75, 1.9] | AF[1.4,] AM[1.2,] | N[854];A[37];L[585];H[10] |  | fS-Lipoproteiini, apo A1 |  | Fasting serum |  | Apolipoprotein A-I [Mass/volume] in Serum or Plasma --fasting |
| 1085 | fs-lipob | g/l | g/l | 5635 | 3738 | 98% | name+unit+values | 0 | [0.62, 0.71, 0.78, 0.85, 0.91, 0.98, 1.06, 1.16, 1.31] | AF[,0.9] AM[,0.9] | N[683];A[746];L[11];H[1969] |  | fS-Lipoproteiini, apo B |  | Fasting serum |  | Apolipoprotein B [Mass/volume] in Serum or Plasma --fasting |
| 1086 | kroon.inf. |  |  | 730 | 629 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1087 | li-prot | mg/l | mg/l | 16561 | 12108 | 94% | name+unit+values | 0.1 | [215, 270, 315, 357, 400, 453, 526, 637, 920] | AF[250,450] AM[250,620] MF[150,450] MM[150,450] | N[2823];A[4241];L[272];H[991] |  | Li-Proteiini |  | Cerebrospinal fluid |  | Protein [Mass/volume] in Cerebral spinal fluid |
| 1088 | li-prot |  |  | 769 | 675 | 4% | name+values | 56.44 | [242, 288, 330, 371, 408, 435, 507, 593, 790] | AF[150,450] AM[200,600] | N[9];A[136];L[9];H[23] | ABOVE 2%, BELOW 1% | Li-Proteiini |  | Cerebrospinal fluid |  | Protein [Mass/volume] in Cerebral spinal fluid |
| 1089 | omap-troponiinit |  |  | 866 | 642 | 100% | name+values | 86.03 | [41, 43, 44, 46, 49, 49, 54, 63, 91] |  |  | BELOW 86% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1090 | p-acth | ng/l | ng/l | 10871 | 6800 | 87% | name+unit+values | 0.39 | [8, 11, 14, 17, 21, 25, 31, 40, 66] | AF[7,46] AM[7,46] MF[,46] MM[,46] | N[2706];A[1189];L[14];H[447] |  | P -Adrenokortikotropiini |  | Plasma |  | Corticotropin [Mass/volume] in Plasma |
| 1091 | p-acth |  |  | 1593 | 1219 | 13% | name+values | 78.84 | [9.5, 12.6, 16, 19, 24, 27, 32, 39, 59] | AF[7,46] AM[7,46] MF[,46] MM[,46] | N[292];A[194];L[25];H[21] | ABOVE 1%, BELOW 64% | P -Adrenokortikotropiini |  | Plasma |  | Corticotropin [Mass/volume] in Plasma |
| 1092 | p-adrenokortikotropiini | ng/l | ng/l | 575 | 452 | 87% | name+unit+values | 0 | [9, 12, 14, 18, 21, 25, 31, 40, 59] | AF[0,46] AM[0,46] | N[37];A[72];H[6] |  |  |  | Plasma |  | Corticotropin [Mass/volume] in Plasma |
| 1093 | p-at3 | % | % | 35169 | 12575 | 98% | name+unit+values | 0.01 | [55, 68, 78, 86, 92, 98, 104, 111, 121] | AF[85,125] AM[85,125] MF[85,125] MM[85,125] | N[9358];A[7803];L[6548];H[1392] |  | P -Antitrombiini III |  | Plasma |  | Antithrombin actual/normal in Plasma |
| 1094 | p-at3 |  |  | 770 | 661 | 2% | name+values | 51.69 | [78, 89, 93, 98, 102, 107, 110, 115, 120] | AF[87,111] AM[87,111] | N[56];A[167];L[41];H[33] | ABOVE 3%, BELOW 3% | P -Antitrombiini III |  | Plasma |  | Antithrombin actual/normal in Plasma |
| 1095 | p-fii | % | % | 888 | 794 | 47% | name+unit+values | 0.34 | [62, 77, 83, 88, 93, 98, 102, 107, 113] | AF[80,110] AM[80,110] | N[117];A[235];L[35] |  | P -Protrombiini |  | Plasma |  | Coagulation factor II activity actual/normal in Plasma |
| 1096 | p-fii |  |  | 1014 | 945 | 53% | name+values | 88.46 | [77, 84, 88, 91, 93, 97, 101, 106, 112] | AF[80,110] AM[80,110] | N[232];A[28] |  | P -Protrombiini |  | Plasma |  | Coagulation factor II activity actual/normal in Plasma |
| 1097 | p-lipob | g/l | g/l | 2556 | 2507 | 99% | name+unit+values | 0.04 | [0.6, 0.67, 0.73, 0.8, 0.85, 0.9, 0.96, 1.04, 1.16] | AF[,0.9] AM[,0.9] | N[1442];A[21];H[994] |  | P -Lipoproteiini, apo B |  | Plasma |  | Apolipoprotein B [Mass/volume] in Serum or Plasma |
| 1098 | p-pc | % | % | 7499 | 6739 | 90% | name+unit+values | 0.01 | [82, 95, 103, 110, 116, 123, 130, 139, 152] | AF[74,141] AM[74,141] MF[74,141] MM[74,141] | N[1904];A[1343];L[179];H[545];HH[11] |  | P -Proteiini C |  | Plasma |  | Protein C actual/normal in Plasma |
| 1099 | p-pc |  |  | 802 | 765 | 10% | name+values | 23.32 | [85, 97, 105, 109, 116, 123, 130, 138, 154] | AF[73,126] AM[73,126] | N[47];A[175];L[25];H[7];HH[15] |  | P -Proteiini C |  | Plasma |  | Protein C actual/normal in Plasma |
| 1100 | p-prl | mu/l | mu/l | 10969 | 6514 | 98% | name+unit+values | 0 | [139, 185, 223, 260, 305, 361, 435, 568, 902] | AF[102,496] AM[86,324] MF[102,496] | N[872];A[3035];L[63];H[441];HH[29] |  | P -Prolaktiini |  | Plasma |  | Prolactin [Units/volume] in Serum or Plasma |
| 1101 | p-ps | % | % | 1650 | 1581 | 79% | name+unit+values | 0.06 | [65, 77, 83, 90, 96, 101, 109, 116, 130] | AF[57,103] AM[72,139] MF[57,103] | N[20];A[468];L[9];H[18] |  | P -Proteiini S |  | Plasma | Basic screening | Protein S actual/normal in Plasma |
| 1102 | p-tni | ng/l | ng/l | 237473 | 59301 | 70% | name+unit+values | 0 | [4, 5, 7, 10, 15, 24, 45, 114, 706] | AF[,45] AM[,45] MF[,45] MM[,45] | N[76977];A[38699];H[37294] |  | P -Troponiini I |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 1103 | p-tni | ug/l | ug/l | 26726 | 8120 | 8% | name+unit+values | 0 | [0.01, 0.013, 0.02, 0.024, 0.031, 0.05, 0.077, 0.156, 0.68] | AF[,0.04] AM[,0.04] | N[239];A[13396] |  | P -Troponiini I |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 1104 | p-tni |  |  | 75603 | 35446 | 22% | name | 100 |  | AF[,25] AM[,0.04] MF[,25] MM[,45] | N[19176];A[2058];H[10] | NEG <1%, ABOVE <1%, BELOW 94% | P -Troponiini I |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 1105 | p-tnt | ng/l | ng/l | 462943 | 114713 | 85% | name+unit+values | 0.91 | [7, 9, 12, 15, 19, 25, 34, 50, 102] | AF[0,15] AM[0,15] MF[0,15] MM[0,15] | N[27048];A[228280];H[40907] |  | P -Troponiini T |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1106 | p-tnt |  |  | 83057 | 50186 | 15% | name | 100 |  | AF[0,15] AM[0,15] MF[0,15] MM[0,15] | N[8716];A[153] | NEG <1%, ABOVE <1%, BELOW 93% | P -Troponiini T |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1107 | p-tnt-o | ng/l | ng/l | 1418 | 862 | 7% | name+unit+values | 0 | [42, 45, 48, 52, 57, 65, 76, 106, 198] | AF[0,40] AM[0,40] | N[62];A[271];H[1017] |  | P -Troponiini T (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1108 | p-tnt-o |  |  | 18148 | 10892 | 93% | name+values | 98.68 | [43, 47, 52, 61, 70, 70, 83, 132, 221] | AF[0,40] AM[0,40] | N[2453];A[11];H[206] | NEG 2%, ABOVE <1%, BELOW 92% | P -Troponiini T (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1109 | p-troponiinii | ng/l | ng/l | 10955 | 4699 | 77% | name+unit+values | 0 | [4, 6, 8, 10, 14, 20, 33, 69, 234] | AF[,45] AM[,45] | A[2917] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 1110 | p-troponiinii |  |  | 3236 | 2151 | 23% | name | 99.38 |  | AF[,45] AM[,34] | N[16];H[8] | BELOW 79% |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 1111 | p-troponiinit | ng/l | ng/l | 13376 | 5980 | 90% | name+unit+values | 0 | [8, 10, 13, 16, 21, 26, 35, 51, 95] | AF[0,14] AM[0,14] | N[568];A[8212];H[163] |  |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1112 | p-troponiinit |  |  | 1544 | 1242 | 10% | name | 100 |  | AF[0,14] AM[0,15] | N[265];A[160] | BELOW 91% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1113 | p-tsh | miu/l | miu/l | 32583 | 9284 | 2% | name+unit+values | 0 | [0.71, 1.13, 1.46, 1.75, 2.07, 2.43, 2.87, 3.47, 4.56] | AF[0.3,4.2] AM[0.3,4.2] MM[0.5,3.6] | N[15259];A[5448] |  | P -Tyreotropiini |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1114 | p-tsh | mlu/l | miu/l | 4706 | 1285 | 0% | name+unit+values | 0 | [0.58, 1.02, 1.39, 1.7, 2.08, 2.5, 3, 3.67, 4.91] | AF[0.3,4.2] | N[3762];A[944] |  | P -Tyreotropiini |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1115 | p-tsh | mu/l | mu/l | 1802992 | 354755 | 95% | name+unit+values | 0.06 | [0.52, 0.92, 1.21, 1.5, 1.8, 2.11, 2.53, 3.11, 4.23] | AF[0.4,4.2] AM[0.4,4.2] MF[0.5,4.3] MM[0.5,5] | N[438341];A[199756];L[53017];LL[24];H[58583];HH[85] |  | P -Tyreotropiini |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1116 | p-tsh |  |  | 59520 | 29725 | 3% | name | 100 |  | AF[0.4,4.2] AM[0.5,4.2] MF[0.5,4.2] MM[0.4,5] | N[918];A[18199];L[7341];LL[69];H[6] | ABOVE <1%, BELOW 40% | P -Tyreotropiini |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1117 | p-tyreotropiini | mu/l | mu/l | 52250 | 28486 | 98% | name+unit+values | 0 | [0.61, 0.98, 1.27, 1.53, 1.82, 2.16, 2.58, 3.16, 4.3] | AF[0.5,4.4] AM[0.5,4.5] MF[0.5,4] MM[0.5,4] | N[16278];A[5445];L[818];H[1397] |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1118 | p-tyreotropiini |  |  | 940 | 520 | 2% | name+values | 62.98 | [0.069, 0.19, 0.37, 4.4, 4.9, 5.3, 5.9, 6.8, 9.6] | AF[0.4,4.2] AM[0.5,4.2] | A[674];L[99] | BELOW 45% |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1119 | p.-trombai | s | s | 5497 | 4867 | 95% | name+unit+values | 0 | [17, 18, 19, 19, 20, 20, 21, 22, 23] | AF[17,25] AM[17,25] MF[17,25] MM[17,25] | N[1893];A[472];L[136];H[175] |  |  |  |  |  | Thrombin time in Plasma |
| 1120 | pd-prot | g/l | g/l | 718 | 137 | 87% | name+unit+values | 0.56 | [0.38, 0.5, 0.65, 0.82, 1.12, 1.57, 2.5, 2.9, 3.8] |  | A[198] |  | Pd-Proteiini |  | Peritoneal dialysis fluid |  | Protein [Mass/volume] in Peritoneal dialysis fluid |
| 1121 | pf-prot | g/l | g/l | 7977 | 5585 | 89% | name+unit+values | 0.13 | [17, 22.3, 27, 31, 35, 38, 41, 44.3, 48] | AF[0,30] AM[0,30] | N[1531];A[2014];H[145] |  | Pf-Proteiini |  | Pleural fluid |  | Protein [Mass/volume] in Pleural fluid |
| 1122 | pf-prot |  |  | 988 | 843 | 11% | name+values | 79.66 | [15.9, 19, 22.9, 27.3, 32, 37, 40.7, 44, 47.7] | AF[0,30] AM[0,30] | N[309];A[15] | BELOW 54% | Pf-Proteiini |  | Pleural fluid |  | Protein [Mass/volume] in Pleural fluid |
| 1123 | pt-acth-r1 |  |  | 741 | 387 | 100% | name | 100 |  |  | N[14] |  | Pt-Adrenokortikotropiini-koe, lyhyt |  | Patient |  | Corticotropin stimulation test panel |
| 1124 | s-lipoa1 | g/l | g/l | 23142 | 20971 | 99% | name+unit+values | 0 | [1.2, 1.3, 1.4, 1.4, 1.5, 1.5, 1.6, 1.7, 1.8] | AF[1.3,2.1] AM[1.1,2.1] | N[21576];L[1060];H[360] |  | S -Lipoproteiini, apo A1 |  | Serum |  | Apolipoprotein A-I [Mass/volume] in Serum or Plasma |
| 1125 | s-lipob | g/l | g/l | 23143 | 20972 | 99% | name+unit+values | 0 | [0.6, 0.7, 0.7, 0.8, 0.8, 0.9, 1, 1, 1.2] | AF[0.6,1.3] AM[0.6,1.4] | N[21552];L[1065];H[380] |  | S -Lipoproteiini, apo B |  | Serum |  | Apolipoprotein B [Mass/volume] in Serum or Plasma |
| 1126 | s-prl | miu/l | miu/l | 1647 | 1529 | 5% | name+unit+values | 0 | [99, 123, 142, 161, 182, 206, 242, 295, 454] | AF[96,770] AM[53,360] | N[169];A[21];L[90];H[74] |  | S -Prolaktiini |  | Serum |  | Prolactin [Units/volume] in Serum or Plasma |
| 1127 | s-prl | mu/l | mu/l | 33340 | 19561 | 93% | name+unit+values | 0.12 | [116, 154, 188, 223, 266, 318, 394, 527, 841] | AF[102,496] AM[86,324] MF[50,496] MM[86,324] | N[7521];A[5394];L[647];H[3647] |  | S -Prolaktiini |  | Serum |  | Prolactin [Units/volume] in Serum or Plasma |
| 1128 | s-prl |  |  | 816 | 561 | 2% | name | 100 |  | AF[102,496] AM[86,324] | N[13];A[165];L[130] | BELOW 28% | S -Prolaktiini |  | Serum |  | Prolactin [Units/volume] in Serum or Plasma |
| 1129 | s-prlmakr |  |  | 2058 | 1497 | 100% | name | 100 |  |  | N[114] |  | S -Prolaktiini, makro |  | Serum |  | Macroprolactin [Presence] in Serum or Plasma |
| 1130 | s-prolaktiini | mu/l | mu/l | 1477 | 1189 | 95% | name+unit+values | 0 | [109, 142, 177, 210, 244, 289, 356, 433, 703] | AF[102,496] AM[,324] | N[46];A[330];H[22] |  |  |  | Serum |  | Prolactin [Units/volume] in Serum or Plasma |
| 1131 | s-prot | g/l | g/l | 100543 | 37983 | 99% | name+unit+values | 0.01 | [57, 61, 63, 65, 67, 69, 70.8, 73, 76.3] | AF[62,78] AM[62,78] MF[62,78] | N[19652];A[21929];L[6656];LL[9];H[1901] |  | S -Proteiini |  | Serum |  | Protein [Mass/volume] in Serum or Plasma |
| 1132 | s-prot |  |  | 1113 | 681 | 1% | name | 100 |  | AF[62,78] AM[62,78] | N[14];A[174] |  | S -Proteiini |  | Serum |  | Protein [Mass/volume] in Serum or Plasma |
| 1133 | s-proteiini | g/l | g/l | 2108 | 1125 | 95% | name+unit+values | 0 | [57, 60.4, 63.5, 66, 67.5, 69, 71, 73, 77] | AF[62,78] AM[62,78] | N[291];A[600];L[53];H[17] |  |  |  | Serum |  | Protein [Mass/volume] in Serum or Plasma |
| 1134 | s-tnt |  |  | 8477 | 6963 | 98% | name | 99.46 |  | AF[0,40] AM[0,40] MF[,40] | N[630];H[18] | NEG <1%, BELOW 98% | S -Troponiini T |  | Serum |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1135 | s-tsh | miu/l | miu/l | 95437 | 51397 | 23% | name+unit+values | 0 | [0.57, 0.91, 1.16, 1.38, 1.62, 1.89, 2.23, 2.71, 3.6] | AF[0.4,4] AM[0.4,4] | N[4431];A[1328];L[6343];H[6670] |  | S -Tyreotropiini |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1136 | s-tsh | mu/l | mu/l | 305661 | 151981 | 75% | name+unit+values | 0 | [0.61, 0.91, 1.13, 1.39, 1.6, 1.852, 2.2, 2.66, 3.5] | AF[0.4,4] AM[0.5,4] MF[0.4,4.5] MM[0.4,4.5] | N[114633];A[13834];L[15016];LL[36];H[12739];HH[22] |  | S -Tyreotropiini |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1137 | s-tsh |  |  | 5350 | 3571 | 1% | name | 100 |  | AF[0.4,4] AM[0.4,4] | N[122];A[842];L[2164];LL[85] | ABOVE <1%, BELOW 57% | S -Tyreotropiini |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1138 | s-tyreotropiini | mu/l | mu/l | 643 | 471 | 61% | name+unit+values | 0.31 | [0.7, 0.97, 1.21, 1.46, 1.7, 2, 2.31, 2.98, 4] | AF[0.4,4] AM[0.4,4] | N[552];A[91] |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1139 | sy-prot | g/l | g/l | 809 | 687 | 49% | name+unit+values | 1.36 | [28, 33, 36, 39, 41, 44, 47, 50, 54] | AF[10,30] AM[11,25] | N[12];A[659];H[25] |  | Sy-Proteiini |  | Synovial fluid |  | Protein [Mass/volume] in Synovial fluid |
| 1140 | sy-prot |  |  | 830 | 700 | 51% | name+values | 87.95 | [26, 31, 32, 34.7, 36.5, 38.5, 41, 45, 47] | AF[11,25] AM[10,30] | N[156];A[77];H[11] |  | Sy-Proteiini |  | Synovial fluid |  | Protein [Mass/volume] in Synovial fluid |
| 1141 | troponiini | ng/l | ng/l | 2933 | 1961 | 91% | name+unit+values | 0 | [7, 8, 10, 12, 14, 17, 22, 31, 46] | AF[0,15] AM[0,15] | N[1615];H[1318] |  |  |  |  |  | Troponin [Mass/volume] in Serum or Plasma |
| 1142 | troponiinit | ng/l | ng/l | 7766 | 3544 | 90% | name+unit+values | 0 | [7, 9, 12, 15, 18, 24, 32, 47, 88] | AF[0,14] AM[0,14] | N[33];A[4700] |  |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1143 | troponiinit |  |  | 904 | 667 | 10% | name | 100 |  | AF[0,14] AM[0,14] | N[10] | BELOW 80% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1144 | tyreotropiini | mu/l | mu/l | 852 | 751 | 54% | name+unit+values | 0 | [0.47, 0.84, 1.2, 1.4, 1.6, 1.9, 2.2, 2.7, 3.4] | AF[0.27,4.2] AM[0.27,4.2] | N[751];A[101] |  |  |  |  |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1145 | tyreotropiini |  |  | 721 | 277 | 46% | name | 100 |  | AF[0.27,4.2] | N[307];A[15] | BELOW 2% |  |  |  |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1146 | tyreotropiini(tsh) | mu/l | mu/l | 614 | 515 | 91% | name+unit+values | 0 | [0.56, 0.95, 1.2, 1.5, 1.7, 1.9, 2.2, 2.7, 3.6] | AF[0.27,4.2] AM[0.27,4.2] | N[536];A[78] |  |  |  |  |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1147 | u-prot | g/l | g/l | 13346 | 3457 | 24% | name+unit+values | 2.44 | [0.06, 0.09, 0.1, 0.12, 0.2, 0.23, 0.4, 0.6, 1.1] | AF[0,0.1] AM[0,0.1] MF[0,0.1] MM[0,0.1] | N[336];A[8488];H[154] |  | U -Proteiini |  | Urine |  | Protein [Mass/volume] in Urine |
| 1148 | u-prot | mg/l | mg/l | 18972 | 5770 | 34% | name+unit+values | 0 | [1, 57, 79, 99, 123, 155, 205, 310, 743] | AF[0,200] AM[0,200] MF[0,150] MM[0,200] | N[4583];A[3933];H[3093];HH[36] | POS 4% | U -Proteiini |  | Urine |  | Protein [Mass/volume] in Urine |
| 1149 | u-prot |  |  | 22982 | 9501 | 42% | name | 100 |  | AF[0,0.1] AM[0,0.1] MF[0,150] MM[0,150] | N[4245];A[85] | POS 7%, NEG 23%, ABOVE <1%, BELOW 60% | U -Proteiini |  | Urine |  | Protein [Mass/volume] in Urine |
| 1150 | u-proteiini | mg/l | mg/l | 525 | 140 | 63% | name+unit+values | 0 | [76, 92, 112, 133, 157, 194, 237, 312, 512] | AF[0,200] | N[19];A[199] |  |  |  | Urine |  | Protein [Mass/volume] in Urine |
| 1151 | u-proteiinitstix |  |  | 1521 | 1016 | 100% | name+values | 96.19 | [1, 1, 1, 2, 2, 2, 3, 3, 4] |  | N[1060] | POS 29%, NEG 34% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |

