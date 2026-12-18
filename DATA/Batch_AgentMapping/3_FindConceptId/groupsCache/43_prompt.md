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
Here is group 43.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 487,440 |
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 483,290 |
| 3030366 | Cystatin C [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 680,530 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3027300 | Silver Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 214,120 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3003557 | Cat dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 90,660 |
| 3053209 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.970 | 651,890 |
| 36660697 | Celiac disease serology panel - Serum | LOINC | TRUE |  | 0.966 | 0 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 1091281 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.966 | 0 |
| 648276 | Silver Birch IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.954 | 0 |
| 40759832 | Dog dander+Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 21493215 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum by Nephelometry | LOINC | TRUE | 1 | 0.947 | 6,660 |
| 40765809 | Dog dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.932 | 0 |
| 40765808 | Cat dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.930 | 0 |
| 3034683 | White Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.928 | 33,280 |
| 3035624 | Silver Birch IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3027065 | Silver Birch IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 40759331 | Cat dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.925 | 0 |
| 40759369 | Dog dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.923 | 0 |
| 3035514 | Cat dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.920 | 0 |
| 40763989 | Silver Birch IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 3045716 | Anion gap in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.918 | 284,864,180 |
| 40764094 | Dog dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.915 | 0 |
| 37173033 | Kappa/Lambda free light chain ratio in serum | SNOMED | TRUE |  | 0.912 | 0 |
| 3007778 | Kappa light chains/Lambda light chains [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.908 | 325,930 |
| 3031501 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Urine | LOINC | TRUE |  | 0.904 | 32,790 |
| 21492476 | Cat dander native (nFel d) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 1,600 |
| 3005199 | Silver Birch recombinant (rBet v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 0 |
| 3032461 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in 24 hour Urine | LOINC | TRUE |  | 0.899 | 3,390 |
| 3000214 | Silver Birch recombinant (rBet v) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 2,700 |
| 3048227 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.894 | 0 |
| 3034860 | Kappa light chains.free [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.893 | 705,000 |
| 42528750 | Silver Birch recombinant (rBet v) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.892 | 0 |
| 1989008 | Silver Birch IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.891 | 0 |
| 37172937 | Free kappa/lambda light chain ratio in serum | SNOMED | TRUE |  | 0.890 | 0 |
| 3019999 | Cat serum albumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 1,620 |
| 3039000 | Anion gap in Blood by calculation | LOINC | TRUE | mmol/L | 0.888 | 68,480,970 |
| 3018469 | Dog Fennel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 38,270 |
| 3051083 | Cystatin C [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.886 | 1,190 |
| 649237 | Dog IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.886 | 0 |
| 3008136 | Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 97,180 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 37170500 | Cat dander specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.877 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 37208599 | Cystatin C mass concentration in plasma | SNOMED | TRUE |  | 0.857 | 0 |
| 3021391 | Anion gap in Serum or Plasma by Calculated.3Ions | LOINC | TRUE | mmol/L | 0.856 | 27,381,980 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 3012965 | Cystine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.853 | 1,120 |
| 37208600 | Cystatin C mass concentration in serum | SNOMED | TRUE |  | 0.850 | 0 |
| 40760886 | Gliadin peptide IgA and IgG panel - Serum | LOINC | TRUE |  | 0.846 | 2,060 |
| 3037278 | Anion gap in Serum or Plasma by Calculated.4Ions | LOINC | TRUE | mmol/L | 0.845 | 8,222,180 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.843 | 409,586,930 |
| 40757511 | Cystatin C [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.837 | 0 |
| 3026603 | Cystine+Cysteine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.830 | 0 |
| 46236046 | Anion gap in Serum, Plasma or Blood by Calculated.4Ions | LOINC | TRUE | mmol/L | 0.828 | 2,650 |
| 42870586 | Tissue transglutaminase IgA + Gliadin peptides IgA and IgG panel - Serum | LOINC | TRUE |  | 0.822 | 3,540 |
| 40758856 | Tissue transglutaminase IgA and IgG panel - Serum | LOINC | TRUE |  | 0.820 | 0 |
| 37173598 | Plasma anion gap molar concentration in plasma | SNOMED | TRUE |  | 0.812 | 0 |
| 3005335 | Cystine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.812 | 30,050 |
| 3020900 | Cysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.809 | 0 |
| 36032372 | Anion gap in Blood by Calculated.3Ions | LOINC | TRUE | mmol/L | 0.808 | 0 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.806 | 10,660 |
| 43533607 | Anion gap in Blood by Calculated.4Ions | LOINC | TRUE | mmol/L | 0.803 | 91,720 |
| 3052641 | Anion gap in Body fluid by calculation | LOINC | TRUE | mmol/L | 0.800 | 0 |
| 46235161 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.800 | 0 |
| 43533991 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.799 | 4,840 |
| 46235164 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA Narrative | LOINC | TRUE |  | 0.797 | 1,920 |
| 1616507 | Trisomy 13, trisomy 18 or triploidy risk [Likelihood] in Plasma cell-free+WBC DNA by calculation | LOINC | TRUE | 1 | 0.795 | 0 |
| 40761863 | Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.790 | 4,160 |
| 43533990 | Fetal Trisomy 18 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.790 | 4,840 |
| 36660558 | Celiac disease IgA and HLA typing and serology panel - Blood or Tissue | LOINC | TRUE |  | 0.783 | 0 |
| 3049207 | Fetal Trisomy 21 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.783 | 248,480 |
| 46235241 | Fetal Trisomy 18 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA Narrative | LOINC | TRUE |  | 0.782 | 1,920 |
| 46236729 | Fetal Trisomy 18 risk [Interpretation] based on Plasma cell-free DNA by Sequencing Qualitative | LOINC | TRUE |  | 0.781 | 0 |
| 46235239 | Fetal Trisomy 18 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.779 | 0 |
| 4310351 | Celiac disease screen | SNOMED | TRUE |  | 0.778 | 83,730 |
| 46235246 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.777 | 1,960 |
| 3020389 | Ova and parasites identified in Stool by Concentration | LOINC | TRUE |  | 0.775 | 1,962,380 |
| 43533606 | Anion gap in Arterial blood by Calculated.4Ions | LOINC | TRUE | mmol/L | 0.775 | 4,090 |
| 46235165 | Fetal Trisomy 13 risk [Interpretation] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA Qualitative | LOINC | TRUE |  | 0.775 | 0 |
| 1617201 | Trisomy 13, trisomy 18 or triploidy risk [Interpretation] in Plasma cell-free+WBC DNA Qualitative by calculation | LOINC | TRUE |  | 0.774 | 0 |
| 3047352 | Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.773 | 257,130 |
| 43533847 | Fetal Trisomy 13 risk [Interpretation] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA Qualitative | LOINC | TRUE |  | 0.773 | 58,390 |
| 43533992 | Fetal Trisomy 21 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.773 | 4,840 |
| 46235244 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.772 | 0 |
| 3043238 | Trisomy 21 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.772 | 253,240 |
| 3005518 | Ova and parasites identified in Stool by Immune stain | LOINC | TRUE |  | 0.772 | 0 |
| 3001298 | Ova and parasites identified in Stool by McMaster concentration | LOINC | TRUE |  | 0.771 | 0 |
| 3029040 | Trisomy 18 risk cutoff in Fetus | LOINC | TRUE |  | 0.770 | 39,420 |
| 3002388 | Ova and parasites identified in Stool by Parasite sedimentation | LOINC | TRUE |  | 0.770 | 1,320 |
| 43533848 | Fetal Trisomy 18 risk [Interpretation] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA Qualitative | LOINC | TRUE |  | 0.769 | 8,490 |
| 3003327 | Ova and parasites identified in Stool by Light microscopy | LOINC | TRUE |  | 0.769 | 197,340 |
| 3019733 | Toxoplasma gondii [Presence] in Stool | LOINC | TRUE |  | 0.769 | 0 |
| 46235245 | Fetal Trisomy 21 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.768 | 0 |
| 46235247 | Fetal Trisomy 21 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA Narrative | LOINC | TRUE |  | 0.768 | 1,960 |
| 46235242 | Fetal Trisomy 18 risk [Interpretation] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA Qualitative | LOINC | TRUE |  | 0.765 | 49,890 |
| 3005448 | Ova and parasites identified in Stool by Iron hematoxylin stain | LOINC | TRUE |  | 0.764 | 0 |
| 46236728 | Fetal Trisomy 21 risk [Interpretation] based on Plasma cell-free DNA by Sequencing Qualitative | LOINC | TRUE |  | 0.759 | 0 |
| 36303380 | Trisomy 18 risk based on maternal age + Pregnancy associated plasma protein A + Choriogonadotropin + Nuchal translucency [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.759 | 0 |
| 3004361 | Ova and parasites identified in Stool by Kinyoun iron hematoxylin stain | LOINC | TRUE |  | 0.759 | 0 |
| 3032190 | Trisomy 21 risk cutoff in Fetus | LOINC | TRUE |  | 0.758 | 38,260 |
| 3019383 | Ova and parasites identified in Stool by Baermann concentration | LOINC | TRUE |  | 0.757 | 0 |
| 1091149 | Ova and parasites identified in Specimen | LOINC | TRUE |  | 0.756 | 0 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.754 | 31,430 |
| 3050401 | Trisomy 21 risk based on maternal age+Pregnancy associated plasma protein A+Choriogonadotropin+Nuchal translucency [Likelihood] in Fetus | LOINC | TRUE |  | 0.752 | 0 |
| 43533988 | Fetal Trisomy 21 risk [Interpretation] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA Qualitative | LOINC | TRUE |  | 0.752 | 4,850 |
| 46235248 | Fetal Trisomy 21 risk [Interpretation] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA Qualitative | LOINC | TRUE |  | 0.752 | 0 |
| 46235163 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.745 | 1,920 |
| 40770418 | Trisomy 18 + Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.738 | 6,510 |
| 37397947 | Coeliac disease screen | SNOMED | TRUE |  | 0.735 | 0 |
| 40759277 | Candida albicans IgA and IgG and IgM Ab panel - Serum | LOINC | TRUE |  | 0.729 | 0 |
| 40771561 | Enterocyte Ab panel - Serum | LOINC | TRUE |  | 0.726 | 0 |
| 46235238 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.706 | 0 |
| 46235240 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.704 | 1,920 |
| 3052868 | Fetal Trisomy 18 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.701 | 205,910 |
| 3049860 | Trisomy 21+Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.689 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1943 | -askirje |  |  | 841 | 741 | 100% | name | 100 |  |  | N[436] |  |  |  |  |  |  |
| 1944 | -kiire |  |  | 731 | 555 | 100% | name | 100 |  |  | N[8] |  |  |  |  |  |  |
| 1945 | b-angap | mmol/l | mmol/l | 51727 | 8124 | 86% | name+unit+values | 0 | [7, 8, 9, 10, 11, 12, 13, 14, 16] | AF[8,16] AM[8,16] MF[8,16] MM[8,16] | A[11853] |  |  | Anionivaje | Blood |  | Anion gap [Moles/volume] in Blood |
| 1946 | b-angap |  |  | 8184 | 1531 | 14% | name+values | 98.31 | [-4, -3, -3, -2, -2, -2, -1, -1, -1] | AF[8,16] AM[8,16] | A[122] |  |  | Anionivaje | Blood |  | Anion gap [Moles/volume] in Blood |
| 1947 | b-anionivaje | mmol/l | mmol/l | 11673 | 2774 | 99% | name+unit+values | 0 | [8, 9, 11, 12, 13, 13, 14, 16, 18] | AF[8,16] AM[8,16] | N[2698];A[2128];L[253];H[503] |  |  |  | Blood |  | Anion gap [Moles/volume] in Blood |
| 1948 | down-riski |  |  | 3450 | 2634 | 100% | name | 100 |  |  | N[88] |  |  |  |  |  | Trisomy 21 risk in Serum or Plasma |
| 1949 | down-risuh |  |  | 19824 | 12474 | 100% | name | 100 |  |  | N[4496] |  |  |  |  |  | Trisomy 21 risk [Ratio] in Serum or Plasma |
| 1950 | f-kystat |  |  | 7018 | 3779 | 100% | name | 100 |  |  | N[460];A[363] | NEG 2% |  |  | Feces |  | Ova and parasites [Presence] in Stool |
| 1951 | ikäriski |  |  | 21402 | 14476 | 100% | name | 100 |  |  | N[4335] |  |  |  |  |  | Trisomy 21 age related risk |
| 1952 | kiire |  |  | 507 | 445 | 100% | name | 100 |  |  | N[8] |  |  |  |  |  |  |
| 1953 | kissa |  |  | 638 | 608 | 77% | name+values | 77.27 | [0.16, 0.44, 0.8, 1.2, 2.1, 3, 4.8, 6.8, 15] | AF[,0.35] AM[,0.35] | N[11];A[135] | ABOVE 2%, BELOW 75% |  |  |  |  | Cat dander IgE Ab [Units/volume] in Serum |
| 1954 | koivu |  |  | 647 | 619 | 73% | name+values | 67.7 | [0.4, 0.76, 1.4, 2.6, 3.9, 6, 9.4, 20, 37] | AF[,0.35] AM[,0.35] MF[,0.35] | N[12];A[216] | ABOVE 4%, BELOW 64% |  |  |  |  | Silver birch IgE Ab [Units/volume] in Serum |
| 1955 | p-angap | mmol/l | mmol/l | 5888 | 3222 | 96% | name+unit+values | 0 | [6, 7, 8, 8, 9, 9, 10, 11, 13] | AF[8,16] AM[8,16] MM[8,16] | A[1802] |  | P -Anionivaje |  | Plasma |  | Anion gap [Moles/volume] in Serum or Plasma |
| 1956 | p-k-ses | mmol/l | mmol/l | 571 | 149 | 97% | name+unit+values | 0 | [3.5, 3.7, 3.9, 4, 4.2, 4.3, 4.5, 4.7, 5.26] |  | A[136] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 1957 | p-kysc | mg/l | mg/l | 61163 | 13671 | 100% | name+unit+values | 0.03 | [0.85, 0.97, 1.09, 1.23, 1.41, 1.63, 1.92, 2.33, 3.11] | AF[0,1.2] AM[0,1.2] MF[0,1] MM[0,1] | N[6631];A[21864];H[20279] |  | P -Kystatiini C |  | Plasma |  | Cystatin C [Mass/volume] in Serum or Plasma |
| 1958 | p-kystatiinic | mg/l | mg/l | 1074 | 682 | 98% | name+unit+values | 0 | [0.9, 1.01, 1.13, 1.25, 1.44, 1.63, 1.9, 2.39, 3.13] | AF[0,1.2] AM[0,1.2] | N[23];A[720];H[26] |  |  |  | Plasma |  | Cystatin C [Mass/volume] in Serum or Plasma |
| 1959 | pt-keli-su |  |  | 1886 | 1771 | 100% | name | 100 |  |  |  | BELOW 4% |  |  | Patient |  | Celiac disease panel - Serum |
| 1960 | pt-keli-xl |  |  | 692 | 685 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Celiac disease panel - Serum |
| 1961 | pt-keliseu |  |  | 1388 | 1350 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Celiac disease panel - Serum |
| 1962 | pt-kiire |  |  | 11794 | 8497 | 100% | name | 100 |  |  | N[300] |  |  |  | Patient |  |  |
| 1963 | pt-klr-tau |  |  | 661 | 612 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 1964 | pt-klr-tje |  |  | 3301 | 3035 | 97% | name | 100 |  |  | N[83] |  |  |  | Patient |  |  |
| 1965 | s-k/l-s-v | ratio | ratio | 42563 | 13253 | 98% | name+unit+values | 0 | [0.18, 0.77, 1.01, 1.2, 1.39, 1.62, 2.01, 3.55, 14.9] | AF[0.52,1.4] AM[0.52,1.4] | N[4614];A[17001];L[1950];H[6733] |  |  |  | Serum | Free or unconjugated | Kappa light chains.free/Lambda light chains.free [Ratio] in Serum |
| 1966 | s-k/l-s-v |  |  | 889 | 279 | 2% | name | 100 |  | AF[0.52,1.4] AM[0.52,1.4] | N[72];A[219] | BELOW 3% |  |  | Serum | Free or unconjugated | Kappa light chains.free/Lambda light chains.free [Ratio] in Serum |
| 1967 | s-keli-s |  |  | 506 | 502 | 100% | name | 100 |  |  |  |  |  |  | Serum | Stimulation, stimulated | Celiac disease panel - Serum |
| 1968 | s-kelia-l |  |  | 546 | 528 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Celiac disease panel - Serum |
| 1969 | s-kelia-m |  |  | 1699 | 1667 | 100% | name | 100 |  |  |  |  |  |  | Serum | Supine (lying down) | Celiac disease panel - Serum |
| 1970 | s-keliab |  |  | 9351 | 6608 | 100% | name | 100 |  |  | N[418] |  |  |  | Serum |  | Celiac disease antibody panel - Serum |
| 1971 | s-keliat1 |  |  | 535 | 528 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Celiac disease panel - Serum |
| 1972 | s-kelila |  |  | 1465 | 1334 | 100% | name | 100 |  |  | N[89] |  |  |  | Serum |  | Celiac disease panel - Serum |
| 1973 | s-keliseu |  |  | 30985 | 26396 | 100% | name | 100 |  |  | N[9044] |  |  |  | Serum |  | Celiac disease panel - Serum |
| 1974 | s-keliseul |  |  | 10249 | 8340 | 100% | name | 100 |  |  | N[770] |  |  |  | Serum |  | Celiac disease panel - Serum |
| 1975 | s-kelisu |  |  | 3374 | 2870 | 100% | name | 100 |  |  | N[729] |  |  |  | Serum |  | Celiac disease panel - Serum |
| 1976 | s-kissae | u/ml | u/ml | 2265 | 2140 | 62% | name+unit+values | 0 | [0, 0.01, 0.03, 0.08, 0.27, 0.71, 1.7, 4.22, 13.2] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[213];A[701];H[382] |  |  |  | Serum |  | Cat dander IgE Ab [Units/volume] in Serum |
| 1977 | s-kissae |  |  | 1410 | 1311 | 38% | name+values | 80.92 | [0.01, 0.02, 0.08, 0.41, 0.92, 1.77, 3.28, 7.07, 18.4] | AF[0,0.35] AM[0,0.35] MF[,0.35] MM[,0.35] | N[229];A[94];H[109] | ABOVE 3%, BELOW 43% |  |  | Serum |  | Cat dander IgE Ab [Units/volume] in Serum |
| 1978 | s-koirae | u/ml | u/ml | 2296 | 2167 | 62% | name+unit+values | 0 | [0.01, 0.03, 0.06, 0.12, 0.25, 0.53, 1.14, 2.7, 8.9] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[224];A[692];H[353] |  |  |  | Serum |  | Dog dander IgE Ab [Units/volume] in Serum |
| 1979 | s-koirae |  |  | 1426 | 1324 | 38% | name+values | 80.22 | [0.02, 0.04, 0.12, 0.25, 0.46, 0.89, 2, 5.86, 11.7] | AF[0,0.35] AM[0,0.35] MF[0,0.35] MM[,0.35] | N[219];A[79];H[106] | ABOVE 2%, BELOW 44% |  |  | Serum |  | Dog dander IgE Ab [Units/volume] in Serum |
| 1980 | s-koivspe | u/ml | u/ml | 788 | 744 | 75% | name+unit+values | 8.12 | [0.01, 0.1, 0.31, 0.87, 2.15, 4.85, 9.9, 17, 40.9] |  | N[6];A[377] |  |  |  | Serum |  | Silver birch IgE Ab [Units/volume] in Serum |
| 1981 | s-kysc | mg/l | mg/l | 6022 | 2783 | 87% | name+unit+values | 0 | [0.81, 0.89, 0.97, 1.06, 1.17, 1.31, 1.51, 1.8, 2.32] | AF[0.62,1.11] AM[0.61,1.2] | N[734];A[2059];H[477] |  | S -Kystatiini C |  | Serum |  | Cystatin C [Mass/volume] in Serum or Plasma |
| 1982 | s-kysc |  |  | 869 | 489 | 13% | name+values | 16 | [0.94, 1.12, 1.25, 1.37, 1.55, 1.78, 1.97, 2.31, 3] | AF[0.7,1.53] AM[0.7,1.53] | A[583] |  | S -Kystatiini C |  | Serum |  | Cystatin C [Mass/volume] in Serum or Plasma |
| 1983 | t18-riski |  |  | 3421 | 2606 | 100% | name | 100 |  |  | N[88] |  |  |  |  |  | Trisomy 18 risk in Serum or Plasma |
| 1984 | tr13riskisuhde |  |  | 526 | 503 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 13 risk [Ratio] in Serum or Plasma |
| 1985 | tr18riskisuhde |  |  | 526 | 503 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 18 risk [Ratio] in Serum or Plasma |
| 1986 | tri18risuh |  |  | 18779 | 12300 | 100% | name | 100 |  |  | N[4258] |  |  |  |  |  | Trisomy 18 risk [Ratio] in Serum or Plasma |
| 1987 | ts-kiire |  |  | 720 | 556 | 100% | name | 100 |  |  | A[243] |  |  |  | Tissue |  |  |
| 1988 | u-käsma |  |  | 954 | 496 | 100% | name | 100 |  |  | N[252] |  |  |  | Urine |  |  |

