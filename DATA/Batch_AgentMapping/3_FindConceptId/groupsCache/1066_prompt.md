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
Here is group 1066.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3038553 | Body mass index (BMI) [Ratio] | LOINC | TRUE |  | 1.000 | 1,359,599,690 |
| 3020891 | Body temperature | LOINC | TRUE |  | 1.000 | 1,936,061,220 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 280,827,340 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 5,701,050 |
| 3012565 | Volume of 24 hour Urine | LOINC | TRUE | mL | 1.000 | 1,170,300 |
| 3041082 | Glomerular basement membrane Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 1.000 | 1,490 |
| 3005532 | Lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 80,160 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 1.000 | 20,300 |
| 4172830 | Waist circumference | SNOMED | TRUE |  | 1.000 | 473,020 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 0.979 | 394,980,000 |
| 40763307 | MGMT gene methylation [Presence] in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.978 | 0 |
| 40761889 | Glomerular basement membrane IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.975 | 0 |
| 3004437 | Lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.947 | 61,580 |
| 3003540 | Lymphocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.939 | 88,370 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 3002328 | Lymphocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.930 | 95,650 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.920 | 58,800 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.917 | 184,384,600 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.914 | 23,920 |
| 3017768 | Volume [Flow] of 24 hour Urine | LOINC | TRUE | L/(24.h) | 0.914 | 200,510 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.903 | 158,057,640 |
| 3046289 | Variant lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.901 | 18,630 |
| 3041655 | Glomerular basement membrane Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.899 | 1,600 |
| 3020392 | Lymphocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.898 | 1,400 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.896 | 9,094,230 |
| 44786796 | Mononuclear cells [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.895 | 0 |
| 40761890 | Glomerular basement membrane IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.895 | 0 |
| 3021753 | Lymphocytes clefted/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.893 | 0 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.890 | 1,809,660 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,990,990 |
| 3000518 | Abnormal lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.888 | 49,270 |
| 3020927 | Lymphocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.888 | 113,720 |
| 40765994 | Glomerular basement membrane Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.887 | 1,540 |
| 3021876 | Lymphocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.887 | 45,070 |
| 3028895 | Lymphoblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.886 | 1,750 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 36304833 | Body mass index (BMI) [Ratio] Estimated | LOINC | TRUE |  | 0.884 | 6,565,270 |
| 40760847 | Basement membrane Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.881 | 0 |
| 40759667 | Tubular basement membrane IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.881 | 0 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3020853 | Mononuclear cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.877 | 48,480 |
| 44816740 | Lymphocytes/cells in Lymph node by Manual count | LOINC | TRUE | % | 0.877 | 0 |
| 42868524 | Mononuclear cells/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.876 | 0 |
| 1091464 | Basement membrane IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.876 | 0 |
| 3000360 | BRCA1 gene c.5382insC [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.876 | 0 |
| 3003329 | Lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.875 | 50,660 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.874 | 3,170,000 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.874 | 11,540 |
| 40770974 | Glomerular basement membrane IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.873 | 0 |
| 40760772 | Tubular basement membrane Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.873 | 0 |
| 3043989 | Variant lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.872 | 21,010 |
| 3014662 | BRCA2 gene c.6174delT [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.872 | 0 |
| 3030845 | Lymphocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.870 | 3,820 |
| 3035870 | Volume of 24 hour Specimen | LOINC | TRUE | mL | 0.868 | 18,700 |
| 3005580 | BRCA1 gene.c.185 del AG [presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.866 | 0 |
| 3017835 | Volume of 4 hour Urine | LOINC | TRUE | mL | 0.866 | 0 |
| 3030833 | Lymphocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.865 | 7,670 |
| 3040808 | Maximum clot firmness [Length] in Blood by Thromboelastography | LOINC | TRUE | mm | 0.861 | 72,680 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.861 | 64,470 |
| 3026434 | Volume of 12 hour Urine | LOINC | TRUE | mL | 0.859 | 0 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.858 | 0 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.858 | 544,310 |
| 3024595 | Lymphocytes/Leukocytes in Sputum | LOINC | TRUE | % | 0.857 | 0 |
| 3040477 | Monocytes/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.856 | 0 |
| 40766799 | MGMT gene methylation score in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.855 | 0 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.854 | 0 |
| 3040782 | Maximum clot firmness.extrinsic coagulation system activated.platelets inhibited [Length] in Blood by Rotational TEG | LOINC | TRUE | mm | 0.854 | 12,250 |
| 1616646 | Clot formation kaolin+tissue factor induced [Time] in Blood | LOINC | TRUE | min | 0.853 | 0 |
| 3039607 | Maximum clot firmness.extrinsic coagulation system activated [Length] in Blood by Rotational TEG | LOINC | TRUE | mm | 0.852 | 29,870 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.852 | 0 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.852 | 232,970 |
| 21490586 | Blood temperature | LOINC | TRUE |  | 0.851 | 0 |
| 3041078 | Clot formation [Time] in Blood by Thromboelastography | LOINC | TRUE | s | 0.851 | 69,820 |
| 3039870 | Maximum clot firmness.intrinsic coagulation system activated [Length] in Blood by Rotational TEG | LOINC | TRUE | mm | 0.851 | 6,880 |
| 1617069 | Maximum amplitude tissue factor induced+platelet glycoprotein IIb-IIIa receptor inhibited [Length] in Blood | LOINC | TRUE | mm | 0.848 | 0 |
| 44816925 | NPM1 gene mutations found [Identifier] in Bone marrow by Molecular genetics method Nominal | LOINC | TRUE |  | 0.848 | 0 |
| 3015233 | Abnormal lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.848 | 5,924,150 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.846 | 2,680 |
| 3040527 | Maximum clot firmness.extrinsic coagulation system activated.fibrinolysis suppressed [Length] in Blood by Rotational TEG | LOINC | TRUE | mm | 0.846 | 3,900 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.846 | 487,640 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.844 | 0 |
| 3042353 | Volume of 72 hour Urine | LOINC | TRUE | mL | 0.842 | 0 |
| 40759893 | Lymphocytes/Leukocytes in Tissue | LOINC | TRUE | % | 0.841 | 0 |
| 3026462 | Lymphocytes clefted/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 0 |
| 3022345 | Volume of 8 hour Urine | LOINC | TRUE | mL | 0.837 | 0 |
| 3029984 | BRCA1+BRCA2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.834 | 3,380 |
| 3031758 | Variant lymphocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.831 | 0 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.830 | 3,530 |
| 3031744 | Variant lymphocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.826 | 0 |
| 3020720 | BRCA1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.824 | 8,980 |
| 3039879 | Maximum clot firmness.intrinsic coagulation system activated.heparin insensitive [Length] in Blood by Rotational TEG | LOINC | TRUE | mm | 0.824 | 2,640 |
| 3020381 | Volume of 2 hour Urine | LOINC | TRUE | mL | 0.824 | 0 |
| 1617151 | Maximum amplitude kaolin+tissue factor induced [Length] in Blood | LOINC | TRUE | mm | 0.823 | 0 |
| 3002006 | Lymphocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.822 | 135,040 |
| 3040555 | Clot formation.extrinsic coagulation system activated [Time] in Blood by Rotational TEG | LOINC | TRUE | s | 0.822 | 18,480 |
| 43054969 | NPM1 gene c.956dupTCTG transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.821 | 0 |
| 3014553 | Volume of 10 hour Urine | LOINC | TRUE | mL | 0.821 | 0 |
| 3035140 | Volume of 24 hour Stool | LOINC | TRUE | mL | 0.821 | 0 |
| 903122 | Waist circumference location | PPI | FALSE |  | 0.821 | 0 |
| 3048642 | BRCA2 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.820 | 8,980 |
| 1617473 | Clot initiation.kaolin+tissue factor induced [Time] in Blood | LOINC | TRUE | min | 0.820 | 0 |
| 1616341 | Maximum amplitude tissue factor induced+platelet glycoprotein IIb-IIIa receptor inhibited [Length] in Blood by Resonance TEG | LOINC | TRUE | mm | 0.819 | 0 |
| 3041952 | Clot initiation [Time] in Blood by Thromboelastography | LOINC | TRUE | s | 0.818 | 71,040 |
| 43054970 | NPM1 gene c.960insCCTG transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.817 | 0 |
| 1633488 | Minimal residual disease | Cancer Modifier | TRUE |  | 0.817 | 0 |
| 43054968 | NPM1 gene c.960insCATG transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.816 | 0 |
| 3031467 | Mononuclear cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.814 | 0 |
| 645283 | Maximum clot strength amplitude [Length] in Blood by Thromboelastography.extrinsic coagulation system activated | LOINC | FALSE |  | 0.814 | 0 |
| 36660362 | BRCA1+BRCA2 gene deletion+duplication and full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.814 | 39,790 |
| 40762134 | BRCA1+BRCA2 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.811 | 3,200 |
| 40761517 | MLH1 gene methylation [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.810 | 0 |
| 1617699 | Maximum amplitude kaolin+tissue factor induced [Length] in Blood by Resonance TEG | LOINC | TRUE | mm | 0.808 | 0 |
| 3039622 | Clot formation.intrinsic coagulation system activated [Time] in Blood by Rotational TEG | LOINC | TRUE | s | 0.808 | 9,820 |
| 37474014 | 6-methylmercaptopurine molar concentration in red blood cell | SNOMED | FALSE |  | 0.808 | 0 |
| 36203618 | Clot formation+Clotting time of Blood by Thromboelastography | LOINC | TRUE | min | 0.808 | 26,640 |
| 645492 | Maximum clot strength amplitude [Length] in Blood by Thromboelastography.extrinsic coagulation system activated.fibrinolysis | LOINC | FALSE |  | 0.807 | 0 |
| 4245376 | Abdominal circumference | SNOMED | TRUE |  | 0.806 | 534,530 |
| 40769415 | Maximum clot firmness [Length] in Blood by Thromboelastography --after addition of heparinase | LOINC | TRUE | mm | 0.805 | 3,490 |
| 3041105 | Maximum lysis.extrinsic coagulation system activated [Length fraction] in Blood by Rotational TEG | LOINC | TRUE | % | 0.803 | 14,440 |
| 3049254 | BRCA2 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.802 | 3,420 |
| 1989214 | Clot formation.kaolin induced [Time] in Blood by Resonance TEG | LOINC | TRUE | min | 0.802 | 0 |
| 40757579 | NPM1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.801 | 0 |
| 40759238 | Waist Circumference by WHI | LOINC | TRUE |  | 0.801 | 0 |
| 40762647 | GSTP1 gene+APC gene methylation [Presence] in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.801 | 0 |
| 3002832 | BRCA1 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.801 | 3,300 |
| 21490587 | Arterial blood temperature | LOINC | TRUE |  | 0.800 | 0 |
| 1091125 | Protein.monoclonal [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.800 | 0 |
| 3039596 | Maximum lysis [Length fraction] in Blood by Thromboelastography | LOINC | TRUE | % | 0.800 | 1,560 |
| 37172591 | 6-Methylmercaptopurine nucleotide mass concentration in plasma | SNOMED | TRUE |  | 0.799 | 0 |
| 1616988 | Maximum amplitude activator F induced [Length] in Blood | LOINC | TRUE | mm | 0.798 | 0 |
| 648536 | Maximum clot strength amplitude [Length] in Blood by Thromboelastography.extrinsic coagulation system activated.platelets | LOINC | FALSE |  | 0.798 | 0 |
| 19643489 | NPM1 gene rearrangement measurement | OMOP Genomic | FALSE |  | 0.797 | 0 |
| 3041070 | Clot formation.extrinsic coagulation system activated.fibrinolysis suppressed [Time] in Blood by Rotational TEG | LOINC | TRUE | s | 0.796 | 1,960 |
| 3014854 | Endomysium Ab [Presence] in Serum | LOINC | TRUE |  | 0.796 | 5,780 |
| 3020630 | Protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.795 | 233,663,530 |
| 3041664 | Maximum lysis.intrinsic coagulation system activated [Length fraction] in Blood by Rotational TEG | LOINC | TRUE | % | 0.795 | 5,040 |
| 3021598 | Mucoprotein [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.793 | 0 |
| 647665 | Maximum clot strength amplitude [Length] in Blood by Thromboelastography.intrinsic coagulation system activated | LOINC | FALSE |  | 0.792 | 0 |
| 3025926 | Body temperature - Core | LOINC | TRUE |  | 0.792 | 0 |
| 1176170 | Maximum amplitude activator F induced [Length] in Blood by Resonance TEG | LOINC | TRUE | mm | 0.790 | 5,020 |
| 1617392 | Maximum amplitude arachidonate induced [Length] in Blood | LOINC | TRUE | mm | 0.790 | 0 |
| 1761896 | Clot formation.extrinsic coagulation system activated.platelets inhibited [Time] in Blood by Rotational TEG | LOINC | TRUE | s | 0.790 | 0 |
| 3044992 | 6-Methylmercaptopurine [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.790 | 0 |
| 3043636 | Macroprolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.789 | 7,020 |
| 3038135 | Macroglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.788 | 75,668,560 |
| 3021117 | Striated muscle Ab [Presence] in Serum | LOINC | TRUE |  | 0.787 | 25,620 |
| 3021997 | Mannose-binding protein [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.785 | 3,170 |
| 43055276 | NPM1 gene c.956dupTCTG transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.785 | 0 |
| 3045420 | Muscle sarcolemma Ab [Presence] in Serum | LOINC | TRUE |  | 0.783 | 0 |
| 3028026 | IgM [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.782 | 2,325,670 |
| 43055275 | NPM1 gene c.960insCATG transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.782 | 0 |
| 40770992 | Lymphocytes [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.782 | 0 |
| 645338 | Gene mutations present/reference genome sequence in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.782 | 0 |
| 40757578 | FLT3 gene targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.781 | 1,840 |
| 43055274 | NPM1 gene c.960insCCTG transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.780 | 0 |
| 3040187 | Lymphocytes [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.780 | 0 |
| 36659685 | Maximum amplitude arachidonate induced [Length] in Blood by Resonance TEG | LOINC | TRUE | mm | 0.780 | 2,290 |
| 37172766 | 6-Mercaptopurine molar concentration in red blood cells | SNOMED | TRUE |  | 0.780 | 0 |
| 37019573 | Body temperature - Brain | LOINC | TRUE |  | 0.779 | 0 |
| 3965463 | Clot initiation.kaolin induced [Time] in Blood by Thromboelastography | LOINC | TRUE | min | 0.779 | 0 |
| 3046003 | Blasts/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.777 | 0 |
| 1091032 | Multiple myeloma minimal residual disease analysis [Presence] in Bone marrow by NAA with non-probe detection | LOINC | TRUE |  | 0.775 | 0 |
| 3039615 | Maximum lysis.extrinsic coagulation system activated.fibrinolysis suppressed [Length fraction] in Blood by Rotational TEG | LOINC | TRUE | % | 0.775 | 0 |
| 19643661 | NPM1 exon 12 mutation measurement | OMOP Genomic | FALSE |  | 0.774 | 0 |
| 3005932 | Smooth muscle Ab [Presence] in Serum | LOINC | TRUE |  | 0.773 | 190,210 |
| 40483362 | Measurement of circumference of waist | SNOMED | TRUE |  | 0.773 | 754,130 |
| 3052926 | Gene mutations tested for [#] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.772 | 2,220 |
| 37160496 | Waist circumference at narrowest point | SNOMED | TRUE |  | 0.772 | 0 |
| 40762636 | Body mass index (BMI) [Percentile] | LOINC | TRUE |  | 0.771 | 7,757,210 |
| 3042717 | Mercaptopurine [Presence] in Blood | LOINC | TRUE |  | 0.771 | 0 |
| 3007796 | Mercaptopurine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.769 | 1,780 |
| 40759235 | Waist Circumference by NHANES | LOINC | TRUE |  | 0.767 | 0 |
| 3964956 | Clot formation.kaolin induced [Time] in Blood by Thromboelastography | LOINC | TRUE | min | 0.767 | 0 |
| 3016278 | Endomysium IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.766 | 434,680 |
| 3039621 | Maximum lysis.intrinsic coagulation system activated.heparin insensitive [Length fraction] in Blood by Rotational TEG | LOINC | TRUE | % | 0.764 | 0 |
| 648800 | Abdomen Circumference | LOINC | FALSE |  | 0.762 | 0 |
| 44816759 | IgM.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.759 | 1,940 |
| 3024048 | APC gene p.Ile1307Lys [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.759 | 0 |
| 3021241 | Myocardium Ab [Presence] in Serum | LOINC | TRUE |  | 0.759 | 1,140 |
| 1988594 | MET gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.759 | 0 |
| 3039264 | MT-TK gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.758 | 0 |
| 1761781 | IDH1 gene exon 4 targeted mutation analysis [Presence] in Blood or Marrow by Molecular genetics method | LOINC | TRUE |  | 0.758 | 0 |
| 40759236 | Waist Circumference by NCFS | LOINC | TRUE |  | 0.757 | 0 |
| 4245997 | Body mass index | SNOMED | TRUE |  | 0.756 | 10,684,780 |
| 40758890 | EGFR gene c.2369C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.756 | 2,430 |
| 3018680 | Endomysium Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.756 | 0 |
| 3046961 | Epidermis Ab [Presence] in Serum | LOINC | TRUE |  | 0.755 | 0 |
| 40760854 | Striated muscle Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.755 | 0 |
| 3042164 | Endomysium IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.752 | 0 |
| 40758885 | EGFR gene exon 19 deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.752 | 2,430 |
| 3039791 | MLH1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.751 | 1,450 |
| 3045422 | MSH2 gene+MLH1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.751 | 0 |
| 3019733 | Toxoplasma gondii [Presence] in Stool | LOINC | TRUE |  | 0.751 | 0 |
| 1616635 | Waist circumference score for risk calculation | LOINC | TRUE |  | 0.751 | 0 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.749 | 9,380 |
| 44812021 | Red blood cell 6-methylmercaptopurine measurement | SNOMED | TRUE |  | 0.748 | 0 |
| 3029161 | 6-Methylmercaptopurine [Entitic substance] in Red Blood Cells | LOINC | TRUE |  | 0.748 | 14,820 |
| 46235516 | HTR2C gene c.796G>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.747 | 0 |
| 36305996 | KIT gene c.2447A>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.747 | 0 |
| 21490688 | Body surface temperature | LOINC | TRUE |  | 0.747 | 0 |
| 3005719 | IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.746 | 2,866,830 |
| 36203127 | Promoter methylation testing method [Type] in Cancer specimen | LOINC | TRUE |  | 0.746 | 0 |
| 3040939 | SFTPC gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.743 | 0 |
| 44809313 | 6-methylmercaptopurine nucleotide measurement | SNOMED | TRUE |  | 0.743 | 0 |
| 3036449 | Gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.742 | 19,240 |
| 3009106 | TP53 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.742 | 3,100 |
| 37173434 | 6-Methylmercaptopurine/6-thioguanine molar concentration ratio in red blood cells | SNOMED | TRUE |  | 0.740 | 0 |
| 44816438 | MGMT (O-6-methylguanine-DNA methyltransferase) (eg, glioblastoma multiforme) promoter methylation analysis | CPT4 | TRUE |  | 0.740 | 21,580 |
| 4174894 | Core body temperature | SNOMED | TRUE |  | 0.738 | 1,367,330 |
| 3004750 | Body temperature 10 hour | LOINC | TRUE |  | 0.735 | 0 |
| 40768498 | SEPT9 gene methylation [Presence] in Plasma by Molecular genetics method | LOINC | TRUE |  | 0.733 | 137,060 |
| 44786698 | BCR-ABL1 p210 Major Molecular Response (MMR) [Presence] in Blood or Tissue by Molecular genetics method --post treatment | LOINC | TRUE |  | 0.732 | 0 |
| 1617309 | MLH1 gene methylation analysis in Tumor by Molecular genetics method | LOINC | TRUE |  | 0.731 | 0 |
| 1988377 | Body temperature - Hand surface | LOINC | TRUE |  | 0.731 | 0 |
| 3014875 | Echinococcus sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.730 | 0 |
| 40762637 | Body mass index (BMI) [Percentile] Per age | LOINC | TRUE |  | 0.729 | 0 |
| 4082632 | Body temperature medium | SNOMED | TRUE |  | 0.727 | 0 |
| 40763634 | TCRG gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.726 | 2,390 |
| 3022803 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.722 | 3,062,860 |
| 40763637 | TCRB gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.722 | 0 |
| 3042694 | Eosinophils [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.722 | 80,410 |
| 3965536 | Acute myeloid leukemia minimal residual disease in Bone marrow by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.721 | 0 |
| 44809207 | Target body temperature | SNOMED | TRUE |  | 0.720 | 0 |
| 3008935 | Taenia hydatigena Ag [Presence] in Stool | LOINC | TRUE |  | 0.720 | 0 |
| 3023894 | Epithelial cells [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.718 | 0 |
| 3025088 | Taenia sp eggs [Presence] in Stool by Probe | LOINC | TRUE |  | 0.717 | 0 |
| 3053230 | Eosinophils [Presence] in Stool by Wright stain | LOINC | TRUE |  | 0.717 | 1,640 |
| 645703 | Hemoglobin [Measurement] in Arterial blood | LOINC | FALSE |  | 0.717 | 0 |
| 40758474 | VIM gene methylation [Presence] in Stool by Molecular genetics method | LOINC | TRUE |  | 0.716 | 0 |
| 40769405 | Clot Lysis [Length fraction] in Blood by Thromboelastography --30 minutes post maximum clot amplitude | LOINC | TRUE | % | 0.710 | 49,040 |
| 3043615 | Isospora belli [Presence] in Stool | LOINC | TRUE |  | 0.708 | 3,480 |
| 40769417 | Clot lysis estimate [Percentile] by Thromboelastography | LOINC | TRUE | % | 0.705 | 75,600 |
| 3007585 | Taenia sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.705 | 0 |
| 37160500 | Body mass index prime ratio | SNOMED | TRUE |  | 0.705 | 0 |
| 4275185 | Presence of ova cysts and parasites - finding | SNOMED | TRUE |  | 0.704 | 0 |
| 36032206 | TERT gene promotor region targeted mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.702 | 0 |
| 37164002 | Core body temperature measured in blood | SNOMED | TRUE |  | 0.702 | 0 |
| 649098 | B-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.700 | 0 |
| 1469704 | Measurable residual disease analysis in Specimen Qualitative by Sequencing | LOINC | TRUE |  | 0.697 | 0 |
| 40762638 | Body mass index (BMI) [Percentile] Per age and sex | LOINC | TRUE |  | 0.696 | 55,780 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.695 | 2,250 |
| 40763629 | HC gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.693 | 7,310 |
| 44783982 | Measurement of body mass index | SNOMED | TRUE |  | 0.691 | 564,169,340 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.688 | 3,062,840 |
| 40769420 | Coagulation index in Blood by Thromboelastography | LOINC | TRUE | 10*3.[arb'U]/L | 0.687 | 70,930 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.687 | 30,240,600 |
| 648264 | Glucose [Measurement] in Arterial blood | LOINC | FALSE |  | 0.687 | 0 |
| 3033254 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.681 | 13,990 |
| 3034260 | Hydrogen ion [Moles/volume] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | nmol/L | 0.678 | 0 |
| 3045156 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.678 | 3,062,850 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.672 | 10,283,980 |
| 43533733 | Body fat [Mass] Calculated | LOINC | TRUE |  | 0.653 | 709,200 |
| 648811 | Hemoglobin [Measurement] in Blood | LOINC | FALSE |  | 0.642 | 0 |
| 44807883 | Baseline body mass index | SNOMED | TRUE |  | 0.639 | 0 |
| 3019281 | Histamine [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.639 | 8,590 |
| 646334 | Glucose [Measurement] in Blood | LOINC | FALSE |  | 0.638 | 0 |
| 648546 | Calcium [Measurement] in Blood | LOINC | FALSE |  | 0.636 | 0 |
| 3032503 | Calcium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.632 | 172,730 |
| 645869 | Thallium [Measurement] in Blood | LOINC | FALSE |  | 0.630 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2989 | -extem/a10 | mm | mm | 243 | 150 | 100% | name+unit+values | 2.47 | [41, 46, 50, 52, 55, 57, 59, 61, 65] | AF[40,62] AM[40,62] | N[10];A[55] |  |  |  |  |  | Coagulation tissue factor induced.clot amplitude at 10 minutes [Length] in Blood by Thromboelastometry |
| 2990 | -extem/a15 | mm | mm | 243 | 150 | 100% | name+unit+values | 2.47 | [47, 51, 55, 57, 60, 61, 63, 65, 69] | AF[44,66] AM[44,66] | N[11];A[49] |  |  |  |  |  | Coagulation tissue factor induced.clot amplitude at 15 minutes [Length] in Blood by Thromboelastometry |
| 2991 | -extem/a5 | mm | mm | 243 | 150 | 100% | name+unit+values | 2.47 | [30, 35, 38, 40, 43, 45, 47, 49, 54] | AF[31,53] AM[31,53] | N[9];A[50] |  |  |  |  |  | Coagulation tissue factor induced.clot amplitude at 5 minutes [Length] in Blood by Thromboelastometry |
| 2992 | -extem/cft | s | s | 243 | 150 | 100% | name+unit+values | 2.47 | [72, 82, 92, 99, 109, 115, 127, 147, 178] | AF[34,159] AM[34,159] | N[14];A[33] |  |  |  |  |  | Coagulation tissue factor induced.clot formation time [Time] in Blood by Thromboelastometry |
| 2993 | -extem/ct | s | s | 243 | 150 | 100% | name+unit+values | 2.47 | [48, 52, 54, 57, 59, 62, 65, 69, 77] | AF[38,79] AM[38,79] | N[14];A[21] |  |  |  |  |  | Coagulation tissue factor induced [Time] in Blood by Thromboelastometry |
| 2994 | -extem/mcf | mm | mm | 243 | 150 | 100% | name+unit+values | 2.47 | [52, 56, 58, 60, 63, 64, 66, 68, 72] | AF[50,72] AM[50,72] | N[13];A[35] |  |  |  |  |  | Coagulation tissue factor induced.maximum clot firmness [Length] in Blood by Thromboelastometry |
| 2995 | -extem/ml | % | % | 225 | 134 | 100% | name+unit+values | 2.67 | [2, 4, 5, 6, 7, 8, 9, 10, 13] |  | A[12] |  |  |  |  |  | Coagulation tissue factor induced.maximum lysis [Percent] in Blood by Thromboelastometry |
| 2996 | ab-temp | °c | °c | 3691 | 1666 | 90% | name+unit+values | 0 | [36.5, 36.9, 37, 37, 37, 37, 37, 37.2, 37.7] |  |  |  |  |  | Arterial blood |  | Temperature [Temperature] in Arterial blood |
| 2997 | ab-temp |  |  | 413 | 348 | 10% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Temperature [Temperature] in Arterial blood |
| 2998 | as-lymf |  |  | 166 | 62 | 71% | name | 100 |  |  |  |  |  |  | Ascitic fluid |  | Lymphocytes in Peritoneal fluid |
| 2999 | b-6-me-mp | pmol/02ml | pmol/02ml | 346 | 243 | 26% | name+unit+values | 0 | [147, 251, 406, 647, 933, 1440, 2270, 3850, 6950] |  |  |  |  |  | Blood |  | 6-Methylmercaptopurine [Moles/volume] in Blood |
| 3000 | b-6-me-mp | umol/l | umol/l | 111 | 79 | 8% | name+unit+values | 0.9 | [8, 10, 12, 15, 18, 34, 40, 66, 99] | AF[,50] AM[,50] | A[12] |  |  |  | Blood |  | 6-Methylmercaptopurine [Moles/volume] in Blood |
| 3001 | b-6-me-mp |  |  | 880 | 594 | 66% | name+values | 12.73 | [109, 227, 358, 566, 868, 1410, 2258, 3820, 7307] |  | N[317] | BELOW 11% |  |  | Blood |  | 6-Methylmercaptopurine [Moles/volume] in Blood |
| 3002 | b-brcamut |  |  | 130 | 129 | 100% | name | 100 |  |  | N[30] |  |  |  | Blood |  | BRCA1 and BRCA2 gene mutations [Presence] in Blood by Molecular genetics method |
| 3003 | b-crcmut |  |  | 159 | 158 | 100% | name | 100 |  |  | N[117] |  |  |  | Blood |  | Colorectal cancer gene mutations [Presence] in Blood by Molecular genetics method |
| 3004 | b-hemat |  |  | 382 | 77 | 100% | name | 100 |  |  | N[42] |  |  |  | Blood |  | Hematocrit [Volume Fraction] in Blood |
| 3005 | b-kem1-vt |  |  | 135 | 97 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 3006 | b-lymf-m | % | % | 131 | 63 | 90% | name+unit+values | 0 | [13, 20, 27, 36, 42, 46, 52, 61, 68] |  | A[61] |  |  |  | Blood | Supine (lying down) | Lymphocytes/100 leukocytes in Blood by Manual count |
| 3007 | b-lymfo | e9/l | e9/l | 324 | 216 | 79% | name+unit+values | 0 | [1.14, 1.46, 1.66, 1.85, 1.99, 2.16, 2.26, 2.44, 2.66] |  | A[10] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 3008 | b-lymfos | % | % | 173 | 146 | 1% | name+unit+values | 0 | [23.1, 27.5, 29.4, 31.1, 33.6, 36.2, 39.2, 41.6, 47.3] |  |  |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 3009 | b-lymfos | e9/l | e9/l | 25991 | 10225 | 99% | name+unit+values | 0 | [0.92, 1.15, 1.34, 1.51, 1.68, 1.87, 2.09, 2.38, 2.88] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] | A[8139] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 3010 | b-lyp | % | % | 175 | 153 | 100% | name+unit+values | 0 | [17, 22, 26, 29, 33, 36, 39, 42, 46] |  | L[18];H[22] |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 3011 | b-temp | °c | °c | 5254 | 1663 | 95% | name+unit+values | 3.1 | [36.7, 37, 37, 37, 37, 37, 37, 37.2, 37.7] |  |  |  |  |  | Blood |  | Temperature [Temperature] in Blood |
| 3012 | b-temp |  |  | 291 | 230 | 5% | name | 76.98 |  |  |  |  |  |  | Blood |  | Temperature [Temperature] in Blood |
| 3013 | bm-mrdmut |  |  | 227 | 41 | 100% | name | 100 |  |  | N[138] |  |  |  | Bone marrow |  | Minimal residual disease [Presence] in Bone marrow by Molecular genetics method |
| 3014 | bm-npm1-qd |  |  | 183 | 27 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | NPM1 gene mutation DNA in Bone marrow by Molecular genetics method |
| 3015 | bm-npm1-qr |  |  | 108 | 16 | 100% | name | 100 |  |  | N[70] |  |  |  | Bone marrow |  | NPM1 gene mutation RNA in Bone marrow by Molecular genetics method |
| 3016 | du-vmml | ml | ml | 261 | 132 | 78% | name+unit+values | 0.38 | [710, 1100, 1450, 1650, 1850, 2100, 2350, 2600, 2900] |  | N[65] |  |  |  | 24-hour urine |  | Volume of 24 hour Urine |
| 3017 | f-mm-o |  |  | 138 | 91 | 100% | name | 100 |  |  | N[54] |  |  |  | Feces | Qualitative test (also semi-quantitative) | Helminth ova [Presence] in Stool |
| 3018 | fibtem/a10 | mm | mm | 240 | 146 | 96% | name+unit+values | 2.5 | [8, 9, 11, 12, 13, 15, 16, 18, 21] | AF[6,22] AM[6,22] | N[13];A[24] |  |  |  |  |  | Coagulation tissue factor induced+platelet inhibitor.clot amplitude at 10 minutes [Length] in Blood by Thromboelastometry |
| 3019 | fibtem/a15 | mm | mm | 240 | 146 | 96% | name+unit+values | 2.5 | [9, 10, 12, 13, 14, 15, 17, 18, 22] | AF[6,22] AM[6,22] | N[13];A[26] |  |  |  |  |  | Coagulation tissue factor induced+platelet inhibitor.clot amplitude at 15 minutes [Length] in Blood by Thromboelastometry |
| 3020 | fibtem/a5 | mm | mm | 240 | 146 | 96% | name+unit+values | 2.5 | [7, 8, 10, 11, 12, 13, 14, 15, 18] | AF[5,21] AM[5,21] | N[13];A[20] |  |  |  |  |  | Coagulation tissue factor induced+platelet inhibitor.clot amplitude at 5 minutes [Length] in Blood by Thromboelastometry |
| 3021 | fibtem/mcf | mm | mm | 222 | 130 | 100% | name+unit+values | 2.7 | [9, 11, 13, 14, 15, 17, 18, 20, 23] |  | A[29] |  |  |  |  |  | Coagulation tissue factor induced+platelet inhibitor.maximum clot firmness [Length] in Blood by Thromboelastometry |
| 3022 | immi |  |  | 183 | 156 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3023 | immii |  |  | 118 | 101 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3024 | immuno |  |  | 385 | 274 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3025 | l-lym | % | % | 178 | 152 | 100% | name+unit+values | 0 | [18.4, 23, 26.1, 29, 30, 33, 35, 40, 44] | AF[20,40] AM[20,40] | N[19];A[14];L[15];H[13] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 3026 | l-lymf-hy | % | % | 146 | 123 | 100% | name+unit+values | 1.37 | [12, 16, 20, 23, 26, 28, 32, 35, 41] |  | A[50] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 3027 | l-lymf-kd | % | % | 111 | 56 | 100% | name+unit | 0 |  | AM[20,45] | N[80];L[14];H[17] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 3028 | l-lymfos | % | % | 105186 | 22513 | 100% | name+unit+values | 0 | [13, 18, 21, 24, 27, 30, 33, 36, 42] | AF[20,45] AM[20,45] MF[20,45] MM[20,45] | A[32488] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 3029 | l-lymfos |  |  | 303 | 215 | 0% | name | 100 |  | AF[20,45] AM[20,45] | A[8] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 3030 | lymf | % | % | 60722 | 17633 | 74% | name+unit+values | 0 | [13, 18, 22, 25, 28, 31, 34, 38, 43] | AF[20,45] AM[20,45] MF[20,45] MM[20,45] | N[7642];A[17179];L[1907];H[642] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 3031 | lymf | e9/l | e9/l | 20585 | 8761 | 25% | name+unit+values | 0 | [0.99, 1.22, 1.42, 1.6, 1.79, 1.98, 2.21, 2.5, 3] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] MM[1.3,3.6] | N[173];A[5839];L[13] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 3032 | lymf |  |  | 269 | 194 | 0% | name | 100 |  | AF[20,45] AM[20,45] | N[16] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 3033 | lymfos | % | % | 18429 | 13252 | 99% | name+unit+values | 0 | [21, 24.8, 27.6, 29.9, 32.1, 34.3, 36.6, 39.5, 43.6] | AF[20,45] AM[20,45] MF[20,45] | L[1475];H[1414] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 3034 | lymfos |  |  | 221 | 55 | 1% | name | 21.27 |  | AF[20,45] AM[20,45] | A[189];L[18] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 3035 | m-komp-1 | g/l | g/l | 1119 | 135 | 72% | name+unit+values | 0 | [2.1, 2.9, 4.2, 6.2, 8.1, 10.4, 12.7, 17.3, 26.3] |  |  |  |  |  | Muscle |  | M-protein [Mass/volume] in Serum or Plasma |
| 3036 | m-komp-1 | mg/l | mg/l | 200 | 53 | 13% | name+unit | 0 |  |  |  |  |  |  | Muscle |  | M-protein [Mass/volume] in Serum or Plasma |
| 3037 | m-komp-1 |  |  | 236 | 61 | 15% | name | 100 |  |  | A[221] |  |  |  | Muscle |  | M-protein [Mass/volume] in Serum or Plasma |
| 3038 | m-komp1 | g/l | g/l | 182 | 20 | 100% | name+unit | 0 |  |  | A[182] |  |  |  | Muscle |  | M-protein [Mass/volume] in Serum or Plasma |
| 3039 | pd-lymf+mo | % | % | 145 | 25 | 45% | name+unit | 6.9 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Mononuclear cells/100 leukocytes in Peritoneal dialysis fluid |
| 3040 | pd-lymf+mo |  |  | 175 | 36 | 55% | name | 100 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Mononuclear cells in Peritoneal dialysis fluid |
| 3041 | pf-lymf | % | % | 173 | 136 | 55% | name+unit+values | 2.31 | [10, 18, 38, 57, 73, 83, 89.5, 95, 97] |  |  |  |  |  | Pleural fluid |  | Lymphocytes/100 leukocytes in Pleural fluid |
| 3042 | pf-lymf |  |  | 142 | 117 | 45% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Lymphocytes in Pleural fluid |
| 3043 | pt-bmi | kg/m2 | kg/m2 | 325 | 317 | 100% | name+unit+values | 0 | [22.1, 23.5, 25.5, 26.7, 28.2, 29.7, 31.3, 33.4, 35.9] |  | H[237] |  |  |  | Patient |  | Body mass index (BMI) [Ratio] |
| 3044 | s-gbmif |  |  | 286 | 247 | 95% | name | 100 |  | AM[,10] | N[31] | BELOW 98% |  |  | Serum |  | Glomerular basement membrane Ab [Titer] in Serum by Immunofluorescence |
| 3045 | s-kem10.1 |  |  | 113 | 26 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 3046 | s-m-komp1 | g/l | g/l | 250 | 17 | 98% | name+unit | 0 |  |  | A[250] |  |  |  | Serum |  | M-protein [Mass/volume] in Serum or Plasma |
| 3047 | s-pmdm-t |  |  | 313 | 297 | 100% | name | 100 |  |  |  | NEG 5% |  |  | Serum |  | Polymyositis and dermatomyositis Ab [Presence] in Serum |
| 3048 | temp |  |  | 162 | 21 | 100% | name | 0.62 |  |  |  |  |  |  |  |  | Body temperature |
| 3049 | ts-hs1mut |  |  | 265 | 183 | 100% | name | 100 |  |  | N[92] |  |  |  | Tissue |  | Somatic gene mutations [Presence] in Tissue by Molecular genetics method |
| 3050 | ts-mgmtmet |  |  | 297 | 281 | 95% | name | 100 |  |  | N[84] |  |  |  | Tissue |  | MGMT gene promoter methylation [Presence] in Tissue by Molecular genetics method |
| 3051 | vymp | cm | cm | 181 | 178 | 100% | name+unit+values | 0 | [80, 86, 90, 96, 100, 103, 109, 114, 119] |  | H[109] |  |  |  |  |  | Waist circumference |
| 3052 | xxlymf | % | % | 199 | 161 | 100% | name+unit+values | 0 | [19, 24, 27, 29, 31, 33, 35, 39, 42] | AF[20,45] AM[20,45] | N[167];A[32] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |

