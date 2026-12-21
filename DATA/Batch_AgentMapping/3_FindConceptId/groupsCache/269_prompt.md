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
Here is group 269.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010503 | CD19 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 208,520 |
| 3011412 | CD3 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 521,710 |
| 3019724 | CD34 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 8,190 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 158,057,640 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 184,384,600 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 280,827,340 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 263,055,230 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 276,690,310 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 162,710,420 |
| 3037577 | Monocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 68,730 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 67,064,170 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.948 | 9,813,340 |
| 3026397 | Monocytes+Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.942 | 40,970 |
| 3037194 | Monocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.941 | 2,971,760 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 36303864 | CD3+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.935 | 0 |
| 36305673 | CD3-CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.927 | 0 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.925 | 55,200 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.925 | 1,990,990 |
| 3028022 | Lymphocytes [#/volume] in Specimen by Automated count | LOINC | TRUE | 10*9/L | 0.923 | 13,629,720 |
| 36304682 | CD19+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.922 | 0 |
| 3033622 | Lymphocytes/Leukocytes in Specimen by Automated count | LOINC | TRUE | % | 0.920 | 353,140 |
| 36304345 | CD19+21- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.920 | 0 |
| 3045389 | CD34 cells [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*6/L | 0.918 | 4,080 |
| 44816730 | CD34 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.918 | 8,440 |
| 3032382 | CD3+TCR alpha beta+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.918 | 24,740 |
| 3038104 | Monocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.917 | 2,797,130 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.917 | 5,701,050 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.915 | 137,788,160 |
| 3039367 | Monocytes+Macrophages/Leukocytes in Blood | LOINC | TRUE | % | 0.914 | 0 |
| 40762240 | CD19+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.913 | 0 |
| 40762032 | CD34 cells [#/volume] in Body fluid | LOINC | TRUE | 10*6/L | 0.912 | 14,500 |
| 40763489 | CD19+CD103+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.912 | 0 |
| 3028167 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.911 | 1,335,590 |
| 3010993 | CD3 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.910 | 5,610 |
| 36303696 | CD19+CD27+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 40757349 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.908 | 1,059,540 |
| 3019424 | CD4+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 3025815 | CD19 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.907 | 187,610 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.907 | 213,920,280 |
| 3034793 | CD19 cells [#/volume] in Bone marrow | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 3965484 | CD3 cells [#/volume] in Blood from Donor | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 3013936 | CD3+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.905 | 14,500 |
| 3013432 | Monocytes+Macrophages/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.901 | 36,710 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 2,504,440 |
| 36305810 | CD19+CD27+IgD+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 36303232 | CD19+CD38+IgM- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.899 | 0 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 40762156 | Lymphocyte proliferation panel - Blood | LOINC | TRUE |  | 0.896 | 0 |
| 3026471 | CD8+CD11b+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.896 | 0 |
| 3046553 | Variant lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.895 | 4,030 |
| 3018500 | CD3-CD16+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.894 | 0 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.892 | 85,270 |
| 3004411 | Monocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.892 | 79,190 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 3013191 | CD2 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.890 | 15,270 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.890 | 1,809,660 |
| 3000713 | CD3+IL2R1+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.888 | 0 |
| 3031141 | Monocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 1,329,820 |
| 3023256 | CD34 cells/cells in Blood | LOINC | TRUE | % | 0.887 | 25,530 |
| 3028502 | Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.887 | 8,950 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.886 | 220,887,590 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 3031781 | Immature monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 3024672 | CD33 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.883 | 0 |
| 3035479 | CD8+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.882 | 0 |
| 44787042 | Monocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3017295 | CD8+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.880 | 9,240 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 40763883 | CD8-CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.878 | 29,500 |
| 3006178 | CD8+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 0 |
| 3002234 | CD8+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 3,720 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.875 | 0 |
| 3010834 | Platelets [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.874 | 296,530 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.874 | 11,540 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.873 | 11,070 |
| 3016761 | CD8+CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 2,960 |
| 3013084 | Monocytes Abnormal/Leukocytes in Blood | LOINC | TRUE | % | 0.872 | 0 |
| 3026022 | CD4+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 0 |
| 1175938 | Lymphocyte subset and B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.871 | 0 |
| 43055371 | Lymphocytes/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.870 | 1,670 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 3019402 | Monocytes Abnormal/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 3007300 | CD1 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 3013942 | Lymphocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.868 | 11,050 |
| 3031793 | Immature monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.868 | 0 |
| 3003410 | CD8+CD28+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 3026710 | Lymphocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*6/L | 0.866 | 14,860 |
| 3030357 | Immature monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.866 | 0 |
| 3034458 | CD4+CD45RA+ cells/CD8 Cells [# Ratio] in Blood | LOINC | TRUE |  | 0.866 | 0 |
| 3012671 | Monocytes+Macrophages/Leukocytes in Body fluid | LOINC | TRUE | % | 0.866 | 34,270 |
| 3026260 | Monocytes Abnormal [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.865 | 7,850 |
| 3045776 | CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.864 | 1,500 |
| 3031586 | Platelets [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.863 | 9,187,420 |
| 3011429 | Monocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.863 | 10,660 |
| 3043387 | Monocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.862 | 78,870 |
| 3031368 | Variant lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.862 | 287,160 |
| 40762014 | CD4+CD45RO+ cells/CD3+CD4+ (T4 helper) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.861 | 0 |
| 3028920 | Lymphocytes Immunoblastic [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.861 | 0 |
| 3042424 | Monocytoid cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.860 | 17,060 |
| 44787043 | Monocytes/Leukocytes in Cord blood | LOINC | TRUE | % | 0.860 | 0 |
| 3003611 | Monocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.859 | 67,380 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.858 | 0 |
| 37174054 | CD4/CD8 ratio in blood | SNOMED | TRUE |  | 0.858 | 0 |
| 3031805 | Promonocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.858 | 66,730 |
| 3003540 | Lymphocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.856 | 88,370 |
| 3011211 | CD41 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 3035166 | CD4+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 36203592 | CD3+CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 3023834 | CD24 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 40763512 | CD4+ CD26- Cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 3025183 | CD4+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.848 | 6,570 |
| 3015233 | Abnormal lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.848 | 5,924,150 |
| 21493690 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Blood | LOINC | TRUE |  | 0.844 | 0 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.842 | 3,530 |
| 36032071 | CD34 cells [#] in Blood product unit | LOINC | TRUE | 10*6 | 0.842 | 0 |
| 37021413 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood by Rapid immunoassay | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 3040525 | Monocytes+Macrophages/Leukocytes in Bone marrow | LOINC | TRUE | % | 0.841 | 0 |
| 40759893 | Lymphocytes/Leukocytes in Tissue | LOINC | TRUE | % | 0.841 | 0 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.840 | 368,958,620 |
| 1616298 | Platelets [#/volume] in Blood by Automated count.optical | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 3026462 | Lymphocytes clefted/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 0 |
| 3010636 | Monocytes+Macrophages/Leukocytes in Specimen | LOINC | TRUE | % | 0.837 | 0 |
| 3041073 | Monocytes+Macrophages/Leukocytes in Tissue | LOINC | TRUE | % | 0.837 | 0 |
| 3014859 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Body fluid | LOINC | TRUE |  | 0.835 | 0 |
| 3028895 | Lymphoblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.830 | 1,750 |
| 3041326 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Tissue | LOINC | TRUE |  | 0.829 | 0 |
| 646144 | Platelets [Measurement] in Blood | LOINC | FALSE |  | 0.826 | 0 |
| 3039827 | Platelets [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.826 | 11,552,610 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.823 | 0 |
| 21493687 | Lymphocyte TCR gamma delta and alpha beta subsets panel - Blood | LOINC | TRUE |  | 0.815 | 0 |
| 3020073 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Specimen | LOINC | TRUE |  | 0.814 | 71,700 |
| 40768448 | T-cell subsets CD4 and CD8 panel - Blood | LOINC | TRUE |  | 0.805 | 21,710 |
| 44787107 | Platelets [#/volume] in Capillary blood by Manual count | LOINC | TRUE | 10*9/L | 0.805 | 0 |
| 3043219 | CD3 cells/CD4 cells [# Ratio] in Specimen | LOINC | TRUE |  | 0.800 | 0 |
| 3015209 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Bone marrow | LOINC | TRUE | % | 0.796 | 0 |
| 3028975 | Lymphocyte proliferation.beryllium stimulation panel - Blood | LOINC | TRUE |  | 0.796 | 0 |
| 3037816 | CD4+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.792 | 33,660 |
| 40768447 | T-cell helper (CD4) subset panel - Blood | LOINC | TRUE |  | 0.783 | 14,730 |
| 4293725 | Lymphocyte subsets | SNOMED | TRUE |  | 0.778 | 0 |
| 3964960 | Lymphocyte TCR alpha beta double negative subsets panel - Blood | LOINC | TRUE |  | 0.751 | 0 |
| 1176291 | B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.744 | 0 |
| 3965374 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.741 | 0 |
| 42870522 | Lymphocyte proliferation antigen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.738 | 0 |
| 42870519 | Lymphocyte proliferation mitogen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.728 | 0 |
| 3031908 | Lymphocyte proliferation stimulated by phytohemagglutinin in Blood | LOINC | TRUE | 1 | 0.711 | 0 |
| 3040037 | Lymphocyte proliferation [Interpretation] in Blood | LOINC | TRUE |  | 0.707 | 1,210 |
| 3047019 | Lymphocyte proliferation stimulated by 2.0 ug phytohemagglutinin in Blood | LOINC | TRUE | /min | 0.701 | 0 |
| 4098187 | Lymphocyte proliferation test | SNOMED | TRUE |  | 0.700 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11675 | b-lcd34 | e6/l | e6/l | 264 | 88 | 32% | name+unit+values | 0 | [3, 7, 11, 14, 18, 24, 31, 43, 64] |  |  |  | B -Leukosyytit, CD34 alaluokka |  | Blood |  | CD34 cells [#/volume] in Blood |
| 11676 | b-lcd34 | e9/l | e9/l | 494 | 309 | 60% | name+unit+values | 0 | [0.006, 0.013, 0.02, 0.029, 0.036, 0.049, 0.07, 0.095, 0.131] |  | N[180] |  | B -Leukosyytit, CD34 alaluokka |  | Blood |  | CD34 cells [#/volume] in Blood |
| 11677 | b-ly-s |  |  | 169 | 100 | 100% | name | 100 |  |  | N[44] |  | B -Lymfosyytit, stimulaatiokoe |  | Blood | Stimulation, stimulated | Lymphocyte stimulation panel - Blood |
| 11678 | b-lycd4 |  |  | 530 | 240 | 100% | name | 100 |  |  |  |  | B -Lymfosyytti CD4-alaluokka |  | Blood |  | CD4 cells [#/volume] in Blood |
| 11679 | b-lydiff |  |  | 5829 | 2579 | 100% | name | 100 |  |  | N[14] |  | B -Lymfosyytit, erittely |  | Blood |  | Lymphocyte subset panel - Blood |
| 11680 | b-lymfosyytit,3-osa | e9/l | e9/l | 3038 | 2437 | 100% | name+unit+values | 0 | [1.1, 1.3, 1.5, 1.7, 1.8, 2, 2.2, 2.4, 2.8] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] | N[2477];L[472];H[50] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood by Automated count |
| 11681 | b-lymfosyytit,abs | e9/l | e9/l | 4366 | 3484 | 100% | name+unit+values | 0 | [1.13, 1.37, 1.56, 1.73, 1.9, 2.08, 2.29, 2.57, 3.08] | AF[1.3,3.6] AM[1.3,3.6] | N[3435];L[696];H[217] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 11682 | b-lymfosyytit,b-cd19-solut | e6/l | e6/l | 235 | 171 | 60% | name+unit+values | 0 | [16, 29, 47, 71, 97, 156, 221, 286, 441] |  | N[41];A[83];L[17] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 11683 | b-lymfosyytit,b-cd19-solut |  |  | 155 | 83 | 40% | name | 100 |  |  | A[105];L[37] | BELOW 92% |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 11684 | b-lymfosyytit,t-cd3-solut | e6/l | e6/l | 377 | 209 | 97% | name+unit+values | 0 | [460, 624, 841, 1030, 1196, 1366, 1607, 1778, 2352] |  | N[65];A[84];L[34] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 11685 | b-lymfosyytit,t-cd4-solut | e6/l | e6/l | 444 | 250 | 97% | name+unit+values | 0 | [195, 291, 376, 491, 611, 717, 839, 1071, 1354] |  | N[61];A[126];L[65] |  |  |  | Blood |  | CD4 cells [#/volume] in Blood |
| 11686 | b-lymfosyytit,t-cd8-solut | e6/l | e6/l | 377 | 209 | 97% | name+unit+values | 0 | [169, 252, 307, 384, 475, 575, 664, 805, 1039] |  | N[87];A[71];L[7];H[6] |  |  |  | Blood |  | CD8 cells [#/volume] in Blood |
| 11687 | b-lymfosyytitsuhde | % | % | 576 | 487 | 100% | name+unit+values | 0 | [18, 23, 25, 28, 30, 33, 36, 39, 44] | AF[20,45] AM[20,45] MF[17,51] MM[17,57] | N[469];L[71];H[36] |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 11688 | b-lymfosyyttienerittely |  |  | 187 | 106 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Lymphocyte subset panel - Blood |
| 11689 | b-monos | % | % | 21583 | 13919 | 1% | name+unit+values | 0 | [5.9, 7, 7.6, 8.1, 9, 9.7, 10.4, 11.4, 13] | AF[1,11] AM[1,11] MF[1,11] MM[2,12] | N[1142];A[127];L[14];H[3958] |  | B -Monosyytit |  | Blood |  | Monocytes/100 leukocytes in Blood |
| 11690 | b-monos | e9/l | e9/l | 1432238 | 222713 | 97% | name+unit+values | 0.02 | [0.33, 0.4, 0.47, 0.51, 0.57, 0.62, 0.7, 0.8, 0.94] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] MM[0.2,0.8] | N[360186];A[169170];L[8891];H[100118] |  | B -Monosyytit |  | Blood |  | Monocytes [#/volume] in Blood |
| 11691 | b-monos |  |  | 21037 | 8023 | 1% | name | 100 |  | AF[0.2,0.8] AM[0.2,0.8] MF[0,0.5] MM[0,0.5] | N[1446];A[1019];L[121];H[6] |  | B -Monosyytit |  | Blood |  | Monocytes [#/volume] in Blood |
| 11692 | b-monosyytit | e9/l | e9/l | 70566 | 22372 | 97% | name+unit+values | 0 | [0.35, 0.41, 0.47, 0.51, 0.57, 0.62, 0.69, 0.77, 0.9] | AF[0.2,0.8] AM[0.2,0.8] MM[0.2,0.8] | N[4998];A[12493];H[147] |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 11693 | b-monosyytit |  |  | 2274 | 789 | 3% | name | 100 |  | AF[0.2,0.8] AM[0.2,0.8] | N[33] |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 11694 | b-monosyytitsuhde | % | % | 576 | 487 | 100% | name+unit+values | 0 | [6, 7, 7, 8, 8, 9, 10, 10, 12] | AF[1,11] AM[1,11] MF[4,12] MM[4,12] | N[500];H[65] |  |  |  | Blood |  | Monocytes/100 leukocytes in Blood |
| 11695 | b-trom | % | % | 136 | 51 | 0% | name+unit | 0 |  |  | H[14] |  | B -Trombosyytit |  | Blood |  | Platelets [#/volume] in Blood |
| 11696 | b-trom | e9/l | e9/l | 11114776 | 474121 | 99% | name+unit+values | 0.03 | [153, 186, 209, 228, 247, 267, 291, 322, 375] | AF[150,360] AM[150,360] MF[200,450] MM[200,450] | N[2660250];A[1545739];AA[135];L[327017];LL[18226];H[464858];HH[546] |  | B -Trombosyytit |  | Blood |  | Platelets [#/volume] in Blood |
| 11697 | b-trom |  |  | 95455 | 41460 | 1% | name | 100 |  | AF[150,360] AM[150,360] MF[200,450] MM[200,450] | N[2777];A[12845];AA[19];L[240];LL[21];H[41] | BELOW <1% | B -Trombosyytit |  | Blood |  | Platelets [#/volume] in Blood |
| 11698 | b-trombosyytit | e9/l | e9/l | 521205 | 104359 | 99% | name+unit+values | 0 | [156, 186, 208, 227, 246, 265, 288, 318, 367] | AF[150,360] AM[150,360] MF[150,360] MM[150,360] | N[107027];A[79724];L[9727];LL[191];H[12317] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 11699 | b-trombosyytit |  |  | 3995 | 2443 | 1% | name | 100 |  | AF[150,360] AM[150,360] | N[159];A[74] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 11700 | b-trombosyytit,sitraattiveri | e9/l | e9/l | 177 | 101 | 88% | name+unit+values | 0 | [24, 43, 66, 79, 96, 113, 132, 165, 219] |  |  |  |  |  | Blood |  | Platelets [#/volume] in Citrated blood |
| 11701 | b-trombosyytit-pvk:nosana | e9/l | e9/l | 337 | 236 | 100% | name+unit+values | 0 | [200, 224, 241, 254, 265, 283, 298, 322, 343] | AF[150,360] AM[150,360] | N[315];A[22] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 11702 | l-lymfosyytit(l-ly) | % | % | 443 | 369 | 100% | name+unit+values | 0.23 | [19, 24, 27, 30, 32, 34, 38, 40, 45] | AF[20,45] | N[364];L[41] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 11703 | l-monos | % | % | 476373 | 89779 | 98% | name+unit+values | 0.06 | [5.2, 7, 7.5, 8, 9, 10, 10.2, 11.8, 13] | AF[3,11] AM[3,11] MF[0,5] MM[0,5] | N[23508];A[90768];L[1503];H[13803];HH[43] |  |  | Monosyytit | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 11704 | l-monos | e9/l | e9/l | 2593 | 806 | 1% | name+unit+values | 0 | [0.33, 0.39, 0.45, 0.5, 0.54, 0.59, 0.65, 0.73, 0.87] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] | N[70];A[337] |  |  | Monosyytit | Leukocyte |  | Monocytes [#/volume] in Blood |
| 11705 | l-monos |  |  | 6246 | 3467 | 1% | name | 100 |  | AF[4,12] AM[4,12] MF[4,12] MM[0,5] | N[175];A[957] |  |  | Monosyytit | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 11706 | l-monosyytit | % | % | 103590 | 28378 | 100% | name+unit+values | 0 | [5, 7, 7.5, 8, 9, 10, 10.5, 12, 13.1] | AF[1,11] AM[1,11] MF[1,11] MM[1,11] | N[51550];A[23019];L[164];H[1222] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 11707 | l-monosyytit |  |  | 301 | 206 | 0% | name | 100 |  | AF[1,11] AM[1,11] | N[131] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 11708 | l-monosyytit(l-mono) | % | % | 443 | 369 | 100% | name+unit+values | 0.23 | [6, 7, 7, 8, 9, 9, 10, 11, 12] | AF[2,12] | N[411] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 11709 | l-monosyytit+muut | % | % | 357 | 323 | 100% | name+unit+values | 0 | [5.2, 7, 8, 8, 9.8, 10.4, 11, 13, 15] | AF[1,18] | N[335] |  |  |  | Leukocyte |  | Monocytes+Other cells/100 leukocytes in Blood |
| 11710 | l-monosyytti | % | % | 29910 | 9091 | 99% | name+unit+values | 0 | [6, 7, 7, 8, 9, 9, 10, 11, 13] | AF[3,11] AM[3,11] | A[6007] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 11711 | l-monosyytti |  |  | 197 | 149 | 1% | name | 70.56 |  | AF[3,11] AM[3,11] | A[58] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 11712 | li-monos | % | % | 309 | 184 | 80% | name+unit+values | 0 | [1, 3, 5, 7, 9, 11, 14, 20, 30] |  |  |  |  | Monosyytit | Cerebrospinal fluid |  | Monocytes/100 leukocytes in Cerebral spinal fluid |
| 11713 | ly-lymfosyytit,t-cd4/cd8-suhde |  |  | 390 | 211 | 100% | name+values | 74.36 | [0.5, 0.7, 1, 1.1, 1.2, 1.5, 1.7, 2.3, 2.8] |  | N[78];A[83];L[13];H[9] |  |  |  | Lymphocyte |  | CD4 cells/CD8 cells [# Ratio] in Blood |
| 11714 | lymfosyytit,3-osa | % | % | 3040 | 2438 | 100% | name+unit+values | 0 | [16.5, 20.8, 24.4, 27, 29.7, 32.1, 34.7, 37.5, 41.8] | AF[20,45] AM[20,45] MF[13,45] MM[13,48] | N[2338];L[529];H[173] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 11715 | lymfosyytit,5-osa | % | % | 6309 | 5173 | 100% | name+unit+values | 0 | [20.1, 24.3, 27, 29.5, 31.8, 33.8, 36.4, 39.5, 43.9] | AF[20,45] AM[20,45] | N[5192];L[612];H[505] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 11716 | lymfosyytit,erittely |  |  | 202 | 85 | 100% | name | 100 |  |  | N[17] |  |  |  |  |  | Lymphocyte subset panel - Blood |
| 11717 | lymfosyytit-osuus | % | % | 3051 | 2581 | 99% | name+unit+values | 0 | [21, 25, 28, 30, 32, 35, 37, 40, 45] | AF[20,45] AM[20,45] | N[2531];A[203];L[180] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 11718 | lymfosyytitosuus | % | % | 6381 | 4898 | 100% | name+unit+values | 0 | [20, 24, 26, 28, 31, 33, 36, 38, 43] | AF[20,45] AM[20,45] | N[5360];L[636] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 11719 | monos | % | % | 27793 | 14668 | 99% | name+unit+values | 0 | [6, 6.9, 7.4, 8, 8.5, 9, 9.8, 10.6, 12] | AF[2,10] AM[2,10] MF[2,10] MM[2,10] | N[6320];L[50];H[6558] |  |  | Monosyytit |  |  | Monocytes/100 leukocytes in Blood |
| 11720 | monos |  |  | 335 | 198 | 1% | name+values | 33.43 | [10.2, 10.5, 11, 11, 11, 12, 12, 13, 15] | AF[2,10] AM[2,10] | A[113];L[18];H[124] |  |  | Monosyytit |  |  | Monocytes/100 leukocytes in Blood |
| 11721 | monosyytit | % | % | 32748 | 11453 | 99% | name+unit+values | 0 | [5, 7, 7, 8, 9, 9, 10, 11, 13] | AF[3,11] AM[3,11] MF[0,5] MM[0,5] | N[24939];A[981];L[598];H[5114] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 11722 | monosyytit | e9/l | e9/l | 104 | 89 | 0% | name+unit+values | 0 | [0.29, 0.32, 0.36, 0.38, 0.45, 0.5, 0.53, 0.59, 0.74] | AF[0.2,0.8] AM[0.2,0.8] | N[90];A[8] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 11723 | monosyytit |  |  | 247 | 184 | 1% | name | 91.09 |  |  | N[26] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 11724 | monosyytit,5-osa | % | % | 6309 | 5174 | 100% | name+unit+values | 0 | [5.8, 6.5, 7.1, 7.6, 8.1, 8.7, 9.3, 10.1, 11.4] | AF[2,10] AM[2,10] | N[5023] |  |  |  |  |  | Monocytes/100 leukocytes in Blood by Automated count |
| 11725 | monosyytit-osuus | % | % | 2965 | 2517 | 99% | name+unit+values | 0 | [6, 7, 7, 8, 8, 9, 9.7, 10, 12] | AF[1,11] AM[1,11] | N[2676];H[167] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 11726 | monosyytit/tvk | e9/l | e9/l | 221 | 139 | 92% | name+unit+values | 0 | [0.2, 0.3, 0.3, 0.3, 0.4, 0.4, 0.4, 0.5, 0.6] | AF[0.2,0.8] AM[0.2,0.8] |  |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 11727 | monosyytitosuus | % | % | 6381 | 4898 | 100% | name+unit+values | 0 | [6, 7, 7, 8, 8, 9, 9, 10, 12] | AF[2,12] AM[2,12] | N[5944];H[426] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 11728 | trombosyytit | e9/l | e9/l | 16886 | 4694 | 99% | name+unit+values | 0 | [167, 194, 215, 234, 252, 270, 292, 320, 364] | AF[150,360] | N[3687];A[2795] |  |  |  |  |  | Platelets [#/volume] in Blood |
| 11729 | trombosyytit,sitraattiveri | e9/l | e9/l | 217 | 85 | 79% | name+unit+values | 0 | [48, 59, 78, 96, 123, 141, 160, 178, 227] | AF[150,360] AM[150,360] | N[25];A[106];L[35] |  |  |  |  |  | Platelets [#/volume] in Citrated blood |
| 11730 | trombosyytit,verestä |  |  | 110 | 68 | 100% | name | 100 |  |  |  |  |  |  |  |  | Platelets [#/volume] in Blood |
| 11731 | trombosyytit/pvk | e9/l | e9/l | 7289 | 3096 | 100% | name+unit+values | 0 | [195, 218, 235, 249, 264, 279, 295, 317, 350] | AF[150,360] AM[150,360] | N[6570];A[719] |  |  |  |  |  | Platelets [#/volume] in Blood |

