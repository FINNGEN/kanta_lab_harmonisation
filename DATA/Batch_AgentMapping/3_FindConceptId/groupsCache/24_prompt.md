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
Here is group 24.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 1.000 | 164,060 |
| 3029143 | Chylomicrons [Presence] in Pleural fluid | LOINC | TRUE |  | 1.000 | 0 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 98,080 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 3,902,940 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,504,690 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 1.000 | 30,130 |
| 3015024 | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | mmol/L | 1.000 | 14,270 |
| 3016701 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mmol/L | 1.000 | 13,640 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 1.000 | 220,360 |
| 3019047 | Glucose [Moles/volume] in Serum or Plasma --2.5 hours post dose glucose | LOINC | TRUE | mmol/L | 0.971 | 0 |
| 3034101 | Glucose [Moles/volume] in Serum or Plasma --2.6 hours post dose glucose | LOINC | TRUE | mmol/L | 0.970 | 0 |
| 3036895 | Glucose [Moles/volume] in Serum or Plasma --1.5 hours post dose glucose | LOINC | TRUE | mmol/L | 0.969 | 0 |
| 3006520 | Glucose [Moles/volume] in Serum or Plasma --2.3 hours post dose glucose | LOINC | TRUE | mmol/L | 0.965 | 0 |
| 3007619 | Glucose [Moles/volume] in Serum or Plasma --1.6 hours post dose glucose | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 3003912 | Glucose [Moles/volume] in Serum or Plasma --1.3 hours post dose glucose | LOINC | TRUE | mmol/L | 0.962 | 0 |
| 3012413 | Glucose [Moles/volume] in Serum or Plasma --2 hours post meal | LOINC | TRUE | mmol/L | 0.955 | 0 |
| 3040659 | Glucose [Moles/volume] in Serum or Plasma --1 hour post meal | LOINC | TRUE | mmol/L | 0.951 | 0 |
| 3037432 | Glucose [Moles/volume] in Serum or Plasma --1 hour post 100 g glucose PO | LOINC | TRUE | mmol/L | 0.950 | 0 |
| 40757389 | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose insulin IV | LOINC | TRUE | mmol/L | 0.948 | 0 |
| 3039422 | Glucose [Moles/volume] in Serum or Plasma --1 hour post 75 g glucose PO | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 3009154 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 100 g glucose PO | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 3026300 | Glucose [Mass/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | mg/L | 0.947 | 435,380 |
| 3010300 | Glucose [Mass/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | mg/L | 0.947 | 2,348,200 |
| 3017538 | Glucose [Moles/volume] in Serum or Plasma --2 hours post 75 g glucose PO | LOINC | TRUE | mmol/L | 0.946 | 17,160 |
| 3020869 | Glucose [Moles/volume] in Serum or Plasma --1 hour post 50 g glucose PO | LOINC | TRUE | mmol/L | 0.946 | 0 |
| 3002666 | Glucose [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | mg/L | 0.936 | 29,890 |
| 43054914 | Glucose tolerance 2 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.934 | 0 |
| 3030737 | Glucose tolerance 5 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.928 | 0 |
| 3030997 | Glucose tolerance 3 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.923 | 0 |
| 3029335 | Glucose tolerance 4 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.918 | 0 |
| 3031266 | Glucose [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.913 | 794,670 |
| 3001501 | Glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.910 | 15,729,290 |
| 3029596 | Glucose tolerance 6 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.908 | 0 |
| 3004501 | Glucose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 740,310,710 |
| 3004077 | Glucose [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.904 | 14,238,870 |
| 1002388 | Glucose tolerance and insulin sensitivity 2 hour panel - Serum or Plasma | LOINC | TRUE |  | 0.902 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.894 | 14,910 |
| 43055143 | Glucose [Moles/volume] in Blood by Automated test strip | LOINC | TRUE | mmol/L | 0.891 | 14,810 |
| 21492888 | Glucose tolerance 2 hours gestational panel - Serum or Plasma | LOINC | TRUE |  | 0.890 | 0 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.889 | 19,578,100 |
| 3030753 | Glucose tolerance 3 hours gestational panel - Serum or Plasma | LOINC | TRUE |  | 0.886 | 7,100 |
| 3000588 | Chylomicrons [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 0.886 | 0 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 22,960 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.880 | 0 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.878 | 0 |
| 40762876 | Glucose [Moles/volume] in Serum or Plasma --3 PM specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3045291 | Glucose [Moles/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.874 | 4,910 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.874 | 622,780 |
| 3030783 | Glucose tolerance gestational panel - Urine and Serum or Plasma | LOINC | TRUE |  | 0.872 | 0 |
| 3000483 | Glucose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.871 | 61,133,820 |
| 46235168 | Fasting glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 3029782 | Chylomicrons [Presence] in Body fluid | LOINC | TRUE |  | 0.870 | 1,030 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.869 | 3,540,080 |
| 37020480 | Glucose post glucagon stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.865 | 0 |
| 3021525 | Glucose [Moles/volume] in Capillary blood --2 hours post meal | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 3048522 | Glucose [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 3042469 | Glucose [Moles/volume] in Serum or Plasma --pre-meal | LOINC | TRUE | mmol/L | 0.857 | 0 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 0.853 | 116,475,150 |
| 648264 | Glucose [Measurement] in Arterial blood | LOINC | FALSE |  | 0.852 | 0 |
| 3014053 | Glucose [Mass/volume] in Blood by Test strip manual | LOINC | TRUE | mg/L | 0.852 | 7,230,540 |
| 3017703 | Fasting glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.851 | 0 |
| 40762249 | Glucose [Moles/volume] in Urine by Automated test strip | LOINC | TRUE | mmol/L | 0.845 | 251,660 |
| 3006893 | Glucose [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.841 | 29,300 |
| 647347 | Glucose [Measurement] in Capillary blood | LOINC | FALSE |  | 0.835 | 0 |
| 1761753 | Glucose [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.834 | 0 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.834 | 2,422,920 |
| 3034962 | Glucose [Mass/volume] in Capillary blood by Glucometer | LOINC | TRUE | mg/L | 0.834 | 105,889,160 |
| 40762874 | Glucose [Moles/volume] in Capillary blood by Glucometer --7 AM specimen | LOINC | TRUE | mmol/L | 0.832 | 0 |
| 3011424 | Glucose [Mass/volume] in Blood by Automated test strip | LOINC | TRUE | mg/L | 0.828 | 51,329,370 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.823 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.822 | 192,170 |
| 3966401 | Fasting glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.821 | 0 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.819 | 3,340 |
| 3020132 | Chylomicrons [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.813 | 128,170 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.813 | 0 |
| 36031376 | Chylomicrons [Presence] in Urine | LOINC | TRUE |  | 0.812 | 0 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.811 | 0 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.809 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.807 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.781 | 1,518,890 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.769 | 72,776,170 |
| 3003010 | Lipoprotein.pre-beta [Presence] in Pleural fluid | LOINC | TRUE |  | 0.766 | 0 |
| 3035265 | Fatty acids [Presence] in Pleural fluid | LOINC | TRUE |  | 0.763 | 0 |
| 3015418 | Coagulation factor VIII [Interpretation] in Specimen | LOINC | TRUE |  | 0.750 | 0 |
| 4136739 | Pleural fluid pH measurement | SNOMED | TRUE |  | 0.739 | 0 |
| 40758333 | Macroamylase [Presence] in Pleural fluid | LOINC | TRUE |  | 0.719 | 0 |
| 3036450 | Triglyceride in Chylomicrons [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.718 | 1,310 |
| 3030251 | pH of Pleural fluid by Test strip | LOINC | TRUE | [pH] | 0.718 | 0 |
| 3035806 | Cholesterol.in chylomicrons [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.718 | 0 |
| 3035880 | pH of Pleural fluid | LOINC | TRUE | [pH] | 0.717 | 82,250 |
| 3023383 | Lactate [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 0.702 | 0 |
| 40771570 | Coagulation specialist review of results | LOINC | TRUE |  | 0.701 | 12,080 |
| 3003403 | Glucose [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 0.701 | 39,120 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.699 | 0 |
| 3042392 | Prothrombin time (PT) PIVKA insensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.698 | 0 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.693 | 0 |
| 3014391 | Thrombin time [Interpretation] in Blood | LOINC | TRUE |  | 0.691 | 2,290 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.688 | 0 |
| 646689 | Lactate dehydrogenase [Measurement] in Pleural fluid | LOINC | FALSE |  | 0.686 | 0 |
| 3036782 | Glucose [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 0.684 | 0 |
| 40485040 | Quantitative measurement of glucose in pleural fluid specimen | SNOMED | TRUE |  | 0.683 | 0 |
| 37394217 | Blood coagulation test | SNOMED | TRUE |  | 0.683 | 0 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.683 | 0 |
| 3045788 | Cell count panel - Pleural fluid | LOINC | TRUE |  | 0.682 | 0 |
| 3005246 | Coagulation factor Intrinsic Factor [Interpretation] in Platelet poor plasma Narrative | LOINC | TRUE |  | 0.680 | 5,220 |
| 37175372 | Coagulation laboratory observable | SNOMED | TRUE |  | 0.678 | 0 |
| 4339098 | Special blood coagulation test, explain by report | SNOMED | TRUE |  | 0.678 | 0 |
| 1616896 | Coagulation [Score] SOFA | LOINC | TRUE |  | 0.676 | 0 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.673 | 0 |
| 36660133 | Platelet aggregation [Interpretation] in Platelet rich plasma | LOINC | TRUE |  | 0.669 | 0 |
| 3033651 | Coagulation factor extrinsic pathway [Interpretation] in Platelet poor plasma Narrative | LOINC | TRUE |  | 0.667 | 2,330 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1111 | 0hp-gluk | mmol/l | mmol/l | 837 | 614 | 100% | name+unit+values | 0 | [5.3, 5.7, 5.8, 6, 6.2, 6.3, 6.5, 6.7, 7.1] |  | N[793] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 1112 | 0mgluk | mmol/l | mmol/l | 2715 | 1831 | 96% | name+unit+values | 0 | [4.5, 4.7, 4.8, 5, 5.1, 5.3, 5.5, 5.9, 6.3] |  | N[556] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 1113 | 0mgluk |  |  | 120 | 97 | 4% | name+values | 15.83 | [4.4, 4.5, 4.8, 5, 5.3, 5.5, 5.8, 6, 6.6] |  | N[10] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 1114 | 120mgluk | mmol/l | mmol/l | 1309 | 816 | 98% | name+unit+values | 0 | [4.8, 5.3, 5.7, 6.1, 6.5, 6.8, 7.3, 7.8, 8.8] |  | N[595] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 1115 | 120mp-glu |  |  | 229 | 205 | 70% | name+values | 1.31 | [5, 5.6, 6.2, 6.7, 7.3, 7.8, 8.7, 9.7, 10.8] |  | N[229] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 1116 | 120mp-gluk | mmol/l | mmol/l | 508 | 397 | 100% | name+unit+values | 0 | [5, 5.8, 6.3, 6.9, 7.5, 8.4, 9.2, 10.5, 12] |  | N[508] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 1117 | 1hgluk | mmol/l | mmol/l | 386 | 265 | 91% | name+unit+values | 0 | [5.5, 6.1, 6.6, 7.1, 7.5, 8, 8.6, 9.2, 10] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose |
| 1118 | 2hgluk | mmol/l | mmol/l | 1465 | 1090 | 93% | name+unit+values | 0 | [4.6, 5.4, 5.9, 6.4, 6.9, 7.6, 8.5, 9.6, 11.4] |  | N[15] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 1119 | 2hgluk |  |  | 110 | 88 | 7% | name+values | 14.55 | [4.8, 5.5, 5.9, 6.1, 6.4, 6.8, 7.7, 9.4, 11.2] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 1120 | 60mgluk | mmol/l | mmol/l | 1173 | 708 | 98% | name+unit+values | 0 | [5.5, 6.2, 6.8, 7.2, 7.6, 8.1, 8.6, 9.3, 10.2] |  | N[526] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose |
| 1121 | ap-gluk | mmol/l | mmol/l | 1509 | 778 | 93% | name+unit+values | 0 | [5.1, 5.6, 6, 6.3, 6.8, 7.5, 8.4, 10, 12.6] |  | A[118] |  |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Arterial blood |
| 1122 | ap-gluk |  |  | 111 | 106 | 7% | name | 100 |  |  |  | ABOVE 6% |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Arterial blood |
| 1123 | cfp-glucos | mmol/l | mmol/l | 1305 | 616 | 98% | name+unit+values | 0 | [5.8, 6.2, 6.6, 6.9, 7.2, 7.6, 8, 8.7, 9.7] | AF[0,6] AM[0,6] | N[191];A[1114] |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood --fasting |
| 1124 | cp-crp-hy | mg/l | mg/l | 12184 | 4233 | 76% | name+unit+values | 0 | [3.4, 6, 9, 13, 18, 26, 38, 58, 92] | AF[,5] AM[,5] MF[,5] MM[,10] | A[8842] |  |  |  |  |  | C reactive protein [Mass/volume] in Capillary blood |
| 1125 | cp-crp-hy |  |  | 3870 | 2266 | 24% | name | 100 |  | AF[,5] AM[,5] MF[,10] MM[,5] |  | ABOVE 4%, BELOW 94% |  |  |  |  | C reactive protein [Mass/volume] in Capillary blood |
| 1126 | cp-crp-lb | mg/l | mg/l | 247 | 127 | 66% | name+unit+values | 0 | [6, 8.8, 12, 17, 24, 34, 46, 67, 93] |  | A[212] |  |  |  |  |  | C reactive protein [Mass/volume] in Capillary blood |
| 1127 | cp-crp-lb |  |  | 128 | 92 | 34% | name | 100 |  |  | A[38] | BELOW 89% |  |  |  |  | C reactive protein [Mass/volume] in Capillary blood |
| 1128 | cp-glucos | mmol/l | mmol/l | 3565 | 651 | 82% | name+unit+values | 0 | [5.9, 6.5, 7.2, 7.8, 8.5, 9.3, 10.4, 11.6, 13.4] |  | N[3565] |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood |
| 1129 | cp-glucos |  |  | 793 | 397 | 18% | name | 100 |  |  | N[793] |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood |
| 1130 | cp-gluk | mmol/l | mmol/l | 5060 | 536 | 98% | name+unit+values | 0.02 | [5.6, 6.6, 7.8, 9, 10.4, 12.2, 14.1, 16.2, 19.2] | AF[4,6] AM[4,6] | A[2296];H[309] |  |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Capillary blood |
| 1131 | cp-gluk-hy | mmol/l | mmol/l | 16015 | 1019 | 100% | name+unit+values | 0.04 | [5.3, 6.5, 7.5, 8.5, 9.5, 10.5, 11.8, 13.3, 15.6] | AF[4,11] AM[4,11] MF[4,11] | A[6053] |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood |
| 1132 | cp-gluk-lb | mmol/l | mmol/l | 10492 | 591 | 97% | name+unit+values | 0 | [5, 5.6, 6.2, 6.8, 7.4, 8.4, 9.7, 11.3, 14] | AF[4,11] AM[4,11] | A[2375] |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood |
| 1133 | cp-gluk-lb |  |  | 283 | 149 | 3% | name | 100 |  | AM[4,11] |  |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood |
| 1134 | cp-gluk-oliuska |  |  | 102 | 52 | 100% | name | 8.82 |  |  |  |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood by Test strip |
| 1135 | cp-gluk-po | mmol/l | mmol/l | 2528 | 172 | 100% | name+unit+values | 0 | [4.7, 5.9, 7, 8.2, 9.3, 10.7, 12.2, 14.5, 18.1] | AF[4,11] AM[4,11] | A[1074] |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood |
| 1136 | cp-glukpaa | mmol/l | mmol/l | 116 | 31 | 55% | name+unit | 0 |  |  |  |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood --fasting |
| 1137 | cp-glukpot |  |  | 106 | 71 | 100% | name+values | 1.89 | [4.9, 5.5, 6.4, 7.1, 7.4, 8.6, 9.8, 11.5, 14] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood |
| 1138 | cp-inr-hy |  |  | 913 | 108 | 100% | name+values | 0 | [1.7, 1.9, 2.1, 2.3, 2.4, 2.5, 2.7, 2.9, 3.5] |  |  |  |  |  |  |  | INR in Capillary blood by Coagulation assay |
| 1139 | cp-inr-vt |  |  | 1897 | 237 | 100% | name+values | 0.21 | [1.6, 1.9, 2.1, 2.2, 2.4, 2.5, 2.7, 3, 3.4] |  |  |  |  | Tromboplastiiniaika, vieritutkimus |  |  | INR in Capillary blood by Coagulation assay |
| 1140 | hoigluk |  |  | 123 | 116 | 100% | name+values | 4.07 | [5, 5.4, 5.8, 6.1, 6.4, 7.1, 8.1, 9.7, 12.5] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 1141 | hoiglukstx |  |  | 475 | 340 | 100% | name+values | 2.95 | [5.1, 5.4, 5.8, 6.2, 6.6, 7.1, 7.7, 8.8, 11.2] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 1142 | hyytlaus |  |  | 281 | 271 | 100% | name | 100 |  |  | N[159] |  |  |  |  |  | Coagulation [Interpretation] |
| 1143 | mb-gluk | mmol/l | mmol/l | 2504 | 51 | 96% | name+unit | 0 |  |  |  |  |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Blood |
| 1144 | mb-gluk |  |  | 108 | 30 | 4% | name | 100 |  |  |  |  |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Blood |
| 1145 | pf-chylus |  |  | 174 | 125 | 100% | name | 100 |  |  | N[39] |  |  |  | Pleural fluid |  | Chylomicrons [Presence] in Pleural fluid |
| 1146 | pf-phglula |  |  | 168 | 118 | 100% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | pH and Glucose and Lactate panel - Pleural fluid |
| 1147 | pt-dehglur |  |  | 168 | 152 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Glucose tolerance panel - Serum or Plasma |
| 1148 | s-10mlgeel |  |  | 544 | 296 | 100% | name | 100 |  |  | N[21] |  |  |  | Serum |  | S-10mlgeel is empty |
| 1149 | vp-gluk | mmol/l | mmol/l | 10892 | 4604 | 98% | name+unit+values | 0 | [5.3, 5.8, 6.2, 6.6, 7.1, 7.8, 8.7, 10.2, 12.9] | AF[3,10] AM[3,10] MF[3,10] MM[3,10] | A[2282] |  |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Serum or Plasma |
| 1150 | vp-gluk |  |  | 174 | 169 | 2% | name | 100 |  |  |  |  |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Serum or Plasma |
| 1151 | vp-gluk-0h | mmol/l | mmol/l | 715 | 574 | 62% | name+unit+values | 0 | [4.7, 4.9, 5.3, 5.6, 5.9, 6.1, 6.4, 6.8, 7.2] |  | N[574] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 1152 | vp-gluk-0h |  |  | 444 | 354 | 38% | name+values | 13.96 | [4.6, 4.9, 5.1, 5.6, 5.9, 6.3, 6.6, 6.9, 7.2] |  | N[385] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --baseline |
| 1153 | vp-gluk-1h | mmol/l | mmol/l | 248 | 175 | 63% | name+unit+values | 0 | [5.1, 5.8, 6.3, 6.6, 7.1, 7.7, 8, 8.6, 9.9] |  | N[193] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose |
| 1154 | vp-gluk-1h |  |  | 144 | 110 | 37% | name+values | 9.03 | [5.8, 6.3, 6.7, 7.1, 7.4, 7.8, 8.1, 8.8, 9.4] |  | N[134] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --1 hour post dose glucose |
| 1155 | vp-gluk-2h | mmol/l | mmol/l | 710 | 569 | 62% | name+unit+values | 0 | [5, 5.6, 6, 6.6, 7.2, 8, 8.7, 10.1, 12.5] |  | N[574] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 1156 | vp-gluk-2h |  |  | 426 | 337 | 38% | name+values | 14.08 | [5.2, 5.7, 6.3, 7, 7.6, 8.2, 9.5, 11.3, 12.9] |  | N[369] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --2 hours post dose glucose |

