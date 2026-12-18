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
Here is group 1132.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3023410 | Appearance of Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 117,320 |
| 3028300 | Cannabinoids [Presence] in Urine | LOINC | TRUE |  | 1.000 | 647,870 |
| 3027946 | Carbon dioxide [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 30,284,470 |
| 3023024 | Carbon dioxide [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 1.000 | 1,363,370 |
| 3003932 | Carbon dioxide [Partial pressure] in Arterial cord blood | LOINC | TRUE | mm[Hg] | 1.000 | 103,860 |
| 3021447 | Carbon dioxide [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 1,584,440 |
| 3007696 | Carbon dioxide [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 1.000 | 149,390 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 3,880,820 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 30,240,600 |
| 3027315 | Oxygen [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 1.000 | 2,596,140 |
| 3028626 | Oxygen [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 1.000 | 682,270 |
| 3021706 | Oxygen [Partial pressure] in Arterial cord blood | LOINC | TRUE | mm[Hg] | 1.000 | 151,370 |
| 3026677 | Oxygen [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 1.000 | 117,690 |
| 3035880 | pH of Pleural fluid | LOINC | TRUE | [pH] | 1.000 | 82,250 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 1.000 | 15,315,560 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 1.000 | 1,537,530 |
| 3022670 | pH of Venous cord blood | LOINC | TRUE | [pH] | 1.000 | 114,270 |
| 3006598 | pH of Arterial cord blood | LOINC | TRUE | [pH] | 1.000 | 1,096,240 |
| 3039180 | pH of Dialysis fluid | LOINC | TRUE | [pH] | 1.000 | 0 |
| 3049433 | pH of Vaginal fluid | LOINC | TRUE | [pH] | 1.000 | 0 |
| 3028110 | Bile acid [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.981 | 231,370 |
| 3034274 | Bile acid [Moles/volume] in Serum --fasting | LOINC | TRUE | umol/L | 0.966 | 2,110 |
| 3009471 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.954 | 125,160 |
| 3011972 | Carbon dioxide [Partial pressure] in Cord blood | LOINC | TRUE | mm[Hg] | 0.949 | 86,160 |
| 3029555 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --1st specimen fasting | LOINC | TRUE | mmol/L | 0.944 | 0 |
| 3028646 | Oxygen [Partial pressure] in Cord blood | LOINC | TRUE | mm[Hg] | 0.942 | 111,720 |
| 3032218 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --3rd specimen fasting | LOINC | TRUE | mmol/L | 0.941 | 0 |
| 3029054 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --5th specimen fasting | LOINC | TRUE | mmol/L | 0.941 | 0 |
| 40761580 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --6th specimen fasting | LOINC | TRUE | mmol/L | 0.939 | 0 |
| 3035798 | Bile acid.dihydroxy [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.937 | 0 |
| 40765159 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --10th specimen fasting | LOINC | TRUE | mmol/L | 0.937 | 0 |
| 40765157 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --8th specimen fasting | LOINC | TRUE | mmol/L | 0.935 | 0 |
| 40761579 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --7th specimen fasting | LOINC | TRUE | mmol/L | 0.933 | 0 |
| 40765158 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --9th specimen fasting | LOINC | TRUE | mmol/L | 0.931 | 0 |
| 3032675 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --2nd specimen fasting | LOINC | TRUE | mmol/L | 0.929 | 0 |
| 647628 | Cannabinoids synthetic [Presence] in Urine | LOINC | FALSE |  | 0.926 | 0 |
| 3013290 | Carbon dioxide [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 0.922 | 14,704,950 |
| 3021513 | Carbon dioxide [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.921 | 278,560 |
| 44806428 | pH of umbilical cord venous blood | SNOMED | TRUE |  | 0.920 | 0 |
| 1616989 | Carbon dioxide [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.918 | 0 |
| 3034882 | Bile acid.trihydroxy [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.916 | 0 |
| 3011988 | pH of Cord blood | LOINC | TRUE | [pH] | 0.911 | 86,160 |
| 1616654 | Oxygen [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.908 | 0 |
| 40762366 | Oxygen capacity [Volume Fraction] in Arterial blood | LOINC | TRUE | % | 0.906 | 98,620 |
| 3042943 | Fatty acid essential (C12-C22) panel - Serum or Plasma | LOINC | TRUE |  | 0.905 | 0 |
| 44806434 | pH of umbilical cord arterial blood | SNOMED | TRUE |  | 0.905 | 0 |
| 3006932 | Cannabinoids [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.905 | 20,704,000 |
| 3052961 | Cannabinoids [Presence] in Specimen by Confirmatory method | LOINC | TRUE |  | 0.903 | 25,500 |
| 3038071 | Oxygen [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.898 | 416,130 |
| 3047178 | Yeast [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.897 | 93,320 |
| 3029246 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.896 | 0 |
| 3014310 | Cannabinoids [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.894 | 576,000 |
| 3032759 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.893 | 19,920 |
| 4065661 | Cerebrospinal fluid appearance | SNOMED | TRUE |  | 0.888 | 0 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.888 | 0 |
| 646979 | Cannabinoids [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 3027772 | Cannabinoids [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.885 | 55,780 |
| 40761542 | Other elements in Urine sediment | LOINC | TRUE |  | 0.883 | 0 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.883 | 409,190 |
| 3028064 | Tetrahydrocannabinol [Presence] in Urine | LOINC | TRUE |  | 0.882 | 1,599,510 |
| 3037955 | Cannabinoids [Presence] in Blood | LOINC | TRUE |  | 0.881 | 4,140 |
| 3026217 | Bile acid [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.877 | 1,310 |
| 43055010 | Cannabinoids synthetic [Presence] in Specimen by Screen method | LOINC | TRUE |  | 0.875 | 14,150 |
| 3010251 | Oxygen [Partial pressure] in Body fluid | LOINC | TRUE | mm[Hg] | 0.874 | 0 |
| 3029797 | Carbon dioxide [Partial pressure] in Capillary blood by Transcutaneous CO2 monitor | LOINC | TRUE |  | 0.874 | 0 |
| 40761543 | Other elements [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.874 | 24,162,130 |
| 3002142 | Oxygen [Partial pressure] in Gas | LOINC | TRUE | mm[Hg] | 0.874 | 0 |
| 3001938 | Carbon dioxide [Partial pressure] (8 hour minimum) in Capillary blood | LOINC | TRUE |  | 0.874 | 0 |
| 44806429 | Partial pressure of oxygen in umbilical cord venous blood | SNOMED | TRUE |  | 0.873 | 0 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.873 | 32,190 |
| 3025516 | Carbon dioxide [Partial pressure] in Capillary blood --pre XXX treatment | LOINC | TRUE |  | 0.871 | 0 |
| 3002225 | Fatty acids [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 25,590 |
| 21490848 | Carbon dioxide [Partial pressure] in Pulmonary artery | LOINC | TRUE |  | 0.869 | 0 |
| 3053227 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Cord blood | LOINC | TRUE | mm[Hg] | 0.869 | 0 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.868 | 1,080,290 |
| 43533388 | Cannabinoids [Presence] in Urine by Screen method >50 ng/mL | LOINC | TRUE |  | 0.867 | 371,900 |
| 1469660 | pH of Arterial cord blood by calculation adjusted to eucapnic level | LOINC | TRUE | [pH] | 0.867 | 0 |
| 3036839 | Oxygen [Partial pressure] in Capillary blood --pre treatment | LOINC | TRUE |  | 0.867 | 0 |
| 3027480 | Carbon dioxide [Partial pressure] in Body fluid | LOINC | TRUE | mm[Hg] | 0.866 | 1,440 |
| 42868626 | Cannabinoids [Presence] in Urine by Screen method >20 ng/mL | LOINC | TRUE |  | 0.865 | 35,110 |
| 3003892 | Carbon dioxide [Partial pressure] in Capillary blood --pre bronchodilation | LOINC | TRUE |  | 0.865 | 0 |
| 3024473 | Bile acid.dihydroxy [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.864 | 0 |
| 3045280 | Tetrahydrocannabinol [Presence] in Specimen | LOINC | TRUE |  | 0.863 | 46,710 |
| 3014204 | Oxygen saturation in Venous cord blood | LOINC | TRUE | % | 0.861 | 104,540 |
| 3045669 | Fatty acid comprehensive (C8-C26) panel - Serum or Plasma | LOINC | TRUE |  | 0.860 | 0 |
| 3024732 | Candida albicans Ag [Presence] in Serum | LOINC | TRUE |  | 0.859 | 0 |
| 3004097 | Oxygen content in Capillary blood | LOINC | TRUE | mol/L | 0.859 | 29,550 |
| 42537408 | Partial pressure of carbon dioxide in umbilical cord venous blood | SNOMED | TRUE |  | 0.858 | 0 |
| 3006046 | Bile acid [Moles/volume] in Serum --2 hours post meal | LOINC | TRUE | umol/L | 0.858 | 0 |
| 3029954 | Bile acid [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.858 | 0 |
| 3033870 | Appearance of Spun Cerebral spinal fluid | LOINC | TRUE |  | 0.856 | 91,940 |
| 3033254 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.855 | 13,990 |
| 3030251 | pH of Pleural fluid by Test strip | LOINC | TRUE | [pH] | 0.855 | 0 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 0.855 | 28,990,570 |
| 3030441 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.853 | 22,460 |
| 3031879 | Bile acid fractions panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.852 | 0 |
| 4089633 | Vaginal pH | SNOMED | TRUE |  | 0.852 | 0 |
| 3025093 | Yeast [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.851 | 24,710 |
| 3046121 | Yeast.hyphae [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.851 | 0 |
| 46235778 | Appearance of Cerebral spinal fluid--2nd tube | LOINC | TRUE |  | 0.851 | 0 |
| 3026138 | Bile acid.trihydroxy [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.850 | 0 |
| 42868514 | Candida krusei DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.850 | 19,070 |
| 3035968 | Oxygen [Partial pressure] in Capillary blood --post treatment | LOINC | TRUE |  | 0.850 | 0 |
| 43533747 | Bile acid [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.849 | 0 |
| 3030109 | pH of Arterial cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.849 | 0 |
| 46235777 | Appearance of Cerebral spinal fluid--1st tube | LOINC | TRUE |  | 0.849 | 0 |
| 3053288 | Cannabinoids [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.848 | 28,800 |
| 37020248 | Candida auris DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.848 | 6,150 |
| 42869606 | Oxygen saturation [Pure mass fraction] in Capillary blood | LOINC | TRUE | % | 0.848 | 1,070 |
| 46235779 | Appearance of Cerebral spinal fluid--3rd tube | LOINC | TRUE |  | 0.846 | 0 |
| 43533965 | Cannabinoids synthetic [Presence] in Blood | LOINC | TRUE |  | 0.846 | 0 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.846 | 417,580 |
| 3037750 | Candida albicans Ab [Presence] in Serum | LOINC | TRUE |  | 0.844 | 0 |
| 36031871 | Candida auris DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.844 | 5,810 |
| 3017553 | Oxygen [Partial pressure] (8 hour minimum) in Capillary blood | LOINC | TRUE |  | 0.844 | 0 |
| 3016103 | Fatty acids [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.844 | 3,620 |
| 36031488 | Candida auris DNA [Presence] in Blood by NAA with non-probe detection | LOINC | TRUE |  | 0.843 | 0 |
| 3012643 | Candida sp Ag [Presence] in Serum | LOINC | TRUE |  | 0.842 | 52,410 |
| 3014295 | Oxygen saturation in Arterial cord blood | LOINC | TRUE | % | 0.841 | 248,660 |
| 42868515 | Candida glabrata DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.841 | 17,500 |
| 37020838 | Candida krusei DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.841 | 0 |
| 3041290 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.839 | 404,140 |
| 3045156 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.838 | 3,062,850 |
| 36203583 | Candida krusei DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.838 | 8,970 |
| 46235780 | Appearance of Cerebral spinal fluid--4th tube | LOINC | TRUE |  | 0.838 | 0 |
| 4048220 | Blood oxygen pressure | SNOMED | TRUE |  | 0.837 | 0 |
| 42868513 | Candida parapsilosis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.837 | 19,020 |
| 3033680 | Candida sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.836 | 0 |
| 37175121 | PO2 (partial pressure of oxygen) in arterial blood | SNOMED | TRUE |  | 0.835 | 0 |
| 3021002 | Oxygen [Partial pressure] in Inhaled gas | LOINC | TRUE | mm[Hg] | 0.834 | 0 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.833 | 2,069,150 |
| 42869602 | Oxygen saturation [Pure mass fraction] in Venous cord blood | LOINC | TRUE | % | 0.833 | 0 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.833 | 125,016,930 |
| 36304001 | Fatty acid omega-3 and omega-6 panel - Serum or Plasma | LOINC | TRUE |  | 0.831 | 0 |
| 3045930 | Fatty acid mitochondrial (C8-C18) panel - Serum or Plasma | LOINC | TRUE |  | 0.830 | 0 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 0.830 | 3,100,570 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.830 | 0 |
| 37019716 | Candida glabrata DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.830 | 1,920 |
| 36203582 | Candida glabrata DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.829 | 8,680 |
| 3016798 | Oxygen [Partial pressure] saturation adjusted to 0.5 in Venous blood | LOINC | TRUE | mm[Hg] | 0.829 | 187,720 |
| 37020785 | Candida parapsilosis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.828 | 0 |
| 36203584 | Candida parapsilosis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.828 | 8,970 |
| 3052598 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Cord blood | LOINC | TRUE | mm[Hg] | 0.828 | 0 |
| 42868512 | Candida tropicalis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.827 | 17,550 |
| 36203585 | Candida tropicalis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.826 | 8,970 |
| 37020000 | Candida tropicalis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.826 | 1,920 |
| 3039051 | Candida albicans IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.826 | 6,410 |
| 1175680 | Candida auris [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.825 | 0 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.824 | 207,270 |
| 3046905 | Bacteria [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.824 | 1,030 |
| 3032186 | pH of Venous cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.823 | 0 |
| 40758444 | Yeast [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.823 | 0 |
| 3009648 | Yeast [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.821 | 1,480 |
| 3043112 | pH of Pericardial fluid | LOINC | TRUE | [pH] | 0.820 | 3,100 |
| 3046729 | Fatty acid very long chain (C22-C26) panel - Serum or Plasma | LOINC | TRUE |  | 0.818 | 0 |
| 3966022 | Candida glabrata+krusei DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.818 | 0 |
| 4030799 | Blood gases, capillary measurement | SNOMED | TRUE |  | 0.817 | 7,160 |
| 3002924 | Fatty acids.nonesterified [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.817 | 14,880 |
| 4136739 | Pleural fluid pH measurement | SNOMED | TRUE |  | 0.817 | 0 |
| 3010437 | Character of Cerebral spinal fluid | LOINC | TRUE |  | 0.817 | 6,990 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.817 | 0 |
| 3029810 | Clarity of Cerebral spinal fluid | LOINC | TRUE |  | 0.816 | 84,710 |
| 40758994 | Palmitate (C16:0)/Laurate (C12:0) [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.815 | 15,520 |
| 43055234 | pH of Vaginal fluid by Test strip | LOINC | TRUE | [pH] | 0.815 | 0 |
| 3019230 | Fractional oxyhemoglobin in Venous blood | LOINC | TRUE | % | 0.814 | 855,820 |
| 40758434 | Fungus [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.814 | 48,660 |
| 3038077 | Color of Cerebral spinal fluid | LOINC | TRUE |  | 0.812 | 162,900 |
| 42869601 | Oxygen saturation [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.812 | 0 |
| 3964641 | Candida albicans and tropicalis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.811 | 0 |
| 1176041 | Candida krusei DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.811 | 0 |
| 3050160 | 3-Hydroxy fatty acid panel - Serum or Plasma | LOINC | TRUE |  | 0.809 | 0 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.809 | 0 |
| 3024723 | Cholesterol/Triglyceride [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.808 | 401,380 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.808 | 3,170,000 |
| 3000389 | Fatty acids.very long chain C26:0 (Hexacosanoate)/C22:0 (Docosanoate) [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.808 | 0 |
| 3050232 | Fatty acids.very long chain C26:1 (Hexacosenoate)/C22:0 (Docosanoate) [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.808 | 0 |
| 21491427 | Fatty acids.very long chain C26:1 (Hexacosenoate)/C22:0 (Docosanoate) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.807 | 0 |
| 36660692 | Candida auris [Presence] in Isolate by MS.MALDI-TOF | LOINC | TRUE |  | 0.806 | 0 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.806 | 3,403,090 |
| 3005250 | Fatty acids.very long chain C24:0 (Tetracosanoate)/C22:0 (Docosanoate) [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.806 | 0 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 0.805 | 554,540 |
| 3040042 | pH of 4 hour Urine | LOINC | TRUE | [pH] | 0.804 | 0 |
| 1616908 | Candida auris DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.804 | 0 |
| 3022806 | Fractional oxyhemoglobin in Capillary blood | LOINC | TRUE | % | 0.804 | 50,250 |
| 3026306 | Fatty acids.very long chain C26:0 (Hexacosanoate)/C22:0 (Docosanoate) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.803 | 0 |
| 3021901 | Oxygen saturation in Capillary blood | LOINC | TRUE |  | 0.803 | 682,180 |
| 1091103 | Candida glabrata DNA [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.801 | 0 |
| 42868511 | Candida albicans DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.799 | 17,510 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.799 | 232,970 |
| 3020030 | Yeast [Presence] in Urethra by Wet preparation | LOINC | TRUE |  | 0.798 | 0 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.797 | 544,310 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.796 | 4,841,100 |
| 3047204 | Trichomonas vaginalis [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.796 | 81,010 |
| 3020253 | Candida sp DNA [Presence] in Blood by Probe with amplification | LOINC | TRUE |  | 0.795 | 80,640 |
| 3044350 | Candida sp IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.794 | 0 |
| 1175633 | Candida glabrata DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.794 | 0 |
| 3014007 | Fractional oxyhemoglobin in Arterial blood | LOINC | TRUE | % | 0.792 | 6,721,360 |
| 37020107 | Candida kefyr DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.792 | 0 |
| 3965074 | Candida krusei DNA [Presence] in Body fluid by Probe.amp.tar | LOINC | TRUE |  | 0.792 | 0 |
| 36304350 | Candida auris ITS2 gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.791 | 0 |
| 36031763 | Candida auris DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.791 | 0 |
| 3044582 | Candida sp IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.790 | 0 |
| 3023037 | pH of Peritoneal fluid | LOINC | TRUE | [pH] | 0.789 | 68,040 |
| 3966151 | Candida krusei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.789 | 0 |
| 21492381 | Fatty acid comprehensive (C8-C26) panel - Red Blood Cells | LOINC | TRUE |  | 0.788 | 0 |
| 40767503 | Oxygen content in Capillary blood by calculation | LOINC | TRUE | % | 0.788 | 0 |
| 42869587 | Hematocrit [Pure volume fraction] of Arterial blood by calculation | LOINC | TRUE |  | 0.787 | 0 |
| 1469945 | Candida auris DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.787 | 0 |
| 37020017 | Candida albicans DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.787 | 1,920 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.787 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.787 | 10,283,980 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.786 | 0 |
| 3015501 | pH of 24 hour Urine | LOINC | TRUE | [pH] | 0.786 | 81,270 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.786 | 682,320 |
| 3031587 | Crystals [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.786 | 76,000 |
| 3964614 | Candida glabrata DNA [Presence] in Body fluid by Probe.amp.tar | LOINC | TRUE |  | 0.785 | 0 |
| 40762495 | Oxygen capacity [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.785 | 28,970 |
| 40759081 | Osmolality of Dialysis fluid | LOINC | TRUE | mmol/L | 0.783 | 0 |
| 1176242 | Candida tropicalis DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.783 | 0 |
| 3964895 | Candida tropicalis DNA [Presence] in Body fluid by Probe.amp.tar | LOINC | TRUE |  | 0.783 | 0 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 36032321 | Candida auris DNA [Presence] in Urine by NAA with non-probe detection | LOINC | TRUE |  | 0.782 | 0 |
| 4160052 | Capillary oxygen content | SNOMED | TRUE |  | 0.782 | 0 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 1091733 | Crystals [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.781 | 0 |
| 40761501 | Specimen pH acceptable of Urine | LOINC | TRUE |  | 0.780 | 150,700 |
| 42869593 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Capillary blood | LOINC | TRUE |  | 0.778 | 0 |
| 3965007 | Candida tropicalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.776 | 0 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.776 | 2,080,280 |
| 3040007 | pH of 2 hour Urine | LOINC | TRUE | [pH] | 0.775 | 0 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 0.775 | 52,179,580 |
| 3003291 | Casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.773 | 4,190,140 |
| 1092182 | Bacteria [Presence] in Urine sediment by Microscopy | LOINC | TRUE |  | 0.771 | 0 |
| 1175721 | Fatty acid omega-3 and omega-6 panel - Blood | LOINC | TRUE |  | 0.769 | 0 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.769 | 0 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.769 | 2,700 |
| 3046052 | Fatty acids pattern [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.769 | 1,670 |
| 21492398 | Fatty acid and triglyceride panel - 24 hour Stool | LOINC | TRUE |  | 0.767 | 0 |
| 3007350 | Amorphous sediment [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.766 | 4,245,390 |
| 3032576 | Artifact [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.766 | 477,960 |
| 21492827 | Other elements in Urine | LOINC | TRUE |  | 0.766 | 35,190 |
| 4037130 | Lipid panel | SNOMED | TRUE |  | 0.765 | 84,851,320 |
| 4193697 | Fatty acid measurement | SNOMED | TRUE |  | 0.764 | 56,640 |
| 40484161 | Measurement of blood gases in venous cord blood | SNOMED | TRUE |  | 0.763 | 37,530 |
| 3011422 | Epithelial cells [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.763 | 3,506,920 |
| 3026978 | Unidentified crystals [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.762 | 1,204,480 |
| 3049451 | pH of Cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.760 | 0 |
| 3018033 | pH of Cervical mucus | LOINC | TRUE | [pH] | 0.759 | 5,010 |
| 606776 | Finding of venous blood pH | SNOMED | TRUE |  | 0.756 | 0 |
| 1092248 | Bacteria [#/area] in Urine sediment by Microscopy | LOINC | TRUE | /[HPF] | 0.756 | 0 |
| 1617335 | Artifact [#/area] in Urine sediment by Light microscopy | LOINC | TRUE | /[HPF] | 0.753 | 0 |
| 21490868 | Fatty acid oxidation panel - Fibroblast | LOINC | TRUE |  | 0.753 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.752 | 1,655,540 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.752 | 0 |
| 21494584 | Fat intake panel | LOINC | TRUE |  | 0.748 | 0 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.748 | 1,095,870 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.747 | 2,300,850 |
| 40761539 | Cells [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.746 | 0 |
| 40757480 | Ammonia [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.745 | 0 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.743 | 0 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.743 | 404,160 |
| 4055298 | Urine pH test | SNOMED | TRUE |  | 0.742 | 6,066,250 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.741 | 0 |
| 36305388 | Crystals.amorphous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.741 | 0 |
| 1092008 | Casts [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.740 | 0 |
| 3033842 | Nitrogen [Mass/volume] in Dialysis fluid | LOINC | TRUE | g/L | 0.739 | 0 |
| 4173295 | pH measurement, vaginal fluid | SNOMED | TRUE |  | 0.738 | 0 |
| 3039887 | Crystals [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.738 | 14,710 |
| 21493904 | pH of Lower respiratory specimen | LOINC | TRUE | [pH] | 0.736 | 0 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.733 | 0 |
| 3008065 | pH of Synovial fluid | LOINC | TRUE | [pH] | 0.732 | 8,110 |
| 3024758 | Phosphate [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.730 | 0 |
| 40770970 | pH of Pericardial fluid by Test strip | LOINC | TRUE | [pH] | 0.729 | 0 |
| 3021118 | Fluoride [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.726 | 0 |
| 3035080 | pH of Amniotic fluid | LOINC | TRUE | [pH] | 0.725 | 7,230 |
| 3024544 | Chlorine [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.725 | 0 |
| 3016098 | Osmolality of Pleural fluid | LOINC | TRUE | mmol/kg | 0.723 | 0 |
| 36032009 | pH of Prostatic fluid | LOINC | TRUE | [pH] | 0.721 | 0 |
| 3052678 | Hematocrit [Volume Fraction] of Dialysis fluid by calculation | LOINC | TRUE | % | 0.721 | 0 |
| 3036773 | Calcium [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.720 | 0 |
| 3013516 | pH of Semen | LOINC | TRUE | [pH] | 0.715 | 131,750 |
| 3017758 | pH of Cerebral spinal fluid | LOINC | TRUE | [pH] | 0.706 | 70,670 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5963 | -vainajansäilytys |  |  | 329 | 329 | 100% | name | 100 |  |  | N[66] |  |  |  |  |  |  |
| 5964 | ab-o2-sis | % | % | 5629 | 2464 | 84% | name+unit+values | 0 | [11.6, 12.6, 13.5, 14.4, 15.4, 16.3, 17.3, 18.5, 19.9] | AF[18,23] AM[18,23] | N[185];A[2560];L[419] |  | aB-Happisisältö |  | Arterial blood | Content | Oxygen [Volume Fraction] in Arterial blood |
| 5965 | ab-o2-sis | ml/l | ml/l | 413 | 284 | 6% | name+unit+values | 0 | [119, 136, 147, 156, 164, 170, 180, 188, 202] |  | A[204] |  | aB-Happisisältö |  | Arterial blood | Content | Oxygen [Volume Fraction] in Arterial blood |
| 5966 | ab-o2-sis |  |  | 697 | 584 | 10% | name | 100 |  | AF[18,23] AM[18,23] |  |  | aB-Happisisältö |  | Arterial blood | Content | Oxygen [Volume Fraction] in Arterial blood |
| 5967 | b-candidaalbicans |  |  | 375 | 313 | 100% | name | 100 |  |  | N[9] |  |  |  | Blood |  | Candida albicans [Presence] in Blood |
| 5968 | b-candidaauris |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Candida auris [Presence] in Blood |
| 5969 | b-candidaglabrata |  |  | 373 | 312 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Candida glabrata [Presence] in Blood |
| 5970 | b-candidakrusei |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Candida krusei [Presence] in Blood |
| 5971 | b-candidaparapsilosis |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Candida parapsilosis [Presence] in Blood |
| 5972 | b-candidatropicalis |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Candida tropicalis [Presence] in Blood |
| 5973 | b-happiosapaine | kpa | kpa | 106 | 22 | 100% | name+unit | 0 |  |  |  |  |  |  | Blood |  | Oxygen [Partial pressure] in Blood |
| 5974 | cand.nativ |  |  | 286 | 139 | 100% | name | 100 |  |  | N[286] | POS 9%, NEG 86% |  |  |  |  | Candida [Presence] in Specimen by Wet preparation |
| 5975 | cb-happiosapaine | kpa | kpa | 236 | 164 | 100% | name+unit+values | 0 | [6.6, 7.3, 8, 8.4, 8.8, 9.4, 10, 10.7, 11.5] |  | A[16] |  |  |  | Capillary blood |  | Oxygen [Partial pressure] in Capillary blood |
| 5976 | cb-happoemästase |  |  | 149 | 90 | 100% | name | 100 |  |  | N[100] |  |  |  | Capillary blood |  | Blood gas panel - Capillary blood |
| 5977 | cb-hiilidioksidiosapaine | kpa | kpa | 242 | 170 | 90% | name+unit+values | 0 | [4.2, 4.5, 4.6, 4.8, 5, 5.1, 5.3, 5.7, 6] |  | N[6];A[80] |  |  |  | Capillary blood |  | Carbon dioxide [Partial pressure] in Capillary blood |
| 5978 | cb-o2-sis | % | % | 7736 | 3214 | 90% | name+unit+values | 0 | [11.8, 13.2, 14.3, 15.2, 16, 16.9, 17.8, 18.8, 20.2] |  |  |  | cB-Happisisältö |  | Capillary blood | Content | Oxygen [Volume Fraction] in Capillary blood |
| 5979 | cb-o2-sis | ml/l | ml/l | 461 | 211 | 5% | name+unit+values | 0 | [136, 143, 149, 157, 164, 171, 179, 190, 203] |  |  |  | cB-Happisisältö |  | Capillary blood | Content | Oxygen [Volume Fraction] in Capillary blood |
| 5980 | cb-o2-sis |  |  | 416 | 342 | 5% | name | 100 |  |  |  |  | cB-Happisisältö |  | Capillary blood | Content | Oxygen [Volume Fraction] in Capillary blood |
| 5981 | di-ph |  |  | 458 | 36 | 100% | name | 8.52 |  |  |  |  | Di-Happamuusaste |  | Dialysis fluid |  | pH of Dialysis fluid |
| 5982 | fl-ph |  |  | 126 | 114 | 100% | name+values | 3.97 | [4, 4, 4.4, 4.4, 4.7, 4.7, 5, 5.1, 5.8] |  |  |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Vaginal discharge |  | pH of Vaginal fluid |
| 5983 | fs-ffa | mmol/l | mmol/l | 175 | 68 | 90% | name+unit+values | 1.14 | [0.17, 0.24, 0.3, 0.37, 0.41, 0.5, 0.56, 0.68, 0.9] |  | N[10];A[39];H[6] |  | fS-Rasvahapot, vapaat |  | Fasting serum |  | Fatty acids.non-esterified [Moles/volume] in Serum or Plasma --fasting |
| 5984 | fs-sappihapot | umol/l | umol/l | 324 | 234 | 88% | name+unit+values | 0 | [1.4, 1.7, 2, 2.3, 2.8, 3.5, 4.4, 5.5, 9.2] | AF[,6] | N[32];A[53] |  |  |  | Fasting serum |  | Bile acids [Moles/volume] in Serum or Plasma --fasting |
| 5985 | happamuusaste,laskimoveri | ph | ph | 7649 | 3799 | 96% | name+unit+values | 0 | [7.32, 7.35, 7.37, 7.38, 7.39, 7.4, 7.41, 7.43, 7.45] | AF[7.32,7.42] AM[7.32,7.42] MF[7.32,7.42] MM[7.32,7.42] | A[2390] |  |  |  |  |  | pH of Venous blood |
| 5986 | happamuusaste,laskimoveri |  |  | 307 | 267 | 4% | name | 100 |  | AF[7.32,7.42] AM[7.32,7.42] |  |  |  |  |  |  | pH of Venous blood |
| 5987 | happiosapaine,laskimoveri | kpa | kpa | 3165 | 1600 | 95% | name+unit+values | 0 | [2.7, 3.1, 3.5, 3.8, 4.2, 4.7, 5.2, 6, 7.4] | AF[4,6.7] AM[4,6.7] | A[1774] |  |  |  |  |  | Oxygen [Partial pressure] in Venous blood |
| 5988 | happiosapaine,laskimoveri |  |  | 182 | 166 | 5% | name | 100 |  | AF[4,6.7] |  |  |  |  |  |  | Oxygen [Partial pressure] in Venous blood |
| 5989 | happiosapaine,valtimoveri | kpa | kpa | 126 | 96 | 91% | name+unit+values | 0 | [5.9, 6.7, 7.3, 7.7, 8.2, 8.7, 9.6, 11.5, 13.5] |  | A[92] |  |  |  |  |  | Oxygen [Partial pressure] in Arterial blood |
| 5990 | happisisältö,laskimoveri | % | % | 7621 | 3786 | 95% | name+unit+values | 0 | [4.2, 5.6, 6.9, 8.3, 9.5, 10.8, 12.2, 13.8, 15.8] | AF[13,18] AM[13,18] MM[13,18] | A[5880] |  |  |  |  |  | Oxygen [Volume Fraction] in Venous blood |
| 5991 | happisisältö,laskimoveri |  |  | 376 | 302 | 5% | name | 100 |  | AF[13,18] AM[13,18] |  |  |  |  |  |  | Oxygen [Volume Fraction] in Venous blood |
| 5992 | hiilidioksidiosapaine,laskimoveri | kpa | kpa | 3171 | 1602 | 95% | name+unit+values | 0 | [4.6, 5, 5.2, 5.5, 5.7, 5.9, 6.2, 6.4, 6.8] | AF[5.3,7.3] AM[5.3,7.3] | A[1103] |  |  |  |  |  | Carbon dioxide [Partial pressure] in Venous blood |
| 5993 | hiilidioksidiosapaine,laskimoveri |  |  | 176 | 161 | 5% | name | 100 |  | AF[5.3,7.3] |  |  |  |  |  |  | Carbon dioxide [Partial pressure] in Venous blood |
| 5994 | hiilidioksidiosapaine,valtimoveri | kpa | kpa | 127 | 96 | 91% | name+unit+values | 0 | [3.7, 4, 4.3, 4.6, 5, 5.3, 5.6, 6.1, 7] |  | A[72] |  |  |  |  |  | Carbon dioxide [Partial pressure] in Arterial blood |
| 5995 | kannab |  |  | 107 | 25 | 100% | name | 100 |  |  |  | POS 34%, NEG 54% |  |  |  |  | Cannabinoids [Presence] in Specimen |
| 5996 | kannabis |  |  | 111 | 50 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cannabinoids [Presence] in Specimen |
| 5997 | kannabis,kval |  |  | 407 | 151 | 100% | name | 100 |  |  |  | POS 10%, NEG 87% |  |  |  |  | Cannabinoids [Presence] in Specimen |
| 5998 | li-samenat |  |  | 382 | 254 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Appearance of Cerebral spinal fluid |
| 5999 | p-efa |  |  | 137 | 34 | 100% | name | 100 |  |  | N[37] |  | P -Rasvahapot, välttämättömät |  | Plasma |  | Fatty acids.essential panel - Serum or Plasma |
| 6000 | pf-happamuusaste |  |  | 400 | 320 | 100% | name+values | 26.5 | [7.23, 7.31, 7.38, 7.41, 7.43, 7.46, 7.48, 7.5, 7.53] |  | N[26];A[103];L[36] |  |  |  | Pleural fluid |  | pH of Pleural fluid |
| 6001 | rasvahappoprofiili | paketti | paketti | 245 | 212 | 76% | name+unit+values | 0 | [1, 1, 1, 1, 1, 1, 1, 1, 1] |  |  |  |  |  |  |  | Fatty acids panel |
| 6002 | s-rasvahappotasapaino |  |  | 267 | 245 | 100% | name+values | 0 | [52, 61, 65, 69, 73, 77, 80, 84, 89] |  |  |  |  |  | Serum |  | Fatty acids [Ratio] in Serum or Plasma |
| 6003 | sappihapot | umol/l | umol/l | 286 | 114 | 91% | name+unit+values | 0 | [3, 4, 5, 6, 8, 10, 12, 20, 39] | AF[0,6] AM[0,6] | N[71];A[81];H[88] |  |  |  |  |  | Bile acids [Moles/volume] in Serum or Plasma |
| 6004 | u-annat | u/field | u/field | 104 | 79 | 5% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[104] |  |  |  | Urine |  | Other elements [#/area] in Urine sediment by Microscopy |
| 6005 | u-annat |  |  | 2048 | 590 | 95% | name | 100 |  |  | N[2048] |  |  |  | Urine |  | Other elements [Presence] in Urine sediment by Microscopy |
| 6006 | u-canna-o | estimate | estimate | 206 | 140 | 0% | name+unit | 100 |  |  |  |  | U -Kannabis (kval) |  | Urine | Qualitative test (also semi-quantitative) | Cannabinoids [Presence] in Urine |
| 6007 | u-canna-o |  |  | 55784 | 26226 | 100% | name | 100 |  |  | N[8058];A[842] | POS 5%, NEG 91% | U -Kannabis (kval) |  | Urine | Qualitative test (also semi-quantitative) | Cannabinoids [Presence] in Urine |
| 6008 | u-happamuus |  |  | 205 | 138 | 100% | name+values | 0.49 | [6.5, 6.5, 7, 7, 7, 7, 7.5, 7.5, 8] |  | A[77] |  |  |  | Urine |  | pH of Urine |
| 6009 | u-happamuusaste | 1 | 1 | 273 | 176 | 2% | name+unit+values | 0 | [5.5, 6, 6, 6, 6, 6, 6.5, 6.5, 7] | AF[5,9] | N[273] |  |  |  | Urine |  | pH of Urine |
| 6010 | u-happamuusaste |  |  | 12184 | 6964 | 98% | name+values | 1.01 | [5.5, 6, 6, 6.5, 6.5, 7, 7, 7.5, 7.5] | AF[5,7] AM[5,7] | N[3857];A[1512];H[1073] | ABOVE <1% |  |  | Urine |  | pH of Urine |
| 6011 | u-ph | 1 | 1 | 663 | 536 | 0% | name+unit+values | 0 | [5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7, 7] |  |  |  | U -Happamuusaste |  | Urine |  | pH of Urine |
| 6012 | u-ph | form | ph | 688672 | 200736 | 97% | name+unit+values | 0 | [5, 5.5, 6, 6, 6.5, 6.5, 7, 7, 7.5] | AF[5,7] AM[5,7] MF[5,7] MM[5,7] | N[158652];A[46636];L[28];H[44888] |  | U -Happamuusaste |  | Urine |  | pH of Urine |
| 6013 | u-ph | ph | ph | 229 | 128 | 0% | name+unit+values | 0 | [5, 5.5, 5.5, 5.5, 5.5, 6, 6, 6.5, 7] | AF[5,9] AM[5,9] |  |  | U -Happamuusaste |  | Urine |  | pH of Urine |
| 6014 | u-ph |  |  | 21310 | 13674 | 3% | name | 100 |  | AF[5,9] AM[5,9] MF[5,9] | N[1538];A[177];L[70];H[98] | POS <1%, NEG <1%, ABOVE 4%, BELOW <1% | U -Happamuusaste |  | Urine |  | pH of Urine |
| 6015 | ua-pco2 | kpa | kpa | 396 | 383 | 87% | name+unit+values | 0.25 | [5, 5.9, 6.4, 6.8, 7.1, 7.6, 8, 8.4, 9.5] |  | N[62] |  |  | Hiilidioksidiosapaine | Umbilical artery blood |  | Carbon dioxide [Partial pressure] in Arterial cord blood |
| 6016 | ua-ph |  |  | 454 | 440 | 100% | name+values | 2.42 | [7.14, 7.19, 7.22, 7.25, 7.27, 7.29, 7.31, 7.33, 7.37] |  | N[62] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Umbilical artery blood |  | pH of Arterial cord blood |
| 6017 | ua-po2 | kpa | kpa | 385 | 372 | 87% | name+unit+values | 0.26 | [1.9, 2.2, 2.5, 2.8, 3.1, 3.4, 3.7, 4.2, 5] |  | N[61] |  |  | Happiosapaine | Umbilical artery blood |  | Oxygen [Partial pressure] in Arterial cord blood |
| 6018 | uv-pco2 | kpa | kpa | 142 | 134 | 87% | name+unit+values | 0 | [4.5, 4.9, 5.2, 5.4, 5.7, 5.9, 6.2, 6.7, 7.9] |  | N[21] |  |  | Hiilidioksidiosapaine | Umbilical venous blood |  | Carbon dioxide [Partial pressure] in Venous cord blood |
| 6019 | uv-ph |  |  | 165 | 157 | 100% | name+values | 3.64 | [7.17, 7.26, 7.3, 7.32, 7.34, 7.36, 7.37, 7.38, 7.41] |  | N[21] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Umbilical venous blood |  | pH of Venous cord blood |
| 6020 | uv-po2 | kpa | kpa | 140 | 132 | 86% | name+unit+values | 0 | [2.5, 2.9, 3.5, 3.7, 3.9, 4.2, 4.3, 4.7, 5.3] |  | N[21] |  |  | Happiosapaine | Umbilical venous blood |  | Oxygen [Partial pressure] in Venous cord blood |
| 6021 | vainaja |  |  | 148 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6022 | vb-happoemästase |  |  | 286 | 111 | 100% | name | 100 |  |  | N[15] |  |  |  | Venous blood |  | Blood gas panel - Venous blood |

