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
Here is group 1138.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,139,390 |
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 1,860,420 |
| 3015322 | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,246,980 |
| 3005229 | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,244,770 |
| 3043723 | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 486,640 |
| 3043747 | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 489,520 |
| 3027923 | C peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 25,620 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 6,801,420 |
| 3048689 | Calprotectin [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 1.000 | 327,940 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 394,272,380 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 880,220 |
| 3023465 | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,355,980 |
| 1091714 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3013742 | Prealbumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,829,810 |
| 3021584 | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 14,170 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 79,800 |
| 21494890 | Protein electrophoresis panel - 24 hour Urine | LOINC | TRUE |  | 1.000 | 2,370 |
| 3044927 | Protein electrophoresis panel - Urine | LOINC | TRUE |  | 1.000 | 10,820 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 3008486 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 1,747,240 |
| 42868691 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma by Dialysis | LOINC | TRUE | pmol/L | 1.000 | 0 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 16,525,740 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3029790 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 756,270 |
| 3016311 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 1.000 | 829,190 |
| 3024675 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma by Dialysis | LOINC | TRUE | ng/L | 0.971 | 186,110 |
| 40760007 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.967 | 6,811,540 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3010657 | Triiodothyronine (T3) Free [Mass/volume] in Serum or Plasma by Dialysis | LOINC | TRUE | ng/L | 0.962 | 43,110 |
| 3046681 | Beta 2 globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.955 | 0 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.955 | 1,125,480 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.952 | 38,655,570 |
| 42529010 | Calprotectin [Mass/volume] in Stool | LOINC | TRUE | mg/L | 0.949 | 11,860 |
| 3008598 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.949 | 29,415,200 |
| 3014620 | Thyroxine (T4) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.948 | 16,320 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.948 | 11,465,700 |
| 3051741 | Pregnancy associated plasma protein A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.947 | 77,660 |
| 3015040 | Creatine kinase.BB/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.944 | 8,830 |
| 3010084 | C peptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.944 | 510,920 |
| 3005785 | Creatine kinase.MB [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.942 | 8,158,990 |
| 42529232 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.934 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.934 | 1,614,860 |
| 3016070 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.934 | 42,220 |
| 3048248 | Gamma 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.933 | 0 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 3008558 | Creatine kinase.MM/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.933 | 5,890 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.933 | 0 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.933 | 0 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 3007220 | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.931 | 25,107,120 |
| 3007150 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.931 | 82,850 |
| 3032836 | C peptide [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | nmol/L | 0.931 | 0 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 1,509,540 |
| 3025909 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma by calculation | LOINC | TRUE | % | 0.929 | 2,001,260 |
| 3011325 | HIV 1+2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.928 | 6,461,530 |
| 3048252 | Creatine kinase.MiMi/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.926 | 0 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.925 | 0 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.925 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.922 | 0 |
| 1091762 | Alpha 1 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.922 | 0 |
| 42529228 | Prolactin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*-3.[iU]/L | 0.922 | 0 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.921 | 1,936,440 |
| 3048863 | Creatine kinase.MB/Creatine kinase.total [Ratio] in Serum or Plasma | LOINC | TRUE | % | 0.921 | 91,670 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 1092292 | Alpha 2 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.919 | 0 |
| 3035962 | HIV 1+2 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.918 | 1,444,800 |
| 3017925 | Prealbumin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.918 | 57,440 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.918 | 562,590 |
| 3033106 | HIV 1 p24 Ab [Presence] in Serum | LOINC | TRUE |  | 0.917 | 0 |
| 3027114 | Cholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 125,403,880 |
| 3030664 | Beta 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 12,710 |
| 3044974 | Prealbumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | mg/L | 0.916 | 6,780 |
| 3044821 | Beta 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 146,840 |
| 3020192 | Gamma globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.914 | 163,820 |
| 3040757 | Calcium [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3006044 | Creatine kinase.total/Creatine kinase.MB [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.912 | 268,020 |
| 1988791 | Gamma globulin [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.912 | 0 |
| 648393 | HIV 1+2 Ab+HIV1 p24 Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.912 | 0 |
| 46237024 | Prealbumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3030947 | Beta 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.910 | 99,000 |
| 3028602 | Gamma globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.910 | 53,670 |
| 3040890 | HIV 1 p24 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.909 | 1,020 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.908 | 3,110,520 |
| 40757485 | Beta 2 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.908 | 6,790 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.908 | 6,710 |
| 40757484 | Beta 1 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.907 | 1,400 |
| 3030808 | C peptide [Moles/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | nmol/L | 0.907 | 0 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.907 | 192,550 |
| 3008512 | Albumin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.907 | 111,620 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.906 | 0 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 649335 | Creatine kinase.MB [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.905 | 0 |
| 3015531 | Creatine kinase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.905 | 0 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.905 | 3,073,020 |
| 42529209 | Creatine kinase.MB [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.905 | 957,450 |
| 3053246 | HIV 1+O+2 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.905 | 1,447,250 |
| 3030298 | C peptide [Moles/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3006906 | Calcium [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.904 | 385,861,400 |
| 3029605 | C peptide [Moles/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 3000516 | Gamma globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.904 | 0 |
| 3050769 | C peptide [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 1,440,160 |
| 3012633 | Alpha 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.903 | 270,020 |
| 3022361 | Alpha 1 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.903 | 21,130 |
| 3045286 | Beta globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.902 | 0 |
| 44787075 | Cholestanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.902 | 0 |
| 3030208 | C peptide [Moles/volume] in Serum or Plasma --7th specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 3034979 | HIV 1+2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.902 | 0 |
| 3029593 | C peptide [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 3029713 | Protein.monoclonal band 1 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.901 | 180,750 |
| 40759040 | C peptide [Moles/volume] in Serum or Plasma --post meal | LOINC | TRUE | nmol/L | 0.901 | 0 |
| 3020647 | HIV 1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.901 | 110,020 |
| 3026989 | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.900 | 153,240 |
| 44816844 | Macroprolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.899 | 0 |
| 3045561 | Albumin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.899 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 40757504 | Cholesterol.non-esterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 0 |
| 647466 | Prealbumin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.896 | 0 |
| 646156 | Thyroxine (T4) free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.895 | 0 |
| 3026591 | Protein S Free Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.895 | 10,000 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3037039 | Alpha 2 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.895 | 15,160 |
| 3030972 | Beta 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.895 | 99,000 |
| 3031190 | Immunoelectrophoresis panel - 24 hour Urine | LOINC | TRUE |  | 0.894 | 2,000 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 43055428 | Alpha 1 globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.894 | 49,490 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.894 | 28,650 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.893 | 17,660 |
| 3010043 | Alpha 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.893 | 146,640 |
| 44817191 | Cholesterol sulfate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.893 | 0 |
| 3027227 | Creatine kinase.BB/Creatine kinase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.892 | 81,190 |
| 40758424 | Protein electrophoresis and Immunoglobulins panel - Serum | LOINC | TRUE |  | 0.890 | 0 |
| 1988608 | Beta 2 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.890 | 0 |
| 1988171 | Alpha 1 antitrypsin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.889 | 0 |
| 1989002 | Beta 1 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.888 | 0 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.888 | 58,160 |
| 40759043 | IgG [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3015548 | Cholesterol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.888 | 17,040 |
| 3002590 | Prealbumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.888 | 8,740 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.888 | 6,720,790 |
| 43055424 | Alpha 2 globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.886 | 49,490 |
| 43055432 | Albumin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.886 | 49,490 |
| 3018997 | Alpha 1 globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.886 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3024800 | Alpha 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.885 | 455,340 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 3005162 | Calcium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 5,232,020 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.885 | 1,900 |
| 3017250 | Creatinine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.884 | 35,760,710 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3048150 | Creatine kinase.MB [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 2,250 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 40761932 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.882 | 0 |
| 3965683 | Creatine kinase.MB [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mmol/L | 0.882 | 0 |
| 3022976 | Prolactin [Units/volume] in Serum or Plasma by 3rd IS | LOINC | TRUE |  | 0.882 | 0 |
| 3006330 | Alpha 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.881 | 433,330 |
| 42529233 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.881 | 502,830 |
| 42529231 | Thyroxine (T4) [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.880 | 0 |
| 646651 | Prolactin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 3040510 | Creatinine [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.879 | 0 |
| 3038830 | Creatinine [Moles/volume] in Urine --baseline | LOINC | TRUE | mmol/L | 0.878 | 0 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.878 | 76,920 |
| 3046948 | Albumin/Globulin [Mass Ratio] in Serum or Plasma by Electrophoresis | LOINC | TRUE | 1 | 0.878 | 99,050 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.878 | 15,852,820 |
| 3016782 | Immunoelectrophoresis panel - Serum | LOINC | TRUE |  | 0.877 | 76,720 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3008366 | Immunoelectrophoresis panel - Urine | LOINC | TRUE |  | 0.876 | 14,550 |
| 42529255 | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.876 | 0 |
| 3000939 | Alpha 2 globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.876 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.875 | 9,380 |
| 3030511 | Albumin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.874 | 0 |
| 3015481 | Prolactin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.874 | 97,750 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.873 | 34,820 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 3020665 | Protein C [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[iU]/L | 0.872 | 28,310 |
| 46235791 | Protein electrophoresis panel in Urine collected for unspecified duration | LOINC | TRUE |  | 0.871 | 0 |
| 3013806 | Calcium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.870 | 30,270 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.870 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.869 | 246,772,240 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 3009581 | Albumin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.868 | 0 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3043948 | Calcium [Moles/volume] in Serum or Plasma --pre XXX challenge | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 37173256 | Pregnancy associated plasma protein A mass concentration in plasma | SNOMED | TRUE |  | 0.863 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 37173297 | Pregnancy associated plasma protein A molar concentration in serum | SNOMED | TRUE |  | 0.862 | 0 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3039522 | Prealbumin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.860 | 0 |
| 3005770 | Creatinine renal clearance in 24 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.860 | 6,709,600 |
| 3001149 | Protein C [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[iU]/L | 0.859 | 8,120 |
| 36305551 | Protein electrophoresis panel - Body fluid | LOINC | TRUE |  | 0.858 | 0 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.858 | 118,510 |
| 37169939 | Calprotectin mass content in faeces | SNOMED | TRUE |  | 0.858 | 0 |
| 3032543 | Calcium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.857 | 0 |
| 3004064 | Calcium [Moles/volume] corrected for total protein in Serum or Plasma | LOINC | TRUE | mmol/L | 0.857 | 439,500 |
| 3020059 | Calcium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.855 | 2,606,180 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3026925 | Triiodothyronine (T3) Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.849 | 4,863,590 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.849 | 4,788,950 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 1616489 | Protein.monoclonal band 1 [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.848 | 0 |
| 1988129 | Protein.monoclonal band 1 [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.848 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.847 | 544,340 |
| 40759885 | Protein.monoclonal band 1/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.846 | 7,800 |
| 3035797 | Protein.monoclonal band 2 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.845 | 98,300 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.845 | 78,560 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.844 | 2,453,870 |
| 3014064 | Pregnancy associated plasma protein A [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.844 | 77,850 |
| 3029379 | Protein.monoclonal band 4 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.844 | 0 |
| 3022988 | Creatinine renal clearance in 2 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.842 | 9,650 |
| 3027108 | Creatinine renal clearance/1.73 sq M in 24 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.841 | 114,030 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.841 | 534,400 |
| 1092155 | Tau protein.phosphorylated 217 [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.839 | 0 |
| 3029338 | Protein.monoclonal band 3 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.839 | 59,730 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.838 | 350,670 |
| 3029791 | Prealbumin [Mass/volume] in Cord blood | LOINC | TRUE | mg/L | 0.838 | 0 |
| 3966294 | Protein electrophoresis and M protein isotype panel - 24 hour Urine | LOINC | TRUE |  | 0.837 | 0 |
| 3008304 | Triiodothyronine (T3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.834 | 8,360 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.834 | 1,267,800 |
| 42529256 | Triiodothyronine (T3) Free [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.833 | 62,250 |
| 42529254 | Triiodothyronine (T3) [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.833 | 0 |
| 1761618 | Protein.abnormal band [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.832 | 0 |
| 3000804 | Protein S+Acarboxy Free Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.832 | 0 |
| 3034605 | Creatinine renal clearance/1.73 sq M in 2 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.832 | 0 |
| 3018252 | Creatinine renal clearance in 4 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.831 | 0 |
| 46235831 | Pregnancy associated plasma protein A [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.830 | 35,050 |
| 4274809 | Protein S, free assay | SNOMED | TRUE |  | 0.830 | 999,150 |
| 43054971 | Protein S Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.829 | 1,990 |
| 3018775 | Creatinine renal clearance in 6 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.828 | 0 |
| 3036874 | Protein C Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.828 | 70,210 |
| 3006873 | Creatinine renal clearance in 12 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.825 | 0 |
| 3004268 | Protein electrophoresis panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.825 | 1,280 |
| 3040680 | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma --pre dose triple bolus | LOINC | TRUE | pmol/L | 0.825 | 0 |
| 3966433 | Protein monoclonal panel 24Hr Urine | LOINC | TRUE |  | 0.824 | 0 |
| 3002346 | Protein S [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[iU]/L | 0.824 | 52,420 |
| 40760569 | Immunoelectrophoresis for 24 hour Urine | LOINC | TRUE |  | 0.822 | 0 |
| 3007659 | Creatinine renal clearance/1.73 sq M in 12 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.822 | 0 |
| 40757500 | Chloride [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.821 | 6,590 |
| 3965143 | Calprotectin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.819 | 0 |
| 3022053 | Creatinine renal clearance/1.73 sq M in 4 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.819 | 0 |
| 3003296 | Protein C cofactor [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.819 | 0 |
| 1617354 | Protein.monoclonal band 1 [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.818 | 0 |
| 3965721 | Protein electrophoresis and M protein isotype panel - Urine | LOINC | TRUE |  | 0.817 | 0 |
| 3007399 | Protein C Ag [Mass/volume] in Platelet poor plasma | LOINC | TRUE |  | 0.816 | 1,930 |
| 4251338 | Urine protein electrophoresis | SNOMED | TRUE |  | 0.816 | 46,330 |
| 3004917 | Creatinine renal clearance in 8 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.815 | 0 |
| 46284961 | Serum pregnancy associated plasma protein A concentration measurement | SNOMED | TRUE |  | 0.812 | 0 |
| 37170413 | Prealbumin molar concentration in serum | SNOMED | TRUE |  | 0.810 | 0 |
| 3031114 | Protein.monoclonal/Protein.total in 24 hour Urine by Electrophoresis | LOINC | TRUE | % | 0.803 | 282,640 |
| 3014714 | Pregnancy specific protein 1 [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.801 | 0 |
| 4232703 | Measurement of pregnancy associated plasma protein A concentration | SNOMED | TRUE |  | 0.801 | 0 |
| 37173307 | Protein S, free arbitrary concentration in plasma | SNOMED | TRUE |  | 0.800 | 0 |
| 3001182 | Protein S [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.799 | 6,750 |
| 3020629 | Protein S Free Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.798 | 41,160 |
| 4168929 | Protein C, assay | SNOMED | TRUE |  | 0.797 | 1,440 |
| 3002906 | Protein S+Acarboxy Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.789 | 0 |
| 3036641 | Protein C+Acarboxy Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.786 | 0 |
| 3040469 | Prothrombin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.780 | 0 |
| 3034356 | Lactoferrin [Mass/volume] in Stool | LOINC | TRUE | kg/L | 0.780 | 29,140 |
| 4136596 | Serum protein profile | SNOMED | TRUE |  | 0.778 | 0 |
| 4306271 | Plasma free protein S measurement | SNOMED | TRUE |  | 0.777 | 0 |
| 1470010 | Tau protein.phosphorylated 217/Tau protein.unphosphorylated 217 [Mass Ratio] in Plasma by LC/MS/MS | LOINC | TRUE | % | 0.763 | 0 |
| 1001530 | Calprotectin [Mass/volume] in Synovial fluid | LOINC | TRUE | mg/L | 0.759 | 0 |
| 44807245 | Pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.756 | 0 |
| 3042044 | Coproporphyrin [Mass/mass] in Stool | LOINC | TRUE |  | 0.751 | 0 |
| 40759632 | Porphyrins [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 0.750 | 0 |
| 40484574 | Quantitative measurement of calprotectin in stool specimen | SNOMED | TRUE |  | 0.749 | 15,820 |
| 3051707 | Protein [Mass/volume] in Stool | LOINC | TRUE | g/L | 0.747 | 0 |
| 1259491 | Phosphorylated tau 181 [Mass/volume] in Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.737 | 0 |
| 648199 | Tau protein.phosphorylated 217/Amyloid beta 42 peptide [Ratio] in Serum or Plasma | LOINC | FALSE |  | 0.727 | 0 |
| 3019632 | Phosphoserine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.704 | 1,240 |
| 3011901 | Tau protein [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.691 | 0 |
| 43055225 | Phosphorylated tau 181 [Mass/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | ng/L | 0.688 | 0 |
| 745511 | Tau, phosphorylated, pTau217 | CPT4 | TRUE |  | 0.678 | 0 |
| 3021077 | Phosphoethanolamine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.674 | 1,540 |
| 3001693 | Parathyrin.N-terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.671 | 5,420 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6196 | c-peptidi,plasmasta | nmol/l | nmol/l | 342 | 222 | 98% | name+unit+values | 0 | [0.48, 0.61, 0.75, 0.95, 1.26, 1.59, 1.79, 2.2, 2.87] |  |  |  |  |  |  |  | C peptide [Moles/volume] in Serum or Plasma |
| 6197 | du-proteiini,fraktiot |  |  | 253 | 189 | 100% | name | 100 |  |  |  |  |  |  | 24-hour urine |  | Protein electrophoresis panel - 24 hour Urine |
| 6198 | f-kalprotektiini,ulosteesta | ug/g | ug/g | 1098 | 713 | 87% | name+unit+values | 0 | [38, 73, 120, 183, 270, 380, 517, 725, 1188] | AF[0,100] AM[0,100] | N[65];A[817] |  |  |  | Feces |  | Calprotectin [Mass/mass] in Stool |
| 6199 | f-kalprotektiini,ulosteesta |  |  | 171 | 143 | 13% | name | 100 |  | AF[0,100] AM[0,100] | N[19];A[52] | ABOVE 30%, BELOW 51% |  |  | Feces |  | Calprotectin [Mass/mass] in Stool |
| 6200 | humanimmunodeficiencyvirus,antigeenijavasta- |  |  | 193 | 135 | 100% | name | 100 |  |  | N[29] | NEG 76% |  |  |  |  | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma |
| 6201 | humanimmunodeficiencyvirus,antigeenijavasta-aineet,yhd |  |  | 263 | 228 | 100% | name | 100 |  |  | N[61] | NEG 100% |  |  |  |  | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma |
| 6202 | kalium,plasma |  |  | 203 | 178 | 100% | name | 100 |  |  |  |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 6203 | kalprotektiini,uloste |  |  | 142 | 41 | 91% | name | 100 |  |  | N[37] | BELOW 6% |  |  |  |  | Calprotectin [Mass/mass] in Stool |
| 6204 | kalsium,plasma |  |  | 267 | 63 | 100% | name | 100 |  |  |  |  |  |  |  |  | Calcium [Moles/volume] in Serum or Plasma |
| 6205 | kloridi,plasma | mmol/l | mmol/l | 8344 | 4131 | 95% | name+unit+values | 0 | [95, 99, 101, 103, 104, 106, 107, 108, 110] | AF[96,111] AM[96,111] MF[96,111] MM[96,111] | N[544];A[1297];L[31];H[47] |  |  |  |  |  | Chloride [Moles/volume] in Serum or Plasma |
| 6206 | kloridi,plasma |  |  | 407 | 342 | 5% | name | 100 |  | AF[96,111] AM[96,111] |  |  |  |  |  |  | Chloride [Moles/volume] in Serum or Plasma |
| 6207 | kolesteroli,plasmasta | mmol/l | mmol/l | 431 | 418 | 96% | name+unit+values | 0 | [3.3, 3.7, 4, 4.2, 4.5, 4.8, 5.1, 5.5, 6] | AF[,5] AM[,5] | N[276];A[13];H[130] |  |  |  |  |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 6208 | kreatiniini(u-maniposat.) | mmol/l | mmol/l | 394 | 150 | 97% | name+unit+values | 0 | [1.6, 2.7, 3.9, 5.5, 7.3, 9.7, 11.7, 14.3, 17.1] |  |  |  |  |  |  |  | Creatinine [Moles/volume] in Urine |
| 6209 | kreatiniini,pika | umol/l | umol/l | 140 | 101 | 100% | name+unit+values | 0 | [35, 47, 53, 60, 65, 69, 77, 89, 110] | AF[50,90] AM[60,100] | N[77];L[41];H[22] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 6210 | kreatiniini,plasmasta | umol/l | umol/l | 108 | 105 | 40% | name+unit+values | 0 | [54, 59, 64, 68, 71, 77, 83, 102, 231] | AF[50,90] AM[60,100] | N[80] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 6211 | kreatiniini,virtsasta | mmol/l | mmol/l | 114 | 82 | 86% | name+unit+values | 0 | [3.8, 4.3, 5, 5.5, 6.2, 7.1, 8.1, 10.7, 13.6] |  | N[40] |  |  |  |  |  | Creatinine [Moles/volume] in Urine |
| 6212 | kroonineninfektio/y |  |  | 146 | 134 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6213 | natrium,plasma |  |  | 199 | 174 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 6214 | natrium,plasmasta | mmol/l | mmol/l | 166 | 78 | 83% | name+unit+values | 0 | [135, 137, 138, 139, 140, 141, 141, 142, 143] | AF[137,144] AM[137,144] | N[133];A[33] |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 6215 | p-ck-mb | u/l | u/l | 109 | 100 | 41% | name+unit+values | 0 | [8, 10, 11, 12, 13, 14, 16, 18, 28] | AF[0,25] AM[0,15] | N[38];A[11] |  | P -Kreatiinikinaasi, MB-alayksikkö |  | Plasma |  | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma |
| 6216 | p-ck-mb |  |  | 128 | 113 | 48% | name+values | 7.03 | [10, 11, 11, 12, 13, 15, 16, 18, 20] | AF[0,25] AM[0,25] | A[6] |  | P -Kreatiinikinaasi, MB-alayksikkö |  | Plasma |  | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma |
| 6217 | p-kreatiniinitykslab(osat.) | umol/l | umol/l | 112 | 111 | 100% | name+unit+values | 0 | [55, 59, 62, 65, 68, 71, 74, 79, 83] |  | N[104];A[8] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 6218 | p-proteiinis,antigeeni,vapaa | % | % | 167 | 158 | 100% | name+unit+values | 0 | [82, 87, 95, 102, 107, 112, 118, 126, 136] | AF[56,130] | N[14];A[20] |  |  |  | Plasma |  | Protein S Free Ag [Units/volume] in Serum or Plasma |
| 6219 | p-ps-agv | % | % | 6028 | 5354 | 93% | name+unit+values | 0 | [65, 77, 84, 90, 96, 102, 109, 118, 131] | AF[56,130] AM[66,150] MF[50,137] MM[66,150] | N[2265];A[374];L[161];H[176] |  | P -Proteiini S, antigeeni, vapaa |  | Plasma |  | Protein S Free Ag [Units/volume] in Serum or Plasma |
| 6220 | p-ps-agv |  |  | 478 | 449 | 7% | name+values | 22.59 | [56, 72, 79, 85, 90, 98, 105, 114, 125] | AF[56,130] AM[70,145] | N[51];A[43];L[22] | ABOVE 3% | P -Proteiini S, antigeeni, vapaa |  | Plasma |  | Protein S Free Ag [Units/volume] in Serum or Plasma |
| 6221 | p-tau-proteiini,217-fosforyloitu | ng/l | ng/l | 427 | 420 | 78% | name+unit+values | 0 | [0.094, 0.129, 0.172, 0.226, 0.271, 0.359, 0.439, 0.582, 0.821] |  | N[24];A[120];H[10] |  |  |  | Plasma |  | Tau.phosphorylated 217 [Mass/volume] in Serum or Plasma |
| 6222 | p-tau-proteiini,217-fosforyloitu |  |  | 121 | 116 | 22% | name | 100 |  |  |  |  |  |  | Plasma |  | Tau.phosphorylated 217 [Mass/volume] in Serum or Plasma |
| 6223 | p-tyroksiini,vapaa | pmol/l | pmol/l | 43759 | 25054 | 100% | name+unit+values | 0 | [12.8, 14, 14.6, 15.1, 16, 16.7, 17.4, 18.3, 20] | AF[11,22] AM[11,22] MF[11,23] | N[20876];A[1664];L[230];H[393] |  |  |  | Plasma |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 6224 | p-tyroksiini,vapaa |  |  | 120 | 98 | 0% | name | 100 |  | AF[11,23] AM[11,23] | A[20] | BELOW 16% |  |  | Plasma |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 6225 | p-tyroksiini,vapaa(ko) | pmol/l | pmol/l | 214 | 153 | 100% | name+unit+values | 0 | [13, 13, 14, 14, 15, 16, 16, 17, 18] | AF[10.2,21] AM[10.2,21] |  |  |  |  | Plasma |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 6226 | p-tyroksiini,vapaa(pi) | pmol/l | pmol/l | 114 | 88 | 100% | name+unit+values | 0 | [8.9, 9.2, 9.8, 10.2, 10.6, 11.1, 11.5, 12.1, 13.3] | AF[7,16] AM[7,16] |  |  |  |  | Plasma |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 6227 | plasmaproteiinia,raskauteenliittyvä | mu/l | mu/l | 352 | 316 | 100% | name+unit+values | 0 | [224, 344.8, 460, 605.9, 722, 893, 1113, 1465, 1931] |  | N[61] |  |  |  |  |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 6228 | prealbumiini,plasma | g/l | g/l | 134 | 88 | 100% | name+unit+values | 0 | [0.08, 0.12, 0.15, 0.17, 0.19, 0.21, 0.23, 0.25, 0.27] |  | A[68];L[22] |  |  |  |  |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 6229 | prolaktiini,plasmasta | mu/l | mu/l | 263 | 209 | 100% | name+unit+values | 0 | [117, 150, 199, 238, 285, 338, 400, 517, 910] |  | A[37] |  |  |  |  |  | Prolactin [Units/volume] in Serum or Plasma |
| 6230 | proteiini,fraktiot,seerumi |  |  | 448 | 209 | 100% | name | 100 |  |  |  |  |  |  |  |  | Protein electrophoresis panel - Serum |
| 6231 | proteiinic,plasma | % | % | 127 | 123 | 100% | name+unit+values | 0 | [80, 91, 100, 106, 115, 121, 125, 134, 146] |  | A[32] |  |  |  |  |  | Protein C [Units/volume] in Serum or Plasma |
| 6232 | pt-krea-cl | ml/s/173 | ml/s/173 | 185 | 142 | 25% | name+unit+values | 0 | [0.27, 0.4, 0.6, 0.7, 0.9, 1.03, 1.4, 1.68, 1.9] |  | A[126] |  | Pt-Kreatiniinin poistuma |  | Patient | Clearance | Creatinine renal clearance [Volume Rate/Area] in Urine and Serum or Plasma |
| 6233 | pt-krea-cl | ml/s/173m2 | ml/s/173m2 | 288 | 229 | 38% | name+unit+values | 0 | [0.13, 0.19, 0.3, 0.45, 0.92, 1.27, 1.58, 1.89, 2.42] |  | N[7];A[184] |  | Pt-Kreatiniinin poistuma |  | Patient | Clearance | Creatinine renal clearance [Volume Rate/Area] in Urine and Serum or Plasma |
| 6234 | pt-krea-cl |  |  | 191 | 140 | 25% | name | 71.2 |  | AF[1.2,2.1] | N[13];A[19];L[16] |  | Pt-Kreatiniinin poistuma |  | Patient | Clearance | Creatinine renal clearance [Volume Rate/Area] in Urine and Serum or Plasma |
| 6235 | s-ck-mb | % | % | 101 | 93 | 25% | name+unit+values | 0 | [1, 1, 1, 2, 2, 2, 3, 4, 6] |  | N[31] |  | S -Kreatiinikinaasi, MB-alayksikkö |  | Serum |  | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma |
| 6236 | s-ck-mb | u/l | u/l | 232 | 218 | 58% | name+unit+values | 0 | [0, 0, 2, 3, 4, 5, 6, 8, 12] | AF[,13] | N[47] |  | S -Kreatiinikinaasi, MB-alayksikkö |  | Serum |  | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma |
| 6237 | s-pappa | form | form | 136 | 95 | 0% | name+unit+values | 0 | [311, 447, 563, 657, 728, 893, 1239, 1650, 2116] |  | N[136] |  | S -Plasmaproteiini A, raskauteen liittyvä |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 6238 | s-pappa | mu/l | mu/l | 42828 | 27473 | 99% | name+unit+values | 0 | [269.5, 420, 555.7, 698.4, 853, 1035, 1270, 1608, 2215] |  | N[4984] |  | S -Plasmaproteiini A, raskauteen liittyvä |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 6239 | s-pappa |  |  | 367 | 353 | 1% | name | 100 |  |  | N[26] | BELOW 20% | S -Plasmaproteiini A, raskauteen liittyvä |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 6240 | s-plasmaproteiinia,raskauteenliittyvä(sikiöseula) | mu/l | mu/l | 269 | 236 | 100% | name+unit+values | 0 | [316, 409, 501, 649, 775, 976, 1262, 1595, 2193] |  |  |  |  |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 6241 | s-proteiini,fraktiot,seerumi |  |  | 395 | 82 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Protein electrophoresis panel - Serum |
| 6242 | s-proteiinifraktioidenalbumiinifraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [31.5, 34.1, 35.8, 37.3, 38.7, 39.8, 40.9, 42.6, 44] |  | A[218] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6243 | s-proteiinifraktioidenalfa-1-fraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [1.6, 2.1, 2.3, 2.4, 2.6, 2.8, 3, 3.2, 3.5] |  | A[57] |  |  |  | Serum |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6244 | s-proteiinifraktioidenalfa-2-fraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [4.8, 5.4, 5.9, 6.2, 6.5, 6.8, 7, 7.4, 8.1] |  | A[82] |  |  |  | Serum |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6245 | s-proteiinifraktioidenbeeta-1-fraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [3.2, 3.4, 3.6, 3.8, 4, 4.1, 4.3, 4.5, 4.9] |  | A[78] |  |  |  | Serum |  | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6246 | s-proteiinifraktioidenbeeta-2-fraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [1.8, 2.1, 2.3, 2.6, 2.9, 3.1, 3.4, 3.7, 4.2] |  | A[77] |  |  |  | Serum |  | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6247 | s-proteiinifraktioidengammafraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [5.9, 7, 8, 9.1, 10.3, 11.5, 13.4, 17.6, 25] |  | A[195] |  |  |  | Serum |  | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6248 | s-proteiinifraktioidenm-komponentti1 | g/l | g/l | 150 | 9 | 100% | name+unit | 0 |  |  | A[150] |  |  |  | Serum |  | Paraprotein band 1 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 6249 | s-t3-vdi | pmol/l | pmol/l | 576 | 492 | 80% | name+unit+values | 0 | [4.1, 4.5, 4.8, 5, 5.3, 5.5, 5.8, 6.2, 6.9] | AF[3.5,7.5] AM[3.5,7.5] | N[162];A[37];L[7];H[19] |  | S -Trijodityroniini, vapaa, dialyysimenetelmä |  | Serum |  | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma by Dialysis |
| 6250 | s-t3-vdi |  |  | 143 | 109 | 20% | name+values | 15.38 | [4, 4.5, 4.8, 5, 5.2, 5.3, 5.6, 6, 6.4] | AF[3.5,7.5] AM[3.5,7.5] | N[11];A[12] | BELOW 4% | S -Trijodityroniini, vapaa, dialyysimenetelmä |  | Serum |  | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma by Dialysis |
| 6251 | s-t4-vdi | pmol/l | pmol/l | 1969 | 1406 | 82% | name+unit+values | 0.2 | [9.7, 11, 12, 14, 15, 16, 17, 18, 21] | AF[8,21] AM[8,21] | N[231];A[134];L[8];H[38] |  | S -Tyroksiini, vapaa, dialyysimenetelmä |  | Serum |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma by Dialysis |
| 6252 | s-t4-vdi |  |  | 421 | 316 | 18% | name+values | 19.71 | [9.5, 11, 12, 14, 15, 16, 17, 18, 21] | AF[8,21] AM[8,21] | N[10];A[56] | BELOW 7% | S -Tyroksiini, vapaa, dialyysimenetelmä |  | Serum |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma by Dialysis |
| 6253 | tau-proteiini,217-fosforyloitu | ng/l | ng/l | 263 | 259 | 69% | name+unit+values | 0 | [0.106, 0.148, 0.207, 0.258, 0.316, 0.369, 0.478, 0.624, 0.752] | AF[,0.19] AM[,0.19] | N[16];A[137];H[53] |  |  |  |  |  | Tau.phosphorylated 217 [Mass/volume] in Serum or Plasma |
| 6254 | tau-proteiini,217-fosforyloitu |  |  | 118 | 115 | 31% | name | 100 |  |  |  |  |  |  |  |  | Tau.phosphorylated 217 [Mass/volume] in Serum or Plasma |
| 6255 | tau-proteiini,217-fosforyloitu,plasmasta | ng/l | ng/l | 127 | 124 | 66% | name+unit+values | 0 | [0.108, 0.147, 0.168, 0.208, 0.258, 0.317, 0.385, 0.493, 0.735] |  | H[9] |  |  |  |  |  | Tau.phosphorylated 217 [Mass/volume] in Serum or Plasma |
| 6256 | troponiinii,plasmasta | ng/l | ng/l | 1051 | 593 | 79% | name+unit+values | 0 | [3, 4, 6, 8, 11, 16, 25, 57, 201] |  | A[219] |  |  |  |  |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 6257 | troponiinii,plasmasta |  |  | 284 | 207 | 21% | name | 100 |  |  | N[6] | BELOW 92% |  |  |  |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 6258 | troponiinit,plasmasta | ng/l | ng/l | 1601 | 748 | 85% | name+unit+values | 0 | [5, 6, 8, 10, 13, 17, 23, 33, 58] | AF[,15] AM[,15] | N[16];A[27];H[681] |  |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 6259 | troponiinit,plasmasta |  |  | 274 | 182 | 15% | name | 100 |  | AF[,15] AM[,15] | N[14] | BELOW 97% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 6260 | tyreotropiini,plasmasta,erimenetelmällä | mu/l | mu/l | 120 | 88 | 70% | name+unit+values | 0 | [1.1, 1.7, 2.5, 3, 3.9, 5.4, 6.7, 8.5, 11.1] |  | A[56] |  |  |  |  |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 6261 | tyroksiini,vapaa,plasmasta | pmol/l | pmol/l | 180 | 107 | 100% | name+unit+values | 0 | [12.5, 13.6, 14, 14.6, 15.3, 15.9, 16.8, 17.8, 19] | AF[11.5,22.7] AM[11.5,22.7] | N[169] |  |  |  |  |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 6262 | tyroksiini,vapaaseerumista | pmol/l | pmol/l | 136 | 87 | 100% | name+unit+values | 0 | [12.8, 14.6, 15.1, 15.8, 16.3, 16.9, 17.8, 18.6, 20.1] | AF[11.5,22.7] AM[11.5,22.7] | N[125];A[11] |  |  |  |  |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 6263 | u-kreatiini,virtsasta(u-intp) | mmol/l | mmol/l | 117 | 52 | 100% | name+unit | 0 |  |  | L[38] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 6264 | u-kreatiniini,virtsasta |  |  | 500 | 476 | 100% | name+values | 9.2 | [3.2, 3.9, 5, 5.8, 7, 8.4, 10.1, 11.9, 15] | AF[1.7,19.4] AM[2.3,23.5] | N[438];L[9];H[7] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 6265 | u-kreatiniini,virtsasta(huumeseulonnanyhteydessä) | mmol/l | mmol/l | 399 | 355 | 100% | name+unit+values | 0 | [2.1, 2.8, 3.7, 4.7, 6, 7.6, 9.6, 12.6, 16.6] | AF[2.1,99999] | N[365];A[34] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 6266 | u-proteiini,fraktiot |  |  | 116 | 98 | 100% | name | 100 |  |  | N[13] |  |  |  | Urine |  | Protein electrophoresis panel - Urine |

