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
Here is group 146.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010959 | Adenovirus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 1,260 |
| 3007635 | Dengue virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3027721 | Dengue virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3043463 | Varicella zoster virus IgG and IgM panel - Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3030869 | Rubella virus IgG and IgM panel - Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3015147 | Influenza virus A IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 1,120 |
| 3016413 | Influenza virus B IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 1,320 |
| 3013137 | Measles virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 17,310 |
| 3013927 | Measles virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 33,290 |
| 3020679 | Measles virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 4,980 |
| 46235939 | Mumps virus IgG and IgM panel - Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3009308 | Rubella virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 6,520 |
| 3011268 | Mumps virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,240 |
| 3035523 | Parainfluenza virus 1 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3009550 | Parvovirus B19 IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3006120 | Parvovirus B19 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 9,390 |
| 3030572 | Parvovirus B19 IgG and IgM panel - Serum | LOINC | TRUE |  | 1.000 | 2,090 |
| 3008321 | Parvovirus B19 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 5,800 |
| 3013027 | Respiratory syncytial virus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3028491 | Respiratory syncytial virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3016999 | Rubella virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 127,220 |
| 3022575 | Varicella zoster virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 47,230 |
| 3012561 | Varicella zoster virus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3036419 | Varicella zoster virus IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 0 |
| 3016065 | Varicella zoster virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 6,460 |
| 3012284 | Measles virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.974 | 8,000 |
| 3014994 | Measles virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.973 | 4,840 |
| 3015828 | Influenza virus B Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3002224 | Coxsackievirus B IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 0 |
| 3012321 | Varicella zoster virus IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 2,340 |
| 3028498 | Mumps virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.970 | 150,710 |
| 3023555 | Coxsackievirus B5 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 0 |
| 3024195 | Respiratory syncytial virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.970 | 0 |
| 3032654 | Enterovirus IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 0 |
| 3035300 | Varicella zoster virus IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.969 | 0 |
| 3013339 | Measles virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.969 | 278,700 |
| 3005293 | Parainfluenza virus 1 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 0 |
| 3026711 | Varicella zoster virus Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.968 | 0 |
| 3023895 | Varicella zoster virus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.968 | 650,280 |
| 40761849 | Varicella zoster virus IgG Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.967 | 2,360 |
| 3017527 | Rubella virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.967 | 40,910 |
| 3024338 | Parvovirus B19 IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 1,200 |
| 3048901 | Influenza virus B IgG Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.965 | 0 |
| 3027272 | Dengue virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 1,700 |
| 3017749 | Varicella zoster virus IgG Ab [Units/volume] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 0 |
| 42868421 | Varicella zoster virus IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.964 | 0 |
| 1001779 | Varicella zoster virus Ab.IgM+total [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.964 | 0 |
| 3025154 | Coxsackievirus B5 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 0 |
| 3022386 | Varicella zoster virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.963 | 528,850 |
| 3051600 | Influenza virus B IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.963 | 0 |
| 3016636 | Influenza virus B IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.962 | 1,280 |
| 3005245 | Varicella zoster virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 6,500 |
| 3006573 | Measles virus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 364,790 |
| 3041248 | Adenovirus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 0 |
| 3007375 | Measles virus IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 0 |
| 3052509 | Influenza virus A IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.961 | 0 |
| 3010672 | Adenovirus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.961 | 0 |
| 3013750 | Rubella virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.960 | 283,380 |
| 3020457 | Parvovirus B19 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 107,600 |
| 3001651 | Herpes virus 6 IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 0 |
| 3016461 | Rubella virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 77,870 |
| 3009871 | Measles virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.959 | 0 |
| 3031468 | Measles virus IgG and IgM Qn panel - Serum | LOINC | TRUE |  | 0.959 | 0 |
| 3022717 | Dengue virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.958 | 0 |
| 3008560 | Mumps virus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.958 | 2,650 |
| 3017889 | European tick borne encephalitis virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 0 |
| 3003122 | Herpes virus 6 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 2,010 |
| 3034368 | Herpes virus 6 IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.957 | 0 |
| 3012988 | Dengue virus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 2,340 |
| 3027410 | Respiratory syncytial virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 58,520 |
| 3012220 | Varicella zoster virus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.955 | 20,630 |
| 3010937 | Rubella virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.955 | 169,320 |
| 3048553 | Influenza virus A IgG Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.954 | 0 |
| 3031472 | Herpes virus 6 IgG and IgM panel - Serum | LOINC | TRUE |  | 0.954 | 0 |
| 3035903 | Mumps virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.954 | 67,470 |
| 3041187 | Herpes virus 6 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.954 | 0 |
| 3019014 | Varicella zoster virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 69,560 |
| 3015064 | Parvovirus B19 IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.953 | 0 |
| 3018696 | Sindbis virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.953 | 0 |
| 3018940 | Influenza virus B Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 0 |
| 3014150 | Varicella zoster virus Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.953 | 0 |
| 3032041 | Measles virus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.952 | 0 |
| 3002484 | Dengue virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 0 |
| 3006410 | Parvovirus B19 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.951 | 2,410 |
| 3008907 | Influenza virus A IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.951 | 1,300 |
| 3013969 | Varicella zoster virus IgG Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 0 |
| 3011564 | Rubella virus IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 1,635,300 |
| 3014742 | Influenza virus A Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 0 |
| 3019941 | Measles virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 124,160 |
| 3046150 | Varicella zoster virus IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.949 | 0 |
| 46236099 | Mumps virus IgG and IgM index panel - Serum | LOINC | TRUE |  | 0.948 | 0 |
| 3001120 | Coxsackievirus B IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3037644 | Dengue virus IgG and IgM panel - Serum by Immunoassay | LOINC | TRUE |  | 0.947 | 0 |
| 3022943 | Coxsackievirus B2 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 3038217 | Adenovirus Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 3043961 | Parvovirus B19 IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.946 | 4,510 |
| 3000631 | Herpes virus 6 IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 3042683 | Measles virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 24,270 |
| 3016518 | Coxsackievirus B1 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 3004318 | Varicella zoster virus IgG Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.945 | 0 |
| 3035217 | Parainfluenza virus 2 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.944 | 0 |
| 3007221 | Parvovirus B19 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.943 | 0 |
| 36305540 | Dengue virus IgG and IgM panel - Serum Qualitative | LOINC | TRUE |  | 0.943 | 0 |
| 3026515 | Parvovirus B19 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.943 | 9,490 |
| 1176488 | Measles virus IgG and IgM Ql panel - Serum | LOINC | TRUE |  | 0.943 | 0 |
| 3053332 | Influenza virus B IgA Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.943 | 0 |
| 3004655 | Varicella zoster virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.943 | 131,930 |
| 3016294 | Coxsackievirus A IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3025861 | Parainfluenza virus 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3009677 | Dengue virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 2,130 |
| 3002679 | Coxsackievirus B4 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 0 |
| 3021573 | Parainfluenza virus 3 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 0 |
| 3009273 | Parvovirus B19 IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.940 | 0 |
| 3039965 | Coxsackievirus B IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 3037241 | Varicella zoster virus IgM Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.939 | 0 |
| 3026215 | Coxsackievirus B Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 0 |
| 3038866 | Parvovirus B19 IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.939 | 0 |
| 3000532 | Coxsackievirus B3 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 3003111 | Measles virus IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.938 | 9,940 |
| 3043257 | Herpes virus 6 IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.938 | 0 |
| 43055230 | Influenza virus B IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.937 | 0 |
| 3011781 | Mumps virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.937 | 373,010 |
| 1259730 | Varicella zoster virus IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.936 | 0 |
| 646147 | Varicella zoster virus IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.936 | 0 |
| 3003220 | Varicella zoster virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.935 | 12,650 |
| 3019081 | Respiratory syncytial virus IgG Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.935 | 0 |
| 3049879 | Influenza virus B IgM Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.935 | 0 |
| 3041301 | Herpes virus 6 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.935 | 14,980 |
| 36031160 | Varicella zoster virus IgG Ab [Units/volume] in Specimen by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.934 | 0 |
| 36031875 | Tick-borne encephalitis virus IgM Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.934 | 0 |
| 3004721 | European tick borne encephalitis virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.934 | 0 |
| 3006522 | Measles virus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 2,140 |
| 3032029 | Measles virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.933 | 320,810 |
| 3024981 | Mumps virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.933 | 4,800 |
| 3000212 | Varicella zoster virus IgG Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 15,560 |
| 646703 | Parainfluenza virus 1 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.932 | 0 |
| 3002026 | Herpes virus 6 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 0 |
| 3011172 | Rubella virus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 15,310 |
| 3027937 | Measles virus IgG Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 0 |
| 648538 | Varicella zoster virus IgM Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.931 | 0 |
| 3028395 | Coxsackievirus A Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 3052846 | Influenza virus B IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.930 | 0 |
| 3012141 | Coxsackievirus B2 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 3010655 | Herpes virus 6 IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.929 | 0 |
| 3009662 | Adenovirus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.929 | 4,120 |
| 3027774 | Influenza virus A Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 48,980 |
| 3040191 | Adenovirus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 0 |
| 3009678 | Varicella zoster virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.928 | 160,990 |
| 3005739 | European tick borne encephalitis virus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 0 |
| 3034676 | Varicella zoster virus IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.927 | 0 |
| 1259720 | Varicella zoster virus IgA Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.927 | 0 |
| 3025919 | Coxsackievirus B1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3005028 | Coxsackievirus B6 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3042091 | Rubella virus Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 35,030 |
| 3051272 | Parvovirus B19 IgG Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.926 | 0 |
| 3024489 | Varicella zoster virus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.926 | 101,380 |
| 3024099 | Coxsackievirus A2 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 0 |
| 43055231 | Influenza virus A IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.924 | 0 |
| 42868414 | European tick borne encephalitis virus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.924 | 0 |
| 3035716 | Adenovirus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.924 | 0 |
| 42868415 | European tick borne encephalitis virus IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.924 | 0 |
| 3049675 | Varicella zoster virus Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 1,480 |
| 649110 | Measles virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.923 | 0 |
| 3010414 | Dengue virus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 2,730 |
| 3020929 | Rubella virus IgG Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.922 | 1,160 |
| 3005443 | Influenza virus B IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.922 | 0 |
| 3027537 | Coxsackievirus B IgG Ab [Units/volume] in Serum by Neutralization test | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 0 |
| 3050350 | Influenza virus A IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.921 | 0 |
| 3007647 | Enterovirus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 649275 | Dengue virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.921 | 0 |
| 3040263 | Coxsackievirus B IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 3034339 | Parainfluenza virus 2 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.921 | 0 |
| 3022580 | Parainfluenza virus 3 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 647544 | Respiratory syncytial virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.921 | 0 |
| 647335 | Influenza virus B IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.920 | 0 |
| 3041575 | Herpes virus 6 IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.920 | 0 |
| 3014661 | Parvovirus B19 IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.920 | 0 |
| 3018589 | Mumps virus Ag [Presence] in Serum | LOINC | TRUE |  | 0.920 | 0 |
| 3010448 | Parainfluenza virus 2 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.920 | 0 |
| 3007621 | Rubella virus IgM Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.919 | 0 |
| 3004512 | Rubella virus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.919 | 26,240 |
| 3020438 | Influenza virus B Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.919 | 0 |
| 36031432 | Sindbis virus IgM Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.918 | 0 |
| 40762488 | Echovirus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.918 | 0 |
| 649057 | Parvovirus B19 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.918 | 0 |
| 21494893 | Varicella zoster virus IgG and IgM panel - Serum or Plasma Qualitative | LOINC | TRUE |  | 0.918 | 0 |
| 3033584 | Dengue virus IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.918 | 0 |
| 3034468 | Parainfluenza virus 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.917 | 0 |
| 3028479 | European tick borne encephalitis virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.917 | 0 |
| 649597 | Coxsackievirus B5 Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.917 | 0 |
| 3049833 | Influenza virus A IgA Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.917 | 0 |
| 3023613 | Influenza virus A IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.916 | 0 |
| 3038128 | Respiratory syncytial virus IgM Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.916 | 0 |
| 3046808 | Parainfluenza virus 1 Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.916 | 0 |
| 3050404 | Influenza virus A IgM Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.916 | 0 |
| 645375 | Varicella zoster virus Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.915 | 0 |
| 3023365 | Varicella zoster virus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.915 | 0 |
| 3018867 | Mumps virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.915 | 118,830 |
| 3025799 | Dengue virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.915 | 0 |
| 3037590 | Respiratory syncytial virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.915 | 0 |
| 3041379 | Herpes virus 6 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 0 |
| 3008850 | Measles virus Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.914 | 46,580 |
| 3037509 | Coxsackievirus B5 Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.914 | 0 |
| 3022711 | Measles virus IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.913 | 6,020 |
| 3017186 | Dengue virus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.913 | 0 |
| 36031171 | Tick-borne encephalitis virus IgG Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.913 | 0 |
| 3036761 | Dengue virus Ag [Presence] in Serum | LOINC | TRUE |  | 0.913 | 0 |
| 3030958 | Respiratory syncytial virus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.912 | 0 |
| 648388 | Mumps virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.912 | 0 |
| 646225 | Influenza virus A IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.912 | 0 |
| 1091524 | Rubella virus IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.912 | 0 |
| 3020147 | Parvovirus B19 IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.912 | 102,120 |
| 3032863 | Rubella virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 72,010 |
| 3001581 | Dengue virus Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.912 | 0 |
| 3037456 | Varicella zoster virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 8,190 |
| 3040735 | Parvovirus B19 IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.911 | 0 |
| 3036668 | Dengue virus 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.911 | 0 |
| 645954 | Rubella virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.911 | 0 |
| 3022758 | Parvovirus B19 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 4,520 |
| 3001365 | Mumps virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 0 |
| 3011115 | Influenza virus A+B Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.910 | 1,100 |
| 3046440 | Herpes virus 6 Ab [Presence] in Serum | LOINC | TRUE |  | 0.910 | 0 |
| 3042986 | Parainfluenza virus 2 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.910 | 0 |
| 645226 | Adenovirus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.909 | 0 |
| 3017047 | European tick borne encephalitis virus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.909 | 0 |
| 3014389 | HTLV I+II Ab [Presence] in Serum | LOINC | TRUE |  | 0.909 | 25,420 |
| 3042715 | Varicella zoster virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.909 | 32,350 |
| 3010630 | Parvovirus B19 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 0 |
| 36305885 | Varicella zoster virus Ag [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.908 | 0 |
| 36303650 | Rubella virus Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.907 | 0 |
| 645926 | Mumps virus IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 3037200 | Dengue virus 2 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 0 |
| 3050429 | Respiratory syncytial virus IgG and IgM panel [Units/volume] - Serum | LOINC | TRUE |  | 0.907 | 0 |
| 647613 | Varicella zoster virus IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 3039226 | Herpes virus 6 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.906 | 0 |
| 3046451 | Rubella virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.905 | 1,060 |
| 3045030 | Measles virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.904 | 22,580 |
| 3028027 | Mumps virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.904 | 0 |
| 647044 | Herpes virus 6 IgM Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.903 | 0 |
| 645220 | Herpes virus 6 IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.903 | 0 |
| 3025587 | Parvovirus B19 IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.903 | 0 |
| 648966 | Measles virus IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.902 | 0 |
| 3043953 | Rubella virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.902 | 121,050 |
| 3045494 | Influenza virus B Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 18,940 |
| 3002715 | Mumps virus IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.900 | 0 |
| 42868418 | European tick borne encephalitis virus IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.900 | 0 |
| 1617098 | Herpes virus 6 IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.900 | 0 |
| 36031964 | Sindbis virus IgG Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.900 | 0 |
| 3039653 | Herpes virus 6 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.899 | 0 |
| 37173745 | Mumps virus IgG antibody in serum qualitative result | SNOMED | TRUE |  | 0.899 | 0 |
| 1761576 | Dengue virus Ab.IgG Panel - Serum, Plasma or Blood | LOINC | TRUE |  | 0.897 | 0 |
| 42868417 | European tick borne encephalitis virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.897 | 0 |
| 1617240 | Herpes virus 6 IgG Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.897 | 0 |
| 3003400 | Herpes simplex virus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.896 | 0 |
| 645110 | European tick borne encephalitis virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.895 | 0 |
| 46236020 | Measles virus IgG associated observations panel - Serum | LOINC | TRUE |  | 0.895 | 0 |
| 3045194 | Adenovirus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.895 | 0 |
| 3038125 | Measles virus Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.894 | 0 |
| 645754 | Herpes virus 6 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3018343 | Dengue virus 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.893 | 0 |
| 3023403 | Dengue virus Ab [Presence] in Specimen | LOINC | TRUE |  | 0.893 | 0 |
| 3017588 | European tick borne encephalitis virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.892 | 0 |
| 3031058 | Herpes virus 6 IgM Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.892 | 0 |
| 3009771 | Influenza virus A Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.892 | 0 |
| 3015830 | HTLV II Ab [Presence] in Serum | LOINC | TRUE |  | 0.891 | 0 |
| 3031659 | Enterovirus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.891 | 0 |
| 3017494 | Dengue virus 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.890 | 0 |
| 3018886 | Dengue virus 3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.890 | 0 |
| 1259614 | European tick borne encephalitis virus IgM Ab [Titer] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.890 | 0 |
| 3005546 | HTLV I Ab [Presence] in Serum | LOINC | TRUE |  | 0.890 | 3,580 |
| 646705 | Influenza virus A Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.890 | 0 |
| 3028805 | Herpes virus 6 IgG Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.889 | 0 |
| 3035846 | HTLV I+II IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.889 | 0 |
| 3034073 | Sindbis virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.889 | 0 |
| 3015057 | Respiratory syncytial virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.889 | 0 |
| 36032218 | Sindbis virus IgA Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.888 | 0 |
| 3037155 | Herpes simplex virus 1 IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.887 | 0 |
| 3010871 | Adenovirus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.886 | 0 |
| 3017848 | HTLV I+II Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.886 | 36,020 |
| 3046464 | Herpes virus 6 IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.886 | 0 |
| 645400 | Herpes virus 6 IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.885 | 0 |
| 646385 | Respiratory syncytial virus IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.885 | 0 |
| 3008586 | Respiratory syncytial virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.885 | 0 |
| 647536 | Adenovirus Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.885 | 0 |
| 44806280 | Sindbis virus IgG antibody measurement | SNOMED | TRUE |  | 0.885 | 0 |
| 3040912 | Adenovirus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.884 | 0 |
| 42868499 | Enterovirus IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.884 | 0 |
| 3043512 | Parainfluenza virus 1 Ab [Titer] in Cerebral spinal fluid by Complement fixation | LOINC | TRUE | 1 | 0.884 | 0 |
| 3025927 | Herpes simplex virus IgG Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.883 | 0 |
| 3040947 | Adenovirus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.883 | 0 |
| 3031482 | Herpes virus 6 IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.882 | 0 |
| 646711 | Parvovirus B19 IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.880 | 0 |
| 42868419 | European tick borne encephalitis virus IgG Ab index [Units/volume] in Serum and CSF by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 0 |
| 3043197 | HTLV I+II p26 Ab [Presence] in Serum | LOINC | TRUE |  | 0.879 | 0 |
| 1092048 | Dengue virus Ab.IgG and IgM and NS1 Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.878 | 0 |
| 3012981 | HTLV I IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.877 | 0 |
| 3008200 | HTLV I+II Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.877 | 8,310 |
| 3021791 | Herpes simplex virus 2 IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 0 |
| 3032878 | Herpes virus 6 IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.876 | 0 |
| 3031416 | Herpes virus 8 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 0 |
| 3034271 | Colorado tick fever virus IgG and IgM panel - Serum | LOINC | TRUE |  | 0.875 | 0 |
| 3047202 | Parvovirus B19 IgG Ab [Ratio] in Serum --1st specimen/2nd specimen | LOINC | TRUE |  | 0.874 | 0 |
| 649055 | European tick borne encephalitis virus IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.874 | 0 |
| 40762487 | Echovirus IgM Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.874 | 0 |
| 3002760 | Herpes simplex virus Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 0 |
| 3009215 | Rubella virus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 1,430 |
| 3033996 | Cytomegalovirus IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.874 | 0 |
| 44816737 | Sindbis virus Ab [Presence] in Serum by Hemagglutination inhibition | LOINC | TRUE |  | 0.873 | 0 |
| 3031491 | Herpes virus 7 IgG and IgM panel - Serum | LOINC | TRUE |  | 0.873 | 0 |
| 3046923 | HTLV I+II gp46 Ab [Presence] in Serum | LOINC | TRUE |  | 0.872 | 0 |
| 3026013 | Measles virus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.872 | 0 |
| 3045875 | HTLV II IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.872 | 0 |
| 649588 | European tick borne encephalitis virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.871 | 0 |
| 3032093 | Cytomegalovirus IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.871 | 0 |
| 3032083 | Borrelia burgdorferi IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.871 | 3,000 |
| 3027731 | Herpes virus 6 IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.870 | 0 |
| 646767 | Enterovirus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.869 | 0 |
| 3036495 | Echovirus 7 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 0 |
| 1616512 | Necrotizing myopathy autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.869 | 0 |
| 3011629 | Cytomegalovirus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 2,920 |
| 3033086 | Enterovirus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.868 | 0 |
| 648909 | Varicella zoster virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.868 | 0 |
| 3046302 | Parvovirus B19 IgG Ab [Ratio] in Serum by Immunoassay --1st specimen/2nd specimen | LOINC | TRUE |  | 0.867 | 0 |
| 3006966 | Herpes virus 6 IgM Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.866 | 0 |
| 646779 | Sindbis virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.865 | 0 |
| 3034000 | Eastern equine encephalitis virus IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.862 | 0 |
| 3014148 | Varicella zoster virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.862 | 82,680 |
| 3014426 | Rubella virus IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.862 | 0 |
| 3013617 | Echovirus 4 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.860 | 0 |
| 42868500 | Enterovirus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.859 | 0 |
| 1091491 | Measles, mumps, rubella and varicella-zoster virus Ab.IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.859 | 0 |
| 3003663 | Parvovirus B19 IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.858 | 0 |
| 37172403 | Varicella zoster virus IgM antibody in CSF qualitative result | SNOMED | TRUE |  | 0.858 | 0 |
| 42868416 | European tick borne encephalitis virus IgM Ab index [Units/volume] in Serum and CSF by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.856 | 0 |
| 40762492 | Echovirus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.856 | 0 |
| 1259690 | Tick-borne Ab panel - Serum | LOINC | TRUE |  | 0.855 | 0 |
| 1617157 | Varicella zoster virus IgG Ab index [Units/volume] in Serum and CSF | LOINC | TRUE | 1 | 0.855 | 0 |
| 42868497 | Enterovirus IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.854 | 0 |
| 40758855 | Borrelia burgdorferi IgA and IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.853 | 0 |
| 1469824 | Tick borne encephalitis virus Ab [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.851 | 0 |
| 3012773 | Powassan virus IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.850 | 0 |
| 3021630 | Parainfluenza virus 1 Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.849 | 0 |
| 43533583 | Mumps virus IgG and IgM [Interpretation] in Serum | LOINC | TRUE |  | 0.848 | 0 |
| 3030363 | Parvovirus B19 IgM Ab [Ratio] in Serum --1st specimen/2nd specimen | LOINC | TRUE |  | 0.847 | 0 |
| 3032364 | Measles virus IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.847 | 0 |
| 40760884 | Colorado tick fever virus IgG and IgM panel [Titer] - Serum | LOINC | TRUE |  | 0.846 | 0 |
| 37172343 | Varicella zoster virus IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.846 | 0 |
| 3025331 | Eastern equine encephalitis virus IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.846 | 0 |
| 3030903 | Western equine encephalitis virus IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.843 | 0 |
| 3022358 | Varicella zoster virus IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.842 | 1,190 |
| 3028890 | Parvovirus B19 IgM Ab [Ratio] in Serum by Immunoassay --1st specimen/2nd specimen | LOINC | TRUE |  | 0.842 | 0 |
| 37020916 | Measles, Mumps and Rubella virus IgG panel [Units/volume] - Serum or Plasma | LOINC | TRUE |  | 0.842 | 0 |
| 44806000 | Human herpes virus 6 IgG antibody measurement | SNOMED | TRUE |  | 0.842 | 0 |
| 3043373 | Measles virus IgG and IgM [Interpretation] in Serum | LOINC | TRUE |  | 0.842 | 1,730 |
| 3035229 | Lymphocytic choriomeningitis virus IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.840 | 0 |
| 3042265 | Echovirus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.839 | 0 |
| 3030881 | Rubella virus IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.839 | 0 |
| 40761831 | Parvovirus B19 IgG and IgM [Interpretation] in Serum | LOINC | TRUE |  | 0.838 | 0 |
| 3011050 | Borrelia burgdorferi IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.838 | 0 |
| 44786689 | Arbovirus IgM panel - Serum | LOINC | TRUE |  | 0.836 | 0 |
| 37172502 | Mumps virus IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.836 | 0 |
| 36031945 | La Crosse virus Ab.IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.835 | 0 |
| 36304509 | Borrelia burgdorferi IgG and IgM panel - Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.833 | 0 |
| 36031995 | Saint Louis encephalitis virus IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.833 | 0 |
| 3038778 | Dengue virus IgG and IgM [Interpretation] in Serum | LOINC | TRUE |  | 0.832 | 0 |
| 1616570 | Borrelia burgdorferi IgG and IgM panel - Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.830 | 0 |
| 647280 | Myositis specific Ab panel - Serum or Plasma | LOINC | FALSE |  | 0.827 | 0 |
| 1616350 | Herpes virus 8 IgG and IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.827 | 0 |
| 3032071 | Borrelia burgdorferi IgG and IgM panel - Serum | LOINC | TRUE |  | 0.827 | 12,610 |
| 40758531 | West Nile virus IgG and IgM panel - Serum | LOINC | TRUE |  | 0.825 | 0 |
| 44806274 | Tick borne encephalitis virus IgG antibody measurement | SNOMED | TRUE |  | 0.825 | 0 |
| 3042582 | Sindbis virus Ab [Titer] in Serum by Hemagglutination inhibition | LOINC | TRUE | 1 | 0.823 | 0 |
| 37172519 | Parvovirus B19 IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.819 | 0 |
| 3013631 | Dengue virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.818 | 0 |
| 1001837 | Chikungunya virus Ab.IgM and IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.811 | 0 |
| 37172273 | Parvovirus B19 IgG antibody in serum qualitative result | SNOMED | TRUE |  | 0.811 | 0 |
| 3032044 | Babesia microti IgG and IgM panel - Serum | LOINC | TRUE |  | 0.805 | 1,350 |
| 3005402 | Barmah forest virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.803 | 0 |
| 1175885 | Herpes simplex virus 1 and 2 Ab.IgG and IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.801 | 0 |
| 36660106 | Myelopathy autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.790 | 0 |
| 1616798 | Myasthenia gravis and Lambert-Eaton syndrome autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.779 | 0 |
| 40758290 | Adenovirus IgG and IgM panel - Serum | LOINC | TRUE |  | 0.776 | 0 |
| 40758526 | Short myasthenia gravis panel - Serum | LOINC | TRUE |  | 0.772 | 0 |
| 36303714 | Connective tissue autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.763 | 0 |
| 36031541 | Sindbis virus neutralizing antibody [Titer] in Specimen by Neutralization test | LOINC | TRUE | 1 | 0.751 | 0 |
| 1176416 | Thymoma and myasthenia gravis antibody panel - Serum | LOINC | TRUE |  | 0.739 | 0 |
| 43055089 | Myosin Ab [Presence] in Serum or Plasma by Immunoblot | LOINC | TRUE |  | 0.732 | 0 |
| 1175673 | Myeloperoxidase Ab.IgG and Proteinase 3 Ab.IgG Panel - Serum | LOINC | TRUE |  | 0.731 | 0 |
| 1988361 | Dysautonomia autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.731 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6592 | li-adenabg |  |  | 215 | 206 | 100% | name | 100 |  |  |  | BELOW 93% | Li-Adenovirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Adenovirus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 6593 | li-cob5abg |  |  | 167 | 160 | 100% | name | 100 |  |  |  | BELOW 95% |  | Coxsackie B5 -virus, IgG-vasta-aineet | Cerebrospinal fluid |  | Coxsackievirus B5 IgG Ab [Units/volume] in Cerebral spinal fluid |
| 6594 | li-evirabg |  |  | 494 | 451 | 99% | name | 100 |  |  | N[6] | NEG 3%, BELOW 95% | Li-Enterovirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Enterovirus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 6595 | li-hhv6abg |  |  | 289 | 275 | 95% | name | 100 |  |  | N[6] | BELOW 96% | Li-Human herpesvirus-6, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Human herpesvirus 6 IgG Ab [Units/volume] in Cerebral spinal fluid |
| 6596 | li-hhv6abm |  |  | 303 | 289 | 100% | name | 100 |  |  | N[7] | NEG 98% | Li-Human herpesvirus-6, IgM-vasta-aineet |  | Cerebrospinal fluid |  | Human herpesvirus 6 IgM Ab [Presence] in Cerebral spinal fluid |
| 6597 | li-infaabg |  |  | 240 | 226 | 86% | name | 100 |  |  |  | BELOW 87% | Li-Influenssa A -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Influenza virus A IgG Ab [Units/volume] in Cerebral spinal fluid |
| 6598 | li-infbabg |  |  | 258 | 245 | 93% | name | 100 |  |  |  | BELOW 90% | Li-Influenssa B -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Influenza virus B IgG Ab [Units/volume] in Cerebral spinal fluid |
| 6599 | li-pin1abg |  |  | 161 | 154 | 96% | name | 100 |  |  |  | BELOW 85% | Li-Parainfluenssa 1 -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Parainfluenza virus 1 IgG Ab [Units/volume] in Cerebral spinal fluid |
| 6600 | li-rsvabg |  |  | 209 | 202 | 95% | name | 100 |  |  |  | BELOW 86% | Li-RS-virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Respiratory syncytial virus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 6601 | li-tbeab |  |  | 1090 | 1034 | 100% | name | 100 |  |  | N[182] |  | Li-Puutiaisaivokuumevirus, vasta-aineet |  | Cerebrospinal fluid |  | Tick-borne encephalitis virus IgG and IgM panel - Cerebral spinal fluid |
| 6602 | li-tbeabg |  |  | 654 | 613 | 100% | name | 100 |  |  | N[52] | POS 8%, NEG 29%, BELOW 61% | Li-Puutiaisaivokuumevirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Tick-borne encephalitis virus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 6603 | li-tbeabm |  |  | 1361 | 1259 | 100% | name | 100 |  |  | N[162];A[53] | POS 5%, NEG 92% | Li-Puutiaisaivokuumevirus, IgM-vasta-aineet |  | Cerebrospinal fluid |  | Tick-borne encephalitis virus IgM Ab [Presence] in Cerebral spinal fluid |
| 6604 | li-vzvab |  |  | 646 | 570 | 100% | name | 100 |  |  | N[7] |  | Li-Vesirokkovirus, vasta-aineet |  | Cerebrospinal fluid |  | Varicella zoster virus IgG and IgM panel - Cerebral spinal fluid |
| 6605 | li-vzvabg |  |  | 1117 | 1017 | 92% | name | 100 |  |  | N[7] | NEG 22%, ABOVE <1%, BELOW 69% | Li-Vesirokkovirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Varicella zoster virus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 6606 | li-vzvabm |  |  | 1208 | 1094 | 100% | name | 100 |  |  | N[11] | NEG 95%, BELOW <1% | Li-Vesirokkovirus, IgM-vasta-aineet |  | Cerebrospinal fluid |  | Varicella zoster virus IgM Ab [Presence] in Cerebral spinal fluid |
| 6607 | s-adenabg | eiu | eiu | 240 | 225 | 89% | name+unit+values | 1.25 | [29, 40, 47, 56, 67, 77, 88, 100, 123] |  |  |  | S -Adenovirus, IgG-vasta-aineet |  | Serum |  | Adenovirus IgG Ab [Units/volume] in Serum |
| 6608 | s-cob5abg | eiu | eiu | 177 | 165 | 79% | name+unit+values | 1.69 | [23, 26, 33, 38, 42, 50, 62, 72, 85] |  |  |  | S -Coxsackie B5 -virus, IgG-vasta-aineet |  | Serum |  | Coxsackievirus B5 IgG Ab [Units/volume] in Serum |
| 6609 | s-dengab |  |  | 249 | 220 | 100% | name | 100 |  |  | N[10] |  | S -Denguevirus, vasta-aineet |  | Serum |  | Dengue virus IgG and IgM panel - Serum |
| 6610 | s-dengabg |  |  | 393 | 357 | 90% | name | 100 |  |  | N[26] | NEG 9%, ABOVE 3%, BELOW 84% | S -Denguevirus, IgG-vasta-aineet |  | Serum |  | Dengue virus IgG Ab [Units/volume] in Serum |
| 6611 | s-dengabm |  |  | 429 | 386 | 100% | name | 100 |  |  | N[30];A[13] | POS 7%, NEG 89% | S -Denguevirus, IgM-vasta-aineet |  | Serum |  | Dengue virus IgM Ab [Presence] in Serum |
| 6612 | s-evirabg | eiu | eiu | 280 | 261 | 56% | name+unit+values | 0.71 | [13, 20, 24, 30, 35, 43, 56, 71, 90] |  |  |  | S -Enterovirus, IgG-vasta-aineet |  | Serum |  | Enterovirus IgG Ab [Units/volume] in Serum |
| 6613 | s-evirabg |  |  | 220 | 208 | 44% | name | 89.55 |  |  |  | BELOW 82% | S -Enterovirus, IgG-vasta-aineet |  | Serum |  | Enterovirus IgG Ab [Units/volume] in Serum |
| 6614 | s-hhv6ab |  |  | 692 | 547 | 100% | name | 100 |  |  | N[84] |  | S -Human herpes -virus 6, vasta-aineet |  | Serum |  | Human herpesvirus 6 IgG and IgM panel - Serum |
| 6615 | s-hhv6abg | eiu | eiu | 777 | 682 | 73% | name+unit+values | 0 | [26, 40, 52, 65, 79, 91, 103, 123, 149] |  | N[51] |  | S -Human herpesvirus-6, IgG-vasta-aineet |  | Serum |  | Human herpesvirus 6 IgG Ab [Units/volume] in Serum |
| 6616 | s-hhv6abg |  |  | 287 | 245 | 27% | name | 97.56 |  |  | N[36] | POS 17%, NEG 3%, ABOVE 29%, BELOW 39% | S -Human herpesvirus-6, IgG-vasta-aineet |  | Serum |  | Human herpesvirus 6 IgG Ab [Units/volume] in Serum |
| 6617 | s-hhv6abm |  |  | 1067 | 900 | 100% | name | 100 |  |  | N[90] | POS 6%, NEG 89% | S -Human herpesvirus-6, IgM-vasta-aineet |  | Serum |  | Human herpesvirus 6 IgM Ab [Presence] in Serum |
| 6618 | s-htlvab |  |  | 1300 | 987 | 100% | name | 100 |  |  | N[245] | NEG 99% | S -Human T-cell leukemiavirus, vasta-aineet |  | Serum |  | Human T-cell lymphotropic virus I+II Ab [Presence] in Serum |
| 6619 | s-infaabg | eiu | eiu | 288 | 270 | 79% | name+unit+values | 0 | [44, 66, 80, 93, 100, 110, 120, 133, 151] |  | N[8] |  | S -Influenssa A -virus, IgG-vasta-aineet |  | Serum |  | Influenza virus A IgG Ab [Units/volume] in Serum |
| 6620 | s-infbabg | eiu | eiu | 203 | 189 | 91% | name+unit+values | 0 | [28, 39, 49, 55, 69, 81, 94, 118, 146] |  |  |  | S-Influenssa B -virus, IgG-vasta-aineet |  | Serum |  | Influenza virus B IgG Ab [Units/volume] in Serum |
| 6621 | s-morbab |  |  | 1165 | 1099 | 100% | name | 100 |  |  | N[357] |  | S -Tuhkarokkovirus, vasta-aineet |  | Serum |  | Measles virus IgG and IgM panel - Serum |
| 6622 | s-morbabg | au/ml | au/ml | 102 | 101 | 5% | name+unit+values | 0 | [12.1, 29.1, 51.5, 62.8, 80.8, 113, 146, 172, 215] |  | N[38];A[16];H[8] |  | S -Tuhkarokkovirus, IgG-vasta-aineet |  | Serum |  | Measles virus IgG Ab [Units/volume] in Serum |
| 6623 | s-morbabg | titre | titre | 300 | 299 | 14% | name+unit+values | 0 | [320, 640, 1280, 1280, 2560, 2560, 5120, 5120, 10240] |  | N[43] |  | S -Tuhkarokkovirus, IgG-vasta-aineet |  | Serum |  | Measles virus IgG Ab [Titer] in Serum |
| 6624 | s-morbabg |  |  | 1695 | 1602 | 81% | name | 98.53 |  |  | N[662];A[63] | POS 63%, NEG 6%, ABOVE 19%, BELOW 2% | S -Tuhkarokkovirus, IgG-vasta-aineet |  | Serum |  | Measles virus IgG Ab in Serum |
| 6625 | s-morbabm |  |  | 1059 | 1022 | 100% | name | 100 |  |  | N[338] | NEG 92% | S -Tuhkarokkovirus, IgM-vasta-aineet |  | Serum |  | Measles virus IgM Ab [Presence] in Serum |
| 6626 | s-myosab |  |  | 2991 | 2687 | 100% | name | 100 |  |  | N[386];A[19] | NEG <1% | S -Myosiittitutkimus, vasta-aineet |  | Serum |  | Myositis Ab panel - Serum |
| 6627 | s-myosiittitutkimus,vasta-aineet |  |  | 337 | 297 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Myositis Ab panel - Serum |
| 6628 | s-paroab |  |  | 226 | 207 | 100% | name | 100 |  |  | N[58] |  | S -Sikotautivirus, vasta-aineet |  | Serum |  | Mumps virus IgG and IgM panel - Serum |
| 6629 | s-paroabg |  |  | 197 | 187 | 61% | name | 92.39 |  |  | N[50];A[32] | POS 37%, NEG 16%, ABOVE 14%, BELOW 20% | S -Sikotautivirus, IgG-vasta-aineet |  | Serum |  | Mumps virus IgG Ab in Serum |
| 6630 | s-paroabm |  |  | 212 | 203 | 100% | name | 100 |  |  | N[49] | POS 3%, NEG 85% | S -Sikotautivirus, IgM-vasta-aineet |  | Serum |  | Mumps virus IgM Ab [Presence] in Serum |
| 6631 | s-parvab |  |  | 3284 | 2545 | 100% | name | 100 |  |  | N[452];A[26] |  | S -Parvovirus, vasta-aineet |  | Serum |  | Parvovirus B19 IgG and IgM panel - Serum |
| 6632 | s-parvabg | index | index | 250 | 234 | 8% | name+unit+values | 0.4 | [10, 16, 23, 26, 30, 33, 37, 40, 43] | AF[0,0.9] | N[6];A[79];H[19] |  | S -Parvovirus, IgG-vasta-aineet |  | Serum |  | Parvovirus B19 IgG Ab [Ratio] in Serum |
| 6633 | s-parvabg | titre | titre | 561 | 470 | 18% | name+unit+values | 0 | [200, 400, 800, 800, 800, 1600, 1600, 1600, 1600] |  | N[59];A[19] |  | S -Parvovirus, IgG-vasta-aineet |  | Serum |  | Parvovirus B19 IgG Ab [Titer] in Serum |
| 6634 | s-parvabg |  |  | 2218 | 1740 | 70% | name+values | 92.11 | [4.6, 10, 27, 46.7, 200, 400, 800, 1600, 1600] | AF[0,0.9] | N[391];A[130];H[44] | POS 13%, NEG 16%, ABOVE 11%, BELOW 48% | S -Parvovirus, IgG-vasta-aineet |  | Serum |  | Parvovirus B19 IgG Ab [Units/volume] in Serum |
| 6635 | s-parvabm |  |  | 3154 | 2543 | 100% | name | 99.49 |  |  | N[435];A[20] | POS 2%, NEG 92%, BELOW <1% | S -Parvovirus, IgM-vasta-aineet |  | Serum |  | Parvovirus B19 IgM Ab [Presence] in Serum |
| 6636 | s-parvovirus,iggvasta-aineet |  |  | 189 | 142 | 83% | name | 100 |  | AF[,2] | N[10];A[31] | POS 25%, NEG 33%, ABOVE 4%, BELOW 21% |  |  | Serum |  | Parvovirus B19 IgG Ab [Units/volume] in Serum |
| 6637 | s-parvovirus,igmvasta-aineet |  |  | 229 | 178 | 100% | name | 100 |  |  | N[10] | NEG 74% |  |  | Serum |  | Parvovirus B19 IgM Ab [Presence] in Serum |
| 6638 | s-parvovirus,vasta-aineet |  |  | 222 | 167 | 100% | name | 100 |  |  | N[9] |  |  |  | Serum |  | Parvovirus B19 IgG and IgM panel - Serum |
| 6639 | s-pin1abg | eiu | eiu | 209 | 195 | 96% | name+unit+values | 1.44 | [51, 66, 79, 88, 96, 107, 115, 128, 146] |  |  |  | S -Parainfluenssa 1 -virus, IgG-vasta-aineet |  | Serum |  | Parainfluenza virus 1 IgG Ab [Units/volume] in Serum |
| 6640 | s-puutiaisenkefaliittivirus,vasta-aineet |  |  | 116 | 109 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Tick-borne encephalitis virus IgG and IgM panel - Serum |
| 6641 | s-rsvabg | eiu | eiu | 136 | 127 | 100% | name+unit+values | 0 | [37, 48, 50, 54, 59, 66, 73, 79, 89] |  |  |  |  | RS-virus, IgG-vasta-aineet; -RS virus, IgG-vasta-aineet | Serum |  | Respiratory syncytial virus IgG Ab [Units/volume] in Serum |
| 6642 | s-rubeab |  |  | 400 | 367 | 100% | name | 100 |  |  | N[112] |  | S -Vihurirokkovirus, vasta-aineet |  | Serum |  | Rubella virus IgG and IgM panel - Serum |
| 6643 | s-rubeabg | iu/ml | iu/ml | 330 | 318 | 64% | name+unit+values | 0 | [16, 23, 29, 37, 49, 65, 82, 111, 180] |  | N[184] |  | S -Vihurirokkovirus, IgG-vasta-aineet |  | Serum |  | Rubella virus IgG Ab [Units/volume] in Serum |
| 6644 | s-rubeabg |  |  | 101 | 99 | 20% | name | 72.28 |  |  | N[33] | ABOVE 23%, BELOW 40% | S -Vihurirokkovirus, IgG-vasta-aineet |  | Serum |  | Rubella virus IgG Ab [Units/volume] in Serum |
| 6645 | s-rubeabm |  |  | 382 | 363 | 100% | name | 100 |  |  | N[107] | NEG 89% | S -Vihurirokkovirus, IgM-vasta-aineet |  | Serum |  | Rubella virus IgM Ab [Presence] in Serum |
| 6646 | s-sindab |  |  | 1126 | 913 | 100% | name | 100 |  |  | N[135] | POS 2% | S -Sindbis-virus, vasta-aineet |  | Serum |  | Sindbis virus IgG and IgM panel - Serum |
| 6647 | s-sindabg |  |  | 998 | 860 | 96% | name | 99.2 |  |  | N[127];A[95] | POS 19%, NEG 54%, BELOW 19% | S -Sindbis-virus, IgG-vasta-aineet |  | Serum |  | Sindbis virus IgG Ab in Serum |
| 6648 | s-sindabm |  |  | 1043 | 892 | 100% | name | 100 |  |  | N[139];A[53] | POS 14%, NEG 75% | S -Sindbis-virus, IgM-vasta-aineet |  | Serum |  | Sindbis virus IgM Ab [Presence] in Serum |
| 6649 | s-tbeab |  |  | 2586 | 2277 | 100% | name | 100 |  |  | N[461];A[9] |  | S -Puutiaisaivokuumevirus, vasta-aineet |  | Serum |  | Tick-borne encephalitis virus IgG and IgM panel - Serum |
| 6650 | s-tbeabg | ru/ml | ru/ml | 105 | 92 | 5% | name+unit+values | 0 | [19, 27, 35, 42, 67, 89, 124, 142, 160] |  |  |  | S -Puutiaisaivokuumevirus, IgG-vasta-aineet |  | Serum |  | Tick-borne encephalitis virus IgG Ab [Units/volume] in Serum |
| 6651 | s-tbeabg |  |  | 1722 | 1550 | 89% | name | 99.3 |  | AF[,16] AM[,16] | N[483];A[50] | POS 7%, NEG 20%, ABOVE 3%, BELOW 43% | S -Puutiaisaivokuumevirus, IgG-vasta-aineet |  | Serum |  | Tick-borne encephalitis virus IgG Ab [Units/volume] in Serum |
| 6652 | s-tbeabm |  |  | 2649 | 2353 | 99% | name | 98.23 |  |  | N[414];A[114] | POS 7%, NEG 89% | S -Puutiaisaivokuumevirus, IgM-vasta-aineet |  | Serum |  | Tick-borne encephalitis virus IgM Ab [Presence] in Serum |
| 6653 | s-vesirokkovirus,igmvasta-aineet |  |  | 113 | 110 | 100% | name | 100 |  |  |  | NEG 30% |  |  | Serum |  | Varicella zoster virus IgM Ab [Presence] in Serum |
| 6654 | s-vesirokkovirus,vasta-aineet |  |  | 191 | 185 | 100% | name | 100 |  |  | N[16] |  |  |  | Serum |  | Varicella zoster virus IgG and IgM panel - Serum |
| 6655 | s-vzvab |  |  | 8817 | 7533 | 100% | name | 100 |  |  | N[1956] |  | S -Vesirokkovirus, vasta-aineet |  | Serum |  | Varicella zoster virus IgG and IgM panel - Serum |
| 6656 | s-vzvabg | eiu | eiu | 3821 | 3520 | 39% | name+unit+values | 0 | [26, 39, 50, 58, 66, 72, 78, 85, 95] |  | N[767] |  | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  | Varicella zoster virus IgG Ab [Units/volume] in Serum |
| 6657 | s-vzvabg | index | index | 536 | 508 | 5% | name+unit+values | 0 | [22, 26, 28, 30, 31, 33, 34, 36, 37] |  | N[496] |  | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  | Varicella zoster virus IgG Ab [Ratio] in Serum |
| 6658 | s-vzvabg | iu/l | iu/l | 1514 | 1360 | 15% | name+unit+values | 0 | [334, 485, 787, 1089, 1454, 1885, 2354, 3025, 3811] |  | N[521] |  | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  | Varicella zoster virus IgG Ab [Units/volume] in Serum |
| 6659 | s-vzvabg | miu/ml | miu/ml | 1567 | 1494 | 16% | name+unit+values | 0 | [366.5, 589, 803.2, 1006, 1290, 1500, 1756, 2018, 2480] | AF[0,150] AM[0,150] | N[123];A[71];H[144] |  | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  | Varicella zoster virus IgG Ab [Units/volume] in Serum |
| 6660 | s-vzvabg |  |  | 2389 | 2249 | 24% | name+values | 79.2 | [16, 31, 48, 63, 78, 122.8, 469, 1231, 2003] | AF[100,150] | N[446];A[16];H[69] | POS 44%, NEG 4%, ABOVE 11%, BELOW 14% | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  | Varicella zoster virus IgG Ab [Units/volume] in Serum |
| 6661 | s-vzvabm |  |  | 8800 | 7855 | 100% | name+values | 98.69 | [0.1, 0.2, 0.2, 0.2, 0.2, 0.3, 0.3, 0.4, 0.5] | AF[0,0.89] | N[1851];A[54] | POS 2%, NEG 93%, BELOW <1% | S -Vesirokkovirus, IgM-vasta-aineet |  | Serum |  | Varicella zoster virus IgM Ab [Presence] in Serum |

