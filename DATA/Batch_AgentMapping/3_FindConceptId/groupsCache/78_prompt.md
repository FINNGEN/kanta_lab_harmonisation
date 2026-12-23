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
Here is group 78.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40771922 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by based on 1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 407,178,970 |
| 40764999 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 12,293,620 |
| 36660257 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 5,620,990 |
| 3029859 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Cystatin C-based formula/1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 1,502,770 |
| 3018418 | pH of Serum or Plasma | LOINC | TRUE | [pH] | 1.000 | 2,714,570 |
| 3024614 | Yersinia enterocolitica O:3 Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3028504 | Yersinia enterocolitica O:9 Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3040944 | Yersinia pseudotuberculosis 3 Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3040926 | Yersinia pseudotuberculosis 1 Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 0.972 | 185,449,030 |
| 3038981 | Yersinia enterocolitica O:3 Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.967 | 0 |
| 3052636 | Yersinia enterocolitica O:9 Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.966 | 0 |
| 1619026 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.966 | 512,980 |
| 3033701 | Yersinia sp IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.965 | 0 |
| 1619025 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.962 | 19,297,660 |
| 3052065 | Yersinia sp IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.962 | 0 |
| 3011736 | Yersinia pseudotuberculosis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.961 | 0 |
| 3034960 | Yersinia sp IgA Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.959 | 1,320 |
| 3030104 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (Schwartz)/1.73 sq M | LOINC | TRUE | mL/min | 0.954 | 300,519,620 |
| 3035630 | Yersinia enterocolitica O:3 Ab [Titer] in Specimen | LOINC | TRUE | 1 | 0.954 | 75,470 |
| 3023849 | Yersinia enterocolitica Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.952 | 0 |
| 3040617 | Yersinia pseudotuberculosis 2 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.952 | 0 |
| 3012866 | Yersinia enterocolitica O:9 Ab [Titer] in Specimen | LOINC | TRUE | 1 | 0.949 | 0 |
| 3965919 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine, Cystatin C and Urea-based formula (CKiD)/1.73 sq M | LOINC | TRUE | mL/min | 0.948 | 0 |
| 36303797 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M among non black population | LOINC | TRUE | mL/min | 0.946 | 25,689,800 |
| 3005709 | Yersinia enterocolitica O:5 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.944 | 0 |
| 3024226 | Microscopic observation [Identifier] in Specimen by Other stain | LOINC | TRUE |  | 0.940 | 2,881,070 |
| 3001079 | Blood group antibody screen [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.938 | 2,520,530 |
| 3027124 | Yersinia enterocolitica O:8 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.931 | 0 |
| 42869913 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among male population | LOINC | TRUE | mL/min | 0.928 | 16,400 |
| 3042033 | Yersinia sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.927 | 0 |
| 3038714 | Yersinia pseudotuberculosis Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.925 | 0 |
| 3044519 | Yersinia enterocolitica O:3 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.924 | 0 |
| 3049187 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among non black population | LOINC | TRUE | mL/min | 0.921 | 119,983,520 |
| 3034626 | Yersinia enterocolitica O:5,27 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.919 | 0 |
| 3041488 | Yersinia enterocolitica O:9 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.916 | 0 |
| 3018156 | Microscopic observation [Identifier] in Specimen by Trichrome stain | LOINC | TRUE |  | 0.909 | 0 |
| 3003905 | Microscopic observation [Identifier] in Specimen by Smear | LOINC | TRUE |  | 0.906 | 10,540 |
| 3016351 | Blood group antibody screen [Presence] in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.906 | 1,444,220 |
| 3020963 | Microscopic observation [Identifier] in Specimen by Giemsa stain | LOINC | TRUE |  | 0.906 | 0 |
| 3027744 | Microscopic observation [Identifier] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.904 | 123,230 |
| 3037167 | Microscopic observation [Identifier] in Specimen by Gram stain | LOINC | TRUE |  | 0.901 | 9,176,750 |
| 3964735 | Blood group antibody screen [Presence] in Blood from Newborn | LOINC | TRUE |  | 0.901 | 0 |
| 40771890 | Blood group antibody screen [Presence] in Cord blood | LOINC | TRUE |  | 0.899 | 1,410 |
| 3025986 | Microscopic observation [Identifier] in Specimen by Cyto stain | LOINC | TRUE |  | 0.898 | 43,000 |
| 3037418 | Microscopic observation [Identifier] in Specimen by Carbol-fuchsin stain | LOINC | TRUE |  | 0.897 | 0 |
| 3040606 | Yersinia sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.896 | 0 |
| 3020614 | Blood group antibody screen.cell I [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 3037431 | Blood group antibody screen.cell II [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.891 | 10,280 |
| 3016576 | Blood group antibody screen [Presence] in Serum or Plasma from Donor | LOINC | TRUE |  | 0.889 | 3,570 |
| 3012236 | Microscopic observation [Identifier] in Specimen by Wet preparation | LOINC | TRUE |  | 0.888 | 175,490 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.888 | 0 |
| 44817152 | Blood group antibody screen [Presence] in Serum or Plasma by GEL | LOINC | TRUE |  | 0.878 | 2,990 |
| 36660486 | Leukocytes [#/volume] in Stem cell product | LOINC | TRUE | 10*9/L | 0.876 | 0 |
| 3016836 | Blood group antibody screen [Presence] in Serum or Plasma by Prewarmed | LOINC | TRUE |  | 0.875 | 0 |
| 3046011 | Blood group antibody screen [Presence] in Serum or Plasma by Saline method | LOINC | TRUE |  | 0.874 | 0 |
| 36031203 | Mononuclear cells [#] in Blood product unit | LOINC | TRUE | 10*9 | 0.872 | 0 |
| 3040917 | Yersinia enterocolitica Ab [Presence] in Serum | LOINC | TRUE |  | 0.870 | 0 |
| 3041202 | Yersinia sp Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.869 | 0 |
| 618886 | Peak expiratory flow rate after exercise | SNOMED | TRUE |  | 0.865 | 0 |
| 1616497 | Yersinia outer protein N Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.864 | 0 |
| 3042341 | Yersinia pseudotuberculosis Ab [Presence] in Serum | LOINC | TRUE |  | 0.863 | 0 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.863 | 2,900 |
| 1616919 | Yersinia outer protein P Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.861 | 0 |
| 1616694 | Yersinia outer protein E Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.855 | 0 |
| 3028866 | Leukocytes [#/volume] in Blood Product unit.platelet pheresis by Automated count | LOINC | TRUE | 10*9/L | 0.855 | 0 |
| 3045389 | CD34 cells [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*6/L | 0.855 | 4,080 |
| 3042668 | Hematocrit [Volume Fraction] of Stem cell product by calculation | LOINC | TRUE | % | 0.840 | 5,140 |
| 36032071 | CD34 cells [#] in Blood product unit | LOINC | TRUE | 10*6 | 0.830 | 0 |
| 44816730 | CD34 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.821 | 8,440 |
| 40768546 | Cardiovascular disease 10Y risk [#] SCORE.PC.Conroy 2003 | LOINC | TRUE |  | 0.821 | 0 |
| 3019724 | CD34 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.821 | 8,190 |
| 3030044 | CD34 cells/cells in Blood from Blood product unit | LOINC | TRUE | % | 0.819 | 0 |
| 40768547 | Cardiovascular disease 10Y risk [#] SCORE.Quick.Conroy 2003 | LOINC | TRUE |  | 0.817 | 0 |
| 4106714 | Peak expiratory flow measurement | SNOMED | TRUE |  | 0.814 | 3,370,090 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.813 | 0 |
| 3029829 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among female population | LOINC | TRUE | mL/min | 0.810 | 65,860 |
| 3026696 | CD34 cells/cells in Specimen | LOINC | TRUE | % | 0.807 | 18,560 |
| 3032380 | Hexadecenoate (C16:1w9) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.798 | 3,600 |
| 3048433 | Leukocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.796 | 0 |
| 3031148 | Octadecanoate (C18:0) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.796 | 3,540 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.795 | 55,200 |
| 3023256 | CD34 cells/cells in Blood | LOINC | TRUE | % | 0.793 | 25,530 |
| 36659947 | Mononuclear cells/Leukocytes in Stem cell product by Manual count | LOINC | TRUE | % | 0.793 | 0 |
| 3051232 | Leukocytes [#/volume] in Dialysis fluid | LOINC | TRUE | 10*9/L | 0.791 | 0 |
| 46236971 | CD34 dose in hematopoietic progenitor cell transfusion [#/mass] per recipient body mass | LOINC | TRUE | 10*6/kg | 0.790 | 0 |
| 1988260 | Cardiovascular disease 10Y risk [Likelihood] | LOINC | TRUE |  | 0.788 | 0 |
| 3019794 | Maximum expiratory gas flow Respiratory system airway by Peak flow meter --post therapy | LOINC | TRUE |  | 0.788 | 0 |
| 35976969 | EGFR gene amplification measurement | OMOP Genomic | FALSE |  | 0.788 | 0 |
| 3031146 | Palmitate (C16:0) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.786 | 21,570 |
| 3024674 | Palmitoylcarnitine (C16) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.786 | 4,930 |
| 4087260 | Peak expiratory flow rate | SNOMED | TRUE |  | 0.786 | 1,465,220 |
| 3040286 | Dodeicosanoylcarnitine (C22) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.785 | 0 |
| 3030602 | Arachidate (C20:0) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.785 | 3,610 |
| 40762285 | Tetradecenoylcarnitine (C14:1)/Dodecenoylcarnitine (C12:1) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.785 | 0 |
| 647458 | Viable cells.CD34 [#] in Blood product unit | LOINC | FALSE |  | 0.784 | 0 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.784 | 0 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.783 | 375,926,800 |
| 3010966 | Palmitoleylcarnitine (C16:1) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.779 | 6,720 |
| 3050163 | 3-Hydroxydecanoate (3-OH-C10:0) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.779 | 0 |
| 3005470 | Maximum expiratory gas flow Respiratory system airway --post therapy | LOINC | TRUE |  | 0.778 | 0 |
| 3049494 | 3-Hydroxydodecanoate (3-OH-C12:0) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.777 | 0 |
| 3032613 | Myristate (C14:0) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.773 | 3,600 |
| 37019981 | Leukocytes [#/volume] in Buffy Coat | LOINC | TRUE | 10*3/L | 0.772 | 0 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.772 | 67,064,170 |
| 3013347 | Stearoylcarnitine (C18) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.772 | 8,340 |
| 40758994 | Palmitate (C16:0)/Laurate (C12:0) [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.772 | 0 |
| 36031359 | Mononuclear cell dose in hematopoietic progenitor cell transfusion [#/mass] | LOINC | TRUE |  | 0.771 | 0 |
| 3032365 | Hexadecadienoate (C16:2) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.771 | 3,580 |
| 3013342 | Transfuse plateletpheresis [Volume] | LOINC | TRUE | mL | 0.771 | 0 |
| 3012598 | Dodecenoylcarnitine (C12:1) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.771 | 8,320 |
| 3031429 | Oleate (C18:1w9) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.771 | 3,540 |
| 40762287 | 3-Hydroxypalmitoylcarnitine (C16-OH)/Palmitoylcarnitine (C16) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.769 | 0 |
| 40770957 | Leukocytes [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.768 | 0 |
| 40762295 | Palmitoylcarnitine (C16)+Oleoylcarnitine (C18:1)/Acetylcarnitine (C2) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.768 | 0 |
| 3004053 | ERBB2 gene duplication [Presence] in Tissue by FISH | LOINC | TRUE |  | 0.768 | 7,920 |
| 3013947 | Dodecanoylcarnitine (C12) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.768 | 8,340 |
| 36305043 | Palmitoylcarnitine (C16)/Acetylcarnitine (C2) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.766 | 0 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 0.763 | 0 |
| 609162 | Atherosclerotic cardiovascular disease risk assessment score | SNOMED | TRUE |  | 0.762 | 0 |
| 44816673 | Platelets [#/volume] in Platelet rich plasma by Automated count | LOINC | TRUE | 10*9/L | 0.761 | 0 |
| 36659912 | Diabetes risk [Score] Calculated | LOINC | TRUE |  | 0.761 | 0 |
| 3023199 | Leukocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.761 | 73,380 |
| 40758909 | Mononuclear cells [#/volume] in Bone marrow | LOINC | TRUE | 10*9/L | 0.760 | 0 |
| 3029856 | Leukocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.759 | 6,270 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.759 | 368,958,620 |
| 3033569 | Plateletpheresis units available [#] | LOINC | TRUE | 1 | 0.758 | 0 |
| 42868465 | Maximum expiratory gas flow Respiratory system airway --post bronchodilation | LOINC | TRUE |  | 0.757 | 11,080 |
| 3011394 | Platelets given [Volume] | LOINC | TRUE | mL | 0.756 | 0 |
| 1001574 | N-Stearoylsphingosine/N-Lignoceroylsphingosine [Molar ratio] in Plasma | LOINC | TRUE | 1 | 0.756 | 0 |
| 36304708 | Palmitoylcarnitine (C16)/Carnitine.free (C0) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.755 | 0 |
| 3022374 | Fatty acids.very long chain C24:0 (Tetracosanoate)/C22:0 (Docosanoate) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.755 | 0 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.754 | 3,403,090 |
| 4261794 | Electrocardiogram with exercise test | SNOMED | TRUE |  | 0.751 | 220,900 |
| 44509509 | Measurement of peak expiratory flow rate | OPCS4 | TRUE |  | 0.751 | 0 |
| 36305609 | Tetradecenoylcarnitine (C14:1)/Carnitine.free (C0) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.751 | 0 |
| 37160530 | Human epidermal growth factor receptor 2 gene amplification detected | SNOMED | TRUE |  | 0.750 | 0 |
| 3005250 | Fatty acids.very long chain C24:0 (Tetracosanoate)/C22:0 (Docosanoate) [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.750 | 0 |
| 36031970 | Nucleated cells [#] in Blood product unit | LOINC | TRUE | 10*9 | 0.749 | 0 |
| 21492787 | Cardiovascular disease 10Y risk [Likelihood] ACC-AHA Pooled Cohort by Goff 2013 | LOINC | TRUE |  | 0.749 | 1,430 |
| 4090330 | Single peak expiratory flow rate | SNOMED | TRUE |  | 0.749 | 0 |
| 1002011 | N-Palmitoylsphingosine/N-Lignoceroylsphingosine [Molar ratio] in Plasma | LOINC | TRUE | 1 | 0.747 | 0 |
| 3001870 | Mononuclear cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.747 | 18,830 |
| 3052678 | Hematocrit [Volume Fraction] of Dialysis fluid by calculation | LOINC | TRUE | % | 0.745 | 0 |
| 4294876 | Peak expiratory flow rate post steroids | SNOMED | TRUE |  | 0.743 | 0 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.743 | 220,887,590 |
| 3031467 | Mononuclear cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.741 | 0 |
| 3038563 | Respiratory rate --post exercise | LOINC | TRUE |  | 0.738 | 0 |
| 44786796 | Mononuclear cells [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.737 | 0 |
| 21493444 | Maximum expiratory pressure Respiratory system --post bronchodilation | LOINC | TRUE |  | 0.737 | 0 |
| 3044378 | FEV1 --10 minutes post exercise | LOINC | TRUE |  | 0.737 | 0 |
| 42869550 | Maximum expiratory gas flow Respiratory system airway by Peak flow meter --pre therapy | LOINC | TRUE |  | 0.737 | 0 |
| 35621952 | QRISK cardiovascular disease 10 year risk calculator score | SNOMED | TRUE |  | 0.736 | 0 |
| 602833 | Framingham cardiovascular disease 30 year risk score | SNOMED | TRUE |  | 0.736 | 0 |
| 3032893 | Mononuclear cells [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.735 | 172,770 |
| 4208965 | Expected peak expiratory flow rate | SNOMED | TRUE |  | 0.735 | 644,840 |
| 40491344 | Measurement of pH of serum or plasma of fetal blood specimen | SNOMED | TRUE |  | 0.732 | 0 |
| 3038908 | pH of Blood product unit | LOINC | TRUE | [pH] | 0.730 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.730 | 682,320 |
| 3040084 | Epidermal growth factor receptor Ag [Presence] in Tissue | LOINC | TRUE |  | 0.729 | 0 |
| 1469590 | Hematocrit [Volume Fraction] of Peritoneal fluid | LOINC | TRUE | % | 0.729 | 0 |
| 3661854 | Cough peak expiratory flow measurement | SNOMED | TRUE |  | 0.728 | 0 |
| 40485069 | Measurement of pH of plasma of arterial blood specimen at 37 degrees Celsius | SNOMED | TRUE |  | 0.728 | 0 |
| 40758891 | EGFR gene exon 20 insertion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.726 | 2,430 |
| 4065416 | Exercise tolerance test | SNOMED | TRUE |  | 0.725 | 15,870 |
| 44816752 | ERBB2 gene copy number/nucleus in Tissue by FISH | LOINC | TRUE | 1 | 0.725 | 2,080 |
| 19643368 | EGFR gene rearrangement measurement | OMOP Genomic | FALSE |  | 0.724 | 0 |
| 36660684 | Lymphocytes/Leukocytes in Stem cell product by Manual count | LOINC | TRUE | % | 0.723 | 0 |
| 3016231 | Epidermal growth factor receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.722 | 11,360 |
| 4213739 | Cardiovascular stress test using treadmill | SNOMED | TRUE |  | 0.721 | 270,820 |
| 3018672 | pH of Body fluid | LOINC | TRUE | [pH] | 0.720 | 3,876,790 |
| 46235438 | Mononuclear cells [#] in Pericardial fluid by Manual count | LOINC | TRUE | 1 | 0.720 | 0 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.720 | 1,537,530 |
| 3012892 | Hematocrit [Volume Fraction] of Cord blood by calculation | LOINC | TRUE | % | 0.720 | 15,220 |
| 46235437 | Mononuclear cells [#] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 1 | 0.719 | 0 |
| 4066034 | Peak expiratory pressure | SNOMED | TRUE |  | 0.719 | 0 |
| 3039991 | Apheresis available [#] in Blood product unit | LOINC | TRUE | 1 | 0.719 | 0 |
| 4158619 | Neuropsychological battery | SNOMED | TRUE |  | 0.719 | 0 |
| 40757544 | Transfuse leukocyte-poor plateletpheresis units [#] | LOINC | TRUE | 1 | 0.718 | 0 |
| 4091303 | Exercise stress test - endocrine | SNOMED | TRUE |  | 0.717 | 0 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 0.717 | 394,980,000 |
| 40758885 | EGFR gene exon 19 deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.714 | 2,430 |
| 3019225 | pH of Specimen | LOINC | TRUE | [pH] | 0.713 | 881,140 |
| 3030171 | Hydrogen ion [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.712 | 0 |
| 40758887 | EGFR gene c.2573T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.712 | 2,430 |
| 44792509 | QRISK cardiovascular disease 10 year risk score | SNOMED | TRUE |  | 0.710 | 0 |
| 40762373 | Cardiac stress echo study | LOINC | TRUE |  | 0.710 | 0 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.704 | 9,094,230 |
| 4128423 | Duke's coronary artery disease score | SNOMED | TRUE |  | 0.701 | 0 |
| 3023314 | Hematocrit [Volume Fraction] of Blood by Automated count | LOINC | TRUE | % | 0.701 | 215,020,860 |
| 42869588 | Hematocrit [Pure volume fraction] of Blood by Automated count | LOINC | TRUE |  | 0.701 | 1,850 |
| 600692 | Electrocardiogram with exercise test using Bruce protocol | SNOMED | TRUE |  | 0.699 | 0 |
| 4053165 | Electrocardiogram with maximal exercise test | SNOMED | TRUE |  | 0.697 | 0 |
| 4181448 | Pharmacologic and exercise stress test | SNOMED | TRUE |  | 0.691 | 0 |
| 46235184 | Cardiac stress test EKG study Type | LOINC | TRUE |  | 0.689 | 17,430 |
| 4150682 | Electrocardiogram with sub-maximal exercise test | SNOMED | TRUE |  | 0.684 | 0 |
| 21494982 | Neurological assessment panel | LOINC | TRUE |  | 0.652 | 0 |
| 1260014 | Dementia evaluation panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.646 | 0 |
| 4169165 | Luria neuropsychological battery | SNOMED | TRUE |  | 0.635 | 0 |
| 4164974 | Halstead-Reitan battery | SNOMED | TRUE |  | 0.621 | 0 |
| 4136936 | Luria-Nebraska neuropsychological battery, form 1 | SNOMED | TRUE |  | 0.614 | 0 |
| 4165290 | Neurobehavioral cognitive status examination | SNOMED | TRUE |  | 0.604 | 0 |
| 37399379 | Revised Kendrick Battery for detection of dementia in the elderly | SNOMED | TRUE |  | 0.603 | 0 |
| 44802487 | Repeatable battery for the assessment of neuropsychological status | SNOMED | TRUE |  | 0.597 | 0 |
| 4126642 | Screening test for the Luria-Nebraska neuropsychological battery | SNOMED | TRUE |  | 0.596 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3436 | -ervr |  |  | 185 | 157 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Special stain |
| 3437 | afer-cd34 | e6/kg | e6/kg | 186 | 140 | 90% | name+unit+values | 0.54 | [1.71, 2.45, 3.09, 3.87, 4.72, 5.98, 7.15, 8.54, 10.96] |  |  |  |  |  |  |  | CD34+ cells [#/mass] in Apheresis product |
| 3438 | afer-hkr | osuus | osuus | 203 | 151 | 100% | name+unit+values | 0 | [0.01, 0.02, 0.04, 0.05, 0.06, 0.08, 0.1, 0.11, 0.13] |  |  |  |  |  |  |  | Hematocrit [Volume Fraction] in Apheresis product |
| 3439 | afer-leuk | e9/l | e9/l | 182 | 141 | 72% | name+unit+values | 0 | [157.8, 184.2, 203.2, 229.1, 253.3, 282.4, 318.4, 338.8, 388.5] |  |  |  |  |  |  |  | Leukocytes [#/volume] in Apheresis product |
| 3440 | afer-leukt | e9/tuote | e9/tuote | 191 | 143 | 94% | name+unit+values | 0 | [33.71, 46.74, 58.97, 65.29, 76.32, 84.79, 93.57, 111.5, 130.7] |  |  |  |  |  |  |  | Leukocytes [#] in Apheresis product |
| 3441 | afer-mns | e8/kg | e8/kg | 185 | 142 | 91% | name+unit+values | 0 | [2.25, 3.02, 3.38, 4.06, 4.41, 5.01, 5.46, 5.88, 6.94] |  |  |  |  |  |  |  | Mononuclear cells [#/mass] in Apheresis product |
| 3442 | afer-mnst | e9/tuote | e9/tuote | 189 | 143 | 93% | name+unit+values | 0 | [18.17, 23.42, 27.46, 30.98, 35.26, 40.14, 42.75, 47.72, 55.92] |  |  |  |  |  |  |  | Mononuclear cells [#] in Apheresis product |
| 3443 | afer-trom | e9/l | e9/l | 204 | 152 | 100% | name+unit+values | 0 | [480, 597, 875, 1070, 1218, 1579, 2086, 2500, 3135] |  |  |  |  |  |  |  | Platelets [#/volume] in Apheresis product |
| 3444 | b-egfr-pt |  |  | 117 | 96 | 100% | name+values | 0.85 | [33, 48, 54, 60, 64, 69, 77, 83, 89] |  | N[117] |  |  |  | Blood |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Blood |
| 3445 | b-verab-o |  |  | 303 | 82 | 100% | name | 100 |  |  |  | POS 21%, NEG 79% |  |  | Blood | Qualitative test (also semi-quantitative) | Blood group antibody screen [Presence] in Blood |
| 3446 | cerad |  |  | 268 | 182 | 100% | name | 100 |  |  |  |  |  |  |  |  | CERAD neuropsychologic battery panel |
| 3447 | p-gfr-kre |  |  | 132 | 62 | 85% | name+values | 1.52 | [46, 55, 67, 74, 82, 89, 94, 101, 109] |  | A[15] |  |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula |
| 3448 | p-gfreepi | ml/min/173m2 | ml/min/173m2 | 7585 | 1211 | 25% | name+unit+values | 0.03 | [22.7, 36.9, 43.6, 49, 53.4, 56.8, 60.6, 66.5, 74] | AF[69,] AM[59,] | A[7387] |  |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 3449 | p-gfreepi |  |  | 22586 | 3417 | 75% | name | 100 |  | AF[69,] AM[69,] | N[13] | ABOVE 98% |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 3450 | p-gfrtest |  |  | 1166 | 584 | 100% | name+values | 0.09 | [70.8, 78.4, 82.9, 87.4, 93, 96.4, 99.9, 103.6, 110.5] |  | N[1166] |  |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood |
| 3451 | pt-ar-r |  |  | 167 | 112 | 100% | name | 100 |  |  |  |  |  |  | Patient | Exercise / functional test | Exercise stress test |
| 3452 | pt-cert |  |  | 315 | 302 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Cardiovascular disease risk [Score] |
| 3453 | pt-gfr-arv | ml/min | ml/min | 1247 | 681 | 97% | name+unit+values | 0 | [46.2, 57, 65, 71.3, 76.7, 81.3, 87.4, 94.3, 104.7] |  | L[51] |  |  |  | Patient |  | Glomerular filtration rate.predicted [Volume/time] in Serum, Plasma or Blood |
| 3454 | pt-gfr-las |  |  | 765 | 230 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood |
| 3455 | pt-gfre-3 | ml/min/173m2 | ml/min/173m2 | 1588 | 433 | 71% | name+unit+values | 0 | [11, 13, 18, 23, 29, 37, 49, 62, 77] |  | A[181] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood |
| 3456 | pt-gfre-3 |  |  | 661 | 436 | 29% | name+values | 37.52 | [33, 46, 55, 60, 66, 72, 79, 87, 96] | AF[60,] AM[60,] | N[156];A[50];L[156] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood |
| 3457 | pt-gfreep | ml/min/173m2 | ml/min/173m2 | 12678 | 2687 | 94% | name+unit+values | 0 | [43, 54, 62, 68, 74, 80, 85, 90, 96] | AF[60,] AM[60,] | N[1506];A[4292] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 3458 | pt-gfreep |  |  | 798 | 589 | 6% | name+values | 3.38 | [48, 58, 66, 72, 78, 82, 87, 92, 100] | AF[69,] AM[59,] | N[18];H[214] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 3459 | pt-gfreepi | ml/min | ml/min | 5569 | 1047 | 0% | name+unit+values | 0.02 | [34, 45, 54, 61, 68, 74, 81, 86, 93] | AF[60,] AM[60,] | N[4547];A[909] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 3460 | pt-gfreepi | ml/min/173m2 | ml/min/173m2 | 2790519 | 286078 | 95% | name+unit+values | 0 | [39, 53, 63, 71, 79, 85, 90, 96, 105] | AF[69,] AM[60,] | N[191547];A[617282];L[160281];H[44330] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 3461 | pt-gfreepi | form | ml/min/173m2 | 17022 | 3023 | 1% | name+unit+values | 0 | [41.4, 52.9, 61.2, 68, 74.2, 80.3, 85.6, 90.5, 97.1] | AF[60,] AM[60,] | N[782];A[409] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 3462 | pt-gfreepi |  |  | 131365 | 40533 | 4% | name | 100 |  | AF[77,] AM[69,] | N[20019];A[138];L[25884] | ABOVE 87%, BELOW <1% |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 3463 | pt-gfreepio1 | ml/min/173m2 | ml/min/173m2 | 680 | 237 | 47% | name+unit+values | 0 | [63, 68, 75, 79, 82, 85, 87, 92, 99] |  | N[27];L[22] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 3464 | pt-gfreepio1 |  |  | 768 | 218 | 53% | name+values | 43.49 | [21, 27, 36, 42, 48, 52, 54, 58, 64] |  | A[437] | ABOVE 43% |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 3465 | pt-gfrekce | ml/min/173m2 | ml/min/173m2 | 9922 | 3634 | 98% | name+unit+values | 0 | [19, 25, 31, 37, 43, 50, 58, 68, 84] | AF[77,] AM[77,] | N[1228];A[570];L[7972] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI) |
| 3466 | pt-gfrekce |  |  | 220 | 192 | 2% | name+values | 5.45 | [22, 27, 31, 38, 43, 51, 58, 71, 87] | AF[59,] AM[59,] | N[11];A[59];L[113] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI) |
| 3467 | pt-gfrekre |  |  | 5274 | 4884 | 100% | name+values | 2.03 | [46, 56, 63, 69, 75, 80, 84, 89, 95] | AF[59,] | A[1384] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula |
| 3468 | pt-gfrekys | ml/min/173m2 | ml/min/173m2 | 6944 | 2636 | 85% | name+unit+values | 0 | [12, 16, 21, 26, 32, 39, 48, 60, 79] | AF[60,] AM[60,] | N[20];A[1453];L[3488] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Cystatin C-based formula |
| 3469 | pt-gfrekys |  |  | 1250 | 798 | 15% | name+values | 26.32 | [22, 30, 38, 46, 52, 60, 68, 77, 94] | AF[60,] AM[60,] | N[247];A[77];L[549] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Cystatin C-based formula |
| 3470 | pt-gfreyhd | ml/min/173m2 | ml/min/173m2 | 283 | 253 | 100% | name+unit+values | 0 | [22, 30, 39, 44, 53, 59, 66, 75, 92] |  | N[61];L[222] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula |
| 3471 | pt-pef-ras |  |  | 105 | 103 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Peak expiratory flow [Volume/time] in Respiratory system --post exercise |
| 3472 | pt-pef-vrk |  |  | 1075 | 865 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Peak expiratory flow panel |
| 3473 | s-cer1 | umol/l | umol/l | 109 | 108 | 100% | name+unit+values | 0 | [0.196, 0.22, 0.235, 0.247, 0.27, 0.293, 0.306, 0.324, 0.345] |  |  |  |  |  | Serum |  | Ceramide (d18:1/16:0) [Moles/volume] in Serum or Plasma |
| 3474 | s-cer1/3 | umol/l | umol/l | 111 | 110 | 100% | name+unit+values | 0 | [0.072, 0.082, 0.087, 0.092, 0.1, 0.106, 0.111, 0.116, 0.127] |  |  |  |  |  | Serum |  | Ceramide (d18:1/16:0)/Ceramide (d18:1/24:0) [Molar ratio] in Serum or Plasma |
| 3475 | s-cer2 | umol/l | umol/l | 110 | 109 | 100% | name+unit+values | 0 | [0.064, 0.072, 0.082, 0.089, 0.1, 0.104, 0.116, 0.13, 0.148] |  |  |  |  |  | Serum |  | Ceramide (d18:1/18:0) [Moles/volume] in Serum or Plasma |
| 3476 | s-cer2/3 | umol/l | umol/l | 111 | 110 | 100% | name+unit+values | 0 | [0.022, 0.029, 0.032, 0.035, 0.037, 0.039, 0.042, 0.048, 0.053] |  |  |  |  |  | Serum |  | Ceramide (d18:1/18:0)/Ceramide (d18:1/24:0) [Molar ratio] in Serum or Plasma |
| 3477 | s-cer3 | umol/l | umol/l | 111 | 110 | 100% | name+unit+values | 0 | [1.873, 2.154, 2.296, 2.518, 2.73, 2.947, 3.098, 3.405, 3.794] |  |  |  |  |  | Serum |  | Ceramide (d18:1/24:0) [Moles/volume] in Serum or Plasma |
| 3478 | s-cer4 | umol/l | umol/l | 111 | 110 | 100% | name+unit+values | 0 | [0.977, 1.126, 1.168, 1.295, 1.392, 1.482, 1.585, 1.781, 1.933] |  |  |  |  |  | Serum |  | Ceramide (d18:1/24:1) [Moles/volume] in Serum or Plasma |
| 3479 | s-cer4/3 | umol/l | umol/l | 117 | 116 | 100% | name+unit+values | 0 | [0.374, 0.417, 0.443, 0.476, 0.5, 0.546, 0.602, 0.635, 0.702] |  |  |  |  |  | Serum |  | Ceramide (d18:1/24:1)/Ceramide (d18:1/24:0) [Molar ratio] in Serum or Plasma |
| 3480 | s-seer.tip |  |  | 702 | 40 | 100% | name | 100 |  |  | N[139] |  |  |  | Serum |  |  |
| 3481 | s-seerumi |  |  | 867 | 597 | 100% | name | 100 |  |  | N[166] |  |  |  | Serum |  |  |
| 3482 | s-seerumn |  |  | 947 | 564 | 100% | name | 100 |  |  | N[200] |  |  |  | Serum |  |  |
| 3483 | s-seerutip |  |  | 251 | 16 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 3484 | s-yer3ab | titre | titre | 385 | 352 | 24% | name+unit+values | 0 | [40, 40, 40, 80, 80, 80, 160, 160, 640] | AF[,320] AM[,320] | N[110];A[34] |  |  |  | Serum |  | Yersinia enterocolitica O:3 Ab [Titer] in Serum |
| 3485 | s-yer3ab |  |  | 1224 | 1173 | 76% | name | 98.45 |  | AF[,320] AM[,320] | N[355] | BELOW 98% |  |  | Serum |  | Yersinia enterocolitica O:3 Ab [Titer] in Serum |
| 3486 | s-yer9ab | titre | titre | 159 | 142 | 10% | name+unit+values | 0 | [40, 40, 80, 80, 160, 160, 320, 320, 1280] | AF[,160] | N[26];A[40];H[20] |  |  |  | Serum |  | Yersinia enterocolitica O:9 Ab [Titer] in Serum |
| 3487 | s-yer9ab |  |  | 1451 | 1381 | 90% | name | 98.97 |  | AF[,160] AM[,160] | N[435] | BELOW 99% |  |  | Serum |  | Yersinia enterocolitica O:9 Ab [Titer] in Serum |
| 3488 | s-yerp1ab | titre | titre | 174 | 172 | 11% | name+unit+values | 0 | [40, 40, 40, 40, 40, 40, 40, 40, 80] | AF[,160] AM[,160] | N[27] |  |  |  | Serum |  | Yersinia pseudotuberculosis 1 Ab [Titer] in Serum |
| 3489 | s-yerp1ab |  |  | 1435 | 1359 | 89% | name | 99.23 |  | AF[,160] AM[,160] | N[454] | BELOW 99% |  |  | Serum |  | Yersinia pseudotuberculosis 1 Ab [Titer] in Serum |
| 3490 | s-yerp3ab |  |  | 1524 | 1440 | 95% | name | 99.54 |  | AF[,160] AM[,160] | N[441] | BELOW 99% |  |  | Serum |  | Yersinia pseudotuberculosis 3 Ab [Titer] in Serum |
| 3491 | s-yersabl |  |  | 385 | 320 | 100% | name | 100 |  |  | N[28] |  |  |  | Serum |  | Yersinia sp Ab [Presence] in Serum by Immunoblot |
| 3492 | seerumi |  |  | 109 | 104 | 100% | name | 100 |  |  | N[19] |  |  |  |  |  |  |
| 3493 | seerumi10 |  |  | 116 | 51 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3494 | seeruminph | 1 | 1 | 1027 | 687 | 82% | name+unit+values | 0 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.43, 7.45] |  |  |  |  |  |  |  | pH of Serum or Plasma |
| 3495 | seeruminph |  |  | 223 | 168 | 18% | name+values | 5.38 | [7.34, 7.36, 7.38, 7.39, 7.4, 7.41, 7.43, 7.44, 7.46] |  |  |  |  |  |  |  | pH of Serum or Plasma |
| 3496 | ts-egfrish |  |  | 178 | 163 | 100% | name | 100 |  |  | N[13] |  |  |  | Tissue |  | EGFR gene amplification [Presence] in Tissue by In situ hybridization |

