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
Here is group 211.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3012516 | Albumin [Mass/volume] in Urine | LOINC | TRUE | g/L | 1.000 | 18,841,060 |
| 3020682 | Albumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 1.000 | 547,330 |
| 40763091 | Bacteria identified in Peritoneal dialysis fluid by Culture | LOINC | TRUE |  | 1.000 | 6,480 |
| 3017754 | Calcium/Creatinine [Molar ratio] in Urine | LOINC | TRUE | 1 | 1.000 | 6,500 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 6,720,790 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 880,220 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 3,902,940 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 2,402,890 |
| 3033836 | Magnesium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 312,000 |
| 3044316 | Mercury [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3000068 | oxyCODONE [Presence] in Urine | LOINC | TRUE |  | 1.000 | 4,962,540 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 21491252 | Selenium [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3015076 | Soybean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 493,640 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3051409 | Alpha-1-Microglobulin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.971 | 0 |
| 3034485 | Albumin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.957 | 18,042,310 |
| 3030451 | Calcium/Creatinine [Molar ratio] in 24 hour Urine | LOINC | TRUE | 1 | 0.952 | 0 |
| 3007579 | Soybean dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 3002812 | Albumin/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*3 | 0.947 | 77,890 |
| 46235897 | Albumin/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | g/mol | 0.946 | 0 |
| 649179 | Soybean IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.944 | 0 |
| 3002481 | Calcium/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.943 | 37,760 |
| 1988702 | Alpha-1-Microglobulin/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.939 | 0 |
| 3044311 | Mercury [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.937 | 0 |
| 1175982 | Bacteria identified in Peritoneal dialysis fluid by Aerobe culture | LOINC | TRUE |  | 0.934 | 0 |
| 3018913 | Phosphate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.934 | 0 |
| 37170244 | Calcium/creatinine molar concentration ratio in urine | SNOMED | TRUE |  | 0.932 | 0 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.931 | 1,125,480 |
| 3025327 | Soybean IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 1,000 |
| 649500 | Albumin/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.927 | 0 |
| 3007534 | oxyCODONE [Presence] in Specimen | LOINC | TRUE |  | 0.927 | 34,800 |
| 1175346 | Bacteria identified in Peritoneal dialysis fluid by Anaerobe culture | LOINC | TRUE |  | 0.925 | 0 |
| 3008960 | Albumin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.923 | 25,290 |
| 3025037 | Bacteria identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.923 | 154,390 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.920 | 35,200 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.919 | 3,040,140 |
| 3000819 | Albumin/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.918 | 137,720 |
| 3021016 | oxyCODONE [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.918 | 3,753,820 |
| 647628 | Cannabinoids synthetic [Presence] in Urine | LOINC | FALSE |  | 0.917 | 0 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 37173623 | Albumin mass concentration in urine | SNOMED | TRUE |  | 0.909 | 0 |
| 3010015 | Selenium [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.909 | 0 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.908 | 6,710 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.907 | 102,780 |
| 3009578 | Black Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 0 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.907 | 192,550 |
| 3035982 | Calcium/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.907 | 72,820 |
| 3011306 | Selenium [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.906 | 10,440 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.905 | 534,400 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 4,788,950 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 836,870 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.902 | 4,651,140 |
| 3006843 | Mercury [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.902 | 11,900 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.901 | 0 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 8,190 |
| 3007015 | Cashew nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.899 | 189,160 |
| 40764032 | Soybean IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 3010493 | Viscosity of Serum | LOINC | TRUE | cP | 0.898 | 27,540 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.898 | 0 |
| 3022826 | Microalbumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.897 | 527,850 |
| 3005639 | oxyCODONE [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.896 | 817,620 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 40768460 | Soybean native (nGly m) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.894 | 7,220 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.894 | 98,080 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.894 | 14,910 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 40762125 | Lactate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.893 | 489,350 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.893 | 17,660 |
| 43533744 | Soybean native (nGly m) 5 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.892 | 0 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.891 | 78,560 |
| 3021889 | Green Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 14,090 |
| 3012868 | oxyCODONE [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.891 | 6,670 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.890 | 28,332,170 |
| 3024362 | Bacteria identified in Dialysis fluid by Culture | LOINC | TRUE |  | 0.890 | 0 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.889 | 350,670 |
| 3006916 | Magnesium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.888 | 1,512,470 |
| 3039627 | Selenium [Moles/volume] in Red Blood Cells | LOINC | TRUE | umol/L | 0.888 | 0 |
| 3035067 | Mercury [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.888 | 0 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.888 | 394,272,380 |
| 3018411 | Mung Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3045571 | Creatinine/Calcium [Mass Ratio] in Urine | LOINC | TRUE |  | 0.885 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.885 | 421,865,550 |
| 3023147 | Calcium/Creatinine [Mass Ratio] in 2 hour Urine | LOINC | TRUE | /10*3 | 0.885 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.885 | 1,900 |
| 3017250 | Creatinine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.884 | 35,760,710 |
| 3007893 | Nutmeg IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 2,910 |
| 649233 | Calcium/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.882 | 0 |
| 3012095 | Magnesium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.882 | 4,765,280 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 42,560 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3032482 | Selenium [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.881 | 0 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 22,960 |
| 37173201 | Albumin/creatinine mass concentration ratio in urine | SNOMED | TRUE |  | 0.880 | 0 |
| 3040510 | Creatinine [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.879 | 0 |
| 3027035 | Albumin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.879 | 136,390 |
| 3038830 | Creatinine [Moles/volume] in Urine --baseline | LOINC | TRUE | mmol/L | 0.878 | 0 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.878 | 410,617,930 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 0.877 | 197,850 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.876 | 6,797,280 |
| 40763957 | Albumin [Mass/volume] in Urine from Fetus | LOINC | TRUE | mg/L | 0.876 | 0 |
| 40759053 | Lactate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.873 | 1,504,690 |
| 3000483 | Glucose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.871 | 61,133,820 |
| 46235168 | Fasting glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 3000943 | Bacteria # 2 identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.870 | 0 |
| 3007953 | Mercury [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.869 | 21,740 |
| 3034223 | HYDROcodone [Presence] in Urine | LOINC | TRUE |  | 0.868 | 178,920 |
| 3030015 | Alpha-2-Macroglobulin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.868 | 0 |
| 3023949 | Allscale IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.868 | 0 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.868 | 144,830 |
| 3012932 | Hazelnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 174,410 |
| 3016528 | Bacteria # 4 identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.867 | 0 |
| 3007315 | Brazil Nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 73,550 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.866 | 0 |
| 4091300 | Dexamethasone suppression test | SNOMED | TRUE |  | 0.866 | 1,510 |
| 3018086 | Chloride [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.865 | 28,740 |
| 3015711 | Magnesium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.865 | 18,910 |
| 3008512 | Albumin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.864 | 111,620 |
| 648044 | oxyCODONE [Measurement] in Urine | LOINC | FALSE |  | 0.864 | 0 |
| 3002000 | Albumin [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.863 | 20,960 |
| 3028300 | Cannabinoids [Presence] in Urine | LOINC | TRUE |  | 0.863 | 647,870 |
| 3000837 | Albumin/Creatinine [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.863 | 19,700 |
| 40761531 | oxyCODONE+oxyMORphone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.862 | 354,240 |
| 4108431 | Albumin/creatinine ratio measurement | SNOMED | TRUE |  | 0.861 | 2,174,500 |
| 3027165 | Pistachio IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.861 | 58,800 |
| 42528737 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.861 | 0 |
| 3021618 | Bacteria # 5 identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.860 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 36305689 | Fungus identified in Peritoneal dialysis fluid by Culture | LOINC | TRUE |  | 0.860 | 1,430 |
| 3020979 | Major crossmatch.re-crossmatch [Interpretation] | LOINC | TRUE |  | 0.860 | 0 |
| 3011841 | English Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.860 | 2,380 |
| 3010799 | Bacteria # 3 identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.860 | 0 |
| 3024218 | Fig IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.859 | 0 |
| 3035060 | Mercury [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.856 | 1,500 |
| 647643 | Cashew nut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.855 | 0 |
| 3017497 | Pine Nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 20,430 |
| 3016031 | Almond IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.853 | 199,410 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 3020874 | Milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.852 | 229,430 |
| 40763958 | oxyCODONE+oxyMORphone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.852 | 0 |
| 645763 | Pecan nut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.851 | 0 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.851 | 1,355,120 |
| 3044318 | Oxalate/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*3 | 0.851 | 0 |
| 37172388 | Albumin mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.850 | 0 |
| 647156 | Mercury [Measurement] in Urine | LOINC | FALSE |  | 0.850 | 0 |
| 3052318 | Alpha-1-Microglobulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.850 | 0 |
| 3008455 | Magnesium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.850 | 24,230 |
| 3025644 | oxyMORphone [Presence] in Urine | LOINC | TRUE |  | 0.849 | 26,370 |
| 3001151 | Sole IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.848 | 2,350 |
| 37160873 | Selenium molar concentration in whole blood | SNOMED | TRUE |  | 0.847 | 0 |
| 46235212 | Alpha-1-acid glycoprotein/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.846 | 0 |
| 3003458 | Phosphate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.846 | 2,606,590 |
| 37161369 | Mercury molar concentration in urine | SNOMED | TRUE |  | 0.845 | 0 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.845 | 34,820 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 1,267,800 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.843 | 34,440 |
| 40769760 | Cannabinoids synthetic [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.842 | 17,350 |
| 3028469 | Citrate/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*3 | 0.842 | 7,880 |
| 3024232 | Phosphate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.842 | 357,330 |
| 3006893 | Glucose [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.841 | 29,300 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 0.840 | 824,550 |
| 3013708 | Smelt IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.840 | 0 |
| 3013902 | Perch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 2,340 |
| 3009795 | Cola IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 0 |
| 3013765 | Hay IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 0 |
| 3017894 | Mustard IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.835 | 11,200 |
| 3000656 | Milk powder IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.835 | 0 |
| 3008534 | Eel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.834 | 0 |
| 3025665 | Magnesium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.833 | 7,170 |
| 3019466 | Alpha aminoadipate/Creatinine [Ratio] in Urine | LOINC | TRUE | mmol/kg | 0.833 | 1,120 |
| 3003633 | Ovomucoid IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.833 | 23,010 |
| 3015123 | Egg yolk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.833 | 46,600 |
| 4150222 | Blood coagulation panel | SNOMED | TRUE |  | 0.832 | 520,380 |
| 37151762 | Mercury molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.831 | 0 |
| 46237005 | Alpha-1-Microglobulin [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 3007437 | Mercury [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.828 | 0 |
| 646324 | Alpha-1-Microglobulin [Measurement] in Urine | LOINC | FALSE |  | 0.827 | 0 |
| 3017400 | Magnesium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.825 | 5,780 |
| 3004068 | Alpha aminoadipate/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.825 | 0 |
| 3036932 | Minor crossmatch [Interpretation] | LOINC | TRUE |  | 0.825 | 0 |
| 3001079 | Blood group antibody screen [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.825 | 2,520,530 |
| 43533965 | Cannabinoids synthetic [Presence] in Blood | LOINC | TRUE |  | 0.825 | 0 |
| 3019652 | Selenium [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.822 | 47,590 |
| 43533967 | UR-144 (synthetic cannabinoid) [Presence] in Blood | LOINC | TRUE |  | 0.822 | 0 |
| 3026160 | Phosphate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.821 | 0 |
| 43055010 | Cannabinoids synthetic [Presence] in Specimen by Screen method | LOINC | TRUE |  | 0.820 | 14,150 |
| 4090967 | Low dose dexamethasone suppression test | SNOMED | TRUE |  | 0.818 | 0 |
| 3041907 | Viscosity of Serum Qualitative | LOINC | TRUE |  | 0.817 | 0 |
| 3024316 | Viscosity of Plasma | LOINC | TRUE | cP | 0.816 | 12,140 |
| 4091301 | High dose dexamethasone suppression test | SNOMED | TRUE |  | 0.816 | 0 |
| 37172764 | Magnesium molar concentration in blood | SNOMED | TRUE |  | 0.815 | 0 |
| 646786 | Synthetic opioids [Presence] in Urine | LOINC | FALSE |  | 0.814 | 0 |
| 3039866 | Selenium [Moles/mass] in Tissue | LOINC | TRUE | umol/kg | 0.813 | 0 |
| 3020614 | Blood group antibody screen.cell I [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 3035960 | Phosphate [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.811 | 0 |
| 3013590 | Selenium [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.810 | 0 |
| 37155453 | Selenium molar concentration in serum | SNOMED | TRUE |  | 0.808 | 0 |
| 3037431 | Blood group antibody screen.cell II [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.808 | 10,280 |
| 2212149 | Dexamethasone suppression panel, 48 hour This panel must include the following: Free cortisol, urine (82530 x 2) Cortisol (82533 x 2) Volume measurement for timed collection (81050 x 2) | CPT4 | TRUE |  | 0.806 | 6,940 |
| 645600 | Synthetic fentanyl analogs [Presence] in Urine | LOINC | FALSE |  | 0.806 | 0 |
| 3021197 | Magnesium Ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.805 | 249,540 |
| 40771890 | Blood group antibody screen [Presence] in Cord blood | LOINC | TRUE |  | 0.804 | 1,410 |
| 3013294 | Phosphate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.804 | 3,840 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 0.802 | 1,972,810 |
| 43533595 | Magnesium Ionized [Moles/volume] in Blood by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.802 | 91,290 |
| 3006932 | Cannabinoids [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.801 | 20,704,000 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 4106876 | Coagulation panel for thrombosis | SNOMED | TRUE |  | 0.798 | 0 |
| 3028064 | Tetrahydrocannabinol [Presence] in Urine | LOINC | TRUE |  | 0.797 | 1,599,510 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 3016576 | Blood group antibody screen [Presence] in Serum or Plasma from Donor | LOINC | TRUE |  | 0.789 | 3,570 |
| 3036372 | Blood group antibody screen.cell III [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.789 | 0 |
| 3022229 | Phosphate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.788 | 16,340 |
| 4202372 | Blood coagulation panel, DIC | SNOMED | TRUE |  | 0.788 | 0 |
| 3003488 | Major crossmatch [Interpretation] by Immediate spin | LOINC | TRUE |  | 0.787 | 18,646,360 |
| 3016351 | Blood group antibody screen [Presence] in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.786 | 1,444,220 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.785 | 59,780 |
| 3005162 | Calcium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.784 | 5,232,020 |
| 3036505 | Phosphoethanolamine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.781 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 3964735 | Blood group antibody screen [Presence] in Blood from Newborn | LOINC | TRUE |  | 0.780 | 0 |
| 3003160 | Major crossmatch [Interpretation] --post immediate spin | LOINC | TRUE |  | 0.778 | 0 |
| 3015789 | Blood group antigens present [Identifier] in Blood | LOINC | TRUE |  | 0.775 | 3,460 |
| 44817152 | Blood group antibody screen [Presence] in Serum or Plasma by GEL | LOINC | TRUE |  | 0.773 | 2,990 |
| 3045509 | PT and aPTT panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.771 | 160,480 |
| 3048268 | PT and aPTT and Fibrinogen panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.769 | 0 |
| 3049997 | Major crossmatch [Interpretation] --after transfusion reaction | LOINC | TRUE |  | 0.766 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3001997 | Major crossmatch [Interpretation] by Prewarmed | LOINC | TRUE |  | 0.763 | 0 |
| 1616323 | Hereditary breast and gynecologic cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.763 | 0 |
| 3044182 | Acetaminophen+oxyCODONE [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.757 | 82,760 |
| 4058480 | Blood/plasma viscosimetry | SNOMED | TRUE |  | 0.757 | 0 |
| 1617093 | Nuclear antibody panel - Serum | LOINC | TRUE |  | 0.756 | 0 |
| 3041106 | Extrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.756 | 11,540 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.755 | 62,320 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3051807 | B cell crossmatch [Interpretation] | LOINC | TRUE |  | 0.753 | 49,260 |
| 36303714 | Connective tissue autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.750 | 0 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.749 | 0 |
| 3038350 | Major crossmatch [Interpretation] by Electronic | LOINC | TRUE |  | 0.747 | 13,187,150 |
| 3041678 | Intrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.745 | 11,540 |
| 43055495 | Intrinsic coagulation factor activity 4 panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.744 | 0 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.744 | 0 |
| 36660106 | Myelopathy autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.743 | 0 |
| 44786996 | Sodium and Potassium panel [Moles/volume] - Blood | LOINC | TRUE |  | 0.743 | 0 |
| 43055496 | Extrinsic coagulation factor activity 4 panel - Platelet poor plasma | LOINC | TRUE |  | 0.743 | 0 |
| 1988361 | Dysautonomia autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.735 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3045783 | Sodium and Potassium panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.728 | 0 |
| 709854 | Hereditary breast cancer-related disorders (eg, hereditary breast cancer, hereditary ovarian cancer, hereditary endometrial cancer), genomic sequence analysis panel utilizing a combination of NGS, Sanger, MLPA, and array CGH, with mRNA analytics to res... | CPT4 | TRUE |  | 0.724 | 0 |
| 709880 | Hereditary breast cancer-related disorders (eg, hereditary breast cancer, hereditary ovarian cancer, hereditary endometrial cancer), genomic sequence analysis and deletion/duplication analysis panel (ATM, BRCA1, BRCA2, CDH1, CHEK2, PALB2, PTEN, and TP53) | CPT4 | TRUE |  | 0.723 | 0 |
| 3031964 | Paraneoplastic Ab panel - Serum | LOINC | TRUE |  | 0.721 | 1,370 |
| 1616512 | Necrotizing myopathy autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.720 | 0 |
| 3010190 | Viscosity of Body fluid | LOINC | TRUE | cP | 0.719 | 8,520 |
| 1616537 | Hereditary cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.715 | 0 |
| 36659957 | Axonal autoimmune Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.714 | 0 |
| 1616798 | Myasthenia gravis and Lambert-Eaton syndrome autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.713 | 0 |
| 3046513 | Cardiolipin IgA and IgG and IgM panel - Serum | LOINC | TRUE |  | 0.711 | 26,040 |
| 3005991 | Glycerol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.711 | 0 |
| 44787052 | MICA IgG panel - Serum | LOINC | TRUE |  | 0.710 | 0 |
| 4153143 | Plasma viscosity measurement | SNOMED | TRUE |  | 0.710 | 0 |
| 36304575 | Protein and creatinine panel - Urine | LOINC | TRUE |  | 0.709 | 280,910 |
| 4267527 | Plasma viscosity - finding | SNOMED | TRUE |  | 0.707 | 0 |
| 42627946 | Hereditary breast cancer-related disorders (eg, hereditary breast cancer, hereditary ovarian cancer, hereditary endometrial cancer); duplication/deletion analysis panel, must include analyses for BRCA1, BRCA2, MLH1, MSH2, and STK11 (Deprecated) | CPT4 | TRUE |  | 0.705 | 17,860 |
| 3028652 | Viscosity of Blood | LOINC | TRUE | cP | 0.704 | 0 |
| 4013017 | Evocative or suppression testing panel | SNOMED | TRUE |  | 0.702 | 0 |
| 648566 | Sodium/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.700 | 0 |
| 42627945 | Hereditary breast cancer-related disorders (eg, hereditary breast cancer, hereditary ovarian cancer, hereditary endometrial cancer, hereditary pancreatic cancer, hereditary prostate cancer), genomic sequence analysis panel, 5 or more genes, interrogati... | CPT4 | TRUE |  | 0.699 | 49,720 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 44790248 | Adrenal suppression test | SNOMED | TRUE |  | 0.692 | 0 |
| 742194 | Hereditary pan cancer (eg, hereditary breast and ovarian cancer, hereditary endometrial cancer, hereditary colorectal cancer), genomic sequence analysis panel utilizing a combination of ngs, sanger, mlpa, and array cgh, with mrna analytics... (Deprecated) | CPT4 | TRUE |  | 0.692 | 0 |
| 4007168 | Dexamethasone measurement | SNOMED | TRUE |  | 0.690 | 2,320 |
| 44805651 | Cortisol measurement after overnight dexamethasone | SNOMED | TRUE |  | 0.689 | 0 |
| 709855 | Hereditary ovarian cancer (eg, hereditary ovarian cancer, hereditary endometrial cancer), genomic sequence analysis panel utilizing a combination of NGS, Sanger, MLPA, and array CGH, with mRNA analytics to resolve variants of unknown significance when... | CPT4 | TRUE |  | 0.688 | 0 |
| 3009931 | Hyaluronate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.688 | 4,670 |
| 4293728 | Plasma bicarbonate measurement | SNOMED | TRUE |  | 0.687 | 0 |
| 21492525 | Creatine, guanidinoacetate and creatinine panel - Urine | LOINC | TRUE |  | 0.685 | 0 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.685 | 17,650 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 4194291 | Blood bicarbonate measurement | SNOMED | TRUE |  | 0.682 | 0 |
| 1092102 | Creatine, guanidinoacetate and creatinine panel - Serum or Plasma | LOINC | TRUE |  | 0.677 | 0 |
| 4227915 | Bicarbonate measurement | SNOMED | TRUE |  | 0.675 | 9,157,560 |
| 3047005 | Sodium/Creatinine [Ratio] in Urine | LOINC | TRUE | mol/kg | 0.674 | 45,960 |
| 4150494 | Serum bicarbonate measurement | SNOMED | TRUE |  | 0.671 | 163,720 |
| 37019871 | Corticotropin post CRH stimulation panel - Plasma | LOINC | TRUE |  | 0.670 | 0 |
| 4276431 | Bicarbonate level - finding | SNOMED | TRUE |  | 0.670 | 0 |
| 40760099 | Sodium/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | mol/kg | 0.667 | 0 |
| 4148728 | Fluid sample bicarbonate measurement | SNOMED | TRUE |  | 0.666 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.665 | 0 |
| 4091428 | Hydrocortisone suppression test | SNOMED | TRUE |  | 0.664 | 0 |
| 40482791 | Quantitative measurement of bicarbonate in arterial blood specimen | SNOMED | TRUE |  | 0.655 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.654 | 0 |
| 4136729 | Actual bicarbonate measurement | SNOMED | TRUE |  | 0.653 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.651 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 4133673 | Urine bicarbonate measurement | SNOMED | TRUE |  | 0.640 | 0 |
| 40756845 | Macroscopic examination, dissection, and preparation of tissue for non-microscopic analytical studies (eg, nucleic acid-based molecular studies); in conjunction with a touch imprint, intraoperative consultation, or frozen section, each tis... (Deprecated) | CPT4 | TRUE |  | 0.640 | 2,720 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.638 | 57,870 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.638 | 0 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.638 | 19,566,170 |
| 36660480 | Bicarbonate post secretin stimulation panel - Body fluid | LOINC | TRUE |  | 0.635 | 0 |
| 2213280 | Level I - Surgical pathology, gross examination only | CPT4 | TRUE |  | 0.628 | 5,702,030 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.624 | 2,719,960 |
| 42869893 | Pathology report.section heading | LOINC | TRUE |  | 0.612 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.612 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9333 | -askirje |  |  | 841 | 741 | 100% | name | 100 |  |  | N[436] |  |  |  |  |  |  |
| 9334 | -kskäynt |  |  | 14378 | 1410 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9335 | -viskos. |  |  | 1736 | 1256 | 100% | name | 100 |  |  | N[792] |  |  |  |  |  | Viscosity in Serum or Plasma |
| 9336 | b-brovcore |  |  | 355 | 352 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Hereditary breast and ovarian cancer panel - Blood |
| 9337 | b-jxkoe |  |  | 110 | 68 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 9338 | b-nakkrea |  |  | 501 | 341 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Sodium and Potassium and Creatinine panel - Blood |
| 9339 | b-sop.koe |  |  | 174 | 148 | 100% | name | 100 |  |  |  | NEG 7% |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 9340 | b-sopkoe |  |  | 707 | 293 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 9341 | deksametasoni-koe,lyhyt |  |  | 283 | 223 | 100% | name | 100 |  |  |  |  |  |  |  |  | Dexamethasone suppression test panel |
| 9342 | e-allover |  |  | 114 | 70 | 100% | name | 100 |  |  |  |  |  |  | Erythrocyte |  | Blood group antibodies [Presence] in Red Blood Cells |
| 9343 | ekg-atk |  |  | 206660 | 56786 | 100% | name+values | 99.96 | [10820, 20420, 30820, 40320, 50820, 60220, 70220, 80920, 90320] |  | N[12635] |  | EKG, sisältäen tietokoneanalyysin |  |  |  | 12 lead EKG panel |
| 9344 | fosfori,kokoveren | mmol/l | mmol/l | 308 | 248 | 100% | name+unit+values | 0 | [10.8, 11.1, 11.4, 11.7, 12, 12.2, 12.5, 12.8, 13.2] |  | N[308] |  |  |  |  |  | Phosphorus [Moles/volume] in Blood |
| 9345 | glukoosi,koneveri | mmol/l | mmol/l | 504 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 9346 | kalium,kokoveren | mmol/l | mmol/l | 310 | 251 | 100% | name+unit+values | 0 | [39.2, 41.3, 42.4, 43.9, 45, 45.8, 46.8, 48.1, 49.8] |  | N[310] |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 9347 | kalium,koneveri | mmol/l | mmol/l | 505 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 9348 | kloridi,koneveri | mmol/l | mmol/l | 505 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Chloride [Moles/volume] in Blood |
| 9349 | laktaatti,koneveri | mmol/l | mmol/l | 505 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Lactate [Moles/volume] in Blood |
| 9350 | lks-kokeet |  |  | 109 | 40 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9351 | magnesium,kokoveren | mmol/l | mmol/l | 317 | 257 | 100% | name+unit+values | 0 | [1.33, 1.39, 1.44, 1.48, 1.5, 1.53, 1.57, 1.62, 1.69] |  | N[317] |  |  |  |  |  | Magnesium [Moles/volume] in Blood |
| 9352 | mb-phhco3,dialyysi,koneveri |  |  | 121 | 61 | 100% | name | 100 |  |  |  |  |  |  |  |  | pH and Bicarbonate panel - Blood |
| 9353 | natrium,koneveri | mmol/l | mmol/l | 505 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Sodium [Moles/volume] in Blood |
| 9354 | nu-albkrea | mg/mmol | mg/mmol | 20992 | 10617 | 44% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.8, 1.2, 1.9, 3.3, 7.2, 23] | AF[,3.5] AM[,2.5] MF[,3.5] MM[,2.5] | N[3565];A[967];H[5751] |  |  |  | Night (morning) urine |  | Albumin/Creatinine [Ratio] in Urine |
| 9355 | nu-albkrea |  |  | 26250 | 10809 | 56% | name | 100 |  | AF[,3.5] AM[,2.5] MM[,3] | N[4701];A[12];H[55] | BELOW 50% |  |  | Night (morning) urine |  | Albumin/Creatinine [Ratio] in Urine |
| 9356 | oksikodoni |  |  | 190 | 66 | 100% | name | 100 |  |  |  | NEG 90% |  |  |  |  | Oxycodone [Presence] |
| 9357 | p-vuotope |  |  | 147 | 109 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Coagulation panel - Plasma |
| 9358 | pad2luomea |  |  | 196 | 191 | 100% | name | 100 |  |  |  |  |  |  |  |  | Surgical pathology study in Tissue |
| 9359 | pd-bavikäs |  |  | 196 | 67 | 100% | name | 100 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Bacteria identified in Peritoneal dialysis fluid by Culture |
| 9360 | pt-deksametasonikoe,lyhyt |  |  | 192 | 150 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Dexamethasone suppression test panel |
| 9361 | pt-dxm-r1 |  |  | 6485 | 5002 | 99% | name | 99.8 |  |  | N[158] |  | Pt-Deksametasoni-koe, lyhyt |  | Patient |  | Dexamethasone suppression test panel |
| 9362 | pt-ekg,sisältäentietokoneanalyysin |  |  | 8260 | 5833 | 100% | name | 100 |  |  | N[3109] |  |  |  | Patient |  | 12 lead EKG panel |
| 9363 | pt-ekg,sisältäentietokoneanalyysin(malmin)(pi) |  |  | 226 | 160 | 100% | name | 100 |  |  | N[226] |  |  |  | Patient |  | 12 lead EKG panel |
| 9364 | pt-ekg,sisältäätietokoneanalyysin |  |  | 5514 | 2998 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 12 lead EKG panel |
| 9365 | pt-ekgsis[lt[entietokoneanalyysin |  |  | 306 | 227 | 100% | name | 100 |  |  | N[183] |  |  |  | Patient |  | 12 lead EKG panel |
| 9366 | pt-ekgsisältäentietokoneanalyysin |  |  | 346 | 268 | 100% | name | 100 |  |  | N[129] |  |  |  | Patient |  | 12 lead EKG panel |
| 9367 | s-allcome |  |  | 144 | 142 | 100% | name | 100 |  |  | N[43] |  |  |  | Serum |  | Allergen mix IgE Ab [Units/volume] in Serum |
| 9368 | s-kemkäs |  |  | 696 | 171 | 100% | name | 100 |  |  | N[87] |  |  |  | Serum |  |  |
| 9369 | s-pähcome |  |  | 842 | 798 | 100% | name | 100 |  |  | N[455] |  |  |  | Serum |  | Nut mix IgE Ab [Units/volume] in Serum |
| 9370 | s-ruocome | u/ml | u/ml | 803 | 764 | 71% | name+unit+values | 0 | [0.02, 0.03, 0.04, 0.05, 0.08, 0.12, 0.2, 0.36, 1.26] |  | N[548];A[13];H[150] |  |  |  | Serum |  | Food mix IgE Ab [Units/volume] in Serum |
| 9371 | s-ruocome |  |  | 321 | 318 | 29% | name | 88.79 |  | AF[,0.35] AM[,0.35] | H[9] | ABOVE 3% |  |  | Serum |  | Food mix IgE Ab [Units/volume] in Serum |
| 9372 | s-soijae | u/ml | u/ml | 320 | 296 | 50% | name+unit+values | 0 | [0.01, 0.01, 0.03, 0.05, 0.11, 0.18, 0.39, 0.86, 2.77] | AF[0,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[24];A[68];H[31] |  |  |  | Serum |  | Soybean IgE Ab [Units/volume] in Serum |
| 9373 | s-soijae |  |  | 319 | 312 | 50% | name | 87.15 |  | AF[0,0.35] AM[,0.35] | N[53];H[14] | BELOW 32% |  |  | Serum |  | Soybean IgE Ab [Units/volume] in Serum |
| 9374 | s-vaskuab |  |  | 1068 | 993 | 100% | name | 100 |  |  | N[515] |  |  |  | Serum |  | Vasculitis autoantibody panel - Serum |
| 9375 | s-yskät |  |  | 102 | 99 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 9376 | seleenikokoveren | umol/l | umol/l | 350 | 281 | 100% | name+unit+values | 0 | [1.7, 1.8, 1.9, 2.1, 2.2, 2.3, 2.6, 3, 3.6] |  | N[350] |  |  |  |  |  | Selenium [Moles/volume] in Blood |
| 9377 | sprxkoe1 |  |  | 156 | 94 | 100% | name | 100 |  |  | N[71] |  |  |  |  |  |  |
| 9378 | u-a1mikre |  |  | 129 | 80 | 100% | name+values | 10.85 | [0.9, 2.2, 3.5, 6.9, 8.6, 10.4, 13.6, 17.3, 32.1] |  | H[77] |  |  |  | Urine |  | Alpha-1-Microglobulin/Creatinine [Ratio] in Urine |
| 9379 | u-alb/kre | g/mol | g/mol | 142 | 67 | 3% | name+unit+values | 0 | [1.8, 3.1, 3.9, 5.3, 8.2, 16.5, 32.9, 51.6, 138.7] |  | A[114] |  |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 9380 | u-alb/kre | mg/mmol | mg/mmol | 2590 | 1380 | 50% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.8, 1.2, 2, 4, 8.9, 29.1] | AF[0,3] AM[,3] | N[261];A[906];L[10] |  |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 9381 | u-alb/kre |  |  | 2487 | 1352 | 48% | name | 96.82 |  | AF[,3] AM[,3] | N[131];A[29] | BELOW 78% |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 9382 | u-alb/kre,u-alb |  |  | 247 | 88 | 100% | name+values | 39.27 | [6.1, 7.3, 9.1, 12, 15.2, 19.1, 36.3, 64.5, 182.7] |  |  | BELOW 38% |  |  | Urine |  | Albumin [Mass/volume] in Urine |
| 9383 | u-alb/kre,u-alb/krea | mg/mmol | mg/mmol | 148 | 67 | 60% | name+unit+values | 0 | [0.6, 0.7, 1, 1.4, 1.9, 2.9, 5.3, 10.2, 23.4] |  |  |  |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 9384 | u-alb/kre,u-krea |  |  | 247 | 88 | 100% | name+values | 0.81 | [3.7, 4.7, 5.9, 6.7, 7.6, 8.6, 9.8, 10.7, 12.9] |  |  |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 9385 | u-alb/krea | mg/mmol | mg/mmol | 879 | 488 | 51% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.7, 1.1, 1.9, 2.8, 5.6, 14.8] | AM[0,2.5] | N[16];A[265] |  |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 9386 | u-alb/krea |  |  | 812 | 522 | 47% | name | 100 |  | AF[0,3.5] AM[0,2.5] | N[21] | BELOW 27% |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 9387 | u-albkrea | mg/mmol | mg/mmol | 10666 | 5842 | 41% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.7, 1, 1.3, 1.8, 3, 9.1] | AF[,3.5] AM[,2.5] MF[,3.5] MM[,2.5] | N[89];A[1759];H[349] |  |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 9388 | u-albkrea |  |  | 15520 | 7699 | 59% | name+values | 73.85 | [0.4, 0.7, 1.1, 2, 3.5, 5, 7.9, 14.5, 37.6] | AF[,3.5] AM[,2.5] | N[290];A[1698];H[628] | BELOW 55% |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 9389 | u-cakre |  |  | 107 | 21 | 100% | name | 48.6 |  |  |  |  |  |  | Urine |  | Calcium/Creatinine [Molar ratio] in Urine |
| 9390 | u-hg | nmol/l | nmol/l | 110 | 43 | 79% | name+unit | 0.91 |  |  |  |  | U -Elohopea |  | Urine |  | Mercury [Moles/volume] in Urine |
| 9391 | u-liuskakokeet |  |  | 11368 | 6654 | 100% | name | 100 |  |  | N[8] |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 9392 | u-oksik-o |  |  | 4127 | 1817 | 100% | name | 100 |  |  | N[1407];A[19] | POS 2%, NEG 95% | U -Oksikodoni (kval) |  | Urine | Qualitative test (also semi-quantitative) | Oxycodone [Presence] in Urine |
| 9393 | u-oksikodoni(kval) |  |  | 267 | 182 | 100% | name | 100 |  |  | N[56] | NEG 95% |  |  | Urine |  | Oxycodone [Presence] in Urine |
| 9394 | u-spice-o |  |  | 263 | 52 | 100% | name | 100 |  |  | N[185] |  |  |  | Urine | Qualitative test (also semi-quantitative) | Synthetic cannabinoids [Presence] in Urine |

