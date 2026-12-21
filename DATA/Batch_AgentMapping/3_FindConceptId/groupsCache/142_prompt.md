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
Here is group 142.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010380 | Borrelia burgdorferi IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3014973 | Borrelia burgdorferi IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3016888 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 5,430 |
| 3008230 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 5,430 |
| 3021623 | Borrelia burgdorferi IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 315,360 |
| 3032743 | Legionella sp IgG Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 21494567 | Legionella sp IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3010915 | Salmonella sp IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 1.000 | 0 |
| 3028544 | Salmonella sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 1.000 | 0 |
| 3009618 | Salmonella sp IgM Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 1.000 | 0 |
| 40759812 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3010645 | SCL-70 extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 372,910 |
| 3014959 | Toxoplasma gondii IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 89,280 |
| 3034844 | Toxoplasma gondii IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 34,720 |
| 3030421 | Legionella pneumophila IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.978 | 0 |
| 3044883 | Borrelia burgdorferi IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.974 | 362,220 |
| 3025245 | SCL-70 extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 175,860 |
| 3012304 | Borrelia burgdorferi Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 1,770 |
| 3013859 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.969 | 68,920 |
| 3020518 | Borrelia burgdorferi IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.967 | 163,120 |
| 3001463 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 6,430 |
| 3025090 | Borrelia burgdorferi Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 2,360 |
| 3034232 | Legionella pneumophila 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.964 | 0 |
| 3008811 | Toxoplasma gondii Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.964 | 0 |
| 3034239 | Legionella pneumophila 1 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.964 | 0 |
| 3015547 | Borrelia burgdorferi IgM Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 0 |
| 3035695 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.962 | 250,920 |
| 3009011 | Borrelia burgdorferi IgG Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 0 |
| 3027529 | Toxoplasma gondii IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.959 | 4,160 |
| 3011050 | Borrelia burgdorferi IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.958 | 0 |
| 3052524 | SCL-70 extractable nuclear IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.956 | 69,650 |
| 3012952 | Borrelia burgdorferi IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.954 | 0 |
| 3006957 | Toxoplasma gondii IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 140,690 |
| 3045857 | Borrelia burgdorferi IgM Ab [Units/volume] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 0 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 109,190 |
| 3024995 | Toxoplasma gondii IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.951 | 27,570 |
| 3017397 | Borrelia burgdorferi IgM Ab [Units/volume] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 0 |
| 3027672 | Toxoplasma gondii IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.950 | 0 |
| 3011166 | Borrelia burgdorferi Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.949 | 1,690 |
| 1617047 | Legionella pneumophila IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.949 | 0 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.948 | 27,120 |
| 3041972 | Borrelia burgdorferi 49736 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3039868 | Borrelia burgdorferi 49736 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 3045020 | Borrelia burgdorferi IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 3008452 | Borrelia burgdorferi IgG Ab [Units/volume] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 3013451 | Toxoplasma gondii IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.945 | 0 |
| 3010350 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.945 | 29,030 |
| 3027753 | Salmonella sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.945 | 0 |
| 3018921 | Toxoplasma gondii IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3017382 | Toxoplasma gondii IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.941 | 92,190 |
| 3037487 | Legionella pneumophila Ab [Presence] in Serum | LOINC | TRUE |  | 0.941 | 0 |
| 36031725 | Borrelia burgdorferi IgM Ab [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3004072 | Borrelia burgdorferi Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 2,297,670 |
| 3005939 | Borrelia burgdorferi IgG Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.938 | 0 |
| 3026758 | Borrelia burgdorferi IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 0 |
| 36303263 | SCL-70 extractable nuclear Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 1,950 |
| 3050794 | Legionella sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.937 | 1,220 |
| 3021526 | Borrelia burgdorferi Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 2,530 |
| 3045152 | Toxoplasma gondii IgM Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.936 | 0 |
| 3034367 | Borrelia burgdorferi C6 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.936 | 0 |
| 3037859 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.936 | 555,580 |
| 3005265 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.936 | 0 |
| 3040772 | Toxoplasma gondii HS Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 0 |
| 3003250 | Legionella pneumophila atypical IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.934 | 0 |
| 3038943 | Toxoplasma gondii IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.934 | 31,440 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.934 | 0 |
| 3011392 | Toxoplasma gondii Ab [Presence] in Serum | LOINC | TRUE |  | 0.933 | 4,840 |
| 3003645 | Borrelia burgdorferi Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 249,450 |
| 40763483 | Toxoplasma gondii IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.933 | 0 |
| 3028146 | Bartonella henselae Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.932 | 0 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 8,090 |
| 648561 | Borrelia burgdorferi IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.931 | 0 |
| 645509 | Borrelia burgdorferi IgM Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.930 | 0 |
| 3011198 | Toxoplasma gondii IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.930 | 0 |
| 3029498 | Toxoplasma gondii IgG Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 0 |
| 3031815 | Borrelia burgdorferi IgM Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.928 | 0 |
| 3032265 | Toxoplasma gondii Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.928 | 0 |
| 3039288 | Borrelia burgdorferi IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.928 | 4,940 |
| 3030642 | Toxoplasma gondii IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.927 | 0 |
| 3023426 | Legionella longbeachae 2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.927 | 0 |
| 40766068 | SCL-70 extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 42529198 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.926 | 79,990 |
| 645131 | SCL-70 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.926 | 0 |
| 3033197 | Toxoplasma gondii IgM Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.925 | 0 |
| 3044713 | Legionella pneumophila 1+3+4+5+6+8 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.925 | 0 |
| 3000412 | Legionella longbeachae 2 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.925 | 0 |
| 3044859 | Borrelia burgdorferi Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.925 | 0 |
| 3013758 | Toxoplasma gondii IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.925 | 4,450 |
| 3032587 | Borrelia burgdorferi Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3027961 | Borrelia burgdorferi IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.924 | 0 |
| 3009382 | Toxoplasma gondii IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3021103 | Borrelia burgdorferi IgM Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3005572 | Legionella non-pneumophila Ab [Presence] in Serum | LOINC | TRUE |  | 0.923 | 0 |
| 3000145 | Toxoplasma gondii IgE Ab [Presence] in Serum | LOINC | TRUE |  | 0.923 | 0 |
| 40759634 | Legionella pneumophila IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.921 | 0 |
| 3014708 | Salmonella sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.917 | 0 |
| 3025932 | Borrelia burgdorferi Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.917 | 0 |
| 3021885 | Legionella longbeachae 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 0 |
| 645824 | Borrelia burgdorferi Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.916 | 0 |
| 1616427 | Borrelia burgdorferi IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.916 | 0 |
| 21491429 | Borrelia burgdorferi IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.916 | 0 |
| 3002842 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.915 | 1,190 |
| 42529197 | Borrelia burgdorferi IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.915 | 0 |
| 3015707 | Borrelia burgdorferi IgM Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.914 | 1,720 |
| 40766070 | SCL-70 extractable nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.913 | 0 |
| 647032 | Legionella sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 3012459 | Borrelia burgdorferi IgA Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.913 | 0 |
| 646536 | Toxoplasma gondii IgM Ab [Presence] in Serum by Immunoblot | LOINC | FALSE |  | 0.912 | 0 |
| 647715 | Toxoplasma gondii Ab [Measurement] in Serum | LOINC | FALSE |  | 0.912 | 0 |
| 3000174 | Borrelia burgdorferi IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.911 | 0 |
| 40759840 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.910 | 0 |
| 3045806 | Bartonella sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.910 | 0 |
| 44816722 | Toxoplasma gondii IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.908 | 0 |
| 646600 | SCL-70 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 3036563 | Toxoplasma gondii Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.906 | 0 |
| 648063 | Borrelia burgdorferi IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 40766131 | SCL-70 extractable nuclear Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.905 | 0 |
| 3014356 | Borrelia burgdorferi Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.904 | 3,690 |
| 3043807 | Borrelia burgdorferi Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.904 | 0 |
| 3031704 | Borrelia burgdorferi IgG and IgM [Interpretation] in Cerebral spinal fluid | LOINC | TRUE |  | 0.904 | 0 |
| 647356 | Borrelia burgdorferi IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.903 | 0 |
| 647800 | Salmonella sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.901 | 0 |
| 646918 | Borrelia burgdorferi Ab [Measurement] in Serum | LOINC | FALSE |  | 0.900 | 0 |
| 3036071 | Salmonella sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.900 | 0 |
| 649298 | Toxoplasma gondii IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.900 | 0 |
| 3004238 | Bartonella henselae IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.900 | 6,010 |
| 3038536 | Toxoplasma gondii IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.900 | 35,450 |
| 3000307 | PM-SCL extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.899 | 8,210 |
| 3004143 | Legionella sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.898 | 2,080 |
| 3005475 | Toxoplasma gondii Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.898 | 2,610 |
| 649002 | Toxoplasma gondii IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.895 | 0 |
| 645399 | Toxoplasma gondii IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3021877 | Borrelia burgdorferi Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 138,650 |
| 3024784 | Borrelia burgdorferi Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.893 | 16,930 |
| 3006862 | Bartonella henselae IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.891 | 5,990 |
| 40766268 | SCL-70 extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.888 | 0 |
| 40766067 | SCL-70 extractable nuclear Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.887 | 0 |
| 3033181 | Toxoplasma gondii IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.887 | 0 |
| 3020326 | Toxoplasma gondii Ab [Titer] in Serum by Hemagglutination | LOINC | TRUE | 1 | 0.887 | 0 |
| 3037402 | Toxoplasma gondii Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.886 | 0 |
| 3011745 | Borrelia burgdorferi Ab [Presence] in Serum by Hemagglutination | LOINC | TRUE |  | 0.883 | 0 |
| 37172404 | Toxoplasma gondii IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.882 | 0 |
| 36306118 | Systemic sclerosis panel - Serum by Immunoassay | LOINC | TRUE |  | 0.881 | 0 |
| 3022503 | Toxoplasma gondii IgA+IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 0 |
| 3051059 | Bartonella elizabethae IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.879 | 0 |
| 3001217 | Legionella micdadei Ab [Presence] in Serum | LOINC | TRUE |  | 0.879 | 0 |
| 3050447 | Bartonella vinsonii berkhoffii IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.878 | 0 |
| 3048246 | Bartonella vinsonii berkhoffii IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.876 | 0 |
| 3011613 | Legionella sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 0 |
| 3003102 | Legionella bozemaniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.875 | 0 |
| 3023813 | Salmon IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 0 |
| 3043528 | Bartonella sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 0 |
| 3010756 | Salmonella typhimurium Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 0 |
| 3053318 | Bartonella elizabethae IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.872 | 0 |
| 3046837 | Bartonella sp IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.870 | 0 |
| 3011286 | Legionella sp Ab [Presence] in Serum --1st specimen | LOINC | TRUE |  | 0.866 | 0 |
| 3000782 | Legionella dumoffii Ab [Presence] in Serum | LOINC | TRUE |  | 0.865 | 0 |
| 3024874 | Legionella longbeachae 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.864 | 0 |
| 3002048 | Salmonella typhimurium Ab [Presence] in Serum | LOINC | TRUE |  | 0.862 | 0 |
| 3001432 | Salmonella paratyphi A O Ab [Presence] in Serum | LOINC | TRUE |  | 0.852 | 0 |
| 3023334 | Salmonella sp Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.841 | 0 |
| 36304879 | Salmonella sp Ab/Positive control in Serum by Immunoassay | LOINC | TRUE | 1 | 0.841 | 0 |
| 3015577 | Salmonella paratyphi B H Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.841 | 0 |
| 3014978 | Shigella sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.835 | 0 |
| 3003751 | Salmonella paratyphi B O Ab [Presence] in Serum | LOINC | TRUE |  | 0.835 | 0 |
| 3023627 | Salmonella paratyphi B O Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 0 |
| 3003550 | Salmonella paratyphi A H Ab [Presence] in Serum | LOINC | TRUE |  | 0.829 | 1,040 |
| 3010217 | Salmonella typhi O D Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.822 | 0 |
| 3011207 | Borrelia burgdorferi Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.819 | 3,320 |
| 37477044 | Borrelia burgdorferi antibody detected | SNOMED | FALSE |  | 0.815 | 0 |
| 3031962 | Borrelia burgdorferi 23kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.812 | 0 |
| 3037131 | Borrelia burgdorferi IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.808 | 0 |
| 1988843 | Schistosoma sp Ab bands panel - Serum by Immunoblot | LOINC | TRUE |  | 0.759 | 0 |
| 36303714 | Connective tissue autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.754 | 0 |
| 42529059 | PM-SCL-100 IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.748 | 0 |
| 3003810 | PM-SCL extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.748 | 2,040 |
| 40759844 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.743 | 0 |
| 42528599 | Ganglioside Ab panel - Serum by Immunoblot | LOINC | TRUE |  | 0.740 | 0 |
| 3044609 | Paraneoplastic Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.738 | 3,040 |
| 3043997 | Sjogrens syndrome-B extractable nuclear IgG Ab [Units/volume] in Serum by Immunoblot | LOINC | TRUE | 10*3.[arb'U]/L | 0.737 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6468 | -sklerodermatutkimus,immunoblottaus |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | Scleroderma Ab panel - Serum by Immunoblot |
| 6469 | borrelia,vasta-aineet |  |  | 284 | 219 | 100% | name | 100 |  |  | N[26] |  |  |  |  |  | Borrelia burgdorferi Ab |
| 6470 | li-borrab |  |  | 5126 | 4812 | 100% | name | 100 |  |  | N[703];A[9] |  | Li-Borrelia, vasta-aineet |  | Cerebrospinal fluid |  | Borrelia burgdorferi Ab in Cerebral spinal fluid |
| 6471 | li-borrabg | u | u | 188 | 180 | 3% | name+unit+values | 0 | [6, 8, 9, 14, 30, 90, 166, 432, 2240] |  | H[172] |  | Li-Borrelia, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgG Ab [Units/volume] in Cerebral spinal fluid |
| 6472 | li-borrabg | wme | wme | 251 | 236 | 4% | name+unit+values | 0 | [4, 4, 5, 7, 11, 23, 62, 130, 984] | AF[,3] AM[,3] MM[,3] | N[11];A[155];H[71] |  | Li-Borrelia, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgG Ab [Units/volume] in Cerebral spinal fluid |
| 6473 | li-borrabg |  |  | 5488 | 5083 | 92% | name | 99.87 |  | AF[,3] AM[,3] MF[,3] MM[,3] | N[935];A[28] | POS 1%, NEG 49%, ABOVE <1%, BELOW 45% | Li-Borrelia, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgG Ab in Cerebral spinal fluid |
| 6474 | li-borrabm | wme | wme | 125 | 118 | 2% | name+unit+values | 0 | [4, 5, 6, 8, 10, 13, 18, 114, 358] | AF[,3] AM[,3] | A[80];H[37] |  | Li-Borrelia, IgM-vasta-aineet |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgM Ab [Units/volume] in Cerebral spinal fluid |
| 6475 | li-borrabm |  |  | 5689 | 5290 | 96% | name | 99.81 |  | AF[,3] AM[,3] MF[,3] MM[,3] | N[1086];A[17] | POS <1%, NEG 58%, BELOW 37% | Li-Borrelia, IgM-vasta-aineet |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgM Ab in Cerebral spinal fluid |
| 6476 | li-borrelia,iggvasta-aineet |  |  | 105 | 98 | 83% | name | 100 |  |  |  | BELOW 14% |  |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgG Ab in Cerebral spinal fluid |
| 6477 | li-borrelia,igmvasta-aineet |  |  | 119 | 111 | 94% | name | 100 |  |  |  | NEG 13% |  |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgM Ab in Cerebral spinal fluid |
| 6478 | s-bartab |  |  | 434 | 416 | 95% | name | 100 |  |  | N[143] | BELOW 96% | S -Bartonella, vasta-aineet |  | Serum |  | Bartonella sp Ab [Titer] in Serum |
| 6479 | s-borrab |  |  | 43907 | 32560 | 100% | name | 99.92 |  | AF[0,2.1] AM[0,2.1] | N[6536];A[80] | POS <1%, NEG <1%, BELOW <1% | S -Borrelia, vasta-aineet |  | Serum |  | Borrelia burgdorferi Ab in Serum |
| 6480 | s-borrabg | au/ml | au/ml | 2248 | 1780 | 5% | name+unit+values | 0 | [8.4, 12, 15.6, 20.1, 28, 38.4, 58, 89, 140] | AF[0,10] AM[0,10] | N[239];A[126];H[1128] |  | S -Borrelia, IgG-vasta-aineet |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 6481 | s-borrabg | responseequivalent/ml | responseequivalent/ml | 2439 | 1845 | 6% | name+unit+values | 0 | [10, 11, 12, 13, 16, 20, 25, 32, 39] | AF[,9] AM[,9] MF[,9] MM[,9] | N[18];A[1167];H[1133] |  | S -Borrelia, IgG-vasta-aineet |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 6482 | s-borrabg | ru/ml | ru/ml | 524 | 429 | 1% | name+unit+values | 0 | [6, 8.1, 10.5, 13.8, 18.2, 25.2, 39.1, 61.4, 118.3] | AF[,10] AM[,10] | H[368] |  | S -Borrelia, IgG-vasta-aineet |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 6483 | s-borrabg |  |  | 36893 | 29791 | 88% | name+values | 98.94 | [10, 11, 12, 15, 18, 23, 31, 39, 47] | AF[0,9] AM[0,10] MF[0,9] MM[0,9] | N[6936];A[523];H[363] | POS 4%, NEG 40%, ABOVE 1%, BELOW 50% | S -Borrelia, IgG-vasta-aineet |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 6484 | s-borrabm | au/ml | au/ml | 3953 | 3309 | 9% | name+unit+values | 0 | [3.2, 4.6, 6.3, 8.3, 12, 19, 24.6, 36, 57.2] | AF[0,18] AM[0,18] MF[,18] MM[,18] | N[1308];A[117];H[1310] |  | S -Borrelia, IgM-vasta-aineet |  | Serum |  | Borrelia burgdorferi IgM Ab [Units/volume] in Serum |
| 6485 | s-borrabm | responseequivalent/ml | responseequivalent/ml | 4021 | 3139 | 10% | name+unit+values | 0 | [10, 10, 11, 12, 13, 14, 16, 19, 24] | AF[,9] AM[,9] MF[,9] MM[,9] | N[30];A[1991];H[1777] |  | S -Borrelia, IgM-vasta-aineet |  | Serum |  | Borrelia burgdorferi IgM Ab [Units/volume] in Serum |
| 6486 | s-borrabm | ru/ml | ru/ml | 2257 | 1926 | 5% | name+unit+values | 0 | [3.3, 4.6, 6, 7.6, 9.3, 12.3, 16.3, 22.5, 34.8] | AF[,18] AM[,18] | N[46];A[12];H[591] |  | S -Borrelia, IgM-vasta-aineet |  | Serum |  | Borrelia burgdorferi IgM Ab [Units/volume] in Serum |
| 6487 | s-borrabm |  |  | 31812 | 26011 | 76% | name+values | 97.95 | [10, 11, 12, 13, 14, 16, 19, 23, 31] | AF[0,9] AM[0,9] MF[0,9] MM[0,9] | N[5461];A[321];H[423] | POS 5%, NEG 55%, ABOVE 1%, BELOW 32% | S -Borrelia, IgM-vasta-aineet |  | Serum |  | Borrelia burgdorferi IgM Ab [Units/volume] in Serum |
| 6488 | s-borrelia,iggvasta-aineet | au/ml | au/ml | 173 | 155 | 14% | name+unit+values | 0 | [12, 16, 21, 33, 44, 54, 73, 107, 157] |  | A[112] |  |  |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 6489 | s-borrelia,iggvasta-aineet |  |  | 1082 | 976 | 85% | name | 100 |  | AF[0,4] AM[0,4] | N[123];A[34] | NEG 17%, ABOVE 3%, BELOW 40% |  |  | Serum |  | Borrelia burgdorferi IgG Ab in Serum |
| 6490 | s-borrelia,igmvasta-aineet | au/ml | au/ml | 113 | 102 | 9% | name+unit+values | 0 | [6, 9, 11, 19, 22, 25, 31, 46, 81] |  | N[12];A[58] |  |  |  | Serum |  | Borrelia burgdorferi IgM Ab [Units/volume] in Serum |
| 6491 | s-borrelia,igmvasta-aineet |  |  | 1060 | 949 | 89% | name | 100 |  | AF[0,18] | N[30];A[9] | POS 4%, NEG 35%, ABOVE 1%, BELOW 15% |  |  | Serum |  | Borrelia burgdorferi IgM Ab in Serum |
| 6492 | s-borrelia,vasta-aineet |  |  | 638 | 552 | 99% | name | 100 |  |  | N[68] |  |  |  | Serum |  | Borrelia burgdorferi Ab in Serum |
| 6493 | s-borreliaigg,vasta-aineet |  |  | 224 | 173 | 91% | name | 100 |  |  | N[13] | BELOW 93% |  |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 6494 | s-borreliaigm,vasta-aineet |  |  | 247 | 187 | 100% | name | 100 |  |  | N[13] | POS 11%, NEG 76% |  |  | Serum |  | Borrelia burgdorferi IgM Ab [Presence] in Serum |
| 6495 | s-legiab |  |  | 471 | 419 | 100% | name | 100 |  |  | N[75] |  | S -Legionella, vasta-aineet |  | Serum |  | Legionella sp Ab in Serum |
| 6496 | s-legiabg |  |  | 376 | 340 | 97% | name | 100 |  |  | N[72] | POS 6%, NEG 79%, BELOW 8% | S -Legionella, IgG-vasta-aineet |  | Serum |  | Legionella sp IgG Ab [Presence] in Serum |
| 6497 | s-legiabm |  |  | 386 | 350 | 100% | name | 96.11 |  |  | N[67] | POS 4%, NEG 86% | S -Legionella, IgM-vasta-aineet |  | Serum |  | Legionella sp IgM Ab [Presence] in Serum |
| 6498 | s-salmab |  |  | 1703 | 1555 | 99% | name | 97.53 |  |  | N[364] | POS 2%, NEG 17%, BELOW <1% | S -Salmonella, vasta-aineet |  | Serum |  | Salmonella sp Ab in Serum |
| 6499 | s-salmaba |  |  | 227 | 222 | 97% | name | 100 |  | AF[0,4000] AM[,4000] | N[29] | NEG 46%, BELOW 52% | S -Salmonella, IgA-vasta-aineet |  | Serum |  | Salmonella sp IgA Ab [Units/volume] in Serum |
| 6500 | s-salmabg |  |  | 232 | 226 | 100% | name | 100 |  | AF[0,4000] AM[,4000] | N[31] | NEG 45%, BELOW 52% | S -Salmonella, IgG-vasta-aineet |  | Serum |  | Salmonella sp IgG Ab [Units/volume] in Serum |
| 6501 | s-salmabm |  |  | 203 | 199 | 86% | name | 100 |  | AF[0,4000] AM[,4000] | N[24] | NEG 51%, BELOW 43% | S -Salmonella, IgM-vasta-aineet |  | Serum |  | Salmonella sp IgM Ab [Units/volume] in Serum |
| 6502 | s-scl70ab | u/ml | u/ml | 874 | 630 | 6% | name+unit+values | 0.23 | [1, 1, 1, 1, 1.1, 1.3, 2, 2, 7] | AF[,7] AM[,7] | N[91];A[76];H[11] |  | S -Skleroderma 70, vasta-aineet |  | Serum |  | Scl-70 extractable nuclear Ab [Units/volume] in Serum |
| 6503 | s-scl70ab |  |  | 13397 | 10977 | 94% | name+values | 96.69 | [0.8, 1, 1, 1.1, 1.2, 1.3, 1.4, 1.7, 2.4] | AF[,7] AM[,7] MF[,7] MM[,7] | N[3624];A[26] | NEG <1%, ABOVE <1%, BELOW 37% | S -Skleroderma 70, vasta-aineet |  | Serum |  | Scl-70 extractable nuclear Ab [Units/volume] in Serum |
| 6504 | s-skleroderma,vasta-aineet |  |  | 123 | 88 | 66% | name | 100 |  |  |  | BELOW 47% |  |  | Serum |  | Scleroderma Ab in Serum |
| 6505 | s-skleroderma70,vasta-aineet |  |  | 986 | 846 | 96% | name | 100 |  | AF[,7] | N[63] | BELOW 17% |  |  | Serum |  | Scl-70 extractable nuclear Ab [Units/volume] in Serum |
| 6506 | s-skleroderma70,vasta-aineet,immunoblotting-te |  |  | 244 | 224 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Scl-70 extractable nuclear Ab [Presence] in Serum by Immunoblot |
| 6507 | s-sklerodermatutkimus,immunoblottaus |  |  | 117 | 109 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Scleroderma Ab panel - Serum by Immunoblot |
| 6508 | s-toxoab |  |  | 7714 | 6022 | 100% | name | 100 |  |  | N[1537] | NEG <1% | S -Toxoplasma, vasta-aineet |  | Serum |  | Toxoplasma gondii Ab in Serum |
| 6509 | s-toxoaba |  |  | 2120 | 1815 | 100% | name | 100 |  |  | N[1331] |  | S -Toxoplasma, IgA-vasta-aineet |  | Serum |  | Toxoplasma gondii IgA Ab in Serum |
| 6510 | s-toxoabg | iu/ml | iu/ml | 895 | 791 | 12% | name+unit+values | 0 | [3.6, 5.2, 7.4, 10, 13, 17, 25, 34, 56] |  | N[205];A[115] |  | S -Toxoplasma, IgG-vasta-aineet |  | Serum |  | Toxoplasma gondii IgG Ab [Units/volume] in Serum |
| 6511 | s-toxoabg |  |  | 6512 | 5170 | 88% | name+values | 98.71 | [3.1, 4.2, 6, 9.1, 10.5, 13.9, 23, 35.7, 69] | AF[,1.6] | N[1477];A[53] | POS 2%, NEG 29%, ABOVE <1%, BELOW 64% | S -Toxoplasma, IgG-vasta-aineet |  | Serum |  | Toxoplasma gondii IgG Ab [Units/volume] in Serum |
| 6512 | s-toxoabm |  |  | 7096 | 5733 | 100% | name | 100 |  |  | N[1523];A[22] | POS <1%, NEG 97% | S -Toxoplasma, IgM-vasta-aineet |  | Serum |  | Toxoplasma gondii IgM Ab [Presence] in Serum |
| 6513 | s-toxoplasma,iggvasta-aineet |  |  | 144 | 130 | 96% | name | 100 |  |  | N[6] | NEG 61%, BELOW 6% |  |  | Serum |  | Toxoplasma gondii IgG Ab in Serum |
| 6514 | s-toxoplasma,igmvasta-aineet |  |  | 145 | 131 | 100% | name | 100 |  |  | N[6] |  |  |  | Serum |  | Toxoplasma gondii IgM Ab in Serum |
| 6515 | s-toxoplasma,vasta-aineet |  |  | 144 | 130 | 100% | name | 100 |  |  | N[9] |  |  |  | Serum |  | Toxoplasma gondii Ab in Serum |
| 6516 | sklerodermatutkimus,immunoblottaus |  |  | 108 | 103 | 100% | name | 100 |  |  |  |  |  |  |  |  | Scleroderma Ab panel - Serum by Immunoblot |

