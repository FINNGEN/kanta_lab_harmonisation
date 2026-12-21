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
Here is group 108.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 280,827,340 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 184,384,600 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 5,701,050 |
| 3004437 | Lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 61,580 |
| 3005532 | Lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 80,160 |
| 3003329 | Lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 50,660 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 1.000 | 20,300 |
| 4172830 | Waist circumference | SNOMED | TRUE |  | 1.000 | 473,020 |
| 3003540 | Lymphocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.939 | 88,370 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 3002006 | Lymphocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.936 | 135,040 |
| 3020927 | Lymphocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.931 | 113,720 |
| 3002328 | Lymphocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.930 | 95,650 |
| 1092204 | Epithelial cells.squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.927 | 0 |
| 3013942 | Lymphocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.924 | 11,050 |
| 3009220 | Epithelial cells.squamous [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.921 | 4,177,890 |
| 3033622 | Lymphocytes/Leukocytes in Specimen by Automated count | LOINC | TRUE | % | 0.920 | 353,140 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.920 | 58,800 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.914 | 23,920 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.911 | 667,050 |
| 3043989 | Variant lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.909 | 21,010 |
| 3046317 | Variant lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.905 | 3,660 |
| 3016304 | Abnormal lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.904 | 0 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.903 | 158,057,640 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.902 | 0 |
| 3046289 | Variant lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.901 | 18,630 |
| 3020392 | Lymphocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.898 | 1,400 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 44786796 | Mononuclear cells [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.895 | 0 |
| 3021753 | Lymphocytes clefted/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.893 | 0 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.890 | 1,809,660 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,990,990 |
| 3000518 | Abnormal lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.888 | 49,270 |
| 1092089 | Epithelial cells.squamous [Presence] in Urine | LOINC | TRUE |  | 0.887 | 0 |
| 3029162 | Epithelial cells.squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.887 | 6,848,910 |
| 3021876 | Lymphocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.887 | 45,070 |
| 3028895 | Lymphoblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.886 | 1,750 |
| 1092035 | Epithelial cells.squamous [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.886 | 0 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 1092420 | Epithelial cells.non-squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.885 | 0 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.883 | 0 |
| 3029879 | Epithelial cells.squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.881 | 208,750 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3020853 | Mononuclear cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.877 | 48,480 |
| 44816740 | Lymphocytes/cells in Lymph node by Manual count | LOINC | TRUE | % | 0.877 | 0 |
| 42868524 | Mononuclear cells/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.876 | 0 |
| 3030833 | Lymphocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.876 | 7,670 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.874 | 11,540 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.873 | 27,380 |
| 3016751 | Abnormal lymphocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.871 | 0 |
| 3030845 | Lymphocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.870 | 3,820 |
| 3032064 | Lymphocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.865 | 4,660 |
| 3031368 | Variant lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.862 | 287,160 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.861 | 88,370 |
| 1761806 | Plasma cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.861 | 0 |
| 3041920 | Lymphocytes/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.859 | 6,270 |
| 3024595 | Lymphocytes/Leukocytes in Sputum | LOINC | TRUE | % | 0.857 | 0 |
| 3046731 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.857 | 154,750 |
| 3040477 | Monocytes/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.856 | 0 |
| 3015233 | Abnormal lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.855 | 5,924,150 |
| 3007357 | Lymphoma cells/Leukocytes in Blood | LOINC | TRUE | % | 0.852 | 0 |
| 1091537 | Epithelial cells.squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.852 | 0 |
| 3001008 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.850 | 11,910,750 |
| 3047166 | Epithelial cells [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.847 | 162,840 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.846 | 2,680 |
| 3041412 | Epithelial cells.non-squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.845 | 186,910 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.844 | 0 |
| 40759893 | Lymphocytes/Leukocytes in Tissue | LOINC | TRUE | % | 0.841 | 0 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 3,530 |
| 3026462 | Lymphocytes clefted/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 0 |
| 3040549 | Epithelial cells.squamous [Presence] in Urine by Automated | LOINC | TRUE |  | 0.839 | 833,830 |
| 3030306 | Epithelial cells.non-squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.838 | 33,740 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.832 | 139,050 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.832 | 211,150 |
| 3008325 | Epithelial cells.squamous [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.830 | 3,252,920 |
| 1092007 | Epithelial cells.non-squamous [Presence] in Urine | LOINC | TRUE |  | 0.829 | 0 |
| 903122 | Waist circumference location | PPI | FALSE |  | 0.821 | 0 |
| 3031745 | Lymphocytes Plasmacytoid/Leukocytes in Blood | LOINC | TRUE | % | 0.820 | 20,370 |
| 3013498 | Variant lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.818 | 7,261,480 |
| 4245376 | Abdominal circumference | SNOMED | TRUE |  | 0.806 | 534,530 |
| 1091041 | Epithelial cells.non-squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.805 | 0 |
| 40759238 | Waist Circumference by WHI | LOINC | TRUE |  | 0.801 | 0 |
| 36303790 | Epithelial cells [Presence] in Urine | LOINC | TRUE |  | 0.796 | 34,860 |
| 1092033 | Epithelial cells [Presence] in Urine sediment | LOINC | TRUE |  | 0.783 | 0 |
| 40483362 | Measurement of circumference of waist | SNOMED | TRUE |  | 0.773 | 754,130 |
| 37160496 | Waist circumference at narrowest point | SNOMED | TRUE |  | 0.772 | 0 |
| 40759235 | Waist Circumference by NHANES | LOINC | TRUE |  | 0.767 | 0 |
| 648800 | Abdomen Circumference | LOINC | FALSE |  | 0.762 | 0 |
| 40759236 | Waist Circumference by NCFS | LOINC | TRUE |  | 0.757 | 0 |
| 1616635 | Waist circumference score for risk calculation | LOINC | TRUE |  | 0.751 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4851 | -lymph | % | % | 1159 | 333 | 100% | name+unit+values | 0 | [0.167, 0.216, 0.245, 0.272, 0.298, 0.322, 0.352, 0.383, 0.424] |  | A[251] |  |  |  |  |  | Lymphocytes/Leukocytes in Blood |
| 4852 | as-lymf |  |  | 166 | 62 | 71% | name | 100 |  |  |  |  |  |  | Ascitic fluid |  | Lymphocytes/100 leukocytes in Peritoneal fluid |
| 4853 | b-lym | % | % | 2560 | 1108 | 51% | name+unit+values | 0 | [16, 20, 23, 26, 29, 32, 36, 40, 46] | AF[20,45] AM[20,45] MF[20,45] | A[807] |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 4854 | b-lym | e9/l | e9/l | 2469 | 1034 | 49% | name+unit+values | 0 | [0.98, 1.21, 1.42, 1.61, 1.82, 2.05, 2.32, 2.66, 3.24] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] | A[767] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 4855 | b-lymf | % | % | 4435 | 971 | 1% | name+unit+values | 0 | [15.6, 20.1, 23.6, 26.6, 29.1, 32, 35, 38.4, 43] | AF[20,45] AM[20,45] | A[596] |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 4856 | b-lymf | e9/l | e9/l | 293224 | 54598 | 98% | name+unit+values | 0.1 | [0.87, 1.14, 1.36, 1.56, 1.75, 1.95, 2.2, 2.5, 3] | AF[1.2,3.5] AM[1.2,3.5] MF[1,4.5] MM[1,4.5] | N[15363];A[56351];L[15855];H[4091] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 4857 | b-lymf |  |  | 2934 | 1772 | 1% | name | 100 |  | AF[1.2,3.5] AM[1.2,3.5] MF[1,4.5] MM[1,4.5] | N[29];A[58];L[11] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 4858 | b-lymf-m | % | % | 131 | 63 | 90% | name+unit+values | 0 | [13, 20, 27, 36, 42, 46, 52, 61, 68] |  | A[61] |  |  |  | Blood | Supine (lying down) | Lymphocytes/100 leukocytes in Blood by Manual count |
| 4859 | b-lymfo | e9/l | e9/l | 324 | 216 | 79% | name+unit+values | 0 | [1.14, 1.46, 1.66, 1.85, 1.99, 2.16, 2.26, 2.44, 2.66] |  | A[10] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 4860 | b-lymfos | % | % | 173 | 146 | 1% | name+unit+values | 0 | [23.1, 27.5, 29.4, 31.1, 33.6, 36.2, 39.2, 41.6, 47.3] |  |  |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 4861 | b-lymfos | e9/l | e9/l | 25991 | 10225 | 99% | name+unit+values | 0 | [0.92, 1.15, 1.34, 1.51, 1.68, 1.87, 2.09, 2.38, 2.88] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] | A[8139] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 4862 | b-lymfosy | e9/l | e9/l | 7752 | 6035 | 100% | name+unit+values | 0 | [1.2, 1.4, 1.6, 1.77, 1.9, 2.1, 2.3, 2.5, 2.9] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] MM[1.3,3.6] | L[965];H[221] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 4863 | b-lyp | % | % | 175 | 153 | 100% | name+unit+values | 0 | [17, 22, 26, 29, 33, 36, 39, 42, 46] |  | L[18];H[22] |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 4864 | l-lym | % | % | 178 | 152 | 100% | name+unit+values | 0 | [18.4, 23, 26.1, 29, 30, 33, 35, 40, 44] | AF[20,40] AM[20,40] | N[19];A[14];L[15];H[13] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 4865 | l-lymf | % | % | 312096 | 57895 | 99% | name+unit+values | 0.09 | [12, 18, 21, 25, 28, 31, 34, 38, 44] | AF[23,53] AM[23,53] MF[25,45] MM[25,45] | N[18595];A[83799];L[21243];H[2247] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 4866 | l-lymf | e9/l | e9/l | 2327 | 847 | 1% | name+unit+values | 0 | [1.05, 1.39, 1.62, 1.82, 2.03, 2.23, 2.46, 2.77, 3.31] | AF[1.2,3.5] AM[1.2,3.5] MF[1.2,3.5] | N[94];A[513] |  |  |  | Leukocyte |  | Lymphocytes [#/volume] in Blood |
| 4867 | l-lymf |  |  | 2024 | 1462 | 1% | name | 100 |  | AF[23,53] AM[23,53] MF[25,45] | N[72];A[57];L[6] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 4868 | l-lymf(a) | % | % | 681212 | 85653 | 99% | name+unit+values | 0 | [12, 17, 21, 24, 27, 30, 34, 38, 44] | AF[20,45] AM[20,45] MF[13,48] MM[13,48] | N[206402];A[96570];L[107655];H[31236] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 4869 | l-lymf(a) |  |  | 3488 | 1313 | 1% | name | 100 |  | AF[20,45] AM[20,45] MM[13,48] | N[1062];A[44];L[11] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 4870 | l-lymf-hy | % | % | 146 | 123 | 100% | name+unit+values | 1.37 | [12, 16, 20, 23, 26, 28, 32, 35, 41] |  | A[50] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 4871 | l-lymf-kd | % | % | 111 | 56 | 100% | name+unit | 0 |  | AM[20,45] | N[80];L[14];H[17] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 4872 | l-lymf-m | % | % | 6722 | 2040 | 90% | name+unit+values | 0 | [8, 13, 20, 27, 34, 40, 47, 56, 69] | AF[18,52] AM[18,52] | N[15];A[3337] |  |  |  | Leukocyte | Supine (lying down) | Lymphocytes/100 leukocytes in Blood by Manual count |
| 4873 | l-lymf-m |  |  | 767 | 353 | 10% | name+values | 47.98 | [12, 21, 31, 42, 51, 61.5, 70, 75, 84] | AF[18,52] AM[18,52] | N[46];A[481] |  |  |  | Leukocyte | Supine (lying down) | Lymphocytes/100 leukocytes in Blood by Manual count |
| 4874 | l-lymfos | % | % | 105186 | 22513 | 100% | name+unit+values | 0 | [13, 18, 21, 24, 27, 30, 33, 36, 42] | AF[20,45] AM[20,45] MF[20,45] MM[20,45] | A[32488] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 4875 | l-lymfos |  |  | 303 | 215 | 0% | name | 100 |  | AF[20,45] AM[20,45] | A[8] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 4876 | lym | % | % | 687 | 115 | 50% | name+unit+values | 0 | [18.9, 22.4, 27.2, 29.8, 32.6, 36.2, 39.7, 43.8, 48.2] |  | A[93] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 4877 | lym | e9/l | e9/l | 690 | 113 | 50% | name+unit+values | 0 | [1.2, 1.4, 1.6, 1.8, 2, 2.4, 2.9, 3.2, 3.7] |  |  |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 4878 | lymf | % | % | 60722 | 17633 | 74% | name+unit+values | 0 | [13, 18, 22, 25, 28, 31, 34, 38, 43] | AF[20,45] AM[20,45] MF[20,45] MM[20,45] | N[7642];A[17179];L[1907];H[642] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 4879 | lymf | e9/l | e9/l | 20585 | 8761 | 25% | name+unit+values | 0 | [0.99, 1.22, 1.42, 1.6, 1.79, 1.98, 2.21, 2.5, 3] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] MM[1.3,3.6] | N[173];A[5839];L[13] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 4880 | lymf |  |  | 269 | 194 | 0% | name | 100 |  | AF[20,45] AM[20,45] | N[16] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 4881 | lymfo | % | % | 7686 | 5975 | 100% | name+unit+values | 0 | [17, 21, 25, 27, 30, 33, 35, 38, 43] | AF[20,45] AM[20,45] MF[20,45] MM[20,45] | L[1178];H[456] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 4882 | lymfos | % | % | 18429 | 13252 | 99% | name+unit+values | 0 | [21, 24.8, 27.6, 29.9, 32.1, 34.3, 36.6, 39.5, 43.6] | AF[20,45] AM[20,45] MF[20,45] | L[1475];H[1414] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 4883 | lymfos |  |  | 221 | 55 | 1% | name | 21.27 |  | AF[20,45] AM[20,45] | A[189];L[18] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 4884 | lymph | % | % | 7960 | 1526 | 64% | name+unit+values | 0 | [16.5, 21.7, 25, 28, 30.7, 33, 36, 39.5, 44.4] | AF[20,45] AM[20,45] MF[20,45] | A[2008] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 4885 | lymph | e9/l | e9/l | 4350 | 591 | 35% | name+unit+values | 0 | [1.2, 1.4, 1.6, 1.8, 2, 2.2, 2.4, 2.7, 3.1] | AF[1.2,3.5] AM[1.2,3.5] | A[758] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 4886 | lymängd | e9/l | e9/l | 10719 | 1993 | 100% | name+unit+values | 0 | [1, 1.3, 1.5, 1.68, 1.85, 2.03, 2.26, 2.56, 3.01] | AF[1.3,3.6] AM[1.3,3.6] | N[8211];A[2508] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 4887 | pd-lymf+mo | % | % | 145 | 25 | 45% | name+unit | 6.9 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Mononuclear cells/100 leukocytes in Peritoneal dialysis fluid |
| 4888 | pd-lymf+mo |  |  | 175 | 36 | 55% | name | 100 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Mononuclear cells/100 leukocytes in Peritoneal dialysis fluid |
| 4889 | pf-lymf | % | % | 173 | 136 | 55% | name+unit+values | 2.31 | [10, 18, 38, 57, 73, 83, 89.5, 95, 97] |  |  |  |  |  | Pleural fluid |  | Lymphocytes/100 leukocytes in Pleural fluid |
| 4890 | pf-lymf |  |  | 142 | 117 | 45% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Lymphocytes/100 leukocytes in Pleural fluid |
| 4891 | sy-lymf | % | % | 525 | 353 | 50% | name+unit+values | 2.48 | [4, 6, 8, 10, 16, 22, 30, 53, 81] |  |  |  |  |  | Synovial fluid |  | Lymphocytes/100 leukocytes in Synovial fluid |
| 4892 | sy-lymf |  |  | 521 | 439 | 50% | name+values | 77.35 | [4, 7, 10, 13, 17, 24, 34, 60, 76] |  |  |  |  |  | Synovial fluid |  | Lymphocytes/100 leukocytes in Synovial fluid |
| 4893 | u-levyep | e6/l | e6/l | 235415 | 74712 | 95% | name+unit+values | 0 | [0, 0, 0, 0, 0.6, 1, 2, 4, 10] | AF[,10] AM[,10] MF[,10] MM[,10] | N[139283];A[6803];H[16371] |  |  |  | Urine |  | Squamous epithelial cells [#/volume] in Urine |
| 4894 | u-levyep | u/field | u/field | 396 | 341 | 0% | name+unit+values | 2.27 | [0, 1, 1, 1, 1, 1, 1, 2, 3] |  |  |  |  |  | Urine |  | Squamous epithelial cells [#/area] in Urine |
| 4895 | u-levyep |  |  | 11335 | 8478 | 5% | name | 100 |  | AF[,10] AM[,10] MF[,10] | N[2793];A[155];H[797] | ABOVE 8%, BELOW <1% |  |  | Urine |  | Squamous epithelial cells [#/volume] in Urine |
| 4896 | u-levyepi | u/field | u/field | 1272 | 519 | 90% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 1, 2] |  |  |  |  |  | Urine |  | Squamous epithelial cells [#/area] in Urine |
| 4897 | u-levyepi |  |  | 131 | 102 | 9% | name | 100 |  |  |  | ABOVE 40% |  |  | Urine |  | Squamous epithelial cells in Urine |
| 4898 | vymp | cm | cm | 181 | 178 | 100% | name+unit+values | 0 | [80, 86, 90, 96, 100, 103, 109, 114, 119] |  | H[109] |  |  |  |  |  | Waist circumference |

