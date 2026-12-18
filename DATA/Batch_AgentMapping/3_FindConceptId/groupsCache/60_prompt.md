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
Here is group 60.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 11,270 |
| 3025271 | CD3-CD16+CD56+ (Natural killer) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 105,780 |
| 3027831 | CD3-CD16+CD56+ (Natural killer) cells/cells in Blood | LOINC | TRUE | % | 1.000 | 115,280 |
| 1091284 | Glucose [Moles/volume] in Interstitial fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3027018 | Heart rate | LOINC | TRUE |  | 1.000 | 821,913,490 |
| 3030939 | PL-12 Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 14,500 |
| 3030635 | PL-7 Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 14,560 |
| 40759812 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3010015 | Selenium [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3021253 | Trimethoprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 1.000 | 1,579,940 |
| 3014792 | Clue cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.957 | 12,060 |
| 42870305 | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.956 | 0 |
| 647478 | Clue cells [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.955 | 0 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 109,190 |
| 42870306 | Alkaline phosphatase.intestinal 3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.951 | 0 |
| 3032842 | CD3+CD16+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.951 | 13,460 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.948 | 27,120 |
| 3010350 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.945 | 29,030 |
| 3001076 | Trimethoprim [Susceptibility] | LOINC | TRUE |  | 0.941 | 84,950 |
| 3019055 | Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.938 | 0 |
| 3019082 | CD3+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.938 | 0 |
| 3039429 | Cortisol [Moles/volume] in Saliva (oral fluid) | LOINC | TRUE | nmol/L | 0.937 | 1,310 |
| 3010083 | CD3-CD16+CD56+ (Natural killer) cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.937 | 29,130 |
| 3039219 | CD3-CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.937 | 1,330 |
| 3031121 | CD3+CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.936 | 13,480 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.934 | 0 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 8,090 |
| 40759863 | PL-7 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.931 | 8,540 |
| 40759864 | PL-12 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.928 | 8,540 |
| 3034432 | CD3-CD16+CD56+ (Natural killer) cells/cells in Specimen | LOINC | TRUE | % | 0.925 | 29,100 |
| 3008109 | Cells [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.924 | 0 |
| 3001575 | CD3-CD16+CD56+ (Natural killer) cells/cells in Tissue | LOINC | TRUE | % | 0.923 | 0 |
| 40759894 | CD3-CD16+CD56+ (Natural killer) cells [#/volume] in Tissue | LOINC | TRUE | 10*6/L | 0.923 | 0 |
| 3018425 | Cells [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.921 | 0 |
| 1989265 | Glucose [Mass/volume] in Interstitial fluid | LOINC | TRUE | mg/L | 0.921 | 0 |
| 3015187 | Cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.920 | 12,520 |
| 3008066 | CD3-CD16+CD56+ (Natural killer) cells [#/volume] in Bone marrow | LOINC | TRUE | 10*6/L | 0.919 | 0 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.918 | 233,686,740 |
| 3003466 | CD3+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.918 | 18,590 |
| 40758220 | CD3-CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.918 | 2,240 |
| 3019652 | Selenium [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.918 | 47,590 |
| 3002842 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.915 | 1,190 |
| 3020358 | CD16+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.912 | 206,390 |
| 3003300 | CD3-CD16+CD56+ (Natural killer) cells/cells in Bone marrow | LOINC | TRUE | % | 0.911 | 1,120 |
| 40759840 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.910 | 0 |
| 21491252 | Selenium [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.909 | 0 |
| 3012302 | CD16C+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.905 | 1,380 |
| 3032916 | Mesothelial cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.905 | 1,700 |
| 43533618 | Ormetroprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.902 | 0 |
| 3047152 | Clue cells [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.901 | 85,900 |
| 3032928 | Mesothelial cells [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.901 | 2,590 |
| 3015455 | CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.899 | 206,110 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.898 | 0 |
| 46235531 | Other cells [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.895 | 0 |
| 645131 | SCL-70 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.892 | 16,160 |
| 40761570 | Nucleated cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.891 | 40,800 |
| 40766268 | SCL-70 extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.888 | 0 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.887 | 64,100 |
| 40766067 | SCL-70 extractable nuclear Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.887 | 0 |
| 46234827 | Other cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 0 |
| 46234830 | Other cells [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 3005792 | Cells identified in Body fluid | LOINC | TRUE |  | 0.882 | 9,390 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.881 | 0 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.881 | 17,390 |
| 647991 | PL-12 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.880 | 0 |
| 3031178 | Nonhematic cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 40766070 | SCL-70 extractable nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.877 | 0 |
| 42529058 | PL-7 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.877 | 0 |
| 646600 | SCL-70 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.877 | 0 |
| 1988274 | Cells Counted Total [#] in Bronchoalveolar lavage | LOINC | TRUE | 1 | 0.876 | 0 |
| 3005829 | Sulfonamide [Susceptibility] | LOINC | TRUE |  | 0.876 | 0 |
| 647596 | PL-7 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.875 | 0 |
| 3013635 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.875 | 336,720 |
| 1091223 | PL-12 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.U/L | 0.874 | 0 |
| 44787003 | Cortisone [Moles/volume] in Saliva (oral fluid) | LOINC | TRUE | nmol/L | 0.873 | 0 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.873 | 667,050 |
| 3031154 | Granulocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.871 | 40,790 |
| 3023487 | Leukocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.869 | 32,990 |
| 3032482 | Selenium [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.868 | 0 |
| 3012720 | Neutrophils [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.867 | 0 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.867 | 0 |
| 3031467 | Mononuclear cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 36303309 | Sulfathiazole [Susceptibility] | LOINC | TRUE |  | 0.860 | 0 |
| 3047173 | CD3+TCR cells/cells in Blood | LOINC | TRUE | % | 0.859 | 0 |
| 3016543 | Leukocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 0.858 | 149,180 |
| 3008896 | Cortisol [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.857 | 2,960 |
| 3018522 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.857 | 0 |
| 648169 | Glucose [Measurement] in Interstitial fluid | LOINC | FALSE |  | 0.857 | 0 |
| 3021855 | Mononuclear cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.856 | 4,680 |
| 3022533 | CD3 cells/cells in Blood | LOINC | TRUE | % | 0.856 | 793,800 |
| 3036481 | Cortisol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.856 | 59,840 |
| 3032343 | Mesothelial cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.855 | 0 |
| 3004560 | Lymphocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.855 | 108,590 |
| 1091206 | PL-7 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.U/L | 0.855 | 0 |
| 40771002 | Mesothelial cells [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.854 | 0 |
| 3040145 | Nucleated cells [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.853 | 28,940 |
| 3029856 | Leukocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.853 | 6,270 |
| 1989460 | Leukocytes [#/volume] in Bronchoalveolar lavage by Manual count | LOINC | TRUE | 10*9/L | 0.853 | 0 |
| 40771003 | Mesothelial cells [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.853 | 0 |
| 3035845 | Cortisol [Mass/volume] in Saliva (oral fluid) | LOINC | TRUE | ug/L | 0.852 | 26,230 |
| 3035211 | Cells Counted Total [#] in Peritoneal fluid | LOINC | TRUE | 1 | 0.852 | 11,100 |
| 3014037 | CD3+CD4+ (T4 helper) cells/cells in Blood | LOINC | TRUE | % | 0.850 | 1,379,560 |
| 21493682 | TCR alpha beta cells/Cells.CD3 in Blood | LOINC | TRUE | % | 0.850 | 0 |
| 3033463 | Neutrophils [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.850 | 59,040 |
| 44786796 | Mononuclear cells [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.849 | 0 |
| 37163369 | Cortisol molar concentration in saliva | SNOMED | TRUE |  | 0.849 | 0 |
| 1989222 | Leukocytes [#/volume] in Bronchoalveolar lavage by Automated count | LOINC | TRUE | 10*9/L | 0.848 | 0 |
| 3023199 | Leukocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.848 | 73,380 |
| 3027475 | Erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.846 | 91,870 |
| 3039627 | Selenium [Moles/volume] in Red Blood Cells | LOINC | TRUE | umol/L | 0.846 | 0 |
| 3032331 | Mesothelial cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 1091304 | Synovial lining cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 36304622 | Ormetoprim+Sulfadimethoxine [Susceptibility] | LOINC | TRUE |  | 0.845 | 0 |
| 36303396 | Sulfadimethoxine [Susceptibility] | LOINC | TRUE |  | 0.845 | 0 |
| 3010923 | Cortisol [Units/volume] in Saliva (oral fluid) | LOINC | TRUE |  | 0.844 | 0 |
| 3030872 | Granulocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.844 | 2,800 |
| 3016396 | Synovial cells [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.844 | 1,010 |
| 1989461 | Erythrocytes [#/volume] in Bronchoalveolar lavage by Manual count | LOINC | TRUE | 10*12/L | 0.842 | 0 |
| 3004206 | Cells Counted Total [#] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.841 | 215,500 |
| 3004229 | Colony count [#/volume] in Dialysis fluid | LOINC | TRUE | 10*3/L | 0.839 | 0 |
| 3030850 | Monocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.838 | 94,080 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.838 | 22,960 |
| 37155453 | Selenium molar concentration in serum | SNOMED | TRUE |  | 0.837 | 0 |
| 3032371 | CD3+TCR alpha beta+ cells/cells in Blood | LOINC | TRUE | % | 0.837 | 0 |
| 3032941 | Macrophages [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.837 | 1,640 |
| 3030823 | Cortisol [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.836 | 0 |
| 3035191 | Cells Counted Total [#] in Pleural fluid | LOINC | TRUE | 1 | 0.836 | 8,540 |
| 3030845 | Lymphocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.835 | 3,820 |
| 1988099 | Erythrocytes [#/volume] in Bronchoalveolar lavage by Automated count | LOINC | TRUE | 10*12/L | 0.834 | 0 |
| 3036391 | Cells Counted Total [#] in Synovial fluid | LOINC | TRUE | 1 | 0.833 | 15,210 |
| 3021538 | Neutrophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.833 | 4,140 |
| 3040573 | Erythrocytes [#/volume] in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | 10*6/L | 0.833 | 22,960 |
| 1091681 | Glucose [Moles/volume] in Reporting Period mean Interstitial fluid by calculation | LOINC | TRUE | mmol/L | 0.832 | 0 |
| 3025123 | LW Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.832 | 0 |
| 43054874 | Cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.832 | 17,590 |
| 37174432 | Clue cells in high vaginal swab microscopy qualitative result | SNOMED | TRUE |  | 0.831 | 0 |
| 3000541 | Mononuclear cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.831 | 6,570 |
| 4301868 | Pulse rate | SNOMED | TRUE |  | 0.830 | 402,059,520 |
| 40761745 | Cortisol [Moles/volume] in Saliva (oral fluid) --12 PM specimen | LOINC | TRUE | nmol/L | 0.830 | 0 |
| 1988885 | PL-12 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 1,560 |
| 44816705 | Nucleated cells [#/volume] in Dialysis fluid by Manual count | LOINC | TRUE | 10*6/L | 0.828 | 0 |
| 1761382 | Granulocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.828 | 0 |
| 3041071 | Nucleated cells [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.827 | 0 |
| 21493866 | Erythrocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*12/L | 0.827 | 0 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.827 | 139,050 |
| 1259598 | Other cells/Leukocytes in Bronchoalveolar lavage by Manual count | LOINC | TRUE | % | 0.827 | 0 |
| 3040232 | Cortisol [Mass/volume] in Saliva (oral fluid) --baseline | LOINC | TRUE | ug/L | 0.827 | 11,250 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.826 | 211,150 |
| 3038646 | Erythrocytes [#/volume] in Dialysis fluid by Manual count | LOINC | TRUE | 10*12/L | 0.826 | 1,640 |
| 3031142 | Granulocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.825 | 6,450 |
| 3039497 | Nucleated cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.824 | 6,030 |
| 1092021 | Bacteria [#/volume] in Bronchoalveolar lavage by Culture | LOINC | TRUE | 10*9/L | 0.822 | 0 |
| 3011306 | Selenium [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.822 | 10,440 |
| 44786797 | Granulocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.821 | 0 |
| 4133662 | Peritoneal dialysis fluid cell count | SNOMED | TRUE |  | 0.821 | 0 |
| 3051232 | Leukocytes [#/volume] in Dialysis fluid | LOINC | TRUE | 10*9/L | 0.821 | 0 |
| 1175426 | CD3 cells/Lymphocytes in Blood | LOINC | TRUE | % | 0.820 | 0 |
| 3016608 | B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 1761320 | CD3+CD4+ (T4 helper) cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.818 | 0 |
| 3037816 | CD4+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.817 | 33,660 |
| 1469591 | Tubular cells [#/volume] in Urine sediment | LOINC | TRUE | /uL | 0.817 | 0 |
| 40760950 | Erythrocytes [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*12/L | 0.817 | 0 |
| 37151686 | Selenium molar concentration in plasma | SNOMED | TRUE |  | 0.816 | 0 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.816 | 2,559,630 |
| 3020044 | Glucose [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 0.815 | 7,120 |
| 3040806 | Glucose [Moles/volume] in Nonbiological fluid | LOINC | TRUE | mmol/L | 0.815 | 0 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.814 | 11,540 |
| 3035854 | CD4+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.813 | 2,340 |
| 3016597 | I Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.810 | 0 |
| 36306113 | CD3-CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.810 | 0 |
| 1469835 | Neutrophils/cells in Bronchoalveolar lavage | LOINC | TRUE | % | 0.810 | 0 |
| 3010094 | CD79a cells/cells in Blood | LOINC | TRUE | % | 0.808 | 0 |
| 3010635 | CD79b cells/cells in Blood | LOINC | TRUE | % | 0.805 | 2,200 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.804 | 3,902,940 |
| 3016228 | CD19 cells/cells in Blood | LOINC | TRUE | % | 0.804 | 204,270 |
| 3018718 | Plasma cells/Leukocytes in Blood | LOINC | TRUE | % | 0.803 | 5,924,140 |
| 40765013 | CD79 cells/cells in Blood | LOINC | TRUE | % | 0.802 | 0 |
| 3023044 | Glucose [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.801 | 0 |
| 3022878 | CD20 cells/cells in Blood | LOINC | TRUE | % | 0.801 | 37,980 |
| 1469804 | Lymphocytes/cells in Bronchoalveolar lavage | LOINC | TRUE | % | 0.798 | 0 |
| 3022036 | Colony count [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.798 | 131,340 |
| 3001560 | Silver [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.797 | 0 |
| 3035138 | Selenium [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.794 | 0 |
| 40481601 | Resting heart rate | SNOMED | TRUE |  | 0.792 | 0 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.790 | 0 |
| 3045918 | Clue cells [#/area] in Vaginal fluid by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.784 | 18,510 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.783 | 221,540 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.783 | 280,827,340 |
| 36303804 | IgM cells/Cells.CD19 in Blood | LOINC | TRUE | % | 0.782 | 0 |
| 40770957 | Leukocytes [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.782 | 0 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.782 | 0 |
| 3036773 | Calcium [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.782 | 0 |
| 1175129 | BAFF-R cells/Cells.CD19 in Blood | LOINC | TRUE | % | 0.780 | 0 |
| 40760956 | Leukocytes [#/volume] in Dialysis fluid by Manual count | LOINC | TRUE | 10*9/L | 0.778 | 0 |
| 3036429 | Epithelial cells/cells in Body fluid | LOINC | TRUE | % | 0.771 | 8,610 |
| 46235833 | Other cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.771 | 4,090 |
| 4178181 | Heart rate response | SNOMED | TRUE |  | 0.769 | 0 |
| 3013901 | Heart rate 1 hour | LOINC | TRUE |  | 0.755 | 0 |
| 3040891 | Heart rate --resting | LOINC | TRUE |  | 0.754 | 0 |
| 37398307 | Sample microscopy - clue cells | SNOMED | TRUE |  | 0.747 | 13,860 |
| 3000996 | Heart rate method | LOINC | TRUE |  | 0.746 | 0 |
| 36303790 | Epithelial cells [Presence] in Urine | LOINC | TRUE |  | 0.745 | 34,860 |
| 3011241 | Epithelial cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.742 | 3,590 |
| 40761539 | Cells [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.740 | 0 |
| 3022318 | Heart rate rhythm | LOINC | TRUE |  | 0.734 | 2,673,820 |
| 3015006 | Heart rate 10 hour | LOINC | TRUE |  | 0.732 | 0 |
| 4042254 | Urine microscopy for cells | SNOMED | TRUE |  | 0.728 | 14,560 |
| 1092033 | Epithelial cells [Presence] in Urine sediment | LOINC | TRUE |  | 0.728 | 0 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.726 | 0 |
| 3966397 | Mean heart rate | LOINC | TRUE |  | 0.726 | 0 |
| 40761572 | Other cells [#] in Body fluid by Manual count | LOINC | TRUE | 1 | 0.716 | 34,080 |
| 647537 | Epithelial cells [Measurement] in Urine sediment | LOINC | FALSE |  | 0.712 | 0 |
| 40761557 | Bladder cells [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.710 | 0 |
| 40760533 | CD34 cells/cells in Body fluid | LOINC | TRUE | % | 0.708 | 15,050 |
| 3031011 | CD61 cells/cells in Body fluid | LOINC | TRUE | % | 0.707 | 0 |
| 40762128 | CD54 cells/cells in Body fluid | LOINC | TRUE | % | 0.707 | 0 |
| 4014489 | Cell count, urine | SNOMED | TRUE |  | 0.706 | 0 |
| 3029687 | CD42 cells/cells in Body fluid | LOINC | TRUE | % | 0.706 | 0 |
| 1092089 | Epithelial cells.squamous [Presence] in Urine | LOINC | TRUE |  | 0.705 | 0 |
| 3029735 | Chlamydia sp Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.699 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.693 | 15,520 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.693 | 14,770 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2789 | -pl-12 |  |  | 867 | 759 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | PL-12 Ab [Presence] in Serum |
| 2790 | -pl-7 |  |  | 867 | 759 | 100% | name | 100 |  |  | A[20] | POS 3%, NEG 97% |  |  |  |  | PL-7 Ab [Presence] in Serum |
| 2791 | -solut |  |  | 843 | 722 | 100% | name | 100 |  |  | N[371] |  |  |  |  |  | Cells in Body fluid |
| 2792 | as-solut | e6/l | e6/l | 797 | 340 | 23% | name+unit+values | 0.5 | [64, 94, 127, 160, 204, 283, 410, 596, 1350] |  |  |  | As-Solut |  | Ascitic fluid |  | Cells [#/volume] in Peritoneal fluid |
| 2793 | as-solut |  |  | 2711 | 1406 | 77% | name | 99.19 |  |  | N[649] | ABOVE <1% | As-Solut |  | Ascitic fluid |  | Cells [#/volume] in Peritoneal fluid |
| 2794 | b-nk | e6/l | e6/l | 6324 | 2178 | 67% | name+unit+values | 0 | [59, 99, 134, 167, 202, 243, 293, 363, 504] | AF[90,590] AM[90,590] MM[84,724] | N[737];A[1475];L[26] |  | B -NK-solut |  | Blood |  | CD3-CD16+CD56+ (Natural killer) cells [#/volume] in Blood |
| 2795 | b-nk | e9/l | e9/l | 2764 | 1217 | 29% | name+unit+values | 0 | [0.05, 0.08, 0.11, 0.14, 0.18, 0.22, 0.27, 0.34, 0.46] |  | N[806];A[216];L[99];H[12] |  | B -NK-solut |  | Blood |  | CD3-CD16+CD56+ (Natural killer) cells [#/volume] in Blood |
| 2796 | b-solujenosuus | % | % | 1037 | 471 | 100% | name+unit+values | 0 | [0, 0, 0, 2, 5, 9, 12, 16, 25] |  | N[339];A[668] |  |  |  | Blood |  | B cells/100 cells in Blood |
| 2797 | bl-solut | e6/l | e6/l | 820 | 716 | 89% | name+unit+values | 0.49 | [92, 142, 193, 250, 303, 374, 480, 621, 917] |  |  |  |  | Solut | Bronchoalveolar lavage |  | Cells [#/volume] in Bronchoalveolar lavage |
| 2798 | c-solubl |  |  | 1121 | 867 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2799 | di-solut |  |  | 540 | 48 | 100% | name | 100 |  |  | A[375] |  | Di-Solut |  | Dialysis fluid |  | Cells [#/volume] in Dialysis fluid |
| 2800 | fl-clue-o |  |  | 816 | 640 | 100% | name | 100 |  |  | N[202];A[114] | POS 22%, NEG 74% | Fl-Clue-solut (kval) |  | Vaginal discharge | Qualitative test (also semi-quantitative) | Clue cells [Presence] in Vaginal fluid |
| 2801 | li-solut |  |  | 15348 | 10662 | 100% | name | 100 |  |  | N[2442] |  | Li-Solut |  | Cerebrospinal fluid |  | Cells [#/volume] in Cerebral spinal fluid |
| 2802 | ly-nk | % | % | 4021 | 1860 | 94% | name+unit+values | 0 | [4, 6, 8, 9, 11, 14, 17, 21, 29] | AF[5,26] AM[5,26] MM[5,26] | N[779];A[603];L[88];H[52] |  |  | NK-solut | Lymphocyte |  | CD3-CD16+CD56+ (Natural killer) cells/100 cells in Blood |
| 2803 | p-se | umol/l | umol/l | 1210 | 608 | 95% | name+unit+values | 0.08 | [0.92, 1.06, 1.16, 1.24, 1.31, 1.38, 1.46, 1.55, 1.7] | AF[0.64,1.52] AM[0.64,1.52] | N[293];A[198];H[219] |  | P -Seleeni |  | Plasma |  | Selenium [Moles/volume] in Serum or Plasma |
| 2804 | pd-solut | e6/l | e6/l | 987 | 99 | 66% | name+unit+values | 2.03 | [14, 27, 51, 80, 132, 216, 439, 950, 2905] |  |  |  | Pd-Solut |  | Peritoneal dialysis fluid |  | Cells [#/volume] in Peritoneal dialysis fluid |
| 2805 | pd-solut |  |  | 514 | 105 | 34% | name | 100 |  |  | N[14] | ABOVE 7%, BELOW 2% | Pd-Solut |  | Peritoneal dialysis fluid |  | Cells [#/volume] in Peritoneal dialysis fluid |
| 2806 | pf-solut | e6/l | e6/l | 1222 | 825 | 16% | name+unit+values | 1.72 | [125, 240, 362, 505, 679, 941, 1304, 2015, 3701] |  |  |  | Pf-Solut |  | Pleural fluid |  | Cells [#/volume] in Pleural fluid |
| 2807 | pf-solut |  |  | 6567 | 4482 | 84% | name | 99.86 |  |  | N[1736] | ABOVE <1% | Pf-Solut |  | Pleural fluid |  | Cells [#/volume] in Pleural fluid |
| 2808 | pt-pol-as |  |  | 1168 | 1120 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2809 | pt-pol-eil |  |  | 1312 | 1235 | 100% | name | 100 |  |  | N[258] |  |  |  | Patient |  |  |
| 2810 | pulssi | form | form | 1324 | 1181 | 86% | name+unit+values | 0 | [56, 60, 63, 66, 69, 73, 76, 81, 88] |  |  |  |  |  |  |  | Heart rate |
| 2811 | pvlisäm |  |  | 1267 | 500 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2812 | s-pl12-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | NEG 99% |  |  | Serum | Qualitative test (also semi-quantitative) | PL-12 Ab [Presence] in Serum |
| 2813 | s-scl-t |  |  | 836 | 716 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Scl-70 extractable nuclear Ab in Serum |
| 2814 | s-scl70bl |  |  | 4586 | 3903 | 100% | name | 100 |  |  | N[2000];A[8] | POS <1%, NEG 99% |  |  | Serum |  | Scl-70 extractable nuclear Ab [Presence] in Serum by Immunoblot |
| 2815 | sa-korsol | nmol/l | nmol/l | 3322 | 2075 | 80% | name+unit+values | 0.72 | [0.5, 0.7, 0.9, 1.1, 1.5, 2, 2.8, 4.4, 8.6] | AF[,3] AM[,3] MF[,3] MM[,3] | N[464];A[690];H[211] |  | Sa-Syljen kortisoli |  | Saliva |  | Cortisol [Moles/volume] in Saliva |
| 2816 | sa-korsol |  |  | 778 | 614 | 19% | name+values | 82.65 | [0.5, 0.7, 0.8, 1, 1.2, 1.5, 2, 2.9, 5.6] | AF[,3] AM[,3] MM[,3] | N[150];A[63] | BELOW 44% | Sa-Syljen kortisoli |  | Saliva |  | Cortisol [Moles/volume] in Saliva |
| 2817 | scl-70-ib |  |  | 538 | 498 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Scl-70 extractable nuclear Ab [Presence] in Serum by Immunoblot |
| 2818 | sensori | mmol/l | mmol/l | 1257 | 501 | 28% | name+unit+values | 0.08 | [5.6, 6.7, 7.4, 8.3, 8.9, 9.8, 10.7, 11.9, 13.9] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Interstitial fluid |
| 2819 | sensori |  |  | 3215 | 2140 | 72% | name | 99.07 |  |  |  |  |  |  |  |  | Glucose [Moles/volume] in Interstitial fluid |
| 2820 | sul-trim |  |  | 600 | 290 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trimethoprim+Sulfamethoxazole [Susceptibility] |
| 2821 | suolis-is | u/l | u/l | 630 | 570 | 56% | name+unit+values | 0 | [2, 3, 4, 6, 8, 10, 13, 19, 29] | AF[,12] AM[,12] | A[217] |  |  |  |  | Isoenzymes | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 2822 | sy-solut | e6/l | e6/l | 4444 | 2579 | 26% | name+unit+values | 1.01 | [100, 200, 373, 804, 2288, 4620, 8371, 15420, 31020] | AF[0,200] AM[0,200] | N[154];A[1419];H[253] |  | Sy-Solut |  | Synovial fluid |  | Cells [#/volume] in Synovial fluid |
| 2823 | sy-solut |  |  | 12462 | 8582 | 74% | name+values | 96.31 | [90, 155, 276, 459, 1280, 2920, 5260, 9184, 18340] | AF[0,200] AM[0,200] | N[3039];A[114];H[45] |  | Sy-Solut |  | Synovial fluid |  | Cells [#/volume] in Synovial fluid |
| 2824 | t-solujenosuus | % | % | 1037 | 471 | 100% | name+unit+values | 0 | [47, 56, 65, 70, 75, 80, 83, 87, 92] |  | N[439];A[546] |  |  |  | Thrombocyte |  | T cells/100 cells in Blood |
| 2825 | u-solu |  |  | 2077 | 1198 | 100% | name | 100 |  |  | N[753] |  |  |  | Urine |  | Cells in Urine |
| 2826 | u-solu. |  |  | 88090 | 24030 | 100% | name | 99.97 |  |  | N[127] |  |  |  | Urine |  | Cells in Urine |
| 2827 | u-solut |  |  | 603516 | 167215 | 100% | name | 99.98 |  | AM[0,15.1] | N[119353];A[355] | POS <1%, NEG <1%, BELOW <1% | U -Solut |  | Urine |  | Cells [#/volume] in Urine |
| 2828 | u-solutla |  |  | 7471 | 2878 | 100% | name | 100 |  |  |  | NEG <1% |  |  | Urine |  | Cells in Urine |

