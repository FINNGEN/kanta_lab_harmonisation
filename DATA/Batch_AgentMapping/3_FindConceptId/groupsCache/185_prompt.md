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
Here is group 185.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 1.000 | 164,060 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 1.000 | 6,953,000 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.931 | 2,422,920 |
| 46234771 | C reactive protein [Moles/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | nmol/L | 0.921 | 1,340 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 3034254 | C reactive protein [Quintile] in Serum or Plasma by High sensitivity method | LOINC | TRUE |  | 0.840 | 5,440 |
| 40762274 | C reactive protein [Mass/volume] in Cerebral spinal fluid by High sensitivity method | LOINC | TRUE | mg/L | 0.837 | 0 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7998 | -crp-o |  |  | 284 | 182 | 100% | name+values | 9.86 | [1.8, 4.7, 8.6, 13, 23, 31, 47, 74, 111] |  |  | BELOW 8% |  |  |  | Qualitative test (also semi-quantitative) | C reactive protein [Mass/volume] in Serum or Plasma |
| 7999 | b-c-reaktiivinenproteiini |  |  | 303 | 205 | 89% | name+values | 42.24 | [5, 6, 9, 13, 17, 25, 35, 53, 82] | AF[,10] AM[,10] | N[32];A[14] | BELOW 6% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 8000 | b-c-reaktiivinenproteiini,vieritesti |  |  | 156 | 92 | 100% | name+values | 37.18 | [5, 6.4, 9, 12, 20, 25, 37, 50, 86] | AF[0,10] AM[0,10] | N[134];A[22] | BELOW 36% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 8001 | b-c-reaktiivinenproteiinipika |  |  | 300 | 186 | 100% | name+values | 37 | [7, 10, 15, 21, 29, 36, 53, 77, 99] |  | N[74];A[149] | BELOW 36% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 8002 | b-c-resktiivinenproteiini | mg/l | mg/l | 1201 | 715 | 60% | name+unit+values | 0 | [6, 8, 11, 15, 20, 26, 39, 58, 91] |  | N[787] |  |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 8003 | b-c-resktiivinenproteiini |  |  | 802 | 548 | 40% | name | 92.39 |  |  | N[498] | ABOVE 2%, BELOW 90% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 8004 | b-crp | mg/l | mg/l | 5771 | 2963 | 54% | name+unit+values | 0 | [5, 7, 9, 13, 17, 24, 35, 54, 89] | AF[0,10] AM[0,10] | N[705];A[2020] |  |  | C-reaktiivinen proteiini | Blood |  | C reactive protein [Mass/volume] in Blood |
| 8005 | b-crp |  |  | 4882 | 3242 | 46% | name | 100 |  | AF[0,10] AM[0,10] | N[1071];A[50] | ABOVE 2%, BELOW 96% |  | C-reaktiivinen proteiini | Blood |  | C reactive protein [Mass/volume] in Blood |
| 8006 | b-crp-o | mg/l | mg/l | 4645 | 1856 | 63% | name+unit+values | 0 | [7, 10, 13, 18, 24, 33, 45, 64, 96] | AF[0,10] AM[0,10] MF[0,10] | A[1043] |  |  | C-reaktiivinen proteiini (kval) | Blood | Qualitative test (also semi-quantitative) | C reactive protein [Mass/volume] in Blood |
| 8007 | b-crp-o |  |  | 2696 | 1482 | 37% | name | 100 |  | AF[0,10] AM[0,10] |  | ABOVE 2%, BELOW 96% |  | C-reaktiivinen proteiini (kval) | Blood | Qualitative test (also semi-quantitative) | C reactive protein [Mass/volume] in Blood |
| 8008 | b-crp-vt | mg/l | mg/l | 33067 | 20283 | 57% | name+unit+values | 0 | [6, 8, 10, 13, 18, 26, 36, 53, 88] | AF[0,5] AM[0,5] MF[0,10] MM[0,5] | N[1094];A[4938];H[19782] |  | B -C-reaktiivinen proteiini, vieritutkimus |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 8009 | b-crp-vt |  |  | 25174 | 18076 | 43% | name | 100 |  | AF[,10] AM[,10] MF[,10] | N[2671];A[35];H[68] | ABOVE 1%, BELOW 98% | B -C-reaktiivinen proteiini, vieritutkimus |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 8010 | c-reaktiivinenproteiini | 1 | 1 | 2440 | 1496 | 8% | name+unit+values | 0 | [6, 9, 12, 17, 24, 35, 50, 71, 109] |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8011 | c-reaktiivinenproteiini | mg/l | mg/l | 14056 | 5355 | 49% | name+unit+values | 0 | [4, 6, 9, 15, 23, 35, 51, 77, 125] | AF[0,3] AM[0,3] | N[868];A[34];H[13154] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8012 | c-reaktiivinenproteiini |  |  | 12438 | 7414 | 43% | name+values | 94.44 | [6, 9, 11, 17, 24, 37, 52, 72, 106] | AF[0,3] AM[0,3] | N[8698];H[52] | ABOVE <1%, BELOW 86% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8013 | c-reaktiivinenproteiini(4594p-crp) | mg/l | mg/l | 143 | 117 | 66% | name+unit+values | 0 | [1, 2, 2, 2, 3, 4, 5, 6, 13] | AF[0,4] AM[0,10] | N[102];A[41] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8014 | c-reaktiivinenproteiini(crp) | mg/l | mg/l | 381 | 308 | 60% | name+unit+values | 0 | [1.2, 1.5, 1.9, 2.6, 3.4, 4.7, 6.2, 9.6, 21.2] | AF[0,10] AM[0,10] | N[305];A[76] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8015 | c-reaktiivinenproteiini(crp) |  |  | 250 | 215 | 40% | name | 100 |  | AF[0,10] AM[0,10] | N[250] | BELOW 79% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8016 | c-reaktiivinenproteiini(p-crp) | mg/l | mg/l | 500 | 369 | 66% | name+unit+values | 0 | [1, 2, 2, 3, 3, 4, 6, 9, 18.8] | AF[0,10] AM[0,10] | N[410];A[90] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8017 | c-reaktiivinenproteiini(p-crp) |  |  | 261 | 211 | 34% | name | 100 |  | AF[0,10] | N[261] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8018 | c-reaktiivinenproteiini,herkkä | mg/l | mg/l | 273 | 193 | 93% | name+unit+values | 0 | [0.25, 0.4, 0.6, 0.89, 1.2, 1.68, 2.4, 3.9, 6.3] | AF[0,3] AM[0,5] | N[259];A[7] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 8019 | c-reaktiivinenproteiini,herkkä,seerumista | mg/l | mg/l | 11085 | 8342 | 97% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.8, 1, 1.3, 1.8, 2.7, 4.5] | AF[,5] AM[,5] | N[10084];A[9];H[943] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 8020 | c-reaktiivinenproteiini,herkkä,seerumista |  |  | 380 | 370 | 3% | name | 100 |  |  | N[350] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 8021 | c-reaktiivinenproteiini,pika | mg/l | mg/l | 111 | 71 | 69% | name+unit+values | 0 | [5, 5, 6, 7, 11, 13, 21, 33, 56] |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8022 | c-reaktiivinenproteiini,pika,tehdäänitse | mg/l | mg/l | 997 | 633 | 55% | name+unit+values | 0 | [5, 5, 6, 8, 11, 15, 21, 34, 52] |  | N[26] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8023 | c-reaktiivinenproteiini,pika,tehdäänitse |  |  | 820 | 558 | 45% | name | 99.27 |  |  | N[26] | BELOW 97% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8024 | c-reaktiivinenproteiini,pikatesti,veri | mg/l | mg/l | 173 | 159 | 9% | name+unit+values | 0.58 | [6, 7, 9, 11, 17, 22, 36, 53, 94] |  | A[50];H[62] |  |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 8025 | c-reaktiivinenproteiini,pikatesti,veri |  |  | 1673 | 845 | 91% | name+values | 42.74 | [6.4, 9, 13, 19, 28, 38, 52, 73, 108] |  | N[301] | ABOVE 1%, BELOW 41% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 8026 | c-reaktiivinenproteiini,pikatesti,veri(23318b-crp-pt) | mg/l | mg/l | 944 | 551 | 77% | name+unit+values | 0.11 | [5, 5, 7, 9, 14, 19, 29, 45, 75] | AF[0,10] AM[0,10] | N[513];A[397] |  |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 8027 | c-reaktiivinenproteiini,pikatesti,veri(23318b-crp-pt) |  |  | 289 | 219 | 23% | name | 100 |  | AF[0,10] AM[0,10] |  | BELOW 97% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 8028 | c-reaktiivinenproteiini,pikatutkimus | mg/l | mg/l | 150 | 95 | 57% | name+unit+values | 0 | [7, 11, 14, 20, 29, 40, 54, 78, 110] |  | H[120] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8029 | c-reaktiivinenproteiini,pikatutkimus |  |  | 112 | 83 | 43% | name | 100 |  |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8030 | c-reaktiivinenproteiini,plasmasta,vieritesti | mg/l | mg/l | 978 | 605 | 70% | name+unit+values | 0.41 | [5, 8, 10, 15, 22, 30, 43, 62, 100] | AF[0,10] | A[674] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8031 | c-reaktiivinenproteiini,plasmasta,vieritesti |  |  | 426 | 337 | 30% | name | 95.31 |  | AF[0,10] |  | ABOVE 4%, BELOW 90% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8032 | c-reaktiivinenproteiini,tk:ntekemä |  |  | 1606 | 886 | 100% | name+values | 13.45 | [1.8, 3.1, 5, 8.1, 14, 22, 37, 58, 92] |  | N[364] | ABOVE 1%, BELOW 12% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8033 | c-reaktiivinenproteiini,vieritesti |  |  | 1249 | 656 | 96% | name+values | 25.06 | [2.1, 5, 7, 9, 13, 18, 28, 45, 78] |  |  | ABOVE <1%, BELOW 24% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8034 | c-reaktiivinenproteiini,vieritutkimus | mg/l | mg/l | 528 | 311 | 46% | name+unit+values | 0 | [5, 6, 8, 12, 15, 21, 33, 57, 85] | AF[0,10] AM[0,10] | N[137];H[281] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8035 | c-reaktiivinenproteiini,vieritutkimus |  |  | 631 | 406 | 54% | name+values | 58.8 | [6, 9, 15, 21, 32, 47, 62, 78, 112] | AF[0,10] AM[0,10] | N[286];A[13] | ABOVE 2%, BELOW 56% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8036 | c-reaktiivinenproteiini,vieritutkimus,plasmasta | mg/l | mg/l | 1778 | 1267 | 81% | name+unit+values | 0 | [3.1, 6, 9, 14, 20, 29, 42, 63, 97] |  | A[25] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8037 | c-reaktiivinenproteiini,vieritutkimus,plasmasta |  |  | 426 | 367 | 19% | name | 100 |  |  | N[10] | ABOVE 9%, BELOW 84% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8038 | c-reaktiivinenproteiini-pika(4594crp-pika) | mg/l | mg/l | 136 | 110 | 74% | name+unit+values | 0 | [5, 5, 7, 9, 11, 15, 19, 32, 49] | AF[0,10] AM[0,10] | N[67] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8039 | c-reaktiivinenproteiini-pika(crp-pika) | mg/l | mg/l | 1488 | 865 | 75% | name+unit+values | 0 | [5, 7, 7, 7, 10, 14, 21, 32, 53] | AF[0,10] AM[0,10] | N[775];A[696] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8040 | c-reaktiivinenproteiini-pika(crp-pika) |  |  | 505 | 365 | 25% | name | 100 |  | AF[0,10] AM[0,10] |  | BELOW 96% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8041 | cb-crp |  | mg/l | 5408 | 1445 | 100% | name+unit+values | 37.59 | [6, 9, 12, 16, 23, 32, 44, 65, 95] |  |  | ABOVE <1%, BELOW 37% |  | C-reaktiivinen proteiini | Capillary blood |  | C reactive protein [Mass/volume] in Capillary blood |
| 8042 | cp-c-reaktiivinenproteiini,ihopiston,hoitoyksikössä | mg/l | mg/l | 2552 | 1390 | 78% | name+unit+values | 0 | [1.7, 3.1, 5.7, 9.6, 14, 23, 34, 57, 89] | AF[,5] AM[,5] MF[,5] MM[,5] | A[1516];H[317] |  |  |  |  |  | C reactive protein [Mass/volume] in Capillary blood |
| 8043 | cp-c-reaktiivinenproteiini,ihopiston,hoitoyksikössä |  |  | 699 | 559 | 22% | name+values | 44.78 | [1.2, 1.6, 2.2, 2.8, 3.9, 4.7, 5.8, 7.3, 9] | AF[,5] AM[,5] | A[140] | ABOVE 6%, BELOW 38% |  |  |  |  | C reactive protein [Mass/volume] in Capillary blood |
| 8044 | crp | mg/l | mg/l | 7275 | 3247 | 62% | name+unit+values | 0 | [6, 9, 12, 16, 22, 30, 42, 58, 90] | AF[0,10] AM[0,10] | N[18];A[53] |  |  | C-reaktiivinen proteiini |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8045 | crp |  |  | 4451 | 2523 | 38% | name | 100 |  | AF[0,10] AM[0,10] | N[34] | NEG <1%, ABOVE 2%, BELOW 96% |  | C-reaktiivinen proteiini |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8046 | crp-vt |  |  | 273 | 172 | 100% | name+values | 25.64 | [8, 12, 17, 24, 33, 46, 61, 92, 118] |  | A[25] | BELOW 23% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8047 | fp-crp | mg/l | mg/l | 518 | 173 | 29% | name+unit+values | 0 | [14, 18, 26, 35, 46, 56, 74, 109, 154] | AF[,10] AM[,10] | A[431] |  |  | C-reaktiivinen proteiini | Fasting plasma |  | C reactive protein [Mass/volume] in Serum or Plasma --fasting |
| 8048 | fp-crp |  |  | 1249 | 571 | 71% | name | 100 |  | AF[,10] AM[,10] |  | BELOW 100% |  | C-reaktiivinen proteiini | Fasting plasma |  | C reactive protein [Mass/volume] in Serum or Plasma --fasting |
| 8049 | fs-c-reaktiivinenproteiini | mg/l | mg/l | 241 | 58 | 57% | name+unit | 0 |  |  | N[34];H[207] |  |  |  | Fasting serum |  | C reactive protein [Mass/volume] in Serum or Plasma --fasting |
| 8050 | fs-c-reaktiivinenproteiini |  |  | 184 | 119 | 43% | name | 100 |  |  |  | BELOW 100% |  |  | Fasting serum |  | C reactive protein [Mass/volume] in Serum or Plasma --fasting |
| 8051 | p-c-reaktiininenproteiini,vieritutkimus | mg/l | mg/l | 375 | 249 | 52% | name+unit+values | 0 | [6, 8, 11, 17, 25, 34, 49, 67, 102] |  | A[256] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8052 | p-c-reaktiininenproteiini,vieritutkimus |  |  | 353 | 253 | 48% | name | 100 |  |  | A[9] | ABOVE 3%, BELOW 95% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8053 | p-c-reaktiivinenproteiini | mg/l | mg/l | 71911 | 13056 | 65% | name+unit+values | 0 | [3, 6, 10, 16, 25, 38, 56, 85, 138] | AF[,4] AM[,4] MF[,4] MM[,4] | N[387];A[63383];H[482];HH[81] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8054 | p-c-reaktiivinenproteiini |  |  | 39160 | 13289 | 35% | name | 99.82 |  | AF[,4] AM[,4] MF[,4] MM[,4] | N[1811];A[16911] | BELOW 98% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8055 | p-c-reaktiivinenproteiini(kval) | mg/l | mg/l | 484 | 414 | 50% | name+unit+values | 0 | [6, 8, 11, 16, 21, 30, 43, 64, 100] | AF[10,120] AM[10,120] | N[76];A[182];L[23];H[97] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8056 | p-c-reaktiivinenproteiini(kval) |  |  | 481 | 425 | 50% | name | 100 |  | AF[10,120] AM[10,120] | N[7];L[97];H[7] | ABOVE 2%, BELOW 59% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8057 | p-c-reaktiivinenproteiini(pikanäyte) |  |  | 353 | 284 | 98% | name+values | 17.28 | [1.5, 2.5, 4.2, 6.7, 11, 19, 28, 54, 80] |  | N[223] | ABOVE 3%, BELOW 14% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8058 | p-c-reaktiivinenproteiini,crp | mg/l | mg/l | 166 | 22 | 92% | name+unit | 0 |  |  | A[137] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8059 | p-c-reaktiivinenproteiini,hoitoyksikkö | 1 | 1 | 115 | 80 | 23% | name+unit+values | 0 | [7, 9, 12, 16, 23, 33, 49, 64, 110] |  |  |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8060 | p-c-reaktiivinenproteiini,hoitoyksikkö | mg/l | mg/l | 111 | 100 | 23% | name+unit+values | 0 | [7, 10, 12, 15, 19, 25, 40, 64, 115] | AF[0,10] AM[0,10] | H[66] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8061 | p-c-reaktiivinenproteiini,hoitoyksikkö |  |  | 265 | 241 | 54% | name+values | 65.66 | [5, 7, 9, 12, 16, 26, 36, 48, 107] | AF[0,10] AM[0,10] | N[92];H[8] | ABOVE 3%, BELOW 60% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8062 | p-c-reaktiivinenproteiini,pikatesti | mg/l | mg/l | 190 | 158 | 6% | name+unit+values | 0 | [6, 7, 9, 14, 18, 24, 31, 48, 86] |  | N[130] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8063 | p-c-reaktiivinenproteiini,pikatesti |  |  | 3090 | 1783 | 94% | name+values | 41.23 | [6, 9, 12, 16, 21, 29, 42, 63, 97] |  | N[1958] | ABOVE 1%, BELOW 36% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8064 | p-c-reaktiivinenproteiini,pikatutkimus | mg/l | mg/l | 151 | 124 | 49% | name+unit+values | 0 | [6, 7, 10, 15, 21, 30, 44, 62, 94] |  | N[48];A[8];H[95] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8065 | p-c-reaktiivinenproteiini,pikatutkimus |  |  | 157 | 141 | 51% | name | 100 |  |  | N[146] | BELOW 96% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8066 | p-c-reaktiivinenproteiini,vieritutkimus |  |  | 126 | 86 | 68% | name | 52.38 |  |  | N[20] | BELOW 49% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8067 | p-c-reaktiivinenproteiini,vieritutkimus,plasmasta | mg/l | mg/l | 289 | 172 | 64% | name+unit+values | 0 | [3, 6, 10, 16, 21, 27, 46, 68, 98] | AF[,10] | N[38];A[204] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8068 | p-c-reaktiivinenproteiini,vieritutkimus,plasmasta |  |  | 163 | 126 | 36% | name | 66.87 |  |  | N[63] | ABOVE 6%, BELOW 57% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8069 | p-c-reaktiivinenproteiini.pika |  |  | 529 | 349 | 98% | name+values | 17.01 | [2.1, 4.6, 7.9, 13, 19, 28, 48, 72, 105] |  | A[271] | BELOW 16% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8070 | p-c-reaktiivinenproteiinipikahoitoyksiköt | mg/l | mg/l | 5707 | 2709 | 71% | name+unit+values | 0 | [5, 8, 12, 17, 25, 37, 54, 77, 114] | AF[,8] AM[,8] MF[,8] MM[,8] | A[80];H[4370] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8071 | p-c-reaktiivinenproteiinipikahoitoyksiköt |  |  | 2314 | 1649 | 29% | name+values | 77.01 | [1.2, 1.4, 1.8, 2.3, 2.9, 3.9, 5.2, 6.5, 8.3] | AF[,8] AM[,8] MM[,8] | A[55] | ABOVE 4%, BELOW 72% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8072 | p-c-reaktiivinenproteiinipikamittari |  |  | 399 | 240 | 100% | name+values | 36.09 | [7, 9, 13, 21, 28, 42, 60, 80, 121] |  | A[193] | ABOVE 2%, BELOW 34% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8073 | p-crp | mg/l | mg/l | 4564989 | 340924 | 70% | name+unit+values | 0.62 | [3, 5, 8, 13, 21, 33, 51, 79, 131] | AF[0,4] AM[0,4] MF[0,4] MM[,4] | N[181939];A[2208705];AA[94];H[1157718];HH[117780] |  | P -C-reaktiivinen proteiini |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8074 | p-crp |  |  | 1964379 | 318518 | 30% | name | 100 |  | AF[0,4] AM[0,4] MF[0,4] MM[,4] | N[645362];A[21452];H[1684];HH[15] | NEG <1%, ABOVE <1%, BELOW 97% | P -C-reaktiivinen proteiini |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8075 | p-crp-o | mg/l | mg/l | 42193 | 22443 | 54% | name+unit+values | 0 | [6, 8, 11, 15, 21, 29, 41, 60, 93] | AF[0,10] AM[0,10] MF[,10] MM[,10] | N[4802];A[3353];L[457];H[24215] |  |  | C-reaktiivinen proteiini (kval) | Plasma | Qualitative test (also semi-quantitative) | C reactive protein [Mass/volume] in Serum or Plasma |
| 8076 | p-crp-o |  |  | 35794 | 21484 | 46% | name | 100 |  | AF[0,10] AM[0,10] MF[,10] MM[,10] | N[8647];A[169];L[1182];H[475] | ABOVE 2%, BELOW 94% |  | C-reaktiivinen proteiini (kval) | Plasma | Qualitative test (also semi-quantitative) | C reactive protein [Mass/volume] in Serum or Plasma |
| 8077 | p-crp-vt | mg/l | mg/l | 10035 | 5126 | 67% | name+unit+values | 0.01 | [5, 7, 10, 14, 20, 28, 40, 60, 93] | AF[0,10] AM[0,10] MF[0,10] | N[143];A[4207] |  |  | C-reaktiivinen proteiini, vieritutkimus | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8078 | p-crp-vt |  |  | 5023 | 3375 | 33% | name | 100 |  | AF[0,10] AM[0,10] MF[0,10] | N[265];A[75] | ABOVE 3%, BELOW 94% |  | C-reaktiivinen proteiini, vieritutkimus | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8079 | p-hscrp | mg/l | mg/l | 3290 | 2997 | 78% | name+unit+values | 0 | [0.5, 0.6, 0.8, 1, 1.2, 1.6, 2.1, 3, 4.9] | AF[,3] AM[,3] | N[2490] |  | P -C-reaktiivinen proteiini, herkkä menetelmä |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 8080 | p-hscrp |  |  | 914 | 856 | 22% | name | 100 |  |  | N[906] | BELOW 99% | P -C-reaktiivinen proteiini, herkkä menetelmä |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 8081 | pikatesti,c-reaktiivinenproteiini | mg/l | mg/l | 363 | 214 | 45% | name+unit+values | 0 | [6, 8, 10, 14, 20, 32, 48, 64, 94] |  | A[253] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8082 | pikatesti,c-reaktiivinenproteiini |  |  | 442 | 233 | 55% | name | 100 |  |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8083 | plasmanc-reaktiivinenproteiiniosoitus | mg/l | mg/l | 3282 | 2035 | 55% | name+unit+values | 0 | [6, 9, 13, 18, 26, 36, 51, 70, 106] | AF[0,10] AM[0,10] | N[593];A[251];H[2206] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8084 | plasmanc-reaktiivinenproteiiniosoitus |  |  | 2620 | 2094 | 44% | name | 98.44 |  | AF[0,10] AM[0,10] | N[1864];A[6];H[65] | ABOVE 3%, BELOW 92% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8085 | ps-crp |  |  | 674 | 124 | 100% | name+values | 27.45 | [2.8, 5.3, 7, 10, 14, 20, 31, 45, 71] |  |  | BELOW 26% |  | C-reaktiivinen proteiini | Pharyngeal secretion |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8086 | s-c-reaktiivinenproteiini | mg/l | mg/l | 806 | 628 | 86% | name+unit+values | 0.12 | [0.4, 0.8, 1.1, 1.4, 2, 2.9, 4.9, 7.2, 17.1] | AF[0,3] AM[0,3] | N[598] |  |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8087 | s-c-reaktiivinenproteiini |  |  | 134 | 87 | 14% | name | 100 |  | AF[0,10] AM[0,10] |  | BELOW 93% |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8088 | s-c-reaktiivinenproteiini,herkkä | mg/l | mg/l | 1389 | 1169 | 95% | name+unit+values | 0 | [0.4, 0.6, 0.8, 1.1, 1.6, 2.2, 3.2, 4.9, 8.3] | AF[0,3] AM[0,5] | N[947];A[365];H[59] |  |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 8089 | s-c-reaktiivinenproteiini,pika |  |  | 199 | 157 | 72% | name | 75.88 |  |  | N[187];A[12] | BELOW 63% |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8090 | s-c-reaktiivinenproteiini/ | mg/l | mg/l | 191 | 168 | 100% | name+unit+values | 0 | [0.3, 0.5, 0.7, 1, 1.5, 2.3, 3, 4.6, 9.7] | AF[0,3] AM[0,3] | N[143];A[48] |  |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8091 | s-crp | mg/l | mg/l | 165840 | 81134 | 54% | name+unit+values | 0 | [1, 2, 4.42, 7, 10, 14, 20, 32, 57] | AF[0,10] AM[0,10] MF[0,10] MM[,10] | N[22169];A[2832];H[88820];HH[7] |  | S -C-reaktiivinen proteiini |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8092 | s-crp |  |  | 138902 | 72551 | 46% | name | 100 |  | AF[0,10] AM[0,10] MF[,10] MM[,10] | N[24228];A[13];L[42];H[61] | NEG <1%, ABOVE <1%, BELOW 99% | S -C-reaktiivinen proteiini |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 8093 | s-crp-o | form | form | 340 | 226 | 4% | name+unit+values | 0 | [5, 7, 10, 16, 20, 28, 37, 56, 80] | AF[0,10] | N[41];H[184] |  | S -C-reaktiivinen proteiini (kval) |  | Serum | Qualitative test (also semi-quantitative) | C reactive protein [Mass/volume] in Serum or Plasma |
| 8094 | s-crp-o | mg/l | mg/l | 4416 | 2387 | 55% | name+unit+values | 0 | [5, 5, 7, 10, 13, 19, 28, 44, 76] | AF[0,10] AM[0,10] | N[1006];A[696];H[804] |  | S -C-reaktiivinen proteiini (kval) |  | Serum | Qualitative test (also semi-quantitative) | C reactive protein [Mass/volume] in Serum or Plasma |
| 8095 | s-crp-o |  |  | 3326 | 2207 | 41% | name | 100 |  | AF[0,10] AM[0,10] MF[,10] | N[700];A[6];L[266] | ABOVE 1%, BELOW 91% | S -C-reaktiivinen proteiini (kval) |  | Serum | Qualitative test (also semi-quantitative) | C reactive protein [Mass/volume] in Serum or Plasma |
| 8096 | s-hs-c-reaktiivinenproteiini | mg/l | mg/l | 320 | 292 | 94% | name+unit+values | 0 | [0.25, 0.34, 0.57, 0.7, 0.87, 1.27, 1.7, 2.68, 4.17] | AF[0,3] AM[0,2.5] | N[264];A[8];H[48] |  |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 8097 | s-hscrp | mg/l | mg/l | 1048 | 892 | 95% | name+unit+values | 0 | [0.3, 0.5, 0.7, 0.9, 1.2, 1.58, 2.2, 3.34, 5.9] | AF[0,3] AM[0,2.5] | N[562];A[16];H[148] |  | S -C-reaktiivinen proteiini, herkkä menetelmä |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |

