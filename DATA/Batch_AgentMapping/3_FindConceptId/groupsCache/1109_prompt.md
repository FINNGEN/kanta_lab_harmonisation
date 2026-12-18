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
Here is group 1109.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010503 | CD19 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 208,520 |
| 3011412 | CD3 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 521,710 |
| 3037799 | Differential panel - Body fluid | LOINC | TRUE |  | 1.000 | 33,030 |
| 3025662 | Manual Differential panel - Blood | LOINC | TRUE |  | 1.000 | 3,594,510 |
| 3016018 | Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 15,140 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 375,926,800 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 1,687,850 |
| 3016543 | Leukocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 1.000 | 149,180 |
| 3051232 | Leukocytes [#/volume] in Dialysis fluid | LOINC | TRUE | 10*9/L | 1.000 | 0 |
| 3023487 | Leukocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 1.000 | 32,990 |
| 3023199 | Leukocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 1.000 | 73,380 |
| 3000475 | Leukocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*6/L | 1.000 | 33,280 |
| 40762156 | Lymphocyte proliferation panel - Blood | LOINC | TRUE |  | 1.000 | 0 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 1.000 | 1,990,990 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 280,827,340 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 276,690,310 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 85,270 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 1.000 | 102,610 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,420 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 36,910 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 58,800 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 48,290 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,120 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 88,370 |
| 3019724 | CD34 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 8,190 |
| 3021788 | Differential panel - Synovial fluid | LOINC | TRUE |  | 1.000 | 7,630 |
| 3042733 | HLA Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 12,760 |
| 3035848 | Granulocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.948 | 53,320 |
| 3023099 | Granulocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.947 | 28,640 |
| 3020853 | Mononuclear cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.944 | 48,480 |
| 40770957 | Leukocytes [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.943 | 0 |
| 3037429 | Mononuclear cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.943 | 26,140 |
| 3033206 | Leukocytes other [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.941 | 0 |
| 3034152 | Mononuclear cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.941 | 16,830 |
| 3009490 | Mononuclear cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.941 | 33,060 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 25,690 |
| 3035516 | HLA Ab [Presence] | LOINC | TRUE |  | 0.936 | 3,710 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 3033183 | Leukocytes other [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.936 | 0 |
| 3011710 | Leukocytes other [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.935 | 0 |
| 36303864 | CD3+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.935 | 0 |
| 3002125 | Leukocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*6/L | 0.934 | 17,720 |
| 3052599 | HLA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.934 | 26,800 |
| 3002858 | Leukocytes [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.934 | 157,370 |
| 3033822 | Leukocytes [#/volume] in Peritoneal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.933 | 19,060 |
| 40760956 | Leukocytes [#/volume] in Dialysis fluid by Manual count | LOINC | TRUE | 10*9/L | 0.933 | 0 |
| 42868524 | Mononuclear cells/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 3036468 | Granulocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.932 | 19,520 |
| 42868526 | Granulocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 42868525 | Granulocytes/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.931 | 0 |
| 3033195 | Leukocytes other [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.931 | 0 |
| 3023694 | Leukocytes [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*6/L | 0.928 | 132,110 |
| 42868549 | Mononuclear cells/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.927 | 0 |
| 36305673 | CD3-CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.927 | 0 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.925 | 158,057,640 |
| 3013260 | Lymphocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.924 | 84,940 |
| 3033878 | Leukocytes [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*6/L | 0.924 | 137,020 |
| 3037822 | Leukocytes [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.924 | 106,750 |
| 3038189 | Leukocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*6/L | 0.923 | 13,300 |
| 42868550 | Granulocytes/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.923 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.923 | 3,119,440 |
| 36304682 | CD19+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.922 | 0 |
| 3043889 | HLA Ab in Serum | LOINC | TRUE | % | 0.922 | 35,540 |
| 3037296 | Leukocytes [#/volume] in Pleural fluid by Automated count | LOINC | TRUE | 10*9/L | 0.921 | 12,230 |
| 42868528 | Mononuclear cells/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.920 | 0 |
| 36304345 | CD19+21- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.920 | 0 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.920 | 20,300 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.919 | 23,920 |
| 3045389 | CD34 cells [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*6/L | 0.918 | 4,080 |
| 44816730 | CD34 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.918 | 8,440 |
| 3032382 | CD3+TCR alpha beta+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.918 | 24,740 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.918 | 27,380 |
| 3038104 | Monocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.917 | 2,797,130 |
| 3012720 | Neutrophils [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.914 | 0 |
| 3029856 | Leukocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.914 | 6,270 |
| 3039367 | Monocytes+Macrophages/Leukocytes in Blood | LOINC | TRUE | % | 0.914 | 0 |
| 3045984 | Lymphoblasts [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 0 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.913 | 162,710,420 |
| 40762240 | CD19+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.913 | 0 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.913 | 9,813,340 |
| 3028920 | Lymphocytes Immunoblastic [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.913 | 0 |
| 40762032 | CD34 cells [#/volume] in Body fluid | LOINC | TRUE | 10*6/L | 0.912 | 14,500 |
| 40763489 | CD19+CD103+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.912 | 0 |
| 3052389 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.911 | 0 |
| 3029315 | Leukocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.911 | 2,363,030 |
| 3028167 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.911 | 1,335,590 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.911 | 68,730 |
| 3010993 | CD3 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.910 | 5,610 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.909 | 2,680 |
| 3005489 | Leukocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.908 | 1,484,820 |
| 36303696 | CD19+CD27+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 40757349 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.908 | 1,059,540 |
| 3019424 | CD4+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 3025815 | CD19 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.907 | 187,610 |
| 3000919 | Neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.906 | 79,580 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 21,580 |
| 3034793 | CD19 cells [#/volume] in Bone marrow | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 3965484 | CD3 cells [#/volume] in Blood from Donor | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 3033463 | Neutrophils [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.905 | 59,040 |
| 3013936 | CD3+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.905 | 14,500 |
| 3030833 | Lymphocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.904 | 7,670 |
| 3029285 | HLA Ab [Type] in Serum | LOINC | TRUE |  | 0.903 | 9,140 |
| 42868609 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Pleural fluid | LOINC | TRUE | 10*9/L | 0.902 | 0 |
| 3017128 | Prolymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.902 | 1,820 |
| 40768823 | Lymphocytes [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.902 | 0 |
| 3004560 | Lymphocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.902 | 108,590 |
| 3035572 | Variant lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 110,060 |
| 3031154 | Granulocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.901 | 40,790 |
| 36305810 | CD19+CD27+IgD+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 3029185 | Lymphocytes Plasmacytoid [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.900 | 16,240 |
| 36303232 | CD19+CD38+IgM- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.899 | 0 |
| 3033483 | Monocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.899 | 28,960 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.899 | 3,280 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.898 | 5,093,210 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.897 | 20,710 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 40771016 | Leukocytes other [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.896 | 0 |
| 3008359 | Neutrophils [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.896 | 9,840 |
| 3026471 | CD8+CD11b+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.896 | 0 |
| 3018500 | CD3-CD16+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.894 | 0 |
| 3009328 | Leukocytes [#/volume] in Pericardial fluid | LOINC | TRUE | 10*6/L | 0.894 | 1,480 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.892 | 684,850 |
| 3037577 | Monocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.892 | 68,730 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 3013191 | CD2 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.890 | 15,270 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.890 | 67,960 |
| 3030845 | Lymphocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.890 | 3,820 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.890 | 11,507,800 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.890 | 1,809,660 |
| 3037442 | Leukocytes other [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,020 |
| 3014749 | Leukocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.889 | 4,275,810 |
| 3030862 | Granulocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.889 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.889 | 0 |
| 3000713 | CD3+IL2R1+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.888 | 0 |
| 1092217 | Leukocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.888 | 0 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.887 | 18,073,290 |
| 3023256 | CD34 cells/cells in Blood | LOINC | TRUE | % | 0.887 | 25,530 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.887 | 213,920,280 |
| 3031142 | Granulocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.886 | 6,450 |
| 3021538 | Neutrophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.886 | 4,140 |
| 40771017 | Leukocytes other [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 0 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 11,070 |
| 3043387 | Monocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.885 | 78,870 |
| 40771018 | Leukocytes other [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.883 | 0 |
| 3024672 | CD33 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.883 | 0 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.882 | 13,205,110 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.882 | 28,650 |
| 3035479 | CD8+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.882 | 0 |
| 3044435 | Leukocytes [#/volume] in Cerebral spinal fluid --3rd tube | LOINC | TRUE | 10*6/L | 0.882 | 0 |
| 40762648 | HLA IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.881 | 0 |
| 3032064 | Lymphocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.881 | 4,660 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3017295 | CD8+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.880 | 9,240 |
| 3031467 | Mononuclear cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 40761899 | Leukocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.880 | 94,940 |
| 40763883 | CD8-CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.878 | 29,500 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.877 | 184,384,600 |
| 3006178 | CD8+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 0 |
| 3002234 | CD8+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 3,720 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.875 | 0 |
| 3019580 | Neutrophils/Leukocytes in Cerebral spinal fluid by Microscopy | LOINC | TRUE | % | 0.874 | 0 |
| 1175938 | Lymphocyte subset and B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.874 | 0 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.874 | 11,540 |
| 3001657 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood | LOINC | TRUE | 10*9/L | 0.873 | 1,860,570 |
| 3042424 | Monocytoid cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.873 | 17,060 |
| 3016761 | CD8+CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 2,960 |
| 3013084 | Monocytes Abnormal/Leukocytes in Blood | LOINC | TRUE | % | 0.872 | 0 |
| 3026022 | CD4+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 0 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.871 | 5,701,050 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.869 | 4,810 |
| 21493690 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Blood | LOINC | TRUE |  | 0.868 | 0 |
| 3007300 | CD1 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 3031793 | Immature monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.868 | 0 |
| 3003410 | CD8+CD28+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 36660377 | HLA-A+B+C (class I) Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.867 | 26,780 |
| 3034458 | CD4+CD45RA+ cells/CD8 Cells [# Ratio] in Blood | LOINC | TRUE |  | 0.866 | 0 |
| 648009 | HLA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.865 | 0 |
| 3021855 | Mononuclear cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.865 | 4,680 |
| 3026397 | Monocytes+Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.865 | 40,970 |
| 3045776 | CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.864 | 1,500 |
| 3017800 | H Ab [Presence] in Serum | LOINC | TRUE |  | 0.864 | 0 |
| 3017900 | Segmented neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.864 | 6,520 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.862 | 5,921,990 |
| 3030884 | Polymorphonuclear cells [#/volume] in Cerebral spinal fluid | LOINC | FALSE |  | 0.862 | 53,660 |
| 40762526 | Lymphocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.862 | 4,430 |
| 1988100 | Leukocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.862 | 0 |
| 40762014 | CD4+CD45RO+ cells/CD3+CD4+ (T4 helper) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.861 | 0 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.861 | 0 |
| 3040562 | Leukocytes [#/volume] in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 44787043 | Monocytes/Leukocytes in Cord blood | LOINC | TRUE | % | 0.860 | 0 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.858 | 0 |
| 37174054 | CD4/CD8 ratio in blood | SNOMED | TRUE |  | 0.858 | 0 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.857 | 2,900 |
| 3032828 | HLA Ab [Presence] in Serum by Flow cytometry (FC) | LOINC | TRUE |  | 0.857 | 0 |
| 1091922 | Leukocytes [#/volume] in Urethra by Wet preparation | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3012441 | Differential panel - Pleural fluid | LOINC | TRUE |  | 0.855 | 0 |
| 3033799 | Differential panel - Peritoneal fluid | LOINC | TRUE |  | 0.853 | 0 |
| 3011211 | CD41 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 3035166 | CD4+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.851 | 282,512,310 |
| 36203592 | CD3+CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 3023834 | CD24 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 40763512 | CD4+ CD26- Cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 3025183 | CD4+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.848 | 6,570 |
| 3015233 | Abnormal lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.848 | 5,924,150 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.847 | 7,427,620 |
| 36032071 | CD34 cells [#] in Blood product unit | LOINC | TRUE | 10*6 | 0.842 | 0 |
| 21495038 | Differential panel - Dialysis fluid | LOINC | TRUE |  | 0.842 | 0 |
| 37021413 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood by Rapid immunoassay | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 40759893 | Lymphocytes/Leukocytes in Tissue | LOINC | TRUE | % | 0.841 | 0 |
| 40761533 | Casts panel - Urine sediment | LOINC | TRUE |  | 0.841 | 0 |
| 3009864 | Neutrophils.hypersegmented/Leukocytes in Blood | LOINC | TRUE | % | 0.841 | 220,180 |
| 21493687 | Lymphocyte TCR gamma delta and alpha beta subsets panel - Blood | LOINC | TRUE |  | 0.841 | 0 |
| 3026462 | Lymphocytes clefted/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 0 |
| 40761534 | Crystals panel - Urine sediment | LOINC | TRUE |  | 0.838 | 24,290 |
| 3042503 | Neutrophils/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.837 | 4,430 |
| 3014859 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Body fluid | LOINC | TRUE |  | 0.835 | 0 |
| 3048433 | Leukocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.835 | 0 |
| 40768448 | T-cell subsets CD4 and CD8 panel - Blood | LOINC | TRUE |  | 0.834 | 21,710 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.833 | 10,781,090 |
| 3022005 | Segmented neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.833 | 680,130 |
| 44787056 | Differential panel - Cord blood | LOINC | TRUE |  | 0.831 | 0 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.830 | 3,530 |
| 3041326 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Tissue | LOINC | TRUE |  | 0.829 | 0 |
| 42870522 | Lymphocyte proliferation antigen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.828 | 0 |
| 3965374 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.827 | 0 |
| 3044045 | Cell count and Differential panel - Body fluid | LOINC | TRUE |  | 0.826 | 130,020 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.826 | 613,875,770 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.825 | 0 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 0.821 | 3,040 |
| 42870519 | Lymphocyte proliferation mitogen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.820 | 0 |
| 40769421 | Lymphocytes/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.820 | 0 |
| 3025887 | Neutrophils.hypersegmented/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.819 | 5,010 |
| 4098187 | Lymphocyte proliferation test | SNOMED | TRUE |  | 0.818 | 0 |
| 43055026 | Differential panel - Vitreous fluid | LOINC | TRUE |  | 0.817 | 0 |
| 3045777 | Cell count and Differential panel - Synovial fluid | LOINC | TRUE |  | 0.814 | 0 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.814 | 142,440,150 |
| 4293725 | Lymphocyte subsets | SNOMED | TRUE |  | 0.814 | 0 |
| 3020073 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Specimen | LOINC | TRUE |  | 0.814 | 71,700 |
| 21492677 | Synovial fluid analysis panel - Synovial fluid | LOINC | TRUE |  | 0.810 | 0 |
| 42870591 | Differential panel - Pericardial fluid | LOINC | TRUE |  | 0.808 | 0 |
| 3052274 | T cell crossmatch [Presence] in Blood | LOINC | TRUE |  | 0.805 | 71,820 |
| 43055286 | HLA-A+B+C (class I) IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.801 | 276,990 |
| 3043219 | CD3 cells/CD4 cells [# Ratio] in Specimen | LOINC | TRUE |  | 0.800 | 0 |
| 43055285 | HLA-DP+DQ+DR (class II) IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.799 | 277,130 |
| 3040037 | Lymphocyte proliferation [Interpretation] in Blood | LOINC | TRUE |  | 0.799 | 1,210 |
| 3044290 | Cell count panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.799 | 15,300 |
| 3049683 | HLA Ab panel - Serum | LOINC | TRUE |  | 0.796 | 18,220 |
| 3015209 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Bone marrow | LOINC | TRUE | % | 0.796 | 0 |
| 40768447 | T-cell helper (CD4) subset panel - Blood | LOINC | TRUE |  | 0.795 | 14,730 |
| 3023500 | Segmented neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.794 | 71,460 |
| 3028975 | Lymphocyte proliferation.beryllium stimulation panel - Blood | LOINC | TRUE |  | 0.793 | 0 |
| 3037816 | CD4+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.792 | 33,660 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.791 | 14,850 |
| 43054962 | HLA-A+B+C (class I) IgG Ab [Presence] in Serum by Flow cytometry (FC) | LOINC | TRUE |  | 0.790 | 0 |
| 3033365 | Platelet IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.784 | 5,390 |
| 3044298 | Cell count and Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.779 | 30,610 |
| 36031253 | T cell crossmatch [Presence] in Patient serum and Donor blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.779 | 0 |
| 40757365 | Cell count and Diff panel with Gluc and Prot - Body fluid | LOINC | TRUE |  | 0.777 | 0 |
| 3964960 | Lymphocyte TCR alpha beta double negative subsets panel - Blood | LOINC | TRUE |  | 0.776 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.773 | 1,136,100 |
| 44816843 | Lymphocyte proliferation [Interpretation] in Blood Narrative | LOINC | TRUE |  | 0.772 | 0 |
| 3030232 | Leukocytes other [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.771 | 0 |
| 3048723 | B cell crossmatch [Presence] in Blood | LOINC | TRUE |  | 0.771 | 0 |
| 3966464 | Crystals panel - Urine | LOINC | TRUE |  | 0.767 | 0 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 0.765 | 282,360 |
| 1175604 | T-cell regulatory (Treg) subsets panel - Blood | LOINC | TRUE |  | 0.761 | 0 |
| 3002548 | Platelet IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.760 | 1,150 |
| 3028788 | Bacterial Ag panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.760 | 0 |
| 3004268 | Protein electrophoresis panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.760 | 1,280 |
| 3051081 | T cell crossmatch [Presence] in Blood from Donor | LOINC | TRUE |  | 0.759 | 2,840 |
| 36031400 | T-cell naive and memory and activated subsets panel - Blood | LOINC | TRUE |  | 0.759 | 0 |
| 40761536 | Microorganisms panel - Urine sediment | LOINC | TRUE |  | 0.756 | 0 |
| 3032093 | Cytomegalovirus IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.756 | 0 |
| 3044941 | Cell count panel - Synovial fluid | LOINC | TRUE |  | 0.754 | 2,680 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.753 | 237,200 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.750 | 225,450 |
| 40757361 | Cell count and Diff panel with Gluc and Prot - Cerebral spinal fluid | LOINC | TRUE |  | 0.750 | 0 |
| 1001981 | HTLV I and II IgG panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.746 | 0 |
| 3031908 | Lymphocyte proliferation stimulated by phytohemagglutinin in Blood | LOINC | TRUE | 1 | 0.746 | 0 |
| 3032627 | TORCH panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.744 | 0 |
| 36031469 | B cell crossmatch [Presence] in Patient serum and Donor blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.744 | 0 |
| 3041668 | Urinalysis microscopic panel [#/area] - Urine sediment by Automated count | LOINC | TRUE |  | 0.740 | 69,690 |
| 3035229 | Lymphocytic choriomeningitis virus IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.733 | 0 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.730 | 0 |
| 3030494 | Manual differential performed [Presence] in Blood | LOINC | TRUE |  | 0.719 | 765,700 |
| 3021223 | Hemogram without Platelets and with Manual Differential panel - Blood | LOINC | TRUE |  | 0.707 | 142,340 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.701 | 1,890 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.698 | 2,670 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4894 | as-leuk | e6/l | e6/l | 3089 | 1580 | 94% | name+unit+values | 0 | [60, 102, 148, 200, 288, 394, 582, 986, 2312] |  | N[799];A[175];HH[9] |  | As-Leukosyytit |  | Ascitic fluid |  | Leukocytes [#/volume] in Peritoneal fluid |
| 4895 | as-leuk |  |  | 200 | 133 | 6% | name | 61 |  | AF[,1000] AM[,1000] |  |  | As-Leukosyytit |  | Ascitic fluid |  | Leukocytes [#/volume] in Peritoneal fluid |
| 4896 | as-leukosyytit,liuskatumaiset | % | % | 111 | 41 | 82% | name+unit | 0 |  |  |  |  |  |  | Ascitic fluid |  | Polymorphonuclear cells/100 leukocytes in Peritoneal fluid |
| 4897 | as-leukosyytit,yksitumaiset | % | % | 111 | 41 | 82% | name+unit | 0 |  |  |  |  |  |  | Ascitic fluid |  | Mononuclear cells/100 leukocytes in Peritoneal fluid |
| 4898 | b-diffi | % | % | 162 | 39 | 0% | name+unit | 0.62 |  | AF[18,52] | N[68];H[8] |  | B -Leukosyytit, erittelylaskenta |  | Blood |  | Differential panel - Blood |
| 4899 | b-diffi | e9/l | e9/l | 147 | 31 | 0% | name+unit | 0 |  |  | H[14] |  | B -Leukosyytit, erittelylaskenta |  | Blood |  | Leukocytes [#/volume] in Blood |
| 4900 | b-diffi |  |  | 1074788 | 158295 | 100% | name | 100 |  | AF[0.01,0.06] AM[0.01,0.06] | N[258750];A[62];L[23] |  | B -Leukosyytit, erittelylaskenta |  | Blood |  | Differential panel - Blood |
| 4901 | b-diffi,erittelylaskenta,klooni |  |  | 160 | 38 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Differential panel - Blood |
| 4902 | b-diffi-o |  |  | 169 | 142 | 100% | name | 100 |  |  |  |  |  |  | Blood | Qualitative test (also semi-quantitative) | Differential panel - Blood |
| 4903 | b-lcd34 | e6/l | e6/l | 264 | 88 | 32% | name+unit+values | 0 | [3, 7, 11, 14, 18, 24, 31, 43, 64] |  |  |  | B -Leukosyytit, CD34 alaluokka |  | Blood |  | CD34 cells [#/volume] in Blood |
| 4904 | b-lcd34 | e9/l | e9/l | 494 | 309 | 60% | name+unit+values | 0 | [0.006, 0.013, 0.02, 0.029, 0.036, 0.049, 0.07, 0.095, 0.131] |  | N[180] |  | B -Leukosyytit, CD34 alaluokka |  | Blood |  | CD34 cells [#/volume] in Blood |
| 4905 | b-leukosyytit,erittelylaskenta,koneellinen |  |  | 257 | 189 | 100% | name | 100 |  |  | N[180] |  |  |  | Blood |  | Automated Differential panel - Blood |
| 4906 | b-leukosyytit,erittelylaskentamikroskoopilla |  |  | 423 | 144 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Manual Differential panel - Blood |
| 4907 | b-leukosyytit,erittelylaskentamikroskoopilla,verestä |  |  | 200 | 65 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Manual Differential panel - Blood |
| 4908 | b-ly-s |  |  | 169 | 100 | 100% | name | 100 |  |  | N[44] |  | B -Lymfosyytit, stimulaatiokoe |  | Blood | Stimulation, stimulated | Lymphocyte proliferation panel - Blood |
| 4909 | b-lymfosyytit,b-cd19-solut | e6/l | e6/l | 235 | 171 | 60% | name+unit+values | 0 | [16, 29, 47, 71, 97, 156, 221, 286, 441] |  | N[41];A[83];L[17] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 4910 | b-lymfosyytit,b-cd19-solut |  |  | 155 | 83 | 40% | name | 100 |  |  | A[105];L[37] | BELOW 92% |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 4911 | b-lymfosyytit,lukumäärä | e9/l | e9/l | 158 | 74 | 77% | name+unit+values | 0 | [0.7, 1, 1.2, 1.5, 1.9, 3, 4.2, 5.2, 7.6] |  | L[48];H[57] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 4912 | b-lymfosyytit,lukumäärä,mikroskoopissa |  |  | 147 | 61 | 100% | name+values | 0 | [0.8, 1, 1.5, 2.1, 3.8, 4.4, 5, 6.7, 8.4] |  | A[116] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood by Manual count |
| 4913 | b-lymfosyytit,t-cd3-solut | e6/l | e6/l | 377 | 209 | 97% | name+unit+values | 0 | [460, 624, 841, 1030, 1196, 1366, 1607, 1778, 2352] |  | N[65];A[84];L[34] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 4914 | b-lymfosyytit,t-cd4-solut | e6/l | e6/l | 444 | 250 | 97% | name+unit+values | 0 | [195, 291, 376, 491, 611, 717, 839, 1071, 1354] |  | N[61];A[126];L[65] |  |  |  | Blood |  | CD4 cells [#/volume] in Blood |
| 4915 | b-lymfosyytit,t-cd8-solut | e6/l | e6/l | 377 | 209 | 97% | name+unit+values | 0 | [169, 252, 307, 384, 475, 575, 664, 805, 1039] |  | N[87];A[71];L[7];H[6] |  |  |  | Blood |  | CD8 cells [#/volume] in Blood |
| 4916 | b-lymfosyyttienerittely |  |  | 187 | 106 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Lymphocyte subsets panel - Blood |
| 4917 | cb-leuk-o |  |  | 398 | 257 | 85% | name+values | 0 | [5, 5, 6, 6, 7, 8, 8, 10, 10] |  |  |  |  | Leukosyytit (kval) | Capillary blood | Qualitative test (also semi-quantitative) | Leukocytes [#/volume] in Capillary blood |
| 4918 | cb-leukosyytit(kval) |  |  | 209 | 161 | 100% | name+values | 0 | [4.8, 5, 5.9, 6.2, 6.8, 7.1, 7.7, 9, 10.5] |  |  |  |  |  | Capillary blood |  | Leukocytes [#/volume] in Capillary blood |
| 4919 | di-leuk | e6/l | e6/l | 534 | 62 | 75% | name+unit+values | 0.56 | [5, 9, 17, 33, 70, 135, 342, 747, 3298] |  | A[128] |  | Di-Leukosyytit |  | Dialysis fluid |  | Leukocytes [#/volume] in Dialysis fluid |
| 4920 | di-leuk |  |  | 182 | 29 | 25% | name | 7.69 |  |  |  |  | Di-Leukosyytit |  | Dialysis fluid |  | Leukocytes [#/volume] in Dialysis fluid |
| 4921 | fb-leukosyytit | e9/l | e9/l | 82339 | 24920 | 100% | name+unit+values | 0 | [4.5, 5.2, 5.7, 6.2, 6.7, 7.2, 7.9, 8.8, 10.3] | AF[3.4,8.2] AM[3.4,8.2] MF[4.5,13] | N[54782];A[4379];L[979];H[16744];HH[21] |  |  |  | Fasting blood; Foreign body / implant |  | Leukocytes [#/volume] in Blood --fasting |
| 4922 | fb-leukosyytit |  |  | 109 | 103 | 0% | name | 86.24 |  | AF[3.4,8.2] AM[3.4,8.2] | N[61];A[10] |  |  |  | Fasting blood; Foreign body / implant |  | Leukocytes [#/volume] in Blood --fasting |
| 4923 | fb-leukosyytit/ima | e9/l | e9/l | 104 | 92 | 100% | name+unit+values | 0 | [4.2, 4.6, 4.9, 5.4, 5.8, 6.2, 6.7, 7.7, 8.4] | AF[3.4,8.2] | N[84];A[20] |  |  |  | Fasting blood; Foreign body / implant |  | Leukocytes [#/volume] in Blood --fasting |
| 4924 | l-lymfosyytit(l-ly) | % | % | 443 | 369 | 100% | name+unit+values | 0.23 | [19, 24, 27, 30, 32, 34, 38, 40, 45] | AF[20,45] | N[364];L[41] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 4925 | l-monosyytit(l-mono) | % | % | 443 | 369 | 100% | name+unit+values | 0.23 | [6, 7, 7, 8, 9, 9, 10, 11, 12] | AF[2,12] | N[411] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 4926 | l-neutrofiilit,liuskatumaiset | % | % | 5173 | 1725 | 98% | name+unit+values | 0 | [19, 36, 45, 52, 59, 65, 71, 77, 84] | AF[41,81] AM[41,81] | N[2887];A[1937];L[45];H[27] |  |  |  | Leukocyte |  | Neutrophils.segmented/100 leukocytes in Blood |
| 4927 | l-neutrofiilit,liuskatumaiset |  |  | 113 | 81 | 2% | name | 44.25 |  | AF[41,81] AM[41,81] | N[43];A[29] |  |  |  | Leukocyte |  | Neutrophils.segmented/100 leukocytes in Blood |
| 4928 | leukosyytit,erittelylaskenta |  |  | 255 | 207 | 100% | name | 100 |  |  | N[221] |  |  |  |  |  | Differential panel - Blood |
| 4929 | leukosyytit,erittelylaskenta,nivelneste |  |  | 109 | 83 | 100% | name | 100 |  |  |  |  |  |  |  |  | Differential panel - Synovial fluid |
| 4930 | leukosyytit,erittelylaskenta,verestä |  |  | 374 | 192 | 100% | name | 100 |  |  |  |  |  |  |  |  | Differential panel - Blood |
| 4931 | leukosyytit,erittelylaskentamanuaalisesti |  |  | 133 | 52 | 100% | name | 100 |  |  |  |  |  |  |  |  | Manual Differential panel - Blood |
| 4932 | leukosyytit,pikatesti,veri | e9/l | e9/l | 148 | 134 | 72% | name+unit+values | 0 | [5.2, 5.9, 6.4, 7, 7.6, 8.9, 9.6, 10.6, 13.6] |  | A[18];H[46] |  |  |  |  |  | Leukocytes [#/volume] in Blood |
| 4933 | leukosyytit,vieritesti | e9/l | e9/l | 381 | 219 | 80% | name+unit+values | 0 | [4.5, 5.3, 6, 6.6, 7.4, 8, 8.5, 9.6, 10.9] | AF[3.4,8.2] | N[242];L[8];H[131] |  |  |  |  |  | Leukocytes [#/volume] in Blood |
| 4934 | leukosyytit,virtsa | e6/l | e6/l | 8314 | 2994 | 98% | name+unit+values | 0 | [0.6, 1.2, 1.9, 3.1, 5.5, 11.5, 28.4, 96.8, 589.4] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[13];A[3432] |  |  |  |  |  | Leukocytes [#/volume] in Urine |
| 4935 | leukosyytit,virtsa |  |  | 155 | 131 | 2% | name | 100 |  | AF[0,10] |  |  |  |  |  |  | Leukocytes [#/volume] in Urine |
| 4936 | leukosyytitpikatesti |  |  | 114 | 82 | 100% | name+values | 0 | [4.84, 5.4, 6.1, 6.5, 7.3, 8.71, 9.5, 10.9, 13.1] |  |  |  |  |  |  |  | Leukocytes [#/volume] in Blood |
| 4937 | leukosyytti,pikatesti,veri | e9/l | e9/l | 162 | 146 | 100% | name+unit+values | 0 | [4.6, 5.9, 6.6, 7.2, 8.1, 8.7, 9.7, 10.6, 13.4] |  | A[82] |  |  |  |  |  | Leukocytes [#/volume] in Blood |
| 4938 | leukosyyttienerittelylaskenta(diffi) |  |  | 279 | 222 | 100% | name | 100 |  |  | N[279] |  |  |  |  |  | Differential panel - Blood |
| 4939 | leukosyyttivasta-aineet,elinsiirtoaodottava |  |  | 117 | 45 | 100% | name | 100 |  |  | N[44] |  |  |  |  |  | HLA Ab [Presence] in Serum |
| 4940 | li-hemafc |  |  | 296 | 228 | 83% | name | 100 |  |  |  |  | Li-Leukosyyttien pintamarkkerit, likvor |  | Cerebrospinal fluid |  | Immunophenotyping panel - Cerebral spinal fluid |
| 4941 | li-leukosyytit | e6/l | e6/l | 196 | 190 | 75% | name+unit+values | 0 | [0, 1, 1, 2, 3, 4, 5, 10, 79] |  | A[54] |  |  |  | Cerebrospinal fluid |  | Leukocytes [#/volume] in Cerebral spinal fluid |
| 4942 | li-leukosyytit,erittelylaskenta |  |  | 164 | 147 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Differential panel - Cerebral spinal fluid |
| 4943 | li-leukosyytit,liuskatumaiset |  |  | 283 | 237 | 85% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid |
| 4944 | li-leukosyytit,yksitumaiset |  |  | 283 | 237 | 85% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Mononuclear cells/100 leukocytes in Cerebral spinal fluid |
| 4945 | ly-lymfosyytit,t-cd4/cd8-suhde |  |  | 390 | 211 | 100% | name+values | 74.36 | [0.5, 0.7, 1, 1.1, 1.2, 1.5, 1.7, 2.3, 2.8] |  | N[78];A[83];L[13];H[9] |  |  |  | Lymphocyte |  | CD4 cells/CD8 cells [# Ratio] in Blood |
| 4946 | lymfosyytit,erittely |  |  | 202 | 85 | 100% | name | 100 |  |  | N[17] |  |  |  |  |  | Lymphocyte subsets panel - Blood |
| 4947 | pf-leuk | e6/l | e6/l | 7574 | 5228 | 95% | name+unit+values | 0 | [133, 243, 386, 563, 800, 1160, 1695, 2601, 4999] | AF[,1000] AM[0,1000] | N[1941];A[1003];L[62];H[92];HH[11] |  | Pf-Leukosyytit |  | Pleural fluid |  | Leukocytes [#/volume] in Pleural fluid |
| 4948 | pf-leuk |  |  | 362 | 314 | 5% | name+values | 70.44 | [113, 192, 320, 390, 595, 762, 960, 1379, 2490] | AF[,1000] AM[,1000] | N[20];A[13] | BELOW 11% | Pf-Leukosyytit |  | Pleural fluid |  | Leukocytes [#/volume] in Pleural fluid |
| 4949 | pf-leukosyytit,liuskatumaiset | % | % | 163 | 130 | 84% | name+unit+values | 0 | [3, 5, 7, 12, 18, 26, 38, 63, 82] |  | A[30];H[75] |  |  |  | Pleural fluid |  | Polymorphonuclear cells/100 leukocytes in Pleural fluid |
| 4950 | pf-leukosyytit,yksitumaiset | % | % | 163 | 130 | 85% | name+unit+values | 0 | [18, 37, 62, 74, 82, 88, 93, 95, 97] |  | A[30];L[75] |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 4951 | s-leuabco |  |  | 126 | 94 | 100% | name | 100 |  |  |  |  | S-Leukosyyttivasta-aineet, sytotoksiset, seulonta |  | Serum |  | HLA Ab [Presence] in Serum by Cytotoxicity |
| 4952 | s-leuabpr | form | form | 378 | 96 | 4% | name+unit | 100 |  |  |  |  | S- Leukosyyttivasta-aineet, paneelireaktiiviset, IgG |  | Serum |  | HLA panel reactive IgG Ab [Presence] in Serum |
| 4953 | s-leuabpr |  |  | 9130 | 2095 | 96% | name | 100 |  |  | N[2635] |  | S- Leukosyyttivasta-aineet, paneelireaktiiviset, IgG |  | Serum |  | HLA panel reactive IgG Ab [Presence] in Serum |
| 4954 | s-leukosyyttivasta-aineet,elinsiirtoaodottava |  |  | 344 | 90 | 100% | name | 100 |  |  | N[91] |  |  |  | Serum |  | HLA Ab [Presence] in Serum |
| 4955 | s-leukosyyttivasta-aineet,paneelireaktiiviset,igg |  |  | 140 | 42 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | HLA panel reactive IgG Ab [Presence] in Serum |
| 4956 | s-leuxcdc |  |  | 412 | 269 | 99% | name | 100 |  |  | N[129] |  | S -Leukosyyttien sopivuuskoe, sytotoksiset vasta-aineet |  | Serum |  | HLA crossmatch [Presence] in Serum by Cytotoxicity |
| 4957 | se-diffi |  |  | 217 | 86 | 100% | name | 100 |  |  |  |  |  | Solut, erittelylaskenta; Leukosyytit, erittelylaskenta | Secretion |  | Differential panel - Body fluid |
| 4958 | sy-diffi | % | % | 161 | 132 | 1% | name+unit | 100 |  |  |  |  | Sy-Leukosyytit, erittelylaskenta |  | Synovial fluid |  | Differential panel - Synovial fluid |
| 4959 | sy-diffi |  |  | 14003 | 8892 | 99% | name | 99.72 |  |  | N[2828] |  | Sy-Leukosyytit, erittelylaskenta |  | Synovial fluid |  | Differential panel - Synovial fluid |
| 4960 | sy-leukosyytit | e6/l | e6/l | 275 | 233 | 94% | name+unit+values | 0.36 | [130, 228, 360, 623, 1872, 3384, 9000, 13000, 33100] |  |  |  |  |  | Synovial fluid |  | Leukocytes [#/volume] in Synovial fluid |
| 4961 | sy-leukosyytit,erittelylaskenta |  |  | 406 | 335 | 100% | name | 100 |  |  | N[12] |  |  |  | Synovial fluid |  | Differential panel - Synovial fluid |
| 4962 | sy-leukosyytit,erittelylaskenta,nivelneste |  |  | 117 | 83 | 100% | name | 100 |  |  |  |  |  |  | Synovial fluid |  | Differential panel - Synovial fluid |
| 4963 | sy-leukosyytit,liuskatumaiset | % | % | 270 | 225 | 76% | name+unit+values | 0 | [11, 28, 46, 67, 77, 84, 88, 91, 94] |  | N[17];A[73];H[71] |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 4964 | sy-leukosyytit,yksitumaiset | % | % | 270 | 225 | 76% | name+unit+values | 0 | [6, 9, 12, 16, 23, 33, 53, 72, 89] |  | N[17];A[73];L[71] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 4965 | u-solut,partikkelienperuslaskenta=u-sakka |  |  | 128 | 90 | 100% | name | 100 |  |  | N[25] |  |  |  | Urine |  | Urinalysis sediment panel - Urine |

