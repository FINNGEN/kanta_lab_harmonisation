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
Here is group 193.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3029790 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 756,270 |
| 3005785 | Creatine kinase.MB [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 8,158,990 |
| 3048863 | Creatine kinase.MB/Creatine kinase.total [Ratio] in Serum or Plasma | LOINC | TRUE | % | 1.000 | 91,670 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 880,220 |
| 40771922 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by based on 1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 407,178,970 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 0.964 | 185,449,030 |
| 3027108 | Creatinine renal clearance/1.73 sq M in 24 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.951 | 114,030 |
| 42529209 | Creatine kinase.MB [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.947 | 957,450 |
| 649335 | Creatine kinase.MB [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.940 | 0 |
| 3033236 | Creatine kinase.MB [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.940 | 12,645,080 |
| 3006044 | Creatine kinase.total/Creatine kinase.MB [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.934 | 268,020 |
| 3016070 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.934 | 42,220 |
| 40764999 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.932 | 12,293,620 |
| 3007220 | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.931 | 25,107,120 |
| 3034605 | Creatinine renal clearance/1.73 sq M in 2 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.930 | 0 |
| 3007659 | Creatinine renal clearance/1.73 sq M in 12 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.928 | 0 |
| 36660257 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.922 | 5,620,990 |
| 3016311 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.921 | 829,190 |
| 42869913 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among male population | LOINC | TRUE | mL/min | 0.919 | 16,400 |
| 3049187 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among non black population | LOINC | TRUE | mL/min | 0.917 | 119,983,520 |
| 3030104 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (Schwartz)/1.73 sq M | LOINC | TRUE | mL/min | 0.917 | 300,519,620 |
| 3022053 | Creatinine renal clearance/1.73 sq M in 4 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.914 | 0 |
| 3026583 | Creatinine renal clearance/1.73 sq M in 8 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.912 | 0 |
| 3029859 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Cystatin C-based formula/1.73 sq M | LOINC | TRUE | mL/min | 0.909 | 1,502,770 |
| 3048150 | Creatine kinase.MB [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 2,250 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.908 | 6,710 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.907 | 192,550 |
| 3025137 | Creatinine renal clearance/1.73 sq M in 6 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.907 | 0 |
| 3029829 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among female population | LOINC | TRUE | mL/min | 0.906 | 65,860 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3015531 | Creatine kinase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.905 | 0 |
| 3965683 | Creatine kinase.MB [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3053283 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among black population | LOINC | TRUE | mL/min | 0.900 | 147,119,300 |
| 3965919 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine, Cystatin C and Urea-based formula (CKiD)/1.73 sq M | LOINC | TRUE | mL/min | 0.899 | 0 |
| 3035532 | Creatinine renal clearance/1.73 sq M in Urine and Serum or Plasma collected for unspecified duration | LOINC | TRUE |  | 0.899 | 1,480 |
| 1619025 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.895 | 19,297,660 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3030282 | Creatine kinase.total/Creatine kinase.MB [Enzymatic activity ratio] in Blood | LOINC | TRUE | 1 | 0.893 | 0 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.893 | 17,660 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.885 | 1,900 |
| 3017250 | Creatinine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.884 | 35,760,710 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3040510 | Creatinine [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.879 | 0 |
| 3038830 | Creatinine [Moles/volume] in Urine --baseline | LOINC | TRUE | mmol/L | 0.878 | 0 |
| 3025909 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma by calculation | LOINC | TRUE | % | 0.875 | 2,001,260 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3015040 | Creatine kinase.BB/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.862 | 8,830 |
| 3007150 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.856 | 82,850 |
| 3008558 | Creatine kinase.MM/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.851 | 5,890 |
| 40762278 | Urea renal clearance/1.73 sq M in 24 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.839 | 0 |
| 3005770 | Creatinine renal clearance in 24 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.827 | 6,709,600 |
| 43054902 | Inulin renal clearance/1.73 sq M in Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.806 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8465 | kreatiinikinaasi,mb-alayksikkö | ug/l | ug/l | 516 | 446 | 100% | name+unit+values | 0 | [1.4, 1.8, 2.1, 2.4, 2.7, 3, 3.6, 4.2, 6.6] | AF[0,7] AM[0,7] | N[472];H[44] |  |  |  |  |  | Creatine kinase.MB [Mass/volume] in Serum or Plasma |
| 8466 | kreatiniini(4600p-krea) | umol/l | umol/l | 2462 | 1317 | 100% | name+unit+values | 0 | [59, 64, 68, 71, 75, 79, 84, 89, 98] | AF[50,90] AM[60,100] | N[2207];A[255] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 8467 | kreatiniini(krea) | umol/l | umol/l | 1301 | 960 | 95% | name+unit+values | 0 | [60, 64, 68, 72, 76, 81, 85, 90, 96] | AF[50,90] AM[60,100] | N[1164];A[137] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 8468 | kreatiniini(p-krea) | umol/l | umol/l | 1819 | 1178 | 99% | name+unit+values | 0 | [59, 64, 68, 72, 76, 81, 86, 91, 98] | AF[50,90] AM[60,100] | N[1595];A[224] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 8469 | kreatiniini(u-maniposat.) | mmol/l | mmol/l | 394 | 150 | 97% | name+unit+values | 0 | [1.6, 2.7, 3.9, 5.5, 7.3, 9.7, 11.7, 14.3, 17.1] |  |  |  |  |  |  |  | Creatinine [Moles/volume] in Urine |
| 8470 | kreatiniini,pika | umol/l | umol/l | 140 | 101 | 100% | name+unit+values | 0 | [35, 47, 53, 60, 65, 69, 77, 89, 110] | AF[50,90] AM[60,100] | N[77];L[41];H[22] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 8471 | kreatiniini,plasma |  |  | 502 | 409 | 100% | name | 100 |  |  |  |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 8472 | kreatiniini,plasmasta | umol/l | umol/l | 108 | 105 | 40% | name+unit+values | 0 | [54, 59, 64, 68, 71, 77, 83, 102, 231] | AF[50,90] AM[60,100] | N[80] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 8473 | kreatiniini,virtsasta | mmol/l | mmol/l | 114 | 82 | 86% | name+unit+values | 0 | [3.8, 4.3, 5, 5.5, 6.2, 7.1, 8.1, 10.7, 13.6] |  | N[40] |  |  |  |  |  | Creatinine [Moles/volume] in Urine |
| 8474 | kreatiniini,virtsasta(huumeseulonnanyhteydessä) | mmol/l | mmol/l | 874 | 756 | 99% | name+unit+values | 0 | [2.2, 3.1, 4.2, 5.5, 6.8, 8.5, 10.5, 13.2, 17.6] | AF[2.1,99999] AM[2.1,99999] | N[798];A[76] |  |  |  |  |  | Creatinine [Moles/volume] in Urine |
| 8475 | p-ck-mb | u/l | u/l | 109 | 100 | 41% | name+unit+values | 0 | [8, 10, 11, 12, 13, 14, 16, 18, 28] | AF[0,25] AM[0,15] | N[38];A[11] |  | P -Kreatiinikinaasi, MB-alayksikkö |  | Plasma |  | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma |
| 8476 | p-ck-mb |  |  | 128 | 113 | 48% | name+values | 7.03 | [10, 11, 11, 12, 13, 15, 16, 18, 20] | AF[0,25] AM[0,25] | A[6] |  | P -Kreatiinikinaasi, MB-alayksikkö |  | Plasma |  | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma |
| 8477 | p-ck-mbm | ug/l | ug/l | 78709 | 33519 | 97% | name+unit+values | 0.02 | [1.1, 1.5, 1.9, 2.2, 2.8, 3.4, 4.4, 7, 17] | AF[0,7] AM[0,7] MF[0,7] MM[0,7] | N[3712];A[13638];H[2733];HH[15] |  | P -Kreatiinikinaasi, MB-alayksikkö, massa |  | Plasma |  | Creatine kinase.MB [Mass/volume] in Serum or Plasma |
| 8478 | p-ck-mbm |  |  | 2434 | 2050 | 3% | name | 100 |  | AF[0,7] AM[0,7] MF[0,7] MM[0,7] | N[605];A[57] | ABOVE <1%, BELOW 83% | P -Kreatiinikinaasi, MB-alayksikkö, massa |  | Plasma |  | Creatine kinase.MB [Mass/volume] in Serum or Plasma |
| 8479 | p-krea+gfr,p-krea | umol/l | umol/l | 5036 | 713 | 99% | name+unit+values | 0 | [57, 63, 68, 72, 77, 83, 90, 100, 122] | AF[40,90] | N[3742];L[145];H[1149] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 8480 | p-krea+gfr,pt-gfre | ml/min/173m2 | ml/min/173m2 | 4246 | 664 | 99% | name+unit+values | 0 | [44, 55, 63, 69, 76, 81, 87, 92, 101] | AF[70,] AM[60,] | N[2465];L[1699] |  |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood |
| 8481 | p-krea+gfr,pt-gfre-md | ml/min/173m2 | ml/min/173m2 | 501 | 259 | 67% | name+unit+values | 0 | [40, 51, 58, 64, 70, 76, 82, 90, 103] | AF[60,] AM[60,] | N[270];L[169] |  |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)” |
| 8482 | p-krea+gfr,pt-gfre-md |  |  | 245 | 137 | 33% | name | 97.14 |  | AF[60,] | N[230];L[8] | ABOVE 94% |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)” |
| 8483 | p-krea+gfrviitasaar,p-krea | umol/l | umol/l | 258 | 171 | 100% | name+unit+values | 0 | [61, 66, 69, 73, 79, 84, 91, 102, 127] | AF[40,90] AM[60,100] | N[192];H[66] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 8484 | p-krea+gfrviitasaar,pt-gfre | ml/min/173m2 | ml/min/173m2 | 274 | 180 | 100% | name+unit+values | 0 | [38, 53, 60, 67, 74, 78, 83, 87, 93] | AF[60,] AM[60,] | N[178];L[96] |  |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood |
| 8485 | p-kreatiniini,plasmasta | umol/l | umol/l | 2364 | 1697 | 100% | name+unit+values | 0 | [54, 61, 67, 71, 76, 82, 90, 102, 130] | AF[50,90] | N[1614];H[578] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 8486 | p-kreatiniinitykslab | umol/l | umol/l | 932 | 840 | 100% | name+unit+values | 0 | [55, 60, 63, 66, 69, 72, 76, 80, 86] | AF[50,90] | N[860];A[72] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 8487 | p-kreatiniinitykslab(osat.) | umol/l | umol/l | 112 | 111 | 100% | name+unit+values | 0 | [55, 59, 62, 65, 68, 71, 74, 79, 83] |  | N[104];A[8] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 8488 | p-kreatiniinitykslab(sis.gfreepi) | umol/l | umol/l | 2157 | 1689 | 100% | name+unit+values | 0 | [56, 60, 63, 67, 69, 72, 76, 80, 87] | AF[50,90] | N[2004];A[153] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 8489 | pt-krea-cl | ml/s/173 | ml/s/173 | 185 | 142 | 25% | name+unit+values | 0 | [0.27, 0.4, 0.6, 0.7, 0.9, 1.03, 1.4, 1.68, 1.9] |  | A[126] |  | Pt-Kreatiniinin poistuma |  | Patient | Clearance | Creatinine renal clearance/1.73 sq M [Volume Rate/Area] in Urine and Serum or Plasma |
| 8490 | pt-krea-cl | ml/s/173m2 | ml/s/173m2 | 288 | 229 | 38% | name+unit+values | 0 | [0.13, 0.19, 0.3, 0.45, 0.92, 1.27, 1.58, 1.89, 2.42] |  | N[7];A[184] |  | Pt-Kreatiniinin poistuma |  | Patient | Clearance | Creatinine renal clearance/1.73 sq M [Volume Rate/Area] in Urine and Serum or Plasma |
| 8491 | pt-krea-cl |  |  | 191 | 140 | 25% | name | 71.2 |  | AF[1.2,2.1] | N[13];A[19];L[16] |  | Pt-Kreatiniinin poistuma |  | Patient | Clearance | Creatinine renal clearance/1.73 sq M [Volume Rate/Area] in Urine and Serum or Plasma |
| 8492 | s-ck-mb | % | % | 101 | 93 | 25% | name+unit+values | 0 | [1, 1, 1, 2, 2, 2, 3, 4, 6] |  | N[31] |  | S -Kreatiinikinaasi, MB-alayksikkö |  | Serum |  | Creatine kinase.MB/Creatine kinase.total [Ratio] in Serum or Plasma |
| 8493 | s-ck-mb | u/l | u/l | 232 | 218 | 58% | name+unit+values | 0 | [0, 0, 2, 3, 4, 5, 6, 8, 12] | AF[,13] | N[47] |  | S -Kreatiinikinaasi, MB-alayksikkö |  | Serum |  | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma |
| 8494 | u-kreatiini,virtsasta(u-intp) | mmol/l | mmol/l | 117 | 52 | 100% | name+unit | 0 |  |  | L[38] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 8495 | u-kreatiniini,virtsasta |  |  | 500 | 476 | 100% | name+values | 9.2 | [3.2, 3.9, 5, 5.8, 7, 8.4, 10.1, 11.9, 15] | AF[1.7,19.4] AM[2.3,23.5] | N[438];L[9];H[7] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 8496 | u-kreatiniini,virtsasta(huumeseulonnanyhteydessä) | mmol/l | mmol/l | 399 | 355 | 100% | name+unit+values | 0 | [2.1, 2.8, 3.7, 4.7, 6, 7.6, 9.6, 12.6, 16.6] | AF[2.1,99999] | N[365];A[34] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 8497 | u-kreatiniinimmol/l(u-albkre) | mmol/l | mmol/l | 1616 | 1116 | 99% | name+unit+values | 0 | [3.1, 4.1, 5, 5.8, 6.7, 7.8, 9.1, 10.68, 13.3] |  | N[32] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |

