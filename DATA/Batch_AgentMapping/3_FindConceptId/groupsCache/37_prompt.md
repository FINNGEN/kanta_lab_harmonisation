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
Here is group 37.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40771922 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by based on 1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 407,178,970 |
| 40764999 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 12,293,620 |
| 36660257 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 5,620,990 |
| 3029859 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Cystatin C-based formula/1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 1,502,770 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 3036472 | Blood group antibodies identified in Serum or Plasma | LOINC | TRUE |  | 1.000 | 50,730 |
| 3001079 | Blood group antibody screen [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 2,520,530 |
| 3004072 | Borrelia burgdorferi Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,297,670 |
| 3020518 | Borrelia burgdorferi IgG Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 163,120 |
| 3021623 | Borrelia burgdorferi IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 315,360 |
| 3016888 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 5,430 |
| 3008230 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 5,430 |
| 3007452 | Citrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 880,220 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 2,932,900 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 1,185,480 |
| 3008051 | Streptococcus pyogenes Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 33,370 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 993,040 |
| 3024135 | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 1.000 | 60,470 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3036525 | Urea [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 5,460 |
| 43534077 | Urea [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 1,086,630 |
| 3012898 | Urea [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 5,310 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3014594 | Urea [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3040661 | Urea [Moles/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3039815 | Urea [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3042602 | Urea [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3044883 | Borrelia burgdorferi IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.974 | 362,220 |
| 3013859 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.973 | 68,920 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 0.972 | 185,449,030 |
| 46235781 | Urea [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.968 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 1619026 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.966 | 512,980 |
| 3001463 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 6,430 |
| 3025090 | Borrelia burgdorferi Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 2,360 |
| 3024045 | Urea nitrogen [Moles/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mmol/L | 0.962 | 0 |
| 1619025 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.962 | 19,297,660 |
| 3035695 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.962 | 250,920 |
| 3030104 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (Schwartz)/1.73 sq M | LOINC | TRUE | mL/min | 0.954 | 300,519,620 |
| 3024641 | Urea nitrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.953 | 1,499,880 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.949 | 2,326,960 |
| 40761979 | Urea [Mass/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mg/L | 0.948 | 0 |
| 3041972 | Borrelia burgdorferi 49736 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3039868 | Borrelia burgdorferi 49736 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 3965919 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine, Cystatin C and Urea-based formula (CKiD)/1.73 sq M | LOINC | TRUE | mL/min | 0.947 | 0 |
| 3011408 | Urea nitrogen [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.947 | 3,180 |
| 3015672 | Urea [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 3045020 | Borrelia burgdorferi IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 36303797 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M among non black population | LOINC | TRUE | mL/min | 0.946 | 25,689,800 |
| 3026758 | Borrelia burgdorferi IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.945 | 0 |
| 3021877 | Borrelia burgdorferi Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.944 | 138,650 |
| 3037431 | Blood group antibody screen.cell II [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.942 | 10,280 |
| 40762632 | Urea nitrogen [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.941 | 57,380 |
| 36031725 | Borrelia burgdorferi IgM Ab [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3037131 | Borrelia burgdorferi IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3020614 | Blood group antibody screen.cell I [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.938 | 0 |
| 3038856 | Urea [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.938 | 0 |
| 3019038 | Triglyceride [Moles/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mmol/L | 0.937 | 0 |
| 3037859 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.936 | 555,580 |
| 3005265 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.936 | 0 |
| 3011493 | Urea nitrogen [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.935 | 0 |
| 42529198 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.934 | 79,990 |
| 3016351 | Blood group antibody screen [Presence] in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.934 | 1,444,220 |
| 3034204 | Urea [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.933 | 2,687,660 |
| 3003645 | Borrelia burgdorferi Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 249,450 |
| 3017906 | Streptococcus pyogenes Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.932 | 5,070 |
| 3011653 | Blood group antibodies identified in Serum or Plasma from Donor | LOINC | TRUE |  | 0.931 | 0 |
| 3000535 | Borrelia burgdorferi IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.931 | 547,830 |
| 3012997 | Blood group antibodies identified in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.931 | 0 |
| 3011327 | Borrelia burgdorferi IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.931 | 44,690 |
| 44786739 | Urea [Moles/time] in 12 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.930 | 0 |
| 3037553 | Citrate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.929 | 0 |
| 42869913 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among male population | LOINC | TRUE | mL/min | 0.928 | 16,400 |
| 43534101 | Urea [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.928 | 0 |
| 3039288 | Borrelia burgdorferi IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.928 | 4,940 |
| 3016576 | Blood group antibody screen [Presence] in Serum or Plasma from Donor | LOINC | TRUE |  | 0.928 | 3,570 |
| 40760504 | Urea [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.927 | 76,530 |
| 3025839 | Triglyceride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.925 | 3,225,460 |
| 3032587 | Borrelia burgdorferi Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3040167 | Schistocytes/1000 erythrocytes in Blood by Light microscopy | LOINC | TRUE | % | 0.924 | 0 |
| 3021103 | Borrelia burgdorferi IgM Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3034104 | Urea nitrogen [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.923 | 133,530 |
| 3038227 | Urea [Moles/time] in 24 hour Body fluid | LOINC | TRUE | mmol/(24.h) | 0.922 | 0 |
| 3050448 | Urea [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.922 | 60,520 |
| 44817152 | Blood group antibody screen [Presence] in Serum or Plasma by GEL | LOINC | TRUE |  | 0.922 | 2,990 |
| 3049187 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among non black population | LOINC | TRUE | mL/min | 0.921 | 119,983,520 |
| 40761025 | Borrelia burgdorferi C6 Ab [Presence] in Serum | LOINC | TRUE |  | 0.920 | 21,440 |
| 3016836 | Blood group antibody screen [Presence] in Serum or Plasma by Prewarmed | LOINC | TRUE |  | 0.920 | 0 |
| 43534100 | Urea [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.920 | 0 |
| 21491428 | Borrelia burgdorferi IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.920 | 0 |
| 40760500 | Urea [Mass/volume] in 24 hour Peritoneal dialysis fluid | LOINC | TRUE | mg/L | 0.920 | 0 |
| 1092202 | Streptococcus pyogenes [Presence] in Specimen | LOINC | TRUE |  | 0.919 | 0 |
| 3043203 | Urea [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.919 | 0 |
| 3022164 | Urea nitrogen [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.918 | 35,780 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3011207 | Borrelia burgdorferi Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.916 | 3,320 |
| 3011185 | Granulocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.916 | 19,828,660 |
| 3018121 | Streptococcus pyogenes Ag [Presence] in Serum | LOINC | TRUE |  | 0.916 | 0 |
| 3013067 | Urea nitrogen [Mass/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mg/L | 0.916 | 4,040 |
| 648165 | Urea [Measurement] in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.915 | 0 |
| 3011745 | Borrelia burgdorferi Ab [Presence] in Serum by Hemagglutination | LOINC | TRUE |  | 0.915 | 0 |
| 40762261 | Urea [Moles/time] in 24 hour Stool | LOINC | TRUE | mmol/(24.h) | 0.913 | 0 |
| 3040504 | Urea [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.913 | 0 |
| 3008953 | Blood group antibody screen [Presence] in Serum or Plasma by Warm absorption | LOINC | TRUE |  | 0.913 | 0 |
| 3046011 | Blood group antibody screen [Presence] in Serum or Plasma by Saline method | LOINC | TRUE |  | 0.913 | 0 |
| 3014715 | Blood group antibody screen [Presence] in Serum or Plasma by Elution | LOINC | TRUE |  | 0.912 | 1,610 |
| 3009810 | Urea [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.912 | 0 |
| 46236724 | Urea [Molar ratio] in Serum or Plasma --post dialysis/pre dialysis | LOINC | TRUE | 1 | 0.912 | 0 |
| 3046582 | Urea nitrogen [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.911 | 0 |
| 3018201 | Streptococcus pyogenes Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.910 | 73,410 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 44786800 | Granulocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.909 | 186,000 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3025932 | Borrelia burgdorferi Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 0 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.908 | 6,710 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3034531 | Granulocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.905 | 26,001,190 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 0.904 | 174,950 |
| 3005124 | Urea [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.904 | 0 |
| 3024740 | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.903 | 1,086,600 |
| 21492445 | Urea nitrogen [Moles/volume] in Peritoneal dialysis fluid --overnight dwell | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 40760862 | Urea [Mass/volume] in Peritoneal dialysis fluid --overnight | LOINC | TRUE | mg/L | 0.899 | 0 |
| 3038784 | Granulocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.899 | 5,830 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 1,900 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.893 | 17,660 |
| 3034734 | Urea [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.891 | 548,000 |
| 3014536 | Streptococcus agalactiae Ag [Presence] in Throat | LOINC | TRUE |  | 0.890 | 4,300 |
| 3002949 | Streptococcus pyogenes Ag [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.889 | 0 |
| 3035583 | Leukocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.887 | 76,162,200 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.886 | 4,280 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 40771542 | Immature granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 0 |
| 3017250 | Creatinine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.884 | 35,760,710 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.883 | 20,710 |
| 3044295 | Blood group antibodies identified in Serum or Plasma by Cold absorption | LOINC | TRUE |  | 0.882 | 0 |
| 3013682 | Urea nitrogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.881 | 237,270,300 |
| 645941 | Urea [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 3044004 | Blood group antibodies identified in Serum or Plasma by Elution | LOINC | TRUE |  | 0.880 | 3,010 |
| 3040510 | Creatinine [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.879 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3013678 | Triglyceride [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.879 | 4,620 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.878 | 0 |
| 3038830 | Creatinine [Moles/volume] in Urine --baseline | LOINC | TRUE | mmol/L | 0.878 | 0 |
| 3017457 | Urea nitrogen [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.878 | 1,051,020 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 278,180,760 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 1091027 | Streptococcus pyogenes DNA [Presence] in Specimen | LOINC | TRUE |  | 0.877 | 0 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 44786799 | Granulocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.875 | 2,320 |
| 3019930 | Urea nitrogen [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.875 | 32,980 |
| 46236980 | Schistocytes/cells in Cord blood | LOINC | TRUE | % | 0.875 | 0 |
| 3044930 | Blood group antibodies identified in Serum or Plasma by Cold incubation | LOINC | TRUE |  | 0.874 | 0 |
| 3007738 | Microscopic observation [Identifier] in Breast fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.874 | 0 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3044025 | Blood group antibodies identified in Serum or Plasma by Warm absorption | LOINC | TRUE |  | 0.871 | 0 |
| 3031142 | Granulocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.870 | 6,450 |
| 3022192 | Triglyceride [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.870 | 122,062,100 |
| 1616911 | Urea [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 645576 | Urea [Measurement] in Body fluid | LOINC | FALSE |  | 0.868 | 0 |
| 3004295 | Urea nitrogen [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.867 | 398,360,290 |
| 37208942 | Schistocytes per thousand erythrocytes count in blood by light microscopy | SNOMED | TRUE |  | 0.866 | 0 |
| 3044013 | Blood group antibodies identified in Serum or Plasma by Warm incubation | LOINC | TRUE |  | 0.864 | 0 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.863 | 8,120 |
| 3044105 | Urea [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | mmol/L | 0.863 | 0 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 282,512,310 |
| 3022008 | Streptococcus agalactiae Ag [Presence] in Specimen | LOINC | TRUE |  | 0.861 | 46,680 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.861 | 3,361,380 |
| 3007625 | Streptococcus pneumoniae Ag [Presence] in Specimen | LOINC | TRUE |  | 0.860 | 7,690 |
| 3053158 | Urea [Moles/volume] in Dialysis fluid --overnight | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 3023105 | Blood group antibodies identified in Blood product unit | LOINC | TRUE |  | 0.859 | 0 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.853 | 4,810 |
| 3044319 | Citrate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.853 | 0 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.852 | 25,690 |
| 3038920 | Triglyceride in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.852 | 1,410 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.850 | 14,850 |
| 3027613 | 2-Methylcitrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.845 | 8,340 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.840 | 375,926,800 |
| 3038899 | Granulocytes [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 42869455 | Granulocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.839 | 1,400 |
| 3036523 | Granulocytes/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.839 | 0 |
| 3012789 | Triglyceride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.838 | 7,410 |
| 3028053 | Eosinophils [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.837 | 28,720 |
| 3040168 | Immature granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.836 | 22,683,030 |
| 42868692 | Triglyceride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.835 | 54,410 |
| 3012127 | Citrate [Moles/volume] in Semen | LOINC | TRUE | mmol/L | 0.835 | 0 |
| 3036007 | Streptococcus agalactiae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.834 | 41,320 |
| 37173957 | Granulocytes percent in blood | SNOMED | TRUE |  | 0.830 | 0 |
| 37208986 | Schistocyte count in blood by light microscopy | SNOMED | TRUE |  | 0.829 | 0 |
| 3050630 | Triglyceride in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.829 | 0 |
| 3005214 | Streptococcus.beta-hemolytic [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.827 | 5,460 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.827 | 474,580 |
| 3024765 | Citrate [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.826 | 0 |
| 3050658 | Leukocyte clumps [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.826 | 2,169,020 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.825 | 49,040 |
| 3041899 | Schistocytes [Presence] in Blood by Automated count | LOINC | TRUE |  | 0.824 | 194,330 |
| 3038101 | Streptococcus agalactiae Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.823 | 1,560 |
| 3050479 | Immature granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.821 | 33,833,080 |
| 4016792 | I blood group antibody identification | SNOMED | TRUE |  | 0.820 | 0 |
| 3029829 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among female population | LOINC | TRUE | mL/min | 0.818 | 65,860 |
| 37208985 | Schistocyte count in blood by automated count | SNOMED | TRUE |  | 0.818 | 0 |
| 1091726 | Schistocytes [Presence] in Blood | LOINC | TRUE |  | 0.817 | 0 |
| 3006413 | Microscopic observation [Identifier] in Nipple discharge by Cyto stain | LOINC | TRUE |  | 0.817 | 0 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.816 | 0 |
| 3004916 | Granulocytes/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.816 | 0 |
| 3028208 | Granulocytes/Leukocytes in Vaginal fluid | LOINC | TRUE | % | 0.814 | 0 |
| 3047065 | Granular casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.814 | 7,140 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.813 | 0 |
| 3029549 | Blood group antibody titered [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.813 | 39,820 |
| 3043507 | Leukocytes [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.813 | 29,270 |
| 43055189 | Lymphocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.811 | 0 |
| 3004993 | Microscopic observation [Identifier] in Superficial tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.811 | 0 |
| 3000745 | Histiocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.810 | 0 |
| 3004472 | Leukocytes [#/area] in Sputum by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.809 | 0 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.808 | 0 |
| 43055190 | Macrophages [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.808 | 0 |
| 3044287 | Blood group antibodies identified in Blood by Chromogenic method | LOINC | TRUE |  | 0.806 | 0 |
| 3037998 | Microscopic observation [Identifier] in Specimen by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.805 | 0 |
| 3001977 | Microscopic observation [Identifier] in Tissue by Hematoxylin-eosin-Mayers progressive stain | LOINC | TRUE |  | 0.804 | 0 |
| 3019880 | Schistocytes [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.802 | 1,911,260 |
| 44816979 | Isocitrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.801 | 0 |
| 3037684 | Citrulline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.801 | 30,640 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.800 | 0 |
| 1091594 | Streptococcus.beta-hemolytic [Presence] in Specimen | LOINC | TRUE |  | 0.799 | 0 |
| 3008956 | Granulocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.798 | 0 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.794 | 6,801,420 |
| 3033554 | Citrate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.791 | 5,680 |
| 3015789 | Blood group antigens present [Identifier] in Blood | LOINC | TRUE |  | 0.783 | 3,460 |
| 4013279 | D blood group antibody identification | SNOMED | TRUE |  | 0.780 | 0 |
| 3022562 | Streptococcus pyogenes [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.780 | 96,860 |
| 3011263 | Bordetella pertussis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.776 | 0 |
| 4016101 | H blood group antibody identification | SNOMED | TRUE |  | 0.774 | 0 |
| 4016659 | S blood group antibody identification | SNOMED | TRUE |  | 0.773 | 0 |
| 36305005 | Neisseria meningitidis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.766 | 0 |
| 3026966 | Neisseria gonorrhoeae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.764 | 4,500 |
| 3039114 | Acanthocytes/1000 erythrocytes in Blood by Light microscopy | LOINC | TRUE | % | 0.711 | 4,310 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1672 | b-krea-pt | umol/l | umol/l | 568 | 460 | 82% | name+unit+values | 0 | [60, 69, 76, 84, 91, 98, 112, 129, 167] | AF[50,90] AM[60,100] | N[275];A[270] |  |  |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 1673 | b-urea-vt | mmol/l | mmol/l | 1121 | 851 | 100% | name+unit+values | 0 | [3.6, 4.5, 5.3, 5.9, 6.6, 7.6, 8.8, 10.9, 15.1] |  | N[650];L[54];H[417] |  |  |  | Blood |  | Urea [Moles/volume] in Blood |
| 1674 | b-vrabtsp |  |  | 1139 | 567 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Blood group antibodies identified in Blood |
| 1675 | b-vrabtu5 |  |  | 3163 | 1621 | 100% | name | 100 |  |  | N[656] |  |  |  | Blood |  | Blood group antibodies identified in Blood |
| 1676 | b-vrabtua |  |  | 846 | 343 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Blood group antibodies identified in Blood |
| 1677 | du-urea | mmol | mmol | 1272 | 516 | 59% | name+unit+values | 0.39 | [18, 32, 45, 59, 75, 95, 117, 147, 197] | AF[300,600] AM[300,600] | N[8];A[1010];L[47] |  | dU-Urea |  | 24-hour urine |  | Urea [Moles/time] in 24 hour Urine |
| 1678 | du-urea |  |  | 876 | 312 | 41% | name | 96.46 |  | AF[7.35,7.45] | N[21];A[9] |  | dU-Urea |  | 24-hour urine |  | Urea [Moles/time] in 24 hour Urine |
| 1679 | e-fragm | % | % | 1827 | 631 | 97% | name+unit+values | 0.05 | [0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.1, 1.5, 2.4] |  | N[719] |  |  |  | Erythrocyte |  | Schistocytes/100 erythrocytes in Blood |
| 1680 | fp-trigl | mmol/l | mmol/l | 8568 | 1590 | 99% | name+unit+values | 0 | [0.76, 0.92, 1.06, 1.21, 1.36, 1.53, 1.75, 2.06, 2.55] | AF[0,2] AM[0,2] | N[6594];A[1974] |  |  |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 1681 | fp-urea | mmol/l | mmol/l | 140204 | 17885 | 98% | name+unit+values | 0.12 | [5, 6.9, 8.9, 11.3, 13.8, 16.3, 19, 22.3, 27.3] | AF[3.1,7.9] AM[3.5,8.1] MF[2.6,6.4] MM[3.2,8.1] | N[4005];A[95961];L[90];H[10596] |  | fP-Urea |  | Fasting plasma |  | Urea [Moles/volume] in Serum or Plasma --fasting |
| 1682 | fp-urea |  |  | 3149 | 1149 | 2% | name | 100 |  | AF[3.1,7.9] AM[3.5,8.1] | N[6];A[1348] | BELOW <1% | fP-Urea |  | Fasting plasma |  | Urea [Moles/volume] in Serum or Plasma --fasting |
| 1683 | fs-urea | mmol/l | mmol/l | 819 | 615 | 99% | name+unit+values | 0 | [3.8, 4.4, 4.8, 5.3, 5.7, 6.2, 6.9, 8.3, 12.7] | AF[3.1,7.9] AM[3.5,8.1] | N[246];A[30];L[18];H[163] |  | fS-Urea |  | Fasting serum |  | Urea [Moles/volume] in Serum or Plasma --fasting |
| 1684 | gra | % | % | 687 | 115 | 50% | name+unit+values | 0 | [45.9, 50.4, 54.3, 58.1, 61.7, 64.7, 67.8, 72.9, 77] |  | A[160] |  |  |  |  |  | Granulocytes/100 leukocytes in Blood |
| 1685 | gra | e9/l | e9/l | 685 | 113 | 50% | name+unit+values | 0 | [2.3, 2.9, 3.3, 3.7, 4.1, 4.5, 4.9, 5.5, 6.4] |  |  |  |  |  |  |  | Granulocytes [#/volume] in Blood |
| 1686 | l-gran | % | % | 2190 | 1503 | 100% | name+unit+values | 0 | [49, 54, 57, 60, 62.8, 65, 68, 71, 76] | AF[40,75] AM[40,75] | N[24];A[31];L[32];H[89] |  |  |  | Leukocyte |  | Granulocytes/100 leukocytes in Blood |
| 1687 | p-citratm |  |  | 1710 | 1119 | 100% | name | 100 |  |  | N[285] |  |  |  | Plasma |  | Citrate [Moles/volume] in Serum or Plasma |
| 1688 | p-gfreepi | ml/min/173m2 | ml/min/173m2 | 7585 | 1211 | 25% | name+unit+values | 0.03 | [22.7, 36.9, 43.6, 49, 53.4, 56.8, 60.6, 66.5, 74] | AF[69,] AM[59,] | A[7387] |  |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 1689 | p-gfreepi |  |  | 22586 | 3417 | 75% | name | 100 |  | AF[69,] AM[69,] | N[13] | ABOVE 98% |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 1690 | p-gfrtest |  |  | 1166 | 584 | 100% | name+values | 0.09 | [70.8, 78.4, 82.9, 87.4, 93, 96.4, 99.9, 103.6, 110.5] |  | N[1166] |  |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood |
| 1691 | p-krea-pt | umol/l | umol/l | 530 | 309 | 100% | name+unit+values | 0 | [58, 67, 72, 77, 82, 89, 94, 102, 115] |  | A[121] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 1692 | p-krea. | umol/l | umol/l | 1719 | 861 | 100% | name+unit+values | 0 | [55, 62, 68, 72, 78, 85, 94, 107, 142] |  | A[525] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 1693 | p-urea | mmol/l | mmol/l | 184105 | 25109 | 100% | name+unit+values | 0 | [4.2, 5.6, 7, 8.7, 10.9, 13.4, 16.4, 20, 25.3] | AF[3.1,7.9] AM[3.5,8.1] MF[2.6,5.9] MM[3,5.9] | N[23248];A[71032];L[2311];H[53503];HH[22] |  | P -Urea |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma |
| 1694 | p-urea |  |  | 821 | 611 | 0% | name | 100 |  | AF[2.6,6.4] AM[3.5,8.1] MF[3,5.9] MM[3,5.9] | N[240];A[84];L[199] | BELOW 39% | P -Urea |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma |
| 1695 | p-urea-de | mmol/l | mmol/l | 1912 | 94 | 98% | name+unit+values | 0 | [13.3, 15.3, 16.7, 18, 19.1, 20.3, 21.6, 23.3, 25.9] |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 1696 | p-urea-dj | mmol/l | mmol/l | 7790 | 711 | 97% | name+unit+values | 0.01 | [2.8, 3.4, 3.8, 4.3, 4.8, 5.3, 5.8, 6.6, 8.2] |  | N[1932] |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 1697 | p-urea-ed | mmol/l | mmol/l | 745 | 83 | 90% | name+unit+values | 0 | [12.7, 14.8, 16.1, 17.5, 18.7, 20.2, 21.7, 23.2, 25.1] |  | A[168] |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 1698 | p-urea-jd | mmol/l | mmol/l | 711 | 82 | 89% | name+unit+values | 0 | [3, 3.5, 4, 4.4, 4.7, 5.2, 5.9, 6.6, 8] |  | A[37] |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 1699 | p-vrab-0 |  |  | 892 | 453 | 100% | name | 100 |  |  | N[848];A[8] | POS 5%, NEG 91% |  |  | Plasma |  | Blood group antibody screen [Presence] in Serum or Plasma |
| 1700 | p-vrabo |  |  | 646 | 466 | 100% | name | 100 |  |  |  | NEG 92% |  |  | Plasma |  | Blood group antibody screen [Presence] in Serum or Plasma |
| 1701 | p-vrabosp |  |  | 14196 | 6479 | 100% | name | 100 |  |  | N[553] | POS 7%, NEG 93% |  |  | Plasma |  | Blood group antibody screen [Presence] in Serum or Plasma |
| 1702 | pd-urea | mmol/l | mmol/l | 969 | 166 | 93% | name+unit+values | 0.52 | [8.6, 12.3, 14.1, 15.8, 17.3, 19, 20.8, 22.5, 25.4] |  | N[96] |  | Pd-Urea |  | Peritoneal dialysis fluid |  | Urea [Moles/volume] in Peritoneal dialysis fluid |
| 1703 | ps-stra-ag |  |  | 621 | 413 | 100% | name | 100 |  |  | A[36] | POS 11%, NEG 88% |  |  | Pharyngeal secretion | Antigen | Streptococcus pyogenes Ag [Presence] in Throat |
| 1704 | ps-stragho |  |  | 583 | 477 | 100% | name | 100 |  |  | A[120] | NEG 79% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 1705 | ps-straohy |  |  | 1140 | 866 | 100% | name | 100 |  |  | A[125] | POS 14%, NEG 85% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 1706 | ps-straolb |  |  | 774 | 588 | 100% | name | 100 |  |  | A[91] | NEG 87% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 1707 | ps-strcult |  |  | 3207 | 2416 | 100% | name | 100 |  |  |  | POS 26%, NEG 68% |  |  | Pharyngeal secretion |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 1708 | pt-gfr-arv | ml/min | ml/min | 1247 | 681 | 97% | name+unit+values | 0 | [46.2, 57, 65, 71.3, 76.7, 81.3, 87.4, 94.3, 104.7] |  | L[51] |  |  |  | Patient |  | Glomerular filtration rate.predicted [Volume Rate] in Serum, Plasma or Blood |
| 1709 | pt-gfr-las |  |  | 765 | 230 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood |
| 1710 | pt-gfre-3 | ml/min/173m2 | ml/min/173m2 | 1588 | 433 | 71% | name+unit+values | 0 | [11, 13, 18, 23, 29, 37, 49, 62, 77] |  | A[181] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood |
| 1711 | pt-gfre-3 |  |  | 661 | 436 | 29% | name+values | 37.52 | [33, 46, 55, 60, 66, 72, 79, 87, 96] | AF[60,] AM[60,] | N[156];A[50];L[156] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood |
| 1712 | pt-gfreep | ml/min/173m2 | ml/min/173m2 | 12678 | 2687 | 94% | name+unit+values | 0 | [43, 54, 62, 68, 74, 80, 85, 90, 96] | AF[60,] AM[60,] | N[1506];A[4292] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 1713 | pt-gfreep |  |  | 798 | 589 | 6% | name+values | 3.38 | [48, 58, 66, 72, 78, 82, 87, 92, 100] | AF[69,] AM[59,] | N[18];H[214] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 1714 | pt-gfreepi | ml/min | ml/min | 5569 | 1047 | 0% | name+unit+values | 0.02 | [34, 45, 54, 61, 68, 74, 81, 86, 93] | AF[60,] AM[60,] | N[4547];A[909] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 1715 | pt-gfreepi | ml/min/173m2 | ml/min/173m2 | 2790519 | 286078 | 95% | name+unit+values | 0 | [39, 53, 63, 71, 79, 85, 90, 96, 105] | AF[69,] AM[60,] | N[191547];A[617282];L[160281];H[44330] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 1716 | pt-gfreepi | form | ml/min/173m2 | 17022 | 3023 | 1% | name+unit+values | 0 | [41.4, 52.9, 61.2, 68, 74.2, 80.3, 85.6, 90.5, 97.1] | AF[60,] AM[60,] | N[782];A[409] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 1717 | pt-gfreepi |  |  | 131365 | 40533 | 4% | name | 100 |  | AF[77,] AM[69,] | N[20019];A[138];L[25884] | ABOVE 87%, BELOW <1% |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 1718 | pt-gfreepio1 | ml/min/173m2 | ml/min/173m2 | 680 | 237 | 47% | name+unit+values | 0 | [63, 68, 75, 79, 82, 85, 87, 92, 99] |  | N[27];L[22] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 1719 | pt-gfreepio1 |  |  | 768 | 218 | 53% | name+values | 43.49 | [21, 27, 36, 42, 48, 52, 54, 58, 64] |  | A[437] | ABOVE 43% |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 1720 | pt-gfrekce | ml/min/173m2 | ml/min/173m2 | 9922 | 3634 | 98% | name+unit+values | 0 | [19, 25, 31, 37, 43, 50, 58, 68, 84] | AF[77,] AM[77,] | N[1228];A[570];L[7972] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI) |
| 1721 | pt-gfrekre |  |  | 5274 | 4884 | 100% | name+values | 2.03 | [46, 56, 63, 69, 75, 80, 84, 89, 95] | AF[59,] | A[1384] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula |
| 1722 | pt-gfrekys | ml/min/173m2 | ml/min/173m2 | 6944 | 2636 | 85% | name+unit+values | 0 | [12, 16, 21, 26, 32, 39, 48, 60, 79] | AF[60,] AM[60,] | N[20];A[1453];L[3488] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Cystatin C-based formula |
| 1723 | pt-gfrekys |  |  | 1250 | 798 | 15% | name+values | 26.32 | [22, 30, 38, 46, 52, 60, 68, 77, 94] | AF[60,] AM[60,] | N[247];A[77];L[549] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Cystatin C-based formula |
| 1724 | s-borabgjt |  |  | 752 | 635 | 100% | name | 100 |  |  | N[7];A[10] | POS 32%, NEG 57% |  |  | Serum |  | Borrelia burgdorferi IgG Ab [Presence] in Serum |
| 1725 | s-borabgv |  |  | 754 | 643 | 70% | name+values | 74.54 | [9, 15, 24, 35, 47, 60, 95, 133, 190] | AF[,10] AM[,10] | N[9];A[255] | ABOVE 13%, BELOW 59% |  |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 1726 | s-borabjt |  |  | 2551 | 2269 | 100% | name | 100 |  |  | N[295];A[10] | POS 7%, NEG 12% |  |  | Serum |  | Borrelia burgdorferi Ab [Presence] in Serum |
| 1727 | s-borabmjt |  |  | 768 | 647 | 100% | name | 100 |  |  | N[7];A[8] | POS 20%, NEG 74% |  |  | Serum |  | Borrelia burgdorferi IgM Ab [Presence] in Serum |
| 1728 | s-borabmv | au/ml | au/ml | 622 | 514 | 58% | name+unit+values | 0 | [3, 5, 7, 9, 12, 15, 18, 29, 50] |  | A[116];H[52] |  |  |  | Serum |  | Borrelia burgdorferi IgM Ab [Units/volume] in Serum |
| 1729 | s-vrabtu |  |  | 571 | 318 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Blood group antibodies identified in Serum or Plasma |
| 1730 | se-urea | mmol/l | mmol/l | 511 | 113 | 93% | name+unit+values | 0 | [3.2, 7.5, 9.9, 11.7, 13.2, 14.9, 16.7, 19.3, 22.3] |  | N[17] |  | Se-Urea |  | Secretion |  | Urea [Moles/volume] in Body fluid |
| 1731 | sprv-laus |  |  | 5452 | 3421 | 100% | name | 100 |  |  | N[650] |  |  |  |  |  |  |
| 1732 | sprv-lelau |  |  | 7672 | 1743 | 100% | name | 100 |  |  | N[2496] |  |  |  |  |  |  |
| 1733 | sprv-neula |  |  | 794 | 492 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1734 | strep-a |  |  | 1498 | 1068 | 100% | name | 100 |  |  |  | POS 13%, NEG 84% |  |  |  |  | Streptococcus pyogenes Ag [Presence] in Specimen |
| 1735 | sy-gran | % | % | 1467 | 1036 | 66% | name+unit+values | 0.89 | [6, 16, 35, 58, 71, 80, 86, 90, 94] |  | N[8];A[532];H[30] |  |  |  | Synovial fluid |  | Granulocytes/100 leukocytes in Synovial fluid |
| 1736 | sy-gran |  |  | 760 | 661 | 34% | name+values | 67.5 | [7, 21, 40, 60, 71, 80, 85, 89, 93] | AF[,25] AM[,25] | N[14];A[82] |  |  |  | Synovial fluid |  | Granulocytes/100 leukocytes in Synovial fluid |
| 1737 | ts-breast |  |  | 1475 | 1384 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Microscopic observation [Identifier] in Breast tissue |
| 1738 | u-gran | u/field | u/field | 518 | 431 | 67% | name+unit+values | 5.21 | [0, 0, 0, 1, 1, 1, 1, 2, 6] |  |  |  |  |  | Urine |  | Granulocytes [#/area] in Urine sediment by Microscopy high power field |
| 1739 | u-kreat | mmol/l | mmol/l | 2905 | 1917 | 99% | name+unit+values | 0 | [3.6, 4.5, 5.4, 6.2, 7.1, 8.1, 9.4, 11.3, 14] |  | N[2905] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 1740 | u-urea | mmol/l | mmol/l | 768 | 476 | 91% | name+unit+values | 0.65 | [64, 79, 98, 117, 141, 175, 219, 280, 356] |  | N[35] |  | U -Urea |  | Urine |  | Urea [Moles/volume] in Urine |
| 1741 | u-uricult |  |  | 650 | 237 | 100% | name | 100 |  |  | N[650] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |

