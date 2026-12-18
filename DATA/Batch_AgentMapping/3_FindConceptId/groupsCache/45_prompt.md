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
Here is group 45.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3025159 | Blasts/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3032057 | Clostridioides difficile [Presence] in Stool | LOINC | TRUE |  | 1.000 | 64,100 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 667,050 |
| 3013293 | Extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 76,040 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 375,926,800 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3047671 | Spermatozoa [#/volume] in Semen --post washing | LOINC | TRUE | 10*9/L | 0.986 | 0 |
| 3009220 | Epithelial cells.squamous [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.974 | 4,177,890 |
| 3039557 | Volume of Semen--post washing | LOINC | TRUE | mL | 0.969 | 0 |
| 40766122 | Extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.959 | 47,090 |
| 3048015 | Spermatozoa [#/volume] in Semen --pre washing | LOINC | TRUE | 10*9/L | 0.959 | 0 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.940 | 0 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.939 | 0 |
| 1092089 | Epithelial cells.squamous [Presence] in Urine | LOINC | TRUE |  | 0.932 | 0 |
| 3042721 | Spermatozoa Motile [#/volume] in Semen --post washing | LOINC | TRUE | 10*9/L | 0.932 | 0 |
| 1092007 | Epithelial cells.non-squamous [Presence] in Urine | LOINC | TRUE |  | 0.925 | 0 |
| 3043496 | Extractable nuclear Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.925 | 0 |
| 3030306 | Epithelial cells.non-squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.921 | 33,740 |
| 3026596 | Blasts/Leukocytes in Body fluid | LOINC | TRUE | % | 0.919 | 1,060 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.919 | 211,150 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 117,310 |
| 646451 | Extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.916 | 0 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.915 | 139,050 |
| 3029879 | Epithelial cells.squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.915 | 208,750 |
| 3023643 | Blasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.912 | 903,970 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.911 | 71,900 |
| 1091537 | Epithelial cells.squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.909 | 0 |
| 3041348 | Volume of Semen--pre washing | LOINC | TRUE | mL | 0.909 | 0 |
| 1091041 | Epithelial cells.non-squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.907 | 0 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 21,580 |
| 1092204 | Epithelial cells.squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.905 | 0 |
| 1092420 | Epithelial cells.non-squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.905 | 0 |
| 3005135 | Extractable nuclear Ab identified in Serum | LOINC | TRUE |  | 0.904 | 2,440 |
| 40766121 | Extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.902 | 0 |
| 3047166 | Epithelial cells [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.900 | 162,840 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.899 | 83,690 |
| 3025698 | Blasts/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.897 | 1,010 |
| 3043366 | Epithelial cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.897 | 463,900 |
| 3001775 | Smith extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.896 | 1,116,270 |
| 40759849 | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.891 | 0 |
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.890 | 71,435,870 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.890 | 11,507,800 |
| 3023270 | Clostridioides difficile toxin B [Presence] in Stool | LOINC | TRUE |  | 0.890 | 264,680 |
| 3032068 | Clostridioides difficile toxin A+B [Presence] in Stool | LOINC | TRUE |  | 0.888 | 4,120,010 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.887 | 213,920,280 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.885 | 5,093,210 |
| 3040432 | Spermatozoa [#/volume] in Semen --post concentration | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 3013754 | Clostridioides difficile [Presence] in Stool by Agglutination | LOINC | TRUE |  | 0.881 | 27,050 |
| 3008325 | Epithelial cells.squamous [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.878 | 3,252,920 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 267,765,170 |
| 3032352 | Blasts [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.877 | 4,740 |
| 3040549 | Epithelial cells.squamous [Presence] in Urine by Automated | LOINC | TRUE |  | 0.875 | 833,830 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.875 | 13,290 |
| 3001657 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood | LOINC | TRUE | 10*9/L | 0.873 | 1,860,570 |
| 3032238 | Epithelial cells.non-squamous [Presence] in Urine by Automated | LOINC | TRUE |  | 0.871 | 41,670 |
| 3020297 | Epithelial cells.renal [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.870 | 71,820 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.868 | 1,687,850 |
| 3040311 | Epithelial cells.non-squamous [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.867 | 7,580 |
| 3023155 | Clostridioides difficile [Presence] in Stool by Aerobe culture | LOINC | TRUE |  | 0.866 | 29,070 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.865 | 60,350 |
| 3046825 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.863 | 0 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.862 | 5,921,990 |
| 1091888 | Epithelial cells.renal [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.861 | 0 |
| 3029162 | Epithelial cells.squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.859 | 6,848,910 |
| 3015023 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.859 | 3,211,370 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.857 | 2,900 |
| 3041412 | Epithelial cells.non-squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.856 | 186,910 |
| 3009992 | Blasts/cells in Bone marrow | LOINC | TRUE | % | 0.855 | 79,400 |
| 3007708 | Blasts/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.854 | 25,430 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.853 | 295,160 |
| 646051 | Clostridioides difficile [Measurement] in Stool | LOINC | FALSE |  | 0.851 | 0 |
| 3000606 | Spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.850 | 52,490 |
| 40760554 | Volume of Semen--post concentration | LOINC | TRUE | mL | 0.847 | 0 |
| 3038990 | Spermatozoa Motile [#/volume] in Semen --post concentration | LOINC | TRUE | 10*9/L | 0.844 | 0 |
| 1091171 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool | LOINC | TRUE |  | 0.844 | 0 |
| 3042062 | Epithelial cells.non-squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.843 | 4,094,730 |
| 44787098 | Blasts/Leukocytes in Cord blood | LOINC | TRUE | % | 0.842 | 0 |
| 3009004 | Clostridioides difficile toxin A [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.841 | 54,420 |
| 3044936 | Clostridioides difficile toxin A+B [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.841 | 449,910 |
| 44787103 | Blasts/Leukocytes in Blood from Fetus | LOINC | TRUE | % | 0.839 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.838 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.835 | 0 |
| 647537 | Epithelial cells [Measurement] in Urine sediment | LOINC | FALSE |  | 0.833 | 0 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.833 | 0 |
| 3049318 | Spermatozoa Motile/Spermatozoa in Semen --post washing | LOINC | TRUE | % | 0.831 | 0 |
| 3028880 | Blasts/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.827 | 0 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.824 | 0 |
| 4232336 | Drug of abuse screen | SNOMED | TRUE |  | 0.822 | 0 |
| 3041553 | Spermatozoa [#/volume] in Semen --post vasectomy | LOINC | TRUE | 10*6/L | 0.821 | 4,410 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.815 | 0 |
| 3026400 | Ethanol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.813 | 50,870 |
| 36303790 | Epithelial cells [Presence] in Urine | LOINC | TRUE |  | 0.811 | 34,860 |
| 1092033 | Epithelial cells [Presence] in Urine sediment | LOINC | TRUE |  | 0.805 | 0 |
| 3036203 | Isopropanol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.804 | 6,080 |
| 1450894 | Mini-Addenbrooke's Cognitive Examination total score | SNOMED | TRUE |  | 0.803 | 0 |
| 645949 | Ethanol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.802 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.798 | 44,370 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 40759591 | Blasts [#] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 1 | 0.790 | 0 |
| 4169175 | Mini-mental state examination | SNOMED | TRUE |  | 0.789 | 1,615,960 |
| 645164 | Isopropanol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.783 | 0 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.783 | 7,160 |
| 3008833 | Blasts/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.783 | 53,160 |
| 3001894 | Volume of Semen | LOINC | TRUE | mL | 0.782 | 73,370 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.779 | 1,300 |
| 3012920 | Ethanol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.777 | 8,811,250 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.773 | 4,420 |
| 3005668 | Ethanol [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.772 | 1,020 |
| 3031290 | Ethanol+Methanol+Isopropyl alcohol+Acetone [Presence] in Serum, Plasma or Blood | LOINC | TRUE |  | 0.769 | 0 |
| 3025571 | Allyl alcohol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.767 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3017633 | Methanol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.762 | 8,430 |
| 3020191 | Ethanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.762 | 167,900 |
| 3019448 | Volume of Seminal plasma | LOINC | TRUE | mL | 0.760 | 0 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.760 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3053322 | Second trimester quad maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.752 | 4,920 |
| 3036234 | Promyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.745 | 0 |
| 37173667 | Blast cells percent in CSF | SNOMED | TRUE |  | 0.744 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 4165125 | Modified mini-mental state examination | SNOMED | TRUE |  | 0.734 | 0 |
| 3009788 | Metamyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.732 | 0 |
| 3049557 | Second trimester penta maternal screen [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.732 | 7,280 |
| 1450896 | Mini-Addenbrooke's Cognitive Examination memory score | SNOMED | TRUE |  | 0.726 | 0 |
| 3048596 | Maternal screen clinical predictors panel | LOINC | TRUE |  | 0.726 | 0 |
| 43055349 | Blasts/Leukocytes [Pure number fraction] in Cerebral spinal fluid by Manual count | LOINC | TRUE |  | 0.725 | 0 |
| 3051560 | Endocrine newborn screening panel | LOINC | TRUE |  | 0.720 | 0 |
| 4216324 | Serum neural tube defect screening test | SNOMED | TRUE |  | 0.720 | 0 |
| 1450888 | Addenbrooke's Cognitive Examination-III total score | SNOMED | TRUE |  | 0.692 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 1450895 | Mini-Addenbrooke's Cognitive Examination attention score | SNOMED | TRUE |  | 0.674 | 0 |
| 1448074 | Mini-Addenbrooke's Cognitive Examination | SNOMED | TRUE |  | 0.661 | 0 |
| 1450890 | Addenbrooke's Cognitive Examination-III memory score | SNOMED | TRUE |  | 0.657 | 0 |
| 1450898 | Mini-Addenbrooke's Cognitive Examination visuospatial score | SNOMED | TRUE |  | 0.646 | 0 |
| 1450897 | Mini-Addenbrooke's Cognitive Examination fluency score | SNOMED | TRUE |  | 0.640 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2031 | -pes.jäl | e6/ml | e6/ml | 1487 | 716 | 91% | name+unit+values | 0 | [0.9, 1.8, 2.5, 3.1, 3.9, 4.6, 6.5, 14, 26] |  | N[754] |  |  |  |  |  | Spermatozoa [#/volume] in Semen --post wash |
| 2032 | -pes.til | ml | ml | 1411 | 688 | 100% | name+unit+values | 0 | [1, 1.5, 2, 2, 2.5, 3, 3, 3.5, 4.5] |  | N[796] |  |  |  |  |  | Volume of Semen --post wash |
| 2033 | blastit | % | % | 2042 | 779 | 7% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[0,0] AM[0,0] | N[1595];A[37];H[370] |  |  | Blastisolut; Blastiosuus morfologisesti arvioituna luuytimestä |  |  | Blasts/100 leukocytes in Blood |
| 2034 | blastit |  |  | 26508 | 9314 | 93% | name | 99.92 |  | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[1281] |  |  | Blastisolut; Blastiosuus morfologisesti arvioituna luuytimestä |  |  | Blasts/100 leukocytes in Blood |
| 2035 | epiteelit | e6/l | e6/l | 8173 | 4592 | 96% | name+unit+values | 0.06 | [0.3, 0.6, 1, 1.5, 2.2, 3.2, 5, 8.9, 18.9] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[6487];A[890];H[572] |  |  |  |  |  | Epithelial cells [#/volume] in Urine |
| 2036 | f-cldiseul |  |  | 1079 | 831 | 100% | name | 100 |  |  |  | POS 10%, NEG 85% |  |  | Feces |  | Clostridioides difficile [Presence] in Stool |
| 2037 | hoikemseul |  |  | 526 | 384 | 100% | name | 100 |  |  |  | NEG 2% |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 2038 | l-blastit | % | % | 28141 | 7760 | 15% | name+unit+values | 1.06 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[4263];A[3466];H[488] |  |  | Blastisolut; Blastiosuus morfologisesti arvioituna luuytimestä | Leukocyte |  | Blasts/100 leukocytes in Blood |
| 2039 | l-blastit |  |  | 165520 | 35492 | 85% | name+values | 99.68 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[1770];A[13];H[12] |  |  | Blastisolut; Blastiosuus morfologisesti arvioituna luuytimestä | Leukocyte |  | Blasts/100 leukocytes in Blood |
| 2040 | levyepiteelit |  |  | 728 | 639 | 61% | name | 100 |  |  | N[369] |  |  |  |  |  | Epithelial cells.squamous in Urine |
| 2041 | li-blastit |  |  | 1401 | 548 | 100% | name | 100 |  |  | N[367] | NEG 3% | Li-Blastisolut |  | Cerebrospinal fluid |  | Blasts in Cerebral spinal fluid |
| 2042 | mmse |  |  | 524 | 255 | 100% | name | 94.66 |  |  |  |  |  |  |  |  | Mini-Mental State Examination total score [MMSE] |
| 2043 | p-alko |  |  | 611 | 456 | 100% | name | 100 |  |  | A[66] |  |  | Alkoholit | Plasma |  | Alcohols in Serum or Plasma |
| 2044 | pienetepiteelisolut |  |  | 1545 | 1201 | 81% | name | 99.48 |  |  | N[603] | POS 42%, BELOW 56% |  |  |  |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 2045 | pt-miesl |  |  | 890 | 682 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2046 | s-10mlgeel |  |  | 544 | 296 | 100% | name | 100 |  |  | N[21] |  |  |  | Serum |  |  |
| 2047 | s-alko |  |  | 530 | 406 | 100% | name | 100 |  |  | N[89] |  | S -Alkoholit |  | Serum |  | Alcohols in Serum or Plasma |
| 2048 | s-enaseul |  |  | 1444 | 1367 | 100% | name | 100 |  |  | N[853] | POS 10%, NEG 89% |  |  | Serum |  | Extractable nuclear Ab [Presence] in Serum |
| 2049 | s-neulanpisto,altistunut |  |  | 598 | 379 | 100% | name | 100 |  |  | N[432] |  |  |  | Serum |  |  |
| 2050 | s-äit-seul |  |  | 7994 | 4516 | 100% | name | 100 |  |  | N[130] |  |  |  | Serum |  | Prenatal screening panel - Serum |
| 2051 | s-äitseul |  |  | 25593 | 16497 | 100% | name | 100 |  |  | N[5523] |  |  |  | Serum |  | Prenatal screening panel - Serum |
| 2052 | u-epilevy | e6/l | e6/l | 15950 | 8480 | 98% | name+unit+values | 0 | [0, 0.1, 0.3, 0.6, 1, 1.4, 2.5, 4.8, 11.6] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | A[771];H[1052] |  |  |  | Urine |  | Epithelial cells.squamous [#/volume] in Urine |
| 2053 | u-epipien | e6/l | e6/l | 17739 | 9134 | 99% | name+unit+values | 0 | [0.1, 0.2, 0.4, 0.6, 0.9, 1.1, 1.7, 2.7, 5.2] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | A[3247];H[3945] |  |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 2054 | u-epiteelisolu | e6/l | e6/l | 4732 | 2483 | 99% | name+unit+values | 0 | [0.3, 0.7, 1.2, 1.7, 2.5, 3.6, 5.6, 9.5, 18.8] | AF[0,10] AM[0,10] | A[774] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 2055 | u-epiteelisolut | e6/l | e6/l | 35320 | 13964 | 99% | name+unit+values | 0 | [0.3, 0.6, 1, 1.4, 2, 3, 4.7, 7.9, 16.1] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[17282];A[2542];H[2552] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 2056 | u-epiteelit | e6/l | e6/l | 4206 | 2401 | 99% | name+unit+values | 0.02 | [0.2, 0.4, 0.8, 1.2, 1.7, 2.5, 3.7, 6, 12.9] | AF[0,10] AM[0,10] | N[771];A[462] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 2057 | u-epitel |  | u/field | 1994 | 844 | 59% | name+unit+values | 43.78 | [0, 0, 0, 0, 1, 1, 1, 1, 2] | AF[0,4] AM[0,4] | N[1937];A[57] | ABOVE <1% |  |  | Urine |  | Epithelial cells [#/area] in Urine sediment by Microscopy light |
| 2058 | u-epitel | u/field | u/field | 1382 | 506 | 41% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 2] |  | N[1382] |  |  |  | Urine |  | Epithelial cells [#/area] in Urine sediment by Microscopy light |
| 2059 | u-epitla | e6/l | e6/l | 2612 | 1465 | 98% | name+unit+values | 0.04 | [0, 1, 1, 2, 3, 3, 5, 8, 14] | AF[,10] AM[,10] | A[393] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 2060 | u-huseula |  |  | 2599 | 1450 | 100% | name | 100 |  |  | N[993] |  |  |  | Urine |  | Drugs of abuse screen panel - Urine |
| 2061 | u-kemse-o |  |  | 535 | 289 | 100% | name | 100 |  |  |  | POS 14%, NEG 9% |  |  | Urine | Qualitative test (also semi-quantitative) | Urinalysis macro (dipstick) panel - Urine |
| 2062 | u-kemseu |  |  | 15299 | 4663 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 2063 | u-kemseup |  |  | 5481 | 4170 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 2064 | u-levyepiteelisolut | e6/l | e6/l | 13133 | 6844 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 4, 10] | AF[,10] AM[,10] MF[,10] MM[,10] | N[612];A[1292];H[34] |  |  |  | Urine |  | Epithelial cells.squamous [#/volume] in Urine |
| 2065 | u-levyepiteelisolut |  |  | 502 | 383 | 4% | name | 97.01 |  | AF[,10] | N[168];A[41] | ABOVE 8%, BELOW 7% |  |  | Urine |  | Epithelial cells.squamous in Urine |
| 2066 | u-menetel |  |  | 15742 | 4928 | 100% | name | 100 |  |  | N[894] |  |  |  | Urine |  |  |
| 2067 | u-pienetepiteelisolut | e6/l | e6/l | 13016 | 6734 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 2, 4] | AF[,10] AM[,10] MF[,10] MM[,10] | N[489];A[381];H[8] |  |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 2068 | u-pienetepiteelisolut |  |  | 509 | 395 | 4% | name | 98.04 |  |  | N[201] | POS 2%, BELOW 3% |  |  | Urine |  | Epithelial cells.non-squamous in Urine |
| 2069 | verenvalkosolut | e9/l | e9/l | 3682 | 868 | 100% | name+unit+values | 0 | [4.7, 5.5, 6.2, 6.7, 7.3, 7.9, 8.6, 9.7, 11.2] | AF[3.4,8.2] AM[3.4,8.2] | N[2321];L[53];H[1308] |  |  |  |  |  | Leukocytes [#/volume] in Blood |

