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
Here is group 1024.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010503 | CD19 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 208,520 |
| 3011412 | CD3 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 521,710 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 16,821,960 |
| 3020358 | CD16+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 206,390 |
| 1092118 | CD19 cells/Lymphocytes in Blood | LOINC | TRUE | % | 1.000 | 0 |
| 1175426 | CD3 cells/Lymphocytes in Blood | LOINC | TRUE | % | 1.000 | 0 |
| 3019724 | CD34 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 8,190 |
| 3012302 | CD16C+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.983 | 1,380 |
| 3031244 | CD138 cells/cells in Bone marrow | LOINC | TRUE | % | 0.971 | 1,790 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.970 | 127,870 |
| 3015455 | CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.956 | 206,110 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.949 | 17,080 |
| 3032842 | CD3+CD16+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.941 | 13,460 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.938 | 2,410 |
| 3009722 | CD16C+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.936 | 0 |
| 706170 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 4,132,310 |
| 36303864 | CD3+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.935 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.932 | 0 |
| 706161 | SARS-CoV-2 (COVID-19) N gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.929 | 11,070 |
| 706160 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.929 | 220,570 |
| 3037816 | CD4+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.928 | 33,660 |
| 3003048 | CD16+CD56+ cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.928 | 0 |
| 36305673 | CD3-CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.927 | 0 |
| 706165 | SARS-related coronavirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.923 | 63,750 |
| 706158 | SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.922 | 40,630 |
| 36304682 | CD19+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.922 | 0 |
| 723465 | SARS-CoV-2 (COVID-19) S gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 36661377 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by Sequencing | LOINC | TRUE |  | 0.920 | 101,230 |
| 36304345 | CD19+21- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.920 | 0 |
| 3023256 | CD34 cells/cells in Blood | LOINC | TRUE | % | 0.918 | 25,530 |
| 3045389 | CD34 cells [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*6/L | 0.918 | 4,080 |
| 44816730 | CD34 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.918 | 8,440 |
| 3016228 | CD19 cells/cells in Blood | LOINC | TRUE | % | 0.918 | 204,270 |
| 3032382 | CD3+TCR alpha beta+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.918 | 24,740 |
| 3025271 | CD3-CD16+CD56+ (Natural killer) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.916 | 105,780 |
| 3019082 | CD3+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.915 | 0 |
| 40762240 | CD19+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.913 | 0 |
| 40762032 | CD34 cells [#/volume] in Body fluid | LOINC | TRUE | 10*6/L | 0.912 | 14,500 |
| 40763489 | CD19+CD103+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.912 | 0 |
| 3028167 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.911 | 1,335,590 |
| 3026757 | CD56 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.910 | 29,340 |
| 3010993 | CD3 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.910 | 5,610 |
| 3035120 | CD16 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.910 | 7,450 |
| 36303696 | CD19+CD27+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 36033667 | SARS-CoV-2 (COVID-19) variant [Type] in Specimen by Sequencing | LOINC | TRUE |  | 0.908 | 0 |
| 3019424 | CD4+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 3025815 | CD19 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.907 | 187,610 |
| 3034793 | CD19 cells [#/volume] in Bone marrow | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 3965484 | CD3 cells [#/volume] in Blood from Donor | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 3013936 | CD3+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.905 | 14,500 |
| 37174054 | CD4/CD8 ratio in blood | SNOMED | TRUE |  | 0.901 | 0 |
| 36305810 | CD19+CD27+IgD+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 36303232 | CD19+CD38+IgM- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.899 | 0 |
| 3026471 | CD8+CD11b+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.896 | 0 |
| 3018500 | CD3-CD16+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.894 | 0 |
| 3022533 | CD3 cells/cells in Blood | LOINC | TRUE | % | 0.894 | 793,800 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.892 | 0 |
| 3013191 | CD2 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.890 | 15,270 |
| 3000713 | CD3+IL2R1+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.888 | 0 |
| 3011065 | CD19+Lambda+ cells/cells in Blood | LOINC | TRUE | % | 0.886 | 7,240 |
| 40757349 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.886 | 1,059,540 |
| 3024672 | CD33 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.883 | 0 |
| 3010533 | CD16+CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.883 | 0 |
| 3035854 | CD4+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.882 | 2,340 |
| 3035479 | CD8+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.882 | 0 |
| 3017295 | CD8+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.880 | 9,240 |
| 40763883 | CD8-CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.878 | 29,500 |
| 3031831 | CD138 cells/cells in Blood | LOINC | TRUE | % | 0.878 | 1,780 |
| 3014037 | CD3+CD4+ (T4 helper) cells/cells in Blood | LOINC | TRUE | % | 0.878 | 1,379,560 |
| 3030157 | CD56+CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.877 | 0 |
| 3006178 | CD8+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 0 |
| 3002234 | CD8+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 3,720 |
| 3031121 | CD3+CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.876 | 13,480 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.872 | 3,649,880 |
| 21494814 | CD8 cells/Lymphocytes in Specimen | LOINC | TRUE | % | 0.872 | 74,250 |
| 3016761 | CD8+CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 2,960 |
| 3026022 | CD4+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 0 |
| 3000599 | CD19+CD23+ cells/cells in Blood | LOINC | TRUE | % | 0.870 | 0 |
| 3028595 | CD16-CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.869 | 0 |
| 3007300 | CD1 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 3003410 | CD8+CD28+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 3045776 | CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.864 | 1,500 |
| 723480 | SARS-CoV-2 (COVID-19) Ab [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.862 | 165,250 |
| 3005533 | CD34+DR+ cells/cells in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 3035441 | CD4+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.859 | 0 |
| 40760026 | CD3+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.859 | 0 |
| 586515 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.858 | 132,670 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.857 | 52,460 |
| 3047173 | CD3+TCR cells/cells in Blood | LOINC | TRUE | % | 0.857 | 0 |
| 40762236 | CD19+CD38+ cells/cells in Blood | LOINC | TRUE | % | 0.853 | 0 |
| 3011211 | CD41 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 3035166 | CD4+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 3029929 | CD19+CD43+ cells/cells in Blood | LOINC | TRUE | % | 0.852 | 0 |
| 36031453 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.852 | 0 |
| 3010226 | CD19+Kappa+ cells/cells in Blood | LOINC | TRUE | % | 0.851 | 7,310 |
| 36659906 | CD20 cells/Cells.CD19 in Blood | LOINC | TRUE | % | 0.851 | 0 |
| 40760533 | CD34 cells/cells in Body fluid | LOINC | TRUE | % | 0.850 | 15,050 |
| 36203592 | CD3+CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 3023834 | CD24 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 36306113 | CD3-CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.849 | 0 |
| 40763512 | CD4+ CD26- Cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 21492329 | Cells.CD3+CD4+CD8+ (Double positive)/cells in Blood | LOINC | TRUE | % | 0.848 | 15,700 |
| 3025183 | CD4+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.848 | 6,570 |
| 3034458 | CD4+CD45RA+ cells/CD8 Cells [# Ratio] in Blood | LOINC | TRUE |  | 0.847 | 0 |
| 21494815 | CD4 cells/Lymphocytes in Specimen | LOINC | TRUE | % | 0.847 | 10,020 |
| 40760513 | CD4+CD8+ cells/cells in Body fluid | LOINC | TRUE | % | 0.847 | 0 |
| 37173111 | CD34 positive count in blood | SNOMED | TRUE |  | 0.845 | 0 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.844 | 0 |
| 3036131 | CD4+CD95+ cells/cells in Blood | LOINC | TRUE | % | 0.843 | 0 |
| 36032071 | CD34 cells [#] in Blood product unit | LOINC | TRUE | 10*6 | 0.842 | 0 |
| 3030044 | CD34 cells/cells in Blood from Blood product unit | LOINC | TRUE | % | 0.842 | 0 |
| 37021413 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood by Rapid immunoassay | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 40760512 | CD34 cells/cells in Bone marrow | LOINC | TRUE | % | 0.840 | 20,210 |
| 3033713 | CD138 cells/cells in Body fluid | LOINC | TRUE | % | 0.840 | 0 |
| 3042388 | CD3+CD4-CD8-CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.839 | 2,010 |
| 36033665 | SARS-CoV-2 (COVID-19) S gene mutation [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.839 | 0 |
| 3035242 | CD138 cells/cells in Tissue | LOINC | TRUE | % | 0.838 | 0 |
| 3032950 | CD3+CD4+CD45RO+CD45RA+ cells/cells in Blood | LOINC | TRUE | % | 0.838 | 0 |
| 40762014 | CD4+CD45RO+ cells/CD3+CD4+ (T4 helper) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.836 | 0 |
| 3026340 | CD5+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.836 | 0 |
| 1761320 | CD3+CD4+ (T4 helper) cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.835 | 0 |
| 36203591 | CD3+CD4+CD45RO+ cells/Cells.CD3 in Blood | LOINC | TRUE | % | 0.835 | 1,210 |
| 36033645 | SARS-CoV-2 (COVID-19) M gene [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.835 | 0 |
| 1989033 | SARS-CoV-2 (COVID-19) variant [Type] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.832 | 0 |
| 36031213 | SARS-CoV-2 (COVID-19) S gene [Presence] in Respiratory system specimen by Sequencing | LOINC | TRUE |  | 0.831 | 0 |
| 706179 | SARS-CoV-2 (COVID-19) Ab panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.830 | 0 |
| 36661369 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.828 | 0 |
| 3034660 | CD4+CD45RO+ cells/cells in Blood | LOINC | TRUE | % | 0.828 | 4,280 |
| 723474 | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.824 | 820,670 |
| 3000810 | CD4+CD25+ cells/cells in Blood | LOINC | TRUE | % | 0.823 | 0 |
| 648157 | SARS-CoV-2 (COVID-19) IgG Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.822 | 0 |
| 1988202 | SARS-CoV-2 (COVID-19) S protein IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.820 | 0 |
| 3014859 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Body fluid | LOINC | TRUE |  | 0.819 | 0 |
| 586522 | SARS-CoV-2 (COVID-19) Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.817 | 231,380 |
| 37174048 | CD8 positive count in blood | SNOMED | TRUE |  | 0.816 | 0 |
| 1989163 | SARS-CoV-2 (COVID-19) lineage [Type] in Specimen by Sequencing | LOINC | TRUE |  | 0.816 | 0 |
| 3030715 | CD138 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.815 | 0 |
| 3035607 | CD8+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.814 | 0 |
| 648299 | SARS-CoV-2 (COVID-19) IgA Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.813 | 0 |
| 37392800 | CD4/CD8 ratio | SNOMED | TRUE |  | 0.813 | 0 |
| 3036482 | CD8+CD11b+ cells/cells in Blood | LOINC | TRUE | % | 0.813 | 0 |
| 723473 | SARS-CoV-2 (COVID-19) IgA Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.813 | 28,850 |
| 37174171 | CD4 positive count in blood | SNOMED | TRUE |  | 0.811 | 0 |
| 723466 | SARS-CoV-2 (COVID-19) S gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.811 | 0 |
| 3029722 | CD38+CD138+ cells/cells in Blood | LOINC | TRUE | % | 0.810 | 0 |
| 3041326 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Tissue | LOINC | TRUE |  | 0.809 | 0 |
| 3029733 | CD138 cells/cells in Specimen | LOINC | TRUE | % | 0.808 | 9,340 |
| 3034801 | CD8+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.807 | 15,560 |
| 37174165 | CD8 positive percent count in blood | SNOMED | TRUE |  | 0.800 | 0 |
| 37174126 | CD138 positive percent count in blood | SNOMED | TRUE |  | 0.800 | 0 |
| 36033663 | SARS-CoV-2 (COVID-19) S gene codon N501Y [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.792 | 0 |
| 3020073 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Specimen | LOINC | TRUE |  | 0.792 | 71,700 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1053 | -cv19agl |  |  | 391 | 364 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen |
| 1054 | b-cd16/56 | e9/l | e9/l | 2606 | 1297 | 96% | name+unit+values | 0.65 | [0.06, 0.09, 0.12, 0.15, 0.18, 0.22, 0.26, 0.33, 0.44] | AF[0.07,0.56] AM[0.07,0.56] MM[0.07,0.56] | A[455] |  |  |  | Blood |  | CD16+CD56+ cells [#/volume] in Blood |
| 1055 | b-cd16/56 |  |  | 108 | 95 | 4% | name | 88.89 |  | AF[0.07,0.56] AM[0.07,0.56] |  |  |  |  | Blood |  | CD16+CD56+ cells [#/volume] in Blood |
| 1056 | b-cd16/cd56 | e9/l | e9/l | 427 | 295 | 93% | name+unit+values | 0 | [0.09, 0.11, 0.15, 0.17, 0.21, 0.24, 0.29, 0.36, 0.43] | AF[0.11,0.68] AM[0.11,0.68] | N[135];A[64];L[18] |  |  |  | Blood |  | CD16+CD56+ cells [#/volume] in Blood |
| 1057 | b-cd19 | e6/l | e6/l | 3907 | 1263 | 55% | name+unit+values | 0 | [0, 2, 17, 43, 73, 112, 164, 233, 363] | AF[90,660] AM[90,660] | A[2228] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 1058 | b-cd19 | e9/l | e9/l | 3034 | 1466 | 43% | name+unit+values | 0.56 | [0, 0, 0.01, 0.03, 0.06, 0.09, 0.14, 0.2, 0.31] | AF[0.09,0.51] AM[0.09,0.51] MF[0.09,0.51] MM[0.09,0.51] | N[87];A[1733];L[52] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 1059 | b-cd19 |  |  | 191 | 160 | 3% | name | 72.25 |  | AF[0.09,0.51] AM[0.09,0.51] | A[33] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 1060 | b-cd3 | e6/l | e6/l | 3908 | 1264 | 55% | name+unit+values | 0.03 | [325, 521, 700, 895, 1104, 1348, 1599, 1885, 2337] | AF[690,2540] AM[690,2540] | A[1500] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 1061 | b-cd3 | e9/l | e9/l | 3032 | 1465 | 42% | name+unit+values | 0.56 | [0.33, 0.46, 0.58, 0.7, 0.85, 1.04, 1.29, 1.56, 1.96] | AF[0.86,2.25] AM[0.86,2.25] MF[0.86,2.25] MM[0.86,2.25] | N[65];A[1617];L[47] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 1062 | b-cd3 |  |  | 220 | 182 | 3% | name | 76.36 |  | AF[0.86,2.25] AM[0.86,2.25] | A[29] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 1063 | b-cd34 | e6/l | e6/l | 193 | 118 | 88% | name+unit+values | 0 | [5.5, 13.8, 19.7, 29.4, 37.5, 50, 64.5, 92.9, 156.8] |  |  |  |  |  | Blood |  | CD34 cells [#/volume] in Blood |
| 1064 | b-cd4 | e6/l | e6/l | 3909 | 1264 | 55% | name+unit+values | 0 | [134, 214, 283, 383, 505, 648, 821, 1042, 1332] | AF[410,1590] AM[410,1590] | A[1909] |  |  |  | Blood |  | CD4 cells [#/volume] in Blood |
| 1065 | b-cd4 | e9/l | e9/l | 3034 | 1466 | 43% | name+unit+values | 0.56 | [0.15, 0.2, 0.26, 0.33, 0.41, 0.51, 0.63, 0.81, 1.08] | AF[0.52,1.47] AM[0.52,1.47] MF[0.52,1.47] MM[0.52,1.47] | N[57];A[1806];L[52] |  |  |  | Blood |  | CD4 cells [#/volume] in Blood |
| 1066 | b-cd4 |  |  | 188 | 158 | 3% | name | 72.34 |  | AF[0.52,1.47] AM[0.52,1.47] | A[30] |  |  |  | Blood |  | CD4 cells [#/volume] in Blood |
| 1067 | b-cd8 | e6/l | e6/l | 3908 | 1264 | 55% | name+unit+values | 0 | [118, 200, 277, 352, 433, 544, 672, 850, 1213] | AF[190,1140] AM[190,1140] | A[1139] |  |  |  | Blood |  | CD8 cells [#/volume] in Blood |
| 1068 | b-cd8 | e9/l | e9/l | 3034 | 1466 | 43% | name+unit+values | 0.56 | [0.11, 0.16, 0.23, 0.29, 0.36, 0.46, 0.57, 0.73, 1.01] | AF[0.21,0.92] AM[0.21,0.92] MF[0.21,0.92] MM[0.21,0.92] | N[126];A[1050];L[16];H[7] |  |  |  | Blood |  | CD8 cells [#/volume] in Blood |
| 1069 | b-cd8 |  |  | 188 | 158 | 3% | name | 72.34 |  | AF[0.21,0.92] AM[0.21,0.92] | A[24] |  |  |  | Blood |  | CD8 cells [#/volume] in Blood |
| 1070 | bm-cd138ex |  |  | 345 | 194 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | CD138 cells in Bone marrow |
| 1071 | cd4 | % | % | 1036 | 473 | 34% | name+unit+values | 0 | [17, 21, 25, 31, 38, 44, 49, 54, 61] |  |  |  |  |  |  |  | CD4 cells/100 cells in Blood |
| 1072 | cd4 | %/lymf | %/lymf | 1920 | 761 | 62% | name+unit+values | 0 | [14, 19, 25, 30, 35, 41, 46, 51, 58] |  | A[136] |  |  |  |  |  | CD4 cells/Lymphocytes in Blood |
| 1073 | cd4 |  |  | 132 | 103 | 4% | name | 67.42 |  |  |  |  |  |  |  |  | CD4 cells in Blood |
| 1074 | cv19nhopth |  |  | 159 | 148 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection |
| 1075 | cv19sekv |  |  | 120 | 120 | 100% | name | 100 |  |  | A[65] | POS 94% |  |  |  |  | SARS-CoV-2 (COVID-19) variant [Presence] in Specimen by Sequencing |
| 1076 | l-cd34 | % | % | 500 | 311 | 92% | name+unit+values | 0 | [0.05, 0.08, 0.1, 0.13, 0.17, 0.2, 0.26, 0.32, 0.65] |  | N[181] |  |  |  | Leukocyte |  | CD34 cells/Leukocytes in Blood |
| 1077 | ly-cd16/56 | % | % | 3462 | 1700 | 97% | name+unit+values | 0.49 | [5, 8, 10, 12, 15, 18, 22, 26, 33] | AF[4,27] AM[4,27] MM[4,27] | A[788] |  |  |  | Lymphocyte |  | CD16+CD56+ cells/Lymphocytes in Blood |
| 1078 | ly-cd16/56 |  |  | 107 | 94 | 3% | name | 91.59 |  | AF[4,27] AM[4,27] |  |  |  |  | Lymphocyte |  | CD16+CD56+ cells/Lymphocytes in Blood |
| 1079 | ly-cd16/cd56 | % | % | 426 | 295 | 93% | name+unit+values | 0 | [5, 8, 10, 13, 15, 18, 21, 27, 36] | AF[5,30] AM[5,30] | N[128];A[78];L[7];H[17] |  |  |  | Lymphocyte |  | CD16+CD56+ cells/Lymphocytes in Blood |
| 1080 | ly-cd19 | % | % | 3462 | 1701 | 97% | name+unit+values | 0.49 | [0, 0, 1, 3, 6, 8, 11, 14, 20] | AF[6,25] AM[6,25] MM[6,25] | A[1929] |  |  |  | Lymphocyte |  | CD19 cells/Lymphocytes in Blood |
| 1081 | ly-cd19 |  |  | 107 | 94 | 3% | name | 91.59 |  | AF[6,25] AM[6,25] |  |  |  |  | Lymphocyte |  | CD19 cells/Lymphocytes in Blood |
| 1082 | ly-cd3 | % | % | 3890 | 1869 | 97% | name+unit+values | 0.44 | [52, 61, 67, 71, 75, 79, 82, 85, 90] | AF[58,84] AM[58,84] MF[58,84] MM[58,84] | N[102];A[1441];L[16];H[26] |  |  |  | Lymphocyte |  | CD3 cells/Lymphocytes in Blood |
| 1083 | ly-cd3 |  |  | 138 | 118 | 3% | name | 93.48 |  | AF[58,84] AM[58,84] |  |  |  |  | Lymphocyte |  | CD3 cells/Lymphocytes in Blood |
| 1084 | ly-cd4 | % | % | 3890 | 1869 | 97% | name+unit+values | 0.44 | [16, 23, 28, 33, 37, 42, 47, 52, 59] | AF[34,65] AM[34,65] MF[34,65] MM[34,65] | N[101];A[1700];L[29] |  |  |  | Lymphocyte |  | CD4 cells/Lymphocytes in Blood |
| 1085 | ly-cd4 |  |  | 138 | 118 | 3% | name | 93.48 |  | AF[34,65] AM[34,65] |  |  |  |  | Lymphocyte |  | CD4 cells/Lymphocytes in Blood |
| 1086 | ly-cd4+cd8+ |  |  | 188 | 156 | 100% | name | 100 |  |  |  |  |  |  | Lymphocyte |  | CD4+CD8+ cells/Lymphocytes in Blood |
| 1087 | ly-cd4-8- | % | % | 207 | 119 | 73% | name+unit+values | 8.21 | [7, 8, 8, 9, 10, 11, 12, 14, 16] |  | A[189] |  |  |  | Lymphocyte |  | CD4-CD8- cells/Lymphocytes in Blood |
| 1088 | ly-cd4-cd8- |  |  | 171 | 144 | 84% | name | 100 |  |  |  |  |  |  | Lymphocyte |  | CD4-CD8- cells/Lymphocytes in Blood |
| 1089 | ly-cd4-t | % | % | 4823 | 2126 | 97% | name+unit+values | 0.06 | [15.2, 21.9, 27.3, 31.5, 35.6, 39.3, 43.4, 48.4, 54.8] | AF[33,58] AM[33,58] | N[1251];A[1106];L[742];H[150] |  |  |  | Lymphocyte |  | CD3+CD4+ cells/Lymphocytes in Blood |
| 1090 | ly-cd4-t |  |  | 171 | 151 | 3% | name+values | 23.39 | [17.6, 21.9, 24.8, 29.1, 33.5, 38.6, 41.6, 47.1, 52.2] | AF[33,58] AM[33,58] | N[21];A[55] |  |  |  | Lymphocyte |  | CD3+CD4+ cells/Lymphocytes in Blood |
| 1091 | ly-cd4/cd8suhde |  |  | 458 | 303 | 100% | name+values | 6.77 | [0.45, 0.68, 0.9, 1.12, 1.41, 1.73, 2.1, 2.45, 3.69] |  | N[109];A[118];L[22];H[7] |  |  |  | Lymphocyte |  | CD4 cells/CD8 cells [Ratio] in Blood |
| 1092 | ly-cd8 | % | % | 3889 | 1869 | 97% | name+unit+values | 0.44 | [14, 19, 23, 26, 30, 35, 40, 47, 56] | AF[13,38] AM[13,38] MF[13,38] MM[13,38] | N[117];A[1436];H[30] |  |  |  | Lymphocyte |  | CD8 cells/Lymphocytes in Blood |
| 1093 | ly-cd8 |  |  | 138 | 118 | 3% | name | 93.48 |  | AF[13,38] AM[13,38] |  |  |  |  | Lymphocyte |  | CD8 cells/Lymphocytes in Blood |
| 1094 | s-cv19abp |  |  | 153 | 147 | 100% | name | 100 |  |  | N[34] |  |  |  | Serum |  | SARS-CoV-2 (COVID-19) Ab in Serum |

