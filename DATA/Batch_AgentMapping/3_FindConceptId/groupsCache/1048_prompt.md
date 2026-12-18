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
Here is group 1048.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 39,235,080 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 19,218,720 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 73,560,830 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 23,396,520 |
| 3000348 | Leukocyte esterase [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 121,712,060 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 124,044,480 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 1.000 | 125,016,930 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 1.000 | 102,610 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,120 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 48,290 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 88,370 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 40763086 | Leukocyte esterase [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.970 | 754,820 |
| 3017840 | Spermatozoa Motile/Spermatozoa in Semen | LOINC | TRUE | % | 0.958 | 34,470 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.952 | 3,676,940 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.949 | 754,820 |
| 3028597 | Spermatozoa Immotile/Spermatozoa in Semen | LOINC | TRUE | % | 0.949 | 8,410 |
| 3035848 | Granulocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.948 | 53,320 |
| 3023099 | Granulocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.947 | 28,640 |
| 1091414 | Leukocyte esterase [Presence] in Urine | LOINC | TRUE |  | 0.947 | 0 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.945 | 3,680,570 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.943 | 1,410 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.942 | 3,683,640 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 25,690 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.935 | 3,715,660 |
| 3036468 | Granulocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.932 | 19,520 |
| 42868526 | Granulocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 42868525 | Granulocytes/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.931 | 0 |
| 3042804 | Leukocyte esterase+Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.931 | 167,470 |
| 46236251 | Leukocyte esterase [Presence] in Body fluid by Automated test strip | LOINC | TRUE |  | 0.925 | 999,210 |
| 42868550 | Granulocytes/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.923 | 0 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.919 | 23,920 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.918 | 27,380 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.912 | 3,340 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.911 | 68,730 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 0.910 | 11,820,360 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 0.910 | 8,603,460 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 596,910 |
| 3000919 | Neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.906 | 79,580 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.904 | 6,760,160 |
| 3014043 | Spermatozoa Nonprogressive/Spermatozoa in Semen | LOINC | TRUE | % | 0.904 | 2,840 |
| 3018977 | Spermatozoa Progressive/Spermatozoa in Semen | LOINC | TRUE | % | 0.904 | 8,430 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.902 | 18,074,310 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.901 | 58,800 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.901 | 4,841,100 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.901 | 130,388,900 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.899 | 11,072,790 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.899 | 3,280 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.898 | 2,700 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.897 | 20,710 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.894 | 83,500 |
| 3000192 | Neutrophils.hypersegmented [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.894 | 9,670 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.890 | 67,960 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.889 | 10,082,680 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.887 | 18,073,290 |
| 3000292 | Spermatozoa Rapid/Spermatozoa in Semen | LOINC | TRUE | % | 0.887 | 1,760 |
| 3005897 | Protein [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.886 | 129,934,090 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.885 | 85,270 |
| 3023539 | Ketones [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.884 | 123,481,110 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.883 | 38,093,470 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 0.882 | 38,093,470 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.882 | 13,205,110 |
| 3008116 | Ketones [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.882 | 1,444,360 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.878 | 36,910 |
| 3030884 | Polymorphonuclear cells [#/volume] in Cerebral spinal fluid | LOINC | FALSE |  | 0.876 | 53,660 |
| 3002285 | Spermatozoa Slow/Spermatozoa in Semen | LOINC | TRUE | % | 0.874 | 6,890 |
| 3019580 | Neutrophils/Leukocytes in Cerebral spinal fluid by Microscopy | LOINC | TRUE | % | 0.874 | 0 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.874 | 21,201,480 |
| 3003453 | Glucose [Presence] in Urine by Test strip --30 minutes post dose glucose | LOINC | TRUE |  | 0.873 | 414,910 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.873 | 4,910 |
| 3019493 | Glucose [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.871 | 8,430 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.870 | 0 |
| 40762353 | Leukocyte esterase [Presence] in Cerebral spinal fluid by Test strip | LOINC | TRUE |  | 0.870 | 0 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.869 | 4,810 |
| 40766103 | Ketones [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.868 | 0 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.866 | 0 |
| 3005589 | Glucose [Presence] in Urine by Test strip --1.5 hours post dose glucose | LOINC | TRUE |  | 0.865 | 0 |
| 3017900 | Segmented neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.864 | 6,520 |
| 648594 | Leukocyte esterase [Measurement] in Urine | LOINC | FALSE |  | 0.861 | 0 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.861 | 0 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.857 | 3,715,640 |
| 40766104 | Ketones [Presence] in Urine by Test strip --3 hours post dose glucose | LOINC | TRUE |  | 0.853 | 0 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.853 | 220,360 |
| 3030830 | pH of Body fluid by Test strip | LOINC | TRUE | [pH] | 0.851 | 0 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.851 | 282,512,310 |
| 40766105 | Ketones [Presence] in Urine by Test strip --4 hours post dose glucose | LOINC | TRUE |  | 0.849 | 6,950 |
| 3014833 | Spermatozoa Motile/Spermatozoa in Semen --1 hour post ejaculation | LOINC | TRUE | % | 0.849 | 5,260 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.848 | 535,060 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.847 | 16,700 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.847 | 7,427,620 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.847 | 278,180,760 |
| 46234782 | Granulocytes [#] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 1 | 0.846 | 0 |
| 3026842 | Granulocytes [Presence] in Cerebral spinal fluid by Wright stain | LOINC | TRUE |  | 0.843 | 0 |
| 3030267 | Hemoglobin [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.843 | 604,640 |
| 3005937 | Neutrophils.hypersegmented [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.843 | 6,020 |
| 3010739 | Spermatozoa Viable/Spermatozoa in Semen | LOINC | TRUE | % | 0.843 | 3,890 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.842 | 102,610 |
| 3009864 | Neutrophils.hypersegmented/Leukocytes in Blood | LOINC | TRUE | % | 0.841 | 220,180 |
| 3013171 | Leukocyte esterase [Units/volume] in Urine | LOINC | TRUE |  | 0.840 | 7,897,610 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.839 | 45,060 |
| 3019355 | Segmented neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.839 | 330,410 |
| 43055234 | pH of Vaginal fluid by Test strip | LOINC | TRUE | [pH] | 0.836 | 0 |
| 3048281 | Spermatozoa Immature/Spermatozoa in Semen | LOINC | TRUE | % | 0.836 | 0 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.835 | 827,210 |
| 40760558 | Spermatozoa Immotile/Spermatozoa in Semen --post concentration | LOINC | TRUE | % | 0.834 | 0 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.833 | 10,781,090 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 0.833 | 15,315,560 |
| 3022005 | Segmented neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.833 | 680,130 |
| 1260004 | Spermatozoa.progressive.slow/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.829 | 0 |
| 3027270 | Segmented neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.828 | 482,080 |
| 3029872 | Protein [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.828 | 1,383,240 |
| 3008826 | Spermatozoa Motile/Spermatozoa in Semen --2 hours post ejaculation | LOINC | TRUE | % | 0.826 | 0 |
| 37208988 | Haemoglobin presence in urine | SNOMED | TRUE |  | 0.825 | 0 |
| 1616736 | Protein/Creatinine Qualitative in Urine by Test strip | LOINC | TRUE |  | 0.824 | 0 |
| 3025060 | Spermatozoa Motile/Spermatozoa in Semen --24 hours post ejaculation | LOINC | TRUE | % | 0.823 | 0 |
| 3007709 | Spermatozoa Motile/Spermatozoa in Semen --3 hours post ejaculation | LOINC | TRUE | % | 0.822 | 2,600 |
| 3051433 | Spermatozoa Motile/Spermatozoa in Semen --pre washing | LOINC | TRUE | % | 0.821 | 6,670 |
| 1259741 | Spermatozoa.progressive.rapid/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.819 | 0 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 3025887 | Neutrophils.hypersegmented/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.819 | 5,010 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.817 | 0 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.814 | 142,440,150 |
| 3039976 | Spermatozoa Slow/Spermatozoa in Semen --1 hour post ejaculation | LOINC | TRUE | % | 0.813 | 0 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.813 | 211,150 |
| 3049954 | Spermatozoa Nonviable/Spermatozoa in Semen | LOINC | TRUE | % | 0.813 | 0 |
| 40771460 | Spermatozoa Progressive/Spermatozoa in Semen --post concentration | LOINC | TRUE | % | 0.811 | 0 |
| 4098200 | Urine dipstick for leukocyte esterase | SNOMED | TRUE |  | 0.808 | 16,970 |
| 3049266 | Spermatozoa Progressive Grade 1/Spermatozoa in Semen | LOINC | TRUE | % | 0.808 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 1,518,890 |
| 3010169 | Leukocyte esterase [Enzymatic activity/volume] in Leukocytes | LOINC | TRUE |  | 0.807 | 3,140 |
| 3031160 | Spermatozoa Immotile [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.805 | 0 |
| 3966664 | Spermatozoa Immotile/Spermatozoa in Semen --post vasectomy | LOINC | TRUE | % | 0.802 | 0 |
| 1259874 | Spermatozoa Immotile/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.802 | 0 |
| 40761995 | Spermatozoa Progressive [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.802 | 0 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.802 | 3,768,370 |
| 40771046 | pH of Peritoneal fluid by Test strip | LOINC | TRUE | [pH] | 0.800 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.798 | 0 |
| 21495041 | Spermatozoa Nonprogressive [#] in Semen by Microscopy | LOINC | TRUE | 10*6 | 0.794 | 1,000 |
| 3023500 | Segmented neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.794 | 71,460 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.791 | 14,850 |
| 1259705 | Spermatozoa.progressive.slow+rapid/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.790 | 0 |
| 3048139 | Spermatozoa Progressive Grade 3/Spermatozoa in Semen | LOINC | TRUE | % | 0.790 | 0 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.789 | 15,320 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.787 | 474,580 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.786 | 2,313,390 |
| 3031201 | Segmented neutrophils [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.785 | 0 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.785 | 0 |
| 40761558 | Sulfites [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.784 | 0 |
| 1259644 | Spermatozoa Nonprogressive/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.782 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 40770969 | pH of Synovial fluid by Test strip | LOINC | TRUE | [pH] | 0.772 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 72,776,170 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.770 | 15,200 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.748 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.697 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.695 | 192,170 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2086 | -liik.ab | % | % | 112 | 95 | 85% | name+unit+values | 0 | [16, 26, 33, 36, 39, 43, 48, 56, 64] |  | N[85];L[27] |  |  |  |  |  | Spermatozoa.motile.progressive/100 spermatozoa in Semen |
| 2087 | -liik.abc | % | % | 112 | 95 | 85% | name+unit+values | 0 | [30, 40, 47, 49, 53, 57, 61, 67, 71] |  | N[88];L[24] |  |  |  |  |  | Spermatozoa.motile/100 spermatozoa in Semen |
| 2088 | -liikk.a | % | % | 410 | 159 | 89% | name+unit+values | 0 | [0, 0, 0, 1, 2, 5, 8, 12, 19] |  |  |  |  |  |  |  | Spermatozoa.motile.rapid progressive/100 spermatozoa in Semen |
| 2089 | -liikk.b | % | % | 414 | 160 | 90% | name+unit+values | 0 | [22, 32, 37, 43, 50, 57, 63, 73, 82] |  |  |  |  |  |  |  | Spermatozoa.motile.slow progressive/100 spermatozoa in Semen |
| 2090 | -liikk.c | % | % | 414 | 160 | 90% | name+unit+values | 0 | [2, 3, 5, 6, 8, 10, 12, 14, 17] |  |  |  |  |  |  |  | Spermatozoa.motile.non-progressive/100 spermatozoa in Semen |
| 2091 | -liikk.d | % | % | 416 | 160 | 90% | name+unit+values | 0 | [1, 4, 11, 24, 32, 39, 45, 52, 64] |  |  |  |  |  |  |  | Spermatozoa.immotile/100 spermatozoa in Semen |
| 2092 | -lisäma1 |  |  | 427 | 417 | 100% | name | 100 |  |  | N[246] |  |  |  |  |  |  |
| 2093 | as-l/liusk | % | % | 221 | 100 | 55% | name+unit+values | 0 | [4, 7, 12, 17, 34, 51, 64, 75, 86] |  |  |  |  |  | Ascitic fluid |  | Polymorphonuclear cells/100 leukocytes in Peritoneal fluid |
| 2094 | as-l/liusk |  |  | 182 | 83 | 45% | name | 100 |  |  |  |  |  |  | Ascitic fluid |  | Polymorphonuclear cells/100 leukocytes in Peritoneal fluid |
| 2095 | b-liuskat | e9/l | e9/l | 28127 | 8520 | 99% | name+unit+values | 0 | [1.93, 2.47, 2.91, 3.34, 3.79, 4.31, 4.97, 5.87, 7.59] | AF[1.6,6.2] AM[1.6,6.2] MF[1.6,6.2] MM[1.6,6.2] | A[6390] |  |  |  | Blood |  | Neutrophils.segmented [#/volume] in Blood |
| 2096 | b-liuskat |  |  | 282 | 233 | 1% | name+values | 74.82 | [2.05, 2.48, 2.81, 3.25, 3.58, 4.05, 5.55, 6.05, 8.22] | AF[1.6,6.2] AM[1.6,6.2] | A[16] |  |  |  | Blood |  | Neutrophils.segmented [#/volume] in Blood |
| 2097 | inr-liuska |  |  | 212 | 15 | 100% | name | 0.47 |  |  | N[110];L[72];H[30] |  |  |  |  |  | INR in Blood by Coagulation assay |
| 2098 | l-liusk | % | % | 2756 | 855 | 95% | name+unit+values | 0 | [13, 27, 36, 44, 50, 56, 62, 69, 77] | AF[40,75] AM[40,75] | A[1272] |  |  |  | Leukocyte |  | Neutrophils.segmented/100 leukocytes in Blood |
| 2099 | l-liusk |  |  | 149 | 88 | 5% | name+values | 12.75 | [11, 15, 18, 23, 28, 33, 37, 41, 77] | AF[40,75] AM[40,75] | A[121] |  |  |  | Leukocyte |  | Neutrophils.segmented/100 leukocytes in Blood |
| 2100 | l-liuska | % | % | 4519 | 1275 | 98% | name+unit+values | 0 | [10, 22.5, 35, 44, 51, 58, 64, 71, 79] | AF[40,75] AM[40,75] | N[63];A[2126] |  |  |  | Leukocyte |  | Neutrophils.segmented/100 leukocytes in Blood |
| 2101 | l-liuska |  |  | 112 | 78 | 2% | name | 24.11 |  | AF[40,75] AM[40,75] | N[34];A[42] |  |  |  | Leukocyte |  | Neutrophils.segmented/100 leukocytes in Blood |
| 2102 | l-liuskat | % | % | 31510 | 8828 | 99% | name+unit+values | 0 | [40, 47, 52, 55, 59, 62, 66, 71, 78] | AF[37,75] AM[37,75] MF[37,75] MM[37,75] | A[5983] |  |  |  | Leukocyte |  | Neutrophils.segmented/100 leukocytes in Blood |
| 2103 | l-liuskat |  |  | 208 | 167 | 1% | name | 100 |  | AF[37,75] AM[37,75] |  |  |  |  | Leukocyte |  | Neutrophils.segmented/100 leukocytes in Blood |
| 2104 | li-l/liusk | % | % | 148 | 94 | 11% | name+unit+values | 0 | [0, 4, 10, 30, 46, 55, 68, 76, 89] |  |  |  |  |  | Cerebrospinal fluid |  | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid |
| 2105 | li-l/liusk |  |  | 1177 | 936 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid |
| 2106 | li-liuskat |  |  | 101 | 93 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Polymorphonuclear cells in Cerebral spinal fluid |
| 2107 | lisälaus |  |  | 148 | 129 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2108 | lisäv2 |  |  | 168 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2109 | lisävast3 |  |  | 105 | 102 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2110 | pf-l/liusk | % | % | 332 | 252 | 75% | name+unit+values | 0 | [2, 4, 6, 11, 17, 26, 40, 58, 77] |  | A[53] |  |  |  | Pleural fluid |  | Polymorphonuclear cells/100 leukocytes in Pleural fluid |
| 2111 | pf-l/liusk |  |  | 108 | 88 | 25% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Polymorphonuclear cells/100 leukocytes in Pleural fluid |
| 2112 | pika-virtsaliuska,u-gluk-o |  |  | 169 | 109 | 100% | name | 100 |  |  |  | POS 4%, NEG 51% |  |  |  | Qualitative test (also semi-quantitative) | Glucose [Presence] in Urine by Test strip |
| 2113 | pika-virtsaliuska,u-hb-o |  |  | 169 | 109 | 100% | name | 68.64 |  |  |  | POS 36%, NEG 25% |  |  |  | Qualitative test (also semi-quantitative) | Hemoglobin [Presence] in Urine by Test strip |
| 2114 | pika-virtsaliuska,u-keto-o |  |  | 169 | 109 | 100% | name | 91.12 |  |  |  | POS 11%, NEG 48% |  |  |  | Qualitative test (also semi-quantitative) | Ketones [Presence] in Urine by Test strip |
| 2115 | pika-virtsaliuska,u-leuk-o |  |  | 167 | 109 | 100% | name | 67.66 |  |  |  | POS 40%, NEG 34% |  |  |  | Qualitative test (also semi-quantitative) | Leukocyte esterase [Presence] in Urine by Test strip |
| 2116 | pika-virtsaliuska,u-nitr-o |  |  | 167 | 109 | 100% | name | 100 |  |  |  | POS 10%, NEG 48% |  |  |  | Qualitative test (also semi-quantitative) | Nitrite [Presence] in Urine by Test strip |
| 2117 | pika-virtsaliuska,u-ph |  |  | 168 | 109 | 100% | name+values | 0 | [5, 5.5, 6, 6, 6, 6.5, 6.5, 7, 7.5] |  |  |  |  |  |  |  | pH of Urine by Test strip |
| 2118 | pika-virtsaliuska,u-prot-o |  |  | 167 | 109 | 100% | name | 77.84 |  |  |  | POS 29%, NEG 27% |  |  |  | Qualitative test (also semi-quantitative) | Protein [Presence] in Urine by Test strip |
| 2119 | pika-virtsaliuska,u-suhti-o |  |  | 169 | 109 | 100% | name+values | 1.18 | [1.005, 1.01, 1.01, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  |  |  |  |  | Qualitative test (also semi-quantitative) | Specific gravity of Urine by Test strip |
| 2120 | pikau-sti,u-eryt-o |  |  | 447 | 329 | 100% | name+values | 1.12 | [0, 0, 0, 0, 0, 1, 1, 2, 3] |  |  |  |  |  |  | Qualitative test (also semi-quantitative) | Erythrocytes [Presence] in Urine by Test strip |
| 2121 | pikau-sti,u-gluk-o |  |  | 447 | 329 | 100% | name+values | 0.89 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  |  | Qualitative test (also semi-quantitative) | Glucose [Presence] in Urine by Test strip |
| 2122 | pikau-sti,u-keto-o |  |  | 447 | 329 | 100% | name+values | 0.89 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  |  | Qualitative test (also semi-quantitative) | Ketones [Presence] in Urine by Test strip |
| 2123 | pikau-sti,u-leuk-o |  |  | 447 | 329 | 100% | name+values | 0.89 | [0, 0, 0, 0, 0, 0, 0, 1, 2] |  |  |  |  |  |  | Qualitative test (also semi-quantitative) | Leukocyte esterase [Presence] in Urine by Test strip |
| 2124 | pikau-sti,u-nitr-o |  |  | 447 | 329 | 100% | name+values | 0.89 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  |  | Qualitative test (also semi-quantitative) | Nitrite [Presence] in Urine by Test strip |
| 2125 | pikau-sti,u-ph |  |  | 448 | 330 | 100% | name+values | 1.34 | [5.5, 5.5, 5.5, 6, 6, 6.5, 7, 7, 7] |  |  |  |  |  |  |  | pH of Urine by Test strip |
| 2126 | pikau-sti,u-prot-o |  |  | 447 | 329 | 100% | name+values | 0.89 | [0, 0, 0, 0, 0, 0, 0, 1, 2] |  |  |  |  |  |  | Qualitative test (also semi-quantitative) | Protein [Presence] in Urine by Test strip |
| 2127 | pt-lis |  |  | 258 | 228 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2128 | pt-lisäla3 |  |  | 162 | 162 | 100% | name | 100 |  |  | N[20];A[6];AA[114] |  |  |  | Patient |  |  |
| 2129 | sy-l/liusk | % | % | 683 | 518 | 65% | name+unit+values | 0 | [10, 23, 45, 62, 74, 81, 87, 91, 95] |  | A[59] |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 2130 | sy-l/liusk |  |  | 360 | 313 | 35% | name | 96.94 |  |  | N[23] |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 2131 | u-liuska- |  |  | 402 | 261 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |

