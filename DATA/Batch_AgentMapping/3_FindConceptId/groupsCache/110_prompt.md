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
Here is group 110.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 36203821 | Streptococcus pneumoniae Danish serotype 1 IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 63,060 |
| 36204016 | Streptococcus pneumoniae Danish serotype 2 IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 17,700 |
| 36204286 | Streptococcus pneumoniae Danish serotype 5 IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 34,490 |
| 36204278 | Streptococcus pneumoniae Danish serotype 11A IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 293,150 |
| 3042065 | Streptococcus pneumoniae Danish serotype 15B IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 17,690 |
| 36204187 | Streptococcus pneumoniae Danish serotype 4 IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 65,120 |
| 36204178 | Streptococcus pneumoniae Danish serotype 10A IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 288,300 |
| 36204022 | Streptococcus pneumoniae Danish serotype 20A IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 17,900 |
| 36203231 | Streptococcus pneumoniae Danish serotype 12F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 62,290 |
| 36203922 | Streptococcus pneumoniae Danish serotype 14 IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 64,750 |
| 36204005 | Streptococcus pneumoniae Danish serotype 19F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 65,180 |
| 36204094 | Streptococcus pneumoniae Danish serotype 23F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 64,960 |
| 36203990 | Streptococcus pneumoniae Danish serotype 17F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 17,660 |
| 3000899 | Streptococcus pneumoniae Danish serotype 7F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 63,760 |
| 3038232 | Streptococcus pneumoniae Danish serotype 33F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 17,700 |
| 3006665 | Streptococcus pneumoniae Danish serotype 18C IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 65,290 |
| 36204351 | Streptococcus pneumoniae Danish serotype 8 IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 62,200 |
| 3005260 | Streptococcus pneumoniae Danish serotype 9V IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 63,340 |
| 3005665 | Streptococcus pneumoniae Danish serotype 6B IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 64,670 |
| 36204292 | Streptococcus pneumoniae Danish serotype 6A IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.984 | 1,460 |
| 36204373 | Streptococcus pneumoniae Danish serotype 9N IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.977 | 62,030 |
| 36204179 | Streptococcus pneumoniae Danish serotype 10A IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.975 | 10,900 |
| 36203923 | Streptococcus pneumoniae Danish serotype 14 IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.975 | 23,340 |
| 3041896 | Streptococcus pneumoniae Danish serotype 7F IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.974 | 22,420 |
| 36204023 | Streptococcus pneumoniae Danish serotype 20A IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.974 | 10,770 |
| 36203991 | Streptococcus pneumoniae Danish serotype 17F IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.973 | 10,900 |
| 3041754 | Streptococcus pneumoniae Danish serotype 9V IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.973 | 22,090 |
| 36204279 | Streptococcus pneumoniae Danish serotype 11A IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.972 | 10,770 |
| 3038550 | Streptococcus pneumoniae Danish serotype 6B IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.972 | 22,320 |
| 36204188 | Streptococcus pneumoniae Danish serotype 4 IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.971 | 22,230 |
| 36203909 | Streptococcus pneumoniae Danish serotype 12F IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.971 | 21,580 |
| 36204285 | Streptococcus pneumoniae Danish serotype 5 IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.971 | 11,430 |
| 36203822 | Streptococcus pneumoniae Danish serotype 1 IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.970 | 22,440 |
| 3039571 | Streptococcus pneumoniae Danish serotype 18C IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.970 | 22,520 |
| 36204002 | Streptococcus pneumoniae Danish serotype 19F IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.970 | 22,450 |
| 36204015 | Streptococcus pneumoniae Danish serotype 2 IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.969 | 10,900 |
| 3000712 | Streptococcus pneumoniae Danish serotype 9V IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 0 |
| 36204091 | Streptococcus pneumoniae Danish serotype 23F IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.969 | 23,040 |
| 3050060 | Streptococcus pneumoniae Danish serotype 33F IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.969 | 10,930 |
| 36204352 | Streptococcus pneumoniae Danish serotype 8 IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.969 | 21,920 |
| 36203924 | Streptococcus pneumoniae Danish serotype 14 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.968 | 0 |
| 36204003 | Streptococcus pneumoniae Danish serotype 19F IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.968 | 0 |
| 3049388 | Streptococcus pneumoniae Danish serotype 15B IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.968 | 10,920 |
| 36204189 | Streptococcus pneumoniae Danish serotype 4 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.966 | 0 |
| 3018048 | Streptococcus pneumoniae Danish serotype 7F IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 0 |
| 36203229 | Streptococcus pneumoniae Danish serotype 12F IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.964 | 0 |
| 36203891 | Streptococcus pneumoniae Danish serotype 1 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.963 | 0 |
| 36204092 | Streptococcus pneumoniae Danish serotype 23F IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.963 | 0 |
| 3024832 | Streptococcus pneumoniae Danish serotype 18C IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 0 |
| 3032017 | Streptococcus pneumoniae Danish serotype 19B IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.963 | 0 |
| 36204185 | Streptococcus pneumoniae Danish serotype 4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.962 | 11,150 |
| 3005264 | Streptococcus pneumoniae Danish serotype 6B IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.961 | 0 |
| 3026908 | Streptococcus pneumoniae Danish serotype 18C Ab [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.960 | 11,140 |
| 36203997 | Streptococcus pneumoniae Danish serotype 18F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.958 | 0 |
| 36204353 | Streptococcus pneumoniae Danish serotype 8 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.958 | 0 |
| 36204294 | Streptococcus pneumoniae Danish serotype 6A IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.957 | 0 |
| 36204110 | Streptococcus pneumoniae Danish serotype 3 IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.957 | 63,210 |
| 3044549 | Streptococcus pneumoniae Danish serotype 19A IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.957 | 46,020 |
| 36204029 | Streptococcus pneumoniae Danish serotype 22F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.957 | 17,890 |
| 3045758 | Streptococcus pneumoniae Danish serotype 6B Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.956 | 2,010 |
| 36204001 | Streptococcus pneumoniae Danish serotype 19F Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.956 | 13,400 |
| 3026606 | Streptococcus pneumoniae Danish serotype 7F Ab [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.956 | 7,690 |
| 36204090 | Streptococcus pneumoniae Danish serotype 23F Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.956 | 10,800 |
| 36203819 | Streptococcus pneumoniae Danish serotype 1 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.952 | 9,680 |
| 36204350 | Streptococcus pneumoniae Danish serotype 8 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.952 | 9,430 |
| 36203920 | Streptococcus pneumoniae Danish serotype 14 Ab [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.951 | 11,390 |
| 36203906 | Streptococcus pneumoniae Danish serotype 12F Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.950 | 9,430 |
| 648075 | Streptococcus pneumoniae Danish serotype 9V IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.950 | 0 |
| 645976 | Streptococcus pneumoniae Danish serotype 14 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.949 | 0 |
| 646031 | Streptococcus pneumoniae Danish serotype 19F IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.948 | 0 |
| 36203964 | Streptococcus pneumoniae Danish serotype 6A+6B IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 36204370 | Streptococcus pneumoniae Danish serotype 9N IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.947 | 21,990 |
| 649584 | Streptococcus pneumoniae Danish serotype 4 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.946 | 0 |
| 646760 | Streptococcus pneumoniae Danish serotype 7F IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.944 | 0 |
| 646420 | Streptococcus pneumoniae Danish serotype 6B IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.943 | 0 |
| 36204371 | Streptococcus pneumoniae Danish serotype 9N IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.943 | 0 |
| 649541 | Streptococcus pneumoniae Danish serotype 12F IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.942 | 0 |
| 36204293 | Streptococcus pneumoniae Danish serotype 6A IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.942 | 0 |
| 649217 | Streptococcus pneumoniae Danish serotype 18C IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.941 | 0 |
| 648147 | Streptococcus pneumoniae Danish serotype 8 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.940 | 0 |
| 3025980 | Streptococcus pneumoniae Danish serotype 7F IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 36203925 | Streptococcus pneumoniae Danish serotype 14 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.938 | 0 |
| 36203998 | Streptococcus pneumoniae Danish serotype 18F IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.934 | 0 |
| 3021098 | Streptococcus pneumoniae Danish serotype 18C IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.934 | 0 |
| 3023238 | Streptococcus pneumoniae Danish serotype 7F Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.931 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4960 | s-stpn1 | mg/l | mg/l | 468 | 332 | 59% | name+unit+values | 0 | [0.056, 0.098, 0.18, 0.33, 0.47, 0.74, 1.2, 2.4, 6.1] |  | N[127] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 1 IgG Ab [Mass/volume] in Serum |
| 4961 | s-stpn1 |  |  | 321 | 226 | 41% | name+values | 69.78 | [0.039, 0.075, 0.17, 0.26, 0.42, 0.82, 1.2, 2.3, 6.2] |  | N[36] | ABOVE 6%, BELOW 57% |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 1 IgG Ab [Mass/volume] in Serum |
| 4962 | s-stpn10a | ug/mlgmc | ug/mlgmc | 110 | 52 | 47% | name+unit | 0 |  |  | N[47] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 10A IgG Ab [Mass/volume] in Serum |
| 4963 | s-stpn11a | ug/mlgmc | ug/mlgmc | 124 | 59 | 54% | name+unit | 0 |  |  | N[57] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 11A IgG Ab [Mass/volume] in Serum |
| 4964 | s-stpn12f |  |  | 149 | 101 | 63% | name | 88.59 |  |  | N[24] | BELOW 85% |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 12F IgG Ab [Mass/volume] in Serum |
| 4965 | s-stpn14 | mg/l | mg/l | 447 | 313 | 58% | name+unit+values | 0 | [0.18, 0.32, 0.65, 1.1, 1.7, 2.7, 3.9, 5.8, 12] |  | N[112] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 14 IgG Ab [Mass/volume] in Serum |
| 4966 | s-stpn14 |  |  | 323 | 223 | 42% | name | 74.92 |  |  | N[51] | ABOVE 20%, BELOW 54% |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 14 IgG Ab [Mass/volume] in Serum |
| 4967 | s-stpn15b | ug/mlgmc | ug/mlgmc | 105 | 52 | 45% | name+unit | 0 |  |  | N[44] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 15B IgG Ab [Mass/volume] in Serum |
| 4968 | s-stpn17f | ug/mlgmc | ug/mlgmc | 114 | 55 | 50% | name+unit | 0 |  |  | N[53] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 17F IgG Ab [Mass/volume] in Serum |
| 4969 | s-stpn18c | mg/l | mg/l | 547 | 363 | 71% | name+unit+values | 0 | [0.054, 0.11, 0.22, 0.37, 0.6, 0.86, 1.5, 3, 7] |  | N[148] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 18C IgG Ab [Mass/volume] in Serum |
| 4970 | s-stpn18c |  |  | 223 | 148 | 29% | name+values | 50.22 | [0.038, 0.078, 0.14, 0.22, 0.5, 0.67, 1.3, 2.4, 4.6] |  | N[15] | ABOVE 7%, BELOW 43% |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 18C IgG Ab [Mass/volume] in Serum |
| 4971 | s-stpn19f | mg/l | mg/l | 506 | 340 | 66% | name+unit+values | 0 | [0.1, 0.17, 0.27, 0.52, 0.85, 1.3, 2.6, 4.5, 9.5] |  | N[128] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 19F IgG Ab [Mass/volume] in Serum |
| 4972 | s-stpn19f |  |  | 264 | 180 | 34% | name+values | 63.64 | [0.078, 0.13, 0.19, 0.33, 0.7, 1.3, 2.6, 4, 5.8] |  | N[35] | ABOVE 10%, BELOW 51% |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 19F IgG Ab [Mass/volume] in Serum |
| 4973 | s-stpn2 | ug/mlgmc | ug/mlgmc | 106 | 50 | 45% | name+unit | 0 |  |  | N[52] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 2 IgG Ab [Mass/volume] in Serum |
| 4974 | s-stpn20a | ug/mlgmc | ug/mlgmc | 122 | 58 | 92% | name+unit | 0 |  |  | N[58] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 20A IgG Ab [Mass/volume] in Serum |
| 4975 | s-stpn23f | mg/l | mg/l | 526 | 348 | 68% | name+unit+values | 0 | [0.046, 0.1, 0.19, 0.36, 0.53, 0.91, 1.6, 2.9, 8.7] |  | N[140] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 23F IgG Ab [Mass/volume] in Serum |
| 4976 | s-stpn23f |  |  | 244 | 165 | 32% | name+values | 59.43 | [0.037, 0.086, 0.17, 0.33, 0.57, 0.84, 1.3, 2.1, 4.4] |  | N[23] | ABOVE 10%, BELOW 48% |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 23F IgG Ab [Mass/volume] in Serum |
| 4977 | s-stpn33f | ug/mlgmc | ug/mlgmc | 113 | 55 | 50% | name+unit | 0 |  |  | N[54] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 33F IgG Ab [Mass/volume] in Serum |
| 4978 | s-stpn4 | mg/l | mg/l | 440 | 307 | 57% | name+unit+values | 0 | [0.055, 0.087, 0.14, 0.21, 0.3, 0.52, 0.83, 1.6, 3.2] |  | N[123] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 4 IgG Ab [Mass/volume] in Serum |
| 4979 | s-stpn4 |  |  | 330 | 233 | 43% | name+values | 72.73 | [0.05, 0.088, 0.13, 0.18, 0.26, 0.4, 0.52, 1.4, 2.2] |  | N[40] | ABOVE 3%, BELOW 68% |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 4 IgG Ab [Mass/volume] in Serum |
| 4980 | s-stpn5 | mg/l | mg/l | 404 | 297 | 52% | name+unit+values | 0 | [0.077, 0.13, 0.22, 0.34, 0.49, 0.81, 1.3, 2.4, 5] |  | N[117] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 5 IgG Ab [Mass/volume] in Serum |
| 4981 | s-stpn5 |  |  | 368 | 255 | 48% | name | 81.52 |  |  | N[46] | ABOVE 5%, BELOW 76% |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 5 IgG Ab [Mass/volume] in Serum |
| 4982 | s-stpn6b | mg/l | mg/l | 480 | 328 | 62% | name+unit+values | 0 | [0.04, 0.068, 0.12, 0.22, 0.4, 0.69, 1.3, 2.4, 5.6] |  | N[125] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 6B IgG Ab [Mass/volume] in Serum |
| 4983 | s-stpn6b |  |  | 290 | 198 | 38% | name+values | 66.21 | [0.038, 0.048, 0.083, 0.2, 0.33, 0.49, 0.87, 1.7, 3.5] |  | N[38] | ABOVE 8%, BELOW 57% |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 6B IgG Ab [Mass/volume] in Serum |
| 4984 | s-stpn7f | mg/l | mg/l | 542 | 355 | 70% | name+unit+values | 0 | [0.071, 0.15, 0.26, 0.48, 0.7, 1.2, 1.9, 2.8, 5.1] |  | N[140] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 7F IgG Ab [Mass/volume] in Serum |
| 4985 | s-stpn7f |  |  | 230 | 148 | 30% | name+values | 49.13 | [0.069, 0.15, 0.22, 0.32, 0.62, 1, 1.8, 3.6, 5.5] |  | N[23] | ABOVE 6%, BELOW 42% |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 7F IgG Ab [Mass/volume] in Serum |
| 4986 | s-stpn8 | ug/mlgmc | ug/mlgmc | 113 | 56 | 48% | name+unit | 0 |  |  | N[52] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 8 IgG Ab [Mass/volume] in Serum |
| 4987 | s-stpn9v | mg/l | mg/l | 485 | 331 | 63% | name+unit+values | 0 | [0.038, 0.072, 0.11, 0.18, 0.26, 0.41, 0.65, 1.4, 3.4] |  | N[133] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 9V IgG Ab [Mass/volume] in Serum |
| 4988 | s-stpn9v |  |  | 285 | 193 | 37% | name+values | 63.51 | [0.035, 0.064, 0.12, 0.2, 0.35, 0.62, 1.1, 2.6, 4.2] |  | N[30] | ABOVE 3%, BELOW 59% |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 9V IgG Ab [Mass/volume] in Serum |

