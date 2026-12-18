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
Here is group 1017.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 10,020 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 246,772,240 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 3010838 | Calcium [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 18,770 |
| 3018133 | Calcium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 17,260 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 6,801,420 |
| 3048689 | Calprotectin [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 1.000 | 327,940 |
| 3007015 | Cashew nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 189,160 |
| 3012932 | Hazelnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 174,410 |
| 3022551 | Methylenedioxymethamphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 157,010 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 1.000 | 15,315,560 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 589,080 |
| 3014064 | Pregnancy associated plasma protein A [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 77,850 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 2,477,530 |
| 3009466 | Valproate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 22,610 |
| 3015916 | Alpha-1-Fetoprotein [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 103,590 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,018,420 |
| 3011897 | Casein IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 41,530 |
| 3026610 | Fish IgE Ab [Units/volume] in Serum | LOINC | TRUE |  | 1.000 | 6,420 |
| 3002190 | Sodium [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 46235831 | Pregnancy associated plasma protein A [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.977 | 35,050 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 0.963 | 0 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.962 | 7,420 |
| 3009630 | Calcium [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.958 | 0 |
| 3000978 | Cashew nut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 0 |
| 3010054 | Hazelnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.954 | 18,760 |
| 647643 | Cashew nut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.954 | 0 |
| 42529189 | Alpha-1-Fetoprotein [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.953 | 0 |
| 3025355 | Hazelnut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 0 |
| 645361 | Hazelnut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.950 | 0 |
| 3005272 | Casein IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 0 |
| 42529010 | Calprotectin [Mass/volume] in Stool | LOINC | TRUE | mg/L | 0.949 | 11,860 |
| 3017242 | Casein IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.944 | 0 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.944 | 0 |
| 3036271 | Casein IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 3038911 | Alpha-1-fetoprotein.tumor marker [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.939 | 61,060 |
| 3016201 | Valproate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.938 | 2,305,500 |
| 3041568 | Calcium [Moles/time] in 12 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.937 | 0 |
| 40763812 | Methylenedioxyethylamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.934 | 338,020 |
| 3027505 | Alpha-1-Fetoprotein [Units/volume] in Amniotic fluid | LOINC | TRUE | 10*3.[iU]/L | 0.932 | 0 |
| 3040086 | Sodium [Moles/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mmol/L | 0.930 | 0 |
| 3007771 | Amphetamines [Presence] in Specimen | LOINC | TRUE |  | 0.930 | 51,190 |
| 3041060 | Methylenedioxymethamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 25,560 |
| 3009306 | Alpha-1-Fetoprotein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.928 | 2,558,300 |
| 1175777 | Alpha-1-Fetoprotein Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3029115 | Methylenedioxyamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.926 | 49,500 |
| 44807245 | Pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.925 | 0 |
| 36304805 | Adalimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3052099 | Cashew nut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.923 | 0 |
| 3022915 | Valproate Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.923 | 0 |
| 3043524 | Pregnancy associated plasma protein A multiple of the median [Percentile] | LOINC | TRUE |  | 0.923 | 0 |
| 3010796 | Potassium [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.922 | 40,000 |
| 3045958 | Alpha-1-Fetoprotein [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 0 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.920 | 35,200 |
| 3014485 | Sodium [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.919 | 184,850 |
| 40765841 | Cashew nut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.918 | 1,260 |
| 647626 | Cashew nut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.917 | 0 |
| 3020874 | Milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.916 | 229,430 |
| 3021607 | Alpha-1-Fetoprotein [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.916 | 0 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 647057 | Hazelnut Pollen IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.916 | 0 |
| 36304052 | Adalimumab Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 0 |
| 3007687 | Calcium [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.915 | 420,040 |
| 3039921 | Calcium [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.914 | 0 |
| 42869590 | Oxygen/Gas total [Pure volume fraction] Inhaled gas | LOINC | TRUE |  | 0.914 | 12,950,830 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3039998 | Platelet aggregation arachidonate induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.913 | 28,290 |
| 3041451 | Hazelnut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.912 | 0 |
| 40759329 | Cashew nut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.912 | 0 |
| 3040757 | Calcium [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3020993 | Methylenedioxymethamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.912 | 113,380 |
| 37170000 | Paraprotein mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.912 | 0 |
| 3023022 | Amphetaminil [Presence] in Urine | LOINC | TRUE |  | 0.911 | 0 |
| 3002148 | Methylenedioxymethamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.911 | 113,560 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3038807 | Methylenedioxymethamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.910 | 7,380 |
| 40765812 | Hazelnut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.910 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 44807246 | Plasma pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.908 | 0 |
| 3041293 | ARIPiprazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.908 | 0 |
| 1617495 | Sodium [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | mmol/L | 0.907 | 0 |
| 645377 | Casein IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.906 | 0 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 648629 | Hazelnut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.905 | 0 |
| 3006906 | Calcium [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.904 | 385,861,400 |
| 1617524 | Alpha-1-Fetoprotein [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 40760495 | Sodium [Moles/volume] in 2 hour Urine | LOINC | TRUE | mmol/L | 0.904 | 0 |
| 3001488 | Cow milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 280,480 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 1,440,160 |
| 42529191 | Alpha-1-Fetoprotein [Units/volume] in Amniotic fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 0 |
| 1617227 | Adalimumab [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.903 | 0 |
| 1091801 | Beta-Amyloid 1-42 and 1-40 panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.902 | 0 |
| 3013120 | Amphetamines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.901 | 44,050 |
| 36304010 | Dehydroaripiprazole [Mass/volume] in Serum or Plasma by Confirmatory method | LOINC | TRUE | ug/L | 0.900 | 0 |
| 1617300 | Sodium [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | mmol/L | 0.900 | 0 |
| 40764002 | Casein IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 3014389 | HTLV I+II Ab [Presence] in Serum | LOINC | TRUE |  | 0.899 | 25,420 |
| 40760469 | Potassium [Moles/volume] in 12 hour Urine | LOINC | TRUE | mmol/L | 0.898 | 0 |
| 40757478 | Albumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.898 | 613,550 |
| 44807247 | Serum pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.898 | 0 |
| 40768453 | Hazelnut native (nCor a) 9 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 13,850 |
| 40760493 | Potassium [Moles/volume] in 2 hour Urine | LOINC | TRUE | mmol/L | 0.897 | 0 |
| 40759404 | Hazelnut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.896 | 0 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 1616723 | Sodium [Moles/volume] in Dialysis fluid --4 hour specimen | LOINC | TRUE | mmol/L | 0.895 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 40760484 | Sodium [Moles/volume] in 12 hour Urine | LOINC | TRUE | mmol/L | 0.895 | 0 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.895 | 634,720 |
| 37170763 | Cashew nut specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.894 | 0 |
| 3006363 | Amphetamines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.894 | 633,900 |
| 3023596 | Amphetamines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.894 | 8,191,070 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 3006661 | Calcium [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.893 | 227,120 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 3042234 | Platelet aggregation ADP induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.893 | 6,530 |
| 44816583 | Sodium [Moles/volume] in 4 hour Urine | LOINC | TRUE | mmol/L | 0.893 | 0 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.893 | 0 |
| 645265 | Methylenedioxymethamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 3035048 | Amphetamines [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.889 | 0 |
| 3038357 | Casein IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.889 | 12,210 |
| 3002000 | Albumin [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.889 | 20,960 |
| 3034249 | Sodium [Moles/volume] in Urine collected for unspecified duration | LOINC | TRUE | mmol/L | 0.888 | 11,710 |
| 646542 | Albumin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 3006459 | Amphetamines [Presence] in Stool | LOINC | TRUE |  | 0.887 | 3,250 |
| 40759328 | Casein IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.886 | 1,140 |
| 3017730 | Calcium [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.886 | 117,290 |
| 40767662 | Cashew nut recombinant (rAna o) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 0 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 3005162 | Calcium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 5,232,020 |
| 3019808 | Fish Feed IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 0 |
| 42528717 | Cashew nut recombinant (rAna o) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.884 | 9,050 |
| 3004280 | Aldosterone [Moles/volume] in Serum or Plasma --supine | LOINC | TRUE | pmol/L | 0.883 | 0 |
| 3022620 | Valproate [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.883 | 0 |
| 40758853 | Apolipoprotein A-I and A-II and B and C panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.883 | 1,360 |
| 42869545 | Calcium [Moles/volume] in Urine collected for unspecified duration | LOINC | TRUE | mmol/L | 0.882 | 0 |
| 1260115 | Albumin [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | g/L | 0.882 | 0 |
| 40758046 | Angler IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 0 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3009795 | Cola IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.880 | 0 |
| 3003171 | Aldosterone [Moles/volume] in Serum or Plasma --upright | LOINC | TRUE | pmol/L | 0.880 | 0 |
| 21491244 | Platelet aggregation adenosine diphosphate+prostaglandin E1 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 0 |
| 40763813 | Methylenedioxyethylamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.880 | 5,550 |
| 3004741 | Calcium [Moles/time] in 2 hour Urine --12 hours fasting | LOINC | TRUE | mmol/(24.h) | 0.879 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.878 | 410,617,930 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 3001788 | Aldosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.877 | 3,460 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 36305571 | Albumin goal [Mass/volume] Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3034280 | Potassium [Moles/volume] in Urine collected for unspecified duration | LOINC | TRUE | mmol/L | 0.877 | 137,270 |
| 3000876 | Codfish IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.876 | 373,340 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 40762905 | Methylenedioxyethylamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.874 | 9,980 |
| 3014372 | Whitefish IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 3,230 |
| 3017848 | HTLV I+II Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.872 | 36,020 |
| 37021379 | Sodium [Molar amount] in 24 hour Dialysis fluid | LOINC | TRUE | mmol | 0.871 | 0 |
| 3021600 | Valproate Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.870 | 38,110 |
| 3013806 | Calcium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.870 | 30,270 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.869 | 1,860,420 |
| 37166968 | Adalimumab mass concentration in serum | SNOMED | TRUE |  | 0.869 | 0 |
| 3009859 | Flounder IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.869 | 14,210 |
| 3007310 | Grayfish IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.869 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3035846 | HTLV I+II IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 0 |
| 37164053 | Calcium molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.868 | 0 |
| 3024218 | Fig IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.868 | 0 |
| 37311267 | Weight loss | SNOMED | TRUE |  | 0.868 | 20,206,620 |
| 3008534 | Eel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 0 |
| 3043948 | Calcium [Moles/volume] in Serum or Plasma --pre XXX challenge | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 3015830 | HTLV II Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 0 |
| 3008200 | HTLV I+II Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.865 | 8,310 |
| 3005546 | HTLV I Ab [Presence] in Serum | LOINC | TRUE |  | 0.864 | 3,580 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3027626 | Tilapia IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.862 | 3,820 |
| 3043197 | HTLV I+II p26 Ab [Presence] in Serum | LOINC | TRUE |  | 0.861 | 0 |
| 3025313 | Albumin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.861 | 529,700 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3017170 | Calcium [Mass/time] in 12 hour Urine | LOINC | TRUE | mg/(24.h) | 0.860 | 0 |
| 36659714 | Sodium [Moles/volume] in Urine from Fetus | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 37169715 | Paraprotein mass concentration in urine | SNOMED | TRUE |  | 0.859 | 0 |
| 40763956 | Albumin [Mass/volume] in Serum or Plasma from Fetus | LOINC | TRUE | g/L | 0.859 | 5,520 |
| 37168985 | Sodium molar concentration in haemodialysis fluid | SNOMED | TRUE |  | 0.858 | 0 |
| 37169939 | Calprotectin mass content in faeces | SNOMED | TRUE |  | 0.858 | 0 |
| 3039613 | Potassium [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.858 | 0 |
| 3032543 | Calcium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.857 | 0 |
| 3004064 | Calcium [Moles/volume] corrected for total protein in Serum or Plasma | LOINC | TRUE | mmol/L | 0.857 | 439,500 |
| 40758600 | Aldosterone [Moles/volume] in Serum or Plasma --1 hour post dose corticotropin | LOINC | TRUE | pmol/L | 0.855 | 0 |
| 3020059 | Calcium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.855 | 2,606,180 |
| 3035717 | Potassium [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.855 | 0 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.854 | 34,440 |
| 3041697 | Sodium [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.854 | 0 |
| 3044139 | HTLV I+II rgp21 Ab [Presence] in Serum | LOINC | TRUE |  | 0.853 | 0 |
| 36203839 | Methicillin resistance mecA+mecC genes [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.853 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 3047089 | HTLV I+II p24 Ab [Presence] in Serum | LOINC | TRUE |  | 0.853 | 0 |
| 3046923 | HTLV I+II gp46 Ab [Presence] in Serum | LOINC | TRUE |  | 0.853 | 0 |
| 43533702 | Valproate [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.853 | 0 |
| 37173297 | Pregnancy associated plasma protein A molar concentration in serum | SNOMED | TRUE |  | 0.850 | 0 |
| 46235542 | Methicillin susceptible Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.850 | 63,560 |
| 3016330 | Potassium [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.850 | 168,220 |
| 40759128 | Platelet aggregation arachidonate induced in Blood --500 umol/L | LOINC | TRUE |  | 0.850 | 0 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.849 | 5,770 |
| 36660348 | Potassium [Moles/volume] in Urine from Fetus | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 3033966 | Methicillin resistant Staphylococcus aureus (MRSA) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.846 | 13,208,120 |
| 37172794 | PAPP-A (pregnancy-associated plasma protein A) multiple of median in plasma | SNOMED | TRUE |  | 0.845 | 0 |
| 649422 | Adalimumab Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.845 | 0 |
| 3029851 | Aldosterone [Moles/volume] in Serum or Plasma --pre 250 ug corticotropin IM | LOINC | TRUE | pmol/L | 0.845 | 0 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3028997 | Aldosterone [Moles/volume] in Serum or Plasma --1 hour post 250 ug corticotropin IM | LOINC | TRUE | pmol/L | 0.844 | 0 |
| 3021584 | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.844 | 14,170 |
| 3051741 | Pregnancy associated plasma protein A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.843 | 77,660 |
| 46284058 | ELF (Enhanced Liver Fibrosis) score | SNOMED | TRUE |  | 0.842 | 0 |
| 3050758 | Platelet aggregation arachidonate induced [Units/volume] in Platelet rich plasma | LOINC | TRUE | [arb'U] | 0.841 | 32,370 |
| 3017058 | Calcium [Moles/volume] in Stool | LOINC | TRUE | mmol/L | 0.841 | 0 |
| 3032983 | Aldosterone [Moles/volume] in Serum or Plasma --30 minutes post 250 ug corticotropin IM | LOINC | TRUE | pmol/L | 0.841 | 0 |
| 3021959 | Cocoa IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.841 | 67,770 |
| 3000831 | Aldosterone [Mass/volume] in Serum or Plasma --upright | LOINC | TRUE | ng/L | 0.840 | 5,470 |
| 43534061 | Staphylococcus aureus methicillin resistance SCCmec [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.837 | 51,210 |
| 3045783 | Sodium and Potassium panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 3033042 | Sodium [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.837 | 0 |
| 44816822 | ARIPiprazole [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.837 | 0 |
| 42868507 | Staphylococcus haemolyticus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.837 | 0 |
| 1175645 | Adalimumab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.836 | 2,360 |
| 3052944 | ARIPiprazole [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.836 | 0 |
| 3040452 | Calcium [Moles/volume] in Serum or Plasma --15 minutes pre XXX challenge | LOINC | TRUE | mmol/L | 0.836 | 0 |
| 3034655 | Protein.monoclonal [Mass/time] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/(24.h) | 0.835 | 59,860 |
| 3040111 | Calcium [Moles/volume] in Serum or Plasma --45 minutes pre XXX challenge | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.833 | 125,016,930 |
| 36305723 | Liver fibrosis score in Serum or Plasma by Calculated by ELF | LOINC | TRUE | 1 | 0.833 | 3,910 |
| 3039576 | Calcium [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | mg/L | 0.832 | 0 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.832 | 14,130 |
| 37020591 | Staphylococcus aureus DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.832 | 1,280 |
| 3009090 | Calcium [Moles/volume] in Urine --2nd specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.831 | 0 |
| 3041906 | Calcium [Moles/volume] in Serum or Plasma --12 hours post XXX challenge | LOINC | TRUE | mmol/L | 0.831 | 0 |
| 3030162 | Aldosterone [Moles/volume] in Serum or Plasma --pre or post XXX challenge | LOINC | TRUE | pmol/L | 0.831 | 0 |
| 3038240 | Calcium [Moles/volume] in Serum or Plasma --2 hours post XXX challenge | LOINC | TRUE | mmol/L | 0.831 | 0 |
| 3005294 | Aldosterone [Mass/volume] in Serum or Plasma --supine | LOINC | TRUE | ng/L | 0.830 | 2,930 |
| 1175793 | Methicillin resistant Staphylococcus aureus (MRSA) DNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.829 | 28,090 |
| 3011337 | Aldosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.828 | 319,330 |
| 1761539 | Cariprazine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.827 | 0 |
| 3048603 | Platelet aggregation ADP induced [Units/volume] in Platelet rich plasma | LOINC | TRUE | [arb'U] | 0.827 | 33,770 |
| 648899 | Cola nut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.826 | 0 |
| 1616462 | Apolipoprotein E and beta amyloid Alzheimer's risk panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.826 | 0 |
| 21491453 | ARIPiprazole [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.824 | 0 |
| 37172550 | Valproate mass concentration in serum | SNOMED | TRUE |  | 0.824 | 0 |
| 3036428 | Adenosine deaminase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.823 | 19,740 |
| 3016585 | Aldosterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.822 | 8,420 |
| 3007315 | Brazil Nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.821 | 73,550 |
| 42868505 | Staphylococcus sp.coagulase negative DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.820 | 0 |
| 3965143 | Calprotectin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.819 | 0 |
| 40759134 | Platelet aggregation arachidonate induced ATP secretion in Blood --500 umol/L | LOINC | TRUE |  | 0.818 | 0 |
| 40764165 | Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.818 | 28,060 |
| 3018279 | Valproate.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.817 | 63,240 |
| 36203568 | Staphylococcus aureus DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.817 | 8,740 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.817 | 0 |
| 4135426 | 24 hour urine paraprotein output | SNOMED | TRUE |  | 0.816 | 0 |
| 3019923 | Valproate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.816 | 0 |
| 3023194 | 9-Hydroxyrisperidone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.814 | 3,560 |
| 21491241 | Platelet aggregation collagen induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.813 | 0 |
| 1092039 | Platelet aggregation arachidonate induced in Plasma --1 umol/L | LOINC | TRUE | % | 0.812 | 0 |
| 1761365 | Brexpiprazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.812 | 0 |
| 3028419 | Globulin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.811 | 1,290 |
| 3033031 | Aldosterone [Moles/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | pmol/L | 0.811 | 0 |
| 3005398 | Coconut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.811 | 32,700 |
| 3007893 | Nutmeg IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.811 | 2,910 |
| 3011531 | Valproate [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.811 | 3,750 |
| 21492422 | ARIPiprazole [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.810 | 0 |
| 3029390 | Protein.monoclonal [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.810 | 0 |
| 36660436 | Gamma globulin [Mass/time] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/(24.h) | 0.808 | 0 |
| 37399731 | Pleural fluid adenosine deaminase level | SNOMED | TRUE |  | 0.807 | 0 |
| 3002335 | Colza IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.807 | 0 |
| 40761858 | IgM [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.807 | 0 |
| 646343 | ARIPiprazole [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.806 | 0 |
| 3012296 | Gamma globulin [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.805 | 8,820 |
| 3040042 | pH of 4 hour Urine | LOINC | TRUE | [pH] | 0.804 | 0 |
| 3027995 | Electrolytes 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.804 | 23,910 |
| 3027078 | Gum arabic IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.804 | 0 |
| 40759126 | Platelet aggregation ADP induced in Blood --5 umol/L | LOINC | TRUE |  | 0.802 | 0 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.800 | 0 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.796 | 4,841,100 |
| 1469914 | CD3 cells/lymphocytes in Bronchoalveolar lavage by Flow cytometry (FC) | LOINC | TRUE | % | 0.795 | 0 |
| 40759044 | IgG [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.794 | 0 |
| 1761552 | Liver fibrosis score in Serum or Plasma by Calculated.Agile3+ | LOINC | TRUE | 1 | 0.793 | 0 |
| 4015594 | Platelet aggregation with arachidonate test | SNOMED | TRUE |  | 0.792 | 0 |
| 40759127 | Platelet aggregation ADP induced in Blood --10 umol/L | LOINC | TRUE |  | 0.791 | 3,830 |
| 21491008 | Platelet aggregation arachidonate induced in Platelet rich plasma --1.6 mmol/L | LOINC | TRUE | % | 0.791 | 0 |
| 1470025 | CD3+CD4+ (T4 helper) cells/lymphocytes in Bronchoalveolar lavage by Flow cytometry (FC) | LOINC | TRUE | % | 0.787 | 0 |
| 3015501 | pH of 24 hour Urine | LOINC | TRUE | [pH] | 0.786 | 81,270 |
| 46236279 | Liver fibrosis score in Serum or Plasma Calculated by FibroMeter | LOINC | TRUE | 1 | 0.783 | 5,250 |
| 1469804 | Lymphocytes/cells in Bronchoalveolar lavage | LOINC | TRUE | % | 0.783 | 0 |
| 21491243 | Platelet aggregation thrombin receptor activating peptide-6 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.781 | 0 |
| 3034356 | Lactoferrin [Mass/volume] in Stool | LOINC | TRUE | kg/L | 0.780 | 29,140 |
| 40761501 | Specimen pH acceptable of Urine | LOINC | TRUE |  | 0.780 | 150,700 |
| 1761797 | Liver fibrosis score in Serum or Plasma by Calculated.Agile4 | LOINC | TRUE | 1 | 0.778 | 0 |
| 3040007 | pH of 2 hour Urine | LOINC | TRUE | [pH] | 0.775 | 0 |
| 36674756 | Liver transient elastography fibrosis score | SNOMED | TRUE |  | 0.775 | 0 |
| 21491594 | Liver fibrosis score in Serum or Plasma Calculated by HepaScore | LOINC | TRUE | 1 | 0.773 | 0 |
| 1616714 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Lower respiratory specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.773 | 0 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.773 | 2,660 |
| 21491344 | Platelet aggregation ristocetin induced [Units/volume] in Blood --Low dose | LOINC | TRUE | 10*3.[arb'U]/L | 0.772 | 0 |
| 4198874 | Plasma apolipoprotein A-I measurement | SNOMED | TRUE |  | 0.772 | 0 |
| 1616554 | Liver fibrosis score in Serum Calculated by FIB4 | LOINC | TRUE | 1 | 0.771 | 10,600 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.769 | 2,700 |
| 1617650 | Phosphorylated tau 181/Amyloid beta 42 peptide [Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.768 | 0 |
| 40759888 | Lymphocytes/Leukocytes in Bronchial specimen by Flow cytometry (FC) | LOINC | TRUE | % | 0.767 | 0 |
| 3021002 | Oxygen [Partial pressure] in Inhaled gas | LOINC | TRUE | mm[Hg] | 0.767 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.766 | 0 |
| 1091820 | Cells.CD3+HLA DR+/Lymphocytes in Bronchoalveolar lavage | LOINC | TRUE | % | 0.765 | 0 |
| 3028348 | Apolipoprotein A-I/Apolipoprotein B [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.763 | 15,930 |
| 3008364 | Apolipoprotein A-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.763 | 472,610 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.762 | 655,680 |
| 1175924 | Transferrin.carbohydrate deficient and Apolipoprotein C-III panel - Serum or Plasma | LOINC | TRUE |  | 0.761 | 0 |
| 1469794 | CD3+CD8+ (T8 suppressor) cells/lymphocytes in Bronchoalveolar lavage by Flow cytometry (FC) | LOINC | TRUE | % | 0.761 | 0 |
| 745477 | -amyloid (Abeta42) and phospho tau (181P) (pTau181), electrochemiluminescent immunoassay (ECLIA), cerebral spinal fluid, ratio reported as positive or negative for amyloid pathology | CPT4 | TRUE |  | 0.761 | 0 |
| 21491255 | Liver fibrosis score panel - Serum or Plasma Calculated by FibroMeter | LOINC | TRUE |  | 0.760 | 0 |
| 1001530 | Calprotectin [Mass/volume] in Synovial fluid | LOINC | TRUE | mg/L | 0.759 | 0 |
| 21491254 | Liver fibrosis score panel - Serum or Plasma Calculated by HepaScore | LOINC | TRUE |  | 0.757 | 0 |
| 36659857 | Dementia autoimmune Ab panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.757 | 0 |
| 46234768 | Apolipoprotein A-I [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.757 | 0 |
| 3000288 | Sodium/Potassium [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.756 | 0 |
| 3011912 | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.755 | 42,660 |
| 4181042 | Weight loss (amount) | SNOMED | TRUE |  | 0.755 | 0 |
| 745491 | -amyloid (Abeta42) and total tau (tTau), electrochemiluminescent immunoassay (ECLIA), cerebral spinal fluid, ratio reported as positive or negative for amyloid pathology | CPT4 | TRUE |  | 0.753 | 0 |
| 3042044 | Coproporphyrin [Mass/mass] in Stool | LOINC | TRUE |  | 0.751 | 0 |
| 40759632 | Porphyrins [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 0.750 | 0 |
| 1092254 | CD3+CD25+ cells/Lymphocytes in Bronchoalveolar lavage | LOINC | TRUE | % | 0.749 | 0 |
| 40484574 | Quantitative measurement of calprotectin in stool specimen | SNOMED | TRUE |  | 0.749 | 15,820 |
| 3039047 | Heavy metals panel - Serum or Plasma | LOINC | TRUE |  | 0.748 | 0 |
| 3006818 | Oxygen/Gas total Inhaled gas by Helium single breath | LOINC | TRUE |  | 0.748 | 0 |
| 3051707 | Protein [Mass/volume] in Stool | LOINC | TRUE | g/L | 0.747 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.744 | 0 |
| 4055298 | Urine pH test | SNOMED | TRUE |  | 0.742 | 6,066,250 |
| 646557 | Potassium [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.741 | 0 |
| 3025524 | Oxygen/Gas total Inhaled gas by Gas dilution.rebreath | LOINC | TRUE |  | 0.740 | 594,420 |
| 4353936 | Inspired oxygen concentration | SNOMED | TRUE |  | 0.740 | 8,620,020 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.740 | 0 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.739 | 136,230 |
| 3029213 | Adenosine deaminase [Enzymatic activity/volume] in Pericardial fluid | LOINC | TRUE | U/L | 0.738 | 22,240 |
| 1260014 | Dementia evaluation panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.735 | 0 |
| 1175938 | Lymphocyte subset and B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.734 | 0 |
| 1617702 | Prion disease biomarker panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.733 | 0 |
| 3024882 | Oxygen/Total gas setting [Volume Fraction] Ventilator | LOINC | TRUE |  | 0.733 | 80,358,120 |
| 3025315 | Body weight | LOINC | TRUE |  | 0.731 | 2,198,610,450 |
| 36303911 | Respiratory pathogens panel - Bronchoalveolar lavage by Immunofluorescence | LOINC | TRUE |  | 0.731 | 0 |
| 3042151 | Tau protein/Amyloid beta 42 peptide [Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.731 | 1,850 |
| 3033252 | Adenosine deaminase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.728 | 7,600 |
| 4268890 | Weight loss from baseline weight | SNOMED | TRUE |  | 0.726 | 5,260 |
| 4195202 | Serum apolipoprotein A-I measurement | SNOMED | TRUE |  | 0.724 | 0 |
| 40484930 | Inspired oxygen tension | SNOMED | TRUE |  | 0.722 | 0 |
| 745535 | Neurology (Alzheimer disease), beta amyloid (A40, A42, A42/40 ratio) and tau-protein (ptau217, np-tau217, ptau217/np-tau217 ratio), blood, immunoprecipitation with quantitation by liquid chromatography with tandem mass spectrometry (LC-MS/MS), algor... | CPT4 | TRUE |  | 0.719 | 0 |
| 37395535 | Peritoneal fluid adenosine deaminase level | SNOMED | TRUE |  | 0.717 | 0 |
| 3964706 | Oxygen/Gas total [Partial pressure] in Arterial blood and Inhaled gas | LOINC | TRUE | mm[Hg] | 0.715 | 0 |
| 3041244 | Adenosine deaminase [Enzymatic activity/volume] in Synovial fluid | LOINC | TRUE | U/L | 0.715 | 0 |
| 4195200 | Plasma apolipoprotein A-II measurement | SNOMED | TRUE |  | 0.714 | 0 |
| 3037437 | Adenosine deaminase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.713 | 4,130 |
| 3003246 | Oxygen [Partial pressure] in Exhaled gas | LOINC | TRUE | mm[Hg] | 0.710 | 0 |
| 3005629 | Inhaled oxygen flow rate | LOINC | TRUE |  | 0.706 | 172,450,490 |
| 3002142 | Oxygen [Partial pressure] in Gas | LOINC | TRUE | mm[Hg] | 0.706 | 0 |
| 3052649 | Adenosine deaminase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.705 | 9,710 |
| 4093979 | Weight trend | SNOMED | TRUE |  | 0.705 | 0 |
| 42869608 | Oxygen saturation [Pure mass fraction] in Blood | LOINC | TRUE | % | 0.703 | 447,350 |
| 3966462 | Oxygen/Gas total Gas delivery system --during inspiration | LOINC | TRUE |  | 0.702 | 0 |
| 3016381 | Pulse wave form Carotid artery - right by US.doppler | LOINC | TRUE |  | 0.699 | 0 |
| 21490563 | Gas delivery system inspiratory Oxygen setting [VFr/PPres] | LOINC | TRUE |  | 0.696 | 215,030 |
| 3020716 | Inhaled oxygen concentration | LOINC | TRUE |  | 0.695 | 527,455,540 |
| 3032488 | Lactate dehydrogenase in pleural fluid/Lactate dehydrogenase in serum | LOINC | TRUE | 1 | 0.695 | 0 |
| 3009960 | Adenosine deaminase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.694 | 1,650 |
| 4086522 | Weight change | SNOMED | TRUE |  | 0.692 | 7,919,630 |
| 4086992 | Percentage weight loss | SNOMED | TRUE |  | 0.691 | 3,666,040 |
| 3015851 | Pulse wave form Carotid artery - left by US.doppler | LOINC | TRUE |  | 0.685 | 0 |
| 42536495 | Current body weight | SNOMED | TRUE |  | 0.680 | 0 |
| 4178502 | Body weight measure | SNOMED | TRUE |  | 0.668 | 0 |
| 3013762 | Body weight Measured | LOINC | TRUE |  | 0.663 | 8,206,560 |
| 3010511 | Cerebral artery anterior Systolic flow/Diastolic flow US.doppler | LOINC | TRUE |  | 0.650 | 0 |
| 37207447 | Carotid artery disease screening | SNOMED | TRUE |  | 0.641 | 0 |
| 3016525 | Cerebral artery middle Systolic flow/Diastolic flow US.doppler | LOINC | TRUE |  | 0.634 | 0 |
| 1091283 | Ozone | LOINC | TRUE |  | 0.631 | 0 |
| 4353612 | Oxygen concentration | SNOMED | TRUE |  | 0.618 | 0 |
| 4036936 | Oxygen delivery | SNOMED | TRUE |  | 0.587 | 9,049,020 |
| 40484895 | Expired oxygen tension | SNOMED | TRUE |  | 0.586 | 0 |
| 4353937 | Expired oxygen concentration | SNOMED | TRUE |  | 0.580 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 631 | -kvhku1 |  |  | 437 | 372 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 632 | album | g/l | g/l | 346 | 112 | 71% | name+unit+values | 0 | [35.2, 38.2, 39.1, 40.4, 41.4, 42.8, 43.9, 45.8, 47.3] |  | A[159] |  |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma |
| 633 | album | mg/l | mg/l | 113 | 31 | 23% | name+unit | 0 |  |  |  |  |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma |
| 634 | amp |  |  | 238 | 81 | 100% | name | 100 |  |  |  | POS 11%, NEG 79% |  |  |  |  | Amphetamines [Presence] in Urine |
| 635 | b-adp | auc | auc | 392 | 103 | 100% | name+unit+values | 0 | [9, 14, 18, 24, 30, 36, 47, 61, 83] |  | N[111];A[6];L[243] |  |  |  | Blood |  | Platelet aggregation.adenosine diphosphate induced [Units] in Blood |
| 636 | b-aspi | auc | auc | 392 | 103 | 100% | name+unit+values | 0 | [7, 11, 17, 24, 35, 50, 62, 80, 105] |  | N[62];A[9];L[284];H[18] |  |  |  | Blood |  | Platelet aggregation.arachidonic acid induced [Units] in Blood |
| 637 | b-kalium | mmol/l | mmol/l | 13294 | 3300 | 99% | name+unit+values | 0 | [3.5, 3.7, 3.8, 4, 4.1, 4.2, 4.4, 4.6, 5.1] | AF[3.5,4.8] AM[3.5,4.8] MF[3.5,4.8] MM[3.5,4.8] | N[3062];A[1962];L[356];H[627] |  |  |  | Blood |  | Potassium [Moles/volume] in Blood |
| 638 | b-kalium |  |  | 192 | 166 | 1% | name+values | 33.33 | [3.6, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.4, 4.6] | AF[3.5,4.8] AM[3.5,4.8] | N[87];A[10] |  |  |  | Blood |  | Potassium [Moles/volume] in Blood |
| 639 | b-meca/cjamrej |  |  | 323 | 275 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Staphylococcus aureus methicillin resistant mecA and mecC and MREJ DNA [Presence] in Blood by NAA with probe detection |
| 640 | b-natrium | mmol/l | mmol/l | 13266 | 3295 | 99% | name+unit+values | 0 | [131, 134, 136, 137, 138, 139, 140, 141, 144] | AF[137,144] AM[137,144] MM[137,144] | N[2207];A[3718];L[1689];H[139] |  |  |  | Blood |  | Sodium [Moles/volume] in Blood |
| 641 | b-natrium |  |  | 195 | 173 | 1% | name+values | 34.36 | [134, 137, 138, 139, 140, 141, 141, 142, 143] | AF[137,144] AM[137,144] | N[78];A[19] |  |  |  | Blood |  | Sodium [Moles/volume] in Blood |
| 642 | bl-balfc |  |  | 397 | 372 | 100% | name | 100 |  |  |  |  |  |  | Bronchoalveolar lavage |  | Lymphocyte subsets panel - Bronchoalveolar lavage fluid by Flow cytometry |
| 643 | di-na | mmol/l | mmol/l | 307 | 48 | 100% | name+unit | 0 |  |  | A[97] |  | Di-Natrium |  | Dialysis fluid | Native preparation | Sodium [Moles/volume] in Dialysis fluid |
| 644 | du-ca | mmol | mmol/24h | 14429 | 8046 | 88% | name+unit+values | 0.08 | [1.77, 2.76, 3.64, 4.5, 5.4, 6.31, 7.4, 8.7, 10.71] | AF[1.3,6.5] AM[1.3,6.5] MF[1.3,6.5] | N[1703];A[4628];L[210];H[1334] |  | dU-Kalsium |  | 24-hour urine |  | Calcium [Moles/time] in 24 hour Urine |
| 645 | du-ca | mmol/24h | mmol/24h | 208 | 156 | 1% | name+unit+values | 0 | [1.72, 2.94, 3.61, 4.41, 5.44, 6.5, 7.7, 9.1, 10.8] | AF[2.5,7.5] | N[17];A[46];L[14];H[34] |  | dU-Kalsium |  | 24-hour urine |  | Calcium [Moles/time] in 24 hour Urine |
| 646 | du-ca |  |  | 1843 | 1309 | 11% | name | 100 |  | AF[1.2,5.5] AM[1.3,6.5] | N[24];A[184];L[25] | BELOW 8% | dU-Kalsium |  | 24-hour urine |  | Calcium [Moles/time] in 24 hour Urine |
| 647 | du-kalsium | mmol | mmol | 215 | 191 | 80% | name+unit+values | 0 | [1.67, 2.46, 3.27, 4.15, 4.68, 5.5, 6.2, 7.06, 9.2] | AF[1.25,7.5] AM[1.25,7.5] | N[42];A[52];H[10] |  |  |  | 24-hour urine |  | Calcium [Moles/time] in 24 hour Urine |
| 648 | du-parprot |  |  | 369 | 106 | 100% | name | 100 |  |  |  |  |  |  | 24-hour urine |  | Paraprotein [Mass/time] in 24 hour Urine |
| 649 | f-calpro2 | ug/g | ug/g | 395 | 228 | 80% | name+unit+values | 0 | [29, 40, 55, 85, 128, 220, 333, 587, 1258] |  | A[219] |  |  |  | Feces |  | Calprotectin [Mass/mass] in Stool |
| 650 | fp-ca | mmol/l | mmol/l | 64672 | 31052 | 99% | name+unit+values | 0 | [2.2, 2.26, 2.29, 2.33, 2.35, 2.38, 2.42, 2.45, 2.51] | AF[2.15,2.51] AM[2.15,2.51] MF[2.15,2.51] MM[2.15,2.51] | N[5563];A[8916];L[298];H[712] |  | fP-Kalsium |  | Fasting plasma |  | Calcium [Moles/volume] in Serum or Plasma --fasting |
| 651 | fp-ca |  |  | 417 | 397 | 1% | name | 100 |  | AF[2.15,2.51] AM[2.15,2.51] | N[22];A[7] |  | fP-Kalsium |  | Fasting plasma |  | Calcium [Moles/volume] in Serum or Plasma --fasting |
| 652 | fs-apot |  |  | 258 | 241 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Apolipoprotein A-I and Apolipoprotein B panel - Serum or Plasma --fasting |
| 653 | happi | % | % | 838 | 168 | 48% | name+unit+values | 0.24 | [26, 30, 35, 40, 45, 50, 55, 65, 85] |  |  |  |  |  |  |  | Oxygen/Gas.total [Pure volume fraction] in Inspired gas |
| 654 | happi | l | l | 132 | 107 | 8% | name+unit+values | 0 | [1, 1.5, 2, 2, 2, 3, 3, 4, 6] |  |  |  |  |  |  |  | Oxygen [Volume/time] in Inspired gas |
| 655 | happi |  |  | 774 | 418 | 44% | name | 93.54 |  |  |  |  |  |  |  |  | Oxygen |
| 656 | kalsium | mmol/l | mmol/l | 2506 | 1923 | 94% | name+unit+values | 0.04 | [2.21, 2.26, 2.29, 2.32, 2.34, 2.37, 2.4, 2.43, 2.49] | AF[2.15,2.51] AM[2.15,2.51] | N[182];A[274] |  |  |  |  |  | Calcium [Moles/volume] in Serum or Plasma |
| 657 | kalsium |  |  | 136 | 126 | 5% | name | 100 |  |  |  |  |  |  |  |  | Calcium [Moles/volume] in Serum or Plasma |
| 658 | li-alz |  |  | 137 | 127 | 100% | name | 100 |  |  | N[15] |  |  |  | Cerebrospinal fluid |  | Amyloid beta 42 and Tau and Phospho-Tau panel - Cerebral spinal fluid |
| 659 | p-apot |  |  | 113 | 110 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Apolipoprotein A-I and Apolipoprotein B panel - Serum or Plasma |
| 660 | p-k | mmol/l | mmol/l | 8010147 | 428004 | 99% | name+unit+values | 0.03 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.6] | AF[3.3,4.8] AM[3.3,4.8] MF[3.3,5.2] MM[3.3,5.2] | N[2311816];A[472058];AA[250];L[122630];LL[8884];H[111947];HH[4717] |  | P -Kalium |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 661 | p-k | mmol/mol | mmol/mol | 148 | 130 | 0% | name+unit+values | 0 | [3.3, 3.6, 3.7, 3.8, 3.9, 4, 4.1, 4.3, 4.5] | AF[3.5,4.8] | A[24] |  | P -Kalium |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 662 | p-k |  |  | 106074 | 54980 | 1% | name | 100 |  | AF[3.5,4.8] AM[3.5,4.8] MF[3.5,4.8] MM[3.3,4.8] | N[3388];A[3962];AA[18];L[33];H[86] | ABOVE <1% | P -Kalium |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 663 | p-kalium | mmol/l | mmol/l | 203372 | 57776 | 99% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.4, 4.6] | AF[3.3,4.8] AM[3.3,4.8] MF[3.3,4.9] | N[62260];A[12630];L[1388];LL[229];H[2698];HH[47] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 664 | p-kalium | mmol/mol | mmol/mol | 162 | 132 | 0% | name+unit+values | 0 | [3.3, 3.6, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.5] | AF[3.3,4.8] AM[3.3,4.8] | N[63];A[25] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 665 | p-kalium |  |  | 1992 | 1443 | 1% | name | 100 |  | AF[3.3,4.8] AM[3.3,4.8] | N[70];A[7] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 666 | p-kalium+natrium |  |  | 489 | 329 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Sodium and Potassium panel - Serum or Plasma |
| 667 | p-natrium,kalium |  |  | 210 | 140 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Sodium and Potassium panel - Serum or Plasma |
| 668 | pf-ada/s-ada |  |  | 202 | 175 | 100% | name+values | 2.97 | [0.3, 0.4, 0.5, 0.7, 0.8, 0.9, 1.1, 1.4, 1.8] |  | N[136] |  |  |  | Pleural fluid |  | Adenosine deaminase.pleural fluid/Adenosine deaminase.serum [Ratio] |
| 669 | pika-kalium | mmol/l | mmol/l | 186 | 104 | 100% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.8, 3.9, 4, 4.2, 4.3, 4.5] |  |  |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 670 | pika-natrium | mmol/l | mmol/l | 184 | 102 | 100% | name+unit+values | 0 | [133, 136, 138, 140, 141, 142, 143, 144, 145] |  |  |  |  |  |  |  | Sodium [Moles/volume] in Blood |
| 671 | pt-kauvduä |  |  | 312 | 298 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Carotid artery US.duplex |
| 672 | pt-laihdu |  |  | 149 | 125 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Body weight loss |
| 673 | pt-valvot |  |  | 494 | 115 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 674 | s-aaldos | pmol/l | pmol/l | 125 | 115 | 100% | name+unit+values | 0.8 | [507, 660, 768, 840, 900, 1080, 1140, 1450, 2210] |  |  |  |  |  | Serum |  | Aldosterone [Moles/volume] in Serum or Plasma --inferior vena cava |
| 675 | s-adalimu | mg/l | mg/l | 2062 | 983 | 88% | name+unit+values | 0 | [3.5, 5.36, 6.88, 8.1, 9.3, 10.64, 12.08, 14, 16.96] |  | N[474];A[316] |  |  |  | Serum |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 676 | s-adalimu |  |  | 272 | 214 | 12% | name+values | 52.21 | [2.1, 3.5, 4.8, 6, 6.8, 7.7, 8.4, 9, 10] | AF[5,8] AM[5,8] | N[30];A[126] | ABOVE 8%, BELOW 28% |  |  | Serum |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 677 | s-adalip |  |  | 311 | 190 | 100% | name | 100 |  |  | N[191] |  |  |  | Serum |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 678 | s-afp/d | u/ml | u/ml | 236 | 232 | 83% | name+unit+values | 0 | [15.1, 17.2, 19.4, 21.7, 23.7, 26.2, 29.3, 33.2, 39.4] |  | N[76] |  |  |  | Serum |  | Alpha-1-fetoprotein [Units/volume] in Serum or Plasma |
| 679 | s-ca | mmol/l | mmol/l | 24988 | 19293 | 99% | name+unit+values | 0 | [2.22, 2.26, 2.3, 2.32, 2.35, 2.37, 2.4, 2.43, 2.48] | AF[2.15,2.51] AM[2.15,2.51] MF[2.15,2.51] MM[2.15,2.51] | N[11730];A[205];L[400];H[1172] |  | S -Kalsium |  | Serum |  | Calcium [Moles/volume] in Serum or Plasma |
| 680 | s-ca |  |  | 295 | 290 | 1% | name+values | 75.25 | [2.11, 2.22, 2.24, 2.3, 2.33, 2.36, 2.4, 2.42, 2.5] | AF[2.15,2.51] | N[8];L[17] |  | S -Kalsium |  | Serum |  | Calcium [Moles/volume] in Serum or Plasma |
| 681 | s-caspähe | u/ml | u/ml | 972 | 892 | 90% | name+unit+values | 0 | [0, 0, 0, 0, 0.01, 0.01, 0.04, 0.12, 1.29] |  | N[590];A[60];H[85] |  |  |  | Serum |  | Cashew nut IgE Ab [Units/volume] in Serum |
| 682 | s-caspähe |  |  | 113 | 110 | 10% | name | 79.65 |  |  | N[13];A[11];H[6] | ABOVE 5%, BELOW 65% |  |  | Serum |  | Cashew nut IgE Ab [Units/volume] in Serum |
| 683 | s-dharipi | ug/l | ug/l | 107 | 89 | 68% | name+unit+values | 0 | [38, 59, 76, 83, 100, 114, 123, 147, 175] |  | N[50] |  |  |  | Serum |  | Dehydroaripiprazole [Mass/volume] in Serum or Plasma |
| 684 | s-elf |  |  | 120 | 112 | 100% | name+values | 5 | [8.93, 9.32, 9.57, 9.79, 10.1, 10.4, 10.7, 11.1, 11.5] |  | H[69] |  |  |  | Serum |  | Enhanced liver fibrosis score in Serum |
| 685 | s-hasspäe | u/ml | u/ml | 476 | 453 | 87% | name+unit+values | 1.05 | [0, 0.01, 0.03, 0.3, 1.09, 3.33, 6.57, 13.3, 30.5] | AF[,0.35] | N[61];A[202];H[50] |  |  |  | Serum |  | Hazelnut IgE Ab [Units/volume] in Serum |
| 686 | s-htlvjt |  |  | 397 | 350 | 100% | name | 100 |  |  | N[186] |  |  |  | Serum |  | Human T-cell lymphotropic virus 1+2 Ab [Presence] in Serum |
| 687 | s-kalatue |  |  | 177 | 176 | 100% | name | 100 |  |  |  | BELOW 100% |  |  | Serum |  | Fish IgE Ab [Units/volume] in Serum |
| 688 | s-kaseiie | u/ml | u/ml | 251 | 199 | 93% | name+unit+values | 0.8 | [0.01, 0.01, 0.02, 0.05, 0.14, 0.52, 1.2, 3.62, 23.4] |  | N[14];A[94];H[17] |  |  |  | Serum |  | Casein IgE Ab [Units/volume] in Serum |
| 689 | s-kolaige |  |  | 181 | 181 | 93% | name | 100 |  |  |  |  |  |  | Serum |  | Kola nut IgE Ab [Units/volume] in Serum |
| 690 | s-oaldos | pmol/l | pmol/l | 200 | 112 | 100% | name+unit+values | 1.5 | [617, 2070, 7570, 14900, 32300, 62000, 83000, 125000, 200000] |  |  |  |  |  | Serum |  | Aldosterone [Moles/volume] in Serum or Plasma --right adrenal vein |
| 691 | s-pappmom | mom | mom | 461 | 439 | 100% | name+unit+values | 0 | [0.48, 0.63, 0.76, 0.89, 1.03, 1.22, 1.42, 1.66, 2.13] |  |  |  |  |  | Serum |  | Pregnancy associated plasma protein A [Multiple of the median] in Serum or Plasma |
| 692 | s-valdos | pmol/l | pmol/l | 157 | 112 | 100% | name+unit+values | 0.64 | [3420, 10100, 18900, 27800, 42200, 61900, 85900, 108000, 194000] |  |  |  |  |  | Serum |  | Aldosterone [Moles/volume] in Serum or Plasma --left adrenal vein |
| 693 | s-valpro | umol/l | umol/l | 171 | 44 | 100% | name+unit | 0 |  |  | A[31] |  |  |  | Serum |  | Valproate [Moles/volume] in Serum or Plasma |
| 694 | u-amf-o |  |  | 107 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine | Qualitative test (also semi-quantitative) | Amphetamines [Presence] in Urine |
| 695 | u-amp |  |  | 158 | 21 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Amphetamines [Presence] in Urine |
| 696 | u-ca | mmol/l | mmol/l | 2229 | 1048 | 92% | name+unit+values | 0 | [0.73, 1.19, 1.6, 2.01, 2.51, 3.08, 3.8, 4.68, 6.41] |  | N[312] |  | U -Kalsium |  | Urine |  | Calcium [Moles/volume] in Urine |
| 697 | u-ca |  |  | 188 | 154 | 8% | name+values | 66.49 | [1.03, 1.34, 1.77, 1.9, 2.02, 2.25, 2.9, 4.11, 5] |  | N[15] | BELOW 51% | U -Kalsium |  | Urine |  | Calcium [Moles/volume] in Urine |
| 698 | u-k | mmol/l | mmol/l | 3795 | 2826 | 89% | name+unit+values | 0.34 | [12, 17, 22, 27, 32, 38, 44, 53, 71] |  | N[546] |  | U -Kalium |  | Urine |  | Potassium [Moles/volume] in Urine |
| 699 | u-k |  |  | 489 | 440 | 11% | name+values | 24.54 | [13, 17, 21, 24, 28, 33, 39, 47, 59] |  | N[42] | ABOVE 5% | U -Kalium |  | Urine |  | Potassium [Moles/volume] in Urine |
| 700 | u-natrium | mmol/l | mmol/l | 257 | 224 | 78% | name+unit+values | 0 | [25, 33, 41, 51, 59, 66, 77, 88, 101] |  |  |  |  |  | Urine |  | Sodium [Moles/volume] in Urine |
| 701 | u-odling |  |  | 238 | 118 | 100% | name | 100 |  |  | N[238] | NEG 27% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 702 | u-phhu |  |  | 214 | 141 | 100% | name | 90.19 |  |  | N[14];A[8] |  |  |  | Urine |  | pH of Urine |
| 703 | xtc/mdm500 |  |  | 495 | 22 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Methylenedioxymethamphetamine [Presence] in Urine |

