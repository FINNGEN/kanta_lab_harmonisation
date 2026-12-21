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
Here is group 215.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 1.000 | 613,875,770 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 1.000 | 362,010,460 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 1,185,480 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 1.000 | 394,980,000 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 375,926,800 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 280,827,340 |
| 3003338 | MCHC [Entitic Mass/volume] in Red Blood Cells | LOINC | TRUE | g/L | 1.000 | 412,003,450 |
| 3024731 | MCV [Entitic mean volume] in Red Blood Cells | LOINC | TRUE | fL | 1.000 | 360,858,490 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 276,690,310 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 67,064,170 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 0.963 | 361,155,380 |
| 40764191 | Aquaporin 4 water channel Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 3,950 |
| 40762530 | MCHC [Entitic Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.932 | 0 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.925 | 55,200 |
| 40771131 | Aquaporin 4 water channel IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 27,330 |
| 3038104 | Monocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.917 | 2,797,130 |
| 3011185 | Granulocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.916 | 19,828,660 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.915 | 9,094,230 |
| 3039367 | Monocytes+Macrophages/Leukocytes in Blood | LOINC | TRUE | % | 0.914 | 0 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.913 | 162,710,420 |
| 3046703 | Aquaporin 4 water channel IgG Ab [Units/volume] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.913 | 8,440 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.913 | 9,813,340 |
| 3010910 | Erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.910 | 11,519,080 |
| 44786800 | Granulocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.909 | 186,000 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 21,580 |
| 647641 | Aquaporin 4 water channel IgG Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.897 | 0 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.895 | 1,963,280 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.892 | 3,170,000 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.890 | 11,507,800 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.890 | 1,809,660 |
| 3009744 | MCHC [Entitic Mass/volume] in Red Blood Cells by Automated count | LOINC | TRUE | g/L | 0.890 | 210,549,670 |
| 3023599 | MCV [Entitic mean volume] in Red Blood Cells by Automated count | LOINC | TRUE | fL | 0.889 | 221,833,740 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.887 | 213,920,280 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3035941 | MCH [Entitic mass] | LOINC | TRUE | pg | 0.886 | 347,881,280 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.886 | 220,887,590 |
| 3052191 | Erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*15/L | 0.886 | 0 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.885 | 5,093,210 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.879 | 220,404,730 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 267,765,170 |
| 3051314 | MCHC [Entitic Mass/volume] in Red Blood Cells from Cord blood | LOINC | TRUE | g/L | 0.877 | 1,350 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.877 | 184,384,600 |
| 3027017 | Erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*12/L | 0.875 | 83,150 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.875 | 0 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.875 | 237,200 |
| 3010834 | Platelets [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.874 | 296,530 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.874 | 11,540 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.873 | 2,559,630 |
| 3001657 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood | LOINC | TRUE | 10*9/L | 0.873 | 1,860,570 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.872 | 544,310 |
| 3046426 | Aquaporin 4 water channel IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.872 | 3,420 |
| 3013084 | Monocytes Abnormal/Leukocytes in Blood | LOINC | TRUE | % | 0.872 | 0 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.871 | 5,701,050 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.871 | 11,070 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.869 | 232,970 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.868 | 1,687,850 |
| 3031793 | Immature monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.868 | 0 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.867 | 64,470 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.867 | 0 |
| 3044429 | Aquaporin 4 water channel IgG Ab [Titer] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 1 | 0.864 | 0 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.864 | 0 |
| 3031639 | Reticulocytes panel - Blood | LOINC | TRUE |  | 0.864 | 79,990 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.864 | 1,890 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.864 | 33,315,770 |
| 3031586 | Platelets [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.863 | 9,187,420 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.862 | 5,921,990 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.862 | 487,640 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 282,512,310 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 44787043 | Monocytes/Leukocytes in Cord blood | LOINC | TRUE | % | 0.860 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.858 | 0 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.857 | 15,180,960 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.857 | 2,900 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.853 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.848 | 0 |
| 3015233 | Abnormal lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.848 | 5,924,150 |
| 36660608 | Aquaporin 4 water channel IgG Ab [Titer] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.847 | 0 |
| 3040005 | Erythroid cells [#/volume] in Blood or Marrow | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.847 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.845 | 2,670 |
| 36203860 | Aquaporin 4 water channel IgG Ab [Titer] in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 1 | 0.842 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.842 | 0 |
| 40766170 | Aquaporin 4 water channel IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.841 | 1,390 |
| 40759893 | Lymphocytes/Leukocytes in Tissue | LOINC | TRUE | % | 0.841 | 0 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.840 | 368,958,620 |
| 3027475 | Erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.840 | 91,870 |
| 1616298 | Platelets [#/volume] in Blood by Automated count.optical | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 3026462 | Lymphocytes clefted/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 0 |
| 3036523 | Granulocytes/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.839 | 0 |
| 37170859 | AQP4 (aquaporin-4) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.839 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.835 | 18,125,380 |
| 3051341 | MCH [Entitic mass] in Cord blood | LOINC | TRUE | pg | 0.831 | 11,720 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.830 | 3,530 |
| 37173957 | Granulocytes percent in blood | SNOMED | TRUE |  | 0.830 | 0 |
| 646144 | Platelets [Measurement] in Blood | LOINC | FALSE |  | 0.826 | 0 |
| 3039827 | Platelets [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.826 | 11,552,610 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.823 | 0 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.821 | 5,911,060 |
| 3050479 | Immature granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.821 | 33,833,080 |
| 3004916 | Granulocytes/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.816 | 0 |
| 3012030 | MCH [Entitic mass] by Automated count | LOINC | TRUE | pg | 0.814 | 223,843,360 |
| 3028208 | Granulocytes/Leukocytes in Vaginal fluid | LOINC | TRUE | % | 0.814 | 0 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.813 | 11,134,140 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 40762531 | MCH [Entitic substance] | LOINC | TRUE | fmol | 0.810 | 71,840 |
| 40765007 | MCHC [Entitic Mass/volume] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | g/L | 0.808 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.802 | 0 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.797 | 39,847,170 |
| 3051950 | MCV [Entitic mean volume] in Cord blood | LOINC | TRUE | fL | 0.790 | 5,060 |
| 3049858 | Reticulocyte mean volume [Entitic volume] in Reticulocytes | LOINC | TRUE | fL | 0.788 | 17,080 |
| 3039385 | Mean sphered cell volume [Entitic volume] in Red Blood Cells | LOINC | TRUE | fL | 0.788 | 0 |
| 37169101 | Erythrocytes MCV (mean corpuscular volume) in blood | SNOMED | TRUE |  | 0.779 | 0 |
| 40765004 | MCH [Entitic mass] in Fetus by Automated count | LOINC | TRUE | pg | 0.776 | 0 |
| 37393851 | MCV - Mean corpuscular volume | SNOMED | TRUE |  | 0.768 | 10,899,750 |
| 40765003 | MCV [Entitic mean volume] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | fL | 0.766 | 4,570 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.766 | 59,584,140 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.760 | 0 |
| 37393850 | MCHC - Mean corpuscular haemoglobin concentration | SNOMED | TRUE |  | 0.757 | 0 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.742 | 0 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.731 | 2,795,540 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.729 | 684,850 |
| 1469476 | Anti-hypertensive drug panel - Urine | LOINC | TRUE |  | 0.720 | 0 |
| 3050452 | Leukogram panel - Blood | LOINC | TRUE |  | 0.710 | 0 |
| 40761509 | Erythrocyte morphology panel - Blood | LOINC | TRUE |  | 0.702 | 87,200 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.698 | 169,163,810 |
| 40758546 | Short blood pressure panel | LOINC | TRUE |  | 0.697 | 0 |
| 2721185 | Eosinophil count, blood, direct | HCPCS | TRUE |  | 0.690 | 18,810 |
| 37208633 | Eosinophil count in blood | SNOMED | TRUE |  | 0.681 | 0 |
| 3044016 | Orthostatic blood pressure panel | LOINC | TRUE |  | 0.666 | 0 |
| 40761508 | Leukocyte morphology panel - Blood | LOINC | TRUE |  | 0.663 | 0 |
| 4064377 | Depression screening | SNOMED | TRUE |  | 0.659 | 11,627,890 |
| 21494970 | Cardiovascular physiologic assessment panel | LOINC | TRUE |  | 0.649 | 0 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.645 | 0 |
| 21491692 | Cardiovascular disease history panel | LOINC | TRUE |  | 0.631 | 0 |
| 46235080 | Noninvasive arteriosclerosis studies panel | LOINC | TRUE |  | 0.629 | 0 |
| 3028846 | Blood pressure device panel | LOINC | TRUE |  | 0.629 | 0 |
| 40219428 | Depression assessment scale | OMOP Extension | TRUE |  | 0.626 | 0 |
| 4101715 | General health panel | SNOMED | TRUE |  | 0.626 | 61,285,320 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.625 | 0 |
| 21491817 | Comorbid condition panel | LOINC | TRUE |  | 0.606 | 0 |
| 4159564 | Depression anxiety scale | SNOMED | TRUE |  | 0.605 | 0 |
| 606842 | Psychotic Depression Assessment Scale | SNOMED | TRUE |  | 0.599 | 0 |
| 44788755 | Depression screening using questions | SNOMED | TRUE |  | 0.596 | 0 |
| 4169506 | WHO depression scale | SNOMED | TRUE |  | 0.594 | 0 |
| 1002411 | Depression score | LOINC | TRUE |  | 0.582 | 0 |
| 21494982 | Neurological assessment panel | LOINC | TRUE |  | 0.581 | 0 |
| 4164828 | Depression self rating scale | SNOMED | TRUE |  | 0.580 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9550 | b-perusverenkuva |  |  | 95461 | 17266 | 100% | name | 100 |  |  | N[1163] |  |  |  | Blood |  | CBC panel - Blood |
| 9551 | b-perusverenkuva+trombosyytit |  |  | 181476 | 47780 | 100% | name | 100 |  |  | N[15841] |  |  |  | Blood |  | CBC panel - Blood |
| 9552 | b-perusverenkuva,leuk.erittelylaskentakoneella |  |  | 7550 | 1760 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC W Auto Differential panel - Blood |
| 9553 | b-perusverenkuva,leukos.kon.eritt.,tromb.jaretik. |  |  | 201 | 134 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC W Auto Differential and Reticulocytes panel - Blood |
| 9554 | b-perusverenkuva,leukos.kon.eritt.,trombos.jaretikulos. |  |  | 875 | 518 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC W Auto Differential and Reticulocytes panel - Blood |
| 9555 | b-perusverenkuva,leukosyyttienerittelylaskenta,koneellinen |  |  | 14549 | 5019 | 100% | name | 100 |  |  | N[24] |  |  |  | Blood |  | CBC W Auto Differential panel - Blood |
| 9556 | b-perusverenkuva,paikallisanalytiikka |  |  | 1868 | 1193 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC panel - Blood |
| 9557 | b-perusverenkuva,tromb+neutr |  |  | 2128 | 695 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC and Neutrophils panel - Blood |
| 9558 | b-perusverenkuva,trombosyytit |  |  | 1472 | 632 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC panel - Blood |
| 9559 | b-perusverenkuva,trombosyytitjaeosinofiilit |  |  | 1151 | 961 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC and Eosinophils panel - Blood |
| 9560 | b-perusverenkuva,trombosyytitjakonediffi |  |  | 4338 | 1256 | 100% | name | 100 |  |  | N[24] |  |  |  | Blood |  | CBC W Auto Differential panel - Blood |
| 9561 | b-perusverenkuva,trombosyytitjaneutrofiilit |  |  | 34879 | 7648 | 100% | name | 100 |  |  | N[11] |  |  |  | Blood |  | CBC and Neutrophils panel - Blood |
| 9562 | b-perusverenkuva,trombosyytitjaneutrofiilit,pvk+neut |  |  | 11874 | 3180 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC and Neutrophils panel - Blood |
| 9563 | b-perusverenkuva,trombosyytitjaretikulosyytit |  |  | 137 | 111 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC and Reticulocytes panel - Blood |
| 9564 | b-perusverenkuvajaneutrofiilit,paikallisanalytiikka |  |  | 218 | 179 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC and Neutrophils panel - Blood |
| 9565 | b-perusverenkuvajatrombosyytit |  |  | 186864 | 52523 | 100% | name | 100 |  |  | N[3753] |  |  |  | Blood |  | CBC panel - Blood |
| 9566 | b-perusverenkuvajatrombosyytit(lks),osatutkimus |  |  | 220 | 91 | 100% | name | 100 |  |  | N[220] |  |  |  | Blood |  | CBC panel - Blood |
| 9567 | b-perusverenkuvajatrombosyytit,osatutk. |  |  | 5504 | 2063 | 100% | name | 100 |  |  | N[5504] |  |  |  | Blood |  | CBC panel - Blood |
| 9568 | b-perusverenkuvajatrombosyytit,osavastausleuk |  |  | 682 | 672 | 100% | name | 100 |  |  | A[13] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 9569 | b-perusverenkuvajatrombosyytit,vieritutkimus,osavastausb-eryt-vt |  |  | 136 | 84 | 100% | name+values | 0 | [3.3, 3.7, 3.91, 4.02, 4.27, 4.39, 4.6, 4.76, 5.2] |  |  |  |  |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 9570 | b-perusverenkuvajatrombosyytit,vieritutkimus,osavastausb-hb-vt |  |  | 136 | 84 | 100% | name+values | 0 | [105, 117, 122, 128, 132, 137, 142, 149, 155] |  |  |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 9571 | b-perusverenkuvajatrombosyytit,vieritutkimus,osavastausb-hkr-vt |  |  | 117 | 76 | 86% | name+values | 0 | [30.4, 34.8, 36.5, 37.9, 39.5, 41, 42.2, 43.7, 46.3] |  |  |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 9572 | b-perusverenkuvajatrombosyytit,vieritutkimus,osavastausb-leuk-vt |  |  | 137 | 85 | 100% | name+values | 0 | [4.8, 5.46, 5.91, 6.51, 7.29, 7.79, 8.35, 9.9, 11.4] |  |  |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 9573 | b-perusverenkuvajatrombosyytit,vieritutkimus,osavastausb-trom-vt |  |  | 133 | 81 | 100% | name+values | 0 | [153, 178, 193, 218, 234, 255, 279, 310, 353] |  |  |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 9574 | b-perusverenkuvajatrombosyytit,vieritutkimus,osavastause-mch-vt |  |  | 135 | 84 | 100% | name+values | 0 | [29, 29.7, 30.2, 30.7, 31.2, 31.7, 32.2, 32.8, 33.8] |  |  |  |  |  | Blood |  | MCH [Entitic mass] in Red Blood Cells |
| 9575 | b-perusverenkuvajatrombosyytit,vieritutkimus,osavastause-mchc-vt |  |  | 136 | 84 | 100% | name+values | 0 | [327, 330, 331, 334, 335, 336, 338, 341, 345] |  |  |  |  |  | Blood |  | MCHC [Entitic Mass/volume] in Red Blood Cells |
| 9576 | b-perusverenkuvajatrombosyytit,vieritutkimus,osavastause-mcv-vt |  |  | 136 | 84 | 100% | name+values | 0 | [87.2, 89.4, 90.5, 91.6, 92.7, 94, 95.6, 97, 99.1] |  |  |  |  |  | Blood |  | MCV [Entitic mean volume] in Red Blood Cells |
| 9577 | b-perusverenkuvajatrombosyytit,vieritutkimus,osavastause-rdw-vt |  |  | 117 | 76 | 87% | name+values | 0 | [12.1, 12.2, 12.6, 12.7, 13, 13.1, 13.3, 13.9, 15.3] |  |  |  |  |  | Blood |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 9578 | b-pvk | % | % | 1067 | 687 | 0% | name+unit+values | 0 | [13, 13, 13, 13, 14, 14, 14, 15, 42] | AF[,15] AM[,14] | N[90];H[51] |  | B -Perusverenkuva |  | Blood |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 9579 | b-pvk | e12/l | e12/l | 180 | 133 | 0% | name+unit+values | 0 | [4.35, 4.5, 4.66, 4.75, 4.83, 4.9, 4.99, 5.13, 5.35] |  | H[9] |  | B -Perusverenkuva |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 9580 | b-pvk | e9/l | e9/l | 180 | 133 | 0% | name+unit+values | 0 | [4.6, 5.3, 5.8, 6.2, 6.9, 7.6, 9.4, 210, 278] |  | H[24] |  | B -Perusverenkuva |  | Blood |  | Leukocytes [#/volume] in Blood |
| 9581 | b-pvk | fl | fl | 191 | 142 | 0% | name+unit+values | 0 | [85, 87, 88, 89, 90, 90, 91, 92, 93] |  | L[6];H[8] |  | B -Perusverenkuva |  | Blood |  | MCV [Entitic mean volume] in Red Blood Cells |
| 9582 | b-pvk | g/l | g/l | 371 | 142 | 0% | name+unit+values | 0 | [135, 143, 149, 159, 319, 329, 333, 338, 344] |  | L[14];H[14] |  | B -Perusverenkuva |  | Blood |  | MCHC [Entitic Mass/volume] in Red Blood Cells |
| 9583 | b-pvk | paketti | paketti | 273 | 120 | 0% | name+unit+values | 0 | [10920, 20520, 30520, 40920, 50820, 60620, 70220, 71120, 81220] |  | N[256] |  | B -Perusverenkuva |  | Blood |  | CBC panel - Blood |
| 9584 | b-pvk | pg | pg | 191 | 142 | 0% | name+unit+values | 0 | [28, 29, 29, 29, 30, 30, 30, 31, 32] |  |  |  | B -Perusverenkuva |  | Blood |  | MCH [Entitic mass] in Red Blood Cells |
| 9585 | b-pvk |  |  | 1119310 | 97290 | 100% | name | 100 |  |  | N[27831];A[22] | POS <1% | B -Perusverenkuva |  | Blood |  | CBC panel - Blood |
| 9586 | b-pvk+t | % | % | 16803 | 6664 | 0% | name+unit+values | 0 | [1, 1, 1, 1, 6, 12, 13, 30, 52] | AF[0,15] AM[20,45] | N[10480];A[73];L[191];H[247] |  | B -Perusverenkuva ja trombosyytit |  | Blood |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 9587 | b-pvk+t | %g | %g | 229 | 162 | 0% | name+unit+values | 0 | [50.9, 54.3, 56.5, 58.9, 60.7, 62.7, 65.4, 67.4, 72.6] |  |  |  | B -Perusverenkuva ja trombosyytit |  | Blood |  | Granulocytes/100 leukocytes in Blood |
| 9588 | b-pvk+t | %l | %l | 229 | 162 | 0% | name+unit+values | 0 | [19.1, 23, 25.8, 28.2, 30, 32, 34.4, 36, 39.5] | AF[20,45] AM[20,45] | L[25];H[7] |  | B -Perusverenkuva ja trombosyytit |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 9589 | b-pvk+t | %m | %m | 229 | 162 | 0% | name+unit+values | 0 | [6, 7, 8, 8.5, 9.2, 10, 10.4, 11.2, 12.5] |  |  |  | B -Perusverenkuva ja trombosyytit |  | Blood |  | Monocytes/100 leukocytes in Blood |
| 9590 | b-pvk+t | e9/l | e9/l | 5192 | 2524 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 4.4, 5.1, 5.8, 6.6, 7.9] | AF[3.4,8.2] AM[3.4,8.2] | N[2772];L[90];H[411] |  | B -Perusverenkuva ja trombosyytit |  | Blood |  | Leukocytes [#/volume] in Blood |
| 9591 | b-pvk+t | form | form | 373 | 266 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 1] |  | N[304] |  | B -Perusverenkuva ja trombosyytit |  | Blood |  | CBC panel - Blood |
| 9592 | b-pvk+t | g/l | g/l | 3042 | 1097 | 0% | name+unit+values | 0 | [322, 327, 330, 333, 335, 338, 341, 344, 349] | AF[320,355] AM[320,355] | N[711];L[193];H[56] |  | B -Perusverenkuva ja trombosyytit |  | Blood |  | MCHC [Entitic Mass/volume] in Red Blood Cells |
| 9593 | b-pvk+t | paketti | paketti | 269 | 242 | 0% | name+unit+values | 0 | [1, 1, 1, 1, 1, 1, 1, 1, 1] |  | N[269] |  | B -Perusverenkuva ja trombosyytit |  | Blood |  | CBC panel - Blood |
| 9594 | b-pvk+t | pg | pg | 3065 | 1108 | 0% | name+unit+values | 0 | [29, 30, 30, 31, 31, 31, 32, 32, 33.5] | AF[27,33] | N[712];L[56];H[313] |  | B -Perusverenkuva ja trombosyytit |  | Blood |  | MCH [Entitic mass] in Red Blood Cells |
| 9595 | b-pvk+t |  |  | 4812991 | 418254 | 99% | name | 100 |  | AF[20,45] AM[20,45] | N[264703];A[51574];L[16] |  | B -Perusverenkuva ja trombosyytit |  | Blood |  | CBC panel - Blood |
| 9596 | b-pvk+tkd | % | % | 567 | 157 | 0% | name+unit+values | 0 | [7.1, 8.6, 10.9, 25.1, 32.1, 38, 46.4, 52, 59.5] |  | L[28] |  | B -Perusverenkuva, leukosyyttien erittelylaskenta koneella, solujakauma, trombosyytit |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 9597 | b-pvk+tkd |  |  | 348491 | 62318 | 100% | name+values | 99.78 | [1, 1, 1, 1, 1, 1, 1, 1, 1] |  | N[4953];A[14] |  | B -Perusverenkuva, leukosyyttien erittelylaskenta koneella, solujakauma, trombosyytit |  | Blood |  | CBC W Auto Differential panel - Blood |
| 9598 | b-retikulosyytit,perusverenkuvajatrombosyytit |  |  | 1061 | 903 | 100% | name | 100 |  |  | N[77] |  |  |  | Blood |  | CBC and Reticulocytes panel - Blood |
| 9599 | masennus,erotusdiagnostiikka |  |  | 130 | 129 | 100% | name | 100 |  |  |  |  |  |  |  |  | Depression differential diagnosis panel |
| 9600 | perusverenkuva+trombosyytit |  |  | 3721 | 1523 | 100% | name | 100 |  |  |  |  |  |  |  |  | CBC panel - Blood |
| 9601 | perusverenkuva,trombosyytitjaneutrofiilit,verestä |  |  | 4749 | 1349 | 100% | name | 100 |  |  |  |  |  |  |  |  | CBC and Neutrophils panel - Blood |
| 9602 | perusverenkuvajatrombosyytit |  |  | 107781 | 18454 | 100% | name | 100 |  |  | N[5121] |  |  |  |  |  | CBC panel - Blood |
| 9603 | perusverenkuvajatrombosyytit(2474b-pvk) |  |  | 702 | 575 | 100% | name | 100 |  |  | N[702] |  |  |  |  |  | CBC panel - Blood |
| 9604 | perusverenkuvajatrombosyytit(b-pvk) |  |  | 2619 | 1613 | 100% | name | 100 |  |  | N[2619] |  |  |  |  |  | CBC panel - Blood |
| 9605 | perusverenkuvajatrombosyytit(pvk) |  |  | 2213 | 1533 | 100% | name | 100 |  |  | N[2213] |  |  |  |  |  | CBC panel - Blood |
| 9606 | perusverenkuvajatrombosyytit,verestä |  |  | 27884 | 7457 | 100% | name | 100 |  |  |  |  |  |  |  |  | CBC panel - Blood |
| 9607 | perusverenkuvatth |  |  | 149 | 130 | 100% | name | 100 |  |  | N[63] |  |  |  |  |  | CBC panel - Blood |
| 9608 | pieniverenkuvajatrombosyytit(k) |  |  | 3429 | 866 | 100% | name | 100 |  |  |  |  |  |  |  |  | CBC panel - Blood |
| 9609 | s-aqp4ab |  |  | 999 | 867 | 97% | name | 100 |  |  | N[337] | NEG 26%, BELOW 69% | S -Akvaporiini 4, vasta-aineet (Neuromyelitis optica’n diagnostiikka) |  | Serum |  | Aquaporin 4 water channel Ab [Units/volume] in Serum |
| 9610 | verenpainetauti,erotusdiagnostiikka |  |  | 189 | 188 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hypertension differential diagnosis panel |

