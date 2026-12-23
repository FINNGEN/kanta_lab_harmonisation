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
Here is group 89.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3027035 | Albumin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 1.000 | 136,390 |
| 3012516 | Albumin [Mass/volume] in Urine | LOINC | TRUE | g/L | 1.000 | 18,841,060 |
| 3024474 | Albumin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 1.000 | 109,580 |
| 3026692 | Albumin [Mass/volume] in Peritoneal fluid | LOINC | TRUE | g/L | 1.000 | 117,040 |
| 3011544 | Albumin [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 1.000 | 41,740 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 246,772,240 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,355,120 |
| 3035472 | Albumin/Protein.total in Serum or Plasma | LOINC | TRUE | % | 1.000 | 2,091,870 |
| 3052318 | Alpha-1-Microglobulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 0 |
| 21491868 | Cryoglobulin [Mass/volume] in Serum | LOINC | TRUE | g/L | 1.000 | 10,370 |
| 3021322 | Cryoglobulin [Presence] in Serum | LOINC | TRUE |  | 1.000 | 96,950 |
| 3024193 | Cryoglobulin [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3023091 | Interleukin 6 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 48,020 |
| 3004254 | Isoleucine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 30,650 |
| 3006889 | Leucine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 30,650 |
| 3013742 | Prealbumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,829,810 |
| 3036535 | Thyroglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 473,520 |
| 3013201 | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.979 | 409,800 |
| 3025035 | Cryoglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.976 | 0 |
| 3018081 | Beta-2-Microglobulin [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.971 | 142,840 |
| 3028490 | Cryoglobulin [Mass/volume] in Blood | LOINC | TRUE |  | 0.965 | 0 |
| 3008960 | Albumin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.963 | 25,290 |
| 40758969 | Cryoglobulin.IgG [Presence] in Serum | LOINC | TRUE |  | 0.961 | 0 |
| 3021886 | Globulin [Mass/volume] in Serum | LOINC | TRUE | g/L | 0.958 | 12,450,240 |
| 3052615 | Alpha-1-Microglobulin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.958 | 0 |
| 3042829 | Cryoglobulin.IgG [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.950 | 1,200 |
| 1988513 | Alpha-1-Microglobulin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.949 | 0 |
| 3035003 | Isoleucine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.944 | 0 |
| 3010568 | Globulin [Mass/volume] in Plasma | LOINC | TRUE | g/L | 0.944 | 5,787,200 |
| 21492876 | Cryoglobulin.IgM [Presence] in Serum | LOINC | TRUE |  | 0.939 | 0 |
| 46237005 | Alpha-1-Microglobulin [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.938 | 0 |
| 3010934 | Leucine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.933 | 0 |
| 40757487 | Beta-2-Microglobulin [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.928 | 0 |
| 3045710 | Cryoglobulin.IgM [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.928 | 1,170 |
| 3041198 | Albumin [Mass/volume] in Peritoneal dialysis fluid | LOINC | TRUE | g/L | 0.927 | 0 |
| 3007446 | Thyroglobulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.927 | 0 |
| 37208995 | Cryoglobulin presence in serum | SNOMED | TRUE |  | 0.927 | 0 |
| 21492875 | Cryoglobulin.IgA [Presence] in Serum | LOINC | TRUE |  | 0.926 | 0 |
| 1091804 | Beta globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.924 | 0 |
| 36660736 | Isoleucine [Moles/volume] in Serum or Plasma --post therapeutic diet | LOINC | TRUE | umol/L | 0.923 | 0 |
| 3050449 | Albumin [Mass/time] in Urine collected for unspecified duration | LOINC | TRUE |  | 0.923 | 108,160 |
| 43534073 | Isoleucine+Leucine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.920 | 0 |
| 3009104 | Interleukin 6 [Units/volume] in Serum or Plasma | LOINC | TRUE |  | 0.920 | 57,430 |
| 46234765 | Albumin [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.920 | 0 |
| 3049125 | Alpha-1-Microglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.919 | 0 |
| 3017925 | Prealbumin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.918 | 57,440 |
| 3044974 | Prealbumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | mg/L | 0.916 | 6,780 |
| 646324 | Alpha-1-Microglobulin [Measurement] in Urine | LOINC | FALSE |  | 0.916 | 0 |
| 37172388 | Albumin mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.916 | 0 |
| 42529195 | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.915 | 13,620 |
| 648938 | Albumin [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.915 | 0 |
| 3010279 | Albumin [Mass/volume] in Cerebral spinal fluid by Electrophoresis | LOINC | TRUE | mg/L | 0.914 | 17,700 |
| 46234769 | Beta-2-Microglobulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.912 | 0 |
| 42869914 | Cryoglobulin [Presence] in Serum by Hypotonic dilution | LOINC | TRUE |  | 0.912 | 0 |
| 3036303 | Beta-2-Microglobulin [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.911 | 0 |
| 3045685 | Cryoglobulin.IgA [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.911 | 1,170 |
| 46237024 | Prealbumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.910 | 0 |
| 37173623 | Albumin mass concentration in urine | SNOMED | TRUE |  | 0.909 | 0 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.907 | 0 |
| 3006215 | Isoleucine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.905 | 0 |
| 1761631 | Thyroglobulin [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.905 | 0 |
| 37173526 | Cryoglobulin mass concentration in serum | SNOMED | TRUE |  | 0.904 | 0 |
| 36660145 | Leucine [Moles/volume] in Serum or Plasma --post therapeutic diet | LOINC | TRUE | umol/L | 0.904 | 0 |
| 3011216 | Leucine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.901 | 0 |
| 646777 | Interleukin 6 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 42529194 | Beta-2-Microglobulin [Mass/volume] in Urine by Immunoassay | LOINC | TRUE | ug/L | 0.899 | 0 |
| 40757478 | Albumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.898 | 613,550 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.898 | 0 |
| 3018097 | Albumin [Mass/time] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/(24.h) | 0.896 | 20,000 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.896 | 535,060 |
| 647466 | Prealbumin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.896 | 0 |
| 3033291 | Interleukin 6 [Mass/volume] in Body fluid | LOINC | TRUE | ng/L | 0.896 | 0 |
| 37169128 | Albumin mass concentration in CSF | SNOMED | TRUE |  | 0.893 | 0 |
| 3048467 | Beta-2-Microglobulin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.893 | 0 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.893 | 0 |
| 648835 | Beta-2-Microglobulin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.892 | 0 |
| 3016915 | Albumin [Mass/volume] in Peritoneal fluid --2 hours post peritoneal dialysis | LOINC | TRUE | g/L | 0.892 | 0 |
| 40758968 | Cryoglobulin.IgG.monoclonal [Presence] in Serum | LOINC | TRUE |  | 0.890 | 0 |
| 3008335 | Albumin [Mass/volume] in Peritoneal fluid --4 hours post peritoneal dialysis | LOINC | TRUE | g/L | 0.890 | 0 |
| 3002000 | Albumin [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.889 | 20,960 |
| 3042122 | Albumin [Mass/volume] in Pericardial fluid | LOINC | TRUE | g/L | 0.888 | 0 |
| 646542 | Albumin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 3022097 | Beta-2-Microglobulin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.888 | 0 |
| 40758970 | Cryoglobulin.IgM.monoclonal [Presence] in Serum | LOINC | TRUE |  | 0.887 | 0 |
| 3051409 | Alpha-1-Microglobulin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.886 | 0 |
| 3036328 | Cryoglobulin.IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 0 |
| 646532 | Cryoglobulin [Measurement] in Serum | LOINC | FALSE |  | 0.885 | 0 |
| 37169162 | Thyroglobulin mass concentration in plasma | SNOMED | TRUE |  | 0.884 | 0 |
| 3033268 | Albumin [Mass/time] in Urine collected for unspecified duration --supine | LOINC | TRUE |  | 0.884 | 0 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.884 | 0 |
| 37168109 | Thyroglobulin mass concentration in serum | SNOMED | TRUE |  | 0.883 | 0 |
| 3005166 | Alpha 1 globulin [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.883 | 55,930 |
| 3006919 | Alpha-2-Microglobulin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.883 | 0 |
| 1260115 | Albumin [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | g/L | 0.882 | 0 |
| 3020924 | Thyroxine binding globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.882 | 29,680 |
| 646802 | Beta-2-Microglobulin [Measurement] in Urine | LOINC | FALSE |  | 0.882 | 0 |
| 3025890 | Beta-2-Microglobulin [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.882 | 2,190 |
| 3002590 | Prealbumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.880 | 8,740 |
| 3028036 | Leucine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.880 | 0 |
| 3004093 | Isoleucine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.879 | 0 |
| 42529193 | Beta-2-Microglobulin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 0 |
| 3002331 | Protein [Mass/volume] in Peritoneal fluid | LOINC | TRUE | g/L | 0.878 | 101,760 |
| 3006031 | Cryoglobulin [Presence] in Serum by 4 hour cold incubation | LOINC | TRUE |  | 0.878 | 0 |
| 3034621 | Interleukin 12 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.877 | 3,110 |
| 36305571 | Albumin goal [Mass/volume] Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 3002459 | Albumin/Globulin [Mass Ratio] in Peritoneal fluid | LOINC | TRUE | 1 | 0.876 | 0 |
| 3034473 | Isoleucine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.876 | 0 |
| 40763957 | Albumin [Mass/volume] in Urine from Fetus | LOINC | TRUE | mg/L | 0.876 | 0 |
| 1616573 | Alpha-2-Macroglobulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.874 | 0 |
| 3029600 | Beta-2-Microglobulin [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.874 | 0 |
| 3019650 | Leucine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.873 | 0 |
| 3044155 | Interleukin 6 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.873 | 0 |
| 3044296 | Interleukin 1 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.872 | 0 |
| 3045699 | Interleukin 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.871 | 4,550 |
| 1616361 | Interleukin 16 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.870 | 0 |
| 3043349 | Beta-2-Microglobulin [Presence] in Urine | LOINC | TRUE |  | 0.869 | 0 |
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.869 | 1,860,420 |
| 3043798 | Albumin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 15,160 |
| 3043217 | Albumin [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.869 | 0 |
| 3041192 | Cryoglobulin.IgG [Mass/volume] in Serum by Cold incubation | LOINC | TRUE | g/L | 0.869 | 0 |
| 3017213 | Isoleucine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.868 | 0 |
| 3002952 | Albumin/Globulin [Mass Ratio] in Pleural fluid | LOINC | TRUE | 1 | 0.866 | 0 |
| 1617536 | Interleukin 22 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.865 | 0 |
| 3012584 | Beta 2 glycoprotein 1 [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.865 | 0 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.865 | 1,936,440 |
| 3005577 | Microalbumin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.864 | 448,440 |
| 3008512 | Albumin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.864 | 111,620 |
| 3030511 | Albumin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.863 | 0 |
| 3007424 | Albumin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.863 | 251,470 |
| 3019660 | Alloisoleucine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.863 | 5,430 |
| 3005719 | IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.862 | 2,866,830 |
| 3043499 | Albumin/Creatinine [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.862 | 0 |
| 3022077 | Beta globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.861 | 417,520 |
| 3025313 | Albumin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.861 | 529,700 |
| 3040509 | Prealbumin [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.861 | 0 |
| 3039522 | Prealbumin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.860 | 0 |
| 1988702 | Alpha-1-Microglobulin/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.859 | 0 |
| 3025547 | Thyroglobulin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.859 | 1,417,220 |
| 40763956 | Albumin [Mass/volume] in Serum or Plasma from Fetus | LOINC | TRUE | g/L | 0.859 | 5,520 |
| 36031650 | Thyroglobulin [Mass/volume] in Serum or Plasma by Immunoassay --post thyroglobulin antibody neutralization | LOINC | TRUE | ug/L | 0.859 | 0 |
| 37208769 | Globulin mass concentration in serum | SNOMED | TRUE |  | 0.858 | 0 |
| 3006009 | Leucine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.858 | 0 |
| 3002997 | Globulin [Mass/volume] in Peritoneal fluid | LOINC | TRUE | g/L | 0.855 | 0 |
| 3027970 | Globulin [Mass/volume] in Serum by calculation | LOINC | TRUE | g/L | 0.855 | 82,530,300 |
| 21491298 | L-leucyl-L-proline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.854 | 0 |
| 3025380 | Albumin [Mass/volume] in Synovial fluid | LOINC | TRUE | g/L | 0.853 | 1,219,680 |
| 3016991 | Thyroxine (T4) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.853 | 7,550,590 |
| 37159800 | Leucine molar concentration in serum | SNOMED | TRUE |  | 0.852 | 0 |
| 3000911 | Albumin/Globulin [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.852 | 0 |
| 3038887 | Thyroglobulin [Mass/volume] in Tissue fine needle aspirate | LOINC | TRUE | ug/L | 0.851 | 1,720 |
| 3019781 | Globulin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.850 | 9,140 |
| 3014487 | Leucine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.850 | 19,690 |
| 37173534 | Isoleucine molar concentration in serum | SNOMED | TRUE |  | 0.849 | 0 |
| 43055432 | Albumin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.848 | 49,490 |
| 3022011 | Globulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.846 | 70,590 |
| 3019473 | Protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.842 | 750,640 |
| 3003434 | Protein [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 0.838 | 140,500 |
| 3029791 | Prealbumin [Mass/volume] in Cord blood | LOINC | TRUE | mg/L | 0.838 | 0 |
| 3025180 | Gamma globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.835 | 401,930 |
| 3036634 | Albumin [Presence] in 24 hour Urine by Electrophoresis | LOINC | TRUE |  | 0.833 | 29,280 |
| 3030972 | Beta 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.830 | 99,000 |
| 3000187 | Globulin [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 0.828 | 0 |
| 3023942 | Albumin [Mass/volume] in Amniotic fluid | LOINC | TRUE | g/L | 0.823 | 0 |
| 3043176 | Beta globulin+Gamma globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.822 | 0 |
| 43055420 | Beta globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.822 | 49,490 |
| 3030947 | Beta 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.821 | 99,000 |
| 40479187 | Measurement of albumin in pleural fluid specimen | SNOMED | TRUE |  | 0.813 | 0 |
| 37170413 | Prealbumin molar concentration in serum | SNOMED | TRUE |  | 0.810 | 0 |
| 3044070 | Beta 2 globulin+Gamma globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.805 | 0 |
| 43055416 | Gamma globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.805 | 49,490 |
| 3005071 | Albumin/Protein.total in Body fluid by Electrophoresis | LOINC | TRUE | % | 0.798 | 6,330 |
| 3034826 | Albumin.glycated/Albumin.total in Serum or Plasma | LOINC | TRUE | % | 0.797 | 293,600 |
| 3024291 | Alpha 1 globulin [Presence] in Urine | LOINC | TRUE |  | 0.796 | 24,700 |
| 3003304 | Beta globulin/Protein.total in Body fluid by Electrophoresis | LOINC | TRUE | % | 0.794 | 196,090 |
| 43055434 | Albumin/Protein.total [Pure mass fraction] in Body fluid by Electrophoresis | LOINC | TRUE |  | 0.794 | 0 |
| 3025656 | Prealbumin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.791 | 5,070 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4021 | alb-o |  |  | 8369 | 2076 | 100% | name | 100 |  |  | A[1004] | POS 12%, NEG 88% |  |  |  | Qualitative test (also semi-quantitative) | Albumin [Presence] in Urine |
| 4022 | albumiini | % | % | 178 | 170 | 2% | name+unit+values | 0 | [13, 17, 19, 22, 26, 30, 42, 58, 63.8] |  |  |  |  |  |  |  | Albumin/Protein.total in Serum or Plasma |
| 4023 | albumiini | g/l | g/l | 9082 | 4675 | 86% | name+unit+values | 0 | [30, 33, 35, 36, 37, 38, 39.4, 41, 43] | AF[34,45] AM[34,45] | N[4335];A[1625];L[1817];H[20] |  |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma |
| 4024 | albumiini | mg/l | mg/l | 539 | 203 | 5% | name+unit+values | 0 | [3, 6, 9, 13, 23, 38, 58, 110, 413] | AF[0,] AM[0,] | N[40];A[7] |  |  |  |  |  | Albumin [Mass/volume] in Urine |
| 4025 | albumiini |  |  | 757 | 374 | 7% | name | 100 |  | AF[39,46] AM[39,46] | N[27];A[139] | BELOW 2% |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma |
| 4026 | as-alb | g/l | g/l | 1254 | 910 | 74% | name+unit+values | 1.2 | [4, 5.8, 7.2, 9.5, 13, 16, 18, 21, 23.8] |  | N[105] |  | As-Albumiini |  | Ascitic fluid |  | Albumin [Mass/volume] in Peritoneal fluid |
| 4027 | as-alb |  |  | 414 | 359 | 24% | name | 90.34 |  |  | N[48] | BELOW 66% | As-Albumiini |  | Ascitic fluid |  | Albumin [Mass/volume] in Peritoneal fluid |
| 4028 | cu-a1miglo | ug/min | ug/min | 1437 | 498 | 38% | name+unit+values | 0 | [9, 13, 17, 22, 28, 35, 45, 62, 90] | AF[0,7] AM[0,7] | N[12];A[1187];H[170] |  | cU-Alfa-1-mikroglobuliini |  | Collected urine |  | Alpha-1-microglobulin [Mass/time] in Urine |
| 4029 | cu-a1miglo |  |  | 2310 | 666 | 62% | name | 100 |  |  | N[12];A[231];H[28] | BELOW 11% | cU-Alfa-1-mikroglobuliini |  | Collected urine |  | Alpha-1-microglobulin [Mass/time] in Urine |
| 4030 | cu-alb | ug/min | ug/min | 7306 | 3815 | 52% | name+unit+values | 0 | [4, 6, 10, 17, 28, 48, 83, 161, 425] | AF[0,20] AM[0,20] | N[181];A[2522];H[1743] |  | cU-Albumiini |  | Collected urine |  | Albumin [Mass/time] in Urine |
| 4031 | cu-alb |  |  | 6833 | 3459 | 48% | name | 100 |  | AF[0,20] AM[0,20] | N[215];A[7] | BELOW 16% | cU-Albumiini |  | Collected urine |  | Albumin [Mass/time] in Urine |
| 4032 | du-alb | mg | mg/24h | 1272 | 650 | 70% | name+unit+values | 0 | [7, 10, 17, 35, 59, 108, 185, 416, 1311] | AF[0,29] AM[0,29] | N[62];A[686];H[43];HH[18] |  | dU-Albumiini |  | 24-hour urine |  | Albumin [Mass/time] in 24 hour Urine |
| 4033 | du-alb |  | mg/24h | 493 | 363 | 27% | name+unit+values | 84.18 | [9, 17, 44, 87, 133, 248, 369, 652, 1303] | AF[,30] AM[0,30] | N[40];A[45];H[16] | BELOW 52% | dU-Albumiini |  | 24-hour urine |  | Albumin [Mass/time] in 24 hour Urine |
| 4034 | globuliini | % | % | 151 | 148 | 19% | name+unit+values | 0 | [43, 60, 70, 74, 77, 80, 82, 84, 87] |  |  |  |  |  |  |  | Globulin/Protein.total in Serum or Plasma |
| 4035 | globuliini | mg/l | mg/l | 488 | 155 | 62% | name+unit+values | 0 | [18, 31, 49, 69, 96, 148, 223, 482, 943] |  |  |  |  |  |  |  | Globulin [Mass/volume] in Serum or Plasma |
| 4036 | globuliini |  |  | 143 | 59 | 18% | name | 100 |  |  |  |  |  |  |  |  | Globulin [Mass/volume] in Serum or Plasma |
| 4037 | li-alb | mg/l | mg/l | 3942 | 3628 | 88% | name+unit+values | 0 | [118, 145, 166, 188, 211, 241, 275, 330, 439] | AF[85,302] | N[636];A[693];L[16];H[109] |  | Li-Albumiini |  | Cerebrospinal fluid |  | Albumin [Mass/volume] in Cerebral spinal fluid |
| 4038 | li-alb |  |  | 522 | 486 | 12% | name+values | 34.1 | [0.142, 0.171, 0.203, 0.23, 0.267, 0.328, 0.433, 125, 238] | AF[90,290] AM[90,390] | A[98] | ABOVE 1% | Li-Albumiini |  | Cerebrospinal fluid |  | Albumin [Mass/volume] in Cerebral spinal fluid |
| 4039 | nu-alb | ug/min | ug/min | 1957 | 1277 | 52% | name+unit+values | 0 | [2, 3, 6, 10, 17, 28, 51, 96, 217] | AF[,20] AM[0,20] | N[41];A[735];H[168] |  |  | Albumiini | Night (morning) urine |  | Albumin [Mass/time] in Urine |
| 4040 | nu-alb |  |  | 1810 | 1224 | 48% | name | 100 |  | AF[0,20] AM[0,20] | N[57] | BELOW 21% |  | Albumiini | Night (morning) urine |  | Albumin [Mass/time] in Urine |
| 4041 | p-alb | g/l | g/l | 978643 | 190356 | 97% | name+unit+values | 0.01 | [25, 29, 32, 34, 36, 37, 38, 39.7, 41] | AF[36,45] AM[36,45] MF[37,51] MM[37,51] | N[155134];A[336626];L[114110];LL[17];H[3886] |  | P -Albumiini |  | Plasma |  | Albumin [Mass/volume] in Serum or Plasma |
| 4042 | p-alb |  |  | 27050 | 11631 | 3% | name | 100 |  | AF[36,45] AM[36,45] MM[36,48] | N[87];A[11048];L[10] |  | P -Albumiini |  | Plasma |  | Albumin [Mass/volume] in Serum or Plasma |
| 4043 | p-albumiini | g/l | g/l | 12207 | 5745 | 99% | name+unit+values | 0.01 | [27, 32, 34, 35, 37, 38, 39, 40, 41] | AF[36,45] AM[34,45] | N[781];A[4452];L[27] |  |  |  | Plasma |  | Albumin [Mass/volume] in Serum or Plasma |
| 4044 | p-albumiini |  |  | 114 | 100 | 1% | name | 92.98 |  | AF[34,45] AM[34,45] |  |  |  |  | Plasma |  | Albumin [Mass/volume] in Serum or Plasma |
| 4045 | p-il6 | ng/l | ng/l | 652 | 467 | 65% | name+unit+values | 0.31 | [3.1, 4.9, 7.9, 13, 19.8, 28.6, 48.6, 84.5, 197] |  | N[31];A[131];H[69] |  | P -Interleukiini 6 |  | Plasma |  | Interleukin 6 [Mass/volume] in Serum or Plasma |
| 4046 | p-il6 |  |  | 354 | 322 | 35% | name+values | 67.51 | [6.83, 9.64, 13.6, 18.8, 22.9, 28.9, 38, 51, 70.9] |  | N[32] | BELOW 63% | P -Interleukiini 6 |  | Plasma |  | Interleukin 6 [Mass/volume] in Serum or Plasma |
| 4047 | p-kryog-o |  |  | 421 | 371 | 100% | name | 100 |  |  | N[24] | POS 7%, NEG 91% | P -Kryoglobuliini (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Cryoglobulin [Presence] in Serum or Plasma |
| 4048 | p-prealb | g/l | g/l | 20603 | 11517 | 97% | name+unit+values | 0.22 | [0.09, 0.13, 0.16, 0.18, 0.2, 0.22, 0.24, 0.26, 0.3] | AF[0.23,0.37] AM[0.24,0.42] MF[0.18,0.39] | N[1057];A[8832];L[3182];LL[44];H[30] |  | P -Prealbumiini |  | Plasma |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4049 | p-prealb | mg/l | mg/l | 181 | 157 | 1% | name+unit+values | 0 | [76, 127, 170, 186, 200, 220, 231, 252, 284] | AF[170,350] AM[200,390] | A[29];L[34] |  | P -Prealbumiini |  | Plasma |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4050 | p-prealb |  |  | 456 | 381 | 2% | name | 100 |  | AF[0.23,0.37] AM[0.24,0.42] | A[86];L[25] | BELOW 27% | P -Prealbumiini |  | Plasma |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4051 | p-prealbumiini | g/l | g/l | 1856 | 1306 | 98% | name+unit+values | 0 | [0.1, 0.13, 0.16, 0.17, 0.19, 0.21, 0.22, 0.24, 0.26] | AF[0.23,0.37] | N[7];A[1343] |  |  |  | Plasma |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4052 | pf-alb | g/l | g/l | 449 | 392 | 89% | name+unit+values | 0.89 | [8.1, 10.6, 12.8, 14.8, 17.6, 20.1, 22.3, 24.1, 27] |  |  |  | Pf-Albumiini |  | Pleural fluid |  | Albumin [Mass/volume] in Pleural fluid |
| 4053 | prealb | g/l | g/l | 2003 | 1727 | 97% | name+unit+values | 0 | [0.11, 0.15, 0.18, 0.2, 0.22, 0.24, 0.26, 0.28, 0.31] | AF[0.1,0.4] AM[0.1,0.4] MF[0.1,0.4] MM[0.1,0.4] | N[1121];A[84];L[103];H[11] |  |  | Prealbumiini |  |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4054 | prealbumiini | g/l | g/l | 160 | 130 | 100% | name+unit+values | 0 | [0.12, 0.15, 0.18, 0.19, 0.21, 0.23, 0.25, 0.26, 0.3] | AF[0.18,0.39] | N[101] |  |  |  |  |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4055 | s-alb | g/l | g/l | 27699 | 19421 | 99% | name+unit+values | 0 | [34, 37, 38, 39, 40, 41, 42, 43, 45] | AF[36,45] AM[36,45] MF[36,48] | N[9358];A[1899];L[1954];H[597] |  | S -Albumiini |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 4056 | s-alb |  |  | 185 | 169 | 1% | name | 100 |  |  | N[7];A[19] |  | S -Albumiini |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 4057 | s-albumiini | g/l | g/l | 817 | 749 | 99% | name+unit+values | 0 | [38, 40, 41, 41, 42, 43, 44, 45, 46] | AF[36,47.6] AM[36,48] | N[673];A[81];L[16] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 4058 | s-b2miglo | mg/l | mg/l | 6171 | 3523 | 94% | name+unit+values | 0.02 | [1.6, 1.8, 2.1, 2.3, 2.6, 3, 3.5, 4.4, 6.5] | AF[0.8,2.2] AM[0.8,2.2] | N[528];A[2617];H[1005] |  | S -Beeta-2-mikroglobuliini |  | Serum |  | Beta 2 microglobulin [Mass/volume] in Serum or Plasma |
| 4059 | s-b2miglo |  |  | 425 | 264 | 6% | name+values | 48 | [1.5, 1.8, 2, 2.1, 2.3, 2.8, 3.1, 4.1, 6] | AF[0.8,2.2] AM[0.8,2.2] | A[165];H[17] |  | S -Beeta-2-mikroglobuliini |  | Serum |  | Beta 2 microglobulin [Mass/volume] in Serum or Plasma |
| 4060 | s-beeta-2-mikroglobuliini | mg/l | mg/l | 132 | 120 | 100% | name+unit+values | 0 | [1.7, 2, 2.2, 2.4, 2.6, 3, 3.5, 4.2, 6.7] |  | A[71] |  |  |  | Serum |  | Beta 2 microglobulin [Mass/volume] in Serum or Plasma |
| 4061 | s-isoleusiini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.039, 0.045, 0.048, 0.051, 0.055, 0.059, 0.064, 0.07, 0.081] | AF[0.03,0.1] AM[0.03,0.1] | N[249];L[8];H[10] |  |  |  | Serum |  | Isoleucine [Moles/volume] in Serum or Plasma |
| 4062 | s-kryog | g/l | g/l | 284 | 190 | 14% | name+unit+values | 38.03 | [0.03, 0.07, 0.1, 0.14, 0.25, 0.42, 0.75, 1.1, 2.9] |  | N[49] |  | S -Kryoglobuliini |  | Serum |  | Cryoglobulin [Mass/volume] in Serum |
| 4063 | s-kryog |  |  | 1797 | 1593 | 86% | name | 100 |  |  | N[438] | NEG 95% | S -Kryoglobuliini |  | Serum |  | Cryoglobulin [Presence] in Serum |
| 4064 | s-kryog-o |  |  | 1690 | 1550 | 100% | name | 100 |  | AF[0,0] | N[114];A[17] | POS 2%, NEG 93% | S -Kryoglobuliini (kval) |  | Serum | Qualitative test (also semi-quantitative) | Cryoglobulin [Presence] in Serum |
| 4065 | s-leusiini | mmol/l | mmol/l | 266 | 244 | 100% | name+unit+values | 0 | [0.095, 0.104, 0.109, 0.114, 0.12, 0.128, 0.136, 0.145, 0.167] | AF[0.07,0.18] AM[0.07,0.18] | N[255] |  |  |  | Serum |  | Leucine [Moles/volume] in Serum or Plasma |
| 4066 | s-prealb | g/l | g/l | 38178 | 14810 | 46% | name+unit+values | 0 | [0.09, 0.12, 0.16, 0.18, 0.2, 0.22, 0.24, 0.26, 0.29] | AF[0.2,0.4] AM[0.2,0.4] MF[0.23,0.37] MM[0.24,0.42] | N[3999];A[18369];L[356];H[6] |  | S -Prealbumiini |  | Serum |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4067 | s-prealb | mg/l | mg/l | 41223 | 17176 | 50% | name+unit+values | 0 | [120, 155, 182, 203, 222, 239, 258, 279, 310] | AF[170,350] AM[200,390] MF[170,350] MM[200,390] | N[11483];A[6615];L[5698];H[448] |  | S -Prealbumiini |  | Serum |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4068 | s-prealb |  |  | 3819 | 2209 | 5% | name | 100 |  | AF[170,350] AM[200,390] MF[0.23,0.37] | N[106];A[1196];L[2136] | BELOW 84% | S -Prealbumiini |  | Serum |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4069 | s-prealbumiini | g/l | g/l | 597 | 463 | 48% | name+unit+values | 0 | [0.12, 0.15, 0.17, 0.19, 0.21, 0.23, 0.24, 0.26, 0.29] |  | N[67];A[258];L[23] |  |  |  | Serum |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4070 | s-prealbumiini | mg/l | mg/l | 593 | 314 | 48% | name+unit+values | 0 | [116, 143, 162, 184, 200, 216, 234, 253, 295] |  | A[240] |  |  |  | Serum |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4071 | s-tygl | ug/l | ug/l | 9453 | 1812 | 48% | name+unit+values | 2.59 | [0.3, 0.4, 0.7, 1.1, 1.9, 3.4, 7.2, 18, 75.7] | AF[0,55] AM[0,55] MF[,55] | N[2373];A[793];L[82];H[348] |  | S -Tyreoglobuliini |  | Serum |  | Thyroglobulin [Mass/volume] in Serum or Plasma |
| 4072 | s-tygl |  |  | 10238 | 1923 | 52% | name+values | 97.53 | [0.2, 0.3, 0.4, 0.6, 1.4, 2.3, 4.6, 13.4, 45.4] | AF[0,55] AM[0,55] | N[3069];A[140];L[19];H[13] | ABOVE <1%, BELOW 92% | S -Tyreoglobuliini |  | Serum |  | Thyroglobulin [Mass/volume] in Serum or Plasma |
| 4073 | s-tyreoglobuliini | ug/l | ug/l | 341 | 161 | 45% | name+unit+values | 0.59 | [0.1, 0.2, 0.4, 0.7, 1.1, 2, 6, 14, 48.7] | AF[,111] | N[12];A[53] |  |  |  | Serum |  | Thyroglobulin [Mass/volume] in Serum or Plasma |
| 4074 | s-tyreoglobuliini |  |  | 418 | 177 | 55% | name | 100 |  | AF[,111] | N[38];A[28] | BELOW 63% |  |  | Serum |  | Thyroglobulin [Mass/volume] in Serum or Plasma |
| 4075 | tyreoglobuliini | ug/l | ug/l | 101 | 28 | 40% | name+unit | 0 |  |  |  |  |  |  |  |  | Thyroglobulin [Mass/volume] in Serum or Plasma |
| 4076 | tyreoglobuliini |  |  | 150 | 49 | 60% | name | 100 |  |  |  | BELOW 83% |  |  |  |  | Thyroglobulin [Mass/volume] in Serum or Plasma |
| 4077 | u-a1miglo | mg/l | mg/l | 1822 | 688 | 76% | name+unit+values | 0.49 | [6.9, 9.1, 11.4, 14.7, 18.9, 25.2, 33.6, 45.5, 69.8] | AF[0,8] AM[0,8] | N[57];A[114];H[270] |  | U -Alfa-1-mikroglobuliini, kertavirtsa |  | Urine |  | Alpha-1-microglobulin [Mass/volume] in Urine |
| 4078 | u-a1miglo |  |  | 587 | 314 | 24% | name | 100 |  |  | N[69] | BELOW 72% | U -Alfa-1-mikroglobuliini, kertavirtsa |  | Urine |  | Alpha-1-microglobulin [Mass/volume] in Urine |
| 4079 | u-alb | mg/l | mg/l | 333366 | 104603 | 65% | name+unit+values | 0.23 | [3.4, 5, 6, 8, 12, 19.7, 36.6, 84, 276] | AF[0,25] AM[0,25] MF[0,25] MM[0,25] | N[46372];A[50064];H[38978] |  | U -Albumiini |  | Urine |  | Albumin [Mass/volume] in Urine |
| 4080 | u-alb |  |  | 178361 | 80898 | 35% | name | 100 |  | AF[0,25] AM[0,25] MF[0,25] MM[0,25] | N[41951];A[572];AA[11];H[25] | NEG <1%, ABOVE <1%, BELOW 97% | U -Albumiini |  | Urine |  | Albumin [Mass/volume] in Urine |
| 4081 | u-albumiini | mg/l | mg/l | 28827 | 17423 | 64% | name+unit+values | 0 | [4, 5, 6, 9, 12, 19, 32, 67, 199.5] | AF[0,25] AM[0,25] | N[8092];A[2713];H[1627] |  |  |  | Urine |  | Albumin [Mass/volume] in Urine |
| 4082 | u-albumiini |  |  | 16275 | 12214 | 36% | name | 100 |  | AF[0,25] AM[0,25] | N[5091] | ABOVE <1%, BELOW 98% |  |  | Urine |  | Albumin [Mass/volume] in Urine |
| 4083 | u-b2miglo | mg/l | mg/l | 158 | 105 | 90% | name+unit+values | 0 | [0.04, 0.08, 0.13, 0.27, 0.49, 1.46, 6.9, 26.36, 53.72] |  | N[13];A[89] |  | U -Beeta-2-mikroglobuliini |  | Urine |  | Beta 2 microglobulin [Mass/volume] in Urine |

