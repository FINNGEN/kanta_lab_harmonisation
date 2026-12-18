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
Here is group 1082.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3041623 | Adenovirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 722,170 |
| 36304745 | Adenovirus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,220 |
| 37020445 | Astrovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,360 |
| 3008909 | Norovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,530 |
| 1092116 | Bacteria DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 40765161 | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 59,790 |
| 3041642 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 714,800 |
| 40765160 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 720,310 |
| 3040359 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 720,260 |
| 3038546 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 714,730 |
| 3042194 | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 330,480 |
| 3038288 | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 706,020 |
| 3025634 | Parainfluenza virus 1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 329,480 |
| 3012158 | Parainfluenza virus 2 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 329,480 |
| 3006262 | Parainfluenza virus 3 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 329,480 |
| 3038297 | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 328,080 |
| 42869862 | Sapovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,490 |
| 3027467 | Mycoplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 43,790 |
| 40765591 | Rotavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 88,320 |
| 40770421 | Human metapneumovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.988 | 0 |
| 40770420 | Parainfluenza virus 4b RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.987 | 0 |
| 40765199 | Influenza virus A+B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.987 | 54,600 |
| 40770419 | Parainfluenza virus 4a RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.987 | 0 |
| 646724 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.983 | 0 |
| 36204411 | Rotavirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.982 | 10,360 |
| 21492659 | Gastrointestinal pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.982 | 72,560 |
| 645449 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 646127 | Influenza virus B RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 645902 | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.978 | 0 |
| 3031478 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.977 | 170,410 |
| 646769 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.977 | 0 |
| 3044938 | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.976 | 704,380 |
| 647029 | Human metapneumovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.974 | 0 |
| 645627 | Parainfluenza virus 2 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.974 | 0 |
| 40770422 | Human metapneumovirus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 1091113 | Influenza virus B RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 645895 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.972 | 0 |
| 649299 | Parainfluenza virus 1 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.969 | 0 |
| 645310 | Adenovirus DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.969 | 0 |
| 647882 | Parainfluenza virus 3 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.969 | 0 |
| 40764126 | Parainfluenza virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 0 |
| 37019628 | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 1091251 | Parainfluenza virus 4 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.965 | 0 |
| 36305676 | Human coronavirus HKU1 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 308,090 |
| 36304464 | Human coronavirus OC43 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 343,340 |
| 1091709 | Human coronavirus NL63 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 1092421 | Human coronavirus OC43 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.961 | 0 |
| 36203958 | Adenovirus E(4) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 37021346 | Parainfluenza virus 2 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 1988089 | Influenza virus A N1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 37020335 | Parainfluenza virus 4 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 1091967 | Parainfluenza virus 2 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 37021252 | Influenza virus B RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 10,706,190 |
| 1092023 | Parainfluenza virus 3 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 37020808 | Human metapneumovirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 36204410 | Rotavirus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 37019984 | Parainfluenza virus 4 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 36304601 | Human coronavirus 229E RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 21,030 |
| 36203322 | Influenza virus B RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 181,810 |
| 36031829 | Adenovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 37019613 | Parainfluenza virus 2 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 36304548 | Human coronavirus NL63 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 316,240 |
| 3965970 | Human coronavirus 229E RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 36304319 | Parainfluenza virus 2 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 1091332 | Parainfluenza virus 1 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 37019976 | Parainfluenza virus 3 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 19,790 |
| 37021247 | Adenovirus 40+41 DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.955 | 10,430 |
| 1091752 | Human metapneumovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 647158 | Influenza virus A RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.954 | 0 |
| 36204409 | Rotavirus C RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 647635 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.954 | 0 |
| 37020057 | Human metapneumovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 19,790 |
| 37019589 | Parainfluenza virus 1 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 36304298 | Parainfluenza virus 4 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 37021465 | Parainfluenza virus 3 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 19,220 |
| 3964787 | Human coronavirus HKU1 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 3002482 | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 170,740 |
| 40763309 | Parainfluenza virus 1+2+3 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 1,370 |
| 37020881 | Parainfluenza virus 1 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3966673 | Human coronavirus OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3007174 | Rotavirus RNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.951 | 53,660 |
| 36305655 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 19,790 |
| 36305681 | Parainfluenza virus 1 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 42868428 | Astrovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 87,490 |
| 3965131 | Sapovirus genogroup V RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 36303784 | Parainfluenza virus 3 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 37021116 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3965395 | Human coronavirus NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3030134 | Influenza virus B RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.947 | 392,430 |
| 1091605 | Influenza virus A+B RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 1091933 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 646649 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.947 | 0 |
| 37020093 | Adenovirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 1091683 | Adenovirus DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 44787116 | Middle East respiratory syndrome coronavirus (MERS-CoV) N2 gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 36305656 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 1091652 | Human metapneumovirus RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 1091866 | Human coronavirus NL63 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 706164 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 36304330 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 2,720 |
| 36304919 | Influenza virus B RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 647461 | Rotavirus RNA [Presence] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.944 | 0 |
| 36305349 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 2,720 |
| 3048504 | Influenza virus A and B RNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 33,810 |
| 1176113 | Human metapneumovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 1091443 | Influenza virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.942 | 0 |
| 40763471 | Parainfluenza virus 3 RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.942 | 392,440 |
| 36306047 | Chlamydophila pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 36204249 | Human bocavirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 36032114 | Adenovirus DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 1,270 |
| 36304961 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 2,720 |
| 36660329 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 1091342 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 37020753 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 36660364 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.940 | 3,100 |
| 40758035 | Norovirus genogroup I RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.939 | 10,430 |
| 40759867 | Norovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.939 | 4,160 |
| 36660491 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 36203953 | Adenovirus B(21) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 46236734 | Human metapneumovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.938 | 44,490 |
| 3030120 | Influenza virus A H1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 96,550 |
| 44787115 | Middle East respiratory syndrome coronavirus (MERS-CoV) N3 gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 37020101 | Chlamydophila pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 40762897 | Mycoplasma sp+Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 37020392 | Chlamydophila pneumoniae DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 16,990 |
| 37021047 | Adenovirus B+E DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 40758036 | Norovirus genogroup II RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.937 | 10,430 |
| 1091444 | Human coronavirus 229E RNA [Presence] in Specimen | LOINC | TRUE |  | 0.937 | 0 |
| 1469496 | Human bocavirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 1091221 | Influenza virus B RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 36203959 | Adenovirus B(3) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1259587 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1092055 | Human bocavirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 46235759 | Influenza virus B RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.936 | 205,840 |
| 21493148 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 110,260 |
| 37020058 | Rotavirus A RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36303776 | Human bocavirus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36305615 | Human coronavirus NL63 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36659667 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 647393 | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.933 | 0 |
| 36303607 | Human coronavirus 229E RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 37019702 | Norovirus genogroup I+II RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 646355 | Mycoplasma sp DNA [Presence] in Urine by NAA with probe detection | LOINC | FALSE |  | 0.931 | 0 |
| 3042596 | Human coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 1,730 |
| 36303657 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 21493477 | Adenovirus 40+41 DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.930 | 69,620 |
| 37020776 | Human coronavirus 229E+NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3964934 | Sapovirus genogroups I+II+IV RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 40763328 | Rotavirus RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.930 | 1,370 |
| 36305830 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 36305386 | Human coronavirus HKU1 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 36304729 | Human coronavirus OC43 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 37021547 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 21493147 | Human coronavirus 229E RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 388,100 |
| 21493331 | Human coronavirus NL63 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 110,260 |
| 37019511 | Chlamydophila pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.927 | 180,020 |
| 3035109 | Mycobacterium sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 7,670 |
| 37021149 | Gastrointestinal parasitic pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 37020957 | Sapovirus genogroups I+II+IV+V RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 1176001 | Norovirus RNA [Presence] in Vomitus by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 1469765 | Mycoplasma pneumoniae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 37021212 | Respiratory pathogens DNA and RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 37021229 | Gastrointestinal viral pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 3966123 | Rotavirus B RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 21493330 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.920 | 110,260 |
| 21493361 | Gastrointestinal pathogens DNA and RNA panel - Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.920 | 2,480 |
| 3023352 | Astrovirus RNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 40763482 | Norovirus RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.919 | 0 |
| 21493479 | Norovirus genogroup I+II RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.919 | 69,620 |
| 36304484 | Chlamydophila pneumoniae DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 44787117 | Middle East respiratory syndrome coronavirus (MERS-CoV) upE gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 3044774 | Mycoplasma sp DNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 1092191 | Enteric pathogen panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 3051372 | Mycoplasma penetrans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 37019690 | Mycoplasma pneumoniae DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 16,980 |
| 1092017 | Rotavirus A RNA [Presence] in Specimen | LOINC | TRUE |  | 0.912 | 0 |
| 1091185 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 21493555 | Adenovirus 40+41 fiber protein gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 21493481 | Sapovirus genogroups I+II+IV+V RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.910 | 69,620 |
| 36203756 | Adenovirus DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 37021321 | Human bocavirus 1+2+3 DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 36303621 | Chlamydophila pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.910 | 314,180 |
| 36660039 | Respiratory pathogens DNA and RNA panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 1091951 | Staphylococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 3034878 | Chlamydia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 14,480 |
| 46234881 | Bacterial 16S rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.906 | 10,260 |
| 647875 | Respiratory pathogens DNA and RNA panel - Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.906 | 0 |
| 21491816 | Respiratory pathogens DNA and RNA panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.901 | 1,550 |
| 46235749 | Adenovirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.901 | 33,360 |
| 36659876 | Respiratory viral pathogens DNA and RNA panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 46235394 | Respiratory pathogens RNA 8 panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 21493478 | Astrovirus subtypes 1-8 RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.900 | 69,620 |
| 36203754 | Adenovirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 40764159 | Escherichia coli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.899 | 231,800 |
| 40764165 | Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.897 | 28,060 |
| 1092159 | Adenovirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 3041890 | Norovirus RNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.894 | 0 |
| 40763620 | Respiratory pathogens DNA and RNA 12b panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.893 | 3,990 |
| 706162 | Respiratory viral pathogens DNA and RNA panel - Respiratory system specimen Qualitative by NAA with probe detection | LOINC | TRUE |  | 0.892 | 15,350 |
| 3029826 | Respiratory pathogens DNA and RNA 12a panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.892 | 40,080 |
| 21492666 | Norovirus genogroup I+II orf1-orf2 junction region [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.892 | 7,540 |
| 37021437 | Respiratory pathogens DNA and RNA panel - Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 36304443 | Parechovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 1092209 | Streptococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 3035833 | XXX microorganism DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.884 | 765,270 |
| 1091245 | Enteric bacteria panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 3031287 | JC virus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.881 | 0 |
| 3028815 | Burkholderia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 1091141 | Micrococcus luteus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 40764162 | Pseudomonas aeruginosa DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.880 | 17,060 |
| 1175348 | Hepatitis A virus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 21492668 | Gastrointestinal pathogens identified in Stool by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 1092075 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 3009161 | Rotavirus dsRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.872 | 75,520 |
| 1175359 | Enterovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.871 | 0 |
| 1176173 | BK virus + JC virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 3050099 | BK virus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.850 | 42,540 |
| 1092353 | Enteric parasite panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.844 | 0 |
| 3033278 | JC virus DNA [#/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.844 | 0 |
| 36303358 | Gastrointestinal pathogens identified in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.842 | 0 |
| 3032193 | JC virus DNA [#/volume] (viral load) in Tissue by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.833 | 0 |
| 3032185 | JC virus DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.833 | 0 |
| 3032390 | JC virus DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.826 | 0 |
| 3037636 | JC virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.824 | 4,570 |
| 3046422 | BK virus DNA [Log #/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.820 | 23,210 |
| 3031344 | JC virus DNA [#/volume] (viral load) in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.816 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3714 | -adenovirus,nukleiinihaponosoitus |  |  | 227 | 177 | 100% | name | 100 |  |  | N[9] | NEG 55% |  |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 3715 | -influenssavirus,nukleiinihaponosoitus. |  |  | 133 | 119 | 100% | name | 100 |  |  | N[15] | NEG 95% |  |  |  |  | Influenza virus A and B RNA [Presence] in Specimen by NAA with probe detection |
| 3716 | -metapneumovirus,nukleiinihaponositus(kval) |  |  | 104 | 82 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 3717 | -mycoplasma,nukleiinihaponosoitus |  |  | 105 | 83 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mycoplasma sp DNA [Presence] in Specimen by NAA with probe detection |
| 3718 | -polyomavirus(jcv,bkv),nukleiinihaponos.(pcr)kvant. |  |  | 163 | 43 | 100% | name | 100 |  |  | A[28] |  |  |  |  |  | JC polyomavirus and BK polyomavirus DNA [#/volume] in Specimen by NAA with probe detection |
| 3719 | adenovirus,nukleiinihaponosoittaminen(kval),ulosteesta |  |  | 338 | 275 | 100% | name | 100 |  |  |  |  |  |  |  |  | Adenovirus DNA [Presence] in Stool by NAA with probe detection |
| 3720 | adenovirus,nukleiinihaponosoitus |  |  | 217 | 197 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 3721 | adenovirusnukleiinihaponosoitusosatutk |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 3722 | astrovirus,nukleiinihaponosoittaminen(kval),ulosteesta |  |  | 302 | 249 | 100% | name | 100 |  |  |  |  |  |  |  |  | Astrovirus RNA [Presence] in Stool by NAA with probe detection |
| 3723 | bakteeri,nukleiinihaponosoittaminen(kval) |  |  | 251 | 186 | 100% | name | 100 |  |  | A[56] |  |  |  |  |  | Bacteria DNA [Presence] in Specimen by NAA with probe detection |
| 3724 | bokavirus,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 127 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection |
| 3725 | chlamydiapneumoniae,nukleiiniohaponosoitus(pcr) |  |  | 407 | 324 | 100% | name | 100 |  |  |  | NEG 35% |  |  |  |  | Chlamydia pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3726 | inluenssab-virus,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 379 | 256 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection |
| 3727 | koronavirus229e,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 127 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection |
| 3728 | koronavirushku1,nukleiinihaponosoittaminen,osatutkimus |  |  | 127 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection |
| 3729 | koronavirushku1,nukleiinihaponosoitus(pcr) |  |  | 387 | 321 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection |
| 3730 | koronavirusnl63,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 127 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection |
| 3731 | koronavirusoc43,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 127 | 104 | 100% | name | 100 |  |  |  | NEG 94% |  |  |  |  | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection |
| 3732 | mers-koronavirus,nukleiinihaponosoitus(pcr) |  |  | 388 | 322 | 100% | name | 100 |  |  |  |  |  |  |  |  | Middle East respiratory syndrome coronavirus RNA [Presence] in Specimen by NAA with probe detection |
| 3733 | metapneumovirus,nukleiinihaponosoitus |  |  | 422 | 348 | 100% | name | 100 |  |  | A[11] | NEG 96% |  |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 3734 | metapneumovirus,nukleiinihaponosoitus(pcr)osatutk8340 |  |  | 109 | 91 | 100% | name | 100 |  |  |  | NEG 94% |  |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 3735 | mikrobit,nukleiinihaponosoitus(kval),ulosteesta |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Gastrointestinal pathogen panel - Stool by NAA with probe detection |
| 3736 | norovirus,nukleiinihaponosoittaminen(kval),ulosteesta |  |  | 380 | 303 | 100% | name | 100 |  |  | A[28] | NEG 92% |  |  |  |  | Norovirus RNA [Presence] in Stool by NAA with probe detection |
| 3737 | parainfluenssavirus1,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 109 | 91 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 1 RNA [Presence] in Specimen by NAA with probe detection |
| 3738 | parainfluenssavirus2,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 109 | 91 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 2 RNA [Presence] in Specimen by NAA with probe detection |
| 3739 | parainfluenssavirus3,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 109 | 91 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 3 RNA [Presence] in Specimen by NAA with probe detection |
| 3740 | parainfluenssavirus4,nukleiinihaponosoittaminen,osatutk.8340 |  |  | 109 | 91 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with probe detection |
| 3741 | respiratorisetmikrobit,nukleiinihaponosoittaminen(kval) |  |  | 129 | 106 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory pathogen panel - Respiratory specimen by NAA with probe detection |
| 3742 | rotavirusnukleiinihaponosoitusosatutk |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Rotavirus RNA [Presence] in Specimen by NAA with probe detection |
| 3743 | sapovirus,nukleiinihaponosoittaminen(kval),ulosteesta |  |  | 338 | 275 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sapovirus RNA [Presence] in Stool by NAA with probe detection |
| 3744 | sapovirusnukleiinihaponosoitusosatutk |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sapovirus RNA [Presence] in Specimen by NAA with probe detection |

