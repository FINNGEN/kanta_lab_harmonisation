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
Here is group 1042.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 262,177,290 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 267,035,210 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 3,902,940 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 107,300,520 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 276,690,310 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 1.000 | 52,179,580 |
| 3018465 | Oxygen saturation in Mixed venous blood | LOINC | TRUE |  | 1.000 | 2,218,670 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 1.000 | 83,690 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 40758897 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.950 | 19,000 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.948 | 124,890 |
| 40758895 | Direct antiglobulin test.complement C3d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.937 | 2,280 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.926 | 1,803,510 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.925 | 13,290 |
| 3021302 | Basophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.924 | 1,744,760 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.923 | 4,637,190 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.920 | 169,163,810 |
| 3039348 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.919 | 1,380 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 3038104 | Monocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.917 | 2,797,130 |
| 40759592 | Direct antiglobulin test.complement C3c specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.917 | 0 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.916 | 55,160 |
| 40762049 | Direct antiglobulin test.complement C3b+C4d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.914 | 6,500 |
| 3039367 | Monocytes+Macrophages/Leukocytes in Blood | LOINC | TRUE | % | 0.914 | 0 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.913 | 162,710,420 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.913 | 9,813,340 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.912 | 3,919,530 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.912 | 1,650 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.911 | 16,728,500 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.910 | 164,852,120 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.908 | 9,500 |
| 40762499 | Oxygen saturation in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.907 | 430,503,000 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 40757541 | Direct antiglobulin test.complement C3 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.905 | 18,900 |
| 3022907 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.905 | 88,920 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.904 | 765,260 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.901 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.896 | 242,730 |
| 3040499 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.896 | 9,190 |
| 40758898 | Direct antiglobulin test.IgM specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.895 | 0 |
| 40758896 | Direct antiglobulin test.IgA specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.894 | 2,180 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.894 | 98,080 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.894 | 14,910 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3040985 | Direct antiglobulin test.IgG specific reagent [presence] on Cord red blood cells | LOINC | TRUE |  | 0.886 | 62,350 |
| 40757540 | Direct antiglobulin test.complement C3+C4 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.884 | 0 |
| 40766175 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.884 | 0 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.882 | 36,630 |
| 1175791 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells --after transfusion reaction | LOINC | TRUE |  | 0.882 | 0 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 22,960 |
| 3021888 | Direct antiglobulin test.IgG specific reagent [Interpretation] on Red Blood Cells | LOINC | TRUE |  | 0.881 | 87,420 |
| 3029581 | Direct antiglobulin test.unspecified reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.880 | 928,130 |
| 40766074 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.880 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 3010475 | Direct antiglobulin test.complement specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.877 | 21,140 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.876 | 9,610 |
| 3021871 | Sjogrens syndrome-A extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.876 | 20,970 |
| 3021056 | Basophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.876 | 0 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.875 | 0 |
| 42529064 | Sjogrens syndrome-A extractable nuclear 52kD IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.875 | 0 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.873 | 1,504,690 |
| 3013084 | Monocytes Abnormal/Leukocytes in Blood | LOINC | TRUE | % | 0.872 | 0 |
| 40766269 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.872 | 0 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.871 | 11,070 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.871 | 17,330 |
| 3000483 | Glucose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.871 | 61,133,820 |
| 46235168 | Fasting glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 3031793 | Immature monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.868 | 0 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.868 | 80,500 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.866 | 1,900 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.865 | 2,069,150 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.865 | 64,780 |
| 3015154 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.863 | 166,710 |
| 40762107 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.862 | 0 |
| 3032929 | Immature eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.861 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 44787043 | Monocytes/Leukocytes in Cord blood | LOINC | TRUE | % | 0.860 | 0 |
| 3008905 | Diffusion capacity.carbon monoxide | LOINC | TRUE |  | 0.859 | 69,320 |
| 40766142 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.859 | 9,600 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.858 | 71,900 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3014390 | Basophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.857 | 9,610 |
| 3020784 | Hemoglobin A2/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.857 | 751,980 |
| 42869601 | Oxygen saturation [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.853 | 0 |
| 3030571 | Basophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.853 | 57,750 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3031973 | Hemoglobin A/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.851 | 37,940 |
| 3038071 | Oxygen [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.850 | 416,130 |
| 3002957 | Hemoglobin A3/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.848 | 0 |
| 3023300 | Diffusion capacity/Alveolar volume by Single breath.carbon monoxide+Helium | LOINC | TRUE |  | 0.846 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3007339 | Hemoglobin H/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.844 | 0 |
| 3006893 | Glucose [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.841 | 29,300 |
| 1616373 | Oxygen saturation in Central venous blood | LOINC | TRUE | % | 0.841 | 0 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 0.839 | 3,100,570 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.836 | 2,836,020,740 |
| 3007558 | Diffusion capacity.carbon monoxide adjusted for hemoglobin by Helium single breath | LOINC | TRUE |  | 0.836 | 25,880 |
| 40483579 | Arterial oxygen saturation | SNOMED | TRUE |  | 0.835 | 140,470 |
| 3032663 | Fractional oxyhemoglobin in Mixed venous blood | LOINC | TRUE | % | 0.833 | 97,900 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.825 | 0 |
| 37471414 | Single breath carbon monoxide diffusing capacity | SNOMED | FALSE |  | 0.825 | 0 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.817 | 295,160 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.814 | 0 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.813 | 417,580 |
| 40484911 | Mixed venous oxygen saturation | SNOMED | TRUE |  | 0.809 | 0 |
| 3014295 | Oxygen saturation in Arterial cord blood | LOINC | TRUE | % | 0.807 | 248,660 |
| 40767502 | Oxygen content in Mixed venous blood by calculation | LOINC | TRUE | % | 0.803 | 0 |
| 3027837 | Diffusion capacity adjusted to body conditions by Single breath.carbon monoxide+Helium | LOINC | TRUE |  | 0.801 | 0 |
| 42869631 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.799 | 0 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.794 | 0 |
| 4096222 | Measurement of oxygen dissolved in mixed venous blood | SNOMED | TRUE |  | 0.791 | 0 |
| 3015145 | Diffusion capacity.carbon monoxide Predicted | LOINC | TRUE |  | 0.791 | 0 |
| 1617225 | Diffusion capacity.carbon monoxide --pre bronchodilation | LOINC | TRUE |  | 0.790 | 0 |
| 3006400 | Diffusion capacity.carbon monoxide adjusted for hemoglobin | LOINC | TRUE |  | 0.788 | 8,000 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.787 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.785 | 0 |
| 1617299 | Diffusion capacity.carbon monoxide/Predicted | LOINC | TRUE |  | 0.785 | 0 |
| 1616566 | Diffusion capacity.carbon monoxide --post bronchodilation | LOINC | TRUE |  | 0.783 | 0 |
| 3052990 | Drugs of abuse panel - Meconium | LOINC | TRUE |  | 0.783 | 0 |
| 42869632 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.781 | 0 |
| 40762508 | Oxygen saturation in Arterial blood by Pulse oximetry --resting | LOINC | TRUE |  | 0.774 | 0 |
| 1175815 | Drugs of abuse panel - Tissue | LOINC | TRUE |  | 0.774 | 0 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.773 | 30,240,600 |
| 40762501 | Oxygen saturation in Arterial blood by Pulse oximetry --on room air | LOINC | TRUE |  | 0.769 | 0 |
| 42869627 | Hemoglobin A2/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.768 | 0 |
| 3034639 | Hemoglobin A1c [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.763 | 212,050 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.654 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.638 | 19,566,170 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1839 | -icsi |  |  | 134 | 115 | 100% | name | 100 |  |  | N[48] |  |  |  |  |  | Intracytoplasmic sperm injection |
| 1840 | -ro52(ssa) |  |  | 251 | 233 | 100% | name | 100 |  |  | N[54] | NEG 93% |  |  |  |  | Sjogrens syndrome-A 52kD Ab [Presence] in Serum |
| 1841 | -ro52ssa |  |  | 289 | 256 | 100% | name | 100 |  |  | A[10] | NEG 91% |  |  |  |  | Sjogrens syndrome-A 52kD Ab [Presence] in Serum |
| 1842 | ab-o2sat | % | % | 270140 | 19523 | 100% | name+unit+values | 0 | [92.2, 94.3, 95.5, 96.4, 97.2, 97.8, 98.5, 99, 99.7] | AF[95,98.5] AM[95,98.5] MF[95,98.5] MM[95,98.5] | N[126066];A[835];L[66530];H[76190] |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 1843 | ab-o2sat |  |  | 297 | 239 | 0% | name+values | 56.23 | [79.8, 86.7, 90, 91.9, 93.9, 94.9, 95.9, 96.5, 97.6] | AF[95,98.5] AM[95,98.5] | N[78];A[15];L[66] |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 1844 | b-gluk(vo.hoitaja) |  |  | 292 | 161 | 90% | name | 78.77 |  |  |  |  |  |  | Blood |  | Glucose [Moles/volume] in Blood |
| 1845 | coombs,suora |  |  | 161 | 121 | 100% | name | 100 |  |  |  | POS 8%, NEG 75% |  |  |  |  | Direct antiglobulin test [Presence] on Red Blood Cells |
| 1846 | crp(vo.hoitaja) | mg/l | mg/l | 134 | 91 | 50% | name+unit+values | 0 | [6, 8, 10, 14, 19, 24, 32, 48, 74] |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1847 | crp(vo.hoitaja) |  |  | 134 | 108 | 50% | name | 100 |  |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1848 | e-coombs,suora(kval) |  |  | 155 | 106 | 100% | name | 100 |  |  |  | POS 19%, NEG 52% |  |  | Erythrocyte |  | Direct antiglobulin test [Presence] on Red Blood Cells |
| 1849 | e-coombs-c3d |  |  | 296 | 244 | 100% | name | 100 |  |  |  | POS 12% |  |  | Erythrocyte |  | Direct antiglobulin test.C3d [Presence] on Red Blood Cells |
| 1850 | e-coombs-igg |  |  | 296 | 244 | 100% | name | 100 |  |  |  | POS 20% |  |  | Erythrocyte |  | Direct antiglobulin test.IgG [Presence] on Red Blood Cells |
| 1851 | e-coombso |  |  | 150 | 119 | 100% | name | 100 |  |  |  | POS 14%, NEG 81% |  |  | Erythrocyte |  | Direct antiglobulin test [Presence] on Red Blood Cells |
| 1852 | e-coomspr |  |  | 385 | 257 | 100% | name | 100 |  |  |  | NEG 59% |  |  | Erythrocyte |  | Direct antiglobulin test [Presence] on Red Blood Cells |
| 1853 | ekg(hoitaja) |  |  | 156 | 128 | 100% | name | 100 |  |  |  |  |  |  |  |  | 12 lead EKG panel |
| 1854 | ghb-a1c(vo.hoitaja) | mmol/mol | mmol/mol | 471 | 229 | 67% | name+unit+values | 0 | [40, 43, 45, 47, 48, 50, 55, 59, 65] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total [Moles/mole] in Blood |
| 1855 | ghb-a1c(vo.hoitaja) |  |  | 192 | 122 | 27% | name | 72.4 |  |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 1856 | glukoosi(hoitaja) | mmol/l | mmol/l | 976 | 112 | 90% | name+unit+values | 0 | [5.5, 6, 6.4, 6.8, 7.3, 8.1, 9.1, 10.5, 13.5] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 1857 | glukoosi(hoitaja) |  |  | 105 | 45 | 10% | name | 100 |  |  |  |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 1858 | hb(hoitaja) | g/l | g/l | 131 | 95 | 100% | name+unit+values | 0 | [82, 87, 93, 101, 106, 117, 125, 135, 149] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 1859 | l-baso(a) | % | % | 142479 | 38369 | 100% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[8727];A[5710];H[4751] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 1860 | l-baso(a) |  |  | 496 | 393 | 0% | name | 100 |  | AF[0,1] AM[0,1] |  |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 1861 | l-eos(a) | % | % | 142543 | 38375 | 100% | name+unit+values | 0 | [0, 1, 2, 2, 2, 3, 4, 4, 6] | AF[1,6] AM[1,6] MF[0,6] MM[0,6] | N[7867];A[14038];L[9616];H[6780] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 1862 | l-eos(a) |  |  | 495 | 392 | 0% | name | 100 |  | AF[1,6] AM[1,6] |  |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 1863 | lmono(a) | % | % | 256 | 118 | 100% | name+unit+values | 0 | [5, 7, 7, 8, 9, 9, 10, 12, 14] |  | N[195] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 1864 | mb-hbo2sat | % | % | 2509 | 51 | 96% | name+unit | 0 |  |  |  |  |  | Happikyllästeisyys (hemoglobiini) |  |  | Oxygen saturation in Mixed venous blood |
| 1865 | mb-hbo2sat |  |  | 103 | 29 | 4% | name | 100 |  |  |  |  |  | Happikyllästeisyys (hemoglobiini) |  |  | Oxygen saturation in Mixed venous blood |
| 1866 | pt-dcosb1 |  |  | 161 | 137 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Diffusion capacity.carbon monoxide in Lung by Single breath |
| 1867 | pt-icsi |  |  | 108 | 72 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Intracytoplasmic sperm injection |
| 1868 | u-ds4a |  |  | 461 | 437 | 100% | name | 100 |  |  |  | NEG 2% |  |  | Urine |  | Drugs of abuse 4 panel - Urine |
| 1869 | u-ds5 |  |  | 133 | 128 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Drugs of abuse 5 panel - Urine |
| 1870 | u-ds6 |  |  | 387 | 356 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Drugs of abuse 6 panel - Urine |

