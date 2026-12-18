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
Here is group 1062.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 252,239,060 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 1.000 | 394,980,000 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 263,055,230 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 85,270 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,420 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 36,910 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 58,800 |
| 3027318 | Ethylene glycol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3002869 | Propylene glycol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 143,900 |
| 3003577 | Lead [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 23,430 |
| 3000568 | House dust AP IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.953 | 0 |
| 3020853 | Mononuclear cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.944 | 48,480 |
| 3037429 | Mononuclear cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.943 | 26,140 |
| 3034152 | Mononuclear cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.941 | 16,830 |
| 3009490 | Mononuclear cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.941 | 33,060 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.936 | 554,860 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 3023078 | Propylene glycol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.933 | 3,180 |
| 3003129 | Base excess in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.933 | 420,320 |
| 36303722 | Certolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.933 | 0 |
| 42868524 | Mononuclear cells/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.932 | 529,850 |
| 44816559 | Phosphatidylethanol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.930 | 15,780 |
| 3023001 | Base excess in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.929 | 275,340 |
| 3023884 | Cholesterol in HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.927 | 5,105,590 |
| 42868549 | Mononuclear cells/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.927 | 0 |
| 3020475 | Ethylene glycol [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.926 | 13,640 |
| 3013429 | Basophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.921 | 140,363,950 |
| 3028593 | House dust Hausstaub IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 0 |
| 42868528 | Mononuclear cells/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.920 | 0 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.920 | 1,178,870 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.920 | 20,300 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.915 | 137,788,160 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.915 | 9,094,230 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.912 | 0 |
| 42868674 | Cholesterol in HDL/Cholesterol.total [Molar ratio] in Serum or Plasma | LOINC | TRUE | /10*3 | 0.911 | 0 |
| 3041682 | Base deficit in Mixed venous blood | LOINC | TRUE | mmol/L | 0.911 | 0 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.909 | 2,680 |
| 3027651 | Basophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.909 | 5,629,740 |
| 3012501 | Base excess in Blood by calculation | LOINC | TRUE | mmol/L | 0.909 | 2,510,070 |
| 3033333 | House dust AP IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.909 | 0 |
| 3010329 | Base excess standard in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.908 | 0 |
| 3008790 | European house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 4,990 |
| 3026613 | Base excess standard in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.904 | 34,070 |
| 3012099 | American house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 5,030 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.904 | 88,370 |
| 3030548 | Basophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.903 | 1,330,220 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 8,190 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.903 | 158,057,640 |
| 3023560 | House dust Greer IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 22,230 |
| 3965349 | Certolizumab Ab [Mass/volume] in Serum or Plasma by SPR | LOINC | TRUE | ug/L | 0.902 | 0 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 2,504,440 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.899 | 24,690 |
| 3033483 | Monocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.899 | 28,960 |
| 3024218 | Fig IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.899 | 0 |
| 3004559 | Base deficit in Venous blood | LOINC | TRUE | mmol/L | 0.897 | 232,970 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 4030916 | Base excess | SNOMED | TRUE |  | 0.896 | 0 |
| 3019199 | Base deficit in Capillary blood | LOINC | TRUE | mmol/L | 0.894 | 216,190 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.892 | 3,170,000 |
| 3037577 | Monocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.892 | 68,730 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 3020874 | Milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 229,430 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,990,990 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.890 | 0 |
| 3031141 | Monocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 1,329,820 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.887 | 102,610 |
| 3020331 | Lead [Mass/volume] in Blood | LOINC | TRUE |  | 0.887 | 485,840 |
| 3014599 | Egg white IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 414,710 |
| 3036505 | Phosphoethanolamine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.886 | 0 |
| 3001151 | Sole IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.885 | 2,350 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 11,070 |
| 3043387 | Monocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.885 | 78,870 |
| 3031781 | Immature monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 3013765 | Hay IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 0 |
| 3008534 | Eel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 0 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.882 | 28,650 |
| 3010709 | Ethylene glycol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.881 | 0 |
| 44787042 | Monocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 36304315 | Certolizumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.881 | 0 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3031467 | Mononuclear cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 44787049 | Basophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.879 | 0 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.878 | 48,290 |
| 3019406 | Latex IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.877 | 42,290 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.877 | 42,560 |
| 3018352 | Whole Egg IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.876 | 112,440 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.873 | 8,120 |
| 3011163 | Cholesterol.total/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.873 | 75,064,970 |
| 3042424 | Monocytoid cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.873 | 17,060 |
| 3034172 | Ethylene glycol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.873 | 0 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.872 | 544,310 |
| 40760874 | Microscopic exam [Interpretation] of Bone marrow by Cytology | LOINC | TRUE |  | 0.872 | 2,770 |
| 645788 | Propylene glycol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.872 | 0 |
| 3019314 | Propylene glycol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.871 | 0 |
| 3006776 | Lead [Moles/volume] in Red Blood Cells | LOINC | TRUE | umol/L | 0.871 | 0 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.869 | 232,970 |
| 3033815 | Lead [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.868 | 0 |
| 3021800 | Base deficit in Blood | LOINC | TRUE | mmol/L | 0.868 | 391,650 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.867 | 64,470 |
| 3045225 | Diethylene glycol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.867 | 0 |
| 44813260 | Base excess measurement | SNOMED | TRUE |  | 0.867 | 136,570 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.867 | 0 |
| 37169328 | Ethylene glycol mass concentration in serum | SNOMED | TRUE |  | 0.865 | 0 |
| 3021855 | Mononuclear cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.865 | 4,680 |
| 3026260 | Monocytes Abnormal [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.865 | 7,850 |
| 3026397 | Monocytes+Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.865 | 40,970 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.864 | 0 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.862 | 487,640 |
| 3032890 | Immature basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 3031805 | Promonocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.858 | 66,730 |
| 3034783 | Ethylene glycol [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.857 | 0 |
| 3002480 | Lead [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.857 | 0 |
| 37151755 | Ethylene glycol mass concentration in plasma | SNOMED | TRUE |  | 0.857 | 0 |
| 43055556 | Base excess.100% oxygenated [Moles/volume] standard in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.854 | 0 |
| 3003396 | Base excess in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.853 | 25,185,360 |
| 1616922 | Base excess in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.851 | 0 |
| 3016087 | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.850 | 1,334,960 |
| 3019212 | Propylene glycol [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.850 | 0 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 255,264,390 |
| 3021421 | Base excess standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.847 | 142,410 |
| 3044175 | Glycerol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.847 | 0 |
| 3041717 | Basophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.846 | 211,920 |
| 3030537 | Base excess in Capillary blood from Fetus by calculation | LOINC | TRUE | mmol/L | 0.846 | 0 |
| 3030902 | Basophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.846 | 0 |
| 40768825 | Basophils [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 40762959 | Ethylene glycol [Moles/volume] in Gastric fluid | LOINC | TRUE | mmol/L | 0.843 | 0 |
| 3007435 | Base excess in Venous cord blood by calculation | LOINC | TRUE | mmol/L | 0.840 | 114,250 |
| 3000596 | Propylene glycol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.838 | 0 |
| 36303746 | Microscopic observation [Identifier] in Bone marrow by Giemsa stain | LOINC | TRUE |  | 0.838 | 0 |
| 3010132 | Cholesterol in LDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.836 | 111,830 |
| 3011562 | Phosphoethanolamine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.830 | 6,980 |
| 3014837 | Microscopic observation [Identifier] in Bone marrow by Wright Giemsa stain | LOINC | TRUE |  | 0.830 | 46,710 |
| 3027939 | Cholesterol in HDL/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.827 | 142,360 |
| 3007070 | Cholesterol in HDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.825 | 120,196,300 |
| 36304617 | Golimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.822 | 0 |
| 46236017 | Lead [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.821 | 142,170 |
| 3049783 | Cholesterol in HDL/Cholesterol in HDL+VLDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 3052202 | Cholesterol non HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 882,520 |
| 40757362 | Semen analysis fertility panel | LOINC | TRUE |  | 0.819 | 3,960 |
| 3015616 | Isopropanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.818 | 0 |
| 646616 | Lead [Measurement] in Blood | LOINC | FALSE |  | 0.817 | 0 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.816 | 10,020 |
| 21490942 | Phenylpropionylglycine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.813 | 0 |
| 1091897 | Risankizumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.813 | 0 |
| 46271821 | Screening for hearing loss | SNOMED | TRUE |  | 0.808 | 1,656,670 |
| 37208667 | HDL (high density lipoprotein) cholesterol/total cholesterol ratio in serum | SNOMED | TRUE |  | 0.807 | 0 |
| 1175178 | Eculizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.807 | 0 |
| 46235199 | Phosphatidylethanol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.806 | 1,050 |
| 36305075 | Vedolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.806 | 2,500 |
| 3964626 | Phosphatidylethanol panel - Blood | LOINC | TRUE |  | 0.806 | 0 |
| 3044018 | Lead [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.806 | 0 |
| 21493421 | Microscopic observation [Identifier] in Bone marrow by Toluidine blue O stain | LOINC | TRUE |  | 0.806 | 0 |
| 44789541 | Children's hearing screening | SNOMED | TRUE |  | 0.805 | 0 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.805 | 14,130 |
| 36305790 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.805 | 2,400 |
| 3016252 | Lead [Presence] in Blood | LOINC | TRUE |  | 0.801 | 52,990 |
| 3027241 | Phosphoethanolamine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.795 | 0 |
| 3011668 | Microscopic observation [Identifier] in Bone marrow by Myeloperoxidase stain | LOINC | TRUE |  | 0.792 | 2,850 |
| 36304954 | Microscopic observation [Identifier] in Bone marrow by Gram stain | LOINC | TRUE |  | 0.791 | 0 |
| 3036766 | Lead [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.790 | 0 |
| 3051274 | Microscopic observation [Identifier] in Bone marrow by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.790 | 0 |
| 3021077 | Phosphoethanolamine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.781 | 1,540 |
| 40757457 | Phosphoethanolamine [Moles/volume] in DBS | LOINC | TRUE | umol/L | 0.781 | 0 |
| 21493422 | Microscopic observation [Identifier] in Bone marrow by Oil red O stain | LOINC | TRUE |  | 0.778 | 0 |
| 44791307 | Newborn hearing screening | SNOMED | TRUE |  | 0.776 | 474,290 |
| 36303378 | Microscopic observation [Identifier] in Bone marrow by Acid fast stain | LOINC | TRUE |  | 0.775 | 0 |
| 3001574 | Phosphoethanolamine [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.774 | 0 |
| 3018543 | Iron.microscopic observation [Identifier] in Bone marrow by Potassium ferrocyanide stain | LOINC | TRUE |  | 0.772 | 13,090 |
| 3044584 | Phosphoethanolamine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.770 | 0 |
| 44792700 | School entrant hearing screening | SNOMED | TRUE |  | 0.767 | 0 |
| 2721979 | Speech screening | HCPCS | TRUE |  | 0.757 | 275,210 |
| 3039460 | Newborn hearing screen method | LOINC | TRUE |  | 0.753 | 0 |
| 44791805 | Child health screening for hearing | SNOMED | TRUE |  | 0.746 | 0 |
| 3051564 | Newborn hearing screen of Ear - left | LOINC | TRUE |  | 0.745 | 0 |
| 3051582 | Newborn hearing screen of Ear - right | LOINC | TRUE |  | 0.743 | 0 |
| 43533768 | Newborn hearing screen panel of Ear - right | LOINC | TRUE |  | 0.736 | 0 |
| 37175373 | Fertility testing observable | SNOMED | TRUE |  | 0.730 | 0 |
| 4339534 | Obstetric panel | SNOMED | TRUE |  | 0.719 | 0 |
| 3008607 | Semen analysis panel | LOINC | TRUE |  | 0.718 | 6,430 |
| 4101715 | General health panel | SNOMED | TRUE |  | 0.663 | 61,285,320 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.655 | 0 |
| 4261836 | Thyroid panel | SNOMED | TRUE |  | 0.649 | 3,008,070 |
| 3966096 | Follitropin and lutropin post leuprolide stimulation panel - Serum | LOINC | TRUE |  | 0.644 | 0 |
| 3011482 | Spermatozoa motility and count panel | LOINC | TRUE |  | 0.641 | 6,330 |
| 3964861 | Semen and urine analysis fertility panel - Specimen | LOINC | TRUE |  | 0.625 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2791 | as-l/yksit | % | % | 221 | 100 | 55% | name+unit+values | 0 | [14, 25, 36, 49, 66, 83, 89, 93, 96] |  |  |  |  |  | Ascitic fluid |  | Mononuclear cells/100 leukocytes in Peritoneal fluid |
| 2792 | as-l/yksit |  |  | 182 | 83 | 45% | name | 100 |  |  |  |  |  |  | Ascitic fluid |  | Mononuclear cells/100 leukocytes in Peritoneal fluid |
| 2793 | b-fosfatidyylietanolivita |  |  | 145 | 127 | 61% | name | 100 |  | AF[0,0.3] AM[0,0.3] |  |  |  |  | Blood |  | Phosphatidylethanol [Moles/volume] in Blood |
| 2794 | b-hkr.fol |  |  | 153 | 116 | 85% | name+values | 0 | [0.36, 0.37, 0.38, 0.4, 0.41, 0.42, 0.43, 0.45, 0.46] |  | A[32] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 2795 | b-pb | umol/l | umol/l | 225 | 150 | 33% | name+unit+values | 1.33 | [0.06, 0.09, 0.11, 0.12, 0.15, 0.17, 0.25, 0.41, 0.91] | AF[,0.06] AM[0,0.09] | N[46];A[18];H[56] |  | B -Lyijy |  | Blood |  | Lead [Moles/volume] in Blood |
| 2796 | b-pb |  |  | 415 | 314 | 61% | name | 100 |  | AM[,0.09] | N[63];A[8] | BELOW 53% | B -Lyijy |  | Blood |  | Lead [Moles/volume] in Blood |
| 2797 | basofiilienabs.määrä | e9/l | e9/l | 178 | 80 | 100% | name+unit+values | 0 | [0.02, 0.02, 0.03, 0.03, 0.04, 0.04, 0.05, 0.05, 0.06] |  | N[178] |  |  |  |  |  | Basophils [#/volume] in Blood |
| 2798 | bm-morflkl |  |  | 278 | 73 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Microscopic observation [Interpretation] in Bone marrow |
| 2799 | emäsylimäärä,kapillaariveri | mmol/l | mmol/l | 7701 | 2922 | 97% | name+unit+values | 0 | [-6.4, -4, -2.2, -0.9, 0.2, 1.5, 2.9, 4.8, 7.8] | AF[3,3] AM[3,3] MF[-3,3] MM[-3,3] | N[2076];A[1660];L[1106];H[1684] |  |  |  |  |  | Base excess in Capillary blood |
| 2800 | emäsylimäärä,kapillaariveri |  |  | 263 | 235 | 3% | name | 100 |  | AF[-3,3] AM[-3,3] |  |  |  |  |  |  | Base excess in Capillary blood |
| 2801 | emäsylimäärä,koneveri | mmol/l | mmol/l | 221 | 31 | 44% | name+unit | 0 |  |  |  |  |  |  |  |  | Base excess in Blood |
| 2802 | emäsylimäärä,koneveri |  |  | 285 | 26 | 56% | name | 1.05 |  |  |  |  |  |  |  |  | Base excess in Blood |
| 2803 | erikoiskäsittely |  |  | 170 | 32 | 100% | name | 100 |  |  | N[23] |  |  |  |  |  |  |
| 2804 | fertil.sel |  |  | 126 | 125 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fertility panel |
| 2805 | fosfatidyylietanoli,veri | umol/l | umol/l | 480 | 251 | 51% | name+unit+values | 0 | [0.06, 0.1, 0.15, 0.2, 0.29, 0.41, 0.6, 0.91, 1.44] |  | A[220];H[12] |  |  |  |  |  | Phosphatidylethanol [Moles/volume] in Blood |
| 2806 | fosfatidyylietanoli,veri |  |  | 453 | 302 | 49% | name | 94.04 |  |  | A[21] | BELOW 90% |  |  |  |  | Phosphatidylethanol [Moles/volume] in Blood |
| 2807 | hdl/kol. | % | % | 20997 | 15359 | 99% | name+unit+values | 0 | [23, 27, 30, 33, 36, 39, 42, 45, 50] |  |  |  |  |  |  |  | Cholesterol in HDL/Cholesterol.total in Serum or Plasma |
| 2808 | hdl/kol. |  |  | 175 | 174 | 1% | name | 100 |  |  |  |  |  |  |  |  | Cholesterol in HDL/Cholesterol.total in Serum or Plasma |
| 2809 | hdl/kol.(ilmanpaastoa) | % | % | 104 | 102 | 100% | name+unit+values | 0 | [23, 26, 28, 30, 33, 35, 37, 40, 46] |  | N[104] |  |  |  |  |  | Cholesterol in HDL/Cholesterol.total in Serum or Plasma |
| 2810 | hörsel |  |  | 112 | 104 | 100% | name | 100 |  |  | N[112] |  |  |  |  |  | Hearing screen |
| 2811 | konsultaatiopyyntöerikoislääkärille |  |  | 404 | 193 | 100% | name | 91.34 |  |  |  |  |  |  |  |  |  |
| 2812 | käsittely |  |  | 188 | 166 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2813 | li-l/yksit | % | % | 148 | 94 | 11% | name+unit+values | 0 | [11, 24, 32, 45, 54, 70, 90, 96, 100] |  |  |  |  |  | Cerebrospinal fluid |  | Mononuclear cells/100 leukocytes in Cerebral spinal fluid |
| 2814 | li-l/yksit |  |  | 1176 | 935 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Mononuclear cells/100 leukocytes in Cerebral spinal fluid |
| 2815 | lymfosyyttienabsol.määrä | e9/l | e9/l | 178 | 80 | 100% | name+unit+values | 0 | [0.86, 1.1, 1.33, 1.48, 1.73, 1.93, 2.11, 2.38, 2.93] |  | N[178] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 2816 | lähetefysikaaliseenhoitoon |  |  | 468 | 249 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2817 | lähetetyöpsykologille |  |  | 302 | 84 | 100% | name | 98.01 |  |  |  |  |  |  |  |  |  |
| 2818 | läheteyleislääkärille |  |  | 277 | 143 | 100% | name | 93.86 |  |  |  |  |  |  |  |  |  |
| 2819 | monosyyttienabs.määrä | e9/l | e9/l | 178 | 80 | 100% | name+unit+values | 0 | [0.42, 0.48, 0.53, 0.59, 0.64, 0.69, 0.78, 0.89, 1.02] |  | N[178] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 2820 | p-etgly | mmol/l | mmol/l | 298 | 227 | 48% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  | Etyleeniglykoli | Plasma |  | Ethylene glycol [Moles/volume] in Serum or Plasma |
| 2821 | p-etgly |  |  | 318 | 250 | 52% | name | 100 |  |  |  |  |  | Etyleeniglykoli | Plasma |  | Ethylene glycol [Moles/volume] in Serum or Plasma |
| 2822 | p-progly | mmol/l | mmol/l | 285 | 220 | 46% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  | Propyleeniglykoli | Plasma |  | Propylene glycol [Moles/volume] in Serum or Plasma |
| 2823 | p-progly |  |  | 330 | 257 | 54% | name | 100 |  |  |  | BELOW 5% |  | Propyleeniglykoli | Plasma |  | Propylene glycol [Moles/volume] in Serum or Plasma |
| 2824 | pf-l/yksit | % | % | 332 | 252 | 75% | name+unit+values | 0 | [23, 42, 60, 74, 83, 89, 94, 96, 98] |  | A[53] |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 2825 | pf-l/yksit |  |  | 108 | 88 | 25% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 2826 | pt-konsultaatiopyyntökliinikolta,valmisnäyte |  |  | 137 | 116 | 100% | name | 100 |  |  | A[95] |  |  |  | Patient |  |  |
| 2827 | s-etgly |  |  | 487 | 402 | 87% | name | 100 |  |  | N[118] | BELOW 97% | S -Etyleeniglykoli |  | Serum |  | Ethylene glycol [Moles/volume] in Serum or Plasma |
| 2828 | s-pölyerittely | u/ml | u/ml | 289 | 278 | 27% | name+unit+values | 0 | [0.57, 0.87, 1.33, 1.84, 2.86, 4.28, 6.48, 10.4, 20.4] | AF[0,0.35] AM[0,0.35] | A[217] |  |  |  | Serum |  | House dust IgE Ab [Units/volume] in Serum |
| 2829 | s-pölyerittely |  |  | 778 | 724 | 73% | name | 100 |  | AF[0,0.35] AM[0,0.35] | N[586] | BELOW 98% |  |  | Serum |  | House dust IgE Ab [Units/volume] in Serum |
| 2830 | s-ruokaerittely |  |  | 123 | 116 | 88% | name | 100 |  | AF[0,0.35] AM[0,0.35] |  |  |  |  | Serum |  | Food allergen IgE Ab [Units/volume] in Serum |
| 2831 | s-serto | mg/l | mg/l | 115 | 97 | 91% | name+unit+values | 0 | [9.5, 18, 23, 26, 28, 30, 35, 38, 53] |  | N[24] |  | S -Sertolitsumabipegoli |  | Serum |  | Certolizumab pegol [Mass/volume] in Serum or Plasma |
| 2832 | sy-l/yksit | % | % | 683 | 518 | 65% | name+unit+values | 0 | [5, 9, 13, 19, 26, 38, 55, 77, 90] |  | A[59] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 2833 | sy-l/yksit |  |  | 360 | 313 | 35% | name | 96.94 |  |  | N[23] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 2834 | til.yks. |  |  | 253 | 250 | 100% | name+values | 73.91 | [2143000, 2435000, 7835000, 7835000, 7835000, 7835000, 7835000, 7835000, 21160000] |  |  |  |  |  |  |  |  |
| 2835 | vb-emäsylimäärä | mmol/l | mmol/l | 23825 | 8817 | 99% | name+unit+values | 0 | [-4.8, -2.3, -0.8, 0.3, 1.2, 2.1, 3, 4.1, 6] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-2.5,2.5] MM[-2.5,2.5] | N[5911];A[8611];L[1169];H[2404] |  |  |  | Venous blood |  | Base excess in Venous blood |
| 2836 | vb-emäsylimäärä |  |  | 120 | 98 | 1% | name | 100 |  | AF[-2.5,2.5] AM[-2.5,2.5] | N[29] |  |  |  | Venous blood |  | Base excess in Venous blood |
| 2837 | zb-emäsylimäärä | mmol/l | mmol/l | 230 | 90 | 46% | name+unit+values | 0 | [0.1, 0.5, 0.9, 1.2, 1.6, 2.3, 3.2, 4.3, 6.2] |  | N[40];A[68];H[27] |  |  |  | Central blood |  | Base excess in Mixed venous blood |
| 2838 | zb-emäsylimäärä |  |  | 270 | 120 | 54% | name+values | 0.37 | [-5.5, -4.4, -3.6, -3, -2.6, -2.2, -1.6, -1.2, -0.6] |  | N[46];A[88];L[49] |  |  |  | Central blood |  | Base excess in Mixed venous blood |

