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
Here is group 14.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 11,270 |
| 3044539 | Alkaline phosphatase.intestinal [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3044039 | Cell count panel - Body fluid | LOINC | TRUE |  | 1.000 | 35,050 |
| 3045788 | Cell count panel - Pleural fluid | LOINC | TRUE |  | 1.000 | 0 |
| 3044941 | Cell count panel - Synovial fluid | LOINC | TRUE |  | 1.000 | 2,680 |
| 3044007 | Cell count panel - Peritoneal fluid | LOINC | TRUE |  | 1.000 | 10,420 |
| 3044290 | Cell count panel - Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 15,300 |
| 42870529 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay | LOINC | TRUE | mmol/L | 1.000 | 316,650 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 880,220 |
| 3029856 | Leukocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 1.000 | 6,270 |
| 3023487 | Leukocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 1.000 | 32,990 |
| 3023199 | Leukocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 1.000 | 73,380 |
| 3000475 | Leukocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*6/L | 1.000 | 33,280 |
| 4147583 | Specific gravity of urine | SNOMED | TRUE |  | 1.000 | 0 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 3021253 | Trimethoprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 1.000 | 1,579,940 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 44816654 | Soluble fms-like tyrosine kinase-1 [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.984 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 42870305 | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.956 | 0 |
| 42870306 | Alkaline phosphatase.intestinal 3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.951 | 0 |
| 1988100 | Leukocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.946 | 0 |
| 40763641 | Cell count and Differential panel - Peritoneal dialysis fluid | LOINC | TRUE |  | 0.943 | 0 |
| 3033206 | Leukocytes other [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.941 | 0 |
| 3001076 | Trimethoprim [Susceptibility] | LOINC | TRUE |  | 0.941 | 84,950 |
| 3040562 | Leukocytes [#/volume] in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | 10*9/L | 0.940 | 0 |
| 21495030 | Cell count and Differential panel - Dialysis fluid | LOINC | TRUE |  | 0.939 | 0 |
| 3019055 | Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.938 | 0 |
| 3009966 | Cholesterol in LDL [Mass/volume] in Serum or Plasma by Direct assay | LOINC | TRUE | mg/L | 0.937 | 28,910,310 |
| 3033183 | Leukocytes other [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.936 | 0 |
| 3002858 | Leukocytes [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.934 | 157,370 |
| 3033822 | Leukocytes [#/volume] in Peritoneal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.933 | 19,060 |
| 3044298 | Cell count and Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.931 | 30,610 |
| 3033195 | Leukocytes other [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.931 | 0 |
| 3045777 | Cell count and Differential panel - Synovial fluid | LOINC | TRUE |  | 0.928 | 0 |
| 3033878 | Leukocytes [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*6/L | 0.924 | 137,020 |
| 3037822 | Leukocytes [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.924 | 106,750 |
| 3038189 | Leukocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*6/L | 0.923 | 13,300 |
| 3044320 | Cell count and Differential panel - Peritoneal fluid | LOINC | TRUE |  | 0.923 | 0 |
| 3044478 | Alkaline phosphatase.intestinal+renal [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.922 | 0 |
| 3044045 | Cell count and Differential panel - Body fluid | LOINC | TRUE |  | 0.921 | 130,020 |
| 3037296 | Leukocytes [#/volume] in Pleural fluid by Automated count | LOINC | TRUE | 10*9/L | 0.921 | 12,230 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.918 | 233,686,740 |
| 3044282 | Cell count and Differential panel - Pleural fluid | LOINC | TRUE |  | 0.918 | 0 |
| 3012720 | Neutrophils [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.914 | 0 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.909 | 3,110,520 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.908 | 6,710 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.907 | 192,550 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3030833 | Lymphocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.904 | 7,670 |
| 42868609 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Pleural fluid | LOINC | TRUE | 10*9/L | 0.902 | 0 |
| 43533618 | Ormetroprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.902 | 0 |
| 3031154 | Granulocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.901 | 40,790 |
| 3051232 | Leukocytes [#/volume] in Dialysis fluid | LOINC | TRUE | 10*9/L | 0.901 | 0 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.898 | 0 |
| 44786797 | Granulocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.898 | 0 |
| 40771016 | Leukocytes other [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.896 | 0 |
| 3008359 | Neutrophils [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.896 | 9,840 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3009328 | Leukocytes [#/volume] in Pericardial fluid | LOINC | TRUE | 10*6/L | 0.894 | 1,480 |
| 40757361 | Cell count and Diff panel with Gluc and Prot - Cerebral spinal fluid | LOINC | TRUE |  | 0.893 | 0 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.893 | 17,660 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.892 | 16,160 |
| 4016234 | Cell count, pleural fluid | SNOMED | TRUE |  | 0.892 | 0 |
| 42870590 | Cell count panel - Pericardial fluid | LOINC | TRUE |  | 0.891 | 0 |
| 3030845 | Lymphocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.890 | 3,820 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.887 | 64,100 |
| 3031142 | Granulocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.886 | 6,450 |
| 3021538 | Neutrophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.886 | 4,140 |
| 40771017 | Leukocytes other [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.885 | 1,900 |
| 3017250 | Creatinine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.884 | 35,760,710 |
| 3027572 | Xanthochromia [Presence] of Cerebral spinal fluid Qualitative | LOINC | TRUE |  | 0.884 | 36,780 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 40771018 | Leukocytes other [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.883 | 0 |
| 3032064 | Lymphocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.881 | 4,660 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.881 | 0 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.881 | 17,390 |
| 3040510 | Creatinine [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.879 | 0 |
| 3038830 | Creatinine [Moles/volume] in Urine --baseline | LOINC | TRUE | mmol/L | 0.878 | 0 |
| 4016233 | Cell count, peritoneal fluid | SNOMED | TRUE |  | 0.878 | 0 |
| 44786796 | Mononuclear cells [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.877 | 0 |
| 3005829 | Sulfonamide [Susceptibility] | LOINC | TRUE |  | 0.876 | 0 |
| 3013635 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.875 | 336,720 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.873 | 667,050 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 40757365 | Cell count and Diff panel with Gluc and Prot - Body fluid | LOINC | TRUE |  | 0.872 | 0 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.867 | 0 |
| 3044715 | Alkaline phosphatase.liver [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 0 |
| 3045524 | Bilirubin direct and total panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.862 | 162,740 |
| 4281824 | Cell count and differential, peritoneal fluid | SNOMED | TRUE |  | 0.862 | 0 |
| 1175889 | Cholesterol in LDL 1 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.861 | 0 |
| 1989222 | Leukocytes [#/volume] in Bronchoalveolar lavage by Automated count | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 4220540 | Cell count and differential, pleural fluid | SNOMED | TRUE |  | 0.860 | 0 |
| 36303309 | Sulfathiazole [Susceptibility] | LOINC | TRUE |  | 0.860 | 0 |
| 4133662 | Peritoneal dialysis fluid cell count | SNOMED | TRUE |  | 0.858 | 0 |
| 3038988 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.858 | 298,720 |
| 3035521 | Bilirubin.direct/Bilirubin.total in Serum or Plasma | LOINC | TRUE | % | 0.858 | 1,532,330 |
| 3018522 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.857 | 0 |
| 1989460 | Leukocytes [#/volume] in Bronchoalveolar lavage by Manual count | LOINC | TRUE | 10*9/L | 0.857 | 0 |
| 3042479 | Alkaline phosphatase.bone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.857 | 2,200 |
| 3028437 | Cholesterol in LDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.856 | 124,476,490 |
| 1175998 | Cholesterol in LDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.856 | 0 |
| 4241221 | Cell count, body fluid | SNOMED | TRUE |  | 0.855 | 2,502,160 |
| 4263865 | Cell count of synovial fluid | SNOMED | TRUE |  | 0.855 | 0 |
| 1175617 | Cholesterol in LDL 5 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.853 | 0 |
| 37397907 | Pleural fluid cell count | SNOMED | TRUE |  | 0.853 | 0 |
| 1175571 | Cholesterol in LDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.853 | 0 |
| 3020990 | Alkaline phosphatase.intestinal/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.852 | 103,530 |
| 4014487 | Cell count, cerebrospinal fluid | SNOMED | TRUE |  | 0.852 | 57,690 |
| 1175794 | Cholesterol in LDL 7 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 36304622 | Ormetoprim+Sulfadimethoxine [Susceptibility] | LOINC | TRUE |  | 0.845 | 0 |
| 36303396 | Sulfadimethoxine [Susceptibility] | LOINC | TRUE |  | 0.845 | 0 |
| 3028949 | Nucleated cells [#/volume] in Bronchial specimen by Manual count | LOINC | TRUE | 10*6/L | 0.842 | 6,880 |
| 3025217 | Xanthochromia [Presence] of Body fluid Qualitative | LOINC | TRUE |  | 0.841 | 99,010 |
| 4286658 | Cell count and differential, cerebrospinal fluid | SNOMED | TRUE |  | 0.841 | 135,040 |
| 44816655 | Soluble fms-like tyrosine kinase-1/placental growth factor [Ratio] in Serum | LOINC | TRUE | % | 0.840 | 2,510 |
| 40762348 | Cell count and Differential panel - Pericardial fluid | LOINC | TRUE |  | 0.839 | 0 |
| 1988274 | Cells Counted Total [#] in Bronchoalveolar lavage | LOINC | TRUE | 1 | 0.839 | 0 |
| 3039488 | Alkaline phosphatase.intestinal 2/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.837 | 0 |
| 1092041 | Xanthochromia [Presence] of Specimen Qualitative | LOINC | TRUE |  | 0.836 | 0 |
| 3039730 | Alkaline phosphatase.intestinal 3/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.834 | 0 |
| 3047120 | Alkaline phosphatase.liver+bone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.834 | 0 |
| 1259598 | Other cells/Leukocytes in Bronchoalveolar lavage by Manual count | LOINC | TRUE | % | 0.830 | 0 |
| 3035211 | Cells Counted Total [#] in Peritoneal fluid | LOINC | TRUE | 1 | 0.829 | 11,100 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.827 | 139,050 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.826 | 211,150 |
| 43054874 | Cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.824 | 17,590 |
| 4193927 | Cell count and differential, body fluid | SNOMED | TRUE |  | 0.823 | 0 |
| 3034076 | Specific gravity of 24 hour Urine | LOINC | TRUE |  | 0.823 | 8,130 |
| 3004206 | Cells Counted Total [#] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.820 | 215,500 |
| 35609595 | Urine specific gravity | SNOMED | TRUE |  | 0.820 | 0 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.819 | 3,768,370 |
| 40758914 | Nucleated cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.817 | 85,350 |
| 1469591 | Tubular cells [#/volume] in Urine sediment | LOINC | TRUE | /uL | 0.817 | 0 |
| 1989461 | Erythrocytes [#/volume] in Bronchoalveolar lavage by Manual count | LOINC | TRUE | 10*12/L | 0.816 | 0 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.816 | 2,559,630 |
| 37399695 | Presence of xanthochromia | SNOMED | TRUE |  | 0.816 | 0 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 3036391 | Cells Counted Total [#] in Synovial fluid | LOINC | TRUE | 1 | 0.814 | 15,210 |
| 1988099 | Erythrocytes [#/volume] in Bronchoalveolar lavage by Automated count | LOINC | TRUE | 10*12/L | 0.813 | 0 |
| 4269727 | Synovial fluid cell count - finding | SNOMED | TRUE |  | 0.809 | 0 |
| 1469835 | Neutrophils/cells in Bronchoalveolar lavage | LOINC | TRUE | % | 0.809 | 0 |
| 44816662 | Soluble fms-like tyrosine kinase-1 and placental growth factor panel - Serum or Plasma | LOINC | TRUE |  | 0.805 | 0 |
| 4014489 | Cell count, urine | SNOMED | TRUE |  | 0.803 | 0 |
| 3034578 | Cells Counted Total [#] in Body fluid | LOINC | TRUE | 1 | 0.802 | 111,490 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.801 | 125,016,930 |
| 4175470 | Specific gravity | SNOMED | TRUE |  | 0.801 | 108,390 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 3004229 | Colony count [#/volume] in Dialysis fluid | LOINC | TRUE | 10*3/L | 0.798 | 0 |
| 3022036 | Colony count [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.798 | 131,340 |
| 37399247 | CSF (cerebrospinal fluid) cell count | SNOMED | TRUE |  | 0.797 | 0 |
| 3041920 | Lymphocytes/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.793 | 6,270 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.790 | 0 |
| 3041071 | Nucleated cells [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.788 | 0 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.786 | 0 |
| 1175825 | Sexually transmitted pathogens panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.785 | 7,900 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.783 | 221,540 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.782 | 0 |
| 36303790 | Epithelial cells [Presence] in Urine | LOINC | TRUE |  | 0.781 | 34,860 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 37021492 | Other cells/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.780 | 0 |
| 44816705 | Nucleated cells [#/volume] in Dialysis fluid by Manual count | LOINC | TRUE | 10*6/L | 0.776 | 0 |
| 3043347 | Bilirubin.direct [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.776 | 0 |
| 647600 | Bilirubin.direct [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.776 | 0 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.775 | 130,388,900 |
| 3027597 | Bilirubin.direct [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.775 | 42,178,840 |
| 36304340 | Urinary cell count CNAMTS panel - 3 hour Urine | LOINC | TRUE |  | 0.774 | 0 |
| 4065802 | CSF appearance: xanthochromia | SNOMED | TRUE |  | 0.774 | 0 |
| 3029287 | Urinalysis microscopic panel [#/volume] - Urine by Automated count | LOINC | TRUE |  | 0.773 | 131,020 |
| 3046619 | Specific gravity of Specimen | LOINC | TRUE |  | 0.771 | 396,160 |
| 21495038 | Differential panel - Dialysis fluid | LOINC | TRUE |  | 0.769 | 0 |
| 649466 | Bilirubin.total [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.769 | 0 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.768 | 109,190 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.767 | 0 |
| 43533387 | Sample icteric [Presence] of Cerebral spinal fluid Qualitative by Spectrophotometry | LOINC | TRUE |  | 0.767 | 0 |
| 37174403 | sFlt-1 (soluble fms-like tyrosine kinase 1)/PlGF (placental growth factor) mass concentration ratio in serum | SNOMED | TRUE |  | 0.766 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3044599 | Bilirubin.conjugated/Bilirubin.total in Serum or Plasma | LOINC | TRUE | 1 | 0.765 | 0 |
| 3966146 | Soluble urokinase plasminogen activator receptor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.764 | 0 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.763 | 8,090 |
| 3037850 | Specific gravity of Body fluid | LOINC | TRUE |  | 0.763 | 217,740 |
| 3024128 | Bilirubin.total [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.759 | 239,247,560 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.755 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 646145 | Sexually transmitted blood borne infections panel - Serum by Immunoassay | LOINC | FALSE |  | 0.755 | 0 |
| 3028638 | Bilirubin.direct [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.754 | 334,670 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.753 | 27,120 |
| 46235359 | Vascular endothelial growth factor A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.752 | 17,700 |
| 3010350 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.751 | 29,030 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 3002842 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.750 | 1,190 |
| 3965350 | Soluble urokinase plasminogen activator receptor [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.748 | 0 |
| 40759812 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.748 | 0 |
| 3031767 | Vascular endothelial growth factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.746 | 16,400 |
| 3033000 | Neonatal bilirubin panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.745 | 43,060 |
| 3041668 | Urinalysis microscopic panel [#/area] - Urine sediment by Automated count | LOINC | TRUE |  | 0.745 | 69,690 |
| 1092033 | Epithelial cells [Presence] in Urine sediment | LOINC | TRUE |  | 0.742 | 0 |
| 646600 | SCL-70 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.739 | 0 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.738 | 4,910 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.736 | 83,500 |
| 645131 | SCL-70 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.734 | 0 |
| 3965684 | Tumor necrosis factor ligand superfamily member 10 [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | ng/L | 0.734 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3043685 | SCL-70 extractable nuclear Ab [Titer] in Serum by Immune diffusion (ID) | LOINC | TRUE | 1 | 0.734 | 0 |
| 36304468 | Casts [Presence] in Urine | LOINC | TRUE |  | 0.732 | 11,270 |
| 42529047 | Vascular endothelial growth factor D [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.732 | 0 |
| 1092089 | Epithelial cells.squamous [Presence] in Urine | LOINC | TRUE |  | 0.730 | 0 |
| 1092007 | Epithelial cells.non-squamous [Presence] in Urine | LOINC | TRUE |  | 0.728 | 0 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.726 | 38,093,470 |
| 46236998 | Fibers [Presence] in Urine | LOINC | TRUE |  | 0.715 | 0 |
| 36304419 | Bacteria [Presence] in Urine | LOINC | TRUE |  | 0.714 | 560,830 |
| 40761557 | Bladder cells [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.710 | 0 |
| 3011422 | Epithelial cells [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.708 | 3,506,920 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 36031817 | Treponema pallidum and Haemophilus ducreyi and Herpes simplex virus DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.682 | 0 |
| 21494667 | Xanthopterin [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | nmol/L | 0.681 | 0 |
| 3038934 | Bilirubin.total [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.670 | 0 |
| 43533395 | Sample hemolyzed [Presence] of Cerebral spinal fluid Qualitative | LOINC | TRUE |  | 0.670 | 0 |
| 724990 | Oncology (prostate) gene expression profile by real-time RT-PCR of 3 genes (ERG, PCA3, and SPDEF), urine, algorithm reported as risk score | CPT4 | TRUE |  | 0.669 | 27,770 |
| 3049243 | Free Hemoglobin [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.667 | 0 |
| 37019810 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.662 | 0 |
| 3966078 | Chlamydia trachomatis rRNA and Neisseria gonorrhoeae rRNA and Trichomonas vaginalis RNA and Candida sp RNA panel | LOINC | TRUE |  | 0.659 | 0 |
| 3030893 | Treponema pallidum IgG and IgM panel - Serum | LOINC | TRUE |  | 0.657 | 0 |
| 36031325 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.654 | 0 |
| 37021472 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.651 | 0 |
| 1091651 | Herpes simplex virus 1 and 2 and Varicella zoster virus and Treponema pallidum DNA panel by NAA with probe detection | LOINC | TRUE |  | 0.651 | 0 |
| 745527 | Oncology (prostate), analysis of circulating plasma proteins (tPSA, fPSA, KLK2, PSP94, and GDF15), germline polygenic risk score (60 variants), clinical information (age, family history of prostate cancer, prior negative prostate biopsy), algorithm rep... | CPT4 | TRUE |  | 0.648 | 0 |
| 1091701 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Vagina by NAA with probe detection | LOINC | TRUE |  | 0.644 | 0 |
| 42527794 | Cancer pathology panel - Prostate cancer | LOINC | TRUE |  | 0.641 | 0 |
| 44809744 | QCancer prostate cancer risk | SNOMED | TRUE |  | 0.637 | 0 |
| 709864 | Oncology (prostate), measurement of PCA3 and TMPRSS2-ERG in urine and PSA in serum following prostatic massage, by RNA amplification and fluorescence-based detection, algorithm reported as risk score | CPT4 | TRUE |  | 0.630 | 0 |
| 36660443 | Aggressive prostate cancer risk [Score] by Calculated by ExoDx | LOINC | TRUE | 1 | 0.628 | 0 |
| 724547 | Oncology (prostate cancer), image analysis of at least 128 histologic features and clinical factors, prognostic algorithm determining the risk of distant metastases, and prostate cancer-specific mortality, includes predictive algorithm to androgen depr... | CPT4 | TRUE |  | 0.620 | 0 |
| 1733811 | Oncology (prostate cancer), biochemical analysis of 3 proteins (total PSA, free PSA, and HE4), plasma, serum, prognostic algorithm incorporating 3 proteins and digital rectal examination, results reported as a probability score for clinically significa... | CPT4 | FALSE |  | 0.616 | 0 |
| 710006 | Oncology (prostate), mRNA, microarray gene expression profiling of 22 content genes, utilizing formalin-fixed paraffin-embedded tissue, algorithm reported as metastasis risk score | CPT4 | TRUE |  | 0.611 | 13,720 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 618 | -selvtyö |  |  | 362 | 337 | 100% | name | 100 |  |  | N[17] |  |  |  |  |  |  |
| 619 | -solut |  |  | 843 | 722 | 100% | name | 100 |  |  | N[371] |  |  |  |  |  | Cell count panel - Body fluid |
| 620 | as-solut | e6/l | e6/l | 797 | 340 | 23% | name+unit+values | 0.5 | [64, 94, 127, 160, 204, 283, 410, 596, 1350] |  |  |  | As-Solut |  | Ascitic fluid |  | Leukocytes [#/volume] in Peritoneal fluid |
| 621 | as-solut |  |  | 2711 | 1406 | 77% | name | 99.19 |  |  | N[649] | ABOVE <1% | As-Solut |  | Ascitic fluid |  | Cell count panel - Peritoneal fluid |
| 622 | b-solusäi |  |  | 157 | 72 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 623 | bl-solut | e6/l | e6/l | 820 | 716 | 89% | name+unit+values | 0.49 | [92, 142, 193, 250, 303, 374, 480, 621, 917] |  |  |  |  | Solut | Bronchoalveolar lavage |  | Nucleated cells [#/volume] in Bronchoalveolar lavage |
| 624 | di-solut |  |  | 540 | 48 | 100% | name | 100 |  |  | A[375] |  | Di-Solut |  | Dialysis fluid |  | Cell count panel - Dialysis fluid |
| 625 | li-solut |  |  | 15348 | 10662 | 100% | name | 100 |  |  | N[2442] |  | Li-Solut |  | Cerebrospinal fluid |  | Cell count panel - Cerebral spinal fluid |
| 626 | li-solut,1.putki |  |  | 405 | 339 | 100% | name | 100 |  |  | N[81] |  |  |  | Cerebrospinal fluid |  | Cell count panel - Cerebral spinal fluid |
| 627 | li-solut,3.putki |  |  | 370 | 314 | 100% | name | 100 |  |  | N[72] |  |  |  | Cerebrospinal fluid |  | Cell count panel - Cerebral spinal fluid |
| 628 | li-spektri |  |  | 1114 | 1078 | 97% | name | 100 |  |  | N[135] |  | Li-Spektri (320-640 nm) |  | Cerebrospinal fluid |  | Xanthochromia [Presence] in Cerebral spinal fluid by Spectrophotometry |
| 629 | li-säilyt |  |  | 238 | 202 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |  |
| 630 | p-bilit |  |  | 2754 | 2034 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Bilirubin.total and Bilirubin.direct panel - Serum or Plasma |
| 631 | p-seulkre |  |  | 437 | 436 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 632 | p-sldl | mmol/l | mmol/l | 2970 | 947 | 91% | name+unit+values | 0 | [1.5, 1.8, 2.1, 2.3, 2.6, 2.9, 3.2, 3.5, 4.1] | AF[0,3] AM[0,3] | N[1877];A[68];H[968] |  |  |  | Plasma |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay |
| 633 | p-sldl |  |  | 282 | 234 | 9% | name | 86.52 |  | AF[0,3] AM[0,3] | H[37] |  |  |  | Plasma |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay |
| 634 | pd-solut | e6/l | e6/l | 987 | 99 | 66% | name+unit+values | 2.03 | [14, 27, 51, 80, 132, 216, 439, 950, 2905] |  |  |  | Pd-Solut |  | Peritoneal dialysis fluid |  | Leukocytes [#/volume] in Peritoneal dialysis fluid |
| 635 | pd-solut |  |  | 514 | 105 | 34% | name | 100 |  |  | N[14] | ABOVE 7%, BELOW 2% | Pd-Solut |  | Peritoneal dialysis fluid |  | Cell count panel - Peritoneal dialysis fluid |
| 636 | pf-solut | e6/l | e6/l | 1222 | 825 | 16% | name+unit+values | 1.72 | [125, 240, 362, 505, 679, 941, 1304, 2015, 3701] |  |  |  | Pf-Solut |  | Pleural fluid |  | Leukocytes [#/volume] in Pleural fluid |
| 637 | pf-solut |  |  | 6567 | 4482 | 84% | name | 99.86 |  |  | N[1736] | ABOVE <1% | Pf-Solut |  | Pleural fluid |  | Cell count panel - Pleural fluid |
| 638 | pt-selvit |  |  | 589 | 548 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 639 | pt-sthlm3 |  |  | 102 | 95 | 100% | name | 100 |  |  |  | POS 8%, NEG 11% |  |  | Patient |  | Stockholm3 prostate cancer risk assessment panel |
| 640 | pt-säil |  |  | 194 | 186 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 641 | s-scl-t |  |  | 836 | 716 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | DNA topoisomerase I (Scl-70) Ab in Serum |
| 642 | s-sflt-1 | ng/l | ng/l | 318 | 200 | 100% | name+unit+values | 0 | [1290, 1660, 2350, 2979, 3743, 4775, 6066, 7209, 9201] |  |  |  |  |  | Serum |  | Soluble fms-like tyrosine kinase-1 [Mass/volume] in Serum or Plasma |
| 643 | s-sldl | mmol/l | mmol/l | 2207 | 806 | 93% | name+unit+values | 0 | [1.7, 2.1, 2.4, 2.7, 3, 3.2, 3.5, 3.8, 4.2] | AF[1.7,4.7] | N[1958];L[156];H[93] |  |  |  | Serum |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay |
| 644 | s-sldl |  |  | 177 | 158 | 7% | name | 100 |  |  |  |  |  |  | Serum |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay |
| 645 | s-suoli | u/l | u/l | 116 | 105 | 92% | name+unit+values | 0 | [0, 0, 0, 0, 2.7, 5.3, 7.5, 12, 20.1] |  | H[21] |  |  |  | Serum |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 646 | s-suolist | u/l | u/l | 102 | 95 | 56% | name+unit+values | 0 | [2, 4, 5, 9, 10, 13, 15, 18, 28] |  | A[45] |  |  |  | Serum |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 647 | se-solut |  |  | 234 | 47 | 100% | name | 100 |  |  | N[23] |  |  | Solut | Secretion |  | Cell count panel - Body fluid |
| 648 | sp-suld |  |  | 332 | 118 | 100% | name | 100 |  |  | N[170] |  |  |  | Sperm / semen |  |  |
| 649 | sukup.tau1 |  |  | 211 | 187 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sexually transmitted disease panel |
| 650 | sukup1 |  |  | 184 | 152 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sexually transmitted disease panel |
| 651 | sukup2 |  |  | 101 | 72 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sexually transmitted disease panel |
| 652 | sul-trim |  |  | 600 | 290 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trimethoprim+Sulfamethoxazole [Susceptibility] |
| 653 | sul/trim |  |  | 109 | 66 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trimethoprim+Sulfamethoxazole [Susceptibility] |
| 654 | suolis-is | u/l | u/l | 630 | 570 | 56% | name+unit+values | 0 | [2, 3, 4, 6, 8, 10, 13, 19, 29] | AF[,12] AM[,12] | A[217] |  |  |  |  | Isoenzymes | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 655 | suolis-is |  |  | 491 | 440 | 44% | name | 95.11 |  |  | A[15] | NEG 90% |  |  |  | Isoenzymes | Alkaline phosphatase.intestinal [Presence] in Serum or Plasma |
| 656 | sy-solut | e6/l | e6/l | 4444 | 2579 | 26% | name+unit+values | 1.01 | [100, 200, 373, 804, 2288, 4620, 8371, 15420, 31020] | AF[0,200] AM[0,200] | N[154];A[1419];H[253] |  | Sy-Solut |  | Synovial fluid |  | Leukocytes [#/volume] in Synovial fluid |
| 657 | sy-solut |  |  | 12462 | 8582 | 74% | name+values | 96.31 | [90, 155, 276, 459, 1280, 2920, 5260, 9184, 18340] | AF[0,200] AM[0,200] | N[3039];A[114];H[45] |  | Sy-Solut |  | Synovial fluid |  | Cell count panel - Synovial fluid |
| 658 | u-seul.hy |  |  | 447 | 324 | 100% | name | 100 |  |  |  | POS 19%, NEG 19% |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 659 | u-seulakr |  |  | 430 | 430 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 660 | u-solu |  |  | 2077 | 1198 | 100% | name | 100 |  |  | N[753] |  |  |  | Urine |  | Cell count panel - Urine |
| 661 | u-solu. |  |  | 88090 | 24030 | 100% | name | 99.97 |  |  | N[127] |  |  |  | Urine |  | Cell count panel - Urine |
| 662 | u-solut | e6/l | e6/l | 233 | 138 | 0% | name+unit+values | 0 | [0.2, 1, 1.2, 1.5, 1.8, 2.2, 2.8, 4.2, 7.8] | AF[,10] AM[,10] | N[180];H[23] |  | U -Solut |  | Urine |  | Cells [#/volume] in Urine |
| 663 | u-solut |  |  | 603516 | 167215 | 100% | name | 99.98 |  | AM[0,15.1] | N[119353];A[355] | POS <1%, NEG <1%, BELOW <1% | U -Solut |  | Urine |  | Cell count panel - Urine |
| 664 | u-solut,muut |  |  | 136 | 118 | 100% | name | 88.24 |  |  | N[95] |  |  |  | Urine |  | Cells.other [Presence] in Urine |
| 665 | u-solut. |  |  | 355 | 295 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Cell count panel - Urine |
| 666 | u-solutla |  |  | 7471 | 2878 | 100% | name | 100 |  |  |  | NEG <1% |  |  | Urine |  | Cell count panel - Urine |
| 667 | u-soluttykslab |  |  | 176 | 138 | 100% | name | 100 |  |  | N[176] |  |  |  | Urine |  | Cell count panel - Urine |
| 668 | u-suht-hy |  |  | 2336 | 1280 | 100% | name+values | 10.7 | [1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025, 1.025] | AF[1,1.03] AM[1,1.03] |  | ABOVE 1%, BELOW <1% |  |  | Urine |  | Specific gravity of Urine |
| 669 | u-suhti. |  |  | 25914 | 11547 | 100% | name+values | 3.89 | [1.009, 1.01, 1.012, 1.014, 1.015, 1.017, 1.02, 1.021, 1.025] |  | N[7118] | ABOVE 2%, BELOW <1% |  |  | Urine |  | Specific gravity of Urine |
| 670 | u-suhtih | kg/l | kg/l | 46612 | 13722 | 83% | name+unit+values | 0.01 | [1.01, 1.01, 1.013, 1.015, 1.015, 1.018, 1.02, 1.022, 1.025] | AF[1.01,1.03] AM[1,1.03] MF[1,1.03] MM[1,1.03] | N[5743];A[6711] |  |  |  | Urine |  | Specific gravity of Urine |
| 671 | u-suhtih |  |  | 9855 | 3921 | 17% | name | 100 |  | AF[1.01,1.02] AM[1.01,1.03] MF[1.01,] | N[570];A[553] | ABOVE 3%, BELOW 1% |  |  | Urine |  | Specific gravity of Urine |
| 672 | u-suhtih-o |  |  | 141 | 93 | 100% | name+values | 5.67 | [1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025, 1.025] |  |  |  |  |  | Urine | Qualitative test (also semi-quantitative) | Specific gravity of Urine by Test strip |
| 673 | u-suhtihu |  |  | 206 | 137 | 100% | name | 91.75 |  |  | N[15] |  |  |  | Urine |  | Specific gravity of Urine |
| 674 | u-suhtiv |  |  | 766 | 525 | 100% | name+values | 0.13 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.025, 1.025] |  |  |  |  |  | Urine |  | Specific gravity of Urine |

