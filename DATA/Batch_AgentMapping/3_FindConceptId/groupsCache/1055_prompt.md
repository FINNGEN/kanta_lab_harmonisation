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
Here is group 1055.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 164,852,120 |
| 3038026 | Centromere Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 105,230 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 169,163,810 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 1.000 | 11,820,360 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 184,384,600 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 162,710,420 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 142,440,150 |
| 3052891 | Venlafaxine+O-desmethylvenlafaxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.963 | 9,018,420 |
| 40765581 | Venlafaxine+O-desmethylvenlafaxine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.961 | 0 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.955 | 4,637,190 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.952 | 16,728,500 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.948 | 9,813,340 |
| 3001190 | Centromere Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 0 |
| 3045519 | Venlafaxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.933 | 0 |
| 3048480 | O-desmethylvenlafaxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.928 | 0 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.927 | 1,878,280 |
| 646468 | Centromere Ab [Measurement] in Serum | LOINC | FALSE |  | 0.927 | 0 |
| 3033622 | Lymphocytes/Leukocytes in Specimen by Automated count | LOINC | TRUE | % | 0.920 | 353,140 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.920 | 267,035,210 |
| 3017779 | Centromere IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 14,500 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.917 | 634,720 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.917 | 5,701,050 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.915 | 16,700 |
| 4076931 | Amphetamine in urine | SNOMED | TRUE |  | 0.915 | 0 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.913 | 276,690,310 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 23,396,520 |
| 3033099 | Centromere Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 3,300 |
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 0.910 | 262,177,290 |
| 3023022 | Amphetaminil [Presence] in Urine | LOINC | TRUE |  | 0.909 | 0 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 0.907 | 9,729,720 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.906 | 1,900 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.904 | 17,330 |
| 3000144 | Amphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.904 | 3,980,010 |
| 43055512 | Venlafaxine+O-desmethylvenlafaxine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.904 | 0 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.902 | 80,500 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.901 | 282,512,310 |
| 3009666 | O-desmethylvenlafaxine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.897 | 0 |
| 3003017 | Amphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 159,220 |
| 1091356 | Transitional cells [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.896 | 0 |
| 3007771 | Amphetamines [Presence] in Specimen | LOINC | TRUE |  | 0.895 | 51,190 |
| 3039162 | Centromere protein B Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.892 | 340,150 |
| 3004411 | Monocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.892 | 79,190 |
| 3020071 | Venlafaxine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.891 | 1,100 |
| 3009923 | Basophils/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.887 | 8,390 |
| 648501 | Amphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.885 | 7,427,620 |
| 3011136 | Eosinophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.882 | 7,070 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.881 | 3,680,570 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.881 | 1,650 |
| 3005807 | Platelet function (closure time) collagen+EPINEPHrine induced [Time] in Blood | LOINC | TRUE | s | 0.880 | 59,850 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.878 | 108,200 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.877 | 280,827,340 |
| 648045 | Methadone [Measurement] in Urine | LOINC | FALSE |  | 0.876 | 0 |
| 3014825 | Centromere Ab [Presence] in Serum | LOINC | TRUE |  | 0.876 | 96,340 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.875 | 252,300 |
| 3011185 | Granulocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.874 | 19,828,660 |
| 3020113 | Cheese mold type IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 12,470 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.873 | 9,500 |
| 3035851 | Transitional cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.873 | 2,001,330 |
| 3016970 | Eosinophils/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.872 | 221,780 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.871 | 1,803,510 |
| 3005940 | Basophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.870 | 2,500 |
| 3035294 | Centromere Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.870 | 0 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 3019402 | Monocytes Abnormal/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 3013942 | Lymphocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.868 | 11,050 |
| 3030357 | Immature monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.866 | 0 |
| 3035132 | Ketones [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.866 | 233,350 |
| 648928 | Centromere Ab [Measurement] in Body fluid | LOINC | FALSE |  | 0.865 | 0 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.864 | 0 |
| 3009337 | Methadone [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.864 | 8,431,750 |
| 3010332 | Basophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.864 | 0 |
| 40763392 | Venlafaxine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.863 | 0 |
| 3011429 | Monocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.863 | 10,660 |
| 3031368 | Variant lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.862 | 287,160 |
| 40763037 | Venlafaxine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.861 | 0 |
| 44788839 | Urine methadone positive | SNOMED | TRUE |  | 0.861 | 0 |
| 42529527 | Centromere protein A Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.860 | 3,020 |
| 3020979 | Major crossmatch.re-crossmatch [Interpretation] | LOINC | TRUE |  | 0.860 | 0 |
| 3003611 | Monocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.859 | 67,380 |
| 3020897 | Mushroom IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.859 | 20,770 |
| 1450282 | Methadone in urine qualitative result | SNOMED | TRUE |  | 0.858 | 0 |
| 647477 | Ketones [Measurement] in Urine | LOINC | FALSE |  | 0.858 | 0 |
| 3046266 | Transitional cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.856 | 20,680 |
| 3003540 | Lymphocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.856 | 88,370 |
| 37165157 | Methadone mass concentration in urine | SNOMED | TRUE |  | 0.855 | 0 |
| 3003556 | Acetoacetate [Presence] in Urine | LOINC | TRUE |  | 0.852 | 0 |
| 4154346 | Methadone measurement, urine | SNOMED | TRUE |  | 0.850 | 102,450 |
| 1091888 | Epithelial cells.renal [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.850 | 0 |
| 3003145 | Aspergillus sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.848 | 2,990 |
| 3031236 | Mold Allergen Mix 1 (Alternaria alternata+Aspergillus fumigatus+Cladosporium herbarum+Penicillium notatum) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.847 | 0 |
| 3027391 | Platelet function (closure time) collagen+ADP induced [Time] in Blood | LOINC | TRUE | s | 0.846 | 34,980 |
| 649462 | Venlafaxine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.846 | 0 |
| 1092204 | Epithelial cells.squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.846 | 0 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.844 | 10,781,090 |
| 4192887 | Urine methadone screen | SNOMED | TRUE |  | 0.844 | 0 |
| 3013990 | Amphetamines [Presence] in Unknown substance | LOINC | TRUE |  | 0.843 | 0 |
| 1092420 | Epithelial cells.non-squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.840 | 0 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 0.840 | 824,550 |
| 43055369 | Neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.840 | 5,500 |
| 3035411 | Chaetomium globosum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.840 | 2,290 |
| 3011951 | Aspergillus fumigatus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 510,120 |
| 40759848 | Cladosporium cladosporioides IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 0 |
| 3008428 | Mold Allergen Mix 2 (Alternaria alternata+Aspergillus fumigatus+Candida albicans+Cladosporium herbarum+Setomelanomma rostrata+Penicillium notatum) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 0 |
| 3001877 | Ulocladium chartarum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 0 |
| 3015023 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.836 | 3,211,370 |
| 3017514 | Mycogone sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.836 | 0 |
| 3046825 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.835 | 0 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.835 | 325,230 |
| 1988285 | Superficial transitional cells [#/area] in Urine sediment by Computer assisted method | LOINC | TRUE | /[HPF] | 0.835 | 0 |
| 3006062 | Alternaria sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.833 | 19,250 |
| 44810724 | Urine methadone metabolites positive | SNOMED | TRUE |  | 0.833 | 0 |
| 3019518 | Acetone [Presence] in Urine | LOINC | TRUE |  | 0.833 | 39,870 |
| 645233 | Penicillium mold IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.832 | 0 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.832 | 158,057,640 |
| 1617600 | Aspergillus repens IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.831 | 0 |
| 3032459 | Ketones [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.831 | 3,753,420 |
| 3042514 | Cladosporium sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.831 | 63,620 |
| 3018120 | Mucor plumbeus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.831 | 2,580 |
| 3040834 | Methadone [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.830 | 81,090 |
| 3028895 | Lymphoblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.830 | 1,750 |
| 3036932 | Minor crossmatch [Interpretation] | LOINC | TRUE |  | 0.825 | 0 |
| 3023858 | Phenylketones [Presence] in Urine | LOINC | TRUE |  | 0.822 | 0 |
| 3013120 | Amphetamines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.820 | 44,050 |
| 3041440 | Amphetamine+Methamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.819 | 13,700 |
| 3028475 | Transitional cells [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.806 | 4,222,080 |
| 3038163 | Amphetamines [Presence] in Meconium | LOINC | TRUE |  | 0.799 | 7,180 |
| 1092033 | Epithelial cells [Presence] in Urine sediment | LOINC | TRUE |  | 0.791 | 0 |
| 3042190 | Amphetamines [Presence] in Hair | LOINC | TRUE |  | 0.790 | 0 |
| 3003488 | Major crossmatch [Interpretation] by Immediate spin | LOINC | TRUE |  | 0.787 | 18,646,360 |
| 1091537 | Epithelial cells.squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.786 | 0 |
| 1176420 | Epithelial cells.renal [Presence] in Urine sediment | LOINC | TRUE |  | 0.785 | 54,990 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.779 | 0 |
| 3003160 | Major crossmatch [Interpretation] --post immediate spin | LOINC | TRUE |  | 0.778 | 0 |
| 43055222 | Platelet function.collagen + Adenosine diphosphate induced and EPINEPHrine induced panel - Blood | LOINC | TRUE |  | 0.778 | 2,340 |
| 1091041 | Epithelial cells.non-squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.776 | 0 |
| 3008325 | Epithelial cells.squamous [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.772 | 3,252,920 |
| 3049997 | Major crossmatch [Interpretation] --after transfusion reaction | LOINC | TRUE |  | 0.766 | 0 |
| 3008026 | Epithelial cells.renal [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.763 | 3,913,050 |
| 3001997 | Major crossmatch [Interpretation] by Prewarmed | LOINC | TRUE |  | 0.763 | 0 |
| 3009220 | Epithelial cells.squamous [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.761 | 4,177,890 |
| 3040246 | Genetic analysis report | LOINC | TRUE |  | 0.760 | 273,750 |
| 3011422 | Epithelial cells [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.759 | 3,506,920 |
| 646344 | Bone marrow failure multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.755 | 0 |
| 3051807 | B cell crossmatch [Interpretation] | LOINC | TRUE |  | 0.753 | 49,260 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.749 | 0 |
| 3038350 | Major crossmatch [Interpretation] by Electronic | LOINC | TRUE |  | 0.747 | 13,187,150 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.741 | 19,566,170 |
| 21493621 | Subtelomere analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.730 | 0 |
| 46235082 | Evoked potential study | LOINC | TRUE |  | 0.727 | 0 |
| 21494434 | Karyotype in Bone marrow | LOINC | TRUE |  | 0.726 | 17,050 |
| 36203729 | Whole genome sequence analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.725 | 0 |
| 3046625 | Platelet aggregation collagen induced lag [Time] in Platelet rich plasma --High dose | LOINC | TRUE | s | 0.718 | 0 |
| 1091656 | Hereditary multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.717 | 0 |
| 4190575 | Collagen/epinephrine platelet function test | SNOMED | TRUE |  | 0.713 | 10,610 |
| 40763629 | HC gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.711 | 7,310 |
| 3046290 | Platelet aggregation collagen induced lag [Time] in Control Platelet rich plasma --High dose | LOINC | TRUE | s | 0.708 | 0 |
| 40757578 | FLT3 gene targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.703 | 1,840 |
| 46234908 | INS gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.701 | 0 |
| 40758362 | Genetic analysis master panel | LOINC | TRUE |  | 0.697 | 0 |
| 37392890 | Globin gene analysis | SNOMED | TRUE |  | 0.696 | 0 |
| 44816923 | CEBPA gene full mutation analysis in Bone marrow by Sequencing | LOINC | TRUE |  | 0.695 | 0 |
| 46236291 | ENG gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.694 | 0 |
| 1092115 | Hereditary thrombosis disorders multigene analysis in Blood by Molecular genetics method | LOINC | TRUE |  | 0.694 | 0 |
| 1091264 | Cells.recipient derived/cells in Bone marrow by Molecular genetics method --post stem cell transplant | LOINC | TRUE | % | 0.692 | 0 |
| 645944 | Hereditary hemolytic anemia multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.692 | 0 |
| 1259483 | Plasma cell myeloma multigene analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.691 | 0 |
| 3966328 | TCRB gene and TCRG gene rearrangements in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.691 | 0 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.690 | 0 |
| 40758336 | Genetic analysis discrete result panel | LOINC | TRUE |  | 0.689 | 0 |
| 21494669 | JAK2 gene exon 12 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.689 | 18,000 |
| 4038339 | Gene mutation analysis | SNOMED | TRUE |  | 0.687 | 154,250 |
| 40759135 | Platelet aggregation collagen induced ATP secretion in Blood --5 ug/mL | LOINC | TRUE |  | 0.682 | 0 |
| 645338 | Gene mutations present/reference genome sequence in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.682 | 0 |
| 40759130 | Platelet aggregation collagen induced in Blood --5 ug/mL | LOINC | TRUE |  | 0.680 | 0 |
| 4047616 | Electroencephalogram awake and asleep with stimulation | SNOMED | TRUE |  | 0.680 | 0 |
| 21491241 | Platelet aggregation collagen induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.679 | 0 |
| 46235733 | GLA gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.678 | 0 |
| 40759136 | Platelet aggregation collagen induced ATP secretion in Blood --1 ug/mL | LOINC | TRUE |  | 0.677 | 0 |
| 36304306 | HBA1 and HBA2 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.677 | 0 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.677 | 0 |
| 3049172 | Sequence variation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.675 | 0 |
| 36203728 | Whole exome sequence analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.675 | 0 |
| 46235726 | HEXB gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.672 | 0 |
| 3009544 | EKG Study overall | LOINC | TRUE |  | 0.650 | 0 |
| 4142216 | Electrocorticogram with photic stimulation | SNOMED | TRUE |  | 0.650 | 0 |
| 4162669 | Electro-oculogram examination | SNOMED | TRUE |  | 0.639 | 0 |
| 3006054 | Nystagmogram study | LOINC | TRUE |  | 0.637 | 0 |
| 4211253 | Portable electroencephalogram awake and asleep with stimulation | SNOMED | TRUE |  | 0.625 | 0 |
| 3048275 | Hemoglobin [Mass/volume] in Blood --pre therapeutic phlebotomy | LOINC | TRUE | mg/L | 0.617 | 0 |
| 21490714 | Electrical potential Cerebral cortex Electroencephalogram (EEG) | LOINC | TRUE |  | 0.616 | 0 |
| 3013342 | Transfuse plateletpheresis [Volume] | LOINC | TRUE | mL | 0.552 | 0 |
| 3030709 | Transfuse antithrombin [Volume] | LOINC | TRUE | mL | 0.506 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2450 | -generik |  |  | 131 | 101 | 69% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2451 | -kemerik |  |  | 327 | 251 | 87% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2452 | -mikerik |  |  | 317 | 260 | 92% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2453 | amfetam |  |  | 115 | 25 | 100% | name | 100 |  |  |  | POS 20%, NEG 58% |  |  |  |  | Amphetamine [Presence] |
| 2454 | b-c/epi | s | s | 148 | 128 | 94% | name+unit+values | 0 | [88, 95, 111, 116, 122, 132, 143, 156, 177] |  | N[13];A[29];H[8] |  |  |  | Blood |  | Platelet function.collagen+epinephrine induced [Time] in Blood |
| 2455 | b-geneseq |  |  | 410 | 390 | 100% | name | 100 |  |  | N[228] |  |  |  | Blood |  | Gene sequencing in Blood |
| 2456 | b-genesik |  |  | 219 | 192 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Genetic analysis in Blood |
| 2457 | b-ko/epi1 | s | s | 555 | 430 | 81% | name+unit+values | 0 | [90, 101, 110, 120, 129, 141, 157, 173, 201] | AF[82,150] | N[158];A[142];L[10];H[66] |  |  |  | Blood |  | Platelet function.collagen+epinephrine induced [Time] in Blood |
| 2458 | b-ko/epi1 |  |  | 129 | 98 | 19% | name | 86.05 |  | AF[82,150] | N[10];A[66];H[35] | ABOVE 77% |  |  | Blood |  | Platelet function.collagen+epinephrine induced [Time] in Blood |
| 2459 | b-ko/epi2 | s | s | 556 | 431 | 82% | name+unit+values | 0 | [89, 102, 112, 122, 132, 143, 154, 172, 208] | AF[82,150] | N[152];A[129];L[16];H[71] |  |  |  | Blood |  | Platelet function.collagen+epinephrine induced [Time] in Blood |
| 2460 | b-ko/epi2 |  |  | 126 | 95 | 18% | name | 85.71 |  | AF[82,150] | N[10];A[65];H[31] | ABOVE 76% |  |  | Blood |  | Platelet function.collagen+epinephrine induced [Time] in Blood |
| 2461 | b-konedif,baso |  |  | 410 | 106 | 100% | name+values | 0 | [0.1, 0.2, 0.2, 0.3, 0.3, 0.4, 0.4, 0.5, 0.6] |  |  |  |  |  | Blood |  | Basophils/100 leukocytes in Blood by Automated count |
| 2462 | b-konedif,eos |  |  | 410 | 106 | 100% | name+values | 0 | [0.2, 1, 1.5, 2.1, 2.6, 3.2, 3.6, 4.5, 5.4] |  |  |  |  |  | Blood |  | Eosinophils/100 leukocytes in Blood by Automated count |
| 2463 | b-konedif,lymf |  |  | 410 | 106 | 100% | name+values | 0 | [16.2, 18.5, 20.7, 23, 25.5, 27.5, 29.6, 33, 37.5] |  |  |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 2464 | b-konedif,monos |  |  | 410 | 106 | 100% | name+values | 0 | [6, 7, 7.8, 8.4, 9, 9.7, 10.2, 11, 12.4] |  |  |  |  |  | Blood |  | Monocytes/100 leukocytes in Blood by Automated count |
| 2465 | b-konedif,neutro |  |  | 412 | 106 | 100% | name+values | 0 | [48.6, 54.1, 57, 59.4, 61.9, 64.1, 67.1, 70, 73.6] |  |  |  |  |  | Blood |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 2466 | b-ven.sec |  |  | 101 | 19 | 100% | name | 100 |  |  | N[101] |  |  |  | Blood |  | Therapeutic phlebotomy |
| 2467 | b-xkoespr |  |  | 121 | 51 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 2468 | b-xkoever |  |  | 339 | 266 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 2469 | bm-genesik |  |  | 387 | 213 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Genetic analysis in Bone marrow |
| 2470 | kef |  |  | 179 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2471 | mes |  |  | 179 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2472 | met |  |  | 251 | 65 | 100% | name | 100 |  |  |  |  |  |  |  |  | Methadone |
| 2473 | mns | % | % | 204 | 151 | 100% | name+unit+values | 0 | [28, 33, 39, 44, 49, 54, 58, 67, 74] |  |  |  |  |  |  |  |  |
| 2474 | pt-koveeg1 |  |  | 297 | 193 | 100% | name | 100 |  |  | N[15] |  |  |  | Patient |  | Electroencephalogram study |
| 2475 | pt-koveegj |  |  | 175 | 135 | 100% | name | 100 |  |  | N[15] |  |  |  | Patient |  | Electroencephalogram study |
| 2476 | pt-meet2 |  |  | 144 | 142 | 100% | name | 100 |  |  | N[22];AA[72] |  |  |  | Patient |  |  |
| 2477 | pt-meetin |  |  | 191 | 178 | 100% | name | 100 |  |  | N[29];A[83];AA[26] |  |  |  | Patient |  |  |
| 2478 | pt-miesp |  |  | 260 | 225 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2479 | pt-miestp |  |  | 153 | 135 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2480 | pt-neni |  |  | 146 | 127 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2481 | pt-nselv |  |  | 381 | 138 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2482 | pt-näesiv |  |  | 482 | 156 | 100% | name | 100 |  |  | N[48] |  |  |  | Patient |  |  |
| 2483 | pt-venesek |  |  | 170 | 13 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Therapeutic phlebotomy |
| 2484 | s-cenp |  |  | 332 | 293 | 95% | name | 100 |  | AF[,7] AM[,7] | A[22] | ABOVE 5%, BELOW 36% |  |  | Serum |  | Centromere Ab [Units/volume] in Serum |
| 2485 | s-homeer | u/ml | u/ml | 283 | 281 | 70% | name+unit+values | 0 | [0.03, 0.04, 0.04, 0.04, 0.05, 0.06, 0.06, 0.07, 0.13] | AF[,0.35] AM[,0.35] | N[95];A[6] |  |  |  | Serum |  | Molds IgE Ab [Units/volume] in Serum |
| 2486 | s-homeer |  |  | 122 | 105 | 30% | name | 54.1 |  | AF[0,0.35] AM[,0.35] | N[50] | BELOW 32% |  |  | Serum |  | Molds IgE Ab [Units/volume] in Serum |
| 2487 | s-homeryh | u/ml | u/ml | 103 | 100 | 78% | name+unit+values | 0 | [0.03, 0.04, 0.05, 0.05, 0.05, 0.06, 0.07, 0.08, 0.12] | AF[,0.35] AM[,0.35] |  |  |  |  | Serum |  | Mold mix IgE Ab [Units/volume] in Serum |
| 2488 | s-vendves | nmol/l | nmol/l | 225 | 133 | 94% | name+unit+values | 0 | [650, 857, 1034, 1200, 1362, 1478, 1684, 2024, 2425] |  | N[107];A[16];H[73] |  |  |  | Serum |  | Venlafaxine+O-Desmethylvenlafaxine [Moles/volume] in Serum or Plasma |
| 2489 | u-amfekir |  |  | 108 | 12 | 100% | name | 100 |  |  |  | NEG 17% |  |  | Urine |  | Amphetamine [Presence] in Urine |
| 2490 | u-ket-o |  |  | 212 | 149 | 100% | name+values | 65.09 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | A[16] | POS 9%, NEG 56% |  |  | Urine | Qualitative test (also semi-quantitative) | Ketones [Presence] in Urine |
| 2491 | u-met |  |  | 143 | 10 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Methadone in Urine |
| 2492 | u-överg.ep | u/field | u/field | 125 | 94 | 6% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[125] |  |  |  | Urine |  | Epithelial cells.transitional [#/area] in Urine sediment by Microscopy |
| 2493 | u-överg.ep |  |  | 2027 | 587 | 94% | name | 100 |  |  | N[2027] |  |  |  | Urine |  | Epithelial cells.transitional in Urine sediment |

