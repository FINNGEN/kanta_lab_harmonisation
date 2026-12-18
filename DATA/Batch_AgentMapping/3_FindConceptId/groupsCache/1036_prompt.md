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
Here is group 1036.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 72,776,170 |
| 3000185 | Iron saturation [Mass Fraction] in Serum or Plasma | LOINC | TRUE | % | 1.000 | 9,230,980 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 67,064,170 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3000606 | Spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 1.000 | 52,490 |
| 3045284 | traMADol [Presence] in Urine | LOINC | TRUE |  | 1.000 | 23,580 |
| 3001076 | Trimethoprim [Susceptibility] | LOINC | TRUE |  | 1.000 | 84,950 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 16,525,740 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 1.000 | 1,614,860 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 61,170 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.988 | 0 |
| 3019420 | Tryptase [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.972 | 267,340 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.971 | 1,516,890 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.970 | 1,518,890 |
| 3047204 | Trichomonas vaginalis [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.954 | 81,010 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.952 | 38,655,570 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.948 | 11,465,700 |
| 3023316 | Promyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 7,400 |
| 3014506 | Trichomonas vaginalis [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.942 | 5,610 |
| 3005080 | Thrombin time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.941 | 1,570 |
| 3009814 | Iron saturation [Molar fraction] in Serum or Plasma | LOINC | TRUE | % | 0.941 | 308,110 |
| 3021253 | Trimethoprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.941 | 1,579,940 |
| 3011587 | Promyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.938 | 888,630 |
| 3034835 | Trichomonas vaginalis [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.935 | 25,230 |
| 1091847 | Trichomonas vaginalis [Presence] in Specimen | LOINC | TRUE |  | 0.934 | 0 |
| 3035595 | Trichomonas vaginalis [Presence] in Urethra by Wet preparation | LOINC | TRUE |  | 0.934 | 0 |
| 3032246 | Trichomonas vaginalis Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.932 | 11,020 |
| 3013542 | traMADol [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.930 | 223,770 |
| 3009272 | traMADol [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.925 | 728,920 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.925 | 0 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.925 | 55,200 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 36031325 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 40763593 | Tryptase.beta [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.922 | 0 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 1260020 | traMADol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.920 | 0 |
| 3042655 | Tryptase [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.918 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.918 | 562,590 |
| 3042837 | Troponin T.cardiac [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.912 | 218,840 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.912 | 78,070,970 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.909 | 220,360 |
| 37021472 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 1176102 | Trichomonas vaginalis [Presence] in Vaginal fluid by Light microscopy | LOINC | TRUE |  | 0.908 | 0 |
| 3040897 | Promyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.907 | 62,580 |
| 3003888 | Timothy IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.906 | 340,140 |
| 3019055 | Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.906 | 0 |
| 42868409 | Thrombin time.high dose in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.905 | 0 |
| 3050388 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 1,001,130 |
| 3042084 | Tryptase [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 46236265 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 3029083 | Spermatozoa Motile [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.898 | 44,440 |
| 3045665 | Trichomonas vaginalis [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.897 | 0 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 37019810 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3023581 | Promyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.890 | 11,410 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.890 | 3,020 |
| 645740 | traMADol [Measurement] in Urine | LOINC | FALSE |  | 0.890 | 0 |
| 3027502 | Tryptase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.889 | 0 |
| 36304997 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 66,300 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.886 | 220,887,590 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.883 | 7,261,480 |
| 37170334 | Timothy grass pollen specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.883 | 0 |
| 40766734 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.882 | 354,370 |
| 21494125 | Th-To Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.882 | 1,460 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.879 | 0 |
| 3040432 | Spermatozoa [#/volume] in Semen --post concentration | LOINC | TRUE | 10*9/L | 0.879 | 0 |
| 21492215 | traMADol [Presence] in Blood by Confirmatory method | LOINC | TRUE |  | 0.879 | 2,480 |
| 44786921 | Mycobacterium tuberculosis stimulated gamma interferon ESAT-6 Ag spot count [#] in Blood | LOINC | TRUE | 1 | 0.876 | 83,520 |
| 3010834 | Platelets [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.874 | 296,530 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.874 | 0 |
| 1092070 | Trichomonas vaginalis [Presence] in Urine sediment | LOINC | TRUE |  | 0.873 | 0 |
| 1469793 | Spermatozoa [#] in Semen | LOINC | TRUE | 10*6 | 0.873 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.872 | 16,730,830 |
| 3032971 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by Detection limit <= 0.01 ng/mL | LOINC | TRUE | ug/L | 0.871 | 480,220 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.869 | 8,706,620 |
| 3965719 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 21492216 | traMADol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.868 | 21,860 |
| 1617039 | Mycobacterium tuberculosis stimulated gamma interferon release by T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.868 | 0 |
| 3046029 | Thyrotropin [Units/volume] in Serum or Plasma --pre dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.868 | 0 |
| 3033315 | Trimethoprim [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.868 | 0 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.868 | 0 |
| 43533618 | Ormetroprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.867 | 0 |
| 3014695 | Myeloblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.867 | 0 |
| 3036234 | Promyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.866 | 0 |
| 3048446 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon [Units/volume] in Control Blood | LOINC | TRUE | 10*3.[iU]/L | 0.865 | 686,690 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.865 | 30,113,660 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.865 | 0 |
| 3018930 | Thyrotropin [Units/volume] in Serum or Plasma --pre dose TRH IV | LOINC | TRUE | 10*-3.[iU]/L | 0.864 | 0 |
| 37208545 | Cardiac troponin I mass concentration in serum by high sensitivity technique | SNOMED | TRUE |  | 0.864 | 0 |
| 3031586 | Platelets [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.863 | 9,187,420 |
| 37020440 | Trichomonas vaginalis [Presence] in Genital specimen by Light microscopy | LOINC | TRUE |  | 0.863 | 0 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.862 | 103,253,800 |
| 44786920 | Mycobacterium tuberculosis stimulated gamma interferon CFP10 Ag spot count [#] in Blood | LOINC | TRUE | 1 | 0.862 | 105,200 |
| 42529524 | Mycobacterium avium tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.862 | 0 |
| 43055688 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen | LOINC | TRUE |  | 0.861 | 109,370 |
| 3005758 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH IV | LOINC | TRUE | 10*-3.[iU]/L | 0.860 | 0 |
| 42528656 | Mycobacterium bovis tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.860 | 0 |
| 42869528 | Mycobacterium tuberculosis stimulated gamma interferon [Interpretation] in Blood Qualitative | LOINC | TRUE |  | 0.860 | 754,360 |
| 645764 | Timothy IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.858 | 0 |
| 3030381 | Thyrotropin [Units/volume] in Serum or Plasma --pre or post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.858 | 0 |
| 3030379 | Thyrotropin [Units/volume] in Serum or Plasma --1.5 hours post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.858 | 0 |
| 3025892 | Trichomonas vaginalis Ag [Presence] in Genital specimen | LOINC | TRUE |  | 0.858 | 18,720 |
| 3036736 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.857 | 32,420 |
| 3048415 | Thrombin time in Platelet poor plasma by Coagulation assay --after addition of heparinase | LOINC | TRUE | s | 0.857 | 1,250 |
| 3040373 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon in Blood | LOINC | TRUE |  | 0.857 | 34,800 |
| 3018037 | Trimethoprim [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.857 | 0 |
| 40766800 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.856 | 1,258,310 |
| 3008919 | Primary Spermatocytes [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.856 | 0 |
| 3031086 | Tryptase.mature [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.855 | 0 |
| 3005829 | Sulfonamide [Susceptibility] | LOINC | TRUE |  | 0.855 | 0 |
| 3036684 | Cells other than spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.855 | 0 |
| 42868635 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.855 | 0 |
| 3022981 | Spermatogonia [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.854 | 0 |
| 1176352 | Trichomonas vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 1001608 | traMADol [Presence] in Meconium by Screen method | LOINC | TRUE |  | 0.853 | 2,330 |
| 3048015 | Spermatozoa [#/volume] in Semen --pre washing | LOINC | TRUE | 10*9/L | 0.853 | 0 |
| 46235279 | Trichomonas vaginalis [Presence] in Specimen by Gram stain | LOINC | TRUE |  | 0.852 | 0 |
| 3034406 | Trimethoprim [Susceptibility] by Serum bactericidal titer | LOINC | TRUE | 1 | 0.851 | 0 |
| 36305335 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.851 | 935,450 |
| 3009803 | traMADol [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.849 | 630,690 |
| 44786767 | traMADol [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.849 | 44,600 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.848 | 795,060 |
| 3045789 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.848 | 6,070 |
| 3047671 | Spermatozoa [#/volume] in Semen --post washing | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 40761995 | Spermatozoa Progressive [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 36659777 | Mycobacterial stain and culture panel - Specimen | LOINC | TRUE |  | 0.847 | 0 |
| 4213300 | Timothy grass specific IgE antibody measurement | SNOMED | TRUE |  | 0.847 | 0 |
| 46235895 | Troponin I.cardiac [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.847 | 0 |
| 43055279 | Th-To IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.845 | 0 |
| 3023245 | Trypsinogen [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.845 | 0 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.844 | 0 |
| 3001389 | Timothy recombinant (rPhl p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 0 |
| 3014551 | Thyme IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 0 |
| 3007438 | Timothy recombinant (rPhl p) 11 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 0 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.842 | 1,470 |
| 3044591 | Timothy recombinant (rPhl p) 12 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 0 |
| 37208683 | Iron saturation in serum | SNOMED | TRUE |  | 0.840 | 0 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.840 | 368,958,620 |
| 1616298 | Platelets [#/volume] in Blood by Automated count.optical | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 646602 | Tryptase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.839 | 0 |
| 3052931 | Troponin T.cardiac [Presence] in Blood | LOINC | TRUE |  | 0.839 | 0 |
| 3019708 | Timothy recombinant (rPhl p) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 0 |
| 3044598 | Timothy recombinant (rPhl p) 1 + 5b IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 0 |
| 36303309 | Sulfathiazole [Susceptibility] | LOINC | TRUE |  | 0.835 | 0 |
| 37019610 | Trichomonas vaginalis [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.830 | 0 |
| 3042234 | Platelet aggregation ADP induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 6,530 |
| 21491244 | Platelet aggregation adenosine diphosphate+prostaglandin E1 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 0 |
| 3013635 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.827 | 336,720 |
| 37208684 | Iron saturation in plasma | SNOMED | TRUE |  | 0.827 | 0 |
| 37172644 | Tryptase enzyme activity in serum | SNOMED | TRUE |  | 0.827 | 0 |
| 646144 | Platelets [Measurement] in Blood | LOINC | FALSE |  | 0.826 | 0 |
| 3039827 | Platelets [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.826 | 11,552,610 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.826 | 0 |
| 3039998 | Platelet aggregation arachidonate induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.824 | 28,290 |
| 3039326 | INR in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | 1 | 0.823 | 0 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.823 | 0 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.821 | 0 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.818 | 702,620 |
| 3023017 | Iron/Transferrin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | /10*6 | 0.815 | 166,840 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.814 | 324,020 |
| 3041133 | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.814 | 0 |
| 3006021 | Tryptase IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.814 | 0 |
| 3049710 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after addition of bovine thrombin | LOINC | TRUE | s | 0.811 | 2,030 |
| 645624 | Troponin T.cardiac [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.810 | 0 |
| 21491241 | Platelet aggregation collagen induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.808 | 0 |
| 647353 | Troponin I.cardiac [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.805 | 0 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.802 | 17,170,840 |
| 4197648 | Platelet function test | SNOMED | TRUE |  | 0.802 | 0 |
| 40759839 | Ma+Ta Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.799 | 0 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.799 | 0 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.799 | 7,810 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.798 | 7,649,810 |
| 3032069 | Thyrotropin Ab [Presence] in Serum | LOINC | TRUE |  | 0.797 | 7,340 |
| 3028938 | Iron [Mass/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | ug/L | 0.797 | 0 |
| 36303967 | Iron saturation goal Serum or Plasma | LOINC | TRUE |  | 0.796 | 105,460 |
| 3002348 | Coagulation factor XII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.794 | 6,310 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.793 | 14,530 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.792 | 8,740 |
| 40759863 | PL-7 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.792 | 8,540 |
| 3030073 | Trypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.791 | 3,520 |
| 3009549 | Trypsin [Presence] in Stool | LOINC | TRUE |  | 0.790 | 2,850 |
| 43055222 | Platelet function.collagen + Adenosine diphosphate induced and EPINEPHrine induced panel - Blood | LOINC | TRUE |  | 0.790 | 2,340 |
| 43054991 | Microscopic observation [Presence] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.790 | 39,460 |
| 40759864 | PL-12 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.789 | 8,540 |
| 3026785 | Coagulation factor VII activity actual/normal [Molar ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.788 | 0 |
| 3039382 | Trypsinogen I Free [Presence] in DBS | LOINC | TRUE |  | 0.787 | 0 |
| 42528824 | Thyrotropin receptor Ab [Presence] in Serum | LOINC | TRUE |  | 0.787 | 0 |
| 3001036 | Coagulation factor VII+Coagulation factor X actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.786 | 0 |
| 3034361 | Cryptosporidium sp [Presence] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.786 | 0 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.784 | 359,320 |
| 3036055 | Teichoate Ab [Presence] in Serum | LOINC | TRUE |  | 0.781 | 0 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.781 | 358,790 |
| 21494124 | Th-To Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.780 | 3,100 |
| 42529573 | Ha Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.780 | 0 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.780 | 0 |
| 40761507 | Platelet morphology panel - Blood | LOINC | TRUE |  | 0.777 | 1,420 |
| 3002907 | Coagulation factor XII activated [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.776 | 0 |
| 40766171 | PCA-Tr Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.776 | 1,320 |
| 648876 | Platelet mapping (function) panel - Blood by Resonance TEG | LOINC | FALSE |  | 0.776 | 0 |
| 3025317 | Coagulation factor VII activated [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.776 | 0 |
| 1175102 | Platelet function with adenosine diphosphate induction panel - Blood by Resonance TEG | LOINC | TRUE |  | 0.776 | 0 |
| 3017800 | H Ab [Presence] in Serum | LOINC | TRUE |  | 0.775 | 0 |
| 3030526 | Mycobacterium sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.773 | 162,980 |
| 40759872 | PML Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.770 | 0 |
| 3051822 | Thyroxine (T4) Ab [Presence] in Serum | LOINC | TRUE |  | 0.770 | 1,520 |
| 21491243 | Platelet aggregation thrombin receptor activating peptide-6 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.770 | 0 |
| 40768034 | Tm Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.768 | 0 |
| 21491344 | Platelet aggregation ristocetin induced [Units/volume] in Blood --Low dose | LOINC | TRUE | 10*3.[arb'U]/L | 0.768 | 0 |
| 3046894 | Lymphocyte proliferation stimulated by tuberculin [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.768 | 0 |
| 3966430 | Hro Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.767 | 0 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.766 | 0 |
| 3042631 | Mycobacterium sp identified in Specimen | LOINC | TRUE |  | 0.765 | 2,450 |
| 3048603 | Platelet aggregation ADP induced [Units/volume] in Platelet rich plasma | LOINC | TRUE | [arb'U] | 0.764 | 33,770 |
| 44786924 | Mycobacterium tuberculosis stimulated gamma interferon and spot count panel - Blood | LOINC | TRUE |  | 0.762 | 34,900 |
| 3050758 | Platelet aggregation arachidonate induced [Units/volume] in Platelet rich plasma | LOINC | TRUE | [arb'U] | 0.756 | 32,370 |
| 3050583 | Platelets panel - Blood by Automated count | LOINC | TRUE |  | 0.756 | 0 |
| 3966559 | Platelet function profile in plasma | LOINC | TRUE |  | 0.756 | 0 |
| 36304114 | Troponin I.cardiac [Interpretation] in Serum or Plasma Qualitative by High sensitivity method | LOINC | TRUE |  | 0.756 | 794,630 |
| 645991 | Trypsinogen [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.754 | 0 |
| 36304662 | Troponin T.cardiac [Interpretation] in Serum or Plasma Qualitative by High sensitivity method | LOINC | TRUE |  | 0.754 | 303,020 |
| 3048233 | Platelet aggregation panel - Platelet rich plasma | LOINC | TRUE |  | 0.751 | 6,960 |
| 3043913 | Platelet aggregation EPINEPHrine induced [Units/volume] in Platelet rich plasma --100 umol/L | LOINC | TRUE | 10*3.[arb'U]/L | 0.748 | 0 |
| 3040933 | Platelet aggregation EPINEPHrine induced [Units/volume] in Platelet rich plasma --50 umol/L | LOINC | TRUE | 10*3.[arb'U]/L | 0.747 | 0 |
| 3016485 | Microscopic observation [Identifier] in Bronchial specimen by Acid fast stain | LOINC | TRUE |  | 0.746 | 43,210 |
| 3005910 | Mycobacterium avium ss paratuberculosis [Presence] in Stool by Acid fast stain.Ziehl-Neelsen | LOINC | TRUE |  | 0.745 | 0 |
| 1176246 | Microscopic observation [Identifier] in Lower respiratory specimen by Acid fast stain | LOINC | TRUE |  | 0.744 | 0 |
| 3027744 | Microscopic observation [Identifier] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.743 | 123,230 |
| 1175839 | Microscopic observation [Identifier] in Upper respiratory specimen by Acid fast stain | LOINC | TRUE |  | 0.743 | 0 |
| 36660725 | Microscopic observation [Presence] in Sputum by Acid fast stain --3rd specimen | LOINC | TRUE |  | 0.742 | 0 |
| 40765098 | Chromosome analysis overall interpretation Qualitative | LOINC | TRUE |  | 0.742 | 5,030 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.740 | 3,700 |
| 4020120 | Trypsinogen measurement | SNOMED | TRUE |  | 0.740 | 0 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.737 | 9,850 |
| 4017359 | Trypsinogen I, free measurement | SNOMED | TRUE |  | 0.735 | 0 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.735 | 82,760 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.734 | 8,070 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 0.733 | 116,475,150 |
| 3000275 | Trypsinogen I Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.732 | 0 |
| 3002815 | Trypsinogen [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.731 | 0 |
| 3046425 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon [Presence] in Blood | LOINC | TRUE |  | 0.730 | 929,350 |
| 3023763 | Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.729 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.727 | 192,170 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.726 | 1,440 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.725 | 4,080 |
| 645145 | Trypsin [Measurement] in Stool | LOINC | FALSE |  | 0.716 | 0 |
| 1001555 | Platelet surface glycoprotein disorders panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.713 | 0 |
| 44810004 | International normalized ratio time in therapeutic range expressed as percentage | SNOMED | TRUE |  | 0.712 | 0 |
| 36659890 | Mycobacterial identification panel - Specimen by Molecular genetics method | LOINC | TRUE |  | 0.707 | 0 |
| 4009404 | Glucose level within reference range | SNOMED | TRUE |  | 0.705 | 0 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.704 | 0 |
| 3031486 | Chromosome breakage [Interpretation] in Specimen | LOINC | TRUE |  | 0.699 | 0 |
| 1617716 | Glucose measurements in range out of Total glucose measurements during reporting period | LOINC | TRUE | % | 0.698 | 0 |
| 3037952 | Mycoplasma sp and Ureaplasma sp panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.698 | 0 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.694 | 0 |
| 4065776 | Urine culture - acid-fast bacilli | SNOMED | TRUE |  | 0.693 | 0 |
| 36660421 | Biliary tract neoplasm chromosome analysis in Tissue | LOINC | TRUE |  | 0.691 | 0 |
| 4264337 | Mycobacteria culture | SNOMED | TRUE |  | 0.691 | 451,430 |
| 3005702 | Mycobacterium sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.690 | 492,150 |
| 4307445 | Acid fast bacilli culture | SNOMED | TRUE |  | 0.683 | 101,000 |
| 3043183 | Mycobacterium sp # 2 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.681 | 0 |
| 3045340 | Mycobacterium sp # 4 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.680 | 0 |
| 3041745 | Glucose [Mass/volume] in Serum or Plasma --80 minutes post XXX challenge | LOINC | TRUE | mg/L | 0.678 | 0 |
| 3027276 | Glucose [Mass/volume] in Serum or Plasma --105 minutes post XXX challenge | LOINC | TRUE | mg/L | 0.675 | 0 |
| 3041720 | Glucose [Mass/volume] in Serum or Plasma --30 minutes pre XXX challenge | LOINC | TRUE | mg/L | 0.674 | 0 |
| 43055246 | Days in therapeutic INR range/Days INR result determined [Ratio] | LOINC | TRUE | % | 0.674 | 0 |
| 3041015 | Glucose [Mass/volume] in Serum or Plasma --100 minutes post XXX challenge | LOINC | TRUE | mg/L | 0.674 | 0 |
| 3041786 | Glucose [Moles/volume] in Serum or Plasma --30 minutes post dose triple bolus | LOINC | TRUE | mmol/L | 0.673 | 0 |
| 3044218 | Glucose [Moles/volume] in Serum or Plasma --45 minutes post dose triple bolus | LOINC | TRUE | mmol/L | 0.673 | 0 |
| 3048282 | Glucose [Mass/volume] in Serum or Plasma --20 minutes pre XXX challenge | LOINC | TRUE | mg/L | 0.672 | 0 |
| 37174353 | Percentage of time in target glucose range to total glucose monitoring time using minimally-invasive continuous glucose monitoring device | SNOMED | TRUE |  | 0.672 | 0 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.651 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.650 | 164,060 |
| 4120298 | Capillary blood glucose measurement | SNOMED | TRUE |  | 0.640 | 2,073,500 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.629 | 682,320 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.626 | 0 |
| 42710021 | Prothrombin time within target range | SNOMED | TRUE |  | 0.554 | 0 |
| 44792519 | International normalised ratio within target range | SNOMED | TRUE |  | 0.551 | 0 |
| 4105327 | Therapeutic compound measurement | SNOMED | TRUE |  | 0.550 | 0 |
| 37175139 | Serum aminophylline within therapeutic range | SNOMED | TRUE |  | 0.550 | 0 |
| 607832 | Serum phenytoin within therapeutic range | SNOMED | TRUE |  | 0.543 | 0 |
| 40769405 | Clot Lysis [Length fraction] in Blood by Thromboelastography --30 minutes post maximum clot amplitude | LOINC | TRUE | % | 0.532 | 49,040 |
| 4236438 | Thrombin time ratio | SNOMED | TRUE |  | 0.528 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1574 | -ctgcnho(nro:1738) |  |  | 159 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Unspecified specimen by NAA with probe detection |
| 1575 | -siitt. | e6/ml | e6/ml | 3162 | 1458 | 95% | name+unit+values | 0 | [1.8, 6.2, 15, 23, 31, 40, 51, 68, 96] | AM[15,] MM[15,] | N[1331];A[330];L[610] |  |  |  |  |  | Spermatozoa [#/volume] in Semen |
| 1576 | -siitt. |  |  | 184 | 115 | 5% | name | 100 |  | AM[15,] | N[21];A[115];L[24] | BELOW 76% |  |  |  |  | Spermatozoa [#/volume] in Semen |
| 1577 | -tbpvr |  |  | 395 | 161 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mycobacterium [Presence] in Unspecified specimen by Acid fast stain |
| 1578 | -tbvivr |  |  | 131 | 86 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mycobacterium culture and acid fast stain panel - Unspecified specimen |
| 1579 | -th/to(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] | NEG 94% |  |  |  |  | Th/To Ab [Presence] in Serum by Immunoblot |
| 1580 | -trfe-sa | % | % | 262 | 147 | 100% | name+unit+values | 0 | [7, 11, 14, 17, 19, 22, 27, 32, 41] | AF[15,50] AM[15,50] | N[32];A[93] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 1581 | b-trom-s | e9/l | e9/l | 587 | 233 | 83% | name+unit+values | 0 | [23, 47, 63, 77, 96, 123, 153, 204, 256] |  | A[29] |  |  |  | Blood | Stimulation, stimulated | Platelets [#/volume] in Blood |
| 1582 | b-trom-s |  |  | 121 | 61 | 17% | name | 92.56 |  |  | N[10] |  |  |  | Blood | Stimulation, stimulated | Platelets [#/volume] in Blood |
| 1583 | b-tromto |  |  | 140 | 125 | 96% | name | 100 |  |  |  |  |  |  | Blood |  | Platelet function panel - Blood |
| 1584 | b-trveasa | au | au | 340 | 277 | 98% | name+unit+values | 0 | [374, 383, 394, 419, 452, 477, 500, 526, 567] |  | N[130];A[36];H[17] |  |  |  | Blood |  | Platelet aggregation.aspirin induced [Units] in Blood |
| 1585 | cb-ttinrvt |  |  | 105 | 39 | 100% | name | 1.9 |  |  | A[59] |  |  |  | Capillary blood |  | INR in Capillary blood |
| 1586 | fl-tric |  |  | 329 | 105 | 100% | name | 100 |  |  |  | NEG 8% |  |  | Vaginal discharge |  | Trichomonas vaginalis [Presence] in Vaginal fluid |
| 1587 | fl-tric-na |  |  | 273 | 197 | 100% | name | 100 |  |  | A[22] | NEG 90% |  |  | Vaginal discharge | Native preparation | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation |
| 1588 | fp-trfe-sa | % | % | 1262 | 658 | 84% | name+unit+values | 0 | [11, 14, 17, 20, 22, 25, 28, 32, 38] | AF[17,50] AM[17,50] | A[396] |  |  |  | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 1589 | fp-trfe-sa |  |  | 234 | 97 | 16% | name+values | 51.28 | [5, 8, 11, 12, 13, 15, 17, 21, 40] |  | A[88] |  |  |  | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 1590 | fp-tth |  |  | 164 | 124 | 100% | name | 100 |  |  |  |  |  |  | Fasting plasma |  | Thyrotropin [Units/volume] in Serum or Plasma --fasting |
| 1591 | l-promye | % | % | 331 | 147 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 1592 | ly-tbspota | spot/e6lymfos | spot/e6lymfos | 701 | 660 | 58% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 3, 10] |  | N[260];A[17];H[18] |  |  |  | Lymphocyte |  | Mycobacterium tuberculosis ESAT-6 stimulated cells [#/10*6 lymphocytes] in Blood by ELISPOT |
| 1593 | ly-tbspota |  |  | 401 | 363 | 33% | name | 95.51 |  | AF[,25] AM[,25] | N[221] | BELOW 2% |  |  | Lymphocyte |  | Mycobacterium tuberculosis ESAT-6 stimulated cells [#/10*6 lymphocytes] in Blood by ELISPOT |
| 1594 | ly-tbspotb | spot/e6lymfos | spot/e6lymfos | 701 | 660 | 60% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 2, 3, 16] |  | N[252];A[28];H[26] |  |  |  | Lymphocyte |  | Mycobacterium tuberculosis CFP-10 stimulated cells [#/10*6 lymphocytes] in Blood by ELISPOT |
| 1595 | ly-tbspotb |  |  | 361 | 325 | 31% | name | 95.01 |  | AF[,25] AM[,25] | N[219];H[8] | BELOW 2% |  |  | Lymphocyte |  | Mycobacterium tuberculosis CFP-10 stimulated cells [#/10*6 lymphocytes] in Blood by ELISPOT |
| 1596 | ly-tbspppd | spot/e6lymfos | spot/e6lymfos | 453 | 427 | 39% | name+unit+values | 0 | [0, 9, 23, 36, 66, 107, 161, 270, 531] |  | N[273] |  |  |  | Lymphocyte |  | Mycobacterium tuberculosis PPD stimulated cells [#/10*6 lymphocytes] in Blood by ELISPOT |
| 1597 | ly-tbspppd |  |  | 607 | 558 | 52% | name+values | 57 | [0, 9, 19, 32, 59, 96, 132, 198, 330] |  | N[145];H[83] |  |  |  | Lymphocyte |  | Mycobacterium tuberculosis PPD stimulated cells [#/10*6 lymphocytes] in Blood by ELISPOT |
| 1598 | p-tffesat | % | % | 2969 | 1611 | 94% | name+unit+values | 0 | [9, 13, 16, 19, 22, 25, 29, 33, 40] | AF[12,61] AM[14,59] | A[216];L[395];H[41] |  |  |  | Plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 1599 | p-tffesat |  |  | 176 | 113 | 6% | name | 75 |  |  |  |  |  |  | Plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 1600 | p-tni. | ug/l | ug/l | 155 | 125 | 82% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.01, 0.02, 0.06] |  | A[12] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 1601 | p-tnih | ng/l | ng/l | 1972 | 1012 | 82% | name+unit+values | 0 | [4, 6, 8, 11, 16, 28, 54, 162, 1644] | AM[,57] | A[621] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method |
| 1602 | p-tnih |  |  | 440 | 344 | 18% | name | 100 |  | AM[,57] |  | BELOW 98% |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method |
| 1603 | p-tnl | ng/l | ng/l | 124 | 100 | 37% | name+unit+values | 0 | [3, 4, 5, 7, 10, 13, 29, 80, 247] |  | A[34] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 1604 | p-tnl | ug/l | ug/l | 179 | 105 | 53% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.01, 0.01, 0.02, 0.05] | AF[,0.04] AM[,0.04] | N[158];H[21] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 1605 | p-troptkon |  |  | 282 | 172 | 95% | name | 100 |  |  | A[206] | BELOW 26% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1606 | p-tt-inrp |  |  | 182 | 33 | 92% | name | 0.55 |  |  | N[158] |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 1607 | p-tt-inrqc | inr | inr | 767 | 157 | 71% | name+unit+values | 0 | [1.9, 2, 2.2, 2.4, 2.5, 2.6, 2.8, 3.1, 3.5] | AF[0.9,1.2] AM[0.9,1.2] | A[759] |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 1608 | p-tt-inrqc |  |  | 311 | 103 | 29% | name+values | 18.01 | [1.9, 2.1, 2.3, 2.4, 2.5, 2.7, 2.8, 3, 3.4] | AF[0.9,1.2] AM[0.9,1.2] | A[176];H[80] |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 1609 | p-tt. | % | % | 5633 | 4961 | 94% | name+unit+values | 0 | [64, 79, 87, 93, 100, 106, 112, 120, 131] | AF[70,130] AM[70,130] MF[70,130] MM[70,130] | N[1700];A[700];L[315];H[287] |  |  |  | Plasma |  | Coagulation tissue factor induced [Relative activity] in Platelet poor plasma by Coagulation assay |
| 1610 | p-tt. |  |  | 332 | 317 | 6% | name+values | 31.93 | [52, 80, 90, 99, 106, 114, 121, 130, 140] | AF[70,130] AM[70,130] | N[22];A[56];L[27];H[38] | ABOVE 11% |  |  | Plasma |  | Coagulation tissue factor induced [Relative activity] in Platelet poor plasma by Coagulation assay |
| 1611 | p-ttinrsp | inr | inr | 478 | 443 | 83% | name+unit+values | 0.21 | [0.9, 0.9, 0.9, 1, 1, 1, 1, 1.1, 1.1] |  |  |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 1612 | p.-trombai | s | s | 5497 | 4867 | 95% | name+unit+values | 0 | [17, 18, 19, 19, 20, 20, 21, 22, 23] | AF[17,25] AM[17,25] MF[17,25] MM[17,25] | N[1893];A[472];L[136];H[175] |  |  |  |  |  | Thrombin time in Platelet poor plasma by Coagulation assay |
| 1613 | p.-trombai |  |  | 302 | 284 | 5% | name+values | 34.44 | [16, 17, 17, 18, 18, 19, 20, 20, 21] | AF[17,25] AM[17,25] | N[16];A[30];L[27];H[19] | ABOVE 10% |  |  |  |  | Thrombin time in Platelet poor plasma by Coagulation assay |
| 1614 | pt-imutieg |  |  | 198 | 133 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 1615 | pt-ttr |  |  | 114 | 49 | 100% | name | 14.04 |  |  |  |  |  |  | Patient |  | Time in therapeutic range [Time Fraction] |
| 1616 | s-timospe | u/ml | u/ml | 739 | 706 | 73% | name+unit+values | 6.36 | [0.02, 0.1, 0.27, 0.6, 1.32, 2.72, 5.11, 9.11, 21.8] |  | A[349] |  |  |  | Serum |  | Timothy grass IgE Ab [Units/volume] in Serum |
| 1617 | s-timospe |  |  | 273 | 250 | 27% | name+values | 73.99 | [0.12, 0.25, 0.4, 0.89, 1.97, 3.68, 5.18, 8.76, 18.5] |  | A[17] | BELOW 67% |  |  | Serum |  | Timothy grass IgE Ab [Units/volume] in Serum |
| 1618 | s-trypt | ug/l | ug/l | 3752 | 2416 | 91% | name+unit+values | 0.08 | [2.7, 3.5, 4.2, 4.9, 5.9, 7.6, 12, 18.5, 44.4] | AF[,13.5] AM[,13.5] MF[,13.5] MM[,13.5] | N[675];A[718];H[328] |  |  |  | Serum |  | Tryptase [Mass/volume] in Serum |
| 1619 | s-trypt |  |  | 369 | 327 | 9% | name+values | 18.7 | [2.9, 3.4, 4, 4.6, 5.2, 6.1, 7.2, 9.7, 16.4] | AF[,13.5] AM[,13.5] | A[48] | BELOW 7% |  |  | Serum |  | Tryptase [Mass/volume] in Serum |
| 1620 | tb1 | iu/ml | iu/ml | 124 | 109 | 2% | name+unit+values | 0 | [0.42, 0.5, 0.59, 0.7, 0.89, 1.31, 2.15, 3.21, 5.09] | AF[,0.35] AM[,0.35] | A[124] |  |  |  |  |  | Mycobacterium tuberculosis.TB1 stimulated gamma interferon [Units/volume] in Blood |
| 1621 | tb1 |  |  | 5855 | 5165 | 98% | name+values | 98.26 | [0.43, 0.61, 0.77, 0.84, 1.37, 1.93, 2.81, 3.85, 6.35] | AF[,0.35] AM[,0.35] | A[104] | BELOW 80% |  |  |  |  | Mycobacterium tuberculosis.TB1 stimulated gamma interferon [Units/volume] in Blood |
| 1622 | tb2 | iu/ml | iu/ml | 136 | 118 | 2% | name+unit+values | 2.21 | [0.43, 0.49, 0.58, 0.68, 0.83, 1.16, 2.01, 3.36, 5.4] | AF[,0.35] AM[,0.35] |  |  |  |  |  |  | Mycobacterium tuberculosis.TB2 stimulated gamma interferon [Units/volume] in Blood |
| 1623 | tb2 |  |  | 5800 | 5126 | 98% | name+values | 98.09 | [0.4, 0.47, 0.59, 0.84, 1.11, 1.74, 2.68, 3.62, 5.12] | AF[,0.35] AM[,0.35] | A[113] | BELOW 81% |  |  |  |  | Mycobacterium tuberculosis.TB2 stimulated gamma interferon [Units/volume] in Blood |
| 1624 | tbvrvi |  |  | 174 | 135 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mycobacterium culture and acid fast stain panel - Unspecified specimen |
| 1625 | th/to |  |  | 466 | 436 | 100% | name | 100 |  |  |  | POS 3%, NEG 93% |  |  |  |  | Th/To Ab [Presence] in Serum |
| 1626 | timotei | u/ml | u/ml | 221 | 213 | 28% | name+unit+values | 0 | [0.46, 0.78, 1.2, 2.2, 3.3, 4.7, 7.5, 12, 30] |  | A[212] |  |  |  |  |  | Timothy grass IgE Ab [Units/volume] in Serum |
| 1627 | timotei |  |  | 541 | 521 | 67% | name+values | 61.74 | [0.46, 0.72, 1.1, 1.8, 3.2, 5.3, 8, 15, 30] | AF[,0.35] AM[,0.35] | N[12];A[204] | ABOVE 2%, BELOW 60% |  |  |  |  | Timothy grass IgE Ab [Units/volume] in Serum |
| 1628 | tir |  |  | 168 | 50 | 100% | name | 0.6 |  |  |  |  |  |  |  |  | Glucose.in target range [Time Fraction] |
| 1629 | tml |  |  | 325 | 71 | 100% | name | 100 |  |  |  | POS 22%, NEG 78% |  |  |  |  | Tramadol [Presence] in Urine |
| 1630 | toimitusdg |  |  | 194 | 185 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1631 | trhicl-na |  |  | 202 | 147 | 100% | name | 100 |  |  |  |  |  |  |  | Native preparation | Trichomonas vaginalis [Presence] in Unspecified specimen by Wet preparation |
| 1632 | trich.nat. |  |  | 286 | 139 | 100% | name | 100 |  |  | N[286] |  |  |  |  |  | Trichomonas vaginalis [Presence] in Unspecified specimen by Wet preparation |
| 1633 | trik-od |  |  | 384 | 178 | 100% | name | 79.17 |  |  | N[384] | NEG 76% |  |  |  |  | Trichomonas vaginalis [Presence] in Unspecified specimen |
| 1634 | trim |  |  | 179 | 104 | 100% | name | 100 |  |  | A[17] |  |  |  |  |  | Trimethoprim [Susceptibility] |
| 1635 | trimetop |  |  | 109 | 66 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trimethoprim [Susceptibility] |
| 1636 | trop-t |  |  | 393 | 264 | 88% | name | 100 |  | AF[0,40] AM[0,40] | N[372] | NEG 5%, BELOW 93% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1637 | tropo |  |  | 243 | 210 | 100% | name | 100 |  |  |  | POS 3%, NEG 93% |  |  |  |  | Troponin [Presence] in Serum or Plasma |
| 1638 | tu-kromos |  |  | 126 | 115 | 100% | name | 100 |  |  |  |  |  | Kromosomitutkimus |  |  | Chromosome analysis [Interpretation] in Tumor |
| 1639 | työteli1 |  |  | 126 | 126 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1640 | työteli5 |  |  | 119 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1641 | työtepe |  |  | 428 | 421 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1642 | u-tml |  |  | 145 | 12 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Tramadol [Presence] in Urine |
| 1643 | u-tryp2-o |  |  | 148 | 88 | 100% | name | 100 |  |  | N[12] | NEG 76% |  |  | Urine | Qualitative test (also semi-quantitative) | Trypsinogen 2 [Presence] in Urine |

