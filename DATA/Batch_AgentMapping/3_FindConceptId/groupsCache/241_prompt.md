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
Here is group 241.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3043323 | Complement C3 [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 1.000 | 0 |
| 3044416 | Complement C4 [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 1.000 | 0 |
| 3000620 | Complement C3 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 1,461,830 |
| 3017766 | Complement C4 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 1,555,450 |
| 3022126 | Complement C3b [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.966 | 0 |
| 40761055 | Complement C4c [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.965 | 2,670 |
| 3000581 | Complement C3c [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.964 | 12,770 |
| 3021348 | Complement C4 [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 11,060 |
| 3049668 | Complement C3 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.940 | 10,100 |
| 46234781 | Complement C4 [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.940 | 0 |
| 3045762 | Complement C3d [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.933 | 1,620 |
| 3034141 | Complement C3a [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.923 | 7,860 |
| 3046135 | Complement C4 [Mass/volume] in Pericardial fluid | LOINC | TRUE | mg/L | 0.921 | 0 |
| 3001793 | Complement C2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.916 | 8,240 |
| 3045920 | Complement C3 [Mass/volume] in Pericardial fluid | LOINC | TRUE | mg/L | 0.916 | 0 |
| 649040 | Complement C4 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.909 | 0 |
| 3002818 | Complement C1s [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.907 | 0 |
| 3017692 | Complement C5 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.904 | 1,420 |
| 3045531 | Complement C3 and C4 panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.900 | 5,670 |
| 3046437 | Complement C4 [Mass/volume] in Peritoneal fluid | LOINC | TRUE | mg/L | 0.898 | 0 |
| 3002695 | Complement C4 [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.896 | 0 |
| 3019696 | Complement C4 [Mass/volume] in Synovial fluid | LOINC | TRUE | g/L | 0.892 | 0 |
| 3046784 | Complement C3 [Mass/volume] in Peritoneal fluid | LOINC | TRUE | mg/L | 0.891 | 0 |
| 3004689 | Complement C3 [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.890 | 0 |
| 3001452 | Complement C3 [Mass/volume] in Synovial fluid | LOINC | TRUE | g/L | 0.885 | 0 |
| 3038588 | Complement C2 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.885 | 0 |
| 3052973 | Complement C4 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 3029713 | Protein.monoclonal band 1 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.873 | 180,750 |
| 3052010 | Complement C3c [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.871 | 0 |
| 40761783 | Complement C5 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.871 | 0 |
| 3028164 | Complement total hemolytic [Units/volume] in Blood | LOINC | TRUE | [arb'U]/L | 0.862 | 3,070 |
| 3023328 | Complement C3d [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.859 | 0 |
| 3018993 | Complement total hemolytic CH100 [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.844 | 1,260 |
| 37174451 | Alternative (AP100) complement pathway haemolytic activity percent in serum | SNOMED | TRUE |  | 0.840 | 0 |
| 44817196 | Complement lectin pathway actual/normal in Serum by Immunoassay | LOINC | TRUE | % | 0.829 | 0 |
| 3029379 | Protein.monoclonal band 4 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.828 | 0 |
| 3035797 | Protein.monoclonal band 2 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.823 | 98,300 |
| 3042675 | Protein.monoclonal band 2/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.821 | 1,450 |
| 3014400 | Complement total hemolytic CH100 [Presence] in Serum or Plasma by Immune diffusion (ID) | LOINC | TRUE |  | 0.820 | 0 |
| 3029338 | Protein.monoclonal band 3 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.818 | 59,730 |
| 40759885 | Protein.monoclonal band 1/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.817 | 7,800 |
| 3030741 | Protein.monoclonal band 3/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.815 | 0 |
| 44817193 | Complement activity panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 1616489 | Protein.monoclonal band 1 [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.809 | 0 |
| 1988129 | Protein.monoclonal band 1 [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.802 | 0 |
| 37173177 | CH100 (100% haemolytic complement) alternative pathway in serum | SNOMED | TRUE |  | 0.800 | 0 |
| 3050326 | Complement Sc5b-9 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.797 | 0 |
| 3046299 | Protein.monoclonal [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.795 | 952,780 |
| 3052897 | Complement total hemolytic CH50 [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.795 | 0 |
| 4015467 | Complement C3d measurement | SNOMED | TRUE |  | 0.793 | 0 |
| 4237066 | Complement hemolytic assay | SNOMED | TRUE |  | 0.793 | 478,640 |
| 40759046 | IgM [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.791 | 0 |
| 3024258 | Complement total hemolytic CH50 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.789 | 7,420 |
| 3051691 | Complement total hemolytic CH50 actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.788 | 13,890 |
| 1617354 | Protein.monoclonal band 1 [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.787 | 0 |
| 3028461 | Complement total hemolytic CH50 [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.785 | 151,190 |
| 3023059 | Complement total hemolytic C50 [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.785 | 1,290 |
| 44817194 | Complement alternate pathway AH50 actual/normal in Serum by Immunoassay | LOINC | TRUE | % | 0.782 | 4,230 |
| 44805837 | Complement alternative pathway AP100 measurement | SNOMED | TRUE |  | 0.779 | 0 |
| 3015615 | Complement alternate pathway AH50 [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.778 | 0 |
| 646381 | Complement total hemolytic CH50 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.774 | 0 |
| 1176181 | Protein electrophoresis and M protein isotype panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 37165215 | CH100 (100% haemolytic complement) classical pathway in serum | SNOMED | TRUE |  | 0.767 | 0 |
| 3965669 | Protein.monoclonal band 5/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.766 | 0 |
| 3013761 | Complement Activity Cell Surface Induced [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.762 | 0 |
| 3029708 | Protein.monoclonal band 4/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.758 | 0 |
| 3965525 | Protein.monoclonal band 6/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.754 | 0 |
| 1988175 | Protein.monoclonal band 2 [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.753 | 0 |
| 3045774 | Complement profile panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.751 | 0 |
| 40761563 | Complement functional activity [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.741 | 0 |
| 648592 | Complement C3+C4+ C1q Ab.IgG panel - Serum or Plasma | LOINC | FALSE |  | 0.739 | 0 |
| 3030970 | Complement C1s actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.733 | 0 |
| 4105757 | Complement assay | SNOMED | TRUE |  | 0.726 | 9,300 |
| 4098181 | Complement functional assay | SNOMED | TRUE |  | 0.722 | 0 |
| 4182561 | C-2 complement assay | SNOMED | TRUE |  | 0.720 | 0 |
| 37018594 | Complement level below reference range | SNOMED | TRUE |  | 0.719 | 0 |
| 3001473 | Type of EKG device | LOINC | TRUE |  | 0.718 | 0 |
| 645411 | Complement C2 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.698 | 0 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.692 | 19,566,170 |
| 3004182 | Recording duration by EKG | LOINC | TRUE |  | 0.671 | 0 |
| 21490872 | Heart rate.beat-to-beat by EKG | LOINC | TRUE |  | 0.661 | 37,718,910 |
| 4239903 | ECG feature | SNOMED | TRUE |  | 0.657 | 0 |
| 40771965 | Cardiology monitoring | LOINC | TRUE |  | 0.639 | 0 |
| 21490782 | Paced heart rate by EKG | LOINC | TRUE |  | 0.637 | 0 |
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 0.637 | 349,550 |
| 3035644 | Style Pacemaker lead by EKG | LOINC | TRUE |  | 0.635 | 0 |
| 3020019 | EKG impression | LOINC | TRUE |  | 0.630 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10372 | -komplementtic3d |  |  | 141 | 117 | 100% | name | 89.36 |  |  |  | NEG 89% |  |  |  |  | Complement C3d [Presence] in Serum or Plasma |
| 10373 | ekg-te |  |  | 629 | 319 | 100% | name | 100 |  |  |  |  | EKG, telemetria |  |  |  | EKG telemetry |
| 10374 | komplementtic3 | g/l | g/l | 176 | 119 | 100% | name+unit+values | 0 | [0.77, 0.95, 1, 1.08, 1.14, 1.22, 1.3, 1.37, 1.53] | AF[0.71,1.41] | N[11];A[32] |  |  |  |  |  | Complement C3 [Mass/volume] in Serum or Plasma |
| 10375 | komplementtic4 | g/l | g/l | 172 | 119 | 100% | name+unit+values | 0 | [0.1, 0.13, 0.15, 0.18, 0.2, 0.23, 0.24, 0.27, 0.31] | AF[0.12,0.34] | N[11];A[19] |  |  |  |  |  | Complement C4 [Mass/volume] in Serum or Plasma |
| 10376 | p-c3 | g/l | g/l | 15252 | 8809 | 95% | name+unit+values | 0.05 | [0.75, 0.87, 0.95, 1.03, 1.1, 1.18, 1.26, 1.36, 1.5] | AF[0.71,1.41] AM[0.71,1.41] MF[0.71,1.41] MM[0.71,1.41] | N[1418];A[2814];L[327];H[357] |  | P -Komplementti C3 |  | Plasma |  | Complement C3 [Mass/volume] in Serum or Plasma |
| 10377 | p-c3 |  |  | 757 | 655 | 5% | name+values | 9.51 | [0.8, 0.89, 0.96, 1.02, 1.1, 1.15, 1.23, 1.33, 1.48] | AF[0.71,1.41] AM[0.71,1.41] | N[6];A[121];L[7];H[16] |  | P -Komplementti C3 |  | Plasma |  | Complement C3 [Mass/volume] in Serum or Plasma |
| 10378 | p-c4 | g/l | g/l | 14858 | 8584 | 94% | name+unit+values | 0.23 | [0.1, 0.13, 0.16, 0.18, 0.2, 0.22, 0.24, 0.27, 0.31] | AF[0.12,0.34] AM[0.12,0.34] MF[0.12,0.34] MM[0.12,0.34] | N[1626];A[2235];L[375];H[105] |  | P -Komplementti C4 |  | Plasma |  | Complement C4 [Mass/volume] in Serum or Plasma |
| 10379 | p-c4 |  |  | 983 | 726 | 6% | name+values | 33.57 | [0.1, 0.14, 0.17, 0.19, 0.2, 0.23, 0.25, 0.28, 0.32] | AF[0.12,0.34] AM[0.12,0.34] | N[9];A[291];L[76];H[12] | BELOW 26% | P -Komplementti C4 |  | Plasma |  | Complement C4 [Mass/volume] in Serum or Plasma |
| 10380 | pf-c3 | g/l | g/l | 145 | 130 | 81% | name+unit+values | 0 | [0.15, 0.25, 0.28, 0.33, 0.37, 0.43, 0.53, 0.58, 0.66] |  | N[6] |  | Pf-Komplementti C3 |  | Pleural fluid |  | Complement C3 [Mass/volume] in Pleural fluid |
| 10381 | pf-c4 | g/l | g/l | 131 | 116 | 70% | name+unit+values | 2.29 | [0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.08, 0.1, 0.12] |  |  |  | Pf-Komplementti C4 |  | Pleural fluid |  | Complement C4 [Mass/volume] in Pleural fluid |
| 10382 | s-c-def |  |  | 1432 | 1041 | 100% | name | 100 |  |  | N[298] |  | S -Komplementti, puutostutkimus |  | Serum |  | Complement deficiency panel - Serum |
| 10383 | s-c3 | g/l | g/l | 11698 | 7171 | 97% | name+unit+values | 0 | [0.78, 0.91, 0.99, 1.06, 1.14, 1.22, 1.31, 1.41, 1.57] | AF[0.71,1.41] AM[0.71,1.41] MF[0.5,1.5] MM[0.5,1.5] | N[4199];A[1240];L[404];H[1252] |  | S -Komplementti C3 |  | Serum |  | Complement C3 [Mass/volume] in Serum or Plasma |
| 10384 | s-c3 |  |  | 397 | 328 | 3% | name+values | 44.33 | [0.83, 0.96, 1.01, 1.06, 1.15, 1.24, 1.3, 1.41, 1.59] | AF[0.71,1.41] AM[0.71,1.41] | A[93] |  | S -Komplementti C3 |  | Serum |  | Complement C3 [Mass/volume] in Serum or Plasma |
| 10385 | s-c4 | g/l | g/l | 11512 | 7027 | 96% | name+unit+values | 0 | [0.11, 0.14, 0.17, 0.2, 0.22, 0.25, 0.27, 0.3, 0.35] | AF[0.12,0.34] AM[0.12,0.34] MF[0.12,0.42] MM[0.12,0.42] | N[4404];A[994];L[737];H[687] |  | S -Komplementti C4 |  | Serum |  | Complement C4 [Mass/volume] in Serum or Plasma |
| 10386 | s-c4 |  |  | 527 | 369 | 4% | name+values | 58.44 | [0.11, 0.15, 0.18, 0.2, 0.22, 0.24, 0.26, 0.27, 0.31] | AF[0.12,0.34] AM[0.12,0.34] | N[16];A[117];L[67] | BELOW 25% | S -Komplementti C4 |  | Serum |  | Complement C4 [Mass/volume] in Serum or Plasma |
| 10387 | s-ch100 |  |  | 357 | 326 | 100% | name | 100 |  |  |  |  | S -Komplementti, kokonaisaktiivisuus |  | Serum |  | Complement total hemolytic in Serum |
| 10388 | s-ch100al | % | % | 1598 | 1248 | 98% | name+unit+values | 0 | [46, 71, 82, 90, 98, 103, 109, 116, 129] | AF[39,] | N[469];A[65];L[43] |  | S -Komplementti, kokonaishemolyyttinen, vaihtoehtonen tie |  | Serum |  | Complement alternative pathway [Relative activity] in Serum |
| 10389 | s-ch100cl | % | % | 1613 | 1259 | 98% | name+unit+values | 0 | [80, 92, 99, 104, 109, 113, 117, 123, 133] | AF[74,] | N[450];A[61];L[61] |  | S -Komplementti, kokonaishemolyyttinen, klassinen tie |  | Serum |  | Complement classical pathway [Relative activity] in Serum |
| 10390 | s-ch100l | % | % | 1397 | 1071 | 97% | name+unit+values | 0 | [0, 5, 25, 51, 78, 96, 108, 119, 134] |  | N[341];A[245];L[114] |  | S -Komplementti, aktiivisuus, lektiinitie |  | Serum |  | Complement lectin pathway [Relative activity] in Serum |
| 10391 | s-komplementtic3 | g/l | g/l | 210 | 176 | 100% | name+unit+values | 0 | [0.87, 0.99, 1.08, 1.19, 1.24, 1.32, 1.4, 1.49, 1.65] | AF[0.9,1.8] AM[0.9,1.8] | N[64];A[51] |  |  |  | Serum |  | Complement C3 [Mass/volume] in Serum or Plasma |
| 10392 | s-komplementtic4 | g/l | g/l | 145 | 111 | 100% | name+unit+values | 0 | [0.11, 0.17, 0.22, 0.23, 0.25, 0.26, 0.29, 0.33, 0.37] |  | A[42] |  |  |  | Serum |  | Complement C4 [Mass/volume] in Serum or Plasma |
| 10393 | s-m-komponentti-1 | g/l | g/l | 322 | 69 | 41% | name+unit+values | 0 | [2, 3, 3.8, 5, 6.4, 7.7, 10.1, 13.3, 22.4] |  |  |  |  |  | Serum |  | M-protein band 1 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 10394 | s-m-komponentti-1 |  |  | 462 | 348 | 59% | name | 100 |  |  |  |  |  |  | Serum |  | M-protein band 1 in Serum or Plasma by Electrophoresis |
| 10395 | s-m-komponentti-1(valetietues-prot-fr) | g/l | g/l | 163 | 70 | 47% | name+unit+values | 0 | [0, 0, 0.6, 1.6, 3.2, 4.5, 5.8, 8.2, 12.8] |  | A[37] |  |  |  | Serum |  | M-protein band 1 [Mass/volume] in Serum or Plasma by Electrophoresis |
| 10396 | s-m-komponentti-1(valetietues-prot-fr) |  |  | 185 | 136 | 53% | name | 100 |  |  |  |  |  |  | Serum |  | M-protein band 1 in Serum or Plasma by Electrophoresis |
| 10397 | s-m-komponentti-2 |  |  | 776 | 403 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | M-protein band 2 in Serum or Plasma by Electrophoresis |
| 10398 | s-m-komponentti-2(valetietues-prot-fr) |  |  | 253 | 146 | 76% | name | 100 |  |  |  |  |  |  | Serum |  | M-protein band 2 in Serum or Plasma by Electrophoresis |
| 10399 | s-m-komponentti-3(valetietues-prot-fr) |  |  | 251 | 146 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | M-protein band 3 in Serum or Plasma by Electrophoresis |

