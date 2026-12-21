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
Here is group 95.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 483,290 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 3005719 | IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,866,830 |
| 3007368 | IgG [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 1.000 | 25,880 |
| 3014326 | Insulin-like growth factor-I [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 17,620 |
| 43533584 | Insulin-like growth factor-I [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 156,640 |
| 3027300 | Silver Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 214,120 |
| 3019083 | Insulin-like growth factor [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.978 | 3,940 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3021886 | Globulin [Mass/volume] in Serum | LOINC | TRUE | g/L | 0.958 | 12,450,240 |
| 648276 | Silver Birch IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.954 | 0 |
| 40759832 | Dog dander+Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 3010568 | Globulin [Mass/volume] in Plasma | LOINC | TRUE | g/L | 0.944 | 5,787,200 |
| 36304449 | IgA, IgA1 and IgA2 panel - Serum or Plasma | LOINC | TRUE |  | 0.938 | 0 |
| 3013273 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.935 | 397,450 |
| 3023465 | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.933 | 2,355,980 |
| 40765809 | Dog dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.932 | 0 |
| 46234774 | IgG [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.930 | 0 |
| 3052427 | Insulin-like growth factor-I [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.929 | 4,600 |
| 3034683 | White Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.928 | 33,280 |
| 3035624 | Silver Birch IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 42,560 |
| 3027065 | Silver Birch IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 1091804 | Beta globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.924 | 0 |
| 40759369 | Dog dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.923 | 0 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 143,900 |
| 40763989 | Silver Birch IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.917 | 487,440 |
| 40764094 | Dog dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.915 | 0 |
| 3006706 | IgM [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.908 | 1,390 |
| 42528737 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.907 | 0 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 3011007 | Insulin-like growth factor-II [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.904 | 42,820 |
| 46235426 | IgG [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.903 | 0 |
| 3005199 | Silver Birch recombinant (rBet v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 0 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 554,860 |
| 3000214 | Silver Birch recombinant (rBet v) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 2,700 |
| 3008278 | IgA [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.894 | 2,310 |
| 37169927 | IgG mass concentration in CSF | SNOMED | TRUE |  | 0.894 | 0 |
| 3000568 | House dust AP IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 42528750 | Silver Birch recombinant (rBet v) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.892 | 0 |
| 1989008 | Silver Birch IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.891 | 0 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 529,850 |
| 1988791 | Gamma globulin [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.887 | 0 |
| 3005184 | Globulin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.886 | 0 |
| 44816755 | IgG.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.886 | 2,280 |
| 3018469 | Dog Fennel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 38,270 |
| 21493175 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.886 | 0 |
| 649237 | Dog IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.886 | 0 |
| 3008136 | Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 97,180 |
| 36031523 | Indoor respiratory allergen IgE panel - Serum | LOINC | TRUE |  | 0.883 | 0 |
| 647581 | Insulin-like growth factor-I [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.881 | 0 |
| 40771922 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by based on 1.73 sq M | LOINC | TRUE | mL/min | 0.881 | 407,178,970 |
| 36303746 | Microscopic observation [Identifier] in Bone marrow by Giemsa stain | LOINC | TRUE |  | 0.881 | 0 |
| 3048248 | Gamma 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.880 | 0 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.879 | 31,430 |
| 3028026 | IgM [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.878 | 2,325,670 |
| 3007798 | IgG/Albumin [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.878 | 28,440 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 8,190 |
| 3012099 | American house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 5,030 |
| 3033284 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.875 | 0 |
| 3007361 | Insulin-like growth factor-I [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 44816754 | IgG.kappa [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.873 | 2,450 |
| 3008790 | European house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.871 | 4,990 |
| 3014146 | American house dust mite IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 0 |
| 3036900 | European house dust mite IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 10,340 |
| 3038463 | Food Allergen Mix 74 (Herring+Cod+Plaice+Mackerel) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 0 |
| 3022785 | House dust Hollister Stier IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 20,030 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.865 | 1,936,440 |
| 3034046 | IgD [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.864 | 0 |
| 3007922 | Insulin-like growth factor-I [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.861 | 447,590 |
| 3014837 | Microscopic observation [Identifier] in Bone marrow by Wright Giemsa stain | LOINC | TRUE |  | 0.861 | 46,710 |
| 37208769 | Globulin mass concentration in serum | SNOMED | TRUE |  | 0.858 | 0 |
| 3007164 | IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.856 | 4,188,400 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 0.856 | 185,449,030 |
| 3015390 | IgG [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.855 | 10,800 |
| 3022852 | IgG/Protein.total in Cerebral spinal fluid | LOINC | TRUE | % | 0.855 | 0 |
| 3027970 | Globulin [Mass/volume] in Serum by calculation | LOINC | TRUE | g/L | 0.855 | 82,530,300 |
| 3043414 | Insulin-like growth factor binding protein 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.854 | 0 |
| 40760155 | Phadiatop inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 42870315 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 3047387 | IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.854 | 485,610 |
| 3022932 | Gamma globulin [Mass/volume] in Cerebral spinal fluid by Electrophoresis | LOINC | TRUE | mg/L | 0.853 | 1,460 |
| 40764999 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.853 | 12,293,620 |
| 3030104 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (Schwartz)/1.73 sq M | LOINC | TRUE | mL/min | 0.853 | 300,519,620 |
| 3020192 | Gamma globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.851 | 163,820 |
| 3019781 | Globulin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.850 | 9,140 |
| 3004817 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 3030225 | Food Allergen Mix 26 (Peanut+Cow milk+Egg white+Mustard) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 42868413 | Food Allergen Mix fx73 (Beef+Chicken+Pork) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 42870314 | Inhalant Allergen Mix 6 (Alternaria tenuis+Mugwort+Silver birch+Cladosporium herbarum+Timothy grass) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 36660257 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.847 | 5,620,990 |
| 3022011 | Globulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.846 | 70,590 |
| 3045431 | Immune complex.IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.845 | 0 |
| 1259904 | Immunoglobulins and heavy-light chain panel - Serum or Plasma | LOINC | TRUE |  | 0.840 | 0 |
| 44816894 | Food Allergen Mix 7A (Peanut+Cow milk+Egg white+Soybean+Wheat+Rice) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.840 | 0 |
| 43533736 | Food Allergen Mix 18 (Peanut+Soybean+Peas) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 3030714 | Food Allergen Mix 27 (Hazelnut+Codfish+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 42870312 | Inhalant Allergen Mix 8 (Mugwort+Common silver birch+Cat dander+C herbarum+Dermatophagoides pteronyssinus+Dog dander+Timothy grass+Rye) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 0 |
| 40760874 | Microscopic exam [Interpretation] of Bone marrow by Cytology | LOINC | TRUE |  | 0.836 | 2,770 |
| 648592 | Complement C3+C4+ C1q Ab.IgG panel - Serum or Plasma | LOINC | FALSE |  | 0.826 | 0 |
| 42868537 | Multiple inhalant allergen IgE Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.826 | 0 |
| 1091931 | Rheumatoid Factor IgM and IgA antibody panel - Serum or Plasma | LOINC | TRUE |  | 0.825 | 0 |
| 1092321 | Egg White IgE Panel - Serum | LOINC | TRUE |  | 0.824 | 0 |
| 1091483 | SP100 and GP210 Ab.IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 40758524 | Phospholipid IgA and IgG and IgM panel - Serum | LOINC | TRUE |  | 0.823 | 7,260 |
| 3025246 | Cytomegalovirus IgG and IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 36659953 | Connective tissue autoimmune IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.820 | 0 |
| 3028005 | Isocyanate IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.819 | 0 |
| 40766216 | Nut allergen panel - Serum | LOINC | TRUE |  | 0.815 | 0 |
| 46236305 | HLA class I and II IgG panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.812 | 0 |
| 21493421 | Microscopic observation [Identifier] in Bone marrow by Toluidine blue O stain | LOINC | TRUE |  | 0.811 | 0 |
| 3041250 | Core respiratory allergens panel - Serum | LOINC | TRUE |  | 0.810 | 0 |
| 44816671 | Immunoglobulin light chains and heavy chains panel - Serum or Plasma | LOINC | TRUE |  | 0.806 | 0 |
| 36304954 | Microscopic observation [Identifier] in Bone marrow by Gram stain | LOINC | TRUE |  | 0.801 | 0 |
| 3011668 | Microscopic observation [Identifier] in Bone marrow by Myeloperoxidase stain | LOINC | TRUE |  | 0.799 | 2,850 |
| 1469657 | Peanut components allergen IgE panel - Serum by Immunoassay | LOINC | TRUE |  | 0.796 | 0 |
| 44816886 | Osteocalcin [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 0.796 | 0 |
| 3051274 | Microscopic observation [Identifier] in Bone marrow by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.791 | 0 |
| 1091832 | Egg Comprehensive IgE Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3018543 | Iron.microscopic observation [Identifier] in Bone marrow by Potassium ferrocyanide stain | LOINC | TRUE |  | 0.786 | 13,090 |
| 37473904 | Insulin-like growth factor 1 mass concentration in serum | SNOMED | FALSE |  | 0.781 | 0 |
| 36303378 | Microscopic observation [Identifier] in Bone marrow by Acid fast stain | LOINC | TRUE |  | 0.777 | 0 |
| 21493420 | Microscopic observation [Identifier] in Bone marrow by Acetate esterase stain | LOINC | TRUE |  | 0.769 | 0 |
| 3050426 | Respiratory allergen panel, US - Southern Florida - Serum | LOINC | TRUE |  | 0.761 | 0 |
| 42742316 | IGH@ (Immunoglobulin heavy chain locus) (eg, leukemia and lymphoma, B-cell), variable region somatic mutation analysis | CPT4 | TRUE |  | 0.663 | 48,980 |
| 21492166 | IGH gene rearrangements [Interpretation] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.662 | 0 |
| 3049502 | IgVH gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.634 | 4,070 |
| 21492146 | BCL6 gene rearrangements [Interpretation] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.630 | 0 |
| 21492159 | IGH gene rearrangements [Presence] in Blood or Tissue by FISH | LOINC | TRUE |  | 0.627 | 2,410 |
| 44806082 | Immunoglobulin heavy chain gene study | SNOMED | TRUE |  | 0.616 | 0 |
| 3040037 | Lymphocyte proliferation [Interpretation] in Blood | LOINC | TRUE |  | 0.610 | 1,210 |
| 21493692 | B-cell CD27 and IgD subsets [Interpretation] in Blood Narrative | LOINC | TRUE |  | 0.610 | 0 |
| 3010795 | Immunoglobulin light chains [Interpretation] in Urine | LOINC | TRUE |  | 0.609 | 3,360 |
| 44806439 | Immunoglobulin heavy chain locus mutation screening test | SNOMED | TRUE |  | 0.605 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4339 | b-igshm |  |  | 166 | 149 | 100% | name | 100 |  |  | N[65] |  |  |  | Blood |  | IGHV gene somatic hypermutation [Interpretation] in Blood |
| 4340 | bm-mgg |  |  | 314 | 81 | 100% | name | 100 |  |  | N[21] |  |  |  | Bone marrow |  | Microscopic observation [Interpretation] in Bone marrow by Giemsa stain |
| 4341 | globul | mg/l | mg/l | 113 | 31 | 81% | name+unit | 0 |  |  |  |  |  |  |  |  | Globulin [Mass/volume] in Serum or Plasma |
| 4342 | iga+g+m |  |  | 132 | 130 | 100% | name | 100 |  |  |  |  |  |  |  |  | IgA and IgG and IgM panel - Serum or Plasma |
| 4343 | igekoira | u/ml | u/ml | 238 | 224 | 88% | name+unit+values | 0 | [0.16, 0.23, 0.34, 0.56, 0.8, 1.3, 2.2, 4.24, 8.59] |  | H[136] |  |  |  |  |  | Dog dander IgE Ab [Units/volume] in Serum |
| 4344 | igekoivu | u/ml | u/ml | 241 | 236 | 84% | name+unit+values | 0 | [0.28, 0.74, 1.97, 3.4, 5.67, 7.2, 12, 20, 43.9] |  | H[169] |  |  |  |  |  | Silver birch IgE Ab [Units/volume] in Serum |
| 4345 | igg-summa | g/l | g/l | 202 | 171 | 100% | name+unit+values | 0 | [7.03, 8.25, 9.41, 10.12, 10.91, 11.86, 12.9, 13.76, 16.25] |  | N[7] |  |  |  |  |  | IgG [Mass/volume] in Serum or Plasma |
| 4346 | li-igg. | mg/l | mg/l | 603 | 566 | 95% | name+unit+values | 0 | [13, 17, 22, 26, 31, 37, 46, 59, 86] |  | N[237];A[47];L[51];H[211] |  |  |  | Cerebrospinal fluid |  | IgG [Mass/volume] in Cerebral spinal fluid |
| 4347 | p-ig |  |  | 2169 | 1429 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | IgA and IgG and IgM panel - Serum or Plasma |
| 4348 | p-iga+g+m |  |  | 376 | 318 | 100% | name | 100 |  |  | N[21] |  |  |  | Plasma |  | IgA and IgG and IgM panel - Serum or Plasma |
| 4349 | pt-glomfr |  |  | 357 | 245 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M [Volume Rate/Area] |
| 4350 | s-gglobul | g/l | g/l | 877 | 411 | 98% | name+unit+values | 0 | [3.6, 5.2, 6.5, 7.5, 8.4, 9.3, 10.5, 12.3, 16.2] |  | A[407] |  |  |  | Serum |  | Gamma globulin [Mass/volume] in Serum or Plasma |
| 4351 | s-iga+g+m |  |  | 173 | 171 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | IgA and IgG and IgM panel - Serum or Plasma |
| 4352 | s-ige2pöl | u/ml | u/ml | 504 | 460 | 77% | name+unit+values | 0 | [0.01, 0.02, 0.03, 0.04, 0.07, 0.16, 0.77, 3.6, 10] |  | N[18];A[170] |  |  |  | Serum |  | House dust allergen mix IgE Ab [Units/volume] in Serum |
| 4353 | s-ige2pöl |  |  | 152 | 144 | 23% | name+values | 36.84 | [0.01, 0.05, 0.16, 0.35, 0.57, 1.31, 4.83, 16.2, 25.2] | AF[,0.35] AM[,0.35] | A[62] | BELOW 34% |  |  | Serum |  | House dust allergen mix IgE Ab [Units/volume] in Serum |
| 4354 | s-ige2ruo | u/ml | u/ml | 405 | 385 | 77% | name+unit+values | 0 | [0.01, 0.02, 0.03, 0.05, 0.08, 0.09, 0.13, 0.19, 0.4] |  | N[21];A[47] |  |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 4355 | s-ige2ruo |  |  | 120 | 116 | 23% | name+values | 48.33 | [0.02, 0.04, 0.05, 0.06, 0.11, 0.21, 0.47, 0.52, 1.15] | AF[,0.35] AM[,0.35] | A[22] | BELOW 47% |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 4356 | s-ige3pöl |  |  | 198 | 182 | 100% | name | 100 |  |  | N[10] |  |  |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 4357 | s-igesiru |  |  | 179 | 174 | 100% | name | 100 |  |  | N[26] |  |  |  | Serum |  | Food and inhalant allergen IgE Ab panel - Serum |
| 4358 | s-igf-1 | nmol/l | nmol/l | 135 | 93 | 85% | name+unit+values | 0 | [8, 10, 12, 14, 17, 19, 22, 25, 33] | AF[6,23] AM[6,23] | A[22] |  |  |  | Serum |  | Insulin-like growth factor-I [Moles/volume] in Serum or Plasma |
| 4359 | s-igf1sds | nmol/l | nmol/l | 1410 | 857 | 100% | name+unit+values | 0 | [-2.3, -1.4, -0.9, -0.4, 0, 0.4, 0.9, 1.4, 2.3] | AF[-2,2] AM[-2,2] MF[-2,2] MM[-2,2] | A[351] |  |  |  | Serum |  | Insulin-like growth factor-I [Z-score] in Serum or Plasma |
| 4360 | s-igg-sum | g/l | g/l | 1912 | 1318 | 99% | name+unit+values | 0 | [7.06, 8.28, 9.14, 9.9, 10.77, 11.67, 12.78, 14.31, 17.39] |  |  |  |  |  | Serum |  | IgG [Mass/volume] in Serum or Plasma |

