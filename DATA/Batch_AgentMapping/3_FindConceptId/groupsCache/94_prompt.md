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
Here is group 94.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 0 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 73,560,830 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 124,044,480 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 19,218,720 |
| 3001079 | Blood group antibody screen [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 2,520,530 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 25,430,930 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 6,580,830 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 23,396,520 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 1,687,850 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 1.000 | 125,016,930 |
| 3013184 | Phencyclidine [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 3,066,730 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3034662 | Methadone+Metabolite [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.958 | 7,670 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.952 | 3,676,940 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.945 | 3,680,570 |
| 3016281 | Phencyclidine [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.943 | 0 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.943 | 1,410 |
| 3037431 | Blood group antibody screen.cell II [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.942 | 10,280 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.942 | 3,683,640 |
| 1175961 | Phencyclidine [Presence] in Body fluid by Screen method | LOINC | TRUE |  | 0.942 | 0 |
| 3019121 | Opiates [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.939 | 0 |
| 36660697 | Celiac disease serology panel - Serum | LOINC | TRUE |  | 0.939 | 0 |
| 3020614 | Blood group antibody screen.cell I [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.938 | 0 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.935 | 3,715,660 |
| 3014929 | Phencyclidine [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.935 | 38,830 |
| 3016351 | Blood group antibody screen [Presence] in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.934 | 1,444,220 |
| 3041837 | Phencyclidine [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.930 | 37,550 |
| 3016576 | Blood group antibody screen [Presence] in Serum or Plasma from Donor | LOINC | TRUE |  | 0.928 | 3,570 |
| 3040237 | Opiates [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.922 | 41,420 |
| 44817152 | Blood group antibody screen [Presence] in Serum or Plasma by GEL | LOINC | TRUE |  | 0.922 | 2,990 |
| 43055031 | Methadone [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.920 | 31,380 |
| 3016836 | Blood group antibody screen [Presence] in Serum or Plasma by Prewarmed | LOINC | TRUE |  | 0.920 | 0 |
| 3012592 | Phencyclidine [Presence] in Urine by Screen method >25 ng/mL | LOINC | TRUE |  | 0.918 | 989,990 |
| 1175711 | Opiates [Presence] in Body fluid by Screen method | LOINC | TRUE |  | 0.917 | 0 |
| 1761482 | Bacteria [#/volume] in Urine by Culture | LOINC | TRUE | 10*6/L | 0.913 | 0 |
| 43533390 | Methadone [Mass/volume] in Urine by Screen method | LOINC | TRUE | ug/L | 0.913 | 45,780 |
| 3008953 | Blood group antibody screen [Presence] in Serum or Plasma by Warm absorption | LOINC | TRUE |  | 0.913 | 0 |
| 3046011 | Blood group antibody screen [Presence] in Serum or Plasma by Saline method | LOINC | TRUE |  | 0.913 | 0 |
| 3014715 | Blood group antibody screen [Presence] in Serum or Plasma by Elution | LOINC | TRUE |  | 0.912 | 1,610 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.912 | 3,340 |
| 3029315 | Leukocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.911 | 2,363,030 |
| 3015819 | Phencyclidine [Presence] in Unknown substance by Screen method | LOINC | TRUE |  | 0.911 | 0 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 0.910 | 11,820,360 |
| 1176213 | Phencyclidine [Presence] in Tissue by Screen method | LOINC | TRUE |  | 0.910 | 0 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 0.910 | 8,603,460 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 596,910 |
| 3022738 | Opiates [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.909 | 48,310 |
| 3005489 | Leukocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.908 | 1,484,820 |
| 43055685 | Phencyclidine [Mass/volume] in Urine by Screen method | LOINC | TRUE | ug/L | 0.907 | 91,740 |
| 3018748 | Phencyclidine [Presence] in Meconium by Screen method | LOINC | TRUE |  | 0.906 | 3,690 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.904 | 6,760,160 |
| 40762766 | Methadone [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.903 | 19,450 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.901 | 4,841,100 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.901 | 130,388,900 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.898 | 2,700 |
| 3031040 | Bacteria [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.895 | 2,363,030 |
| 3011402 | Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.894 | 246,110 |
| 43533392 | Opiates [Mass/volume] in Urine by Screen method | LOINC | TRUE | ug/L | 0.894 | 58,480 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.894 | 71,900 |
| 3038226 | Opiates [Presence] in Meconium by Screen method | LOINC | TRUE |  | 0.894 | 4,790 |
| 42868627 | Methadone [Presence] in Urine by Screen method >300 ng/mL | LOINC | TRUE |  | 0.892 | 214,870 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 0.892 | 1,972,810 |
| 4310351 | Celiac disease screen | SNOMED | TRUE |  | 0.891 | 83,730 |
| 3009377 | Opiates [Presence] in Unknown substance by Screen method | LOINC | TRUE |  | 0.891 | 0 |
| 3013830 | Methadone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.891 | 770,660 |
| 3014749 | Leukocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.889 | 4,275,810 |
| 43533391 | Methadone [Presence] in Urine by Screen method >150 ng/mL | LOINC | TRUE |  | 0.888 | 0 |
| 1092217 | Leukocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.888 | 0 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 0.887 | 9,729,720 |
| 3005897 | Protein [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.886 | 129,934,090 |
| 3021016 | oxyCODONE [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.886 | 3,753,820 |
| 3045414 | Leukocytes [Presence] in Urine | LOINC | TRUE |  | 0.885 | 1,498,510 |
| 3000348 | Leukocyte esterase [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.884 | 121,712,060 |
| 3023539 | Ketones [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.884 | 123,481,110 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.883 | 38,093,470 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 0.882 | 38,093,470 |
| 3008116 | Ketones [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.882 | 1,444,360 |
| 40761899 | Leukocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.880 | 94,940 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 0.878 | 0 |
| 1092245 | Leukocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.875 | 0 |
| 3003453 | Glucose [Presence] in Urine by Test strip --30 minutes post dose glucose | LOINC | TRUE |  | 0.873 | 414,910 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.873 | 4,910 |
| 3019493 | Glucose [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.871 | 8,430 |
| 3051227 | Blood [Presence] in Urine by Visual | LOINC | TRUE |  | 0.868 | 772,800 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.868 | 375,926,800 |
| 40766103 | Ketones [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.868 | 0 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.866 | 0 |
| 3005589 | Glucose [Presence] in Urine by Test strip --1.5 hours post dose glucose | LOINC | TRUE |  | 0.865 | 0 |
| 43533989 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free DNA | LOINC | TRUE |  | 0.861 | 11,590 |
| 3040340 | Leukocytes [Presence] in Urine by Visual | LOINC | TRUE |  | 0.859 | 3,590 |
| 1091309 | Bacteria [#/area] in Urine sediment | LOINC | TRUE | 10*6/L | 0.859 | 0 |
| 4232336 | Drug of abuse screen | SNOMED | TRUE |  | 0.857 | 0 |
| 1091922 | Leukocytes [#/volume] in Urethra by Wet preparation | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3011288 | Drugs identified in Urine by Screen method Nominal | LOINC | TRUE |  | 0.854 | 817,190 |
| 40766104 | Ketones [Presence] in Urine by Test strip --3 hours post dose glucose | LOINC | TRUE |  | 0.853 | 0 |
| 3042804 | Leukocyte esterase+Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.852 | 167,470 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.852 | 11,507,800 |
| 3030830 | pH of Body fluid by Test strip | LOINC | TRUE | [pH] | 0.851 | 0 |
| 3022547 | Leukocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.849 | 407,940 |
| 40766105 | Ketones [Presence] in Urine by Test strip --4 hours post dose glucose | LOINC | TRUE |  | 0.849 | 6,950 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 1469937 | Drugs tested for in Urine by Screen method | LOINC | TRUE |  | 0.849 | 0 |
| 3040517 | Leukocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.849 | 379,610 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.848 | 535,060 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.848 | 13,290 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.847 | 16,700 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.846 | 83,690 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.846 | 0 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.845 | 39,235,080 |
| 40763086 | Leukocyte esterase [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.842 | 754,820 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.842 | 102,610 |
| 3023596 | Amphetamines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.839 | 8,191,070 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.839 | 295,160 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.837 | 5,203,540 |
| 43055234 | pH of Vaginal fluid by Test strip | LOINC | TRUE | [pH] | 0.836 | 0 |
| 645382 | Bacteria [Measurement] in Urine | LOINC | FALSE |  | 0.836 | 0 |
| 1092248 | Bacteria [#/area] in Urine sediment by Microscopy | LOINC | TRUE | /[HPF] | 0.834 | 0 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 0.833 | 15,315,560 |
| 3029872 | Protein [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.828 | 1,383,240 |
| 37397947 | Coeliac disease screen | SNOMED | TRUE |  | 0.825 | 0 |
| 1616736 | Protein/Creatinine Qualitative in Urine by Test strip | LOINC | TRUE |  | 0.824 | 0 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.822 | 44,370 |
| 46236733 | Noninvasive prenatal fetal 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.821 | 0 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 40760886 | Gliadin peptide IgA and IgG panel - Serum | LOINC | TRUE |  | 0.819 | 2,060 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.818 | 7,160 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.817 | 0 |
| 1617363 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.816 | 0 |
| 3028923 | Bacteria [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.816 | 6,735,360 |
| 37020081 | Noninvasive prenatal fetal aneuploidy and microdeletion panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.815 | 0 |
| 46257465 | Fetal chromosomal aneuploidy (eg, trisomy 21, monosomy X) genomic sequence analysis panel, circulating cell-free fetal DNA in maternal blood, must include analysis of chromosomes 13, 18, and 21 | CPT4 | TRUE |  | 0.814 | 1,998,680 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.814 | 4,420 |
| 4238668 | Drug of abuse, qualitative screen | SNOMED | TRUE |  | 0.814 | 0 |
| 3034157 | Drugs identified in Blood by Screen method Nominal | LOINC | TRUE |  | 0.811 | 306,530 |
| 36304419 | Bacteria [Presence] in Urine | LOINC | TRUE |  | 0.809 | 560,830 |
| 46236732 | Noninvasive prenatal fetal 13 and 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.809 | 3,640 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.807 | 0 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.806 | 0 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.805 | 0 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 0.805 | 125,271,600 |
| 1989355 | Bacilliform bacteria [#/volume] in Urine sediment by Automated count | LOINC | TRUE | 10*6/L | 0.800 | 0 |
| 40771046 | pH of Peritoneal fluid by Test strip | LOINC | TRUE | [pH] | 0.800 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 42870586 | Tissue transglutaminase IgA + Gliadin peptides IgA and IgG panel - Serum | LOINC | TRUE |  | 0.800 | 3,540 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.798 | 0 |
| 3012534 | Drugs identified in Specimen by Screen method | LOINC | TRUE |  | 0.798 | 80,280 |
| 3022036 | Colony count [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.795 | 131,340 |
| 1617152 | Noninvasive prenatal fetal aneuploidy and 22q11.2 deletion panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.795 | 0 |
| 40758856 | Tissue transglutaminase IgA and IgG panel - Serum | LOINC | TRUE |  | 0.792 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 44817131 | Antipsychotics [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.792 | 10,310 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.789 | 15,320 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.789 | 754,820 |
| 3050402 | First trimester maternal screen with nuchal translucency panel | LOINC | TRUE |  | 0.787 | 0 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.787 | 1,300 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.786 | 2,313,390 |
| 40761558 | Sulfites [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.784 | 0 |
| 46235160 | Noninvasive prenatal fetal aneuploidy and microdeletion panel based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific circulating cell free (ccf) DNA | LOINC | TRUE |  | 0.783 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.783 | 0 |
| 36660558 | Celiac disease IgA and HLA typing and serology panel - Blood or Tissue | LOINC | TRUE |  | 0.782 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 3053322 | Second trimester quad maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.780 | 4,920 |
| 46236725 | Fetal Chromosome 21 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.776 | 0 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.772 | 10,660 |
| 40770969 | pH of Synovial fluid by Test strip | LOINC | TRUE | [pH] | 0.772 | 0 |
| 3032802 | Second trimester triple maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.769 | 9,020 |
| 3049557 | Second trimester penta maternal screen [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.769 | 7,280 |
| 37168531 | Presence of blood in urine | SNOMED | TRUE |  | 0.769 | 0 |
| 3048886 | First and Second trimester integrated maternal screen panel | LOINC | TRUE |  | 0.769 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 46235498 | Fetal Chromosome 13+18+21+X+Y aneuploidy [Presence] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.760 | 66,720 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3049229 | Second trimester quad maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.752 | 162,700 |
| 4087235 | Antenatal screening | SNOMED | TRUE |  | 0.743 | 1,026,420 |
| 3051560 | Endocrine newborn screening panel | LOINC | TRUE |  | 0.743 | 0 |
| 3049207 | Fetal Trisomy 21 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.741 | 248,480 |
| 3050953 | Thyroid newborn screening panel | LOINC | TRUE |  | 0.737 | 3,260 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.737 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3050957 | Infectious diseases newborn screening panel | LOINC | TRUE |  | 0.733 | 0 |
| 709875 | Fetal congenital abnormalities, biochemical assays of 3 analytes (free beta-hCG, PAPP-A, AFP), time-resolved fluorescence immunoassay, maternal dried-blood spot, algorithm reported as risk scores for fetal trisomies 13/18 and 21 (Deprecated) | CPT4 | TRUE |  | 0.730 | 0 |
| 46235244 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.730 | 0 |
| 4339534 | Obstetric panel | SNOMED | TRUE |  | 0.729 | 0 |
| 646145 | Sexually transmitted blood borne infections panel - Serum by Immunoassay | LOINC | FALSE |  | 0.728 | 0 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.728 | 31,430 |
| 43533828 | CCHD newborn screening panel | LOINC | TRUE |  | 0.727 | 0 |
| 40760205 | Congenital adrenal hyperplasia newborn screening panel | LOINC | TRUE |  | 0.725 | 104,510 |
| 46235246 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.723 | 1,960 |
| 3052868 | Fetal Trisomy 18 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.722 | 205,910 |
| 46235238 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.719 | 0 |
| 40771561 | Enterocyte Ab panel - Serum | LOINC | TRUE |  | 0.713 | 0 |
| 3006773 | TORCH 1996 panel - Serum | LOINC | TRUE |  | 0.707 | 0 |
| 46235240 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.705 | 1,920 |
| 46235250 | Fetal Monosomy X prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.702 | 0 |
| 46235159 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.701 | 0 |
| 3030893 | Treponema pallidum IgG and IgM panel - Serum | LOINC | TRUE |  | 0.700 | 0 |
| 46235163 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.689 | 1,920 |
| 3045683 | HLA typing for celiac disease panel - Blood or Tissue | LOINC | TRUE |  | 0.686 | 32,760 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 46235252 | Fetal Monosomy X prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.684 | 1,920 |
| 4220047 | Gliadin specific IgA antibody measurement | SNOMED | TRUE |  | 0.637 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4270 | (alv)huumeseulonta6a |  |  | 821 | 752 | 100% | name | 100 |  |  | N[388] |  |  |  |  |  | Drugs of abuse screen panel |
| 4271 | b-non-invasiivinenprenataalitutkimus,seulonta |  |  | 1324 | 1220 | 100% | name | 100 |  |  | N[142];A[41] | POS <1% |  |  | Blood |  | Fetal chromosomal aneuploidy cell-free DNA panel - Blood |
| 4272 | huumeseulonta(kval) |  |  | 969 | 315 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drugs of abuse [Presence] by Screen method |
| 4273 | ikäriski/sikiönkehityshäiriöidenseulonta |  |  | 603 | 584 | 100% | name | 100 |  |  |  |  |  |  |  |  | Maternal age related risk for fetal chromosomal aneuploidy |
| 4274 | keliakiatutkimus,seulonta |  |  | 672 | 661 | 100% | name | 100 |  |  | N[99] |  |  |  |  |  | Celiac disease screening panel |
| 4275 | kemiallinenseulonta |  |  | 6151 | 3658 | 100% | name | 100 |  |  | N[749] |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 4276 | kemiallinenseulonta,virtsasta |  |  | 21131 | 6176 | 100% | name | 100 |  |  |  |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 4277 | p-vrab-o | estimate | estimate | 10637 | 8201 | 3% | name+unit | 100 |  |  |  |  | P -Punasoluvasta-aineet, seulonta (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Blood group antibody screen [Presence] in Serum or Plasma |
| 4278 | p-vrab-o |  |  | 302881 | 120027 | 97% | name | 100 |  |  | N[3510];A[4048] | POS 3%, NEG 65% | P -Punasoluvasta-aineet, seulonta (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Blood group antibody screen [Presence] in Serum or Plasma |
| 4279 | s-keliakia,seulonta |  |  | 883 | 860 | 100% | name | 100 |  |  | N[99] |  |  |  | Serum |  | Celiac disease screening panel - Serum |
| 4280 | s-keliakiapakseulonta |  |  | 1411 | 1398 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Celiac disease screening panel - Serum |
| 4281 | s-keliakiaseulonta |  |  | 3501 | 3253 | 100% | name | 100 |  |  | N[1096] |  |  |  | Serum |  | Celiac disease screening panel - Serum |
| 4282 | s-s-keliakia,seulonta |  |  | 1411 | 1350 | 100% | name | 100 |  |  | N[235] |  |  |  | Serum |  | Celiac disease screening panel - Serum |
| 4283 | s-sikiönkehityshäiriäidenseulonta,ensimmäinen |  |  | 504 | 450 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | First trimester fetal aneuploidy maternal serum screen panel - Serum |
| 4284 | s-sikiönkehityshäiriöidenseulonta,1.trimesteri |  |  | 706 | 625 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | First trimester fetal aneuploidy maternal serum screen panel - Serum |
| 4285 | s-sikiönkehityshäiriöidenseulonta,ensim.trimesteri |  |  | 608 | 563 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | First trimester fetal aneuploidy maternal serum screen panel - Serum |
| 4286 | s-tr1seul |  |  | 27216 | 18496 | 100% | name | 100 |  |  | N[553] |  | S -Sikiön kehityshäiriöiden seulonta, ensimmäinen trimesteri |  | Serum |  | First trimester fetal aneuploidy maternal serum screen panel - Serum |
| 4287 | s-tr2seul |  |  | 528 | 451 | 100% | name | 100 |  |  | N[79];A[8] |  | S -Sikiön kehityshäiriöiden seulonta, toinen trimesteri |  | Serum |  | Second trimester fetal aneuploidy maternal serum screen panel - Serum |
| 4288 | s-äitiysneuvoloideninfektioseulontapaketti |  |  | 973 | 919 | 100% | name | 100 |  |  | N[47] |  |  |  | Serum |  | Prenatal infection screening panel - Serum |
| 4289 | u-bakteerit,virtsatieinfektionseulonta | e6/l | e6/l | 1610 | 932 | 95% | name+unit+values | 0 | [1, 2, 5, 7, 15, 40, 154, 1564, 16370] |  | N[6] |  |  |  | Urine |  | Bacteria [#/volume] in Urine |
| 4290 | u-fensy-o |  |  | 1152 | 638 | 100% | name | 100 |  |  | N[26] | NEG 89% | U -Fensyklidiini, seulonta (kval) |  | Urine | Qualitative test (also semi-quantitative) | Phencyclidine [Presence] in Urine by Screen method |
| 4291 | u-huum-o |  |  | 38099 | 15889 | 100% | name | 100 |  |  | N[3504];A[391] | POS <1%, NEG 5% | U -Huumeseulonta (kval) |  | Urine | Qualitative test (also semi-quantitative) | Drugs of abuse [Presence] in Urine by Screen method |
| 4292 | u-huuml-o |  |  | 1814 | 614 | 100% | name | 100 |  |  | N[270] | POS <1%, NEG 15% | U -Huume- ja lääkeaineseulonta (kval) |  | Urine | Qualitative test (also semi-quantitative) | Drugs of abuse and therapeutic drugs [Presence] in Urine by Screen method |
| 4293 | u-kemiallinenseulonta |  |  | 54048 | 24478 | 100% | name | 100 |  |  | N[5072] |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 4294 | u-kemseul | form | form | 1659 | 458 | 0% | name+unit+values | 0 | [0, 0, 1, 1.015, 1.02, 2, 5, 6, 6.5] |  | N[122];A[37];L[48];H[15] | POS 17% | U -Kemiallinen seulonta |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 4295 | u-kemseul |  |  | 1411145 | 307918 | 100% | name | 100 |  |  | N[162994];A[9117];L[98];IND[23] | POS <1%, NEG <1%, ABOVE <1%, BELOW <1% | U -Kemiallinen seulonta |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 4296 | u-leukosyytit,virtsatieinfektionseulonta | e6/l | e6/l | 1619 | 937 | 95% | name+unit+values | 0 | [1, 1, 2, 4, 8, 18, 46, 154, 818] |  | N[6] |  |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 4297 | u-metad-o |  |  | 32513 | 10853 | 100% | name | 100 |  |  | N[5386];A[532] | POS 6%, NEG 91% | U -Metadoni, seulonta (kval); U -Metadoni (kval) |  | Urine | Qualitative test (also semi-quantitative) | Methadone [Presence] in Urine by Screen method |
| 4298 | u-opiaa-o |  |  | 55113 | 26154 | 100% | name | 100 |  |  | N[7550];A[319] | POS 2%, NEG 95% | U -Opiaatit, seulonta (kval); U -Opiaatit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Opiates [Presence] in Urine by Screen method |
| 4299 | u-seulonta |  |  | 6348 | 2029 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 4300 | u-seulonta,bld |  |  | 782 | 420 | 100% | name+values | 67.39 | [1, 1, 2, 2, 2, 3, 3, 3, 3] |  |  | POS 35%, NEG 45% |  |  | Urine |  | Blood [Presence] in Urine by Test strip |
| 4301 | u-seulonta,glu |  |  | 791 | 426 | 100% | name | 92.92 |  |  |  | POS 7%, NEG 92% |  |  | Urine |  | Glucose [Presence] in Urine by Test strip |
| 4302 | u-seulonta,ket |  |  | 790 | 425 | 100% | name+values | 85.7 | [1, 1, 1, 1, 1, 2, 2, 2, 3] |  |  | POS 15%, NEG 82% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 4303 | u-seulonta,leu |  |  | 779 | 419 | 100% | name+values | 58.92 | [1, 1, 2, 2, 2, 2, 3, 3, 4] |  |  | POS 43%, NEG 52% |  |  | Urine |  | Leukocytes [Presence] in Urine by Test strip |
| 4304 | u-seulonta,nit |  |  | 783 | 420 | 100% | name | 100 |  |  |  | POS 12%, NEG 87% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 4305 | u-seulonta,ph |  |  | 789 | 425 | 100% | name+values | 0.63 | [5, 5.5, 5.5, 5.5, 6, 6, 6.5, 7, 7] |  |  |  |  |  | Urine |  | pH of Urine by Test strip |
| 4306 | u-seulonta,pro |  |  | 786 | 423 | 100% | name+values | 74.68 | [1, 1, 1, 1, 2, 2, 2, 2, 3] |  |  | POS 27%, NEG 65% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 4307 | virtsankemiallinenseulonta |  |  | 19343 | 8530 | 100% | name | 100 |  |  | N[66] |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 4308 | äitiysneuvoloidenseulontatutkimus |  |  | 1073 | 988 | 100% | name | 100 |  |  |  |  |  |  |  |  | Prenatal screening panel |

