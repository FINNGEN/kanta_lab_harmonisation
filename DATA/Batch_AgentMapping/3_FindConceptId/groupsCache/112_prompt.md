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
Here is group 112.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3033533 | Heterophile Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 1,320,340 |
| 3025662 | Manual Differential panel - Blood | LOINC | TRUE |  | 1.000 | 3,594,510 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,420 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,120 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 33,315,770 |
| 3027831 | CD3-CD16+CD56+ (Natural killer) cells/cells in Blood | LOINC | TRUE | % | 0.974 | 115,280 |
| 3007449 | CD3+CD8+ (T8 suppressor) cells/cells in Blood | LOINC | TRUE | % | 0.969 | 1,055,440 |
| 3014037 | CD3+CD4+ (T4 helper) cells/cells in Blood | LOINC | TRUE | % | 0.969 | 1,379,560 |
| 1761703 | CD3+CD8+ (T8 suppressor) cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.949 | 0 |
| 3009490 | Mononuclear cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.941 | 33,060 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 25,690 |
| 3020946 | Heterophile Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.935 | 253,680 |
| 1761320 | CD3+CD4+ (T4 helper) cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.933 | 0 |
| 42868526 | Granulocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 3026802 | Heterophile Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.929 | 21,450 |
| 3031121 | CD3+CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.923 | 13,480 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.923 | 12,080 |
| 3015187 | Cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.920 | 12,520 |
| 42868528 | Mononuclear cells/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.920 | 0 |
| 1616424 | Nucleated erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.918 | 0 |
| 3046383 | Heterophile Ab [Presence] in Control Serum | LOINC | TRUE |  | 0.917 | 0 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.914 | 0 |
| 3007238 | Nucleated erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.913 | 20,005,040 |
| 42870530 | Heterophile Ab [Presence] in Blood by Immunoassay | LOINC | TRUE |  | 0.910 | 0 |
| 36660727 | Heterophile Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.909 | 0 |
| 3003466 | CD3+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.909 | 18,590 |
| 3006135 | Nucleated erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.908 | 9,040,580 |
| 40758220 | CD3-CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.906 | 2,240 |
| 3000683 | CD3+CD8+ (T8 suppressor) cells/cells in Body fluid | LOINC | TRUE | % | 0.906 | 3,110 |
| 3034432 | CD3-CD16+CD56+ (Natural killer) cells/cells in Specimen | LOINC | TRUE | % | 0.904 | 29,100 |
| 3033090 | Heterophile Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.902 | 0 |
| 3001575 | CD3-CD16+CD56+ (Natural killer) cells/cells in Tissue | LOINC | TRUE | % | 0.900 | 0 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.897 | 20,710 |
| 3002870 | CD3+CD4+ (T4 helper) cells/cells in Body fluid | LOINC | TRUE | % | 0.895 | 2,760 |
| 3015455 | CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.895 | 206,110 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.895 | 28,650 |
| 3003300 | CD3-CD16+CD56+ (Natural killer) cells/cells in Bone marrow | LOINC | TRUE | % | 0.894 | 1,120 |
| 3031042 | Nucleated cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.893 | 43,730 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.890 | 67,960 |
| 3010004 | Heterophile Ab [Presence] in Serum by Sheep Cell Agglutination | LOINC | TRUE |  | 0.890 | 9,490 |
| 3031004 | Mononuclear cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.889 | 1,488,010 |
| 3033899 | CD3+CD8+ (T8 suppressor) cells/cells in Specimen | LOINC | TRUE | % | 0.888 | 89,190 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.888 | 88,370 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.888 | 36,910 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.887 | 48,290 |
| 648030 | Heterophile Ab [Measurement] in Serum | LOINC | FALSE |  | 0.886 | 0 |
| 46234827 | Other cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 0 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 11,070 |
| 3001405 | CD3+CD8+ (T8 suppressor) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.883 | 1,101,260 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.882 | 13,205,110 |
| 3009722 | CD16C+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.882 | 0 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.879 | 102,610 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.874 | 3,280 |
| 3018724 | CD3+CD8+ (T8 suppressor) cells/cells in Bone marrow | LOINC | TRUE | % | 0.872 | 5,810 |
| 40765176 | Nucleated erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.872 | 0 |
| 3000541 | Mononuclear cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.870 | 6,570 |
| 3029895 | CD3+CD4+ (T4 helper) cells/cells in Tissue | LOINC | TRUE | % | 0.869 | 5,580 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.868 | 85,270 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.868 | 2,680 |
| 3000739 | CD3+CD4+ (T4 helper) cells/cells in Specimen | LOINC | TRUE | % | 0.867 | 63,660 |
| 40765009 | Nucleated erythrocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*9/L | 0.865 | 0 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 0.865 | 362,010,460 |
| 3008797 | Heterophile Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.864 | 2,020 |
| 3006032 | Nucleated erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.864 | 49,780 |
| 1175426 | CD3 cells/Lymphocytes in Blood | LOINC | TRUE | % | 0.855 | 0 |
| 3032343 | Mesothelial cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.855 | 0 |
| 42869454 | Mononuclear cells/Leukocytes in Body fluid by Automated count | LOINC | TRUE | % | 0.849 | 1,800 |
| 3020707 | Mononuclear cells/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.848 | 370,630 |
| 3028167 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.847 | 1,335,590 |
| 3032950 | CD3+CD4+CD45RO+CD45RA+ cells/cells in Blood | LOINC | TRUE | % | 0.847 | 0 |
| 1091304 | Synovial lining cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 3016396 | Synovial cells [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.844 | 1,010 |
| 3013640 | Mononuclear cells/Leukocytes in Semen | LOINC | TRUE | % | 0.838 | 0 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.837 | 58,800 |
| 3032941 | Macrophages [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.837 | 1,640 |
| 3036391 | Cells Counted Total [#] in Synovial fluid | LOINC | TRUE | 1 | 0.833 | 15,210 |
| 3031142 | Granulocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.825 | 6,450 |
| 3039497 | Nucleated cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.824 | 6,030 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.816 | 0 |
| 3050452 | Leukogram panel - Blood | LOINC | TRUE |  | 0.807 | 0 |
| 3009823 | Mononuclear cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.803 | 3,990 |
| 3039071 | Ependymal cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.796 | 0 |
| 3029037 | Other cells/Leukocytes [Identifier] in Synovial fluid | LOINC | TRUE |  | 0.791 | 0 |
| 3034891 | Synovial lining cells/cells in Synovial fluid | LOINC | TRUE | % | 0.788 | 28,280 |
| 40761508 | Leukocyte morphology panel - Blood | LOINC | TRUE |  | 0.780 | 0 |
| 3031314 | Other cells/Leukocytes [Identifier] in Cerebral spinal fluid | LOINC | TRUE |  | 0.779 | 2,200 |
| 40761533 | Casts panel - Urine sediment | LOINC | TRUE |  | 0.767 | 0 |
| 3007666 | Histiocytes/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.767 | 2,800 |
| 3966464 | Crystals panel - Urine | LOINC | TRUE |  | 0.766 | 0 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.765 | 613,875,770 |
| 3044045 | Cell count and Differential panel - Body fluid | LOINC | TRUE |  | 0.763 | 130,020 |
| 3003542 | Nonhematic cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.759 | 0 |
| 3011271 | Mesothelial cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.754 | 68,730 |
| 3029692 | CD61 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.753 | 0 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.753 | 237,200 |
| 3034689 | CD3 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.752 | 0 |
| 3030283 | CD81 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.749 | 0 |
| 3037799 | Differential panel - Body fluid | LOINC | TRUE |  | 0.747 | 33,030 |
| 3029053 | CD9 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.747 | 0 |
| 3030186 | CD42 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.747 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.745 | 684,850 |
| 36303790 | Epithelial cells [Presence] in Urine | LOINC | TRUE |  | 0.745 | 34,860 |
| 40761534 | Crystals panel - Urine sediment | LOINC | TRUE |  | 0.744 | 24,290 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.742 | 3,119,440 |
| 40761539 | Cells [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.740 | 0 |
| 3043694 | Mesothelial cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.739 | 11,650 |
| 46234831 | Other cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.733 | 2,190 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.733 | 2,670 |
| 3023869 | Synovial lining cells [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.732 | 10,200 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.731 | 1,890 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.730 | 0 |
| 4042254 | Urine microscopy for cells | SNOMED | TRUE |  | 0.728 | 14,560 |
| 1092033 | Epithelial cells [Presence] in Urine sediment | LOINC | TRUE |  | 0.728 | 0 |
| 3021223 | Hemogram without Platelets and with Manual Differential panel - Blood | LOINC | TRUE |  | 0.727 | 142,340 |
| 3045971 | Malignant cells/cells in Synovial fluid | LOINC | TRUE | % | 0.722 | 0 |
| 3030494 | Manual differential performed [Presence] in Blood | LOINC | TRUE |  | 0.719 | 765,700 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 0.713 | 3,040 |
| 647537 | Epithelial cells [Measurement] in Urine sediment | LOINC | FALSE |  | 0.712 | 0 |
| 46235833 | Other cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.711 | 4,090 |
| 40761557 | Bladder cells [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.710 | 0 |
| 21495030 | Cell count and Differential panel - Dialysis fluid | LOINC | TRUE |  | 0.709 | 0 |
| 3044039 | Cell count panel - Body fluid | LOINC | TRUE |  | 0.709 | 35,050 |
| 3030856 | Unidentified cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.709 | 0 |
| 3041418 | Urinalysis type of non-squamous epithelial cells panel - Urine by Computer assisted method | LOINC | TRUE |  | 0.708 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.707 | 1,136,100 |
| 4014489 | Cell count, urine | SNOMED | TRUE |  | 0.706 | 0 |
| 1092089 | Epithelial cells.squamous [Presence] in Urine | LOINC | TRUE |  | 0.705 | 0 |
| 44787056 | Differential panel - Cord blood | LOINC | TRUE |  | 0.704 | 0 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.703 | 667,050 |
| 1617005 | Zimnitsky urine concentration panel - Urine | LOINC | TRUE |  | 0.703 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.703 | 989,750 |
| 3040291 | Chromium panel - Urine | LOINC | TRUE |  | 0.702 | 0 |
| 3019767 | Volatiles panel - Urine | LOINC | TRUE |  | 0.699 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.697 | 225,450 |
| 3053331 | Differential cell count method - Blood | LOINC | TRUE |  | 0.678 | 2,691,310 |
| 3027945 | Reticulocytes/Erythrocytes in Blood | LOINC | TRUE | % | 0.670 | 3,837,440 |
| 3044637 | Erythrocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.665 | 2,430 |
| 3046876 | Cell Fractions/Differential [Interpretation] in Blood | LOINC | TRUE |  | 0.664 | 1,381,880 |
| 1988822 | Erythrocytes [Presence] in Body fluid by Automated | LOINC | TRUE |  | 0.662 | 0 |
| 3023451 | Erythrocytes [Morphology] in Blood by Automated count | LOINC | TRUE |  | 0.661 | 412,670 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.658 | 0 |
| 3002809 | Reticulocytes/Erythrocytes in Blood by Manual | LOINC | TRUE | % | 0.652 | 210,660 |
| 3012764 | Erythrocyte [Morphology] in Blood | LOINC | TRUE |  | 0.646 | 4,277,320 |
| 1450296 | Red blood cell count in blood | SNOMED | TRUE |  | 0.646 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5050 | -diffi |  |  | 787 | 674 | 100% | name | 100 |  |  | N[361] |  |  |  |  |  | WBC differential panel - Blood |
| 5051 | mononukleaariset |  |  | 5578 | 3796 | 100% | name+values | 3.64 | [9, 17, 30, 46, 65, 79, 88, 94, 97] |  |  |  |  |  |  |  | Mononuclear cells/100 leukocytes |
| 5052 | mononukleaarisetsolut,nivelneste | % | % | 694 | 466 | 56% | name+unit+values | 0 | [6, 10, 14, 21, 28, 40, 56, 77, 89] |  |  |  |  |  |  |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 5053 | mononukleaarisetsolut,nivelneste |  |  | 536 | 398 | 44% | name | 100 |  |  |  |  |  |  |  |  | Mononuclear cells in Synovial fluid |
| 5054 | muutsolut,nivelneste |  |  | 1223 | 851 | 98% | name | 100 |  |  |  |  |  |  |  |  | Other cells in Synovial fluid |
| 5055 | muutsolut,selkäydinneste |  |  | 721 | 562 | 100% | name | 100 |  |  | N[12] |  |  |  |  |  | Other cells in Cerebral spinal fluid |
| 5056 | nk-solujenosuus(määritettynäcd3-/cd16+/cd56+-soluina) | % | % | 947 | 431 | 100% | name+unit+values | 0 | [4, 8, 10, 13, 15, 17, 21, 27, 37] |  | N[686];A[261] |  |  |  |  |  | CD3-CD16+CD56+ (Natural killer) cells/100 lymphocytes in Blood |
| 5057 | punasolujenerittelylaskenta |  |  | 563 | 381 | 90% | name+values | 6.22 | [12, 12, 12, 13, 13, 13, 13, 14, 14] |  | A[59] |  |  |  |  |  | Erythrocytes differential in Blood |
| 5058 | punasolujenesiasteet(erytroblastit) | e9/l | e9/l | 1221 | 838 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[1206] |  |  |  |  |  | Nucleated erythrocytes [#/volume] in Blood |
| 5059 | s-monab-o |  |  | 9042 | 8180 | 100% | name | 100 |  |  | N[941];A[227] | POS 9%, NEG 86% | S -Mononukleoosi, vasta-aineet (kval) |  | Serum | Qualitative test (also semi-quantitative) | Heterophile Ab [Presence] in Serum |
| 5060 | solut,nivelneste | e6/l | e6/l | 891 | 596 | 82% | name+unit+values | 0 | [120, 251, 508, 1215, 3074, 5952, 10180, 19260, 40100] |  | A[566] |  |  |  |  |  | Cells [#/volume] in Synovial fluid |
| 5061 | solut,virtsasta |  |  | 6919 | 2383 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cells in Urine |
| 5062 | sy-mononukleaarisetvalkosolut | % | % | 565 | 386 | 83% | name+unit+values | 0 | [6, 12, 16, 24, 34, 51, 66, 78, 92] |  | N[113] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 5063 | sy-polymorfonukleaarisetvalkosolut | % | % | 568 | 388 | 83% | name+unit+values | 0 | [8, 22, 34, 50, 66, 77, 84, 88, 94] |  | N[116] |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 5064 | t-auttajasolujenosuus(määritettynäcd3+cd4+soluina) | % | % | 947 | 431 | 100% | name+unit+values | 0 | [14, 18, 21, 25, 30, 36, 44, 50, 59] |  | N[405];A[542] |  |  |  | Thrombocyte |  | CD3+CD4+ (T4 helper) cells/100 lymphocytes in Blood |
| 5065 | t-estäjäsolujenosuus(määritettynäcd3+cd8+soluina) | % | % | 947 | 431 | 100% | name+unit+values | 0 | [14, 20, 24, 28, 33, 38, 45, 52, 65] |  | N[533];A[414] |  |  |  | Thrombocyte |  | CD3+CD8+ (T8 suppressor) cells/100 lymphocytes in Blood |
| 5066 | u-diffi |  |  | 1269 | 1049 | 98% | name | 100 |  |  | N[46] | POS <1% | U -Solut, erittelylaskenta |  | Urine |  | Cells differential panel - Urine |
| 5067 | u-solut,peruslaskenta |  |  | 3078 | 1394 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Cells panel - Urine |
| 5068 | verenvalkosolujenerittelylaskennanmikrosk.tarkistus |  |  | 4601 | 1496 | 100% | name | 100 |  |  | N[840] |  |  |  |  |  | Manual differential panel - Blood |

