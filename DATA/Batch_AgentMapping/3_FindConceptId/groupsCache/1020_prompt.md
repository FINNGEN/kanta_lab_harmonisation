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
Here is group 1020.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 1.000 | 10,283,980 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 1.000 | 545,330 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 1.000 | 622,250 |
| 3011912 | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 42,660 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 107,300,520 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 3028348 | Apolipoprotein A-I/Apolipoprotein B [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.968 | 15,930 |
| 3024622 | Hemoglobin.gastrointestinal [Presence] in Stool --2nd specimen | LOINC | TRUE |  | 0.967 | 5,044,910 |
| 3024098 | Hemoglobin.gastrointestinal [Presence] in Stool --1st specimen | LOINC | TRUE |  | 0.967 | 7,808,600 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.948 | 124,890 |
| 3032557 | Hemoglobin.gastrointestinal [Presence] in Specimen --2nd specimen | LOINC | TRUE |  | 0.933 | 0 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 3011473 | Hemoglobin.gastrointestinal [Presence] in Stool --3rd specimen | LOINC | TRUE |  | 0.925 | 5,801,040 |
| 3028064 | Tetrahydrocannabinol [Presence] in Urine | LOINC | TRUE |  | 0.923 | 1,599,510 |
| 40759611 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay --2nd specimen | LOINC | TRUE |  | 0.919 | 135,490 |
| 40759157 | Apolipoprotein B/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.914 | 0 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.912 | 3,919,530 |
| 40761014 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay --1st specimen | LOINC | TRUE |  | 0.911 | 1,413,640 |
| 1470053 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --2nd specimen | LOINC | TRUE | ug/L | 0.911 | 0 |
| 3027299 | Hemoglobin.gastrointestinal [Presence] in Stool --4th specimen | LOINC | TRUE |  | 0.910 | 53,680 |
| 1469947 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --1st specimen | LOINC | TRUE | ug/L | 0.908 | 0 |
| 3028134 | Hemoglobin.gastrointestinal [Presence] in Stool --5th specimen | LOINC | TRUE |  | 0.908 | 0 |
| 3005720 | Hemoglobin.gastrointestinal [Presence] in Stool --6th specimen | LOINC | TRUE |  | 0.907 | 0 |
| 3025556 | Hemoglobin.gastrointestinal [Presence] in Stool --8th specimen | LOINC | TRUE |  | 0.907 | 0 |
| 3045280 | Tetrahydrocannabinol [Presence] in Specimen | LOINC | TRUE |  | 0.906 | 46,710 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.904 | 765,260 |
| 1616317 | Hemoglobin [Mass/volume] in Capillary blood by Oximetry | LOINC | TRUE | g/L | 0.903 | 0 |
| 1091321 | Hemoglobin [Mass/volume] in Venous blood by calculation | LOINC | TRUE | g/L | 0.903 | 0 |
| 3023293 | Hemoglobin.gastrointestinal [Presence] in Stool --7th specimen | LOINC | TRUE |  | 0.902 | 0 |
| 1002216 | Hemoglobin [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 645851 | Tetrahydrocannabinol [Measurement] in Urine | LOINC | FALSE |  | 0.898 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 21490721 | Hemoglobin [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.896 | 242,730 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 3006239 | Hemoglobin [Mass/volume] in Arterial blood by Oximetry | LOINC | TRUE | g/L | 0.890 | 934,310 |
| 46235392 | Hemoglobin [Mass/volume] in Venous blood by Oximetry | LOINC | TRUE | g/L | 0.889 | 97,550 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 3005141 | Tetrahydrocannabinol [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.883 | 149,870 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.881 | 156,950 |
| 3045368 | Cholesterol in LDL/Apolipoprotein B [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.880 | 0 |
| 40759156 | Apolipoprotein A-I/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.879 | 0 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 645703 | Hemoglobin [Measurement] in Arterial blood | LOINC | FALSE |  | 0.871 | 0 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 649284 | Hemoglobin [Measurement] in Venous blood | LOINC | FALSE |  | 0.868 | 0 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.861 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3003124 | Tetrahydrocannabinol/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*6 | 0.857 | 8,810 |
| 3020784 | Hemoglobin A2/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.857 | 751,980 |
| 3045800 | Lipoprotein.beta/Lipoprotein.alpha [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 13,400 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3026820 | Hemoglobin [Mass/volume] in Venous cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3031973 | Hemoglobin A/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.851 | 37,940 |
| 3002957 | Hemoglobin A3/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.848 | 0 |
| 40762352 | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol | LOINC | TRUE | % | 0.847 | 2,545,970 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3007339 | Hemoglobin H/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.844 | 0 |
| 3008175 | Tetrahydrocannabinol [Presence] in Meconium | LOINC | TRUE |  | 0.843 | 2,090 |
| 1175184 | Apolipoprotein CIII-0/Apolipoprotein CIII-2 [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.842 | 0 |
| 40765129 | Hemoglobin A1c/Hemoglobin.total in Blood by JDS/JSCC protocol | LOINC | TRUE | % | 0.841 | 0 |
| 3052634 | Cholesterol/Apolipoprotein B [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.840 | 0 |
| 1176197 | Apolipoprotein CIII-1/Apolipoprotein CIII-2 [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.839 | 0 |
| 3000201 | Tetrahydrocannabinol [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.832 | 2,313,680 |
| 3014791 | Apolipoprotein B [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.831 | 559,670 |
| 3011112 | Carboxy tetrahydrocannabinol [Presence] in Urine | LOINC | TRUE |  | 0.830 | 20,550 |
| 3008084 | Tetrahydrocannabinol [Presence] in Gastric fluid | LOINC | TRUE |  | 0.830 | 0 |
| 3022364 | Tetrahydrocannabinol [Presence] in Stool | LOINC | TRUE |  | 0.829 | 0 |
| 36032094 | Hemoglobin A1c/Hemoglobin.total in DBS | LOINC | TRUE | % | 0.827 | 23,240 |
| 3006107 | Tetrahydrocannabinol [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.822 | 5,800 |
| 3003071 | Tetrahydrocannabinol [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.821 | 18,060 |
| 3029461 | Hemoglobin [Mass/volume] in Arterial cord blood by calculation | LOINC | TRUE | g/L | 0.818 | 5,240 |
| 40763827 | Carboxy tetrahydrocannabinol [Presence] in Specimen | LOINC | TRUE |  | 0.815 | 16,330 |
| 3014290 | Tetrahydrocannabinol [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.814 | 103,840 |
| 40761150 | Tetrahydrocannabinol [Presence] in Blood by Confirmatory method | LOINC | TRUE |  | 0.811 | 0 |
| 3031353 | Carboxy tetrahydrocannabinol [Presence] in Blood | LOINC | TRUE |  | 0.809 | 1,990 |
| 3041041 | Hemoglobin [Mass/volume] in Cord blood | LOINC | TRUE | g/L | 0.802 | 2,080 |
| 3003309 | Hemoglobin A1c/Hemoglobin.total in Blood by Electrophoresis | LOINC | TRUE | % | 0.796 | 22,940 |
| 3024317 | Carboxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.794 | 4,530 |
| 3007998 | Deoxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.794 | 0 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.765 | 0 |
| 3049172 | Sequence variation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.755 | 0 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.753 | 0 |
| 3965879 | Gastrointestinal stromal tumor multigene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.751 | 0 |
| 724549 | Targeted genomic sequence analysis panel, solid organ neoplasm, DNA (523 genes) and RNA (55 genes) by next-generation sequencing, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, microsatellite instability, and... | CPT4 | TRUE |  | 0.750 | 0 |
| 3965170 | Lung cancer targeted gene fusion transcript analysis in Tissue by Sequencing | LOINC | TRUE |  | 0.746 | 0 |
| 927002 | Targeted genomic sequence analysis, solid organ neoplasm, DNA analysis of 324 genes, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, microsatellite instability and tumor mutational burden | CPT4 | TRUE |  | 0.746 | 68,640 |
| 1552109 | Targeted genomic sequence analysis panel, solid organ neoplasm, cell-free circulating DNA analysis of 83 or more genes, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, microsatellite instability and tumor muta... | CPT4 | TRUE |  | 0.743 | 5,290 |
| 745519 | Oncology (solid tumor), cell-free circulating DNA, targeted genomic sequence analysis panel of 84 genes, interrogation for sequence variants, aneuploidy-corrected gene copy number amplifications and losses, gene rearrangements, and microsatellite insta... | CPT4 | TRUE |  | 0.742 | 0 |
| 3045566 | Hemoglobin C/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.734 | 1,860 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 822 | ab-thb | g/l | g/l | 48639 | 10234 | 100% | name+unit+values | 0 | [87, 95, 101, 108, 114, 121, 127, 136, 147] | AF[117,155] AM[134,167] MF[117,155] MM[134,167] | A[25922];L[6534];H[343] |  |  |  | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 823 | ab-thb |  |  | 236 | 213 | 0% | name | 92.8 |  | AM[134,167] | A[13];L[6] |  |  |  | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 824 | ab-thb- | g/l | g/l | 164 | 35 | 100% | name+unit | 0 |  |  | A[100] |  |  |  | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 825 | b-ghb-a1cv | mmol/mol | mmol/mol | 344 | 138 | 98% | name+unit+values | 0 | [41, 44, 47, 50, 53, 56, 59, 65, 73] |  | A[288] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 826 | b-ghba1c- | % | % | 123 | 47 | 100% | name+unit | 0 |  | AF[4,6] AM[4,6] | N[38];H[85] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 827 | b-ghba1c-oma | % | % | 360 | 85 | 97% | name+unit+values | 0 | [5.7, 5.9, 6, 6.2, 6.4, 6.7, 6.9, 7.4, 8.2] | AF[4,6] AM[4,6] | N[122];H[238] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 828 | b-ghba1c/p | % | % | 506 | 221 | 70% | name+unit+values | 0 | [5.9, 6.3, 6.6, 6.9, 7.1, 7.4, 7.9, 8.3, 9.4] | AF[4,6] AM[4,6] | N[69];H[437] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 829 | b-ghba1c/p |  |  | 214 | 139 | 30% | name+values | 12.62 | [6, 6.3, 6.5, 6.7, 7, 7.3, 7.7, 8.3, 9] | AF[4,6] AM[4,6] |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 830 | b-ghba1c/pika | % | % | 719 | 356 | 84% | name+unit+values | 0.14 | [5.7, 6, 6.3, 6.5, 6.8, 7.2, 7.5, 8, 8.8] | AF[4,6] AM[4,6] | N[151];H[568] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 831 | b-ghba1c/pika |  |  | 133 | 74 | 16% | name | 100 |  | AF[4,6] |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 832 | b-ghba1cv |  |  | 423 | 178 | 100% | name | 98.58 |  |  |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 833 | b-ghba1cvt |  |  | 135 | 81 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 834 | b-hba1c-om |  |  | 127 | 50 | 100% | name | 0.79 |  | AF[20,42] AM[20,42] |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 835 | b-hba1c-oma |  |  | 440 | 109 | 100% | name+values | 11.14 | [39, 41, 42, 44, 46, 49, 52, 57, 65] | AF[20,42] AM[20,42] |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 836 | b-hba1c-p | % | % | 153 | 103 | 14% | name+unit+values | 3.27 | [6.4, 6.7, 7.1, 7.7, 7.9, 8.2, 8.6, 9, 9.9] | AF[4,6] AM[4,6] | A[62];H[68] |  |  |  | Blood | Upright (standing) | Hemoglobin A1c/Hemoglobin.total in Blood |
| 837 | b-hba1c-p | mmol/mol | mmol/mol | 867 | 332 | 81% | name+unit+values | 0.35 | [44, 50, 54, 58, 62, 66, 70, 75, 84] | AF[20,39] AM[20,39] | N[8];A[640];H[156] |  |  |  | Blood | Upright (standing) | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 838 | b-hba1c/pika | mmol/mol | mmol/mol | 480 | 200 | 27% | name+unit+values | 0 | [39, 42, 44, 46, 50, 52, 55, 60, 67] | AF[20,42] AM[20,42] | N[102];H[341] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 839 | b-hba1c/pika |  |  | 1323 | 624 | 73% | name+values | 26.68 | [39, 42, 46, 49, 52, 56, 60, 65, 74] | AF[20,42] AM[20,42] |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 840 | b-hba1chy | mmol/mol | mmol/mol | 261 | 73 | 100% | name+unit+values | 0 | [41, 47, 51, 54, 57, 61, 65, 72, 82] |  |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 841 | b-thb | g/l | g/l | 11963 | 5390 | 98% | name+unit+values | 2.4 | [93, 104, 112, 120, 127, 133, 140, 146, 156] | AF[117,155] AM[134,167] | A[5797] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 842 | b-thb |  |  | 192 | 157 | 2% | name | 93.23 |  | AM[134,167] | A[9] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 843 | cb-chb | g/l | g/l | 262 | 108 | 94% | name+unit+values | 0 | [109, 115, 124, 127, 133, 140, 143, 152, 161] |  |  |  |  |  | Capillary blood |  | Hemoglobin [Mass/volume] in Capillary blood |
| 844 | cb-hba1cnla | mmol/mol | mmol/mol | 212 | 51 | 68% | name+unit | 0 |  |  | A[153] |  |  |  | Capillary blood |  | Hemoglobin A1c/Hemoglobin.total in Capillary blood by IFCC protocol |
| 845 | cb-hba1cnla |  |  | 102 | 26 | 32% | name | 100 |  |  | A[86] |  |  |  | Capillary blood |  | Hemoglobin A1c/Hemoglobin.total in Capillary blood |
| 846 | f-hhb-1 |  |  | 400 | 320 | 100% | name | 100 |  |  | N[400] | POS 11%, NEG 62% |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool --1st specimen |
| 847 | f-hhb-2 |  |  | 400 | 320 | 100% | name | 100 |  |  | N[400] | POS 12%, NEG 58% |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool --2nd specimen |
| 848 | fs-apob/a1 |  |  | 367 | 347 | 85% | name+values | 0 | [0.38, 0.45, 0.53, 0.6, 0.64, 0.71, 0.78, 0.9, 1.06] |  | N[9];A[102];H[53] |  |  |  | Fasting serum |  | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma --fasting |
| 849 | hba1cpika | % | % | 278 | 207 | 20% | name+unit+values | 0 | [5.7, 5.9, 6.1, 6.3, 6.6, 6.9, 7.3, 7.7, 8.3] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 850 | hba1cpika | mmol/mol | mmol/mol | 261 | 185 | 19% | name+unit+values | 0 | [41, 43, 46, 49, 53, 56, 61, 65, 70] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 851 | hba1cpika |  |  | 743 | 424 | 54% | name+values | 9.29 | [33, 42, 45, 49, 52, 56, 61, 65, 74] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 852 | hoighb-a1c |  |  | 387 | 163 | 100% | name+values | 0.26 | [40, 44, 49, 54, 58, 64, 69, 76, 84] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 853 | oma-hb-a1c |  |  | 306 | 93 | 100% | name+values | 29.74 | [6.9, 7.4, 7.6, 7.9, 8.1, 8.4, 8.8, 9.2, 13.4] |  |  |  |  | Hemoglobiini-A1C, glykoitunut |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 854 | oma-hba1c | mmol | mmol | 443 | 181 | 11% | name+unit+values | 0 | [40, 44, 47, 50, 53, 58, 63, 67, 74] |  |  |  |  | Hemoglobiini-A1c |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 855 | oma-hba1c | mmol/mol | mmol/mol | 922 | 353 | 23% | name+unit+values | 0 | [43, 47, 50, 53, 56, 60, 63, 68, 76] |  |  |  |  | Hemoglobiini-A1c |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 856 | oma-hba1c |  |  | 2563 | 904 | 65% | name+values | 8.58 | [43, 49, 53, 57, 61, 65, 68, 75, 83] |  |  | ABOVE <1% |  | Hemoglobiini-A1c |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 857 | p-apob/a1 |  |  | 122 | 119 | 100% | name+values | 0.82 | [0.35, 0.4, 0.43, 0.46, 0.5, 0.54, 0.59, 0.66, 0.71] |  | N[6];A[19] |  |  |  | Plasma |  | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma |
| 858 | p-tsh-ong | mu/l | mu/l | 267 | 215 | 91% | name+unit+values | 0 | [0.54, 1.55, 2.63, 3.44, 4.77, 6.3, 8.4, 11.2, 18.7] |  |  |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 859 | p-tsh1:10 |  |  | 125 | 122 | 100% | name+values | 4.8 | [1.1, 1.54, 2.17, 3.23, 3.9, 5.2, 7.16, 10.1, 19.4] |  |  |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 860 | p-tsh1:2 |  |  | 125 | 122 | 100% | name+values | 1.6 | [0.8, 1.53, 2.02, 3.3, 3.94, 5.12, 6.78, 10.34, 20.6] |  |  |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 861 | p-tsh1:5 |  |  | 125 | 122 | 100% | name+values | 1.6 | [0.75, 1.45, 1.99, 3.06, 3.68, 5, 6.95, 9.7, 19.25] |  |  |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 862 | pika-ghb-a,pika-ghb-a1c | % | % | 216 | 64 | 100% | name+unit+values | 0 | [5.7, 6, 6.3, 6.6, 6.9, 7.2, 7.7, 8.5, 9.8] | AF[4,6] AM[4,6] | N[46];H[170] |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 863 | pika-ghb-a,pika-hba1c | mmol/mol | mmol/mol | 216 | 64 | 100% | name+unit+values | 0 | [39, 42, 46, 49, 52, 55, 61, 69, 84] | AF[20,42] AM[20,42] | H[171] |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 864 | pika-ghb-a1c,pika-ghb-a1c | % | % | 309 | 79 | 100% | name+unit+values | 0 | [5.9, 6.2, 6.4, 6.7, 7, 7.3, 7.7, 8.3, 9.3] | AF[4,6] AM[4,6] | N[41];H[268] |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 865 | pika-ghb-a1c,pika-hba1c | mmol/mol | mmol/mol | 305 | 79 | 100% | name+unit+values | 0 | [41, 44, 46, 49, 53, 56, 61, 67, 78] | AF[20,42] AM[20,42] | H[264] |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 866 | pika-hba1c | % | % | 125 | 72 | 25% | name+unit+values | 0 | [5.9, 6.2, 6.6, 7.1, 7.5, 7.8, 8.1, 8.5, 9.3] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 867 | pika-hba1c |  |  | 335 | 177 | 67% | name+values | 67.16 | [38, 43, 49, 53, 56, 59, 65, 69, 77] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 868 | s-ngab/a1 |  |  | 157 | 154 | 100% | name+values | 1.91 | [0.37, 0.42, 0.48, 0.51, 0.56, 0.61, 0.66, 0.76, 0.92] |  | H[41] |  |  |  | Serum |  | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma |
| 869 | thc |  |  | 287 | 68 | 100% | name | 100 |  |  |  | POS 11%, NEG 89% |  |  |  |  | Tetrahydrocannabinol [Presence] |
| 870 | ts-ngssca1 |  |  | 457 | 447 | 100% | name | 100 |  |  | A[20] |  |  |  | Tissue |  | Gene mutation analysis panel - Tissue by Sequencing |
| 871 | ts-ngsshs1 |  |  | 190 | 169 | 100% | name | 100 |  |  | N[152] |  |  |  | Tissue |  | Gene mutation analysis panel - Tissue by Sequencing |
| 872 | tth-scng |  |  | 143 | 143 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 873 | tth-screensuppea |  |  | 315 | 300 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 874 | u-thc |  |  | 157 | 21 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Tetrahydrocannabinol in Urine |
| 875 | vb-thb | g/l | g/l | 31094 | 11283 | 99% | name+unit+values | 0 | [96, 106, 114, 121, 128, 134, 141, 147, 156] | AF[117,155] AM[134,167] MF[117,155] MM[134,167] | A[7234];L[3267];H[369] |  |  |  | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |
| 876 | vb-thb |  |  | 303 | 277 | 1% | name | 79.87 |  | AF[117,155] AM[134,167] | A[21];L[12] |  |  |  | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |

