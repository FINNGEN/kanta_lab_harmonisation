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
  - **A code that tests for several analytes or pathogens at once is a panel, not its first one.** When the name or `LongName` joins them (`ja`, `+`, or an abbreviation built from several, such as a respiratory test for influenza A and B and SARS-CoV-2), take the panel that covers all of them; mapping it to one of them silently drops the others.
  - **A row with no unit and no values of a bundle code is the order, not a value.** The same `TEST_NAME` often also arrives with a unit and numbers (a component reported under the panel's code); that does not make the empty row a component. If the code orders a bundle, answer the panel for the row with no unit and no values, whatever its other rows are.
  - **The cells of a body fluid** (`Li-`, `Pf-`, `Sy-`, `As-`, `Pd-Solut`: *solut*, cells) are counted and classified together; for the row with no unit and no values, take the fluid's `Cell count panel` when the candidates offer one, not `Cells [#/volume]`.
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
| 3036481 | Cortisol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 59,840 |
| 3042973 | Cortisol [Moles/volume] in Serum or Plasma --post dose dexamethasone | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 483,290 |
| 3032700 | Glomerular basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 12,880 |
| 3034683 | White Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 33,280 |
| 3041642 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.982 | 714,800 |
| 3964787 | Human coronavirus HKU1 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.979 | 0 |
| 3966673 | Human coronavirus OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.977 | 0 |
| 3965395 | Human coronavirus NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.977 | 0 |
| 3965970 | Human coronavirus 229E RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.977 | 0 |
| 36305676 | Human coronavirus HKU1 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 308,090 |
| 36304464 | Human coronavirus OC43 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 343,340 |
| 3040359 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.973 | 720,260 |
| 36304548 | Human coronavirus NL63 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 316,240 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3038546 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.971 | 714,730 |
| 36304601 | Human coronavirus 229E RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.970 | 21,030 |
| 40765160 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.970 | 720,310 |
| 40757342 | Cortisol [Moles/volume] in Serum or Plasma --24 hours post dose dexamethasone | LOINC | TRUE | nmol/L | 0.967 | 0 |
| 3043338 | Cortisol [Moles/volume] in Serum or Plasma --pre dose dexamethasone | LOINC | TRUE | nmol/L | 0.967 | 0 |
| 40758436 | Fungus [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.966 | 0 |
| 40762485 | Glomerular basement membrane Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.965 | 7,280 |
| 36305656 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 36305349 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 2,720 |
| 36304330 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 2,720 |
| 1091709 | Human coronavirus NL63 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.961 | 0 |
| 646724 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.961 | 0 |
| 1617625 | Cortisol [Moles/volume] in Serum or Plasma --post dose dexamethasone PO overnight | LOINC | TRUE | nmol/L | 0.961 | 0 |
| 3003455 | Glomerular basement membrane IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 11,560 |
| 1092421 | Human coronavirus OC43 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 36304961 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 2,720 |
| 36660329 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 36660491 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 37020776 | Human coronavirus 229E+NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3049167 | Cortisol [Mass/volume] in Serum or Plasma --post dose dexamethasone | LOINC | TRUE | ug/L | 0.952 | 0 |
| 36660364 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.950 | 3,100 |
| 36659667 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 40757343 | Cortisol [Moles/volume] in Serum or Plasma --3 days post dose dexamethasone | LOINC | TRUE | nmol/L | 0.949 | 0 |
| 40757345 | Cortisol [Moles/volume] in Serum or Plasma --5 days post dose dexamethasone | LOINC | TRUE | nmol/L | 0.949 | 0 |
| 645449 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.948 | 0 |
| 40759832 | Dog dander+Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 645895 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.947 | 0 |
| 646769 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.947 | 0 |
| 3040173 | Glomerular basement membrane Ab [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.946 | 1,260 |
| 1091866 | Human coronavirus NL63 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 1091342 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 37019802 | Human coronavirus HKU1+OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 1091933 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 3048821 | Cortisol [Moles/volume] in Serum or Plasma --post 1 mg dexamethasone PO overnight | LOINC | TRUE | nmol/L | 0.937 | 0 |
| 43055134 | VKORC1 gene c.1173C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.936 | 0 |
| 40765809 | Dog dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.932 | 0 |
| 3047720 | Cortisol [Mass/volume] in Serum or Plasma --pre or post dose dexamethasone | LOINC | TRUE | ug/L | 0.929 | 0 |
| 3027300 | Silver Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.929 | 214,120 |
| 3008751 | Glomerular basement membrane IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 6,150 |
| 3027865 | Cortisol [Moles/volume] in Serum or Plasma --24 hours post 1 mg dexamethasone PO overnight | LOINC | TRUE | nmol/L | 0.927 | 0 |
| 37020262 | Human coronavirus 229E+HKU1+NL63+OC43 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 36303607 | Human coronavirus 229E RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 36305615 | Human coronavirus NL63 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 21493147 | Human coronavirus 229E RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.925 | 388,100 |
| 36305386 | Human coronavirus HKU1 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 1091840 | Human coronavirus NL63 RNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 40759369 | Dog dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.923 | 0 |
| 3009682 | Cortisol [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.923 | 921,300 |
| 647396 | Glomerular basement membrane Ab [Measurement] in Serum | LOINC | FALSE |  | 0.923 | 0 |
| 21493148 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.921 | 110,260 |
| 3016976 | Cortisol [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.920 | 3,360 |
| 3964962 | Cortisol [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | nmol/L | 0.919 | 0 |
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.917 | 487,440 |
| 21493330 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.916 | 110,260 |
| 40764094 | Dog dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.915 | 0 |
| 3007720 | Cortisol Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.915 | 0 |
| 42529207 | Cortisol [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.914 | 0 |
| 3003222 | Cortisone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 40763988 | White Birch IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.908 | 0 |
| 3018725 | Cortisol [Moles/volume] in Serum or Plasma --PM trough specimen | LOINC | TRUE | nmol/L | 0.898 | 0 |
| 648276 | Silver Birch IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.893 | 0 |
| 649579 | Glomerular basement membrane IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.893 | 0 |
| 40761756 | Cortisol [Moles/volume] in Serum or Plasma --2 PM specimen | LOINC | TRUE | nmol/L | 0.887 | 0 |
| 3018469 | Dog Fennel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 38,270 |
| 649237 | Dog IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.886 | 0 |
| 3008136 | Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 97,180 |
| 40758442 | Yeast [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.884 | 7,100 |
| 40759543 | White Birch IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.883 | 0 |
| 3048861 | Cortisol [Moles/volume] in Serum or Plasma --pre dose corticotropin | LOINC | TRUE | nmol/L | 0.879 | 0 |
| 40765994 | Glomerular basement membrane Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.878 | 1,540 |
| 40758434 | Fungus [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.877 | 48,660 |
| 1616865 | White willow IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 3027065 | Silver Birch IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.871 | 0 |
| 3021865 | Basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 6,220 |
| 40770973 | Glomerular basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 2,950 |
| 3011928 | Black Willow IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.866 | 24,180 |
| 3035624 | Silver Birch IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.865 | 0 |
| 3007757 | White Elm IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.861 | 393,780 |
| 46235492 | CYP1A2 gene c.-163C>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.855 | 0 |
| 40758441 | Yeast.pseudohyphae [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.854 | 0 |
| 3964652 | VKORC1 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.853 | 0 |
| 1091400 | Fungus [Presence] in Tissue by KOH preparation | LOINC | TRUE |  | 0.853 | 0 |
| 3046299 | Protein.monoclonal [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.848 | 952,780 |
| 46235489 | CYP1A2 gene c.-3860G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.844 | 0 |
| 40758432 | Fungus [Presence] in Skin by KOH preparation | LOINC | TRUE |  | 0.843 | 0 |
| 43055139 | VKORC1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.841 | 0 |
| 40758433 | Fungus [Presence] in Sputum by KOH preparation | LOINC | TRUE |  | 0.841 | 55,230 |
| 40769400 | CYP2C19 gene c.636G>A(*3) [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.831 | 0 |
| 46235540 | CYP1A2 gene c.2473G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.827 | 0 |
| 21492308 | CES1 gene c.428G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.824 | 0 |
| 46235538 | CYP1A2 gene c.125C>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.823 | 0 |
| 40759046 | IgM [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.821 | 0 |
| 1260120 | UGT1A9 gene.c.-275T>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.820 | 0 |
| 3027391 | Platelet function (closure time) collagen+ADP induced [Time] in Blood | LOINC | TRUE | s | 0.820 | 34,980 |
| 40758444 | Yeast [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.811 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.809 | 15,520 |
| 3029379 | Protein.monoclonal band 4 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.809 | 0 |
| 40758435 | Fungus [Presence] in Nail by KOH preparation | LOINC | TRUE |  | 0.809 | 0 |
| 3046625 | Platelet aggregation collagen induced lag [Time] in Platelet rich plasma --High dose | LOINC | TRUE | s | 0.804 | 0 |
| 3045398 | Protein.monoclonal [Units/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.803 | 1,530 |
| 3035797 | Protein.monoclonal band 2 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.799 | 98,300 |
| 3005807 | Platelet function (closure time) collagen+EPINEPHrine induced [Time] in Blood | LOINC | TRUE | s | 0.797 | 59,850 |
| 3046290 | Platelet aggregation collagen induced lag [Time] in Control Platelet rich plasma --High dose | LOINC | TRUE | s | 0.796 | 0 |
| 3029338 | Protein.monoclonal band 3 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.790 | 59,730 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.789 | 1,936,440 |
| 40759043 | IgG [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.789 | 0 |
| 3046859 | Protein.monoclonal/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.786 | 83,190 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.785 | 19,566,170 |
| 21491241 | Platelet aggregation collagen induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.780 | 0 |
| 3023465 | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.775 | 2,355,980 |
| 3039818 | Protein.monoclonal [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.771 | 20,630 |
| 1176181 | Protein electrophoresis and M protein isotype panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 40759126 | Platelet aggregation ADP induced in Blood --5 umol/L | LOINC | TRUE |  | 0.768 | 0 |
| 40759130 | Platelet aggregation collagen induced in Blood --5 ug/mL | LOINC | TRUE |  | 0.766 | 0 |
| 40759127 | Platelet aggregation ADP induced in Blood --10 umol/L | LOINC | TRUE |  | 0.766 | 3,830 |
| 3008896 | Cortisol [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.765 | 2,960 |
| 3042234 | Platelet aggregation ADP induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.760 | 6,530 |
| 40759129 | Platelet aggregation collagen induced in Blood --1 ug/mL | LOINC | TRUE |  | 0.760 | 0 |
| 3030823 | Cortisol [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.756 | 0 |
| 3029708 | Protein.monoclonal band 4/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.752 | 0 |
| 3048482 | Cortisol [Moles/volume] in Serum or Plasma --pre 1 ug/kg CRH IV | LOINC | TRUE | nmol/L | 0.752 | 0 |
| 3043747 | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.752 | 489,520 |
| 3042629 | Cortisol [Moles/volume] in Serum or Plasma --pre dose triple bolus | LOINC | TRUE | nmol/L | 0.749 | 0 |
| 40761764 | Cortisol [Moles/volume] in Serum or Plasma --30 minutes pre 1 ug/kg CRH IV | LOINC | TRUE | nmol/L | 0.747 | 0 |
| 3049758 | Cortisol [Moles/volume] in Serum or Plasma --30 minutes post 1 ug/kg CRH IV | LOINC | TRUE | nmol/L | 0.746 | 0 |
| 3039793 | Cortisol [Moles/volume] in Serum or Plasma --1 hour post dose triple bolus | LOINC | TRUE | nmol/L | 0.745 | 0 |
| 1988175 | Protein.monoclonal band 2 [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.745 | 0 |
| 3012384 | IgM [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.745 | 0 |
| 3029713 | Protein.monoclonal band 1 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.744 | 180,750 |
| 40761759 | Cortisol [Moles/volume] in Serum or Plasma --2 hours post 1 ug/kg CRH IV | LOINC | TRUE | nmol/L | 0.737 | 0 |
| 46235082 | Evoked potential study | LOINC | TRUE |  | 0.730 | 0 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.720 | 0 |
| 3009544 | EKG Study overall | LOINC | TRUE |  | 0.681 | 0 |
| 4047616 | Electroencephalogram awake and asleep with stimulation | SNOMED | TRUE |  | 0.631 | 0 |
| 3006054 | Nystagmogram study | LOINC | TRUE |  | 0.624 | 0 |
| 4162669 | Electro-oculogram examination | SNOMED | TRUE |  | 0.623 | 0 |
| 46235180 | Neurology study | LOINC | TRUE |  | 0.619 | 0 |
| 4211253 | Portable electroencephalogram awake and asleep with stimulation | SNOMED | TRUE |  | 0.615 | 0 |
| 4142216 | Electrocorticogram with photic stimulation | SNOMED | TRUE |  | 0.613 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1647 | -kiire |  |  | 731 | 555 | 100% | name | 100 |  |  | N[8] |  |  |  |  |  |  |
| 1648 | -kiiretutk |  |  | 148 | 142 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1649 | -kor229e |  |  | 2946 | 2008 | 100% | name | 100 |  |  | N[11];A[8] | POS <1%, NEG 99% |  |  |  |  | Human coronavirus 229E RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1650 | -korhku1 |  |  | 790 | 586 | 100% | name | 100 |  |  | N[10] | NEG 99% |  |  |  |  | Human coronavirus HKU1 RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1651 | -kornl63 |  |  | 2910 | 1981 | 100% | name | 100 |  |  | N[13];A[12] | POS <1%, NEG 99% |  |  |  |  | Human coronavirus NL63 RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1652 | -koroc43 |  |  | 2944 | 2006 | 100% | name | 100 |  |  | N[11];A[13] | POS <1%, NEG 99% |  |  |  |  | Human coronavirus OC43 RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1653 | -kvhku1 |  |  | 437 | 372 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus HKU1 RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1654 | -vkorc1 |  |  | 3130 | 3025 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | VKORC1 gene c.-1639G>A [Presence] in Blood or Tissue by Molecular genetics method |
| 1655 | -xkoenäy |  |  | 852 | 540 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1656 | b-ko/adp1 | s | s | 602 | 458 | 88% | name+unit+values | 0 | [73, 80, 87, 93, 100, 107, 116, 130, 151] | AF[62,100] | N[132];A[183];H[114] |  |  |  | Blood |  | Platelet aggregation.collagen+ADP induced [Time] in Blood |
| 1657 | b-ko/adp2 | s | s | 598 | 461 | 88% | name+unit+values | 0 | [75, 82, 88, 92, 100, 108, 118, 133, 154] | AF[62,100] | N[133];A[190];H[107] |  |  |  | Blood |  | Platelet aggregation.collagen+ADP induced [Time] in Blood |
| 1658 | b-xkoespr |  |  | 121 | 51 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 1659 | b-xkoever |  |  | 339 | 266 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 1660 | fl-koh |  |  | 285 | 229 | 100% | name | 100 |  |  | A[10] | POS 13%, NEG 53% |  |  | Vaginal discharge |  | Fungi [Presence] in Vaginal fluid by KOH preparation |
| 1661 | kiire |  |  | 507 | 445 | 100% | name | 100 |  |  | N[8] |  |  |  |  |  |  |
| 1662 | kiirelisä |  |  | 3981 | 3370 | 100% | name | 100 |  |  | N[28] |  |  |  |  |  |  |
| 1663 | kiirgenlab |  |  | 447 | 446 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1664 | koirae | u/ml | u/ml | 219 | 197 | 70% | name+unit+values | 0 | [0, 0.03, 0.06, 0.14, 0.27, 0.61, 1.26, 3.4, 13] | AF[,0.35] | A[100] |  |  |  |  |  | Dog dander IgE Ab [Units/volume] in Serum |
| 1665 | koivu | u/ml | u/ml | 204 | 197 | 23% | name+unit+values | 0 | [0.44, 0.8, 1.3, 2.4, 3.65, 6.5, 11, 18, 29] |  | A[196] |  |  |  |  |  | White birch IgE Ab [Units/volume] in Serum |
| 1666 | koivu |  |  | 647 | 619 | 73% | name+values | 67.7 | [0.4, 0.76, 1.4, 2.6, 3.9, 6, 9.4, 20, 37] | AF[,0.35] AM[,0.35] MF[,0.35] | N[12];A[216] | ABOVE 4%, BELOW 64% |  |  |  |  | White birch IgE Ab [Units/volume] in Serum |
| 1667 | kortisoli | nmol/l | nmol/l | 644 | 409 | 97% | name+unit+values | 0 | [63, 199, 278, 320, 370, 417, 455, 506, 589] | AF[133,537] | N[34];A[142] |  |  |  |  |  | Cortisol [Moles/volume] in Serum or Plasma |
| 1668 | m-komp-1 | g/l | g/l | 1119 | 135 | 72% | name+unit+values | 0 | [2.1, 2.9, 4.2, 6.2, 8.1, 10.4, 12.7, 17.3, 26.3] |  |  |  |  |  | Muscle |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1669 | m-komp-1 | mg/l | mg/l | 200 | 53 | 13% | name+unit | 0 |  |  |  |  |  |  | Muscle |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1670 | m-komp-1 |  |  | 236 | 61 | 15% | name | 100 |  |  | A[221] |  |  |  | Muscle |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1671 | m-komp1 | g/l | g/l | 182 | 20 | 100% | name+unit | 0 |  |  | A[182] |  |  |  | Muscle |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1672 | mkomp-1 | g/l | g/l | 785 | 196 | 35% | name+unit+values | 0 | [1.8, 2.4, 3.5, 4.9, 6.7, 8.8, 12.2, 16.8, 23.2] |  |  |  |  |  |  |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1673 | mkomp-1 |  |  | 1475 | 981 | 65% | name | 100 |  |  | N[8] |  |  |  |  |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1674 | mkomp-2 |  |  | 2222 | 1131 | 99% | name | 100 |  |  | N[10] |  |  |  |  |  | M-protein 2 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1675 | mkomp-3 |  |  | 2244 | 1137 | 100% | name | 100 |  |  | N[10] |  |  |  |  |  | M-protein 3 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1676 | p-akorsol | nmol/l | nmol/l | 124 | 114 | 100% | name+unit+values | 0 | [472, 575, 633, 674, 724, 774, 837, 906, 1035] |  |  |  |  |  | Plasma |  | Cortisol [Moles/volume] in Inferior vena cava |
| 1677 | p-kor/dxm | nmol/l | nmol/l | 120 | 113 | 100% | name+unit+values | 0 | [22, 28, 31, 35, 40, 48, 59, 83, 160] |  | N[9] |  |  |  | Plasma |  | Cortisol [Moles/volume] in Serum or Plasma --post dose dexamethasone |
| 1678 | p-kors-9h | nmol/l | nmol/l | 210 | 185 | 95% | name+unit+values | 0 | [19, 24, 27, 33, 38, 50, 62, 76, 115] |  | N[31] |  |  |  | Plasma |  | Cortisol [Moles/volume] in Serum or Plasma --post dose dexamethasone |
| 1679 | p-korsol | nmol/l | nmol/l | 58830 | 25648 | 98% | name+unit+values | 0.07 | [86, 206, 268, 313, 353, 393, 436, 488, 570] | AF[133,537] AM[133,537] MF[172,497] MM[172,497] | N[4889];A[4101];L[987];H[1037] |  | P -Kortisoli |  | Plasma |  | Cortisol [Moles/volume] in Serum or Plasma |
| 1680 | p-korsol |  |  | 934 | 686 | 2% | name | 100 |  | AF[140,420] AM[140,420] | N[11];A[187];L[22] | BELOW 38% | P -Kortisoli |  | Plasma |  | Cortisol [Moles/volume] in Serum or Plasma |
| 1681 | p-korsol. | nmol/l | nmol/l | 102 | 94 | 100% | name+unit+values | 0 | [17, 20, 22, 27, 32, 41, 53, 70, 129] |  |  |  |  |  | Plasma |  | Cortisol [Moles/volume] in Serum or Plasma |
| 1682 | p-kortisoli | nmol/l | nmol/l | 518 | 426 | 100% | name+unit+values | 0 | [209, 266, 305, 337, 369, 409, 446, 490, 554] | AF[133,537] AM[133,537] | N[250];A[16] |  |  |  | Plasma |  | Cortisol [Moles/volume] in Serum or Plasma |
| 1683 | p-okorsol | nmol/l | nmol/l | 206 | 113 | 100% | name+unit+values | 0 | [681, 1070, 4046, 12480, 15880, 20070, 23280, 27350, 33440] |  |  |  |  |  | Plasma |  | Cortisol [Moles/volume] in Right adrenal vein |
| 1684 | p-vkorsol | nmol/l | nmol/l | 161 | 114 | 100% | name+unit+values | 0.62 | [2880, 6704, 9957, 12320, 14040, 17650, 20330, 24870, 30600] |  |  |  |  |  | Plasma |  | Cortisol [Moles/volume] in Left adrenal vein |
| 1685 | pt-kiire |  |  | 11794 | 8497 | 100% | name | 100 |  |  | N[300] |  |  |  | Patient |  |  |
| 1686 | pt-kons-1 |  |  | 243 | 236 | 100% | name | 100 |  |  | N[23];A[25];AA[49] |  |  |  | Patient |  |  |
| 1687 | pt-konsul |  |  | 578 | 547 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 1688 | pt-koveeg1 |  |  | 297 | 193 | 100% | name | 100 |  |  | N[15] |  |  |  | Patient |  | EEG study |
| 1689 | pt-koveegj |  |  | 175 | 135 | 100% | name | 100 |  |  | N[15] |  |  |  | Patient |  | EEG study |
| 1690 | pt-skoorah |  |  | 463 | 451 | 100% | name | 100 |  |  | N[14] |  |  |  | Patient |  |  |
| 1691 | s-goodpk | u/ml | u/ml | 175 | 28 | 23% | name+unit | 0 |  |  | A[118] |  |  |  | Serum |  | Glomerular basement membrane Ab [Units/volume] in Serum |
| 1692 | s-goodpk |  |  | 570 | 493 | 77% | name | 94.91 |  | AF[,7] | N[114] | BELOW 92% |  |  | Serum |  | Glomerular basement membrane Ab [Units/volume] in Serum |
| 1693 | s-koirae | u/ml | u/ml | 2296 | 2167 | 62% | name+unit+values | 0 | [0.01, 0.03, 0.06, 0.12, 0.25, 0.53, 1.14, 2.7, 8.9] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[224];A[692];H[353] |  |  |  | Serum |  | Dog dander IgE Ab [Units/volume] in Serum |
| 1694 | s-koirae |  |  | 1426 | 1324 | 38% | name+values | 80.22 | [0.02, 0.04, 0.12, 0.25, 0.46, 0.89, 2, 5.86, 11.7] | AF[0,0.35] AM[0,0.35] MF[0,0.35] MM[,0.35] | N[219];A[79];H[106] | ABOVE 2%, BELOW 44% |  |  | Serum |  | Dog dander IgE Ab [Units/volume] in Serum |
| 1695 | s-koivspe | u/ml | u/ml | 788 | 744 | 75% | name+unit+values | 8.12 | [0.01, 0.1, 0.31, 0.87, 2.15, 4.85, 9.9, 17, 40.9] |  | N[6];A[377] |  |  |  | Serum |  | White birch IgE Ab [Units/volume] in Serum |
| 1696 | s-koivspe |  |  | 265 | 255 | 25% | name+values | 74.72 | [0.15, 0.38, 0.88, 1.35, 3.25, 6.17, 9.23, 12.8, 44.4] |  | A[24] | ABOVE 5%, BELOW 62% |  |  | Serum |  | White birch IgE Ab [Units/volume] in Serum |
| 1697 | s-kors/r | nmol/l | nmol/l | 1204 | 1030 | 81% | name+unit+values | 0 | [25, 31, 36, 42, 49, 60, 76, 106, 208] |  | N[7] |  |  |  | Serum |  | Cortisol [Moles/volume] in Serum or Plasma --post dose dexamethasone |
| 1698 | s-kors/r |  |  | 280 | 271 | 19% | name | 100 |  |  |  | BELOW 42% |  |  | Serum |  | Cortisol [Moles/volume] in Serum or Plasma --post dose dexamethasone |
| 1699 | s-korsol | nmol/l | nmol/l | 49018 | 22429 | 95% | name+unit+values | 0 | [139, 245, 308, 359, 408, 457, 513, 583, 693] | AF[150,650] AM[150,650] MF[150,650] MM[150,650] | N[14500];A[5044];L[832];LL[727];H[3751] |  | S -Kortisoli |  | Serum |  | Cortisol [Moles/volume] in Serum or Plasma |
| 1700 | s-korsol |  |  | 2353 | 1697 | 5% | name | 100 |  | AF[150,650] AM[150,650] MF[150,650] | N[38];A[789];L[129];LL[229];H[17] | ABOVE <1%, BELOW 53% | S -Kortisoli |  | Serum |  | Cortisol [Moles/volume] in Serum or Plasma |
| 1701 | s-kortisoli | nmol/l | nmol/l | 821 | 367 | 98% | name+unit+values | 0 | [189, 331, 396, 440, 487, 531, 590, 654, 778] | AF[150,650] | N[17];A[239] |  |  |  | Serum |  | Cortisol [Moles/volume] in Serum or Plasma |
| 1702 | s-m-komp1 | g/l | g/l | 250 | 17 | 98% | name+unit | 0 |  |  | A[250] |  |  |  | Serum |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1703 | s-mkomp-1 | g/l | g/l | 38717 | 15913 | 99% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.7, 2.5, 5.9, 12.3] | AF[0,0] AM[0,0] MF[0,0] | N[11199];A[6302];H[7285] |  |  |  | Serum |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1704 | s-mkomp-1 |  |  | 565 | 431 | 1% | name | 100 |  |  | N[19] |  |  |  | Serum |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1705 | s-mkomp-2 | g/l | g/l | 31414 | 13265 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[0,0] AM[0,0] MF[0,0] | N[14617];A[666];H[1077] |  |  |  | Serum |  | M-protein 2 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1706 | s-mkomp-2 |  |  | 761 | 521 | 2% | name | 100 |  |  | N[19] |  |  |  | Serum |  | M-protein 2 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1707 | s-mkomp-3 | g/l | g/l | 29807 | 12419 | 95% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[0,0] AM[0,0] MF[0,0] | N[15358];A[122];H[205] |  |  |  | Serum |  | M-protein 3 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1708 | s-mkomp-3 |  |  | 1545 | 921 | 5% | name | 100 |  |  | N[19] |  |  |  | Serum |  | M-protein 3 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1709 | s-mkomp-4 | g/l | g/l | 29682 | 12317 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[0,0] AM[0,0] MF[0,0] | N[15512] |  |  |  | Serum |  | M-protein 4 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1710 | ts-kiire |  |  | 720 | 556 | 100% | name | 100 |  |  | A[243] |  |  |  | Tissue |  |  |

