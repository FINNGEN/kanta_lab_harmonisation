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
Here is group 69.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3001079 | Blood group antibody screen [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 2,520,530 |
| 3035544 | Cardiolipin IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 754,590 |
| 3037492 | Cardiolipin IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 759,510 |
| 3044180 | Desmoglein 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 1,840 |
| 3043546 | Desmoglein 3 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 1,080 |
| 3023420 | DNA double strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 1,651,460 |
| 3020961 | Endomysium IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 14,650 |
| 3000636 | Histone Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 20,000 |
| 3037522 | Nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 280,910 |
| 3016921 | Smith extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 559,850 |
| 3007566 | Smooth muscle Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 100,280 |
| 3025547 | Thyroglobulin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 1,417,220 |
| 3014959 | Toxoplasma gondii IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 89,280 |
| 3034844 | Toxoplasma gondii IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 34,720 |
| 3019832 | Treponema pallidum Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,043,280 |
| 3031591 | Treponema pallidum Ab [Titer] in Cerebral spinal fluid by Hemagglutination | LOINC | TRUE | 1 | 1.000 | 0 |
| 3019539 | Treponema pallidum Ab [Titer] in Serum by Hemagglutination | LOINC | TRUE | 1 | 1.000 | 90,860 |
| 3034770 | Mitochondria Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.980 | 85,270 |
| 3045792 | Smith extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.977 | 192,760 |
| 3032773 | Endomysium IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.969 | 1,640 |
| 36304052 | Adalimumab Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 0 |
| 40760524 | Desmoglein 3 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.968 | 0 |
| 3008811 | Toxoplasma gondii Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.964 | 0 |
| 40760523 | Desmoglein 1 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 0 |
| 3027529 | Toxoplasma gondii IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.959 | 4,160 |
| 3016278 | Endomysium IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.958 | 434,680 |
| 3000502 | Smith extractable nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 0 |
| 3015813 | Cardiolipin IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [MPL'U] | 0.957 | 326,350 |
| 3003461 | Cardiolipin Ab [Units/volume] in Serum | LOINC | TRUE | [GPL'U] | 0.956 | 1,480 |
| 3020259 | Cardiolipin IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.956 | 2,080 |
| 3029483 | DNA double strand Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.956 | 72,970 |
| 3006957 | Toxoplasma gondii IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 140,690 |
| 40759656 | Thyroglobulin Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.954 | 85,080 |
| 3003196 | Cardiolipin IgA Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | [APL'U] | 0.953 | 500,560 |
| 3019583 | Endomysium IgA Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.952 | 25,270 |
| 3009041 | Cardiolipin IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [GPL'U] | 0.952 | 327,920 |
| 3024995 | Toxoplasma gondii IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.951 | 27,570 |
| 3027672 | Toxoplasma gondii IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.950 | 0 |
| 1175645 | Adalimumab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 2,360 |
| 40759754 | Thyroglobulin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 7,580 |
| 3042164 | Endomysium IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.948 | 0 |
| 3040662 | Nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.947 | 3,200 |
| 3029998 | Treponema pallidum Ab [Presence] in Cerebral spinal fluid by Hemagglutination | LOINC | TRUE |  | 0.947 | 0 |
| 36660144 | Desmoglein 3 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 40759836 | Histone Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.946 | 0 |
| 36659725 | Desmoglein 1 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 40761859 | Histone Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.945 | 0 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.945 | 117,310 |
| 3013451 | Toxoplasma gondii IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.945 | 0 |
| 3033682 | Smooth muscle Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.944 | 117,990 |
| 3029371 | Treponema pallidum Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.944 | 0 |
| 42529565 | Thyroglobulin IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.943 | 2,700 |
| 3037431 | Blood group antibody screen.cell II [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.942 | 10,280 |
| 3014854 | Endomysium Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 5,780 |
| 3018921 | Toxoplasma gondii IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3017382 | Toxoplasma gondii IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.941 | 92,190 |
| 3032397 | Treponema pallidum Ab [Units/volume] in Cerebral spinal fluid by Hemagglutination | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 0 |
| 3011520 | Treponema pallidum Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.940 | 261,010 |
| 3004786 | Treponema pallidum Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.939 | 82,360 |
| 3028061 | Treponema pallidum Ab [Presence] in Serum by Hemagglutination | LOINC | TRUE |  | 0.938 | 170,480 |
| 3020614 | Blood group antibody screen.cell I [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.938 | 0 |
| 42869548 | Treponema pallidum Ab [Titer] in Serum or Plasma by Agglutination | LOINC | TRUE | 1 | 0.938 | 0 |
| 3007932 | Treponema pallidum Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.937 | 0 |
| 3011229 | Endomysium Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.937 | 5,300 |
| 3045152 | Toxoplasma gondii IgM Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.936 | 0 |
| 3021180 | Histone Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.936 | 2,920 |
| 3021210 | Phospholipid Ab [Presence] in Serum | LOINC | TRUE |  | 0.936 | 0 |
| 3040772 | Toxoplasma gondii HS Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 0 |
| 646971 | Smith extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.934 | 0 |
| 3038943 | Toxoplasma gondii IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.934 | 31,440 |
| 3030590 | Histone IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.934 | 0 |
| 3016351 | Blood group antibody screen [Presence] in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.934 | 1,444,220 |
| 646373 | Desmoglein 3 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.933 | 0 |
| 40758040 | DNA double strand Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.933 | 0 |
| 3011392 | Toxoplasma gondii Ab [Presence] in Serum | LOINC | TRUE |  | 0.933 | 4,840 |
| 3014002 | Cardiolipin IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.933 | 1,970 |
| 40763483 | Toxoplasma gondii IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.933 | 0 |
| 3011981 | Treponema pallidum IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.932 | 1,142,110 |
| 3001775 | Smith extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.931 | 1,116,270 |
| 40766136 | Smith extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 3045604 | Chlamydia sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.929 | 0 |
| 3029498 | Toxoplasma gondii IgG Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 0 |
| 3002971 | Nuclear Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.928 | 1,058,290 |
| 3032265 | Toxoplasma gondii Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.928 | 0 |
| 3017071 | Smith extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.928 | 7,790 |
| 3016576 | Blood group antibody screen [Presence] in Serum or Plasma from Donor | LOINC | TRUE |  | 0.928 | 3,570 |
| 645440 | Desmoglein 1 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.927 | 0 |
| 3030642 | Toxoplasma gondii IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.927 | 0 |
| 645823 | DNA double strand Ab [Measurement] in Serum | LOINC | FALSE |  | 0.926 | 0 |
| 3033197 | Toxoplasma gondii IgM Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.925 | 0 |
| 3024286 | Treponema pallidum Ab [Presence] in Serum by Immobilization | LOINC | TRUE |  | 0.925 | 0 |
| 3039041 | Endomysium IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.924 | 0 |
| 3009382 | Toxoplasma gondii IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3010055 | Treponema pallidum Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.923 | 0 |
| 3000145 | Toxoplasma gondii IgE Ab [Presence] in Serum | LOINC | TRUE |  | 0.923 | 0 |
| 3032250 | DNA double strand Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.922 | 59,620 |
| 3008834 | Endomysium IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 16,090 |
| 44817152 | Blood group antibody screen [Presence] in Serum or Plasma by GEL | LOINC | TRUE |  | 0.922 | 2,990 |
| 3003332 | Smith extractable nuclear Ab+Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 73,490 |
| 3021200 | Thyroglobulin Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 234,560 |
| 40759849 | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.921 | 0 |
| 42528600 | Ganglioside Ab panel - Serum | LOINC | TRUE |  | 0.920 | 0 |
| 3016836 | Blood group antibody screen [Presence] in Serum or Plasma by Prewarmed | LOINC | TRUE |  | 0.920 | 0 |
| 3047184 | DNA double strand IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.919 | 114,160 |
| 3042891 | Cardiolipin IgM Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.919 | 5,140 |
| 3015171 | Extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 12,570 |
| 3009118 | Cardiolipin IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [APL'U] | 0.919 | 223,440 |
| 3016587 | Treponema sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.919 | 23,850 |
| 3046839 | Endomysium IgA Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.918 | 8,420 |
| 3022930 | Smith extractable nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.916 | 1,090 |
| 3014734 | DNA double strand Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.916 | 0 |
| 646932 | Endomysium IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 3004772 | Treponema pallidum Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.915 | 518,360 |
| 3013573 | Cardiolipin IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.914 | 2,500 |
| 3006219 | Thyroglobulin IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.914 | 0 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.914 | 7,420 |
| 3018358 | Nuclear Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.914 | 0 |
| 3008953 | Blood group antibody screen [Presence] in Serum or Plasma by Warm absorption | LOINC | TRUE |  | 0.913 | 0 |
| 3046011 | Blood group antibody screen [Presence] in Serum or Plasma by Saline method | LOINC | TRUE |  | 0.913 | 0 |
| 3014715 | Blood group antibody screen [Presence] in Serum or Plasma by Elution | LOINC | TRUE |  | 0.912 | 1,610 |
| 40760151 | Treponema pallidum Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.912 | 0 |
| 646536 | Toxoplasma gondii IgM Ab [Presence] in Serum by Immunoblot | LOINC | FALSE |  | 0.912 | 0 |
| 3053270 | Smooth muscle IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 3,120 |
| 647715 | Toxoplasma gondii Ab [Measurement] in Serum | LOINC | FALSE |  | 0.912 | 0 |
| 3034740 | Histone H2a+H2b Ab [Presence] in Serum | LOINC | TRUE |  | 0.912 | 0 |
| 3026652 | Mitochondria Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.911 | 93,950 |
| 3046159 | Cardiolipin IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.911 | 4,430 |
| 3001263 | Smith extractable nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.911 | 71,910 |
| 3023452 | Smith extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.911 | 0 |
| 1616967 | Treponema pallidum IgG Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.910 | 0 |
| 1175556 | inFLIXimab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.909 | 2,490 |
| 3014431 | Cardiolipin Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 10,040 |
| 44816722 | Toxoplasma gondii IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.908 | 0 |
| 40765951 | Desmoglein 3 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.908 | 0 |
| 649009 | Nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 3046942 | Desmoglein 1 and Desmoglein 3 Ab panel [Units/volume] - Serum | LOINC | TRUE |  | 0.907 | 0 |
| 3030077 | Nuclear Ab [Titer] in Serum by Hep2 substrate | LOINC | TRUE | 1 | 0.907 | 211,240 |
| 645401 | Endomysium IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 3036563 | Toxoplasma gondii Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.906 | 0 |
| 3045488 | Treponema pallidum Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.906 | 0 |
| 1091389 | Endomysium IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.906 | 0 |
| 36306063 | Golimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.905 | 0 |
| 3005011 | Chlamydia sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.904 | 0 |
| 36305882 | Vedolizumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.901 | 2,510 |
| 3964735 | Blood group antibody screen [Presence] in Blood from Newborn | LOINC | TRUE |  | 0.901 | 0 |
| 40765950 | Desmoglein 1 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.901 | 0 |
| 3035973 | Thyroperoxidase IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.900 | 17,990 |
| 649298 | Toxoplasma gondii IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.900 | 0 |
| 3051935 | DNA double strand Ab [Units/volume] in Serum by Farr method | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 20,430 |
| 3004616 | Nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.899 | 7,356,980 |
| 40766272 | Smith extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.899 | 0 |
| 40771890 | Blood group antibody screen [Presence] in Cord blood | LOINC | TRUE |  | 0.899 | 1,410 |
| 1617505 | Treponema pallidum IgM Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.898 | 0 |
| 3003927 | Nuclear Ab [Titer] in Synovial fluid | LOINC | TRUE | 1 | 0.898 | 0 |
| 3005475 | Toxoplasma gondii Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.898 | 2,610 |
| 649388 | Endomysium Ab [Measurement] in Serum | LOINC | FALSE |  | 0.897 | 0 |
| 3007916 | DNA double strand Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.897 | 99,720 |
| 648568 | Histone Ab [Measurement] in Serum | LOINC | FALSE |  | 0.896 | 0 |
| 3003717 | DNA single strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.896 | 33,100 |
| 3001219 | Smith extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.895 | 3,270 |
| 646093 | Mitochondria Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 646891 | Cardiolipin Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3011198 | Toxoplasma gondii IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.892 | 0 |
| 3018680 | Endomysium Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.892 | 0 |
| 3031798 | Histone IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.892 | 0 |
| 36304805 | Adalimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3011617 | Mitochondria Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 11,440 |
| 3003721 | Smooth muscle Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.890 | 18,430 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.889 | 10,082,680 |
| 3017915 | Endomysium Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.888 | 12,760 |
| 3050002 | Nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.888 | 242,680 |
| 3037405 | Ganglioside GM1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.887 | 0 |
| 3020326 | Toxoplasma gondii Ab [Titer] in Serum by Hemagglutination | LOINC | TRUE | 1 | 0.887 | 0 |
| 3037402 | Toxoplasma gondii Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.886 | 0 |
| 645783 | Treponema pallidum Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.886 | 0 |
| 40766088 | Smooth muscle Ab [Titer] in Body fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.886 | 0 |
| 648243 | Thyroglobulin Ab [Measurement] in Serum | LOINC | FALSE |  | 0.885 | 0 |
| 3005932 | Smooth muscle Ab [Presence] in Serum | LOINC | TRUE |  | 0.885 | 190,210 |
| 3018904 | Nuclear Ab [Titer] in Pleural fluid | LOINC | TRUE | 1 | 0.883 | 0 |
| 3021583 | Cardiolipin Ab [Presence] in Serum | LOINC | TRUE |  | 0.883 | 14,030 |
| 647462 | Phospholipid Ab [Measurement] in Serum | LOINC | FALSE |  | 0.883 | 0 |
| 3037889 | Nuclear Ab.histone reactive [Presence] in Serum | LOINC | TRUE |  | 0.883 | 0 |
| 1617619 | Treponema pallidum Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.882 | 0 |
| 3010487 | Treponema pallidum Ab [Units/volume] in Serum by Latex agglutination | LOINC | TRUE | 10*3.[arb'U]/L | 0.882 | 0 |
| 3022503 | Toxoplasma gondii IgA+IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.881 | 2,990 |
| 3047007 | Chlamydophila sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 0 |
| 3018517 | Mitochondria Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 190,160 |
| 646401 | Chlamydia sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.880 | 0 |
| 40766091 | Thyroglobulin Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.879 | 0 |
| 648544 | Smooth muscle Ab [Measurement] in Serum | LOINC | FALSE |  | 0.878 | 0 |
| 3042689 | Endomysium IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 1,660 |
| 3010791 | Endomysium Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 9,650 |
| 3011986 | Ganglioside GD1b Ab [Presence] in Serum | LOINC | TRUE |  | 0.874 | 0 |
| 3042696 | Ganglioside GD1a Ab [Presence] in Serum | LOINC | TRUE |  | 0.874 | 0 |
| 645568 | Cardiolipin IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.874 | 0 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.874 | 21,201,480 |
| 43055457 | inFLIXimab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.873 | 8,210 |
| 3011436 | Histone Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 68,630 |
| 36304617 | Golimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.873 | 0 |
| 3019603 | Treponema pallidum Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.872 | 0 |
| 3043792 | Cardiolipin Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.872 | 2,320 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.872 | 10,020 |
| 3034927 | Smooth muscle Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.871 | 0 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.870 | 0 |
| 3031056 | Ganglioside GM1 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.869 | 0 |
| 3042919 | Ganglioside GM1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 0 |
| 36305075 | Vedolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.868 | 2,500 |
| 3039425 | Mitochondria M2 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.867 | 0 |
| 3001322 | Phospholipid Ab [Units/volume] in Serum | LOINC | TRUE | [GPL'U] | 0.866 | 2,660 |
| 649422 | Adalimumab Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.865 | 0 |
| 3025390 | Chlamydia trachomatis Ab [Presence] in Serum | LOINC | TRUE |  | 0.864 | 1,300 |
| 42528599 | Ganglioside Ab panel - Serum by Immunoblot | LOINC | TRUE |  | 0.864 | 0 |
| 3038509 | Ganglioside IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.864 | 0 |
| 3019530 | Chlamydia sp IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.864 | 0 |
| 3044375 | Ganglioside GM1 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.863 | 0 |
| 645324 | Treponema pallidum Ab [Measurement] in Serum | LOINC | FALSE |  | 0.862 | 0 |
| 40766017 | Mitochondria M5 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.861 | 0 |
| 3044983 | Ganglioside GM1 IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.859 | 0 |
| 3037623 | Mitochondria Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.859 | 0 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.857 | 3,715,640 |
| 3025569 | Chlamydia sp IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.857 | 0 |
| 40760525 | Mitochondria Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.857 | 0 |
| 3004596 | Chlamydia sp IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.856 | 0 |
| 3017234 | Chlamydia sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.856 | 0 |
| 3023296 | Striated muscle Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.856 | 17,270 |
| 1175553 | Vedolizumab and Vedolizumab Ab panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.855 | 0 |
| 40759751 | Mitochondria M2 IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.855 | 0 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.847 | 14,130 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.847 | 39,235,080 |
| 46235544 | Chlamydia sp Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.847 | 0 |
| 37161076 | Golimumab mass concentration in serum | SNOMED | TRUE |  | 0.845 | 0 |
| 3007766 | Cardiolipin IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.845 | 10,590 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.844 | 0 |
| 3021751 | Phospholipid IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.843 | 0 |
| 1175847 | Vedolizumab [Mass/volume] in Serum or Plasma by LC/MS/MS --trough | LOINC | TRUE | mg/L | 0.841 | 0 |
| 36304486 | inFLIXimab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.840 | 0 |
| 40766090 | Smooth muscle Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.840 | 0 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.835 | 827,210 |
| 3033231 | Phosphatidylcholine Ab [Presence] in Serum | LOINC | TRUE |  | 0.835 | 0 |
| 37160342 | Infliximab mass concentration in serum | SNOMED | TRUE |  | 0.834 | 0 |
| 3009831 | Phospholipid Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.834 | 0 |
| 3025789 | Phospholipid IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.832 | 0 |
| 37166968 | Adalimumab mass concentration in serum | SNOMED | TRUE |  | 0.829 | 0 |
| 1617227 | Adalimumab [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.828 | 0 |
| 36305253 | inFLIXimab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.822 | 0 |
| 46284871 | Measurement of desmoglein 1 antibody in serum specimen | SNOMED | TRUE |  | 0.816 | 1,050 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.813 | 211,150 |
| 37172808 | Infliximab antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.812 | 0 |
| 37173280 | Desmoglein 1 antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.812 | 0 |
| 36304315 | Certolizumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.810 | 0 |
| 3003920 | Phosphatidylcholine IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.804 | 1,040 |
| 46284872 | Measurement of desmoglein 3 antibody in serum specimen | SNOMED | TRUE |  | 0.804 | 1,140 |
| 3029452 | Phosphatidate Ab [Presence] in Serum | LOINC | TRUE |  | 0.801 | 0 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.797 | 754,820 |
| 3000984 | Phospholipid [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.796 | 2,810 |
| 37163729 | Vedolizamab mass concentration in serum | SNOMED | TRUE |  | 0.796 | 0 |
| 646776 | Phospholipid IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.795 | 0 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.785 | 0 |
| 36305036 | Ustekinumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.778 | 0 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.770 | 15,200 |
| 3041414 | Tissue transglutaminase Ab [Presence] in Serum | LOINC | TRUE |  | 0.752 | 9,020 |
| 3043889 | HLA Ab in Serum | LOINC | TRUE | % | 0.752 | 35,540 |
| 3037225 | Intercellular substance Ab [Presence] in Serum | LOINC | TRUE |  | 0.734 | 13,030 |
| 3046961 | Epidermis Ab [Presence] in Serum | LOINC | TRUE |  | 0.728 | 0 |
| 3004861 | Intercellular substance Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.727 | 1,130 |
| 3030555 | Tissue transglutaminase IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.727 | 72,570 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.724 | 10,660 |
| 3021171 | Epidermis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.716 | 0 |
| 3041421 | Tissue transglutaminase IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.716 | 20,350 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3189 | b-vrab-o |  |  | 638 | 316 | 100% | name | 100 |  |  |  | NEG 89% |  | Veriryhmävasta-aineet, seulonta (kval); Punasoluvasta-aineet, seulonta (kval) | Blood | Qualitative test (also semi-quantitative) | Blood group antibody screen [Presence] in Blood |
| 3190 | li-tpha |  |  | 535 | 518 | 98% | name | 100 |  |  | N[66] | NEG 50%, BELOW 41% | Li-Treponema pallidum, hemagglutinaatio |  | Cerebrospinal fluid |  | Treponema pallidum Ab [Titer] in Cerebral spinal fluid by Hemagglutination |
| 3191 | p-kardabg | gpl | gpl | 1101 | 954 | 10% | name+unit+values | 6.99 | [1, 1, 2, 2, 2, 3, 5, 8, 12] |  | N[12];A[110] |  | P -Kardiolipiini, IgG-vasta-aineet |  | Plasma |  | Cardiolipin IgG Ab [Units/volume] in Serum or Plasma |
| 3192 | p-kardabg | u/ml | u/ml | 4631 | 3607 | 42% | name+unit+values | 0 | [1, 1, 1, 2, 2, 3, 4, 6, 14] | AF[,10] AM[,10] MF[,10] MM[,10] | N[1919];A[258];H[297] |  | P -Kardiolipiini, IgG-vasta-aineet |  | Plasma |  | Cardiolipin IgG Ab [Units/volume] in Serum or Plasma |
| 3193 | p-kardabg |  |  | 5411 | 4614 | 49% | name+values | 95.38 | [1, 1, 2, 2, 3, 5, 6, 9, 18] | AF[,10] AM[,10] MF[,10] MM[,10] | N[1712];A[62];H[48] | ABOVE 1%, BELOW 90% | P -Kardiolipiini, IgG-vasta-aineet |  | Plasma |  | Cardiolipin IgG Ab [Units/volume] in Serum or Plasma |
| 3194 | p-kardabm | mpl | mpl | 1111 | 943 | 57% | name+unit+values | 5.04 | [1, 2, 2, 3, 3, 5, 7, 13, 20] |  | N[16];A[151] |  | P -Kardiolipiini, IgM-vasta-aineet |  | Plasma |  | Cardiolipin IgM Ab [Units/volume] in Serum or Plasma |
| 3195 | p-kardabm |  |  | 796 | 722 | 41% | name+values | 90.58 | [1, 1, 2, 2, 2, 3, 4, 7, 26] | AF[,10] AM[,10] | N[93];A[13] | BELOW 87% | P -Kardiolipiini, IgM-vasta-aineet |  | Plasma |  | Cardiolipin IgM Ab [Units/volume] in Serum or Plasma |
| 3196 | p-plab |  |  | 1501 | 1185 | 100% | name | 100 |  |  | N[30];A[6] |  | P -Fosfolipidi, vasta-aineet |  | Plasma |  | Phospholipid Ab in Serum or Plasma |
| 3197 | p-punasoluvasta-aineet |  |  | 23736 | 13028 | 100% | name | 100 |  |  | N[5579] | POS 4%, NEG 96% |  |  | Plasma |  | Blood group antibody screen [Presence] in Serum or Plasma |
| 3198 | s-adaliab |  |  | 2255 | 1311 | 89% | name | 99.42 |  | AM[,12] | N[283];A[46];H[21] | ABOVE 3%, BELOW 42% | S -Adalimumabi, vasta-aineet |  | Serum |  | Adalimumab Ab [Units/volume] in Serum |
| 3199 | s-ana | titre | titre | 23310 | 17027 | 26% | name+unit+values | 1.56 | [80, 160, 160, 320, 320, 320, 400, 1280, 1280] | AF[0,320] AM[0,320] MF[,320] MM[,320] | N[4373];A[4463];H[2121] |  | S -Tuma, vasta-aineet |  | Serum |  | Nuclear Ab [Titer] in Serum |
| 3200 | s-ana |  |  | 67305 | 52544 | 74% | name | 100 |  | AF[0,320] AM[0,320] MF[,320] MM[,320] | N[19249];A[704];H[139] | POS 2%, NEG 22%, ABOVE <1%, BELOW 67% | S -Tuma, vasta-aineet |  | Serum |  | Nuclear Ab [Titer] in Serum |
| 3201 | s-chlaab |  |  | 981 | 627 | 100% | name | 100 |  |  | N[50] |  | S -Chlamydia, vasta-aineet |  | Serum |  | Chlamydia sp Ab in Serum |
| 3202 | s-dna,natiivi,vasta-aineet | kiu/l | kiu/l | 555 | 399 | 50% | name+unit+values | 0 | [0.6, 0.8, 1.1, 1.3, 1.6, 2.1, 3.4, 7.2, 21] |  | A[91] |  |  |  | Serum |  | DNA double strand Ab [Units/volume] in Serum |
| 3203 | s-dna,natiivi,vasta-aineet |  |  | 531 | 461 | 48% | name | 100 |  | AF[,10] AM[,10] | N[91] | BELOW 21% |  |  | Serum |  | DNA double strand Ab [Units/volume] in Serum |
| 3204 | s-dnanab | iu/ml | iu/ml | 3586 | 1648 | 13% | name+unit+values | 0 | [1, 2, 3, 6, 11, 16, 22, 34, 62] | AF[,10] AM[,10] | N[139];A[1535];H[319] |  | S -DNA, natiivi, vasta-aineet |  | Serum |  | DNA double strand Ab [Units/volume] in Serum |
| 3205 | s-dnanab | kiu/l | kiu/l | 1415 | 858 | 5% | name+unit+values | 0 | [0.7, 0.9, 1.1, 1.4, 1.8, 2.9, 4.7, 12, 31] | AF[0,10] AM[0,10] MF[0,10] | N[340];A[230];H[76] |  | S -DNA, natiivi, vasta-aineet |  | Serum |  | DNA double strand Ab [Units/volume] in Serum |
| 3206 | s-dnanab | u/ml | u/ml | 2081 | 1456 | 8% | name+unit+values | 0 | [1, 1, 1, 1, 2, 2, 3, 7, 17] | AF[,10] AM[,10] | N[28];A[265];H[57] |  | S -DNA, natiivi, vasta-aineet |  | Serum |  | DNA double strand Ab [Units/volume] in Serum |
| 3207 | s-dnanab |  |  | 19993 | 14426 | 74% | name+values | 97.56 | [1, 1.9, 3, 6, 13, 19, 29, 43, 63] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[4504];A[285];H[20] | NEG <1%, ABOVE <1%, BELOW 46% | S -DNA, natiivi, vasta-aineet |  | Serum |  | DNA double strand Ab [Units/volume] in Serum |
| 3208 | s-dsg1ab |  |  | 1391 | 1055 | 91% | name | 100 |  | AF[,14] AM[,14] | N[322];A[42];H[18] | NEG 4%, ABOVE 3%, BELOW 88% | S -Desmogleiini 1, vasta-aineet |  | Serum |  | Desmoglein 1 Ab [Units/volume] in Serum |
| 3209 | s-dsg3ab |  |  | 1280 | 999 | 84% | name | 100 |  | AF[,7] AM[,7] | N[306];A[23];H[11] | NEG 5%, ABOVE 1%, BELOW 89% | S -Desmogleiini 3, vasta-aineet |  | Serum |  | Desmoglein 3 Ab [Units/volume] in Serum |
| 3210 | s-dsgab |  |  | 1548 | 1090 | 100% | name | 100 |  |  | N[202] |  | S -Desmogleiini, vasta-aineet |  | Serum |  | Desmoglein Ab in Serum |
| 3211 | s-ema |  |  | 2307 | 1990 | 100% | name | 100 |  |  | N[341];A[100] | NEG <1%, BELOW <1% | S -Endomysium, vasta-aineet |  | Serum |  | Endomysium Ab in Serum |
| 3212 | s-emaba | titre | titre | 1044 | 832 | 4% | name+unit+values | 8.62 | [10, 10, 20, 40, 50, 80, 160, 200, 640] | AF[0,10] AM[0,5] MF[,5] | N[35];A[422];H[234] |  | S -Endomysium, IgA-vasta-aineet |  | Serum |  | Endomysium IgA Ab [Titer] in Serum |
| 3213 | s-emaba |  |  | 26851 | 23953 | 96% | name+values | 99.42 | [10, 10, 40, 40, 50, 160, 160, 250, 640] | AF[0,5] AM[0,5] MF[0,5] MM[,5] | N[4322];A[108];H[24] | POS <1%, NEG 33%, ABOVE <1%, BELOW 62% | S -Endomysium, IgA-vasta-aineet |  | Serum |  | Endomysium IgA Ab [Titer] in Serum |
| 3214 | s-emabg |  |  | 4771 | 4313 | 100% | name | 100 |  | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[1286];A[8] | POS <1%, NEG 35%, BELOW 23% | S -Endomysium, IgG-vasta-aineet |  | Serum |  | Endomysium IgG Ab in Serum |
| 3215 | s-endomysium,igavasta-aineet |  |  | 1285 | 1263 | 97% | name | 100 |  | AF[0,9.9] AM[0,10] | N[606] | NEG 48%, BELOW 33% |  |  | Serum |  | Endomysium IgA Ab in Serum |
| 3216 | s-gangab |  |  | 574 | 528 | 100% | name | 100 |  |  | N[89] |  | S -Gangliosidi, vasta-aineet |  | Serum |  | Ganglioside Ab in Serum |
| 3217 | s-golimab |  |  | 723 | 439 | 95% | name | 100 |  |  | N[98];A[14] | POS <1%, NEG 11%, BELOW 77% | S -Golimumabi, vasta-aineet |  | Serum |  | Golimumab Ab [Units/volume] in Serum |
| 3218 | s-histab |  |  | 1023 | 943 | 96% | name | 100 |  |  | N[43];A[18] | POS 6%, NEG 83%, BELOW 4% | S -Histoni, vasta-aineet |  | Serum |  | Histone Ab [Presence] in Serum |
| 3219 | s-infliab |  |  | 4601 | 1664 | 91% | name | 100 |  | AF[,12] AM[,12] MF[,12] MM[,12] | N[792];A[58];H[11] | ABOVE <1%, BELOW 28% | S -Infliksimabi, vasta-aineet |  | Serum |  | Infliximab Ab [Units/volume] in Serum |
| 3220 | s-kardab | titre | titre | 1806 | 298 | 10% | name+unit+values | 0 | [1, 1, 2, 2, 4, 4, 8, 16, 32] | AF[,1] AM[,1] | N[244];A[613];H[672] |  | S -Kardiolipiini, vasta-aineet |  | Serum |  | Cardiolipin Ab [Titer] in Serum |
| 3221 | s-kardab |  |  | 15518 | 7535 | 90% | name | 99.41 |  | AF[,1] AM[,1] MF[,1] MM[,1] | N[4266];A[23];H[17] | NEG 5%, ABOVE <1%, BELOW 52% | S -Kardiolipiini, vasta-aineet |  | Serum |  | Cardiolipin Ab [Titer] in Serum |
| 3222 | s-kardabg |  |  | 1599 | 1429 | 84% | name+values | 95 | [1, 2, 2, 4, 7, 8, 9, 11, 25] | AF[0,10] AM[0,10] | N[12];A[16] | BELOW 79% | S -Kardiolipiini, IgG-vasta-aineet |  | Serum |  | Cardiolipin IgG Ab [Units/volume] in Serum |
| 3223 | s-kardabm |  |  | 1671 | 1528 | 82% | name | 96.53 |  | AF[0,41] AM[0,41] | N[15];A[31] | BELOW 81% | S -Kardiolipiini, IgM-vasta-aineet |  | Serum |  | Cardiolipin IgM Ab [Units/volume] in Serum |
| 3224 | s-kudos,vasta-aineet |  |  | 564 | 538 | 100% | name | 100 |  |  | N[111] |  |  |  | Serum |  | Tissue Ab in Serum |
| 3225 | s-mitoab | titre | titre | 619 | 431 | 4% | name+unit+values | 4.36 | [50, 160, 200, 200, 320, 640, 1280, 1280, 2560] | AF[0,40] AM[0,40] | N[26];A[380];H[141] |  | S -Mitokondria, vasta-aineet |  | Serum |  | Mitochondrial Ab [Titer] in Serum |
| 3226 | s-mitoab |  |  | 16569 | 13337 | 96% | name+values | 99.51 | [160, 160, 320, 640, 1280, 1280, 1280, 2560, 2560] | AF[0,50] AM[,50] MF[,50] MM[,50] | N[4487];A[93];H[24] | POS <1%, NEG 27%, ABOVE <1%, BELOW 67% | S -Mitokondria, vasta-aineet |  | Serum |  | Mitochondrial Ab [Titer] in Serum |
| 3227 | s-plab |  |  | 4209 | 3349 | 100% | name | 100 |  |  | N[963] |  | S -Fosfolipidi, vasta-aineet |  | Serum |  | Phospholipid Ab in Serum |
| 3228 | s-siliab | titre | titre | 1781 | 1506 | 10% | name+unit+values | 0.39 | [40, 40, 40, 50, 80, 80, 80, 160, 250] | AF[0,80] AM[0,80] MF[,50] MM[,50] | N[175];A[599];H[162] |  | S -Sileälihas, vasta-aineet |  | Serum |  | Smooth muscle Ab [Titer] in Serum |
| 3229 | s-siliab |  |  | 16323 | 13119 | 90% | name+values | 99.19 | [40, 40, 40, 50, 80, 80, 160, 160, 320] | AF[0,50] AM[,50] MF[,50] MM[,50] | N[4386];A[120];H[14] | POS <1%, NEG 28%, BELOW 67% | S -Sileälihas, vasta-aineet |  | Serum |  | Smooth muscle Ab [Titer] in Serum |
| 3230 | s-sm(smith),vasta-aineet |  |  | 926 | 796 | 94% | name | 100 |  |  | N[111] | BELOW 30% |  |  | Serum |  | Smith extractable nuclear Ab in Serum |
| 3231 | s-smab | u/ml | u/ml | 1694 | 1218 | 9% | name+unit+values | 0.12 | [1, 1, 1, 1.5, 2, 2, 2.2, 3, 11] | AF[,7] AM[0,7] | N[178];A[176];H[37] |  | S -Sm (Smith), vasta-aineet |  | Serum |  | Smith extractable nuclear Ab [Units/volume] in Serum |
| 3232 | s-smab |  |  | 16315 | 13174 | 91% | name+values | 96.45 | [1, 1, 1.2, 1.4, 1.7, 2, 2, 2.8, 4] | AF[,7] AM[,7] MF[,7] MM[,7] | N[4079];A[43] | NEG <1%, ABOVE <1%, BELOW 42% | S -Sm (Smith), vasta-aineet |  | Serum |  | Smith extractable nuclear Ab [Units/volume] in Serum |
| 3233 | s-toxoab |  |  | 7714 | 6022 | 100% | name | 100 |  |  | N[1537] | NEG <1% | S -Toxoplasma, vasta-aineet |  | Serum |  | Toxoplasma gondii Ab in Serum |
| 3234 | s-toxoaba |  |  | 2120 | 1815 | 100% | name | 100 |  |  | N[1331] |  | S -Toxoplasma, IgA-vasta-aineet |  | Serum |  | Toxoplasma gondii IgA Ab in Serum |
| 3235 | s-toxoabg | iu/ml | iu/ml | 895 | 791 | 12% | name+unit+values | 0 | [3.6, 5.2, 7.4, 10, 13, 17, 25, 34, 56] |  | N[205];A[115] |  | S -Toxoplasma, IgG-vasta-aineet |  | Serum |  | Toxoplasma gondii IgG Ab [Units/volume] in Serum |
| 3236 | s-toxoabg |  |  | 6512 | 5170 | 88% | name+values | 98.71 | [3.1, 4.2, 6, 9.1, 10.5, 13.9, 23, 35.7, 69] | AF[,1.6] | N[1477];A[53] | POS 2%, NEG 29%, ABOVE <1%, BELOW 64% | S -Toxoplasma, IgG-vasta-aineet |  | Serum |  | Toxoplasma gondii IgG Ab [Units/volume] in Serum |
| 3237 | s-toxoabm |  |  | 7096 | 5733 | 100% | name | 100 |  |  | N[1523];A[22] | POS <1%, NEG 97% | S -Toxoplasma, IgM-vasta-aineet |  | Serum |  | Toxoplasma gondii IgM Ab [Presence] in Serum |
| 3238 | s-tpha | titre | titre | 1797 | 333 | 15% | name+unit+values | 0 | [160, 160, 320, 640, 640, 1280, 3200, 3200, 6400] | AF[,80] AM[,80] | N[89];A[785];H[840] |  | S -Treponema pallidum, hemagglutinaatio |  | Serum |  | Treponema pallidum Ab [Titer] in Serum by Hemagglutination |
| 3239 | s-tpha |  |  | 10349 | 6232 | 85% | name | 99.68 |  | AF[,80] AM[,80] | N[1572];A[73];H[13] | NEG 5%, ABOVE <1%, BELOW 31% | S -Treponema pallidum, hemagglutinaatio |  | Serum |  | Treponema pallidum Ab [Titer] in Serum by Hemagglutination |
| 3240 | s-treponemapallidum,vasta-aineet |  |  | 7185 | 5733 | 100% | name | 100 |  |  | N[160];A[39] | POS <1%, NEG 77% |  |  | Serum |  | Treponema pallidum Ab [Presence] in Serum |
| 3241 | s-trpaab |  |  | 105263 | 55438 | 100% | name | 99.99 |  | AF[,0.9] AM[,0.9] | N[15522];A[801];H[9] | POS 1%, NEG 91%, BELOW 4% | S -Treponema pallidum, vasta-aineet |  | Serum |  | Treponema pallidum Ab [Presence] in Serum |
| 3242 | s-tuma,vasta-aineet |  |  | 2000 | 1848 | 82% | name | 100 |  | AF[0,320] AM[0,320] | N[610];A[36] | POS 1%, NEG 8%, BELOW 25% |  |  | Serum |  | Nuclear Ab [Titer] in Serum |
| 3243 | s-tyglab | iu/ml | iu/ml | 1921 | 628 | 17% | name+unit+values | 16.14 | [13, 14, 15, 16, 19, 25, 40, 76, 215] | AF[0,40] AM[0,40] | N[196];A[356];H[119] |  | S -Tyreoglobuliini, vasta-aineet |  | Serum |  | Thyroglobulin Ab [Units/volume] in Serum or Plasma |
| 3244 | s-tyglab | u/ml | u/ml | 1098 | 538 | 10% | name+unit+values | 0 | [1.5, 2, 3, 5.5, 12.5, 22.1, 36, 78, 160] | AF[,4.5] AM[,4.5] | N[260];A[330];H[282] |  | S -Tyreoglobuliini, vasta-aineet |  | Serum |  | Thyroglobulin Ab [Units/volume] in Serum or Plasma |
| 3245 | s-tyglab |  |  | 8015 | 2918 | 73% | name+values | 97.94 | [12, 13, 14, 16, 19, 37.7, 84, 150, 340] | AF[0,4.5] AM[0,4.5] MF[,4.5] | N[2821];A[52];H[44] | NEG 3%, ABOVE <1%, BELOW 92% | S -Tyreoglobuliini, vasta-aineet |  | Serum |  | Thyroglobulin Ab [Units/volume] in Serum or Plasma |
| 3246 | s-tyreoglobuliini,vasta-aineet |  |  | 612 | 282 | 63% | name | 100 |  | AF[0,40] AM[,4.5] | N[81] | BELOW 70% |  |  | Serum |  | Thyroglobulin Ab [Units/volume] in Serum or Plasma |
| 3247 | s-vedolab |  |  | 1807 | 578 | 100% | name | 100 |  | AF[,4] AM[,4] MF[,4] MM[,4] | N[740];A[6] | BELOW 4% | S -Vedolitsumabi, vasta-aineet |  | Serum |  | Vedolizumab Ab in Serum or Plasma |
| 3248 | treponemapallidum,vasta-aineet |  |  | 1599 | 1284 | 100% | name | 100 |  |  | N[203] | NEG 93% |  |  |  |  | Treponema pallidum Ab [Presence] in Serum |
| 3249 | trpaab |  |  | 5538 | 3825 | 100% | name | 100 |  |  |  | POS <1%, NEG 99% |  | Treponema pallidum, vasta-aineet |  |  | Treponema pallidum Ab [Presence] in Serum |
| 3250 | u-punasolutstix |  |  | 1518 | 1013 | 100% | name+values | 93.81 | [1, 2, 2, 2, 2, 3, 3, 3, 3] |  | N[1058] | POS 39%, NEG 28% |  |  | Urine |  | Erythrocytes [Presence] in Urine by Test strip |

