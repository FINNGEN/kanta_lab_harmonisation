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
Here is group 1111.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010503 | CD19 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 208,520 |
| 3011412 | CD3 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 521,710 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 667,050 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,420 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 36,910 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 48,290 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,120 |
| 1175426 | CD3 cells/Lymphocytes in Blood | LOINC | TRUE | % | 1.000 | 0 |
| 3023993 | Large unstained cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 14,851,800 |
| 3010224 | Large unstained cells/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 14,851,780 |
| 3016228 | CD19 cells/cells in Blood | LOINC | TRUE | % | 0.963 | 204,270 |
| 3022533 | CD3 cells/cells in Blood | LOINC | TRUE | % | 0.956 | 793,800 |
| 3019724 | CD34 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.951 | 8,190 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.943 | 85,270 |
| 3037429 | Mononuclear cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.943 | 26,140 |
| 1092118 | CD19 cells/Lymphocytes in Blood | LOINC | TRUE | % | 0.941 | 0 |
| 3009490 | Mononuclear cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.941 | 33,060 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 25,690 |
| 36303864 | CD3+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.935 | 0 |
| 3024117 | Large unstained cells/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.933 | 6,674,520 |
| 3036468 | Granulocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.932 | 19,520 |
| 42868526 | Granulocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 3024944 | Large unstained cells [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.931 | 162,330 |
| 42868549 | Mononuclear cells/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.927 | 0 |
| 36305673 | CD3-CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.927 | 0 |
| 42868550 | Granulocytes/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.923 | 0 |
| 36304682 | CD19+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.922 | 0 |
| 3030306 | Epithelial cells.non-squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.921 | 33,740 |
| 3009220 | Epithelial cells.squamous [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.921 | 4,177,890 |
| 42868528 | Mononuclear cells/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.920 | 0 |
| 36304345 | CD19+21- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.920 | 0 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.919 | 211,150 |
| 3032382 | CD3+TCR alpha beta+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.918 | 24,740 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.915 | 139,050 |
| 40762240 | CD19+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.913 | 0 |
| 40763489 | CD19+CD103+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.912 | 0 |
| 3028167 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.911 | 1,335,590 |
| 3010993 | CD3 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.910 | 5,610 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.909 | 2,680 |
| 36303696 | CD19+CD27+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 3019424 | CD4+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 3025815 | CD19 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.907 | 187,610 |
| 3000919 | Neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.906 | 79,580 |
| 3034793 | CD19 cells [#/volume] in Bone marrow | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 3965484 | CD3 cells [#/volume] in Blood from Donor | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 1092420 | Epithelial cells.non-squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.905 | 0 |
| 3013936 | CD3+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.905 | 14,500 |
| 40760026 | CD3+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.901 | 0 |
| 3047173 | CD3+TCR cells/cells in Blood | LOINC | TRUE | % | 0.901 | 0 |
| 37174054 | CD4/CD8 ratio in blood | SNOMED | TRUE |  | 0.901 | 0 |
| 3011065 | CD19+Lambda+ cells/cells in Blood | LOINC | TRUE | % | 0.901 | 7,240 |
| 36305810 | CD19+CD27+IgD+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 1761654 | CD3 cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.900 | 0 |
| 36303232 | CD19+CD38+IgM- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.899 | 0 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.899 | 3,280 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.897 | 20,710 |
| 36306113 | CD3-CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.896 | 0 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.896 | 88,370 |
| 3026471 | CD8+CD11b+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.896 | 0 |
| 3018500 | CD3-CD16+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.894 | 0 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.893 | 58,800 |
| 44816730 | CD34 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.892 | 8,440 |
| 3013191 | CD2 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.890 | 15,270 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.890 | 67,960 |
| 3000713 | CD3+IL2R1+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.888 | 0 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.888 | 0 |
| 40762032 | CD34 cells [#/volume] in Body fluid | LOINC | TRUE | 10*6/L | 0.886 | 14,500 |
| 40757349 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.886 | 1,059,540 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 11,070 |
| 3043387 | Monocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.885 | 78,870 |
| 3000599 | CD19+CD23+ cells/cells in Blood | LOINC | TRUE | % | 0.883 | 0 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.882 | 13,205,110 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.882 | 28,650 |
| 3035479 | CD8+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.882 | 0 |
| 3013368 | CD19 cells/cells in Body fluid | LOINC | TRUE | % | 0.881 | 6,220 |
| 3029879 | Epithelial cells.squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.881 | 208,750 |
| 3010226 | CD19+Kappa+ cells/cells in Blood | LOINC | TRUE | % | 0.880 | 7,310 |
| 3017295 | CD8+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.880 | 9,240 |
| 3045389 | CD34 cells [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*6/L | 0.880 | 4,080 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.879 | 102,610 |
| 3029929 | CD19+CD43+ cells/cells in Blood | LOINC | TRUE | % | 0.879 | 0 |
| 40763883 | CD8-CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.878 | 29,500 |
| 40758858 | Erythrocytes.fetal/Erythrocytes [Ratio] in Blood by Flow cytometry (FC) | LOINC | TRUE | % | 0.878 | 0 |
| 3006178 | CD8+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 0 |
| 3035854 | CD4+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.876 | 2,340 |
| 3030884 | Polymorphonuclear cells [#/volume] in Cerebral spinal fluid | LOINC | FALSE |  | 0.876 | 53,660 |
| 3002234 | CD8+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 3,720 |
| 37173276 | Large unstained cell count in blood | SNOMED | TRUE |  | 0.875 | 0 |
| 21494814 | CD8 cells/Lymphocytes in Specimen | LOINC | TRUE | % | 0.875 | 74,250 |
| 3014144 | CD3+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.875 | 14,330 |
| 40762236 | CD19+CD38+ cells/cells in Blood | LOINC | TRUE | % | 0.874 | 0 |
| 3040665 | CD19+CD103+ cells/cells in Blood | LOINC | TRUE | % | 0.873 | 0 |
| 3032371 | CD3+TCR alpha beta+ cells/cells in Blood | LOINC | TRUE | % | 0.872 | 0 |
| 3016761 | CD8+CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 2,960 |
| 3026022 | CD4+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 0 |
| 3020297 | Epithelial cells.renal [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.870 | 71,820 |
| 3000541 | Mononuclear cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.870 | 6,570 |
| 3031142 | Granulocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.870 | 6,450 |
| 3007300 | CD1 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 3003410 | CD8+CD28+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 1092007 | Epithelial cells.non-squamous [Presence] in Urine | LOINC | TRUE |  | 0.867 | 0 |
| 21494815 | CD4 cells/Lymphocytes in Specimen | LOINC | TRUE | % | 0.865 | 10,020 |
| 3045776 | CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.864 | 1,500 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.861 | 0 |
| 3021855 | Mononuclear cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.860 | 4,680 |
| 1092204 | Epithelial cells.squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.859 | 0 |
| 40768448 | T-cell subsets CD4 and CD8 panel - Blood | LOINC | TRUE |  | 0.858 | 21,710 |
| 3014037 | CD3+CD4+ (T4 helper) cells/cells in Blood | LOINC | TRUE | % | 0.858 | 1,379,560 |
| 3041412 | Epithelial cells.non-squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.856 | 186,910 |
| 3035166 | CD4+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 1091041 | Epithelial cells.non-squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.853 | 0 |
| 3036482 | CD8+CD11b+ cells/cells in Blood | LOINC | TRUE | % | 0.852 | 0 |
| 36203592 | CD3+CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 3966064 | B-cell CD19 and CD20 subsets panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.849 | 0 |
| 40763512 | CD4+ CD26- Cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 3025183 | CD4+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.848 | 6,570 |
| 3035607 | CD8+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.847 | 0 |
| 3034458 | CD4+CD45RA+ cells/CD8 Cells [# Ratio] in Blood | LOINC | TRUE |  | 0.847 | 0 |
| 46234782 | Granulocytes [#] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 1 | 0.846 | 0 |
| 3034801 | CD8+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.846 | 15,560 |
| 3026340 | CD5+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.846 | 0 |
| 3047166 | Epithelial cells [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.844 | 162,840 |
| 3042062 | Epithelial cells.non-squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.843 | 4,094,730 |
| 3026842 | Granulocytes [Presence] in Cerebral spinal fluid by Wright stain | LOINC | TRUE |  | 0.843 | 0 |
| 3024672 | CD33 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.843 | 0 |
| 37021413 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood by Rapid immunoassay | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 3035441 | CD4+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.841 | 0 |
| 3023256 | CD34 cells/cells in Blood | LOINC | TRUE | % | 0.840 | 25,530 |
| 3037816 | CD4+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.839 | 33,660 |
| 3037577 | Monocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.839 | 68,730 |
| 4254487 | Large unstained cell count | SNOMED | TRUE |  | 0.838 | 0 |
| 3023834 | CD24 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.838 | 0 |
| 3001728 | CD8+CD25+ cells/cells in Blood | LOINC | TRUE | % | 0.838 | 0 |
| 40762014 | CD4+CD45RO+ cells/CD3+CD4+ (T4 helper) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.836 | 0 |
| 3034152 | Mononuclear cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.835 | 16,830 |
| 647537 | Epithelial cells [Measurement] in Urine sediment | LOINC | FALSE |  | 0.833 | 0 |
| 46235444 | Granulocytes [#] in Synovial fluid by Manual count | LOINC | TRUE | 1 | 0.833 | 0 |
| 40763882 | CD8-CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.832 | 29,450 |
| 3035314 | CD8+CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.832 | 3,060 |
| 46235437 | Mononuclear cells [#] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 1 | 0.832 | 0 |
| 3035506 | CD8+CD95+ cells/cells in Blood | LOINC | TRUE | % | 0.830 | 0 |
| 40768447 | T-cell helper (CD4) subset panel - Blood | LOINC | TRUE |  | 0.828 | 14,730 |
| 3015292 | Granulocytes [Presence] in Synovial fluid by Wright stain | LOINC | TRUE |  | 0.827 | 0 |
| 3966204 | Leukemia and lymphoma immunophenotyping in Specimen Document by Flow cytometry (FC) | LOINC | TRUE |  | 0.826 | 0 |
| 40763402 | Viable CD34 cells [#/volume] in Body fluid | LOINC | TRUE | 10*6/L | 0.825 | 5,960 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.825 | 4,810 |
| 3034660 | CD4+CD45RO+ cells/cells in Blood | LOINC | TRUE | % | 0.825 | 4,280 |
| 1761320 | CD3+CD4+ (T4 helper) cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.824 | 0 |
| 1176291 | B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.823 | 0 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.823 | 68,730 |
| 3017900 | Segmented neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.823 | 6,520 |
| 44787101 | Large unstained cells/Leukocytes in Blood from Fetus by Automated count | LOINC | TRUE | % | 0.822 | 0 |
| 3029162 | Epithelial cells.squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.821 | 6,848,910 |
| 3026397 | Monocytes+Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.820 | 40,970 |
| 3011211 | CD41 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.820 | 0 |
| 1175604 | T-cell regulatory (Treg) subsets panel - Blood | LOINC | TRUE |  | 0.819 | 0 |
| 3014859 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Body fluid | LOINC | TRUE |  | 0.819 | 0 |
| 3000810 | CD4+CD25+ cells/cells in Blood | LOINC | TRUE | % | 0.816 | 0 |
| 3036131 | CD4+CD95+ cells/cells in Blood | LOINC | TRUE | % | 0.815 | 0 |
| 43055310 | Granulocytes/Leukocytes [Pure number fraction] in Synovial fluid by Manual count | LOINC | TRUE |  | 0.814 | 0 |
| 3035848 | Granulocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.813 | 53,320 |
| 37392800 | CD4/CD8 ratio | SNOMED | TRUE |  | 0.813 | 0 |
| 21493686 | B-cell CD27 and IgD subsets panel - Blood | LOINC | TRUE |  | 0.812 | 0 |
| 3041326 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Tissue | LOINC | TRUE |  | 0.809 | 0 |
| 3042424 | Monocytoid cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.807 | 17,060 |
| 1175706 | B-cell TACI and BAFF-R subsets panel - Blood | LOINC | TRUE |  | 0.805 | 0 |
| 3009823 | Mononuclear cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.803 | 3,990 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.802 | 14,850 |
| 21493685 | T-cell activated (CD38+HLA-DR+) subsets panel - Blood | LOINC | TRUE |  | 0.801 | 0 |
| 3020951 | Lymphocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.800 | 68,730 |
| 1175938 | Lymphocyte subset and B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.800 | 0 |
| 42870522 | Lymphocyte proliferation antigen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.799 | 0 |
| 21493687 | Lymphocyte TCR gamma delta and alpha beta subsets panel - Blood | LOINC | TRUE |  | 0.798 | 0 |
| 44787039 | Large unstained cells/Leukocytes in Cord blood by Automated count | LOINC | TRUE | % | 0.796 | 0 |
| 42868535 | Granulocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*6/L | 0.796 | 1,270 |
| 3027831 | CD3-CD16+CD56+ (Natural killer) cells/cells in Blood | LOINC | TRUE | % | 0.796 | 115,280 |
| 36031400 | T-cell naive and memory and activated subsets panel - Blood | LOINC | TRUE |  | 0.796 | 0 |
| 3020073 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Specimen | LOINC | TRUE |  | 0.792 | 71,700 |
| 3965374 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.791 | 0 |
| 3045592 | Acute leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.788 | 1,250 |
| 40757357 | Lymphoma panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.788 | 66,260 |
| 37397927 | Large unstained cells | SNOMED | TRUE |  | 0.786 | 0 |
| 3019580 | Neutrophils/Leukocytes in Cerebral spinal fluid by Microscopy | LOINC | TRUE | % | 0.784 | 0 |
| 40757359 | Lymphoma - CLL screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.783 | 2,190 |
| 3047142 | Chronic leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.783 | 0 |
| 40757360 | Lymphoma - T-cell screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.781 | 0 |
| 21493690 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Blood | LOINC | TRUE |  | 0.779 | 0 |
| 21493689 | T-cell naive and memory and effector (CD27 and CD45RA) subsets panel - Blood | LOINC | TRUE |  | 0.776 | 0 |
| 40757358 | Lymphoma - acute screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.774 | 0 |
| 3005460 | CD56 cells/cells in Blood | LOINC | TRUE | % | 0.770 | 73,510 |
| 40758220 | CD3-CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.767 | 2,240 |
| 3030157 | CD56+CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.767 | 0 |
| 3003466 | CD3+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.766 | 18,590 |
| 36031220 | T cell product characterization panel - Blood product unit by Flow cytometry (FC) | LOINC | TRUE |  | 0.765 | 0 |
| 3015455 | CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.763 | 206,110 |
| 3964960 | Lymphocyte TCR alpha beta double negative subsets panel - Blood | LOINC | TRUE |  | 0.763 | 0 |
| 3044481 | Immunodeficiency panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.763 | 0 |
| 42870519 | Lymphocyte proliferation mitogen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.763 | 0 |
| 46234849 | Erythrocytes.fetal/2000 erythrocytes in Blood by Kleihauer-Betke method | LOINC | TRUE | % | 0.760 | 7,740 |
| 3002095 | CD94 cells/cells in Blood | LOINC | TRUE | % | 0.759 | 0 |
| 1091096 | Monocyte and dendritic cell panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.759 | 0 |
| 3007672 | Kappa lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.753 | 13,510 |
| 3009722 | CD16C+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.750 | 0 |
| 40768449 | Lymphocyte subset interpretation in Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.746 | 2,090 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.739 | 2,250 |
| 3044298 | Cell count and Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.738 | 30,610 |
| 46234693 | Fetal blood [Volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | mL | 0.736 | 0 |
| 40757356 | Immune response panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.736 | 0 |
| 3044290 | Cell count panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.735 | 15,300 |
| 3965049 | Monocyte subsets panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.728 | 0 |
| 3036663 | Lymphocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.717 | 2,620,500 |
| 1616714 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Lower respiratory specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.717 | 0 |
| 40765001 | Erythrocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*15/L | 0.713 | 5,240 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.713 | 0 |
| 46235795 | Erythrocytes.hyperchromic/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.710 | 0 |
| 46235748 | Erythrocytes.hypochromic/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.700 | 114,510 |
| 646164 | Blasts/Cells in Blood by Flow cytometry (FC) | LOINC | FALSE |  | 0.699 | 0 |
| 3050396 | Erythrocytes.fetal/1000 erythrocytes [Ratio] in Blood by Kleihauer-Betke method | LOINC | TRUE |  | 0.696 | 24,040 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5040 | b-b-cd19,b-solut | e9/l | e9/l | 130 | 100 | 94% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.03, 0.13, 0.25] |  | N[17];A[89];L[14] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 5041 | b-cd34-fc | e6/l | e6/l | 152 | 56 | 14% | name+unit | 0 |  |  |  |  | B -Immunofenotyypitys, kantasolut |  | Blood | Flow cytometry | CD34 cells [#/volume] in Blood by Flow cytometry |
| 5042 | b-cd34-fc |  |  | 926 | 437 | 86% | name | 100 |  |  | N[191] |  | B -Immunofenotyypitys, kantasolut |  | Blood | Flow cytometry | CD34 cells [#/volume] in Blood by Flow cytometry |
| 5043 | b-hbf-fc |  |  | 237 | 223 | 85% | name | 100 |  |  | N[79] | BELOW 70% | B -Immunofenotyypitys, fetaalihemoglobiini |  | Blood | Flow cytometry | Erythrocytes.fetal/Erythrocytes in Blood by Flow cytometry |
| 5044 | b-lmark |  |  | 186 | 162 | 100% | name | 100 |  |  | N[75] |  |  | Immunofenotyypitys, veritauti | Blood |  | Leukemia and lymphoma immunophenotyping panel - Blood by Flow cytometry |
| 5045 | b-smb-fc |  |  | 324 | 254 | 100% | name | 100 |  |  | N[29] |  | B -Immunofenotyypitys, B-muistisolut |  | Blood | Flow cytometry | Memory B cells panel - Blood by Flow cytometry |
| 5046 | b-suuretvärjäytymättömätsolut | e9/l | e9/l | 171 | 153 | 100% | name+unit+values | 1.17 | [0.07, 0.09, 0.1, 0.11, 0.12, 0.13, 0.14, 0.15, 0.18] |  |  |  |  |  | Blood |  | Large unstained cells [#/volume] in Blood |
| 5047 | b-t-cd3,t-solut | e9/l | e9/l | 135 | 103 | 100% | name+unit+values | 0 | [0.64, 0.96, 1.17, 1.29, 1.47, 1.7, 2, 2.23, 2.5] |  | N[72];A[34];L[7];H[8] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 5048 | b-t-cd4 | e6/l | e6/l | 1652 | 762 | 19% | name+unit+values | 0 | [168, 248, 331, 427, 547, 668, 813, 956, 1243] | AF[404,1612] AM[404,1612] MM[404,1612] | A[687] |  |  | Lymfosyytit, T-auttajasolujen osuus | Blood |  | CD4 cells [#/volume] in Blood |
| 5049 | b-t-cd4 | e9/l | e9/l | 6350 | 2605 | 75% | name+unit+values | 0 | [0.168, 0.26, 0.354, 0.45, 0.559, 0.679, 0.815, 0.991, 1.306] | AF[0.4,1.61] AM[0.4,1.61] | N[1506];A[1314];L[598];H[91] |  |  | Lymfosyytit, T-auttajasolujen osuus | Blood |  | CD4 cells [#/volume] in Blood |
| 5050 | b-t-cd4 |  |  | 478 | 362 | 6% | name+values | 70.29 | [0.203, 0.258, 0.333, 0.429, 0.565, 0.688, 0.804, 0.961, 1.247] | AF[404,1612] AM[404,1612] | N[19];A[119];L[9] |  |  | Lymfosyytit, T-auttajasolujen osuus | Blood |  | CD4 cells [#/volume] in Blood |
| 5051 | b-t-cd4,t-auttajasolut | e9/l | e9/l | 359 | 244 | 97% | name+unit+values | 0 | [0.19, 0.28, 0.38, 0.48, 0.61, 0.72, 0.85, 1.07, 1.4] |  | N[213];A[100];L[12];H[9] |  |  |  | Blood |  | CD4 cells [#/volume] in Blood |
| 5052 | b-t-cd8 | e6/l | e6/l | 1195 | 616 | 27% | name+unit+values | 0 | [142, 210, 285, 364, 448, 526, 636, 792, 1174] | AF[220,1129] AM[220,1129] MM[220,1129] | A[378] |  |  | Lymfosyytit, T-estäjäsolujen osuus | Blood |  | CD8 cells [#/volume] in Blood |
| 5053 | b-t-cd8 | e9/l | e9/l | 2861 | 1249 | 65% | name+unit+values | 0 | [0.15, 0.23, 0.3, 0.37, 0.46, 0.56, 0.69, 0.87, 1.14] |  | N[759];A[332];L[102];H[86] |  |  | Lymfosyytit, T-estäjäsolujen osuus | Blood |  | CD8 cells [#/volume] in Blood |
| 5054 | b-t-cd8 |  |  | 312 | 240 | 7% | name | 79.49 |  | AF[220,1129] AM[220,1129] | N[9];A[54] |  |  | Lymfosyytit, T-estäjäsolujen osuus | Blood |  | CD8 cells [#/volume] in Blood |
| 5055 | b-t-cd8,t-estäjäsolut | e9/l | e9/l | 135 | 103 | 100% | name+unit+values | 0 | [0.19, 0.27, 0.33, 0.37, 0.47, 0.56, 0.74, 0.9, 1.17] |  | N[74];A[32];L[7] |  |  |  | Blood |  | CD8 cells [#/volume] in Blood |
| 5056 | bm-hemafc | form | form | 379 | 260 | 11% | name+unit | 100 |  |  |  |  | Bm-Immunofenotyypitys, veritauti |  | Bone marrow |  | Leukemia and lymphoma immunophenotyping panel - Bone marrow by Flow cytometry |
| 5057 | bm-hemafc |  |  | 3229 | 2089 | 89% | name | 100 |  |  |  |  | Bm-Immunofenotyypitys, veritauti |  | Bone marrow |  | Leukemia and lymphoma immunophenotyping panel - Bone marrow by Flow cytometry |
| 5058 | bm-immunofenotyypitys,veritauti(luuydin) |  |  | 111 | 78 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Leukemia and lymphoma immunophenotyping panel - Bone marrow by Flow cytometry |
| 5059 | bm-lmark |  |  | 162 | 144 | 100% | name | 100 |  |  |  |  |  | Immunofenotyypitys, veritauti | Bone marrow |  | Leukemia and lymphoma immunophenotyping panel - Bone marrow by Flow cytometry |
| 5060 | eitullut |  |  | 443 | 410 | 100% | name | 100 |  |  | N[21] |  |  |  |  |  |  |
| 5061 | epit.solut |  |  | 319 | 289 | 97% | name+values | 0.94 | [0.1, 0.4, 0.7, 1, 1.5, 2, 3.1, 4.8, 9.6] |  |  |  |  |  |  |  | Epithelial cells [#/volume] in Urine |
| 5062 | epiteelisolut,virtsa | e6/l | e6/l | 9501 | 3274 | 98% | name+unit+values | 0 | [0.3, 0.6, 1, 1.5, 2.2, 3.3, 5.3, 9.1, 19.6] | AF[0,10] AM[0,10] MF[0,10] | N[29];A[1702] |  |  |  |  |  | Epithelial cells [#/volume] in Urine |
| 5063 | epiteelisolut,virtsa |  |  | 191 | 159 | 2% | name | 100 |  | AF[0,10] |  |  |  |  |  |  | Epithelial cells [#/volume] in Urine |
| 5064 | epiteelisolut,virtsasta | e6/l | e6/l | 5964 | 2177 | 98% | name+unit+values | 0 | [0.1, 0.4, 0.7, 1.2, 1.8, 2.7, 4.2, 7.1, 14.8] | AF[,10] AM[,10] | A[668] |  |  |  |  |  | Epithelial cells [#/volume] in Urine |
| 5065 | epiteelisolut,virtsasta |  |  | 102 | 88 | 2% | name | 100 |  |  |  |  |  |  |  |  | Epithelial cells [#/volume] in Urine |
| 5066 | epiteelit | e6/l | e6/l | 8173 | 4592 | 96% | name+unit+values | 0.06 | [0.3, 0.6, 1, 1.5, 2.2, 3.2, 5, 8.9, 18.9] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[6487];A[890];H[572] |  |  |  |  |  | Epithelial cells [#/volume] in Urine |
| 5067 | epiteelit |  |  | 377 | 332 | 4% | name+values | 59.68 | [0.3, 0.7, 1.1, 1.4, 2, 2.8, 4.2, 6.8, 17.1] |  |  |  |  |  |  |  | Epithelial cells [#/volume] in Urine |
| 5068 | immunofenotyypitys,veritauti |  |  | 115 | 80 | 100% | name | 100 |  |  |  |  |  |  |  |  | Leukemia and lymphoma immunophenotyping panel by Flow cytometry |
| 5069 | l-suuretvärjääntymättömätsolut | % | % | 171 | 153 | 100% | name+unit+values | 0.58 | [1.2, 1.4, 1.5, 1.6, 1.8, 2, 2.2, 2.5, 2.9] |  |  |  |  |  | Leukocyte |  | Large unstained cells/100 leukocytes in Blood |
| 5070 | levyepiteelit | e6/l | e6/l | 444 | 411 | 37% | name+unit+values | 0 | [1.1, 1.3, 1.5, 1.8, 2.2, 2.8, 3.5, 5.2, 8.8] | AF[,10] AM[,10] | N[397];H[39] |  |  |  |  |  | Squamous epithelial cells [#/volume] in Urine |
| 5071 | levyepiteelit |  |  | 728 | 639 | 61% | name | 100 |  |  | N[369] |  |  |  |  |  | Squamous epithelial cells [#/volume] in Urine |
| 5072 | li-lmark |  |  | 120 | 93 | 100% | name | 100 |  |  |  |  | Li-Immunofenotyypitys, veritauti |  | Cerebrospinal fluid |  | Leukemia and lymphoma immunophenotyping panel - Cerebral spinal fluid by Flow cytometry |
| 5073 | li-mononukleaarisetsolut |  |  | 369 | 323 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Mononuclear cells in Cerebral spinal fluid |
| 5074 | li-mononukleaarisetvalkosolut |  |  | 185 | 175 | 76% | name | 100 |  |  | N[42] |  |  |  | Cerebrospinal fluid |  | Mononuclear cells in Cerebral spinal fluid |
| 5075 | li-polymorfonukleaarisetvalkosolut |  |  | 185 | 175 | 76% | name | 100 |  |  | N[42] |  |  |  | Cerebrospinal fluid |  | Polymorphonuclear cells in Cerebral spinal fluid |
| 5076 | ly-b-cd19,b-solujenosuus | % | % | 129 | 102 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 4, 11] |  | N[11];A[91];L[17] |  |  |  | Lymphocyte |  | CD19 cells/100 lymphocytes in Blood |
| 5077 | ly-bsc-fc |  |  | 138 | 128 | 89% | name | 100 |  |  | N[18] |  | Ly-Immunofenotyypitys, B-solut alaluokat, laaja |  | Lymphocyte | Flow cytometry | B cells subset panel - Blood by Flow cytometry |
| 5078 | ly-lymfosyytit,b-cd19-solujenosuus | % | % | 218 | 162 | 56% | name+unit+values | 0 | [2, 3, 5, 7, 9, 12, 15, 19, 24] |  | N[41];A[65];L[17] |  |  |  | Lymphocyte |  | CD19 cells/100 lymphocytes in Blood |
| 5079 | ly-lymfosyytit,b-cd19-solujenosuus |  |  | 172 | 93 | 44% | name | 100 |  |  | A[62] | BELOW 36% |  |  | Lymphocyte |  | CD19 cells/100 lymphocytes in Blood |
| 5080 | ly-lymfosyytit,nk-solujenosuus | % | % | 385 | 217 | 96% | name+unit+values | 0 | [4, 7, 9, 11, 12, 15, 18, 22, 28] |  | N[79];A[59];L[10];H[9] |  |  |  | Lymphocyte |  | NK cells/100 lymphocytes in Blood |
| 5081 | ly-lymfosyytit,t-cd3-solujenosuus | % | % | 377 | 209 | 96% | name+unit+values | 0 | [58, 66, 72, 76, 80, 84, 87, 89, 92] |  | N[55];A[123];L[11];H[34] |  |  |  | Lymphocyte |  | CD3 cells/100 lymphocytes in Blood |
| 5082 | ly-lymfosyytit,t-estäjäsolujenosuus | % | % | 291 | 175 | 97% | name+unit+values | 0 | [16, 20, 24, 28, 31, 34, 39, 46, 57] |  | A[96] |  |  |  | Lymphocyte |  | CD8 cells/100 lymphocytes in Blood |
| 5083 | ly-nk,nk-solujenosuus | % | % | 132 | 102 | 95% | name+unit+values | 0 | [5, 7, 9, 13, 14, 17, 19, 21, 30] |  | N[69];A[34] |  |  |  | Lymphocyte |  | NK cells/100 lymphocytes in Blood |
| 5084 | ly-t-auttajasojenosuus | % | % | 353 | 243 | 98% | name+unit+values | 0 | [17, 24, 32, 36, 42, 47, 50, 55, 63] |  | N[183];A[124];L[12];H[12] |  |  |  | Lymphocyte |  | CD4 cells/100 lymphocytes in Blood |
| 5085 | ly-t-cd3,t-solujenosuus | % | % | 135 | 103 | 100% | name+unit+values | 0 | [63, 73, 77, 79, 82, 83, 86, 89, 93] |  | N[53];A[55];H[7] |  |  |  | Lymphocyte |  | CD3 cells/100 lymphocytes in Blood |
| 5086 | ly-t-cd4/cd8,t-auttaja/estäjäsolujensuhde |  |  | 130 | 100 | 100% | name+values | 3.08 | [0.9, 1.2, 1.3, 1.6, 1.9, 2.1, 2.7, 3.1, 4.3] |  | N[72];A[30];H[6] |  |  |  | Lymphocyte |  | CD4 cells/CD8 cells [Ratio] in Blood |
| 5087 | ly-t-cd8 | % | % | 3097 | 1451 | 93% | name+unit+values | 0 | [15, 19, 23, 27, 30, 34, 38, 44, 53] | AF[13,39] AM[13,39] MM[13,39] | N[877];A[552];L[36];H[210] |  | Ly-Lymfosyytit, T-estäjäsolujen osuus |  | Lymphocyte |  | CD8 cells/100 lymphocytes in Blood |
| 5088 | ly-t-cd8 |  |  | 249 | 186 | 7% | name | 100 |  | AF[13,39] AM[13,39] | N[10];A[75] |  | Ly-Lymfosyytit, T-estäjäsolujen osuus |  | Lymphocyte |  | CD8 cells/100 lymphocytes in Blood |
| 5089 | ly-tsc-fc |  |  | 122 | 110 | 88% | name | 100 |  |  | N[12] |  | Ly-Immunofenotyypitys, T-solut alaluokat, laaja |  | Lymphocyte | Flow cytometry | T cells subset panel - Blood by Flow cytometry |
| 5090 | mononukleaarisetsolut,niveln | % | % | 242 | 174 | 58% | name+unit+values | 0 | [5, 9, 12, 19, 28, 40, 52, 73, 87] |  |  |  |  |  |  |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 5091 | mononukleaarisetsolut,niveln |  |  | 176 | 149 | 42% | name | 100 |  |  |  |  |  |  |  |  | Mononuclear cells in Synovial fluid |
| 5092 | mononukleaarisetsolut,pleuraneste | % | % | 257 | 192 | 78% | name+unit+values | 0 | [13, 31, 42, 54, 68, 78, 86, 92, 96] |  |  |  |  |  |  |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 5093 | mononukleaarisetsolut,selkäy |  |  | 170 | 125 | 85% | name | 100 |  |  |  |  |  |  |  |  | Mononuclear cells in Cerebral spinal fluid |
| 5094 | mononukleaarisetsolut,selkäydinneste |  |  | 441 | 356 | 89% | name | 100 |  |  | N[9] |  |  |  |  |  | Mononuclear cells in Cerebral spinal fluid |
| 5095 | pf-mononukleaarisetsolut | % | % | 174 | 139 | 83% | name+unit+values | 0 | [28, 43, 55, 72, 82, 89, 93, 96, 98] |  |  |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 5096 | pf-mononukleaarisetvalkosolut | % | % | 263 | 214 | 94% | name+unit+values | 0 | [30, 47, 68, 83, 90, 93, 95, 97, 98] |  | N[53] |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 5097 | pf-polymorfonukleaarisetvalkosolut | % | % | 263 | 214 | 94% | name+unit+values | 0 | [2, 3, 5, 7, 10, 17, 33, 53, 70] |  | N[53] |  |  |  | Pleural fluid |  | Polymorphonuclear cells/100 leukocytes in Pleural fluid |
| 5098 | pienetepiteelisolut | e6/l | e6/l | 370 | 341 | 19% | name+unit+values | 0 | [1, 1.2, 1.3, 1.5, 1.8, 2.1, 2.7, 3.9, 6] | AF[,10] AM[,10] | N[348];H[13] |  |  |  |  |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 5099 | pienetepiteelisolut |  |  | 1545 | 1201 | 81% | name | 99.48 |  |  | N[603] | POS 42%, BELOW 56% |  |  |  |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 5100 | sy-mononukleaarisetsolut | % | % | 460 | 366 | 81% | name+unit+values | 0 | [6, 10, 13, 21, 31, 48, 64, 82, 93] |  | N[27] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 5101 | sy-mononukleaarisetsolut |  |  | 106 | 101 | 19% | name | 100 |  |  |  |  |  |  | Synovial fluid |  | Mononuclear cells in Synovial fluid |
| 5102 | sy-mononukleaarisetvalkosolut | % | % | 565 | 386 | 83% | name+unit+values | 0 | [6, 12, 16, 24, 34, 51, 66, 78, 92] |  | N[113] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 5103 | sy-mononukleaarisetvalkosolut |  |  | 112 | 102 | 17% | name | 92.86 |  |  | N[14] |  |  |  | Synovial fluid |  | Mononuclear cells in Synovial fluid |
| 5104 | sy-polymorfonukleaarisetvalkosolut | % | % | 568 | 388 | 83% | name+unit+values | 0 | [8, 22, 34, 50, 66, 77, 84, 88, 94] |  | N[116] |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 5105 | sy-polymorfonukleaarisetvalkosolut |  |  | 113 | 103 | 17% | name | 92.92 |  |  | N[15] |  |  |  | Synovial fluid |  | Polymorphonuclear cells in Synovial fluid |
| 5106 | ts-hemafc | form | form | 226 | 194 | 17% | name+unit | 100 |  |  |  |  | Ts-Immunofenotyypitys, veritauti |  | Tissue |  | Leukemia and lymphoma immunophenotyping panel - Tissue by Flow cytometry |
| 5107 | ts-hemafc |  |  | 1087 | 848 | 83% | name | 100 |  |  | N[87];AA[19] |  | Ts-Immunofenotyypitys, veritauti |  | Tissue |  | Leukemia and lymphoma immunophenotyping panel - Tissue by Flow cytometry |
| 5108 | u-epiteelisolut | e6/l | e6/l | 35320 | 13964 | 99% | name+unit+values | 0 | [0.3, 0.6, 1, 1.4, 2, 3, 4.7, 7.9, 16.1] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[17282];A[2542];H[2552] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 5109 | u-epiteelisolut |  |  | 358 | 312 | 1% | name+values | 58.66 | [0, 0, 0, 0, 0, 0.3, 0.9, 1.6, 3.3] | AF[0,10] AM[0,10] | N[117];A[27];H[17] | ABOVE 11% |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 5110 | u-epiteelisolut,osatutkimus | e6/l | e6/l | 150 | 112 | 93% | name+unit+values | 0 | [0.2, 0.3, 0.6, 1, 1.5, 2.1, 3.5, 5.3, 11.5] |  | N[46];A[18] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |

