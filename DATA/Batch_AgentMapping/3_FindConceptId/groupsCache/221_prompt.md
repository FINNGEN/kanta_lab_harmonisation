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
Here is group 221.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 73,560,830 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 124,044,480 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 19,218,720 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 143,900 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 23,396,520 |
| 3000348 | Leukocyte esterase [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 121,712,060 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 1.000 | 125,016,930 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 40763086 | Leukocyte esterase [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.970 | 754,820 |
| 3000568 | House dust AP IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.953 | 0 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.952 | 3,676,940 |
| 1091414 | Leukocyte esterase [Presence] in Urine | LOINC | TRUE |  | 0.947 | 0 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.945 | 3,680,570 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.943 | 1,410 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.942 | 3,683,640 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.936 | 554,860 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.935 | 3,715,660 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.932 | 529,850 |
| 3042804 | Leukocyte esterase+Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.931 | 167,470 |
| 46236251 | Leukocyte esterase [Presence] in Body fluid by Automated test strip | LOINC | TRUE |  | 0.925 | 999,210 |
| 3028593 | House dust Hausstaub IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 0 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.912 | 0 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.912 | 3,340 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.911 | 71,900 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 0.910 | 11,820,360 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 0.910 | 8,603,460 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 596,910 |
| 3033333 | House dust AP IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.909 | 0 |
| 3008790 | European house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 4,990 |
| 3012099 | American house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 5,030 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.904 | 6,760,160 |
| 3023560 | House dust Greer IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 22,230 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.901 | 4,841,100 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.901 | 130,388,900 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.899 | 83,690 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.898 | 2,700 |
| 3005897 | Protein [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.886 | 129,934,090 |
| 3023539 | Ketones [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.884 | 123,481,110 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.883 | 38,093,470 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 0.882 | 38,093,470 |
| 3008116 | Ketones [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.882 | 1,444,360 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 0.878 | 0 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.875 | 13,290 |
| 3003453 | Glucose [Presence] in Urine by Test strip --30 minutes post dose glucose | LOINC | TRUE |  | 0.873 | 414,910 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.873 | 4,910 |
| 3019493 | Glucose [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.871 | 8,430 |
| 40762353 | Leukocyte esterase [Presence] in Cerebral spinal fluid by Test strip | LOINC | TRUE |  | 0.870 | 0 |
| 3051227 | Blood [Presence] in Urine by Visual | LOINC | TRUE |  | 0.868 | 772,800 |
| 40766103 | Ketones [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.868 | 0 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.867 | 7,160 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.866 | 0 |
| 3005589 | Glucose [Presence] in Urine by Test strip --1.5 hours post dose glucose | LOINC | TRUE |  | 0.865 | 0 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.863 | 4,420 |
| 648594 | Leukocyte esterase [Measurement] in Urine | LOINC | FALSE |  | 0.861 | 0 |
| 3011288 | Drugs identified in Urine by Screen method Nominal | LOINC | TRUE |  | 0.854 | 817,190 |
| 40766104 | Ketones [Presence] in Urine by Test strip --3 hours post dose glucose | LOINC | TRUE |  | 0.853 | 0 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.853 | 295,160 |
| 36031523 | Indoor respiratory allergen IgE panel - Serum | LOINC | TRUE |  | 0.853 | 0 |
| 3030830 | pH of Body fluid by Test strip | LOINC | TRUE | [pH] | 0.851 | 0 |
| 40766105 | Ketones [Presence] in Urine by Test strip --4 hours post dose glucose | LOINC | TRUE |  | 0.849 | 6,950 |
| 1469937 | Drugs tested for in Urine by Screen method | LOINC | TRUE |  | 0.849 | 0 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.848 | 535,060 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.847 | 16,700 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.845 | 39,235,080 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.842 | 102,610 |
| 3013171 | Leukocyte esterase [Units/volume] in Urine | LOINC | TRUE |  | 0.840 | 7,897,610 |
| 3023596 | Amphetamines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.839 | 8,191,070 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.838 | 0 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.837 | 5,203,540 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.837 | 25,430,930 |
| 43055234 | pH of Vaginal fluid by Test strip | LOINC | TRUE | [pH] | 0.836 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.835 | 0 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 0.833 | 15,315,560 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.833 | 0 |
| 3011402 | Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.832 | 246,110 |
| 40764019 | European house dust mite IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.829 | 0 |
| 3029872 | Protein [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.828 | 1,383,240 |
| 3048886 | First and Second trimester integrated maternal screen panel | LOINC | TRUE |  | 0.828 | 0 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.826 | 44,370 |
| 40764035 | House dust Greer IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.825 | 0 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.824 | 0 |
| 1616736 | Protein/Creatinine Qualitative in Urine by Test strip | LOINC | TRUE |  | 0.824 | 0 |
| 4232336 | Drug of abuse screen | SNOMED | TRUE |  | 0.822 | 0 |
| 3050402 | First trimester maternal screen with nuchal translucency panel | LOINC | TRUE |  | 0.820 | 0 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.820 | 1,300 |
| 3053322 | Second trimester quad maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.820 | 4,920 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.817 | 0 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.815 | 0 |
| 1092321 | Egg White IgE Panel - Serum | LOINC | TRUE |  | 0.810 | 0 |
| 4098200 | Urine dipstick for leukocyte esterase | SNOMED | TRUE |  | 0.808 | 16,970 |
| 3010169 | Leukocyte esterase [Enzymatic activity/volume] in Leukocytes | LOINC | TRUE |  | 0.807 | 3,140 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 0.805 | 125,271,600 |
| 3032802 | Second trimester triple maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.801 | 9,020 |
| 40771046 | pH of Peritoneal fluid by Test strip | LOINC | TRUE | [pH] | 0.800 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.798 | 0 |
| 646076 | American house dust mite IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.796 | 0 |
| 3965628 | House dust IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.794 | 0 |
| 4304626 | House dust specific IgE antibody measurement | SNOMED | TRUE |  | 0.793 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.789 | 15,320 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.789 | 754,820 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.786 | 2,313,390 |
| 40761558 | Sulfites [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.784 | 0 |
| 3049557 | Second trimester penta maternal screen [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.782 | 7,280 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 3050957 | Infectious diseases newborn screening panel | LOINC | TRUE |  | 0.779 | 0 |
| 3049229 | Second trimester quad maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.772 | 162,700 |
| 40770969 | pH of Synovial fluid by Test strip | LOINC | TRUE | [pH] | 0.772 | 0 |
| 37168531 | Presence of blood in urine | SNOMED | TRUE |  | 0.769 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.760 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 37393255 | Triple screening test | SNOMED | TRUE |  | 0.751 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.729 | 0 |
| 3048596 | Maternal screen clinical predictors panel | LOINC | TRUE |  | 0.726 | 0 |
| 3051560 | Endocrine newborn screening panel | LOINC | TRUE |  | 0.720 | 0 |
| 4216324 | Serum neural tube defect screening test | SNOMED | TRUE |  | 0.720 | 0 |
| 646145 | Sexually transmitted blood borne infections panel - Serum by Immunoassay | LOINC | FALSE |  | 0.714 | 0 |
| 40760813 | Infectious diseases newborn screen interpretation | LOINC | TRUE |  | 0.708 | 0 |
| 3006773 | TORCH 1996 panel - Serum | LOINC | TRUE |  | 0.702 | 0 |
| 3030572 | Parvovirus B19 IgG and IgM panel - Serum | LOINC | TRUE |  | 0.700 | 2,090 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9750 | (alv)huumeseulonta4a |  |  | 108 | 98 | 100% | name | 100 |  |  | N[41] |  |  |  |  |  | Drugs of abuse screen panel - Urine |
| 9751 | (alv)huumeseulonta5b |  |  | 292 | 276 | 100% | name | 100 |  |  | N[118] |  |  |  |  |  | Drugs of abuse screen panel - Urine |
| 9752 | (alv)huumeseulonta6a |  |  | 821 | 752 | 100% | name | 100 |  |  | N[388] |  |  |  |  |  | Drugs of abuse screen panel - Urine |
| 9753 | huumeseulonta(kval) |  |  | 969 | 315 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drugs of abuse [Presence] in Urine by Screen method |
| 9754 | huumeseulonta,virtsa |  |  | 349 | 199 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drugs of abuse screen panel - Urine |
| 9755 | huumeseulonta6 |  |  | 389 | 369 | 100% | name | 100 |  |  |  | NEG 48% |  |  |  |  | Drugs of abuse screen panel - Urine |
| 9756 | huumeseulonta6a(9582u-huum6a),alv |  |  | 118 | 99 | 100% | name | 100 |  |  |  | NEG 8% |  |  |  |  | Drugs of abuse screen panel - Urine |
| 9757 | huumeseulonta6pt |  |  | 121 | 113 | 100% | name | 100 |  |  | N[121] |  |  |  |  |  | Drugs of abuse screen panel - Urine |
| 9758 | kemiallinenseulonta |  |  | 6151 | 3658 | 100% | name | 100 |  |  | N[749] |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 9759 | kemiallinenseulonta,osavastausgluk |  |  | 318 | 271 | 100% | name | 100 |  |  |  |  |  |  |  |  | Glucose [Presence] in Urine by Test strip |
| 9760 | kemiallinenseulonta,virtsasta |  |  | 21131 | 6176 | 100% | name | 100 |  |  |  |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 9761 | s-ige-2,pölyryhmä,seulonta | u/ml | u/ml | 138 | 133 | 100% | name+unit+values | 0 | [0.01, 0.02, 0.03, 0.04, 0.05, 0.08, 0.17, 0.48, 4.5] |  | N[7];H[27] |  |  |  | Serum |  | House dust IgE Ab [Units/volume] in Serum |
| 9762 | s-ige-sse,pölyryhmä,seulontajaerittely |  |  | 153 | 148 | 100% | name | 100 |  |  | N[19] |  |  |  | Serum |  | House dust IgE Ab panel - Serum |
| 9763 | s-sikiönkeh.häiriöidenseulonta,1.trimesteri |  |  | 108 | 95 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | First trimester maternal screening panel - Serum |
| 9764 | s-sikiönkehityshäiriäidenseulonta,ensimmäinen |  |  | 504 | 450 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | First trimester maternal screening panel - Serum |
| 9765 | s-sikiönkehityshäiriöidenseul,ensim.trimesteri |  |  | 174 | 161 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | First trimester maternal screening panel - Serum |
| 9766 | s-sikiönkehityshäiriöidenseulonnat,1.trimesteri |  |  | 353 | 328 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | First trimester maternal screening panel - Serum |
| 9767 | s-sikiönkehityshäiriöidenseulonta,1.trimesteri |  |  | 706 | 625 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | First trimester maternal screening panel - Serum |
| 9768 | s-sikiönkehityshäiriöidenseulonta,ensim.trimesteri |  |  | 608 | 563 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | First trimester maternal screening panel - Serum |
| 9769 | s-sikiönkehityshäiriöidenseulonta,ensimmäinen |  |  | 236 | 209 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | First trimester maternal screening panel - Serum |
| 9770 | s-sikiönkehityshäiriöidenseulonta,ensimmäinentrimesteri |  |  | 115 | 86 | 100% | name | 100 |  |  | N[20] |  |  |  | Serum |  | First trimester maternal screening panel - Serum |
| 9771 | s-tr1seul |  |  | 27216 | 18496 | 100% | name | 100 |  |  | N[553] |  | S -Sikiön kehityshäiriöiden seulonta, ensimmäinen trimesteri |  | Serum |  | First trimester maternal screening panel - Serum |
| 9772 | s-tr2seul |  |  | 528 | 451 | 100% | name | 100 |  |  | N[79];A[8] |  | S -Sikiön kehityshäiriöiden seulonta, toinen trimesteri |  | Serum |  | Second trimester maternal screening panel - Serum |
| 9773 | s-äitiysneuvoloideninfektioseulontapaketti |  |  | 973 | 919 | 100% | name | 100 |  |  | N[47] |  |  |  | Serum |  | Prenatal infectious disease screening panel - Serum |
| 9774 | sikiönkehityshäiriöidenseuranta,1.trimesteri,hormonit |  |  | 433 | 385 | 100% | name | 100 |  |  | N[60] |  |  |  |  |  | First trimester maternal screening panel - Serum |
| 9775 | sikiönkehityshäiriöidenseuranta,1.trimesteri,seerumista |  |  | 102 | 97 | 100% | name | 100 |  |  |  |  |  |  |  |  | First trimester maternal screening panel - Serum |
| 9776 | u-huum-o |  |  | 38099 | 15889 | 100% | name | 100 |  |  | N[3504];A[391] | POS <1%, NEG 5% | U -Huumeseulonta (kval) |  | Urine | Qualitative test (also semi-quantitative) | Drugs of abuse [Presence] in Urine by Screen method |
| 9777 | u-huumeseulonta |  |  | 304 | 199 | 100% | name | 100 |  |  | N[32] |  |  |  | Urine |  | Drugs of abuse screen panel - Urine |
| 9778 | u-huumeseulonta(kval) |  |  | 212 | 202 | 100% | name | 100 |  |  | N[212] | NEG 37% |  |  | Urine |  | Drugs of abuse [Presence] in Urine by Screen method |
| 9779 | u-kemiallinenseulonta |  |  | 54048 | 24478 | 100% | name | 100 |  |  | N[5072] |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 9780 | u-kemiallinenseulonta,otsikko,osatutk |  |  | 188 | 105 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 9781 | u-kemiallinenseulontatyks |  |  | 123 | 105 | 100% | name | 100 |  |  | N[123] |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 9782 | u-kemiallinenseulontatykslab |  |  | 151 | 131 | 100% | name | 100 |  |  | N[151] |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 9783 | u-kemseul | form | form | 1659 | 458 | 0% | name+unit+values | 0 | [0, 0, 1, 1.015, 1.02, 2, 5, 6, 6.5] |  | N[122];A[37];L[48];H[15] | POS 17% | U -Kemiallinen seulonta |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 9784 | u-kemseul |  |  | 1411145 | 307918 | 100% | name | 100 |  |  | N[162994];A[9117];L[98];IND[23] | POS <1%, NEG <1%, ABOVE <1%, BELOW <1% | U -Kemiallinen seulonta |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 9785 | u-seulont,bld |  |  | 425 | 259 | 100% | name+values | 68.71 | [1, 1, 2, 2, 2, 3, 3, 3, 3] |  |  | POS 35%, NEG 45% |  |  | Urine |  | Blood [Presence] in Urine by Test strip |
| 9786 | u-seulont,glu |  |  | 425 | 259 | 100% | name | 96.24 |  |  |  | NEG 95% |  |  | Urine |  | Glucose [Presence] in Urine by Test strip |
| 9787 | u-seulont,ket |  |  | 425 | 259 | 100% | name | 85.65 |  |  |  | NEG 83% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 9788 | u-seulont,leu |  |  | 425 | 259 | 100% | name+values | 61.18 | [1, 2, 2, 2, 2, 3, 3, 4, 4] |  |  | NEG 56% |  |  | Urine |  | Leukocyte esterase [Presence] in Urine by Test strip |
| 9789 | u-seulont,nit |  |  | 425 | 259 | 100% | name | 100 |  |  |  | NEG 90% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 9790 | u-seulont,ph |  |  | 424 | 259 | 100% | name+values | 0 | [5, 5.5, 5.5, 5.5, 6, 6.5, 7, 7, 7] |  |  |  |  |  | Urine |  | pH of Urine by Test strip |
| 9791 | u-seulont,pro |  |  | 425 | 259 | 100% | name+values | 79.76 | [1, 1, 1, 1, 1, 2, 2, 2, 3] |  |  | POS 23%, NEG 71% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 9792 | u-seulonta |  |  | 6348 | 2029 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 9793 | u-seulonta,bld |  |  | 782 | 420 | 100% | name+values | 67.39 | [1, 1, 2, 2, 2, 3, 3, 3, 3] |  |  | POS 35%, NEG 45% |  |  | Urine |  | Blood [Presence] in Urine by Test strip |
| 9794 | u-seulonta,glu |  |  | 791 | 426 | 100% | name | 92.92 |  |  |  | POS 7%, NEG 92% |  |  | Urine |  | Glucose [Presence] in Urine by Test strip |
| 9795 | u-seulonta,ket |  |  | 790 | 425 | 100% | name+values | 85.7 | [1, 1, 1, 1, 1, 2, 2, 2, 3] |  |  | POS 15%, NEG 82% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 9796 | u-seulonta,leu |  |  | 779 | 419 | 100% | name+values | 58.92 | [1, 1, 2, 2, 2, 2, 3, 3, 4] |  |  | POS 43%, NEG 52% |  |  | Urine |  | Leukocyte esterase [Presence] in Urine by Test strip |
| 9797 | u-seulonta,nit |  |  | 783 | 420 | 100% | name | 100 |  |  |  | POS 12%, NEG 87% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 9798 | u-seulonta,ph |  |  | 789 | 425 | 100% | name+values | 0.63 | [5, 5.5, 5.5, 5.5, 6, 6, 6.5, 7, 7] |  |  |  |  |  | Urine |  | pH of Urine by Test strip |
| 9799 | u-seulonta,pro |  |  | 786 | 423 | 100% | name+values | 74.68 | [1, 1, 1, 1, 2, 2, 2, 2, 3] |  |  | POS 27%, NEG 65% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 9800 | virtsankemiallinenseulonta |  |  | 19343 | 8530 | 100% | name | 100 |  |  | N[66] |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 9801 | äitiysneuvoloideninfektioseulontapaketti |  |  | 111 | 93 | 100% | name | 100 |  |  |  |  |  |  |  |  | Prenatal infectious disease screening panel - Serum |
| 9802 | äitiysneuvoloideninfektioseulontapaketti,seerumista |  |  | 115 | 107 | 100% | name | 100 |  |  |  |  |  |  |  |  | Prenatal infectious disease screening panel - Serum |
| 9803 | äitiysneuvoloidenseulontatutkimus |  |  | 1073 | 988 | 100% | name | 100 |  |  |  |  |  |  |  |  | Prenatal screening panel - Serum |

