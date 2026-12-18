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
Here is group 1068.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 483,290 |
| 3010726 | Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 38,510 |
| 3005719 | IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,866,830 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 14,130 |
| 3018204 | Influenza virus A Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 30,730 |
| 3013622 | Influenza virus B Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 11,600 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 1.000 | 0 |
| 3044938 | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 704,380 |
| 3032731 | Influenza virus A H3 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 97,640 |
| 3038288 | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 706,020 |
| 3014326 | Insulin-like growth factor-I [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 17,620 |
| 3010464 | Parainfluenza virus 1 Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 113,860 |
| 3021578 | Parainfluenza virus 2 Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 113,860 |
| 3005880 | Parainfluenza virus 3 Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 113,860 |
| 3044254 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 666,060 |
| 3027300 | Silver Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 214,120 |
| 3005156 | Respiratory syncytial virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.984 | 59,790 |
| 646127 | Influenza virus B RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 3019083 | Insulin-like growth factor [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.978 | 3,940 |
| 43055457 | inFLIXimab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.978 | 8,210 |
| 645291 | Influenza virus A H3 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.975 | 0 |
| 1988089 | Influenza virus A N1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 0 |
| 40765199 | Influenza virus A+B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 54,600 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 13,580 |
| 1091113 | Influenza virus B RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 648689 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.970 | 0 |
| 647158 | Influenza virus A RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.970 | 0 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.969 | 143,900 |
| 40763592 | Influenza virus A H1+H3+B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 0 |
| 37021392 | Influenza virus A H3 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 3030001 | Influenza virus A+B Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.966 | 0 |
| 37021152 | Respiratory syncytial virus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 1,529,540 |
| 3000108 | Respiratory syncytial virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 59,780 |
| 3030120 | Influenza virus A H1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 96,550 |
| 1091042 | Respiratory syncytial virus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 36203323 | Respiratory syncytial virus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 263,600 |
| 40761091 | Influenza virus A H2 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.961 | 0 |
| 3964727 | Influenza virus A H3 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.961 | 0 |
| 37021252 | Influenza virus B RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 10,706,190 |
| 36203322 | Influenza virus B RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 181,810 |
| 1176171 | Respiratory syncytial virus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 36305253 | inFLIXimab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.956 | 0 |
| 3035633 | Horse hair+Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 8,200 |
| 648276 | Silver Birch IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.954 | 0 |
| 1091443 | Influenza virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.952 | 15,420 |
| 36203321 | Influenza virus A RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 191,140 |
| 3000425 | Parainfluenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.951 | 0 |
| 1259753 | Influenza A H3N2V RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 0 |
| 3019247 | Parainfluenza virus 1 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.951 | 1,100 |
| 3003740 | Influenza virus B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.951 | 165,960 |
| 3036107 | Influenza virus A H5 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3047713 | Influenza virus A cDNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 102,220 |
| 40759832 | Dog dander+Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 3965617 | Respiratory syncytial virus A RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 36660307 | Influenza virus A H3 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3032788 | Influenza virus A H9 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 3030134 | Influenza virus B RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.947 | 392,430 |
| 3009449 | Parainfluenza virus 3 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.947 | 0 |
| 1092044 | Influenza virus A RNA [Presence] in Specimen | LOINC | TRUE |  | 0.947 | 0 |
| 3027146 | Parainfluenza virus 1+2+3 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.946 | 0 |
| 3040533 | Influenza virus B Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 40760888 | Immunoglobulin light chains.free panel - Serum | LOINC | TRUE |  | 0.944 | 39,850 |
| 1091048 | Respiratory syncytial virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 36304919 | Influenza virus B RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3026121 | Parainfluenza virus 2 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.941 | 0 |
| 36304449 | IgA, IgA1 and IgA2 panel - Serum or Plasma | LOINC | TRUE |  | 0.938 | 0 |
| 40759577 | Horse dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.938 | 0 |
| 3000568 | House dust AP IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.937 | 0 |
| 1091221 | Influenza virus B RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 46235759 | Influenza virus B RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.936 | 205,840 |
| 3041479 | Influenza virus A Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE | 10*3.[arb'U]/L | 0.936 | 0 |
| 3002523 | Influenza virus A Ag [Presence] in Specimen | LOINC | TRUE |  | 0.935 | 48,790 |
| 3013273 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.935 | 397,450 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.935 | 554,860 |
| 1617384 | Influenza virus types A and B and subtypes RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 3044700 | Influenza virus B Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.933 | 0 |
| 40765809 | Dog dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.932 | 0 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.931 | 0 |
| 3040612 | Horse dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.931 | 0 |
| 36304486 | inFLIXimab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.931 | 0 |
| 3022101 | Horse epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.930 | 8,380 |
| 3052427 | Insulin-like growth factor-I [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.929 | 4,600 |
| 3034683 | White Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.928 | 33,280 |
| 3035624 | Silver Birch IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 529,850 |
| 3027065 | Silver Birch IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3045315 | Influenza virus A Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.925 | 0 |
| 40759369 | Dog dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.923 | 0 |
| 40763479 | Parainfluenza virus 4 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.921 | 0 |
| 40763989 | Silver Birch IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 1091698 | Immunoglobulin light chains.free panel - Serum or Plasma | LOINC | TRUE |  | 0.918 | 0 |
| 3011980 | Influenza virus C Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.918 | 0 |
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.917 | 487,440 |
| 40764094 | Dog dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.915 | 0 |
| 3035562 | Horse serum proteins IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 0 |
| 3028593 | House dust Hausstaub IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.914 | 0 |
| 3966310 | Neurofilament light chain [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.913 | 0 |
| 3043038 | Influenza virus B Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.912 | 0 |
| 36305893 | Parainfluenza virus 3 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.911 | 0 |
| 37020181 | Influenza virus types A and B panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3000500 | Influenza virus A Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.910 | 0 |
| 36304216 | Parainfluenza virus 1 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.910 | 0 |
| 3002853 | Influenza virus B Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 52,180 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.909 | 220,360 |
| 21493862 | Immunoglobulin light chains.free panel - Serum by Nephelometry | LOINC | TRUE |  | 0.907 | 0 |
| 1092430 | Influenza virus A H1 RNA [Presence] in Specimen | LOINC | TRUE |  | 0.907 | 0 |
| 3009629 | Parainfluenza virus 1 Ag [Presence] in Throat | LOINC | TRUE |  | 0.906 | 0 |
| 3024891 | Influenza virus A+B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.905 | 1,801,930 |
| 3011688 | Influenza virus B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.905 | 34,030 |
| 40757371 | Influenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.905 | 0 |
| 3008790 | European house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 4,990 |
| 3011007 | Insulin-like growth factor-II [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.904 | 42,820 |
| 36304243 | Parainfluenza virus 2 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.904 | 0 |
| 3012099 | American house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.903 | 5,030 |
| 3002962 | Parainfluenza virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.903 | 1,360 |
| 46235426 | IgG [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.903 | 0 |
| 3005117 | Influenza virus A Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.903 | 26,830 |
| 3005199 | Silver Birch recombinant (rBet v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 0 |
| 3022602 | Parainfluenza virus 3 Ag [Presence] in Throat | LOINC | TRUE |  | 0.901 | 0 |
| 3018055 | Influenza virus B Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE | 1 | 0.900 | 0 |
| 1988587 | Horse hair+Horse dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.899 | 0 |
| 3016196 | Parainfluenza virus 2 Ag [Presence] in Throat | LOINC | TRUE |  | 0.898 | 0 |
| 649456 | Horse IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.898 | 0 |
| 40770412 | Parainfluenza virus 3 Ag [Presence] in Isolate by Immunofluorescence | LOINC | TRUE |  | 0.898 | 0 |
| 3000214 | Silver Birch recombinant (rBet v) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 2,700 |
| 3014146 | American house dust mite IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.897 | 0 |
| 3036900 | European house dust mite IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.897 | 10,340 |
| 3011777 | Horse meat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 0 |
| 3013704 | Influenza virus B Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.897 | 591,390 |
| 21494892 | Influenza virus types A and B and subtypes RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 3014947 | Horse Fly IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 3009640 | Influenza virus A Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE | 1 | 0.894 | 0 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 8,190 |
| 3008529 | Influenza virus B Ab [Titer] in Serum by Complement fixation --2nd specimen | LOINC | TRUE | 1 | 0.893 | 0 |
| 3025611 | Influenza virus A+B Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.893 | 0 |
| 3020426 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.893 | 59,180 |
| 3048627 | Influenza virus B [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.892 | 5,880 |
| 40758230 | Respiratory syncytial virus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.892 | 2,590 |
| 42528750 | Silver Birch recombinant (rBet v) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.892 | 0 |
| 3024218 | Fig IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.892 | 0 |
| 1989008 | Silver Birch IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.891 | 0 |
| 3030740 | Influenza virus B Ab [Titer] in Serum by Hemagglutination inhibition | LOINC | TRUE | 1 | 0.891 | 0 |
| 40770411 | Parainfluenza virus 2 Ag [Presence] in Isolate by Immunofluorescence | LOINC | TRUE |  | 0.890 | 0 |
| 3048504 | Influenza virus A and B RNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.890 | 33,810 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.889 | 3,940 |
| 36304096 | Influenza virus types A and B panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.889 | 0 |
| 3047276 | Influenza virus A Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.889 | 0 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.888 | 0 |
| 3048858 | Influenza virus A [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.887 | 5,980 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 44816755 | IgG.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.886 | 2,280 |
| 3018469 | Dog Fennel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 38,270 |
| 649237 | Dog IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.886 | 0 |
| 3008136 | Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 97,180 |
| 3005444 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.882 | 459,470 |
| 647581 | Insulin-like growth factor-I [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.881 | 0 |
| 36031555 | Immunoglobulin light chains.free panel - Urine | LOINC | TRUE |  | 0.880 | 0 |
| 3020874 | Milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.879 | 229,430 |
| 3028459 | Influenza virus A Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.879 | 19,620 |
| 3028026 | IgM [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.878 | 2,325,670 |
| 1092136 | Influenza virus B RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.878 | 0 |
| 40757372 | Influenza virus B Ag [Presence] in Isolate | LOINC | TRUE |  | 0.878 | 0 |
| 3042756 | Influenza virus B Ag [Presence] in Bronchial specimen by Immunofluorescence | LOINC | TRUE |  | 0.877 | 0 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.877 | 0 |
| 40758524 | Phospholipid IgA and IgG and IgM panel - Serum | LOINC | TRUE |  | 0.877 | 7,260 |
| 3024400 | Influenza virus A Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.876 | 749,210 |
| 3001151 | Sole IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.875 | 2,350 |
| 3033284 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.875 | 0 |
| 3007361 | Insulin-like growth factor-I [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 44816754 | IgG.kappa [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.873 | 2,450 |
| 3014599 | Egg white IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 414,710 |
| 21492987 | Influenza virus A and B Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.872 | 1,550 |
| 1175556 | inFLIXimab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.871 | 2,490 |
| 3008534 | Eel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.871 | 0 |
| 3013765 | Hay IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.871 | 0 |
| 3023444 | Influenza virus A+B+C Ag [Presence] in Specimen | LOINC | TRUE |  | 0.870 | 0 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 42,560 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.869 | 2,160 |
| 1092081 | Respiratory syncytial virus RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.869 | 0 |
| 37020439 | Respiratory syncytial virus [Presence] in Upper respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.867 | 0 |
| 3035654 | Conalbumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 0 |
| 3023949 | Allscale IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.866 | 0 |
| 3006420 | Alfalfa Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.865 | 0 |
| 3035728 | Oat pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.863 | 10,160 |
| 3965715 | Neurofilament light chain [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.861 | 0 |
| 3007922 | Insulin-like growth factor-I [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.861 | 447,590 |
| 37019563 | Respiratory syncytial virus [Presence] in Lower respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.859 | 0 |
| 36304759 | Respiratory syncytial virus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.859 | 0 |
| 3007164 | IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.856 | 4,188,400 |
| 3046513 | Cardiolipin IgA and IgG and IgM panel - Serum | LOINC | TRUE |  | 0.856 | 26,040 |
| 3015390 | IgG [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.855 | 10,800 |
| 3043414 | Insulin-like growth factor binding protein 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.854 | 0 |
| 3047387 | IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.854 | 485,610 |
| 44816671 | Immunoglobulin light chains and heavy chains panel - Serum or Plasma | LOINC | TRUE |  | 0.853 | 0 |
| 3005193 | Mango Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 19,670 |
| 3008662 | Pear Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.846 | 0 |
| 36031505 | Immunoglobulin light chains.free and IFE panel - Urine | LOINC | TRUE |  | 0.845 | 0 |
| 3045431 | Immune complex.IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.845 | 0 |
| 3010054 | Hazelnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.845 | 18,760 |
| 3015305 | Plum Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 0 |
| 3014480 | Olive Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 91,530 |
| 3047332 | Spermatozoa IgA and IgG and IgM panel - Serum | LOINC | TRUE |  | 0.841 | 0 |
| 21494864 | Cryoglobulin IgA and IgG and IgM and C3 panel - Serum | LOINC | TRUE |  | 0.841 | 0 |
| 3021944 | Rape Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.841 | 0 |
| 1259904 | Immunoglobulins and heavy-light chain panel - Serum or Plasma | LOINC | TRUE |  | 0.840 | 0 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.835 | 0 |
| 3032281 | Phosphatidylserine IgA and IgG and IgM panel - Serum | LOINC | TRUE |  | 0.835 | 0 |
| 648098 | Neurofilament light chain [Z-score] in Serum or Plasma | LOINC | FALSE |  | 0.834 | 0 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 0.833 | 116,475,150 |
| 3045091 | Immunoglobulin light chains panel - Urine | LOINC | TRUE |  | 0.831 | 0 |
| 3046795 | Immunoglobulin light chains panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.830 | 0 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.829 | 10,020 |
| 648592 | Complement C3+C4+ C1q Ab.IgG panel - Serum or Plasma | LOINC | FALSE |  | 0.826 | 0 |
| 1091931 | Rheumatoid Factor IgM and IgA antibody panel - Serum or Plasma | LOINC | TRUE |  | 0.825 | 0 |
| 44810004 | International normalized ratio time in therapeutic range expressed as percentage | SNOMED | TRUE |  | 0.825 | 0 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.823 | 0 |
| 1091483 | SP100 and GP210 Ab.IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 3025246 | Cytomegalovirus IgG and IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 36659953 | Connective tissue autoimmune IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.820 | 0 |
| 3003234 | Neurophysin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.819 | 0 |
| 3047350 | Kappa light chains.free [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.818 | 0 |
| 36304617 | Golimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.818 | 0 |
| 648598 | Immunoglobulin light chains.free [Measurement] in Serum | LOINC | FALSE |  | 0.818 | 0 |
| 37160342 | Infliximab mass concentration in serum | SNOMED | TRUE |  | 0.817 | 0 |
| 44787052 | MICA IgG panel - Serum | LOINC | TRUE |  | 0.816 | 0 |
| 40759277 | Candida albicans IgA and IgG and IgM Ab panel - Serum | LOINC | TRUE |  | 0.815 | 0 |
| 46236305 | HLA class I and II IgG panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.812 | 0 |
| 21491848 | Neurofilament heavy chain Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.808 | 0 |
| 21491710 | Neurofilament medium chain Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.806 | 0 |
| 40482001 | Geriatric depression scale short form | SNOMED | TRUE |  | 0.804 | 0 |
| 36306063 | Golimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.802 | 0 |
| 3012487 | Cardiolipin IgG and IgM panel - Serum | LOINC | TRUE |  | 0.802 | 11,570 |
| 3046524 | Influenza virus A Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.801 | 59,320 |
| 36304167 | Respiratory pathogens panel - Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.799 | 0 |
| 40759273 | Beta 2 glycoprotein 1 Ab IgA and IgG and IgM panel - Serum | LOINC | TRUE |  | 0.799 | 2,590 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.798 | 7,420 |
| 4089620 | Nasal resistance | SNOMED | TRUE |  | 0.796 | 0 |
| 4159706 | Geriatric depression scale | SNOMED | TRUE |  | 0.795 | 0 |
| 40482945 | Geriatric depression scale 4 item form | SNOMED | TRUE |  | 0.795 | 0 |
| 3046990 | Bile [Presence] in Body fluid | LOINC | TRUE |  | 0.776 | 0 |
| 40482007 | Geriatric depression scale original long form | SNOMED | TRUE |  | 0.774 | 0 |
| 3043231 | Bile acid [Presence] in Bile fluid | LOINC | TRUE |  | 0.767 | 0 |
| 1617175 | Brain-derived neurotrophic factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.759 | 0 |
| 1988190 | Norepinephrine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.756 | 0 |
| 3007153 | Bile [Presence] in Stool | LOINC | TRUE |  | 0.751 | 0 |
| 3028531 | Enolase.neuron specific [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.747 | 29,420 |
| 1002411 | Depression score | LOINC | TRUE |  | 0.739 | 0 |
| 733021 | Neurofilament light chain, digital immunoassay, plasma, quantitative | CPT4 | TRUE |  | 0.730 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.728 | 1,518,890 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.727 | 192,170 |
| 43055246 | Days in therapeutic INR range/Days INR result determined [Ratio] | LOINC | TRUE | % | 0.722 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.722 | 72,776,170 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.714 | 44,370 |
| 3044181 | Bile acid [Presence] in Urine | LOINC | TRUE |  | 0.707 | 357,400 |
| 3044476 | Bile acid [Presence] in Serum | LOINC | TRUE |  | 0.702 | 0 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.693 | 7,160 |
| 1091596 | Variant lymphocytes [Presence] in Blood | LOINC | TRUE |  | 0.693 | 0 |
| 21492159 | IGH gene rearrangements [Presence] in Blood or Tissue by FISH | LOINC | TRUE |  | 0.692 | 2,410 |
| 1450887 | Eating Disorder-15 questionnaire total score | SNOMED | TRUE |  | 0.689 | 0 |
| 1246887 | RCADS-25 (Revised Children's Anxiety and Depression Scale-25) Total Depression score | SNOMED | TRUE |  | 0.688 | 0 |
| 4220306 | Depression anxiety stress scales depression score | SNOMED | TRUE |  | 0.686 | 0 |
| 3044020 | Leukocytes [Presence] in Bile fluid by Light microscopy | LOINC | TRUE |  | 0.680 | 0 |
| 21492141 | BCL6 gene rearrangements [Presence] in Blood or Tissue by FISH | LOINC | TRUE |  | 0.679 | 0 |
| 46236378 | Depression scale [UPDRS] | LOINC | TRUE |  | 0.673 | 0 |
| 37477094 | Depression, Anxiety, and Stress Scale 21 score | SNOMED | FALSE |  | 0.671 | 0 |
| 44816662 | Soluble fms-like tyrosine kinase-1 and placental growth factor panel - Serum or Plasma | LOINC | TRUE |  | 0.669 | 0 |
| 3045528 | Cholesterol crystals [Presence] in Bile fluid by Light microscopy | LOINC | TRUE |  | 0.667 | 0 |
| 646570 | Warfarin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.665 | 0 |
| 3002252 | Warfarin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.664 | 7,750 |
| 44792519 | International normalised ratio within target range | SNOMED | TRUE |  | 0.663 | 0 |
| 3043080 | Bile canalicular Ab [Presence] in Serum | LOINC | TRUE |  | 0.662 | 0 |
| 40762870 | Lymphoma cells [Presence] in Blood | LOINC | TRUE |  | 0.661 | 0 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.660 | 1,300 |
| 46236152 | Bilirubin [Presence] in Peritoneal fluid | LOINC | TRUE |  | 0.660 | 0 |
| 3040344 | Warfarin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.660 | 0 |
| 3045512 | Giardia lamblia Ag [Presence] in Bile fluid | LOINC | TRUE |  | 0.660 | 0 |
| 36305936 | Inhibin A and B panel - Serum or Plasma | LOINC | TRUE |  | 0.660 | 0 |
| 3003380 | t(11;14)(q13;q32)(CCND1,IGH) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.659 | 1,580 |
| 1761371 | IDH2 gene exon 4 targeted mutation analysis [Presence] in Blood or Marrow by Molecular genetics method | LOINC | TRUE |  | 0.659 | 0 |
| 3048596 | Maternal screen clinical predictors panel | LOINC | TRUE |  | 0.658 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.658 | 0 |
| 3020893 | t(14;18)(q32;q21.3)(IGH,BCL2) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.657 | 0 |
| 36031944 | SARS-CoV-2 (COVID-19) specific TCRB gene rearrangements [Presence] in Blood by Sequencing | LOINC | TRUE |  | 0.657 | 0 |
| 3016769 | BCL6 gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.656 | 0 |
| 46235445 | Prolymphocytes [Presence] in Blood | LOINC | TRUE |  | 0.656 | 0 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.655 | 4,420 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.651 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.650 | 164,060 |
| 4088664 | Nasal pressure | SNOMED | TRUE |  | 0.649 | 0 |
| 3053322 | Second trimester quad maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.648 | 4,920 |
| 3048886 | First and Second trimester integrated maternal screen panel | LOINC | TRUE |  | 0.648 | 0 |
| 1989591 | Choriogonadotropin.beta subunit heterophile Ab interference panel - Serum | LOINC | TRUE |  | 0.646 | 0 |
| 37170592 | Warfarin mass concentration in plasma | SNOMED | TRUE |  | 0.644 | 0 |
| 4120298 | Capillary blood glucose measurement | SNOMED | TRUE |  | 0.640 | 2,073,500 |
| 3039326 | INR in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | 1 | 0.639 | 0 |
| 3000295 | Airway resistance mean Calculated | LOINC | TRUE |  | 0.636 | 0 |
| 4088663 | Nasal air flow | SNOMED | TRUE |  | 0.636 | 0 |
| 37165677 | Measurement of airway resistance using impulse oscillometry | SNOMED | TRUE |  | 0.635 | 0 |
| 4271325 | Airway resistance | SNOMED | TRUE |  | 0.630 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.629 | 682,320 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.626 | 0 |
| 4306576 | International normalized ratio within reference range | SNOMED | TRUE |  | 0.622 | 34,900 |
| 4058849 | Total airway resistance | SNOMED | TRUE |  | 0.619 | 0 |
| 37019516 | Specific airway resistance by Plethysmograph body box | LOINC | TRUE |  | 0.618 | 0 |
| 4306239 | International normalized ratio | SNOMED | TRUE |  | 0.617 | 3,956,220 |
| 4290689 | Laryngeal airflow resistance | SNOMED | TRUE |  | 0.616 | 0 |
| 4092175 | Transnasal pressure | SNOMED | TRUE |  | 0.612 | 0 |
| 42710021 | Prothrombin time within target range | SNOMED | TRUE |  | 0.610 | 0 |
| 43533840 | Percent heparin inhibition [Ratio] in Serum | LOINC | TRUE | % | 0.604 | 2,760 |
| 37172998 | Antithrombin III percent activity in plasma | SNOMED | TRUE |  | 0.597 | 0 |
| 4261078 | Calculation of international normalized ratio | SNOMED | TRUE |  | 0.596 | 92,593,680 |
| 21491379 | Acenocoumarol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.588 | 0 |
| 4196718 | International normalized ratio above reference range | SNOMED | TRUE |  | 0.586 | 4,030 |
| 40769417 | Clot lysis estimate [Percentile] by Thromboelastography | LOINC | TRUE | % | 0.583 | 75,600 |
| 4236438 | Thrombin time ratio | SNOMED | TRUE |  | 0.581 | 0 |
| 3034698 | Nitrate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.581 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.571 | 7,019,740 |
| 2213347 | Culture of oocyte(s)/embryo(s), less than 4 days | CPT4 | TRUE |  | 0.564 | 359,480 |
| 2213361 | Extended culture of oocyte(s)/embryo(s), 4-7 days | CPT4 | TRUE |  | 0.560 | 237,440 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3078 | -inabnhoho |  |  | 387 | 351 | 100% | name | 100 |  |  |  |  |  |  |  |  | Influenza virus A and B RNA panel - Specimen by NAA with probe detection |
| 3079 | -inabrsnho |  |  | 432 | 348 | 100% | name | 100 |  |  | A[7] |  |  |  |  |  | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection |
| 3080 | -inanhoho |  |  | 409 | 369 | 100% | name | 100 |  |  | A[70] | NEG 82% |  |  |  |  | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection |
| 3081 | -inbnhoho |  |  | 411 | 370 | 100% | name | 100 |  |  | A[30] | NEG 92% |  |  |  |  | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection |
| 3082 | -infah03 |  |  | 279 | 203 | 100% | name | 100 |  |  | N[6] |  |  |  |  |  | Influenza virus A H3 RNA [Presence] in Specimen by NAA with probe detection |
| 3083 | -infah3 |  |  | 315 | 248 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Influenza virus A H3 RNA [Presence] in Specimen by NAA with probe detection |
| 3084 | -infl.a |  |  | 220 | 211 | 100% | name | 100 |  |  |  | POS 20%, NEG 80% |  |  |  |  | Influenza virus A [Presence] in Specimen |
| 3085 | -infl.b |  |  | 220 | 211 | 100% | name | 100 |  |  |  |  |  |  |  |  | Influenza virus B [Presence] in Specimen |
| 3086 | -infrsv |  |  | 162 | 154 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory syncytial virus [Presence] in Specimen |
| 3087 | -infrsvnho |  |  | 173 | 159 | 100% | name | 100 |  |  | N[7];A[47] |  |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 3088 | -ivf-bl |  |  | 195 | 177 | 100% | name | 100 |  |  | N[40] |  |  |  |  |  | In vitro fertilization blastocyst |
| 3089 | -ivf-et |  |  | 308 | 263 | 100% | name | 100 |  |  | N[136] |  |  |  |  | Special technique | In vitro fertilization embryo transfer |
| 3090 | -pinf1ag |  |  | 235 | 185 | 100% | name | 100 |  |  | N[53] | NEG 94% |  |  |  |  | Parainfluenza virus 1 Ag [Presence] in Specimen |
| 3091 | -pinf2ag |  |  | 235 | 185 | 100% | name | 100 |  |  | N[53] | NEG 93% |  |  |  |  | Parainfluenza virus 2 Ag [Presence] in Specimen |
| 3092 | -pinf3ag |  |  | 235 | 185 | 100% | name | 100 |  |  | N[53] | NEG 94% |  |  |  |  | Parainfluenza virus 3 Ag [Presence] in Specimen |
| 3093 | b-igshm |  |  | 166 | 149 | 100% | name | 100 |  |  | N[65] |  |  |  | Blood |  | IGHV gene somatic hypermutation [Presence] in Blood |
| 3094 | b-inr-oma |  |  | 312 | 13 | 100% | name | 2.24 |  |  |  |  |  |  | Blood |  | INR in Blood |
| 3095 | b-inr-pt | inr | inr | 390 | 375 | 89% | name+unit+values | 0 | [1, 1, 1, 1, 1.1, 1.1, 1.1, 1.2, 1.3] |  | A[26] |  |  |  | Blood |  | INR in Blood |
| 3096 | bi-inflamm |  |  | 384 | 226 | 100% | name | 100 |  |  | N[233] |  |  |  | Bile |  | Inflammation [Presence] in Bile |
| 3097 | cb-inr-hoi | inr | inr | 799 | 96 | 73% | name+unit+values | 0 | [1.9, 2.1, 2.2, 2.3, 2.5, 2.6, 2.8, 3, 3.4] |  |  |  |  |  | Capillary blood |  | INR in Capillary blood |
| 3098 | cb-inr-hoi |  |  | 292 | 94 | 27% | name+values | 1.37 | [1.9, 2.1, 2.2, 2.4, 2.5, 2.7, 2.9, 3.1, 3.5] |  |  |  |  |  | Capillary blood |  | INR in Capillary blood |
| 3099 | cb-inrati |  |  | 310 | 19 | 100% | name | 4.52 |  | AM[2,3] | N[204];H[56] |  |  |  | Capillary blood |  | INR in Capillary blood |
| 3100 | cb-inratio |  |  | 111 | 9 | 100% | name | 0 |  |  | H[22] |  |  |  | Capillary blood |  | INR in Capillary blood |
| 3101 | gds-15 |  |  | 136 | 98 | 100% | name | 83.09 |  |  |  |  |  | EKG, 15 kytkentää |  |  | Geriatric Depression Scale 15 item total score |
| 3102 | iga+g+m |  |  | 132 | 130 | 100% | name | 100 |  |  |  |  |  |  |  |  | IgA and IgG and IgM panel - Serum or Plasma |
| 3103 | igehevonen | u/ml | u/ml | 129 | 122 | 20% | name+unit+values | 0 | [0.14, 0.18, 0.3, 0.42, 0.57, 0.95, 1.8, 2.7, 6.7] |  | H[72] |  |  |  |  |  | Horse dander IgE Ab [Units/volume] in Serum |
| 3104 | igehevonen |  |  | 514 | 511 | 80% | name | 100 |  |  |  |  |  |  |  |  | Horse dander IgE Ab [Units/volume] in Serum |
| 3105 | igekoira | u/ml | u/ml | 238 | 224 | 88% | name+unit+values | 0 | [0.16, 0.23, 0.34, 0.56, 0.8, 1.3, 2.2, 4.24, 8.59] |  | H[136] |  |  |  |  |  | Dog dander IgE Ab [Units/volume] in Serum |
| 3106 | igekoivu | u/ml | u/ml | 241 | 236 | 84% | name+unit+values | 0 | [0.28, 0.74, 1.97, 3.4, 5.67, 7.2, 12, 20, 43.9] |  | H[169] |  |  |  |  |  | Silver birch IgE Ab [Units/volume] in Serum |
| 3107 | igg-summa | g/l | g/l | 202 | 171 | 100% | name+unit+values | 0 | [7.03, 8.25, 9.41, 10.12, 10.91, 11.86, 12.9, 13.76, 16.25] |  | N[7] |  |  |  |  |  | IgG [Mass/volume] in Serum or Plasma |
| 3108 | infliksimabi | mg/l | mg/l | 235 | 151 | 68% | name+unit+values | 0 | [3.12, 5.33, 6.93, 8.52, 10.1, 11.3, 13.2, 14.2, 17.3] |  |  |  |  |  |  |  | Infliximab [Mass/volume] in Serum or Plasma |
| 3109 | infliksimabi |  |  | 112 | 94 | 32% | name | 100 |  |  |  |  |  |  |  |  | Infliximab [Mass/volume] in Serum or Plasma |
| 3110 | no/an |  |  | 164 | 52 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3111 | ns-infab/r |  |  | 181 | 174 | 100% | name | 100 |  |  |  |  |  |  | Nasal secretion |  | Influenza virus A and B and Respiratory syncytial virus panel - Nasal secretion |
| 3112 | ns-infab/rsv/maripoc |  |  | 106 | 106 | 100% | name | 100 |  |  |  |  |  |  | Nasal secretion |  | Influenza virus A and B and Respiratory syncytial virus Ag panel - Nasal secretion by Immunoassay |
| 3113 | p-iga+g+m |  |  | 376 | 318 | 100% | name | 100 |  |  | N[21] |  |  |  | Plasma |  | IgA and IgG and IgM panel - Plasma |
| 3114 | p-inr | form | form | 229 | 25 | 0% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | INR in Plasma |
| 3115 | p-inr | inr | inr | 1170946 | 50327 | 99% | name+unit+values | 0 | [1.5, 1.9, 2.1, 2.3, 2.4, 2.6, 2.7, 3, 3.3] | AF[2,3] AM[2,3] MF[2,3] MM[2,3.5] | N[39049];A[230470];AA[45];L[107874];H[77827];HH[968] |  |  |  | Plasma |  | INR in Plasma |
| 3116 | p-inr | ng | ng | 382 | 38 | 0% | name+unit | 0 |  |  | A[67] |  |  |  | Plasma |  | INR in Plasma |
| 3117 | p-inr |  |  | 10278 | 6206 | 1% | name | 100 |  | AF[2,3.5] AM[2,3] | N[126];A[1233];L[249];H[46];HH[185] | ABOVE 5%, BELOW 10% |  |  | Plasma |  | INR in Plasma |
| 3118 | p-inr-avh |  |  | 257 | 156 | 100% | name+values | 5.06 | [1, 1, 1, 1, 1.1, 2, 2.4, 2.8, 3.2] |  |  |  |  |  | Plasma |  | INR in Plasma |
| 3119 | p-inr-oma |  |  | 354 | 53 | 100% | name | 2.26 |  |  |  |  |  |  | Plasma |  | INR in Plasma |
| 3120 | p-inr-poc |  |  | 401 | 53 | 97% | name | 29.93 |  |  | A[31] |  |  |  | Plasma |  | INR in Plasma |
| 3121 | p-inr-pt | inr | inr | 333 | 61 | 76% | name+unit+values | 0 | [1.3, 1.8, 2, 2.2, 2.4, 2.5, 2.7, 2.9, 3.4] |  | A[129] |  |  |  | Plasma |  | INR in Plasma |
| 3122 | p-inr-pt |  |  | 108 | 28 | 24% | name | 25 |  |  | A[45] |  |  |  | Plasma |  | INR in Plasma |
| 3123 | p-inr-ttr |  |  | 279 | 146 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | INR time in therapeutic range [Percent] |
| 3124 | p-inrhoit |  |  | 383 | 30 | 100% | name | 0 |  |  | A[100] |  |  |  | Plasma |  | INR in Plasma |
| 3125 | p-nfl | ng/l | ng/l | 114 | 103 | 91% | name+unit+values | 0 | [7, 8.7, 11, 13.9, 16.8, 20.7, 24.5, 37.8, 61.9] |  | N[23];H[13] |  |  |  | Plasma |  | Neurofilament light polypeptide [Mass/volume] in Serum or Plasma |
| 3126 | ps-inr |  |  | 319 | 14 | 100% | name | 5.02 |  |  |  |  |  |  | Pharyngeal secretion |  | INR in Plasma |
| 3127 | pt-ivfal |  |  | 165 | 107 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | In vitro fertilization |
| 3128 | pt-rinoman |  |  | 283 | 281 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Nasal airway resistance by Rhinomanometry |
| 3129 | s-iga+g+m |  |  | 173 | 171 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | IgA and IgG and IgM panel - Serum |
| 3130 | s-ige2pöl | u/ml | u/ml | 504 | 460 | 77% | name+unit+values | 0 | [0.01, 0.02, 0.03, 0.04, 0.07, 0.16, 0.77, 3.6, 10] |  | N[18];A[170] |  |  |  | Serum |  | House dust allergens IgE Ab [Units/volume] in Serum |
| 3131 | s-ige2pöl |  |  | 152 | 144 | 23% | name+values | 36.84 | [0.01, 0.05, 0.16, 0.35, 0.57, 1.31, 4.83, 16.2, 25.2] | AF[,0.35] AM[,0.35] | A[62] | BELOW 34% |  |  | Serum |  | House dust allergens IgE Ab [Units/volume] in Serum |
| 3132 | s-ige2ruo | u/ml | u/ml | 405 | 385 | 77% | name+unit+values | 0 | [0.01, 0.02, 0.03, 0.05, 0.08, 0.09, 0.13, 0.19, 0.4] |  | N[21];A[47] |  |  |  | Serum |  | Food allergens IgE Ab [Units/volume] in Serum |
| 3133 | s-ige2ruo |  |  | 120 | 116 | 23% | name+values | 48.33 | [0.02, 0.04, 0.05, 0.06, 0.11, 0.21, 0.47, 0.52, 1.15] | AF[,0.35] AM[,0.35] | A[22] | BELOW 47% |  |  | Serum |  | Food allergens IgE Ab [Units/volume] in Serum |
| 3134 | s-ige3pöl |  |  | 198 | 182 | 100% | name | 100 |  |  | N[10] |  |  |  | Serum |  | House dust allergens IgE Ab [Units/volume] in Serum |
| 3135 | s-igesiru |  |  | 179 | 174 | 100% | name | 100 |  |  | N[26] |  |  |  | Serum |  | Pollen and food allergens IgE Ab [Units/volume] in Serum |
| 3136 | s-igf-1 | nmol/l | nmol/l | 135 | 93 | 85% | name+unit+values | 0 | [8, 10, 12, 14, 17, 19, 22, 25, 33] | AF[6,23] AM[6,23] | A[22] |  |  |  | Serum |  | Insulin-like growth factor-I [Moles/volume] in Serum or Plasma |
| 3137 | s-iglcvex |  |  | 189 | 137 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Immunoglobulin light chains.kappa and lambda.free panel - Serum |
| 3138 | s-infacf | titre | titre | 321 | 281 | 30% | name+unit+values | 0 | [8, 8, 8, 8, 8, 8, 16, 16, 32] |  | N[7] |  |  |  | Serum |  | Influenza virus A Ab [Titer] in Serum by Complement fixation |
| 3139 | s-infacf |  |  | 743 | 648 | 70% | name | 96.1 |  |  | N[32] | BELOW 91% |  |  | Serum |  | Influenza virus A Ab [Titer] in Serum by Complement fixation |
| 3140 | s-infbcf | titre | titre | 595 | 518 | 57% | name+unit+values | 0 | [8, 8, 8, 8, 8, 16, 16, 16, 32] |  | N[12] |  |  |  | Serum |  | Influenza virus B Ab [Titer] in Serum by Complement fixation |
| 3141 | s-infbcf |  |  | 455 | 396 | 43% | name | 89.89 |  |  | N[26] | BELOW 84% |  |  | Serum |  | Influenza virus B Ab [Titer] in Serum by Complement fixation |
| 3142 | s-infliks | mg/l | mg/l | 951 | 352 | 75% | name+unit+values | 0 | [1.8, 2.9, 4.4, 5.5, 6.6, 8, 10, 13, 19] |  |  |  |  |  | Serum |  | Infliximab [Mass/volume] in Serum or Plasma |
| 3143 | s-infliks |  |  | 310 | 178 | 25% | name+values | 30.97 | [1.3, 2.3, 3.1, 4.3, 5.2, 6.3, 7.1, 7.9, 9.1] |  |  | BELOW 13% |  |  | Serum |  | Infliximab [Mass/volume] in Serum or Plasma |
| 3144 | s-ivfseul |  |  | 168 | 117 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | In vitro fertilization screening panel - Serum |
| 3145 | s-nfl | ng/l | ng/l | 120 | 113 | 100% | name+unit+values | 0 | [8.75, 12.4, 13.5, 16.6, 21.2, 24.6, 28.4, 40.2, 64.2] |  | N[85];H[22] |  |  |  | Serum |  | Neurofilament light polypeptide [Mass/volume] in Serum or Plasma |

