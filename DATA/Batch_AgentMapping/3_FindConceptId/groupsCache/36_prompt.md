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
Here is group 36.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3025577 | Chromium [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 8,720 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 1.000 | 362,010,460 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 2,559,630 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 33,315,770 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 1.000 | 10,082,680 |
| 3029187 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 2,860,760 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 67,064,170 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3011587 | Promyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 888,630 |
| 3020876 | Protein [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 1.000 | 1,339,360 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 1.000 | 38,093,470 |
| 3026250 | Tacrolimus [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 1,049,950 |
| 44786754 | Tacrolimus [Mass/volume] in Blood by LC/MS/MS | LOINC | TRUE | ug/L | 0.971 | 328,140 |
| 3040897 | Promyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.966 | 62,580 |
| 3029435 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.961 | 1,930 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.960 | 0 |
| 3017840 | Spermatozoa Motile/Spermatozoa in Semen | LOINC | TRUE | % | 0.958 | 34,470 |
| 648637 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.957 | 0 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.956 | 0 |
| 42529224 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.955 | 5,650 |
| 3023581 | Promyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.951 | 11,410 |
| 46236053 | Tacrolimus [Mass/volume] in Blood --trough | LOINC | TRUE | ug/L | 0.947 | 210,520 |
| 42870364 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ng/L | 0.944 | 4,964,660 |
| 3023316 | Promyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 7,400 |
| 1469712 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ng/L | 0.941 | 0 |
| 3011705 | Protein [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.941 | 1,065,270 |
| 3033812 | Protein [Mass/time] in 12 hour Urine | LOINC | TRUE | g/(24.h) | 0.937 | 0 |
| 649308 | Natriuretic peptide.B prohormone N-Terminal [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.935 | 0 |
| 42529225 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.932 | 0 |
| 40762085 | Protein [Mass/time] in 18 hour Urine | LOINC | TRUE | g/(24.h) | 0.931 | 0 |
| 44786753 | Tacrolimus [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ug/L | 0.930 | 130,800 |
| 3046310 | Tacrolimus [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.929 | 245,740 |
| 3040816 | Protein [Mass/time] in 1 hour Urine | LOINC | TRUE | g/(24.h) | 0.929 | 0 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.925 | 55,200 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.923 | 12,080 |
| 46236054 | Everolimus [Mass/volume] in Blood by LC/MS/MS --trough | LOINC | TRUE | ug/L | 0.922 | 1,750 |
| 3030703 | Everolimus [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.920 | 30,850 |
| 3021374 | Sirolimus [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.919 | 80,270 |
| 1616424 | Nucleated erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.918 | 0 |
| 37020504 | Tacrolimus [Mass/volume] in Blood --2 hours post dose | LOINC | TRUE | ug/L | 0.917 | 0 |
| 37020499 | Tacrolimus [Mass/volume] in Blood --1 hour post dose | LOINC | TRUE | ug/L | 0.917 | 0 |
| 3028250 | Protein [Mass/time] in 6 hour Urine | LOINC | TRUE | g/(24.h) | 0.916 | 151,250 |
| 1469767 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Body fluid by Immunoassay | LOINC | TRUE | ng/L | 0.916 | 0 |
| 37020008 | Tacrolimus [Mass/volume] in Blood --4 hours post dose | LOINC | TRUE | ug/L | 0.915 | 0 |
| 3005962 | Chromium [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.914 | 0 |
| 3007238 | Nucleated erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.913 | 20,005,040 |
| 3010910 | Erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.910 | 11,519,080 |
| 3006135 | Nucleated erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.908 | 9,040,580 |
| 3018229 | Myelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.904 | 1,870,090 |
| 3000666 | Metamyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.902 | 2,192,280 |
| 3034708 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood | LOINC | TRUE | % | 0.902 | 9,465,980 |
| 3002864 | Erythrocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.900 | 4,886,040 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.898 | 221,540 |
| 3031042 | Nucleated cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.893 | 43,730 |
| 3008269 | Chromium [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.893 | 13,290 |
| 3013267 | Promyelocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.892 | 0 |
| 3033517 | Chromium [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.892 | 3,715,640 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.890 | 827,210 |
| 3046878 | Tacrolimus [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.890 | 293,630 |
| 3027225 | Protein nitrogen [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.889 | 0 |
| 3039271 | Protein [Mass/time] in 12 hour Urine --resting | LOINC | TRUE | g/(24.h) | 0.889 | 0 |
| 3016834 | Myeloblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.888 | 64,240 |
| 3031569 | Natriuretic peptide B [Mass/volume] in Blood | LOINC | TRUE | ng/L | 0.887 | 11,995,540 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.886 | 220,887,590 |
| 3052191 | Erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*15/L | 0.886 | 0 |
| 3011960 | Natriuretic peptide B [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.885 | 6,007,880 |
| 3040443 | Protein [Mass/time] in 12 hour Urine --upright | LOINC | TRUE | g/(24.h) | 0.884 | 0 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.883 | 21,201,480 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.883 | 7,261,480 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.883 | 73,560,830 |
| 37171137 | Protein mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.883 | 0 |
| 37209008 | Tacrolimus mass concentration in whole blood | SNOMED | TRUE |  | 0.883 | 0 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.879 | 220,404,730 |
| 3016306 | Chromium [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.878 | 0 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.877 | 0 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.876 | 211,150 |
| 3027017 | Erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*12/L | 0.875 | 83,150 |
| 3010834 | Platelets [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.874 | 296,530 |
| 3007171 | Chromium [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.872 | 0 |
| 40765176 | Nucleated erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.872 | 0 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.869 | 8,706,620 |
| 3014695 | Myeloblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.867 | 0 |
| 3036234 | Promyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.866 | 0 |
| 40761514 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Automated count | LOINC | TRUE | % | 0.866 | 71,043,200 |
| 40765009 | Nucleated erythrocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*9/L | 0.865 | 0 |
| 36032083 | Sirolimus [Moles/volume] in Blood by Immunoassay | LOINC | TRUE | nmol/L | 0.864 | 0 |
| 3003311 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Manual count | LOINC | TRUE | % | 0.864 | 16,986,780 |
| 3006032 | Nucleated erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.864 | 49,780 |
| 3031586 | Platelets [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.863 | 9,187,420 |
| 3053291 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid | LOINC | TRUE | % | 0.862 | 2,380,050 |
| 645222 | Tacrolimus [Measurement] in Blood | LOINC | FALSE |  | 0.861 | 0 |
| 3019273 | Chromium [Mass/volume] in Specimen | LOINC | TRUE | mg/L | 0.858 | 0 |
| 1092445 | Erythrocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.857 | 0 |
| 3037781 | Chromium [Mass/volume] in Water | LOINC | TRUE | /10*6 | 0.856 | 0 |
| 40769422 | Nucleated erythrocytes/Leukocytes [Ratio] in Cord blood | LOINC | TRUE | % | 0.856 | 0 |
| 3030814 | Protein [Interpretation] in Urine | LOINC | TRUE |  | 0.856 | 7,230 |
| 43055505 | Everolimus [Mass/volume] in Plasma --trough | LOINC | TRUE | ug/L | 0.855 | 0 |
| 37208678 | Sirolimus mass concentration in whole blood | SNOMED | TRUE |  | 0.852 | 0 |
| 647761 | Protein [Measurement] in Urine | LOINC | FALSE |  | 0.851 | 0 |
| 37172731 | Everolimus mass concentration in whole blood | SNOMED | TRUE |  | 0.849 | 0 |
| 3014833 | Spermatozoa Motile/Spermatozoa in Semen --1 hour post ejaculation | LOINC | TRUE | % | 0.849 | 5,260 |
| 3037945 | Nucleated erythrocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.849 | 2,100 |
| 42868644 | Nucleated erythrocytes/cells in Pleural fluid | LOINC | TRUE | % | 0.848 | 0 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.847 | 3,715,660 |
| 3040005 | Erythroid cells [#/volume] in Blood or Marrow | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 3039094 | Chromium [Mass/volume] in Air | LOINC | TRUE | ng/L | 0.847 | 0 |
| 43055510 | Sirolimus [Mass/volume] in Plasma --trough | LOINC | TRUE | mg/L | 0.847 | 0 |
| 3044637 | Erythrocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.846 | 2,430 |
| 3053315 | Nucleated erythrocytes/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.846 | 0 |
| 3010739 | Spermatozoa Viable/Spermatozoa in Semen | LOINC | TRUE | % | 0.843 | 3,890 |
| 40771454 | Erythrocytes [#/volume] by Light microscopy in Urine sediment collected for unspecified duration | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 3028597 | Spermatozoa Immotile/Spermatozoa in Semen | LOINC | TRUE | % | 0.842 | 8,410 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.842 | 1,470 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.841 | 15,200 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.840 | 368,958,620 |
| 3027475 | Erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.840 | 91,870 |
| 1616298 | Platelets [#/volume] in Blood by Automated count.optical | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 40765177 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid by Automated count | LOINC | TRUE | % | 0.840 | 0 |
| 3006619 | Chromium [Mass/volume] in Saliva (oral fluid) | LOINC | TRUE | ug/L | 0.839 | 0 |
| 40771130 | Nucleated erythrocytes/Leukocytes [Ratio] in Synovial fluid | LOINC | TRUE | % | 0.836 | 0 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.833 | 1,410 |
| 21493246 | Sirolimus [Mass/volume] in DBS | LOINC | TRUE | ug/L | 0.833 | 0 |
| 3018977 | Spermatozoa Progressive/Spermatozoa in Semen | LOINC | TRUE | % | 0.833 | 8,430 |
| 3017756 | Protein [Units/volume] in Urine | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 999,130 |
| 646144 | Platelets [Measurement] in Blood | LOINC | FALSE |  | 0.826 | 0 |
| 3039827 | Platelets [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.826 | 11,552,610 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.826 | 18,259,490 |
| 3008826 | Spermatozoa Motile/Spermatozoa in Semen --2 hours post ejaculation | LOINC | TRUE | % | 0.826 | 0 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.823 | 0 |
| 3025060 | Spermatozoa Motile/Spermatozoa in Semen --24 hours post ejaculation | LOINC | TRUE | % | 0.823 | 0 |
| 3007709 | Spermatozoa Motile/Spermatozoa in Semen --3 hours post ejaculation | LOINC | TRUE | % | 0.822 | 2,600 |
| 3051433 | Spermatozoa Motile/Spermatozoa in Semen --pre washing | LOINC | TRUE | % | 0.821 | 6,670 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.816 | 1,355,120 |
| 3051266 | Erythrocytes.non-dysmorphic [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.815 | 0 |
| 3038906 | Protein [Presence] in Urine by SSA method | LOINC | TRUE |  | 0.815 | 899,490 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 0.812 | 0 |
| 21493227 | Everolimus [Mass/volume] in DBS | LOINC | TRUE | ug/L | 0.810 | 0 |
| 44812101 | Whole blood everolimus concentration measurement | SNOMED | TRUE |  | 0.764 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1630 | -pr+np | % | % | 1415 | 1060 | 100% | name+unit+values | 0 | [21, 31, 39, 44, 50, 56, 61, 67, 74] | AM[40,] | N[520];A[191];L[239] |  |  |  |  |  | Spermatozoa.motile/100 spermatozoa in Semen |
| 1631 | b-cr | ug/l | ug/l | 3879 | 1887 | 79% | name+unit+values | 0.03 | [0.7, 1, 1.2, 1.4, 1.7, 2.1, 2.8, 3.7, 5.6] | AF[,0.8] AM[,0.8] | N[274];A[1806];H[248] |  | B -Kromi |  | Blood |  | Chromium [Mass/volume] in Blood |
| 1632 | b-cr |  |  | 1047 | 746 | 21% | name+values | 91.69 | [1, 1, 1, 1.1, 1.5, 2, 2.1, 2.9, 3.6] | AF[,3.7] AM[,3.7] | N[182];A[57];H[24] | BELOW 84% | B -Kromi |  | Blood |  | Chromium [Mass/volume] in Blood |
| 1633 | b-erybla | e9/l | e9/l | 1256425 | 99802 | 99% | name+unit+values | 0.31 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] MF[,0.02] MM[,0.02] | N[228338];A[31312];H[8345] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 1634 | b-erybla |  |  | 16161 | 9888 | 1% | name | 100 |  | AF[,0.02] AM[,0.02] MF[,0.02] | N[1220];A[21] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 1635 | b-erytbl | e9/l | e9/l | 1110 | 613 | 34% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] | N[1110] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 1636 | b-erytbl | u/100l | u/100l | 1457 | 563 | 45% | name+unit+values | 0 | [0, 0, 1, 1, 1, 1, 2, 3, 6] | AF[,0] AM[,0] MF[,0] | A[1067] |  |  |  | Blood |  | Nucleated erythrocytes/100 leukocytes in Blood |
| 1637 | b-erytbl |  |  | 619 | 275 | 19% | name+values | 56.06 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | A[87] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 1638 | b-erytp | e12/l | e12/l | 7635 | 4767 | 100% | name+unit+values | 0 | [4.07, 4.3, 4.4, 4.5, 4.67, 4.8, 4.9, 5, 5.29] | AF[3.85,5.2] AM[4.2,5.7] MF[3.85,5.2] MM[4.2,5.7] | N[1167];L[576];H[241] |  |  |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 1639 | b-everoms | ug/l | ug/l | 1357 | 87 | 86% | name+unit+values | 0 | [2.7, 3.2, 3.7, 4.1, 4.6, 5.2, 5.9, 6.9, 8.3] |  | N[384] |  |  |  | Blood |  | Everolimus [Mass/volume] in Blood by Tandem mass spectrometry |
| 1640 | b-ntprobnp | ng/l | ng/l | 898 | 449 | 67% | name+unit+values | 0 | [116, 197, 288, 454, 651, 980, 1592, 2401, 4419] | AF[,125] AM[,125] | A[798] |  |  |  | Blood |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood |
| 1641 | b-siroms | ug/l | ug/l | 1469 | 78 | 96% | name+unit+values | 0 | [3.4, 4.1, 5, 5.8, 6.6, 7.7, 8.8, 10.4, 12.6] |  | N[848] |  |  |  | Blood |  | Sirolimus [Mass/volume] in Blood by Tandem mass spectrometry |
| 1642 | b-tacro | ug/l | ug/l | 50082 | 1385 | 98% | name+unit+values | 0.1 | [4.5, 5.3, 5.9, 6.5, 7.2, 7.9, 8.7, 9.9, 11.6] | AF[5,15] AM[5,15] MF[5,15] MM[5,15] | N[2504];A[3396];L[296];H[40] |  | B -Tacrolimus |  | Blood |  | Tacrolimus [Mass/volume] in Blood |
| 1643 | b-tacro |  |  | 1167 | 454 | 2% | name | 100 |  | AF[5,15] AM[5,15] | N[15];A[282] | BELOW 42% | B -Tacrolimus |  | Blood |  | Tacrolimus [Mass/volume] in Blood |
| 1644 | b-tacrolimus | ug/l | ug/l | 755 | 94 | 98% | name+unit+values | 0 | [4.5, 5.1, 5.7, 6.1, 6.6, 7.1, 7.7, 8.5, 9.6] | AM[5,15] | N[50];L[18] |  |  |  | Blood |  | Tacrolimus [Mass/volume] in Blood |
| 1645 | b-tacroms | ug/l | ug/l | 54151 | 1760 | 98% | name+unit+values | 0 | [4.5, 5.4, 6.1, 6.8, 7.4, 8.2, 9, 10.2, 12] |  | N[27596] |  |  |  | Blood |  | Tacrolimus [Mass/volume] in Blood by Tandem mass spectrometry |
| 1646 | b-tacroms |  |  | 1085 | 558 | 2% | name | 87.65 |  |  | N[486] | BELOW 67% |  |  | Blood |  | Tacrolimus [Mass/volume] in Blood by Tandem mass spectrometry |
| 1647 | b-trom-s | e9/l | e9/l | 587 | 233 | 83% | name+unit+values | 0 | [23, 47, 63, 77, 96, 123, 153, 204, 256] |  | A[29] |  |  |  | Blood | Stimulation, stimulated | Platelets [#/volume] in Blood |
| 1648 | b-tromb | e9/l | e9/l | 398588 | 41214 | 99% | name+unit+values | 0 | [164, 191, 210, 228, 245, 263, 285, 313, 360] | AF[150,360] AM[150,360] MF[150,360] MM[150,360] | N[12788];A[14047];L[17685];LL[1718];H[31398];HH[290] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 1649 | b-tromb |  |  | 3206 | 2623 | 1% | name | 100 |  | AF[150,360] AM[150,360] | N[254];H[12] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 1650 | b-trombos | e9/l | e9/l | 2826 | 641 | 100% | name+unit+values | 0 | [169, 192, 212, 230, 246, 262, 283, 305, 345] | AF[150,360] AM[150,360] | N[1387];A[153];L[82];H[129] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 1651 | b-tromp | e9/l | e9/l | 1290 | 194 | 99% | name+unit+values | 0 | [173, 196, 218, 237, 250, 267, 284, 306, 341] | AF[150,360] AM[150,360] | N[1133];L[58];H[99] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 1652 | du-prot. | mg | mg/24h | 1702 | 1075 | 83% | name+unit+values | 0 | [130, 172, 216, 289, 419, 600, 954, 1630, 3350] | AF[0,150] AM[0,150] | N[199];A[111];H[1366] |  |  |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 1653 | e-erytbla | e9/l | e9/l | 20587 | 2926 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0.01] | AF[,0.02] AM[,0.02] | A[397] |  |  |  | Erythrocyte |  | Nucleated erythrocytes [#/volume] in Blood |
| 1654 | e-erytbla |  |  | 730 | 492 | 3% | name | 100 |  | AF[,0.02] AM[,0.02] |  |  |  |  | Erythrocyte |  | Nucleated erythrocytes [#/volume] in Blood |
| 1655 | l-prom | % | % | 11801 | 3690 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,0] AM[,0] MF[,0] | N[118];A[1147];H[150] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 1656 | l-prom-m | % | % | 1463 | 538 | 68% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0.5, 1] |  | N[20];A[196] |  |  |  | Leukocyte | Supine (lying down) | Promyelocytes/100 leukocytes in Blood by Manual count |
| 1657 | l-prom-m |  |  | 700 | 320 | 32% | name+values | 49.29 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[73];A[15] |  |  |  | Leukocyte | Supine (lying down) | Promyelocytes/100 leukocytes in Blood by Manual count |
| 1658 | l-promyel | % | % | 23969 | 6547 | 14% | name+unit+values | 1.25 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[348];A[2876];H[602] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 1659 | l-promyel |  |  | 149440 | 33897 | 86% | name+values | 99.61 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[2935];A[23];H[24] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 1660 | p-ntprobnp | ng/l | ng/l | 1429 | 409 | 88% | name+unit+values | 0 | [162, 293, 451, 669, 946, 1310, 1878, 2747, 5293] | AF[0,300] AM[0,300] | N[295];A[1134] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 1661 | p-pro-bnp | ng/l | ng/l | 715 | 262 | 96% | name+unit+values | 0 | [75, 158, 322, 557, 868, 1328, 1866, 2519, 4730] | AF[0,738] AM[0,486] | N[283];A[432] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 1662 | prom | % | % | 5960 | 2101 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0] AM[,0] MF[,0] | N[51];A[293] |  |  |  |  |  | Promyelocytes/100 leukocytes in Blood |
| 1663 | u-ery |  |  | 3782 | 2080 | 100% | name+values | 97.65 | [1, 2, 2, 2, 2, 3, 3, 3, 3] |  |  | POS 41%, NEG 31% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 1664 | u-eryt-0 |  |  | 1007 | 437 | 100% | name | 98.71 |  |  | A[140] | POS 14%, NEG 85% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 1665 | u-eryt-hy |  |  | 2694 | 1408 | 100% | name | 100 |  |  | A[1349] | POS 50%, NEG 48% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 1666 | u-eryt-ov |  |  | 813 | 548 | 100% | name | 97.54 |  |  |  | POS 43%, NEG 41% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 1667 | u-erytla | e6/l | e6/l | 2595 | 1462 | 97% | name+unit+values | 0.04 | [5, 6, 8, 9, 12, 15, 20, 31, 73] | AF[,20] AM[,20] | A[841] |  |  |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 1668 | u-prot-hy |  |  | 2720 | 1412 | 100% | name | 100 |  |  | A[945] | POS 35%, NEG 65% |  |  | Urine |  | Protein [Presence] in Urine |
| 1669 | u-prot-o. |  |  | 25728 | 11456 | 100% | name | 99.96 |  |  | N[6955] | POS 22%, NEG 77% |  |  | Urine |  | Protein [Presence] in Urine |
| 1670 | u-prot-ou |  |  | 1081 | 562 | 100% | name | 100 |  |  | A[179] | NEG 83% |  |  | Urine |  | Protein [Presence] in Urine |
| 1671 | u-prot-ov |  |  | 799 | 546 | 100% | name | 98 |  |  |  | POS 32%, NEG 60% |  |  | Urine |  | Protein [Presence] in Urine |

