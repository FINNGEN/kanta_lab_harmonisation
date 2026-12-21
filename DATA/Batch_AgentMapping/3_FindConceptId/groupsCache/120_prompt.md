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
Here is group 120.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3034552 | Adenosine deaminase [Enzymatic activity/volume] in Cerebral spinal fluid | LOINC | TRUE | U/L | 1.000 | 12,680 |
| 3036428 | Adenosine deaminase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 1.000 | 19,740 |
| 3052649 | Adenosine deaminase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 9,710 |
| 3006923 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 246,945,240 |
| 3013721 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 244,847,400 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 233,686,740 |
| 3009991 | Angiotensin converting enzyme [Enzymatic activity/volume] in Cerebral spinal fluid | LOINC | TRUE | U/L | 1.000 | 12,630 |
| 3040491 | Angiotensin converting enzyme [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 1.000 | 0 |
| 3034780 | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 208,090 |
| 3007220 | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 25,107,120 |
| 3017461 | Flecainide [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3026910 | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 38,093,470 |
| 3011985 | Renin [Units/volume] in Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 12,690 |
| 3045066 | Thymidine kinase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 1.000 | 0 |
| 46236949 | Alanine aminotransferase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.975 | 12,980 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.960 | 64,100 |
| 36305790 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.954 | 2,400 |
| 645204 | Flecainide [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.936 | 0 |
| 46235106 | Alanine aminotransferase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.933 | 3,050,320 |
| 3037310 | Renin [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.932 | 36,120 |
| 3029790 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.931 | 756,270 |
| 44816941 | Coenzyme Q10 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.930 | 0 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.930 | 16,160 |
| 3037869 | Flecainide [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.928 | 0 |
| 3009960 | Adenosine deaminase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.928 | 1,650 |
| 3006689 | Flecainide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.927 | 3,030 |
| 37021550 | Renin [Units/volume] in Plasma --upright | LOINC | TRUE | 10*-3.[iU]/L | 0.926 | 0 |
| 37019676 | Renin [Units/volume] in Plasma --supine | LOINC | TRUE | [iU]/L | 0.923 | 0 |
| 3004671 | Alpha galactosidase A [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | umol/h/L | 0.921 | 0 |
| 3015531 | Creatine kinase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.919 | 0 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.918 | 11,270 |
| 3001110 | Alkaline phosphatase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.918 | 1,880,530 |
| 36305389 | Ustekinumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.918 | 2,010 |
| 3036335 | Angiotensin converting enzyme [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.916 | 8,170 |
| 3007808 | Renin [Enzymatic activity/volume] in Plasma | LOINC | TRUE | ng/mL/h | 0.915 | 267,720 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 0 |
| 3020233 | Acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 8,620 |
| 3052577 | Aspartate aminotransferase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.912 | 0 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.911 | 17,390 |
| 3052018 | Alanine aminotransferase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.908 | 0 |
| 3029213 | Adenosine deaminase [Enzymatic activity/volume] in Pericardial fluid | LOINC | TRUE | U/L | 0.908 | 22,240 |
| 3005755 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by With P-5'-P | LOINC | TRUE | U/L | 0.907 | 5,494,120 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.905 | 0 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.903 | 0 |
| 3033252 | Adenosine deaminase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.899 | 7,600 |
| 3044590 | Delta aminolevulinate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.897 | 0 |
| 3037081 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma by With P-5'-P | LOINC | TRUE | U/L | 0.896 | 5,489,070 |
| 3965878 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay --trough | LOINC | TRUE | mg/L | 0.896 | 0 |
| 3039179 | Angiotensin converting enzyme [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.895 | 0 |
| 3019056 | Alanine aminotransferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.890 | 20,710 |
| 3003792 | Aspartate aminotransferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.888 | 38,093,470 |
| 3041244 | Adenosine deaminase [Enzymatic activity/volume] in Synovial fluid | LOINC | TRUE | U/L | 0.888 | 0 |
| 3028465 | Gamma glutamyl transferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.888 | 12,653,490 |
| 3023980 | Creatine kinase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.886 | 85,240 |
| 649315 | Aspartate aminotransferase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.886 | 0 |
| 3042781 | Aspartate aminotransferase [Enzymatic activity/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | U/L | 0.885 | 0 |
| 3000784 | Alanine aminotransferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.884 | 6,111,260 |
| 3007561 | Coenzyme Q10 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.883 | 41,120 |
| 645672 | Alanine aminotransferase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.883 | 0 |
| 3037437 | Adenosine deaminase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.883 | 4,130 |
| 3028515 | Gamma glutamyl transferase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.879 | 0 |
| 3027388 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by No addition of P-5'-P | LOINC | TRUE | U/L | 0.878 | 3,425,910 |
| 3008080 | Adenosine monophosphate deaminase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.877 | 0 |
| 3021973 | Delta aminolevulinate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.876 | 0 |
| 3030847 | Flecainide [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.876 | 0 |
| 1091897 | Risankizumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.875 | 0 |
| 3049149 | Renin [Mass/volume] in Plasma --upright | LOINC | TRUE | ng/L | 0.874 | 0 |
| 3002733 | Renin [Enzymatic activity/volume] in Plasma --baseline | LOINC | TRUE | ng/mL/h | 0.874 | 7,830 |
| 648850 | Renin [Measurement] in Plasma | LOINC | FALSE |  | 0.874 | 0 |
| 37208555 | Creatine kinase enzyme activity in serum | SNOMED | TRUE |  | 0.874 | 0 |
| 37208554 | Creatine kinase enzyme activity in plasma | SNOMED | TRUE |  | 0.874 | 0 |
| 3001620 | Renin [Enzymatic activity/volume] in Plasma --supine | LOINC | TRUE | ng/mL/h | 0.872 | 2,660 |
| 3025262 | Renin [Mass/volume] in Plasma --supine | LOINC | TRUE | ng/L | 0.872 | 0 |
| 3006166 | Beta galactosidase [Enzymatic activity/volume] in Blood | LOINC | TRUE | umol/h/L | 0.870 | 1,660 |
| 36305398 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma by No addition of P-5'-P | LOINC | TRUE | U/L | 0.869 | 750,960 |
| 3008994 | Creatine kinase.BB [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.869 | 10,080 |
| 3022893 | Aspartate aminotransferase/Alanine aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.868 | 4,675,240 |
| 3016070 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.867 | 42,220 |
| 3016913 | Creatine kinase.MM [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.866 | 10,080 |
| 645787 | Guselkumab [Mass/volume] in Serum or Plasma | LOINC | FALSE |  | 0.866 | 0 |
| 3010307 | Gamma glutamyl transferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE |  | 0.864 | 0 |
| 3005785 | Creatine kinase.MB [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.863 | 8,158,990 |
| 36305036 | Ustekinumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.863 | 0 |
| 3024848 | Renin [Enzymatic activity/volume] in Plasma --upright | LOINC | TRUE | ng/mL/h | 0.862 | 5,450 |
| 3036348 | Alpha galactosidase A [Enzymatic activity/mass] in Leukocytes | LOINC | TRUE | mmol/h/kg | 0.855 | 11,620 |
| 40759029 | Alpha galactosidase A [Enzymatic activity/volume] in DBS | LOINC | TRUE | umol/h/L | 0.854 | 0 |
| 647064 | Coenzyme Q10 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.851 | 0 |
| 3014316 | Alpha fucosidase [Enzymatic activity/volume] in Blood | LOINC | TRUE | umol/h/L | 0.849 | 0 |
| 3011732 | Aspartate aminotransferase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.848 | 0 |
| 40762116 | Adenosine deaminase [Enzymatic activity/volume] in Peritoneal dialysis fluid | LOINC | TRUE | U/L | 0.848 | 0 |
| 40771878 | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting | LOINC | TRUE | U/L | 0.847 | 0 |
| 3004149 | Delta aminolevulinate [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.844 | 2,250 |
| 3036187 | Delta aminolevulinate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.843 | 0 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.843 | 10,020 |
| 37171030 | 5-Aminolaevulinic acid molar concentration in urine | SNOMED | TRUE |  | 0.841 | 0 |
| 37173180 | Alpha-galactosidase enzyme activity in serum | SNOMED | TRUE |  | 0.841 | 0 |
| 37473971 | Alpha-galactosidase enzyme activity in plasma | SNOMED | FALSE |  | 0.841 | 0 |
| 3000235 | Alkaline phosphatase.placental [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.839 | 11,240 |
| 37151711 | ACE (angiotensin converting enzyme) enzyme activity in CSF | SNOMED | TRUE |  | 0.839 | 0 |
| 37160139 | Flecainide mass concentration in plasma | SNOMED | TRUE |  | 0.838 | 0 |
| 3042119 | Coenzyme Q10 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 649393 | Delta aminolevulinate [Measurement] in Urine | LOINC | FALSE |  | 0.836 | 0 |
| 44816943 | Adenosine deaminase [Enzymatic activity/volume] in DBS | LOINC | TRUE | umol/h/L | 0.835 | 0 |
| 37208636 | Gamma-glutamyl transferase enzyme activity in plasma | SNOMED | TRUE |  | 0.834 | 0 |
| 3030596 | Flecainide [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.833 | 0 |
| 3022979 | Gamma glutamyl cysteine synthetase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.833 | 0 |
| 3001740 | Acetylcholinesterase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.833 | 0 |
| 37208490 | Alanine aminotransferase enzyme activity in plasma | SNOMED | TRUE |  | 0.830 | 0 |
| 3006772 | Delta aminolevulinate [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.829 | 0 |
| 3016318 | Galactose 1 phosphate uridyl transferase [Enzymatic activity/volume] in Blood | LOINC | TRUE | 10*3.U/kg | 0.829 | 5,860 |
| 37208637 | Gamma-glutamyl transferase enzyme activity in serum | SNOMED | TRUE |  | 0.828 | 0 |
| 3021313 | Alpha galactosidase A [Enzymatic activity/mass] in Fibroblast | LOINC | TRUE | mmol/h/kg | 0.827 | 0 |
| 4010414 | Flecainide measurement | SNOMED | TRUE |  | 0.826 | 3,140 |
| 3000477 | Aspartate aminotransferase [Enzymatic activity/volume] in Cerebral spinal fluid | LOINC | TRUE | U/L | 0.826 | 0 |
| 37163386 | Aminolaevulinic acid molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.825 | 0 |
| 3010969 | Propafenone [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.824 | 0 |
| 36304617 | Golimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.822 | 0 |
| 36031836 | Tocilizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.822 | 0 |
| 3026365 | Gamma glutamyl transferase [Enzymatic activity/volume] in Semen | LOINC | TRUE | U/L | 0.821 | 0 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.821 | 14,130 |
| 36032012 | Gamma glutamyl transferase [Enzymatic activity/volume] in DBS | LOINC | TRUE | U/L | 0.821 | 0 |
| 3037140 | Angiotensin II [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.821 | 0 |
| 4307436 | Serum flecainide level | SNOMED | TRUE |  | 0.818 | 0 |
| 3010866 | Cholinesterase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.817 | 33,080 |
| 37165351 | ACE (angiotensin converting enzyme) enzyme activity in serum | SNOMED | TRUE |  | 0.817 | 0 |
| 4212065 | Erythrocyte sedimentation rate measurement | SNOMED | TRUE |  | 0.816 | 9,435,020 |
| 40757623 | Alanine aminotransferase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.815 | 0 |
| 3036485 | Alpha-L-iduronidase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.813 | 0 |
| 3048789 | Delta aminolevulinate [Moles/volume] in Serum | LOINC | TRUE | umol/L | 0.812 | 0 |
| 3036317 | Flecainide [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.811 | 0 |
| 21494713 | Coenzyme Q10.reduced [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.811 | 0 |
| 3025883 | Mexiletine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.810 | 0 |
| 434481 | Erythrocyte sedimentation rate - finding | SNOMED | TRUE |  | 0.808 | 0 |
| 3006729 | Transketolase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.805 | 0 |
| 3008966 | Adenylate kinase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.804 | 0 |
| 3015183 | Erythrocyte sedimentation rate [Velocity] in Red Blood Cells | LOINC | TRUE | mm/h | 0.804 | 20,843,310 |
| 3046505 | Aldolase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.803 | 0 |
| 3005151 | Delta aminolevulinate [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.803 | 1,310 |
| 3015401 | Amylase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.794 | 49,570 |
| 40761862 | Gamma glutamyl transferase [Enzymatic activity/time] in 24 hour Urine | LOINC | TRUE | U/(24.h) | 0.788 | 0 |
| 4307042 | CSF: angiotensin-converting enzyme level | SNOMED | TRUE |  | 0.784 | 0 |
| 3031441 | Tripeptide aminopeptidase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.781 | 0 |
| 3014942 | Protein kinase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.778 | 0 |
| 3021543 | Triosephosphate isomerase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.773 | 0 |
| 4016246 | Erythrocyte sedimentation rate, automated | SNOMED | TRUE |  | 0.771 | 24,936,950 |
| 44816949 | Thymidine phosphorylase [Enzymatic activity/volume] in DBS | LOINC | TRUE | umol/h/L | 0.766 | 0 |
| 21494712 | Coenzyme Q10.reduced/Coenzyme Q10 in Serum or Plasma | LOINC | TRUE | % | 0.764 | 0 |
| 4015181 | Erythrocyte sedimentation rate, non-automated | SNOMED | TRUE |  | 0.751 | 15,837,600 |
| 3014780 | Pyrimidine-5'-Nucleotidase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.748 | 0 |
| 3013707 | Erythrocyte sedimentation rate [Velocity] in Red Blood Cells by Westergren method | LOINC | TRUE | mm/h | 0.746 | 9,827,300 |
| 4013851 | Erythrocyte sedimentation rate within reference range | SNOMED | TRUE |  | 0.744 | 0 |
| 3003511 | Phosphoglycerate kinase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.743 | 0 |
| 37170842 | Ubiquinone mass concentration in serum | SNOMED | TRUE |  | 0.731 | 0 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.728 | 0 |
| 43055127 | Homocyst(e)ine [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | umol/L | 0.724 | 0 |
| 4013526 | Erythrocyte sedimentation rate above reference range | SNOMED | TRUE |  | 0.722 | 2,573,400 |
| 1091080 | Coenzyme Q10 [Moles/mass] in Tissue | LOINC | TRUE | umol/kg | 0.720 | 0 |
| 3019251 | Erythrocyte sedimentation rate [Relative Velocity] in Red Blood Cells by Zetafuge | LOINC | TRUE |  | 0.717 | 1,150 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5455 | alaniiniaminotransferaasi | u/l | u/l | 31547 | 15318 | 94% | name+unit+values | 0 | [13, 16, 18, 21, 23, 26, 30, 36, 48] | AF[,35] AM[,50] | N[26954];A[93];H[4500] |  |  |  |  |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5456 | alaniiniaminotransferaasi |  |  | 2016 | 827 | 6% | name | 100 |  | AF[,35] AM[,50] | N[600] | BELOW 3% |  |  |  |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5457 | alaniiniaminotransferaasi,plasmasta | u/l | u/l | 122 | 63 | 83% | name+unit+values | 0 | [14, 17, 19, 22, 25, 28, 33, 41, 57] | AF[,35] AM[,50] | N[96];A[26] |  |  |  |  |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5458 | alkalinenfosfataasi | u/l | u/l | 7240 | 4832 | 94% | name+unit+values | 0 | [52, 59, 66, 72, 79, 86, 96, 111, 143] | AF[35,105] AM[35,105] | N[5495];A[29];L[62];H[1593] |  |  |  |  |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5459 | alkalinenfosfataasi |  |  | 475 | 252 | 6% | name | 100 |  |  | N[106] |  |  |  |  |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5460 | angiotensiini-1-konvertaasi | u/l | u/l | 604 | 460 | 94% | name+unit+values | 0 | [21, 27, 34, 40, 46, 53, 61, 70, 81] | AF[0,70] AM[0,70] | N[307];A[55];H[64] |  |  |  |  |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma |
| 5461 | aspartaattiaminotransferaasi | u/l | u/l | 620 | 442 | 85% | name+unit+values | 0 | [20, 22, 25, 27, 29, 32, 37, 42, 65] | AF[15,35] AM[15,45] | N[466];H[142] |  |  |  |  |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5462 | aspartaattiaminotransferaasi |  |  | 112 | 21 | 15% | name | 100 |  |  | N[11] |  |  |  |  |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5463 | b-agalak |  |  | 107 | 85 | 88% | name | 100 |  |  |  |  |  | Alfa-galaktosidaasi | Blood |  | Alpha galactosidase A [Enzymatic activity/volume] in Blood |
| 5464 | b-lap | mm/h | mm/h | 2727 | 2271 | 100% | name+unit+values | 0 | [2, 3, 5, 5, 7, 8, 10, 15, 23] | AF[,20] AM[,20] MF[,20] | H[234] |  |  | Leusiiniaminopeptidaasi | Blood |  | Erythrocyte sedimentation rate |
| 5465 | erikoislääkärinkonsultaatio |  |  | 121 | 111 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5466 | fp-afos | u/l | u/l | 595 | 339 | 100% | name+unit+values | 0 | [48, 55, 60, 64, 68, 74, 82, 90, 106] |  | A[71] |  |  | Alkalinen fosfataasi | Fasting plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5467 | fp-alat | u/l | u/l | 1830 | 732 | 100% | name+unit+values | 0 | [15, 17, 20, 22, 25, 29, 35, 42, 58] |  | A[363] |  |  | Alaniiniaminotransferaasi | Fasting plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5468 | fp-glutamyylitransferaasi | u/l | u/l | 102 | 53 | 100% | name+unit | 0 |  |  | N[55];H[47] |  |  |  | Fasting plasma |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5469 | fp-gt | u/l | u/l | 772 | 452 | 99% | name+unit+values | 0 | [16, 20, 24, 28, 33, 40, 50, 67, 104] |  | A[218] |  |  | Glutamyylitransferaasi | Fasting plasma |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5470 | fp-reniini,konsentraatio | mu/l | mu/l | 426 | 273 | 97% | name+unit+values | 0 | [2.7, 4.2, 7.1, 10.8, 15.4, 22.4, 37.1, 71.9, 155.9] | AF[4.4,46] AM[4.4,46] | N[159];A[129];L[27];H[42] |  |  |  | Fasting plasma |  | Renin [Units/volume] in Plasma --fasting |
| 5471 | fp-reninm | mu/l | mu/l | 1660 | 1119 | 91% | name+unit+values | 0.54 | [3, 5, 8.8, 12.3, 17.5, 25.9, 39.3, 68.7, 151.3] | AF[4.4,46] AM[4.4,46] | N[23];A[498];L[53];H[59] |  | fP-Reniini, konsentraatio |  | Fasting plasma |  | Renin [Units/volume] in Plasma --fasting |
| 5472 | fp-reninm |  |  | 158 | 135 | 9% | name | 64.56 |  | AF[4.4,46] | N[13];A[46];L[17];H[6] | ABOVE 5%, BELOW 20% | fP-Reniini, konsentraatio |  | Fasting plasma |  | Renin [Units/volume] in Plasma --fasting |
| 5473 | fs-ace | u/l | u/l | 35702 | 17530 | 91% | name+unit+values | 0.04 | [20, 27, 32, 37, 42, 47, 54, 63, 77] | AF[9,65] AM[9,65] MF[9,70] MM[,65] | N[8078];A[5704];L[53];H[1602] |  | fS-Angiotensiini-1-konvertaasi |  | Fasting serum |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5474 | fs-ace |  |  | 3563 | 2171 | 9% | name+values | 90.18 | [12, 22, 29, 34, 39, 45, 50, 61, 75] | AF[9,65] AM[9,65] | N[1136];A[705];L[39];H[31] | ABOVE <1%, BELOW 79% | fS-Angiotensiini-1-konvertaasi |  | Fasting serum |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5475 | fs-alaniiniaminotransferaasi | u/l | u/l | 404 | 283 | 100% | name+unit+values | 0 | [11, 14, 16, 19, 21, 24, 28, 35, 48] |  | N[352];H[52] |  |  |  | Fasting serum |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5476 | fs-alkalinenfosfataasi | u/l | u/l | 114 | 59 | 100% | name+unit | 0 |  |  | N[84] |  |  |  | Fasting serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5477 | fs-angiotensiini-1-konvertaasi | u/l | u/l | 221 | 159 | 89% | name+unit+values | 0 | [22, 28, 36, 42, 50, 58, 64, 69, 89] | AF[9,65] AM[,65] | N[20];A[48];H[15] |  |  |  | Fasting serum |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5478 | fs-ubikin | umol/l | umol/l | 457 | 381 | 100% | name+unit+values | 0 | [0.72, 0.85, 0.96, 1.07, 1.2, 1.4, 1.6, 1.99, 2.57] |  | N[343];H[74] |  | fS-Ubikinoni |  | Fasting serum |  | Coenzyme Q10 [Moles/volume] in Serum or Plasma --fasting |
| 5479 | glutamyylitransferaasi | u/l | u/l | 2092 | 1405 | 93% | name+unit+values | 0 | [15, 19, 23, 30, 38, 49, 66, 101, 188] | AF[0,40] | N[1258];A[59];H[775] |  |  |  |  |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5480 | glutamyylitransferaasi |  |  | 151 | 73 | 7% | name | 100 |  |  | N[39] |  |  |  |  |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5481 | konsulf |  |  | 127 | 124 | 100% | name | 100 |  |  |  |  | Kliinisen fysiologian konsultaatio |  |  |  |  |
| 5482 | kreatiinikinaasi | u/l | u/l | 1405 | 1127 | 99% | name+unit+values | 0 | [52, 66, 79, 92, 108, 126, 156, 218, 347] | AF[35,210] AM[40,280] | N[1127];A[6];L[41];H[231] |  |  |  |  |  | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma |
| 5483 | li-ace | u/l | u/l | 1244 | 1149 | 40% | name+unit+values | 2.73 | [0.8, 0.8, 0.9, 0.9, 1, 1, 1.1, 1.2, 1.6] | AF[,1.2] AM[,1.2] | N[194];A[157];H[72] |  | Li-Angiotensiini-1-konvertaasi |  | Cerebrospinal fluid |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Cerebral spinal fluid |
| 5484 | li-ace |  |  | 1848 | 1758 | 60% | name | 97.4 |  | AF[,1.2] AM[,1.2] | N[264];A[11] | BELOW 94% | Li-Angiotensiini-1-konvertaasi |  | Cerebrospinal fluid |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Cerebral spinal fluid |
| 5485 | li-ada |  |  | 220 | 213 | 75% | name | 100 |  |  | N[8] | BELOW 93% | Li-Adenosiinideaminaasi |  | Cerebrospinal fluid |  | Adenosine deaminase [Enzymatic activity/volume] in Cerebral spinal fluid |
| 5486 | p-afos | u/l | u/l | 2824237 | 327096 | 99% | name+unit+values | 0.01 | [49, 57, 64, 70, 77, 85, 95, 111, 150] | AF[35,105] AM[35,105] MF[35,125] MM[55,330] | N[587189];A[455675];L[10753];H[205274] |  | P -Alkalinen fosfataasi |  | Plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5487 | p-afos |  |  | 30127 | 16070 | 1% | name | 100 |  | AF[35,105] AM[35,105] | N[374];A[3636];L[16];H[29] | ABOVE <1%, BELOW <1% | P -Alkalinen fosfataasi |  | Plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5488 | p-alaniiniaminotransferaasi | u/l | u/l | 95658 | 29710 | 97% | name+unit+values | 0 | [13, 16, 18, 21, 23, 27, 31, 39, 55] | AF[0,35] AM[0,50] MF[,35] | N[4375];A[16679];H[314] |  |  |  | Plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5489 | p-alaniiniaminotransferaasi |  |  | 3230 | 1827 | 3% | name+values | 82.94 | [37, 41, 46, 52, 56, 62, 69, 81, 117] | AF[,35] AM[,50] | N[92];A[533] | BELOW 60% |  |  | Plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5490 | p-alat | u/l | u/l | 5213295 | 428778 | 97% | name+unit+values | 0.01 | [13, 16, 19, 21, 24, 28, 33, 41, 60] | AF[0,35] AM[0,50] MF[0,40] MM[,40] | N[1194494];A[658430];AA[345];L[1125];H[368870];HH[192] |  | P -Alaniiniaminotransferaasi |  | Plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5491 | p-alat |  |  | 149071 | 64729 | 3% | name | 100 |  | AF[,35] AM[,50] MF[,40] MM[,40] | N[31679];A[5797];H[46] | ABOVE <1%, BELOW 42% | P -Alaniiniaminotransferaasi |  | Plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5492 | p-alkaalinenfosfataasi | u/l | u/l | 268 | 172 | 94% | name+unit+values | 0 | [54, 63, 69, 75, 83, 90, 98, 109, 130] | AF[35,105] AM[35,105] | N[207];A[61] |  |  |  | Plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5493 | p-alkalinenfosfataasi | u/l | u/l | 44236 | 12931 | 99% | name+unit+values | 0 | [52, 61, 67, 74, 81, 89, 99, 114, 154] | AF[35,105] AM[35,105] | N[1111];A[11557] |  |  |  | Plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5494 | p-alkalinenfosfataasi |  |  | 564 | 459 | 1% | name+values | 35.11 | [54, 60, 67, 74, 81, 92, 104, 118, 169] | AF[35,105] AM[35,105] | N[250];L[6];H[105] |  |  |  | Plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5495 | p-asat | u/l | u/l | 493773 | 147005 | 97% | name+unit+values | 0.01 | [17, 20, 22, 24, 27, 30, 35, 45, 70] | AF[15,35] AM[15,45] MF[15,50] MM[,50] | N[98292];A[95902];L[8753];H[32318] |  | P -Aspartaattiaminotransferaasi |  | Plasma |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5496 | p-asat | umol/l | umol/l | 216 | 150 | 0% | name+unit+values | 0 | [18, 20, 22, 25, 27, 29, 33, 38, 51] | AF[15,] AM[15,] | N[176];A[40] |  | P -Aspartaattiaminotransferaasi |  | Plasma |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5497 | p-asat |  |  | 15407 | 7872 | 3% | name | 100 |  | AF[15,35] AM[15,45] MF[,35] MM[,50] | N[477];A[1963];L[603];H[55] | ABOVE <1%, BELOW 7% | P -Aspartaattiaminotransferaasi |  | Plasma |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5498 | p-aspartaattiaminotransferaasi | u/l | u/l | 13617 | 8088 | 98% | name+unit+values | 0 | [15, 18, 20, 22, 25, 27, 31, 37, 54] | AF[15,35] AM[15,45] | N[828];A[3522];H[26] |  |  |  | Plasma |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5499 | p-aspartaattiaminotransferaasi |  |  | 308 | 243 | 2% | name | 94.81 |  | AF[15,35] AM[15,45] | N[13];A[79] | BELOW 26% |  |  | Plasma |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5500 | p-ck | u/l | u/l | 295984 | 131822 | 98% | name+unit+values | 0.04 | [43, 58, 71, 86, 104, 129, 169, 252, 539] | AF[35,210] AM[40,280] MF[35,210] MM[50,400] | N[50705];A[57995];L[5150];H[15697];HH[60] |  | P -Kreatiinikinaasi |  | Plasma |  | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma |
| 5501 | p-ck |  |  | 4617 | 3543 | 2% | name | 100 |  | AF[35,210] AM[40,280] | N[76];A[843];L[242] | ABOVE 3%, BELOW 9% | P -Kreatiinikinaasi |  | Plasma |  | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma |
| 5502 | p-glutamyylitransferaasi | u/l | u/l | 9755 | 6046 | 99% | name+unit+values | 0 | [15, 19, 23, 28, 35, 47, 65, 99, 199] | AF[0,40] AM[0,60] | N[1204];A[3746];H[60] |  |  |  | Plasma |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5503 | p-gt | u/l | u/l | 868237 | 255488 | 98% | name+unit+values | 0.02 | [15, 19, 23, 29, 37, 48, 67, 102, 195] | AF[0,40] AM[0,60] MF[,50] MM[,50] | N[161449];A[240265];AA[113];L[158];H[95421];HH[55] |  | P -Glutamyylitransferaasi |  | Plasma |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5504 | p-gt |  |  | 17251 | 11371 | 2% | name | 100 |  | AF[,40] AM[0,60] MF[,50] MM[,50] | N[1119];A[2795];H[31] | ABOVE <1%, BELOW 11% | P -Glutamyylitransferaasi |  | Plasma |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5505 | p-kreatiinikinaasi | u/l | u/l | 4785 | 3172 | 99% | name+unit+values | 0.04 | [42, 56, 70, 84, 100, 124, 160, 237, 483] | AF[35,210] AM[40,280] | N[114];A[1259] |  |  |  | Plasma |  | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma |
| 5506 | p-reninm | mu/l | mu/l | 8339 | 5310 | 91% | name+unit+values | 0.32 | [3.1, 5.9, 9.8, 14.8, 21, 31.5, 48.7, 84, 184.3] | AF[4.4,46.1] AM[4.4,46.1] | N[1269];A[1261];L[213];H[464] |  | P -Reniini, konsentraatio |  | Plasma |  | Renin [Units/volume] in Plasma |
| 5507 | p-reninm |  |  | 838 | 700 | 9% | name+values | 49.05 | [3.3, 5.5, 8.4, 13.2, 19, 26.7, 39, 65, 150] | AF[4.4,46] AM[4.4,46] | N[35];A[267];H[9] | ABOVE 12%, BELOW 13% | P -Reniini, konsentraatio |  | Plasma |  | Renin [Units/volume] in Plasma |
| 5508 | pf-ace | u/l | u/l | 324 | 298 | 66% | name+unit+values | 3.4 | [6.4, 10, 13, 16, 18, 20, 24, 29, 37] |  | N[43] |  | Pf-Angiotensiini-1-konvertaasi |  | Pleural fluid |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Pleural fluid |
| 5509 | pf-ace |  |  | 169 | 160 | 34% | name | 100 |  |  | N[29] | BELOW 64% | Pf-Angiotensiini-1-konvertaasi |  | Pleural fluid |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Pleural fluid |
| 5510 | pf-ada | u/l | u/l | 3896 | 3102 | 90% | name+unit+values | 0.13 | [4, 5, 7, 8, 9, 11, 14, 17, 25] |  | N[904] |  | Pf-Adenosiinideaminaasi |  | Pleural fluid |  | Adenosine deaminase [Enzymatic activity/volume] in Pleural fluid |
| 5511 | pf-ada |  |  | 447 | 394 | 10% | name | 92.62 |  |  | N[11] | BELOW 4% | Pf-Adenosiinideaminaasi |  | Pleural fluid |  | Adenosine deaminase [Enzymatic activity/volume] in Pleural fluid |
| 5512 | pt-konsulp |  |  | 3588 | 3317 | 100% | name | 100 |  |  | N[45];A[27];AA[22] |  | Pt-Patologian konsultaatio |  | Patient |  |  |
| 5513 | s-ace | u/l | u/l | 2203 | 1402 | 74% | name+unit+values | 0.18 | [20, 28, 34, 38, 43, 48, 54, 61, 75] | AF[20,60] AM[20,60] | N[27];A[721] |  |  | Angiotensiini-1-konvertaasi | Serum |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma |
| 5514 | s-ace |  |  | 782 | 684 | 26% | name+values | 20.46 | [22, 31, 35, 39, 43, 47, 52, 58, 66] | AF[20,60] AM[20,60] | N[9];A[287] | BELOW 18% |  | Angiotensiini-1-konvertaasi | Serum |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma |
| 5515 | s-ada | u/l | u/l | 4425 | 3204 | 94% | name+unit+values | 1.24 | [7, 8, 9, 10, 12, 13, 15, 17, 21] | AF[,15] AM[,15] | N[564];A[1019];H[171] |  | S -Adenosiinideaminaasi |  | Serum |  | Adenosine deaminase [Enzymatic activity/volume] in Serum or Plasma |
| 5516 | s-ada |  |  | 269 | 234 | 6% | name | 85.13 |  | AF[,15] AM[,15] | A[17] |  | S -Adenosiinideaminaasi |  | Serum |  | Adenosine deaminase [Enzymatic activity/volume] in Serum or Plasma |
| 5517 | s-afos | iu/l | iu/l | 240 | 188 | 0% | name+unit+values | 0 | [47, 54, 59, 65, 70, 76, 84, 97, 129] |  | N[240] |  | S -Alkalinen fosfataasi |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5518 | s-afos | u/l | u/l | 72425 | 47232 | 98% | name+unit+values | 0 | [49, 57, 63, 69, 75, 81, 90, 103, 128] | AF[35,105] AM[35,105] MF[80,210] | N[26003];A[3763];L[664];H[9192] |  | S -Alkalinen fosfataasi |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5519 | s-afos |  |  | 1161 | 1028 | 2% | name+values | 43.41 | [69, 105, 115, 124, 134, 142, 154, 180, 245] | AF[35,105] AM[35,105] | N[70];A[244];L[104];H[150] |  | S -Alkalinen fosfataasi |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5520 | s-alaniiniaminotransferaasi | u/l | u/l | 1879 | 1427 | 97% | name+unit+values | 0 | [14, 17, 20, 23, 26, 30, 35, 42, 55] | AF[0,35] AM[0,50] | N[1583];A[296] |  |  |  | Serum |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5521 | s-alat | iu/l | iu/l | 251 | 195 | 0% | name+unit+values | 0 | [13, 16, 17, 20, 22, 24, 28, 34, 56] |  | N[251] |  | S -Alaniiniaminotransferaasi |  | Serum |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5522 | s-alat | u/l | u/l | 367414 | 137876 | 99% | name+unit+values | 0 | [14, 17, 20, 23, 26, 30, 35, 43, 57] | AF[,35] AM[,50] MF[,35] MM[,50] | N[114134];A[3924];L[211];H[69154] |  | S -Alaniiniaminotransferaasi |  | Serum |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5523 | s-alat |  |  | 4778 | 3825 | 1% | name+values | 83.76 | [14, 17, 21, 24, 27, 33, 40, 48, 67] | AF[,35] AM[,50] MF[,35] | N[590];A[125];L[40];H[34] | BELOW 61% | S -Alaniiniaminotransferaasi |  | Serum |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5524 | s-alkalinenfosfataasi | u/l | u/l | 432 | 369 | 100% | name+unit+values | 0 | [55, 67, 79, 94, 113, 123, 137, 156, 216] | AF[35,105] AM[35,105] | N[216];A[143] |  |  |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5525 | s-asat | iu/l | iu/l | 247 | 190 | 1% | name+unit+values | 0 | [18, 20, 22, 24, 25, 27, 30, 34, 42] |  | N[247] |  | S -Aspartaattiaminotransferaasi |  | Serum |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5526 | s-asat | u/l | u/l | 24809 | 16379 | 98% | name+unit+values | 0 | [18, 21, 23, 25, 27, 29, 33, 38, 50] | AF[15,35] AM[15,45] MF[15,35] | N[5802];A[573];L[358];H[3771] |  | S -Aspartaattiaminotransferaasi |  | Serum |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5527 | s-asat |  |  | 206 | 190 | 1% | name+values | 66.02 | [18, 19, 22, 24, 24, 26, 29, 35, 47] | AF[15,35] | N[52];L[13] |  | S -Aspartaattiaminotransferaasi |  | Serum |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5528 | s-aspartaattiaminotransferaasi | u/l | u/l | 557 | 478 | 99% | name+unit+values | 0 | [18, 20, 22, 23, 25, 27, 30, 33, 40] | AF[15,35] AM[15,45] | N[500];A[57] |  |  |  | Serum |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5529 | s-ck | u/l | u/l | 12713 | 9676 | 99% | name+unit+values | 0 | [55, 69, 81, 94, 109, 128, 154, 197, 289] | AF[35,210] AM[40,280] MF[35,210] | N[3865];A[206];L[214];H[1393] |  | S -Kreatiinikinaasi |  | Serum |  | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma |
| 5530 | s-ck |  |  | 104 | 101 | 1% | name | 48.08 |  | AF[35,210] AM[,280] | N[7];A[14];L[27] | ABOVE 7% | S -Kreatiinikinaasi |  | Serum |  | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma |
| 5531 | s-flekain | umol/l | umol/l | 342 | 197 | 76% | name+unit+values | 0.29 | [0.24, 0.31, 0.4, 0.5, 0.6, 0.7, 0.82, 1, 1.3] | AF[0.4,2.1] AM[0.4,2.1] | N[24];A[66];L[22] |  | S -Flekainidi |  | Serum |  | Flecainide [Moles/volume] in Serum or Plasma |
| 5532 | s-flekain |  |  | 106 | 75 | 24% | name | 30.19 |  |  | A[25];L[12] | BELOW 17% | S -Flekainidi |  | Serum |  | Flecainide in Serum or Plasma |
| 5533 | s-glutamyylitransferaasi | u/l | u/l | 866 | 742 | 100% | name+unit+values | 0 | [12, 15, 17, 20, 24, 29, 38, 51, 84] | AF[0,40] AM[0,60] | N[690];A[167] |  |  |  | Serum |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5534 | s-gt | iu/l | iu/l | 216 | 174 | 0% | name+unit+values | 0 | [13, 16, 18, 20, 22, 27, 34, 45, 90] |  | N[216] |  | S -Glutamyylitransferaasi |  | Serum |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5535 | s-gt | u/l | u/l | 195067 | 100360 | 99% | name+unit+values | 0 | [13, 16, 19, 22, 27, 33, 41, 55, 85] | AF[,40] AM[,60] MF[,40] | N[48116];A[2967];L[36];H[40514] |  | S -Glutamyylitransferaasi |  | Serum |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5536 | s-gt |  |  | 1284 | 1104 | 1% | name+values | 44.55 | [12, 16, 19, 22, 27, 32, 43, 58, 98] | AF[,40] AM[10,60] | N[348];A[97];L[9];H[29] | BELOW 15% | S -Glutamyylitransferaasi |  | Serum |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5537 | s-tymidiinikinaasi | u/l | u/l | 333 | 152 | 100% | name+unit+values | 0 | [4, 4.7, 5.7, 6.6, 7.6, 9.1, 10.9, 14, 38] |  | A[166] |  |  |  | Serum |  | Thymidine kinase [Enzymatic activity/volume] in Serum |
| 5538 | s-tymidk | u/l | u/l | 1895 | 1027 | 90% | name+unit+values | 0.11 | [4, 5.6, 6.7, 7.9, 9.2, 11, 14.3, 21.2, 43.7] | AF[,8] AM[,8] | N[102];A[928];H[165] |  | S -Tymidiinikinaasi |  | Serum |  | Thymidine kinase [Enzymatic activity/volume] in Serum |
| 5539 | s-tymidk |  |  | 218 | 173 | 10% | name | 77.98 |  | AF[,8] AM[,8] | N[6];A[24] | BELOW 70% | S -Tymidiinikinaasi |  | Serum |  | Thymidine kinase [Enzymatic activity/volume] in Serum |
| 5540 | s-ustek | mg/l | mg/l | 192 | 94 | 95% | name+unit+values | 0 | [0.9, 1.4, 1.7, 2.4, 3, 3.7, 4.5, 5.5, 7.3] |  | N[42] |  | S -Ustekinumabi |  | Serum |  | Ustekinumab [Mass/volume] in Serum or Plasma |
| 5541 | u-dala | umol/l | umol/l | 117 | 94 | 100% | name+unit+values | 0.85 | [5, 8, 11, 13, 17, 21, 24, 28, 39] |  | N[26];A[13] |  | U -Delta-aminolevulinaatti |  | Urine |  | Aminolevulinate [Moles/volume] in Urine |

